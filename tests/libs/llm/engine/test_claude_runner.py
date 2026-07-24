from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncGenerator
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram.exceptions import TelegramForbiddenError, TelegramNetworkError

from libs.llm.engine import claude_runner
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.claude_runner import (
    SessionRoute,
    cancel_pending,
    drain_pending_streams,
    fire_and_forget_stream,
    run_once,
)
from libs.templates.waiting_phrases import get_launch_phrase, with_dots


class _FakeMgr:
    def __init__(self, events: list[MagicMock]) -> None:
        self._events = events

    async def send(
        self, _tid: int, _prompt: str, **_kw: Any
    ) -> AsyncGenerator[MagicMock]:
        for e in self._events:
            yield e


def _as_mgr(fake: _FakeMgr) -> ClaudeProcessManager:
    return cast(ClaudeProcessManager, fake)


def _evt(kind: str, text: str = "") -> MagicMock:
    m = MagicMock()
    m.kind = kind
    m.text = text
    return m


@pytest.mark.asyncio
async def test_run_once_group_posts_no_placeholder_at_all(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # fix-1 F2-47 (supersedes fix-2 §4.11A's static-placeholder half): a GROUP
    # (negative chat id) gets NO placeholder at all — nothing sent, nothing
    # edited, nothing deleted. The manager-DM animation is untouched.
    real_sleep = asyncio.sleep

    async def fast_sleep(_s: float) -> None:
        await real_sleep(0)  # let the animator (if any) tick without real delay

    monkeypatch.setattr("libs.llm.engine.claude_runner.asyncio.sleep", fast_sleep)
    release = asyncio.Event()

    class _Mgr:
        async def send(self, *_a: Any, **_k: Any) -> AsyncGenerator[MagicMock]:
            await release.wait()
            yield _evt("end", "answer")

    async def drive(chat_id: int) -> AsyncMock:
        release.clear()
        bot = AsyncMock()
        bot.send_message.return_value = MagicMock(message_id=99)
        task = asyncio.ensure_future(
            run_once(
                bot,
                chat_id=chat_id,
                process_manager=cast(ClaudeProcessManager, _Mgr()),
                prompt="P",
                route=SessionRoute(thread_id=55),
            )
        )
        for _ in range(10):  # give the animator turns to tick, if it exists
            await real_sleep(0)
        release.set()
        await task
        return bot

    group_bot = await drive(-1001234)
    group_bot.send_message.assert_not_awaited()  # GROUP: no placeholder
    group_bot.edit_message_text.assert_not_awaited()  # GROUP: zero tick edits
    group_bot.delete_message.assert_not_awaited()  # nothing to clean up

    dm_bot = await drive(1234)
    dm_bot.edit_message_text.assert_awaited()  # DM animation untouched


@pytest.mark.asyncio
async def test_run_once_returns_text_no_draft_call() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=777)
    mgr = _FakeMgr([_evt("end", "Привет, это ответ")])

    text, error = await run_once(
        bot, chat_id=123, process_manager=_as_mgr(mgr), prompt="hi"
    )

    assert text == "Привет, это ответ"
    assert error is None
    # No draft API on the new surface.
    assert not bot.send_message_draft.called
    # placeholder was sent then deleted (animation surface).
    bot.send_message.assert_awaited()
    bot.delete_message.assert_awaited_with(123, 777)


@pytest.mark.asyncio
async def test_run_once_placeholder_in_thread() -> None:
    # Task 1 (1d): the transient placeholder must land in the topic thread —
    # a group-topic dialog with a DM-posted placeholder is a visible glitch.
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=5)
    mgr = _FakeMgr([_evt("end", "ok")])

    await run_once(
        bot,
        chat_id=1,
        process_manager=_as_mgr(mgr),
        prompt="hi",
        route=SessionRoute(thread_id=777),
    )

    assert bot.send_message.await_args.kwargs["message_thread_id"] == 777


@pytest.mark.asyncio
async def test_run_once_surfaces_error() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    mgr = _FakeMgr([_evt("error", "overloaded 529")])

    text, error = await run_once(
        bot, chat_id=1, process_manager=_as_mgr(mgr), prompt="hi"
    )
    assert text == ""
    assert error == "overloaded 529"


