"""One press, ONE edit — the whole card at once (fix-3 §4.13, item m).

Every screen the manager can be looking at is redrawn by an instant path: her
own ✅ press (§4.6) and any foreign event through the mirror (§4.8). Both must
hand Telegram the text AND the keyboard in a single `editMessageText` — «text
now, buttons later» renders a card whose buttons belong to the previous state
for as long as the second call takes, and a failure between the two leaves it
that way for good.

This is a GUARD, green by construction: the render functions already do it. It
exists so the split cannot come back — a source-grep (testing.md §27), because
what must not exist is a CALL SHAPE, not a behaviour.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[6]
_RENDER = "apps/potential/features/potential_pipeline/render"

# Every instant-render site: the mirror's four screen targets plus the press's
# own collapse-into-the-card edit. A new one belongs in this tuple.
_SITES: tuple[tuple[str, str], ...] = (
    (f"{_RENDER}/main_card.py", "render_main_card"),
    (f"{_RENDER}/sub_track_a_menu.py", "render_sub_track_a_menu"),
    (f"{_RENDER}/sub_track_b_menu.py", "render_sub_track_b_menu"),
    (f"{_RENDER}/list_view.py", "render_list"),
    (
        "apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py",
        "_edit_into_anchor",
    ),
)

_EDIT_CALLS = frozenset({"edit_message", "edit_message_text"})


def _func(path: str, name: str) -> ast.AsyncFunctionDef:
    tree = ast.parse((_ROOT / path).read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.AsyncFunctionDef) and node.name == name:
            return node
    pytest.fail(f"{path}: no async def {name} — the site moved or was renamed")


def _call_name(call: ast.Call) -> str:
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    if isinstance(call.func, ast.Name):
        return call.func.id
    return ""


@pytest.mark.parametrize(("path", "name"), _SITES, ids=[s[1] for s in _SITES])
def test_an_instant_render_sends_text_and_keyboard_in_one_edit(
    path: str, name: str
) -> None:
    edits = [
        call
        for call in ast.walk(_func(path, name))
        if isinstance(call, ast.Call) and _call_name(call) in _EDIT_CALLS
    ]
    assert edits, f"{name}: no edit call found — the render moved"
    for call in edits:
        kwargs = {kw.arg for kw in call.keywords}
        assert "text" in kwargs, f"{name}: an edit without text"
        assert "reply_markup" in kwargs, (
            f"{name}: an edit that sends text without its keyboard — the card "
            f"would show the PREVIOUS state's buttons until a second call lands"
        )


@pytest.mark.parametrize(("path", "name"), _SITES, ids=[s[1] for s in _SITES])
def test_an_instant_render_never_patches_the_keyboard_afterwards(
    path: str, name: str
) -> None:
    followups = [
        call
        for call in ast.walk(_func(path, name))
        if isinstance(call, ast.Call)
        and _call_name(call) == "edit_message_reply_markup"
    ]
    assert not followups, (
        f"{name}: «text now, buttons later» is back — one render, one edit"
    )
