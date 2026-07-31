"""Producer dialog — the buttonless brain-conducted 🧪 surface (1c §4.4/§4.1).

The manager types / drops a passport photo; the `manager-operator` brain
(surface MANAGER_ANALYSES) conducts via the `brain_dialog` engine; CODE keeps
the frame: entry render, C16 prompt blocks, C20 capture, the C7 DB-outcome
snapshot and the dialog collapse. Program screen + calendar are GONE — the
brain asks for everything in ONE message (owner-locked)."""

from __future__ import annotations

import asyncio
import contextlib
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
from apps.potential.mcp_producer_tools import (
    DELIVERY_TOOLS,
    PRESS_PRECEDENCE,
    PRODUCER_TOOL_RUNNERS,
)
from apps.potential.providers.confirm_deps import ProducerConfirmDeps
from apps.potential.providers.intake_deps import ProducerIntakeDeps
from apps.potential.providers.normalizer import NormalizerProcessManager
from apps.potential.repositories.redis_potential_session import (
    SCREEN_CARD,
    SCREEN_DIALOG,
    RedisPotentialSession,
)
from apps.potential.services.mirror import mirror_skip
from apps.potential.services.producer_state import ProducerStateSource
from apps.potential.services.protocols import (
    AdvisorContextSource,
    CardFetcher,
)
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    append_dialog_msgs,
    feed_input,
)
from libs.flows.dialog_collapse import CollapsePolicy, collapse_dialog
from libs.flows.press_toast import flash_press_toast
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.llm.capture.model import DialogMeta, DialogOutcome
from libs.llm.engine.claude_runner import leave_claude_surface
from libs.llm.mcp.registry import ToolContext, ToolResult
from libs.models.enums import FileSource, Surface
from libs.models.manager import Manager
from libs.telegram.colored_button import styled_button
from libs.telegram.delete_messages import delete_messages_chunked
from libs.telegram.download import download_file_to_path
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
    "Think hard about this turn: it carries a file — read it carefully and "
    "walk the identity ladder before you answer."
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
    session: RedisPotentialSession,
    reply_to_message_id: int | None = None,
) -> None:
    """Entry (design §4.1): catch-all cleanup → FSM scratch → edit the card
    message into header + the bold invitation + single [◀ Назад].

    `session` names the DIALOG screen (fix-3 §4.8): the instant mirror must
    never repaint a card over a live conversation, and it decides that by the
    screen's NAME rather than by luck. REQUIRED on purpose — an optional
    default let every production call site skip it, and the guard never armed
    (fix-3 Post-work, code-reviewer finding 1)."""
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
            "flow_run_id": flow_run_id,
            # The thread's [Ответить] anchor — copied into the ToolContext
            # at both turn sites (code-supplied, never a model arg).
            "reply_to_message_id": reply_to_message_id,
        }
    )
    await session.set_current_screen(tid, SCREEN_DIALOG)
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


async def _redraw_now(
    collapse: Callable[[], Awaitable[None]], log_extra: dict[str, Any]
) -> None:
    """Redraw the card — and never let that cost the commit.

    The redraw is the manager's «done» signal, not the commit itself. If it
    fails, the press has still done its job: aborting here would make ✅ LESS
    reliable, which is the one thing this path may not do. So the failure
    PAGES (D5 — never silent) and the press finishes.
    """
    try:
        await collapse()
    except (
        TelegramBadRequest,
        TelegramForbiddenError,
        TelegramNetworkError,
        TelegramServerError,
    ):
        # Forbidden included: a manager who blocked the bot must not abort the
        # rest of the press.
        logger.exception("confirm_instant_redraw_failed", **log_extra)


class FsmStagingStore:
    """The producer dialog's compose-turn parking spot (fix-3 §4.6).

    Every staging turn REPLACES the list: the manager's latest message is the
    only intent that may still be pressed, exactly the stale-overwrite rule
    `confirm_toast` already follows. One store lives for one turn, so it knows
    its own first append — no read-modify-write race with the engine (the
    `normalizing` content block serializes the turn anyway).
    """

    __slots__ = ("_state", "_turn")

    def __init__(self, state: FSMContext) -> None:
        self._state = state
        self._turn: list[dict[str, Any]] | None = None

    async def append(self, tool: str, args: dict[str, Any]) -> None:
        """Park one validated action for the coming ✅."""
        if self._turn is None:
            self._turn = []  # first stage of THIS turn — the old list dies here
        self._turn.append({"tool": tool, "args": args})
        await self._state.update_data(staged_actions=list(self._turn))

    def staged_args(self, tool: str) -> dict[str, Any] | None:
        """The latest args parked for `tool` on THIS turn (None before the first
        append of the turn — the previous turn's list is dead by contract)."""
        for item in reversed(self._turn or []):
            if item["tool"] == tool:
                return dict(item["args"])
        return None


