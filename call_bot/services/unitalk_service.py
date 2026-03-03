"""Unitalk telephony API client — initiates direct calls."""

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
        response = await self._client.post(
            f"{self._api_url}/phones/directCall",
            params={"sip": sip, "number": number, "meta": meta},
            headers={"Authorization": self._api_token},
        )

        if response.status_code >= 500:
            response.raise_for_status()

        if response.status_code >= 400:
            self._handle_api_error(response, sip=sip, number=number)

        logger.info("call_initiated", sip=sip, meta=meta)

    def _handle_api_error(
        self,
        response: httpx.Response,
        *,
        sip: str,
        number: str,
    ) -> None:
        """Map Unitalk error response to domain exception."""
        data: dict[str, Any] = response.json()
        message = data.get("message", "")

        if message == "Sip not found":
            raise SipNotFoundError(sip=sip)
        if message == "Sip not ready":
            raise SipNotReadyError(sip=sip)
        if message == "Wrong phone":
            raise WrongPhoneError(phone=number)

        raise UnitalkError(message or f"Unitalk API error: {response.status_code}")
