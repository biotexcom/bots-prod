"""Bilingual board templates — UZ branch is mandatory (templates.md §11)."""

from apps.lab.features.board.templates import BoardTemplates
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
    _lang_var.set("uz")
    assert BoardTemplates.waiting() == "⏳ Kutyapmiz"
    assert (
        BoardTemplates.arrived_waiting_results() == "✅ Keldi · ⏳ natijani kutyapmiz"
    )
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


def test_ladder_stage_rotates_by_seq() -> None:
    # item 11: each stage rotates through a small pool by the file's arrival index.
    _lang_var.set("uz")
    assert BoardTemplates.ladder_stage("reading", seq=0) != BoardTemplates.ladder_stage(
        "reading", seq=1
    )
    # both reading entries stay on-topic (a reading-family icon)
    for s in range(3):
        assert BoardTemplates.ladder_stage("reading", seq=s)[0] in "🔎👀🧐"
    # the index wraps modulo the pool size (waiting pool has 2 entries)
    assert BoardTemplates.ladder_stage("waiting", seq=2) == BoardTemplates.ladder_stage(
        "waiting", seq=0
    )


def test_ladder_stage_uz_branch() -> None:
    # hard-UZ on screen (templates.md §11): the pool returns the UZ half.
    _lang_var.set("uz")
    assert BoardTemplates.ladder_stage("waiting", seq=0) == (
        "⏳ Navbatda, tez orada ko'raman"
    )
    _lang_var.set("ru")
    assert BoardTemplates.ladder_stage("waiting", seq=0) == (
        "⏳ В очереди, скоро обработаю"
    )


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


def test_ladder_pools_cover_every_stage_in_both_languages() -> None:
    # Totality guard (mirror of the FileVerdict coverage in test_intake_render):
    # a stage added to `LadderStage` without a pool entry would compile clean and
    # KeyError at runtime inside `ladder_stage`.
    from typing import get_args

    from apps.lab.features.board.templates import _LADDER_POOLS, LadderStage

    stages = get_args(LadderStage.__value__)
    assert set(_LADDER_POOLS) == set(stages)
    for lang in ("ru", "uz"):
        token = _lang_var.set(lang)
        try:
            for stage in stages:
                pool = _LADDER_POOLS[stage]
                assert pool and all(fn() for fn in pool)
        finally:
            _lang_var.reset(token)
