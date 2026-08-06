"""Asyncpg-backed `OverdueTopicSource` for the lab topic sweep.

Translates idle `lab_sends` rows into the generic `OverdueTopic` the libs
`TopicService.sweep` consumes. Mapping `lab_id → group_id` goes through the
registry; a row for a lab not in the registry is skipped (its group is unbound).

Two rules live here (lab-one §4.1), picked per row by whether the round is
CLOSED:

- OPEN round — the shipped blanket 12h-idle rule, unchanged: a topic idle past
  it self-heals to the lazy rebuild-on-press (F2-32, the only open path).
- CLOSED round — her room survives the close so the last words can still be
  said, and dies when it has been quiet for 5h AND the manager↔lab exchange is
  finished, or unconditionally at the 48h hygiene ceiling. The ceiling reads
  the CLOSING instant while the quiet clock reads the LATER of close and last
  activity, so a message at t+47h resets the quiet clock but never the ceiling
  (Clarify C12).

The predicate is computed fresh per 15-min tick — there are no armed timers to
cancel, so a new message simply moves the answer (design D1).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Final

from apps.lab.config import LabConfig
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.delivered_refs import DeliveredRefsRepo
from libs.flows.observer_protocols import ProposalStateReader
from libs.topics.topic_service import OverdueTopic

# item 16: idle-topic TTL — 12h in any case; a topic idle past this with no
# activity self-heals to the lazy rebuild-on-press (F2-32: the only open path).
_IDLE_HOURS = 12

# lab-one §4.1 — the closed round's two clocks.
CLOSED_QUIET_HOURS: Final[int] = 5
CLOSED_CEILING_HOURS: Final[int] = 48


def send_id_from_key(key: str) -> int:
    """Inverse of the `send:{id}` topic key — used by the sweep writeback."""
    return int(key.split(":")[1])


class LabOverdueTopicSource:
    __slots__ = ("_delivered", "_proposals", "_registry", "_repo")

    def __init__(
        self,
        repo: LabRepository,
        registry: dict[int, LabConfig],
        *,
        delivered: DeliveredRefsRepo,
        proposals: ProposalStateReader,
    ) -> None:
        self._repo = repo
        self._registry = registry
        self._delivered = delivered
        self._proposals = proposals

    async def overdue(self, now: datetime) -> list[OverdueTopic]:
        # ONE query returning a SUPERSET for both clocks — the quiet cutoff is
        # the loosest of the two, and the ceiling arm needs rows whose activity
        # is recent, so it cannot be expressed by the quiet cutoff alone.
        rows = await self._repo.overdue_topics(
            now - timedelta(hours=CLOSED_QUIET_HOURS),
            now - timedelta(hours=CLOSED_CEILING_HOURS),
        )
        items: list[OverdueTopic] = []
        for row in rows:
            cfg = self._registry.get(row.lab_id)
            if cfg is None:
                continue
            items.append(
                OverdueTopic(
                    group_id=cfg.primary_room.group_id,
                    thread_id=row.topic_thread_id,
                    key=f"send:{row.id}",
                    is_deletable=await self._is_deletable(
                        now,
                        send_id=row.id,
                        group_id=cfg.primary_room.group_id,
                        thread_id=row.topic_thread_id,
                        last_activity_at=row.last_activity_at,
                    ),
                )
            )
        return items

    async def _fresh_activity(self, send_id: int, fallback: datetime) -> datetime:
        """The pre-delete race belt: re-read the clock as LATE as possible.

        Between the candidate query and the verdict the per-row reads take
        time, and a file may land in the room during it — so the quiet arms
        below decide on this value, not on the one the candidate query
        returned. The 48h ceiling deliberately does NOT consult it: activity
        never resets the hygiene ceiling (Clarify C12).

        Residual, stated on purpose (G2): this narrows the window to one sweep
        iteration, it does not close it — a file landing in the same sub-second
        still loses its channel. Its BYTES survive (the intake journals first)
        and the poller dead-letters loudly, so nothing is lost silently.
        Closing it fully would need a lab-specific branch inside the shared
        `TopicService.sweep`, which is not worth the coupling.
        """
        send = await self._repo.get(send_id)
        return fallback if send is None else send.last_activity_at

    async def _is_deletable(
        self,
        now: datetime,
        *,
        send_id: int,
        group_id: int,
        thread_id: int,
        last_activity_at: datetime,
    ) -> bool:
        closed_at = await self._repo.closing_event_at(send_id)
        if closed_at is None:
            fresh = await self._fresh_activity(send_id, last_activity_at)
            return now - fresh >= timedelta(hours=_IDLE_HOURS)
        if now - closed_at >= timedelta(hours=CLOSED_CEILING_HOURS):
            # The hygiene ceiling ignores everything else, on purpose (C12) —
            # including the freshest activity, so it is decided BEFORE the belt.
            return True
        if not await self._exchange_closed(group_id=group_id, thread_id=thread_id):
            return False
        # The belt runs after the slow reads above, so it sees the latest state.
        fresh = await self._fresh_activity(send_id, last_activity_at)
        return now - max(closed_at, fresh) >= timedelta(hours=CLOSED_QUIET_HOURS)

    async def _exchange_closed(self, *, group_id: int, thread_id: int) -> bool:
        """True when nobody is waiting on an answer in this thread: no relay is
        still open, and the manager has not spoken since the lab's last
        confirmed answer. Reads the libs thread-keyed rows, never the
        potential-side fold (design D2)."""
        if await self._proposals.open_relays(group_id, thread_id):
            return False
        manager_at = await self._delivered.latest_manager_msg_at(group_id, thread_id)
        if manager_at is None:
            return True
        relay_at = await self._proposals.latest_confirmed_relay_at(group_id, thread_id)
        return relay_at is not None and manager_at <= relay_at
