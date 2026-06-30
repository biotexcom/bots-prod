"""Drift-lock: 'готово' has ONE definition and reconcile is gone.

These are source-greps (not behaviour) — they fail loudly if a future change
reintroduces a duplicated done-check or resurrects the reconcile path.
"""

from pathlib import Path

_CALL_BOT = Path(__file__).resolve().parents[5] / "apps" / "call_bot"


def _read(rel: str) -> str:
    return (_CALL_BOT / rel).read_text(encoding="utf-8")


def test_is_processed_defined_exactly_once() -> None:
    hits = [
        p
        for p in _CALL_BOT.rglob("*.py")
        if "def is_processed(" in p.read_text(encoding="utf-8")
    ]
    assert len(hits) == 1, f"is_processed must be defined once, found: {hits}"


def test_is_processed_checks_disposition() -> None:
    body = _read("features/trainee/call_state_view.py")
    assert "return state.disposition is not None" in body


def test_next_batch_guard_uses_is_processed_not_inline_check() -> None:
    body = _read("features/trainee/handlers/batch.py")
    assert "is_processed(" in body
    # No inline done-check that bypasses the single predicate.
    assert "state.disposition" not in body
    assert ".result is None" not in body


def test_render_files_do_not_read_contact_disposition() -> None:
    """The обзвон card/list derive готово/итог from Redis ContactState ONLY.
    Neither render file may read ``contact.disposition`` — a re-call would
    otherwise desync the DB итог from the Redis итог and re-freeze the list.
    """
    for rel in (
        "features/trainee/render_card.py",
        "features/trainee/render_batch.py",
    ):
        body = _read(rel)
        assert "contact.disposition" not in body, f"{rel} reads contact.disposition"


def test_reconcile_is_gone() -> None:
    for p in _CALL_BOT.rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        assert "reconcile" not in text, f"reconcile resurfaced in {p}"
