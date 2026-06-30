"""Tests for UnitalkService."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest

from apps.call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from apps.call_bot.services.unitalk_service import UnitalkService


def _make_service(
    client: httpx.AsyncClient | None = None,
    api_url: str = "https://api.unitalk.cloud/api",
    api_token: str = "test-token",
) -> UnitalkService:
    """Create UnitalkService with defaults for testing."""
    return UnitalkService(
        client=client or AsyncMock(spec=httpx.AsyncClient),
        api_url=api_url,
        api_token=api_token,
    )


class TestDirectCall:
    async def test_success(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Success", "message": "Called"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        await service.direct_call(
            sip="10001",
            number="+998901234567",
            meta="contact_123",
        )

        client.post.assert_awaited_once()
        call_args = client.post.call_args
        assert "/phones/directCall" in call_args.args[0]
        assert call_args.kwargs["params"]["sip"] == "10001"
        assert call_args.kwargs["params"]["number"] == "+998901234567"
        assert call_args.kwargs["params"]["meta"] == "contact_123"
        assert "Authorization" in call_args.kwargs["headers"]

    async def test_sip_not_found(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Error", "message": "Sip not found"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(SipNotFoundError) as exc_info:
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

        assert exc_info.value.sip == "10001"

    async def test_sip_not_ready(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Error", "message": "Sip not ready"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(SipNotReadyError):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

    async def test_wrong_phone(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Error", "message": "Wrong phone"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(WrongPhoneError) as exc_info:
            await service.direct_call(sip="10001", number="invalid", meta="c_1")

        assert exc_info.value.phone == "invalid"

    async def test_unknown_error_raises_unitalk_error(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Error", "message": "Meta info is too big"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(UnitalkError):
            await service.direct_call(
                sip="10001",
                number="+998901234567",
                meta="x" * 1001,
            )

    async def test_5xx_raises_http_status_error(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            500,
            text="Internal Server Error",
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(httpx.HTTPStatusError):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

    async def test_logs_call_initiation(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Success", "message": "Called"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with patch("apps.call_bot.services.unitalk_service.logger") as mock_logger:
            await service.direct_call(
                sip="10001",
                number="+998901234567",
                meta="contact_5",
            )

        assert mock_logger.info.call_count == 2
        # First call: request log
        req_call = mock_logger.info.call_args_list[0]
        assert req_call.args[0] == "unitalk_request"
        assert req_call.kwargs["sip"] == "10001"
        assert req_call.kwargs["meta"] == "contact_5"
        # Second call: response log
        resp_call = mock_logger.info.call_args_list[1]
        assert resp_call.args[0] == "unitalk_response"
        assert resp_call.kwargs["status"] == 200
        assert resp_call.kwargs["body_status"] == "Success"

    @pytest.mark.parametrize(
        ("message", "expected_exception"),
        [
            ("Sip not found", SipNotFoundError),
            ("Sip not ready", SipNotReadyError),
            ("Wrong phone", WrongPhoneError),
            ("Meta info is too big", UnitalkError),
        ],
    )
    async def test_http_200_error_body_raises_domain_exception(
        self, message: str, expected_exception: type[Exception]
    ) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Error", "message": message},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(expected_exception):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

    async def test_http_200_success_body_does_not_raise(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Success", "message": "Called"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        await service.direct_call(sip="10001", number="+998901234567", meta="c_1")
        client.post.assert_awaited_once()

    async def test_http_200_no_status_field_does_not_raise(self) -> None:
        # Fail-safe to success: an unexpected success shape (no "status" key)
        # must NOT be treated as an error (detect "== Error", never "!= Success").
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"message": "Called"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        await service.direct_call(sip="10001", number="+998901234567", meta="c_1")
        client.post.assert_awaited_once()

    async def test_http_200_non_json_body_raises_unitalk_error(self) -> None:
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            text="<html>gateway</html>",
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(UnitalkError):
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

    async def test_http_4xx_error_body_maps_to_domain_exception(self) -> None:
        # A 4xx carrying a JSON error body must map to the (non-retryable)
        # domain exception via body-status handling — NOT raise_for_status,
        # which would surface httpx.HTTPStatusError and be retried by
        # @stamina.retry. Pins the server-error guard at ">= 500", not ">= 400":
        # client errors are business errors, only 5xx are retryable.
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            400,
            json={"status": "Error", "message": "Wrong phone"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with pytest.raises(WrongPhoneError):
            await service.direct_call(sip="10001", number="invalid", meta="c_1")
        client.post.assert_awaited_once()

    async def test_http_200_unknown_status_logs_error_but_proceeds(self) -> None:
        # API drift: a present-but-unrecognized status (neither "Success" nor
        # "Error") is fail-safed to success (no raise) but logged at ERROR so it
        # surfaces in the Telegram error topic instead of silently passing.
        client = AsyncMock(spec=httpx.AsyncClient)
        response = httpx.Response(
            200,
            json={"status": "Pending", "message": "Queued"},
            request=httpx.Request(
                "POST", "https://api.unitalk.cloud/api/phones/directCall"
            ),
        )
        client.post.return_value = response
        service = _make_service(client=client)

        with patch("apps.call_bot.services.unitalk_service.logger") as mock_logger:
            # Must NOT raise — fail-safe to success.
            await service.direct_call(sip="10001", number="+998901234567", meta="c_1")

        client.post.assert_awaited_once()
        error_events = [c.args[0] for c in mock_logger.error.call_args_list]
        assert "unitalk_unknown_body_status" in error_events
