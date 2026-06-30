"""render_trash_block: bilingual archive block, reason label, «архив» fallback."""

from datetime import UTC, datetime

from hypothesis import given, settings
from hypothesis import strategies as st

from apps.call_bot.features.trainee.render_card_trash import render_trash_block
from apps.call_bot.models.archive_history import ArchiveHistory
from libs.core.i18n import _lang_var


def _hist(reason: str, count: int = 1) -> ArchiveHistory:
    return ArchiveHistory(
        reason=reason, archived_at=datetime(2026, 5, 28, tzinfo=UTC), count=count
    )


def test_none_returns_empty() -> None:
    assert render_trash_block(None) == ""


def test_single_archive_has_date_no_count() -> None:
    block = render_trash_block(_hist("wrong_gender", count=1))
    assert "28.05.2026" in block
    assert "(" not in block  # no "(N раз)" when count == 1


def test_multiple_archives_show_count_with_russian_plural() -> None:
    # 2-4 → «раза», 5+ → «раз» (грамматическое согласование числительного).
    assert "(3 раза)" in render_trash_block(_hist("rejected", count=3))
    assert "(5 раз)" in render_trash_block(_hist("rejected", count=5))


def test_unmapped_reason_falls_back() -> None:
    block = render_trash_block(_hist("какая-то старая причина", count=1))
    # Assert on the blockquote DESCRIPTION (after "— "), not the header — the
    # header itself contains «в архиве», which would pass trivially.
    assert "— архив</blockquote>" in block


def test_dead_number_reason_mapped() -> None:
    block = render_trash_block(_hist("dead_number", count=1))
    assert "мёртвый номер" in block


def test_obzvon_known_disposition_shows_short_label() -> None:
    # Archived from the calling stage (no event): a stored trash disposition maps
    # to the trainee's short label — NOT the «архив» fallback. Pins the
    # known-disposition branch of _disposition_label.
    block = render_trash_block(_hist("rejected", count=1))
    assert "Не интересно" in block  # 👎 Не интересно (DispositionTemplates label)


def test_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        block = render_trash_block(_hist("wrong_gender", count=1))
        assert block  # non-empty UZ rendering
    finally:
        _lang_var.reset(token)


def test_obzvon_fallback_uses_uzbek_label_for_uz_user() -> None:
    # No-event (обзвон) path under UZ: the dead_number fallback must emit the
    # Uzbek label, not the Russian one — pins the UZ branch of _disposition_label.
    token = _lang_var.set("uz")
    try:
        block = render_trash_block(_hist("dead_number", count=1))
        assert "ishlamaydigan raqam" in block
        assert "мёртвый номер" not in block
    finally:
        _lang_var.reset(token)


def test_unknown_reason_code_with_empty_text_falls_back_to_arhiv() -> None:
    # An event with an unrecognised reason_code AND no free text degrades to the
    # «архив» fallback (database.md append-only safety for future codes).
    block = render_trash_block(_event_hist(reason_code="some_future_code"))
    assert "— архив</blockquote>" in block


def test_uses_trash_can_icon_not_folder() -> None:
    block = render_trash_block(_hist("rejected", count=1))
    assert "🗑" in block
    assert "🗂" not in block


def test_body_is_expandable_blockquote() -> None:
    block = render_trash_block(_hist("rejected", count=1))
    assert "<blockquote expandable>" in block
    assert "</blockquote>" in block
    assert "▍" not in block  # old plain-line marker gone


def _event_hist(
    *, reason_code: str, full_ru: str = "", full_uz: str = "", count: int = 1
) -> ArchiveHistory:
    return ArchiveHistory(
        reason="archived_by_manager",
        archived_at=datetime(2026, 5, 21, tzinfo=UTC),
        count=count,
        reason_code=reason_code,
        full_ru=full_ru,
        full_uz=full_uz,
    )


def test_potential_free_text_shown_inside_blockquote() -> None:
    block = render_trash_block(
        _event_hist(reason_code="manager_custom", full_ru="камни в почках")
    )
    assert "камни в почках" in block
    assert "21.05.2026" in block


def test_empty_free_text_falls_back_to_reason_code_label() -> None:
    block = render_trash_block(_event_hist(reason_code="auto_criteria"))
    assert "критериям" in block  # «не подходит по критериям»


def test_doctor_reject_reused_label_when_no_free_text() -> None:
    block = render_trash_block(_event_hist(reason_code="doctor_reject_reused"))
    assert "отказ врача" in block


def test_description_is_html_escaped() -> None:
    block = render_trash_block(
        _event_hist(reason_code="manager_custom", full_ru="камни <b>в</b> почках")
    )
    assert "&lt;b&gt;" in block
    assert "<b>" not in block  # raw user angle-brackets must not survive


def test_event_uz_free_text_picked_for_uz_user() -> None:
    token = _lang_var.set("uz")
    try:
        block = render_trash_block(
            _event_hist(
                reason_code="manager_custom",
                full_ru="камни в почках",
                full_uz="buyrak toshlari",
            )
        )
        assert "buyrak toshlari" in block
    finally:
        _lang_var.reset(token)


def test_cross_language_fallback_when_primary_lang_empty() -> None:
    # RU user, Russian free text empty but Uzbek present → gracefully show the
    # Uzbek text instead of dropping to a code label. Pins the cross-language
    # fallback branch of _resolve_description.
    block = render_trash_block(
        _event_hist(reason_code="manager_custom", full_ru="", full_uz="buyrak toshlari")
    )
    assert "buyrak toshlari" in block


@settings(max_examples=150, deadline=None)
@given(
    reason=st.text(max_size=40),
    reason_code=st.one_of(
        st.none(),
        st.text(max_size=30),
        st.sampled_from(["auto_criteria", "doctor_reject_reused", "manager_custom"]),
    ),
    full_ru=st.text(max_size=40),
    full_uz=st.text(max_size=40),
    count=st.integers(min_value=1, max_value=99),
    lang=st.sampled_from(["ru", "uz"]),
)
def test_reason_is_never_empty_and_never_errors(
    reason: str,
    reason_code: str | None,
    full_ru: str,
    full_uz: str,
    count: int,
    lang: str,
) -> None:
    # Spec §11.3 invariant: for ANY archive record the reason note is rendered,
    # never empty and never an error — across every reason/free-text/lang combo.
    token = _lang_var.set(lang)
    try:
        block = render_trash_block(
            ArchiveHistory(
                reason=reason,
                archived_at=datetime(2026, 5, 28, tzinfo=UTC),
                count=count,
                reason_code=reason_code,
                full_ru=full_ru,
                full_uz=full_uz,
            )
        )
    finally:
        _lang_var.reset(token)
    assert block  # present archive always renders a non-empty block
    assert "<blockquote expandable>" in block  # always the expandable reason line
