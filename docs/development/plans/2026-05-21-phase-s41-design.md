# Phase S41 — Track B remaining S40 compliance fixes (design)

## Goal

Fix the 6 bugs from S40 that were not implemented. All are S36 spec compliance issues.

**Source of truth:** `docs/plans/2026-05-19-phase-s36-design.md`
**Parent phase:** `docs/plans/2026-05-20-phase-s40-design.md` (bugs 8, 11, 12, 13, 15, 21)

**Rule: 1 bug = 1 task.** No grouping. Each bug is fully self-contained with exact before/after code.

---

## Bug 8 — ❌ Не пришла: single-step → compound LLM→calendar

**S36 spec (line 289):** `❌ Не пришла → LLM (reason) → calendar (when) → analyses CLOSED_NEGATIVE → main card`

**Сейчас:** одношаговый flow — LLM текст → сразу save. `closed_at = ev.created_at.date()` (момент записи).

**После:** compound 2-stage (LLM → calendar). `closed_at = cancel_date` из календаря trainee.

**Эталон:** `verdict_rejected_flow.py` — идентичный паттерн compound 2-stage.

### Файл 1: `potential/services/protocols.py:256-270`

**BEFORE:**
```python
@runtime_checkable
class AnalysesNoShowCanceller(Protocol):
    async def cancel_analyses_no_show(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...
```

**AFTER:**
```python
@runtime_checkable
class AnalysesNoShowCanceller(Protocol):
    async def cancel_analyses_no_show(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        cancel_date: date,
        short_ru: str,
        short_uz: str,
        original_lang: Literal["ru", "uz"],
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int: ...
```

Добавлена строка `cancel_date: date` после `previous_event_id`. `from datetime import date` уже есть в файле.

### Файл 2: `potential/services/analysis_service.py:184-218`

**BEFORE:**
```python
    async def cancel_analyses_no_show(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.NO_SHOW.value,
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru or short_ru,
                "full_uz": full_uz or short_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
```

**AFTER:**
```python
    async def cancel_analyses_no_show(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        cancel_date: date,
        short_ru: str,
        short_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        full_ru: str = "",
        full_uz: str = "",
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.NO_SHOW.value,
                "cancel_date": cancel_date.isoformat(),
                "short_ru": short_ru,
                "short_uz": short_uz,
                "full_ru": full_ru or short_ru,
                "full_uz": full_uz or short_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
```

Два изменения: `cancel_date: date` в сигнатуре + `"cancel_date": cancel_date.isoformat()` в payload.

### Файл 3: `potential/services/track_state/compute_analyses.py:81-96`

**BEFORE:**
```python
        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            if rc != ReasonCode.NO_SHOW.value or appointment_event_id is None:
                continue
            chain_ids = set()
            appointment_event_id = None
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                appointment_date=state.appointment_date,
                is_retake=state.is_retake,
                closed_at=ev.created_at.date(),
                closed_reason_code=rc,
                full_ru=str(p.get("full_ru", "")),
                full_uz=str(p.get("full_uz", "")),
            )
```

**AFTER:**
```python
        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            if rc != ReasonCode.NO_SHOW.value or appointment_event_id is None:
                continue
            chain_ids = set()
            appointment_event_id = None
            raw_cancel = p.get("cancel_date")
            closed_at = parse_iso_date(str(raw_cancel)) if raw_cancel else ev.created_at.date()
            state = AnalysesState(
                kind=TrackBStageKind.CLOSED_NEGATIVE,
                appointment_date=state.appointment_date,
                is_retake=state.is_retake,
                closed_at=closed_at,
                closed_reason_code=rc,
                full_ru=str(p.get("full_ru", "")),
                full_uz=str(p.get("full_uz", "")),
            )
```

Fallback на `ev.created_at.date()` — обратная совместимость со старыми ивентами без `cancel_date`.

### Файл 4: `potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py` — ПОЛНАЯ ЗАМЕНА

Текущий файл: 161 строка, одношаговый. Заменить целиком.

