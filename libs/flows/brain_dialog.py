"""brain_dialog — the buttonless conductor engine (1c §4.1, foundation §3).

The manager (or, in 1d, a lab operator) types free text; the surface BRAIN
conducts the dialog via `ClaudeProcessManager.send(tool_context=…)`. CODE keeps
only the deterministic frame: the busy FSM window, the reply keyboards (C19),
the `[[CONFIRM]]` sentinel contract (C5) and the ✅ DB-outcome seatbelt (C7).

Six lab-ready seams (C6 — ALL project specifics enter as callbacks/values):
1. `DialogTarget` — where replies go (manager DM now; group+topic in 1d).
2. `dialog_key` — the process/session key (DM: telegram_id; group: case/send id).
3. `output_language` — fixed, or None = the user's UI language.
4. `outcome_ok` — the ✅ DB-outcome verifier (C7), adapter-supplied.
5. `on_success` — the adapter's collapse+cleanup (see `dialog_collapse`).
6. input feed — the adapter's aiogram handlers call `feed_input`.

This module imports libs ONLY (drift-locked) — the aiogram router, DI and
renders live in the consumer adapter (`producer_dialog.py`).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import structlog
from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    ReplyParameters,
)

from libs.core.i18n import current_lang
from libs.core.uzbek_latin import guard_uzbek_latin
from libs.flows.brain_markers import (
    parse_reply_markers,
    scrub_marker_fragments,
    split_silent_line,
    strip_leading_question_icon,
)
from libs.flows.group_confirm import (
    group_confirm_keyboard,
    post_group_confirm,
    reply_marker_params,
    resolve_confirm_files,
)
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.flows.topic_turns import TurnOutcome
from libs.llm.capture.model import DialogMeta, DialogOutcome, TurnKind
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.claude_runner import (
    SessionRoute,
    fire_and_forget_stream,
    run_once,
)
from libs.llm.mcp.registry import ToolContext

if TYPE_CHECKING:
    from libs.llm.capture.recorder import DialogHandle
    from libs.telegram.group_sender import GroupSender
from libs.middleware.dialog.content_filter import (
    ContentFilterMiddleware,
    ContentRule,
)
from libs.telegram.colored_button import styled_button
from libs.telegram.llm_message import send_llm_text
from libs.telegram.markdown_html import md_to_telegram_html
from libs.telegram.media_albums import FilePair
from libs.templates.claude_banners import (
    ClaudeBannerTemplates,
    ErrorCategory,
    log_claude_error,
)
from libs.templates.content_filter import ContentFilterTemplates
from libs.templates.flows import FlowPrompts

logger = structlog.get_logger(__name__)

# Telegram hard limit on a media caption (chars after entity parsing).
_CAPTION_MAX = 1024

# Fatal categories get Cancel only (retry-in-place is pointless); kept as a
# 1-line copy of the normalizer's split — the engine must not import apps.*.
_FATAL_CATEGORIES: frozenset[ErrorCategory] = frozenset({"credit_limit", "auth"})


class BrainDialogSG(StatesGroup):
    in_dialog = State()  # typed input OPEN
    normalizing = State()  # busy window (model streaming) — content-blocked
    committing = State()  # post-✅ window — content-blocked


_BRAIN_STATES = frozenset(
    s.state
    for s in (
        BrainDialogSG.in_dialog,
        BrainDialogSG.normalizing,
        BrainDialogSG.committing,
    )
)


@dataclass(frozen=True, slots=True)
class DialogTarget:  # seam 1
    chat_id: int
    # Group-topic placement (the 1d lab dialogs): forwarded as
    # message_thread_id by every send path — run_once placeholder, engine
    # replies, banners, saved-screen note. None = plain DM (manager surface).
    thread_id: int | None = None


@dataclass(frozen=True, slots=True)
class ReplyPosted:
    """What one posted brain reply looked like — handed to `on_reply_posted`
    (f7 §4.2): the runners insert the proposal fate row from it."""

    body: str
    is_confirm: bool
    facts_raw: str | None
    msg_ids: tuple[int, ...]


type OnReplyPosted = Callable[[ReplyPosted], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class ObserverSeam:
    """The GROUP-observer bundle (f8b design §4.7): the engine consumes
    `on_reply_posted` + presence. The §4.4 strip-keyboard callback lives on
    `FateHookSeams` (post-work reviewer finding: a copy carried here too was
    never read — a dead field on a dedup type is worse than none)."""

    on_reply_posted: OnReplyPosted
    # F2-53 §3: the confirm's evidence-file resolver (facts_raw → pairs). Doctor
    # only — the lab's glance files are the operator's own visible messages
    # (re-posting them would duplicate the screen), so it stays None there.
    confirm_files: Callable[[str | None], Awaitable[list[FilePair]]] | None = None
    # F2-12: the message ids the topic's INPUT exposed — the ONLY ids a
    # [[REPLY:#id]] marker may anchor to (an invented id is a fabrication).
    reply_targets: frozenset[int] = frozenset()


@dataclass(frozen=True, slots=True)
class BrainTurnDeps:
    bot: Bot
    manager: ClaudeProcessManager
    state: FSMContext
    target: DialogTarget
    dialog_key: int  # seam 2 (DM = telegram_id; group = case/send id, ф5а T4)
    output_language: str | None  # seam 3 (None = OUTPUT-LANGUAGE per UI lang)
    # ф2 capture (§4.7): the adapter supplies the dialog's meta (surface, party,
    # flow_run_id, contact_id, dialog_key). None → no capture (the recorder
    # reaches every site via manager.recorder; both must be set — double guard).
    capture_meta: DialogMeta | None = None
    # f7 observer seams (§4.2), merged f8b T2. Default None keeps every DM
    # surface byte-identical (G5 drift-lock): only the two GROUP runners wire
    # an ObserverSeam. Its hook fires after a posted reply (never on
    # silent/rebuild/drop); the CALLBACK owns its errors (Clarify 8) — the
    # engine does not wrap it: a fate-write failure must never un-post the
    # already-visible reply (G4 human-first).
    observer_seam: ObserverSeam | None = None
    # fix-1 F2-21 residue: the flood-aware gateway for GROUP traffic. Set by
    # the two GROUP runners ONLY; DM surfaces leave it None and keep sending
    # through `bot` byte-identically. When set, every engine reply/banner into
    # the group queues through it instead of a raw `bot.send_*`.
    group_sender: GroupSender | None = None
    # fix-2 §4.11: run this turn with no «⏳ Запускаюсь…» bubble (instant ✅).
    silent: bool = False


async def _open_capture(deps: BrainTurnDeps) -> DialogHandle | None:
    """Find-or-create this dialog's handle (the only awaited capture work on
    the reply path; a same-flow re-open is pure memory). None when uncaptured."""
    recorder = deps.manager.recorder
    if recorder is None or deps.capture_meta is None:
        return None
    # try_open degrades to None on a DB failure — feed_input must not raise
    # into the aiogram handler because capture could not open (answer path).
    return await recorder.try_open(deps.capture_meta)


def _close_capture(deps: BrainTurnDeps, outcome: DialogOutcome) -> None:
    """Close the registered handle for this dialog (no-op when uncaptured or
    already popped — over-callable, mirrors leave_claude_surface). ф3 carry-in 3:
    close via `capture_meta` (the SAME object open() registered) so the open-key
    and close-key can never drift, including under Variant A's operator-scoped key."""
    recorder = deps.manager.recorder
    if recorder is not None and deps.capture_meta is not None:
        recorder.close_meta(deps.capture_meta, outcome)