def _staged_actions(data: dict[str, Any]) -> list[dict[str, Any]]:
    """The parked actions, in the CODE-pinned execution order (grill §5.10 —
    the brain's staging order is advisory). Unknown tool names are dropped
    loudly: a press may run only what this build knows how to run."""
    raw = data.get("staged_actions") or []
    actions: list[dict[str, Any]] = []
    for item in raw:
        tool = str(item.get("tool", "")) if isinstance(item, dict) else ""
        if tool not in PRODUCER_TOOL_RUNNERS:
            logger.error("producer_press_unknown_tool", tool=tool)
            continue
        actions.append({"tool": tool, "args": dict(item.get("args") or {})})
    return sorted(actions, key=lambda a: PRESS_PRECEDENCE[a["tool"]])


def _staged_appointment_date(actions: list[dict[str, Any]]) -> str:
    """The date the press is about to COMMIT — what the weekday seatbelt must
    check (grill §5.12: two stashes must not disagree about one date, so the
    staged args are the single truth; `[[FACTS:]]` no longer decides here)."""
    for action in actions:
        if action["tool"] in ("send_to_lab", "reschedule_send"):
            args = action["args"]
            return str(args.get("appointment_date") or args.get("new_date") or "")
    return ""


def _is_refusal(result: ToolResult) -> bool:
    """A tool answered «no» — a refused/error result, not a commit."""
    if result.get("is_error"):
        return True
    content = result.get("content") or []
    text = str(content[0].get("text", "")) if content else ""
    return text.startswith(("refused:", "error:"))


_press_delivery_tasks: set[asyncio.Task[None]] = set()


def fire_and_forget_press_deliveries(
    coro: Coroutine[Any, Any, None], *, tid: int
) -> None:
    """Run the delivery-class staged actions behind the redrawn card —
    SUPERVISED (named task + strong reference + done-callback), so a crash
    pages the error topic instead of vanishing with the task."""
    task = asyncio.create_task(coro, name=f"press-deliveries-{tid}")
    _press_delivery_tasks.add(task)
    task.add_done_callback(_press_delivery_tasks.discard)
    task.add_done_callback(lambda t: _on_press_delivery_done(tid, t))


def _on_press_delivery_done(tid: int, task: asyncio.Task[None]) -> None:
    if not task.cancelled() and (exc := task.exception()) is not None:
        logger.error("press_delivery_crashed", tid=tid, exc_info=exc)


async def drain_pending_press_deliveries() -> None:
    """Await every delivery running behind a card — the tests' flush."""
    if _press_delivery_tasks:
        await asyncio.gather(*_press_delivery_tasks, return_exceptions=True)


