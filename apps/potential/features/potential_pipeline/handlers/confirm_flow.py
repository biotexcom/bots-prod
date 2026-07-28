"""Shared bodies of the potential-pipeline confirm flows (handlers-potential.md §33/37).

Three handler bodies were literal duplicates across the text→calendar flows (T1
found them via the reuse probe 2026-07-27; T1b widened the family — count the
callers, don't trust a written number): the stage-1 CANCEL, the stage-1 CONFIRM
hand-off to the calendar, and the stage-2 CANCEL. They live here once.

Every flow keeps its OWN decorators, its ``@inject`` signature and its registration
order — only the body delegates here. What genuinely differs never moved: the
stage-2 save (each one injects a different Dishka service, and handler annotations
are static — dependency-injection.md §5 forbids reaching them via ``container.get``)
and the stage-1 input (per-flow ``existing_text`` merge and event context).
"""

from __future__ import annotations

import contextlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import CallbackQuery

from apps.potential.features.potential_pipeline.render.flow_screen import (
    TrackContext,
    show_stage2_calendar,
)
from apps.potential.features.potential_pipeline.render.sub_coke import (
    fire_and_forget_sub_coke_render,
)
from apps.potential.features.potential_pipeline.render.sub_other import (
    fire_and_forget_sub_other_render,
)
from apps.potential.features.potential_pipeline.render.sub_period import (
    fire_and_forget_sub_period_render,
)
from apps.potential.flows.text_input_cli import handle_confirm_callback
from apps.potential.models.card_data import PotentialCardData
from apps.potential.services.protocols import CardFetcher
from libs.core.i18n import _lang_var
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)

_TG_ERRORS = (TelegramBadRequest, TelegramNotFound)


class SubCardRender(Protocol):
    """Re-render the sub-card a cancelled flow returns to (§33)."""

    # A Protocol, not a bare `Callable[..., None]`: the three renders that also take
    # their own track state get a typed adapter below instead of a loose callable.

    def __call__(
        self,
        bot: Bot,
        telegram_id: int,
        *,
        card: PotentialCardData,
        msg_id: int,
    ) -> None: ...


def render_sub_coke(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
) -> None:
    """`SubCardRender` adapter — the coke sub-card render also takes its own state."""
    fire_and_forget_sub_coke_render(
        bot,
        telegram_id,
        card=card,
        state=card.coke,
        msg_id=msg_id,
    )


def render_sub_period(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
) -> None:
    """`SubCardRender` adapter — the period sub-card render also takes its own state."""
    fire_and_forget_sub_period_render(
        bot,
        telegram_id,
        card=card,
        state=card.period,
        msg_id=msg_id,
    )


def render_sub_other(
    bot: Bot,
    telegram_id: int,
    *,
    card: PotentialCardData,
    msg_id: int,
) -> None:
    """`SubCardRender` adapter — the Other sub-card render also takes its own state."""
    fire_and_forget_sub_other_render(
        bot,
        telegram_id,
        card=card,
        state=card.track_c,
        msg_id=msg_id,
    )


async def cancel_stage1_to_subcard(
    cb: CallbackQuery,
    state: FSMContext,
    card_fetcher: CardFetcher,
    bot: Bot,
    *,
    render: SubCardRender,
) -> None:
    """Stage-1 ◀: drop the state, clear the CLI clutter, re-render the sub-card."""
    assert cb.from_user is not None
    data = await state.get_data()
    telegram_id = cb.from_user.id
    entity_id = int(data.get("contact_id", 0))
    entry_msg_id = int(data.get("entry_msg_id", 0))
    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    # Same analytics key as every other flow — never forked per stage;
    # contact_id + the bound contextvars attribute it.
    logger.info(
        "normalizer_cancelled",
        tid=telegram_id,
        contact_id=entity_id,
        correction_count=int(data.get("correction_count", 0)),
    )
    # §33: set_state(None), never clear() — the re-render reads the FSM data below.
    await state.set_state(None)
    if cli_msg_ids:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.delete_messages(telegram_id, cli_msg_ids)
    card = await card_fetcher.fetch_card(
        contact_id=entity_id,
        telegram_id=telegram_id,
    )
    render(bot, telegram_id, card=card, msg_id=entry_msg_id)


