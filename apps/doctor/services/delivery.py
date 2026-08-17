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
from typing import TYPE_CHECKING

import structlog
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from apps.doctor.features.board.templates import DoctorBoardTemplates
from libs.doctor_link import RoundKindLiteral
from libs.lab_link import CollectedParameter, CollectedSet, CollectedSlot
from libs.models.enums import FileKind

if TYPE_CHECKING:
    from apps.doctor.config import DoctorGroupConfig
    from apps.doctor.services.board_service import DoctorBoardService, PostedFile
    from libs.storage.blob import BlobStore

logger = structlog.get_logger(__name__)

_CLOUD_UPLOAD_CAP_BYTES = 50 * 1024 * 1024  # Bot API cloud upload cap


@dataclass(frozen=True, slots=True)
class DeliveryItem:
    """One file to deliver into the doctor topic, resolved to kind + storage.

    `upload_path` is set only by the D6 sender for a video re-downloaded from GCS
    that must ride INSIDE a documents album as a fresh upload (a video `file_id`
    inside a documents album is rejected 400 MEDIA_INVALID)."""

    file_id: str
    kind: FileKind
    size_bytes: int | None
    gs_uri: str | None
    upload_path: str | None = None
    # fix-4 F2-55-доп-2: the panel position this file fills, and the name the
    # doctor will see in his file list. Both are decided HERE, by the composer,
    # from the same `label_ru` the checklist prints — the ledger asks for ONE
    # naming source for checklist, files and summaries.
    label_ru: str = ""
    display_filename: str | None = None
    # Owner 2026-08-17: the ONLY text in the whole pack — «⚠️ + the fact» under
    # the file that carries a finding. Empty for every clean file and always
    # for videos/анкета pages.
    caption: str = ""


@dataclass(frozen=True, slots=True)
class DeliveryMessage:
    """One outbound message: its files, its HTML caption, video-carry flag."""

    items: tuple[DeliveryItem, ...]
    caption: str
    carries_video: bool = False


_FILE_EXT: dict[FileKind, str] = {
    "document": ".pdf",
    "photo": ".jpg",
    "video": ".mp4",
}
_UNSAFE_FILENAME_CHARS = '/\\:*?"<>|'


