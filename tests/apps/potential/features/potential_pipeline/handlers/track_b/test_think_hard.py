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
        r"_with_think_hard\(\s*prompt,\s*has_file=bool\(msg\.photo or "
        r"msg\.document\)\s*\)",
        src,
    )
