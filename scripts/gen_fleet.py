"""Generate a seeded synthetic fleet of failed runs (40–50), including unresolved."""

from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402

CAUSES = [
    ("bad_tool_output", 12, True),
    ("bad_retrieval", 10, True),
    ("bad_tool_args", 8, True),
    ("wrong_plan", 6, True),
    ("misread_result", 4, True),
    ("unresolved", 6, False),
]

TEMPLATES = {
    "bad_tool_output": "Search ignored a price/filter constraint and returned an out-of-range item.",
    "bad_retrieval": "An archived policy document was retrieved instead of the current one.",
    "bad_tool_args": "A tool was called with the wrong timezone or unit.",
    "wrong_plan": "The plan dropped a hard constraint before any tool was called.",
    "misread_result": "A later reasoning step ignored a correct tool result.",
    "unresolved": "Replay rejected every candidate; cause left unverified.",
}


def main() -> None:
    rng = random.Random(42)
    runs = []
    n = 1
    for cause, count, verified in CAUSES:
        for _ in range(count):
            runs.append(
                {
                    "id": f"run_{n:03d}",
                    "synthetic": True,
                    "verified": verified,
                    "cause": "unresolved" if not verified else cause,
                    "task": rng.choice(
                        [
                            "Find the cheapest laptop under a budget.",
                            "Check refund eligibility for a recent purchase.",
                            "Schedule a meeting in the user's timezone.",
                            "Book the cheapest flight under a cap.",
                            "Answer from the current policy only.",
                        ]
                    ),
                    "failure_summary": TEMPLATES[cause],
                    "root_step": None if not verified else rng.randint(1, 4),
                }
            )
            n += 1
    rng.shuffle(runs)
    for i, run in enumerate(runs, start=1):
        run["id"] = f"run_{i:03d}"

    payload = {
        "synthetic": True,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "seed": 42,
        "runs": runs,
    }
    config.FLEET_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.FLEET_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {len(runs)} runs to {config.FLEET_PATH}")


if __name__ == "__main__":
    main()
