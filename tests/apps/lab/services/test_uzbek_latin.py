"""The deterministic Uzbek Latin-script guard (design §4.23-H item 8).

The lab-operator brain leaks a Cyrillic character into its Uzbek line ≈1 run
in 3 (measured live, ф1а belt — on the ф1-after baseline just as on the new
brains), and prose that names the exact failing case verbatim does not stop
it. The guarantee therefore lives in CODE: every character of the stored
operator line is Latin after this guard, always.
"""

from apps.lab.services.uzbek_latin import contains_cyrillic, latinize_uzbek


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
