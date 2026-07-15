"""ф6 T14 — the lab ОЖИДАЕТСЯ composer: a one-line «what we're waiting for»
prompt fragment from the send's still-empty panel slots and the owner's
«idёт пачка» freshness heuristic on the last slotted file."""

from __future__ import annotations

from apps.lab.services.expected_line import build_expected_line


def test_empty_slots_and_a_fresh_file() -> None:
    line = build_expected_line(
        empty_slot_labels=("СОЭ", "ТТГ"), last_file_age_s=60
    )
    assert line == (
        "ОЖИДАЕТСЯ: пусто ещё 2 слота: СОЭ, ТТГ · "
        "последний файл 1 мин назад — похоже, идёт пачка"
    )


def test_only_empty_slots_when_the_last_file_is_old() -> None:
    line = build_expected_line(
        empty_slot_labels=("СОЭ",), last_file_age_s=1200
    )
    assert line == "ОЖИДАЕТСЯ: пусто ещё 1 слот: СОЭ"


def test_only_the_batch_hint_when_the_panel_is_full() -> None:
    line = build_expected_line(empty_slot_labels=(), last_file_age_s=30)
    assert line == "ОЖИДАЕТСЯ: последний файл 1 мин назад — похоже, идёт пачка"


def test_nothing_pending_yields_no_line() -> None:
    assert build_expected_line(empty_slot_labels=(), last_file_age_s=None) == ""
    assert build_expected_line(empty_slot_labels=(), last_file_age_s=1200) == ""