@pytest.mark.asyncio
async def test_fire_and_forget_tracks_and_clears_by_tid() -> None:
    ran = asyncio.Event()

    async def _coro() -> None:
        ran.set()

    fire_and_forget_stream(_coro(), tid=55, name="t-55")
    assert 55 in claude_runner._pending
    await drain_pending_streams()
    await asyncio.sleep(0)
    assert ran.is_set()
    assert 55 not in claude_runner._pending


@pytest.mark.asyncio
async def test_cancel_pending_cancels_the_tids_task() -> None:
    started = asyncio.Event()

    async def _never() -> None:
        started.set()
        await asyncio.Event().wait()

    fire_and_forget_stream(_never(), tid=99, name="t-99")
    await started.wait()
    task = claude_runner._pending[99]
    cancel_pending(99)
    await asyncio.gather(task, return_exceptions=True)
    assert task.cancelled()
    assert 99 not in claude_runner._pending


@pytest.mark.asyncio
async def test_run_once_retry_event_edits_placeholder_banner() -> None:
    # api_retry → the placeholder is EDITED with the retry banner (not a new
    # message); the stream then ends normally. Kills the mutation that drops
    # the retry-edit branch in run_once.
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=5)
    mgr = _FakeMgr([_evt("retry", "2/10"), _evt("end", "готово")])

    text, error = await run_once(
        bot, chat_id=9, process_manager=_as_mgr(mgr), prompt="hi"
    )

    assert text == "готово"
    assert error is None
    edited = [c.kwargs.get("text", "") for c in bot.edit_message_text.call_args_list]
    assert any("2/10" in t for t in edited)  # retry banner reached the placeholder


@pytest.mark.asyncio
async def test_run_once_compacting_event_edits_placeholder_banner() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=5)
    mgr = _FakeMgr([_evt("compacting", ""), _evt("end", "ok")])

    text, error = await run_once(
        bot, chat_id=9, process_manager=_as_mgr(mgr), prompt="hi"
    )

    assert text == "ok"
    assert error is None
    edited = [c.kwargs.get("text", "") for c in bot.edit_message_text.call_args_list]
    assert any("🔄" in t for t in edited)  # compacting banner reached the placeholder


@pytest.mark.asyncio
async def test_leave_claude_surface_cancels_stops_and_runs_after() -> None:
    # The unified catch-all: cancel the in-flight runner task, stop every
    # manager's process, then run the surface-specific `after` cleanup.
    started = asyncio.Event()

    async def _never() -> None:
        started.set()
        await asyncio.Event().wait()

    fire_and_forget_stream(_never(), tid=77, name="t-77")
    await started.wait()
    task = claude_runner._pending[77]

    mgr_a = MagicMock(clear_memory=AsyncMock())
    mgr_b = MagicMock(clear_memory=AsyncMock())
    after = AsyncMock()

    await claude_runner.leave_claude_surface(
        77, (mgr_a, mgr_b), operator_id=77, after=after
    )
    await asyncio.gather(task, return_exceptions=True)

    assert task.cancelled()
    mgr_a.stop_background.assert_called_once_with(77)
    mgr_b.stop_background.assert_called_once_with(77)
    after.assert_awaited_once()


@pytest.mark.asyncio
async def test_leave_claude_surface_is_safe_with_nothing_pending() -> None:
    # Over-call safety: no runner task, no process — still runs `after`.
    mgr = MagicMock(clear_memory=AsyncMock())
    after = AsyncMock()
    await claude_runner.leave_claude_surface(404, (mgr,), operator_id=404, after=after)
    mgr.stop_background.assert_called_once_with(404)
    after.assert_awaited_once()


