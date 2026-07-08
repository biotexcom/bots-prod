"""LabConfig — the in-process shape of one lab registry row (1c §4.9).

The registry is DB-backed (`call_bot.lab_partners`, `LabProvider.registry`
builds it at startup — adding a lab = an INSERT + restart, no deploy). The old
`.env` `LAB__` identity block and the libs-level registry module are gone;
only lab code uses this dataclass, so it lives in-project."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from apps.lab.repositories.lab_partners_repo import LabPartner


@dataclass(frozen=True, slots=True)
class LabConfig:
    lab_id: int
    name: str
    group_id: int  # forum supergroup id
    # RETIRED (item 13): the board lives in General (thread 1); loaded, unused.
    board_topic_id: int
    # 1d C18: the lab's language — the LABS block tells the brain the
    # translation target. Defaults keep the 1c test fixtures valid.
    language: str = "uz"
    # RETIRED (item 15): girl-less Q&A rerouted to General (thread 1); the
    # on-demand «❓ Общие вопросы» topic is gone. Loaded, unused — column
    # removal is a fix-2b follow-up (backwards-read, database.md §19).
    general_topic_id: int | None = None


type LabRegistry = dict[int, LabConfig]


def registry_from_partners(rows: Iterable[LabPartner]) -> LabRegistry:
    """Map active `lab_partners` rows to the in-process registry
    (`LabProvider.registry` startup snapshot)."""
    return {
        r.id: LabConfig(
            lab_id=r.id,
            name=r.name,
            group_id=r.group_id,
            board_topic_id=r.board_topic_id,
            language=r.language,
            general_topic_id=r.general_topic_id,
        )
        for r in rows
    }
