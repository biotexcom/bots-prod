"""The ONE seam that repaints EVERY copy of a send's checklist card.

Owner ruling, live 2026-08-05 (queue §7): «any change to a girl repaints BOTH lab
cards AT ONCE — the manager must never press anything to see the truth». Before
this module the estate had TWO repaint paths: `LabIntakeService._sync_card` did
both copies, while `SendService._edit_board_card` did the BOARD one only — so a
came / no-show / rename / program-switch left the pinned topic card showing
yesterday's state until somebody re-opened the topic.

It lives beside `card_ops` rather than on either service because the two callers
sit in different Dishka scopes: `LabIntakeService` is APP-scoped and `SendService`
is REQUEST-scoped, so neither may hold the other. Both construct `CardSyncDeps`
from what they already have; a caller with no files repository simply skips the
photo re-upload on a recreate, exactly as `post_card_photo` already handles.

Every write still goes through `card_ops` (the `use-card-ops-edit-card-caption`
ast-grep rule) and through the paced `GroupSender` (`test_no_direct_group_io`).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import asyncpg
import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramServerError,
)

from apps.lab.config import LabConfig
from apps.lab.features.board.card_dates import CardDates, card_dates_for
from apps.lab.features.board.card_ops import edit_card_caption, post_card_photo
from apps.lab.features.board.render import card_url_for, force_lang, jump_url_for
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository
from apps.lab.services.passport_photo_source import PassportPhotoSource
from libs.rooms.models import RoomLanguage
from libs.topics.topic_service import GENERAL_THREAD_ID

if TYPE_CHECKING:
    from aiogram import Bot

    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from apps.lab.repositories.lab_repo import LabRepository
    from apps.lab.repositories.lab_rooms_repo import SendSurface
    from libs.files.repo import FilesRepository
    from libs.rooms.models import RoomRef
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

# The F2-62 recreate path's "degrade, never fail" set — transient-complete per
# error-handling.md §5 (the doctor twin's `_DEGRADE_ERRORS` mirror).
#
# `TelegramNotFound` JOINED the set at T7 and is not a mechanical carry-over.
# aiogram makes it a SIBLING of `TelegramBadRequest`, not a subclass, so the
# inherited tuple let «chat not found» / «message not found» escape — harmless
# while only the intake path recreated (its caller is a background task), but
# T7 hands the recreate to `SendService`'s four tails, where it runs AFTER a
# COMMITTED transition. A repaint may never turn a committed came/no-show into
# an exception, and `card_ops._EDIT_ERRORS` already lists this type for the
# edit half — the send half was simply narrower than its own intent.
_RECREATE_DEGRADE = (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramServerError,
)

type CardCopy = Literal["topic", "board"]


@dataclass(frozen=True, slots=True)
class _RoomCards:
    """One room's pair of card copies, and the language they are painted in."""

    group_id: int
    language: RoomLanguage | None
    board_message_id: int | None
    header_message_id: int | None
    room_id: int | None = None
    is_primary: bool = True


def _room_cards_for(
    room: RoomRef,
    surface: SendSurface,
    send: LabSend,
    snapshot: LabSnapshot,
    *,
    primary: bool,
) -> _RoomCards:
    """One room's card pair, in that room's language.

    The PRIMARY room's ids also live on `lab_sends`/the snapshot (backwards-read,
    mig lab/012); prefer the surface row and fall back, so a send that predates
    the row is still repainted.
    """
    return _RoomCards(
        group_id=room.group_id,
        language=room.language,
        board_message_id=(
            surface.board_message_id or (send.board_message_id if primary else None)
        ),
        header_message_id=(
            surface.header_message_id
            or (snapshot.header_message_id if primary else None)
        ),
        room_id=room.room_id,
        is_primary=primary,
    )