@pytest.mark.asyncio
async def test_anim_edit_failure_does_not_destroy_answer() -> None:
    # A transient network blip in one of the cosmetic ~1.5 s animation edits
    # must NOT become a stored exception that re-raises at the finally's
    # `await anim`, skipping the placeholder delete and discarding a fully
    # received answer.
    import libs.llm.engine.claude_runner as cr

    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=42)
    bot.edit_message_text.side_effect = TelegramNetworkError(
        method=AsyncMock(), message="Request timeout error"
    )

    class _SlowMgr:
        async def send(
            self, _tid: int, _prompt: str, **_kw: Any
        ) -> AsyncGenerator[MagicMock]:
            await asyncio.sleep(0.05)  # let the animation tick and fail
            yield _evt("end", "ответ доставлен")

    with patch.object(cr, "_ANIM_INTERVAL", 0.01):
        text, error = await run_once(
            bot,
            chat_id=7,
            process_manager=cast(ClaudeProcessManager, _SlowMgr()),
            prompt="hi",
        )

    assert text == "ответ доставлен"  # answer survives the cosmetic failure
    assert error is None
    bot.delete_message.assert_awaited_with(7, 42)  # placeholder still deleted


@pytest.mark.asyncio
async def test_run_once_error_path_still_deletes_placeholder() -> None:
    # The placeholder delete lives in the finally — an error stream must not
    # leave an orphaned waiting-phrase bubble on screen.
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=8)
    mgr = _FakeMgr([_evt("error", "overloaded 529")])

    await run_once(bot, chat_id=3, process_manager=_as_mgr(mgr), prompt="hi")

    bot.delete_message.assert_awaited_with(3, 8)


def test_with_dots_cycles_one_to_three() -> None:
    assert with_dots("x", 0) == "x."
    assert with_dots("x", 1) == "x.."
    assert with_dots("x", 2) == "x..."
    assert with_dots("x", 3) == "x."


def test_launch_phrase_uz_branch() -> None:
    from libs.core.i18n import _lang_var

    token = _lang_var.set("uz")
    try:
        assert get_launch_phrase() == "⏳ Ishga tushyapman"
    finally:
        _lang_var.reset(token)
    assert get_launch_phrase() == "⏳ Запускаюсь"


@pytest.mark.asyncio
async def test_animation_phase1_until_init_then_phrases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Faked clock: capture the texts the animator edits; init flips the phase.
    import libs.llm.engine.claude_runner as cr

    edits: list[str] = []
    sleeps: list[float] = []
    started = asyncio.Event()

    async def fake_sleep(s: float) -> None:
        sleeps.append(s)
        if len(sleeps) == 3:  # flip to phase 2 after 3 ticks
            started.set()
        if len(sleeps) > 6:
            raise asyncio.CancelledError

    bot = AsyncMock()

    async def record_edit(**kw: Any) -> None:
        edits.append(kw["text"])

    bot.edit_message_text.side_effect = record_edit
    monkeypatch.setattr("libs.llm.engine.claude_runner.asyncio.sleep", fake_sleep)
    with contextlib.suppress(asyncio.CancelledError):
        await cr._animate(bot, 1, 10, started)
    launch = get_launch_phrase()
    # Ticks 1-3: launch phrase + walking dots; ticks 4+: thinking phrases.
    assert edits[0] == f"{launch}.."  # tick 1
    assert edits[1] == f"{launch}..."  # tick 2
    assert edits[2].startswith(launch) is False  # phase 2 — a thinking phrase
    assert all(e.endswith((".", "..", "...")) for e in edits)
    assert sleeps[0] == cr._ANIM_INTERVAL  # cadence unchanged: 1.5 s


