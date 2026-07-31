"""Pure decision helpers for adopting an existing card (LOCKED §6/§20).

They are separate from the service on purpose: the adopt transaction must not
push `create_contact` past the complexity caps, and merge rules this fiddly
deserve tests that need no database at all.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from libs.core.phone import normalize_phone, parse_uz_phone

if TYPE_CHECKING:
    from apps.call_bot.repositories.protocols import PhoneRow
    from apps.call_bot.services.contact_form_service import PhoneUpdate
    from libs.models.contact import Contact
    from libs.models.contact_phone import ContactPhone


@dataclass(frozen=True, slots=True)
class MergedPhones:
    """The final phone set of an adopted card, plus what it cost."""

    rows: list[PhoneRow]
    has_uz_phone: bool
    dropped: int


def merged_fields(form: Mapping[str, object], existing: Contact) -> dict[str, object]:
    """Form value when it is not None, else KEEP what the card already has.

    An adopt must never blank a field the manager simply did not retype.
    """
    return {
        key: value if value is not None else getattr(existing, key, None)
        for key, value in form.items()
    }


class _PhoneFields(Protocol):
    """The five fields both an existing row and an entered update carry."""

    @property
    def phone(self) -> str: ...
    @property
    def country_code(self) -> str: ...
    @property
    def has_telegram(self) -> bool: ...
    @property
    def telegram_username(self) -> str | None: ...
    @property
    def has_whatsapp(self) -> bool: ...


def _to_row(phone: _PhoneFields) -> PhoneRow:
    """Flatten either phone shape to a merge row; `_star_index` sets the ⭐ later."""
    return {
        "phone": phone.phone,
        "country_code": phone.country_code,
        "is_primary": False,
        "has_telegram": phone.has_telegram,
        "telegram_username": phone.telegram_username,
        "has_whatsapp": phone.has_whatsapp,
    }


def _star_index(
    rows: Sequence[PhoneRow], marked: str | None, existing_primary: str | None
) -> int:
    """Which row keeps the ⭐: the manager's mark, else the first Uzbek number,
    else the card's own former primary, else the first row.

    The Uzbek check sits ABOVE the former primary on purpose — the ⭐ marks the
    number the 📞 button dials, and a foreign former ⭐ must not shadow a newly
    gained dialable number (the ⭐-on-Uzbek invariant, `normalize_phones`).
    """
    keys = [normalize_phone(r["phone"]) for r in rows]
    if marked is not None and marked in keys:
        return keys.index(marked)
    for i, row in enumerate(rows):
        if parse_uz_phone(row["phone"]) is not None:
            return i
    if existing_primary is not None and existing_primary in keys:
        return keys.index(existing_primary)
    return 0


def merge_phones(
    existing: Sequence[ContactPhone],
    entered: Sequence[PhoneUpdate],
    *,
    cap: int,
) -> MergedPhones:
    """Existing rows first (flags kept), then the entered numbers that are new.

    Identity is the digit key, so «+998…» and «998…» are one number. The set is
    trimmed to `cap` from the END — an EXISTING number is never lost, only
    entered surplus is discarded, and silently (LOCKED §20). Exactly one ⭐
    survives: the manager's marked number if it is still there, else the first
    Uzbek number, else the card's former primary. `has_uz_phone` is computed
    from the KEPT set, after the trim.
    """
    rows: list[PhoneRow] = [_to_row(p) for p in existing]
    seen = {normalize_phone(p.phone) for p in existing}
    for update in entered:
        key = normalize_phone(update.phone)
        if key in seen:
            continue
        seen.add(key)
        rows.append(_to_row(update))

    dropped = max(0, len(rows) - cap)
    kept = rows[:cap]

    marked = next(
        (normalize_phone(u.phone) for u in entered if u.is_primary),
        None,
    )
    former = next((normalize_phone(p.phone) for p in existing if p.is_primary), None)
    if kept:
        kept[_star_index(kept, marked, former)]["is_primary"] = True

    return MergedPhones(
        rows=kept,
        has_uz_phone=any(parse_uz_phone(r["phone"]) is not None for r in kept),
        dropped=dropped,
    )
