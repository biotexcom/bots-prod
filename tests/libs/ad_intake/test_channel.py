"""Channel descriptor — frozen, carries source/pool-column/icon."""

from __future__ import annotations

import pytest

from libs.ad_intake import Channel


def test_channel_fields() -> None:
    ch = Channel(
        source="telegram_ad",
        pool_flag_column="receives_ad_leads",
        icon_emoji_id="123",
    )
    assert ch.source == "telegram_ad"
    assert ch.pool_flag_column == "receives_ad_leads"
    assert ch.icon_emoji_id == "123"


def test_channel_is_frozen() -> None:
    ch = Channel(
        source="telegram_ad",
        pool_flag_column="receives_ad_leads",
        icon_emoji_id="123",
    )
    with pytest.raises(AttributeError):
        ch.source = "x"  # type: ignore[misc]
