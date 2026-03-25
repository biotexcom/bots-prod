"""Domain enums for visa-bot — values match DB CHECK constraints exactly."""

from enum import StrEnum

__all__ = [
    "Country",
    "ExtensionType",
    "FinishReason",
    "GirlStatus",
    "ProgramStatus",
    "StaySource",
]


class Country(StrEnum):
    """Countries tracked by visa bot."""

    UA = "ua"
    MD = "md"
    UZ = "uz"


class GirlStatus(StrEnum):
    """Girl lifecycle status."""

    ACTIVE = "active"
    ARCHIVED = "archived"
    PAUSED = "paused"


class FinishReason(StrEnum):
    """Reason for finishing/archiving a girl."""

    COMPLETED = "completed"
    BLACKLISTED = "blacklisted"
    PAUSED = "paused"


class ExtensionType(StrEnum):
    """Type of stay extension (UA only)."""

    DMS_EXTENSION = "dms_extension"
    DEPORTATION = "deportation"
    RESIDENCE_PERMIT = "residence_permit"


class StaySource(StrEnum):
    """How the stay record was created."""

    PHOTO = "photo"
    MANUAL = "manual"


class ProgramStatus(StrEnum):
    """Status of a surrogacy program."""

    ACTIVE = "active"
    BORN = "born"
    MISCARRIAGE = "miscarriage"
