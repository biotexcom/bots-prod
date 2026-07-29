"""Producer dialog — the buttonless brain-conducted 🧪 surface (1c §4.4/§4.1).

The manager types / drops a passport photo; the `manager-operator` brain
(surface MANAGER_ANALYSES) conducts via the `brain_dialog` engine; CODE keeps
the frame: entry render, C16 prompt blocks, C20 capture, the C7 DB-outcome
snapshot and the dialog collapse. Program screen + calendar are GONE — the
brain asks for everything in ONE message (owner-locked)."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import tempfile
from collections.abc import Awaitable, Callable, Coroutine
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import asyncpg
import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.potential.common.calendar_strip import calendar_strip, weekday_mismatch
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
    build_main_card_text,
)
from apps.potential.features.potential_pipeline.render.repost import (
    repost_main_card_fresh,
)
from apps.potential.features.potential_pipeline.render.sub_track_b_menu import (
    fire_and_forget_sub_track_b_menu_render,
)
from apps.potential.features.potential_pipeline.templates.analysis_templates import (
    ProducerDialogTemplates,
)
from apps.potential.providers.confirm_deps import ProducerConfirmDeps
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.unfinished_confirms_repo import (
    UnfinishedConfirmsRepo,
)
from apps.potential.services.producer_outcome import (
    ConfirmOutcome,
)
from apps.potential.services.producer_state import ProducerStateSource
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
)
from libs.files.capture import FileCaptureService
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    append_dialog_msgs,
    confirm_turn,
    feed_input,
)
from libs.flows.dialog_collapse import CollapsePolicy, collapse_dialog
from libs.flows.press_toast import flash_press_toast
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.capture.model import DialogMeta
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import FileSource, Surface
from libs.models.manager import Manager
from libs.telegram.colored_button import styled_button
from libs.telegram.delete_messages import delete_messages_chunked
from libs.telegram.edit_message import edit_message
from libs.templates.flows import FlowPrompts

if TYPE_CHECKING:
    from aiogram import Bot

    from apps.potential.models.card_data import PotentialCardData

logger = structlog.get_logger(__name__)

# fix-1 #4 (adaptive-thinking steering, platform.claude.com §Tuning): heavy
# turn ≡ THIS message carries a file. All other turns stay untouched (latency
# + the shared $200/mo pool; thinking tokens are billed output).
THINK_HARD_LINE = (
    "Think hard about this turn: it carries a file — read it carefully, "
    "check the document's authenticity, and walk the identity ladder "
    "before you answer."
)


def _with_think_hard(prompt: str, *, has_file: bool) -> str:
    return f"{prompt}\n{THINK_HARD_LINE}" if has_file else prompt


def _entry_keyboard() -> InlineKeyboardMarkup:
    back = styled_button(
        ProducerDialogTemplates.btn_back(),
        FlowStepCb(step=FlowStepAction.CANCEL).pack(),
        style="primary",
    )
    return InlineKeyboardMarkup(inline_keyboard=[[back]])


def _facts_match(facts_raw: object, payload: dict[str, Any] | None) -> bool:
    """№16b cross-check: the confirm's [[FACTS:]] line must match the committed
    SENT_TO_LAB payload on the cheap keys. A missing line / bad JSON on a
    dispatch is a contract violation = mismatch (manager must re-check)."""
    if payload is None:
        return False
    facts = _facts_dict(facts_raw)
    if facts is None:
        return False
    try:
        return (
            str(facts["appointment_date"]) == str(payload.get("appointment_date"))
            and int(facts["lab_id"]) == int(payload.get("lab_id", -1))
            and str(facts["program"]) == str(payload.get("program"))
        )
    except (KeyError, TypeError, ValueError):
        return False


def _scratch_path(file_id: str) -> Path:
    safe = "".join(c for c in file_id if c.isalnum() or c in "-_")[:64] or "file"
    return Path(tempfile.gettempdir()) / f"producer_dialog_{safe}.bin"


def _brain_deps(
    *,
    bot: Bot,
    manager: NormalizerProcessManager,
    state: FSMContext,
    tid: int,
    flow_run_id: str,
    contact_id: int,
) -> BrainTurnDeps:
    """The dialog turn deps — identical across the input, seatbelt and confirm
    turns of one producer dialog (same flow_run_id, one MANAGER_ANALYSES capture)."""
    return BrainTurnDeps(
        bot=bot,
        manager=manager,
        state=state,
        target=DialogTarget(chat_id=tid),
        dialog_key=tid,
        output_language=None,
        capture_meta=DialogMeta(  # ф2: records this dialog under the flow_run_id
            surface=Surface.MANAGER_ANALYSES,
            party="manager",
            flow_run_id=flow_run_id,
            initiator_id=tid,
            dialog_key=tid,
            contact_id=contact_id or None,
        ),
    )


async def enter_producer_dialog(
    cb: CallbackQuery,
    state: FSMContext,
    contact_id: int,
    *,
    card: PotentialCardData,
    bot: Bot,
    manager: NormalizerProcessManager,
    reply_to_message_id: int | None = None,
) -> None:
    """Entry (design §4.1): catch-all cleanup → FSM scratch → edit the card
    message into header + the bold invitation + single [◀ Назад]."""
    assert cb.from_user is not None
    assert cb.message is not None
    from apps.potential.features.potential_pipeline.render.header import (
        build_subcard_header,
    )

    tid = cb.from_user.id
    entry_msg_id = cb.message.message_id
    flow_run_id = str(uuid4())
    # Entry catch-all (same discipline as the normalizer): a fresh dialog
    # starts clean even if a previous one ended abnormally.
    await leave_claude_surface(tid, (manager,), operator_id=tid)
    await state.set_state(BrainDialogSG.in_dialog)
    await state.set_data(
        {
            "contact_id": contact_id,
            "entry_msg_id": entry_msg_id,
            "dialog_msg_ids": [entry_msg_id],
            "last_file_id": None,
            "first_turn_done": False,
            "flow_run_id": flow_run_id,
            # The thread's [Ответить] anchor — copied into the ToolContext
            # at both turn sites (code-supplied, never a model arg).
            "reply_to_message_id": reply_to_message_id,
        }
    )
    header = build_subcard_header(card, program_type=card.contact.program_type)
    body = FlowPrompts.brain_entry_prompt()
    # fix-2 §4.9 (ledger 8): the «💬 есть ответ — спроси меня» hint is GONE.
    # Unread correspondence is the THREAD's job now — it sits under her card
    # with its own buttons, and the 💬N badge counts it. A hint telling her to
    # ASK the brain belonged to the world where the brain did the reading.
    await edit_message(
        bot,
        chat_id=tid,
        message_id=entry_msg_id,
        text=f"{header}\n\n{body}",
        reply_markup=_entry_keyboard(),
    )
    logger.info(
        "brain_dialog_started",
        telegram_id=tid,
        contact_id=contact_id,
        flow_run_id=flow_run_id,
    )


def _first_turn_prompt(
    *, history: str, labs_lines: str, input_text: str, doctors_line: str = ""
) -> str:
    """C16 labelled blocks — first turn only; later turns ride the SDK session
    memory and send INPUT: alone. `history` arrives ALREADY labelled — the
    advisor context opens with its own `HISTORY:` header (adding one here
    doubled it — live-acceptance finding, 2026-07-06)."""
    doctors = f"{doctors_line}\n" if doctors_line else ""
    return (
        "ROLE: producer\n"
        f"{history}\n"
        "STATE:\n"
        f"LABS:\n{labs_lines}\n"
        f"{doctors}"
        f"{calendar_strip()}\n"
        f"INPUT: {input_text}"
    )


# -- fix-2 §4.11: the confirm that runs BEHIND the card ------------------------

_confirm_tasks: dict[int, asyncio.Task[None]] = {}


def _facts_dict(raw: object) -> dict[str, Any] | None:
    """The stashed `[[FACTS:]]` blob as a dict, or None when it is not one."""
    if not raw:
        return None
    try:
        parsed = json.loads(str(raw))
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None


async def _redraw_now(
    collapse: Callable[[], Awaitable[None]], log_extra: dict[str, Any]
) -> None:
    """Redraw the card BEFORE the work — and never let that cost the commit.

    The redraw is the manager's «done» signal, not the commit itself. If it
    fails, the press must still do its job: aborting here would make ✅ LESS
    reliable than the old awaited flow, which is the one thing the net may not
    do. So the failure PAGES (D5 — never silent) and the work proceeds; the
    startup sweep repaints whatever is left lying.
    """
    try:
        await collapse()
    except (
        TelegramBadRequest,
        TelegramForbiddenError,
        TelegramNetworkError,
        TelegramServerError,
    ):
        # Forbidden included (post-work reviewer finding): a manager who
        # blocked the bot must not abort the commit — without it the raise
        # skipped fire_and_forget_confirm and the pressed ✅ did NOTHING.
        logger.exception("confirm_instant_redraw_failed", **log_extra)


def _on_confirm_task_done(tid: int, task: asyncio.Task[None]) -> None:
    _confirm_tasks.pop(tid, None)
    if not task.cancelled() and (exc := task.exception()) is not None:
        logger.error("confirm_behind_card_crashed", tid=tid, exc_info=exc)


def fire_and_forget_confirm(coro: Coroutine[Any, Any, None], *, tid: int) -> None:
    """Run the confirm turn behind the already-redrawn card — SUPERVISED.

    Named task + strong reference + done-callback (the house pattern): a bare
    `create_task` could be garbage-collected mid-turn and would swallow its own
    exception.
    """
    task = asyncio.create_task(coro, name=f"confirm-behind-card-{tid}")
    _confirm_tasks[tid] = task
    task.add_done_callback(lambda t: _on_confirm_task_done(tid, t))


async def drain_pending_confirms() -> None:
    """Await every confirm running behind a card — the tests' flush."""
    if _confirm_tasks:
        await asyncio.gather(*_confirm_tasks.values(), return_exceptions=True)


