"""Member tags (plan T29, queue §16 (6), clarify log C8)."""

from __future__ import annotations

import pytest

from libs.models.enums import SpeakerRole
from libs.rooms.tags import ROOM_TAGS, TAG_MAX_LENGTH, tag_for

_TAGGED_ROLES = [
    SpeakerRole.LAB_OPERATOR,
    SpeakerRole.MANAGER,
    SpeakerRole.DOCTOR,
    SpeakerRole.CHIEF_DOCTOR,
    SpeakerRole.NURSE,
]


@pytest.mark.parametrize("language", ["uz", "ru"])
@pytest.mark.parametrize("role", _TAGGED_ROLES)
def test_every_working_role_has_a_tag_in_both_rooms(
    language: str, role: SpeakerRole
) -> None:
    assert tag_for(role, language) is not None  # type: ignore[arg-type]


@pytest.mark.parametrize("language", ["uz", "ru"])
def test_the_owner_carries_no_tag(language: str) -> None:
    # He is not one of the roles being told apart; a tag would read as a job
    # title he does not hold.
    assert tag_for(SpeakerRole.OWNER, language) is None  # type: ignore[arg-type]


@pytest.mark.parametrize("language", ["uz", "ru"])
@pytest.mark.parametrize("role", _TAGGED_ROLES)
def test_no_tag_exceeds_telegrams_sixteen_characters(
    language: str, role: SpeakerRole
) -> None:
    tag = tag_for(role, language)  # type: ignore[arg-type]
    assert tag is not None
    assert len(tag) <= TAG_MAX_LENGTH, f"{tag!r} is {len(tag)} chars"


@pytest.mark.parametrize("language", ["uz", "ru"])
@pytest.mark.parametrize("role", _TAGGED_ROLES)
def test_no_tag_carries_an_emoji(language: str, role: SpeakerRole) -> None:
    tag = tag_for(role, language)  # type: ignore[arg-type]
    assert tag is not None
    # Telegram refuses emoji in a tag; letters, spaces and hyphens only.
    assert all(ch.isalpha() or ch in " -" for ch in tag), tag


def test_tag_language_follows_the_room() -> None:
    # The SAME doctor, two rooms, two words.
    assert tag_for(SpeakerRole.DOCTOR, "uz") == "shifokor"
    assert tag_for(SpeakerRole.DOCTOR, "ru") == "врач"


def test_the_owners_russian_words_are_verbatim() -> None:
    assert ROOM_TAGS["ru"] == {
        SpeakerRole.LAB_OPERATOR: "лаборант",
        SpeakerRole.MANAGER: "менеджер",
        SpeakerRole.DOCTOR: "врач",
        SpeakerRole.CHIEF_DOCTOR: "главврач",
        SpeakerRole.NURSE: "медсестра",
    }


def test_the_uzbek_chief_doctor_is_the_standard_term() -> None:
    # C8: the owner gave four UZ words and five RU ones; this is the missing one.
    assert ROOM_TAGS["uz"][SpeakerRole.CHIEF_DOCTOR] == "bosh shifokor"


def test_both_rooms_tag_exactly_the_same_roles() -> None:
    assert set(ROOM_TAGS["uz"]) == set(ROOM_TAGS["ru"]) == set(_TAGGED_ROLES)
