"""Drift-lock: webapp country lists must equal Python SUPPORTED_COUNTRIES.

JS cannot import Python, so the 7-country set is duplicated in
webapp/src/i18n.js (COUNTRY_CODES) and webapp/src/phone-validation.js
(PHONE_LENGTHS). This test fails if either diverges from the single Python
source, so the bot, server and form can never disagree on what is dialable.
"""

from __future__ import annotations

import re
from pathlib import Path

from libs.common.phone import SUPPORTED_COUNTRIES

_ROOT = Path(__file__).resolve().parents[3]


def _slice(text: str, marker: str) -> str:
    start = text.index(marker)
    return text[start : text.index("];", start)]


def test_i18n_country_codes_match() -> None:
    js = (_ROOT / "webapp/src/i18n.js").read_text(encoding="utf-8")
    codes = set(re.findall(r'code:\s*"([A-Z]{2})"', _slice(js, "COUNTRY_CODES")))
    assert codes == set(SUPPORTED_COUNTRIES)


def test_phone_lengths_keys_match() -> None:
    js = (_ROOT / "webapp/src/phone-validation.js").read_text(encoding="utf-8")
    keys = set(re.findall(r"^\s*([A-Z]{2}):\s*\d+", _slice(js, "PHONE_LENGTHS"), re.M))
    assert keys == set(SUPPORTED_COUNTRIES)
