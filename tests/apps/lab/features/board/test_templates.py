"""Bilingual board templates — UZ branch is mandatory (templates.md §11)."""

import pytest

from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict
from libs.core.i18n import _lang_var


def test_button_labels_uz_branch() -> None:
    _lang_var.set("uz")
    assert BoardTemplates.came() == "✅ Keldi"
    assert BoardTemplates.not_came() == "❌ Kelmadi"
    assert BoardTemplates.confirm_came() == "✅ Ha, keldi"
    assert BoardTemplates.confirm_not_came() == "❌ Ha, kelmadi"
    assert BoardTemplates.back_no() == "◀ Yo'q"
    assert BoardTemplates.topic() == "📂 Mavzu"


def test_button_labels_ru_branch() -> None:
    _lang_var.set("ru")
    assert BoardTemplates.came() == "✅ Пришла"
    assert BoardTemplates.not_came() == "❌ Не пришла"
    assert BoardTemplates.confirm_came() == "✅ Да, пришла"
    assert BoardTemplates.list_show() == "📋 Список"
    assert BoardTemplates.list_hide() == "📋 Скрыть"


def test_caption_fragments_uz() -> None:
    # fix-3 §4.17 retired the middle-dot state fragments («⏳ Kutyapmiz», «✅
    # Keldi · ⏳ natijani kutyapmiz») with the layout that used them; the
    # per-file reply fragment stays.
    _lang_var.set("uz")
    assert BoardTemplates.not_arrived_yet() == "🔴 Qiz hali kelmadi"


def test_collected_short_uz_branch() -> None:
    _lang_var.set("uz")
    assert BoardTemplates.collected_short(7) == "✅ Yig'ildi 7"
    _lang_var.set("ru")
    assert BoardTemplates.collected_short(7) == "✅ Собрано 7"


def test_card_line_joins_nonempty_parts() -> None:
    assert BoardTemplates.card_line("🤰", "12 iyun", "⏳ Kutyapmiz") == (
        "🤰 · 12 iyun · ⏳ Kutyapmiz"
    )
    assert BoardTemplates.card_line("🤰", "", "❌ Kelmadi") == "🤰 · ❌ Kelmadi"


def test_download_and_dead_letter_lines_uz() -> None:
    _lang_var.set("uz")
    assert "urinib" in BoardTemplates.download_retrying()
    assert "qayta yuboring" in BoardTemplates.dead_letter_line()


def test_not_an_ultrasound_status_line_uz() -> None:
    from apps.lab.models.enums import FileVerdict

    _lang_var.set("uz")
    line = BoardTemplates.status_line(FileVerdict.NOT_AN_ULTRASOUND)
    assert line  # non-empty, no KeyError
    assert "UZI" in line


def test_status_line_missing_follicle_count() -> None:
    # ф3 §4.2 donor AFC seatbelt: a donor pelvic бланк with no antral-follicle
    # count does not close the slot; the reply asks to add the count (UZ Latin).
    from apps.lab.models.enums import FileVerdict

    token = _lang_var.set("uz")
    try:
        line = BoardTemplates.status_line(FileVerdict.MISSING_FOLLICLE_COUNT)
    finally:
        _lang_var.reset(token)
    assert line
    assert "follikul" in line.lower()


def test_video_needs_local_server_removed() -> None:
    # LAB2c: the dev video gate is gone — the refusal string no longer exists.
    assert not hasattr(BoardTemplates, "video_needs_local_server")


def test_could_not_process_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        text = BoardTemplates.could_not_process()
    finally:
        _lang_var.reset(token)
    assert "tushunolmadim" in text.lower()


def test_rejected_old_says_two_weeks_uz() -> None:
    # fix-1 D4: the rejection threshold moved from 2 months to 2 weeks.
    from apps.lab.models.enums import FileVerdict

    token = _lang_var.set("uz")
    try:
        line = BoardTemplates.status_line(FileVerdict.REJECTED_OLD)
    finally:
        _lang_var.reset(token)
    assert "2 haftadan eski" in line


def test_send_photo_not_video_removed() -> None:
    # Video is now accepted (LAB2b) — the refusal string is gone.
    assert not hasattr(BoardTemplates, "send_photo_not_video")


# ---- F2-50: bold verdict word in every status line -------------------------


@pytest.mark.parametrize("verdict", list(FileVerdict))
def test_every_status_line_is_bold_in_both_languages(verdict: FileVerdict) -> None:
    for lang in ("ru", "uz"):
        token = _lang_var.set(lang)
        try:
            line = BoardTemplates.status_line(verdict)
        finally:
            _lang_var.reset(token)
        assert line.startswith("<b>")
        assert "</b>" in line


def test_ladder_machinery_is_gone() -> None:
    # f8c row 24: the per-file ⏳→👀→🧾 ladder is deleted — no writer edits a reply
    # in place anymore. Pin the absence so nothing resurrects the ticker.
    import apps.lab.features.board.templates as tmpl

    assert not hasattr(BoardTemplates, "ladder_stage")
    assert not hasattr(tmpl, "_LADDER_POOLS")
    assert not hasattr(tmpl, "LadderStage")
