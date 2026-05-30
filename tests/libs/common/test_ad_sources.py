"""Unit tests for the ad-source registry."""

from __future__ import annotations

from libs.common.ad_sources import AD_SOURCES, TELEGRAM_AD, is_ad_source


def test_telegram_ad_is_registered() -> None:
    assert TELEGRAM_AD == "telegram_ad"
    assert TELEGRAM_AD in AD_SOURCES


def test_is_ad_source_true_for_registered() -> None:
    assert is_ad_source("telegram_ad") is True


def test_is_ad_source_false_for_none_and_unknown() -> None:
    assert is_ad_source(None) is False
    assert is_ad_source("") is False
    assert is_ad_source("csv_import") is False


def test_ad_sources_is_frozen() -> None:
    assert isinstance(AD_SOURCES, frozenset)
