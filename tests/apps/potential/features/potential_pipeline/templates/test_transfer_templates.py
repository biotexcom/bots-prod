"""Tests for TransferTemplates bilingual strings."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.templates.transfer import (
    TransferTemplates,
)
from libs.core.i18n import _lang_var


def test_transfer_failed_ru() -> None:
    token = _lang_var.set("ru")
    try:
        assert TransferTemplates.transfer_failed() == (
            "⚠️ Не получилось. Открой карточку заново и попробуй ещё раз"
        )
    finally:
        _lang_var.reset(token)


def test_transfer_failed_uz() -> None:
    token = _lang_var.set("uz")
    try:
        assert TransferTemplates.transfer_failed() == (
            "⚠️ Bo'lmadi. Kartani qaytadan oching va yana urinib ko'ring"
        )
    finally:
        _lang_var.reset(token)
