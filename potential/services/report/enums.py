"""Report-LOCAL summary-column keys (contract §1.3: shared project enums are NOT
touched; these never leave the report module). Replace the RU-string dict keys in
the summary counting so a column's identity is a type, not a fragile string, and
its RU/UZ label has ONE source (templates.summary, keyed by the enum). Member
definition ORDER == the displayed column order."""

from __future__ import annotations

from enum import Enum, StrEnum, auto


class StatusGlyph(StrEnum):
    """Per-row close status glyphs (StrEnum so a cell value is still the exact
    string — output is byte-identical, locked by the golden snapshot)."""

    OK = "🟢"
    FAIL = "❌"
    REJECT = "🔴"
    DUE_OK = "🟡"
    OVERDUE = "🟠"


class FunnelColumn(Enum):
    NEW = auto()
    BOOKMARK = auto()
    PERIOD = auto()
    COKE = auto()
    ANALYSES = auto()
    TREATMENT = auto()
    DOCTOR_1 = auto()
    DOCTOR_2 = auto()
    DIF = auto()
    FLIGHT_RESCHED = auto()
    FLOWN = auto()


class FailureColumn(Enum):
    CANCELLED = auto()
    PERIOD_REFUSED = auto()
    COKE_STOPPED = auto()
    NO_SHOW = auto()
    NOT_TREATED = auto()
    REJECTED = auto()
    DONOR_REJECTED = auto()
    DIF_SKIPPED = auto()
    NOT_FLOWN = auto()


class ExitColumn(Enum):
    LEFT = auto()        # Ушло
    ARCHIVED = auto()    # 🗑 архив
    RETURNED = auto()    # ↩️ в обзвон
    REASSIGNED = auto()  # 🔄 передано (не потеря)


class ProgramColumn(Enum):
    SURROGATE = auto()        # 🤰 Сурмама
    DONOR = auto()            # 🥚 Донор
    SURROGATE_DONOR = auto()  # 🤰🥚 Сурмама + донор
    NONE = auto()             # — не выбрана