@pytest.mark.asyncio
async def test_animation_phase2_phrase_advances_every_4th_tick(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Mutation lock on the cadence (design §2.7): the phrase holds for 4 ticks
    # (dots keep walking), then advances — not every tick, not every 5th.
    import libs.llm.engine.claude_runner as cr

    counter = iter(range(100))
    monkeypatch.setattr(cr, "get_random_phrase", lambda: f"P{next(counter)}")

    sleeps: list[float] = []

    async def fake_sleep(_s: float) -> None:
        sleeps.append(_s)
        if len(sleeps) > 9:
            raise asyncio.CancelledError

    monkeypatch.setattr("libs.llm.engine.claude_runner.asyncio.sleep", fake_sleep)
    edits: list[str] = []
    bot = AsyncMock()

    async def record_edit(**kw: Any) -> None:
        edits.append(kw["text"])

    bot.edit_message_text.side_effect = record_edit
    started = asyncio.Event()
    started.set()  # phase 2 from the very first tick
    with contextlib.suppress(asyncio.CancelledError):
        await cr._animate(bot, 1, 10, started)
    bases = [e.rstrip(".") for e in edits]
    # P0 drawn before the loop holds ticks 1-3; advances at ticks 4 and 8.
    assert bases == ["P0", "P0", "P0", "P1", "P1", "P1", "P1", "P2", "P2"]


@pytest.mark.asyncio
async def test_run_once_passes_remember_and_on_init() -> None:
    import libs.llm.engine.claude_runner as cr

    bot = AsyncMock()
    bot.send_message.return_value = SimpleNamespace(message_id=10)
    captured: dict[str, Any] = {}

    async def fake_send(tid: int, prompt: str, **kw: Any) -> AsyncGenerator[Any]:
        captured.update(kw)
        yield SimpleNamespace(kind="end", text="ok")

    pm = AsyncMock()
    pm.send = fake_send
    answer, err = await cr.run_once(bot, 1, pm, "q", remember=False)
    assert answer == "ok" and err is None
    assert captured["remember"] is False
    assert callable(captured["on_init"])


@pytest.mark.asyncio
async def test_leave_claude_surface_clears_manager_memory() -> None:
    from libs.llm.engine.claude_runner import leave_claude_surface

    pm = AsyncMock()
    pm.recorder = None  # bare manager — capture off (ф2 close_for guard skips)
    await leave_claude_surface(7, (pm,), operator_id=7)
    pm.clear_memory.assert_awaited_once_with(7)


@pytest.mark.asyncio
async def test_run_once_cancelled_mid_stream_still_deletes_placeholder() -> None:
    # Cancel is a first-class flow (normalizer_kill / leave_claude_surface both
    # cancel_pending the runner while run_once awaits the stream). The finally
    # MUST still run under CancelledError: anim cancelled, placeholder deleted —
    # otherwise every Cancel press leaves a frozen «⏳ ...» bubble on screen.
    import libs.llm.engine.claude_runner as cr

    bot = AsyncMock()
    bot.send_message.return_value = SimpleNamespace(message_id=77)
    stream_entered = asyncio.Event()

    async def fake_send(tid: int, prompt: str, **_kw: Any) -> AsyncGenerator[Any]:
        stream_entered.set()
        await asyncio.sleep(30)
        yield SimpleNamespace(kind="end", text="never")

    pm = AsyncMock()
    pm.send = fake_send

    async def consume() -> None:
        await cr.run_once(bot, 5, pm, "q")

    cr.fire_and_forget_stream(consume(), tid=5, name="t-cancel-mid")
    await asyncio.wait_for(stream_entered.wait(), 2)
    cr.cancel_pending(5)
    await cr.drain_pending_streams()

    bot.delete_message.assert_awaited_with(5, 77)


@pytest.mark.asyncio
async def test_run_once_placeholder_send_forbidden_returns_error() -> None:
    # Bot blocked before the placeholder exists: run_once must RETURN the
    # error (never raise) so the caller's banner path stays in control, and
    # must not try to delete a message that was never sent.
    import libs.llm.engine.claude_runner as cr

    bot = AsyncMock()
    bot.send_message.side_effect = TelegramForbiddenError(
        method=MagicMock(), message="bot was blocked by the user"
    )
    pm = AsyncMock()

    answer, err = await cr.run_once(bot, 5, pm, "q")

    assert answer == ""
    assert err is not None and "placeholder send failed" in err
    bot.delete_message.assert_not_awaited()


# ---- ф2 capture: leave_claude_surface closes the framed dialog (§4.7) ----------


@pytest.mark.asyncio(loop_scope="session")
async def test_leave_closes_capture_with_outcome(test_pool: Any) -> None:
    from uuid import uuid4

    from libs.llm.capture.model import DialogMeta, DialogOutcome
    from libs.llm.capture.recorder import DialogRecorder
    from libs.llm.capture.repo import BrainDialogsRepo
    from libs.models.enums import Surface

    recorder = DialogRecorder(BrainDialogsRepo(test_pool))

    async def _outcome(frid: str) -> str | None:
        row = await test_pool.fetchrow(
            "SELECT outcome FROM call_bot.brain_dialogs WHERE flow_run_id = $1", frid
        )
        assert row is not None
        outcome: str | None = row["outcome"]
        return outcome

    def _mgr(tid: int) -> Any:
        m = MagicMock(clear_memory=AsyncMock())
        m.recorder = recorder
        m.surface = Surface.MANAGER_ANALYSES
        return m

    def _meta(frid: str, tid: int) -> DialogMeta:
        return DialogMeta(
            surface=Surface.MANAGER_ANALYSES,
            party="manager",
            flow_run_id=frid,
            initiator_id=tid,
            dialog_key=tid,
        )

    # explicit outcome
    frid_c = f"f-{uuid4()}"
    await recorder.open(_meta(frid_c, 88))
    await claude_runner.leave_claude_surface(
        88, (_mgr(88),), operator_id=88, capture_outcome=DialogOutcome.CONFIRMED
    )
    await recorder.drain()
    assert await _outcome(frid_c) == "confirmed"

    # default outcome
    frid_x = f"f-{uuid4()}"
    await recorder.open(_meta(frid_x, 89))
    await claude_runner.leave_claude_surface(89, (_mgr(89),), operator_id=89)
    await recorder.drain()
    assert await _outcome(frid_x) == "cancelled"

    # a recorder=None manager is untouched (no crash)
    m_none = MagicMock(clear_memory=AsyncMock())
    m_none.recorder = None
    m_none.surface = None
    await claude_runner.leave_claude_surface(999, (m_none,), operator_id=999)
    await recorder.drain()


@pytest.mark.asyncio
async def test_run_once_keys_the_session_by_tid_not_chat_id() -> None:
    """ф5а §4.4 live-defect fix: for a group dialog the session pointer must be
    keyed by the DIALOG (case/send id), never the group chat id — otherwise every
    topic of one group shares one session and clear_memory clears a key that was
    never written."""
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    seen: list[int] = []

    async def fake_send(tid: int, _prompt: str, **kwargs: Any) -> AsyncGenerator[Any]:
        seen.append(tid)
        on_init = kwargs.get("on_init")
        if on_init is not None:
            on_init()
        yield _evt("end", "ok")

    mgr = MagicMock()
    mgr.send = fake_send
    # Negative chat id (a group) — the route keys the session, the chat routes UI.
    await run_once(
        bot,
        -100500,
        cast(ClaudeProcessManager, mgr),
        "p",
        route=SessionRoute(session_tid=42),
    )
    assert seen == [42]


@pytest.mark.asyncio
async def test_run_once_defaults_tid_to_chat_id() -> None:
    """No tid → the session is keyed by chat_id (every existing DM caller stays
    behaviour-identical)."""
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    seen: list[int] = []

    async def fake_send(tid: int, _prompt: str, **kwargs: Any) -> AsyncGenerator[Any]:
        seen.append(tid)
        on_init = kwargs.get("on_init")
        if on_init is not None:
            on_init()
        yield _evt("end", "ok")

    mgr = MagicMock()
    mgr.send = fake_send
    await run_once(bot, -777, cast(ClaudeProcessManager, mgr), "p")
    assert seen == [-777]


# ---- fix-1 T4: groups think silently — no placeholder at all (F2-47) ----------


@pytest.mark.asyncio
async def test_group_run_once_sends_nothing_itself() -> None:
    """F2-47 owner verbatim: «в группе… думает тихо под капотом» — the
    engine posts NO placeholder, edits nothing, deletes nothing."""
    bot = AsyncMock()
    mgr = _FakeMgr([_evt("retry", "1/3"), _evt("end", "ответ")])
    answer, error = await run_once(
        bot, chat_id=-1001234, process_manager=_as_mgr(mgr), prompt="prompt"
    )
    assert (answer, error) == ("ответ", None)
    bot.send_message.assert_not_awaited()
    bot.edit_message_text.assert_not_awaited()
    bot.delete_message.assert_not_awaited()


@pytest.mark.asyncio
async def test_dm_run_once_keeps_the_placeholder() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=77)
    mgr = _FakeMgr([_evt("end", "ответ")])
    answer, _ = await run_once(
        bot, chat_id=555, process_manager=_as_mgr(mgr), prompt="prompt"
    )
    assert answer == "ответ"
    bot.send_message.assert_awaited_once()
    bot.delete_message.assert_awaited_once_with(555, 77)
