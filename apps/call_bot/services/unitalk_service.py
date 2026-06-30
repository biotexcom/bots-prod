"""Unitalk telephony API client — initiates direct calls + history reader."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import httpx
import stamina
import structlog

from apps.call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)

if TYPE_CHECKING:
    from apps.call_bot.models.unitalk import HistoryCallEntry

logger = structlog.get_logger(__name__)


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
    """Initiates calls via Unitalk directCall API."""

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

        try:
            data: dict[str, Any] = response.json()
        except ValueError as exc:
            # Success body is always JSON in prod (verified live). Guard the
            # rare non-JSON case so JSONDecodeError doesn't escape unhandled
            # past CallService.call (error-handling.md §3 — no silent failure).
            raise UnitalkError(
                f"Unitalk non-JSON response: {response.status_code}"
            ) from exc

        body_status = data.get("status")
        if response.status_code >= 400 or body_status == "Error":
            _handle_api_error(response, sip=sip, number=number)

        if body_status is not None and body_status != "Success":
            # directCall is documented to return only "Success"/"Error". A
            # present-but-unrecognized status is still treated as success
            # (fail-safe), but logged at ERROR so an API drift surfaces in the
            # Telegram error topic (logging.md §5 — no silent failure) instead
            # of the trainee being silently stuck on a "звоним…" card.
            logger.error(
                "unitalk_unknown_body_status",
                body_status=body_status,
                status=response.status_code,
                sip=sip,
                meta=meta,
            )

        logger.info(
            "unitalk_response",
            status=response.status_code,
            body_status=body_status,
            sip=sip,
            meta=meta,
        )

    @stamina.retry(
        on=(httpx.HTTPStatusError, httpx.ConnectError),
        attempts=3,
        timeout=30,
    )
    async def get_call_history(
        self,
        *,
        phone: str,
        date_from: str,
        date_to: str,
    ) -> list[HistoryCallEntry]:
        """Fetch call history from Unitalk API.

        Args:
            phone: Phone number to filter (E.164).
            date_from: "YYYY-MM-DD HH:MM:SS" lower bound.
            date_to: "YYYY-MM-DD HH:MM:SS" upper bound.

        Returns:
            List of HistoryCallEntry (may be empty).

        Raises:
            UnitalkError: Non-retryable API error.
            httpx.HTTPStatusError: 5xx after retries exhausted.
        """
        from apps.call_bot.models.unitalk import HistoryCallEntry

        logger.info("unitalk_history_request", date_from=date_from)

        response = await self._client.post(
            f"{self._api_url}/history/get",
            json={
                "dateFrom": date_from,
                "dateTo": date_to,
                "limit": 5,
                "exactPhone": [phone],
            },
            headers={"Authorization": self._api_token},
        )

        if response.status_code >= 500:
            logger.warning(
                "unitalk_history_server_error",
                status=response.status_code,
                body=response.text,
            )
            response.raise_for_status()

        if response.status_code >= 400:
            data = response.json()
            raise UnitalkError(
                data.get("message", f"History API error: {response.status_code}")
            )

        data = response.json()
        calls = data.get("calls", [])
        logger.info("unitalk_history_response", count=len(calls))
        return [HistoryCallEntry.model_validate(c) for c in calls]
