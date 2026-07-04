"""libs/core/mrz — ICAO 9303 check digits (TD3 + TD1), pure stdlib.

Fixtures = the ICAO 9303 worked specimens verified executable at Plan
(doc `L898902C<`→3, DOB `740812`→2, expiry `120415`→9; TD3 composite 0,
TD1 composite 6). Unknown shape → None (non-blocking by design §4.7).
"""

from __future__ import annotations

from libs.core.mrz import check_digit, verify_mrz, verify_td1, verify_td3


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
    v = verify_td1(
        "I<UTOD231458907<<<<<<<<<<<<<<<", "7408122F1204159UTO<<<<<<<<<<<6"
    )
    assert v.ok


def test_dispatch_shapes() -> None:
    td3 = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<\n" \
          "L898902C36UTO7408122F1204159ZE184226B<<<<<10"
    assert verify_mrz(td3) is not None
    assert verify_mrz("garbage") is None


def test_wrong_length_line_returns_failed_not_raise() -> None:
    v = verify_td3("TOO SHORT")
    assert not v.ok


def test_non_mrz_characters_fail_field_not_raise() -> None:
    # lowercase / punctuation in a field → failed verdict, never an exception
    v = verify_td3("l898902c36uto7408122f1204159ze184226b<<<<<10")
    assert not v.ok
