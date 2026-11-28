"""Configuration. Everything comes from the environment; nothing is hard-coded.

The API key is read once, never printed, never written to disk by this module.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORPUS_XLSX = ROOT / "corpus" / "PS01_Missing_Context.xlsx"
DB_PATH = Path(os.getenv("DB_PATH", ROOT / "data" / "corpus.db"))
LLM_CACHE = Path(os.getenv("LLM_CACHE", ROOT / "data" / "llm_cache.jsonl"))
KEYS_PATH = ROOT / "bench" / "keys.json"


def _load_dotenv() -> None:
    """Minimal .env loader — avoids a dependency and keeps the key in one place."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


@dataclass(frozen=True)
class LLMConfig:
    base_url: str = field(default_factory=lambda: os.getenv("LLM_BASE_URL", ""))
    api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY")
                         or os.getenv("LLM_API_KEY", ""))
    model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", ""))
    fallbacks: tuple[str, ...] = field(default_factory=lambda: tuple(
        m.strip() for m in os.getenv("LLM_FALLBACK_MODELS", "").split(",") if m.strip()))
    # Optional second provider (e.g. Groq). Tried only after every primary model fails.
    base_url2: str = field(default_factory=lambda: os.getenv("LLM2_BASE_URL", ""))
    api_key2: str = field(default_factory=lambda: os.getenv("LLM2_API_KEY", ""))
    model2: str = field(default_factory=lambda: os.getenv("LLM2_MODEL", ""))
    # A provider retires models (Groq dropped llama-3.3 mid-event), so the backup
    # gets its own fallback list rather than a single hard-coded model.
    fallbacks2: tuple[str, ...] = field(default_factory=lambda: tuple(
        m.strip() for m in os.getenv("LLM2_FALLBACK_MODELS", "").split(",") if m.strip()))
    offline: bool = field(default_factory=lambda: os.getenv("OFFLINE", "0") == "1")
    timeout: float = field(default_factory=lambda: float(os.getenv("LLM_TIMEOUT", "45")))
    max_tokens: int = field(default_factory=lambda: int(os.getenv("LLM_MAX_TOKENS", "500")))

    @property
    def primary_ok(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    @property
    def backup_ok(self) -> bool:
        return bool(self.base_url2 and self.api_key2 and self.model2)

    @property
    def usable(self) -> bool:
        return (self.primary_ok or self.backup_ok) and not self.offline

    def attempts(self) -> list[tuple[str, str, str]]:
        """(base_url, api_key, model) in the order they are tried."""
        out: list[tuple[str, str, str]] = []
        if self.primary_ok:
            out += [(self.base_url, self.api_key, m) for m in (self.model, *self.fallbacks)]
        if self.backup_ok:
            out += [(self.base_url2, self.api_key2, m)
                    for m in (self.model2, *self.fallbacks2)]
        return out

    def masked_key(self) -> str:
        return self._mask(self.api_key)

    def masked_key2(self) -> str:
        return self._mask(self.api_key2)

    @staticmethod
    def _mask(key: str) -> str:
        if not key:
            return "(unset)"
        return f"{key[:6]}…{key[-4:]} ({len(key)} chars)"

    def describe(self) -> list[dict[str, str]]:
        """Every provider and model in the order it would be tried."""
        out: list[dict[str, str]] = []
        if self.primary_ok:
            out.append({"name": "primary", "base_url": self.base_url,
                        "key": self.masked_key(), "models": ", ".join(
                            (self.model, *self.fallbacks))})
        if self.backup_ok:
            out.append({"name": "secondary", "base_url": self.base_url2,
                        "key": self.masked_key2(), "models": ", ".join(
                            (self.model2, *self.fallbacks2))})
        return out


LLM = LLMConfig()

# ── access model, straight from the workbook's Access_Rules sheet ────────────
# External → (none), Staff → Internal, Manager → Internal + Restricted
VISIBILITY_RANK = {"Internal": 1, "Restricted": 2}
ROLE_ALLOWED: dict[str, set[str]] = {
    "External": set(),
    "Staff": {"Internal"},
    "Manager": {"Internal", "Restricted"},
}

# ── authority model ─────────────────────────────────────────────────────────
# Approved is a decision. Reference defers to the approved record. Draft is a
# proposal. Unapproved was explicitly rejected. Chatter is unratified talk.
AUTHORITY = {
    "Approved": 5,
    "Ratified": 4,      # meeting minutes that confirm a decision
    "Reference": 3,
    "Draft": 2,
    "Unapproved": 1,
    "Chatter": 0,
}

# Records that can never be the source of an answer on their own.
NON_ANSWERING = {"Unapproved", "Chatter", "Draft"}
