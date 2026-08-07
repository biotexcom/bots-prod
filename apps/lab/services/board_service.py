"""BoardService — personal-topic open / rebuild, jump-link, board keyboard.

F2-32: the personal topic is created LAZILY, by whichever of 3 triggers fires
first — `SendService.mark_came` (Keldi), the first delivered question
(`deliver_message`'s `open_topic` call), or the board's blue `📂 Mavzu`
callback — all of them calling `open_topic` below, the SAME create/rebuild
method. The DB is the truth: if Telegram/Redis lost the topic (a hand-delete,
the thread-gone recovery), the
next trigger rebuilds it 1:1 from `file_id`. A topic that is already live is
just touched (no re-post). Every render runs in its ROOM's language (T28).
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any, Literal
from uuid import uuid4

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramServerError,
)
from aiogram.types import InlineKeyboardMarkup, ReplyParameters
from structlog.contextvars import bound_contextvars

from libs.lab_link import LabChannelClosedError
from libs.models.enums import FileKind
from libs.rooms.mirror import BotText, RoomMirror

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend
    from apps.lab.models.snapshot import LabSnapshot
    from apps.lab.repositories.lab_rooms_repo import SendSurface
    from apps.lab.services.passport_photo_source import PassportPhotoSource
    from libs.lab_link import RelayOrigin

from apps.lab.config import LabConfig, room_language_of
from apps.lab.features.board.card_dates import card_dates_for
from apps.lab.features.board.card_ops import post_card_photo
from apps.lab.features.board.render import (
    PROGRAM_TOPIC_ICON,
    card_keyboard,
    card_url_for,
    confirm_keyboard,
    force_lang,
    jump_url_for,
    topic_title,
)
from apps.lab.features.board.render import jump_link as _jump_link
from apps.lab.models.enums import LabEventType
from apps.lab.models.send import LabSend
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import (
    LabRoomsRepository,
    NoRoomSurfaces,
)
from apps.lab.services.lab_send_watchman import fire_topic_anchor
from libs.flows.delivered_refs import (
    DeliveredKind,
    DeliveredRefsRepo,
    record_delivered_ref,
)
from libs.rooms.models import RoomRef
from libs.telegram.group_sender import GroupSender
from libs.telegram.media_albums import post_file_albums
from libs.topics.topic_service import (
    TopicService,
    is_thread_gone,
)

logger = structlog.get_logger(__name__)

# A keyboard repaint in a twin room may fail for reasons the PRESS is not
# responsible for — the card was deleted there, the bot lost rights, the
# network blipped. None of them may fail the decision itself.
_KEYBOARD_DEGRADE = (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramServerError,
)

# fix-3 Post-work (reviewer finding 3): per-send anchor locks. MODULE-level on
# purpose — request-scoped service instances must still share one lock per
# send. Entries drop the moment nobody holds them (bounded by in-flight sends).
_ANCHOR_LOCKS: dict[int, asyncio.Lock] = {}


def _surface_or_primary(
    surface_value: int | None, primary_value: int | None, *, primary: bool
) -> int | None:
    """A room's own surface value, falling back to the PRIMARY room's
    backwards-read column (mig lab/012) — never for a non-primary room, since
    that column holds a different chat's message ids."""
    return surface_value or (primary_value if primary else None)


