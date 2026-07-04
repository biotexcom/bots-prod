"""ICAO 9303 MRZ check digits — TD3 (passport booklet) + TD1 (ID card).

Pure stdlib (~15 lines of arithmetic): 7-3-1 weights, mod 10, `<`=0,
A..Z=10..35. Verification is NON-blocking by design (1c §4.7) — a failed or
unknown-shape MRZ yields a warning line on the confirm card, never an error.
Spans follow the ICAO 9303 layout verified executable against the official
specimens at Plan (External-API ledger).
"""

from __future__ import annotations

from dataclasses import dataclass

_WEIGHTS = (7, 3, 1)


@dataclass(frozen=True, slots=True)
class MrzVerdict:
    doc_number_ok: bool
    dob_ok: bool
    expiry_ok: bool
    composite_ok: bool

    @property
    def ok(self) -> bool:
        return (
            self.doc_number_ok
            and self.dob_ok
            and self.expiry_ok
            and self.composite_ok
        )


_FAILED = MrzVerdict(
    doc_number_ok=False, dob_ok=False, expiry_ok=False, composite_ok=False
)


def _value(ch: str) -> int:
    if ch == "<":
        return 0
    if ch.isdigit():
        return int(ch)
    return ord(ch) - ord("A") + 10


def check_digit(field: str) -> str:
    total = sum(_value(c) * _WEIGHTS[i % 3] for i, c in enumerate(field))
    return str(total % 10)


def _field_ok(field: str, digit: str) -> bool:
    # Pre-validate the alphabet: anything outside [0-9A-Z<] makes `_value`
    # produce a garbage weight — treat the check as failed, never raise.
    if not all(c == "<" or c.isdigit() or "A" <= c <= "Z" for c in field):
        return False
    return digit.isdigit() and check_digit(field) == digit


def verify_td3(line2: str) -> MrzVerdict:
    """Verify the second (data) line of a 2×44 TD3 MRZ."""
    if len(line2) != 44:
        return _FAILED
    return MrzVerdict(
        doc_number_ok=_field_ok(line2[0:9], line2[9]),
        dob_ok=_field_ok(line2[13:19], line2[19]),
        expiry_ok=_field_ok(line2[21:27], line2[27]),
        composite_ok=_field_ok(
            line2[0:10] + line2[13:20] + line2[21:43], line2[43]
        ),
    )


def verify_td1(line1: str, line2: str) -> MrzVerdict:
    """Verify the first two lines of a 3×30 TD1 MRZ (line 3 has no digits)."""
    if len(line1) != 30 or len(line2) != 30:
        return _FAILED
    return MrzVerdict(
        doc_number_ok=_field_ok(line1[5:14], line1[14]),
        dob_ok=_field_ok(line2[0:6], line2[6]),
        expiry_ok=_field_ok(line2[8:14], line2[14]),
        composite_ok=_field_ok(
            line1[5:30] + line2[0:7] + line2[8:15] + line2[18:29], line2[29]
        ),
    )


def verify_mrz(mrz: str) -> MrzVerdict | None:
    """Dispatch by shape: 2×44 → TD3, 3×30 → TD1, else None (shape unknown,
    non-blocking — the Uzbek ID-card layout is not publicly specified)."""
    lines = [ln.strip() for ln in mrz.splitlines() if ln.strip()]
    if len(lines) == 2 and all(len(ln) == 44 for ln in lines):
        return verify_td3(lines[1])
    if len(lines) == 3 and all(len(ln) == 30 for ln in lines):
        return verify_td1(lines[0], lines[1])
    return None
