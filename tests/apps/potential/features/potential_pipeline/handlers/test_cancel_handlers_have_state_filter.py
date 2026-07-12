"""DL-S14-6: every CANCEL/CONFIRM handler must have an adjacent StateFilter.

Source-grep drift-lock — walks every ``*_flow.py`` (and ``*cancel*``,
``*reschedule*``, ``*_picker.py``) under the handlers tree.  For each
``FlowStepCb.filter(F.step == FlowStepAction.CANCEL)`` (or ``.CONFIRM``)
match the surrounding ``@…callback_query(`` decorator MUST also contain
``StateFilter``.

CONFIRM was added by the stale-flow-buttons-polish phase: the stale catch-all
(``stale_flow_button.py``) is only safe because every LIVE handler claims its
click first via a state filter — an unfiltered CONFIRM would both run stage-2
business logic from a dead flow AND mute the session-expired notice for that
shape.
"""

from __future__ import annotations

import pathlib
import re

_HANDLERS_ROOT = pathlib.Path(
    "apps/potential/features/potential_pipeline/handlers",
)

_DECORATOR_RE = re.compile(
    r"@\w+\.callback_query\((.*?)\)\s*\n",
    re.DOTALL,
)

_STEP_TOKENS = ("FlowStepAction.CANCEL", "FlowStepAction.CONFIRM")


def _flow_files() -> list[pathlib.Path]:
    globs = (
        "*_flow.py",
        "*cancel*.py",
        "*reschedule*.py",
        "*_picker.py",
        "*_submit.py",
        # 1c: the brain-dialog adapter matches none of the legacy suffixes;
        # its CANCEL/CONFIRM handlers carry StateFilter (handlers-potential.md §34).
        "producer_dialog.py",
    )
    seen: set[pathlib.Path] = set()
    result: list[pathlib.Path] = []
    for g in globs:
        for p in _HANDLERS_ROOT.rglob(g):
            if p not in seen and "__pycache__" not in str(p):
                seen.add(p)
                result.append(p)
    return sorted(result)


def test_every_cancel_and_confirm_handler_has_state_filter() -> None:
    failures: list[str] = []
    for path in _flow_files():
        text = path.read_text()
        if not any(token in text for token in _STEP_TOKENS):
            continue
        for m in _DECORATOR_RE.finditer(text):
            body = m.group(1)
            if (
                any(token in body for token in _STEP_TOKENS)
                and "StateFilter" not in body
            ):
                failures.append(f"{path}:{text[: m.start()].count(chr(10)) + 1}")
    assert not failures, "CANCEL/CONFIRM handlers missing StateFilter:\n" + "\n".join(
        failures
    )
