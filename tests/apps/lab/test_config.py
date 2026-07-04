"""registry_from_partners — lab_partners rows → in-process LabConfig registry
(1c §4.9; replaces the deleted `.env`-driven build_lab_registry)."""

from __future__ import annotations

from apps.lab.config import LabConfig, registry_from_partners
from apps.lab.repositories.lab_partners_repo import LabPartner


def _partner(lab_id: int, name: str = "Zilola") -> LabPartner:
    return LabPartner(
        id=lab_id,
        name=name,
        address="Ташкент",
        language="uz",
        group_id=-100500 - lab_id,
        board_topic_id=70 + lab_id,
        panel="full",
        is_active=True,
    )


def test_empty_rows_empty_registry() -> None:
    assert registry_from_partners([]) == {}


def test_rows_map_to_configs_keyed_by_id() -> None:
    reg = registry_from_partners([_partner(1), _partner(2, name="DiaLab")])
    assert set(reg) == {1, 2}
    assert reg[1] == LabConfig(
        lab_id=1, name="Zilola", group_id=-100501, board_topic_id=71, panel="full"
    )
    assert reg[2].name == "DiaLab"
