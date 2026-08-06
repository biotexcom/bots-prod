"""Member tags — the little word beside a name in a room (queue §16 (6), C8).

A room holds four professions at once, so «who is this» has to be readable at a
glance without opening a profile. The tag says the ROLE, in the ROOM's language:
the same doctor is `shifokor` in the Uzbek room and `врач` in the Russian one.

The OWNER carries no tag on purpose — he is not one of the roles being told
apart, and a tag on him would read as a job title he does not hold.

Telegram caps a tag at 16 characters and refuses emoji; both are asserted by
`tests/libs/rooms/test_tags.py` rather than trusted.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from libs.models.enums import SpeakerRole
from libs.rooms.models import RoomLanguage

TAG_MAX_LENGTH: Final[int] = 16

# The owner's verbatim words for RU. UZ is the session's own duty and is never
# taken to him for review (his standing order) — `bosh shifokor` is the standard
# Uzbek term for a chief doctor, 13 characters.
ROOM_TAGS: Final[Mapping[RoomLanguage, Mapping[SpeakerRole, str]]] = {
    "uz": {
        SpeakerRole.LAB_OPERATOR: "laborant",
        SpeakerRole.MANAGER: "menejer",
        SpeakerRole.DOCTOR: "shifokor",
        SpeakerRole.CHIEF_DOCTOR: "bosh shifokor",
        SpeakerRole.NURSE: "hamshira",
    },
    "ru": {
        SpeakerRole.LAB_OPERATOR: "лаборант",
        SpeakerRole.MANAGER: "менеджер",
        SpeakerRole.DOCTOR: "врач",
        SpeakerRole.CHIEF_DOCTOR: "главврач",
        SpeakerRole.NURSE: "медсестра",
    },
}


def tag_for(role: SpeakerRole, language: RoomLanguage) -> str | None:
    """The word to stamp on this person in this room, or None for no tag."""
    return ROOM_TAGS[language].get(role)