def panel_filename(
    label_ru: str,
    kind: FileKind,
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


def _has_follicles(slots: list[CollectedSlot]) -> bool:
    return any("фолликул" in p.name.lower() for slot in slots for p in slot.parameters)


# Owner 2026-07-26: the УЗИ caption calls a zone by its organ, not the panel's
# full «УЗИ …» position name — the block header already says УЗИ once. ONLY the
# caption uses these; filenames and the card checklist keep the full `label_ru`.
_ZONE_SHORT_RU: dict[str, str] = {
    "us_pelvis": "Малый таз",
    "us_pelvis_afc": "Малый таз",
    "us_abdomen": "Брюшная полость",
    "us_kidneys_bladder": "Почки",
    "us_thyroid": "Щитовидная железа",
    "us_breast": "Молочные железы",
}


def _zone_name(slot: CollectedSlot) -> str:
    """The caption's short zone name; an unmapped zone keeps its panel label."""
    return _ZONE_SHORT_RU.get(slot.slot_id, slot.label_ru)


def _finding_lines(slot: CollectedSlot) -> list[str]:
    """One зона with a finding, inside the ONE ultrasound caption. The
    sonographer's words ride VERBATIM — escaped, never paraphrased."""
    lines = [f"⚠️ <b>{html.escape(_zone_name(slot))}:</b>"]
    if slot.conclusion:
        lines[-1] += f" {html.escape(slot.conclusion)}"
    if slot.recommendation:
        prefix = DoctorBoardTemplates.recommended_prefix()
        lines.append(f"{prefix} {html.escape(slot.recommendation)}")
    return lines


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


def _slot_warn_lines(slot: CollectedSlot) -> list[str]:
    """The ⚠️ lines ONE slot contributes to its file's caption (owner
    2026-08-17: the fact alone — no zone name, no headers; the file the reader
    is looking at IS the context). Clean slot → no lines."""
    if slot.kind == "analysis":
        return [_deviation_line(p) for p in slot.parameters if p.flag != "normal"]
    if not slot.has_finding:
        return []
    head = "⚠️"
    if slot.conclusion:
        head += f" {html.escape(slot.conclusion)}"
    lines = [head]
    if slot.recommendation:
        prefix = DoctorBoardTemplates.recommended_prefix()
        lines.append(f"{prefix} {html.escape(slot.recommendation)}")
    return lines


def _pelvic_protocol_warns(ultrasound: list[CollectedSlot]) -> list[str]:
    """F2-58's surviving belts, now as ⚠️ lines on the PELVIC file itself: a
    pelvic protocol without its endometrium / follicle numbers is an anomaly in
    ~228/229 real protocols — the doctor is told, he is not guessed for."""
    expects_pelvic = any(s.slot_id.startswith("us_pelvis") for s in ultrasound)
    if not expects_pelvic:
        return []
    warns: list[str] = []
    if not _has_endometrium(ultrasound):
        warns.append(DoctorBoardTemplates.no_endometrium_warn())
    if not _has_follicles(ultrasound):
        warns.append(DoctorBoardTemplates.no_follicles_warn())
    return warns


def _files_with_captions(
    slots: list[CollectedSlot],
    *,
    extra_by_slot: dict[str, list[str]] | None = None,
) -> list[DeliveryItem]:
    """Unique files in slot order, each wearing ITS OWN ⚠️ caption.

    Owner 2026-08-17: one file — one attachment, whatever number of cells it
    filled (the 28-attachments / 5-videos duplication, live 2026-08-10). A file
    serving several slots merges every slot's ⚠️ lines into one caption; a
    slot's lines ride its FIRST file only (the pages of one slot must not
    repeat them)."""
    extra_by_slot = extra_by_slot or {}
    order: list[str] = []
    items: dict[str, DeliveryItem] = {}
    captions: dict[str, list[str]] = {}
    for slot in slots:
        warns = _slot_warn_lines(slot) + extra_by_slot.get(slot.slot_id, [])
        for i, it in enumerate(_items(slot)):
            if it.file_id not in items:
                items[it.file_id] = it
                captions[it.file_id] = []
                order.append(it.file_id)
            if i == 0 and warns:
                captions[it.file_id].extend(warns)
                warns = []
    return [
        dataclasses.replace(items[fid], caption="\n".join(captions[fid]))
        for fid in order
    ]


def compose_delivery(
    cs: CollectedSet,
    *,
    supplement: str | None = None,
    round_kind: RoundKindLiteral = "primary",
) -> tuple[DeliveryMessage, ...]:
    """Compose the ordered doctor delivery (owner 2026-08-17 — the silent pack).

    ONE continuous file list — analyses, then УЗИ conclusions, then the
    video(s) — plus the анкета as its own album. The ONLY text anywhere is the
    per-file «⚠️ + fact» caption on files that carry findings; clean files,
    videos and анкета pages are bare, and there are NO pack headers or
    summaries of any kind. Every unique file rides exactly once. On a
    secondary round the анкета is skipped (ф6 T9 §4.9 — the doctor has it);
    the doctor-1 supplement still rides last as a text-only message."""
    ultrasound = [s for s in cs.slots if s.kind == "ultrasound"]
    analyses = [s for s in cs.slots if s.kind == "analysis" and not s.is_document]
    anketa = [s for s in cs.slots if s.is_document]

    pelvic_warns = _pelvic_protocol_warns(ultrasound)
    pelvic_slot = next(
        (s for s in ultrasound if s.slot_id.startswith("us_pelvis")), None
    )
    extra = {pelvic_slot.slot_id: pelvic_warns} if pelvic_slot and pelvic_warns else {}

    analysis_items = _files_with_captions(analyses)
    uzi_items = _files_with_captions(ultrasound, extra_by_slot=extra)
    blanks = [it for it in uzi_items if it.kind != "video"]
    videos = [
        dataclasses.replace(it, caption="")  # a video NEVER carries text
        for it in uzi_items
        if it.kind == "video"
    ]
    if ultrasound and not videos:
        # F2-56 delivery half — a BELT, not a gate (clarify #10): «собрано» is
        # impossible without the УЗИ video, so this pack is unreachable by
        # construction. If it appears, the gate regressed — page it, never
        # raise (an unreachable state must not kill a live dispatch).
        logger.error(
            "doctor_delivery_missing_video",
            slot_ids=[s.slot_id for s in ultrasound],
        )

    messages: list[DeliveryMessage] = []
    main_items = tuple(analysis_items + blanks + videos)
    if main_items:
        messages.append(
            DeliveryMessage(items=main_items, caption="", carries_video=bool(videos))
        )

    anketa_items = tuple(it for s in anketa for it in _items(s))
    if anketa_items and round_kind != "secondary":
        messages.append(DeliveryMessage(items=anketa_items, caption=""))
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

    async def _download_or_none(
        self, gs_uri: str, item: DeliveryItem, tmp_dir: Path, *, event: str
    ) -> Path | None:
        """The shared tail of every `_resolve_*` fallback (D6 / F2-18 / F2-55-
        доп-2): download `gs_uri`'s bytes for a fresh re-upload, or None on ANY
        failure — a local FS error OR the two DISJOINT google families
        (`GoogleAuthError` like RefreshError is NOT a `GoogleAPIError`). A
        download failure must NOT abort the whole delivery: the caller degrades
        to the un-renamed `file_id` fallback (the vision reader's
        `libs/vision/claude_reader.py` download-catch precedent)."""
        dest = tmp_dir / item.file_id
        try:
            await self._blob.download(gs_uri, dest)
        except (OSError, GoogleAPIError, GoogleAuthError):
            logger.warning(event, file_id=item.file_id, reason="download_failed")
            return None
        return dest

    async def _resolve_document(
        self, item: DeliveryItem, tmp_dir: Path
    ) -> DeliveryItem | None:
        """fix-4 F2-55-доп-2: a document rides as a FRESH upload so it can be
        renamed — a re-sent `file_id` keeps whatever name it was uploaded with.
        Mirrors `_resolve_photo`'s degrade exactly: a GCS miss returns None and
        the caller posts the original, unrenamed, rather than losing the file."""
        event = "doctor_delivery_document_fallback"
        if item.gs_uri is None:
            logger.warning(event, file_id=item.file_id, reason="no_gs")
            return None
        dest = await self._download_or_none(item.gs_uri, item, tmp_dir, event=event)
        if dest is None:
            return None
        return dataclasses.replace(item, upload_path=str(dest))

    async def _resolve_photo(
        self, item: DeliveryItem, tmp_dir: Path
    ) -> DeliveryItem | None:
        """F2-18: a PHOTO file_id cannot ride inside a documents album — the
        blank's bytes come fresh from GCS and ride as a document (full
        quality, one pack — owner: «перезалить!»). None → the caller posts
        the photo in a SEPARATE visual album; dispatch never dies."""
        event = "doctor_delivery_photo_fallback"
        if item.gs_uri is None:
            logger.warning(event, file_id=item.file_id, reason="no_gs")
            return None
        dest = await self._download_or_none(item.gs_uri, item, tmp_dir, event=event)
        if dest is None:
            return None
        # kind → document for album transport (a photo/video `file_id` is
        # rejected inside a documents album); `display_filename` keeps the TRUE
        # extension the composer chose, so the doctor's phone opens it right.
        return dataclasses.replace(item, kind="document", upload_path=str(dest))

    async def _resolve_video(
        self, item: DeliveryItem, tmp_dir: Path
    ) -> DeliveryItem | None:
        """Download an in-cap GCS video to `tmp_dir` for album upload, else None."""
        event = "doctor_delivery_video_fallback"
        if (
            item.gs_uri is None
            or item.size_bytes is None
            or item.size_bytes > _CLOUD_UPLOAD_CAP_BYTES
        ):
            logger.warning(event, file_id=item.file_id, reason="no_gs_or_oversize")
            return None
        dest = await self._download_or_none(item.gs_uri, item, tmp_dir, event=event)
        if dest is None:
            return None
        # kind → document for album transport (a photo/video `file_id` is
        # rejected inside a documents album); `display_filename` keeps the TRUE
        # extension the composer chose, so the doctor's phone opens it right.
        return dataclasses.replace(item, kind="document", upload_path=str(dest))