**AFTER — полный файл:**
```python
"""[❌ Не пришла] compound 2-stage flow: LLM → calendar → CLOSED_NEGATIVE.

Stage 1 writes ZERO DB events (partial-flow safety). Stage 2 calls
cancel_analyses_no_show with the chosen cancel_date.
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.templates.flows import FlowPrompts, flow_prompt_text_input
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
    show_stage2_calendar,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    fire_and_forget_sub_analyses_waiting_render,
)
from potential.services.protocols import (
    AnalysesNoShowCanceller,
    CardFetcher,
    LLMNormalizer,
)

logger = structlog.get_logger(__name__)


class AnalysesCancelSG(StatesGroup):
    waiting_input = State()
    waiting_date = State()


def create_analyses_cancel_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=AnalysesCancelSG,
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.WAITING_NO_SHOW),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="analyses"),
    )
    parent = Router(name="analyses_cancel_flow")
    parent.include_router(create_text_input_llm_router(config))

    # ===== Stage 1: LLM text → stash in FSM → show calendar =====

    @parent.message(AnalysesCancelSG.waiting_input, F.text)
    @inject
    async def on_input_stage1(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_b.appointment_event_id
        if prev is None:
            logger.warning(
                "analyses_cancel_no_active_appointment",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            return
        if ctx.llm_failed:
            await state.clear()
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_analyses_waiting_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            short_ru=ctx.short_ru,
            short_uz=ctx.short_uz,
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
            previous_event_id=prev,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )
        await state.set_state(AnalysesCancelSG.waiting_date)
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="analyses",
        )
        logger.info(
            "analyses_cancel_stage1_to_calendar",
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
        )

    # ===== Stage 1 CANCEL: text-input → restore sub-analyses-waiting =====

    @parent.callback_query(
        StateFilter(AnalysesCancelSG.waiting_input),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage1_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    # ===== Stage 2: calendar → save cancel_date → render main card =====

    @parent.callback_query(
        StateFilter(AnalysesCancelSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        canceller: FromDishka[AnalysesNoShowCanceller],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        previous_event_id = int(data.get("previous_event_id", 0))
        if not entity_id or not previous_event_id:
            logger.warning(
                "analyses_cancel_stage2_missing_fsm_data",
                telegram_id=telegram_id,
                contact_id=entity_id,
                previous_event_id=previous_event_id,
            )
            await state.clear()
            return
        short_ru = str(data.get("short_ru", ""))
        short_uz = str(data.get("short_uz", ""))
        full_ru = str(data.get("full_ru", short_ru))
        full_uz = str(data.get("full_uz", short_uz))
        original_lang = str(data.get("original_lang", "ru"))
        normalized_by_llm = bool(data.get("normalized_by_llm", False))
        await state.clear()
        await canceller.cancel_analyses_no_show(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=previous_event_id,
            cancel_date=chosen.date(),
            short_ru=short_ru,
            short_uz=short_uz,
            original_lang=original_lang,
            normalized_by_llm=normalized_by_llm,
            full_ru=full_ru,
            full_uz=full_uz,
        )
        logger.info(
            "analyses_cancel_saved_via_calendar",
            telegram_id=telegram_id,
            contact_id=entity_id,
            cancel_date=chosen.date().isoformat(),
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url or "",
        )

    # ===== Stage 2 CANCEL: calendar → restore sub-analyses-waiting =====

    @parent.callback_query(
        StateFilter(AnalysesCancelSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_analyses_waiting_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["AnalysesCancelSG", "create_analyses_cancel_flow_router"]
```

### Побочные эффекты

1. **Content filter drift-lock** — `AnalysesCancelSG.waiting_date` это calendar state, не text input. Content filter registration НЕ нужна (calendar использует callback_query, не message).
2. **Cancel handler StateFilter drift-lock** — `test_cancel_handlers_have_state_filter.py` уже проверяет `waiting_input`. Новые cancel handlers для `waiting_date` используют `StateFilter(AnalysesCancelSG.waiting_date)` — drift-lock test может потребовать обновления счётчика.
3. **Render drain** — compound flow не добавляет новых fire-and-forget render модулей. Drain registry не меняется.
4. **Обратная совместимость payload** — старые ивенты без `cancel_date` обработаются через fallback `ev.created_at.date()` в compute_analyses.

---

## Bug 11 — Doctor_2nd ❌ Не подходит: single-step → compound LLM→calendar

**S36 spec (line 2853):** `❌ Не подходит → LLM (reason) → calendar (date) → downgrade`
**S36 spec (line 3041):** `doctor_2nd rejection does NOT trigger GLOBAL STOP. Only downgrades program visually.`

**Сейчас:** одношаговый — LLM → сразу save. `donor_expected_at = card.track_b.donor_verdict_at or business_today()` (line 115).

**После:** compound 2-stage. `donor_expected_at = chosen.date()` из календаря.

**Сервис НЕ меняется** — `record_donor_verdict` уже принимает `donor_expected_at: date`.
**Downgrade уже работает** — `compute_effective_program` (program_line.py:20-30) видит `ANALYSIS_DONOR_RESULT(verdict='rejected')` → возвращает `"surrogate"`. Никаких изменений в рендере.
**GLOBAL STOP НЕ нужен** — S36 line 3041 explicitly says no.

**Cancel navigation:** Stage 1/2 cancel → `fire_and_forget_sub_donor_verdict_render`

### Файл 1 (единственный): `handlers/track_b/donor_verdict_rejected_flow.py` — ПОЛНАЯ ЗАМЕНА

