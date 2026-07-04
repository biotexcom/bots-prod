"""libs/core/mrz — ICAO 9303 check digits (TD3 + TD1), pure stdlib.

Fixtures = the ICAO 9303 worked specimens verified executable at Plan
(doc `L898902C<`→3, DOB `740812`→2, expiry `120415`→9; TD3 composite 0,
TD1 composite 6). Unknown shape → None (non-blocking by design §4.7).
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from libs.core.mrz import MrzVerdict, check_digit, verify_mrz, verify_td1, verify_td3

_TD3_LINE2 = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"


def test_check_digit_icao_examples() -> None:
    assert check_digit("L898902C<") == "3"
    assert check_digit("740812") == "2"
    assert check_digit("120415") == "9"


def test_td3_specimen_all_ok() -> None:
    v = verify_td3("L898902C36UTO7408122F1204159ZE184226B<<<<<10")
    assert v.ok and v.composite_ok


def test_td3_tampered_doc_number_fails() -> None:
    v = verify_td3("L898902C46UTO7408122F1204159ZE184226B<<<<<10")
    assert not v.doc_number_ok and not v.ok


def test_td1_specimen_all_ok() -> None:
    v = verify_td1("I<UTOD231458907<<<<<<<<<<<<<<<", "7408122F1204159UTO<<<<<<<<<<<6")
    assert v.ok


def test_dispatch_shapes() -> None:
    td3 = (
        "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\n"
        "L898902C36UTO7408122F1204159ZE184226B<<<<<10"
    )
    assert verify_mrz(td3) is not None
    assert verify_mrz("garbage") is None


def test_wrong_length_line_returns_failed_not_raise() -> None:
    v = verify_td3("TOO SHORT")
    assert not v.ok


def test_non_mrz_characters_fail_field_not_raise() -> None:
    # lowercase / punctuation in a field → failed verdict, never an exception
    v = verify_td3("l898902c36uto7408122f1204159ze184226b<<<<<10")
    assert not v.ok


# ---- properties (Post-work /test-quality) ----------------------------------


@given(text=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=200))
@settings(max_examples=200, deadline=None)
def test_verify_mrz_never_raises_on_any_input(text: str) -> None:
    verdict = verify_mrz(text)
    assert verdict is None or isinstance(verdict, MrzVerdict)


@given(field=st.text(alphabet="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ<", max_size=44))
@settings(max_examples=200, deadline=None)
def test_check_digit_is_one_decimal_char_for_mrz_alphabet(field: str) -> None:
    d = check_digit(field)
    assert len(d) == 1 and d.isdigit()


@given(
    pos=st.integers(min_value=0, max_value=8),
    new_digit=st.integers(min_value=0, max_value=9),
)
@settings(max_examples=100, deadline=None)
def test_single_digit_tamper_in_doc_number_always_caught(
    pos: int, new_digit: int
) -> None:
    # The 7-3-1 weights are all coprime with 10, so replacing one DIGIT with a
    # DIFFERENT digit must always flip the doc-number check.
    original = _TD3_LINE2[pos]
    if not original.isdigit() or original == str(new_digit):
        return
    tampered = _TD3_LINE2[:pos] + str(new_digit) + _TD3_LINE2[pos + 1 :]
    v = verify_td3(tampered)
    assert not v.doc_number_ok and not v.ok
