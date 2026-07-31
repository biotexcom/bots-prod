"""Passport date facts computed by CODE (fix-1 #2, harden-skill brain-template.md
Hard rule 4: deterministic math in code, judgment in the brain). Live evidence:
the brain called issue date 06.10.2025 «in the future» while it was in the past — models
are unreliable at temporal arithmetic. Equality comparison (print vs MRZ) stays
brain-side; everything RELATIVE lands here and rides the read_file result as
`date_checks`."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from libs.models.age import age_from_dob

# TD3 (2×44 passport booklet) data-line shape; spans per libs/core/mrz.py.
_MRZ_TD3_LINE2 = re.compile(r"^[A-Z0-9<]{44}$")
# A MRZ-SHAPED line of any plausible length (fix-3 §4.1). The 44-exact matcher
# above is right for reading DATES out of a strip — a wrong-length line has no
# trustworthy spans — but it is blind to exactly the case C32 was about: an eye
# that dropped a character. The validator must SEE that line to be able to say
# «your reading is broken», so the candidate scan is deliberately looser.
_MRZ_CANDIDATE = re.compile(r"^[A-Z0-9<]{25,50}$")
_TD3_LINE_LEN = 44
_DOB_SPAN = slice(13, 19)
_EXPIRY_SPAN = slice(21, 27)

_BIRTH_KEYS = (
    "дата рождения",
    "tug'ilgan",
    "tugilgan",
    "date of birth",
    "birth",
    "dob",  # vision-speed: the perception contract's FIXED key
)
_ISSUE_KEYS = ("дата выдачи", "berilgan", "date of issue", "issue")
_EXPIRY_KEYS = (
    "действителен до",
    "срок действия",
    "amal qilish",
    "muddati",
    "date of expiry",
    "expiry",
    "valid until",
)

_PRINTED_FORMATS = (
    re.compile(r"^(?P<d>\d{2})\.(?P<m>\d{2})\.(?P<y>\d{4})$"),  # dd.mm.yyyy
    re.compile(r"^(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})$"),  # ISO
    re.compile(r"^(?P<d>\d{2})/(?P<m>\d{2})/(?P<y>\d{4})$"),  # dd/mm/yyyy
)


@dataclass(frozen=True, slots=True)
class PassportDateChecks:
    age: int | None
    expired: bool | None
    issue_in_future: bool | None
    date_order_ok: bool | None


def passport_date_checks(
    fields: dict[str, str], *, today: date
) -> PassportDateChecks | None:
    """Ready-made date facts for a passport read. MRZ dates win over printed
    ones (machine strip beats OCR of decorative fonts); an unparseable member
    is None; nothing parseable at all → None (the caller omits the block)."""
    dob, expiry = _from_mrz(fields, today=today)
    printed_dob = _printed(fields, _BIRTH_KEYS)
    printed_issue = _printed(fields, _ISSUE_KEYS)
    printed_expiry = _printed(fields, _EXPIRY_KEYS)
    dob = dob or printed_dob
    expiry = expiry or printed_expiry
    issue = printed_issue  # the MRZ carries NO issue date (TD3)
    if dob is None and expiry is None and issue is None:
        return None
    order_ok: bool | None = None
    if dob is not None and issue is not None and expiry is not None:
        order_ok = dob < issue < expiry
    return PassportDateChecks(
        age=age_from_dob(dob, today=today) if dob is not None else None,
        expired=(expiry < today) if expiry is not None else None,
        issue_in_future=(issue > today) if issue is not None else None,
        date_order_ok=order_ok,
    )


def mrz_candidate_line(fields: dict[str, str]) -> str | None:
    """The RAW MRZ data line a read produced, whatever length it came out at.

    Prefers a 44-char line (a TD3 data line, the shape the check digits are
    defined over); otherwise the longest MRZ-shaped line, so a misread still
    reaches `verify_td3` and comes back red. None = the read transcribed no
    strip at all — absence is a fact, not a failure."""
    best: str | None = None
    for value in fields.values():
        for raw_line in str(value).splitlines():
            line = raw_line.strip()
            if not _MRZ_CANDIDATE.match(line):
                continue
            if len(line) == _TD3_LINE_LEN:
                return line
            if best is None or len(line) > len(best):
                best = line
    return best


def _from_mrz(
    fields: dict[str, str], *, today: date
) -> tuple[date | None, date | None]:
    for value in fields.values():
        for raw_line in str(value).splitlines():
            line = raw_line.strip()
            if _MRZ_TD3_LINE2.match(line) and line[_DOB_SPAN].isdigit():
                return (
                    _yymmdd(line[_DOB_SPAN], pivot_year=today.year),
                    _yymmdd(line[_EXPIRY_SPAN], pivot_year=None),
                )
    return None, None


def _yymmdd(raw: str, *, pivot_year: int | None) -> date | None:
    """YYMMDD → date. pivot_year set (dob): 20YY when YY ≤ today's YY else
    19YY; pivot_year None (expiry): always 20YY."""
    if not raw.isdigit():
        return None
    yy, mm, dd = int(raw[0:2]), int(raw[2:4]), int(raw[4:6])
    century = 2000
    if pivot_year is not None and yy > pivot_year % 100:
        century = 1900
    try:
        return date(century + yy, mm, dd)
    except ValueError:
        return None


def _printed(fields: dict[str, str], keys: tuple[str, ...]) -> date | None:
    for label, value in fields.items():
        low = label.lower()
        if not any(k in low for k in keys):
            continue
        parsed = _parse_printed(str(value).strip())
        if parsed is not None:
            return parsed
    return None


def _parse_printed(raw: str) -> date | None:
    for fmt in _PRINTED_FORMATS:
        if m := fmt.match(raw):
            try:
                return date(int(m["y"]), int(m["m"]), int(m["d"]))
            except ValueError:
                return None
    return None