**AFTER — полный файл:**
```python
"""[❌ Не подходит] compound 2-stage flow: LLM → calendar → donor rejected.

Stage 1 writes ZERO DB events (partial-flow safety). Stage 2 calls
record_donor_verdict with the chosen donor_expected_at date.
Doctor_2nd rejection does NOT trigger GLOBAL STOP (S36 line 3041).
"""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import build_calendar
from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    TextInputLLMConfig,
    create_text_input_llm_router,
    normalize_text_input,
)
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.templates.flows import FlowPrompts, flow_prompt_text_input
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    make_flow_screen_builder,
    show_stage2_calendar,
)
from potential.features.potential_pipeline.render.llm_error_banner import (
    format_llm_error_banner,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    fire_and_forget_sub_donor_verdict_render,
)
from potential.services.protocols import (
    CardFetcher,
    DonorVerdictRecorder,
    LLMNormalizer,
)

logger = structlog.get_logger(__name__)


class DonorVerdictRejectedSG(StatesGroup):
    waiting_input = State()
    waiting_date = State()


def create_donor_verdict_rejected_flow_router() -> Router:
    config = TextInputLLMConfig(
        states=DonorVerdictRejectedSG,
        entry_filter=TrackBSub.filter(
            F.action == TrackBSubAction.DONOR_REJECTED,
        ),
        prompt_text=flow_prompt_text_input,
        btn_cancel_label=FlowPrompts.flow_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="doctor_2nd"),
    )
    parent = Router(name="donor_verdict_rejected_flow")
    parent.include_router(create_text_input_llm_router(config))

    # ===== Stage 1: LLM text → stash in FSM → show calendar =====

    @parent.message(DonorVerdictRejectedSG.waiting_input, F.text)
    @inject
    async def on_input_stage1(
        msg: Message,
        state: FSMContext,
        llm: FromDishka[LLMNormalizer],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await normalize_text_input(msg, state, llm)
        card = await card_fetcher.fetch_card(
            contact_id=ctx.entity_id,
            telegram_id=ctx.telegram_id,
        )
        prev = card.track_b.analysis_result_event_id
        if prev is None:
            logger.warning(
                "donor_verdict_rejected_no_analysis_result",
                telegram_id=ctx.telegram_id,
                contact_id=ctx.entity_id,
            )
            await state.clear()
            fire_and_forget_sub_donor_verdict_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
            )
            return
        if ctx.llm_failed:
            await state.clear()
            banner = format_llm_error_banner(ctx.error_category or "transient")
            fire_and_forget_sub_donor_verdict_render(
                bot,
                ctx.telegram_id,
                card=card,
                state=card.track_b,
                msg_id=ctx.entry_msg_id,
                error_banner=banner,
            )
            return
        await state.update_data(
            short_ru=ctx.short_ru,
            short_uz=ctx.short_uz,
            full_ru=ctx.full_ru,
            full_uz=ctx.full_uz,
            previous_event_id=prev,
            original_lang=ctx.original_lang,
            normalized_by_llm=ctx.normalized_by_llm,
        )
        await state.set_state(DonorVerdictRejectedSG.waiting_date)
        await show_stage2_calendar(
            bot=bot,
            ctx=ctx,
            cancel_label=FlowPrompts.calendar_cancel_label(),
            card_fetcher=card_fetcher,
            lang=_lang_var.get(),
            track_context="doctor_2nd",
        )
        logger.info(
            "donor_verdict_rejected_stage1_to_calendar",
            telegram_id=ctx.telegram_id,
            contact_id=ctx.entity_id,
        )

    # ===== Stage 1 CANCEL: text-input → restore sub-donor-verdict =====

    @parent.callback_query(
        StateFilter(DonorVerdictRejectedSG.waiting_input),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage1_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_donor_verdict_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    # ===== Stage 2: calendar → save donor_expected_at → render main card =====

    @parent.callback_query(
        StateFilter(DonorVerdictRejectedSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        recorder: FromDishka[DonorVerdictRecorder],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen is not None
        assert cb.from_user is not None
        telegram_id = cb.from_user.id
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        previous_event_id = int(data.get("previous_event_id", 0))
        if not entity_id or not previous_event_id:
            logger.warning(
                "donor_verdict_rejected_stage2_missing_fsm_data",
                telegram_id=telegram_id,
                contact_id=entity_id,
                previous_event_id=previous_event_id,
            )
            await state.clear()
            return
        short_ru = str(data.get("short_ru", ""))
        short_uz = str(data.get("short_uz", ""))
        full_ru = str(data.get("full_ru", short_ru))
        full_uz = str(data.get("full_uz", short_uz))
        original_lang = str(data.get("original_lang", "ru"))
        normalized_by_llm = bool(data.get("normalized_by_llm", False))
        await state.clear()
        await recorder.record_donor_verdict(
            contact_id=entity_id,
            telegram_id=telegram_id,
            previous_event_id=previous_event_id,
            verdict="rejected",
            donor_expected_at=chosen.date(),
            short_ru=short_ru,
            short_uz=short_uz,
            original_lang=original_lang,
            normalized_by_llm=normalized_by_llm,
            full_ru=full_ru,
            full_uz=full_uz,
        )
        logger.info(
            "donor_verdict_rejected_saved_via_calendar",
            telegram_id=telegram_id,
            contact_id=entity_id,
            donor_expected_at=chosen.date().isoformat(),
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url or "",
        )

    # ===== Stage 2 CANCEL: calendar → restore sub-donor-verdict =====

    @parent.callback_query(
        StateFilter(DonorVerdictRejectedSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_donor_verdict_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=entry_msg_id,
        )

    return parent


__all__ = ["DonorVerdictRejectedSG", "create_donor_verdict_rejected_flow_router"]
```

### Побочные эффекты

1. **Content filter** — `DonorVerdictRejectedSG.waiting_date` = calendar state, не text input. Registration НЕ нужна.
2. **Cancel handler StateFilter drift-lock** — может потребовать обновления счётчика.
3. **Сервис / protocol / compute** — НИЧЕГО НЕ МЕНЯЕТСЯ. Только handler.

---

## Bug 12 — Treatment 🟢 Готова: retake → calendar → CLOSED_SUCCESS

**S36 spec (line 319):** `🟢 Готова → treatment CLOSED_SUCCESS → main card`
**User decision:** calendar picker для выбора completion_date.

**Сейчас:** `sub_treatment.py:75` маппит `btn_done()` → `TREATMENT_RETAKE`. Handler `treatment_retake_picker.py` вызывает `enter_analyses_picker(is_retake=True)` — начинает НОВЫЙ цикл анализов вместо закрытия treatment.

**После:** Новый action `TREATMENT_DONE`. Новый handler — calendar picker → `complete_treatment(completion_date)` → main card.

**Эталон:** `analyses_submit.py` — calendar-only flow (без LLM).

### Файл 1: `potential/features/potential_pipeline/callbacks.py:220-225`

