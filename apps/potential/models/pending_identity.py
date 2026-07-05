"""PendingIdentity — the ⚠️ «жду ответа: та же ли девушка» card flag (1d §D-4.3).

Set by the producer's `record_identity_pending` tool (the manager pressed
✏️+«подожди» on the confrontation screen); cleared by the NEXT
CONTACT_LINK_SUSPECTED for the SAME pair — confirmed True or False both
answer the question.
"""

from __future__ import annotations

from dataclasses import dataclass

from apps.potential.models.identity import MatchKey


@dataclass(frozen=True, slots=True)
class PendingIdentity:
    other_contact_id: int
    matched_on: tuple[MatchKey, ...]
