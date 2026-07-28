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

if TYPE_CHECKING:
    from collections.abc import Mapping

    from apps.potential.repositories.lab_partners_reader import LabPartnersReader
    from libs.doctor_link import DoctorDispatcher, DoctorLinkDuty

_DOCTOR_LINE_LABELS: tuple[tuple[DoctorLinkDuty, str], ...] = (
    ("surrogate_verdict", "surrogate"),
    ("donor_verdict", "donor"),
)


def compose_doctors_line(names: Mapping[DoctorLinkDuty, str]) -> str:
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

        Deliberately UNguarded (fix-6 Post-work, three reviewers concurring):
        `doctor_names()` is a pure read of the boot-time registry snapshot —
        no I/O, nothing transient to degrade from — so the only thing a catch
        here could swallow is a real bug, which must propagate loudly instead
        (`error-handling.md` §5: never bare `except Exception` for
        degradation; the old catch also logged at DEBUG, a level prod never
        emits).
        """
        return compose_doctors_line(await self._doctors.doctor_names())
