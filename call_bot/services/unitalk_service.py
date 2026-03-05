"""Unitalk telephony API client — initiates direct calls and checks history."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
import stamina
import structlog

from call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class CallHistoryResult:
    """Result from Unitalk call history pull API."""

    unitalk_state: str
    seconds_talk: int


def _handle_api_error(
    response: httpx.Response,
    *,
    sip: str,
    number: str,
) -> None:
    """Map Unitalk error response to domain exception."""
    data: dict[str, Any] = response.json()
    message = data.get("message", "")

    logger.warning(
        "unitalk_error_response",
        status=response.status_code,
        body=data,
        sip=sip,
    )

    if message == "Sip not found":
        raise SipNotFoundError(sip=sip)
    if message == "Sip not ready":
        raise SipNotReadyError(sip=sip)
    if message == "Wrong phone":
        raise WrongPhoneError(phone=number)

    raise UnitalkError(message or f"Unitalk API error: {response.status_code}")


class UnitalkService:
    """Initiates calls via Unitalk directCall API and checks call history."""

    __slots__ = ("_api_token", "_api_url", "_client")

    def __init__(
        self,
        client: httpx.AsyncClient,
        api_url: str,
        api_token: str,
    ) -> None:
        self._client = client
        self._api_url = api_url.rstrip("/")
        self._api_token = api_token

    @stamina.retry(
        on=(httpx.HTTPStatusError, httpx.ConnectError),
        attempts=3,
        timeout=30,
    )
    async def direct_call(
        self,
        *,
        sip: str,
        number: str,
        meta: str,
    ) -> None:
        """Initiate a direct call from SIP line to phone number.

        Args:
            sip: Manager's SIP line (e.g. "10001").
            number: Contact phone in E.164 format (e.g. "+998901234567").
            meta: Opaque string returned in webhook (e.g. "contact_123").

        Raises:
            SipNotFoundError: SIP line does not exist in Unitalk.
            SipNotReadyError: SIP line is offline or busy.
            WrongPhoneError: Phone number format is invalid.
            UnitalkError: Unknown Unitalk business error.
            httpx.HTTPStatusError: 5xx server error (after retries exhausted).
        """
        logger.info("unitalk_request", sip=sip, meta=meta)

        response = await self._client.post(
            f"{self._api_url}/phones/directCall",
            params={"sip": sip, "number": number, "meta": meta},
            headers={"Authorization": self._api_token},
        )

        if response.status_code >= 500:
            logger.warning(
                "unitalk_server_error",
                status=response.status_code,
                body=response.text,
                sip=sip,
            )
            response.raise_for_status()

        if response.status_code >= 400:
            _handle_api_error(response, sip=sip, number=number)

        logger.info(
            "unitalk_response",
            status=response.status_code,
            sip=sip,
            meta=meta,
        )

    async def check_call_history(
        self,
        *,
        phone: str,
        since: float,
    ) -> CallHistoryResult | None:
        """Check Unitalk call history for a completed call.

        Returns CallHistoryResult if call found, None otherwise.
        Swallows all errors — this is a best-effort fallback.
        """
        date_from = datetime.fromtimestamp(since, tz=UTC).strftime("%Y-%m-%d %H:%M:%S")
        try:
            response = await self._client.post(
                f"{self._api_url}/api/history/get",
                json={"exactPhone": [phone], "dateFrom": date_from},
                headers={"Authorization": self._api_token},
            )
        except Exception:
            logger.warning("history_request_error", phone_suffix=phone[-4:])
            return None

        if response.status_code != 200:
            logger.warning("history_request_failed", status=response.status_code)
            return None

        try:
            data = response.json().get("data", [])
        except (ValueError, KeyError):
            logger.warning("history_invalid_response")
            return None

        if not data:
            logger.debug("history_not_found", phone_suffix=phone[-4:])
            return None

        record = data[0]
        state = record.get("state")
        if state is None:
            logger.warning("history_missing_state", record_keys=list(record))
            return None
        result = CallHistoryResult(
            unitalk_state=state,
            seconds_talk=record.get("secondsTalk", 0),
        )
        logger.info("history_found", unitalk_state=result.unitalk_state)
        return result
