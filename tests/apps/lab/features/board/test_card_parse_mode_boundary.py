"""Drift-lock: the lab parse_mode boundary (item 14, fix-2a §4.14 / plan T2).

Exactly TWO classes of lab group text:
- CARD renders (caption + keyboard) → HTML, via `card_ops.py`'s single
  `_CARD_PARSE_MODE`; the caption escapes every embedded free field.
- PLAIN operator / verdict / ladder / dialog text → `parse_mode=None`.

A card site that forgets HTML renders raw `<b>`; a plain site that switches to
HTML throws "can't parse entities" on an unescaped `<`/`&`. This source-grep
freezes both halves so neither can silently regress.
"""

from __future__ import annotations

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[5]


def _src(rel: str) -> str:
    return (_ROOT / rel).read_text(encoding="utf-8")


def test_card_ops_is_html_never_none() -> None:
    src = _src("apps/lab/features/board/card_ops.py")
    # both the post (send_photo) and the edit (edit_message_caption) carry HTML
    assert src.count("parse_mode=_CARD_PARSE_MODE") == 2
    assert '_CARD_PARSE_MODE = "HTML"' in src
    # no card send/edit may fall back to plain
    assert "parse_mode=None" not in src


def test_plain_sites_stay_none() -> None:
    # The seven operator/verdict/ladder/dialog sends that must NOT become HTML.
    # Each anchor pins the specific call so a future edit that flips it to HTML
    # (or routes it through the card helper) trips this lock.
    plain = {
        # board_service._post — 0 since fix-2 F2-45: every LabDispatcher.deliver
        # caller now composes relayed speech (🔬/👩‍💼 + bold name), so the text
        # send carries HTML like the card sites.
        "apps/lab/services/board_service.py": 0,
        # board/handlers.on_premature_file — "not arrived yet" reply
        "apps/lab/features/board/handlers.py": 1,
        # board/intake_batch — 0 since f8c row 24: the collector posts nothing
        # (the outcome reply moved to the intake service)
        "apps/lab/features/board/intake_batch.py": 0,
        # dialog/handlers — 0 since fix-2 F2-45: the girl-less doctor-group relay
        # post now carries composed speech, so it declares HTML.
        "apps/lab/features/dialog/handlers.py": 0,
        # lab_intake_service — the single _post_outcome_reply post (f8c row 24;
        # the ladder anchor / _park_unexpected edit / _edit are gone)
        "apps/lab/services/lab_intake_service.py": 1,
    }
    for rel, expected in plain.items():
        assert _src(rel).count("parse_mode=None") == expected, rel
