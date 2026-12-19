"""Thin Claude API wrapper: JSON out, Pydantic-validated, retried, never raises."""
from __future__ import annotations

import json
import logging
import os
import time
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
DEFAULT_MODEL = "claude-sonnet-5-5"


def extract_json(text: str) -> dict:
    """Pull the first JSON object out of model text (tolerates code fences)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found")
    return json.loads(text[start : end + 1])


class LLM:
    """Calls Claude and returns a validated model, or None after all retries fail."""

    def __init__(self, api_key: str, model: str | None = None, retries: int = 2,
                 timeout: float = 20.0) -> None:
        self._client = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=0)
        self.model = model or os.environ.get("FOCUSPILOT_MODEL", DEFAULT_MODEL)
        self.retries = retries

    def ask(self, system: str, prompt: str, schema: type[T]) -> T | None:
        """Return ``schema`` parsed from a JSON reply; None on timeout, rate limit or bad JSON."""
        for attempt in range(self.retries + 1):
            try:
                msg = self._client.messages.create(
                    model=self.model, max_tokens=900, system=system,
                    messages=[{"role": "user", "content": prompt}])
                text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
                return schema.model_validate(extract_json(text))
            except (anthropic.APIError, ValidationError, ValueError) as exc:
                log.warning("LLM attempt %d failed: %s", attempt + 1, type(exc).__name__)
                if attempt < self.retries:
                    time.sleep(0.5 * (attempt + 1))
        return None


def make_llm(api_key: str | None) -> LLM | None:
    """Build an LLM client, or None when no key is configured."""
    return LLM(api_key.strip()) if api_key and api_key.strip() else None
