from pathlib import Path
from unittest.mock import MagicMock

import pytest
import redis.asyncio as redis
from dishka import make_async_container

from apps.potential.providers.normalizer import (
    NormalizerProcessManager,
    NormalizerProvider,
    TreatmentNormalizerProcessManager,
    TreatmentNormalizerProvider,
)
from libs.core.config import Settings, get_settings
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.engine.claude_pool import DEFAULT_POOL
from libs.llm.engine.claude_process_manager import (
    DENY_ALL_FS,
    MODEL_OPUS,
    _read_brain,
)
from libs.providers.claude_pools import ClaudePoolProvider


def test_normalizer_brain_assembles_from_ai_tree() -> None:
    get_settings.cache_clear()
    s = get_settings()
    assembled = _read_brain(s.potential_normalizer_project_path, ())
    assert assembled.lstrip().startswith("#")  # the brain's H1 role header
    # «content, not filenames» is now corpus-wide — the one-name pin that used
    # to live here is superseded by tests/libs/llm/engine/
    # test_brain_corpus_integrity.py::test_brains_cite_section_titles_never_filenames


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Settings:
    # Both providers read the brain at construction (brain-flip), so the path
    # must point at a real brain dir with a CLAUDE.md.
    brain = tmp_path / "potential-normalizer"
    brain.mkdir()
    (brain / "CLAUDE.md").write_text("# Role\nnormalizer", encoding="utf-8")
    monkeypatch.setenv("BOT_TOKEN", "x")
    monkeypatch.setenv("DATABASE_URL", "postgresql://x/x")
    monkeypatch.setenv("POTENTIAL_NORMALIZER_PROJECT_PATH", str(brain))
    return Settings()


@pytest.mark.asyncio
async def test_normalizer_provider_injects_brain_and_deny_list(
    settings: Settings,
) -> None:
    # Resolving THROUGH the provider catches a regression that drops brain_dir
    # (leaving the manager in legacy cwd-loading mode) — the helper test cannot.
    container = make_async_container(
        ClaudePoolProvider(),
        NormalizerProvider(),
        context={
            Settings: settings,
            redis.Redis: MagicMock(spec=redis.Redis),
            DialogRecorder: MagicMock(spec=DialogRecorder),  # ф2 recorder dep
        },
    )
    mgr = await container.get(NormalizerProcessManager)
    assert mgr._system_prompt is not None  # brain injected, not legacy
    assert mgr._disallowed == DENY_ALL_FS
    # owner 2026-07-27: every brain surface runs Opus 5 («везде просто Опус 5»).
    # NOTE (C11): the model pin documents the Opus lock; it can no longer
    # catch a dropped cfg.model forward (the class default IS sonnet) — the
    # _pool / _tools pins below still guard the forwarding.
    assert mgr._model == MODEL_OPUS
    assert mgr._pool is DEFAULT_POOL
    assert mgr._tools == ""
    # vision-speed §4.10: the surface's turn ceiling and resume policy reach
    # the RESOLVED manager — a dropped forward is invisible to a config test.
    assert mgr._max_turns == 10
    assert mgr._resume_fallback == "fail_and_clear"
    from libs.llm.engine.normalizer_surface import SURFACES
    from libs.models.enums import Surface

    assert Surface.MANAGER_ANALYSES in SURFACES  # unification: registered on resolve
    # ф2 wiring drift-lock: the provider forwards recorder + surface.
    assert mgr.recorder is not None
    assert mgr.surface is Surface.MANAGER_ANALYSES
    await container.close()


@pytest.mark.asyncio
async def test_treatment_normalizer_provider_injects_brain_and_deny_list(
    settings: Settings,
) -> None:
    container = make_async_container(
        ClaudePoolProvider(),
        TreatmentNormalizerProvider(),
        context={
            Settings: settings,
            redis.Redis: MagicMock(spec=redis.Redis),
            DialogRecorder: MagicMock(spec=DialogRecorder),  # ф2 recorder dep
        },
    )
    mgr = await container.get(TreatmentNormalizerProcessManager)
    assert mgr._system_prompt is not None
    assert mgr._disallowed == DENY_ALL_FS
    # Same Opus-lock pin as the regular normalizer (owner 2026-07-27; C11).
    assert mgr._model == MODEL_OPUS
    assert mgr._pool is DEFAULT_POOL
    assert mgr._tools == ""
    from libs.llm.engine.normalizer_surface import SURFACES
    from libs.models.enums import Surface

    assert Surface.TREATMENT in SURFACES
    assert mgr.recorder is not None  # ф2 wiring drift-lock
    assert mgr.surface is Surface.TREATMENT
    await container.close()