async def cancel_stage2_to_subcard(
    cb: CallbackQuery,
    state: FSMContext,
    card_fetcher: CardFetcher,
    bot: Bot,
    *,
    render: SubCardRender,
) -> None:
    """Stage-2 ◀: same return as stage 1, with the calendar message in the clutter."""
    assert cb.from_user is not None
    data = await state.get_data()
    telegram_id = cb.from_user.id
    entity_id = int(data.get("contact_id", 0))
    entry_msg_id = int(data.get("entry_msg_id", 0))
    calendar_msg_id = int(data.get("calendar_msg_id", 0))
    cli_msg_ids: list[int] = list(data.get("cli_msg_ids", []))
    await state.set_state(None)
    delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
    if delete_ids:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.delete_messages(telegram_id, delete_ids)
    card = await card_fetcher.fetch_card(
        contact_id=entity_id,
        telegram_id=telegram_id,
    )
    render(bot, telegram_id, card=card, msg_id=entry_msg_id)


def stashed_importance(data: Mapping[str, Any]) -> bool | None:
    """The brain's materiality judgment stashed at stage 1 (fix-6 T5).

    `None` = the brain judged nothing (an older flow, a manual entry), and
    `extend_action_payload` keeps its legacy «he typed something» derivation.
    """
    value = data.get("reason_important")
    return None if value is None else bool(value)


@dataclass(frozen=True, slots=True)
class CalendarHandoff:
    """Where stage 1 stashes its text and which calendar screen follows it (§37)."""

    next_state: State
    track_context: TrackContext
    title_text: str
    stash_ru_key: str
    stash_uz_key: str
    extra_stash: Mapping[str, object] | None = None


async def confirm_stage1_to_calendar(
    cb: CallbackQuery,
    state: FSMContext,
    bot: Bot,
    card_fetcher: CardFetcher,
    process_manager: ClaudeProcessManager,
    handoff: CalendarHandoff,
) -> None:
    """Stage-1 ✅: stash the text (§37 — zero DB writes), then show the calendar."""
    ctx = await handle_confirm_callback(cb, state, bot, process_manager)
    if ctx is None:
        return
    # `Any` only at the aiogram boundary: FSM data is a heterogeneous store and
    # `update_data(**kwargs: Any)` is its signature. The public field stays tight.
    stash: dict[str, Any] = {
        handoff.stash_ru_key: ctx.full_ru,
        handoff.stash_uz_key: ctx.full_uz,
        # fix-6 T5: the brain's materiality judgment travels WITH its words —
        # one key for every compound flow, read again at the stage-2 save.
        "reason_important": ctx.important,
    }
    if handoff.extra_stash:
        stash.update(handoff.extra_stash)
    await state.update_data(**stash)
    await state.set_state(handoff.next_state)
    calendar_msg = await show_stage2_calendar(
        bot=bot,
        cancel_label=FlowPrompts.calendar_cancel_label(),
        card_fetcher=card_fetcher,
        lang=_lang_var.get(),
        track_context=handoff.track_context,
        full_ru_override=ctx.full_ru,
        full_uz_override=ctx.full_uz,
        telegram_id=ctx.telegram_id,
        entity_id=ctx.entity_id,
        send_new=True,
        title_text=handoff.title_text,
    )
    if calendar_msg:
        await state.update_data(calendar_msg_id=calendar_msg.message_id)


__all__ = [
    "CalendarHandoff",
    "SubCardRender",
    "cancel_stage1_to_subcard",
    "cancel_stage2_to_subcard",
    "confirm_stage1_to_calendar",
    "render_sub_coke",
    "render_sub_other",
    "render_sub_period",
]
