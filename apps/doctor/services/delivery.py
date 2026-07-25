"""Doctor delivery — the pure composer and the sender service (with the
video fallback rule).

`compose_delivery` turns a `CollectedSet` into an ordered tuple of
`DeliveryMessage`s per the owner-approved rule (§4.6-5 / §4.9): clean files ride
in packs, EVERY file with a finding goes as its own ⚠️ message, the video always
stays in the main УЗИ pack, the анкета pages ride last. Captions are code-composed
from the stored slot data — never invented. The sender (`DoctorDeliveryService`,
the sender service) fills in the rest of this module.
"""

from __future__ import annotations

import dataclasses
import html
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import structlog
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from apps.doctor.features.board.templates import DoctorBoardTemplates
from apps.doctor.services.analysis_categories import CATEGORY_ORDER, category_of
from libs.doctor_link import RoundKindLiteral
from libs.lab_link import CollectedParameter, CollectedSet, CollectedSlot

if TYPE_CHECKING:
    from apps.doctor.config import DoctorGroupConfig
    from apps.doctor.services.board_service import DoctorBoardService, PostedFile
    from libs.storage.blob import BlobStore

logger = structlog.get_logger(__name__)

_ALBUM_MAX = 10  # sendMediaGroup hard limit — the composer splits clean packs ≤10
_CLOUD_UPLOAD_CAP_BYTES = 50 * 1024 * 1024  # Bot API cloud upload cap


@dataclass(frozen=True, slots=True)
class DeliveryItem:
    """One file to deliver into the doctor topic, resolved to kind + storage.

    `upload_path` is set only by the D6 sender for a video re-downloaded from GCS
    that must ride INSIDE a documents album as a fresh upload (a video `file_id`
    inside a documents album is rejected 400 MEDIA_INVALID)."""

    file_id: str
    kind: Literal["photo", "document", "video"]
    size_bytes: int | None
    gs_uri: str | None
    upload_path: str | None = None
    # fix-4 F2-55-доп-2: the panel position this file fills, and the name the
    # doctor will see in his file list. Both are decided HERE, by the composer,
    # from the same `label_ru` the checklist prints — the ledger asks for ONE
    # naming source for checklist, files and summaries.
    label_ru: str = ""
    display_filename: str | None = None


@dataclass(frozen=True, slots=True)
class DeliveryMessage:
    """One outbound message: its files, its HTML caption, video-carry flag."""

    items: tuple[DeliveryItem, ...]
    caption: str
    carries_video: bool = False


_FILE_EXT: dict[str, str] = {"document": ".pdf", "photo": ".jpg", "video": ".mp4"}
_UNSAFE_FILENAME_CHARS = '/\\:*?"<>|'


def panel_filename(
    label_ru: str,
    kind: Literal["photo", "document", "video"],
    *,
    index: int = 1,
    paged: bool = False,
) -> str:
    """The name a delivered file wears in the doctor's topic (F2-55-доп-2).

    ONE naming source: the panel position's `label_ru` — the same string the
    checklist shows — plus an extension by kind (clarify #7). Two suffix forms,
    both the owner's own: the pages of a document slot are «— лист {n}»
    (clarify #8), while a second file of an ordinary slot is « ({n})»
    (clarify #9), because filenames must stay unique inside one album.

    The extension follows the file's TRUE kind, decided before the sender may
    convert a photo into a document for album transport — a JPEG named `.pdf`
    would open wrong on the doctor's phone."""
    safe = "".join(" " if c in _UNSAFE_FILENAME_CHARS else c for c in label_ru)
    stem = " ".join(safe.split())
    if paged:
        stem = f"{stem} — лист {index}"
    elif index > 1:
        stem = f"{stem} ({index})"
    return f"{stem}{_FILE_EXT[kind]}"


def _items(slot: CollectedSlot) -> list[DeliveryItem]:
    return [
        DeliveryItem(
            file_id=f.file_id,
            kind=f.file_kind,
            size_bytes=f.size_bytes,
            gs_uri=f.gs_uri,
            label_ru=slot.label_ru,
            display_filename=panel_filename(
                slot.label_ru, f.file_kind, index=i, paged=slot.is_document
            ),
        )
        for i, f in enumerate(slot.files, start=1)
    ]


def _key_numbers(slots: list[CollectedSlot]) -> str:
    """The always-visible УЗИ key numbers (эндометрий + фолликулы) as one line."""
    endo: str | None = None
    follicles: list[str] = []
    for slot in slots:
        for p in slot.parameters:
            name = p.name.lower()
            if "эндометрий" in name and endo is None:
                endo = f"Эндометрий {p.value} {p.unit}".strip()
            elif "фолликул" in name:
                follicles.append(p.value)
    parts: list[str] = []
    if endo is not None:
        parts.append(endo)
    if follicles:
        parts.append("Фолликулы: " + " / ".join(follicles))
    return ". ".join(parts) + "." if parts else ""


