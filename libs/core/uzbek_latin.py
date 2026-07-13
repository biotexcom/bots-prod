"""Deterministic Uzbek Latin-script guard (design §4.23-H item 8).

A brain writes its Uzbek line with a Cyrillic slip ≈1 run in 3 (measured live
on the ф1а belt — on the ф1-after baseline exactly as on the rewritten brains),
and prompt wording that names the failing case verbatim does not stop it. The
brain shapes what the model TRIES; the guarantee lives here: a pure
character-level transliteration at the seams where Uzbek text is stored or
shown to a person. NO I/O, no model — same authority split as `slotting.py`.

In `libs/` because two projects hold such a seam (`apps/lab` stores the
operator's `seen_description`; `libs/flows/brain_dialog` sends the dialog's
Uzbek body/toast to the lab's screen) — a `libs/` → `apps/` import is
forbidden, so the shared home is the only way to have one guard.
`guard_uzbek_latin` is the seam callers use: it transliterates AND says so.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import structlog

logger = structlog.get_logger(__name__)

# Uzbek Cyrillic → Uzbek Latin (1995 standard), lowercase; uppercase is derived.
# Russian-only letters (ы, щ, ц…) are included because the leaks copy printed
# Russian fragments («ОАК», «мМЕ/л») — the map must cover both alphabets.
# `Mapping`, not `dict`: mypy then refuses a write to the one table the whole
# guarantee rests on (a mutated entry would corrupt every stored line silently).
_MAP: Mapping[str, str] = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "е": "e",
    "ё": "yo",
    "ж": "j",
    "з": "z",
    "и": "i",
    "й": "y",
    "к": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "x",
    "ц": "ts",
    "ч": "ch",
    "ш": "sh",
    "щ": "sh",
    "ъ": "'",
    "ы": "i",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
    "ў": "o'",
    "қ": "q",
    "ғ": "g'",
    "ҳ": "h",
}

# Every codepoint Unicode calls Cyrillic — the six Cyrillic blocks plus four
# strays (two phonetic letters, two combining titlo halves). The promise is
# «zero Cyrillic», not «zero Cyrillic from the one block we thought of»: of the
# 507 Cyrillic codepoints, U+0400–04FF alone catches 256 and leaks the other
# 251 (measured, Post-work property test — it generates from `unicodedata`).
_CYRILLIC_RANGES: tuple[tuple[int, int], ...] = (
    (0x0400, 0x04FF),  # Cyrillic
    (0x0500, 0x052F),  # Cyrillic Supplement
    (0x1C80, 0x1C8F),  # Cyrillic Extended-C
    (0x1D2B, 0x1D2B),  # CYRILLIC LETTER SMALL CAPITAL EL
    (0x1D78, 0x1D78),  # MODIFIER LETTER CYRILLIC EN
    (0x2DE0, 0x2DFF),  # Cyrillic Extended-A
    (0xA640, 0xA69F),  # Cyrillic Extended-B
    (0xFE2E, 0xFE2F),  # COMBINING CYRILLIC TITLO halves
    (0x1E030, 0x1E08F),  # Cyrillic Extended-D
)


def _is_cyrillic(ch: str) -> bool:
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in _CYRILLIC_RANGES)


def contains_cyrillic(text: str) -> bool:
    """True when any character belongs to the Cyrillic script."""
    return any(_is_cyrillic(ch) for ch in text)


def unmapped_cyrillic(text: str) -> str:
    """The Cyrillic characters this guard would DROP rather than transliterate.

    `latinize_uzbek` is total: a Cyrillic codepoint outside both alphabets is
    deleted so the result can carry zero Cyrillic. Deleting a character is the
    one lossy thing the guard does, so the caller must be able to say it out
    loud (`record()` logs it at WARNING) instead of it looking like a clean
    transliteration. Empty string = nothing was lost.
    """
    return "".join(ch for ch in text if _is_cyrillic(ch) and ch.lower() not in _MAP)


def _upper(latin: str, nxt: str) -> str:
    # «ШИФОКОР» → SHIFOKOR (the neighbour is uppercase too), «Шифокор» → Sh.
    # `str.isupper()` is script-agnostic — it answers for «И» as for «I».
    return latin.upper() if nxt.isupper() else latin.capitalize()


def latinize_uzbek(text: str) -> str:
    """Replace every Cyrillic character with its Uzbek-Latin form.

    Character-level and total: a mapped letter transliterates, an unmapped
    Cyrillic codepoint (never seen in practice) is dropped — the result
    carries zero Cyrillic, whatever came in. Latin text passes unchanged.
    """
    if not contains_cyrillic(text):
        return text
    out: list[str] = []
    for i, ch in enumerate(text):
        if not _is_cyrillic(ch):
            out.append(ch)
            continue
        latin = _MAP.get(ch.lower())
        if latin is None:
            continue  # outside both alphabets — drop, the contract is absolute
        if ch.isupper() and latin:
            nxt = text[i + 1 : i + 2] or " "  # past the end → the slice is ""
            latin = _upper(latin, nxt)
        out.append(latin)
    return "".join(out)


def guard_uzbek_latin(text: str, **log_fields: Any) -> str:
    """Latinize an Uzbek line on its way to storage or to a person, and SAY so.

    The seam every caller wants: silent on clean input (so the event's rate is
    the brain's leak rate, not a call counter), one INFO when it corrects a
    real leak, and one WARNING first when it had to DELETE an unmapped codepoint
    — the guard's only lossy path, which mangles a word and must never look like
    a clean transliteration in the log.

    Callers pass their own correlation fields (`send_id`/`file_id`, or the
    dialog's `field`) as `log_fields`.
    """
    if not contains_cyrillic(text):
        return text
    clean = latinize_uzbek(text)
    if dropped := unmapped_cyrillic(text):
        logger.warning(
            "uzbek_latin_guard_dropped_char",
            dropped=dropped,
            original=text,
            latinized=clean,
            **log_fields,
        )
    logger.info("uzbek_latin_guard_fired", original=text, latinized=clean, **log_fields)
    return clean
