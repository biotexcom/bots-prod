"""§21: archive/return confirmation cards show reason in blockquote."""

from __future__ import annotations

from collections.abc import Generator

import pytest

from apps.potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)
from apps.potential.features.potential_pipeline.templates.callback_flow import (
    CallbackFlowTemplates,
)
from libs.core.i18n import _lang_var


@pytest.fixture(autouse=True)
def _lang() -> Generator[None]:
    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


class TestArchiveConfirmBlockquote:
    def test_reason_in_blockquote(self) -> None:
        text = ArchiveFlowTemplates.confirm_card(
            archived_iso="12 мая",
            reason="Слишком молодая",
        )
        assert "<blockquote expandable>" in text
        assert "Слишком молодая" in text

    def test_no_prichina_label(self) -> None:
        text = ArchiveFlowTemplates.confirm_card(
            archived_iso="12 мая",
            reason="Тест",
        )
        assert "Причина:" not in text

    def test_uz(self) -> None:
        token = _lang_var.set("uz")
        text = ArchiveFlowTemplates.confirm_card(
            archived_iso="12-may",
            reason="Yosh",
        )
        _lang_var.reset(token)
        assert "<blockquote expandable>" in text
        assert "Sababi:" not in text

    def test_html_escape(self) -> None:
        text = ArchiveFlowTemplates.confirm_card(
            archived_iso="12 мая",
            reason="<script>alert(1)</script>",
        )
        assert "<script>" not in text
        assert "&lt;script&gt;" in text


class TestReturnConfirmBlockquote:
    def test_reason_in_blockquote(self) -> None:
        text = CallbackFlowTemplates.confirm_card_text(
            reason="Хочет вернуться",
            available_from_iso="15 мая",
            returned_at_iso="12 мая",
        )
        assert "<blockquote expandable>" in text
        assert "Хочет вернуться" in text

    def test_no_prichina_label(self) -> None:
        text = CallbackFlowTemplates.confirm_card_text(
            reason="Тест",
            available_from_iso="15 мая",
            returned_at_iso="12 мая",
        )
        assert "Причина:" not in text

    def test_dates_still_present(self) -> None:
        text = CallbackFlowTemplates.confirm_card_text(
            reason="Тест",
            available_from_iso="15 мая",
            returned_at_iso="12 мая",
        )
        assert "12 мая" in text
        assert "15 мая" in text

    def test_uz(self) -> None:
        token = _lang_var.set("uz")
        text = CallbackFlowTemplates.confirm_card_text(
            reason="Test",
            available_from_iso="15-may",
            returned_at_iso="12-may",
        )
        _lang_var.reset(token)
        assert "<blockquote expandable>" in text
        assert "Sababi:" not in text