async def _run_press_deliveries(
    actions: list[dict[str, Any]],
    ctx: ToolContext,
    log_extra: dict[str, Any],
) -> None:
    """Post the delivery-class actions, one after another, on the group budget.

    A failure here PAGES and nothing else (design §4.5, owner ruling): the
    manager's signal is the card line — present = it landed, absent = a retry
    is safe, because nothing was committed.
    """
    for action in actions:
        tool = action["tool"]
        try:
            result = await PRODUCER_TOOL_RUNNERS[tool](action["args"], ctx)
        except Exception:
            # Per-item boundary in a supervised background loop: one dead
            # delivery must not swallow the rest of the manager's press.
            logger.exception("producer_press_delivery_crashed", tool=tool, **log_extra)
            continue
        if _is_refusal(result):
            logger.error(
                "producer_press_delivery_refused",
                tool=tool,
                reply=result["content"][0]["text"],
                **log_extra,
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
        # vision-speed §4.6: capture + the capture-time eye ride ONE key — they
        # always travel together, and the handler is at its argument budget.
        intake: FromDishka[ProducerIntakeDeps],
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
        if msg.photo or msg.document or msg.video:
            if msg.photo:
                file_id, kind = msg.photo[-1].file_id, "photo"
                mime = "image/jpeg"
            elif msg.video is not None:
                file_id, kind = msg.video.file_id, "video"
                mime = msg.video.mime_type or "video/mp4"
            else:
                assert msg.document is not None
                file_id, kind = msg.document.file_id, "document"
                mime = msg.document.mime_type or "application/octet-stream"
            scratch = _scratch_path(file_id)
            try:
                # C20: total capture BEFORE the model — download through the ONE
                # retrying helper (libs.telegram.download), then files row + GCS.
                await download_file_to_path(msg.bot, file_id, scratch)
                await intake.capture.capture(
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
            # vision-speed §4.6: the eye starts NOW, in parallel with the
            # brain's first thought — `read_file` then awaits a task already in
            # flight. Only after a SUCCESSFUL capture: without a files row and a
            # gs:// URI the eye has nothing to read, and a speculative call
            # would burn a Gemini read to answer `unreadable`.
            intake.prefetcher.start(
                file_id=file_id,
                mime=mime,
                telegram_id=tid,
                contact_id=contact_id or None,
            )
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

        # vision-speed §4.10: the SESSION POINTER is the oracle, not a
        # write-ahead FSM flag. The pointer exists iff SOME turn of this dialog
        # SUCCEEDED (`set_pointer` fires only on success; entry's
        # `leave_claude_surface` clears it), so every path that LOSES the
        # session — a first-turn error, a `fail_and_clear` resume failure —
        # converges on «no session ⇒ full preamble next message». A mid-dialog
        # turn-limit deliberately KEEPS the healthy session (T11: no retry, no
        # pointer write), and its own memory is what makes the bare-INPUT
        # resume safe there. That split kills the confabulations at the root.
        store = process_manager.session_store
        has_session = store is not None and await store.get_pointer(tid) is not None
        if not has_session:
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
        else:
            prompt = f"INPUT: {input_text}"

        # fix-1 #4: steer deeper thinking ONLY on the turn that carries a file
        # (THIS message's photo/document — not the sticky last_file_id).
        prompt = _with_think_hard(
            prompt, has_file=bool(msg.photo or msg.document or msg.video)
        )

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
            # fix-3 §4.6: a write tool on THIS turn validates and parks its
            # action here instead of refusing; ✅ then commits it in code.
            staging=FsmStagingStore(state),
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
        process_manager = confirm_deps.process_manager  # the seatbelt turn only
        card_fetcher = confirm_deps.card_fetcher
        session = confirm_deps.session
        settings = confirm_deps.settings
        data = await state.get_data()
        contact_id = int(data.get("contact_id", 0))
        flow_run_id = str(data.get("flow_run_id", ""))
        log_extra = {"flow_run_id": flow_run_id, "contact_id": contact_id}

        staged = _staged_actions(data)

        # T13 seatbelt: if the manager named a weekday that clashes with the
        # date the press is about to COMMIT, refuse and hand the brain a
        # SEATBELT directive to re-resolve — the ONE model path left on this
        # press. The date comes from the STAGED args (grill §5.12), not from
        # `[[FACTS:]]`: what will be committed is what must be checked.
        iso_date = _staged_appointment_date(staged)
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

        async def _collapse_to_card() -> None:
            """Redraw the dialog into her fresh card and bind the anchor.

            ONE edit carrying text + accordions + keyboard (§4.13): the card
            the manager reads after a press is never assembled in two steps.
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

        if not staged:
            # A confirm was shown with NOTHING staged: the brain skipped the tool
            # call its own rules require. That is a defect of the BRAIN, and only
            # the owner can repair it — so it pages the error topic at ERROR and
            # says nothing to the manager (owner 2026-07-30: «мне надо в еррор
            # топик слать, чтобы я починил, не менеджер»). A line she cannot act
            # on is noise; her fresh card below is the whole truth she needs.
            logger.error("producer_press_nothing_staged", **log_extra)
            await _redraw_now(_collapse_to_card, log_extra)
            await state.clear()
            await session.set_current_screen(tid, SCREEN_CARD)
            await leave_claude_surface(tid, (process_manager,), operator_id=tid)
            return

        # The ✅ toast fires NOW ([[TOAST: …]], owner decision 2026-07-04) and
        # the pressed buttons vanish with it: a dead [✅] invites a second press.
        await flash_press_toast(cb, callback_answer, data)
        if cb.message is not None:
            with contextlib.suppress(TelegramBadRequest):
                await bot.edit_message_reply_markup(
                    chat_id=tid,
                    message_id=cb.message.message_id,
                    reply_markup=None,
                )

        app_container = dishka_container.parent_container or dishka_container
        tool_context = ToolContext(
            telegram_id=tid,
            role=trainee.role,
            bot=bot,
            container=app_container,
            surface=Surface.MANAGER_ANALYSES,
            file_id=(str(data["last_file_id"]) if data.get("last_file_id") else None),
            file_kind=(
                str(data["last_file_kind"]) if data.get("last_file_kind") else None
            ),
            reply_to_message_id=(
                int(data["reply_to_message_id"])
                if data.get("reply_to_message_id")
                else None
            ),
            # The press IS the confirmed turn — every staged tool re-runs its
            # validation ladder against CURRENT state and then commits.
            confirmed=True,
            # Staging is over: a tool called here must commit, never re-park.
            staging=None,
            # CODE-supplied girl id (finding #1): tools key on it, the brain
            # never passes it. 0 = the FSM scratch is gone — pass None so the
            # tool refuses loudly instead of FK-crashing on 0.
            contact_id=contact_id or None,
        )

        logger.info(
            "producer_press_started",
            tools=[a["tool"] for a in staged],
            **log_extra,
        )
        sync_actions = [a for a in staged if a["tool"] not in DELIVERY_TOOLS]
        delivery_actions = [a for a in staged if a["tool"] in DELIVERY_TOOLS]
        drifted = False
        # Suppress the instant mirror for the presser's OWN events — this
        # handler already redraws her card, and a second edit would repaint it
        # underneath her finger. The LAB fan-out still fires: her reschedule
        # must repaint the board.
        with mirror_skip(tid):
            for action in sync_actions:
                try:
                    result = await PRODUCER_TOOL_RUNNERS[action["tool"]](
                        action["args"], tool_context
                    )
                except Exception:
                    # A raising tool gets the SAME graceful stop as a refusing
                    # one (fix-3 Post-work): the page below replaces the
                    # middleware propagation this catch removes, and the tail
                    # (redraw · state.clear · leave surface) MUST still run —
                    # without it she is stranded in a dialog whose keyboard the
                    # press already stripped.
                    logger.exception(
                        "producer_press_tool_crashed",
                        tool=action["tool"],
                        **log_extra,
                    )
                    drifted = True
                    break
                if _is_refusal(result):
                    # Multi-tool presses are non-transactional BY DESIGN (grill
                    # §5.1): whatever committed above STANDS, the rest is
                    # dropped, and a re-entered dialog stages only the
                    # remainder. Her fresh card below shows what is real.
                    logger.error(
                        "producer_press_refused",
                        tool=action["tool"],
                        reply=result["content"][0]["text"],
                        **log_extra,
                    )
                    drifted = True
                    break
            if not drifted and delivery_actions:
                # The action IS a group post on the 20/min budget — it must
                # never make the press wait (design §4.6).
                fire_and_forget_press_deliveries(
                    _run_press_deliveries(delivery_actions, tool_context, log_extra),
                    tid=tid,
                )

        await _redraw_now(_collapse_to_card, log_extra)
        await state.clear()
        await session.set_current_screen(tid, SCREEN_CARD)
        # The press IS the end of the dialog: with the model turn gone, nothing
        # else stops the process, clears its memory or closes the ф2 capture
        # frame — the lab press's own exit, reused (`capture_outcome` locked to
        # confirmed, exactly what `confirm_turn` used to write).
        await leave_claude_surface(
            tid,
            (process_manager,),
            operator_id=tid,
            capture_outcome=DialogOutcome.CONFIRMED,
        )
        # A drifted press is silent for her too (owner 2026-07-30): the refusal
        # already paged the error topic above with the tool and its exact words,
        # and the fresh card beside her states the real state. She cannot fix a
        # race between the lab and her own press — the owner can.
        logger.info(
            "producer_press_completed",
            tools=[a["tool"] for a in staged],
            drifted=drifted,
            **log_extra,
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
        # The screen goes back to the track-B sub-card the moment its render
        # runs below — `sub_card_buttons` owns that name, one writer per screen.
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
