"""One model client. Retries across models, caches every reply, never logs the key.

The rest of the codebase talks to `LLM.complete_json()` and nothing else, so
swapping provider or going fully offline is a config change.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from .config import LLM, LLM_CACHE


class LLMUnavailable(RuntimeError):
    """Raised when the model cannot be reached — callers must have a fallback."""


class Client:
    def __init__(self, cache_path: Path = LLM_CACHE) -> None:
        self.cache_path = cache_path
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._cache: dict[str, dict] = {}
        self._calls = 0
        self._hits = 0
        self._load()

    # ── cache ────────────────────────────────────────────────────────────
    def _load(self) -> None:
        if not self.cache_path.exists():
            return
        for line in self.cache_path.read_text().splitlines():
            try:
                row = json.loads(line)
                self._cache[row["key"]] = row["value"]
            except (ValueError, KeyError):
                continue

    def _key(self, model: str, system: str, user: str) -> str:
        raw = f"{model}\x00{system}\x00{user}".encode()
        return hashlib.sha256(raw).hexdigest()

    def _store(self, key: str, value: dict) -> None:
        self._cache[key] = value
        with self.cache_path.open("a") as fh:
            fh.write(json.dumps({"key": key, "value": value}) + "\n")

    # ── transport ────────────────────────────────────────────────────────
    def complete_json(self, system: str, user: str,
                      temperature: float = 0.0) -> dict:
        """Return a parsed JSON object. Raises LLMUnavailable on total failure."""
        if not LLM.usable:
            raise LLMUnavailable("LLM disabled or not configured (OFFLINE=1?)")

        key = self._key(LLM.model, system, user)
        if key in self._cache:
            self._hits += 1
            return self._cache[key]

        from openai import OpenAI

        last_error: Exception | None = None
        for model in (LLM.model, *LLM.fallbacks):
            try:
                client = OpenAI(base_url=LLM.base_url, api_key=LLM.api_key,
                                timeout=LLM.timeout, max_retries=0)
                self._calls += 1
                resp = client.chat.completions.create(
                    model=model, temperature=temperature,
                    max_tokens=LLM.max_tokens,
                    response_format={"type": "json_object"},
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": user}],
                )
                text = resp.choices[0].message.content or "{}"
                value = json.loads(text)
                self._store(key, value)
                return value
            except Exception as exc:               # noqa: BLE001 - try the next model
                last_error = exc
                continue
        raise LLMUnavailable(f"all models failed: {last_error}") from last_error

    # ── telemetry for the bench ──────────────────────────────────────────
    def stats(self) -> dict:
        return {"calls": self._calls, "cache_hits": self._hits,
                "cached_entries": len(self._cache),
                "model": LLM.model if LLM.usable else "(offline)",
                "key": LLM.masked_key()}


CLIENT = Client()
