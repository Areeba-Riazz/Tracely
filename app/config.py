"""Environment and product constants."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

PRODUCT_NAME = os.getenv("PRODUCT_NAME", "Tracely")
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-20b")
ENABLE_CROSS_EXAMINATION = os.getenv("ENABLE_CROSS_EXAMINATION", "false").lower() in {
    "1",
    "true",
    "yes",
}
RATE_LIMIT_PER_HOUR = int(os.getenv("RATE_LIMIT_PER_HOUR", "10"))
LLM_TIMEOUT_SECONDS = 45
MAX_BODY_BYTES = 50 * 1024

DATA_DIR = ROOT / "data"
SCENARIOS_DIR = DATA_DIR / "scenarios"
CACHE_DIR = DATA_DIR / "cache"
FLEET_PATH = DATA_DIR / "fleet" / "fleet.json"
EVAL_RESULTS_PATH = DATA_DIR / "eval" / "results.json"


def llm_configured() -> bool:
    """True when a non-empty API key is present (Ollama may use a dummy key)."""
    return bool(LLM_API_KEY)
