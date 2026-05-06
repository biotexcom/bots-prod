"""Auto-criteria predicates for the [🗑 В архив] preconfirm step (S17a).

Three boolean predicates that drive the 6-button grid coloring.
Each returns True when the contact meets the condition (button shows blue),
False when it doesn't (button shows red with a popup).

NO PII in logs: only `criteria_codes` may be logged, never raw field values.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from call_bot.models.contact import Contact

_AGE_MIN: Final[int] = 18
_AGE_MAX: Final[int] = 38
_CESAREAN_CAP: Final[int] = 2


def is_age_out_of_range(contact: Contact) -> bool:
    age = contact.age
    return age is not None and not (_AGE_MIN <= age <= _AGE_MAX)


def is_cesarean_too_many(contact: Contact) -> bool:
    count = contact.cesarean_count
    return count is not None and count >= _CESAREAN_CAP


def is_no_children(contact: Contact) -> bool:
    count = contact.children_count
    return count is not None and count == 0
