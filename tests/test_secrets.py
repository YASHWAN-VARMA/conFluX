"""The API key must never enter the repository.

This is a real guard, not a formality: a leaked key in a public hackathon repo
is the single most expensive mistake available in this project.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".venv", "__pycache__", ".git", ".cache", "data", "node_modules"}
KEY_PATTERNS = [
    re.compile(r"AQ\.[A-Za-z0-9_\-]{20,}"),          # Google AI Studio key format
    re.compile(r"gsk_[A-Za-z0-9]{20,}"),             # Groq
    re.compile(r"sk-or-v1-[A-Za-z0-9]{20,}"),        # OpenRouter
    re.compile(r"AIza[A-Za-z0-9_\-]{30,}"),          # legacy Google
]


def _files() -> list[Path]:
    out = []
    for p in ROOT.rglob("*"):
        if p.is_file() and not any(part in SKIP_DIRS for part in p.parts):
            if p.stat().st_size < 2_000_000:
                out.append(p)
    return out


def test_no_key_shaped_string_outside_dotenv():
    offenders = []
    for path in _files():
        if path.name == ".env":
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        for rx in KEY_PATTERNS:
            if rx.search(text):
                offenders.append(str(path.relative_to(ROOT)))
    assert not offenders, f"possible credential in: {offenders}"


def test_dotenv_is_gitignored():
    ignored = (ROOT / ".gitignore").read_text().splitlines()
    assert ".env" in [line.strip() for line in ignored]


def test_dotenv_permissions_are_private():
    env = ROOT / ".env"
    if not env.exists():
        return
    assert oct(env.stat().st_mode)[-3:] == "600", "chmod 600 .env"