async def _run_confirm_behind_the_card(
    deps: BrainTurnDeps,
    *,
    tool_context: ToolContext,
    outcome_ok: Callable[[], Awaitable[bool]],
    on_success: Callable[[], Awaitable[None]],
    unfinished: UnfinishedConfirmsRepo,
    row_id: int,
    log_extra: dict[str, Any],
) -> None:
    """The heavy turn, with the crash trace closed either way.

    Success → the row is deleted and `on_success` finishes the bookkeeping.
    Failure → the error topic is paged FIRST (grill §5.2 ordering: page before
    anything else, so a repaint that itself fails cannot hide the original),
    then the row is deleted — it exists to survive a CRASH window, and a
    handled failure needs no leftover.
    """
    try:
        await confirm_turn(
            deps,
            tool_context=tool_context,
            outcome_ok=outcome_ok,
            on_success=on_success,
            log_extra=log_extra,
        )
    except Exception:
        # The card already shows a committed-looking state — this MUST page.
        logger.exception("confirm_behind_card_failed", row_id=row_id, **log_extra)
        raise
    finally:
        try:
            await unfinished.delete(row_id)
        except (asyncpg.PostgresError, asyncpg.InterfaceError):
            # Never fail a finished confirm on cleanup — but say so, or the
            # surviving row reads as a CRASH at the next boot sweep
            # (post-work reviewer finding: the silent suppress made a
            # delete hiccup indistinguishable from a dead process).
            logger.warning(
                "unfinished_confirm_delete_failed", row_id=row_id, **log_extra
            )


