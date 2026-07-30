"""The dates a checklist card's header shows (fix-3 §4.10, item j).

The rule the owner set is one line: every surface shows the date of the
DEFINING FACT — the planned day while she is expected, the day she CAME once
she arrived, the day the collection finished when it did, the MISSED day on a
no-show (never the day the operator got round to pressing it), the decision day
on a cancel.

The two dates that are not on the send row live here: `closed_at` and `came_on`
are derived from `lab_events`, and five render sites need them. `collected_on`
is deliberately absent — the snapshot the renderer already holds stamps it
itself (`LabSnapshot.collected_at`), and a second source for one fact could
only ever disagree with it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING

from apps.lab.models.enums import LabSendStatus
from libs.core.timezone import TASHKENT

if TYPE_CHECKING:
    from apps.lab.models.send import LabSend
    from apps.lab.repositories.lab_repo import LabRepository


@dataclass(frozen=True, slots=True)
class CardDates:
    """The header's date inputs — absent (`None`) means «not applicable or not
    known yet», and the render falls down its own fallback ladder."""

    closed_at: date | None = None
    came_on: date | None = None


NO_CARD_DATES = CardDates()


async def card_dates_for(repo: LabRepository, send: LabSend) -> CardDates:
    """Resolve the header dates for ONE send — the only place that decides
    which lab_events row a given status needs (and converts it to the manager's
    Tashkent day, `timezone.md`). A live send needs no close date; a send she
    never reached needs no came date, so neither is queried for nothing."""
    closed_at: date | None = None
    came_on: date | None = None
    if send.status in (LabSendStatus.NO_SHOW, LabSendStatus.CANCELLED):
        closed_ts = await repo.closed_at(send.id)
        closed_at = closed_ts.astimezone(TASHKENT).date() if closed_ts else None
    if send.status is LabSendStatus.ARRIVED:
        came_ts = await repo.came_at(send.id)
        came_on = came_ts.astimezone(TASHKENT).date() if came_ts else None
    return CardDates(closed_at=closed_at, came_on=came_on)
