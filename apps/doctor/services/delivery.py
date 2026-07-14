"""Doctor delivery — the composer (pure, T9) and the sender (D6, T10).

`DeliveryItem` is declared here first (T8 posts it through the board seam); the
composer (`compose_delivery`, T9) and the sender (`DoctorDeliveryService`, T10)
fill in the rest of this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class DeliveryItem:
    """One file to deliver into the doctor topic, resolved to kind + storage."""

    file_id: str
    kind: Literal["photo", "document", "video"]
    size_bytes: int | None
    gs_uri: str | None
