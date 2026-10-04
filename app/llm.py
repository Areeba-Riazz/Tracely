"""OpenAI-compatible LLM client: JSON mode, one retry, 45s timeout."""

from __future__ import annotations

import json
import logging
import re
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel, ValidationError

from . import config

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMError(Exception):
    """Raised when the model cannot return valid JSON after retry."""


def _extract_json(text: str) -> str:
    stripped = text.strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", stripped)
    if fenced:
        return fenced.group(1).strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end != -1 and end > start:
        return stripped[start : end + 1]
    return stripped


class LLMClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else config.LLM_API_KEY
        self.base_url = base_url or config.LLM_BASE_URL
        self.model = model or config.LLM_MODEL
        self.timeout = timeout if timeout is not None else config.LLM_TIMEOUT_SECONDS
        self._client: OpenAI | None = None

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def _openai(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(
                api_key=self.api_key or "missing",
                base_url=self.base_url,
                timeout=self.timeout,
            )
        return self._client

    def complete(self, system: str, user: str) -> str:
        response = self._openai().chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        content = response.choices[0].message.content or ""
        return content

    def complete_json(self, system: str, user: str, schema: type[T]) -> T:
        """Call the model, parse JSON into `schema`, retry once on invalid JSON."""
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                raw = self.complete(system, user)
                payload = json.loads(_extract_json(raw))
                return schema.model_validate(payload)
            except (json.JSONDecodeError, ValidationError, LLMError) as exc:
                last_error = exc
                logger.warning("Invalid LLM JSON (attempt %s): %s", attempt + 1, exc)
        raise LLMError(f"Invalid JSON after retry: {last_error}") from last_error