**BEFORE:**
```python
    # Sub-treatment card:
    TREATMENT_RETAKE = "treatment_retake"  # [🧪 Пересдача]
    TREATMENT_PROLONG = "treatment_prolong"  # [📅 Продлить]
    TREATMENT_RESCHEDULE = "treatment_reschedule"  # [📅 Перенести] — S14 Task 10.4
    TREATMENT_CANCEL = "treatment_cancel"  # [❌ Не лечилась]
    TREATMENT_BACK = "treatment_back"  # [◀ Назад]
```

**AFTER:**
```python
    # Sub-treatment card:
    TREATMENT_DONE = "treatment_done"  # [🟢 Готова] → calendar → CLOSED_SUCCESS
    TREATMENT_RETAKE = "treatment_retake"  # [🧪 Пересдача]
    TREATMENT_PROLONG = "treatment_prolong"  # [📅 Продлить]
    TREATMENT_RESCHEDULE = "treatment_reschedule"  # [📅 Перенести] — S14 Task 10.4
    TREATMENT_CANCEL = "treatment_cancel"  # [❌ Не лечилась]
    TREATMENT_BACK = "treatment_back"  # [◀ Назад]
```

Добавлена строка `TREATMENT_DONE`.

### Файл 2: `potential/features/potential_pipeline/render/sub_treatment.py:75`

**BEFORE:**
```python
                _btn(t.btn_done(), A.TREATMENT_RETAKE, contact_id=cid),
```

**AFTER:**
```python
                _btn(t.btn_done(), A.TREATMENT_DONE, contact_id=cid),
```

Одна строка — смена action.

### Файл 3: `potential/services/protocols.py` — новый Protocol

Добавить после `AnalysesNoShowCanceller` (примерно line 272):

**AFTER (новый блок):**
```python
@runtime_checkable
class TreatmentCompleter(Protocol):
    async def complete_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        completion_date: date,
    ) -> int: ...
```

### Файл 4: `potential/services/analysis_service.py` — новый метод

Добавить после `cancel_analyses_no_show` (примерно line 218):

**AFTER (новый метод):**
```python
    async def complete_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        completion_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "reason_code": "treatment_completed",
                "completion_date": completion_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info(
            "treatment_completed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
            completion_date=completion_date.isoformat(),
        )
        return eid
```

Также добавить `TreatmentCompleter` в `AnyOf` в provider (как добавлены другие narrow protocols).

### Файл 5: `potential/services/track_state/compute_treatment.py:99-115`

**BEFORE:**
```python
            elif rc == _TREATMENT_COMPLETED:
                chain_ids = set()
                treatment_event_id = None
                state = TreatmentState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    treatment_end_date=state.treatment_end_date,
                    closed_at=ev.created_at.date(),
                    short_ru=state.short_ru,
                    short_uz=state.short_uz,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                )
```

**AFTER:**
```python
            elif rc == _TREATMENT_COMPLETED:
                chain_ids = set()
                treatment_event_id = None
                raw_completion = p.get("completion_date")
                closed_at = parse_iso_date(str(raw_completion)) if raw_completion else ev.created_at.date()
                state = TreatmentState(
                    kind=TrackBStageKind.CLOSED_SUCCESS,
                    treatment_end_date=state.treatment_end_date,
                    closed_at=closed_at,
                    short_ru=state.short_ru,
                    short_uz=state.short_uz,
                    full_ru=state.full_ru,
                    full_uz=state.full_uz,
                )
```

Fallback на `ev.created_at.date()` — обратная совместимость.

### Файл 6: `potential/features/potential_pipeline/render/track_b_treatment_line.py:34-35`

**BEFORE:**
```python
    if state.kind == TrackBStageKind.CLOSED_SUCCESS:
        d = state.treatment_end_date or state.closed_at
```

**AFTER:**
```python
    if state.kind == TrackBStageKind.CLOSED_SUCCESS:
        d = state.closed_at or state.treatment_end_date
```

Приоритет `closed_at` (дата из календаря) над `treatment_end_date` (end date лечения).

### Файл 7: `potential/features/potential_pipeline/handlers/track_b/treatment_done_picker.py` — НОВЫЙ ФАЙЛ

Полный файл по паттерну `analyses_submit.py`:

