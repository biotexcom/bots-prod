"""T41: Claude does exactly two things, and his answers land DIRECTLY.

The confirm screen is gone from this surface. An operator pressing ✅ on his own
words was a button between the room and the manager that added nothing: the
words were already on screen, written by the person who wrote them. What the
press used to do — light the manager's card badge — now happens when the answer
is POSTED, which is the honest moment for it.

The DOCTOR keeps its confirm screen, where a verdict is a decision somebody
signs. Every assertion here that says «the lab» also says «and not the doctor».
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
import structlog

from libs.flows.brain_dialog import ObserverSeam
from libs.flows.fate_seams import FateHookSeams
from libs.llm.mcp.registry import ToolContext, ToolSignals
from libs.models.enums import Surface

pytestmark = [pytest.mark.asyncio]

_LAB_RUNNER = Path("apps/lab/features/dialog/runner.py")
_LAB_HANDLERS = Path("apps/lab/features/dialog/handlers.py")
_DOCTOR_RUNNER = Path("apps/doctor/features/dialog/runner.py")


def test_no_confirm_screen_is_ever_posted_on_the_lab_surface() -> None:
    """Two halves, and both have to hold: the lab's seam declines the button,
    and the ✅ handler that would have received a press is gone."""
    from apps.lab.features.dialog import handlers as lab_handlers

    runner = _LAB_RUNNER.read_text(encoding="utf-8")
    assert "confirm_screen=False" in runner
    assert "run_turn_with_confirm_lift" not in runner

    handlers = _LAB_HANDLERS.read_text(encoding="utf-8")
    for gone in ("_run_lab_confirm", "_commit_lab_verdict", "FlowStepAction.CONFIRM"):
        assert gone not in handlers, gone
    assert not hasattr(lab_handlers, "_commit_lab_verdict")


def test_the_doctor_keeps_its_confirm_screen() -> None:
    """A verdict is a decision somebody signs — the lift/restore protocol and
    the button stay exactly where they were."""
    doctor = _DOCTOR_RUNNER.read_text(encoding="utf-8")
    assert "run_turn_with_confirm_lift" in doctor
    assert "confirm_screen=False" not in doctor
    # And the default is ON, so a surface gets the button unless it says no.
    assert ObserverSeam(on_reply_posted=AsyncMock()).confirm_screen is True


def test_a_reply_wears_no_button_when_the_seam_declines_the_screen() -> None:
    from libs.flows.brain_dialog import BrainTurnDeps, _reply_keyboard

    deps = AsyncMock(spec=BrainTurnDeps)
    deps.observer_seam = ObserverSeam(on_reply_posted=AsyncMock(), confirm_screen=False)

    assert _reply_keyboard(deps, is_confirm=True) is None
    assert _reply_keyboard(deps, is_confirm=False) is None


def test_a_group_confirm_still_wears_one_when_the_seam_asks_for_it() -> None:
    from libs.flows.brain_dialog import BrainTurnDeps, _reply_keyboard

    deps = AsyncMock(spec=BrainTurnDeps)
    deps.observer_seam = ObserverSeam(on_reply_posted=AsyncMock())

    assert _reply_keyboard(deps, is_confirm=True) is not None


async def test_the_posted_answer_is_what_lights_the_managers_badge() -> None:
    """The sink write the press used to do, moved to the moment the words
    actually reach the room."""
    from libs.flows.fate_seams import dispatch_answer_posted

    seen: list[tuple[str, dict[str, Any], tuple[int, ...]]] = []

    async def _posted(
        body: str, facts: dict[str, Any], msg_ids: tuple[int, ...]
    ) -> None:
        seen.append((body, facts, msg_ids))

    await dispatch_answer_posted(
        FateHookSeams(answer_posted=_posted),
        "Javob tayyor",
        {"text_ru": "Готово"},
        (777,),
    )

    # The POSTED IDS ride along (2026-08-07): the lab's second job on this seam
    # is carrying the answer into the other room, and a copy has to point back
    # at the original it copies.
    assert seen == [("Javob tayyor", {"text_ru": "Готово"}, (777,))]


async def test_a_sink_failure_never_un_posts_the_answer() -> None:
    """G4, human first: the room can already read the reply. A seam that raises
    pages and is swallowed — it must not take the fate write down with it."""
    from libs.flows.fate_seams import dispatch_answer_posted

    async def _boom(body: str, facts: dict[str, Any], msg_ids: tuple[int, ...]) -> None:
        raise RuntimeError("sink down")

    with structlog.testing.capture_logs() as logs:
        await dispatch_answer_posted(FateHookSeams(answer_posted=_boom), "x", {})

    assert any(e["event"] == "observer_answer_posted_seam_failed" for e in logs)


async def test_the_doctors_hook_has_no_answer_posted_seam() -> None:
    """Lab-only, so the doctor surface is byte-identical."""
    assert FateHookSeams().answer_posted is None
    doctor = _DOCTOR_RUNNER.read_text(encoding="utf-8")
    assert "answer_posted" not in doctor


async def test_the_mixup_answer_still_resolves_through_the_direct_path() -> None:
    """The lab-dob belt's own contract, unchanged: the worker's own-words answer
    reaches CODE through the shared fate hook — which is exactly why deleting
    the button could not break it."""
    from libs.flows.fate_seams import dispatch_mixup_answer

    seen: list[dict[str, Any]] = []

    async def _mixup(facts: dict[str, Any]) -> None:
        seen.append(facts)

    facts = {"kind": "mixup_answer", "file": "f1", "mixed_up": False}
    await dispatch_mixup_answer(FateHookSeams(mixup_answer=_mixup), facts)

    assert seen == [facts]


def _ctx(file_id: str | None = "AgAC1") -> ToolContext:
    return ToolContext(
        telegram_id=777,
        bot=AsyncMock(),
        container=AsyncMock(),
        surface=Surface.LAB_OPERATOR,
        file_id=file_id,
        signals=ToolSignals(),
    )


def test_a_second_look_at_the_same_file_is_refused() -> None:
    """ONE fresh call per file. A second read of the same bytes returns the same
    answer at twice the price — C32 proved a systematic misread repeats."""
    from libs.llm.mcp.tools.read_file import _refuse_second_look

    ctx = _ctx()

    assert _refuse_second_look(ctx, ctx.file_id) is None  # the first look goes through
    refusal = _refuse_second_look(ctx, ctx.file_id)

    assert refusal is not None
    assert "already read" in refusal["content"][0]["text"]


def test_the_cap_is_per_file_not_per_turn() -> None:
    """A turn that legitimately carries two different documents reads both."""
    from libs.llm.mcp.tools.read_file import _refuse_second_look

    signals = ToolSignals()
    first = _ctx("AgAC1")
    object.__setattr__(first, "signals", signals)
    second = _ctx("AgAC2")
    object.__setattr__(second, "signals", signals)

    assert _refuse_second_look(first, first.file_id) is None
    assert _refuse_second_look(second, second.file_id) is None


def test_the_refusal_is_said_to_the_model_not_swallowed() -> None:
    """A tool that quietly returns nothing teaches the model to try again. The
    refusal has to be an ANSWER — «the reading you have is the reading there is»."""
    from libs.llm.mcp.tools.read_file import _ALREADY_READ

    assert "same answer" in _ALREADY_READ
    assert "Ask the room" in _ALREADY_READ


def test_no_hardcoded_refusal_string_or_emoji_remains_in_claudes_lane() -> None:
    """queue §8 / §11 (4), widened by the owner 2026-08-09: EVERY refusal's
    sentence is Claude's — the whole `_STATUS_LINES` table is gone, so no
    fixed line can sit in his lane at all."""
    import apps.lab.features.board.templates as tmpl
    from apps.lab.features.board.templates import BRAIN_WORDED_VERDICTS

    assert BRAIN_WORDED_VERDICTS
    assert not hasattr(tmpl, "_STATUS_LINES")


def test_the_brain_is_told_the_answer_posts_directly() -> None:
    """The CODE half is only half. The brain must stop ending its outgoing
    messages with a marker whose button no longer exists."""
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text(encoding="utf-8")

    assert "[[CONFIRM]]" not in brain
    assert "confirm screen" not in brain.lower()


def test_the_brain_still_owns_the_two_jobs_and_the_facts_line() -> None:
    """What T41 removes is the BUTTON, not the contract: the manager still needs
    the Russian text, and the mix-up answer is still a typed facts line."""
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text(encoding="utf-8")

    assert '[[FACTS: {"text_ru"' in brain
    assert '"kind": "mixup_answer"' in brain
    assert "[[SILENT:" in brain
    assert "[[REPLY: #id]]" in brain


async def test_the_answer_is_carried_into_the_other_room() -> None:
    """2026-08-07: the engine posts a reply into the ONE chat the turn ran in,
    and the guard drops bot-authored messages before the mirror sees them (that
    is what stops an echo). Without this fan-out the Russian room saw the
    manager's question and never the answer to it.

    NOT translated: the brain already produced both halves — what it posted, and
    the Russian it put in its own FACTS line — so each room re-renders the half
    it needs and nothing can drift from what the room actually saw."""
    from apps.lab.config import LabConfig
    from apps.lab.features.dialog.runner import _answer_into_other_rooms
    from libs.flows.topic_turns import TopicKey
    from libs.rooms.mirror import RoomMirror
    from tests.apps.lab.conftest import two_rooms

    uz_group, ru_group = -1_001_000_000_001, -1_001_000_000_002
    mirror = AsyncMock(spec=RoomMirror)
    request = AsyncMock()
    registry = {7: LabConfig(lab_id=7, name="Lab", rooms=two_rooms(uz_group, ru_group))}

    async def _get(what: object) -> object:
        return mirror if what is RoomMirror else registry

    request.get.side_effect = _get

    await _answer_into_other_rooms(
        request,
        TopicKey(chat_id=uz_group, thread_id=42),
        send_id=5,
        body="Javob tayyor",
        text_ru="Готово",
        origin_message_id=777,
    )

    mirror.mirror_bot_post.assert_awaited_once()
    kwargs = mirror.mirror_bot_post.await_args.kwargs
    assert kwargs["origin"].group_id == uz_group
    assert {r.group_id for r in kwargs["rooms"]} == {uz_group, ru_group}
    assert kwargs["origin_message_id"] == 777
    render = kwargs["text"].render
    assert await render("uz") == "Javob tayyor"
    assert await render("ru") == "Готово"


async def test_a_silent_pass_carries_nothing() -> None:
    """Nothing was posted, so there is nothing to copy — and no empty message
    may appear in the other room saying so."""
    from apps.lab.features.dialog.runner import _answer_into_other_rooms
    from libs.flows.topic_turns import TopicKey

    request = AsyncMock()

    await _answer_into_other_rooms(
        request,
        TopicKey(chat_id=-1, thread_id=1),
        send_id=5,
        body="",
        text_ru="",
        origin_message_id=0,
    )

    request.get.assert_not_awaited()


async def test_a_marker_only_reply_never_posts_a_bare_confirm_question() -> None:
    """The lab declined the confirm screen (T41) — a marker-only reply must go
    SILENT, never post «Tasdiqlaysizmi?» with nothing to press (seen live
    2026-08-07: the bare carrier confused the room)."""
    import inspect

    import libs.flows.brain_dialog as bd

    src = inspect.getsource(bd._empty_body_fallback)
    # The suppression branch guards the fallback: a declined confirm screen
    # (the lab) goes silent before the bare confirm question is composed.
    assert "brain_dialog_bare_confirm_suppressed" in src
    assert src.index("return None") < src.index("return FlowPrompts.confirm_question()")
