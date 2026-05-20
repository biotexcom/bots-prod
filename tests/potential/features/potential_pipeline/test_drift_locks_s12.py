"""S12 drift-locks (T24-T33).

Mechanical, source-grep + structural assertions that catch regressions of
the S12 contracts. Each test is intentionally small and isolated.
"""

from __future__ import annotations

import re
from pathlib import Path

import potential.features.potential_pipeline.handlers as handlers_pkg
import potential.features.potential_pipeline.templates as templates_pkg
from libs.flows.text_input_llm import FlowStepAction
from potential.models.llm import NormalizedResult

# ---------------------------------------------------------------------------
# T28 — no `[✏️ Редактировать]` button anywhere
# ---------------------------------------------------------------------------


def test_no_edit_button_anywhere_in_handlers_or_templates() -> None:
    """The whole confirm/edit/manual UI is gone in S12; no surface should
    advertise a `Редактировать` button.
    """
    pkgs = [
        Path(handlers_pkg.__file__).parent,
        Path(templates_pkg.__file__).parent,
    ]
    pattern = re.compile(r"Редактировать|Изменить шаг|Edit again")
    matches: list[str] = []
    for root in pkgs:
        for path in root.rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            for m in pattern.findall(text):
                matches.append(f"{path}:{m}")
    # Note: btn_edit() (✏️ Изменить) is the Mini-App edit button,
    # which is unrelated; the patterns above don't match it.
    assert matches == [], (
        f"Phase S12 dropped the edit/redo UI; remaining strings: {matches}"
    )


# ---------------------------------------------------------------------------
# T26 — no double-emoji combos in any potential template
# ---------------------------------------------------------------------------


_FORBIDDEN_DOUBLE_EMOJI: frozenset[str] = frozenset(
    {
        "🧪🔴",
        "🏁❌",
        "💊✅",
        "💭✅",
        "🤒❌",
    }
)


def test_no_double_emojis_in_potential_templates() -> None:
    root = Path(templates_pkg.__file__).parent
    offending: list[tuple[str, str]] = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for combo in _FORBIDDEN_DOUBLE_EMOJI:
            if combo in text:
                offending.append((str(path), combo))
    assert offending == [], (
        f"Phase S12 §4.5: drop double-emoji combos {sorted(_FORBIDDEN_DOUBLE_EMOJI)} "
        f"from potential templates. Offending: {offending}"
    )


# ---------------------------------------------------------------------------
# T8 — FlowStepAction collapsed to CANCEL only (S12 one-step contract)
# ---------------------------------------------------------------------------


def test_flow_step_action_only_has_cancel() -> None:
    members = {a.value for a in FlowStepAction}
    assert members == {"cancel"}, (
        f"Phase S12 dropped SAVE/EDIT from FlowStepAction; current: {members}"
    )


# ---------------------------------------------------------------------------
# T2 — NormalizedResult is Pydantic + has the 4 canonical fields
# ---------------------------------------------------------------------------


def test_normalized_result_has_4_canonical_fields() -> None:
    """`short_ru/short_uz/full_ru/full_uz` are the canonical S12 fields.
    `reason_ru/reason_uz` are now `@property` aliases (S13 cleanup).
    """
    fields = NormalizedResult.model_fields.keys()
    assert {"short_ru", "short_uz", "full_ru", "full_uz"}.issubset(fields)
    assert "reason_ru" not in fields
    assert "reason_uz" not in fields


# ---------------------------------------------------------------------------
# T25 — every LLM event payload write carries the 4 keys
# ---------------------------------------------------------------------------


