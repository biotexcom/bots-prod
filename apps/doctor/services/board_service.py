"""DoctorBoardService — board card, eager personal topic, the ONE post seam.

Every NEW delivery message goes through `post_to_topic` (or the card
helpers in card_ops) — the one album/caption seam. The topic-REBUILD path
(`_resend_file`, run from `ensure_topic` after a sweep deleted the thread) is the
one deliberate exception: it re-sends each stored file individually (content-,
not byte-identical — the original album grouping is not reconstructed).
File ordinals (`file_no`) are per-case append-only, frozen at capture (parent
design §5.3) and assigned in exactly ONE place — `record_round`. Every render
entrypoint calls `force_ru()` (the dispatch runs in the lab operator's uz
context). Sequential awaits — no fire-and-forget: a render failure must
surface, not vanish in a done-callback.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import batched
from typing import TYPE_CHECKING, Any, Literal
from uuid import uuid4

import asyncpg
import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramServerError,
)
from aiogram.types import (
    FSInputFile,
    InlineKeyboardMarkup,
    InputMediaDocument,
    InputMediaPhoto,
    InputMediaVideo,
    MediaUnion,
    Message,
    ReplyParameters,
)
from structlog.contextvars import bound_contextvars

from apps.doctor.features.board.card_ops import (
    edit_card_caption,
    edit_card_keyboard,
    post_card_photo,
)
from apps.doctor.features.board.render import (
    PROGRAM_TOPIC_ICON,
    board_caption,
    card_keyboard,
    checklist_blocks,
    checklist_entries,
    doctor_status_line,
    ensure_verdict_keyboard,
    force_ru,
    jump_link,
    question_board_keyboard,
    question_caption,
    topic_title,
    verdict_glyphs,
    verdict_tail,
)
from apps.doctor.models.enums import DoctorCaseEventType, RoundKind
from apps.doctor.models.snapshot import (
    CaseHeader,
    CaseRound,
    DoctorCaseSnapshot,
    FileRefEntry,
    PendingSurface,
    latest_round,
    next_file_no,
    round_for_send,
)
from libs.core.timezone import business_today
from libs.doctor_link import (
    DoctorNotConfiguredError,
    DoctorVerdictKind,
    RoundKindLiteral,
)
from libs.flows.delivered_refs import (
    DeliveredKind,
    DeliveredRefsRepo,
    record_delivered_ref,
)
from libs.lab_link import LabLinkProgram
from libs.models.enums import FileKind
from libs.telegram.file_send import SendOpts, send_file
from libs.telegram.markdown_html import md_to_telegram_html
from libs.telegram.media_albums import FilePair, post_file_albums
from libs.topics.topic_service import GENERAL_THREAD_ID, TopicService, is_thread_gone

if TYPE_CHECKING:
    from apps.doctor.config import DoctorGroupConfig, DoctorRegistry
    from apps.doctor.models.case import DoctorCase
    from apps.doctor.repositories.case_repo import (
        CommittedVerdict,
        DoctorCaseRepository,
    )
    from apps.doctor.services.delivery import DeliveryItem
    from libs.lab_link import CollectedSet
    from libs.telegram.group_sender import GroupSender

logger = structlog.get_logger(__name__)

_ALBUM_MAX = 10  # sendMediaGroup hard limit
# The gap between the two legs of the forced topic rename (proven live
# 2026-08-18: an instant pair reaches the server but no client repaints).
_RETITLE_PUSH_GAP_S = 2.0
# 1024 UTF-16 units is the media-caption cap; 50 units of headroom absorb the
# post-entity-parse expansion, mirroring the lab's own budget (fix-4 §2.5).
_CAPTION_BUDGET = 1024 - 50

# f9 §4.3/§4.9: the question-stage title vocabulary — ❓ open → 🟢 allowed /
# 🔴 denied → 🔵 once she enters real workup. (🚫 withdrawn is unreachable
# since change 16 item 5 retired the withdrawal — pre-change topics keep it.)
_QUESTION_GLYPH = "❓"

# The «degrade, never fail» set for a surface repaint after a COMMITTED verdict
# (error-handling.md §5 — transient-complete): BadRequest/Forbidden alone is the
# proven-too-narrow set, and a transient network/server blip must never undo a
# verdict the doctor already gave. TelegramRetryAfter is absorbed by GroupSender's
# own queue, so it is deliberately not listed.
_DEGRADE_ERRORS = (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramServerError,
)


@dataclass(frozen=True, slots=True)
class RecordedVerdict:
    """What `record_response` just committed — the surface paints from THIS, never
    from the brain's words: the normalized text the doctor confirmed, the recorded
    kind, and which plan components came with it (they drive the tail + glyphs)."""

    text: str
    kind: DoctorVerdictKind
    has_treatment: bool
    has_analyses: bool


@dataclass(frozen=True, slots=True)
class PostedFile:
    """One file actually posted into the topic — the record_round input."""

    file_id: str
    kind: FileKind
    caption: str
    message_id: int


@dataclass(frozen=True, slots=True)
class CaseSurface:
    """The three ids `open_case_surface` opened. A frozen dataclass, NOT a
    NamedTuple: these are three bare ints whose order nothing else enforces, and
    the caller feeds them straight into `record_round`, where a swap is silent and
    permanent. A NamedTuple would still allow `a, b, c = open_case_surface(...)` —
    the very positional read this type exists to make impossible."""

    board_mid: int
    thread_id: int
    topic_card_mid: int


def _album_media(it: DeliveryItem, caption: str | None) -> MediaUnion:
    """One album entry BY ITEM KIND (F2-18 — a photo id must never enter an
    InputMediaDocument). Chunks are homogeneous by construction: the
    delivery layer resolves every non-document out of a documents pack."""
    src: str | FSInputFile = _media_source(it)
    parse = "HTML" if caption else None
    if it.kind == "photo":
        return InputMediaPhoto(media=src, caption=caption, parse_mode=parse)
    if it.kind == "video":
        return InputMediaVideo(media=src, caption=caption, parse_mode=parse)
    return InputMediaDocument(media=src, caption=caption, parse_mode=parse)


def _utf16_len(s: str) -> int:
    """Caption length as Telegram counts it — UTF-16 code units (an emoji = 2)."""
    return len(s.encode("utf-16-le")) // 2


def _caption_fits(caption: str) -> bool:
    """Whether a composed caption may ride a media message at all (fix-4 §2.5).

    Telegram caps a media caption at 1024 UTF-16 units AFTER entity parsing;
    the same 50-unit headroom as the lab's `intake_render.CAPTION_BUDGET`
    absorbs that expansion. The value is duplicated rather than imported: the
    lab constant is a lab-module private and `apps/doctor` may not read it.
    NOTE the doctor SPLITS where the lab card SHORTENS — a card is one message
    carrying buttons and cannot be split, while an album caption can, and the
    detail the lab drops is recoverable by expanding its list whereas a dropped
    deviation line is not."""
    return _utf16_len(caption) <= _CAPTION_BUDGET


def _media_source(it: DeliveryItem) -> str | FSInputFile:
    """What actually goes on the wire for one file.

    A fresh upload carries `display_filename` (fix-4 F2-55-доп-2) — that is the
    ONLY way to name a delivered file, since `FSInputFile.filename` is
    independent of the temp path and a re-sent `file_id` keeps its original
    name. No upload path (a GCS miss) → the raw `file_id`, un-renamed but
    delivered."""
    if it.upload_path is None:
        return it.file_id
    return FSInputFile(it.upload_path, filename=it.display_filename)


def _posted_file_id(it: DeliveryItem, m: Message) -> str:
    """Clarify 9: a fresh-bytes upload minted a NEW id of the NEW type —
    record THAT id, or a later re-send dies on the frozen original type
    (the F2-28-доп-2 crash mechanism)."""
    if it.upload_path is None:
        return it.file_id
    if m.document is not None:
        return m.document.file_id
    if m.photo:
        return m.photo[-1].file_id
    if m.video is not None:
        return m.video.file_id
    # Unreachable by construction (the fresh upload was sent AS one of the
    # three kinds) — falling back to the stale id would resurrect the
    # F2-28-доп-2 crash on the next resend, so a hit here pages, never hides.
    logger.error(
        "doctor_delivery_posted_file_id_mismatch",
        message_id=m.message_id,
        kind=it.kind,
    )
    return it.file_id


def _reply_to(message_id: int | None) -> ReplyParameters | None:
    """ф6 §4.8-3: a round's card replies to the previous round's card. Absent
    prev id → no reply; `allow_sending_without_reply` survives a deleted parent."""
    if message_id is None:
        return None
    return ReplyParameters(message_id=message_id, allow_sending_without_reply=True)


def _card_date(rnd: CaseRound | None) -> date:
    """The day a card shows: the round's FROZEN dispatch day (fix-4 F2-11).

    Falls back to today for rounds recorded before fix-4, which carry no stored
    date (read-both, database.md §19) — that fallback IS the old behaviour, so a
    legacy card renders exactly as it does now instead of breaking."""
    if rnd is not None and rnd.dispatch_date is not None:
        return rnd.dispatch_date
    return business_today()


def _question_caption(header: CaseHeader, glyph: str, ask_date: date | None) -> str:
    """The `{glyph} {question_caption}` question-stage caption — shared by
    `_post_question_card` and `repaint_question_stage` (f9 §4.3/§4.6-3). The date
    is the day she ASKED (fix-4 F2-11), so a repaint days later does not re-date
    the card; `None` (pre-fix-4 snapshots) falls back to today. Deliberately NOT
    the F2-60 card layout — see `question_caption` (clarify #13)."""
    caption = question_caption(
        program=header.program,
        girl_name=header.girl_name,
        ask_date=ask_date or business_today(),
    )
    return f"{glyph} {caption}"


def _verdict_kind(value: str) -> DoctorVerdictKind | None:
    """Parse a stored verdict kind. An unknown string is a real defect — the
    value is written from the enum — so it pages the error topic and renders as
    «waiting» rather than guessing a verdict for the doctor's card."""
    try:
        return DoctorVerdictKind(value)
    except ValueError:
        logger.error("doctor_verdict_kind_unknown", kind=value)
        return None


def _status_of(cv: CommittedVerdict | None) -> str:
    """The card status line (F2-60 §5) for a committed verdict — `None` = 🔵."""
    if cv is None:
        return doctor_status_line(None, has_treatment=False)
    return doctor_status_line(_verdict_kind(cv.kind), has_treatment=cv.has_treatment)


def _file_delivered_ref(
    case_id: int, round_no: int, ref: FileRefEntry
) -> dict[str, Any]:
    """The FILE `delivered_refs.ref` jsonb shape (f8b row 16): shared by the
    dispatch writer (`record_round`) and the rebuild writer (`_rebuild_rounds`)."""
    return {
        "file_no": ref.file_no,
        "file_id": ref.file_id,
        "case_id": case_id,
        "album_key": f"case{case_id}r{round_no}",
        "label": ref.caption or ref.kind,
    }


class DoctorBoardService:
    """Posts + repaints the doctor board card and the girl's personal topic."""

    __slots__ = ("_case_repo", "_delivered", "_registry", "_sender", "_topics")

    def __init__(
        self,
        *,
        case_repo: DoctorCaseRepository,
        topics: TopicService,
        sender: GroupSender,
        registry: DoctorRegistry,
        delivered: DeliveredRefsRepo,
    ) -> None:
        self._case_repo = case_repo
        self._topics = topics
        self._sender = sender
        self._registry = registry
        self._delivered = delivered

    async def open_case_surface(
        self,
        *,
        case: DoctorCase,
        cfg: DoctorGroupConfig,
        cs: CollectedSet,
        girl_name: str,
        manager: str | None,
        round_kind: RoundKindLiteral = "primary",
    ) -> CaseSurface:
        """Board card + eager personal topic + pinned passport card. Idempotent:
        a re-dispatch whose round is already recorded returns the stored ids. A
        round ≥2 replies to the previous round's cards; a `secondary` round also
        appends the previous verdict tail to the caption (ф6 §4.8-2/3)."""
        force_ru()
        snapshot = await self._case_repo.read_snapshot(case.id)
        existing = round_for_send(snapshot, cs.send_id)
        if (
            existing is not None
            and existing.board_card_message_id is not None
            and existing.topic_card_message_id is not None
            and case.topic_thread_id is not None
        ):
            return CaseSurface(
                board_mid=existing.board_card_message_id,
                thread_id=case.topic_thread_id,
                topic_card_mid=existing.topic_card_message_id,
            )
        # ONE filter decides what "collected" means: `checklist` is DERIVED
        # from the typed entries, so the two can never desync (fix-4 post-work,
        # type-design review).
        entries = checklist_entries(cs)
        header = CaseHeader(
            passport_file_id=cs.passport_file_id,
            program=cs.program,
            girl_name=girl_name,
            passport_name=cs.passport_name,
            manager=manager,
            checklist=[e.label_ru for e in entries],
            checklist_entries=entries,
        )
        if snapshot.header is None or snapshot.header.passport_file_id is None:
            # f9 §4.4 (clarify 5): a QUESTION-born case already carries a
            # passport-less header. Real dispatch upgrades it to the full
            # CollectedSet header and ends the question stage — otherwise she
            # would keep text-card anchors and a ❓ title through her workup.
            await self._case_repo.apply_to_snapshot(
                case.id,
                lambda s: s.model_copy(
                    update={"header": header, "question_glyph": None}
                ),
            )
        # ф6 §4.8-3: chain every round ≥2 to the previous round's cards; a
        # secondary (re-take) round carries the previous verdict as its status —
        # that verdict IS her current state, which is why she is back (F2-60 §6:
        # the card is composed whole from the current state).
        prev = latest_round(snapshot)
        status = _status_of(
            await self._case_repo.latest_verdict_committed(case.id)
            if round_kind == "secondary"
            else None
        )
        topic_reply = (
            _reply_to(prev.topic_card_message_id) if prev is not None else None
        )
        board_reply = (
            _reply_to(prev.board_card_message_id) if prev is not None else None
        )
        pending = snapshot.pending_surfaces.get(str(cs.send_id), PendingSurface())
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info("doctor_topic_opened_started", case_id=case.id)
            thread_id = await self._topics.ensure_personal_topic(
                group_id=cfg.tg_group_id,
                key=f"case:{case.id}",
                name=topic_title(
                    passport_name=cs.passport_name,
                    girl_name=girl_name,
                    manager=manager,
                ),
                icon_custom_emoji_id=PROGRAM_TOPIC_ICON.get(cs.program),
            )
            # F2-27: bind BEFORE heavy posting — a mid-crash never strands an
            # orphan topic (the third live example).
            await self._case_repo.set_topic_thread(case.id, thread_id, created_by=0)
            # grill §5.6: dispatch used to be the only topic creator, so nothing
            # ever re-titled. A question-born topic already exists under any
            # question-stage glyph (❓/🟢/🔴/🚫) — re-title it unconditionally
            # (idempotent on the normal path).
            try:
                await self._sender.edit_forum_topic(
                    cfg.tg_group_id,
                    thread_id,
                    name=topic_title(
                        passport_name=cs.passport_name,
                        girl_name=girl_name,
                        manager=manager,
                    ),
                )
            except TelegramBadRequest as exc:
                # Both server spellings, the lab-rename precedent: a re-title
                # that changes nothing is the normal freshly-created-topic path
                # and stays quiet. Any OTHER bad request is a real failure and
                # must reach the error topic, not vanish here.
                low = exc.message.lower()
                if "not modified" in low or "not_modified" in low:
                    logger.debug("doctor_topic_retitle_noop", case_id=case.id)
                else:
                    logger.error(
                        "doctor_topic_retitle_failed",
                        case_id=case.id,
                        error=exc.message,
                    )
            except _DEGRADE_ERRORS as exc:
                logger.error(
                    "doctor_topic_retitle_failed", case_id=case.id, error=str(exc)
                )
            # F2-27: consult the resume memory — a retried dispatch re-posts
            # ONLY the steps that never landed (the 2000-message night).
            if pending.topic_card_mid is not None and pending.thread_id == thread_id:
                topic_card_mid = pending.topic_card_mid
                logger.info(
                    "doctor_surface_resumed",
                    case_id=case.id,
                    send_id=cs.send_id,
                    step="anchor",
                )
            else:
                topic_card_mid = await self._post_anchor(
                    case.id, cfg, thread_id, header, status=status, reply=topic_reply
                )
                pending = pending.model_copy(
                    update={"thread_id": thread_id, "topic_card_mid": topic_card_mid}
                )
                await self._remember_pending(case.id, cs.send_id, pending)
            logger.info("doctor_topic_opened_completed", case_id=case.id)
        if pending.board_mid is not None:
            board_mid = pending.board_mid
            logger.info(
                "doctor_surface_resumed",
                case_id=case.id,
                send_id=cs.send_id,
                step="board",
            )
        else:
            board_mid = await self._post_board_card(
                case.id, cfg, header, thread_id, status=status, reply=board_reply
            )
            pending = pending.model_copy(update={"board_mid": board_mid})
            await self._remember_pending(case.id, cs.send_id, pending)
        return CaseSurface(
            board_mid=board_mid, thread_id=thread_id, topic_card_mid=topic_card_mid
        )

    async def _remember_pending(
        self, case_id: int, send_id: int, pending: PendingSurface
    ) -> None:
        """Persist the just-posted surface step (F2-27 resume memory)."""

        def mutate(s: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
            merged = {**s.pending_surfaces, str(send_id): pending}
            return s.model_copy(update={"pending_surfaces": merged})

        await self._case_repo.apply_to_snapshot(case_id, mutate)

    async def open_question_surface(
        self,
        *,
        case: DoctorCase,
        cfg: DoctorGroupConfig,
        program: LabLinkProgram,
        girl_name: str,
        manager: str | None,
        passport_file_id: str | None,
    ) -> int:
        """f9 §4.3 scene 1: birth the girl's topic from a QUESTION, before any
        workup. ❓ title, a pinned first-stage card (photo when the system holds
        her passport, text otherwise) with no buttons, and EXACTLY ONE board
        card carrying only the 📂 jump button. Returns the thread id."""
        force_ru()
        snapshot = await self._case_repo.read_snapshot(case.id)
        header = snapshot.header or CaseHeader(
            passport_file_id=passport_file_id,
            program=program,
            girl_name=girl_name,
            passport_name=None,
            manager=manager,
            checklist=[],
        )
        if snapshot.header is None:
            await self._case_repo.apply_to_snapshot(
                case.id, lambda s: s.model_copy(update={"header": header})
            )
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info("doctor_topic_opened_started", case_id=case.id)
            thread_id = await self._topics.ensure_personal_topic(
                group_id=cfg.tg_group_id,
                key=f"case:{case.id}",
                name=topic_title(
                    passport_name=None,
                    girl_name=girl_name,
                    manager=manager,
                    glyphs=_QUESTION_GLYPH,
                ),
                icon_custom_emoji_id=PROGRAM_TOPIC_ICON.get(program),
            )
            ask_date = snapshot.question_ask_date or business_today()
            card_mid = await self._post_question_card(
                cfg, thread_id, header, glyph=_QUESTION_GLYPH, ask_date=ask_date
            )
            await self._sender.pin_chat_message(cfg.tg_group_id, card_mid)
            board_mid = await self._post_question_card(
                cfg,
                GENERAL_THREAD_ID,
                header,
                glyph=_QUESTION_GLYPH,
                ask_date=ask_date,
                kb=question_board_keyboard(
                    case_id=case.id, jump_url=jump_link(cfg.tg_group_id, thread_id)
                ),
            )
            await self._case_repo.set_topic_thread(case.id, thread_id, created_by=0)
            await self._case_repo.apply_to_snapshot(
                case.id,
                lambda s: s.model_copy(
                    update={
                        "question_board_mid": board_mid,
                        "question_card_mid": card_mid,
                        "question_glyph": _QUESTION_GLYPH,
                        # F2-11: freeze the ASK day — a repaint or a rebuild
                        # days later must not re-date her question card.
                        "question_ask_date": ask_date,
                        # Recorded only — no reader consumes this list today;
                        # the post-sweep rebuild re-pins its freshly-posted
                        # cards directly (`_rebuild_rounds`).
                        "pinned_message_ids": [*s.pinned_message_ids, card_mid],
                    }
                ),
            )
            logger.info(
                "doctor_question_surface_opened",
                case_id=case.id,
                thread_id=thread_id,
                card_mid=card_mid,
                board_mid=board_mid,
            )
            logger.info("doctor_topic_opened_completed", case_id=case.id)
        return thread_id

    async def _post_question_card(
        self,
        cfg: DoctorGroupConfig,
        thread_id: int,
        header: CaseHeader,
        *,
        glyph: str,
        ask_date: date | None,
        kb: InlineKeyboardMarkup | None = None,
    ) -> int:
        """The first-stage / board question card: `{glyph} {board_caption}`,
        photo when her passport is on file, plain text otherwise (§0 clar. 4)."""
        msg = await self._post_photo_or_text(
            cfg,
            thread_id,
            header,
            caption=_question_caption(header, glyph, ask_date),
            kb=kb,
        )
        return msg.message_id

    async def _post_photo_or_text(
        self,
        cfg: DoctorGroupConfig,
        thread_id: int,
        header: CaseHeader,
        *,
        caption: str,
        kb: InlineKeyboardMarkup | None,
        reply: ReplyParameters | None = None,
    ) -> Message:
        """Post the passport photo as the card when the header holds one, plain
        text otherwise (f9 §4.3 — a question-born header may hold no photo).
        `post_card_photo` requires a keyboard, so a missing `kb` falls back to
        the empty-buttons sentinel; the text arm passes `kb` straight through
        (aiogram's `reply_markup` already accepts `None`). Shared by
        `_post_question_card` and `_post_anchor`."""
        if header.passport_file_id is not None:
            return await post_card_photo(
                self._sender,
                group_id=cfg.tg_group_id,
                thread_id=thread_id,
                photo=header.passport_file_id,
                caption=caption,
                kb=kb or InlineKeyboardMarkup(inline_keyboard=[]),
                reply_parameters=reply,
            )
        return await self._sender.send_message(
            cfg.tg_group_id,
            message_thread_id=thread_id,
            text=caption,
            parse_mode="HTML",
            reply_markup=kb,
            reply_parameters=reply,
        )

    async def _post_board_card(
        self,
        case_id: int,
        cfg: DoctorGroupConfig,
        header: CaseHeader,
        thread_id: int,
        *,
        status: str,
        reply: ReplyParameters | None = None,
        rnd: CaseRound | None = None,
    ) -> int:
        """Post the General-thread board card. Reads the HEADER (not the
        `CollectedSet`) so the F2-62 recreate path — which holds no collected
        set — can re-post an identical card; the header is that set's persisted
        copy. `rnd=None` = a fresh dispatch, stamped today."""
        jump_url = jump_link(cfg.tg_group_id, thread_id)
        msg = await self._post_photo_or_text(
            cfg,
            GENERAL_THREAD_ID,
            header,
            caption=board_caption(
                program=header.program,
                girl_name=header.girl_name,
                passport_name=header.passport_name,
                dispatch_date=_card_date(rnd),
                status=status,
            ),
            kb=card_keyboard(
                case_id=case_id, place="board", jump_url=jump_url, expanded=False
            ),
            reply=reply,
        )
        logger.info(
            "doctor_board_card_posted", case_id=case_id, message_id=msg.message_id
        )
        return msg.message_id

    async def _post_anchor(
        self,
        case_id: int,
        cfg: DoctorGroupConfig,
        thread_id: int,
        header: CaseHeader,
        *,
        rnd: CaseRound | None = None,
        committed: bool = False,
        status: str,
        reply: ReplyParameters | None = None,
    ) -> int:
        """Post + pin the passport card as the topic anchor. Returns its id.
        The keyboard comes from `ensure_verdict_keyboard` — the ONE derivation
        the tap handlers use too (ф5 G6), so a rebuilt topic of a decided case
        never resurrects the kind buttons. f9 §4.3: a case BORN from a question
        may hold no passport photo, so the anchor has a text arm too.

        The caption's date comes from `rnd` (F2-11): a rebuild after a sweep
        re-posts the card with the day it was DISPATCHED, not the sweep day."""
        caption = board_caption(
            program=header.program,
            girl_name=header.girl_name,
            passport_name=header.passport_name,
            dispatch_date=_card_date(rnd),
            status=status,
        )
        kb = ensure_verdict_keyboard(case_id=case_id, rnd=rnd, committed=committed)
        msg = await self._post_photo_or_text(
            cfg, thread_id, header, caption=caption, kb=kb, reply=reply
        )
        await self._sender.pin_chat_message(cfg.tg_group_id, msg.message_id)
        logger.info(
            "doctor_topic_card_pinned", case_id=case_id, message_id=msg.message_id
        )
        return msg.message_id

    async def ensure_topic(self, case_id: int, *, operator_id: int) -> int:
        """Ensure the personal topic exists (create / rebuild) and return its id.
        A live+known topic is just touched; a swept one is rebuilt 1:1 from the
        snapshot (fresh anchor + re-posted file_refs)."""
        force_ru()
        case = await self._case_repo.get(case_id)
        if case is None:
            msg = f"doctor_case {case_id} not found"
            raise ValueError(msg)
        snapshot = await self._case_repo.read_snapshot(case_id)
        header = snapshot.header
        if header is None:
            msg = f"doctor_case {case_id} has no surface header"
            raise ValueError(msg)
        cfg = self._cfg_for_doctor(case)
        thread_id = await self._topics.ensure_personal_topic(
            group_id=cfg.tg_group_id,
            key=f"case:{case_id}",
            name=topic_title(
                passport_name=header.passport_name,
                girl_name=header.girl_name,
                manager=header.manager,
                # f9 §4.4: a healed question topic is reborn under its TRUE
                # glyph (❓/🟢/🔴/🚫), never the workup 🔵.
                **(
                    {"glyphs": snapshot.question_glyph}
                    if not snapshot.rounds and snapshot.question_glyph
                    else {}
                ),
            ),
            icon_custom_emoji_id=PROGRAM_TOPIC_ICON.get(header.program),
        )
        if case.topic_thread_id == thread_id and not snapshot.rebuild_pending:
            await self._case_repo.touch_activity(case_id)
            logger.info(
                "doctor_topic_opened_completed", case_id=case_id, action="touch"
            )
            return thread_id
        # F2-27: mark + bind BEFORE heavy posting — a mid-crash leaves a
        # case-linked topic (no orphan) and a resumable rebuild.
        await self._case_repo.apply_to_snapshot(
            case_id, lambda s: s.model_copy(update={"rebuild_pending": True})
        )
        await self._case_repo.set_topic_thread(
            case_id, thread_id, created_by=operator_id
        )
        snapshot = await self._case_repo.read_snapshot(case_id)
        await self._rebuild_rounds(case_id, cfg, thread_id, header, snapshot)
        fresh = await self._case_repo.read_snapshot(case_id)
        await self._heal_verdict(
            case_id=case_id,
            cfg=cfg,
            thread_id=thread_id,
            header=header,
            latest=latest_round(fresh),
        )
        await self._case_repo.apply_to_snapshot(
            case_id, lambda s: s.model_copy(update={"rebuild_pending": False})
        )
        logger.info("doctor_topic_opened_completed", case_id=case_id, action="rebuild")
        return thread_id

    async def _rebuild_rounds(
        self,
        case_id: int,
        cfg: DoctorGroupConfig,
        thread_id: int,
        header: CaseHeader,
        snapshot: DoctorCaseSnapshot,
    ) -> None:
        """ф6 §4.8-7: re-post the FULL history — each round's card (reply-chained
        in walk order), its files, and its committed verdict (an ordinary
        message — never pinned, F2-59 §1). Earlier
        rounds pass committed=True so their kind buttons never resurrect; only the
        LATEST round keeps its live keyboard, and only its verdict_message_id is
        recorded on the snapshot (the _heal_verdict belt then no-ops)."""
        if not snapshot.rounds:
            # f9 §4.4: a question-born case has no round to walk — re-post and
            # re-pin its first-stage card so the healed topic is never bodyless.
            mid = await self._post_question_card(
                cfg,
                thread_id,
                header,
                glyph=snapshot.question_glyph or _QUESTION_GLYPH,
                ask_date=snapshot.question_ask_date,
            )
            await self._sender.pin_chat_message(cfg.tg_group_id, mid)
            await self._case_repo.apply_to_snapshot(
                case_id, lambda s: s.model_copy(update={"question_card_mid": mid})
            )
            return
        verdicts = {
            cv.round_no: cv for cv in await self._case_repo.verdicts_committed(case_id)
        }
        latest = latest_round(snapshot)
        prev_topic_mid: int | None = None
        prev_cv: CommittedVerdict | None = None
        for rnd in snapshot.rounds:
            if rnd.rebuilt_in_thread == thread_id:
                # F2-27 resume: this round was already fully re-posted into
                # THIS thread by an earlier, crashed pass — skip it, but keep
                # the reply chain walking from its fresh anchor.
                logger.info(
                    "doctor_topic_rebuild_resumed", case_id=case_id, round_no=rnd.no
                )
                prev_topic_mid = rnd.topic_card_message_id
                prev_cv = verdicts.get(rnd.no)
                continue
            is_latest = latest is not None and rnd.no == latest.no
            committed = (
                await self._case_repo.has_verdict_committed(case_id, rnd.no)
                if is_latest
                else True
            )
            # F2-60 §6: each re-posted card states the state it is IN — its own
            # verdict once decided, otherwise (a re-take round) the verdict that
            # sent her back. Never «🔵 ждёт» on a round already decided.
            own_cv = verdicts.get(rnd.no)
            status = _status_of(
                own_cv
                if own_cv is not None
                else (prev_cv if rnd.kind == RoundKind.SECONDARY else None)
            )
            topic_mid = await self._post_anchor(
                case_id,
                cfg,
                thread_id,
                header,
                rnd=rnd,
                committed=committed,
                status=status,
                reply=_reply_to(prev_topic_mid),
            )
            for ref in rnd.file_refs:
                # f8b row 16 writer 2: rebuilds re-write the deliveries map —
                # the re-posted copy is what a future reply will quote.
                mid = await self._resend_file(cfg, thread_id, ref)
                await record_delivered_ref(
                    self._delivered,
                    chat_id=cfg.tg_group_id,
                    message_id=mid,
                    thread_id=thread_id,
                    kind=DeliveredKind.FILE,
                    ref=_file_delivered_ref(case_id, rnd.no, ref),
                    case_id=case_id,
                )
            if own_cv is not None and own_cv.text:
                # An empty text = a QUIET verdict (`commit_verdict_quiet`) —
                # it never had a record message, so a rebuild posts nothing.
                await self._repost_round_verdict(
                    case_id, cfg, thread_id, own_cv, is_latest=is_latest
                )

            # Stamp AFTER the round's posts — the resume skips exactly the
            # fully re-posted rounds; the fresh anchor id joins the snapshot.
            def _stamp(
                s: DoctorCaseSnapshot, no: int = rnd.no, mid: int = topic_mid
            ) -> DoctorCaseSnapshot:
                rounds = [
                    r.model_copy(
                        update={
                            "rebuilt_in_thread": thread_id,
                            "topic_card_message_id": mid,
                        }
                    )
                    if r.no == no
                    else r
                    for r in s.rounds
                ]
                return s.model_copy(update={"rounds": rounds})

            await self._case_repo.apply_to_snapshot(case_id, _stamp)
            prev_topic_mid = topic_mid
            prev_cv = own_cv

    async def _repost_round_verdict(
        self,
        case_id: int,
        cfg: DoctorGroupConfig,
        thread_id: int,
        cv: CommittedVerdict,
        *,
        is_latest: bool,
    ) -> None:
        """Re-post one round's committed verdict (rebuild). Only the latest
        round's message id is recorded on the snapshot. NOT pinned — fix-4
        F2-59 §1; the rebuild re-pins the CARDS, never the verdicts."""
        posted = await self._sender.send_message(
            cfg.tg_group_id,
            message_thread_id=thread_id,
            text=md_to_telegram_html(cv.text),
            parse_mode="HTML",
        )
        if is_latest:

            def _record(snap: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
                rounds = list(snap.rounds)
                rounds[-1] = rounds[-1].model_copy(
                    update={"verdict_message_id": posted.message_id}
                )
                return snap.model_copy(update={"rounds": rounds})

            await self._case_repo.apply_to_snapshot(case_id, _record)

    async def _heal_verdict(
        self,
        *,
        case_id: int,
        cfg: DoctorGroupConfig,
        thread_id: int,
        header: CaseHeader,
        latest: CaseRound | None,
    ) -> None:
        """G10's heal: a decided case whose verdict never reached the topic (a
        crash between the event and the post, or a sweep that deleted it) gets
        the verdict re-posted from the latest VERDICT_COMMITTED event — the
        doctor-side mirror of the committed truth.

        A QUIET verdict (the no-button flow — `commit_verdict_quiet` stores
        text="") never had a record message, so there is nothing to heal: the
        empty text IS the marker, and re-posting it would resurrect the formal
        record the flow deliberately dropped."""
        if latest is None or latest.verdict_message_id is not None:
            return
        cv = await self._case_repo.latest_verdict_committed(case_id)
        if cv is None or cv.round_no != latest.no or not cv.text:
            return
        posted = await self._sender.send_message(
            cfg.tg_group_id,
            message_thread_id=thread_id,
            text=md_to_telegram_html(cv.text),
            parse_mode="HTML",
        )
        # fix-4 F2-59 §1: healed or not, a verdict is never pinned.
        try:
            await self._repaint_decided(
                case_id=case_id,
                cfg=cfg,
                thread_id=thread_id,
                header=header,
                rnd=latest,
                status=_status_of(cv),
                glyphs=cv.glyphs,
            )
        except _DEGRADE_ERRORS as exc:
            # Same trap as in `commit_verdict_surface`, and worse here: the
            # verdict has ALREADY been re-posted above. If a transient repaint
            # error escaped, `verdict_message_id` below would never be recorded —
            # so the next rebuild would re-post the verdict AGAIN, and the next,
            # stacking a duplicate into the topic on every sweep.
            logger.error(
                "doctor_verdict_repaint_failed", case_id=case_id, error=str(exc)
            )

        def _record(snap: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
            rounds = list(snap.rounds)
            rounds[-1] = rounds[-1].model_copy(
                update={"verdict_message_id": posted.message_id}
            )
            return snap.model_copy(update={"rounds": rounds})

        await self._case_repo.apply_to_snapshot(case_id, _record)
        logger.info(
            "doctor_verdict_reposted_on_rebuild",
            case_id=case_id,
            round_no=cv.round_no,
            message_id=posted.message_id,
        )

    async def commit_verdict_quiet(
        self,
        *,
        case_id: int,
        verdict: RecordedVerdict,
        actor_id: int,
    ) -> None:
        """The no-button verdict surface (2026-08-17): the doctor pronounced in
        plain words and the brain recorded at once — the brain's own short human
        reply is the only text the room sees, so this commits the SURFACE state
        with no record message: repaint both cards, retitle the topic with the
        verdict glyphs, append the VERDICT_COMMITTED event with text="" (the
        empty text tells every rebuild there is no record message to heal).

        Re-pronouncing is the undo: a later call repaints and appends a fresh
        event — the latest event is the truth every reader takes."""
        force_ru()
        case = await self._case_repo.get(case_id)
        if case is None:
            msg = f"doctor_case {case_id} not found"
            raise ValueError(msg)
        snapshot = await self._case_repo.read_snapshot(case_id)
        latest = latest_round(snapshot)
        if latest is None:
            msg = f"doctor_case {case_id} has no round to decide"
            raise ValueError(msg)
        cfg = self._cfg_for_doctor(case)
        header = snapshot.header
        thread_id = case.topic_thread_id or 0
        kind = verdict.kind
        tail = verdict_tail(
            kind, has_plan=verdict.has_treatment or verdict.has_analyses
        )
        glyphs = verdict_glyphs(
            kind,
            has_treatment=verdict.has_treatment,
            has_analyses=verdict.has_analyses,
        )
        if header is not None:
            try:
                await self._repaint_decided(
                    case_id=case_id,
                    cfg=cfg,
                    thread_id=thread_id,
                    header=header,
                    rnd=latest,
                    status=doctor_status_line(
                        kind, has_treatment=verdict.has_treatment
                    ),
                    glyphs=glyphs,
                )
            except _DEGRADE_ERRORS as exc:
                # Surface degrades; the event below still lands (the
                # commit_verdict_surface precedent — a repaint blip must not
                # cost the verdict).
                logger.error(
                    "doctor_verdict_repaint_failed", case_id=case_id, error=str(exc)
                )
        await self._case_repo.insert_event(
            case_id,
            DoctorCaseEventType.VERDICT_COMMITTED,
            {
                "round_no": latest.no,
                "kind": kind,
                "text": "",  # quiet: no record message exists, none is healed
                "tail": tail,
                "glyphs": glyphs,
                "has_treatment": verdict.has_treatment,
                "has_analyses": verdict.has_analyses,
            },
            actor_id,
        )
        logger.info(
            "doctor_verdict_surface_committed",
            case_id=case_id,
            round_no=latest.no,
            kind=kind,
            quiet=True,
        )

    async def commit_verdict_surface(
        self,
        *,
        case_id: int,
        thread_id: int,
        verdict: RecordedVerdict,
        actor_id: int,
        evidence: Sequence[FilePair] = (),
    ) -> None:
        """Everything the doctor SEES after ✅ (§4.8) — the verdict event is
        already committed, so nothing here may undo it.

        Order is fixed (the verdict record is its own NEW post — an ordinary
        topic message, never pinned since fix-4 F2-59 §1 — independent of the
        confirm screen, which stays, keyboard-stripped at the press, F2-53 §8):
        (1) post the verdict record into the topic, (2) repaint both captions'
        tails and the topic title, (3) record the message on the snapshot,
        (4) append the VERDICT_COMMITTED case event (the rebuild's truth).

        Step 2 is pure surface: a failure logs and the chain continues (a
        doctor who pronounced must not see his verdict "fail" over a repaint).
        Steps 3–4 propagate — losing them would blind the heal path.
        """
        force_ru()
        kind = verdict.kind
        verdict_text = verdict.text
        has_treatment = verdict.has_treatment
        has_analyses = verdict.has_analyses
        case = await self._case_repo.get(case_id)
        if case is None:
            msg = f"doctor_case {case_id} not found"
            raise ValueError(msg)
        snapshot = await self._case_repo.read_snapshot(case_id)
        latest = latest_round(snapshot)
        if latest is None:
            msg = f"doctor_case {case_id} has no round to decide"
            raise ValueError(msg)
        cfg = self._cfg_for_doctor(case)
        header = snapshot.header

        posted = await self._sender.send_message(
            cfg.tg_group_id,
            message_thread_id=thread_id,
            text=md_to_telegram_html(verdict_text),
            parse_mode="HTML",
        )
        verdict_mid = posted.message_id
        logger.info(
            "doctor_verdict_record_posted",
            case_id=case_id,
            message_id=verdict_mid,
        )

        # fix-4 F2-59 §1: the verdict is NEVER pinned. Only the girl's card
        # stays pinned in her topic; verdicts are ordinary dialogue messages.

        # f8b §4.9: the verdict record keeps its evidence album adjacent. The
        # record is already posted, so an album failure degrades LOUD (evidence
        # adjacency, not the record itself). The album ids are NOT tracked (a
        # verdict record is permanent — C7).
        if evidence:
            try:
                await post_file_albums(
                    self._sender, cfg.tg_group_id, thread_id, evidence
                )
            except _DEGRADE_ERRORS as exc:
                logger.error(
                    "doctor_verdict_album_failed",
                    case_id=case_id,
                    message_id=verdict_mid,
                    error=str(exc),
                )

        tail = verdict_tail(kind, has_plan=has_treatment or has_analyses)
        glyphs = verdict_glyphs(
            kind, has_treatment=has_treatment, has_analyses=has_analyses
        )
        if header is not None:
            try:
                await self._repaint_decided(
                    case_id=case_id,
                    cfg=cfg,
                    thread_id=thread_id,
                    header=header,
                    rnd=latest,
                    # The status is PASSED, never re-read: the VERDICT_COMMITTED
                    # event is written after this repaint, so a lookup here would
                    # paint the PREVIOUS verdict onto the card.
                    status=doctor_status_line(kind, has_treatment=has_treatment),
                    glyphs=glyphs,
                )
            except _DEGRADE_ERRORS as exc:
                # Step 4 is SURFACE — it must degrade like steps 2-3, or it takes
                # steps 5-6 down with it. The caption edits inside run through
                # `card_ops._EDIT_ERRORS`, which deliberately does NOT swallow
                # transients (its narrowness is the fire-and-forget contract —
                # error-handling.md §5), so a network blip propagated all the way
                # out of `commit_verdict_surface` and the VERDICT_COMMITTED event
                # was never written: `has_verdict_committed` stayed False forever
                # and `_heal_verdict` — which keys on exactly that row — could
                # never repair it. The verdict was posted and pinned, and yet
                # invisible to every rebuild. Degrade here; the event still lands.
                logger.error(
                    "doctor_verdict_repaint_failed", case_id=case_id, error=str(exc)
                )

        def _record(snap: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
            rounds = list(snap.rounds)
            rounds[-1] = rounds[-1].model_copy(
                update={"verdict_message_id": verdict_mid}
            )
            # fix-4 F2-59 §1: `pinned_message_ids` is the PIN ledger, and the
            # verdict is no longer pinned — an unpinned id recorded there would
            # mislead every later reader of that list.
            return snap.model_copy(update={"rounds": rounds})

        await self._case_repo.apply_to_snapshot(case_id, _record)
        await self._case_repo.insert_event(
            case_id,
            DoctorCaseEventType.VERDICT_COMMITTED,
            {
                "round_no": latest.no,
                "kind": kind,
                "text": verdict_text,
                # Kept as the event's own history: since fix-4 the CARD status
                # comes from `doctor_status_line`, not from this tail.
                "tail": tail,
                "glyphs": glyphs,
                # fix-4 F2-60: the card status line reads these back instead of
                # sniffing `glyphs` (database.md §20 — adding a key is safe).
                "has_treatment": has_treatment,
                "has_analyses": has_analyses,
            },
            actor_id,
        )
        logger.info(
            "doctor_verdict_surface_committed",
            case_id=case_id,
            round_no=latest.no,
            kind=kind,
            message_id=verdict_mid,
        )

    async def commit_question_ruling_surface(
        self, *, case_id: int, allow: bool
    ) -> None:
        """f9 §4.6 steps 3-4 (on ✅, under the topic lock; the event is already
        committed): repaint the question surfaces ❓→🟢/🔴 (question-stage cases
        only), then clear `pending_question` + touch — so the 12h sweep clock
        restarts from the answer (item 16).

        The repaints DEGRADE (a stale card must never undo a recorded ruling);
        the clear PROPAGATES — losing it would hold the topic forever."""
        force_ru()
        glyph = "🟢" if allow else "🔴"
        case = await self._case_repo.get(case_id)
        if case is not None:
            snapshot = await self._case_repo.read_snapshot(case_id)
            if not snapshot.rounds and snapshot.header is not None:
                await self.repaint_question_stage(case_id, glyph=glyph)
            # Scene 2 (she already has rounds): NO repaint — the title shows
            # her workup stage, not the question (item 14 / §4.9 mirror).
        await self._case_repo.set_pending_question(case_id, value=False)

    async def repaint_question_stage(self, case_id: int, *, glyph: str) -> None:
        """Flip the question-stage glyph on both cards and the topic title
        (f9 §4.6-3 / §4.9). Each target degrades on its own — a failed repaint
        is logged to the error topic, never raised."""
        force_ru()
        snapshot = await self._case_repo.read_snapshot(case_id)
        header = snapshot.header
        case = await self._case_repo.get(case_id)
        if header is None or case is None:
            return
        cfg = self._cfg_for_doctor(case)
        caption = _question_caption(header, glyph, snapshot.question_ask_date)
        thread_id = case.topic_thread_id
        jump_url = jump_link(cfg.tg_group_id, thread_id) if thread_id else None
        targets: tuple[tuple[str, int | None, InlineKeyboardMarkup | None], ...] = (
            ("topic_card", snapshot.question_card_mid, None),
            (
                "board_card",
                snapshot.question_board_mid,
                question_board_keyboard(case_id=case_id, jump_url=jump_url),
            ),
        )
        for target, mid, kb in targets:
            if mid is None:
                continue
            try:
                if header.passport_file_id is not None:
                    await self._sender.edit_message_caption(
                        cfg.tg_group_id,
                        mid,
                        caption,
                        parse_mode="HTML",
                        reply_markup=kb,
                    )
                else:
                    await self._sender.edit_message_text(
                        cfg.tg_group_id,
                        mid,
                        caption,
                        parse_mode="HTML",
                        reply_markup=kb,
                    )
            except _DEGRADE_ERRORS as exc:
                logger.error(
                    "question_ruling_repaint_failed",
                    case_id=case_id,
                    target=target,
                    error=str(exc),
                )
        if thread_id is not None:
            try:
                await self._sender.edit_forum_topic(
                    cfg.tg_group_id,
                    thread_id,
                    name=topic_title(
                        passport_name=header.passport_name,
                        girl_name=header.girl_name,
                        manager=header.manager,
                        glyphs=glyph,
                    ),
                )
            except _DEGRADE_ERRORS as exc:
                logger.error(
                    "question_ruling_repaint_failed",
                    case_id=case_id,
                    target="title",
                    error=str(exc),
                )
        await self._case_repo.apply_to_snapshot(
            case_id, lambda s: s.model_copy(update={"question_glyph": glyph})
        )

    async def _repaint_decided(
        self,
        *,
        case_id: int,
        cfg: DoctorGroupConfig,
        thread_id: int,
        header: CaseHeader,
        rnd: CaseRound,
        status: str,
        glyphs: str,
    ) -> None:
        """Recompose both captions from the current state + re-title the topic.

        F2-60 §6: a redraw builds the card WHOLE (header + status + checklist) —
        the live 20:08 bug was one site composing a caption its own way and
        dropping the verdict. `status` is the caller's, because the only two
        callers hold a verdict the event log does not carry yet (a fresh commit)
        or carries under an older round. Pure surface — every failure degrades
        (card_ops already suppresses stale-card edits)."""
        caption = board_caption(
            program=header.program,
            girl_name=header.girl_name,
            passport_name=header.passport_name,
            dispatch_date=_card_date(rnd),
            status=status,
        )
        decided_kb = ensure_verdict_keyboard(case_id=case_id, rnd=rnd, committed=True)
        topic_ok = rnd.topic_card_message_id is not None and await edit_card_caption(
            self._sender,
            cfg.tg_group_id,
            rnd.topic_card_message_id,
            caption,
            decided_kb,
        )
        board_ok = rnd.board_card_message_id is not None and await edit_card_caption(
            self._sender,
            cfg.tg_group_id,
            rnd.board_card_message_id,
            caption,
            card_keyboard(
                case_id=case_id,
                place="board",
                jump_url=jump_link(cfg.tg_group_id, thread_id),
                expanded=False,
            ),
        )
        # F2-62: a twin that could not be edited is LOST (the topic was rebuilt,
        # the binding is stale, the message was deleted). Never silent: page the
        # error topic and re-post it, so the two copies converge without a
        # manual UPDATE. `rnd` still points at the old id — the fresh one is
        # persisted right after the post.
        # Each recreate is guarded on its OWN: `_recreate_copy` ends with a DB
        # rebind, and an asyncpg error there is NOT in the caller's Telegram-only
        # `_DEGRADE_ERRORS` — unguarded it would blow through
        # `commit_verdict_surface` and take the VERDICT_COMMITTED write down
        # with it (the exact rebuild-duplicates bug that net exists to stop).
        # A failed recreate must also never skip the SIBLING recreate or the
        # retitle below; the next repaint retries and pages again.
        copies: tuple[tuple[Literal["topic", "board"], bool], ...] = (
            ("topic", not topic_ok),
            ("board", not board_ok),
        )
        for copy, lost in copies:
            if not lost:
                continue
            try:
                await self._recreate_copy(
                    case_id=case_id,
                    cfg=cfg,
                    thread_id=thread_id,
                    header=header,
                    rnd=rnd,
                    status=status,
                    copy=copy,
                )
            except (
                *_DEGRADE_ERRORS,
                asyncpg.PostgresError,
                asyncpg.InterfaceError,
            ):
                logger.exception(
                    "doctor_card_copy_recreate_failed", case_id=case_id, copy=copy
                )
        # Live 2026-08-17: a SINGLE rename can report ok while every client
        # keeps showing the stale 🔵 title, and a repeat of the same name only
        # answers TOPIC_NOT_MODIFIED — no real update ever reaches the clients.
        # What provably pushed the fresh title live was a PAIR of renames
        # (a guaranteed-different intermediate, then the target), so the
        # verdict retitle is that forced two-step. TOPIC_NOT_MODIFIED on
        # either leg is a no-op, not a failure.
        try:
            for i, name_glyphs in enumerate(("", glyphs)):
                if i:
                    # Proven live (2026-08-18, twice): back-to-back renames
                    # reach the server but clients never repaint the title —
                    # only a pair with a real gap between the legs pushes the
                    # fresh name to every open client. Off-handler path, so
                    # the wait costs nobody an interaction.
                    await asyncio.sleep(_RETITLE_PUSH_GAP_S)
                name = topic_title(
                    passport_name=header.passport_name,
                    girl_name=header.girl_name,
                    manager=header.manager,
                    glyphs=name_glyphs,
                ).strip()
                try:
                    await self._sender.edit_forum_topic(
                        cfg.tg_group_id, thread_id, name=name
                    )
                except TelegramBadRequest as exc:
                    if "TOPIC_NOT_MODIFIED" not in str(exc):
                        raise
            logger.info(
                "doctor_topic_retitled",
                case_id=case_id,
                thread_id=thread_id,
                glyphs=glyphs,
            )
        except _DEGRADE_ERRORS as exc:
            # ERROR, not WARNING (error-handling.md §3): nothing re-titles the
            # topic later, so a failure here leaves it on 🔵 «waiting» forever —
            # a developer who cannot see it in the error topic cannot fix it.
            logger.error("doctor_topic_retitle_failed", case_id=case_id, error=str(exc))

    async def _recreate_copy(
        self,
        *,
        case_id: int,
        cfg: DoctorGroupConfig,
        thread_id: int,
        header: CaseHeader,
        rnd: CaseRound,
        status: str,
        copy: Literal["topic", "board"],
    ) -> None:
        """F2-62: re-post a twin card that no longer exists, and rebind it.

        No new posting logic — it calls the SAME helpers a first dispatch does,
        so the recreated card is identical to the original (the topic copy is
        re-pinned by `_post_anchor`). The fresh id replaces the dead one on the
        round, or the next repaint would lose the twin again."""
        logger.error(
            "doctor_card_copy_lost",
            case_id=case_id,
            copy=copy,
            round_no=rnd.no,
            message_id=(
                rnd.topic_card_message_id
                if copy == "topic"
                else rnd.board_card_message_id
            ),
        )
        if copy == "topic":
            mid = await self._post_anchor(
                case_id, cfg, thread_id, header, rnd=rnd, committed=True, status=status
            )
            field = "topic_card_message_id"
        else:
            mid = await self._post_board_card(
                case_id, cfg, header, thread_id, status=status, rnd=rnd
            )
            field = "board_card_message_id"

        def _rebind(snap: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
            rounds = [
                r.model_copy(update={field: mid}) if r.no == rnd.no else r
                for r in snap.rounds
            ]
            return snap.model_copy(update={"rounds": rounds})

        await self._case_repo.apply_to_snapshot(case_id, _rebind)
        logger.info(
            "doctor_card_copy_recreated", case_id=case_id, copy=copy, message_id=mid
        )

    async def post_to_topic(
        self,
        *,
        cfg: DoctorGroupConfig,
        case_id: int,
        thread_id: int,
        items: tuple[DeliveryItem, ...],
        caption: str,
    ) -> list[PostedFile]:
        """THE post choke point (parent design §5.5: every delivery message goes
        through ONE album/caption seam so the deliveries map can never miss a
        sender). Transport by shape; F-Z4a self-heal on
        a gone thread (rebuild + retry ONCE, a second thread-gone propagates)."""
        force_ru()
        try:
            return await self._post_items(cfg, thread_id, items, caption)
        except TelegramBadRequest as exc:
            if not is_thread_gone(exc):
                raise
            logger.warning(
                "doctor_topic_thread_gone", case_id=case_id, thread_id=thread_id
            )
            await self._case_repo.mark_topic_swept(case_id)
            await self._topics.forget_thread(
                group_id=cfg.tg_group_id, key=f"case:{case_id}"
            )
            new_thread = await self.ensure_topic(case_id, operator_id=0)
            return await self._post_items(cfg, new_thread, items, caption)

    async def _post_items(
        self,
        cfg: DoctorGroupConfig,
        thread_id: int,
        items: tuple[DeliveryItem, ...],
        caption: str,
    ) -> list[PostedFile]:
        if not items:
            await self._sender.send_message(
                cfg.tg_group_id,
                message_thread_id=thread_id,
                text=caption,
                parse_mode="HTML",
            )
            return []
        # fix-4 F2-55-доп-2 + §2.5. Two rules, both about WHERE the summary goes:
        #  1. it rides the LAST batch («Пачка №3 (последняя) — альбом, СВОДКА
        #     снизу»), so the doctor reads it after seeing the files — until
        #     fix-4 it hung on the FIRST chunk, mid-pack;
        #  2. over the media-caption cap the batches ship BARE and the text
        #     follows as its own message. Never truncated (clarify #12): a cut
        #     medical summary can drop the one deviation line that mattered.
        fits = _caption_fits(caption)
        carried = caption if fits else ""
        chunks = list(batched(items, _ALBUM_MAX, strict=False))  # short last is normal
        posted: list[PostedFile] = []
        for i, chunk in enumerate(chunks):
            chunk_caption = carried if i == len(chunks) - 1 else ""
            if len(chunk) == 1:
                posted.append(
                    await self._post_single(cfg, thread_id, chunk[0], chunk_caption)
                )
            else:
                posted.extend(
                    await self._post_album(cfg, thread_id, chunk, chunk_caption)
                )
        if caption and not fits:
            logger.info(
                "doctor_delivery_caption_overflow",
                thread_id=thread_id,
                chars=_utf16_len(caption),
            )
            await self._sender.send_message(
                cfg.tg_group_id,
                message_thread_id=thread_id,
                text=caption,
                parse_mode="HTML",
            )
        return posted

    async def _post_album(
        self,
        cfg: DoctorGroupConfig,
        thread_id: int,
        chunk: tuple[DeliveryItem, ...],
        caption: str,
    ) -> list[PostedFile]:
        # Owner 2026-08-17 (the silent pack): each item wears ITS OWN «⚠️ +
        # fact» caption, visible right under its file in the feed. A message-
        # level caption (the supplement path) still rides the LAST item — F2-55
        # proved Telegram renders that under the whole pack.
        last = len(chunk) - 1
        media = [
            _album_media(
                it, it.caption or (caption if (caption and i == last) else None)
            )
            for i, it in enumerate(chunk)
        ]
        msgs = await self._sender.send_media_group(
            cfg.tg_group_id, media, message_thread_id=thread_id
        )
        return [
            PostedFile(
                file_id=_posted_file_id(it, m),
                kind=it.kind,
                caption=it.caption or (caption if i == last else ""),
                message_id=m.message_id,
            )
            for i, (it, m) in enumerate(zip(chunk, msgs, strict=True))
        ]

    async def _send_by_kind(
        self,
        cfg: DoctorGroupConfig,
        thread_id: int,
        *,
        kind: FileKind,
        file_id: str | FSInputFile,
        caption: str | None,
    ) -> Message:
        """One file out by its kind. Anything that is not a photo or a video goes
        as a document (a PDF blank is the common case).

        The dispatch itself lives in `libs.telegram.file_send` (fix-3 §4.4) — the
        ONE table every surface shares; this wrapper only binds the group config.
        """
        return await send_file(
            self._sender,
            cfg.tg_group_id,
            file_id,
            kind,
            thread_id=thread_id,
            opts=SendOpts(caption=caption, parse_mode="HTML"),
        )

    async def _post_single(
        self,
        cfg: DoctorGroupConfig,
        thread_id: int,
        item: DeliveryItem,
        caption: str,
    ) -> PostedFile:
        msg = await self._send_by_kind(
            cfg,
            thread_id,
            kind=item.kind,
            # fix-4 F2-55-доп-2: a lone file is renamed too — this site used to
            # ignore `upload_path` entirely and post the raw id.
            file_id=_media_source(item),
            caption=item.caption or caption or None,
        )
        return PostedFile(
            file_id=_posted_file_id(item, msg),
            kind=item.kind,
            caption=item.caption or caption,
            message_id=msg.message_id,
        )

    async def _resend_file(
        self, cfg: DoctorGroupConfig, thread_id: int, ref: FileRefEntry
    ) -> int:
        msg = await self._send_by_kind(
            cfg,
            thread_id,
            kind=ref.kind,
            file_id=ref.file_id,
            caption=ref.caption or None,
        )
        return int(msg.message_id)

    async def record_round(
        self,
        case_id: int,
        *,
        send_id: int,
        round_no: int,
        board_mid: int,
        topic_mid: int,
        posted: list[PostedFile],
        kind: RoundKind = RoundKind.PRIMARY,
        dispatch_date: date | None = None,
    ) -> None:
        """The ONE file_no assignment site (per-case append-only ordinals frozen
        at capture — parent design §5.3): append the round with
        append-only ordinals in posted order + pin id; emit CARD_POSTED.

        This is also the ONE dispatch-date stamping site (F2-11): the day is
        frozen here, and every card caption reads it back instead of asking the
        clock again. `dispatch_date` is defaulted so every existing test call
        site keeps working; the production caller passes it explicitly."""
        stamp = dispatch_date or business_today()

        def mutate(snap: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
            start = next_file_no(snap)
            refs = [
                FileRefEntry(
                    file_no=start + i,
                    file_id=p.file_id,
                    kind=p.kind,
                    caption=p.caption,
                )
                for i, p in enumerate(posted)
            ]
            rounds = [
                *snap.rounds,
                CaseRound(
                    no=round_no,
                    kind=kind,
                    send_id=send_id,
                    board_card_message_id=board_mid,
                    topic_card_message_id=topic_mid,
                    file_refs=refs,
                    dispatch_date=stamp,
                ),
            ]
            # F2-27: the round IS recorded — its resume memory has done its job.
            cleared = {
                k: v for k, v in snap.pending_surfaces.items() if k != str(send_id)
            }
            return snap.model_copy(
                update={
                    "rounds": rounds,
                    "pending_surfaces": cleared,
                    "pinned_message_ids": [*snap.pinned_message_ids, topic_mid],
                }
            )

        await self._case_repo.apply_to_snapshot(case_id, mutate)
        await self._case_repo.insert_event(
            case_id,
            DoctorCaseEventType.CARD_POSTED,
            {"send_id": send_id, "round_no": round_no, "files": len(posted)},
            0,
        )
        # f8b row 16 writer 1: one FILE ref per dispatched round file — the
        # snapshot re-read carries the frozen file_no ordinals just assigned.
        case = await self._case_repo.get(case_id)
        if case is None or not posted:
            return
        fresh = await self._case_repo.read_snapshot(case_id)
        cfg = self._cfg_for_doctor(case)
        refs = fresh.rounds[-1].file_refs
        for ref, p in zip(refs, posted, strict=True):  # same order by construction
            await record_delivered_ref(
                self._delivered,
                chat_id=cfg.tg_group_id,
                message_id=p.message_id,
                thread_id=case.topic_thread_id,
                kind=DeliveredKind.FILE,
                ref=_file_delivered_ref(case_id, round_no, ref),
                case_id=case_id,
            )

    async def refresh_board_keyboard(
        self, case_id: int, *, force_no_topic: bool = False
    ) -> None:
        """Repaint the board card keyboard — the 📂 button flips 🟢↔🔵 as the topic
        is (re)created or swept. `force_no_topic` forces the 🔵 recreate state."""
        case = await self._case_repo.get(case_id)
        if case is None:
            logger.warning("doctor_board_case_missing", case_id=case_id)
            return
        snapshot = await self._case_repo.read_snapshot(case_id)
        latest = latest_round(snapshot)
        if latest is None or latest.board_card_message_id is None:
            logger.warning("doctor_board_card_missing_id", case_id=case_id)
            return
        cfg = self._cfg_for_doctor(case)
        jump_url = (
            None
            if force_no_topic or case.topic_thread_id is None
            else jump_link(cfg.tg_group_id, case.topic_thread_id)
        )
        await edit_card_keyboard(
            self._sender,
            cfg.tg_group_id,
            latest.board_card_message_id,
            card_keyboard(
                case_id=case_id, place="board", jump_url=jump_url, expanded=False
            ),
        )
        logger.info("doctor_board_keyboard_repainted", case_id=case_id)

    async def toggle_list(
        self,
        case_id: int,
        *,
        show: bool,
        cs: CollectedSet | None,
        thread_id: int | None = None,
    ) -> tuple[str, InlineKeyboardMarkup]:
        """Recompute the card caption + keyboard with the checklist toggled.

        `thread_id` = where the tapped card lives: the girl's own topic (ф5 —
        the keyboard must stay the verdict machine, G6) or the General board
        thread (the 📂/📋 board keyboard). None keeps the board behaviour.
        """
        force_ru()
        case = await self._case_repo.get(case_id)
        if case is None:
            msg = f"doctor_case {case_id} not found"
            raise ValueError(msg)
        snapshot = await self._case_repo.read_snapshot(case_id)
        header = snapshot.header
        latest = latest_round(snapshot)
        cfg = self._cfg_for_doctor(case)
        girl_name = header.girl_name if header is not None else ""
        program = header.program if header is not None else ""
        caption = board_caption(
            program=program,
            girl_name=girl_name,
            passport_name=header.passport_name if header is not None else None,
            dispatch_date=_card_date(latest),
            # F2-60 §6: the toggle rebuilds the card WHOLE, verdict included —
            # the live 20:08 bug was this site composing its own caption and
            # silently dropping «🟢 Подходит».
            status=_status_of(await self._case_repo.latest_verdict_committed(case_id)),
            blocks=self._checklist_blocks_for(header, cs) if show else (),
        )
        if thread_id is not None and thread_id == case.topic_thread_id:
            committed = (
                await self._case_repo.has_verdict_committed(case_id, latest.no)
                if latest is not None
                else False
            )
            return (
                caption,
                ensure_verdict_keyboard(
                    case_id=case_id,
                    rnd=latest,
                    committed=committed,
                    expanded=show,
                ),
            )
        jump_url = (
            jump_link(cfg.tg_group_id, case.topic_thread_id)
            if case.topic_thread_id is not None
            else None
        )
        return (
            caption,
            card_keyboard(
                case_id=case_id, place="board", jump_url=jump_url, expanded=show
            ),
        )

    @staticmethod
    def _checklist_blocks_for(
        header: CaseHeader | None, cs: CollectedSet | None
    ) -> tuple[str, ...]:
        """The expanded card's checklist blocks (F2-60 §3).

        The kinds come from the header's persisted entries — the 📋 handler has
        no `CollectedSet` to offer (it passes `cs=None`), and the doctor may not
        import the lab's panel table to recover a kind from a label. A header
        written before fix-4 carries no entries: its labels render as ONE block,
        which is exactly the flat list those cards show today."""
        if cs is not None:
            return checklist_blocks(checklist_entries(cs))
        if header is None:
            return ()
        if header.checklist_entries:
            return checklist_blocks(header.checklist_entries)
        legacy = "\n".join(f"✅ {label}" for label in header.checklist)
        return (legacy,) if legacy else ()

    def _cfg_for_doctor(self, case: DoctorCase) -> DoctorGroupConfig:
        # ф5а §4.9: prefer the group the case was ROUTED under (a doctor may
        # hold duties in two groups); fall back to his first-duty group for
        # legacy NULL rows (backwards-read).
        cfg = (
            self._registry.config_for_db_id(case.group_db_id)
            if case.group_db_id is not None
            else None
        ) or self._registry.config_for_doctor(case.doctor_id)
        if cfg is None:
            msg = f"no active group for doctor {case.doctor_id}"
            raise DoctorNotConfiguredError(msg)
        return cfg
