"""№3: the confrontation is ONE rich message, and the layout is the owner's.

Queue §3 is the single source — he iterated ~20 probes to it on 2026-08-04 and
named THIRTEEN real cases the fix must render. All thirteen are the matrix
below; the wording rule (C20) gets its own tests because it is the half a future
reader is most likely to "improve".
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date

import pytest
from aiogram.types import (
    InputRichBlockDetails,
    InputRichBlockParagraph,
    InputRichBlockPhoto,
)

from apps.potential.features.potential_pipeline.render.identity_confrontation import (
    ConfrontationCandidate,
    build_identity_confrontation,
    matched_line,
)
from libs.core.i18n import _lang_var

_PHOTO = "AgACAgIAAxkBAAI-passport"
_DOB = date(2001, 7, 19)
_PHONE = "998 90 000 03 03"


@pytest.fixture(autouse=True)
def ru() -> Iterator[None]:
    token = _lang_var.set("ru")
    try:
        yield
    finally:
        _lang_var.reset(token)


def _c(
    number: int = 1,
    *,
    name: str | None = "Гулнора",
    matched_on: tuple[str, ...] = ("passport_no",),
    photo: str | None = _PHOTO,
    dob: date | None = _DOB,
    phone: str | None = _PHONE,
    contact_id: int | None = None,
) -> ConfrontationCandidate:
    return ConfrontationCandidate(
        number=number,
        contact_id=contact_id if contact_id is not None else 100 + number,
        name=name,
        matched_on=matched_on,  # type: ignore[arg-type]  # MatchKey literals
        matched_phone=phone,
        dob=dob,
        photo_file_id=photo,
    )


def _details(msg: object) -> list[InputRichBlockDetails]:
    blocks = msg.blocks  # type: ignore[attr-defined]
    return [b for b in blocks if isinstance(b, InputRichBlockDetails)]


def _paragraph_texts(msg: object) -> list[object]:
    blocks = msg.blocks  # type: ignore[attr-defined]
    return [b.text for b in blocks if isinstance(b, InputRichBlockParagraph)]


# ---- the 13 probed cases -----------------------------------------------------

_CASES: list[tuple[str, list[ConfrontationCandidate], int, str]] = [
    (
        "1 passport № only",
        [_c(matched_on=("passport_no",))],
        1,
        "Совпадает: номер паспорта",
    ),
    ("2 dob only", [_c(matched_on=("dob",))], 1, "Совпадает: день рождения"),
    (
        "3 phone only, she HAS a passport",
        [_c(matched_on=("phone",))],
        1,
        f"Совпадает: {_PHONE}",
    ),
    (
        "4 phone only, NO passport",
        [_c(matched_on=("phone",), photo=None)],
        1,
        f"Совпадает: {_PHONE}",
    ),
    (
        "5 passport+dob",
        [_c(matched_on=("passport_no", "dob"))],
        1,
        "Совпадает: номер паспорта, день рождения",
    ),
    (
        "6 passport+phone",
        [_c(matched_on=("passport_no", "phone"))],
        1,
        f"Совпадает: номер паспорта, {_PHONE}",
    ),
    (
        "7 dob+phone, no passport",
        [_c(matched_on=("dob", "phone"), photo=None)],
        1,
        f"Совпадает: 19.07.2001, {_PHONE}",
    ),
    (
        "8 all three",
        [_c(matched_on=("passport_no", "dob", "phone"))],
        1,
        f"Совпадает: номер паспорта, день рождения, {_PHONE}",
    ),
    (
        "9 trashed girl whose passport photo survived",
        [_c(name="Муслима", matched_on=("passport_no",))],
        1,
        "Совпадает: номер паспорта",
    ),
    (
        "10 trashed girl with no photo",
        [_c(name="Муслима", matched_on=("dob",), photo=None)],
        1,
        "Совпадает: 19.07.2001",
    ),
    (
        "11 two candidates (the live case)",
        [
            _c(1, matched_on=("passport_no",)),
            _c(2, name="Муслима", matched_on=("phone",)),
        ],
        2,
        "Совпадает: номер паспорта",
    ),
    (
        "12 three at once — live + no-passport + trashed",
        [
            _c(1, matched_on=("passport_no",)),
            _c(2, name="Зилола", matched_on=("phone",), photo=None),
            _c(3, name="Муслима", matched_on=("dob",)),
        ],
        3,
        "Совпадает: номер паспорта",
    ),
    (
        "13 ten (the cap — button rows of five)",
        [_c(i, name=f"Девушка {i}", matched_on=("passport_no",)) for i in range(1, 11)],
        10,
        "Совпадает: номер паспорта",
    ),
]


@pytest.mark.parametrize(
    ("case", "candidates", "expected_blocks", "first_line"),
    _CASES,
    ids=[c[0] for c in _CASES],
)
def test_the_thirteen_probed_cases_render(
    case: str,
    candidates: list[ConfrontationCandidate],
    expected_blocks: int,
    first_line: str,
) -> None:
    msg, kb = build_identity_confrontation(
        passport_name="МУСЛИМА", candidates=candidates
    )

    details = _details(msg)
    assert len(details) == expected_blocks, case
    # Every candidate block is COLLAPSED and its summary is «N. Имя», PLAIN.
    for i, block in enumerate(details, start=1):
        assert block.is_open is False
        assert isinstance(block.summary, str)
        assert block.summary.startswith(f"{i}. ")
    assert details[0].blocks[0].text == first_line  # type: ignore[union-attr]
    # The keyboard: numbers five per row, «✖️ Совпадений нет» alone at the end.
    number_rows = kb.inline_keyboard[:-1]
    assert all(len(row) <= 5 for row in number_rows)
    assert sum(len(row) for row in number_rows) == expected_blocks
    assert len(kb.inline_keyboard[-1]) == 1
    assert kb.inline_keyboard[-1][0].text == "✖️ Совпадений нет"


# ---- the wording rule (C20) --------------------------------------------------


def test_the_matched_line_never_prints_a_value_the_photo_shows() -> None:
    """With her passport on screen, naming the field is enough — printing the
    number and the date beside the picture that shows them is the noise the
    owner cut."""
    line = matched_line(_c(matched_on=("passport_no", "dob")))

    assert line == "Совпадает: номер паспорта, день рождения"
    assert "19.07.2001" not in line


def test_the_matched_line_prints_raw_values_when_no_photo_is_shown() -> None:
    line = matched_line(_c(matched_on=("dob", "phone"), photo=None))

    assert line == f"Совпадает: 19.07.2001, {_PHONE}"


def test_the_word_telefon_never_appears() -> None:
    """A phone is always digits, never «телефон: …» — across all 13 cases."""
    for _case, candidates, _n, _first in _CASES:
        msg, _kb = build_identity_confrontation(
            passport_name="МУСЛИМА", candidates=candidates
        )
        for block in _details(msg):
            text = block.blocks[0].text  # type: ignore[union-attr]
            assert "телефон" not in str(text).lower()


def test_the_candidates_name_never_appears_among_the_matches() -> None:
    """The search does not match on names at all; she reads the name in the
    summary."""
    line = matched_line(_c(name="Гулнора", matched_on=("passport_no", "phone")))

    assert "Гулнора" not in line


def test_a_document_stored_passport_is_excluded_from_the_photo_block() -> None:
    """The T4 rule applied: `InputRichBlockPhoto` takes an `InputMediaPhoto`, so
    a passport stored under a DOCUMENT id must never ride it. The caller resolves
    the kind and passes None — the candidate simply shows no picture."""
    msg, _kb = build_identity_confrontation(
        passport_name="МУСЛИМА", candidates=[_c(matched_on=("dob",), photo=None)]
    )

    block = _details(msg)[0]
    assert not any(isinstance(b, InputRichBlockPhoto) for b in block.blocks)


def test_a_photo_candidate_carries_its_picture_inside_its_own_block() -> None:
    msg, _kb = build_identity_confrontation(
        passport_name="МУСЛИМА", candidates=[_c(matched_on=("passport_no",))]
    )

    photos = [b for b in _details(msg)[0].blocks if isinstance(b, InputRichBlockPhoto)]
    assert len(photos) == 1
    assert photos[0].photo.media == _PHOTO


# ---- the header and the tail -------------------------------------------------


def test_the_name_is_the_only_bold_node() -> None:
    msg, _kb = build_identity_confrontation(
        passport_name="МУСЛИМА", candidates=[_c()]
    )

    dumped = msg.model_dump(exclude_none=True)
    bolds = _collect_bold(dumped)
    assert bolds == ["МУСЛИМА"]


def _collect_bold(node: object) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        if node.get("type") == "bold":
            found.append(str(node.get("text")))
        for value in node.values():
            found.extend(_collect_bold(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(_collect_bold(item))
    return found


def test_the_header_says_no_passport_number_and_no_dob() -> None:
    """«the manager just sent that photo, it is above» — queue §3."""
    msg, _kb = build_identity_confrontation(
        passport_name="МУСЛИМА", candidates=[_c()]
    )

    header = _paragraph_texts(msg)[0]
    assert header == ["Прочитал паспорт: ", header[1], "."]  # type: ignore[index]
    assert "19.07.2001" not in str(header)


@pytest.mark.parametrize(
    ("n", "expected"),
    [
        (1, "Похожая девушка одна:"),
        (2, "Похожих девушек две:"),
        (3, "Похожих девушек три:"),
        (10, "Похожих девушек десять:"),
    ],
)
def test_the_count_is_spoken_in_words(n: int, expected: str) -> None:
    msg, _kb = build_identity_confrontation(
        passport_name="МУСЛИМА",
        candidates=[_c(i, name=f"Д{i}") for i in range(1, n + 1)],
    )

    assert _paragraph_texts(msg)[1] == expected


def test_nothing_follows_the_last_candidate() -> None:
    """No how-to-answer instructions, no next-step summary (queue §3)."""
    msg, _kb = build_identity_confrontation(
        passport_name="МУСЛИМА", candidates=[_c(1), _c(2, name="Муслима")]
    )

    blocks = msg.blocks or []
    assert isinstance(blocks[-1], InputRichBlockDetails)
    assert len(blocks) == 2 + 2  # header, count, two candidates — and no more


def test_a_nameless_candidate_still_gets_a_pressable_summary() -> None:
    msg, kb = build_identity_confrontation(
        passport_name="МУСЛИМА", candidates=[_c(name=None)]
    )

    assert _details(msg)[0].summary == "1. без имени"
    assert kb.inline_keyboard[0][0].text == "1"


def test_the_uz_branch_renders(monkeypatch: pytest.MonkeyPatch) -> None:
    """`templates.md` §11 — every manager-facing string has its Uzbek half."""
    token = _lang_var.set("uz")
    try:
        msg, kb = build_identity_confrontation(
            passport_name="MUSLIMA", candidates=[_c(matched_on=("passport_no",))]
        )
        header = _paragraph_texts(msg)[0]
        assert header[0] == "Pasportni o'qidim: "  # type: ignore[index]
        assert _paragraph_texts(msg)[1] == "O'xshash qiz bitta:"
        assert _details(msg)[0].blocks[0].text == "Mos keladi: pasport raqami"  # type: ignore[union-attr]
        assert kb.inline_keyboard[-1][0].text == "✖️ Mos kelmadi"
    finally:
        _lang_var.reset(token)


def test_every_confrontation_string_has_its_uz_half() -> None:
    """`templates.md` §11: a manager-facing templates module carries a UZ-branch
    test. Both halves must be non-empty AND different — a copied Russian string
    would pass a mere «not empty» check while showing her Russian."""
    from apps.potential.features.potential_pipeline.templates.identity_confrontation import (  # noqa: E501
        ConfrontationTemplates as T,
    )

    calls = (
        T.read_passport_prefix,
        T.matched_prefix,
        T.field_passport_no,
        T.field_dob,
        T.unknown_name,
        T.btn_no_match,
        T.toast_already_answered,
        T.toast_linked,
        T.toast_refuted,
    )
    for call in calls:
        ru_token = _lang_var.set("ru")
        ru = call()
        _lang_var.reset(ru_token)
        uz_token = _lang_var.set("uz")
        uz = call()
        _lang_var.reset(uz_token)
        assert ru and uz, call.__name__
        assert ru != uz, f"{call.__name__} shows Russian to an Uzbek manager"

    for n in (1, 2, 10):
        uz_token = _lang_var.set("uz")
        counted = T.similar_count(n)
        _lang_var.reset(uz_token)
        assert "O'xshash" in counted