def _has_endometrium(slots: list[CollectedSlot]) -> bool:
    return any(
        "эндометрий" in p.name.lower() for slot in slots for p in slot.parameters
    )


def _main_uzi_message(
    ultrasound_slots: list[CollectedSlot],
) -> DeliveryMessage | None:
    """The main УЗИ pack: every video + every CLEAN бланк, one caption."""
    clean = [s for s in ultrasound_slots if not s.has_finding]
    video_items = [
        it for s in ultrasound_slots for it in _items(s) if it.kind == "video"
    ]
    clean_blank_items = [it for s in clean for it in _items(s) if it.kind != "video"]
    any_blank = any(it.kind != "video" for s in ultrasound_slots for it in _items(s))
    items = tuple(video_items + clean_blank_items)
    if not items:
        return None
    if not video_items:
        # F2-56 delivery half — a BELT, not a gate (clarify #10). fix-3's intake
        # gate makes «собрано» impossible without the УЗИ video and
        # `collected_set()` returns only filled slots, so this pack is
        # unreachable by construction. If it ever appears, the gate regressed:
        # page it instead of shipping an incomplete ultrasound to the doctor.
        # NEVER a raise — an unreachable state must not kill a live dispatch.
        logger.error(
            "doctor_delivery_missing_video",
            slot_ids=[s.slot_id for s in ultrasound_slots],
        )
    lines: list[str] = []
    labels = ", ".join(s.label_ru for s in clean)
    head = f"<b>{DoctorBoardTemplates.uzi_header()}</b>"
    if labels:
        head += f" {labels} — без отклонений."
    lines.append(head)
    key = _key_numbers(clean)
    if key:
        lines.append(key)
    if video_items and not any_blank:
        lines.append(DoctorBoardTemplates.no_uzi_conclusion_warn())
    expects_endo = any(s.slot_id.startswith("us_pelvis") for s in clean)
    if expects_endo and not _has_endometrium(clean):
        lines.append(DoctorBoardTemplates.no_endometrium_warn())
    return DeliveryMessage(
        items=items, caption="\n".join(lines), carries_video=bool(video_items)
    )


def _finding_uzi_message(slot: CollectedSlot) -> DeliveryMessage:
    """A finding бланк as its OWN ⚠️ message — the video never travels here."""
    lines = [f"<b>{slot.label_ru}:</b>"]
    if slot.conclusion:
        lines.append(f"⚠️ {slot.conclusion}")
    key = _key_numbers([slot])
    if key:
        lines.append(key)
    if slot.recommendation:
        lines.append(
            f"{DoctorBoardTemplates.recommended_prefix()} {slot.recommendation}"
        )
    blank_items = tuple(it for it in _items(slot) if it.kind != "video")
    return DeliveryMessage(items=blank_items, caption="\n".join(lines))


def _deviation_line(param: CollectedParameter) -> str:
    """«⚠️ <b>Глюкоза: 14.9 ммоль/л</b> — норма 3.9–5.6» — value and unit bold,
    the reference AS PRINTED on the form after it. Every field is free text from
    the reader, so each is escaped at this boundary."""
    unit = f" {html.escape(param.unit)}" if param.unit else ""
    head = f"⚠️ <b>{html.escape(param.name)}: {html.escape(param.value)}{unit}</b>"
    if not param.reference:
        return head
    ref = html.escape(param.reference)
    return f"{head} — {DoctorBoardTemplates.norm_prefix()} {ref}"


def _analyses_message(slots: list[CollectedSlot]) -> DeliveryMessage | None:
    """ONE message for every analysis of the round (F2-55-доп-2).

    Replaces the old shape — a caption on the FIRST clean pack plus a separate
    message per deviating analysis («типо реплай зачем?», the owner). Now: all
    files ride together (the post seam batches them into albums of ten and hangs
    this caption under the LAST one), deviations lead, and the rest is grouped
    under medical headings. A deviating analysis is NOT repeated in its norm
    group — «один анализ — одно место в сводке»."""
    items = [it for s in slots for it in _items(s)]
    if not items:
        return None
    deviations = [p for s in slots for p in s.parameters if p.flag != "normal"]
    verdict = (
        DoctorBoardTemplates.deviations_count(len(deviations))
        if deviations
        else DoctorBoardTemplates.all_in_norm()
    )
    head = (
        f"🩸 <b>{DoctorBoardTemplates.analyses_header()}</b>"
        f" — {DoctorBoardTemplates.positions_count(len(slots))} {verdict}"
    )
    lines = [head, *(_deviation_line(p) for p in deviations)]
    clean = [s for s in slots if all(p.flag == "normal" for p in s.parameters)]
    for category in CATEGORY_ORDER:
        labels = [
            html.escape(s.label_ru) for s in clean if category_of(s.slot_id) is category
        ]
        if labels:
            title = DoctorBoardTemplates.analysis_category(category.value)
            lines.append(f"<b>{title}:</b> {', '.join(labels)}")
    return DeliveryMessage(items=tuple(items), caption="\n".join(lines))


