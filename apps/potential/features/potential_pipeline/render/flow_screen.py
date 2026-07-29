"""Flow screen text builder — header + optional track context line.

build_flow_screen_text — renders contact header, optionally with track state line.
make_flow_screen_builder — factory returning AsyncScreenBuilder callback
for TextInputLLMConfig / DatePickerConfig / PreconfirmConfig.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, Literal

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, Message

from apps.potential.features.potential_pipeline.render.full_text_block import (
    format_full_text_block,
)
from apps.potential.features.potential_pipeline.render.header import (
    build_subcard_header,
)
from apps.potential.features.potential_pipeline.render.program_line import (
    compute_effective_program,
)
from apps.potential.features.potential_pipeline.render.track_a_line import (
    build_coke_lines,
    build_period_lines,
)
from apps.potential.features.potential_pipeline.render.track_c_line import (
    build_track_c_lines,
)
from apps.potential.features.potential_pipeline.render.track_d_line import (
    build_dif_line,
    build_flight_line,
)
from apps.potential.features.potential_pipeline.render.track_line import TrackLine
from apps.potential.models.card_data import PotentialCardData
from apps.potential.services.protocols import CardFetcher
from libs.core.errors import ContactNotFoundError
from libs.core.timezone import business_today
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb, SaveContext
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)

# The closed set of track surfaces build_flow_screen_text knows how to render.
# A Literal (not a free str) makes a typo/omission a mypy error at the call site
# instead of a silent header-only render (the failure mode bug #4 was).
type TrackContext = Literal[
    "period",
    "coke",
    "other",
    "dif",
    "flight",
    "analyses",
    "treatment",
    "doctor_1st",
    "doctor_2nd",
]


def _header_with_override(
    header: str, full_ru_override: str, full_uz_override: str
) -> str | None:
    """Bug #4 fallback: header + standalone override accordion, or None when
    there is no override text (or it renders empty) so the caller uses header."""
    if not (full_ru_override or full_uz_override):
        return None
    accordion = format_full_text_block(
        full_ru=full_ru_override, full_uz=full_uz_override
    )
    return f"{header}\n\n{accordion}" if accordion else None


def build_flow_screen_text(  # noqa: C901, PLR0912
    *,
    card: PotentialCardData,
    program_type: str | None = None,
    track_context: TrackContext | None = None,
    full_ru_override: str = "",
    full_uz_override: str = "",
) -> str:
    if program_type is None:
        program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)

    # A falsy track_context matches none of the branches below → lines stays []
    # → the single `if not lines` fallback handles it (no separate early return).
    today = business_today()
    lines: list[TrackLine] = []
    if track_context == "period":
        lines = build_period_lines(card.period, today)
    elif track_context == "coke":
        lines = build_coke_lines(card.coke, today)
    elif track_context == "other":
        lines = build_track_c_lines(card.track_c, today)
    elif track_context == "dif":
        dif_line = build_dif_line(card.track_d, today)
        if dif_line:
            lines = [dif_line]
    elif track_context == "flight":
        flight_line = build_flight_line(card.track_d, today)
        if flight_line:
            lines = [flight_line]
    elif track_context == "analyses":
        from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (  # noqa: E501
            build_analyses_lines,
        )

        lines = build_analyses_lines(card.analyses, today)
    elif track_context == "treatment":
        from apps.potential.features.potential_pipeline.render.track_b_treatment_line import (  # noqa: E501
            build_treatment_lines,
        )

        lines = build_treatment_lines(card.treatment, today)
    elif track_context == "doctor_1st":
        from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (  # noqa: E501
            build_doctor_1st_lines,
        )
        from apps.potential.services.track_state.question_state import (
            QuestionPerformer,
        )

        lines = build_doctor_1st_lines(
            card.doctor_1st,
            card.treatment,
            today,
            card.verdict_plan,
            question=card.question.for_performer(QuestionPerformer.DOCTOR_1ST),
        )
    elif track_context == "doctor_2nd":
        from apps.potential.features.potential_pipeline.render.track_b_doctor_2nd_line import (  # noqa: E501
            build_doctor_2nd_lines,
        )
        from apps.potential.services.track_state.question_state import (
            QuestionPerformer,
        )

        both_remaining = card.verdict_plan.both_doctors_remaining
        lines = build_doctor_2nd_lines(
            card.doctor_2nd,
            today,
            card.verdict_plan,
            both_remaining=both_remaining,
            question=card.question.for_performer(QuestionPerformer.DOCTOR_2ND),
        )

    if not lines:
        return (
            _header_with_override(header, full_ru_override, full_uz_override) or header
        )

    parts: list[str] = []
    for tl in lines:
        fr = full_ru_override or tl.full_ru
        fu = full_uz_override or tl.full_uz
        accordion = format_full_text_block(full_ru=fr, full_uz=fu)
        if accordion:
            parts.append(f"{tl.text}\n{accordion}")
        else:
            parts.append(tl.text)
    track_block = "\n".join(parts)
    return f"{header}\n\n{track_block}"


async def show_stage2_calendar(  # noqa: PLR0913
    *,
    bot: Bot,
    ctx: SaveContext | None = None,
    cancel_label: str,
    card_fetcher: CardFetcher,
    lang: str,
    track_context: TrackContext | None = None,
    full_ru_override: str = "",
    full_uz_override: str = "",
    telegram_id: int = 0,
    entity_id: int = 0,
    send_new: bool = False,
    title_text: str = "",
) -> Message | None:
    from libs.flows.date_picker import build_calendar

    tid = telegram_id or (ctx.telegram_id if ctx else 0)
    eid = entity_id or (ctx.entity_id if ctx else 0)
    mid = ctx.entry_msg_id if ctx else 0

    calendar = build_calendar(lang)
    kb: InlineKeyboardMarkup = await calendar.start_calendar()
    kb.inline_keyboard.append(
        [
            styled_button(
                cancel_label,
                FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                style="primary",
            ),
        ],
    )
    card = await card_fetcher.fetch_card(
        contact_id=eid,
        telegram_id=tid,
    )
    header_block = build_flow_screen_text(
        card=card,
        track_context=track_context,
        full_ru_override=full_ru_override,
        full_uz_override=full_uz_override,
    )
    text = f"{header_block}\n\n{title_text or FlowPrompts.date_picker()}"
    if send_new:
        return await bot.send_message(
            tid,
            text,
            reply_markup=kb,
            parse_mode="HTML",
        )
    await edit_message(
        bot,
        chat_id=tid,
        message_id=mid,
        text=text,
        reply_markup=kb,
    )
    return None


def make_flow_screen_builder(
    *,
    track_context: TrackContext | None = None,
) -> Callable[[int, int, Any], Awaitable[str]]:
    async def _builder(
        telegram_id: int,
        entity_id: int,
        container: Any,
    ) -> str:
        try:
            fetcher: CardFetcher = await container.get(CardFetcher)
            card = await fetcher.fetch_card(
                contact_id=entity_id,
                telegram_id=telegram_id,
            )
        except (ContactNotFoundError, OSError):
            logger.warning(
                "flow_screen_builder_fetch_failed",
                telegram_id=telegram_id,
                contact_id=entity_id,
            )
            return ""
        return build_flow_screen_text(card=card, track_context=track_context)

    return _builder
