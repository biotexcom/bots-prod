"""Asyncpg-backed `OverdueTopicSource` for the lab topic sweep.

Translates idle `lab_sends` rows into the generic `OverdueTopic` the libs
`TopicService.sweep` consumes. Mapping `lab_id → group_id` goes through the
registry; a row for a lab not in the registry is skipped (its group is unbound).
LAB1 has no round-open / unanswered-question gate, so every overdue row is
deletable (decision §3).
"""

from __future__ import annotations

from datetime import datetime, timedelta

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository
from libs.topics.topic_service import OverdueTopic

# item 16: idle-topic TTL — 12h in any case (the eager-topic cleanup, §4.6, relies
# on this; an unopened eager topic self-heals to lazy rebuild-on-press after it).
_IDLE_HOURS = 12


def send_id_from_key(key: str) -> int:
    """Inverse of the `send:{id}` topic key — used by the sweep writeback."""
    return int(key.split(":")[1])


class LabOverdueTopicSource:
    __slots__ = ("_registry", "_repo")

    def __init__(self, repo: LabRepository, registry: dict[int, LabConfig]) -> None:
        self._repo = repo
        self._registry = registry

    async def overdue(self, now: datetime) -> list[OverdueTopic]:
        cutoff = now - timedelta(hours=_IDLE_HOURS)
        rows = await self._repo.overdue_topics(cutoff)
        items: list[OverdueTopic] = []
        for row in rows:
            cfg = self._registry.get(row.lab_id)
            if cfg is None:
                continue
            items.append(
                OverdueTopic(
                    group_id=cfg.group_id,
                    thread_id=row.topic_thread_id,
                    key=f"send:{row.id}",
                    is_deletable=True,
                )
            )
        return items
