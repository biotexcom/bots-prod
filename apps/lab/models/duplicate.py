"""The cross-contact duplicate hit (fix-2b §4.3) — CODE-derived, never a model
arg. Produced by `LabRepository.foreign_slotted_contact`, consumed by the
`apply_slotting` first gate. Lives in models so the repository never imports
from services (layering: imports point down only)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ForeignDuplicate:
    contact_id: int
    display_name: str