def compose_delivery(
    cs: CollectedSet,
    *,
    supplement: str | None = None,
    round_kind: RoundKindLiteral = "primary",
) -> tuple[DeliveryMessage, ...]:
    """Compose the ordered doctor delivery. Order: 1 main УЗИ pack → 2 finding
    бланки → 3 clean-analysis packs → 4 deviation analyses → 5 анкета pack →
    6 supplement (ф6 doctor-2 «Заключение 1-го врача», text-only). On a secondary
    round the анкета pack is skipped (ф6 T9 §4.9 — the doctor already has it)."""
    ultrasound = [s for s in cs.slots if s.kind == "ultrasound"]
    analyses = [s for s in cs.slots if s.kind == "analysis" and not s.is_document]
    anketa = [s for s in cs.slots if s.is_document]

    messages: list[DeliveryMessage] = []
    main = _main_uzi_message(ultrasound)
    if main is not None:
        messages.append(main)
    messages.extend(_finding_uzi_message(s) for s in ultrasound if s.has_finding)

    analyses_message = _analyses_message(analyses)
    if analyses_message is not None:
        messages.append(analyses_message)

    anketa_items = tuple(it for s in anketa for it in _items(s))
    if anketa_items and round_kind != "secondary":
        messages.append(
            DeliveryMessage(
                items=anketa_items,
                caption=f"<b>{DoctorBoardTemplates.anketa_header()}</b>",
            )
        )
    if supplement:
        # ф6 §4.6-9: the doctor-1 conclusion rides last as a text-only message.
        messages.append(DeliveryMessage(items=(), caption=supplement))
    return tuple(messages)


