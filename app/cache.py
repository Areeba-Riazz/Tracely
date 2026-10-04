"""Read and write cached Diagnosis JSON for fallback mode."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from . import config
from .schemas import Diagnosis

logger = logging.getLogger(__name__)


def cache_path(scenario_id: str, directory: Path | None = None) -> Path:
    root = directory or config.CACHE_DIR
    return root / f"{scenario_id}.json"


def load_cached(scenario_id: str, directory: Path | None = None) -> Diagnosis | None:
    path = cache_path(scenario_id, directory)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        diagnosis = Diagnosis.model_validate(data)
        return diagnosis.model_copy(update={"mode": "cached"})
    except Exception as exc:
        logger.warning("Failed to load cache for %s: %s", scenario_id, exc)
        return None


def save_cached(diagnosis: Diagnosis, directory: Path | None = None) -> Path:
    path = cache_path(diagnosis.scenario_id, directory)
    path.parent.mkdir(parents=True, exist_ok=True)
    stored = diagnosis.model_copy(update={"mode": "cached"})
    path.write_text(stored.model_dump_json(indent=2), encoding="utf-8")
    return path