async def _rooms_to_repaint(
    deps: CardSyncDeps,
    send: LabSend,
    snapshot: LabSnapshot,
    group_id: int,
    language: RoomLanguage | None,
) -> list[_RoomCards]:
    """Every copy of this send's card that exists, one entry per room.

    Falls back to the single pre-rooms pair when the caller has no rooms
    repository, or when a send simply has no surface rows yet — a send created
    before mig lab/012 is exactly that, and it must keep being repainted.
    """
    fallback = [
        _RoomCards(
            group_id=group_id,
            language=language,
            board_message_id=send.board_message_id,
            header_message_id=snapshot.header_message_id,
        )
    ]
    if deps.rooms is None or deps.registry is None:
        return fallback
    cfg = deps.registry.get(send.lab_id)
    surfaces = {s.room_id: s for s in await deps.rooms.surfaces_for(send.id)}
    if cfg is None or not surfaces:
        return fallback
    out: list[_RoomCards] = []
    for room in cfg.rooms_in_order:
        surface = surfaces.get(room.room_id)
        if surface is None:
            continue
        primary = room.room_id == cfg.primary_room.room_id
        out.append(_room_cards_for(room, surface, send, snapshot, primary=primary))
    return out


@dataclass(frozen=True, slots=True)
class CardSyncDeps:
    """What repainting a card needs, bundled so either scope can build it.

    `files` + `bot` are the photo-look source used ONLY when a lost copy has to
    be re-posted; a caller that holds no files repository passes neither and the
    recreate degrades to the stored id."""

    sender: GroupSender
    repo: LabRepository
    files: FilesRepository | None = None
    bot: Bot | None = None
    # T31: where this send's cards live in EVERY room. Absent → the seam
    # repaints the single pre-rooms pair it is given, which is what every
    # caller written before the two-rooms concept still expects.
    rooms: LabRoomsRepository | None = None
    registry: Mapping[int, LabConfig] | None = None


async def sync_card_copies(
    deps: CardSyncDeps,
    *,
    send_id: int,
    group_id: int,
    snapshot: LabSnapshot,
    language: RoomLanguage | None = None,
) -> None:
    """Repaint EVERY copy of a send's checklist card from one snapshot.

    Both copies now render IDENTICALLY: queue №10 made the card a rich message
    whose groups the CLIENT expands, so the persisted expand state (F2-54) is
    gone and the two differ only by their keyboards — the topic copy carries none
    (it already lives in the topic). Each carries its OWN, because an edit that
    omits `reply_markup` would strip the buttons. A copy that no longer edits is
    LOST (F2-62), not benign: it is paged and re-posted, and each recreate
    degrades on its own so a failed topic re-post never skips the board.
    """
    send = await deps.repo.get(send_id)
    if send is None:
        msg = f"lab_send {send_id} vanished before its cards could be repainted"
        raise ValueError(msg)
    manager = await deps.repo.manager_pseudonym(send_id)
    dates = await card_dates_for(deps.repo, send)
    # None means «keep the caller's» — a DEFAULT here would silently
    # overrule the room this copy is being painted into, which is exactly
    # what it did when the parameter was introduced with one (T30 caught it:
    # both rooms' cards came out in the same language).
    if language is not None:
        force_lang(language)
    for room in await _rooms_to_repaint(deps, send, snapshot, group_id, language):
        try:
            await _repaint_one_room(deps, send, snapshot, room, manager, dates)
        except (TelegramNetworkError, TelegramServerError):
            # error-handling.md §5, per ROOM: the seam runs AFTER a committed
            # transition, and one room's transient must not abort the rooms
            # after it — that is the stale-live-keyboard disease `86c0f8041`
            # fixed, returning through a network blip instead of a missing
            # code path. `card_ops._EDIT_ERRORS` deliberately excludes these
            # two (its fire-and-forget callers want them to propagate), so the
            # committed-transition caller draws its own wider line here.
            # `GroupSender` already absorbs flood-waits on this path.
            logger.exception(
                "lab_card_copy_repaint_failed",
                send_id=send.id,
                group_id=room.group_id,
            )