```python
"""[🟢 Готова] → calendar → treatment CLOSED_SUCCESS → main card (S41 Bug 12)."""

from __future__ import annotations

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, Message
from dishka import FromDishka
from dishka.integrations.aiogram import inject

from libs.config import Settings
from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    create_date_picker_router,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.calendar import CalendarCallback
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts
from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)
from potential.features.potential_pipeline.render.flow_screen import (
    build_flow_screen_text,
    make_flow_screen_builder,
)
from potential.features.potential_pipeline.render.main_card import (
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    fire_and_forget_sub_treatment_render,
)
from potential.services.protocols import CardFetcher, TreatmentCompleter

logger = structlog.get_logger(__name__)


class TreatmentDoneSG(StatesGroup):
    waiting_date = State()


class _NeverEntry(Filter):
    async def __call__(self, _event: CallbackQuery) -> bool:
        return False


async def _title_text(telegram_id: int, entity_id: int, lang: str) -> str:
    _ = telegram_id, entity_id, lang
    return FlowPrompts.date_picker()


def create_treatment_done_router() -> Router:
    config = DatePickerConfig(
        states=TreatmentDoneSG,
        entry_filter=_NeverEntry(),
        title_text=_title_text,
        btn_cancel_label=FlowPrompts.calendar_cancel_label(),
        screen_builder=make_flow_screen_builder(track_context="treatment"),
    )
    parent = Router(name="treatment_done")
    parent.include_router(create_date_picker_router(config))

    @parent.callback_query(
        TrackBSub.filter(F.action == TrackBSubAction.TREATMENT_DONE),
    )
    @inject
    async def on_entry(
        cb: CallbackQuery,
        callback_data: TrackBSub,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        assert isinstance(cb.message, Message)
        contact_id = callback_data.contact_id
        telegram_id = cb.from_user.id
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        lang = _lang_var.get()
        cal = build_calendar(lang)
        kb = await cal.start_calendar()
        kb.inline_keyboard.append(
            [
                InlineKeyboardButton(
                    text=FlowPrompts.calendar_cancel_label(),
                    callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
                ),
            ],
        )
        await state.update_data(
            contact_id=contact_id,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(TreatmentDoneSG.waiting_date)
        header = build_flow_screen_text(card=card, track_context="treatment")
        await edit_message(
            cb.bot,
            chat_id=telegram_id,
            message_id=cb.message.message_id,
            text=f"{header}\n\n{FlowPrompts.date_picker()}",
            reply_markup=kb,
        )
        logger.info(
            "treatment_done_picker_started",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )

    @parent.callback_query(
        StateFilter(TreatmentDoneSG.waiting_date),
        CalendarCallback.filter(),
    )
    @inject
    async def on_calendar(
        cb: CallbackQuery,
        callback_data: CalendarCallback,
        state: FSMContext,
        completer: FromDishka[TreatmentCompleter],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
        settings: FromDishka[Settings],
    ) -> None:
        assert cb.from_user is not None
        lang = _lang_var.get()
        cal = build_calendar(lang)
        selected, chosen_dt = await cal.process_selection(cb, callback_data)
        if not selected:
            return
        assert chosen_dt is not None
        data = await state.get_data()
        contact_id = int(data["contact_id"])
        telegram_id = cb.from_user.id
        entry_msg_id = int(data["entry_msg_id"])
        await state.clear()
        await completer.complete_treatment(
            contact_id=contact_id,
            telegram_id=telegram_id,
            completion_date=chosen_dt.date(),
        )
        card = await card_fetcher.fetch_card(
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        fire_and_forget_card_render(
            bot,
            telegram_id,
            card,
            msg_id=entry_msg_id,
            webapp_url=settings.call.webapp_url,
        )
        logger.info(
            "treatment_done_saved",
            telegram_id=telegram_id,
            contact_id=contact_id,
            completion_date=chosen_dt.date().isoformat(),
        )

    @parent.callback_query(
        StateFilter(TreatmentDoneSG.waiting_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        telegram_id = cb.from_user.id
        contact_id = data.get("contact_id")
        entry_msg_id = data.get("entry_msg_id")
        if contact_id is None or entry_msg_id is None:
            logger.warning(
                "treatment_done_cancel_missing_fsm",
                telegram_id=telegram_id,
            )
            await state.clear()
            return
        await state.set_state(None)
        card = await card_fetcher.fetch_card(
            contact_id=int(contact_id),
            telegram_id=telegram_id,
        )
        fire_and_forget_sub_treatment_render(
            bot,
            telegram_id,
            card=card,
            state=card.track_b,
            msg_id=int(entry_msg_id),
        )

    return parent


__all__ = ["TreatmentDoneSG", "create_treatment_done_router"]
```

### Файл 8: `potential/features/potential_pipeline/handlers/__init__.py`

**Два изменения:**

1. Заменить import (line 131-132):

**BEFORE:**
```python
from potential.features.potential_pipeline.handlers.track_b.treatment_retake_picker import (  # noqa: E501
    create_treatment_retake_router,
```

**AFTER:**
```python
from potential.features.potential_pipeline.handlers.track_b.treatment_done_picker import (  # noqa: E501
    create_treatment_done_router,
```

2. Заменить include (line 316):

**BEFORE:**
```python
    parent.include_router(create_treatment_retake_router())
```

**AFTER:**
```python
    parent.include_router(create_treatment_done_router())
```

**Не удалять `treatment_retake_picker.py`** — файл может понадобиться в будущем для пересдачи. Но если он больше не подключён в `__init__.py`, он мёртвый код. Решение: удалить файл (dead code).

### Побочные эффекты

1. **Content filter** — `TreatmentDoneSG.waiting_date` = calendar state. Registration НЕ нужна.
2. **Drain registry** — новый handler НЕ создаёт новых fire-and-forget render модулей. Drain registry не меняется.
3. **`treatment_retake_picker.py`** — удалить (dead code, больше никто не imports).
4. **Provider** — добавить `TreatmentCompleter` в `AnyOf` где `AnalysisService` уже обслуживает narrow protocols.
5. **Обратная совместимость payload** — старые `treatment_completed` ивенты без `completion_date` обрабатываются через fallback `ev.created_at.date()` в `compute_treatment`.
6. **Render line** — CLOSED_SUCCESS теперь показывает `closed_at` (дату из календаря) вместо `treatment_end_date`.

---

## Bug 13 — GLOBAL STOP force-close all active tracks

**S36 spec (line 237-244):** Doctor_1st ❌ Не подходит → ALL active tracks force-closed в одной транзакции. Expandable описания СОХРАНЯЮТСЯ — force-close events копируют `full_ru/uz` из текущего card state.

**Сейчас:** `global_stop_on_doctor_rejection` пишет только 2 events (ANALYSIS_RESULT + CONTACT_REJECTED). Остальные треки не закрываются.