class DoctorDeliveryService:
    """Posts the composed messages, resolving the D6 video decision per message.

    A video `file_id` cannot ride inside a documents album (400 MEDIA_INVALID). If
    the video is on GCS and within the cloud upload cap, it is re-downloaded and
    rides as a fresh upload; otherwise it is posted alone as a video first and the
    album ships without it. Either way delivery completes — the dispatch never
    blocks on the video (D6)."""

    __slots__ = ("_blob", "_board")

    def __init__(self, *, board: DoctorBoardService, blob: BlobStore) -> None:
        self._board = board
        self._blob = blob

    async def deliver(
        self,
        *,
        cfg: DoctorGroupConfig,
        case_id: int,
        thread_id: int,
        messages: tuple[DeliveryMessage, ...],
    ) -> list[PostedFile]:
        """Post every message in order; return every PostedFile (record_round input)."""
        posted: list[PostedFile] = []
        for msg in messages:
            posted.extend(await self._deliver_one(cfg, case_id, thread_id, msg))
        return posted

    async def _deliver_one(
        self,
        cfg: DoctorGroupConfig,
        case_id: int,
        thread_id: int,
        msg: DeliveryMessage,
    ) -> list[PostedFile]:
        items = msg.items

        async def _post(
            post_items: tuple[DeliveryItem, ...], caption: str
        ) -> list[PostedFile]:
            return await self._board.post_to_topic(
                cfg=cfg,
                case_id=case_id,
                thread_id=thread_id,
                items=post_items,
                caption=caption,
            )

        if not items:
            # A text-only message (the ф6 doctor-1 supplement) — nothing to name.
            return await _post(items, msg.caption)
        # fix-4 F2-55-доп-2: EVERY file is re-uploaded from GCS so it can carry
        # its panel-position filename («обязательно переименуем — врач быстрее
        # найдёт»). Until fix-4 a single file or an all-visual pack took a
        # `file_id` shortcut, and a `file_id` cannot be renamed at all. The cost
        # is stated in the plan: up to 35 downloads+uploads per dispatch, once
        # per girl per round, sequential, inside one TemporaryDirectory.
        # A GCS miss degrades to the un-renamed `file_id` — never a lost dispatch.
        posted: list[PostedFile] = []
        leftovers: list[DeliveryItem] = []
        with tempfile.TemporaryDirectory() as tmp:
            album: list[DeliveryItem] = []
            for item in items:
                resolved = await self._resolve(item, Path(tmp))
                if resolved is not None:
                    album.append(resolved)
                elif item.kind == "document":
                    # A document's own `file_id` is legal inside a documents
                    # album — it just keeps the lab's meaningless name. Losing
                    # the NAME is the acceptable degrade; losing the FILE is not.
                    album.append(item)
                elif item.kind == "video":
                    # D6 fallback: an unresolvable video cannot ride a documents
                    # album at all (400 MEDIA_INVALID) — it goes alone, first.
                    posted.extend(await _post((item,), ""))
                else:
                    # F2-18: a photo `file_id` cannot ride a documents album
                    # either — its own visual album, after the pack.
                    leftovers.append(item)
            if album:
                posted.extend(await _post(tuple(album), msg.caption))
            if leftovers:
                # Un-renamed originals, in their own message: an unresolved
                # photo file_id must not sit inside a documents album.
                posted.extend(
                    await _post(tuple(leftovers), "" if album else msg.caption)
                )
        return posted

    async def _resolve(self, item: DeliveryItem, tmp_dir: Path) -> DeliveryItem | None:
        """Fetch a file's bytes so it can be re-uploaded under its panel name."""
        if item.kind == "video":
            return await self._resolve_video(item, tmp_dir)
        if item.kind == "photo":
            return await self._resolve_photo(item, tmp_dir)
        return await self._resolve_document(item, tmp_dir)

    async def _resolve_document(
        self, item: DeliveryItem, tmp_dir: Path
    ) -> DeliveryItem | None:
        """fix-4 F2-55-доп-2: a document rides as a FRESH upload so it can be
        renamed — a re-sent `file_id` keeps whatever name it was uploaded with.
        Mirrors `_resolve_photo`'s degrade exactly: a GCS miss returns None and
        the caller posts the original, unrenamed, rather than losing the file."""
        if item.gs_uri is None:
            logger.warning(
                "doctor_delivery_document_fallback",
                file_id=item.file_id,
                reason="no_gs",
            )
            return None
        dest = tmp_dir / item.file_id
        try:
            await self._blob.download(item.gs_uri, dest)
        except (OSError, GoogleAPIError, GoogleAuthError):
            logger.warning(
                "doctor_delivery_document_fallback",
                file_id=item.file_id,
                reason="download_failed",
            )
            return None
        return dataclasses.replace(item, upload_path=str(dest))

    async def _resolve_photo(
        self, item: DeliveryItem, tmp_dir: Path
    ) -> DeliveryItem | None:
        """F2-18: a PHOTO file_id cannot ride inside a documents album — the
        blank's bytes come fresh from GCS and ride as a document (full
        quality, one pack — owner: «перезалить!»). None → the caller posts
        the photo in a SEPARATE visual album; dispatch never dies."""
        if item.gs_uri is None:
            logger.warning(
                "doctor_delivery_photo_fallback",
                file_id=item.file_id,
                reason="no_gs",
            )
            return None
        dest = tmp_dir / item.file_id
        try:
            await self._blob.download(item.gs_uri, dest)
        except (OSError, GoogleAPIError, GoogleAuthError):
            logger.warning(
                "doctor_delivery_photo_fallback",
                file_id=item.file_id,
                reason="download_failed",
            )
            return None
        # kind → document for album transport (a photo/video `file_id` is
        # rejected inside a documents album); `display_filename` keeps the TRUE
        # extension the composer chose, so the doctor's phone opens it right.
        return dataclasses.replace(item, kind="document", upload_path=str(dest))

    async def _resolve_video(
        self, item: DeliveryItem, tmp_dir: Path
    ) -> DeliveryItem | None:
        """Download an in-cap GCS video to `tmp_dir` for album upload, else None."""
        if (
            item.gs_uri is None
            or item.size_bytes is None
            or item.size_bytes > _CLOUD_UPLOAD_CAP_BYTES
        ):
            logger.warning(
                "doctor_delivery_video_fallback",
                file_id=item.file_id,
                reason="no_gs_or_oversize",
            )
            return None
        dest = tmp_dir / item.file_id
        try:
            await self._blob.download(item.gs_uri, dest)
        except (OSError, GoogleAPIError, GoogleAuthError):
            # A GCS download failure (local FS error OR the two DISJOINT google
            # families — GoogleAuthError like RefreshError is NOT a GoogleAPIError)
            # must NOT abort the whole delivery: D6 promises the dispatch never
            # blocks on the video, so degrade to the file_id fallback (the vision
            # reader's `libs/vision/claude_reader.py` download-catch precedent).
            logger.warning(
                "doctor_delivery_video_fallback",
                file_id=item.file_id,
                reason="download_failed",
            )
            return None
        # kind → document for album transport (a photo/video `file_id` is
        # rejected inside a documents album); `display_filename` keeps the TRUE
        # extension the composer chose, so the doctor's phone opens it right.
        return dataclasses.replace(item, kind="document", upload_path=str(dest))
