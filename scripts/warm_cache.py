"""Run live diagnosis once per sample scenario and store results for fallback."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.cache import save_cached  # noqa: E402
from app.engine import diagnose, list_scenarios  # noqa: E402

logging.basicConfig(level=logging.INFO)


def main() -> None:
    for scenario in list_scenarios():
        print(f"Warming cache for {scenario.id}...")
        result = diagnose(scenario.id, mode="live")
        path = save_cached(result)
        print(f"  mode={result.mode} root={result.root_cause.step if result.root_cause else None} -> {path}")


if __name__ == "__main__":
    main()