def create_producer_dialog_router() -> Router:  # noqa: C901, PLR0915
    router = Router(name="producer_dialog")

    @router.message(StateFilter(BrainDialogSG.in_dialog))
    @inject
    async def on_dialog_input(  # noqa: PLR0915
        msg: Message,
        state: FSMContext,
        trainee: Manager,  # ManagerAccessMiddleware(data_key="trainee")
        dishka_container: AsyncContainer,
        process_manager: FromDishka[NormalizerProcessManager],
        advisor: FromDishka[AdvisorContextSource],
        # fix-6 T5c: ONE source for the code-composed STATE blocks (labs +
        # the doctors' names) — handlers.md §2's coordinator, so the crossing
        # is injected, never resolved off the container (DI rule 5).
        producer_state: FromDishka[ProducerStateSource],
        capture: FromDishka[FileCaptureService],
    ) -> None:
        assert msg.from_user is not None
        assert msg.bot is not None
        tid = msg.from_user.id
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        flow_run_id = str(data.get("flow_run_id", ""))
        log_extra = {"flow_run_id": flow_run_id, "contact_id": contact_id}
        # The manager's own message joins the dialog FIRST (design §4.1) so a
        # later collapse removes it even if this handler fails midway. Raw
        # update on purpose: a USER message must never become last_bot_msg_id
        # (the engine's append_dialog_msgs is for BOT messages only).
        dialog_msg_ids = [*data.get("dialog_msg_ids", []), msg.message_id]
        await state.update_data(dialog_msg_ids=dialog_msg_ids)

        last_file_id = data.get("last_file_id")
        last_file_kind = data.get("last_file_kind")
        if msg.photo or msg.document:
            if msg.photo:
                file_id, kind = msg.photo[-1].file_id, "photo"
                mime = "image/jpeg"
            else:
                assert msg.document is not None
                file_id, kind = msg.document.file_id, "document"
                mime = msg.document.mime_type or "application/octet-stream"
            scratch = _scratch_path(file_id)
            try:
                # C20: total capture BEFORE the model — same non-video branch
                # as the lab intake (download → files row + GCS blob).
                file = await msg.bot.get_file(file_id)
                await msg.bot.download(file, destination=str(scratch))
                await capture.capture(
                    local_path=scratch,
                    file_id=file_id,
                    source=FileSource.MANAGER,
                    contact_id=contact_id,
                    created_by=tid,
                    mime=mime,
                )
            except Exception:
                # Never silent, never lost: the telegram_file_id persists in
                # the message; the manager retries. The turn is NOT sent (the
                # file would be unreadable to the brain).
                logger.exception("producer_capture_failed", **log_extra)
                sent = await msg.bot.send_message(
                    chat_id=tid, text=FlowPrompts.brain_could_not_process()
                )
                # Through the engine's ledger (NOT raw update_data) so this
                # bot reply also becomes the edit-into-anchor candidate.
                await append_dialog_msgs(state, [sent.message_id])
                return
            finally:
                with contextlib.suppress(OSError):
                    scratch.unlink()
            last_file_id = file_id
            last_file_kind = kind
            # F2-28: the TRANSPORT kind rides along — a passport sent as an
            # uncompressed document is normalized to photo semantics at save.
            await state.update_data(last_file_id=file_id, last_file_kind=kind)
            input_text = f"[файл получен: {kind}]"
            if msg.caption:
                input_text = f"{input_text} {msg.caption}"
        else:
            input_text = msg.text or ""

        # T13 seatbelt: keep the manager's latest typed text so on_confirm can
        # cross-check a named weekday against the date the brain put on FACTS.
        await state.update_data(last_input_text=msg.text)

        if not data.get("first_turn_done"):
            # The advisor block carries its own `HISTORY:` header; this bare
            # header is the degraded fallback so the labelled block survives
            # an advisor failure.
            history = "HISTORY:\n"
            try:
                history = await advisor.build_advisor_context(
                    contact_id=contact_id, telegram_id=tid
                )
            except* (asyncpg.PostgresError, asyncpg.InterfaceError):
                # Degrade, don't dead-end (same as the normalizer entry):
                # history is an enhancement; the dialog still works without it.
                logger.exception("producer_advisor_context_failed", **log_extra)
            labs_lines = await producer_state.labs_lines()
            doctors_line = await producer_state.doctors_line()
            prompt = _first_turn_prompt(
                history=history,
                labs_lines=labs_lines,
                input_text=input_text,
                doctors_line=doctors_line,
            )
            await state.update_data(first_turn_done=True)
        else:
            prompt = f"INPUT: {input_text}"

        # fix-1 #4: steer deeper thinking ONLY on the turn that carries a file
        # (THIS message's photo/document — not the sticky last_file_id).
        prompt = _with_think_hard(prompt, has_file=bool(msg.photo or msg.document))

        # Tools run in a fire-and-forget turn AFTER this request container
        # closes → hand them the long-lived APP container (MCP1 lesson).
        app_container = dishka_container.parent_container or dishka_container
        tool_context = ToolContext(
            telegram_id=tid,
            role=trainee.role,
            bot=msg.bot,
            container=app_container,
            surface=Surface.MANAGER_ANALYSES,
            file_id=str(last_file_id) if last_file_id else None,
            file_kind=str(last_file_kind) if last_file_kind else None,
            reply_to_message_id=(
                int(data["reply_to_message_id"])
                if data.get("reply_to_message_id")
                else None
            ),
            # CODE-supplied girl id (finding #1): tools key on it, the brain
            # never passes it. 0 = the FSM scratch is gone — pass None so the
            # tool refuses loudly instead of FK-crashing on 0.
            contact_id=contact_id or None,
        )
        deps = _brain_deps(
            bot=msg.bot,
            manager=process_manager,
            state=state,
            tid=tid,
            flow_run_id=flow_run_id,
            contact_id=contact_id,
        )
        await feed_input(
            deps, prompt=prompt, tool_context=tool_context, log_extra=log_extra
        )

    @router.callback_query(
        StateFilter(BrainDialogSG.in_dialog),
        FlowStepCb.filter(F.step == FlowStepAction.CONFIRM),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_confirm(  # noqa: C901, PLR0915
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        trainee: Manager,  # ManagerAccessMiddleware(data_key="trainee")
        dishka_container: AsyncContainer,
        confirm_deps: FromDishka[ProducerConfirmDeps],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        bot = cb.bot
        tid = cb.from_user.id
        # fix-2 T19: the six services ride ONE key (handlers.md §2 cap).
        process_manager = confirm_deps.process_manager
        outcome_service = confirm_deps.outcome_service
        card_fetcher = confirm_deps.card_fetcher
        session = confirm_deps.session
        settings = confirm_deps.settings
        unfinished = confirm_deps.unfinished
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        flow_run_id = str(data.get("flow_run_id", ""))
        log_extra = {"flow_run_id": flow_run_id, "contact_id": contact_id}

        # T13 seatbelt (Clarify 5): if the manager named a weekday that clashes
        # with the date on [[FACTS]], refuse this commit and hand the brain a
        # SEATBELT directive to re-resolve — one extra confirm turn (G6). A
        # missing / broken FACTS date skips the belt (the №16b cross-check owns
        # the post-send truth).
        iso_date = ""
        facts_raw = data.get("confirm_facts")
        if facts_raw:
            try:
                facts = json.loads(str(facts_raw))
            except ValueError:
                facts = None
            if isinstance(facts, dict):
                iso_date = str(facts.get("appointment_date") or "")
        directive = (
            weekday_mismatch(str(data.get("last_input_text") or ""), iso_date)
            if iso_date
            else None
        )
        if directive is not None:
            logger.info(
                "facts_weekday_refused",
                directive=directive,
                appointment_date=iso_date,
                **log_extra,
            )
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=FlowPrompts.brain_doing())
            callback_answer.disable()
            if cb.message is not None:
                with contextlib.suppress(TelegramBadRequest):
                    await bot.edit_message_reply_markup(
                        chat_id=tid,
                        message_id=cb.message.message_id,
                        reply_markup=None,
                    )
            app_container = dishka_container.parent_container or dishka_container
            seatbelt_context = ToolContext(
                telegram_id=tid,
                role=trainee.role,
                bot=bot,
                container=app_container,
                surface=Surface.MANAGER_ANALYSES,
                file_id=(
                    str(data["last_file_id"]) if data.get("last_file_id") else None
                ),
                # NOT confirmed: the brain re-asks; no write tool unlocks.
                contact_id=contact_id or None,
            )
            deps = _brain_deps(
                bot=bot,
                manager=process_manager,
                state=state,
                tid=tid,
                flow_run_id=flow_run_id,
                contact_id=contact_id,
            )
            await feed_input(
                deps,
                prompt=f"SEATBELT: {directive}",
                tool_context=seatbelt_context,
                log_extra=log_extra,
            )
            return

        # The ✅ toast fires NOW ([[TOAST: …]], owner decision 2026-07-04):
        # waiting for the outcome would miss Telegram's seconds-long answer
        # window; the redrawn card is the "all done" signal.
        await flash_press_toast(cb, callback_answer, data)
        # The pressed confirm's buttons vanish immediately (owner 2026-07-04):
        # a dead [✅] hanging through the model turn invites a second press.
        if cb.message is not None:
            with contextlib.suppress(TelegramBadRequest):
                await bot.edit_message_reply_markup(
                    chat_id=tid,
                    message_id=cb.message.message_id,
                    reply_markup=None,
                )

        # C7 outcome snapshot — three values BEFORE the CONFIRMED turn.
        snapshot = await outcome_service.take_snapshot(contact_id)

        app_container = dishka_container.parent_container or dishka_container
        tool_context = ToolContext(
            telegram_id=tid,
            role=trainee.role,
            bot=bot,
            container=app_container,
            surface=Surface.MANAGER_ANALYSES,
            file_id=(str(data["last_file_id"]) if data.get("last_file_id") else None),
            reply_to_message_id=(
                int(data["reply_to_message_id"])
                if data.get("reply_to_message_id")
                else None
            ),
            # №16a: ONLY the ✅ turn unlocks the write tools.
            confirmed=True,
            # CODE-supplied girl id (finding #1): tools key on it, the brain
            # never passes it. 0 = the FSM scratch is gone — pass None so the
            # tool refuses loudly instead of FK-crashing on 0.
            contact_id=contact_id or None,
        )
        # The verified outcome is kept for _on_success (№16b): the FACTS
        # cross-check needs the committed SENT_TO_LAB payload, not a re-read.
        outcome_box: list[ConfirmOutcome] = []

        async def outcome_ok() -> bool:
            out = await outcome_service.outcome(contact_id, snapshot)
            if not out.ok and tool_context.signals.deliver_committed:
                # fix-4 §4.1: the event-less GENERAL deliver — the code-set
                # post-success signal is as model-proof as a DB row (set by
                # our tool strictly after the Telegram call returned).
                logger.info("brain_dialog_outcome_from_deliver_signal", **log_extra)
                out = ConfirmOutcome(ok=True, sent=False)
            outcome_box.append(out)
            return out.ok

        async def _collapse_to_card() -> None:
            """Redraw the dialog into her fresh card and bind the anchor.

            fix-2 ledger 5: this runs BEFORE the heavy work now. Everything the
            card line and its ▸ need was composed before the confirm screen was
            shown — pressing ✅ only commits it (owner: «тогда этот текст уже
            готов заранее»), so the redraw needs no outcome. `_on_success` calls
            the SAME helper, so there is one collapse, not two.
            """
            fresh_card = await card_fetcher.fetch_card(
                contact_id=contact_id, telegram_id=tid
            )
            d = await state.get_data()
            dialog_ids = list(d.get("dialog_msg_ids", []))
            last_bot_raw = d.get("last_bot_msg_id")
            last_bot = int(last_bot_raw) if last_bot_raw else None
            webapp_url = settings.call.webapp_url or ""

            async def _edit_into_anchor(mid: int) -> None:
                # RAW edit (raises on a dead message → collapse falls back to
                # a repost) — the suppressing edit_message util would swallow it.
                await bot.edit_message_text(
                    chat_id=tid,
                    message_id=mid,
                    text=build_main_card_text(fresh_card),
                    reply_markup=build_main_card_keyboard(
                        fresh_card, webapp_url=webapp_url
                    ),
                    parse_mode="HTML",
                )

            async def _repost_anchor() -> int:
                return await repost_main_card_fresh(
                    bot,
                    session,
                    telegram_id=tid,
                    card=fresh_card,
                    old_msg_id=last_bot or 0,
                    clutter_msg_ids=[],
                    webapp_url=webapp_url,
                )

            async def _save_anchor(mid: int) -> None:
                await session.save_main_msg_id(tid, mid)

            await collapse_dialog(
                bot,
                chat_id=tid,
                dialog_msg_ids=dialog_ids,
                last_bot_msg_id=last_bot,
                policy=CollapsePolicy(
                    edit_into_anchor=_edit_into_anchor,
                    repost_anchor=_repost_anchor,
                    save_anchor_msg_id=_save_anchor,
                ),
            )

        async def _on_success() -> None:
            out = outcome_box[-1] if outcome_box else None
            if out is not None and out.sent:
                d0 = await state.get_data()
                facts_raw = d0.get("confirm_facts")
                if not _facts_match(facts_raw, out.sent_payload):
                    # The send COMMITTED — never a false failure banner (it
                    # would invite a duplicating re-✅); tell the truth, end
                    # the dialog, page the topic (§D-4.16).
                    payload = out.sent_payload or {}
                    logger.error(
                        "brain_dialog_outcome_mismatch",
                        facts=facts_raw,
                        payload_slice={
                            k: payload.get(k)
                            for k in ("appointment_date", "lab_id", "program")
                        },
                        **log_extra,
                    )
                    # The instant path already put a PRE-commit card on screen;
                    # the send has since committed, so refresh it before the
                    # banner — otherwise she is told «проверьте» while looking
                    # at a card that predates what she is being asked to check.
                    await _redraw_now(_collapse_to_card, log_extra)
                    await bot.send_message(
                        chat_id=tid,
                        text=ProducerDialogTemplates.outcome_mismatch_banner(),
                    )
                    await state.clear()
                    return
            await _collapse_to_card()
            # The dialog ends HERE, not at the redraw: the instant path redraws
            # first and the background turn still needs the stashed
            # `confirm_facts` for its cross-check (clearing early silently
            # turned every instant confirm into a facts MISMATCH).
            await state.clear()

            # No post-outcome toast: the answer window died during the model
            # turn (the instant [[TOAST: …]] above replaced it — owner
            # decision 2026-07-04); the fresh card IS the success signal.

        # fix-2 ledger 5 (owner: «сразу перерисовывать последнее сообщение в
        # карточку … сейчас он отрабатывает, а потом перерисовывает — а это
        # неправильно»). The card is redrawn BEFORE the work, so her buttons
        # are alive at once and the heavy turn runs behind it.
        #
        # The trace is the crash net: a dead process cannot page the error
        # topic and a restarted one remembers nothing, so one row says «a
        # confirm was in flight» until the work lands (design §4.11). Opening
        # it is SYNCHRONOUS and its failure ABORTS the instant path — the net
        # must never make ✅ less safe than it was.
        row_id: int | None = None
        try:
            row_id = await unfinished.insert(
                contact_id=contact_id,
                manager_id=tid,
                facts=_facts_dict(data.get("confirm_facts")),
                confirm_msg_id=cb.message.message_id if cb.message else 0,
            )
        except (asyncpg.PostgresError, asyncpg.InterfaceError):
            logger.exception("unfinished_confirm_insert_failed", **log_extra)

        deps = _brain_deps(
            bot=bot,
            manager=process_manager,
            state=state,
            tid=tid,
            flow_run_id=flow_run_id,
            contact_id=contact_id,
        )
        if row_id is None:
            # No net → the old AWAITED flow, unchanged. Slower, never wrong.
            await confirm_turn(
                deps,
                tool_context=tool_context,
                outcome_ok=outcome_ok,
                on_success=_on_success,
                log_extra=log_extra,
            )
            return

        await _redraw_now(_collapse_to_card, log_extra)
        fire_and_forget_confirm(
            _run_confirm_behind_the_card(
                dataclasses.replace(deps, silent=True),
                tool_context=tool_context,
                outcome_ok=outcome_ok,
                on_success=_on_success,
                unfinished=unfinished,
                row_id=row_id,
                log_extra=log_extra,
            ),
            tid=tid,
        )

    @router.callback_query(
        # fix-5 F2-39: `normalizing` joins `in_dialog`. The kill middleware already
        # stopped the model, but NO handler claimed the click — it fell through to
        # the stale-flow catch-all and told the manager «Сессия истекла» about a
        # LIVE dialog. §34: the StateFilter stays adjacent to the step filter.
        StateFilter(BrainDialogSG.in_dialog, BrainDialogSG.normalizing),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def on_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        process_manager: FromDishka[NormalizerProcessManager],
    ) -> None:
        assert cb.from_user is not None
        assert cb.bot is not None
        tid = cb.from_user.id
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        # The entry anchor is EXCLUDED — the submenu is re-rendered ONTO it
        # (deleting then editing it is a dead-msg bug; Gemini review finding).
        to_delete = [
            int(mid)
            for mid in data.get("dialog_msg_ids", [])
            if int(mid) != entry_msg_id
        ]
        if to_delete:
            await delete_messages_chunked(cb.bot, tid, to_delete)
        await state.set_state(None)
        await leave_claude_surface(tid, (process_manager,), operator_id=tid)
        from apps.potential.services.safe_fetch import safe_fetch_card

        card = await safe_fetch_card(
            card_fetcher, contact_id=contact_id, telegram_id=tid
        )
        if card is not None and entry_msg_id:
            fire_and_forget_sub_track_b_menu_render(
                cb.bot, tid, card=card, msg_id=entry_msg_id
            )
        logger.info(
            "brain_dialog_cancelled",
            telegram_id=tid,
            contact_id=contact_id,
            flow_run_id=data.get("flow_run_id"),
            # card_gone=True → the submenu re-render was skipped and the entry
            # message is left stale (recoverable via the list) — reconstruction
            # must be able to tell the two endings apart.
            card_gone=card is None,
        )

    return router
