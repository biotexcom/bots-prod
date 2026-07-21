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


class FoundBy(StrEnum):
    COLLISION = "collision"
    SELF_REVIEW = "self_review"
    CHECKER = "checker"
    OWNER = "owner"


class RepairStatus(StrEnum):
    OPEN = "open"
    FIXED = "fixed"
    OWNER_REVIEWED = "owner_reviewed"
    REVERTED = "reverted"
    WAITING = "waiting"
    PROPOSAL = "proposal"


class Provenance(StrEnum):
    OWNER = "owner"
    OWN_SESSION = "own_session"
    THIRD_PARTY_TEXT = "third_party_text"


class RotSpeed(StrEnum):
    FAST = "fast"
    MEDIUM = "medium"
    SLOW = "slow"


class GreenTier(StrEnum):
    FACT = "fact"
    MODEL_OPINION = "model_opinion"