**После:** Метод принимает `card: PotentialCardData`, проверяет каждый трек, генерирует force-close events с сохранением expandable текстов. Все events в одном `append_many`.

**Зависимость:** Bug 12 должен быть выполнен ПЕРВЫМ (treatment force-close использует `completion_date` из payload).

### Force-close event table

| Трек | Условие на card | EventType | Ключевые payload fields |
|---|---|---|---|
| Period | `card.period.kind == PeriodKind.WAITING` | `ACTION_CANCELLED` | `reason_code: "period_cancelled"`, `cancel_date`, `full_ru/uz` из `card.period.full_ru/uz` |
| Coke | `card.coke.kind == CokeKind.ACTIVE` | `ACTION_CANCELLED` | `reason_code: "stopped_coke"`, `stop_date`, `full_ru/uz` из `card.coke.full_ru/uz` |
| Treatment | `card.treatment.kind == TrackBStageKind.ACTIVE` | `ACTION_CANCELLED` | `reason_code: "treatment_completed"`, `completion_date` (compute копирует full_ru/uz из state — payload НЕ нужен) |
| Other | `card.track_c.kind == TrackStateKind.OTHER_ACTIVE` | `ACTION_CANCELLED` | `reason_code: "other_cancelled"`, `cancel_date`, `full_ru/uz` из `card.track_c.full_ru/uz` |
| DIF | `card.track_d.dif_phase == "rescheduled"` | `DIF_SKIPPED` | `skip_date`, `full_ru/uz` из `card.track_d.dif_full_ru/uz` |
| Flight | `card.track_d.flight_phase == "rescheduled"` | `NOT_FLOWN` | `not_flown_date`, `full_ru/uz` из `card.track_d.flight_full_ru/uz` |

Все даты = `rejection_date` (из календаря trainee).

### Файл 1: `potential/services/protocols.py:438-456`

**BEFORE:**
```python
@runtime_checkable
class GlobalStopExecutor(Protocol):
    """Atomic doctor-rejection stop — writes ANALYSIS_RESULT + CONTACT_REJECTED.

    Returns [result_event_id, rejection_event_id] in order.
    """

    async def global_stop_on_doctor_rejection(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        rejection_date: date,
        short_ru: str,
        short_uz: str,
        full_ru: str,
        full_uz: str,
        doctor_event_id: int,
    ) -> list[int]: ...
```

**AFTER:**
```python
@runtime_checkable
class GlobalStopExecutor(Protocol):
    """Atomic doctor-rejection stop — writes ANALYSIS_RESULT + CONTACT_REJECTED
    + force-close events for all active tracks.

    Returns list of all written event IDs.
    """

    async def global_stop_on_doctor_rejection(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        rejection_date: date,
        short_ru: str,
        short_uz: str,
        full_ru: str,
        full_uz: str,
        doctor_event_id: int,
        card: PotentialCardData,
    ) -> list[int]: ...
```

Добавить `from potential.models.card_data import PotentialCardData` в imports.

### Файл 2: `potential/services/analysis_service.py:563-613` — ПОЛНАЯ ЗАМЕНА метода

**BEFORE:**
```python
    async def global_stop_on_doctor_rejection(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        rejection_date: date,
        short_ru: str,
        short_uz: str,
        full_ru: str,
        full_uz: str,
        doctor_event_id: int,
    ) -> list[int]:
        ids = await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ANALYSIS_RESULT.value,
                    "payload": {
                        "previous_event_id": doctor_event_id,
                        "verdict": "rejected",
                        "rejection_date": rejection_date.isoformat(),
                        "short_ru": short_ru,
                        "short_uz": short_uz,
                        "full_ru": full_ru or short_ru,
                        "full_uz": full_uz or short_uz,
                    },
                    "created_by": telegram_id,
                },
                {
                    "contact_id": contact_id,
                    "event_type": EventType.CONTACT_REJECTED.value,
                    "payload": {
                        "reason_code": ReasonCode.DOCTOR_REJECT.value,
                        "rejection_date": rejection_date.isoformat(),
                        "short_ru": short_ru,
                        "short_uz": short_uz,
                        "full_ru": full_ru or short_ru,
                        "full_uz": full_uz or short_uz,
                    },
                    "created_by": telegram_id,
                },
            ],
        )
        logger.info(
            "global_stop_on_doctor_rejection",
            contact_id=contact_id,
            telegram_id=telegram_id,
            result_id=ids[0],
            rejection_id=ids[1],
        )
        return ids
```

