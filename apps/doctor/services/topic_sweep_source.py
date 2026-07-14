"""Asyncpg-backed `OverdueTopicSource` for the doctor topic sweep (idle-topic
recreate/cleanup lifecycle — design §4.6).

Translates idle `doctor_cases` rows into the generic `OverdueTopic` the libs
`TopicService.sweep` consumes. The case's doctor → its group via the registry; a
case whose doctor is unbound is skipped (and logged — never a silent drop). A
`pending_question` case is already excluded by the repo's query predicate (backed
by the matching partial index `idx_doctor_cases_sweep`; in ф4 it is always false).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

import structlog

from libs.topics.topic_service import OverdueTopic

if TYPE_CHECKING:
    from apps.doctor.config import DoctorRegistry
    from apps.doctor.repositories.case_repo import DoctorCaseRepository

logger = structlog.get_logger(__name__)

_IDLE_HOURS = 12  # same idle TTL as the lab (parity)


def case_id_from_key(key: str) -> int:
    """Inverse of the `case:{id}` topic key — used by the sweep writeback."""
    return int(key.split(":")[1])


class DoctorOverdueTopicSource:
    """Yields the doctor personal topics idle past the 12 h TTL."""

    __slots__ = ("_case_repo", "_registry")

    def __init__(
        self, case_repo: DoctorCaseRepository, registry: DoctorRegistry
    ) -> None:
        self._case_repo = case_repo
        self._registry = registry

    async def overdue(self, now: datetime) -> list[OverdueTopic]:
        """Map every idle case with a live topic to a deletable OverdueTopic."""
        cutoff = now - timedelta(hours=_IDLE_HOURS)
        rows = await self._case_repo.overdue_topics(cutoff)
        items: list[OverdueTopic] = []
        for row in rows:
            group_id = self._group_for_doctor(row.doctor_id)
            if group_id is None:
                # Registry drift (duty deactivated) — the topic can't be routed
                # to a group, so it is skipped this sweep. Log it (never a silent
                # drop) so the stuck topic is visible, mirroring the dispatch side.
                logger.warning(
                    "doctor_topic_sweep_unbound_doctor",
                    case_id=row.case_id,
                    doctor_id=row.doctor_id,
                )
                continue
            items.append(
                OverdueTopic(
                    group_id=group_id,
                    thread_id=row.topic_thread_id,
                    key=f"case:{row.case_id}",
                    is_deletable=True,
                )
            )
        return items

    def _group_for_doctor(self, doctor_id: int) -> int | None:
        for duty in self._registry.duties:
            if duty.doctor_id == doctor_id:
                return duty.tg_group_id
        return None
