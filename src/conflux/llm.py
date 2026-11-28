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


# Gemini flash-lite list prices, USD per million tokens. Only used to keep a
# human eyeball on spend; the provider bill remains the source of truth.
PRICE_IN = 0.30 / 1_000_000
PRICE_OUT = 2.50 / 1_000_000
SPEND_FILE = LLM_CACHE.parent / "llm_spend.json"
BUDGET_USD = float(__import__("os").getenv("LLM_BUDGET_USD", "0.40"))


def _load_spend() -> dict:
    try:
        return json.loads(SPEND_FILE.read_text())
    except Exception:                                  # noqa: BLE001
        return {"usd": 0.0, "calls": 0, "tokens_in": 0, "tokens_out": 0}


def _save_spend(s: dict) -> None:
    try:
        SPEND_FILE.write_text(json.dumps(s, indent=1))
    except OSError:
        pass


def spend() -> dict:
    s = _load_spend()
    s["remaining_usd"] = round(max(0.0, BUDGET_USD - s["usd"]), 4)
    s["budget_usd"] = BUDGET_USD
    return s


class Client:
    def __init__(self, cache_path: Path = LLM_CACHE) -> None:
        self.cache_path = cache_path
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._cache: dict[str, dict] = {}
        self._calls = 0
        self._hits = 0
        self.last_used = ""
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

        key = self._key("|".join(m for _u, _k, m in LLM.attempts()), system, user)
        if key in self._cache:
            self._hits += 1
            self.last_used = self.last_used or "cache"
            return self._cache[key]

        # hard stop before we burn credit on a loop
        state = _load_spend()
        if state["usd"] >= BUDGET_USD:
            raise LLMUnavailable(
                f"model budget reached (${state['usd']:.2f} of ${BUDGET_USD:.2f}). "
                f"Raise LLM_BUDGET_USD or set OFFLINE=1.")

        from openai import OpenAI

        last_error: Exception | None = None
        for base_url, api_key, model in LLM.attempts():
            try:
                client = OpenAI(base_url=base_url, api_key=api_key,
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
                usage = getattr(resp, "usage", None)
                tin = getattr(usage, "prompt_tokens", 0) or (len(system) + len(user)) // 4
                tout = getattr(usage, "completion_tokens", 0) or len(text) // 4
                state["usd"] = round(state["usd"] + tin * PRICE_IN + tout * PRICE_OUT, 6)
                state["calls"] += 1
                state["tokens_in"] += tin
                state["tokens_out"] += tout
                _save_spend(state)
                self.last_used = f"{model} @ {base_url}"
                return value
            except Exception as exc:               # noqa: BLE001 - try the next model / provider
                last_error = exc
                continue
        raise LLMUnavailable(f"all models failed: {last_error}") from last_error

    # ── telemetry for the bench ──────────────────────────────────────────
    def stats(self) -> dict:
        return {"calls": self._calls, "cache_hits": self._hits,
                "cached_entries": len(self._cache),
                "model": LLM.attempts()[0][2] if LLM.usable else "(offline)",
                "last_used": self.last_used,
                "providers": LLM.describe(),
                "key": LLM.masked_key()}


CLIENT = Client()