def _close_capture_on_fatal(
    deps: BrainTurnDeps, category: ErrorCategory | None
) -> None:
    """§4.7: a FATAL error ends the dialog (outcome error); a transient one
    leaves it OPEN so the retry continues the same dialog."""
    if category in _FATAL_CATEGORIES:
        _close_capture(deps, DialogOutcome.ERROR)


def _amend_shown_if_rewritten(
    capture: DialogHandle | None,
    *,
    body: str,
    toast: str | None,
    raw_body: str,
    raw_toast: str | None,
) -> None:
    """O1: record `shown` on the brain_reply turn ONLY when the Latin guard
    rewrote the human-visible text (marker stripping alone never triggers it)."""
    if capture is not None and (body, toast) != (raw_body, raw_toast):
        capture.amend_last(TurnKind.BRAIN_REPLY, {"shown": body, "shown_toast": toast})


def register_content_rules(content_mw: ContentFilterMiddleware) -> None:
    """Register the BrainDialogSG ContentRules (1d Task 15 / Gemini F4).

    BOTH consumers (the potential producer and the lab dialog) call THIS —
    the rule objects are built from the same libs templates, so they compare
    EQUAL and `ContentFilterMiddleware.register` is an idempotent no-op on
    the second caller. A differently-worded rule at a consumer would crash
    startup with ValueError (deliberate — one contract, one wording)."""
    busy = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress,
    )
    open_rule = ContentRule(
        # vision-speed §4.7: `video` — Gemini reads a gs:// clip natively, audio
        # included. DM only (the middleware exits early for group chats).
        allowed=frozenset({"text", "photo", "document", "video"}),
        error_msg=FlowPrompts.brain_send_file_or_text,
    )
    for state, rule in (
        (BrainDialogSG.in_dialog, open_rule),
        (BrainDialogSG.normalizing, busy),
        (BrainDialogSG.committing, busy),
    ):
        assert state.state is not None
        content_mw.register(state.state, rule)


def _step_btn(action: FlowStepAction, label: str) -> InlineKeyboardButton:
    return styled_button(label, FlowStepCb(step=action).pack(), style="primary")


