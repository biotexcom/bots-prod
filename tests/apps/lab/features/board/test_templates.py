"""Bilingual board templates — UZ branch is mandatory (templates.md §11)."""

import pytest

from apps.lab.features.board.templates import (
    BRAIN_WORDED_VERDICTS,
    SILENT_VERDICTS,
    BoardTemplates,
)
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


def test_collected_short_uz_branch() -> None:
    _lang_var.set("uz")
    assert BoardTemplates.collected_short(7) == "✅ Yig'ildi 7"
    _lang_var.set("ru")
    assert BoardTemplates.collected_short(7) == "✅ Собрано 7"


# `card_line` (the ` · ` joiner) died in fix-3 Post-work: zero production
# callers after the three-zone rewrite, and its middle-dot separators are the
# exact style §4.17 banned.


def test_download_and_dead_letter_lines_uz() -> None:
    _lang_var.set("uz")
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


@pytest.mark.parametrize(
    "verdict",
    [
        v
        for v in FileVerdict
        if v not in SILENT_VERDICTS and v not in BRAIN_WORDED_VERDICTS
    ],
)
def test_every_POSTABLE_status_line_is_bold_in_both_languages(
    verdict: FileVerdict,
) -> None:
    """lab-one §4.15 narrows the contract from «every verdict has a bold line»
    to «every verdict that can be POSTED has one» — which is STRONGER than
    leaving a hole, because the silent set is pinned below.

    A BRAIN-WORDED verdict is spoken by Claude, so it has no template line —
    the KeyError is pinned by `test_a_brain_worded_verdict_has_no_template_line`."""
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


def test_the_pre_arrival_refusal_is_gone() -> None:
    """lab-one §4.5: a file before arrival no longer gets a 🔴 refusal that lost
    it — it takes the capture path and the operator asks about her arrival."""
    assert not hasattr(BoardTemplates, "not_arrived_yet")


def test_the_silent_set_is_exactly_the_two_accepted_verdicts() -> None:
    """lab-one §4.15 (owner 2026-08-03): a file that lands correctly says
    NOTHING — the slot card is the confirmation. Widening this set would
    silence a real rejection; narrowing it would bring «🟢 Принято» back."""
    assert (
        frozenset({FileVerdict.ACCEPTED, FileVerdict.ACCEPTED_STALE}) == SILENT_VERDICTS
    )


@pytest.mark.parametrize("verdict", sorted(SILENT_VERDICTS, key=str))
def test_a_silent_verdict_has_no_line_at_all(verdict: FileVerdict) -> None:
    with pytest.raises(KeyError):
        BoardTemplates.status_line(verdict)


def test_the_brain_worded_set_is_exactly_the_wrong_dob_verdict() -> None:
    """queue §8 (owner 2026-08-05): the FACT is code's, the SENTENCE is
    Claude's. Widening this set would mute a rejection the code CAN state;
    narrowing it would put a fixed ⛔ string back where the owner removed it."""
    assert frozenset({FileVerdict.REJECTED_WRONG_DOB}) == BRAIN_WORDED_VERDICTS


def test_the_silent_and_brain_worded_sets_never_overlap() -> None:
    """A verdict cannot be both silent and spoken-by-Claude — the overlap would
    make the seam's branch order, not the rule, decide what the room hears."""
    assert not (SILENT_VERDICTS & BRAIN_WORDED_VERDICTS)


@pytest.mark.parametrize("verdict", sorted(BRAIN_WORDED_VERDICTS, key=str))
def test_a_brain_worded_verdict_has_no_template_line(verdict: FileVerdict) -> None:
    with pytest.raises(KeyError):
        BoardTemplates.status_line(verdict)


def test_the_silence_rule_lives_in_exactly_one_production_file() -> None:
    """The owner's «чтобы с одного места»: three call paths used to build the
    reply themselves, so a rule copied back out would be the same defect in
    three copies. `SILENT_VERDICTS` is DEFINED here and READ by exactly one
    seam; no call site may re-test the verdict."""
    from pathlib import Path

    from tests.boundary_helpers import iter_repo_files

    root = Path.cwd()
    definers = sorted(
        str(p.relative_to(root))
        for p in iter_repo_files(suffix=".py")
        if not str(p.relative_to(root)).startswith("tests/")
        and "SILENT_VERDICTS: Final" in p.read_text(encoding="utf-8")
    )
    assert definers == ["apps/lab/features/board/templates.py"]

    service = Path("apps/lab/services/lab_intake_service.py").read_text(
        encoding="utf-8"
    )
    # Read in exactly ONE place — the seam (the import line aside). A second
    # read would be a call site deciding for itself whether to speak.
    # Strip the import block first: a multi-line `from … import (…)` mentions
    # the name without deciding anything with it.
    body = service.split("\nlogger = ", 1)[-1]
    uses = [ln for ln in body.splitlines() if "SILENT_VERDICTS" in ln]
    assert len(uses) == 1, uses
    # `_ACCEPT_VERDICTS` legitimately survives beside it: it answers a DIFFERENT
    # question (was this file accepted, for the sink and the counters), never
    # «should this file speak». Pinned so the two are not merged by a later
    # reader who sees the same two members and assumes they are one idea.
    assert service.count("_ACCEPT_VERDICTS = ") == 1
    assert "SILENT_VERDICTS" not in service.split("_ACCEPT_VERDICTS = ")[1][:200]
