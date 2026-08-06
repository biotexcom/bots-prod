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
from typing import TYPE_CHECKING, Any, Final, get_args

import structlog

from apps.potential.repositories.redis_potential_session import (
    SCREEN_CARD,
    SCREEN_LIST,
    SCREEN_SUBMENU_A,
    SCREEN_SUBMENU_B,
)
from apps.potential.services.track_state.filter_migration import (
    parse_filter_or_default,
)
from libs.core.i18n import _lang_var, lang_preserved
from libs.lab_link import LabLinkProgram

if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractAsyncContextManager

    import asyncpg
    from aiogram import Bot

    from apps.potential.repositories.redis_potential_session import (
        PotentialUIState,
        RedisPotentialSession,
    )
    from apps.potential.services.protocols import CardFetcher, ListPageFetcher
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

# Item n: a switch re-cuts the panel of a send that is still EMPTY.
# primary-and-transition §4.3: the producer tool refuses the switch from her
# first ACCEPTED analysis; §4.4: the lab-side belt guards FILLS, not arrival.
_PROGRAM_SWITCHED: Final = "program_switched"
_LAB_PROGRAMS: Final = frozenset(get_args(LabLinkProgram.__value__))

# Every screen carries its OWN name now (owner 2026-07-30), so the mirror
# repaints exactly what she is reading — and stays out of the one screen where
# a repaint would be vandalism: the live conversation with the brain.
_REPAINTABLE: Final = frozenset(
    {SCREEN_CARD, SCREEN_SUBMENU_A, SCREEN_SUBMENU_B, SCREEN_LIST}
)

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
    # None in a container without the list provider — the LIST screen then
    # simply does not repaint (every other screen still does).
    list_fetcher: ListPageFetcher | None = None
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
        """The lab half: what changed on the potential side, repainted there.

        Two arms — her IDENTITY (item o: manager pseudonym, passport name, both
        printed on the board card and in the topic title) and her PROGRAM (item
        n: a send whose panel is still EMPTY follows the switch instead of being
        re-dispatched).

        Reschedule and cancel are NOT here on purpose: they already rebuild the
        surface through cancel_send + create_send. Doctor surfaces are out of
        scope entirely (owner: «врачей не трогай вообще»).
        """
        if deps.lab is None:
            return
        if event_type in _IDENTITY_EVENTS:
            await self._repaint_identity(deps, contact_id)
        elif event_type == _PROGRAM_SWITCHED:
            await self._rebuild_program(deps, contact_id)

    async def _rebuild_program(self, deps: MirrorDeps, contact_id: int) -> None:
        """Item n: her new program re-cuts the panel of a send whose panel is
        still empty. Read FRESH (the tool commits the column before the event),
        so two quick switches never leave the lab on the older one.

        primary-and-transition §4.4 / C1: ARRIVED sends are offered too — the
        lab-side belt now guards FILLS, not arrival, and an 'announced'-only
        query here would leave that widened belt unreachable."""
        assert deps.lab is not None  # narrowed by the caller
        row = await deps.pool.fetchrow(
            """
            SELECT s.id AS send_id, c.program_type
            FROM call_bot.lab_sends s
            JOIN call_bot.contacts c ON c.id = s.contact_id
            WHERE s.contact_id = $1 AND s.status IN ('announced', 'arrived')
            ORDER BY s.id DESC LIMIT 1
            """,
            contact_id,
        )
        if row is None:
            logger.debug(
                "mirror_lab_skipped", contact_id=contact_id, reason="no_announced_send"
            )
            return
        program = str(row["program_type"] or "")
        if program not in _LAB_PROGRAMS:
            # A program the port cannot express — the lab would raise on the
            # coercion, so the panel keeps what it has and the owner is paged.
            logger.warning(
                "mirror_lab_program_unknown", contact_id=contact_id, program=program
            )
            return
        send_id = int(row["send_id"])
        logger.info(
            "mirror_lab_rebuild_started",
            contact_id=contact_id,
            send_id=send_id,
            program=program,
        )
        await deps.lab.rebuild_send_program(send_id, program)  # type: ignore[arg-type]
        logger.info(
            "mirror_lab_rebuild_completed",
            contact_id=contact_id,
            send_id=send_id,
            program=program,
        )

    async def _repaint_identity(self, deps: MirrorDeps, contact_id: int) -> None:
        assert deps.lab is not None  # narrowed by the caller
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
        if main_msg_id is None:
            logger.debug(
                "mirror_push_skipped", contact_id=contact_id, reason="no_anchor"
            )
            return
        on_list = ui["current_screen"] == SCREEN_LIST
        if not on_list and ui["opened_contact_id"] != contact_id:
            # She is reading ANOTHER girl — nothing of hers changed on screen.
            # On the LIST there is no opened girl: the page holds many, and this
            # event belongs to one of them, so the page is repainted.
            logger.debug(
                "mirror_push_skipped", contact_id=contact_id, reason="card_not_open"
            )
            return
        screen = ui["current_screen"] or SCREEN_CARD
        if screen not in _REPAINTABLE:
            # SCREEN_DIALOG lands here: she is mid-sentence with the brain and
            # a card painted over that would be worse than a stale one.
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
        # The repaint wears the CARD OWNER's language (stamped at her own
        # screen writes), never the ambient one — this push may run inside a
        # room-language lab (or hard-RU doctor) handler (live 2026-08-01: «пришла»
        # in the lab group repainted a Russian manager's card in Uzbek). The
        # fire-and-forget render tasks copy the context at create_task time,
        # so setting it here is enough — and lang_preserved() hands the
        # surface we run inside its own language back.
        async with lang_preserved():
            _lang_var.set(ui["lang"])
            await self._render_screen(
                deps,
                ui,
                screen=screen,
                contact_id=contact_id,
                manager=int(manager_id),
                main_msg_id=main_msg_id,
            )
        logger.info(
            "mirror_push_completed",
            contact_id=contact_id,
            event_type=event_type,
            screen=screen,
        )

    async def _render_screen(
        self,
        deps: MirrorDeps,
        ui: PotentialUIState,
        *,
        screen: str,
        contact_id: int,
        manager: int,
        main_msg_id: int,
    ) -> None:
        # Imported HERE, not at module level: the render package reaches the
        # producer dialog, which imports this module's `mirror_skip` — a
        # module-level import would close that cycle at boot.
        from apps.potential.features.potential_pipeline.render.list_view import (
            fire_and_forget_list_render,
        )
        from apps.potential.features.potential_pipeline.render.main_card import (
            fire_and_forget_card_render,
        )
        from apps.potential.features.potential_pipeline.render.sub_track_a_menu import (
            fire_and_forget_sub_track_a_menu_render,
        )
        from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
            fire_and_forget_sub_track_b_menu_render,
        )

        if screen == SCREEN_LIST:
            if deps.list_fetcher is None:
                logger.debug(
                    "mirror_push_skipped", contact_id=contact_id, reason="no_list"
                )
                return
            page = await deps.list_fetcher.fetch_page(
                manager,
                # the SAME string→enum normalisation the list handlers use, so
                # a repaint can never show a differently-filtered page
                filter_=parse_filter_or_default(ui["filter"]),
                page=ui["page"],
                search_query=ui["search_query"],
            )
            fire_and_forget_list_render(deps.bot, manager, page, msg_id=main_msg_id)
        else:
            card = await deps.card_fetcher.fetch_card(
                contact_id=contact_id, telegram_id=manager
            )
            if screen == SCREEN_SUBMENU_A:
                fire_and_forget_sub_track_a_menu_render(
                    deps.bot, manager, card=card, msg_id=main_msg_id
                )
            elif screen == SCREEN_SUBMENU_B:
                fire_and_forget_sub_track_b_menu_render(
                    deps.bot, manager, card=card, msg_id=main_msg_id
                )
            else:
                fire_and_forget_card_render(
                    deps.bot,
                    manager,
                    card,
                    msg_id=main_msg_id,
                    webapp_url=deps.settings.call.webapp_url or "",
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