def _cancel_btn() -> InlineKeyboardButton:
    return _step_btn(FlowStepAction.CANCEL, FlowPrompts.flow_cancel_label())


def build_confirm_keyboard() -> InlineKeyboardMarkup:
    """F2-37: a DM confirmation offers ✅ and ◀ — nothing else.

    ✏️ Исправить is GONE (owner 2026-07-22): typed input is always open in this
    dialog, so the manager just WRITES and his text IS the correction. A button
    that only re-opened what was never closed was pure noise."""
    confirm = _step_btn(FlowStepAction.CONFIRM, FlowPrompts.confirm_label())
    return InlineKeyboardMarkup(inline_keyboard=[[confirm], [_cancel_btn()]])


def build_question_keyboard() -> InlineKeyboardMarkup:
    """F2-37: a DM question offers ◀ only — the answer is typed, not pressed."""
    return InlineKeyboardMarkup(inline_keyboard=[[_cancel_btn()]])


# The engine's own name for the question/idle keyboard. `build_question_keyboard`
# is the public spelling. (It was ALSO the thinking placeholder's keyboard under
# fix-5 F2-44 — that consumer is gone, fix-2 ledger 2.)
_cancel_keyboard = build_question_keyboard


def _reply_keyboard(
    deps: BrainTurnDeps, *, is_confirm: bool
) -> InlineKeyboardMarkup | None:
    """A GROUP confirm wears the ONE blue «Подтвердить» (F2-53 §3); DM confirms
    keep the 3-button row. A plain reply is cancel-only on DM surfaces and
    BUTTONLESS under the observer — a question is a plain message, real
    correspondence (f8b §4.10, row 22)."""
    if is_confirm:
        if deps.observer_seam is not None:
            return group_confirm_keyboard()
        return build_confirm_keyboard()
    return None if deps.observer_seam is not None else _cancel_keyboard()


async def _notify_reply_posted(
    deps: BrainTurnDeps,
    *,
    body: str,
    is_confirm: bool,
    facts: str | None,
    msg_ids: list[int],
) -> None:
    """Fire the f7 fate hook after a posted reply. The callback owns its errors
    (Clarify 8) — no engine wrap: a fate-write failure never un-posts the
    already-visible reply (G4 human-first)."""
    if deps.observer_seam is None:
        return
    await deps.observer_seam.on_reply_posted(
        ReplyPosted(
            body=body, is_confirm=is_confirm, facts_raw=facts, msg_ids=tuple(msg_ids)
        )
    )


async def append_dialog_msgs(state: FSMContext, msg_ids: list[int]) -> None:
    """Track BOT messages for the eventual collapse; the LAST bot message is
    the collapse's edit-into-anchor candidate. PUBLIC — adapters must append
    their own bot replies through THIS (never raw `update_data`) so the
    `last_bot_msg_id` invariant has exactly one writer."""
    if not msg_ids:
        return
    data = await state.get_data()
    ids = list(data.get("dialog_msg_ids", []))
    ids.extend(msg_ids)
    await state.update_data(dialog_msg_ids=ids, last_bot_msg_id=msg_ids[-1])


async def _send_reply(
    deps: BrainTurnDeps,
    body: str,
    keyboard: InlineKeyboardMarkup | None,
    photo_id: str | None,
    reply_parameters: ReplyParameters | None = None,
) -> list[int]:
    """Send the turn's reply; a whitelisted [[PHOTO:]] rides as a photo with
    the body as HTML caption (over-1024 caption → bare photo + text follow-up
    carrying the keyboard). `reply_parameters` (F2-12) anchors the FIRST sent
    message. Returns every sent message id in order."""
    if photo_id is None:
        msgs = await send_llm_text(
            deps.bot,
            deps.target.chat_id,
            body,
            reply_markup=keyboard,
            message_thread_id=deps.target.thread_id,
            sender=deps.group_sender,
            reply_parameters=reply_parameters,
        )
        return [m.message_id for m in msgs]
    caption = md_to_telegram_html(body)
    if len(caption) <= _CAPTION_MAX:
        msg = await _send_photo(
            deps,
            photo_id,
            caption=caption,
            parse_mode="HTML",
            reply_markup=keyboard,
            reply_parameters=reply_parameters,
        )
        return [msg.message_id]
    photo_msg = await _send_photo(deps, photo_id, reply_parameters=reply_parameters)
    msgs = await send_llm_text(
        deps.bot,
        deps.target.chat_id,
        body,
        reply_markup=keyboard,
        message_thread_id=deps.target.thread_id,
        sender=deps.group_sender,
    )
    return [photo_msg.message_id, *(m.message_id for m in msgs)]


