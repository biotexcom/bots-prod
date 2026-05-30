"""Phone helpers shared across projects (DRY — see AD1 design §2a/§2)."""

from __future__ import annotations

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberType

_UZ_MOBILE_TYPES = frozenset(
    {PhoneNumberType.MOBILE, PhoneNumberType.FIXED_LINE_OR_MOBILE},
)


def normalize_phone(raw: str) -> str:
    """Strip spaces, dashes and the leading ``+`` → digit-only storage/lookup form.

    Canonical home for the digit-only normalization already copy-pasted in
    three call-sites (``contact_phone_repo``, ``add_contact``,
    ``call_service``). Those are migration targets for a SEPARATE phase: two of
    them currently only ``lstrip("+")`` because their inputs are already
    space/dash-free, so delegating here is safe but adds defensive stripping —
    verify each site at migration. Spaces and dashes are removed BEFORE the
    leading ``+`` so the output never starts with ``+`` even on pathological
    input like ``"-+"`` (a dash hiding a ``+``); the literal
    ``lstrip("+")``-first order would leak that ``+`` through.

    ``contact_phones`` stores digits WITHOUT ``+``, so
    ``normalize_phone(parse_uz_phone(raw))`` yields the stored form.
    """
    return raw.replace(" ", "").replace("-", "").lstrip("+")


def parse_uz_phone(raw: str) -> str | None:
    """Return E.164 (``+998…``) for a valid Uzbek MOBILE number, else ``None``.

    Accepts input with or without ``+`` and with spaces/dashes (region ``UZ``).
    Rejects foreign numbers (country code != 998), pure landlines, and
    garbage. ``FIXED_LINE_OR_MOBILE`` is accepted because some UZ mobile
    prefixes classify as that ambiguous type — requiring strictly ``MOBILE``
    would wrongly reject valid mobiles (AD1 design P4). Pure: no templates —
    the caller maps ``None`` to its own bilingual error.
    """
    try:
        parsed = phonenumbers.parse(raw, "UZ")
    except NumberParseException:
        return None
    if not phonenumbers.is_valid_number(parsed):
        return None
    if parsed.country_code != 998:
        return None
    if phonenumbers.number_type(parsed) not in _UZ_MOBILE_TYPES:
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
