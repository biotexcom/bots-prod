"""brain_dialog — the conductor engine (1c §4.1): sentinel contract, busy
window with transition-before-send, C19 keyboard rules, the C7 DB-outcome
seatbelt with the success-despite-transport-error branch, libs-only imports."""

from __future__ import annotations

import ast
import dataclasses
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import asyncpg
import pytest
import structlog.testing
from aiogram.exceptions import TelegramNetworkError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.methods import EditMessageText
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.flows import brain_dialog, brain_reply_send
from libs.flows.brain_dialog import (
    BrainDialogSG,
    BrainTurnDeps,
    DialogTarget,
    ObserverSeam,
    confirm_turn,
    feed_input,
)
from libs.flows.brain_markers import (
    CONFIRM_SENTINEL,
    parse_reply_markers,
    scrub_marker_fragments,
    split_confirm_sentinel,
)
from libs.llm.capture.model import DialogMeta, DialogOutcome, TurnActor, TurnKind
from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo
from libs.llm.engine.claude_runner import _open_placeholder, drain_pending_streams
from libs.llm.mcp.registry import ToolContext
from libs.models.enums import ManagerRole, Surface
from libs.templates.flows import FlowPrompts


@pytest.fixture
def engine_deps() -> BrainTurnDeps:
    return BrainTurnDeps(
        bot=AsyncMock(),
        manager=AsyncMock(),
        state=FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=1, user_id=1),
        ),
        target=DialogTarget(chat_id=1),
        dialog_key=1,
        output_language=None,
    )


@pytest.fixture
def ctx() -> ToolContext:
    return ToolContext(
        telegram_id=1,
        role=ManagerRole.MANAGER,
        bot=AsyncMock(),
        container=MagicMock(),
    )


def _sent_file(send_mock: AsyncMock) -> str:
    """The file id the last single-file send carried.

    Since queue №1 (2026-08-06) `brain_reply_send.send_photo` dispatches through
    `libs.telegram.file_send.send_file`, which passes chat_id and the file
    POSITIONALLY (the aiogram parameter is named differently per method, so the
    dispatcher cannot use one keyword). The caption/keyboard stay keywords."""
    call = send_mock.await_args
    assert call is not None, "the send was never awaited"
    return str(call.args[1])


def _as_mock(obj: object) -> AsyncMock:
    """The deps dataclasses carry runtime AsyncMocks behind production types —
    narrow explicitly so strict mypy sees the mock assertion surface."""
    assert isinstance(obj, AsyncMock)
    return obj


def last_send_kwargs(bot: AsyncMock) -> dict[str, Any]:
    return dict(bot.send_message.call_args_list[-1].kwargs)


def test_split_confirm_sentinel() -> None:
    body, ok = split_confirm_sentinel("Отправляю **Анну**\n\n[[CONFIRM]]\n")
    assert ok and body == "Отправляю **Анну**"
    body, ok = split_confirm_sentinel("вопрос ❓ без маркера")
    assert not ok and body == "вопрос ❓ без маркера"
    body, ok = split_confirm_sentinel("текст с [[CONFIRM]] внутри строки")
    assert not ok  # structural: marker must be the last non-empty LINE


# ---- sentinel properties (Post-work /test-quality) --------------------------


def _last_nonempty_line(text: str) -> str | None:
    for line in reversed(text.split("\n")):
        if line.strip():
            return line.strip()
    return None


@given(text=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=300))
@settings(max_examples=200, deadline=None)
def test_sentinel_split_matches_reference_semantics(text: str) -> None:
    body, ok = split_confirm_sentinel(text)
    assert ok == (_last_nonempty_line(text) == CONFIRM_SENTINEL)
    if not ok:
        assert body == text  # a non-confirm reply passes through UNCHANGED


@given(text=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=300))
@settings(max_examples=200, deadline=None)
def test_appending_marker_line_always_confirms(text: str) -> None:
    body, ok = split_confirm_sentinel(f"{text}\n{CONFIRM_SENTINEL}")
    assert ok
    assert body == text.rstrip()


async def test_confirm_reply_gets_confirm_and_cancel_only(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Готово\n[[CONFIRM]]", None)),
    ):
        await feed_input(
            engine_deps,
            prompt="INPUT: x",
            tool_context=ctx,
            log_extra={"flow_run_id": "t"},
        )
        assert (
            await engine_deps.state.get_state() == BrainDialogSG.normalizing.state
        )  # busy window while the model streams
        await drain_pending_streams()
    kb = last_send_kwargs(_as_mock(engine_deps.bot))["reply_markup"]
    labels = [b.text for row in kb.inline_keyboard for b in row]
    # fix-5 F2-37 INVERSION: the DM confirmation is ✅ + ◀. The middle button
    # (✏️ Исправить) is gone — the manager just writes. Used to assert three.
    assert any("Подтверждаю" in t for t in labels)
    assert not any("Исправить" in t for t in labels)
    assert any("Отмена" in t for t in labels)
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state


