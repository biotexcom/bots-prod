"""Board callback handlers — thin: parse `LabCardCb` → service → render.

The confirm flow (`arr`/`nsh` → `arr_ok`/`nsh_ok`, `cxl` to back out) writes
nothing to the DB until commit; it only swaps the keyboard row in place. The
list toggle is stateless (the action encodes the direction). `📂 Топик` ensures
the personal topic (create / rebuild) and repaints the board keyboard — no
transient jump-post (fix-2 §4.10: the button IS the link).
`CallbackAnswerMiddleware(pre=True)` already answers every callback, so handlers
need no explicit `callback.answer()`.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramRetryAfter,
)
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig
from apps.lab.features.board.callbacks import LabCardAction, LabCardCb
from apps.lab.features.board.card_ops import edit_card_caption_raw
from apps.lab.features.board.intake_batch import submit_file
from apps.lab.features.board.render import confirm_keyboard, force_uz
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from libs.models.enums import FileKind
from libs.telegram.group_sender import GroupSender
from libs.templates.topic_group import TopicGroupTemplates
from libs.topics.topic_service import GENERAL_THREAD_ID

logger = structlog.get_logger(__name__)


# Row 30: supervised fire-and-forget for the General-thread file glance (the UI
# never waits) — strong-ref set + a done-callback that pages an escaped fault.
def _extract_file(message: Message) -> tuple[str, FileKind, str] | None:
    """The downloadable file + its kind + its mime, or None for an unsupported
    type. The mime is threaded into capture / Gemini `Part.from_uri` (1a D3)."""
    if message.photo:
        return message.photo[-1].file_id, "photo", "image/jpeg"
    if message.document is not None:
        mime = message.document.mime_type or "application/octet-stream"
        # lab-one §4.17: a VIDEO sent as a DOCUMENT is still a video. Without
        # this the transport branch would ride `bot.download` as a document and
        # a big УЗИ clip would hang on the cloud path. The MIME is returned
        # unchanged — only the KIND is normalised.
        kind: FileKind = "video" if mime.startswith("video/") else "document"
        return message.document.file_id, kind, mime
    if message.video is not None:  # LAB2b: local Bot API + Gemini-native read
        mime = message.video.mime_type or "video/mp4"
        return message.video.file_id, "video", mime
    return None


def create_board_router() -> Router:  # noqa: C901, PLR0915
    router = Router(name="lab_board")

    @router.callback_query(
        LabCardCb.filter(F.act.in_({LabCardAction.LIST_SHOW, LabCardAction.LIST_HIDE}))
    )
    @inject
    async def on_list_toggle(
        callback: CallbackQuery,
        board: FromDishka[BoardService],
        sender: FromDishka[GroupSender],
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        cap, kb = await board.toggle_list(
            data.sid, show=data.act == LabCardAction.LIST_SHOW
        )
        await _edit_card(sender, callback, cap, kb)

    @router.callback_query(
        LabCardCb.filter(
            F.act.in_({LabCardAction.TOPIC_LIST_SHOW, LabCardAction.TOPIC_LIST_HIDE})
        )
    )
    @inject
    async def on_topic_list_toggle(
        callback: CallbackQuery,
        board: FromDishka[BoardService],
        sender: FromDishka[GroupSender],
    ) -> None:
        # The pinned TOPIC card's [📋] toggle — edits the pinned card in place.
        data = LabCardCb.unpack(_data(callback))
        cap, kb = await board.toggle_topic_card(
            data.sid, show=data.act == LabCardAction.TOPIC_LIST_SHOW
        )
        await _edit_card(sender, callback, cap, kb)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.ARRIVE))
    @inject
    async def on_arrive(
        callback: CallbackQuery, sender: FromDishka[GroupSender]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        await _edit_markup(sender, callback, confirm_keyboard(data.sid, "came"))

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.NO_SHOW))
    @inject
    async def on_no_show(
        callback: CallbackQuery, sender: FromDishka[GroupSender]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        await _edit_markup(sender, callback, confirm_keyboard(data.sid, "no_show"))

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.CANCEL))
    @inject
    async def on_cancel(
        callback: CallbackQuery,
        board: FromDishka[BoardService],
        sender: FromDishka[GroupSender],
    ) -> None:
        # Restore the action row in the PERSISTED expand state (F2-54 —
        # show=None reads, never writes); caption is left untouched.
        data = LabCardCb.unpack(_data(callback))
        _cap, kb = await board.toggle_list(data.sid)
        await _edit_markup(sender, callback, kb)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.ARRIVE_OK))
    @inject
    async def on_arrive_confirm(
        callback: CallbackQuery, send_svc: FromDishka[SendService]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        await send_svc.mark_came(data.sid, operator_id=callback.from_user.id)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.NO_SHOW_OK))
    @inject
    async def on_no_show_confirm(
        callback: CallbackQuery, send_svc: FromDishka[SendService]
    ) -> None:
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        await send_svc.mark_no_show(data.sid, operator_id=callback.from_user.id)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.TOPIC))
    @flags.callback_answer(pre=False)
    @inject
    async def on_topic(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        board: FromDishka[BoardService],
    ) -> None:
        # 🔵 press: (re)create the topic, repaint the board card's Mavzu button to
        # 🟢, and toast. No transient jump-post (fix-2 §4.10 — the button IS the
        # link). A late/flooded press toasts «try in N s»; the sender normally
        # absorbs 429s, so TelegramRetryAfter here is defensive.
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        force_uz()
        try:
            await board.open_topic(data.sid, operator_id=callback.from_user.id)
        except TelegramRetryAfter as e:
            callback_answer.text = TopicGroupTemplates.flood_wait(e.retry_after)
            return
        await board.refresh_board_keyboard(data.sid)  # 🔵 → 🟢
        callback_answer.text = TopicGroupTemplates.topic_opened()

    @router.message(F.photo | F.document | F.video)
    @inject
    async def on_premature_file(
        message: Message,
        registry: FromDishka[dict[int, LabConfig]],
        repo: FromDishka[LabRepository],
        container: FromDishka[AsyncContainer],
        sender: FromDishka[GroupSender],
    ) -> None:
        # A file in a personal topic: BEFORE arrival → «mark her arrived first»;
        # AFTER arrival → route into the lab-operator intake (fire-and-forget, the
        # UI answers instantly). The board topic holds only bot cards (guard-owned).
        # LabIntakeService is resolved LAZILY (only post-arrival): it is APP-scoped
        # and fails loud if the operator bundle path is unset, so a pre-arrival drop
        # must not trigger its resolution.
        cfg = next(
            (c for c in registry.values() if c.group_id == message.chat.id), None
        )
        thread_id = message.message_thread_id
        if cfg is None:
            return
        # fix-3 §4.19 (item t): files are eaten in the GIRL's topic, where the
        # sorter lives. A file on General is deleted by the guard before it gets
        # here — this early return is the belt behind that brace.
        if thread_id is None or thread_id == GENERAL_THREAD_ID:
            return
        send = await repo.by_thread(thread_id)
        force_uz()
        if send is None:
            # A girl topic with no live send is plain group chatter.
            return
        # lab-one §4.5: the ARRIVED half of this guard is GONE. A file dropped
        # before she is marked arrived takes the SAME capture path; slotting
        # needs ARRIVED, so the matcher escalates it to the conversational
        # operator, which asks the lab whether to mark her arrived — a sentence
        # instead of a 🔴 refusal that lost the file.
        extracted = _extract_file(message)
        if extracted is None:
            return  # defensive: the F.photo|F.document|F.video filter excludes this
        file_id, file_kind, mime = extracted
        assert message.from_user is not None
        logger.info(
            "lab_intake_file_received",
            send_id=send.id,
            file_kind=file_kind,
            thread_id=thread_id,
        )
        intake = await container.get(LabIntakeService)
        # item 12 + f8c row 24: the burst collector waits out the pack (quiet
        # window — album or ungrouped run alike), posts NOTHING at arrival, and
        # processes the files strictly in arrival order; the single outcome
        # reply is posted by `LabIntakeService.intake_file` at the end.
        # journal-at-arrival is awaited (one INSERT, ms) — durability before ACK
        await submit_file(
            intake,
            sender,
            send_id=send.id,
            group_id=message.chat.id,
            thread_id=thread_id,
            file_id=file_id,
            file_kind=file_kind,
            mime=mime,
            source_message_id=message.message_id,
            operator_id=message.from_user.id,
        )

    return router


def _data(callback: CallbackQuery) -> str:
    assert callback.data is not None
    return callback.data


async def _edit_card(
    sender: GroupSender,
    callback: CallbackQuery,
    caption: str,
    kb: InlineKeyboardMarkup,
) -> None:
    message = callback.message
    if not isinstance(message, Message):
        return
    # SINGLE-COPY BY DESIGN. The rule this does NOT break: «any change to a girl
    # repaints BOTH lab cards at once — the manager must never press anything to
    # see the truth». A list toggle changes no fact about her; it changes how the
    # message the operator PRESSED is drawn, and the twin's own expand state is
    # its own. Recorded, with every other single-copy site, in
    # tests/apps/lab/test_card_edit_seam_drift.py's shrink-only allowlist.
    await edit_card_caption_raw(
        sender, message.chat.id, message.message_id, caption, kb
    )


async def _edit_markup(
    sender: GroupSender, callback: CallbackQuery, kb: InlineKeyboardMarkup
) -> None:
    message = callback.message
    if not isinstance(message, Message):
        return
    try:
        await sender.edit_message_reply_markup(message.chat.id, message.message_id, kb)
    except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as exc:
        logger.warning("lab_board_edit_failed", error=exc.message)
