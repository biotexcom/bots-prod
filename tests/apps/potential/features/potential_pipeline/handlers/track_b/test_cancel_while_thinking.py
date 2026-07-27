"""F2-39: ◀ during «мозг думает» is a real cancel, never «Сессия истекла».

Live defect (log 2026-07-22 11:23): the kill middleware stopped the model
correctly, but NO cancel handler claimed the click — every cancel handler is
state-filtered (§34) and none listed `normalizing`, so the click fell through to
the stale-flow catch-all and told the manager his LIVE dialog had expired.

Two halves, because one alone can go green with the bug present. This module
holds the REGISTRATION half (a source-grep, testing.md §27); the BODY half —
running the real handler from `normalizing` — lives in `test_producer_dialog.py`,
which owns the dishka container fixture the injected handler needs.
"""

from __future__ import annotations

import pathlib
import re

_SRC = pathlib.Path(
    "apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py"
)

# The CANCEL registration, with its adjacent StateFilter (handlers-potential.md
# §34). A source-grep, never aiogram introspection (testing.md §27).
_CANCEL_REGISTRATION = re.compile(
    r"StateFilter\((?P<states>[^)]*)\)\s*,\s*"
    r"FlowStepCb\.filter\(F\.step == FlowStepAction\.CANCEL\)",
    re.DOTALL,
)


def test_the_cancel_registration_accepts_the_thinking_state() -> None:
    match = _CANCEL_REGISTRATION.search(_SRC.read_text(encoding="utf-8"))
    assert match is not None, "producer_dialog lost its filtered CANCEL registration"
    states = match.group("states")
    assert "BrainDialogSG.in_dialog" in states
    assert "BrainDialogSG.normalizing" in states, (
        "a ◀ pressed while the brain thinks would fall through to the stale-flow "
        "catch-all and lie about the session having expired (F2-39)"
    )