async def test_uz_turn_is_latinized_but_facts_stay_verbatim(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # ф1а Post-work: the brain slips Cyrillic into its Uzbek line ≈1/3 of runs,
    # so what the lab READS is guaranteed by code, not by the prompt. `facts` is
    # machine JSON cross-checked against the DB and carries the girl's own
    # Russian name — it must survive byte-for-byte.
    deps = dataclasses.replace(engine_deps, output_language="uz")
    await deps.state.set_state(BrainDialogSG.in_dialog)
    reply = (
        "UQT (ОАК) bланki tayyor\n"
        '[[FACTS: {"name": "Мария"}]]\n'
        "[[TOAST: 🧪 Лабораторияga yubordim]]\n"
        "[[CONFIRM]]"
    )
    with patch(
        "libs.flows.brain_dialog.run_once", AsyncMock(return_value=(reply, None))
    ):
        await feed_input(deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()

    assert last_send_kwargs(_as_mock(deps.bot))["text"] == "UQT (OAK) blanki tayyor"
    data = await deps.state.get_data()
    assert data["confirm_toast"] == "🧪 Laboratoriyaga yubordim"
    assert data["confirm_facts"] == '{"name": "Мария"}'  # untouched, verbatim


async def test_ru_turn_keeps_its_cyrillic(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # The guard fires on the OUTPUT-LANGUAGE the model was given, so a Russian
    # reply is never transliterated — latinizing it would destroy the answer.
    deps = dataclasses.replace(engine_deps, output_language="ru")
    await deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Анализы готовы", None)),
    ):
        await feed_input(deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert last_send_kwargs(_as_mock(deps.bot))["text"] == "Анализы готовы"


async def test_plain_reply_gets_cancel_only(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("❓ Какая программа?", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    kb = last_send_kwargs(_as_mock(engine_deps.bot))["reply_markup"]
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert labels == ["◀ Отмена"]
    # sent bot msg ids are tracked for the collapse
    data = await engine_deps.state.get_data()
    assert data["dialog_msg_ids"], "bot reply must be tracked in dialog_msg_ids"


async def test_error_reply_shows_banner_and_reopens_input(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("", "timeout")),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state
    kwargs = last_send_kwargs(_as_mock(engine_deps.bot))
    kb = kwargs["reply_markup"]
    labels = [b.text for row in kb.inline_keyboard for b in row]
    # fix-5 F2-37 INVERSION (owner 2026-07-22): ✏️ Исправить is GONE everywhere in
    # this dialog — a banner's way FORWARD is to write again (typed input is
    # already open), its way OUT is ◀. Used to assert «Исправить» was present.
    assert not any("Исправить" in t for t in labels)
    assert any("Отмена" in t or "Назад" in t for t in labels)


async def test_stale_state_discards_answer(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    run = AsyncMock(return_value=("Готово\n[[CONFIRM]]", None))

    async def _leave_then_run(*args: Any, **kwargs: Any) -> tuple[str, None]:
        await engine_deps.state.set_state(None)  # manager left via /start
        result: tuple[str, None] = await run(*args, **kwargs)
        return result

    with patch("libs.flows.brain_dialog.run_once", _leave_then_run):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    _as_mock(engine_deps.bot).send_message.assert_not_awaited()


async def test_confirm_turn_outcome_missing_banners_and_reopens(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with (
        patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(return_value=("сделал", None)),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await confirm_turn(
            engine_deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(return_value=False),
            on_success=AsyncMock(),
            log_extra={},
        )
    # committing was set BEFORE the turn; outcome missing → back to in_dialog
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state
    errors = [
        e
        for e in logs
        if e["event"] == "brain_dialog_outcome_missing" and e["log_level"] == "error"
    ]
    assert errors, "outcome-missing must be an ERROR (→ error topic)"


async def test_confirm_turn_silent_failure_posts_no_banner_and_calls_on_failure(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # f8a §4.5: a GROUP press (silent_failure=True) posts NO banner on a failure
    # and hands the classified category to on_failure (the stash).
    from unittest.mock import AsyncMock as _AsyncMock

    on_failure = _AsyncMock()
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("", "boom 503")),
    ):
        await confirm_turn(
            engine_deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(return_value=False),
            on_success=AsyncMock(),
            log_extra={},
            silent_failure=True,
            on_failure=on_failure,
        )
    # NO banner into the group
    _as_mock(engine_deps.bot).send_message.assert_not_awaited()
    on_failure.assert_awaited_once()
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state


async def test_confirm_turn_success_calls_on_success(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    on_success = AsyncMock()
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("", None)),
    ):
        await confirm_turn(
            engine_deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(return_value=True),
            on_success=on_success,
            log_extra={},
        )
    on_success.assert_awaited_once()


async def test_confirm_turn_transport_error_but_outcome_present_is_success(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # design §4.1 "no false banner after a real dispatch": the tool committed
    # before the stream died → outcome_ok() first, then treat as success.
    on_success = AsyncMock()
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("", "stream died")),
    ):
        await confirm_turn(
            engine_deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(return_value=True),
            on_success=on_success,
            log_extra={},
        )
    on_success.assert_awaited_once()
    _as_mock(engine_deps.bot).send_message.assert_not_awaited()  # no banner


async def test_confirm_turn_sets_committing_before_the_turn(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    seen: list[str | None] = []

    async def _capture_state(*args: Any, **kwargs: Any) -> tuple[str, None]:
        seen.append(await engine_deps.state.get_state())
        return ("", None)

    with patch("libs.flows.brain_dialog.run_once", _capture_state):
        await confirm_turn(
            engine_deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(return_value=True),
            on_success=AsyncMock(),
            log_extra={},
        )
    assert seen == [BrainDialogSG.committing.state]


def test_engine_modules_import_no_apps() -> None:
    # C6: libs/flows engine modules must never import project code.
    for mod in ("libs/flows/brain_dialog.py", "libs/flows/dialog_collapse.py"):
        tree = ast.parse(Path(mod).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("apps"), (mod, node.module)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    assert not a.name.startswith("apps"), (mod, a.name)


async def test_marker_only_confirm_sends_fallback_question(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # review [7]: a reply that is ONLY the sentinel must not send an empty
    # message (Telegram 400) — the bare confirm question is used instead.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("[[CONFIRM]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    kwargs = last_send_kwargs(_as_mock(engine_deps.bot))
    assert kwargs["text"].strip()  # never empty
    labels = [b.text for row in kwargs["reply_markup"].inline_keyboard for b in row]
    assert any("Подтверждаю" in t for t in labels)
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state


# ---- last-resort guards + fatal categories (Post-work review) ---------------


async def test_turn_send_failure_reopens_input_and_banners(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # The never-stranded invariant: a Telegram send failure AFTER a good model
    # turn must reopen input + banner, never leave `normalizing` forever.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with (
        patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(return_value=("Готово", None)),
        ),
        patch(
            "libs.flows.brain_reply_send.send_llm_text",
            AsyncMock(side_effect=RuntimeError("telegram down")),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state
    assert any(e["event"] == "brain_dialog_turn_failed" for e in logs)
    # the fallback banner still went out via bot.send_message
    texts = [
        c.kwargs.get("text", "")
        for c in _as_mock(engine_deps.bot).send_message.call_args_list
    ]
    assert any("Не получилось обработать" in t for t in texts)


async def test_confirm_success_render_failure_tells_truth(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # The outcome IS committed; a broken success render must NOT show the
    # failure banner (it would invite a duplicating re-✅) — it says "saved,
    # screen stale" and ends the dialog.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with (
        patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(return_value=("", None)),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await confirm_turn(
            engine_deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(return_value=True),
            on_success=AsyncMock(side_effect=RuntimeError("collapse broke")),
            log_extra={},
        )
    assert any(
        e["event"] == "brain_dialog_success_render_failed" and e["log_level"] == "error"
        for e in logs
    )
    texts = [
        c.kwargs.get("text", "")
        for c in _as_mock(engine_deps.bot).send_message.call_args_list
    ]
    assert any("Сохранено, но экран не обновился" in t for t in texts)
    assert not any("Не получилось обработать" in t for t in texts)
    assert await engine_deps.state.get_state() is None  # dialog ended


async def test_confirm_outcome_check_failure_reopens_input(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # outcome_ok() itself raising (DB blip) hits the confirm guard: reopen +
    # generic banner + ERROR log — never stranded in `committing`.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with (
        patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(return_value=("", None)),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await confirm_turn(
            engine_deps,
            tool_context=ctx,
            outcome_ok=AsyncMock(side_effect=RuntimeError("db blip")),
            on_success=AsyncMock(),
            log_extra={},
        )
    assert await engine_deps.state.get_state() == BrainDialogSG.in_dialog.state
    assert any(e["event"] == "brain_dialog_confirm_failed" for e in logs)


@pytest.mark.parametrize("error_text", ["credit balance exhausted", "auth expired"])
async def test_fatal_category_banner_is_cancel_only(
    engine_deps: BrainTurnDeps, ctx: ToolContext, error_text: str
) -> None:
    # credit_limit / auth → retry-in-place is pointless: Cancel ONLY (no ✏️).
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("", error_text)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    kb = last_send_kwargs(_as_mock(engine_deps.bot))["reply_markup"]
    labels = [b.text for row in kb.inline_keyboard for b in row]
    assert labels == ["◀ Отмена"], labels


async def test_feed_input_prefixes_output_language(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # Seam 3: the OUTPUT-LANGUAGE header rides EVERY turn (per-UI-lang here).
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    run = AsyncMock(return_value=("ok", None))
    with patch("libs.flows.brain_dialog.run_once", run):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert run.await_args is not None
    prompt = run.await_args.args[3]
    assert prompt.startswith("OUTPUT-LANGUAGE: ru\n"), prompt


# ---- [[TOAST: …]] — the brain-pre-composed instant ✅ toast (owner 2026-07-04)


def test_split_toast_line() -> None:
    from libs.flows.brain_markers import split_toast_line

    body, toast = split_toast_line(
        "Отправляю **Анну** в Зилолу\n[[TOAST: Отправляю в лабораторию…]]"
    )
    assert toast == "Отправляю в лабораторию…"
    assert "[[TOAST:" not in body  # the raw marker never reaches the manager
    assert body == "Отправляю **Анну** в Зилолу"
    body, toast = split_toast_line("без маркера")
    assert toast is None and body == "без маркера"
    body, toast = split_toast_line("mid-line [[TOAST: x]] not a marker")
    assert toast is None  # structural: the LINE must be exactly the marker


async def test_confirm_reply_stashes_toast_and_strips_it(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(
            return_value=(
                "Отправляю Анну\n[[TOAST: Отправляю в лабораторию…]]\n[[CONFIRM]]",
                None,
            )
        ),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    data = await engine_deps.state.get_data()
    assert data["confirm_toast"] == "Отправляю в лабораторию…"
    sent_text = last_send_kwargs(_as_mock(engine_deps.bot)).get("text") or ""
    assert "[[TOAST:" not in sent_text


async def test_confirm_without_toast_overwrites_stale_stash(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # A second confirm on the same dialog without its own toast must not
    # inherit the previous confirm's wording.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(confirm_toast="старый тост")
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Готово\n[[CONFIRM]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    data = await engine_deps.state.get_data()
    assert data["confirm_toast"] is None


# ---- Task 3 (1d): [[FACTS:]] + [[PHOTO:]] structural markers ----------------

_FACTS_JSON = '{"appointment_date": "2026-07-06", "lab_id": 1, "program": "surrogate"}'


def test_split_facts_line_strips_and_returns() -> None:
    from libs.flows.brain_markers import split_facts_line

    body, facts = split_facts_line(f"Отправляю Анну\n[[FACTS: {_FACTS_JSON}]]")
    assert facts == _FACTS_JSON
    assert "[[FACTS:" not in body
    assert body == "Отправляю Анну"
    body, facts = split_facts_line("без маркера")
    assert facts is None and body == "без маркера"
    body, facts = split_facts_line("mid-line [[FACTS: {}]] not a marker")
    assert facts is None  # structural: the LINE must be exactly the marker


def test_split_photo_line() -> None:
    from libs.flows.brain_markers import split_photo_line

    body, photo = split_photo_line("Это она?\n[[PHOTO: AgACAg123]]")
    assert photo == ("AgACAg123",)
    assert "[[PHOTO:" not in body
    assert body == "Это она?"
    body, photo = split_photo_line("без маркера")
    assert photo == ()
    body, photo = split_photo_line("mid [[PHOTO: x]] line")
    assert photo == ()  # mid-line is not a marker — never stripped


async def test_confirm_stashes_facts(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(
            return_value=(f"Готово\n[[FACTS: {_FACTS_JSON}]]\n[[CONFIRM]]", None)
        ),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    data = await engine_deps.state.get_data()
    assert data["confirm_facts"] == _FACTS_JSON
    sent_text = last_send_kwargs(_as_mock(engine_deps.bot)).get("text") or ""
    assert "[[FACTS:" not in sent_text


async def test_confirm_without_facts_overwrites_stale_stash(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(confirm_facts='{"lab_id": 9}')
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Готово\n[[CONFIRM]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    data = await engine_deps.state.get_data()
    assert data["confirm_facts"] is None


async def test_photo_marker_rejected_when_not_whitelisted(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # A hallucinated / non-whitelisted file id must NEVER be posted — the
    # marker is dropped, the body goes out as plain text, a warning is logged.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with (
        patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(return_value=("Это она?\n[[PHOTO: evil-id]]", None)),
        ),
        structlog.testing.capture_logs() as logs,
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    _as_mock(engine_deps.bot).send_photo.assert_not_awaited()
    assert any(e["event"] == "brain_dialog_photo_rejected" for e in logs)
    sent_text = last_send_kwargs(_as_mock(engine_deps.bot)).get("text") or ""
    assert "[[PHOTO:" not in sent_text


async def test_photo_marker_sends_photo_with_keyboard(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["good-id"])
    _as_mock(engine_deps.bot).send_photo.return_value = MagicMock(message_id=901)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Это она?\n[[PHOTO: good-id]]\n[[CONFIRM]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    kwargs = _as_mock(engine_deps.bot).send_photo.await_args.kwargs
    assert _sent_file(_as_mock(engine_deps.bot).send_photo) == "good-id"
    assert kwargs["reply_markup"] is not None
    assert "Это она?" in kwargs["caption"]
    data = await engine_deps.state.get_data()
    assert 901 in data["dialog_msg_ids"]  # the photo msg joins the collapse


async def test_photo_caption_overflow_falls_back(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # >1024 caption → photo WITHOUT caption + a follow-up text message that
    # carries the keyboard (Bot API caption hard limit).
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["good-id"])
    _as_mock(engine_deps.bot).send_photo.return_value = MagicMock(message_id=902)
    long_body = "х" * 1500
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=(f"{long_body}\n[[PHOTO: good-id]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    photo_kwargs = _as_mock(engine_deps.bot).send_photo.await_args.kwargs
    assert photo_kwargs.get("caption") is None
    assert photo_kwargs.get("reply_markup") is None
    text_kwargs = last_send_kwargs(_as_mock(engine_deps.bot))
    assert text_kwargs["reply_markup"] is not None  # keyboard on the follow-up


async def test_signals_photo_ids_whitelist_same_turn(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # search_identity returns passport ids via ToolSignals DURING the turn —
    # the SAME turn's [[PHOTO:]] must already pass the whitelist, and the ids
    # persist to FSM for later turns.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    _as_mock(engine_deps.bot).send_photo.return_value = MagicMock(message_id=903)

    async def _tool_ran(*args: Any, **kwargs: Any) -> tuple[str, None]:
        kwargs["tool_context"].signals.photo_file_ids.append("from-tool")
        return ("Нашла совпадение\n[[PHOTO: from-tool]]", None)

    with patch("libs.flows.brain_dialog.run_once", _tool_ran):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert _sent_file(_as_mock(engine_deps.bot).send_photo) == "from-tool"
    data = await engine_deps.state.get_data()
    assert data["identity_photo_ids"] == ["from-tool"]


# ---- Task 1 (1d): message_thread_id plumbed through every send path ---------


def _deps_in_thread(thread_id: int | None) -> BrainTurnDeps:
    return BrainTurnDeps(
        bot=AsyncMock(),
        manager=AsyncMock(),
        state=FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=1, user_id=1),
        ),
        target=DialogTarget(chat_id=1, thread_id=thread_id),
        dialog_key=1,
        output_language=None,
    )


async def test_send_banner_forwards_thread_id() -> None:
    from libs.flows.brain_dialog import _send_banner

    deps = _deps_in_thread(777)
    await _send_banner(deps, "boom", None)
    kwargs = _as_mock(deps.bot).send_message.await_args.kwargs
    assert kwargs["message_thread_id"] == 777


async def test_turn_reply_sent_into_thread(ctx: ToolContext) -> None:
    deps = _deps_in_thread(777)
    await deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once", AsyncMock(return_value=("ok", None))
    ):
        await feed_input(deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert last_send_kwargs(_as_mock(deps.bot))["message_thread_id"] == 777


async def test_run_once_receives_thread_id(ctx: ToolContext) -> None:
    deps = _deps_in_thread(777)
    await deps.state.set_state(BrainDialogSG.in_dialog)
    run = AsyncMock(return_value=("ok", None))
    with patch("libs.flows.brain_dialog.run_once", run):
        await feed_input(deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert run.await_args is not None
    assert run.await_args.kwargs["route"].thread_id == 777


async def test_manager_dm_path_thread_stays_none(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # Regression pin: the manager DM dialog (DialogTarget without thread_id)
    # passes None — behaviour-neutral for 1c consumers.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once", AsyncMock(return_value=("ok", None))
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert last_send_kwargs(_as_mock(engine_deps.bot))["message_thread_id"] is None


async def test_feed_input_strips_all_earlier_keyboards(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # The normalizer's strip-then-think pattern: a typed correction retires
    # the previous confirm's live [✅] before the model runs.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(dialog_msg_ids=[500, 600, 601])
    with patch(
        "libs.flows.brain_dialog.run_once", AsyncMock(return_value=("ok", None))
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    stripped = [
        c.kwargs["message_id"]
        for c in _as_mock(engine_deps.bot).edit_message_reply_markup.await_args_list
    ]
    assert stripped[:3] == [500, 600, 601]
    assert all(
        c.kwargs["reply_markup"] is None
        for c in _as_mock(engine_deps.bot).edit_message_reply_markup.await_args_list[:3]
    )


# ---- 1d Task 23: doc ↔ engine marker-constant drift pins -----------------------


def test_dialog_output_doc_pins_engine_markers() -> None:
    # The brains are told the EXACT marker shapes in dialog-output.md; the
    # engine parses them via these constants. A rename on either side without
    # the other = silent contract rot — pin doc text to the constants.
    from pathlib import Path

    from libs.flows.brain_markers import (
        CONFIRM_SENTINEL,
        FACTS_PREFIX,
        PHOTO_PREFIX,
        TOAST_PREFIX,
    )

    doc = Path("ai/common/rules/dialog-output.md").read_text(encoding="utf-8")
    assert CONFIRM_SENTINEL in doc
    assert TOAST_PREFIX in doc
    assert FACTS_PREFIX in doc
    assert PHOTO_PREFIX in doc


def test_brain_pins_code_injected_directives() -> None:
    # Both sides source-grepped (testing.md §27): the directives the code
    # prefixes onto prompts are quoted by the brain's Language rule, and the
    # two must carry the SAME bytes — a tone/dedupe pass that lowercases one
    # side silently breaks the match, and an eval belt grades outcomes, so it
    # cannot see it. The emitters are inline f-strings (no constant to import).
    from pathlib import Path

    brain_dialog = Path("libs/flows/brain_dialog.py").read_text(encoding="utf-8")
    assert 'f"OUTPUT-LANGUAGE: ' in brain_dialog, "emitter moved — repoint this pin"
    cli = Path("apps/potential/flows/text_input_cli.py").read_text(encoding="utf-8")
    assert 'f"OUTPUT-LANGUAGE: ' in cli, "emitter moved — repoint this pin"
    assert 'f"TRANSLATE TO ' in cli, "emitter moved — repoint this pin"

    brain_md = Path("ai/surfaces/potential-normalizer/CLAUDE.md")
    brain = brain_md.read_text(encoding="utf-8")
    assert "`OUTPUT-LANGUAGE: ru|uz`" in brain
    assert "`TRANSLATE TO <LANGUAGE>`" in brain


# ---- ф2 capture: frame seam (§4.7) --------------------------------------------

_CAP_LOOP = pytest.mark.asyncio(loop_scope="session")


def _cap_recorder(pool: Any) -> DialogRecorder:
    return DialogRecorder(BrainDialogsRepo(pool))


def _cap_ctx() -> ToolContext:
    return ToolContext(
        telegram_id=1, role=ManagerRole.MANAGER, bot=AsyncMock(), container=MagicMock()
    )


def _cap_deps(
    recorder: DialogRecorder,
    flow_run_id: str,
    *,
    output_language: str | None = None,
    dialog_key: int = 1,
) -> BrainTurnDeps:
    manager = AsyncMock()
    manager.recorder = recorder
    manager.surface = Surface.MANAGER_ANALYSES
    meta = DialogMeta(
        surface=Surface.MANAGER_ANALYSES,
        party="manager",
        flow_run_id=flow_run_id,
        initiator_id=dialog_key,
        dialog_key=dialog_key,
    )
    return BrainTurnDeps(
        bot=AsyncMock(),
        manager=manager,
        state=FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=dialog_key, user_id=dialog_key),
        ),
        target=DialogTarget(chat_id=dialog_key),
        dialog_key=dialog_key,
        output_language=output_language,
        capture_meta=meta,
    )


async def _outcome(pool: asyncpg.Pool, flow_run_id: str) -> str | None:
    row = await pool.fetchrow(
        "SELECT outcome FROM call_bot.brain_dialogs WHERE flow_run_id = $1",
        flow_run_id,
    )
    assert row is not None, "dialog row not opened"
    outcome: str | None = row["outcome"]
    return outcome


@_CAP_LOOP
async def test_feed_input_opens_dialog_row(test_pool: asyncpg.Pool) -> None:
    recorder = _cap_recorder(test_pool)
    frid = f"f-{uuid4()}"
    deps = _cap_deps(recorder, frid)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("готово", None)),
    ):
        await feed_input(deps, prompt="анализы", tool_context=_cap_ctx(), log_extra={})
        await drain_pending_streams()
    await recorder.drain()
    assert await _outcome(test_pool, frid) is None  # opened, not closed


@_CAP_LOOP
async def test_confirm_turn_closes_confirmed(test_pool: asyncpg.Pool) -> None:
    recorder = _cap_recorder(test_pool)
    frid = f"f-{uuid4()}"
    deps = _cap_deps(recorder, frid)
    await deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("сделал", None)),
    ):
        await confirm_turn(
            deps,
            tool_context=_cap_ctx(),
            outcome_ok=AsyncMock(return_value=True),
            on_success=AsyncMock(),
            log_extra={},
        )
    await recorder.drain()
    assert await _outcome(test_pool, frid) == "confirmed"
    # registry emptied: a second close_for is a no-op (outcome unchanged).
    recorder.close_for(Surface.MANAGER_ANALYSES, 1, 1, DialogOutcome.CANCELLED)
    await recorder.drain()
    assert await _outcome(test_pool, frid) == "confirmed"


@_CAP_LOOP
async def test_fatal_banner_closes_error_transient_keeps_open(
    test_pool: asyncpg.Pool,
) -> None:
    recorder = _cap_recorder(test_pool)
    fatal = f"f-{uuid4()}"
    deps = _cap_deps(recorder, fatal, dialog_key=1)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("", "credit limit reached, come back later")),
    ):
        await feed_input(deps, prompt="x", tool_context=_cap_ctx(), log_extra={})
        await drain_pending_streams()
    await recorder.drain()
    assert await _outcome(test_pool, fatal) == "error"

    transient = f"f-{uuid4()}"
    deps2 = _cap_deps(recorder, transient, dialog_key=2)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("", "timeout")),
    ):
        await feed_input(deps2, prompt="x", tool_context=_cap_ctx(), log_extra={})
        await drain_pending_streams()
    await recorder.drain()
    assert await _outcome(test_pool, transient) is None  # dialog stays open


@_CAP_LOOP
async def test_uz_guard_amends_shown(test_pool: asyncpg.Pool) -> None:
    recorder = _cap_recorder(test_pool)
    # Cyrillic Uzbek reply → the guard latinizes what the human reads → shown.
    cyrillic = f"f-{uuid4()}"
    deps = _cap_deps(recorder, cyrillic, output_language="uz", dialog_key=1)
    raw_cyr = "Салом"

    async def _rec_cyr(
        bot: Any, chat_id: int, mgr: Any, prompt: str, *, capture: Any = None, **kw: Any
    ) -> tuple[str, None]:
        # Mimic the engine contract: record the brain_reply the frame amends.
        assert capture is not None
        capture.record_turn(TurnActor.BRAIN, TurnKind.BRAIN_REPLY, {"text": raw_cyr})
        return raw_cyr, None

    with patch("libs.flows.brain_dialog.run_once", _rec_cyr):
        await feed_input(deps, prompt="x", tool_context=_cap_ctx(), log_extra={})
        await drain_pending_streams()
    await recorder.drain()
    row = await test_pool.fetchrow(
        "SELECT t.payload FROM call_bot.brain_dialog_turns t"
        " JOIN call_bot.brain_dialogs d ON d.id = t.dialog_id"
        " WHERE d.flow_run_id = $1 AND t.kind = 'brain_reply'",
        cyrillic,
    )
    assert row is not None
    assert row["payload"]["text"] == raw_cyr  # raw Cyrillic kept verbatim
    assert row["payload"]["shown"] and row["payload"]["shown"] != raw_cyr  # latinized

    # Clean-Latin reply with a [[TOAST:]] line → marker strip alone must NOT
    # trigger shown.
    latin = f"f-{uuid4()}"
    deps2 = _cap_deps(recorder, latin, output_language="uz", dialog_key=2)
    raw_lat = "Salom dunyo\n[[TOAST: tayyor]]"

    async def _rec_lat(
        bot: Any, chat_id: int, mgr: Any, prompt: str, *, capture: Any = None, **kw: Any
    ) -> tuple[str, None]:
        assert capture is not None
        capture.record_turn(TurnActor.BRAIN, TurnKind.BRAIN_REPLY, {"text": raw_lat})
        return raw_lat, None

    with patch("libs.flows.brain_dialog.run_once", _rec_lat):
        await feed_input(deps2, prompt="x", tool_context=_cap_ctx(), log_extra={})
        await drain_pending_streams()
    await recorder.drain()
    row2 = await test_pool.fetchrow(
        "SELECT t.payload FROM call_bot.brain_dialog_turns t"
        " JOIN call_bot.brain_dialogs d ON d.id = t.dialog_id"
        " WHERE d.flow_run_id = $1 AND t.kind = 'brain_reply'",
        latin,
    )
    assert row2 is not None
    assert "shown" not in row2["payload"]


async def test_feed_input_keys_run_once_by_dialog_key(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    """ф5а T4: the DM producer keys the session by dialog_key (== chat for a DM,
    but the group runner passes the case/send id) — run_once must forward it."""
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    feed_run_once = AsyncMock(return_value=("Ответ", None))
    with patch("libs.flows.brain_dialog.run_once", feed_run_once):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert feed_run_once.await_args is not None
    route = feed_run_once.await_args.kwargs["route"]
    assert route.session_tid == engine_deps.dialog_key


# ---- fix-1 T2: the inbound path never blocks, never goes silent (F2-38) --------


async def _make_feed_deps(bot: AsyncMock) -> BrainTurnDeps:
    storage = MemoryStorage()
    state = FSMContext(
        storage=storage,
        key=StorageKey(bot_id=1, chat_id=10, user_id=10),
    )
    await state.update_data(dialog_msg_ids=[111, 222])
    return BrainTurnDeps(
        bot=bot,
        manager=MagicMock(),
        state=state,
        target=DialogTarget(chat_id=10),
        dialog_key=10,
        output_language="ru",
    )


async def test_keyboard_strip_network_error_never_blocks_the_brain(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F2-38 live shape (10:58): «Connection reset by peer» on
    edit_message_reply_markup killed the whole intake. Cosmetic step —
    any failure is logged and skipped; the turn still fires."""
    bot = AsyncMock()
    bot.edit_message_reply_markup.side_effect = TelegramNetworkError(
        method=EditMessageText(chat_id=1, message_id=1, text="x"),
        message="Connection reset by peer",
    )
    fired: list[str] = []

    def _capture_stream(coro: Any, *, tid: int, name: str) -> None:
        fired.append(name)
        coro.close()

    monkeypatch.setattr(brain_dialog, "fire_and_forget_stream", _capture_stream)
    deps = await _make_feed_deps(bot)
    with structlog.testing.capture_logs() as logs:
        await feed_input(deps, prompt="привет", tool_context=MagicMock(), log_extra={})
    assert fired  # the brain hand-off happened despite the strip failure
    assert any(e["event"] == "brain_dialog_keyboard_strip_failed" for e in logs)


async def test_total_input_failure_shows_fallback_with_cancel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """F2-38 п.3: total failure → never dead silence — bilingual «не
    получилось» + the eternal ◀ + an error-topic page."""
    bot = AsyncMock()
    monkeypatch.setattr(
        brain_dialog,
        "_open_capture",
        AsyncMock(side_effect=RuntimeError("boom")),
    )
    deps = await _make_feed_deps(bot)
    with structlog.testing.capture_logs() as logs:
        await feed_input(deps, prompt="привет", tool_context=MagicMock(), log_extra={})
    assert any(e["event"] == "brain_dialog_input_failed" for e in logs)
    sent = bot.send_message.await_args
    assert sent.kwargs["text"] == FlowPrompts.brain_input_failed()
    kb = sent.kwargs["reply_markup"].inline_keyboard
    assert len(kb) == 1 and len(kb[0]) == 1  # the lone ◀ Отмена row


# ---- fix-1 T3: marker hygiene — parse first, strip ANY marker (F2-16, F2-46) ---


def test_confirm_before_toast_and_facts_is_still_a_confirm() -> None:
    """F2-16 live shape (lab General 2026-07-21 15:11) — a semantically
    perfect relay confirm lost its ✅ because CONFIRM was not last."""
    text = (
        "**Xabar:** Ertaga soat 14:00\n"
        "[[CONFIRM]]\n"
        "[[TOAST: 📢 Yuborildi]]\n"
        '[[FACTS: {"kind": "relay_out"}]]'
    )
    parsed = parse_reply_markers(text)
    assert parsed.is_confirm is True
    assert parsed.toast == "📢 Yuborildi"
    assert parsed.facts == '{"kind": "relay_out"}'
    assert "[[" not in parsed.body


def test_confirm_then_toast_is_a_confirm() -> None:
    """F2-46 live shape (12:39) — the producer's deliver-to-lab confirm."""
    text = "Отправляю вопрос в лабораторию\n[[CONFIRM]]\n[[TOAST: 💬 Отправляю]]"
    assert parse_reply_markers(text).is_confirm is True


def test_confirm_last_still_works() -> None:
    parsed = parse_reply_markers("Готово?\n[[CONFIRM]]")
    assert parsed.is_confirm is True
    assert parsed.body == "Готово?"


def test_confirm_followed_by_human_text_is_not_a_confirm() -> None:
    parsed = parse_reply_markers("До\n[[CONFIRM]]\nа это ещё человеческий текст")
    assert parsed.is_confirm is False


def test_photo_after_confirm_is_tolerated() -> None:
    parsed = parse_reply_markers("Она?\n[[CONFIRM]]\n[[PHOTO: abc123]]")
    assert parsed.is_confirm is True
    assert parsed.photo_ids == ("abc123",)


def test_unknown_marker_line_never_reaches_the_person() -> None:
    """F2-46 п.1: a raw [[…]] on a human screen is an impossible event —
    including markers this engine version does not know yet."""
    body = scrub_marker_fragments("ответ\n[[REPLY:#5]]\nещё строка", {})
    assert body == "ответ\nещё строка"


def test_mid_text_confirm_line_is_scrubbed_from_display() -> None:
    body = scrub_marker_fragments("До\n[[CONFIRM]]\nпосле", {})
    assert "[[CONFIRM]]" not in body


def test_human_line_in_double_brackets_is_kept() -> None:
    """The central grammar wants an UPPERCASE marker name — a human quote
    opening with [[« is not marker debris (over-strip guard, grill §5.3)."""
    text = "[[«цитата» — человеческая строка]]"
    assert scrub_marker_fragments(text, {}) == text


# ---- fix-1 T5: engine group sends ride GroupSender (F2-21 residue) ------------


def _deps_with(**overrides: Any) -> BrainTurnDeps:
    """A BrainTurnDeps with the engine_deps defaults, overridable per test."""
    base: dict[str, Any] = {
        "bot": AsyncMock(),
        "manager": AsyncMock(),
        "state": FSMContext(
            storage=MemoryStorage(),
            key=StorageKey(bot_id=1, chat_id=1, user_id=1),
        ),
        "target": DialogTarget(chat_id=1),
        "dialog_key": 1,
        "output_language": None,
    }
    return BrainTurnDeps(**{**base, **overrides})


async def test_group_reply_rides_group_sender() -> None:
    """F2-21 residue: no raw bot.send_* toward a forum group — the engine's
    replies queue through the ONE flood-aware gateway."""
    bot = AsyncMock()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=5)
    deps = _deps_with(
        bot=bot,
        target=DialogTarget(chat_id=-100123, thread_id=42),
        observer_seam=ObserverSeam(on_reply_posted=AsyncMock()),
        group_sender=sender,
    )
    ids = await brain_reply_send.send_reply(deps, "**ответ**", None, ())
    assert ids == [5]
    bot.send_message.assert_not_awaited()
    kwargs = sender.send_message.await_args.kwargs
    assert kwargs["message_thread_id"] == 42
    assert kwargs["parse_mode"] == "HTML"
    assert "<b>ответ</b>" in kwargs["text"]


async def test_dm_reply_still_uses_bot() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=6)
    deps = _deps_with(bot=bot, target=DialogTarget(chat_id=777))
    ids = await brain_reply_send.send_reply(deps, "ответ", None, ())
    assert ids == [6]
    bot.send_message.assert_awaited_once()


async def test_double_failure_pages_fallback_send_failed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Post-work mutation gap: when the inbound path dies AND the bilingual
    fallback send itself dies, the human got NOTHING — the F2-38 contract is
    one ERROR page (`brain_dialog_fallback_send_failed`), distinguishable
    from a delivered fallback. Gutting that page kept the suite green."""
    monkeypatch.setattr(
        brain_dialog,
        "_feed_input_body",
        AsyncMock(side_effect=RuntimeError("engine died")),
    )
    monkeypatch.setattr(
        brain_dialog,
        "_send_plain",
        AsyncMock(
            side_effect=TelegramNetworkError(
                method=EditMessageText(chat_id=1, message_id=1, text="x"),
                message="Connection reset by peer",
            )
        ),
    )
    deps = await _make_feed_deps(AsyncMock())

    with structlog.testing.capture_logs() as logs:
        await feed_input(deps, prompt="привет", tool_context=MagicMock(), log_extra={})

    assert any(
        e["event"] == "brain_dialog_fallback_send_failed" and e["log_level"] == "error"
        for e in logs
    )


async def test_the_thinking_placeholder_wears_no_keyboard(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    """fix-2 ledger 2 (owner): «на бегающем тексте с тремя точками кнопка
    отмены не нужна там». The progress bubble carries no buttons at all;
    buttons live only on screens that WAIT for the manager (the confirm and
    question keyboards, F2-37). Reverses fix-5 F2-44."""
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Готово", None)),
    ) as run:
        await feed_input(
            engine_deps,
            prompt="INPUT: x",
            tool_context=ctx,
            log_extra={"flow_run_id": "t"},
        )
        await drain_pending_streams()
    assert run.await_args is not None
    route = run.await_args.kwargs["route"]
    assert not hasattr(route, "placeholder_markup")


async def test_a_group_still_thinks_silently() -> None:
    """F2-47 survives the F2-44 removal: a negative chat id posts no
    placeholder at all (re-homed from the deleted mechanism test)."""
    bot = AsyncMock()
    placeholder, error = await _open_placeholder(bot, -100500, 12)
    assert placeholder is None
    assert error is None
    bot.send_message.assert_not_awaited()


async def test_a_leading_question_icon_never_reaches_the_screen(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    """fix-2 ledger 6 (owner: «эра ❓ закончилась»). The producer surface's own
    brain rules ALREADY banned the icon and the owner still saw it live, so the
    ban gets a deterministic seatbelt — the `guard_uzbek_latin` precedent."""
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("❓ Зачем ей АМГ?", None)),
    ):
        await feed_input(
            engine_deps,
            prompt="INPUT: x",
            tool_context=ctx,
            log_extra={"flow_run_id": "t"},
        )
        await drain_pending_streams()
    sent = _as_mock(engine_deps.bot).send_message.await_args
    assert sent is not None
    body = sent.kwargs.get("text") or sent.args[1]
    assert "❓" not in body
    assert body.startswith("Зачем")


def test_the_open_dialog_accepts_a_video() -> None:
    # vision-speed §4.7: Gemini reads a gs:// clip natively (audio included), so
    # the dialog no longer has to refuse one.
    from libs.flows.brain_dialog import register_content_rules
    from libs.middleware.dialog.content_filter import ContentFilterMiddleware

    mw = ContentFilterMiddleware(default_msg=lambda: "x")
    register_content_rules(mw)
    state_key = BrainDialogSG.in_dialog.state
    assert state_key is not None
    rule = mw._rules[state_key]
    assert rule.allowed == frozenset({"text", "photo", "document", "video"})


def test_the_content_rule_is_a_private_chat_concern_only() -> None:
    # Clarify C3: the middleware returns early for every non-private chat, so
    # widening this rule cannot touch the lab or doctor group dialogs.
    from pathlib import Path

    src = Path("libs/middleware/dialog/content_filter.py").read_text(encoding="utf-8")
    assert 'if event.chat.type != "private":' in src


# ---- vision-speed T10: the confrontation shows EVERY face at once -----------


async def test_two_whitelisted_photos_ride_one_album(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # C37 principle 3: N candidates → N photos in ONE message, not a drip feed.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["p1", "p2"])
    bot = _as_mock(engine_deps.bot)
    bot.send_media_group.return_value = [
        MagicMock(message_id=910),
        MagicMock(message_id=911),
    ]
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Кто из них?\n[[PHOTO: p1, p2]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    bot.send_photo.assert_not_awaited()
    media = bot.send_media_group.await_args.kwargs["media"]
    assert [m.media for m in media] == ["p1", "p2"]
    # the caption rides the LAST item (F2-55: it renders under the whole pack)
    assert media[-1].caption and "Кто из них?" in media[-1].caption
    assert media[0].caption is None


async def test_the_album_keyboard_rides_its_own_trailing_message(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # An album accepts NO reply_markup — the ◀ must have its own carrier.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["p1", "p2"])
    bot = _as_mock(engine_deps.bot)
    bot.send_media_group.return_value = [MagicMock(message_id=920)]
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Она же?\n[[PHOTO: p1, p2]]\n[[CONFIRM]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert "reply_markup" not in bot.send_media_group.await_args.kwargs
    assert last_send_kwargs(bot)["reply_markup"] is not None


async def test_album_caption_overflow_leaves_every_item_bare(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # Telegram caps a caption at 1024 chars — an over-long body must not ride
    # any album item, or Telegram rejects the whole sendMediaGroup.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["p1", "p2"])
    bot = _as_mock(engine_deps.bot)
    bot.send_media_group.return_value = [MagicMock(message_id=950)]
    long_body = "оченьдлинно" * 100  # ≫ 1024 chars
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=(f"{long_body}\n[[PHOTO: p1, p2]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    media = bot.send_media_group.await_args.kwargs["media"]
    assert all(m.caption is None for m in media)


async def test_album_caption_overflow_carrier_is_the_full_body(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # When the body cannot ride the pack as a caption, the trailing carrier
    # must be the body itself — a short confirm prompt would silently REPLACE
    # the brain's actual answer to the manager.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["p1", "p2"])
    bot = _as_mock(engine_deps.bot)
    bot.send_media_group.return_value = [MagicMock(message_id=951)]
    long_body = "первая нашлась в мае, вторая в июле — " + "детали " * 200
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=(f"{long_body}\n[[PHOTO: p1, p2]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    assert "первая нашлась в мае" in last_send_kwargs(bot)["text"]


async def test_a_duplicated_id_posts_its_photo_once(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # A brain that stutters ([[PHOTO: p1, p1]]) must not show the same face
    # twice — one face per candidate (C37 principle 3).
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["p1"])
    bot = _as_mock(engine_deps.bot)
    bot.send_photo.return_value = MagicMock(message_id=952)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Она?\n[[PHOTO: p1, p1]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    bot.send_media_group.assert_not_awaited()
    bot.send_photo.assert_awaited_once()


async def test_a_hallucinated_id_is_dropped_and_the_rest_still_posts(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # C13 per id: one survivor takes the SINGLE-photo path, never an album.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["p1"])
    bot = _as_mock(engine_deps.bot)
    bot.send_photo.return_value = MagicMock(message_id=930)
    with (
        structlog.testing.capture_logs() as logs,
        patch(
            "libs.flows.brain_dialog.run_once",
            AsyncMock(return_value=("Смотри\n[[PHOTO: p1, INVENTED]]", None)),
        ),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    bot.send_media_group.assert_not_awaited()
    assert _sent_file(bot.send_photo) == "p1"
    assert any(e["event"] == "brain_dialog_photo_rejected" for e in logs)


async def test_one_photo_still_takes_the_captioned_single_send(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # The 1-photo path is byte-identical to before the album work.
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=["p1"])
    bot = _as_mock(engine_deps.bot)
    bot.send_photo.return_value = MagicMock(message_id=940)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Её карточка\n[[PHOTO: p1]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    bot.send_media_group.assert_not_awaited()
    assert bot.send_photo.await_args.kwargs["caption"]


async def test_an_eleventh_face_arrives_as_a_plain_photo_not_a_crash(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # 11 ids chunk into [10, 1] — Telegram rejects a 1-item sendMediaGroup
    # (2-10 required), so the remainder face must travel as a plain photo,
    # carrying the caption as the LAST posted item.
    ids = [f"p{i}" for i in range(11)]
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=ids)
    bot = _as_mock(engine_deps.bot)
    bot.send_media_group.return_value = [MagicMock(message_id=960)]
    bot.send_photo.return_value = MagicMock(message_id=961)
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Все они\n[[PHOTO: " + ", ".join(ids) + "]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    calls = bot.send_media_group.await_args_list
    assert [len(c.kwargs["media"]) for c in calls] == [10]
    assert calls[0].kwargs["media"][-1].caption is None
    bot.send_photo.assert_awaited_once()
    assert _sent_file(bot.send_photo) == "p10"
    assert "Все они" in bot.send_photo.await_args.kwargs["caption"]


async def test_more_than_ten_candidates_chunk_into_successive_albums(
    engine_deps: BrainTurnDeps, ctx: ToolContext
) -> None:
    # Telegram caps an album at 10; the caption belongs to the LAST pack.
    ids = [f"p{i}" for i in range(12)]
    await engine_deps.state.set_state(BrainDialogSG.in_dialog)
    await engine_deps.state.update_data(identity_photo_ids=ids)
    bot = _as_mock(engine_deps.bot)
    bot.send_media_group.return_value = [MagicMock(message_id=950)]
    with patch(
        "libs.flows.brain_dialog.run_once",
        AsyncMock(return_value=("Все они\n[[PHOTO: " + ", ".join(ids) + "]]", None)),
    ):
        await feed_input(engine_deps, prompt="INPUT: x", tool_context=ctx, log_extra={})
        await drain_pending_streams()
    calls = bot.send_media_group.await_args_list
    assert [len(c.kwargs["media"]) for c in calls] == [10, 2]
    assert calls[0].kwargs["media"][-1].caption is None
    assert calls[-1].kwargs["media"][-1].caption
