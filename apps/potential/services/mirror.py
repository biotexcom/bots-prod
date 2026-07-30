"""The instant mirror: one event, every open surface repainted (fix-3 §4.8).

Live 2026-07-30: the lab pressed «Пришла», the row landed in `candidate_events`
— and the manager's open card kept showing yesterday. She had to leave the card
and come back. The DB was right; only the pixels were stale.

So every successful `candidate_events` append fires ONE hook. This module owns
the MANAGER half of the fan-out: resolve whose girl this is, ask her Redis
session what she is looking at right now, and repaint that screen in place. The
LAB half (board/topic repaints) rides the same hook — Task 9.

Three rules the code keeps:
- a mirror failure NEVER fails the write it followed (the row is committed; a
  repaint is a courtesy);
- a manager who is not looking at this girl gets nothing (no push, no noise);
- the presser's OWN events are skipped — her handler already redraws her card,
  and a second edit would repaint it underneath her finger.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

import structlog

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractAsyncContextManager

    import asyncpg
    from aiogram import Bot

    from apps.potential.repositories.redis_potential_session import (
        RedisPotentialSession,
    )
    from apps.potential.services.protocols import CardFetcher
    from libs.core.config import Settings
    from libs.lab_link import LabDispatcher

logger = structlog.get_logger(__name__)

# The manager whose own press is running right now — her card is redrawn by the
# press handler itself, so the mirror must not edit it a second time.
_mirror_skip_manager: ContextVar[int | None] = ContextVar(
    "_mirror_skip_manager", default=None
)

# What the LAB surfaces carry about a girl that the potential side can change:
# her manager's pseudonym (a transfer) and her passport name (a corrected read).
# Both are printed on the board card AND in the topic title (item o).
_IDENTITY_EVENTS: Final = frozenset({"contact_reassigned"})

# Screens rendered ONTO the same anchor message as the main card. "submenu" is
# deliberately absent: both track-A and track-B sub-cards write that one value,
# so a repaint could replace the sub-card she is reading with a different
# track's screen. Her next open reads fresh DB either way.
_CARD_SCREENS: Final = frozenset({"main", "card"})

_MIRROR_TASKS: set[asyncio.Task[None]] = set()


@contextlib.contextmanager
def mirror_skip(manager_id: int) -> Iterator[None]:
    """Suppress the mirror's DM push for ONE manager while her own press runs."""
    token = _mirror_skip_manager.set(manager_id)
    try:
        yield
    finally:
        _mirror_skip_manager.reset(token)


async def drain_pending_mirror_pushes() -> None:
    """Await every push in flight — the tests' flush."""
    if _MIRROR_TASKS:
        await asyncio.gather(*_MIRROR_TASKS, return_exceptions=True)


@dataclass(frozen=True, slots=True)
class MirrorDeps:
    """What one push needs. Resolved by the composition root (DI §5 — this
    service never touches a container itself) and handed over per push, so a
    surface that merely WRITES events does not have to know how a card is
    rendered."""

    pool: asyncpg.Pool
    bot: Bot
    session: RedisPotentialSession
    card_fetcher: CardFetcher
    settings: Settings
    # None in a container without the lab providers (unit graphs) — the lab
    # half then simply does not fire.
    lab: LabDispatcher | None = None


type MirrorDepsFactory = Callable[[], AbstractAsyncContextManager[MirrorDeps]]


