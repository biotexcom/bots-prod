"""POOL_FLAG_SOURCES — single flag→sources mapping both AD4 gates share."""

from __future__ import annotations

from apps.ad_telegram.channel import TELEGRAM_CHANNEL
from libs.ad_intake.pool_flags import POOL_FLAG_SOURCES
from libs.ad_intake.repo import _POOL_FLAG_COLUMNS
from libs.core.ad_sources import AD_SOURCES, TELEGRAM_AD


def test_telegram_mapping() -> None:
    assert POOL_FLAG_SOURCES["receives_ad_leads"] == frozenset({TELEGRAM_AD})


def test_repo_whitelist_derives_from_registry() -> None:
    # One registry: repo's dynamic-SQL whitelist must be exactly its keys.
    assert frozenset(POOL_FLAG_SOURCES) == _POOL_FLAG_COLUMNS


def test_channel_consistent_with_registry() -> None:
    # Drift-lock: the Channel's knobs and the registry must agree (W2 adds
    # its channel + one registry entry; this test fails if either is forgotten).
    assert (
        TELEGRAM_CHANNEL.source in POOL_FLAG_SOURCES[TELEGRAM_CHANNEL.pool_flag_column]
    )


def test_every_mapped_source_is_an_ad_source() -> None:
    for sources in POOL_FLAG_SOURCES.values():
        assert sources <= AD_SOURCES
