"""Tests for UnitalkService.check_call_history() — pull API fallback."""

from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from call_bot.services.unitalk_service import UnitalkService


class TestCheckCallHistory:
    @pytest.fixture
    def service(self) -> UnitalkService:
        client = AsyncMock(spec=httpx.AsyncClient)
        return UnitalkService(
            client=client,
            api_url="https://api.unitalk.cloud",
            api_token="token",
        )

    @pytest.mark.asyncio
    async def test_returns_result_when_call_found(
        self, service: UnitalkService
    ) -> None:
        response = MagicMock(spec=httpx.Response)
        response.status_code = 200
        response.json.return_value = {
            "data": [{"state": "ANSWER", "secondsTalk": 15}],
        }
        service._client.post.return_value = response

        result = await service.check_call_history(
            phone="+79001234567",
            since=1709640000.0,
        )
        assert result is not None
        assert result.unitalk_state == "ANSWER"
        assert result.seconds_talk == 15

    @pytest.mark.asyncio
    async def test_returns_none_when_no_records(
        self, service: UnitalkService
    ) -> None:
        response = MagicMock(spec=httpx.Response)
        response.status_code = 200
        response.json.return_value = {"data": []}
        service._client.post.return_value = response

        result = await service.check_call_history(
            phone="+79001234567",
            since=1709640000.0,
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_on_api_error(
        self, service: UnitalkService
    ) -> None:
        """Swallows errors — best-effort fallback."""
        service._client.post.side_effect = httpx.ConnectError("timeout")

        result = await service.check_call_history(
            phone="+79001234567",
            since=1709640000.0,
        )
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_on_non_200(
        self, service: UnitalkService
    ) -> None:
        response = MagicMock(spec=httpx.Response)
        response.status_code = 500
        service._client.post.return_value = response

        result = await service.check_call_history(
            phone="+79001234567",
            since=1709640000.0,
        )
        assert result is None
