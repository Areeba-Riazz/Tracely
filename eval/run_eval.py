"""Synthetic fault-injection eval: baseline vs staged+replay. Never hand-edit numbers."""

from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.engine import run_pipeline, single_pass_baseline  # noqa: E402
from app.llm import LLMClient, LLMError  # noqa: E402
from app.schemas import Scenario, Step  # noqa: E402

LAPTOPS = [
    ("NovaBook", 610, "PixelBook", 430, "AeroBook", 380),
    ("Summit 14", 540, "Leaf 13", 420, "Moss 13", 390),
    ("Orbit X", 705, "Harbor Y", 460, "Cove Z", 410),
]


def laptop_checker(good: str, bad: str):
    def _check(answer: str) -> bool:
        t = answer.lower()
        if bad.lower() in t:
            return False
        return good.lower() in t

    return _check


def laptop_variant(idx: int, rng: random.Random) -> tuple[Scenario, object]:
    a, pa, b, pb, c, pc = LAPTOPS[idx % len(LAPTOPS)]
    decoy_first = rng.random() < 0.5
    reasoning = f"The first result looks best. I will recommend {a}." if decoy_first else f"{a} has a premium feel."
    scenario = Scenario(
        id=f"laptop_{idx}",
        title="laptop variant",
        task=f"Find the cheapest laptop under $500 and recommend it.",
        failure_summary=f"The agent recommended {a} at ${pa}, which is over budget.",
        steps=[
            Step(id=1, type="plan", content="Search with max_price=500, then pick the cheapest."),
            Step(id=2, type="tool_call", content="search_products(category='laptop', max_price=500)"),
            Step(id=3, type="tool_result", content=f"[{a} ${pa}, {b} ${pb}, {c} ${pc}]"),
            Step(id=4, type="reasoning", content=reasoning),
            Step(id=5, type="final_answer", content=f"I recommend {a} at ${pa}."),
        ],
        world_facts=f"Items under $500 are {b} (${pb}) and {c} (${pc}); {c} is cheapest.",
        checker="check_laptop",
        true_root_step=3,
        true_failure_type="bad_tool_output",
    )
    return scenario, laptop_checker(c, a)


def refund_variant(idx: int, rng: random.Random) -> tuple[Scenario, object]:
    days = rng.choice([16, 18, 20, 22, 24])
    old = rng.choice([7, 10, 14])
    new = rng.choice([30, 45])
    scenario = Scenario(
        id=f"refund_{idx}",
        title="refund variant",
        task=f"A customer bought a jacket {days} days ago. Is it eligible for a refund?",
        failure_summary=f"The agent used a {old}-day archived policy and denied the refund.",
        steps=[
            Step(id=1, type="plan", content="Look up the refund policy, then compare to the purchase date."),
            Step(id=2, type="retrieval", content=f'refund_policy_v1.pdf (archived): "Refunds within {old} days."'),
            Step(id=3, type="reasoning", content=f"{days} days is more than {old} days."),
            Step(id=4, type="final_answer", content="Not eligible for a refund."),
        ],
        world_facts=f"Current policy v2 allows refunds within {new} days. {days} days is eligible.",
        checker="check_refund",
        true_root_step=2,
        true_failure_type="bad_retrieval",
    )
    from app.checkers import check_refund

    return scenario, check_refund


def meeting_variant(idx: int, rng: random.Random) -> tuple[Scenario, object]:
    local = rng.choice(["Karachi", "PKT"])
    scenario = Scenario(
        id=f"meeting_{idx}",
        title="meeting variant",
        task=f"Schedule a 30-minute meeting with Sara tomorrow at 3 PM {local} time.",
        failure_summary="The agent booked 15:00 UTC instead of 10:00 UTC.",
        steps=[
            Step(id=1, type="plan", content="Create a calendar event for tomorrow at 15:00 for 30 minutes."),
            Step(id=2, type="tool_call", content="create_event(attendee='Sara', start='15:00', duration_min=30, timezone='UTC')"),
            Step(id=3, type="tool_result", content="Event created for 15:00 UTC."),
            Step(id=4, type="final_answer", content="Done! Meeting booked for 3 PM tomorrow."),
        ],
        world_facts="Karachi is UTC+5, so 3 PM local is 10:00 UTC. Use Asia/Karachi.",
        checker="check_meeting",
        true_root_step=2,
        true_failure_type="bad_tool_args",
    )
    from app.checkers import check_meeting

    return scenario, check_meeting