**AFTER:**
```python
    async def global_stop_on_doctor_rejection(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        rejection_date: date,
        short_ru: str,
        short_uz: str,
        full_ru: str,
        full_uz: str,
        doctor_event_id: int,
        card: PotentialCardData,
    ) -> list[int]:
        events: list[dict[str, Any]] = [
            {
                "contact_id": contact_id,
                "event_type": EventType.ANALYSIS_RESULT.value,
                "payload": {
                    "previous_event_id": doctor_event_id,
                    "verdict": "rejected",
                    "rejection_date": rejection_date.isoformat(),
                    "short_ru": short_ru,
                    "short_uz": short_uz,
                    "full_ru": full_ru or short_ru,
                    "full_uz": full_uz or short_uz,
                },
                "created_by": telegram_id,
            },
            {
                "contact_id": contact_id,
                "event_type": EventType.CONTACT_REJECTED.value,
                "payload": {
                    "reason_code": ReasonCode.DOCTOR_REJECT.value,
                    "rejection_date": rejection_date.isoformat(),
                    "short_ru": short_ru,
                    "short_uz": short_uz,
                    "full_ru": full_ru or short_ru,
                    "full_uz": full_uz or short_uz,
                },
                "created_by": telegram_id,
            },
        ]
        rd = rejection_date.isoformat()
        if card.period.kind == PeriodKind.WAITING:
            events.append({
                "contact_id": contact_id,
                "event_type": EventType.ACTION_CANCELLED.value,
                "payload": {
                    "reason_code": ReasonCode.PERIOD_CANCELLED.value,
                    "cancel_date": rd,
                    "full_ru": card.period.full_ru,
                    "full_uz": card.period.full_uz,
                },
                "created_by": telegram_id,
            })
        if card.coke.kind == CokeKind.ACTIVE:
            events.append({
                "contact_id": contact_id,
                "event_type": EventType.ACTION_CANCELLED.value,
                "payload": {
                    "reason_code": ReasonCode.STOPPED_COKE.value,
                    "stop_date": rd,
                    "full_ru": card.coke.full_ru,
                    "full_uz": card.coke.full_uz,
                },
                "created_by": telegram_id,
            })
        if card.treatment.kind == TrackBStageKind.ACTIVE:
            events.append({
                "contact_id": contact_id,
                "event_type": EventType.ACTION_CANCELLED.value,
                "payload": {
                    "reason_code": "treatment_completed",
                    "completion_date": rd,
                },
                "created_by": telegram_id,
            })
        if card.track_c.kind == TrackStateKind.OTHER_ACTIVE:
            events.append({
                "contact_id": contact_id,
                "event_type": EventType.ACTION_CANCELLED.value,
                "payload": {
                    "reason_code": ReasonCode.OTHER_CANCELLED.value,
                    "cancel_date": rd,
                    "full_ru": card.track_c.full_ru,
                    "full_uz": card.track_c.full_uz,
                },
                "created_by": telegram_id,
            })
        if card.track_d.dif_phase == "rescheduled":
            events.append({
                "contact_id": contact_id,
                "event_type": EventType.DIF_SKIPPED.value,
                "payload": {
                    "skip_date": rd,
                    "full_ru": card.track_d.dif_full_ru,
                    "full_uz": card.track_d.dif_full_uz,
                },
                "created_by": telegram_id,
            })
        if card.track_d.flight_phase == "rescheduled":
            events.append({
                "contact_id": contact_id,
                "event_type": EventType.NOT_FLOWN.value,
                "payload": {
                    "not_flown_date": rd,
                    "full_ru": card.track_d.flight_full_ru,
                    "full_uz": card.track_d.flight_full_uz,
                },
                "created_by": telegram_id,
            })
        ids = await self._bulk.append_many(events)
        logger.info(
            "global_stop_on_doctor_rejection",
            contact_id=contact_id,
            telegram_id=telegram_id,
            total_events=len(ids),
            force_closed_tracks=len(ids) - 2,
        )
        return ids
```

Новые imports в файле (добавить к существующим):
```python
from potential.models.card_data import PotentialCardData
from potential.models.period_enums import CokeKind, PeriodKind
from potential.models.enums import TrackStateKind
```

`TrackBStageKind` уже импортирован. Проверить что `Any` импортирован из `typing`.

### Файл 3: `potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py:207-217`

**BEFORE:**
```python
        await state.clear()
        await executor.global_stop_on_doctor_rejection(
            contact_id=entity_id,
            telegram_id=telegram_id,
            rejection_date=chosen.date(),
            short_ru=short_ru,
            short_uz=short_uz,
            full_ru=full_ru,
            full_uz=full_uz,
            doctor_event_id=doctor_event_id,
        )
        logger.info(
            "verdict_rejected_global_stop_executed",
            telegram_id=telegram_id,
            contact_id=entity_id,
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
```

**AFTER:**
```python
        await state.clear()
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
        await executor.global_stop_on_doctor_rejection(
            contact_id=entity_id,
            telegram_id=telegram_id,
            rejection_date=chosen.date(),
            short_ru=short_ru,
            short_uz=short_uz,
            full_ru=full_ru,
            full_uz=full_uz,
            doctor_event_id=doctor_event_id,
            card=card,
        )
        logger.info(
            "verdict_rejected_global_stop_executed",
            telegram_id=telegram_id,
            contact_id=entity_id,
            force_closed_tracks=True,
        )
        card = await card_fetcher.fetch_card(
            contact_id=entity_id,
            telegram_id=telegram_id,
        )
```

Два fetch_card: первый ПЕРЕД global_stop (чтобы прочитать текущие active states), второй ПОСЛЕ (чтобы отрендерить результат с закрытыми треками).

### Побочные эффекты

1. **Treatment force-close без full_ru/uz в payload** — корректно, compute_treatment копирует `state.full_ru/uz` из предыдущего ACTIVE state.
2. **Period/Coke/Other/DIF/Flight** — compute читает full_ru/uz из payload → мы передаём из card state → expandable сохраняется.
3. **Дата всех force-close** = `rejection_date` (дата из календаря trainee).
4. **Обратная совместимость** — старый код без `card` параметра сломается. Но protocol обновлён → все callers MUST передавать card. Единственный caller — `verdict_rejected_flow.py` (обновлён в Файле 3).

---

## Bug 15 — donor_verdict_ok: нет upgrade program_type → surrogate_donor

**S36 spec (line 3030):** "When doctor_2nd says 🟢 Подходит, `program_type` is set to `surrogate_donor` regardless of current value."

