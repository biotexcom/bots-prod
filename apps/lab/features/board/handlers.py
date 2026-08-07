"""Board callback handlers — thin: parse `LabCardCb` → service → render.

The confirm flow (`arr`/`nsh` → `arr_ok`/`nsh_ok`, `cxl` to back out) writes
nothing to the DB until commit; it only swaps the keyboard row in place.
`📂 Топик` ensures
the personal topic (create / rebuild) and repaints the board keyboard — no
transient jump-post (fix-2 §4.10: the button IS the link).
`CallbackAnswerMiddleware(pre=True)` already answers every callback, so handlers
need no explicit `callback.answer()`.
"""

from __future__ import annotations

from typing import Literal

import structlog
from aiogram import F, Router, flags
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    Message,
)
from aiogram.utils.callback_answer import CallbackAnswer
from dishka import AsyncContainer
from dishka.integrations.aiogram import FromDishka, inject

from apps.lab.config import LabConfig, lab_for_chat
from apps.lab.features.board.callbacks import LabCardAction, LabCardCb
from apps.lab.features.board.intake_batch import submit_file
from apps.lab.features.board.render import (
    OPERATOR_ROOM_LANGUAGE,
    confirm_keyboard,
    force_lang,
)
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.board_service import BoardService
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.send_service import SendService
from libs.models.enums import FileKind
from libs.rooms.models import RoomLanguage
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


def _press_language(
    callback: CallbackQuery, registry: dict[int, LabConfig]
) -> RoomLanguage:
    """The language of the room this press came from (T28).

    A lab has one room per language and the same card sits in both, so what a
    presser sees back has to match the room they are standing in — not the lab's
    own language, and certainly not a pinned one.
    """
    chat_id = callback.message.chat.id if callback.message else 0
    cfg = lab_for_chat(registry, chat_id)
    if cfg is None:
        return OPERATOR_ROOM_LANGUAGE
    room = cfg.room_for_chat(chat_id)
    return room.language if room is not None else cfg.primary_room.language


async def _is_operator_press(
    callback: CallbackQuery,
    registry: dict[int, LabConfig],
    partners: LabPartnersRepository,
) -> bool:
    """queue §12 (4)/(5): only the LABORANT marks a girl arrived or absent.

    Two steps, and the first one already ran: `TopicGroupGuard` refused every
    stranger before the router saw this press, so what is left to decide is which
    MEMBER pressed. A doctor, a nurse or a manager is in the room legitimately and
    can see the card — but only the person standing at the laboratory knows
    whether she walked in.
    """
    chat_id = callback.message.chat.id if callback.message else 0
    cfg = lab_for_chat(registry, chat_id)
    if cfg is None or callback.from_user is None:
        return False
    return await partners.is_operator(callback.from_user.id, cfg.lab_id)


async def _offer_confirm_row(
    callback: CallbackQuery,
    callback_answer: CallbackAnswer,
    sender: GroupSender,
    registry: dict[int, LabConfig],
    partners: LabPartnersRepository,
    board: BoardService,
    *,
    confirm: Literal["came", "no_show"],
) -> None:
    """One arrival press: gate the presser, swap in the confirm row, mirror it.

    The shared body of `on_arrive` / `on_no_show` — identical but for which
    confirm row they offer (extracted when the every-room mirror of 2026-08-07
    grew the pair past the dry gate's clone radar)."""
    force_lang(_press_language(callback, registry))
    if not await _is_operator_press(callback, registry, partners):
        callback_answer.text = TopicGroupTemplates.only_operator_presses()
        return
    data = LabCardCb.unpack(_data(callback))
    await _edit_markup(sender, callback, confirm_keyboard(data.sid, confirm))
    await _mirror_keyboard(board, callback, data.sid, confirm=confirm)


def _register_arrival_pair(router: Router) -> None:
    """The two presses that OPEN the arrival question (queue §12 (4)/(5)).

    Lifted out of `create_board_router` when the operator gate pushed it past
    the statement cap. Neither writes anything — each only swaps the card's
    keyboard for its confirm row; the commit half is
    `_register_arrival_confirms` below.
    """

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.ARRIVE))
    @flags.callback_answer(pre=False)
    @inject
    async def on_arrive(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        sender: FromDishka[GroupSender],
        registry: FromDishka[dict[int, LabConfig]],
        partners: FromDishka[LabPartnersRepository],
        board: FromDishka[BoardService],
    ) -> None:
        await _offer_confirm_row(
            callback,
            callback_answer,
            sender,
            registry,
            partners,
            board,
            confirm="came",
        )

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.NO_SHOW))
    @flags.callback_answer(pre=False)
    @inject
    async def on_no_show(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        sender: FromDishka[GroupSender],
        registry: FromDishka[dict[int, LabConfig]],
        partners: FromDishka[LabPartnersRepository],
        board: FromDishka[BoardService],
    ) -> None:
        await _offer_confirm_row(
            callback,
            callback_answer,
            sender,
            registry,
            partners,
            board,
            confirm="no_show",
        )