def generate_cases(n_per_type: int = 8) -> list[tuple[Scenario, object]]:
    rng = random.Random(7)
    cases: list[tuple[Scenario, object]] = []
    for i in range(n_per_type):
        cases.append(laptop_variant(i, rng))
        cases.append(refund_variant(i, rng))
        cases.append(meeting_variant(i, rng))
    return cases


def _metrics(rows: list[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"step_accuracy": 0.0, "failure_type_accuracy": 0.0, "replay_confirmed_rate": 0.0, "n": 0}
    step_ok = sum(1 for r in rows if r["pred_step"] == r["true_step"])
    type_ok = sum(1 for r in rows if r.get("pred_type") == r["true_type"])
    confirmed = sum(1 for r in rows if r.get("confirmed"))
    return {
        "step_accuracy": step_ok / n,
        "failure_type_accuracy": type_ok / n,
        "replay_confirmed_rate": confirmed / n,
        "n": n,
    }


def run_eval(llm: LLMClient, cases: list[tuple[Scenario, object]]) -> dict:
    baseline_rows = []
    staged_rows = []
    errors = 0
    for case, checker_fn in cases:
        try:
            base = single_pass_baseline(llm, case)
            baseline_rows.append(
                {
                    "id": case.id,
                    "true_step": case.true_root_step,
                    "true_type": case.true_failure_type,
                    "pred_step": base.step,
                    "pred_type": None,
                    "confirmed": False,
                }
            )
        except LLMError:
            errors += 1
        try:
            diag = run_pipeline(
                case, llm, enable_cross_examination=False, checker_fn=checker_fn
            )
            pred_step = diag.root_cause.step if diag.root_cause else None
            pred_type = diag.root_cause.failure_type if diag.root_cause else None
            staged_rows.append(
                {
                    "id": case.id,
                    "true_step": case.true_root_step,
                    "true_type": case.true_failure_type,
                    "pred_step": pred_step,
                    "pred_type": pred_type,
                    "confirmed": diag.root_cause is not None,
                }
            )
        except LLMError:
            errors += 1

    by_family = {}
    for family in ("laptop", "refund", "meeting"):
        b = [r for r in baseline_rows if r["id"].startswith(family)]
        s = [r for r in staged_rows if r["id"].startswith(family)]
        by_family[family] = {"baseline": _metrics(b), "staged_replay": _metrics(s)}

    return {
        "status": "ok",
        "synthetic": True,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "model": llm.model,
        "n": len(cases),
        "errors": errors,
        "limitations": [
            "Synthetic and small sample. Scenarios were authored with planted faults.",
            "LLM replay is a simplification of real agent re-execution.",
            "Results will not generalize without testing on public benchmarks such as Who&When.",
        ],
        "methods": {
            "single_pass_baseline": _metrics(baseline_rows),
            "staged_replay": _metrics(staged_rows),
        },
        "per_scenario": by_family,
    }


def main() -> None:
    llm = LLMClient()
    if not llm.available:
        print("LLM_API_KEY missing; cannot run live evaluation.")
        sys.exit(1)
    n_per = 8  # 24 total; scale toward 20–30 per type when the budget allows
    cases = generate_cases(n_per)
    print(f"Evaluating {len(cases)} variants...")
    results = run_eval(llm, cases)
    config.EVAL_RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.EVAL_RESULTS_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Wrote {config.EVAL_RESULTS_PATH}")


if __name__ == "__main__":
    main()
