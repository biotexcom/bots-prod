"""The room vocabulary — closed sets as types, never bare strings."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

type RoomLanguage = Literal["ru", "uz"]
type RoomPlace = Literal["general", "girl_topic"]
type CardCopy = Literal["board", "topic"]


class OwnerKind(StrEnum):
    """Which surface a room belongs to. Stored as text, read as this."""

    LAB = "lab"
    DOCTOR = "doctor"


class FeedKind(StrEnum):
    """What a feed row records."""

    MESSAGE = "message"
    EDIT = "edit"
    REACTION = "reaction"
    DELETION_NOTE = "deletion_note"


class AuthorKind(StrEnum):
    """Who wrote a feed row: a person, a mirrored copy, or the bot's own line."""

    HUMAN = "human"
    BOT_MIRROR = "bot_mirror"
    BOT_OWN = "bot_own"


@dataclass(frozen=True, slots=True)
class RoomRef:
    """The three facts a caller needs to speak into a room."""

    room_id: int
    group_id: int
    language: RoomLanguage


@dataclass(frozen=True, slots=True)
class RoomRow:
    """One `call_bot.rooms` row."""

    id: int
    owner_kind: str
    owner_id: int | None
    language: RoomLanguage
    group_id: int
    invite_link: str | None
    is_active: bool

    @property
    def ref(self) -> RoomRef:
        """The narrow view most callers actually want."""
        return RoomRef(room_id=self.id, group_id=self.group_id, language=self.language)
