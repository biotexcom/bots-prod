"""Mode 3 keyboard layout + S5 mode-guard popup template coverage."""

from __future__ import annotations

from datetime import date
from unittest.mock import MagicMock

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.features.potential_pipeline.templates.main_card import MainCardTemplates
from potential.models.enums import CardMode, FinalStatus
from potential.services.track_state.finality import FinalState


def _card(
    mode: CardMode,
    *,
    contact_id: int = 42,
    final: FinalState | None = None,
) -> MagicMock:
    """Lightweight stub PotentialCardData for keyboard-build assertions."""
    card = MagicMock()
    card.mode = mode
    card.final = final
    card.contact = MagicMock()
    card.contact.id = contact_id
    return card


def test_mode_3_keyboard_has_4_buttons() -> None:
    final = FinalState(status=FinalStatus.ARCHIVED, at=date(2026, 4, 21), reason_ru="x", reason_uz="x")
    kb = build_main_card_keyboard(_card(CardMode.REJECTED, final=final), webapp_url="https://example/webapp")
    flat = [b for row in kb.inline_keyboard for b in row]
    texts = [b.text for b in flat]
    # Mode 3 layout: edit + archive + history + back_to_list = 4 buttons.
    assert len(flat) == 4
    assert any("✏️" in t for t in texts)
    assert any("🗑" in t for t in texts)
    assert any("📜" in t for t in texts)
    assert any("◀" in t for t in texts)


def test_mode_3_keyboard_omits_edit_when_webapp_url_empty() -> None:
    final = FinalState(status=FinalStatus.ARCHIVED, at=date(2026, 4, 21), reason_ru="x", reason_uz="x")
    kb = build_main_card_keyboard(_card(CardMode.REJECTED, final=final), webapp_url="")
    flat = [b for row in kb.inline_keyboard for b in row]
    # No edit button (webapp_url is empty), but archive/history/back still present.
    assert len(flat) == 3
    texts = [b.text for b in flat]
    assert not any("✏️" in t for t in texts)


def test_popup_rejected_no_tracks_ru_uz() -> None:
    _lang_var.set("ru")
    assert "не подходит" in MainCardTemplates.popup_rejected_no_tracks()
    _lang_var.set("uz")
    assert "mos emas" in MainCardTemplates.popup_rejected_no_tracks()


def test_popup_in_program_ru_uz() -> None:
    _lang_var.set("ru")
    assert "программе" in MainCardTemplates.popup_in_program()
    _lang_var.set("uz")
    assert "dasturda" in MainCardTemplates.popup_in_program()


def test_popup_not_joined_ru_uz() -> None:
    _lang_var.set("ru")
    assert "не попала" in MainCardTemplates.popup_not_joined()
    _lang_var.set("uz")
    assert "tushmagan" in MainCardTemplates.popup_not_joined()


def test_popup_other_active_blocks_ab_ru_uz() -> None:
    _lang_var.set("ru")
    assert '"Другое"' in MainCardTemplates.popup_other_active_blocks_ab()
    _lang_var.set("uz")
    assert '"Boshqa"' in MainCardTemplates.popup_other_active_blocks_ab()


def test_popup_ab_active_blocks_other_ru_uz() -> None:
    _lang_var.set("ru")
    assert "активные действия" in MainCardTemplates.popup_ab_active_blocks_other()
    _lang_var.set("uz")
    assert "faol harakatlarni" in MainCardTemplates.popup_ab_active_blocks_other()


def test_popup_archive_stub_ru_uz() -> None:
    """popup_archive_coming_soon retained for any remaining dev-popup paths.
    popup_history_coming_soon was removed in S7 (replaced by popup_history_empty
    + real history sub-card).
    """
    _lang_var.set("ru")
    assert "Архив" in MainCardTemplates.popup_archive_coming_soon()
    _lang_var.set("uz")
    assert "Arxiv" in MainCardTemplates.popup_archive_coming_soon()


def test_popup_history_empty_ru_uz() -> None:
    """S7 replacement for popup_history_coming_soon — shown when card has no
    events besides added_to_pipeline."""
    _lang_var.set("ru")
    assert "История пустая" in MainCardTemplates.popup_history_empty()
    _lang_var.set("uz")
    assert "Tarix bo'sh" in MainCardTemplates.popup_history_empty()
