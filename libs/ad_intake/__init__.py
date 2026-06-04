"""Channel-agnostic ad-intake core (dedup + round-robin), shared by ad channels."""

from __future__ import annotations

from libs.ad_intake.channel import Channel
from libs.ad_intake.models import (
    AdDedupMatch,
    IntakeKind,
    IntakeOutcome,
    ManagerSeat,
)
from libs.ad_intake.protocols import AdIntakeRepo
from libs.ad_intake.repo import AdIntakeRepository
from libs.ad_intake.round_robin import pick_least_recently_assigned
from libs.ad_intake.service import IntakeService

__all__ = [
    "AdDedupMatch",
    "AdIntakeRepo",
    "AdIntakeRepository",
    "Channel",
    "IntakeKind",
    "IntakeOutcome",
    "IntakeService",
    "ManagerSeat",
    "pick_least_recently_assigned",
]
