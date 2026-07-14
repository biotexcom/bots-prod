"""The module-tag resolver maps ad_telegram loggers to 'ad_telegram'."""

from __future__ import annotations

from libs.core.logging_config import _module_for


def test_ad_telegram_logger_tagged() -> None:
    assert _module_for("apps.ad_telegram.features.intake.handlers") == "ad_telegram"
    assert _module_for("ad_telegram") == "ad_telegram"


def test_doctor_logger_tagged() -> None:
    assert _module_for("apps.doctor.services.board_service") == "doctor"
    assert _module_for("doctor") == "doctor"


def test_existing_tags_unchanged() -> None:
    assert _module_for("call_bot.x") == "obzvon"
    assert _module_for("potential.y") == "potential"
    assert _module_for("qa.z") == "assistant"
    assert _module_for("libs.something") is None
