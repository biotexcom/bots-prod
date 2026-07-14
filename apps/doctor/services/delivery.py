"""Doctor delivery — the composer (pure, T9) and the sender (D6, T10).

`compose_delivery` turns a `CollectedSet` into an ordered tuple of
`DeliveryMessage`s per the owner-approved rule (§4.6-5 / §4.9): clean files ride
in packs, EVERY file with a finding goes as its own ⚠️ message, the video always
stays in the main УЗИ pack, the анкета pages ride last. Captions are code-composed
from the stored slot data — never invented. The sender (`DoctorDeliveryService`,
T10) fills in the rest of this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from apps.doctor.features.board.templates import DoctorBoardTemplates
from libs.lab_link import CollectedSet, CollectedSlot

_ALBUM_MAX = 10  # sendMediaGroup hard limit — the composer splits clean packs ≤10


@dataclass(frozen=True, slots=True)
class DeliveryItem:
    """One file to deliver into the doctor topic, resolved to kind + storage."""

    file_id: str
    kind: Literal["photo", "document", "video"]
    size_bytes: int | None
    gs_uri: str | None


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
    cs: CollectedSet, *, supplement: str | None = None
) -> tuple[DeliveryMessage, ...]:
    """Compose the ordered doctor delivery. Order: 1 main УЗИ pack → 2 finding
    бланки → 3 clean-analysis packs → 4 deviation analyses → 5 анкета pack.
    `supplement` is C13 — ф4 always passes None (ф6 fills the doctor-2 slot)."""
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
    if anketa_items:
        messages.append(
            DeliveryMessage(
                items=anketa_items,
                caption=f"<b>{DoctorBoardTemplates.anketa_header()}</b>",
            )
        )
    return tuple(messages)
