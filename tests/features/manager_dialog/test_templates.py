"""Tests for manager dialog templates."""

import dataclasses
from typing import Any
from unittest.mock import patch

from call_bot.features.manager_dialog.templates import ManagerDialogTemplates


def _patch_lang(lang: str) -> Any:
    """Patch get_settings to return given bot_lang."""
    p = patch("call_bot.i18n.get_settings")
    mock = p.start()
    mock.return_value.bot_lang = lang
    return p


class TestManagerDialogTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(ManagerDialogTemplates)
        assert ManagerDialogTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_batch_header_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.batch_header(count=10)
            assert "10" in result
            assert "Контакты для обзвона" in result
        finally:
            p.stop()

    def test_batch_header_uz(self) -> None:
        p = _patch_lang("uz")
        try:
            result = ManagerDialogTemplates.batch_header(count=10)
            assert "10" in result
            assert "kontaktlar" in result.lower()
        finally:
            p.stop()

    def test_batch_empty_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.batch_empty()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_batch_empty_uz(self) -> None:
        p = _patch_lang("uz")
        try:
            result = ManagerDialogTemplates.batch_empty()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_contact_card_contains_phone(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.contact_card(
                phone="+79001234567",
                name="Anna",
                city="Moscow",
                age=28,
                height=170,
                weight=60,
                children_count=1,
                cesarean_count="0",
                blood_type="II+",
            )
            assert "+79001234567" in result
            assert "Anna" in result
        finally:
            p.stop()

    def test_contact_card_minimal(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.contact_card(
                phone="+79001234567",
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
            assert "+79001234567" in result
            lines = result.strip().split("\n")
            assert len(lines) <= 2
        finally:
            p.stop()

    def test_contact_card_uz_labels(self) -> None:
        p = _patch_lang("uz")
        try:
            result = ManagerDialogTemplates.contact_card(
                phone="+79001234567",
                name=None,
                city=None,
                age=28,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
            assert "+79001234567" in result
            assert "Yosh" in result or "yosh" in result.lower()
        finally:
            p.stop()

    def test_call_result_saved_reached(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.call_result_saved(reached=True)
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_call_result_saved_not_reached(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.call_result_saved(reached=False)
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_call_result_reached_differs_from_not_reached(self) -> None:
        p = _patch_lang("ru")
        try:
            reached = ManagerDialogTemplates.call_result_saved(reached=True)
            not_reached = ManagerDialogTemplates.call_result_saved(reached=False)
            assert reached != not_reached
        finally:
            p.stop()

    def test_result_header_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.result_header()
            assert "Результат звонка" in result
        finally:
            p.stop()

    def test_result_header_uz(self) -> None:
        p = _patch_lang("uz")
        try:
            result = ManagerDialogTemplates.result_header()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_btn_call_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "Позвонить" in ManagerDialogTemplates.btn_call()
        finally:
            p.stop()

    def test_btn_result_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "Результат" in ManagerDialogTemplates.btn_result()
        finally:
            p.stop()

    def test_btn_back_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "К списку" in ManagerDialogTemplates.btn_back()
        finally:
            p.stop()

    def test_btn_reached_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "Дозвонилась" in ManagerDialogTemplates.btn_reached()
        finally:
            p.stop()

    def test_btn_not_reached_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "Не дозвонилась" in ManagerDialogTemplates.btn_not_reached()
        finally:
            p.stop()
