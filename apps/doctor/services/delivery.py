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

import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import structlog
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError

from apps.doctor.features.board.templates import DoctorBoardTemplates
from libs.doctor_link import RoundKindLiteral
from libs.lab_link import CollectedSet, CollectedSlot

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


@dataclass(frozen=True, slots=True)
class DeliveryMessage:
    """One outbound message: its files, its HTML caption, video-carry flag."""

    items: tuple[DeliveryItem, ...]
    caption: str
    carries_video: bool = False


def _items(slot: CollectedSlot) -> list[DeliveryItem]:
    return [
        DeliveryItem(
            file_id=f.file_id,
            kind=f.file_kind,
            size_bytes=f.size_bytes,
            gs_uri=f.gs_uri,
        )
        for f in slot.files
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


def _clean_analyses_messages(slots: list[CollectedSlot]) -> list[DeliveryMessage]:
    """Clean analyses → packs of ≤10 items, caption on the first pack only."""
    items = [it for s in slots for it in _items(s)]
    if not items:
        return []
    labels = ", ".join(s.label_ru for s in slots)
    caption = f"<b>{DoctorBoardTemplates.blood_header()}</b> {labels} — всё в норме."
    messages: list[DeliveryMessage] = []
    for start in range(0, len(items), _ALBUM_MAX):
        chunk = tuple(items[start : start + _ALBUM_MAX])
        messages.append(
            DeliveryMessage(items=chunk, caption=caption if start == 0 else "")
        )
    return messages


def _deviation_analysis_message(slot: CollectedSlot) -> DeliveryMessage:
    """A deviation-carrying analysis as its OWN message: ⚠️ abnormal, then норма."""
    lines = [f"<b>{slot.label_ru}:</b>"]
    abnormal = [p for p in slot.parameters if p.flag != "normal"]
    normal = [p for p in slot.parameters if p.flag == "normal"]
    for p in abnormal:
        tail = f" {p.unit}" if p.unit else ""
        lines.append(f"⚠️ {p.name}: {p.value}{tail}")
    if normal:
        lines.append(", ".join(p.name for p in normal) + " — в норме.")
    return DeliveryMessage(items=tuple(_items(slot)), caption="\n".join(lines))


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

    clean_analyses = [
        s for s in analyses if all(p.flag == "normal" for p in s.parameters)
    ]
    deviation_analyses = [
        s for s in analyses if any(p.flag != "normal" for p in s.parameters)
    ]
    messages.extend(_clean_analyses_messages(clean_analyses))
    messages.extend(_deviation_analysis_message(s) for s in deviation_analyses)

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
        has_document = any(it.kind == "document" for it in items)
        if len(items) < 2 or not has_document:
            # Single files and all-visual packs are Telegram-legal as-is.
            return await self._board.post_to_topic(
                cfg=cfg,
                case_id=case_id,
                thread_id=thread_id,
                items=items,
                caption=msg.caption,
            )
        # A documents pack: every non-document rides as a fresh upload
        # (F2-18 / D6); unresolvable photos go as a separate visual album.
        posted: list[PostedFile] = []
        leftovers: list[DeliveryItem] = []
        with tempfile.TemporaryDirectory() as tmp:
            album: list[DeliveryItem] = []
            for item in items:
                if item.kind == "document":
                    album.append(item)
                    continue
                if item.kind == "video":
                    resolved = await self._resolve_video(item, Path(tmp))
                    if resolved is not None:
                        album.append(resolved)
                    else:
                        posted.extend(  # D6 fallback: the video alone, first
                            await self._board.post_to_topic(
                                cfg=cfg,
                                case_id=case_id,
                                thread_id=thread_id,
                                items=(item,),
                                caption="",
                            )
                        )
                    continue
                resolved = await self._resolve_photo(item, Path(tmp))
                if resolved is not None:
                    album.append(resolved)
                else:
                    leftovers.append(item)
            posted.extend(
                await self._board.post_to_topic(
                    cfg=cfg,
                    case_id=case_id,
                    thread_id=thread_id,
                    items=tuple(album),
                    caption=msg.caption,
                )
            )
            if leftovers:
                posted.extend(
                    await self._board.post_to_topic(
                        cfg=cfg,
                        case_id=case_id,
                        thread_id=thread_id,
                        items=tuple(leftovers),
                        caption="",
                    )
                )
        return posted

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
        return DeliveryItem(
            file_id=item.file_id,
            kind="document",
            size_bytes=item.size_bytes,
            gs_uri=item.gs_uri,
            upload_path=str(dest),
        )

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
        return DeliveryItem(
            file_id=item.file_id,
            kind="document",
            size_bytes=item.size_bytes,
            gs_uri=item.gs_uri,
            upload_path=str(dest),
        )
