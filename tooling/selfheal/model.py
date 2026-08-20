"""selfheal vocabularies — closed sets as StrEnum (design D25).

Stored as text with CHECK constraints; a NEW member = enum member + a new
migration widening the CHECK (the machine may ship that via its own
pipeline once built). Open sets (runs.run_type, metrics.name) are plain
text by design — no enum here.
"""

from __future__ import annotations

from enum import StrEnum


class World(StrEnum):
    DEV = "dev"
    PROD = "prod"


class Kind(StrEnum):
    BRAIN = "brain"
    RULE = "rule"
    SKILL = "skill"
    COMMAND = "command"
    HOOK = "hook"
    PACKAGE = "package"
    MEMORY = "memory"
    #: Machine-auxiliary scripts under tooling/** (owner 2026-08-03) —
    #: EXCEPT tooling/selfheal/**: the machine never repairs its own
    #: engine or judges (verify-the-verifier).
    TOOL = "tool"


class FoundBy(StrEnum):
    COLLISION = "collision"
    SELF_REVIEW = "self_review"
    CHECKER = "checker"
    OWNER = "owner"


class RepairStatus(StrEnum):
    OPEN = "open"
    FIXED = "fixed"
    REVERTED = "reverted"
    WAITING = "waiting"
    PROPOSAL = "proposal"
    CLOSED = "closed"
    #: HISTORIC. Planted decoys were retired on 2026-08-17 (owner's call: 0
    #: verifier failures caught, 4 straight "fakes" that named real defects).
    #: Nothing writes this status any more; ~26 rows still carry it and must
    #: stay readable, and it keeps meaning "never a REAL revert" in every
    #: counter (migration 005).
    DECOY = "decoy"
    #: The fix landed as a CANDIDATE riding the shadow ladder: the attempt
    #: succeeded, the repair has not. Neither launchable nor terminal until the
    #: enforce swap or the kill (selfheal-hook-shadow §4.9, migration 008).
    SHADOWING = "shadowing"


class CloseLabel(StrEnum):
    """Why a repair row is terminal — DB-CHECKed from migration 003.

    OUTCOME axis only — the actor lives in `repairs.resolved_by` (010):
    no tracker anywhere multiplies outcome values by actor type.
    """

    BECAME_TASK = "became_task"
    REJECTED = "rejected"
    OBSOLETE = "obsolete"
    #: A commit really landed, by a HUMAN session, outside the machine's own
    #: launch->verify pipeline — the only honest close for engine code the
    #: machine is forbidden to repair itself (migration 010).
    FIXED_BY_HAND = "fixed_by_hand"


class Provenance(StrEnum):
    OWNER = "owner"
    OWN_SESSION = "own_session"
    THIRD_PARTY_TEXT = "third_party_text"


class RotSpeed(StrEnum):
    FAST = "fast"
    MEDIUM = "medium"
    SLOW = "slow"


class Importance(StrEnum):
    CRITICAL = "critical"
    NORMAL = "normal"
