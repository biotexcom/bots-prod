"""CallService — call initiation + history refresh."""

import time
from datetime import datetime, timedelta

import httpx
import structlog

from apps.call_bot.errors import (
    SipNotFoundError,
    SipNotReadyError,
    UnitalkError,
    WrongPhoneError,
)
from apps.call_bot.models.call_state import ContactState
from apps.call_bot.models.enums import CallError, Disposition
from apps.call_bot.models.refresh_result import RefreshResult
from apps.call_bot.repositories.protocols import (
    ContactCallMarker,
    ContactDispositionWriter,
)
from apps.call_bot.repositories.redis_call_state import RedisCallState
from apps.call_bot.services.protocols import CallHistoryReader, CallInitiator
from libs.core.i18n import _lang_var
from libs.core.timezone import KYIV, now_kyiv
from libs.repositories.protocols import ManagerAuthChecker

logger = structlog.get_logger(__name__)


class CallService:
    """Call initiation and history refresh logic."""

    __slots__ = (
        "_call_history",
        "_call_initiator",
        "_call_marker",
        "_call_state",
        "_disposition_writer",
        "_manager_reader",
    )

    def __init__(
        self,
        call_initiator: CallInitiator,
        call_history: CallHistoryReader,
        call_state: RedisCallState,
        call_marker: ContactCallMarker,
        disposition_writer: ContactDispositionWriter,
        manager_reader: ManagerAuthChecker,
    ) -> None:
        self._call_initiator = call_initiator
        self._call_history = call_history
        self._call_state = call_state
        self._call_marker = call_marker
        self._disposition_writer = disposition_writer
        self._manager_reader = manager_reader

    async def call(
        self,
        telegram_id: int,
        contact_id: int,
        phone: str,
    ) -> ContactState:
        """Initiate call. Returns ContactState (CALLING or ERROR)."""
        manager = await self._manager_reader.get_by_telegram_id(telegram_id)
        sip_line = manager.sip_line if manager else None

        if sip_line is None:
            logger.warning("call_error", contact_id=contact_id, reason="no_sip_line")
            await self._call_state.set_error(
                telegram_id,
                contact_id,
                CallError.SIP_NOT_FOUND,
            )
            return ContactState(before_call_error=CallError.SIP_NOT_FOUND)

        try:
            await self._call_initiator.direct_call(
                sip=sip_line,
                number=phone,
                meta=f"{contact_id}:{telegram_id}",
            )
        except SipNotFoundError:
            logger.error("call_error", contact_id=contact_id, reason="sip_not_found")
            error = CallError.SIP_NOT_FOUND
        except SipNotReadyError:
            logger.warning(
                "call_error",
                contact_id=contact_id,
                reason="sip_not_ready",
            )
            error = CallError.SIP_BUSY
        except WrongPhoneError:
            logger.error("call_error_wrong_phone", contact_id=contact_id)
            error = CallError.WRONG_PHONE
        except UnitalkError as exc:
            logger.error(
                "unitalk_call_failed",
                contact_id=contact_id,
                error=str(exc),
            )
            error = CallError.API_DOWN
        else:
            error = None  # type: ignore[assignment]

        if error is not None:
            if error == CallError.WRONG_PHONE:
                await self._disposition_writer.move_to_trash(
                    contact_id,
                    trash_reason=Disposition.WRONG_NUMBER.value,
                    trashed_by=0,
                )
                # Bot-set итог: mirror synchronously so the batch list marks her
                # готово + red from Redis only. Must run before the handler's
                # fire-and-forget render (no race).
                await self._call_state.set_disposition(
                    telegram_id, contact_id, Disposition.WRONG_NUMBER.value
                )
            await self._call_state.set_error(telegram_id, contact_id, error)
            return ContactState(before_call_error=error)

        now = time.time()
        lang = _lang_var.get()
        await self._call_state.set_calling(
            telegram_id,
            contact_id,
            phone,
            now,
            lang=lang,
        )
        logger.info("call_initiated", contact_id=contact_id, telegram_id=telegram_id)
        return ContactState(started_at=now, phone=phone)

    async def refresh(  # noqa: C901
        self,
        telegram_id: int,
        contact_id: int,
    ) -> RefreshResult:
        """Check call result via History API. Returns RefreshResult."""
        state = await self._call_state.get_state(telegram_id, contact_id)

        if state.started_at is None:
            return RefreshResult()
        if state.result is not None:
            # Webhook already stored the result but its card render failed
            # (transient network error). Re-render so the stale "call in
            # progress" card shows the real result. History API is NOT called.
            logger.info(
                "refresh_rerender_stored_result",
                contact_id=contact_id,
                result=state.result,
            )
            return RefreshResult(state_changed=True)

        now = time.time()
        if now - state.started_at < 5:
            return RefreshResult(too_early=True)

        phone = state.phone
        if not phone:
            logger.error("refresh_no_phone", contact_id=contact_id)
            return RefreshResult()

        started_kyiv = datetime.fromtimestamp(state.started_at, tz=KYIV)
        date_from = (started_kyiv - timedelta(minutes=5)).strftime(
            "%Y-%m-%d %H:%M:%S",
        )
        current_kyiv = now_kyiv()
        date_to = (current_kyiv + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")

        try:
            entries = await self._call_history.get_call_history(
                phone=phone,
                date_from=date_from,
                date_to=date_to,
            )
        except (UnitalkError, httpx.HTTPStatusError):
            logger.exception("history_check_failed", contact_id=contact_id)
            return RefreshResult(api_error=True)

        phone_stripped = phone.lstrip("+")
        my_entries = [e for e in entries if phone_stripped in e.to]

        final = None
        for entry in my_entries:
            if entry.state is not None and entry.seconds_full_time > 0:
                final = entry
                break

        if final is not None:
            assert final.state is not None
            await self._call_state.set_result(
                telegram_id,
                contact_id,
                final.state,
                final.seconds_talk,
                cause=final.cause,
            )
            if final.state not in {"NOMONEY", "BUSYOUT"}:
                await self._call_marker.mark_called(
                    contact_id, final.state, cause=final.cause
                )
            logger.info(
                "refresh_result_found",
                contact_id=contact_id,
                state=final.state,
                cause=final.cause,
            )
            return RefreshResult(state_changed=True)

        if my_entries:
            return RefreshResult(still_calling=True)

        await self._call_state.clear_calling(telegram_id, contact_id)
        logger.warning("call_lost", contact_id=contact_id)
        return RefreshResult(state_changed=True)
