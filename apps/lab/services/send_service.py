"""SendService — post the board card and drive its status transitions.

`create_send` is called by the LAB3 producer and the E2E tests (no permanent bot
command — design §1.2). `mark_came` / `mark_no_show` are driven by the operator's
board buttons. Renders run under `force_lang()` (the room decides). The DB is the source
of truth; this service keeps the Telegram board card in sync with it.
"""

from __future__ import annotations

from collections.abc import Awaitable
from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING
from uuid import uuid4

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramRetryAfter,
    TelegramServerError,
)
from redis.exceptions import RedisError
from structlog.contextvars import bound_contextvars

from apps.lab.config import LabConfig, room_language_of
from apps.lab.features.board.card_dates import card_dates_for
from apps.lab.features.board.card_ops import (
    post_card_photo,
)
from apps.lab.features.board.card_sync import CardSyncDeps, sync_card_copies
from apps.lab.features.board.render import (
    PROGRAM_TOPIC_ICON,
    force_lang,
    topic_title,
)
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import (
    build_initial_snapshot,
    carried_forward_snapshot,
    merge_snapshot_for_program,
)
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.repositories.lab_rooms_repo import LabRoomsRepository, NoRoomSurfaces
from apps.lab.services.lab_send_watchman import fire_lab_surface
from apps.lab.services.passport_photo_source import PassportPhotoSource
from libs.core.timezone import business_today
from libs.lab_link import CandidateLabSink, LabCancelReason, LabNotLoadedError
from libs.telegram.group_sender import GroupSender
from libs.topics.topic_service import GENERAL_THREAD_ID, TopicService

if TYPE_CHECKING:
    from apps.lab.models.snapshot import LabSnapshot
    from apps.lab.repositories.lab_repo import LabEventRow
    from apps.lab.services.board_service import BoardService

logger = structlog.get_logger(__name__)

# primary-and-transition §4.4: the panel follows her switch while it is still
# EMPTY — arrival alone no longer closes it (the owner's «пришла, но сдача
# сорвалась» escape). A CLOSED/CANCELLED send is nobody's to re-cut.
_REBUILDABLE = (LabSendStatus.ANNOUNCED, LabSendStatus.ARRIVED)

# F2-32 lazy-open degrade set: the 6 expected Telegram transients plus the
# Redis blips ensure_personal_topic's cache/lock can raise (the retired eager
# path's proven catch, carried to the lazy trigger). Bugs stay uncaught.
_TOPIC_OPEN_ERRORS = (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramRetryAfter,
    TelegramServerError,
    RedisError,
    TimeoutError,
)


@dataclass(frozen=True, slots=True)
class SurfaceDeps:
    """The optional collaborators that put a send's cards on screen.

    Bundled at T30 rather than added one by one: `rooms` would have been the
    ninth constructor argument, and the house cap says an over-cap signature is
    fixed by a bundle, never by a suppression. All three are optional for the
    same reason — a unit test that never paints a card should not have to build
    them.
    """

    board: BoardService | None = None
    photo_source: PassportPhotoSource | None = None
    rooms: LabRoomsRepository | None = None


