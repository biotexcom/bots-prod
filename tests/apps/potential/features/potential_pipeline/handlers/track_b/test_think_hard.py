"""#4: adaptive-thinking steering — CODE appends ONE constant line on the turn
that CARRIES a file (deliberately NOT the sticky last_file_id, which stays set
for the rest of the dialog and would escalate every later turn)."""

import re
from pathlib import Path

from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (  # noqa: E501
    THINK_HARD_LINE,
    _with_think_hard,
)


def test_file_turn_gets_the_line() -> None:
    out = _with_think_hard("ROLE: producer\nINPUT: [файл получен]", has_file=True)
    assert out.endswith("\n" + THINK_HARD_LINE)


def test_text_turn_stays_untouched() -> None:
    prompt = "INPUT: привет"
    assert _with_think_hard(prompt, has_file=False) == prompt


def test_handler_routes_through_the_helper() -> None:
    # drift-lock (testing.md §27 style): the dialog handler must call the
    # helper with the THIS-turn file flag, not last_file_id.
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/"
        "producer_dialog.py"
    ).read_text()
    assert re.search(
        r"_with_think_hard\(\s*\n?\s*prompt,\s*has_file=bool\(\s*\n?\s*"
        r"msg\.photo or msg\.document or msg\.video\s*\n?\s*\)",
        src,
    )


def test_the_heavy_turn_line_no_longer_asks_for_an_authenticity_check() -> None:
    # owner 2026-07-31: the brain stops judging documents. The heavy-turn nudge
    # points at the identity ladder, which is what the turn actually walks.
    low = THINK_HARD_LINE.lower()
    assert "authenticity" not in low
    assert "identity ladder" in low
