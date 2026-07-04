"""display_age — the ONE age helper for BOTH projects' renders (1c §4.7).

A passport-linked contact has `date_of_birth` (authoritative); the age is then
computed for the Tashkent business day. A passport-less contact keeps showing
the stored anketa `age`. The `contacts.age` COLUMN is never touched by the
passport flow (plan C9)."""

from __future__ import annotations

from datetime import date

from libs.core.timezone import business_today
from libs.models.contact import Contact


def display_age(contact: Contact, *, today: date | None = None) -> int | None:
    """Age from date_of_birth when present (Tashkent business day), else the
    stored anketa age. `today` override for tests (timezone.md calendar
    pattern)."""
    dob = contact.date_of_birth
    if dob is None:
        return contact.age
    t = today if today is not None else business_today()
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))