def _register_arrival_confirms(router: Router) -> None:
    """The two presses that COMMIT the decision.

    Their own registrar since 2026-08-07: the four handlers together crossed the
    branch cap once each confirm gained a refusal path. The split follows the
    real seam — the pair above only swaps a keyboard, these two write.

    Gated like the openers: the keyboard they answer is already on the card, so a
    non-operator who did not press ARRIVE can still reach `arr_ok` by pressing
    the confirm somebody else's press put there.
    """

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.ARRIVE_OK))
    @flags.callback_answer(pre=False)
    @inject
    async def on_arrive_confirm(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        send_svc: FromDishka[SendService],
        registry: FromDishka[dict[int, LabConfig]],
        partners: FromDishka[LabPartnersRepository],
    ) -> None:
        force_lang(_press_language(callback, registry))
        if not await _is_operator_press(callback, registry, partners):
            callback_answer.text = TopicGroupTemplates.only_operator_presses()
            return
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        # A card is a SCREEN and a screen can be out of date, so a press on a
        # round that already ended is refused — and SAID, because a button that
        # does nothing silently reads as a broken bot.
        if not await send_svc.mark_came(data.sid, operator_id=callback.from_user.id):
            callback_answer.text = BoardTemplates.round_already_closed()

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.NO_SHOW_OK))
    @flags.callback_answer(pre=False)
    @inject
    async def on_no_show_confirm(
        callback: CallbackQuery,
        callback_answer: CallbackAnswer,
        send_svc: FromDishka[SendService],
        registry: FromDishka[dict[int, LabConfig]],
        partners: FromDishka[LabPartnersRepository],
    ) -> None:
        force_lang(_press_language(callback, registry))
        if not await _is_operator_press(callback, registry, partners):
            callback_answer.text = TopicGroupTemplates.only_operator_presses()
            return
        data = LabCardCb.unpack(_data(callback))
        assert callback.from_user is not None
        if not await send_svc.mark_no_show(data.sid, operator_id=callback.from_user.id):
            callback_answer.text = BoardTemplates.round_already_closed()


def create_board_router() -> Router:
    router = Router(name="lab_board")

    _register_arrival_pair(router)
    _register_arrival_confirms(router)

    @router.callback_query(LabCardCb.filter(F.act == LabCardAction.CANCEL))
    @inject
    async def on_cancel(
        callback: CallbackQuery,
        board: FromDishka[BoardService],
        sender: FromDishka[GroupSender],
    ) -> None:
        # queue №10: there is no expand state to restore any more — the
        # client owns it. Just put the action row back; the card body is
        # untouched.
        data = LabCardCb.unpack(_data(callback))
        await _edit_markup(sender, callback, await board.board_keyboard(data.sid))
        await _mirror_keyboard(board, callback, data.sid, confirm=None)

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
        cfg = lab_for_chat(registry, message.chat.id)
        thread_id = message.message_thread_id
        if cfg is None:
            return
        # fix-3 §4.19 (item t): files are eaten in the GIRL's topic, where the
        # sorter lives. A file on General is deleted by the guard before it gets
        # here — this early return is the belt behind that brace.
        if thread_id is None or thread_id == GENERAL_THREAD_ID:
            return
        send = await repo.by_thread(thread_id)
        force_lang(cfg.primary_room.language)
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


async def _mirror_keyboard(
    board: BoardService,
    callback: CallbackQuery,
    send_id: int,
    *,
    confirm: Literal["came", "no_show"] | None,
) -> None:
    """The same keyboard on the card in every OTHER room (owner 2026-08-07).

    The two rooms are the same room said twice, and that includes what the card
    looks like MID-decision: a manager watching the Russian card must see it go
    into the confirm and come back out, not sit on stale buttons until somebody
    else finishes deciding. The pressed message is edited directly above — that
    is instant and cannot miss — so this covers only the rooms nobody pressed in.
    """
    chat_id = callback.message.chat.id if callback.message else 0
    await board.mirror_arrival_keyboard(
        send_id, origin_group_id=chat_id, confirm=confirm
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
