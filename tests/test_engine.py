from pathlib import Path

import pytest

from app.engine import run_pipeline
from app.llm import LLMError
from app.schemas import (
    Candidate,
    ReportResult,
    Scenario,
    StageAResult,
    StageBResult,
    StageDResult,
    Step,
)


def _scenario() -> Scenario:
    return Scenario(
        id="toy",
        title="Toy",
        task="Recommend the cheapest item under 10.",
        failure_summary="Recommended an item that costs 20.",
        steps=[
            Step(id=1, type="plan", content="Search then pick cheapest."),
            Step(id=2, type="tool_result", content="A $20, B $5"),
            Step(id=3, type="reasoning", content="A looks first, pick A."),
            Step(id=4, type="final_answer", content="Buy A."),
        ],
        world_facts="B is $5 and is the cheapest under 10.",
        checker="check_laptop",
        true_root_step=2,
        true_failure_type="bad_tool_output",
    )


class ScriptedLLM:
    """Minimal stand-in for LLMClient used by the engine."""

    def __init__(self, script: list[object]) -> None:
        self.script = list(script)
        self.calls: list[tuple[type, str]] = []

    def complete_json(self, system: str, user: str, schema: type):
        self.calls.append((schema, user))
        if not self.script:
            raise LLMError("script exhausted")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        if not isinstance(item, schema):
            raise LLMError(f"expected {schema}, got {type(item)}")
        return item


def _cand(step: int, text: str) -> Candidate:
    return Candidate(
        step=step,
        failure_type="bad_tool_output",
        evidence="quote",
        corrected_content=text,
        confidence="high",
    )


def test_candidates_processed_earliest_first():
    late = _cand(3, "I recommend Laptop Z")
    early = _cand(2, "I recommend Laptop X")
    llm = ScriptedLLM(
        [
            StageAResult(summary="Agent picked the wrong item."),
            StageBResult(candidates=[late, early]),
            StageDResult(final_answer="I recommend Laptop X"),
            StageDResult(final_answer="I recommend Laptop Z"),
            ReportResult(suggested_fix="Filter results.", regression_test="def test_x(): pass"),
        ]
    )
    diagnosis = run_pipeline(_scenario(), llm, enable_cross_examination=False)
    steps = [a.candidate.step for a in diagnosis.attempts]
    assert steps == [2, 3]


def test_rejected_moves_to_next_candidate_without_rerunning_stage_b():
    early = _cand(2, "still wrong")
    later = _cand(3, "I recommend Laptop Z")
    llm = ScriptedLLM(
        [
            StageAResult(summary="summary"),
            StageBResult(candidates=[early, later]),
            StageDResult(final_answer="I recommend Laptop X"),
            StageDResult(final_answer="I recommend Laptop Z"),
            ReportResult(suggested_fix="fix", regression_test="def test_ok(): pass"),
        ]
    )
    diagnosis = run_pipeline(_scenario(), llm, enable_cross_examination=False)
    assert diagnosis.attempts[0].verdict == "rejected"
    assert diagnosis.attempts[1].verdict == "confirmed"
    stage_b_calls = [c for c in llm.calls if c[0] is StageBResult]
    assert len(stage_b_calls) == 1
    assert diagnosis.root_cause is not None
    assert diagnosis.root_cause.step == 3


def test_first_confirmed_is_root_later_go_to_also_sufficient():
    first = _cand(2, "I recommend Laptop Z")
    second = _cand(3, "I recommend Laptop Z")
    llm = ScriptedLLM(
        [
            StageAResult(summary="summary"),
            StageBResult(candidates=[first, second]),
            StageDResult(final_answer="I recommend Laptop Z"),
            StageDResult(final_answer="I recommend Laptop Z"),
            ReportResult(suggested_fix="fix", regression_test="def test_ok(): pass"),
        ]
    )
    diagnosis = run_pipeline(_scenario(), llm, enable_cross_examination=False)
    assert diagnosis.root_cause is not None
    assert diagnosis.root_cause.step == 2
    assert diagnosis.also_sufficient == [3]


def test_none_confirmed_is_unresolved_no_regression_test():
    only = _cand(3, "still bad")
    llm = ScriptedLLM(
        [
            StageAResult(summary="summary"),
            StageBResult(candidates=[only]),
            StageDResult(final_answer="I recommend Laptop X"),
        ]
    )
    diagnosis = run_pipeline(_scenario(), llm, enable_cross_examination=False)
    assert diagnosis.root_cause is None
    assert diagnosis.regression_test == ""
    assert diagnosis.suggested_fix == ""
    assert any("unverified" in line.lower() or "no candidate" in line.lower() for line in diagnosis.limitations)


def test_invalid_json_retry_then_fallback(tmp_path: Path):
    from app.cache import save_cached
    from app.engine import diagnose
    from app.schemas import Diagnosis

    cached = Diagnosis(
        scenario_id="laptop",
        mode="live",
        summary="cached summary",
        attempts=[],
        root_cause=None,
        also_sufficient=[],
        regression_test="",
        suggested_fix="",
        limitations=["cached"],
        events=["cached"],
    )
    save_cached(cached, tmp_path)

    class AlwaysInvalid:
        available = True

        def complete_json(self, system, user, schema):
            raise LLMError("invalid json")

    result = diagnose("laptop", mode="live", llm=AlwaysInvalid(), cache_dir=tmp_path)
    assert result.mode == "cached"
    assert result.summary == "cached summary"
