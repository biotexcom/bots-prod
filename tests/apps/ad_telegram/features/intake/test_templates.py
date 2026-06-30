"""Bilingual coverage for ad-intake templates."""

from __future__ import annotations

import pytest

from apps.ad_telegram.features.intake.templates import AdIntakeTemplates as T
from libs.core.i18n import _lang_var


@pytest.mark.parametrize(
    "method",
    [
        "greeting",
        "ask_name",
        "ask_age",
        "ask_phone",
        "btn_start",
        "btn_cancel",
        "btn_submit",
        "btn_edit",
        "btn_edit_name",
        "btn_edit_age",
        "btn_edit_phone",
        "btn_back",
        "err_name",
        "err_age_not_number",
        "err_phone",
        "age_rejected",
        "already_submitted",
        "post_submit_hint",
        "submit_failed",
    ],
)
def test_ru_and_uz_differ_and_nonempty(method: str) -> None:
    fn = getattr(T, method)
    token = _lang_var.set("ru")
    try:
        ru = fn()
    finally:
        _lang_var.reset(token)
    token = _lang_var.set("uz")
    try:
        uz = fn()
    finally:
        _lang_var.reset(token)
    assert ru and uz and ru != uz


def test_already_in_work_bilingual() -> None:
    token = _lang_var.set("ru")
    try:
        ru = T.already_in_work(pseudonym="Дилноза")
    finally:
        _lang_var.reset(token)
    token = _lang_var.set("uz")
    try:
        uz = T.already_in_work(pseudonym="Дилноза")
    finally:
        _lang_var.reset(token)
    assert ru and uz and ru != uz


def test_summary_and_final_interpolate() -> None:
    summary = T.summary(name="Гулнора", age=27, phone="998901234567")
    assert "Гулнора" in summary and "27" in summary and "998901234567" in summary
    final = T.final_named(name="Гулнора", pseudonym="Дилноза")
    assert "Гулнора" in final and "Дилноза" in final
    assert "Дилноза" not in T.final_generic(name="Гулнора")
