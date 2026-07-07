"""D4 drift-lock: ACCEPTED_STALE is legacy-read ONLY — no writer may emit it."""

from pathlib import Path

_ALLOWED = {
    Path("apps/lab/models/enums.py"),  # the member itself
    Path("apps/lab/features/board/templates.py"),  # legacy-trail render
    Path("apps/lab/services/lab_intake_service.py"),  # _ACCEPT_VERDICTS read
}


def test_no_writer_emits_accepted_stale() -> None:
    offenders = [
        f"{p}:{n}"
        for p in Path("apps").rglob("*.py")
        if p not in _ALLOWED
        for n, line in enumerate(p.read_text().splitlines(), start=1)
        if "ACCEPTED_STALE" in line
    ]
    assert not offenders, offenders