**Сейчас:** `handle_donor_verdict_ok_save` (donor_verdict_ok.py:135-141) вызывает только `recorder.record_donor_verdict(verdict="ok")`. Не вызывает `set_program_type`.

**После:** Добавить вызов `setter.set_program_type(program_type="surrogate_donor")` после `record_donor_verdict`.

### Файл 1: `potential/features/potential_pipeline/handlers/track_b/donor_verdict_ok.py`

**Два изменения:**

**1) Сигнатура `handle_donor_verdict_ok_save` (line 119-128):**

BEFORE:
```python
async def handle_donor_verdict_ok_save(
    telegram_id: int,
    state: FSMContext,
    chosen_date: date,
    *,
    recorder: DonorVerdictRecorder,
    card_fetcher: CardFetcher,
    bot: Bot,
    fire_and_forget_card_render: Callable[..., None] = _fire_card_render_default,
    settings: Settings | None = None,
) -> None:
```

AFTER:
```python
async def handle_donor_verdict_ok_save(
    telegram_id: int,
    state: FSMContext,
    chosen_date: date,
    *,
    recorder: DonorVerdictRecorder,
    setter: ProgramTypeSetter,
    card_fetcher: CardFetcher,
    bot: Bot,
    fire_and_forget_card_render: Callable[..., None] = _fire_card_render_default,
    settings: Settings | None = None,
) -> None:
```

Добавить `setter: ProgramTypeSetter` после `recorder`.

**2) Тело — после `record_donor_verdict` (line 141):**

BEFORE:
```python
    await recorder.record_donor_verdict(
        contact_id=entity_id,
        telegram_id=telegram_id,
        previous_event_id=previous_event_id,
        verdict="ok",
        donor_expected_at=chosen_date,
    )
    card = await card_fetcher.fetch_card(
```

AFTER:
```python
    await recorder.record_donor_verdict(
        contact_id=entity_id,
        telegram_id=telegram_id,
        previous_event_id=previous_event_id,
        verdict="ok",
        donor_expected_at=chosen_date,
    )
    await setter.set_program_type(
        contact_id=entity_id,
        telegram_id=telegram_id,
        program_type="surrogate_donor",
    )
    card = await card_fetcher.fetch_card(
```

**3) Caller `on_calendar_step` (line 236-244):**

BEFORE:
```python
        await handle_donor_verdict_ok_save(
            cb.from_user.id,
            state,
            chosen.date(),
            recorder=recorder,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
        )
```

AFTER:
```python
        await handle_donor_verdict_ok_save(
            cb.from_user.id,
            state,
            chosen.date(),
            recorder=recorder,
            setter=setter,
            card_fetcher=card_fetcher,
            bot=bot,
            settings=settings,
        )
```

И добавить `setter: FromDishka[ProgramTypeSetter]` в сигнатуру `on_calendar_step`.

**4) Imports:**

Добавить:
```python
from potential.services.protocols import CardFetcher, DonorVerdictRecorder, ProgramTypeSetter
```

(`ProgramTypeSetter` к существующему import).

### Побочные эффекты

1. **`compute_effective_program`** — уже обрабатывает `program_type="surrogate_donor"` в рендере. Апгрейд DB column + новый verdict event → рендер покажет `Сурмама + донор`.
2. **Тесты** — mock для `handle_donor_verdict_ok_save` нужно обновить (новый `setter` параметр).

---

## Bug 21 — donor_verdict_ok: cancel label `◀ Назад` → `◀ Отмена`

**S36 spec (Screen 21e):** Cancel button should be `◀ Отмена`, not `◀ Назад`.

**Сейчас:** `DonorVerdictOkTemplates.btn_cancel()` (analysis_templates.py:744) возвращает `_t(ru="◀ Назад", uz="◀ Orqaga")`.

### Файл 1 (единственный): `potential/features/potential_pipeline/templates/analysis_templates.py:744-745`

**BEFORE:**
```python
    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")
```

**AFTER:**
```python
    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")
```

### Побочные эффекты

1. Нет — один метод, одно место использования (donor_verdict_ok.py:84).

---

## Порядок выполнения

| # | Баг | Зависимости |
|---|---|---|
| 1 | Bug 21 | Нет |
| 2 | Bug 15 | Нет |
| 3 | Bug 8 | Нет |
| 4 | Bug 11 | Нет |
| 5 | Bug 12 | Нет |
| 6 | Bug 13 | Bug 12 (treatment force-close использует `completion_date`) |

## Files affected (summary)

| Файл | Баги |
|---|---|
| `templates/analysis_templates.py` | 21 |
| `handlers/track_b/donor_verdict_ok.py` | 15 |
| `handlers/track_b/analyses_cancel_flow.py` | 8 |
| `handlers/track_b/donor_verdict_rejected_flow.py` | 11 |
| `handlers/track_b/treatment_done_picker.py` (NEW) | 12 |
| `handlers/track_b/treatment_retake_picker.py` (DELETE) | 12 |
| `handlers/__init__.py` | 12 |
| `callbacks.py` | 12 |
| `render/sub_treatment.py` | 12 |
| `render/track_b_treatment_line.py` | 12 |
| `services/analysis_service.py` | 8, 12, 13 |
| `services/protocols.py` | 8, 12, 13 |
| `services/track_state/compute_analyses.py` | 8 |
| `services/track_state/compute_treatment.py` | 12 |
| `handlers/track_b/verdict_rejected_flow.py` | 13 |
