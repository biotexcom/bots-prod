"""Drift-lock: the custom-emoji era is gone; channel icons come from one place."""

from __future__ import annotations

import pathlib
import re

from tests.boundary_helpers import iter_repo_files

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_BANNED = re.compile(
    r"TELEGRAM_EMOJI_ID|WHATSAPP_EMOJI_ID|custom_emoji_tag|libs\.telegram\.custom_emoji"
)
# Raw 📱 must be gone from the channel marker/badge paths (NOT batch_list.py,
# where "📱 Введите номер телефона" is a legitimate phone-input prompt).
_MARKER_FILES = [
    "libs/templates/phone_block.py",
    "apps/potential/features/potential_pipeline/render/formatting.py",
    "apps/call_bot/features/trainee/render_batch.py",
]


def _prod_py() -> list[pathlib.Path]:
    return [p for p in iter_repo_files(suffix=".py") if "tests" not in p.parts]


def test_no_custom_emoji_symbols_in_production() -> None:
    offenders = [str(p) for p in _prod_py() if _BANNED.search(p.read_text())]
    assert offenders == [], f"custom-emoji symbols still referenced: {offenders}"


def test_no_raw_phone_emoji_in_marker_paths() -> None:
    for rel in _MARKER_FILES:
        text = (_ROOT / rel).read_text()
        assert "\U0001f4f1" not in text, f"raw 📱 in marker/badge path: {rel}"