class MirrorService:
    """One committed event → every open surface of that girl, repainted."""

    __slots__ = ("_deps",)

    def __init__(self, *, deps: MirrorDepsFactory) -> None:
        self._deps = deps

    async def on_event(
        self, contact_id: int, event_type: str, payload: dict[str, Any]
    ) -> None:
        """Post-commit hook — NEVER raises.

        The event it follows is already durable; a repaint that fails is a
        cosmetic loss, and turning it into an exception would fail a committed
        lab press or doctor verdict. So the whole body sits behind one catch and
        pages instead (`error-handling.md` §3 — never silent).
        """
        del payload  # the mirror repaints from FRESH state, never from the event
        try:
            await self._push(contact_id, event_type)
        except Exception:
            logger.exception(
                "mirror_push_failed", contact_id=contact_id, event_type=event_type
            )

    async def _push(self, contact_id: int, event_type: str) -> None:
        async with self._deps() as deps:
            await self._push_with(deps, contact_id, event_type)
            await self._push_lab(deps, contact_id, event_type)

    async def _push_lab(
        self, deps: MirrorDeps, contact_id: int, event_type: str
    ) -> None:
        """Item o: the lab's board card and topic title carry her manager and
        her name — a transfer or a name fix must repaint them where they stand.

        Reschedule and cancel are NOT here on purpose: they already rebuild the
        surface through cancel_send + create_send. Doctor surfaces are out of
        scope entirely (owner: «врачей не трогай вообще»).
        """
        if event_type not in _IDENTITY_EVENTS or deps.lab is None:
            return
        send_id = await deps.pool.fetchval(
            """
            SELECT id FROM call_bot.lab_sends
            WHERE contact_id = $1 AND status IN ('announced', 'arrived')
            ORDER BY id DESC LIMIT 1
            """,
            contact_id,
        )
        if send_id is None:
            logger.debug(
                "mirror_lab_skipped", contact_id=contact_id, reason="no_active_send"
            )
            return
        logger.info("mirror_lab_started", contact_id=contact_id, send_id=send_id)
        await deps.lab.repaint_identity(int(send_id))
        logger.info("mirror_lab_completed", contact_id=contact_id, send_id=send_id)

    async def _push_with(
        self, deps: MirrorDeps, contact_id: int, event_type: str
    ) -> None:
        manager_id = await deps.pool.fetchval(
            "SELECT assigned_to FROM call_bot.contacts WHERE id = $1", contact_id
        )
        if manager_id is None:
            return  # nobody owns her — nothing is open on any screen
        if _mirror_skip_manager.get() == manager_id:
            logger.debug(
                "mirror_push_skipped", contact_id=contact_id, reason="own_press"
            )
            return
        main_msg_id, ui = await deps.session.get_handler_state(int(manager_id))
        if ui["opened_contact_id"] != contact_id or main_msg_id is None:
            logger.debug(
                "mirror_push_skipped", contact_id=contact_id, reason="card_not_open"
            )
            return
        screen = ui["current_screen"]
        if screen is not None and screen not in _CARD_SCREENS:
            logger.debug(
                "mirror_push_skipped", contact_id=contact_id, reason=f"screen:{screen}"
            )
            return
        logger.info(
            "mirror_push_started",
            contact_id=contact_id,
            event_type=event_type,
            screen=screen,
        )
        # Imported HERE, not at module level: the render package reaches the
        # producer dialog, which imports this module's `mirror_skip` — a
        # module-level import would close that cycle at boot.
        from apps.potential.features.potential_pipeline.render.main_card import (
            fire_and_forget_card_render,
        )

        card = await deps.card_fetcher.fetch_card(
            contact_id=contact_id, telegram_id=int(manager_id)
        )
        fire_and_forget_card_render(
            deps.bot,
            int(manager_id),
            card,
            msg_id=main_msg_id,
            webapp_url=deps.settings.call.webapp_url or "",
        )
        logger.info(
            "mirror_push_completed",
            contact_id=contact_id,
            event_type=event_type,
            screen=screen,
        )

    def fire(self, contact_id: int, event_type: str, payload: dict[str, Any]) -> None:
        """Schedule `on_event` behind the caller — SUPERVISED (named task +
        strong reference), so the write it follows never waits on Telegram."""
        task = asyncio.create_task(
            self.on_event(contact_id, event_type, payload),
            name=f"mirror-push-{contact_id}",
        )
        _MIRROR_TASKS.add(task)
        task.add_done_callback(_MIRROR_TASKS.discard)
