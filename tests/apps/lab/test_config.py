"""registry_from_partners — lab_partners JOINED to rooms → the in-process registry
(1c §4.9; a lab became a PAIR of rooms at T24)."""

from __future__ import annotations

import pytest

from apps.lab.config import (
    LabConfig,
    lab_and_room_for_chat,
    lab_for_chat,
    registry_from_partners,
)
from apps.lab.repositories.lab_partners_repo import LabPartner
from libs.rooms.models import RoomRow
from tests.apps.lab.conftest import one_room, two_rooms

_UZ = -100_501
_RU = -100_601


def _partner(lab_id: int, name: str = "Zilola") -> LabPartner:
    return LabPartner(
        id=lab_id,
        name=name,
        address="Ташкент",
        language="uz",
        group_id=-100500 - lab_id,
        is_active=True,
    )


def _room(lab_id: int, language: str, group_id: int, room_id: int) -> RoomRow:
    return RoomRow(
        id=room_id,
        owner_kind="lab",
        owner_id=lab_id,
        language=language,  # type: ignore[arg-type]
        group_id=group_id,
        invite_link=None,
        is_active=True,
    )


def test_empty_rows_empty_registry() -> None:
    assert registry_from_partners([], []) == {}


def test_a_lab_without_rooms_is_absent_from_the_registry() -> None:
    # An unbound bot routes nothing — the shipped empty-registry behaviour.
    assert registry_from_partners([_partner(1)], []) == {}


def test_a_mis_joined_lab_is_absent_and_loud() -> None:
    """Post-work type review: a lab whose OWN language has no room is a
    mis-joined pair of DB rows — serving it would make `primary_room` (the
    operator's room, where Claude lives) silently point at whatever room sorts
    first. Absent + an ERROR page beats a wrong chat."""
    import structlog

    with structlog.testing.capture_logs() as logs:
        registry = registry_from_partners(
            [_partner(1)],  # language="uz"
            [_room(1, "ru", _RU, room_id=11)],  # …but only a RU room exists
        )

    assert registry == {}
    assert any(e["event"] == "lab_config_language_room_missing" for e in logs)


def test_registry_builds_a_two_room_lab() -> None:
    registry = registry_from_partners(
        [_partner(1)],
        [_room(1, "uz", _UZ, room_id=10), _room(1, "ru", _RU, room_id=11)],
    )
    assert set(registry) == {1}
    lab = registry[1]
    assert set(lab.rooms) == {"uz", "ru"}
    assert lab.group_ids == frozenset({_UZ, _RU})
    assert [r.language for r in lab.rooms_in_order] == ["ru", "uz"]


def test_room_for_chat_resolves_each_language() -> None:
    lab = LabConfig(lab_id=1, name="Zilola", rooms=two_rooms(_UZ, _RU))
    uz = lab.room_for_chat(_UZ)
    ru = lab.room_for_chat(_RU)
    assert uz is not None and uz.language == "uz"
    assert ru is not None and ru.language == "ru"
    assert lab.room_for_chat(-1) is None


def test_the_primary_room_is_the_labs_own_language() -> None:
    uz_lab = LabConfig(lab_id=1, name="L", rooms=two_rooms(_UZ, _RU), language="uz")
    ru_lab = LabConfig(lab_id=2, name="L", rooms=two_rooms(_UZ, _RU), language="ru")
    assert uz_lab.primary_room.group_id == _UZ
    assert ru_lab.primary_room.group_id == _RU


def test_a_lab_whose_language_has_no_room_still_has_a_primary() -> None:
    # Misconfiguration must degrade to "some room", never to a crash mid-render.
    lab = LabConfig(lab_id=1, name="L", rooms=one_room(_RU, language="ru"))
    assert lab.primary_room.group_id == _RU


def test_a_roomless_config_cannot_be_built() -> None:
    with pytest.raises(ValueError, match="has no rooms"):
        LabConfig(lab_id=1, name="L", rooms={})


def test_rows_map_to_configs_keyed_by_id() -> None:
    registry = registry_from_partners(
        [_partner(1), _partner(2, name="DiaLab")],
        [_room(1, "uz", _UZ, room_id=10), _room(2, "uz", -100_502, room_id=12)],
    )
    assert set(registry) == {1, 2}
    assert registry[1] == LabConfig(
        lab_id=1, name="Zilola", rooms=one_room(_UZ, room_id=10)
    )
    assert registry[2].name == "DiaLab"


def test_lab_for_chat_finds_the_owner_of_either_room() -> None:
    registry = {1: LabConfig(lab_id=1, name="L", rooms=two_rooms(_UZ, _RU))}
    assert lab_for_chat(registry, _UZ) is registry[1]
    assert lab_for_chat(registry, _RU) is registry[1]
    assert lab_for_chat(registry, -1) is None


def test_lab_and_room_for_chat_returns_the_pair() -> None:
    registry = {1: LabConfig(lab_id=1, name="L", rooms=two_rooms(_UZ, _RU))}
    resolved = lab_and_room_for_chat(registry, _RU)
    assert resolved is not None
    lab, room = resolved
    assert lab.lab_id == 1
    assert room.language == "ru" and room.group_id == _RU
    assert lab_and_room_for_chat(registry, -1) is None


def test_two_labs_never_share_a_chat() -> None:
    registry = registry_from_partners(
        [_partner(1), _partner(2)],
        [_room(1, "uz", _UZ, room_id=10), _room(2, "uz", _RU, room_id=11)],
    )
    assert lab_for_chat(registry, _UZ).lab_id == 1  # type: ignore[union-attr]
    assert lab_for_chat(registry, _RU).lab_id == 2  # type: ignore[union-attr]
