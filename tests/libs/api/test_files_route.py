"""fix-2 §4.8 — `GET /files/{token}`: both fetch branches, every failure shape
(404 unknown/killed/bad-id · 502 fetch/download/no-path/empty · 429 rate)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError
from aiogram.types import File
from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import FastapiProvider, setup_dishka
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from libs.api.routes import files as files_route
from libs.core.config import Settings
from libs.files.link_tokens import LinkTarget, LinkTokenService

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_KEY = "8600100901:101:lab"


def _settings(*, local_api: str) -> Settings:
    settings = Settings(_env_file=None)
    return settings.model_copy(
        update={"lab": settings.lab.model_copy(update={"bot_api_base_url": local_api})}
    )


class _Deps(Provider):
    def __init__(self, bot: Bot, links: LinkTokenService, settings: Settings) -> None:
        super().__init__()
        self._bot, self._links, self._settings = bot, links, settings

    @provide(scope=Scope.APP)
    def bot(self) -> Bot:
        return self._bot

    @provide(scope=Scope.APP)
    def links(self) -> LinkTokenService:
        return self._links

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings


def _client(bot: Any, links: LinkTokenService, settings: Settings) -> AsyncClient:
    app = FastAPI()
    app.include_router(files_route.router)
    container = make_async_container(_Deps(bot, links, settings), FastapiProvider())
    setup_dishka(container, app)
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://t")


@pytest.fixture(autouse=True)
def _clear_rate_limit() -> None:
    files_route._rate_limit.clear()


@pytest.fixture
def links() -> LinkTokenService:
    return LinkTokenService(FakeRedis(server=FakeServer(), decode_responses=True))


async def test_the_dev_branch_downloads_and_serves(
    links: LinkTokenService,
) -> None:
    token = await links.create(
        LinkTarget(file_id="AgAC", kind="photo"), conversation_key=_KEY
    )
    bot = AsyncMock()
    bot.get_file.return_value = File(file_id="AgAC", file_unique_id="u", file_path="p")
    bot.download_file.return_value = BytesIO(b"JPEGBYTES")
    async with _client(bot, links, _settings(local_api="")) as client:
        resp = await client.get(f"/files/{token}")
    assert resp.status_code == 200
    assert resp.content == b"JPEGBYTES"
    assert resp.headers["content-type"].startswith("image/jpeg")
    assert resp.headers["cache-control"] == "no-store, private"


async def test_the_prod_branch_serves_from_disk(
    links: LinkTokenService, tmp_path: Path
) -> None:
    """The local Bot API returns an absolute on-disk path — no size cap."""
    on_disk = tmp_path / "scan.pdf"
    on_disk.write_bytes(b"%PDF-1.7")
    token = await links.create(
        LinkTarget(file_id="BQAC", kind="document"), conversation_key=_KEY
    )
    bot = AsyncMock()
    bot.get_file.return_value = File(
        file_id="BQAC", file_unique_id="u", file_path=str(on_disk)
    )
    async with _client(bot, links, _settings(local_api="http://localhost:8081")) as c:
        resp = await c.get(f"/files/{token}")
    assert resp.status_code == 200
    assert resp.content == b"%PDF-1.7"
    assert resp.headers["cache-control"] == "no-store, private"
    bot.download_file.assert_not_awaited()  # never buffered in memory


async def test_a_video_serves_its_own_media_type(links: LinkTokenService) -> None:
    token = await links.create(
        LinkTarget(file_id="V", kind="video"), conversation_key=_KEY
    )
    bot = AsyncMock()
    bot.get_file.return_value = File(file_id="V", file_unique_id="u", file_path="p")
    bot.download_file.return_value = BytesIO(b"MP4")
    async with _client(bot, links, _settings(local_api="")) as client:
        resp = await client.get(f"/files/{token}")
    assert resp.headers["content-type"].startswith("video/mp4")


async def test_an_unknown_token_is_404(links: LinkTokenService) -> None:
    async with _client(AsyncMock(), links, _settings(local_api="")) as client:
        assert (await client.get("/files/never-existed")).status_code == 404


async def test_a_killed_token_is_404_too(links: LinkTokenService) -> None:
    """No oracle (§4.8): expired and never-existed answer identically."""
    token = await links.create(
        LinkTarget(file_id="A", kind="photo"), conversation_key=_KEY
    )
    await links.kill_conversation(_KEY)
    async with _client(AsyncMock(), links, _settings(local_api="")) as client:
        assert (await client.get(f"/files/{token}")).status_code == 404


async def test_a_bad_file_id_is_404(links: LinkTokenService) -> None:
    token = await links.create(
        LinkTarget(file_id="stale", kind="photo"), conversation_key=_KEY
    )
    bot = AsyncMock()
    bot.get_file.side_effect = TelegramBadRequest(method=AsyncMock(), message="gone")
    async with _client(bot, links, _settings(local_api="")) as client:
        assert (await client.get(f"/files/{token}")).status_code == 404


async def test_a_transient_telegram_failure_is_502_and_pages(
    links: LinkTokenService,
) -> None:
    import structlog.testing

    token = await links.create(
        LinkTarget(file_id="A", kind="photo"), conversation_key=_KEY
    )
    bot = AsyncMock()
    bot.get_file.side_effect = TelegramNetworkError(method=AsyncMock(), message="down")
    with structlog.testing.capture_logs() as logs:
        async with _client(bot, links, _settings(local_api="")) as client:
            resp = await client.get(f"/files/{token}")
    assert resp.status_code == 502
    assert any(
        e["event"] == "file_link_fetch_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_the_thirty_first_request_in_a_minute_is_429(
    links: LinkTokenService,
) -> None:
    bot = AsyncMock()
    bot.get_file.return_value = File(file_id="A", file_unique_id="u", file_path="p")
    bot.download_file.return_value = BytesIO(b"x")
    async with _client(bot, links, _settings(local_api="")) as client:
        for _ in range(30):
            await client.get("/files/whatever")
        assert (await client.get("/files/whatever")).status_code == 429


async def test_a_network_error_mid_download_is_the_same_502(
    links: LinkTokenService,
) -> None:
    """The download leg is the SAME class of upstream I/O as get_file — a blip
    there must degrade to the crafted 502 + page, never a bare 500 (post-work
    reviewer finding: this leg was the one left unguarded)."""
    import structlog.testing

    token = await links.create(
        LinkTarget(file_id="A", kind="photo"), conversation_key=_KEY
    )
    bot = AsyncMock()
    bot.get_file.return_value = File(file_id="A", file_unique_id="u", file_path="p")
    bot.download_file.side_effect = TelegramNetworkError(
        method=AsyncMock(), message="down"
    )
    with structlog.testing.capture_logs() as logs:
        async with _client(bot, links, _settings(local_api="")) as client:
            resp = await client.get(f"/files/{token}")
    assert resp.status_code == 502
    assert any(
        e["event"] == "file_link_download_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_a_pathless_getfile_answer_is_502(links: LinkTokenService) -> None:
    """Telegram may answer getFile without a usable path — the 5th failure
    shape (post-work reviewer count: the hand-off's «4 shapes» missed two)."""
    import structlog.testing

    token = await links.create(
        LinkTarget(file_id="A", kind="photo"), conversation_key=_KEY
    )
    bot = AsyncMock()
    bot.get_file.return_value = File(file_id="A", file_unique_id="u", file_path=None)
    with structlog.testing.capture_logs() as logs:
        async with _client(bot, links, _settings(local_api="")) as client:
            resp = await client.get(f"/files/{token}")
    assert resp.status_code == 502
    assert any(e["event"] == "file_link_no_path" for e in logs)


async def test_an_empty_download_is_502(links: LinkTokenService) -> None:
    """The 6th shape: the dev/cloud in-memory download coming back empty."""
    import structlog.testing

    token = await links.create(
        LinkTarget(file_id="A", kind="photo"), conversation_key=_KEY
    )
    bot = AsyncMock()
    bot.get_file.return_value = File(file_id="A", file_unique_id="u", file_path="p")
    bot.download_file.return_value = None
    with structlog.testing.capture_logs() as logs:
        async with _client(bot, links, _settings(local_api="")) as client:
            resp = await client.get(f"/files/{token}")
    assert resp.status_code == 502
    assert any(e["event"] == "file_link_download_empty" for e in logs)


def test_prod_uvicorn_trusts_the_proxy_for_client_addresses() -> None:
    """The limiter above keys on `request.client.host`; behind Caddy that is
    ONE shared address unless uvicorn rewrites it from X-Forwarded-For. The
    prod CMD must carry --proxy-headers (safe: the api service publishes no
    ports — Caddy is the sole ingress). Owner's fix word 2026-07-29."""
    src = Path("deployment/prod/Dockerfile").read_text(encoding="utf-8")
    cmd = next(line for line in src.splitlines() if line.startswith("CMD "))
    assert "--proxy-headers" in cmd
    assert "--forwarded-allow-ips" in cmd
