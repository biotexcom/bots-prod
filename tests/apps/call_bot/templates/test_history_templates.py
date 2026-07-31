"""The ONE-accordion history block (LOCKED §11/§12/§13) — RU and UZ."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from apps.call_bot.features.trainee.templates.history import (
    HISTORY_MAX_CHARS,
    HistoryTemplates,
    render_history_block,
)
from apps.call_bot.models.history_entry import HistoryEntry, HistoryEntryKind
from libs.core.i18n import _lang_var

_CYRILLIC = re.compile(r"[а-яА-ЯёЁ]")

# The real production entry of contact 24067 (2026-07-28), abridged the way the
# owner's mockup shows it. Bold markers are what md_to_telegram_html converts.
_REASON_RU = (
    "у пациентки очень выраженный **аденомиоз матки** — по видеозаписи УЗИ"
    " (выполненного некачественно) брать её в программу нельзя."
)
_REASON_UZ = (
    "Bemorda juda aniq ifodalangan **bachadon adenomiozi** — UZI videoyozuvi"
    " (sifatsiz bajarilgan) bo'yicha uni dasturga olib bo'lmaydi."
)


def _disposition(day: int, month: int, value: str) -> HistoryEntry:
    return HistoryEntry(
        happened_at=datetime(2026, month, day, 9, 0, tzinfo=UTC),
        kind=HistoryEntryKind.DISPOSITION,
        disposition=value,
        criteria=(),
        full_ru="",
        full_uz="",
    )


def _archive_text(day: int, month: int, ru: str, uz: str) -> HistoryEntry:
    return HistoryEntry(
        happened_at=datetime(2026, month, day, 9, 0, tzinfo=UTC),
        kind=HistoryEntryKind.ARCHIVE_TEXT,
        disposition=None,
        criteria=(),
        full_ru=ru,
        full_uz=uz,
    )


def _archive_criteria(day: int, month: int, code: str) -> HistoryEntry:
    return HistoryEntry(
        happened_at=datetime(2026, month, day, 9, 0, tzinfo=UTC),
        kind=HistoryEntryKind.ARCHIVE_CRITERIA,
        disposition=None,
        criteria=(code,),
        full_ru="",
        full_uz="",
    )


class TestRenderHistoryBlockRu:
    def test_renders_the_owner_mockup(self) -> None:
        _lang_var.set("ru")
        block = render_history_block(
            [
                _disposition(19, 6, "rejected"),
                _archive_text(28, 7, _REASON_RU, _REASON_UZ),
            ]
        )

        assert block == (
            "♻️ История\n"
            "<blockquote expandable><b>19 июня 2026</b> — 👎 Не интересно\n"
            "\n"
            "<b>28 июля 2026</b> — 🗑 Архив: у пациентки очень выраженный"
            " <b>аденомиоз матки</b> — по видеозаписи УЗИ (выполненного"
            " некачественно) брать её в программу нельзя.</blockquote>"
        )

    def test_the_header_sits_outside_exactly_one_blockquote(self) -> None:
        _lang_var.set("ru")
        block = render_history_block(
            [_disposition(19, 6, "rejected"), _disposition(20, 6, "wrong_gender")]
        )

        assert block.count("<blockquote expandable>") == 1
        assert block.count("</blockquote>") == 1
        assert block.index("♻️ История") < block.index("<blockquote")

    def test_a_criterion_archive_is_one_line(self) -> None:
        _lang_var.set("ru")
        block = render_history_block([_archive_criteria(20, 6, "age_out_of_range")])

        assert "<b>20 июня 2026</b> — 🗑 Архив: возраст" in block

    def test_a_bare_archive_renders_the_prefix_alone(self) -> None:
        _lang_var.set("ru")
        entry = HistoryEntry(
            happened_at=datetime(2026, 6, 20, 9, 0, tzinfo=UTC),
            kind=HistoryEntryKind.ARCHIVE_BARE,
            disposition=None,
            criteria=(),
            full_ru="",
            full_uz="",
        )

        assert "<b>20 июня 2026</b> — 🗑 Архив</blockquote>" in render_history_block(
            [entry]
        )

    def test_a_stray_angle_bracket_is_escaped_not_emitted(self) -> None:
        _lang_var.set("ru")
        block = render_history_block(
            [_archive_text(28, 7, "давление <120 в норме", "bosim <120")]
        )

        assert "&lt;120" in block
        assert "<120" not in block

    def test_empty_history_renders_nothing(self) -> None:
        _lang_var.set("ru")
        assert render_history_block([]) == ""


class TestRenderHistoryBlockUz:
    def test_every_part_switches_together(self) -> None:
        # «история может быть на узбекском полностью, всё» — owner 2026-07-30.
        _lang_var.set("uz")
        block = render_history_block(
            [
                _disposition(19, 6, "rejected"),
                _archive_text(28, 7, _REASON_RU, _REASON_UZ),
            ]
        )
        _lang_var.set("ru")

        assert "♻️ Tarix" in block
        assert "19 iyun 2026" in block
        assert "28 iyul 2026" in block
        assert "👎 Qiziq emas" in block
        assert "bachadon adenomiozi" in block
        assert not _CYRILLIC.search(block), "a half-Russian block is a defect"

    def test_criterion_labels_are_uzbek(self) -> None:
        _lang_var.set("uz")
        block = render_history_block(
            [
                _archive_criteria(20, 6, "age_out_of_range"),
                _archive_criteria(21, 6, "cesarean_too_many"),
                _archive_criteria(22, 6, "no_children"),
            ]
        )
        _lang_var.set("ru")

        assert "🗑 Arxiv: yosh" in block
        assert "🗑 Arxiv: kesarcha" in block
        assert "🗑 Arxiv: bolalar yo'q" in block

    def test_falls_back_to_russian_when_the_uzbek_reason_is_empty(self) -> None:
        _lang_var.set("uz")
        block = render_history_block([_archive_text(28, 7, "Пока не хочет", "")])
        _lang_var.set("ru")

        assert "Пока не хочет" in block


class TestTrim:
    def test_drops_the_oldest_and_keeps_the_newest(self) -> None:
        _lang_var.set("ru")
        entries = [
            _archive_text(1 + i % 28, 6, f"reason {i} " + "x" * 200, "")
            for i in range(200)
        ]

        block = render_history_block(entries)

        assert len(block) <= HISTORY_MAX_CHARS
        assert block.startswith("♻️ История\n<blockquote expandable>…\n")
        assert "reason 199" in block
        assert "reason 0 " not in block


class TestBilingualTemplates:
    def test_header_and_prefix_are_bilingual(self) -> None:
        _lang_var.set("uz")
        assert HistoryTemplates.header() == "♻️ Tarix"
        assert HistoryTemplates.archive_prefix() == "🗑 Arxiv"
        _lang_var.set("ru")
        assert HistoryTemplates.header() == "♻️ История"
        assert HistoryTemplates.archive_prefix() == "🗑 Архив"

    def test_an_unknown_criterion_code_falls_back_to_the_bare_prefix(self) -> None:
        _lang_var.set("ru")
        assert HistoryTemplates.criterion("something_new") == "🗑 Архив"
