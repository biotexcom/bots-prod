"""Lab registry = CONFIG, not a table (design §0.1/§8). Adding a lab = a config
row here + a `laboratory`+`lab_id` manager row — no migration. MED0 ships the
shape + resolver; no real lab is bound (LAB1 prerequisite)."""

from __future__ import annotations

from dataclasses import dataclass

from libs.models.enums import ManagerRole
from libs.models.manager import Manager


@dataclass(frozen=True, slots=True)
class LabConfig:
    lab_id: int
    name: str
    group_id: int  # forum supergroup id
    board_topic_id: int  # permanent dedicated board topic
    panel: str  # which analysis panel this lab runs


# Empty in MED0 — a real lab is added at LAB1 with the manual group bootstrap.
LAB_REGISTRY: dict[int, LabConfig] = {}


def lab_surface_allowed(manager: Manager, lab_id: int) -> bool:
    """Scoping resolver for the lab group surface (design §8). Owner bypasses;
    otherwise the manager must be a `laboratory` operator bound to THIS lab."""
    if manager.role is ManagerRole.OWNER:
        return True
    return manager.role is ManagerRole.LABORATORY and manager.lab_id == lab_id