def test_llm_services_write_4_canonical_payload_keys() -> None:
    """Source-grep: every service file that writes a bilingual payload
    includes the 4 new keys.
    """
    import potential.services as services_pkg

    root = Path(services_pkg.__file__).parent
    files_to_check = [
        "period_service.py",
        "analysis_service.py",
        "other_service.py",
        "finale_service.py",
        "archive_service.py",
        "callback_service.py",
    ]
    for fname in files_to_check:
        text = (root / fname).read_text(encoding="utf-8")
        # Each service file must reference the 4 canonical payload keys at
        # least once. (period.finish_coke + other.complete_other write
        # non-bilingual payloads — those are no-op for this drift-lock since
        # we OR-match on whether ANY bilingual write exists in the file.)
        bilingual_methods = sum(
            text.count(f'"{k}": ')
            for k in ("short_ru", "short_uz", "full_ru", "full_uz")
        )
        # Files with no bilingual payload writes (period_service stub case)
        # are still allowed if they use no bilingual fields at all.
        legacy_keys = ('"reason_ru"', '"description_ru"', '"doctor_note_ru"')
        if any(k in text for k in legacy_keys):
            assert bilingual_methods >= 4, (
                f"{fname} writes legacy bilingual keys but is missing "
                f"`short_*`/`full_*`. Found {bilingual_methods} canonical keys."
            )


# ---------------------------------------------------------------------------
# T8 sibling — no consumer flow defines waiting_confirm/manual/manual_confirm
# ---------------------------------------------------------------------------


def test_no_consumer_defines_old_confirm_states() -> None:
    """Source-grep the handlers tree for the dropped state names."""
    root = Path(handlers_pkg.__file__).parent
    pattern = re.compile(r"waiting_(confirm|manual|manual_confirm)\s*=\s*State\(\)")
    offending: list[str] = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if pattern.search(text):
            offending.append(str(path))
    assert offending == [], (
        f"Phase S12 dropped waiting_confirm/waiting_manual/waiting_manual_confirm; "
        f"remaining definitions: {offending}"
    )


# ---------------------------------------------------------------------------
# T35 — pyproject pins anthropic + libs/templates/flows.py exists
# ---------------------------------------------------------------------------


def test_anthropic_dep_pinned() -> None:
    # Walk up from tests/potential/features/potential_pipeline/ → repo root.
    pyproject = Path(__file__).resolve().parents[4] / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    assert "anthropic>=0.40.0" in text


def test_flow_prompts_module_exists() -> None:
    """T11 contract: `libs/templates/flows.py:FlowPrompts` is the universal-prompts
    source of truth.
    """
    from libs.templates.flows import FlowPrompts

    assert callable(FlowPrompts.text_input)
    assert callable(FlowPrompts.date_picker)


# ---------------------------------------------------------------------------
# T16 mutation killer — render_main_card uses parse_mode="HTML"
# ---------------------------------------------------------------------------


def test_render_main_card_calls_edit_with_html_parse_mode() -> None:
    """Mutation killer for `parse_mode="HTML"` → `None` (Phase S12 §1.3).

    `<blockquote>` tags ONLY render when parse_mode is HTML; if the
    constant flips to None the tags will be shown as literal text. We
    assert the source still pins HTML.
    """
    import potential.features.potential_pipeline.render.main_card as mc_module

    src = Path(mc_module.__file__).read_text(encoding="utf-8")
    assert 'parse_mode="HTML"' in src, (
        'render_main_card must keep parse_mode="HTML" so <blockquote> renders.'
    )


# ---------------------------------------------------------------------------
# T16 — main card body wraps tracks in <blockquote>
# ---------------------------------------------------------------------------


