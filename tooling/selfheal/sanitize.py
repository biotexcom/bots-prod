"""Text hygiene at the selfheal DB-write choke point (design D29-C2).

- strip_invisible: removes invisible/trick Unicode (category Cf/Co, and Cc
  except tab/newline/CR) — the poisoned-text / invisible-payload defense.
- redact_secrets: exact local .env/.env.test values (len >= 8) + common
  token shapes -> [REDACTED]. Only a MISSING env file is skipped silently;
  any other read fault (permissions, disk) raises — a quietly degraded
  secret filter is worse than a loud crash at this choke point.
- redact_phones: international +NN... numbers and bare 998-prefixed UZ
  numbers -> [PHONE]. KNOWN LIMIT: names/emails are not redacted; date-like
  digit runs are deliberately not matched; _ENV_FILES covers THIS checkout's
  .env/.env.test only — a worktree without .env redacts .env.test values
  only until the branch merges into the main checkout.
Every write path routes through sanitize_for_db (store.py enforces this).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

_ALLOWED_CC = frozenset("\t\n\r")
_REPO_ROOT = Path(__file__).resolve().parents[2]
_ENV_FILES: tuple[Path, ...] = (
    _REPO_ROOT / ".env",
    _REPO_ROOT / ".env.test",
)
_MIN_SECRET_LEN = 8

_TOKEN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"sk-ant-[A-Za-z0-9_-]{10,}"),
    re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),  # Telegram bot token
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bghp_[A-Za-z0-9]{36}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\b"),
)
_PHONE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?<![\w+])\+\d[\d\s()-]{7,17}\d(?!\d)"),
    re.compile(r"(?<!\d)998\d{9}(?!\d)"),
)


@dataclass(frozen=True, slots=True)
class InvisibleHit:
    """One invisible/trick codepoint found in a text, with its offset."""

    offset: int
    codepoint: str


def _is_invisible(ch: str) -> bool:
    if ch in _ALLOWED_CC:
        return False
    return unicodedata.category(ch) in ("Cf", "Co", "Cc")


def find_invisible(text: str) -> tuple[InvisibleHit, ...]:
    """Report every invisible/trick codepoint in the text."""
    return tuple(
        InvisibleHit(offset=i, codepoint=f"U+{ord(ch):04X}")
        for i, ch in enumerate(text)
        if _is_invisible(ch)
    )


def strip_invisible(text: str) -> str:
    """Drop every invisible/trick codepoint, keeping tab/newline/CR."""
    return "".join(ch for ch in text if not _is_invisible(ch))


def _env_values() -> frozenset[str]:
    values: set[str] = set()
    for path in _ENV_FILES:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            continue  # a worktree without .env — the documented normal case
        for line in lines:
            if "=" not in line or line.lstrip().startswith("#"):
                continue
            value = line.split("=", 1)[1].strip().strip("'\"")
            if len(value) >= _MIN_SECRET_LEN:
                values.add(value)
    return frozenset(values)


def redact_secrets(text: str) -> str:
    """Replace known local secrets and common token shapes with [REDACTED]."""
    for value in sorted(_env_values(), key=len, reverse=True):
        text = text.replace(value, "[REDACTED]")
    for pattern in _TOKEN_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text


def redact_phones(text: str) -> str:
    """Replace international and bare UZ phone numbers with [PHONE]."""
    for pattern in _PHONE_PATTERNS:
        text = pattern.sub("[PHONE]", text)
    return text


def sanitize_for_db(text: str) -> str:
    """The choke-point transform: strip invisibles, then redact secrets/PII."""
    return redact_phones(redact_secrets(strip_invisible(text)))
