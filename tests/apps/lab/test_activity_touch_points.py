"""lab-one §4.1: the deletion timer is the MESSAGE clock, so every ingress
touches `last_activity_at`. A new ingress that forgets it silently shortens a
live girl's channel — this lock enumerates the sites."""

from __future__ import annotations

from pathlib import Path

_SITES: tuple[tuple[str, str], ...] = (
    ("apps/lab/services/board_service.py", "open_topic"),
    ("apps/lab/services/board_service.py", "deliver_message"),
    ("apps/lab/services/lab_intake_service.py", "journal_drop"),
    # T40 moved the body out of the handler and into a module-level function
    # so the «is this line addressed to him» decision could be tested without
    # a container. The touch is where the body is.
    ("apps/lab/features/dialog/handlers.py", "submit_lab_dialog_line"),
    # T41 deleted `_commit_lab_verdict` with the ✅ press: the lab's answers post
    # DIRECTLY now, so «the lab acting in her room» is the line that came IN
    # (`submit_lab_dialog_line`, above) — there is no second, later moment.
)


def _body(path: str, func: str) -> str:
    text = Path(path).read_text(encoding="utf-8")
    start = text.index(f"def {func}(")
    nxt = text.find("\nasync def ", start + 1), text.find("\n    async def ", start + 1)
    end = min((i for i in (*nxt, len(text)) if i > 0), default=len(text))
    return text[start:end]


def test_every_ingress_touches_the_activity_clock() -> None:
    missing = [
        f"{path}::{func}"
        for path, func in _SITES
        if "touch_activity" not in _body(path, func)
    ]
    assert missing == [], (
        "lab-one §4.1: these ingress sites no longer touch last_activity_at — "
        "the 5h deletion clock would run while the room is alive: " + str(missing)
    )