async def _send_photo(
    deps: BrainTurnDeps,
    photo_id: str,
    *,
    caption: str | None = None,
    parse_mode: str | None = None,
    reply_markup: InlineKeyboardMarkup | None = None,
    reply_parameters: ReplyParameters | None = None,
) -> Message:
    """One photo out — through the flood-aware gateway for GROUP traffic
    (fix-1 F2-21), raw `bot` on DM surfaces."""
    if deps.group_sender is not None:
        assert deps.target.thread_id is not None
        return await deps.group_sender.send_photo(
            deps.target.chat_id,
            photo_id,
            message_thread_id=deps.target.thread_id,
            caption=caption,
            parse_mode=parse_mode,
            reply_markup=reply_markup,
            reply_parameters=reply_parameters,
        )
    return await deps.bot.send_photo(
        chat_id=deps.target.chat_id,
        photo=photo_id,
        caption=caption,
        parse_mode=parse_mode,
        reply_markup=reply_markup,
        message_thread_id=deps.target.thread_id,
        reply_parameters=reply_parameters,
    )


async def _send_plain(
    deps: BrainTurnDeps,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    """One plain (already-final) text out — through the flood-aware gateway for
    GROUP traffic (fix-1 F2-21), raw `bot` on DM surfaces. Groups are
    silent-failure today, but a future non-silent group banner must not
    raw-send into the shared 20/min budget."""
    if deps.group_sender is not None:
        assert deps.target.thread_id is not None
        return await deps.group_sender.send_message(
            deps.target.chat_id,
            message_thread_id=deps.target.thread_id,
            text=text,
            reply_markup=reply_markup,
        )
    return await deps.bot.send_message(
        chat_id=deps.target.chat_id,
        text=text,
        reply_markup=reply_markup,
        message_thread_id=deps.target.thread_id,
    )


async def _send_banner(
    deps: BrainTurnDeps, text: str, category: ErrorCategory | None
) -> None:
    # F2-37: a banner's way forward is to write again, its way out is ◀ —
    # so every category (fatal or not) now wears the same single button.
    msg = await _send_plain(deps, text, build_question_keyboard())
    await append_dialog_msgs(deps.state, [msg.message_id])


async def feed_input(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
) -> None:
    """in_dialog → normalizing, then fire_and_forget_stream(_turn_task). The
    adapter builds `prompt` (C16 blocks) and `tool_context`. F2-38: the
    inbound path NEVER dies silently — cosmetic steps are skipped on any
    error; a total failure shows the bilingual fallback + ◀ and pages."""
    try:
        await _feed_input_body(
            deps, prompt=prompt, tool_context=tool_context, log_extra=log_extra
        )
    except Exception:
        logger.exception("brain_dialog_input_failed", **log_extra)
        try:
            msg = await _send_plain(
                deps, FlowPrompts.brain_input_failed(), _cancel_keyboard()
            )
            await append_dialog_msgs(deps.state, [msg.message_id])
        except Exception:
            # The human got NOTHING — distinguishable from a delivered fallback.
            logger.error("brain_dialog_fallback_send_failed", **log_extra)


async def _feed_input_body(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
) -> None:
    # New input retires every EARLIER keyboard (the normalizer's pattern,
    # text_input_cli: strip-then-think): a typed correction must kill the
    # previous confirm's live [✅] — pressing it later would confirm a stale
    # intent. User-message ids in the ledger just 400 → suppressed.
    data = await deps.state.get_data()
    strip_failures = 0
    strip_last_error = ""
    for mid in data.get("dialog_msg_ids", []):
        try:
            await deps.bot.edit_message_reply_markup(
                chat_id=deps.target.chat_id,
                message_id=int(mid),
                reply_markup=None,
            )
        except TelegramBadRequest:
            continue  # user-message ids / already stripped — routine
        except TelegramAPIError as exc:
            # Any OTHER Telegram failure (network reset, 5xx, forbidden): a
            # cosmetic step must NEVER block the brain hand-off (F2-38 live
            # shape — a connection reset killed intake). A non-Telegram error
            # is a bug — it propagates to feed_input's outer net (page + reply).
            strip_failures += 1
            strip_last_error = str(exc)
    if strip_failures:
        logger.warning(
            "brain_dialog_keyboard_strip_failed",
            failures=strip_failures,
            error=strip_last_error,
            **log_extra,
        )
    lang = deps.output_language or current_lang()
    full_prompt = f"OUTPUT-LANGUAGE: {lang}\n{prompt}"
    # Open (find-or-create) the capture handle BEFORE the busy transition — the
    # one awaited capture call; the engine records this turn's message/reply on it.
    capture = await _open_capture(deps)
    await deps.state.set_state(BrainDialogSG.normalizing)
    fire_and_forget_stream(
        _turn_task(
            deps,
            prompt=full_prompt,
            lang=lang,
            tool_context=tool_context,
            log_extra=log_extra,
            capture=capture,
        ),
        tid=deps.dialog_key,
        name=f"brain-dialog-{deps.dialog_key}",
    )


async def _turn_task(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    lang: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
    capture: DialogHandle | None = None,
) -> None:
    # Last-resort guard (logging.md §5 — no silent bot failure): an unexpected
    # raise would strand the manager in `normalizing` (content-blocked, no
    # buttons) in dead silence. Log once, reopen input, show the generic banner.
    try:
        await _turn_task_body(
            deps,
            prompt=prompt,
            lang=lang,
            tool_context=tool_context,
            log_extra=log_extra,
            capture=capture,
        )
    except Exception:
        logger.exception("brain_dialog_turn_failed", **log_extra)
        if await deps.state.get_state() == BrainDialogSG.normalizing.state:
            await deps.state.set_state(BrainDialogSG.in_dialog)
        try:
            await _send_banner(deps, FlowPrompts.brain_could_not_process(), None)
        except Exception:
            # The human got NOTHING — distinguishable from a delivered fallback.
            logger.error("brain_dialog_fallback_send_failed", **log_extra)


def _guard_uz_output(
    body: str,
    toast: str | None,
    *,
    lang: str,
    log_extra: dict[str, Any],
) -> tuple[str, str | None]:
    """Latinize what a person READS, when the turn speaks Uzbek.

    ф1а Post-work: the brain slips a Cyrillic character into its Uzbek line
    ≈1/3 of runs and no prompt wording stops it (the lab stops trusting a
    message that looks like a machine glitch), so the guarantee is code's.
    Only the human-visible halves — `[[FACTS:]]` is machine JSON cross-checked
    against the DB and carries the girl's own Russian name, so latinizing it
    would corrupt the check.
    """
    if lang != "uz":
        return body, toast
    return (
        guard_uzbek_latin(body, field="body", **log_extra),
        None if toast is None else guard_uzbek_latin(toast, field="toast", **log_extra),
    )


async def _persist_photo_whitelist(
    deps: BrainTurnDeps, tool_context: ToolContext
) -> None:
    """Persist the turn's search_identity photo ids BEFORE the marker check — the
    confrontation reply carries its `[[PHOTO:]]` in the SAME turn (C13), and only a
    whitelisted id is ever posted."""
    if not tool_context.signals.photo_file_ids:
        return
    data = await deps.state.get_data()
    whitelist = [str(i) for i in data.get("identity_photo_ids", [])]
    fresh = [i for i in tool_context.signals.photo_file_ids if i not in whitelist]
    if fresh:
        await deps.state.update_data(identity_photo_ids=whitelist + fresh)


def _resolve_silent_pass(final_text: str, log_extra: dict[str, Any]) -> str | None:
    """The `[[SILENT:]]` contract (ф5 §4.18-A5). None = a whole-reply silent pass
    (post nothing, reopen input); otherwise the text to deliver — a marker mixed
    with a body violates «one reply, one type», so the line is dropped, logged
    and the body still reaches the person."""
    body, reason = split_silent_line(final_text)
    if reason is None:
        return final_text
    if not body.strip():
        logger.info("brain_dialog_silent_pass", reason=reason, **log_extra)
        return None
    logger.warning("brain_dialog_silent_line_ignored", **log_extra)
    return body


async def _handle_turn_error(
    deps: BrainTurnDeps,
    *,
    error_text: str | None,
    log_extra: dict[str, Any],
    silent_failures: bool,
    failure_streak: int,
) -> TurnOutcome:
    """The engine-error / empty-reply branch. A DM surface pages + posts a
    banner + commits (POSTED). f8a §4.5: a GROUP surface stays SILENT — NO
    banner, state left in_dialog, batch NOT consumed (FAILED); it pages on the
    FIRST failure and logs INFO on the retries."""
    classified = ClaudeBannerTemplates.classify_error(error_text or "")
    # ф2: the engine already recorded the error TURN (framed handles are never
    # closed by the engine — the frame owns the close).
    _close_capture_on_fatal(deps, classified.category)
    if silent_failures:
        if failure_streak == 0:
            log_claude_error(
                classified,
                "brain_dialog_claude_error",
                error=error_text or "empty_response",
                **log_extra,
            )
        else:
            logger.info(
                "brain_dialog_claude_error_retry",
                category=classified.category,
                **log_extra,
            )
        return TurnOutcome.FAILED
    log_claude_error(
        classified,
        "brain_dialog_claude_error",
        error=error_text or "empty_response",
        **log_extra,
    )
    banner = classified.banner_or(FlowPrompts.brain_could_not_process())
    # Banner + id-append happen while still content-blocked (review [9]); a send
    # failure is caught by _turn_task's guard which reopens input — the manager
    # is never stranded in the busy window.
    await _send_banner(deps, banner, classified.category)
    await deps.state.set_state(BrainDialogSG.in_dialog)
    # An error banner IS a visible answer — commit the batch (a group turn must
    # not spin on a paid retry loop, grill №2).
    return TurnOutcome.POSTED


async def _resolve_photo_marker(
    deps: BrainTurnDeps, photo_id: str | None, log_extra: dict[str, Any]
) -> str | None:
    """Enforce the identity-photo whitelist on an ALREADY-split marker value
    (the split itself moved into `parse_reply_markers` — F2-16 parse-first)."""
    if photo_id is not None:
        data = await deps.state.get_data()
        if photo_id not in {str(i) for i in data.get("identity_photo_ids", [])}:
            # A non-whitelisted id is NEVER posted (C13) — drop the marker,
            # fall back to plain text.
            logger.warning("brain_dialog_photo_rejected", file_id=photo_id, **log_extra)
            photo_id = None
    return photo_id


def _seam_reply_targets(deps: BrainTurnDeps) -> frozenset[int]:
    """The ids a [[REPLY:#id]] may anchor to — empty off the observer path."""
    return deps.observer_seam.reply_targets if deps.observer_seam else frozenset()


async def _turn_task_body(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    lang: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
    capture: DialogHandle | None = None,
    pending_input: Callable[[], Awaitable[bool]] | None = None,
    group_failure_streak: int | None = None,
) -> TurnOutcome:
    # f8a §4.5: None = DM mode (a failure posts a banner + commits); an int = a
    # GROUP turn that stays SILENT on failure, carrying its retry streak.
    silent_failures = group_failure_streak is not None
    final_text, error_text = await run_once(
        deps.bot,
        deps.target.chat_id,
        deps.manager,
        prompt,
        tool_context=tool_context,
        capture=capture,
        route=SessionRoute(
            thread_id=deps.target.thread_id,
            # fix-2 ledger 2: the thinking bubble carries NO keyboard — a way
            # out belongs only on a screen that waits for the manager.
            session_tid=deps.dialog_key,
            silent=deps.silent,
        ),
    )

    current = await deps.state.get_state()
    if current not in _BRAIN_STATES:
        # The manager left the dialog mid-answer (/start, cancel race): the
        # computed answer is deliberately discarded — log the hole. The finished
        # `run_once` has ALSO just re-written the session pointer that Cancel's
        # `leave_claude_surface` cleared (its `cancel_pending` only reaches
        # DM-registered tasks, never an awaited group turn) — clear it again or
        # the NEXT dialog on this key silently resumes the cancelled
        # conversation (post-work reviewer finding, CR1).
        await deps.manager.clear_memory(deps.dialog_key)
        logger.info(
            "brain_dialog_answer_discarded_stale_state",
            state=current,
            **log_extra,
        )
        return TurnOutcome.DROPPED

    if error_text or not final_text:
        return await _handle_turn_error(
            deps,
            error_text=error_text,
            log_extra=log_extra,
            silent_failures=silent_failures,
            failure_streak=group_failure_streak or 0,
        )

    silenced = _resolve_silent_pass(final_text, log_extra)
    if silenced is None:
        # §4.18-A5: an explicit silent pass — post NOTHING; capture already
        # recorded the turn (an auditable miss, G3); input stays open.
        await deps.state.set_state(BrainDialogSG.in_dialog)
        return TurnOutcome.SILENT
    final_text = silenced

    # ф5а rebuild-before-send (§4.18-A4): if newer lines landed while this turn
    # ran, this draft answered a stale picture — discard it (post NOTHING, leave
    # the confirm stash untouched) and let the conductor re-run on the full
    # batch. Checked ONCE, after the silent resolution, BEFORE any FSM write.
    if pending_input is not None and await pending_input():
        logger.info("brain_dialog_turn_rebuilt", reply_len=len(final_text), **log_extra)
        return TurnOutcome.REBUILD

    await _persist_photo_whitelist(deps, tool_context)

    parsed = parse_reply_markers(final_text)
    body, toast, facts = parsed.body, parsed.toast, parsed.facts
    is_confirm = parsed.is_confirm
    raw_body, raw_toast = body, toast  # post-marker-strip, pre-latinize (O1)
    body, toast = _guard_uz_output(body, toast, lang=lang, log_extra=log_extra)
    _amend_shown_if_rewritten(
        capture, body=body, toast=toast, raw_body=raw_body, raw_toast=raw_toast
    )
    if is_confirm:
        # Stash the brain-composed ✅ toast + the [[FACTS:]] cross-check anchor
        # (None overwrites stale values from an earlier confirm on the same
        # dialog) — the adapter answers the press with the toast INSTANTLY and
        # verifies the committed payload against the facts after ✅.
        await deps.state.update_data(confirm_toast=toast, confirm_facts=facts)
    photo_id = await _resolve_photo_marker(deps, parsed.photo_id, log_extra)
    # ф5а carried finding 1: the five well-formed splits above have run; scrub any
    # SURVIVING marker fragment (a second whole marker, or a split/unterminated
    # one) so no raw `[[…` reaches a person on any surface.
    body = scrub_marker_fragments(body, log_extra)
    body = strip_leading_question_icon(body, log_extra)
    if not body.strip():
        # A marker-only reply (review [7]): an empty message would 400 —
        # fall back to the bare confirm question.
        body = FlowPrompts.confirm_question()
    if is_confirm:
        # 1d Task 15: the confirm BODY is the deterministic-commit payload
        # (the lab composer posts it verbatim on ✅) — stashed alongside the
        # toast/facts, same stale-overwrite semantics.
        await deps.state.update_data(confirm_body=body)
    keyboard = _reply_keyboard(deps, is_confirm=is_confirm)
    reply_params = reply_marker_params(
        parsed.reply_to_id, _seam_reply_targets(deps), log_extra
    )
    # Send + record ids BEFORE reopening input (review [9]): while the state is
    # still `normalizing` the manager is content-blocked, so the id append
    # cannot race a new-message handler's own read-modify-write. A send failure
    # here is caught by _turn_task's last-resort guard, which reopens input —
    # the never-stranded invariant that transition-before-send used to carry.
    if is_confirm and deps.observer_seam is not None:
        # F2-53 §3: a group confirm posts its SUBJECT files with the body and
        # the single blue button; the keyboard carrier is the LAST id.
        confirm_files = await resolve_confirm_files(
            deps.observer_seam.confirm_files, facts, log_extra
        )
        msg_ids = await post_group_confirm(
            deps.bot,
            deps.group_sender,
            deps.target.chat_id,
            deps.target.thread_id,
            body_md=body,
            files=confirm_files,
            keyboard=keyboard,
            reply_parameters=reply_params,
        )
    else:
        msg_ids = await _send_reply(
            deps, body, keyboard, photo_id, reply_parameters=reply_params
        )
    # f8b §4.10: observer questions are PERMANENT correspondence — never
    # tracked for ✅/◀ cleanup. Only confirm proposals (and every DM reply)
    # ride dialog_msg_ids. The fate hook still receives the ids (CLARIFY rows
    # keep being inserted, confidence=unsure).
    if deps.observer_seam is None or is_confirm:
        await append_dialog_msgs(deps.state, msg_ids)
    await _notify_reply_posted(
        deps, body=body, is_confirm=is_confirm, facts=facts, msg_ids=msg_ids
    )
    await deps.state.set_state(BrainDialogSG.in_dialog)
    logger.info(
        "brain_dialog_turn",
        prompt=prompt,
        reply=final_text,
        is_confirm=is_confirm,
        **log_extra,
    )
    return TurnOutcome.POSTED


async def run_topic_turn(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
    pending_input: Callable[[], Awaitable[bool]] | None,
    failure_streak: int = 0,
) -> TurnOutcome:
    """The AWAITED group-dialog seam (ф5а §4.2): the batch runner drives ONE
    brain turn and gets its `TurnOutcome` back. Unlike `feed_input` (the DM
    fire-and-forget producer) this never touches the busy states — a group
    dialog never content-blocks humans (§4.18-A6), the state stays `in_dialog`
    the whole run — and it never calls `fire_and_forget_stream`: the conductor's
    worker task IS the supervision. f8a §4.5: a group turn is SILENT on failure
    — the last-resort guard posts NO banner and returns FAILED (the conductor
    retries on a backoff); it pages on the FIRST failure, INFO on the retries."""
    lang = deps.output_language or current_lang()
    full_prompt = f"OUTPUT-LANGUAGE: {lang}\n{prompt}"
    capture = await _open_capture(deps)
    try:
        return await _turn_task_body(
            deps,
            prompt=full_prompt,
            lang=lang,
            tool_context=tool_context,
            log_extra=log_extra,
            capture=capture,
            pending_input=pending_input,
            group_failure_streak=failure_streak,
        )
    except Exception:
        # f8a §4.5: NO banner into the group; page on the first failure, INFO on
        # retries; the batch is NOT consumed (FAILED) so the conductor retries.
        if failure_streak == 0:
            logger.exception("brain_dialog_turn_failed", **log_extra)
        else:
            logger.info("brain_dialog_turn_failed", exc_info=True, **log_extra)
        return TurnOutcome.FAILED


async def confirm_turn(
    deps: BrainTurnDeps,
    *,
    tool_context: ToolContext,
    outcome_ok: Callable[[], Awaitable[bool]],  # C7 — DB-outcome seatbelt (seam 4)
    on_success: Callable[[], Awaitable[None]],  # adapter: collapse (seam 5) + toast
    log_extra: dict[str, Any],
    silent_failure: bool = False,
    on_failure: Callable[[str | None], Awaitable[None]] | None = None,
) -> None:
    """✅: state → committing FIRST (handlers-potential.md §33), send one `CONFIRMED`
    turn, then verify the DB outcome; absent → logger.error + banner + back to
    in_dialog. On a transport error `outcome_ok()` still runs FIRST — a tool
    may have committed before the stream died (design §4.1: no false banner
    after a real dispatch). A GROUP press passes
    `silent_failure=True` + an `on_failure` CLEANUP (the screen's keyboard was
    already stripped at the press, F2-53 §8 — the failure closes the dialog;
    recovery is a manual owner op off the error-topic page)."""
    await deps.state.set_state(BrainDialogSG.committing)
    try:
        await _confirm_turn_body(
            deps,
            tool_context=tool_context,
            outcome_ok=outcome_ok,
            on_success=on_success,
            log_extra=log_extra,
            silent_failure=silent_failure,
            on_failure=on_failure,
        )
    except Exception:
        # Mirror of _turn_task's guard: never leave the manager stuck in the
        # committing window in silence.
        logger.exception("brain_dialog_confirm_failed", **log_extra)
        if await deps.state.get_state() == BrainDialogSG.committing.state:
            await deps.state.set_state(BrainDialogSG.in_dialog)
        if on_failure is not None:
            try:
                await on_failure(None)  # an outer crash has no classified category
            except Exception:
                # Reviewer finding: a raising cleanup must never replace the
                # already-logged primary crash or skip the branches below.
                logger.exception("brain_dialog_on_failure_crashed", **log_extra)
        if silent_failure:
            return  # no banner into the group — the buttons stay live
        try:
            await _send_banner(deps, FlowPrompts.brain_could_not_process(), None)
        except Exception:
            # The human got NOTHING — distinguishable from a delivered fallback.
            logger.error("brain_dialog_fallback_send_failed", **log_extra)


async def _confirm_turn_body(
    deps: BrainTurnDeps,
    *,
    tool_context: ToolContext,
    outcome_ok: Callable[[], Awaitable[bool]],
    on_success: Callable[[], Awaitable[None]],
    log_extra: dict[str, Any],
    silent_failure: bool = False,
    on_failure: Callable[[str | None], Awaitable[None]] | None = None,
) -> None:
    capture = await _open_capture(deps)  # reuses the same-flow handle (§4.7)
    final_text, error_text = await run_once(
        deps.bot,
        deps.target.chat_id,
        deps.manager,
        "CONFIRMED",
        tool_context=tool_context,
        capture=capture,
        route=SessionRoute(
            thread_id=deps.target.thread_id,
            session_tid=deps.dialog_key,
            # §4.11: no ⏳ bubble under the already-redrawn card (post-work).
            silent=deps.silent,
        ),
    )

    # C7 (fix-4 §4.1): a committed DB trace OR a code-set post-success delivery
    # signal is the truth — the brain's reply text never is.
    if await outcome_ok():
        # ф2: the dialog is confirmed — close it BEFORE on_success (the collapse
        # may clear FSM; the close only needs the recorder + meta, both in deps).
        _close_capture(deps, DialogOutcome.CONFIRMED)
        logger.info(
            "brain_dialog_confirmed",
            reply=final_text,
            had_transport_error=bool(error_text),
            **log_extra,
        )
        try:
            await on_success()
        except Exception:
            # The outcome IS committed — the generic failure banner would read
            # as "the send failed" and invite a DUPLICATING retry (a passport
            # re-✅ has no idempotency seatbelt). Tell the truth and end the
            # dialog instead (silent-failure review: no false banner after a
            # real dispatch holds for render failures too, not just transport).
            logger.exception("brain_dialog_success_render_failed", **log_extra)
            try:
                await _send_plain(deps, FlowPrompts.brain_saved_screen_stale())
            except Exception:
                # The human got NOTHING after a REAL dispatch — must be visible.
                logger.error("brain_dialog_fallback_send_failed", **log_extra)
            await deps.state.clear()
            return
        logger.info("brain_dialog_completed", **log_extra)
        return

    if error_text:
        classified = ClaudeBannerTemplates.classify_error(error_text)
        log_claude_error(
            classified,
            "brain_dialog_claude_error",
            error=error_text,
            **log_extra,
        )
        banner = classified.banner_or(FlowPrompts.brain_could_not_process())
        category: ErrorCategory | None = classified.category
    else:
        logger.error("brain_dialog_outcome_missing", reply=final_text, **log_extra)
        banner = FlowPrompts.brain_could_not_process()
        category = None

    await deps.state.set_state(BrainDialogSG.in_dialog)
    if on_failure is not None:
        # The group press's failure CLEANUP (the screen's keyboard was already
        # stripped at the press — F2-53 §8; the error topic already paged above).
        try:
            await on_failure(category)
        except Exception:
            logger.exception("brain_dialog_on_failure_crashed", **log_extra)
    if not silent_failure:
        # A GROUP press (silent_failure=True) posts NO banner — the DM surfaces
        # keep their visible banner + retry affordance.
        await _send_banner(deps, banner, category)