class SendService:
    __slots__ = (
        "_board",
        "_photo_source",
        "_registry",
        "_repo",
        "_rooms",
        "_sender",
        "_sink",
        "_topics",
    )

    def __init__(
        self,
        *,
        repo: LabRepository,
        sender: GroupSender,
        registry: dict[int, LabConfig],
        topic_service: TopicService,
        sink: CandidateLabSink | None = None,
        surfaces: SurfaceDeps | None = None,
    ) -> None:
        self._repo = repo
        self._sender = sender
        self._registry = registry
        self._topics = topic_service
        self._sink = sink
        # F2-32: BoardService.open_topic backs mark_came's lazy topic trigger
        # (the "Keldi" press). Optional so unit tests that never exercise it
        # stay light (None → the trigger no-ops, matching create_send's
        # never-fail-the-send spirit).
        deps = surfaces or SurfaceDeps()
        self._board = deps.board
        # fix-3 §4.4: the board card's photo-look source (see BoardService).
        self._photo_source = deps.photo_source
        # T30: where this send's card lives in EACH room. Absent → nothing is
        # recorded and a send simply gets one card per room the registry knows,
        # which is what every test written before T30 asserts.
        self._rooms = deps.rooms or NoRoomSurfaces()

    async def _report_milestone(self, send_id: int, call: Awaitable[None]) -> None:
        """Await one sink call AFTER the lab's own transaction committed
        (§D-4.1). ANY failure is logged loud + swallowed — the milestone is
        replayable from lab_events and the lab UI must keep working."""
        try:
            await call
        except Exception:
            logger.exception("lab_sink_write_failed", send_id=send_id)

    async def create_send(
        self,
        *,
        lab_id: int,
        program: LabProgram,
        passport_file_id: str,
        passport_name: str | None = None,
        contact_id: int | None = None,
        appointment_date: date | None = None,
        carry_from_send_id: int | None = None,
        reschedule_of: int | None = None,
    ) -> int:
        """Insert a send and seed its typed snapshot (program + passport_name +
        one empty slot per panel item) so the first intake's STATE is complete
        (design §2.1). The state-1 board-card POST is backgrounded (F2-29) —
        `fire_lab_surface` → `ensure_send_surface`, retried by
        `lab_send_watchman.py`; the card may not exist yet when this returns.

        primary-and-transition §4.6: with `carry_from_send_id` the panel is
        seeded from that round's FINAL snapshot instead — re-cut for the new
        program, so she is never asked again for what she already gave. The
        cycle logic stays potential-side; the lab only follows the pointer.

        T33 (queue §9a iii, C7): with `reschedule_of` this send ADOPTS the
        surfaces of the round it replaces instead of posting its own. The
        adoption is synchronous — a background `ensure_send_surface` that ran
        before the ids moved would see «no card» and post a duplicate — and only
        the repaint is deferred."""
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info("lab_send_created_started", lab_id=lab_id, program=program)
            cfg = self._registry.get(lab_id)
            if cfg is None:
                # Distinct type (NOT KeyError) so the producer tool's clean
                # "restart required" refusal can never swallow a deep KeyError
                # from the snapshot/board path AFTER the row is committed.
                raise LabNotLoadedError(f"lab {lab_id} not in the boot registry")
            send_id = await self._repo.create_send(
                lab_id=lab_id,
                program=program,
                passport_file_id=passport_file_id,
                contact_id=contact_id,
                appointment_date=appointment_date,
            )
            if carry_from_send_id is None:
                snapshot = build_initial_snapshot(program, passport_name)
            else:
                previous = await self._repo.read_snapshot(carry_from_send_id)
                snapshot = carried_forward_snapshot(previous, program, passport_name)
                logger.info(
                    "lab_send_carried_forward",
                    send_id=send_id,
                    carry_from_send_id=carry_from_send_id,
                    program=program,
                    filled=sum(1 for s in snapshot.slots if s.filled),
                    total=len(snapshot.slots),
                )
            await self._repo.set_snapshot(send_id, snapshot)
            if reschedule_of is not None:
                await self._adopt_surfaces(reschedule_of, send_id)
            # F2-29: the manager's confirm never waits on the board-card POST —
            # a network blip has no session-level retry (transient_retry
            # excludes SEND methods). The FIRST attempt runs supervised
            # background; the watchman sweep (lab_send_watchman.py) is the
            # sole retry/escalation path if it never lands. A rescheduled send
            # runs the SAME call: its surfaces are already recorded, so the
            # idempotent loop posts nothing and only the repaint below lands.
            fire_lab_surface(self.ensure_send_surface, send_id=send_id)
            logger.info("lab_send_surface_backgrounded", send_id=send_id)
            logger.info("lab_send_created_completed", send_id=send_id)
            return send_id

    async def _adopt_surfaces(self, old_send_id: int, new_send_id: int) -> None:
        """Move the closed round's card + topic to its replacement (C7).

        Two stores hold them and both move in one step: the per-room rows of
        `room_send_surfaces`, and the backwards-read columns on `lab_sends` /
        the snapshot that every not-yet-migrated consumer still reads. The
        repaint that follows is what the operator actually sees — ⏳ back in the
        title, the new date on the card, the arrival pair under it."""
        await self._repo.adopt_surfaces(old_send_id, new_send_id)
        if isinstance(self._rooms, LabRoomsRepository):
            moved = await self._rooms.transfer_surfaces(old_send_id, new_send_id)
            logger.info(
                "lab_send_surfaces_transferred",
                send_id=new_send_id,
                from_send_id=old_send_id,
                rooms=moved,
            )
        fresh = await self._repo.get(new_send_id)
        if fresh is None:  # the row we just wrote — a vanished one is a bug
            logger.error("lab_reschedule_send_gone", send_id=new_send_id)
            return
        cfg = self._registry[fresh.lab_id]
        await self._sync_cards(cfg.primary_room.group_id, fresh)
        await self._rename_topic(fresh, cfg)

    async def ensure_send_surface(
        self,
        send_id: int,
        *,
        resumed: bool = True,
        snapshot: LabSnapshot | None = None,
    ) -> None:
        """fix-1 F2-27/F2-28: (re)post the send's surface half — each step
        consults persisted state and fills ONLY the gap, so any retry (the
        fix-3 F2-29 background sender is the coming caller) never duplicates
        a board card or a topic. `snapshot` lets `create_send` hand over the
        one it just built, keeping the happy path free of an extra read."""
        send = await self._repo.get(send_id)
        assert send is not None
        cfg = self._registry.get(send.lab_id)
        if cfg is None:
            raise LabNotLoadedError(f"lab {send.lab_id} not in the boot registry")
        if snapshot is None:
            snapshot = await self._repo.read_snapshot(send_id)
        manager = await self._repo.manager_pseudonym(send_id)
        dates = await card_dates_for(self._repo, send)
        # T30: a lab is a PAIR of rooms, so the board card exists in EACH of
        # them. Idempotency is per (send, room) — the persisted surface row is
        # consulted before every post, so a retry fills only the gap: a room
        # whose card already landed is skipped even when its twin's failed.
        existing = {
            s.room_id: s.board_message_id
            for s in await self._rooms.surfaces_for(send_id)
        }
        if send.board_message_id is not None:
            # Every send created BEFORE mig lab/012 has its card recorded only on
            # `lab_sends`, with no surface row at all. Without this line the next
            # watchman sweep would read "no surface" and post a SECOND card into
            # the primary room for every one of them.
            existing.setdefault(cfg.primary_room.room_id, send.board_message_id)
        for room in cfg.rooms_in_order:
            if existing.get(room.room_id) is not None:
                continue
            force_lang(room.language)
            # SINGLE-COPY BY DESIGN — a CREATE, not a repaint. The rule this does
            # not break: «any change to a girl repaints EVERY lab card at once».
            # This call is what brings a room's board copy into existence; its
            # topic copy is created by `post_topic_anchor` when the topic opens.
            # Recorded in tests/apps/lab/test_card_edit_seam_drift.py's
            # shrink-only allowlist.
            msg = await post_card_photo(
                self._sender,
                group_id=room.group_id,
                thread_id=GENERAL_THREAD_ID,  # item 13: the board lives in General
                photo=send.passport_file_id,
                send=send,
                snapshot=snapshot,
                place="board",
                jump_url=None,
                manager=manager,
                photo_source=self._photo_source,
                dates=dates,
            )
            await self._rooms.upsert_surface(
                send_id, room.room_id, board_message_id=msg.message_id
            )
            if room.room_id == cfg.primary_room.room_id:
                # `lab_sends.board_message_id` is BACKWARDS-READ (mig lab/012):
                # every consumer that still knows only one card reads the primary
                # room's, and E3's teardown moves them onto the surface rows.
                # Writing it here keeps them correct meanwhile.
                await self._repo.set_board_message_id(send_id, msg.message_id)
            logger.info(
                "lab_send_surface_posted",
                send_id=send_id,
                room_id=room.room_id,
                resumed=resumed,
            )

    async def _round_is_closed(self, send_id: int, *, press: str) -> bool:
        """Has this round already ended? Then no press may re-open it.

        `LabRepository._transition` is an unconditional status UPDATE, so until
        2026-08-07 an arrival press flipped a CANCELLED / NO_SHOW / COLLECTED
        round straight back to ARRIVED and appended a CAME event. The stale card
        that made it reachable is fixed separately — but a card is a SCREEN, and
        a screen can always be out of date (an unfocused client, a scrolled-back
        message, a cached keyboard), so the transition needs its own floor.

        Reads `closing_event_at`, the SAME closing-event fact `BoardService.
        _ensure_channel_open` refuses a topic rebuild on, so the two cannot
        disagree about whether a round has ended."""
        if await self._repo.closing_event_at(send_id) is None:
            return False
        logger.info("lab_press_on_closed_round", send_id=send_id, press=press)
        return True

    async def mark_came(self, send_id: int, *, operator_id: int) -> bool:
        """Mark her arrived. Returns whether the press was APPLIED — False means
        the round had already ended and nothing was written."""
        logger.info("lab_came_started", send_id=send_id)
        if await self._round_is_closed(send_id, press="came"):
            return False
        await self._repo.mark_came(send_id, created_by=operator_id)
        send = await self._repo.get(send_id)
        assert send is not None
        if send.topic_thread_id is None and self._board is not None:
            # F2-32 trigger #1 ("Keldi"): the topic is no longer created eagerly
            # at send time — arrival lazily opens it via the existing
            # create/rebuild method (the SAME one the blue Mavzu button and the
            # sweep-rebuild press already use, item 4's non-forced load).
            # Degrade, never fail (the retired eager path's contract carried
            # forward): ARRIVED is already committed — a transient here must
            # not kill the board repaint or the sink milestone below; the card
            # keeps its blue Mavzu, so the next trigger re-attempts the open.
            try:
                await self._board.open_topic(send_id, operator_id=operator_id)
            except _TOPIC_OPEN_ERRORS as exc:
                logger.error(
                    "lab_topic_open_on_came_failed", send_id=send_id, error=str(exc)
                )
            else:
                send = await self._repo.get(send_id)  # open_topic set the thread
                assert send is not None
        cfg = self._registry[send.lab_id]
        await self._sync_cards(cfg.primary_room.group_id, send)
        await self._rename_topic(send, cfg)
        if self._sink is not None and send.contact_id is not None:
            await self._report_milestone(
                send_id,
                self._sink.lab_came(
                    contact_id=send.contact_id,
                    send_id=send_id,
                    came_on=business_today(),
                ),
            )
        logger.info("lab_came_completed", send_id=send_id)
        return True

    async def mark_no_show(self, send_id: int, *, operator_id: int) -> bool:
        """Mark her a no-show. Returns whether the press was APPLIED — False
        means the round had already ended and nothing was written."""
        logger.info("lab_no_show_started", send_id=send_id)
        if await self._round_is_closed(send_id, press="no_show"):
            return False
        before = await self._repo.get(send_id)
        assert before is not None
        cfg = self._registry[before.lab_id]
        await self._repo.mark_no_show(send_id, created_by=operator_id)
        send = await self._repo.get(send_id)
        assert send is not None
        # lab-one §4.1: her room OUTLIVES the close — the last words can still
        # be said there. The title just gains the 🔴 tail, and since T43 nothing
        # removes the topic at all: a room somebody may still need to read is
        # not rubbish (queue §9a ii).
        await self._rename_topic(send, cfg)
        await self._sync_cards(cfg.primary_room.group_id, send)
        if self._sink is not None and send.contact_id is not None:
            await self._report_milestone(
                send_id,
                self._sink.lab_no_show(
                    contact_id=send.contact_id,
                    send_id=send_id,
                    on_date=business_today(),
                ),
            )
        logger.info("lab_no_show_completed", send_id=send_id)
        return True

    async def cancel_send(self, send_id: int, *, reason: LabCancelReason) -> None:
        """1d №6 + F2-35: cancel a send (reschedule re-dispatch / reasoned
        close) — idempotent + loud.

        A RESCHEDULE touches no surface at all (T33, queue §9a iii). The girl is
        the same girl and the round is the same round — only the date moved — so
        her card and her topic survive the close and the replacement send adopts
        them (`create_send(reschedule_of=…)`). Closing the title here and
        re-opening it a second later would just make the operator watch the
        round die and come back; deleting the card, which is what F2-35 used to
        do, threw away the conversation pinned above it.

        A reasoned close: EVERY copy of the card becomes a tombstone — «❌ Bekor
        qilindi» + the close date, and `card_keyboard` returns no rows for a
        terminal status, so no copy anywhere is left pressable. The room OUTLIVES
        the close (lab-one §4.1, the mark_no_show pattern) and the title gains ❌.

        It repaints through `_sync_cards`, exactly like `mark_no_show` — the
        other terminal state — does. Until 2026-08-07 this path wrote ONE direct
        edit into `cfg.primary_room` instead, justified in a comment by «the
        topic copy's fate belongs to the topic (the sweep removes it)»: the sweep
        T43 deleted, in the same phase that gave a lab a SECOND room. The twin
        room therefore kept a live arrival keyboard on a cancelled round, and
        `_transition` has no closed-round precondition to stop a press there.
        Guard: `tests/apps/lab/services/test_cancel_in_both_rooms.py`."""
        logger.info("lab_send_cancelled_started", send_id=send_id, reason=reason)
        send = await self._repo.get(send_id)
        assert send is not None
        if send.status is LabSendStatus.CANCELLED:
            logger.info("lab_send_cancel_noop", send_id=send_id)
            return
        cfg = self._registry[send.lab_id]
        await self._repo.mark_cancelled(send_id, reason=reason, created_by=0)
        if reason == "rescheduled":
            logger.info("lab_send_cancelled_completed", send_id=send_id, reason=reason)
            return
        closed = await self._repo.get(send_id)
        if closed is not None:
            await self._rename_topic(closed, cfg)
            # The seam sets each room's OWN language as it paints it; this is the
            # floor under a lab that has no room rows yet (a send predating mig
            # lab/012), where the seam repaints the single pre-rooms pair and
            # would otherwise leave whatever language the ambient context held.
            force_lang(room_language_of(self._registry, closed.lab_id))
            await self._sync_cards(cfg.primary_room.group_id, closed)
        logger.info("lab_send_cancelled_completed", send_id=send_id, reason=reason)

    async def _rename_topic(
        self,
        send: LabSend,
        cfg: LabConfig,
        *,
        icon: str | None = None,
    ) -> None:
        """board ↔ topic sync: the personal topic title carries her name, her
        manager and her state, so every one of those changing repaints it —
        in EVERY room of the lab, each title in that room's own language (T33).
        A room whose topic she has none of is skipped.

        Rename-only by default — an OMITTED icon_custom_emoji_id keeps the
        program icon ("" would strip it). A program switch (fix-3 §4.14) is the
        one caller that passes a new `icon`. A no-op rename is quiet (design
        §4.12).
        """
        if send.topic_thread_id is None:
            return
        snapshot = await self._repo.read_snapshot(send.id)
        manager = await self._repo.manager_pseudonym(send.id)
        surfaces = {s.room_id: s for s in await self._rooms.surfaces_for(send.id)}
        for room in cfg.rooms_in_order:
            surface = surfaces.get(room.room_id)
            thread_id = (surface.thread_id if surface else None) or (
                send.topic_thread_id
                if room.room_id == cfg.primary_room.room_id
                else None
            )
            if thread_id is None:
                continue
            force_lang(room.language)
            await self._rename_one_topic(
                send,
                room.group_id,
                thread_id,
                topic_title(
                    send,
                    passport_name=snapshot.passport_name,
                    manager=manager,
                    collected=snapshot.collected,
                ),
                icon,
            )

    async def _rename_one_topic(
        self,
        send: LabSend,
        group_id: int,
        thread_id: int,
        title: str,
        icon: str | None,
    ) -> None:
        """One room's rename, degrading on its own so the twin still lands."""
        try:
            await self._sender.edit_forum_topic(
                group_id, thread_id, name=title, icon_custom_emoji_id=icon
            )
            logger.info("lab_topic_renamed", send_id=send.id, title=title)
        except TelegramBadRequest as exc:
            # Both server spellings («… is not modified» / TOPIC_NOT_MODIFIED).
            low = exc.message.lower()
            if "not modified" in low or "not_modified" in low:
                logger.debug("lab_topic_rename_noop", send_id=send.id)
            else:
                logger.warning("lab_board_edit_failed", error=exc.message)
        except (TelegramNotFound, TelegramForbiddenError) as exc:
            # The topic may have been swept between fetch and edit — the DB
            # transition already landed, so a lost title repaint is non-fatal.
            logger.warning("lab_board_edit_failed", error=exc.message)

    async def repaint_identity(self, send_id: int) -> None:
        """fix-3 §4.8 (item o): her identity changed on the potential side — a
        transfer to another manager, or a corrected passport name. Both are
        printed on the board card AND in the topic title, so both repaint from
        current state.

        Best-effort by construction: the card/title helpers already swallow and
        warn on a stale surface, and a missing send is a debug line — a repaint
        must never fail the write that triggered it.
        """
        send = await self._repo.get(send_id)
        if send is None:
            logger.debug("lab_repaint_identity_gone", send_id=send_id)
            return
        cfg = self._registry.get(send.lab_id)
        if cfg is None:
            logger.warning("lab_repaint_identity_lab_missing", send_id=send_id)
            return
        logger.info("lab_repaint_identity_started", send_id=send_id)
        await self._sync_cards(cfg.primary_room.group_id, send)
        await self._rename_topic(send, cfg)
        logger.info("lab_repaint_identity_completed", send_id=send_id)

    async def rebuild_send_program(self, send_id: int, program: LabProgram) -> None:
        """primary-and-transition §4.4 (was fix-3 §4.14): her program changed and
        the send follows instead of being re-dispatched.

        Three surfaces move together: the row's program, its panel snapshot
        (re-cut by `merge_snapshot_for_program`), and what the lab sees — the
        board card and the topic's icon + title.

        The manager-side wall is the first belt (the switch is refused from her
        first ACCEPTED analysis); this is the lab-side one — a panel with ANY
        filled slot is never re-cut under the operator's hands. The check and the
        re-cut run inside ONE `apply_to_snapshot` transaction, so a fill landing
        mid-rebuild cannot be clobbered.
        """
        send = await self._repo.get(send_id)
        if send is None:
            logger.debug("lab_rebuild_program_gone", send_id=send_id)
            return
        if send.status not in _REBUILDABLE:
            logger.info(
                "lab_rebuild_program_refused",
                send_id=send_id,
                status=send.status,
                reason="status",
            )
            return
        if send.program is program:
            logger.debug("lab_rebuild_program_noop", send_id=send_id)
            return
        cfg = self._registry.get(send.lab_id)
        if cfg is None:
            logger.warning("lab_rebuild_program_lab_missing", send_id=send_id)
            return
        logger.info(
            "lab_rebuild_program_started",
            send_id=send_id,
            was=send.program,
            program=program,
        )
        refused = False

        def mutate(snap: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            nonlocal refused
            if any(slot.filled for slot in snap.slots):
                refused = True
                return snap, []
            return merge_snapshot_for_program(snap, program), []

        await self._repo.apply_to_snapshot(send_id, mutate)
        if refused:
            # LOUD (grill G2): the program column and the panel have diverged —
            # a switch raced a concurrent accept. ERROR pages the topic.
            logger.error(
                "lab_rebuild_program_refused",
                send_id=send_id,
                status=send.status,
                reason="filled_slots",
                was=send.program,
                program=program,
            )
            return
        await self._repo.set_program(send_id, program)
        fresh = await self._repo.get(send_id)
        if fresh is None:  # deleted between the two reads — nothing to repaint
            logger.warning("lab_rebuild_program_gone", send_id=send_id)
            return
        await self._sync_cards(cfg.primary_room.group_id, fresh)
        await self._rename_topic(fresh, cfg, icon=PROGRAM_TOPIC_ICON.get(program))
        logger.info("lab_rebuild_program_completed", send_id=send_id, program=program)

    async def _sync_cards(self, group_id: int, send: LabSend) -> None:
        """Repaint EVERY copy of this send's card (queue §7, owner's live ruling
        2026-08-05: «any change to a girl repaints BOTH lab cards AT ONCE — the
        manager must never press anything to see the truth»).

        This used to be `_edit_board_card`, which touched the BOARD copy only, so
        a came / no-show / rename / program-switch left the pinned topic card
        showing yesterday's state. It now rides the shared seam, which also
        brings the F2-62 lost-twin recreate to these four tails — a deliberate
        improvement the owner's rule requires (C24). This service holds no files
        repository, so a recreate here posts the stored id rather than
        re-uploading the photo."""
        if send.board_message_id is None:
            # A send whose card was never persisted (half-completed create_send) —
            # nothing to repaint; surface the inconsistency rather than no-op.
            logger.warning("lab_board_card_missing_id", send_id=send.id)
            return
        await sync_card_copies(
            CardSyncDeps(
                sender=self._sender,
                repo=self._repo,
                # T31: with these the seam repaints EVERY room's pair, each in
                # its own language; without them it repaints the single
                # pre-rooms pair, which is what the light unit tests build.
                rooms=(
                    self._rooms if isinstance(self._rooms, LabRoomsRepository) else None
                ),
                registry=self._registry,
            ),
            send_id=send.id,
            group_id=group_id,
            snapshot=await self._repo.read_snapshot(send.id),
        )