class BoardService:
    __slots__ = (
        "_delivered",
        "_mirror",
        "_photo_source",
        "_registry",
        "_repo",
        "_rooms",
        "_sender",
        "_topics",
    )

    def __init__(
        self,
        *,
        repo: LabRepository,
        topic_service: TopicService,
        sender: GroupSender,
        registry: dict[int, LabConfig],
        delivered: DeliveredRefsRepo,
        photo_source: PassportPhotoSource | None = None,
        rooms: LabRoomsRepository | None = None,
        mirror: RoomMirror | None = None,
    ) -> None:
        self._repo = repo
        self._topics = topic_service
        self._sender = sender
        self._registry = registry
        self._delivered = delivered
        # fix-3 §4.4: lets the topic anchor re-upload a document-typed passport
        # as a photo. Optional so light unit tests stay light — without it the
        # card still posts (as a document), it just loses the photo look.
        self._photo_source = photo_source
        # T30: where her topic lives in each room. Optional for the same reason.
        self._rooms = rooms or NoRoomSurfaces()
        # 2026-08-07: the delivered question's fan-out into the OTHER rooms.
        # Optional like the two above — without it the service posts its single
        # copy, which is what every test written before the two rooms builds.
        self._mirror = mirror

    async def deliver_message(
        self,
        *,
        lab_id: int | None = None,
        send_id: int,
        text_uz: str,
        files: list[tuple[str, FileKind]],
        reply_to_message_id: int | None = None,
        sender_id: int | None = None,
        origin: RelayOrigin | None = None,
    ) -> int:
        """1d №6b: post a manager message (already name-prefixed by the caller)
        into the GIRL'S topic. Media ride by their captured KIND — a photo
        file_id cannot ride sendDocument. Returns the TEXT message id (the C12
        Q↔A pairing anchor). f8b row 16: writes one MANAGER_MSG ref for the text
        + one FILE ref per file (`sender_id` = the person whose words these are).

        fix-3 §4.19 (item t): there is no girl-less destination any more — the
        General thread carries board cards only, so `send_id` is required and
        the caller refuses before ever reaching here."""
        send = await self._repo.get(send_id)
        assert send is not None, f"send {send_id} gone"
        if lab_id is None:
            # f7: the doctor side knows only the round's send — resolve here.
            lab_id = send.lab_id
        if send.topic_thread_id is None:
            # lab-one §4.4: no live topic. For an OPEN round `open_topic` below
            # rebuilds it (F2-32's lazy self-heal); for a CLOSED one that would
            # RESURRECT a channel the sweep deliberately ended.
            await self._ensure_channel_open(send_id)
        logger.info("lab_deliver_started", lab_id=lab_id, send_id=send_id)
        cfg = self._registry[lab_id]
        ref_thread_id: int | None = None
        thread_id = await self.open_topic(send_id, operator_id=0)
        if reply_to_message_id is not None:
            snapshot = await self._repo.read_snapshot(send_id)
            if snapshot.header_message_id is None:
                # fix-3 §4.16: the topic was born a moment ago and its anchor
                # is still in flight — quoting a message Telegram has not
                # seen 400s the whole delivery. Drop the quote, keep the
                # message (the rebuilt-topic branch below does the same).
                logger.debug(
                    "lab_deliver_quote_dropped",
                    send_id=send_id,
                    thread_id=thread_id,
                )
                reply_to_message_id = None
        try:
            msg_id, file_msg_ids = await self._post(
                cfg, thread_id, text_uz, files, reply_to=reply_to_message_id
            )
        except TelegramBadRequest as exc:
            if not is_thread_gone(exc):
                raise
            # fix-3 §4.6 (F-Z4a): a hand-delete left a stale thread id —
            # align DB truth, drop the Redis cache, rebuild 1:1 via the existing
            # `prior` branch, redeliver ONCE. A second thread-gone propagates to
            # the mcp_tool_crashed choke point. (The 12h sweep that used to be
            # the other cause of this is gone — T43.)
            logger.warning(
                "lab_deliver_thread_gone",
                lab_id=lab_id,
                send_id=send_id,
                thread_id=thread_id,
            )
            await self._ensure_channel_open(send_id)
            await self._repo.mark_topic_swept(send_id)
            await self._topics.forget_thread(
                group_id=cfg.primary_room.group_id, key=f"send:{send_id}"
            )
            thread_id = await self.open_topic(send_id, operator_id=0)
            # the rebuilt topic lost the anchor message — no native reply
            msg_id, file_msg_ids = await self._post(cfg, thread_id, text_uz, files)
        ref_thread_id = thread_id
        # lab-one §4.1: a manager's message into her topic is the room being
        # alive — it touches `last_activity_at` (the 5h sweep that read it is
        # gone — T43; the watchman's staleness clocks still do).
        await self._repo.touch_activity(send_id)
        for (file_id, kind), file_mid in zip(files, file_msg_ids, strict=True):
            await record_delivered_ref(
                self._delivered,
                chat_id=cfg.primary_room.group_id,
                message_id=file_mid,
                thread_id=ref_thread_id,
                kind=DeliveredKind.FILE,
                ref={
                    "file_id": file_id,
                    "send_id": send_id,
                    "file_no": None,
                    "label": kind,
                },
                send_id=send_id,
            )
        await self._deliver_into_other_rooms(
            cfg, send_id=send_id, text_uz=text_uz, files=files, origin_message_id=msg_id
        )
        manager_ref: dict[str, Any] = {"sender_id": sender_id, "event_id": None}
        if origin is not None:
            # f8c R4: a doctor question delivered here carries its origin so the
            # lab's answer routes back (Task 12 `latest_with_origin` resolution).
            manager_ref["origin"] = origin.dump()
        await record_delivered_ref(
            self._delivered,
            chat_id=cfg.primary_room.group_id,
            message_id=msg_id,
            thread_id=ref_thread_id,
            kind=DeliveredKind.MANAGER_MSG,
            ref=manager_ref,
            send_id=send_id,
        )
        # One completion event on every path (logging.md §13 — no per-branch drift).
        logger.info(
            "lab_deliver_completed",
            lab_id=lab_id,
            send_id=send_id,
            message_id=msg_id,
        )
        return msg_id

    async def _deliver_into_other_rooms(
        self,
        cfg: LabConfig,
        *,
        send_id: int,
        text_uz: str,
        files: list[tuple[str, FileKind]],
        origin_message_id: int,
    ) -> None:
        """The delivered question in every OTHER room, translated (2026-08-07).

        T38 gave the bot's own words a both-rooms poster and wired the intake
        outcome replies to it; this line was left behind, so the people the
        Russian room exists FOR could not see the question they had just asked.

        The origin copy above is NOT given up: the ids it returns are the Q↔A
        pairing anchors recorded as delivered refs, which is why this rides
        `mirror_bot_post` (fan out around a post that already happened) rather
        than `post_both` (which would want to own the posting).

        DEGRADE, never fail: the question already stands in the operator's room
        and the manager's tool call already returned. A translator blip or a
        twin-room refusal must not undo that, so it is logged and swallowed —
        the same contract `_report_milestone` and the card seam carry."""
        if self._mirror is None:
            return
        try:
            await self._mirror.mirror_bot_post(
                origin=cfg.primary_room,
                rooms=cfg.rooms_in_order,
                text=BotText(
                    place="girl_topic",
                    # The words are a HUMAN's, composed once in the operator's
                    # language — so the other room's copy is translated, unlike
                    # the bilingual templates that re-render themselves.
                    render=self._mirror.render_translated(
                        text_uz, source=cfg.primary_room.language
                    ),
                    send_id=send_id,
                    files=tuple(files),
                ),
                origin_message_id=origin_message_id,
            )
        except Exception:
            logger.exception("lab_deliver_fanout_failed", send_id=send_id)

    async def _post(
        self,
        cfg: LabConfig,
        thread_id: int,
        text_uz: str,
        files: list[tuple[str, FileKind]],
        *,
        reply_to: int | None = None,
    ) -> tuple[int, list[int]]:
        """Returns (text message id, file message ids in posted order).

        queue №9 (owner, live 2026-08-05): the pack rides ONE album and the words
        REPLY to it. This used to send each file as its own message and drop the
        text underneath anchored to nothing, while the brain sender next door
        already albumed correctly — the difference the owner saw on screen.
        `post_file_albums` owns the kind dispatch and the 2–10 homogeneity rule
        (a lone file still posts as one message, mixed kinds split into
        successive albums), so this method keeps only the anchoring decision."""
        file_msg_ids = await post_file_albums(
            self._sender, cfg.primary_room.group_id, thread_id, files
        )
        # An explicit `reply_to` is the CALLER's own fact (a question being
        # answered) and outranks the pack's head; with neither, the text anchors
        # to nothing exactly as a text-only delivery always did.
        anchor = reply_to if reply_to is not None else next(iter(file_msg_ids), None)
        msg = await self._sender.send_message(
            cfg.primary_room.group_id,
            message_thread_id=thread_id,
            text=text_uz,
            # F2-45: every `deliver` caller composes relayed speech (bold name),
            # so this send declares HTML like the card sites.
            parse_mode="HTML",
            reply_parameters=(
                ReplyParameters(message_id=anchor) if anchor is not None else None
            ),
        )
        return int(msg.message_id), file_msg_ids

    async def open_topic(self, send_id: int, *, operator_id: int) -> int:
        """Ensure the personal topic exists (create / rebuild) and return its id.

        fix-3 §4.16 (item q): the press path is create + BIND + return — two
        sub-second calls. The pinned unified card that anchors the topic
        (fix-2 §4.11B) is posted BEHIND it by a supervised task, re-attempted by
        the watchman sweep, because it downloads and re-uploads a passport and
        was holding the operator's press for the whole chain.

        Binding before the heavy post is what makes that safe (`architecture.md`
        — a created topic is bound to its entity BEFORE heavy posting): an
        anchor that fails leaves a bound, usable topic instead of an orphan the
        next press would duplicate."""
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info("lab_topic_opened_started", send_id=send_id)
            prior = await self._repo.has_event(send_id, LabEventType.TOPIC_CREATED)
            send = await self._repo.get(send_id)
            assert send is not None
            cfg = self._registry[send.lab_id]
            snapshot = await self._repo.read_snapshot(send_id)
            force_lang(cfg.primary_room.language)
            manager = await self._repo.manager_pseudonym(send_id)
            # T30: her topic exists in EVERY room of the lab. Each room gets its
            # own cache key — one `send:{id}` key across two chats would hand the
            # second room the first room's thread id, which is a different chat's
            # number and simply does not exist there.
            threads: dict[int, int] = {}
            for room in cfg.rooms_in_order:
                force_lang(room.language)
                threads[room.room_id] = await self._topics.ensure_personal_topic(
                    group_id=room.group_id,
                    key=f"send:{send_id}:room:{room.room_id}",
                    name=topic_title(
                        send,
                        passport_name=snapshot.passport_name,
                        manager=manager,
                        collected=snapshot.collected,
                    ),
                    icon_custom_emoji_id=PROGRAM_TOPIC_ICON[send.program],
                )
                await self._rooms.upsert_surface(
                    send_id, room.room_id, thread_id=threads[room.room_id]
                )
            force_lang(cfg.primary_room.language)
            thread_id = threads[cfg.primary_room.room_id]
            if send.topic_thread_id == thread_id:
                # Already live and known — no re-post, just keep it warm.
                await self._repo.touch_activity(send_id)
                logger.info(
                    "lab_topic_opened_completed", send_id=send_id, action="touch"
                )
                return thread_id

            # Bind FIRST (fix-3 §4.16), then let the anchor land behind the
            # press. `topic_created` still fires exactly once — this is the only
            # `set_topic_thread` on the path.
            await self._repo.set_topic_thread(
                send_id, thread_id, restored=prior, created_by=operator_id
            )
            fire_topic_anchor(self.ensure_topic_anchor, send_id=send_id)
            logger.info(
                "lab_topic_opened_completed",
                send_id=send_id,
                action="rebuild" if prior else "create",
            )
            return thread_id

    async def ensure_topic_anchor(self, send_id: int) -> None:
        """Post + pin the topic's anchor card, ONCE (fix-3 §4.16).

        Idempotent by persisted state — a send whose snapshot already carries a
        `header_message_id` is done, so the background attempt, the watchman
        sweep and a second press can all run this without ever pinning a second
        card. Called only after the thread is bound. The per-send lock makes
        the read-then-post ATOMIC (fix-3 Post-work, reviewer finding 3): the
        press-fired task and a sweep tick run in one process, and without it
        both could see «no anchor yet» before either persisted one.
        """
        lock = _ANCHOR_LOCKS.setdefault(send_id, asyncio.Lock())
        try:
            async with lock:
                await self._ensure_topic_anchor_locked(send_id)
        finally:
            if not lock.locked():
                _ANCHOR_LOCKS.pop(send_id, None)

    async def _ensure_topic_anchor_locked(self, send_id: int) -> None:
        """Anchor her topic in EVERY room of the lab, once per room.

        T32 finishes what T30 started: `open_topic` already creates the topic in
        every room, but only the primary room's got a pinned card, so the twin
        room's topic opened empty. Idempotency is per (send, room) — a room whose
        anchor already landed is skipped even when its twin's post failed.
        """
        send = await self._repo.get(send_id)
        if send is None or send.topic_thread_id is None:
            logger.debug("lab_topic_anchor_skipped", send_id=send_id)
            return
        cfg = self._registry.get(send.lab_id)
        if cfg is None:
            logger.warning("lab_topic_anchor_lab_missing", send_id=send_id)
            return
        snapshot = await self._repo.read_snapshot(send_id)
        manager = await self._repo.manager_pseudonym(send_id)
        prior = await self._repo.has_event(send_id, LabEventType.TOPIC_RESTORED)
        surfaces = {s.room_id: s for s in await self._rooms.surfaces_for(send_id)}
        for room in cfg.rooms_in_order:
            await self._anchor_room(
                send,
                cfg,
                room,
                snapshot,
                manager,
                prior=prior,
                surface=surfaces.get(room.room_id),
            )

    async def _anchor_room(
        self,
        send: LabSend,
        cfg: LabConfig,
        room: RoomRef,
        snapshot: LabSnapshot,
        manager: str | None,
        *,
        prior: bool,
        surface: SendSurface | None,
    ) -> None:
        """Anchor ONE room's topic, or skip it — see `_ensure_topic_anchor_locked`.

        The primary room's ids also live on the snapshot / `lab_sends`
        (backwards-read, mig lab/012), so a send that predates the surface
        rows is still recognised as already anchored.
        """
        primary = room.room_id == cfg.primary_room.room_id
        header = _surface_or_primary(
            surface.header_message_id if surface else None,
            snapshot.header_message_id,
            primary=primary,
        )
        if header is not None:
            logger.debug(
                "lab_topic_anchor_present", send_id=send.id, room_id=room.room_id
            )
            return
        thread_id = _surface_or_primary(
            surface.thread_id if surface else None,
            send.topic_thread_id,
            primary=primary,
        )
        if thread_id is None:
            # This room's topic does not exist yet — `open_topic` creates it
            # and fires this again.
            logger.debug(
                "lab_topic_anchor_no_thread", send_id=send.id, room_id=room.room_id
            )
            return
        force_lang(room.language)
        board_id = _surface_or_primary(
            surface.board_message_id if surface else None,
            send.board_message_id,
            primary=primary,
        )
        await self.post_topic_anchor(
            send,
            room,
            thread_id,
            snapshot,
            manager,
            restored=prior,
            card_url=card_url_for(room.group_id, board_id),
            primary=primary,
        )

    async def post_topic_anchor(
        self,
        send: LabSend,
        room: RoomRef,
        thread_id: int,
        snapshot: LabSnapshot,
        manager: str | None,
        *,
        restored: bool,
        card_url: str | None = None,
        primary: bool = True,
    ) -> None:
        """Post the pinned passport card into ONE room's (already-created)
        personal topic and persist it as that room's header anchor. Called from
        open_topic's lazy create/rebuild (F2-32: the ONLY topic-open path). The
        card rebuilds 1:1 from state and opens COLLAPSED (item 5) — the CLIENT
        expands its groups (queue №10). The caller has already read
        `snapshot`/`manager` (passed in to avoid a redundant fetch) and owns the
        `set_topic_thread` bind (so topic_created fires once).

        `card_url` is the 🗂 link back to THIS room's board card (T32)."""
        # SINGLE-COPY BY DESIGN — a CREATE, not a repaint. The rule this does not
        # break: «any change to a girl repaints EVERY lab card at once». There is
        # no second copy to repaint here — this call is what brings one room's
        # topic copy into existence, and its board copy is already current.
        # Recorded in tests/apps/lab/test_card_edit_seam_drift.py's shrink-only
        # allowlist.
        msg = await post_card_photo(
            self._sender,
            group_id=room.group_id,
            thread_id=thread_id,
            photo=send.passport_file_id,
            send=send,
            snapshot=snapshot,
            place="topic",
            jump_url=None,
            card_url=card_url,
            manager=manager,
            photo_source=self._photo_source,
            dates=await card_dates_for(self._repo, send),
        )
        await self._sender.pin_chat_message(
            room.group_id, msg.message_id, disable_notification=True
        )
        await self._rooms.upsert_surface(
            send.id, room.room_id, header_message_id=msg.message_id
        )
        if primary:
            # `snapshot.header_message_id` is BACKWARDS-READ (mig lab/012): every
            # consumer that still knows one topic card reads the primary room's.
            await self._repo.set_header_message_id(send.id, msg.message_id)
        logger.info(
            "lab_topic_card_pinned",
            send_id=send.id,
            room_id=room.room_id,
            message_id=msg.message_id,
            rebuilt=restored,
        )

    def jump_link(self, group_id: int, thread_id: int) -> str:
        return _jump_link(group_id, thread_id)

    async def _ensure_channel_open(self, send_id: int) -> None:
        """lab-one §4.4: refuse to rebuild a CLOSED round's swept topic.

        The open-round lazy rebuild (F2-32) is untouched — this only fires when
        the round already has a closing event, i.e. the channel ENDED. Reads
        the same closing-event fact `SendService._round_is_closed` refuses a
        stale press on, so the two can never
        disagree."""
        if await self._repo.closing_event_at(send_id) is not None:
            raise LabChannelClosedError(
                f"send {send_id}: the round is closed and its channel is gone"
            )

    async def mirror_arrival_keyboard(
        self,
        send_id: int,
        *,
        origin_group_id: int,
        confirm: Literal["came", "no_show"] | None,
    ) -> None:
        """Put the same keyboard on this send's card in every OTHER room.

        Owner, 2026-08-07: «должен на обеих менять, они идентичны». The two rooms
        are the same room said twice, and that includes what the card looks like
        MID-decision — a manager watching the Russian card must see it go into
        the confirm and come back out, not sit on stale buttons until somebody
        finishes deciding.

        `confirm=None` restores the normal action row (the ◀ back-out).
        The ORIGIN room is skipped: the handler already edited the pressed
        message directly, which is instant and cannot miss.

        Each room renders in its OWN language, and each is independent —
        a refusal in one rooms never stops the others, and none of them may
        fail the press: the decision itself is unaffected by a keyboard that
        could not be repainted.
        """
        send = await self._repo.get(send_id)
        if send is None:
            return
        cfg = self._registry.get(send.lab_id)
        if cfg is None:
            return
        snapshot = await self._repo.read_snapshot(send_id)
        surfaces = {s.room_id: s for s in await self._rooms.surfaces_for(send_id)}
        for room in cfg.rooms_in_order:
            surface = surfaces.get(room.room_id)
            if room.group_id == origin_group_id or surface is None:
                continue
            board_id = surface.board_message_id
            if board_id is None:
                continue
            force_lang(room.language)
            kb = (
                confirm_keyboard(send_id, confirm)
                if confirm is not None
                else card_keyboard(
                    send,
                    place="board",
                    collected=snapshot.collected,
                    jump_url=jump_url_for(room.group_id, send),
                )
            )
            try:
                await self._sender.edit_message_reply_markup(
                    room.group_id, board_id, kb
                )
            except _KEYBOARD_DEGRADE as exc:
                logger.warning(
                    "lab_arrival_keyboard_mirror_failed",
                    send_id=send_id,
                    room_id=room.room_id,
                    error=str(exc),
                )

    async def board_keyboard(self, send_id: int) -> InlineKeyboardMarkup:
        """The board card's CURRENT keyboard, rebuilt from the send.

        queue №10 retired `toggle_list` / `toggle_topic_card` with the [📋]
        button: the card is a rich message and the CLIENT expands a collapsed
        group, so there is no expand state to read, write, or keep two copies
        of. What survives is this — the confirm back-out needs the action row
        put back, and it needs it computed where every other repaint computes
        it."""
        send = await self._repo.get(send_id)
        assert send is not None
        snapshot = await self._repo.read_snapshot(send_id)
        force_lang(room_language_of(self._registry, send.lab_id))
        cfg = self._registry[send.lab_id]
        return card_keyboard(
            send,
            place="board",
            collected=snapshot.collected,
            jump_url=jump_url_for(cfg.primary_room.group_id, send),
        )
