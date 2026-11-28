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
            out.append((self.base_url2, self.api_key2, self.model2))
        return out

    def masked_key(self) -> str:
        if not self.api_key:
            return "(unset)"
        return f"{self.api_key[:6]}…{self.api_key[-4:]} ({len(self.api_key)} chars)"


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
