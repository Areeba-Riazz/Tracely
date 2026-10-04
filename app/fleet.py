"""Group synthetic fleet runs by verified cause, plus an unresolved bucket."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from . import config

CAUSE_FIX = {
    "bad_tool_output": "Harden tool contracts: reject results that violate the caller's filters.",
    "bad_retrieval": "Prefer current documents; never silently retrieve archived policies.",
    "bad_tool_args": "Validate timezone and unit arguments against the user request before calling tools.",
    "wrong_plan": "Check the plan against explicit constraints before the first tool call.",
    "wrong_tool": "Route to the tool that matches the task, not the first available tool.",
    "misread_result": "Quote tool outputs before deciding; do not ignore numeric constraints.",
    "ignored_instruction": "Treat hard constraints (budget, policy, timezone) as blocking checks.",
    "hallucination": "Do not invent catalog items or policy clauses that are not in the trace.",
}


def load_fleet(path: Path | None = None) -> dict:
    fleet_path = path or config.FLEET_PATH
    if not fleet_path.exists():
        return {"synthetic": True, "generated_at": None, "runs": []}
    return json.loads(fleet_path.read_text(encoding="utf-8"))


def summarize(path: Path | None = None) -> dict:
    data = load_fleet(path)
    runs = data.get("runs", [])
    verified_counts: dict[str, int] = defaultdict(int)
    unresolved = 0
    for run in runs:
        if run.get("verified"):
            verified_counts[run.get("cause", "unknown")] += 1
        else:
            unresolved += 1
    groups = [
        {
            "cause": cause,
            "count": count,
            "verified": True,
        }
        for cause, count in sorted(verified_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    groups.append({"cause": "unresolved", "count": unresolved, "verified": False})
    top_cause = groups[0]["cause"] if verified_counts else None
    top_count = verified_counts.get(top_cause, 0) if top_cause else 0
    return {
        "synthetic": True,
        "note": "Synthetic data generated to show the grouping view. Real deployments would ingest real traces.",
        "total": len(runs),
        "verified": sum(verified_counts.values()),
        "unresolved": unresolved,
        "groups": groups,
        "top_fix": {
            "cause": top_cause,
            "count": top_count,
            "suggestion": CAUSE_FIX.get(top_cause or "", "No verified causes yet."),
        },
    }


def runs_for_cause(cause: str, path: Path | None = None) -> list[dict]:
    runs = load_fleet(path).get("runs", [])
    if cause == "unresolved":
        return [r for r in runs if not r.get("verified")]
    return [r for r in runs if r.get("verified") and r.get("cause") == cause]
