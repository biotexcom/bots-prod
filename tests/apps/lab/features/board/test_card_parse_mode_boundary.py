"""Drift-lock: the lab parse_mode boundary (item 14, fix-2a §4.14 / plan T2;
F2-50 moved the verdict outcome reply from PLAIN to HTML).

Since queue №10 there are THREE classes, not two:
- the CARD, which carries NO parse_mode at all — it is a rich message and its
  formatting is the block tree (a bold node; an HTML tag would render literally);
- HTML (composed relayed speech and the F2-50 verdict outcome reply) — every
  embedded free field is escaped at its own boundary;
- PLAIN operator / ladder / dialog text → `parse_mode=None`.

A plain site that switches to HTML throws "can't parse entities" on an
unescaped `<`/`&`; a card site that grows a parse_mode is a caller bug the real
API rejects. This source-grep freezes all three so none can silently regress.
"""

from __future__ import annotations

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[5]


def _src(rel: str) -> str:
    return (_ROOT / rel).read_text(encoding="utf-8")


def test_the_card_carries_no_parse_mode_at_all() -> None:
    """queue №10 took the card OFF the HTML boundary entirely.

    It is a rich message now: Bot API 10.2 gives `sendRichMessage` no
    `parse_mode` at all, and formatting is the block tree — a bold node, never a
    `<b>` tag, which would render literally. So `card_ops` must mention neither
    the constant nor the argument. The escaping this lock used to protect is not
    needed either: a free field is a `text` value in the tree, not markup.

    The OTHER half of the boundary (`test_plain_sites_stay_none` below) is
    untouched — plain operator/ladder/dialog text still must not become HTML."""
    src = _src("apps/lab/features/board/card_ops.py")
    assert "_CARD_PARSE_MODE" not in src
    assert "parse_mode" not in src


def test_plain_sites_stay_none() -> None:
    # The seven operator/verdict/ladder/dialog sends that must NOT become HTML.
    # Each anchor pins the specific call so a future edit that flips it to HTML
    # (or routes it through the card helper) trips this lock.
    plain = {
        # board_service._post — 0 since fix-2 F2-45: every LabDispatcher.deliver
        # caller now composes relayed speech (🔬/👩‍💼 + bold name), so the text
        # send carries HTML like the card sites.
        "apps/lab/services/board_service.py": 0,
        # board/handlers — 0 since lab-one §4.5: the "not arrived yet" refusal
        # (the only plain send here) is gone; a pre-arrival file is captured
        # like any other and the operator answers in words.
        "apps/lab/features/board/handlers.py": 0,
        # board/intake_batch — 0 since f8c row 24: the collector posts nothing
        # (the outcome reply moved to the intake service)
        "apps/lab/features/board/intake_batch.py": 0,
        # dialog/handlers — 0 since fix-2 F2-45: the girl-less doctor-group relay
        # post now carries composed speech, so it declares HTML.
        "apps/lab/features/dialog/handlers.py": 0,
        # lab_intake_service — 0 since F2-50: the single _post_outcome_reply
        # post now carries HTML too (the status line's own <b>; every free
        # field — file_reply's seen_description/duplicate_of_name — is
        # escaped at its own boundary, same discipline as the card sites).
        "apps/lab/services/lab_intake_service.py": 0,
    }
    for rel, expected in plain.items():
        assert _src(rel).count("parse_mode=None") == expected, rel