async def _repaint_one_room(
    deps: CardSyncDeps,
    send: LabSend,
    snapshot: LabSnapshot,
    room: _RoomCards,
    manager: str | None,
    dates: CardDates,
) -> None:
    """Repaint ONE room's pair, in that room's language.

    Each room is independent on purpose: a lost copy in the Russian room is
    re-posted without touching the Uzbek room's pair, and a failure in one never
    stops the other — which is the whole reason «repaint every copy» is a loop
    rather than one call that happens to hit two message ids.

    The BOARD copy goes first and the TOPIC copy second (T32). The topic card's
    🗂 button is a URL carrying the board card's message id, so a board copy that
    had to be RE-POSTED leaves that link pointing at a message that no longer
    exists — painting the topic afterwards rewrites it in the same operation
    instead of waiting for some unrelated change to come along.
    """
    if room.language is not None:
        force_lang(room.language)
    # A card repaint that fails must NOT be silent (code-review F1): the shared
    # helper suppresses only benign edit errors and logs `lab_card_sync_failed`
    # at WARNING (the distinct analytics key for this path).
    board_ok = room.board_message_id is not None and await edit_card_caption(
        deps.sender,
        group_id=room.group_id,
        message_id=room.board_message_id,
        send=send,
        snapshot=snapshot,
        place="board",
        jump_url=jump_url_for(room.group_id, send),
        manager=manager,
        dates=dates,
        log_event="lab_card_sync_failed",
    )
    # Only a card that EXISTED and went missing is recreated; a send with no
    # board card yet is the normal pre-surface state and belongs to
    # `ensure_surface`.
    board_id = room.board_message_id
    if board_id is not None and not board_ok:
        # A recreate that itself fails leaves the OLD id standing: the card is
        # gone either way, and dropping it would also strip the topic's 🗂 link,
        # which the next successful recreate would have to put back.
        board_id = (
            await _recreate_copy(deps, send, room, snapshot, manager, copy="board")
            or board_id
        )
    topic_ok = room.header_message_id is not None and await edit_card_caption(
        deps.sender,
        group_id=room.group_id,
        message_id=room.header_message_id,
        send=send,
        snapshot=snapshot,
        place="topic",
        jump_url=None,
        manager=manager,
        dates=dates,
        log_event="lab_card_sync_failed",
        card_url=card_url_for(room.group_id, board_id),
    )
    if room.header_message_id is not None and not topic_ok:
        await _recreate_copy(
            deps,
            send,
            room,
            snapshot,
            manager,
            copy="topic",
            card_url=card_url_for(room.group_id, board_id),
        )


async def _recreate_copy(
    deps: CardSyncDeps,
    send: LabSend,
    room: _RoomCards,
    snapshot: LabSnapshot,
    manager: str | None,
    *,
    copy: CardCopy,
    card_url: str | None = None,
) -> int | None:
    """Re-post one lost copy, degrading on its own so the other still lands.

    A repaint runs AFTER a committed transition, so a failure here may never
    reach the caller (error-handling.md §5). Returns the new message id, or None
    when nothing was posted."""
    try:
        return await _recreate_card(
            deps, send, room, snapshot, manager, copy=copy, card_url=card_url
        )
    except (*_RECREATE_DEGRADE, asyncpg.PostgresError, asyncpg.InterfaceError):
        logger.exception(
            "lab_card_copy_recreate_failed",
            send_id=send.id,
            copy=copy,
            room_id=room.room_id,
        )
        return None


async def _thread_id_for(
    deps: CardSyncDeps, send: LabSend, room: _RoomCards, *, is_topic: bool
) -> int | None:
    """Where THIS room's copy belongs: the girl's topic for a topic copy,
    General for a board copy.

    A twin room's topic has its OWN thread id — the send's `topic_thread_id`
    is the PRIMARY room's and points at a thread that does not exist in a twin
    room's chat, so a non-primary topic copy resolves its own via the surface
    row instead."""
    if not is_topic:
        return GENERAL_THREAD_ID
    if room.is_primary or deps.rooms is None:
        return send.topic_thread_id
    assert room.room_id is not None
    surface = await deps.rooms.surface_in(send.id, room.room_id)
    return surface.thread_id if surface is not None else None


