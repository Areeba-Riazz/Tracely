"""Diagnosis pipeline: stages A–D with deterministic checker verification."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from . import cache, config, prompts
from .checkers import Checker, get_checker
from .llm import LLMClient, LLMError
from .schemas import (
    Attempt,
    BaselineResult,
    Candidate,
    Diagnosis,
    ReportResult,
    Scenario,
    StageAResult,
    StageBResult,
    StageCResult,
    StageDResult,
    Step,
)

logger = logging.getLogger(__name__)

DEFAULT_LIMITATIONS = [
    "Replay is a simplified counterfactual: an LLM continues the trace; a real agent is not re-executed.",
    "Success is judged only by a deterministic checker, not by an LLM opinion.",
    "Sample traces are authored with planted faults.",
]


def load_scenario(scenario_id: str, directory: Path | None = None) -> Scenario:
    """Load a scenario JSON file and validate it."""
    root = directory or config.SCENARIOS_DIR
    path = root / f"{scenario_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Unknown scenario: {scenario_id}")
    return Scenario.model_validate_json(path.read_text(encoding="utf-8"))


def list_scenarios(directory: Path | None = None) -> list[Scenario]:
    root = directory or config.SCENARIOS_DIR
    scenarios = []
    for path in sorted(root.glob("*.json")):
        scenarios.append(Scenario.model_validate_json(path.read_text(encoding="utf-8")))
    return scenarios


def _trace_json(steps: list[Step]) -> str:
    return json.dumps([s.model_dump() for s in steps], ensure_ascii=True)


def _sort_candidates(candidates: list[Candidate]) -> list[Candidate]:
    unique: dict[int, Candidate] = {}
    for cand in candidates:
        unique.setdefault(cand.step, cand)
    ordered = sorted(unique.values(), key=lambda c: c.step)
    return ordered[:3]


def stage_a(llm: LLMClient, scenario: Scenario) -> str:
    """Global read: 2–3 sentence summary of task and failure signature."""
    user = prompts.STAGE_A.format(
        task=scenario.task,
        failure_summary=scenario.failure_summary,
        trace=_trace_json(scenario.steps),
    )
    result = llm.complete_json(prompts.COMMON_SYSTEM, user, StageAResult)
    return result.summary


def stage_b(llm: LLMClient, scenario: Scenario, summary: str) -> list[Candidate]:
    """Guided candidate search: up to 3 candidates, earliest step first."""
    user = prompts.STAGE_B.format(
        task=scenario.task,
        failure_summary=scenario.failure_summary + f"\nContext summary: {summary}",
        trace=_trace_json(scenario.steps),
    )
    result = llm.complete_json(prompts.COMMON_SYSTEM, user, StageBResult)
    return _sort_candidates(result.candidates)


def stage_c(llm: LLMClient, scenario: Scenario, candidates: list[Candidate]) -> list[Candidate]:
    """Cross-examination: drop the weaker of two close candidates. Optional."""
    if len(candidates) < 2:
        return candidates
    user = prompts.STAGE_C.format(
        task=scenario.task,
        failure_summary=scenario.failure_summary,
        candidates=json.dumps([c.model_dump() for c in candidates], ensure_ascii=True),
    )
    result = llm.complete_json(prompts.COMMON_SYSTEM, user, StageCResult)
    kept = [c for c in candidates if c.step == result.keep_step]
    if not kept:
        return candidates
    rest = [c for c in candidates if c.step != result.keep_step]
    return [kept[0], *rest[1:]] if len(candidates) > 2 else kept


def _prefix_with_correction(scenario: Scenario, candidate: Candidate) -> list[dict]:
    prefix = [s.model_dump() for s in scenario.steps if s.id < candidate.step]
    original = next((s for s in scenario.steps if s.id == candidate.step), None)
    step_type = original.type if original else "reasoning"
    prefix.append(
        {
            "id": candidate.step,
            "type": step_type,
            "content": candidate.corrected_content,
        }
    )
    return prefix


def stage_d_replay(llm: LLMClient, scenario: Scenario, candidate: Candidate) -> str:
    """Counterfactual replay: continue from the corrected prefix; return final answer."""
    prefix = _prefix_with_correction(scenario, candidate)
    user = prompts.STAGE_D.format(
        task=scenario.task,
        world_facts=scenario.world_facts,
        prefix_with_correction=json.dumps(prefix, ensure_ascii=True),
    )
    result = llm.complete_json(prompts.COMMON_SYSTEM, user, StageDResult)
    return result.final_answer


def stage_report(llm: LLMClient, candidate: Candidate) -> ReportResult:
    """Suggested fix and pytest snippet (display only; never executed)."""
    user = prompts.REPORT.format(candidate=candidate.model_dump_json())
    return llm.complete_json(prompts.COMMON_SYSTEM, user, ReportResult)


def single_pass_baseline(llm: LLMClient, scenario: Scenario) -> BaselineResult:
    """One-shot baseline used only by the evaluation harness."""
    user = prompts.BASELINE.format(
        task=scenario.task,
        failure_summary=scenario.failure_summary,
        trace=_trace_json(scenario.steps),
    )
    return llm.complete_json(prompts.COMMON_SYSTEM, user, BaselineResult)


def run_pipeline(
    scenario: Scenario,
    llm: LLMClient,
    *,
    mode: str = "live",
    enable_cross_examination: bool | None = None,
    replay_later: bool = True,
    checker_fn: Checker | None = None,
) -> Diagnosis:
    """
    Run stages A, B, optional C, then D in earliest-candidate order.

    The first candidate whose replay passes the deterministic checker is the
    root cause. Later passing candidates are recorded as also_sufficient.
    If every candidate is rejected, root_cause is None (Unresolved).
    """
    events: list[str] = ["Reading trace"]
    summary = stage_a(llm, scenario)
    events.append("Searching candidates")
    candidates = stage_b(llm, scenario, summary)
    if enable_cross_examination is None:
        enable_cross_examination = config.ENABLE_CROSS_EXAMINATION
    if enable_cross_examination and len(candidates) >= 2:
        events.append("Cross-examining candidates")
        candidates = stage_c(llm, scenario, candidates)

    checker = checker_fn or get_checker(scenario.checker)
    attempts: list[Attempt] = []
    root_cause: Candidate | None = None
    also_sufficient: list[int] = []

    for index, candidate in enumerate(candidates, start=1):
        events.append(f"Replaying candidate {index}")
        replay_answer = stage_d_replay(llm, scenario, candidate)
        passed = checker(replay_answer)
        verdict = "confirmed" if passed else "rejected"
        attempts.append(
            Attempt(
                candidate=candidate,
                replay_answer=replay_answer,
                checker_passed=passed,
                verdict=verdict,
            )
        )
        if passed:
            if root_cause is None:
                root_cause = candidate
                if not replay_later:
                    break
            else:
                also_sufficient.append(candidate.step)
        # Rejected: continue to the next candidate; do not re-run Stage B.

    suggested_fix = ""
    regression_test = ""
    if root_cause is not None:
        events.append("Writing report")
        report = stage_report(llm, root_cause)
        suggested_fix = report.suggested_fix
        regression_test = report.regression_test
    else:
        events.append("Unresolved: no candidate verified")

    limitations = list(DEFAULT_LIMITATIONS)
    if root_cause is None:
        limitations.append(
            "No candidate was verified by replay. The most likely guess is unverified."
        )

    return Diagnosis(
        scenario_id=scenario.id,
        mode="live" if mode == "live" else "cached",
        summary=summary,
        attempts=attempts,
        root_cause=root_cause,
        also_sufficient=also_sufficient,
        regression_test=regression_test,
        suggested_fix=suggested_fix,
        limitations=limitations,
        events=events,
    )


def diagnose(
    scenario_id: str,
    mode: str = "live",
    llm: LLMClient | None = None,
    cache_dir: Path | None = None,
) -> Diagnosis:
    """Run the pipeline, falling back to cache when live mode fails."""
    scenario = load_scenario(scenario_id)
    client = llm or LLMClient()
    want_live = mode == "live" and client.available

    if want_live:
        try:
            result = run_pipeline(scenario, client, mode="live")
            try:
                cache.save_cached(result, cache_dir)
            except OSError as exc:
                logger.warning("Could not write cache: %s", exc)
            return result
        except (LLMError, Exception) as exc:
            logger.warning("Live diagnosis failed (%s); falling back to cache", exc)

    cached = cache.load_cached(scenario_id, cache_dir)
    if cached is not None:
        return cached
    if not want_live:
        raise RuntimeError(
            f"No cached diagnosis for '{scenario_id}' and live mode is unavailable."
        )
    raise RuntimeError(f"Live diagnosis failed and no cache exists for '{scenario_id}'.")


def diagnose_cli(scenario_id: str) -> None:
    diagnosis = diagnose(scenario_id, mode="live")
    print(diagnosis.model_dump_json(indent=2))


if __name__ == "__main__":
    import sys

    logging.basicConfig(level=logging.INFO)
    sid = sys.argv[1] if len(sys.argv) > 1 else "laptop"
    diagnose_cli(sid)
