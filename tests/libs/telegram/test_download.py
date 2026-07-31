"""The ONE `bot.download` retry home (the 2026-07-30 `### dry` row). The
session-level transient-retry middleware does NOT cover `bot.download` (it is
not an api-method call), which is why this wrap exists at all."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.exceptions import TelegramNetworkError

from libs.telegram.download import (
    DOWNLOAD_RETRY_ATTEMPTS,
    download_file_bytes,
    download_file_to_path,
)


def _bot(*, payload: bytes = b"abc") -> MagicMock:
    bot = MagicMock()
    bot.get_file = AsyncMock(return_value=MagicMock(file_path="x/y.jpg"))

    async def _download(_file: object, *, destination: object) -> None:
        if isinstance(destination, BytesIO):
            destination.write(payload)
        else:
            Path(str(destination)).write_bytes(payload)

    bot.download = AsyncMock(side_effect=_download)
    return bot


async def test_bytes_come_back_whole() -> None:
    assert await download_file_bytes(_bot(payload=b"hello"), "fid") == b"hello"


async def test_a_path_download_writes_the_file(tmp_path: Path) -> None:
    dest = tmp_path / "f.bin"
    await download_file_to_path(_bot(payload=b"hi"), "fid", dest)
    assert dest.read_bytes() == b"hi"


async def test_a_transient_blip_is_retried_then_raises() -> None:
    # stamina is disabled in tests (autouse set_testing) — assert the CONTRACT:
    # the exception type propagates so each call site keeps its own degrade.
    bot = _bot()
    bot.download = AsyncMock(
        side_effect=TelegramNetworkError(method=MagicMock(), message="x")
    )
    with pytest.raises(TelegramNetworkError):
        await download_file_bytes(bot, "fid")
    assert DOWNLOAD_RETRY_ATTEMPTS == 3


async def test_a_retry_never_appends_to_a_half_written_buffer(
    _real_stamina: None,
) -> None:
    # The failure this guards: a first attempt that wrote some bytes before
    # dying would concatenate into the second attempt's payload, and the caller
    # would save a corrupt passport that no exception ever announced.
    bot = _bot()
    calls = {"n": 0}

    async def _flaky(_file: object, *, destination: object) -> None:
        calls["n"] += 1
        assert isinstance(destination, BytesIO)
        destination.write(b"half")
        if calls["n"] == 1:
            raise TelegramNetworkError(method=MagicMock(), message="blip")
        destination.write(b"-rest")

    bot.download = AsyncMock(side_effect=_flaky)
    assert await download_file_bytes(bot, "fid") == b"half-rest"