def _photo_source_for(deps: CardSyncDeps) -> PassportPhotoSource | None:
    """fix-3 §4.4: a caller that holds both halves keeps the photo look on the
    re-created twin too; one that does not simply posts the stored id."""
    if deps.files is None or deps.bot is None:
        return None
    return PassportPhotoSource(files=deps.files, bot=deps.bot)


async def _recreate_card(
    deps: CardSyncDeps,
    send: LabSend,
    room: _RoomCards,
    snapshot: LabSnapshot,
    manager: str | None,
    *,
    copy: CardCopy,
    card_url: str | None = None,
) -> int | None:
    """F2-62: re-post a lost twin and rebind it, so the pair converges with no
    manual UPDATE. Returns the new message id, or None when nothing was posted.

    The topic copy mirrors `BoardService.post_topic_anchor` (post → pin →
    persist) and the board copy mirrors `SendService.ensure_surface`'s post
    block. They are re-implemented rather than called: those two live in the
    REQUEST scope this seam cannot reach from the APP-scoped caller. Keep the
    three-step shape in sync with them — a THIRD copy of it is the moment to
    extract a shared helper."""
    is_topic = copy == "topic"
    group_id = room.group_id
    thread_id = await _thread_id_for(deps, send, room, is_topic=is_topic)
    _card_lost(
        send.id,
        copy,
        room.header_message_id if is_topic else room.board_message_id,
    )
    if thread_id is None:
        # The topic itself is gone, not just the card — `open_topic` posts a
        # fresh anchor when the operator next opens it (F2-32 lazy rebuild).
        return None
    msg = await post_card_photo(
        deps.sender,
        group_id=group_id,
        thread_id=thread_id,
        photo=send.passport_file_id,
        send=send,
        snapshot=snapshot,
        place=copy,
        jump_url=None if is_topic else jump_url_for(group_id, send),
        card_url=card_url if is_topic else None,
        manager=manager,
        photo_source=_photo_source_for(deps),
        dates=await card_dates_for(deps.repo, send),
    )
    # Bind FIRST: a pin failure must not orphan the fresh post — with the id
    # unbound, every later sync would recreate yet another duplicate card
    # instead of reusing this one.
    await _rebind(deps, send, room, msg.message_id, is_topic=is_topic)
    if is_topic:
        try:
            await deps.sender.pin_chat_message(
                group_id, msg.message_id, disable_notification=True
            )
        except _RECREATE_DEGRADE:
            logger.exception("lab_card_recreate_pin_failed", send_id=send.id)
    logger.info(
        "lab_card_copy_recreated",
        send_id=send.id,
        copy=copy,
        room_id=room.room_id,
        message_id=msg.message_id,
    )
    return msg.message_id


async def _rebind(
    deps: CardSyncDeps,
    send: LabSend,
    room: _RoomCards,
    message_id: int,
    *,
    is_topic: bool,
) -> None:
    """Record a re-created copy where THAT room reads it from.

    The primary room writes both places: its surface row and the backwards-read
    columns on `lab_sends` / the snapshot, which every not-yet-migrated consumer
    still reads (E3's teardown moves them).
    """
    if deps.rooms is not None and room.room_id is not None:
        await deps.rooms.upsert_surface(
            send.id,
            room.room_id,
            header_message_id=message_id if is_topic else None,
            board_message_id=None if is_topic else message_id,
        )
    if room.is_primary:
        if is_topic:
            await deps.repo.set_header_message_id(send.id, message_id)
        else:
            await deps.repo.set_board_message_id(send.id, message_id)


def _card_lost(send_id: int, copy: str, message_id: int | None) -> None:
    """The F2-62 page: a twin card vanished. ERROR — nothing else notices, and
    the two copies would silently disagree until someone opened the topic."""
    logger.error(
        "lab_card_copy_lost", send_id=send_id, copy=copy, message_id=message_id
    )
