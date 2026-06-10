"""DL-S14-6: every CANCEL handler must have an adjacent StateFilter.

Source-grep drift-lock — walks every ``*_flow.py`` (and ``*cancel*``,
``*reschedule*``, ``*_picker.py``) under the handlers tree.  For each
``FlowStepCb.filter(F.step == FlowStepAction.CANCEL)`` match the
surrounding ``@…callback_query(`` decorator MUST also contain
``StateFilter``.
"""

from __future__ import annotations

import pathlib
import re

_HANDLERS_ROOT = pathlib.Path(
    "potential/features/potential_pipeline/handlers",
)

_DECORATOR_RE = re.compile(
    r"@\w+\.callback_query\((.*?)\)\s*\n",
    re.DOTALL,
)

_CANCEL_TOKEN = "FlowStepAction.CANCEL"


def _flow_files() -> list[pathlib.Path]:
    globs = (
        "*_flow.py",
        "*cancel*.py",
        "*reschedule*.py",
        "*_picker.py",
        "*_submit.py",
    )
    seen: set[pathlib.Path] = set()
    result: list[pathlib.Path] = []
    for g in globs:
        for p in _HANDLERS_ROOT.rglob(g):
            if p not in seen and "__pycache__" not in str(p):
                seen.add(p)
                result.append(p)
    return sorted(result)


def test_every_cancel_handler_has_state_filter() -> None:
    failures: list[str] = []
    for path in _flow_files():
        text = path.read_text()
        if _CANCEL_TOKEN not in text:
            continue
        for m in _DECORATOR_RE.finditer(text):
            body = m.group(1)
            if _CANCEL_TOKEN in body and "StateFilter" not in body:
                failures.append(f"{path}:{text[: m.start()].count(chr(10)) + 1}")
    assert not failures, "CANCEL handlers missing StateFilter:\n" + "\n".join(failures)
