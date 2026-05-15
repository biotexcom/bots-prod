from enum import StrEnum


class PeriodKind(StrEnum):
    EMPTY = "empty"
    WAITING = "waiting"
    STARTED = "started"
    CANCELLED = "cancelled"


class CokeKind(StrEnum):
    EMPTY = "empty"
    ACTIVE = "active"
    FINISHED = "finished"
    STOPPED = "stopped"
