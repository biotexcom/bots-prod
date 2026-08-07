"""LabConfig — the in-process shape of one laboratory (1c §4.9, rooms at T24).

A laboratory is an ORGANISATION; a room is a chat. Since the two-rooms concept a
lab owns a PAIR of rooms — one per language — so the config no longer carries a
single `group_id`: it carries the rooms, and every caller says which one it means.

The registry is DB-backed (`call_bot.lab_partners` joined to `call_bot.rooms`,
`LabProvider.registry` builds it at startup — adding a lab = an INSERT + restart,
no deploy). A lab with NO room rows yields NO registry entry, so an unbound bot
routes nothing — the same behaviour an empty registry always had.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

import structlog

from libs.rooms.models import RoomLanguage, RoomRef, RoomRow

if TYPE_CHECKING:
    from apps.lab.repositories.lab_partners_repo import LabPartner

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class LabConfig:
    """One laboratory and the rooms it speaks in."""

    lab_id: int
    name: str
    # Keyed by language, so a caller that knows which language it is rendering
    # never has to search. Non-empty by construction — see `__post_init__`.
    rooms: Mapping[RoomLanguage, RoomRef]
    # The lab's OWN language: what its operators read, and the translation target
    # the brain is told about (1d C18). Not the same thing as a room's language —
    # a lab whose operators speak Uzbek still has a Russian room for the manager.
    language: RoomLanguage = "uz"

    def __post_init__(self) -> None:
        # A lab with no rooms cannot be spoken to, and every accessor below would
        # have to answer "maybe". The registry filters such labs out instead, so
        # reaching here with none is a bug worth failing on.
        if not self.rooms:
            raise ValueError(f"lab {self.lab_id} has no rooms")

    @property
    def group_ids(self) -> frozenset[int]:
        """Every chat this lab listens in — what the router's filter matches."""
        return frozenset(room.group_id for room in self.rooms.values())

    def room_for_chat(self, chat_id: int) -> RoomRef | None:
        """Which of this lab's rooms an update came from, or None."""
        return next(
            (room for room in self.rooms.values() if room.group_id == chat_id), None
        )

    @property
    def rooms_in_order(self) -> tuple[RoomRef, ...]:
        """Every room, in a stable order — what «post into each room» iterates."""
        return tuple(self.rooms[language] for language in sorted(self.rooms))

    @property
    def primary_room(self) -> RoomRef:
        """The room in the lab's OWN language — the operator's room.

        NOT transitional (post-work correction: the old docstring promised T30
        would retire this into `rooms_in_order` loops, then ~25 call sites kept
        using it and new ones kept arriving — the promise was a lie the tree
        had outgrown). It is the legitimate name for a real concept: the room
        where the operator works, Claude lives (owner 2026-08-07: «они не будут
        к боту обращаться» — the other room is a readable copy), and the
        backwards-read `lab_sends` columns point. Fan-out call sites still loop
        `rooms_in_order`; SINGLE-room semantics say this.

        `registry_from_partners` refuses (loudly) a lab whose own language has
        no room, so in production the fallback indexing never serves — it exists
        for hand-built test configs only.
        """
        room = self.rooms.get(self.language)
        return room if room is not None else self.rooms_in_order[0]


type LabRegistry = dict[int, LabConfig]


def registry_from_partners(
    rows: Iterable[LabPartner], room_rows: Iterable[RoomRow]
) -> LabRegistry:
    """Join active labs to their rooms (`LabProvider.registry` startup snapshot).

    A lab with no rooms is ABSENT rather than roomless: the alternative is a
    config whose every accessor answers "nowhere", and a router that matches a
    chat it cannot render into. A lab whose OWN language has no room is ABSENT
    too, and LOUDLY (post-work type review): that is a mis-joined pair of DB
    rows (`lab_partners.language` vs its `rooms`), and serving it would make
    `primary_room` — the operator's room, where Claude lives — silently point
    at whatever room sorts first. Absent = the lab routes nothing until the
    rows are fixed, which is also what a not-yet-bootstrapped lab does.
    """
    by_lab: dict[int, dict[RoomLanguage, RoomRef]] = {}
    for room in room_rows:
        if room.owner_id is not None:
            by_lab.setdefault(room.owner_id, {})[room.language] = room.ref
    out: LabRegistry = {}
    for row in rows:
        rooms = by_lab.get(row.id)
        if not rooms:
            continue
        if row.language not in rooms:
            logger.error(
                "lab_config_language_room_missing",
                lab_id=row.id,
                language=row.language,
                room_languages=sorted(rooms),
            )
            continue
        out[row.id] = LabConfig(
            lab_id=row.id,
            name=row.name,
            rooms=rooms,
            language=row.language,  # type: ignore[arg-type]
        )
    return out


def room_language_of(registry: LabRegistry, lab_id: int | None) -> RoomLanguage:
    """The language a lab's OWN room renders in; `uz` for an unknown lab.

    The fallback is not a guess about the lab — it is the value every lab surface
    rendered in before rooms existed, so an unknown id degrades to the old
    behaviour instead of raising inside a render.
    """
    cfg = registry.get(lab_id) if lab_id is not None else None
    return cfg.primary_room.language if cfg is not None else "uz"


def lab_for_chat(registry: LabRegistry, chat_id: int) -> LabConfig | None:
    """Which lab a chat belongs to. One place, so no call site re-derives it."""
    return next(
        (cfg for cfg in registry.values() if cfg.room_for_chat(chat_id) is not None),
        None,
    )


def lab_and_room_for_chat(
    registry: LabRegistry, chat_id: int
) -> tuple[LabConfig, RoomRef] | None:
    """The lab AND the room an update arrived in — the pair every handler needs."""
    for cfg in registry.values():
        room = cfg.room_for_chat(chat_id)
        if room is not None:
            return cfg, room
    return None
