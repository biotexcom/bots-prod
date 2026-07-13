"""Deterministic Uzbek Latin-script guard (design §4.23-H item 8).

The lab-operator brain writes its Uzbek line with a Cyrillic slip ≈1 run in 3
(measured live on the ф1а belt — on the ф1-after baseline exactly as on the
rewritten brains), and prompt wording that names the failing case verbatim
does not stop it. The brain shapes what the model TRIES; the guarantee lives
here: a pure character-level transliteration at the one seam every stored
operator line passes through. NO I/O, no model — same authority split as
`slotting.py`.
"""

from __future__ import annotations

# Uzbek Cyrillic → Uzbek Latin (1995 standard), lowercase; uppercase is derived.
# Russian-only letters (ы, щ, ц…) are included because the leaks copy printed
# Russian fragments («ОАК», «мМЕ/л») — the map must cover both alphabets.
_MAP: dict[str, str] = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh",
    "ъ": "'", "ы": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h",
}

_CYRILLIC_LO = "Ѐ"  # Ѐ
_CYRILLIC_HI = "ӿ"  # ӿ


def contains_cyrillic(text: str) -> bool:
    """True when any character falls in the Cyrillic block U+0400–U+04FF."""
    return any(_CYRILLIC_LO <= ch <= _CYRILLIC_HI for ch in text)


def _upper(latin: str, nxt: str) -> str:
    # «ШИФОКОР» → SHIFOKOR (the neighbour is uppercase too), «Шифокор» → Sh.
    return latin.upper() if nxt.isupper() or _is_cyr_upper(nxt) else latin.capitalize()


def _is_cyr_upper(ch: str) -> bool:
    return _CYRILLIC_LO <= ch <= _CYRILLIC_HI and ch.isupper()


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
        if not (_CYRILLIC_LO <= ch <= _CYRILLIC_HI):
            out.append(ch)
            continue
        latin = _MAP.get(ch.lower())
        if latin is None:
            continue  # outside both alphabets — drop, the contract is absolute
        if ch.isupper() and latin:
            nxt = text[i + 1] if i + 1 < len(text) else " "
            latin = _upper(latin, nxt)
        out.append(latin)
    return "".join(out)