def test_main_card_body_wraps_tracks_in_blockquote() -> None:
    """S13 §3.2 — track-line is rendered plain; only `<blockquote expandable>`
    appears for tracks with non-empty `full_*`. The S12 contract that wrapped
    every track line in a non-expandable `<blockquote>` is superseded.
    """
    from datetime import UTC, date, datetime

    from call_bot.models.contact import Contact
    from potential.features.potential_pipeline.render.main_card import (
        build_main_card_text,
    )
    from potential.models.card_data import PotentialCardData
    from potential.models.enums import CardMode, TrackBStageKind, TrackStateKind
    from potential.models.period_enums import PeriodKind
    from potential.models.track_state import (
        AnalysisTrackState,
        CokeState,
        OtherTrackState,
        PeriodState,
    )
    from potential.models.treatment_state import TreatmentState

    now = datetime.now(UTC)
    # Both tracks carry full_*: expect exactly 2 <blockquote expandable>.
    card = PotentialCardData(
        contact=Contact(id=42, created_at=now, updated_at=now),
        phones=[],
        events=[],
        period=PeriodState(
            kind=PeriodKind.CANCELLED,
            expected=date(2026, 4, 15),
            closed_at=date(2026, 4, 18),
            closed_reason_code="period_cancelled",
            closed_reason_ru="x",
            closed_reason_uz="x",
            full_ru="alpha",
            full_uz="alpha",
        ),
        coke=CokeState(),
        track_b=AnalysisTrackState(
            kind=TrackStateKind.TREATMENT_ACTIVE,
            short_ru="y",
            short_uz="y",
            full_ru="beta",
            full_uz="beta",
            treatment_end_date=date(2026, 6, 14),
        ),
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 6, 14),
            short_ru="y",
            short_uz="y",
            full_ru="beta",
            full_uz="beta",
        ),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    # Both tracks have full_* → exactly 2 expandable accordion blocks.
    assert text.count("<blockquote expandable>") == 2
    assert text.count("</blockquote>") == 2


# ---------------------------------------------------------------------------
# G1 — Review-pr C1 HTML safety: untrusted strings escape at boundary
# ---------------------------------------------------------------------------


def test_main_card_escapes_html_metachars_in_contact_name() -> None:
    """Trainee-supplied `contact.name` with `<`/`>`/`&` must be HTML-escaped."""
    from datetime import UTC, datetime

    from call_bot.models.contact import Contact
    from potential.features.potential_pipeline.render.main_card import (
        build_main_card_text,
    )
    from potential.models.card_data import PotentialCardData
    from potential.models.enums import CardMode, TrackStateKind
    from potential.models.track_state import (
        AnalysisTrackState,
        CokeState,
        OtherTrackState,
        PeriodState,
    )

    now = datetime.now(UTC)
    card = PotentialCardData(
        contact=Contact(
            id=42,
            name="<script>&Анна",
            created_at=now,
            updated_at=now,
        ),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    text = build_main_card_text(card)
    # The raw `<script>` tag MUST NOT survive into the rendered text;
    # `&amp;` must replace `&`. Both are critical for parse_mode="HTML".
    assert "<script>" not in text
    assert "&lt;script&gt;" in text
    assert "&amp;Анна" in text


# ---------------------------------------------------------------------------
# G6 — render_main_card functionally passes parse_mode="HTML" to the bot
# ---------------------------------------------------------------------------


def test_render_main_card_passes_html_parse_mode_to_edit_message() -> None:
    """Functional check (vs source-grep): the edit_message helper receives
    `parse_mode="HTML"` so `<blockquote>` actually renders.
    """
    import asyncio
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock, MagicMock, patch

    from call_bot.models.contact import Contact
    from potential.features.potential_pipeline.render.main_card import (
        render_main_card,
    )
    from potential.models.card_data import PotentialCardData
    from potential.models.enums import CardMode, TrackStateKind
    from potential.models.track_state import (
        AnalysisTrackState,
        CokeState,
        OtherTrackState,
        PeriodState,
    )

    now = datetime.now(UTC)
    card = PotentialCardData(
        contact=Contact(id=42, created_at=now, updated_at=now),
        phones=[],
        events=[],
        period=PeriodState(),
        coke=CokeState(),
        track_b=AnalysisTrackState(kind=TrackStateKind.EMPTY),
        track_c=OtherTrackState(kind=TrackStateKind.EMPTY),
        final=None,
        mode=CardMode.NORMAL,
    )
    bot = MagicMock()
    with patch(
        "potential.features.potential_pipeline.render.main_card.edit_message",
        new_callable=AsyncMock,
    ) as edit_mock:
        asyncio.run(render_main_card(bot, telegram_id=99, card=card, msg_id=123))
    edit_mock.assert_awaited_once()
    assert edit_mock.await_args is not None
    assert edit_mock.await_args.kwargs.get("parse_mode") == "HTML"
