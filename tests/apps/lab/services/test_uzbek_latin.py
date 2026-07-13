"""The deterministic Uzbek Latin-script guard (design §4.23-H item 8).

The lab-operator brain leaks a Cyrillic character into its Uzbek line ≈1 run
in 3 (measured live, ф1а belt — on the ф1-after baseline just as on the new
brains), and prose that names the exact failing case verbatim does not stop
it. The guarantee therefore lives in CODE: every character of the stored
operator line is Latin after this guard, always.
"""

import unicodedata

from hypothesis import given, settings
from hypothesis import strategies as st

from apps.lab.services.uzbek_latin import contains_cyrillic, latinize_uzbek

# Both the generator and the oracle come from `unicodedata`, never from the
# module's own range table: an oracle built from the implementation's own
# notion of «Cyrillic» shares its blind spots and can only ever confirm them.
# That is exactly how the U+0500+ leak survived the first, hand-picked tests.
_ALL_CYRILLIC = [
    chr(cp) for cp in range(0x110000) if "CYRILLIC" in unicodedata.name(chr(cp), "")
]
_cyrillic = st.sampled_from(_ALL_CYRILLIC)
_latin = st.characters(min_codepoint=32, max_codepoint=126)
_mixed = st.text(alphabet=st.one_of(_cyrillic, _latin), max_size=80)


def _cyrillic_free(text: str) -> bool:
    return not any("CYRILLIC" in unicodedata.name(ch, "") for ch in text)


@given(_mixed)
@settings(max_examples=400)
def test_property_output_never_carries_cyrillic(text: str) -> None:
    # The guard's whole contract, stated absolutely in its docstring, in
    # intake.md and in the brain rule: zero Cyrillic leaves, whatever came in.
    assert _cyrillic_free(latinize_uzbek(text))


@given(_mixed)
@settings(max_examples=200)
def test_property_latinize_is_idempotent(text: str) -> None:
    once = latinize_uzbek(text)
    assert latinize_uzbek(once) == once


@given(st.text(alphabet=_latin, max_size=80))
@settings(max_examples=200)
def test_property_latin_input_is_never_touched(text: str) -> None:
    assert latinize_uzbek(text) == text


def test_mixed_script_word_is_fixed() -> None:
    # The live leak the ф1а belt caught twice: the Uzbek word «blanki» typed
    # with Cyrillic letters mid-word.
    assert (
        latinize_uzbek("UQT + ESR bланki — barcha ko'rsatkichlar me'yorda")
        == "UQT + ESR blanki — barcha ko'rsatkichlar me'yorda"
    )


def test_copied_cyrillic_abbreviation_is_latinized() -> None:
    # The other live leak: the form's own «(ОАК)» echoed beside the
    # transliteration.
    assert latinize_uzbek("UQT (ОАК) + ESR") == "UQT (OAK) + ESR"


def test_uzbek_specific_letters() -> None:
    assert latinize_uzbek("Ўзбекча ҳарф қоғоз ғоя") == "O'zbekcha harf qog'oz g'oya"


def test_digraphs_and_case() -> None:
    assert latinize_uzbek("Шифокор чақирди") == "Shifokor chaqirdi"
    assert latinize_uzbek("ШИФОКОР") == "SHIFOKOR"


def test_pure_latin_is_untouched() -> None:
    line = "Qalqonsimon bez gormonlari: TTG, T4 erkin — barchasi me'yorda"
    assert latinize_uzbek(line) == line


def test_result_never_carries_cyrillic() -> None:
    # The guard's whole contract: zero Cyrillic survives, whatever comes in —
    # including codepoints outside the mapped alphabets.
    ugly = "ОАК љ ђ Ѕ bланки мМЕ/л ёқўғҳ"
    out = latinize_uzbek(ugly)
    assert not contains_cyrillic(out), out


def test_contains_cyrillic_detects_single_letter() -> None:
    assert contains_cyrillic("bланki")
    assert not contains_cyrillic("blanki — me'yorda")