@pytest.mark.asyncio
async def test_both_providers_attach_conductor_and_dialog_output(
    settings: Settings,
) -> None:
    """1c §4.11: BOTH manager surfaces load the shared conductor +
    dialog-output fragments — pinned on the RESOLVED manager (the 1b lesson:
    a dropped ctor `common=` forward is invisible to config-level greps).

    ф1 Post-work: the fragment list is pinned by EQUALITY, not by
    `any(... in ...)`. An opt-in per-fragment assert only guards the fragments
    somebody remembered to name — silently dropping one from the analyses tuple
    used to leave the suite green (measured). Equality also catches the reverse
    mistake: a manager-only fragment leaking into TREATMENT.

    vision-speed: `passport-authenticity.md` was RETIRED with the anti-fraud
    contract (owner 2026-07-31) — the analyses bundle is four fragments now.
    """
    from pathlib import Path

    expected: dict[type, list[str]] = {
        NormalizerProcessManager: [
            "conductor.md",
            "dialog-output.md",
            "uzbek-latin.md",
            "refusal-tone.md",
        ],
        TreatmentNormalizerProcessManager: [
            "conductor.md",
            "dialog-output.md",
            "uzbek-latin.md",
        ],
    }
    for provider, key in (
        (NormalizerProvider(), NormalizerProcessManager),
        (TreatmentNormalizerProvider(), TreatmentNormalizerProcessManager),
    ):
        container = make_async_container(
            ClaudePoolProvider(),
            provider,
            context={
                Settings: settings,
                redis.Redis: MagicMock(spec=redis.Redis),
                DialogRecorder: MagicMock(spec=DialogRecorder),  # ф2 recorder dep
            },
        )
        mgr = await container.get(key)
        assert mgr._system_prompt is not None
        assert "conductor, not a button translator" in mgr._system_prompt
        assert "[[CONFIRM]]" in mgr._system_prompt  # dialog-output contract
        assert "[[TOAST:" in mgr._system_prompt  # the instant-✅-toast line
        assert [Path(c).name for c in mgr._common] == expected[key]
        # The rule's CONTENT reached the prompt, not merely its path: a gutted
        # fragment is still a listed, readable file (ф1 §4.23-B1 needle).
        assert "Uzbek is written in Latin script" in mgr._system_prompt
        await container.close()


def test_producer_rules_carry_1d_contracts() -> None:
    # 1d Task 23: D5b conduct + fact-sheet + FACTS duty + identity
    # confrontation + unread-first — pinned on the rules FILE the manager
    # loads (8-producer.md rides the brain bundle).
    from pathlib import Path

    text = Path(
        "ai/surfaces/potential-normalizer/.claude/rules/8-producer.md"
    ).read_text(encoding="utf-8")
    for needle in (
        "reschedule_send",
        "close_send",
        "deliver_to_topic",
        "deliver_to_doctor",  # f7 §4.11 — the doctor routing rule
        "`text_ru`",
        "`doctor`",
        "record_identity_answer",
        # queue №3: the CODE posts the confrontation now, so the brain CALLS
        # rather than composes. `[[PHOTO:` left this file with the screen-B
        # rewrite — the marker is still the engine's, the producer just has no
        # message of its own to attach one to.
        "confront_identity",
        "[[FACTS:",
        # fix-2 ledger 1: the «fact-sheet on every confirm» rule was what
        # MANDATED the wall of text (the ledger's own note to the repairer),
        # so it is retitled, not merely reworded. The confirm now carries the
        # three pre-commit facts in ONE human sentence.
        "The confirm — one human sentence",
    ):
        assert needle in text, needle


def _producer_rules() -> str:
    from tests.boundary_helpers import iter_repo_files

    return "\n".join(
        p.read_text(encoding="utf-8")
        for p in iter_repo_files(
            suffix=".md", under="ai/surfaces/potential-normalizer/.claude/rules"
        )
    )


def test_the_producer_brain_no_longer_judges_a_document() -> None:
    # owner 2026-07-31: all anti-fraud dropped. The eye transcribes, the code
    # computes the dates, the brain states them.
    text = _producer_rules()
    for banned in ("authenticity", "forged", "altered", "check digit", "MRZ"):
        assert banned not in text, banned


