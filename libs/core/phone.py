"""Phone helpers shared across projects (DRY — see AD1 design §2a/§2)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

import phonenumbers
from phonenumbers import NumberParseException

SUPPORTED_COUNTRIES: frozenset[str] = frozenset(
    {"UZ", "KZ", "UA", "MD", "RU", "TR", "KG", "GE"},
)
# Language-neutral flag run reused verbatim in the bot's unsupported-country
# message and the manager spec. Order matches webapp COUNTRY_CODES.
SUPPORTED_COUNTRY_FLAGS = "🇺🇿 🇰🇿 🇺🇦 🇲🇩 🇷🇺 🇹🇷 🇰🇬 🇬🇪"


class PhoneFormError(Enum):
    """Why a typed number was refused — maps to a distinct bilingual message."""

    INVALID = "invalid"
    UNSUPPORTED_COUNTRY = "unsupported_country"


@dataclass(frozen=True, slots=True)
class ParsedPhone:
    """A valid number in one of the 8 supported countries, split for the form."""

    iso: str  # ISO-3166 alpha-2, one of SUPPORTED_COUNTRIES
    national: str  # local digits without the country code (form's digits field)
    e164: str  # +998901234567

    def __post_init__(self) -> None:
        # Move the "iso ∈ SUPPORTED_COUNTRIES" invariant from a comment into the
        # type, so a future second construction site can't smuggle an out-of-set
        # country past parse_phone_for_form's gate.
        assert self.iso in SUPPORTED_COUNTRIES, f"unsupported iso: {self.iso!r}"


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
    """Return E.164 (``+998…``) for any *dialable* Uzbek number, else ``None``.

    Accepts input with or without ``+`` and with spaces/dashes (region ``UZ``).
    "Dialable UZ" = country code ``998`` + a plausible length
    (``is_possible_number``), NOT strict operator-prefix validity
    (``is_valid_number``). libphonenumber's UZ metadata omits newer/unknown
    operator codes (e.g. ``96``), so ``is_valid_number`` wrongly rejected real
    ``+998 96…`` numbers; ``is_possible_number`` lets them through while still
    rejecting wrong-length garbage. Foreign numbers (country code != 998) are
    rejected; telephony stays the final arbiter of reachability. Uzbek MOBILE
    and LANDLINE (city/regional) are treated identically — both are dialable.
    Pure: no templates — the caller maps ``None`` to its own bilingual error.
    """
    try:
        parsed = phonenumbers.parse(raw, "UZ")
    except NumberParseException:
        return None
    if not phonenumbers.is_possible_number(parsed):
        return None
    if parsed.country_code != 998:
        return None
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def parse_phone_for_form(raw: str) -> ParsedPhone | PhoneFormError:
    """Parse a manager-typed phone into (country, local digits).

    Accepts input with or without the leading ``+`` (Bug 1) and with spaces /
    dashes. A bare Uzbek mobile (no country code, e.g. ``901234567``) is read
    as UZ FIRST, because the обзвон flow is Uzbekistan-centric and prepending
    ``+`` would otherwise make ``+90…`` (Turkey) hijack a 9-digit local number.
    Returns ``ParsedPhone`` for a supported country, ``UNSUPPORTED_COUNTRY`` for
    a valid number outside the 8, ``INVALID`` for anything unparseable. Pure —
    no templates; the caller maps the error to its own bilingual surface.
    """
    uz = parse_uz_phone(raw)
    if uz is not None:
        return ParsedPhone(iso="UZ", national=uz.removeprefix("+998"), e164=uz)

    candidate = raw.strip()
    if not candidate.startswith("+"):
        candidate = "+" + candidate.lstrip("+")
    try:
        parsed = phonenumbers.parse(candidate, None)
    except NumberParseException:
        return PhoneFormError.INVALID
    if not phonenumbers.is_valid_number(parsed):
        return PhoneFormError.INVALID
    iso = phonenumbers.region_code_for_number(parsed)
    if iso is None or iso not in SUPPORTED_COUNTRIES:
        return PhoneFormError.UNSUPPORTED_COUNTRY
    return ParsedPhone(
        iso=iso,
        national=phonenumbers.national_significant_number(parsed),
        e164=phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164),
    )


def has_uz_number(phones: Iterable[str]) -> bool:
    """True if any phone in the list is a dialable Uzbek number."""
    return any(parse_uz_phone(p) is not None for p in phones)
