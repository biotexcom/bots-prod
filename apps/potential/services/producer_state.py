"""The 🧪 producer dialog's STATE blocks, in one place.

The first turn's STATE carries two code-composed blocks: the active labs and —
since fix-6 T5c — the clinic's doctors by name. Both are pure lookups feeding
the same prompt section, so they arrive through ONE injected source: the dialog
handler stays inside the DI dep cap (`handlers.md` §2 — «6+ FromDishka means too
many responsibilities; extract a coordinator service») and the two STATE lines
get a single home instead of two ad-hoc fetches in a handler.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import structlog

if TYPE_CHECKING:
    from collections.abc import Mapping

    from apps.potential.repositories.lab_partners_reader import LabPartnersReader
    from libs.doctor_link import DoctorDispatcher

logger = structlog.get_logger(__name__)

_DOCTOR_LINE_LABELS: tuple[tuple[str, str], ...] = (
    ("surrogate_verdict", "surrogate"),
    ("donor_verdict", "donor"),
)


def compose_doctors_line(names: Mapping[str, str]) -> str:
    """The `doctors:` STATE line — the clinic's doctors per program, by name.

    Empty mapping → empty string, and the caller omits the line entirely: an
    unseeded dev stand must never ship a dangling header.
    """
    parts = [
        f"{label} — {names[duty]}"
        for duty, label in _DOCTOR_LINE_LABELS
        if names.get(duty)
    ]
    return f"doctors: {' · '.join(parts)}" if parts else ""


class ProducerStateSource:
    """Composes the producer first turn's code-side STATE blocks."""

    __slots__ = ("_doctors", "_labs")

    def __init__(self, labs: LabPartnersReader, doctors: DoctorDispatcher) -> None:
        self._labs = labs
        self._doctors = doctors

    async def labs_lines(self) -> str:
        """The active labs, one per line — `- <id> · <name> · <address>`."""
        labs = await self._labs.active_labs()
        return (
            "\n".join(
                f"- {r.id} · {r.name}" + (f" · {r.address}" if r.address else "")
                for r in labs
            )
            or "- (no active labs)"
        )

    async def doctors_line(self) -> str:
        """The `doctors:` line, or "" when the registry has nothing seeded.

        A registry hiccup degrades to no line and a DEBUG note: a cosmetic STATE
        line must never kill a live dialog.
        """
        try:
            return compose_doctors_line(await self._doctors.doctor_names())
        except Exception:  # cosmetic STATE line — never fatal
            logger.debug("producer_doctor_names_unavailable")
            return ""