def test_the_producer_brain_voices_an_expiry_as_a_warning() -> None:
    assert "never blocks a send" in _producer_rules()


def test_no_brain_offers_to_name_the_previous_manager() -> None:
    # case-bank C36 + C37 principle 2 (owner «не надо писать какой менеджер
    # работал», extended to the Voice rule by his «убирай», 2026-07-31): the
    # permission lived in TWO homes — the producer's screen B and the surface's
    # own Voice rule. The scan is TREE-WIDE on purpose: a third home would be
    # the same defect, and a reading cannot promise it does not exist.
    from tests.boundary_helpers import iter_repo_files

    offenders = [
        str(p)
        for p in iter_repo_files(suffix=".md", under="ai")
        if "who worked with her" in p.read_text(encoding="utf-8")
    ]
    assert offenders == [], offenders


@pytest.mark.parametrize("tool", ["ask_doctor", "ask_lab"])
def test_the_manager_brain_names_the_f9_question_tools(tool: str) -> None:
    # f9 §4.13: a tool the brain never names is a tool the brain never calls.
    # fix-6 T3 adds `ask_lab` — the tracked lab question (per-PERFORMER belts).
    # Change 16 item 5 drops `cancel_doctor_question` — asked means waited for.
    assert tool in _producer_rules()


def test_the_brain_never_names_the_retired_cancel_tool() -> None:
    """Change 16 item 5 (owner: «нельзя действие отменить»). The inverse of the
    rule above: a tool the code no longer registers must not survive in the
    brain, or it will be called and refused."""
    assert "cancel_doctor_question" not in _producer_rules()


@pytest.mark.parametrize(
    "arg",
    [
        "text_ru",
        "text_uz",
        "program",
        "kind",
        "repeat_source",
        "repeat_birth",
        "repeat_cesarean",
        "full_ru",
        "full_uz",
        # fix-6 T5: the reschedule importance flag. `lab_id` left this list in
        # fix-3 §4.19 — the lab ask has ONE destination (her own topic, resolved
        # from her live send), so the model names no lab at all.
        "important",
    ],
)
def test_the_manager_brain_names_every_question_argument(arg: str) -> None:
    # Interface tokens: the arg spellings the tools parse (testing.md §27).
    assert arg in _producer_rules()


def test_the_producer_knows_the_doctors_state_line() -> None:
    # fix-6 T5c: the names arrive as registry DATA in a `doctors:` STATE line —
    # nothing is hardcoded in the brain (owner 2026-07-28 «правильно не надо»),
    # so the brain must at least NAME the line it is meant to read.
    assert "doctors:" in _producer_rules()


def test_the_responsibility_map_ships_as_its_own_rule() -> None:
    # §4.15-8: manager-only knowledge — what the conveyor does by itself vs what
    # she does by hand vs what to ADVISE when she asks for an automatic thing.
    text = _producer_rules()
    for anchor in ("responsibility map", "The conveyor does:", "The manager does:"):
        assert anchor in text


def test_the_producer_brain_calls_the_confrontation_instead_of_composing_it() -> None:
    """T12 / C21: nothing in code stops the brain writing its own screen B, so
    the rules have to. It must CALL `confront_identity`, say nothing that turn,
    and never re-post the message that is already hanging."""
    from pathlib import Path

    text = Path(
        "ai/surfaces/potential-normalizer/.claude/rules/8-producer.md"
    ).read_text(encoding="utf-8")
    section = text.split("## Identity confrontation — screen B")[1]

    assert "confront_identity" in section
    # The composed message is GONE — no photo album, no self-written screen.
    assert "[[PHOTO:" not in section
    # C19 (b): the open question blocks the next turn, and he never re-posts.
    assert "press one of the buttons" in section
    assert "Never post the confrontation" in section


def test_no_fixed_reminder_sentence_or_emoji_entered_the_code() -> None:
    """queue §11 (4): the code supplies the FACT, Claude supplies the words —
    and that covers the emoji as much as the sentence. The STATE line is the
    place this would slip in."""
    from pathlib import Path

    source = Path("apps/potential/services/advisor_context.py").read_text(
        encoding="utf-8"
    )
    line = source.split("def _open_identity_question_part")[1].split("def ")[0]
    body = line.split('"""')[2]  # past the docstring — the emitted string only
    assert "нажми" not in body
    assert not any(ch in body for ch in "⚠️✖️❗🔴")
