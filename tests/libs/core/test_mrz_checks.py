"""MRZ candidate-line extraction (fix-3 §4.1 / case-bank C32).

C32 live: the eye transcribed the strip one character short, the brain compared
it to the printed zone, found a mismatch and refused the passport as forged. The
arithmetic could have told it the READING was broken — but only if the raw line
is found first, and the 44-exact matcher `passport_dates._from_mrz` uses never
sees a 43-char misread.
"""

from __future__ import annotations

from libs.core.mrz import verify_td3
from libs.core.passport_dates import mrz_candidate_line

# The eye's output on the C32 photo — 43 chars, one short.
_MISREAD = "AC19315751UZB9210273F2905244271092054009784"
# The same strip, read correctly — 44 chars.
_TRUE = "AC19315751UZB9210273F29052244271092054009784"


def test_the_c32_misread_is_still_found_as_a_candidate() -> None:
    # The whole point: a WRONG-length line must reach the validator, or the
    # brain never learns that its own reading failed.
    assert mrz_candidate_line({"mrz": _MISREAD}) == _MISREAD


def test_a_true_line_is_found_and_verifies() -> None:
    line = mrz_candidate_line({"mrz": _TRUE})
    assert line == _TRUE
    assert verify_td3(line or "").ok is True


def test_the_44_char_line_wins_over_a_longer_neighbour() -> None:
    fields = {"mrz": f"P<UZBKARIMOVA<<AZIZA<<<<<<<<<<<<<<<<<<<<<<<<<\n{_TRUE}"}
    assert mrz_candidate_line(fields) == _TRUE


def test_no_mrz_at_all_is_none() -> None:
    assert mrz_candidate_line({"surname": "SARTBAEVA", "given_name": "AIDA"}) is None


def test_prose_is_not_mistaken_for_a_strip() -> None:
    # Lower case, spaces and punctuation are not MRZ alphabet.
    assert mrz_candidate_line({"note": "passport is fine, no remarks at all"}) is None
