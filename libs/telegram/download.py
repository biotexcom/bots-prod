"""The ONE `bot.download` retry home (the 2026-07-30 `### dry` rule-of-three row).

`bot.get_file` rides the session-level transient-retry middleware
(`libs.telegram.transient_retry`), but `bot.download` does NOT — it streams a
file rather than calling an api method — so every download site used to
hand-roll the same stamina wrap with its own copy of the constants. Three sites
collapsed here; a fourth (the producer dialog's capture) was born on it.

NOT absorbed on purpose (wrong-abstraction tripwire): the lab intake's own
`_download` branches on the local Bot API server (a video comes back as an
absolute on-disk path, never bytes). Pulling that in would put a per-consumer
branch inside this helper — it keeps its own body and reuses only the constants.

The helper RAISES; every call site keeps its own degrade policy (the lab lets
the poller re-due, the card sources return None and post a document instead).
"""

from __future__ import annotations

from io import BytesIO
from typing import TYPE_CHECKING, Final

import stamina
from aiogram.exceptions import TelegramNetworkError

if TYPE_CHECKING:
    from pathlib import Path

    from aiogram import Bot

DOWNLOAD_RETRY_ATTEMPTS: Final[int] = 3
DOWNLOAD_RETRY_TIMEOUT_S: Final[float] = 10.0
# lab-one §4.18: aiogram's own `download`/`download_file` default is 30 s, and it
# applies ONLY to the cloud branch (the local Bot API path reads from disk with
# no timeout at all — verified in aiogram 3.29.1, client/bot.py:413-500). A big
# УЗИ clip does not finish in 30 s, so the LAB's cloud-branch reads pass this
# instead. It is a SEPARATE constant from the session's 60 s
# (client/session/base.py:45) — do not "unify" them.
DOWNLOAD_TIMEOUT_LONG_S: Final[int] = 180


async def download_file_bytes(bot: Bot, file_id: str) -> bytes:
    """The file's raw bytes, retried through a transient network blip."""
    buf = BytesIO()
    async for attempt in stamina.retry_context(
        on=TelegramNetworkError,
        attempts=DOWNLOAD_RETRY_ATTEMPTS,
        timeout=DOWNLOAD_RETRY_TIMEOUT_S,
    ):
        with attempt:
            buf = BytesIO()  # a retry must not append to a half-written buffer
            file = await bot.get_file(file_id)
            await bot.download(file, destination=buf)
    return buf.getvalue()


async def download_file_to_path(bot: Bot, file_id: str, dest: Path) -> None:
    """Stream the file to `dest`, retried through a transient network blip."""
    async for attempt in stamina.retry_context(
        on=TelegramNetworkError,
        attempts=DOWNLOAD_RETRY_ATTEMPTS,
        timeout=DOWNLOAD_RETRY_TIMEOUT_S,
    ):
        with attempt:
            file = await bot.get_file(file_id)
            await bot.download(file, destination=str(dest))
