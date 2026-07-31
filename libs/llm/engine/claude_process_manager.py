from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Literal, cast
from uuid import uuid4

import structlog
from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKError, query
from claude_agent_sdk.types import (
    AssistantMessage,
    MirrorErrorMessage,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ToolsPreset,
)

from libs.llm.capture.model import (
    DialogMeta,
    DialogOutcome,
    TurnActor,
    TurnKind,
    party_for_surface,
)
from libs.llm.engine.claude_pool import DEFAULT_POOL, ClaudePool
from libs.llm.engine.redis_session_store import RedisSessionStore
from libs.llm.mcp import build_assistant_server

if TYPE_CHECKING:
    from claude_agent_sdk.types import (
        HookEvent,
        HookMatcher,
        SessionStore,
        SystemPromptPreset,
    )

    from libs.llm.capture.recorder import DialogHandle, DialogRecorder
    from libs.llm.mcp import ToolContext
    from libs.models.enums import Surface

logger = structlog.get_logger(__name__)

type _PublicKind = Literal["retry", "compacting", "error", "end"]

# Per-read idle deadline (design §2.2): each SDK message resets the window;
# fires ONLY on real silence. 120 s covers Opus thinking before its first token.
_STREAM_IDLE_TIMEOUT: float = 120.0

# Pin the SDK transport buffer at its current 1 MiB default EXPLICITLY — the
# `result` frame carries the whole answer as one JSON line; an upstream default
# change must not silently start rejecting long Opus answers.
_MAX_BUFFER_SIZE: int = 1024 * 1024

type ClaudeModel = Literal["sonnet", "opus"]

# A CLI error result whose subtype names a TURN problem, not a session one. A
# turn cap is the brain running out of steps — the session behind it is healthy
# and MUST NOT be thrown away (the 2026-07-31 amnesia: the engine re-asked with
# the bare INPUT and the manager was told «Фото до меня не дошло»). Deliberately
# conservative: `error_during_execution` can be a corrupt-resume crash and stays
# in the retry class.
TURN_ERROR_SUBTYPES: Final[frozenset[str]] = frozenset({"error_max_turns"})

# What to do when a RESUMED attempt truly failed. "retry_bare" (the status quo)
# silently re-asks the same question on a fresh session — fine for a one-shot
# surface, amnesia for a stateful dialog. "fail_and_clear" drops the dead
# session and shows the surface's banner instead.
type ResumeFallback = Literal["retry_bare", "fail_and_clear"]
type StopReason = Literal["fresh_start", "confirm", "cancel", "error"]

MODEL_SONNET: ClaudeModel = "sonnet"
MODEL_OPUS: ClaudeModel = "opus"

# Per-surface tool deny lists (injected as `disallowed_tools`, reproducing the
# deleted per-bundle `settings.json` deny lists). `DENY_WRITE_EXEC` blocks the
# write/exec tools but ALLOWS `Read` — only the document-reader needs it (its
# vision tool reads photos/PDFs from disk). Every other brain surface denies
# `Read` too via `DENY_ALL_FS`.
DENY_WRITE_EXEC: tuple[str, ...] = ("Edit", "Write", "Bash", "NotebookEdit")
DENY_ALL_FS: tuple[str, ...] = (*DENY_WRITE_EXEC, "Read")


@dataclass(frozen=True, slots=True)
class StreamEvent:
    kind: _PublicKind
    text: str


@dataclass(frozen=True, slots=True)
class MediaAttachment:
    """One in-memory file handed DIRECTLY to the model as a streaming-input
    content block (design fix-4 §4.5б — image AND `document` PDF proven on
    claude-agent-sdk 0.2.95, num_turns=1; exercised by
    tests/libs/vision/test_claude_reader.py::test_media_path_*). `kind` picks
    the block type; `media_type` is the exact IANA mime."""

    data: bytes
    media_type: str
    kind: Literal["image", "document"]


def _media_prompt(
    question: str, media: MediaAttachment
) -> AsyncGenerator[dict[str, Any]]:
    """ONE streaming-input user message: text block + base64 media block.
    Built FRESH per query() attempt — an async generator is single-use and
    the resume-retry loop may call query() twice."""
    block: dict[str, Any] = {
        "type": media.kind,
        "source": {
            "type": "base64",
            "media_type": media.media_type,
            "data": base64.standard_b64encode(media.data).decode(),
        },
    }

    async def _gen() -> AsyncGenerator[dict[str, Any]]:
        yield {
            "type": "user",
            "message": {
                "role": "user",
                "content": [{"type": "text", "text": question}, block],
            },
            "parent_tool_use_id": None,
        }

    return _gen()


def _map_tools(tools: str) -> list[str] | ToolsPreset:
    """Consumer `tools` string → SDK `tools` option: "" disables all tools,
    "default" enables the full claude_code preset, else a comma-separated
    name list (e.g. "Skill")."""
    if not tools:
        return []
    if tools == "default":
        return ToolsPreset(type="preset", preset="claude_code")
    return [t.strip() for t in tools.split(",")]


def _capture_message_turn(
    handle: DialogHandle | None,
    telegram_id: int,
    question: str,
    *,
    resumed: bool,
) -> None:
    """§4.5: record the turn ONCE, before the resume-retry loop — a silent
    fresh retry must not duplicate it. No-op when uncaptured."""
    if handle is None:
        return
    actor = TurnActor.CODE if telegram_id == 0 else TurnActor(handle.meta.party)
    handle.record_turn(
        actor,
        TurnKind.MESSAGE,
        {"prompt": question, "resumed": resumed},
        actor_id=telegram_id or None,
    )


def _capture_error_turn(
    handle: DialogHandle | None, *, automint: bool, error: str
) -> None:
    """Record the CODE error turn and, for an autominted dialog, close it.
    Shared by every terminal error path in `send()` (idle timeout / a
    resume-exhausted `ResultMessage` / a `ClaudeSDKError`) — same recording,
    different trigger. No-op when uncaptured."""
    if handle is None:
        return
    handle.record_turn(TurnActor.CODE, TurnKind.ERROR, {"error": error})
    if automint:
        handle.close(DialogOutcome.ERROR)


def _capture_answered_turn(
    handle: DialogHandle | None, *, automint: bool, text: str
) -> None:
    """Record the BRAIN reply turn and, for an autominted dialog, close it.
    Shared by both success paths in `send()` (a successful `ResultMessage` /
    the stream-closed-without-result fallback). No-op when uncaptured."""
    if handle is None:
        return
    handle.record_turn(TurnActor.BRAIN, TurnKind.BRAIN_REPLY, {"text": text})
    if automint:
        handle.close(DialogOutcome.ANSWERED)


def _close_automint_on_exit(handle: DialogHandle | None, *, automint: bool) -> None:
    """Close a still-open automint on ANY early exit (GeneratorExit / cancel /
    break — `send()`'s `finally`). Framed handles are NEVER closed here; their
    frame/leave owns the close."""
    if automint and handle is not None and not handle.is_closed:
        handle.close(DialogOutcome.CANCELLED)


def _read_brain(brain_dir: str, common: tuple[str, ...]) -> str:
    """Assemble a surface's brain into one system-prompt string: its
    `CLAUDE.md`, then each `sorted(.claude/rules/*.md)`, then each named common
    fragment — joined by blank lines. Fails loud, never silently, on any of:
    a falsy `brain_dir` (`ValueError` — an empty path resolves `CLAUDE.md`
    relative to the process cwd and would silently load the bot's own
    `/app/CLAUDE.md`, the exact leak `setting_sources=[]` exists to prevent);
    a missing `CLAUDE.md` (`FileNotFoundError`); or a blank assembled prompt
    (`ValueError` — e.g. an empty `CLAUDE.md`). There is no empty-prompt
    fallback."""
    if not brain_dir:
        raise ValueError("brain_dir must be a non-empty path")
    base = Path(brain_dir)
    parts = [(base / "CLAUDE.md").read_text(encoding="utf-8")]
    rules_dir = base / ".claude" / "rules"
    if rules_dir.is_dir():
        parts.extend(
            p.read_text(encoding="utf-8") for p in sorted(rules_dir.glob("*.md"))
        )
    parts.extend(Path(c).read_text(encoding="utf-8") for c in common)
    assembled = "\n\n".join(parts)
    if not assembled.strip():
        raise ValueError(f"empty brain assembled from {brain_dir}")
    return assembled


class ClaudeProcessManager:
    __slots__ = (
        "_active",
        "_add_dirs",
        "_brain_dir",
        "_common",
        "_cwd",
        "_disallowed",
        "_hooks",
        "_max_turns",
        "_model",
        "_pending_stops",
        "_pool",
        "_recorder",
        "_resume_fallback",
        "_skills_roots",
        "_store",
        "_surface",
        "_system_prompt",
        "_system_prompt_mode",
        "_tools",
    )

    def __init__(  # noqa: PLR0913
        self,
        cwd: str,
        *,
        max_turns: int | None = 3,
        tools: str = "",
        model: ClaudeModel = MODEL_SONNET,
        session_store: RedisSessionStore | None = None,
        pool: ClaudePool = DEFAULT_POOL,
        brain_dir: str | None = None,
        common: tuple[str, ...] = (),
        skills_roots: tuple[str, ...] = (),
        disallowed_tools: tuple[str, ...] = (),
        add_dirs: tuple[str, ...] = (),
        system_prompt_mode: Literal["replace", "append"] = "replace",
        recorder: DialogRecorder | None = None,
        surface: Surface | None = None,
        hooks: dict[HookEvent, list[HookMatcher]] | None = None,
        resume_fallback: ResumeFallback = "retry_bare",
    ) -> None:
        # `tools`: "" disables all tools (the eager-rules normalizer needs none),
        # "default" enables all, or a name list like "Skill". `max_turns=None`
        # drops the cap — required by the QA assistant's multi-turn Skills flow.
        # `session_store=None` → memory-less manager (no resume, no mirror).
        # `pool` caps the CLI fleet for this surface group (design §2). The
        # DEFAULT_POOL default keeps every existing caller on the one shared cap
        # — behaviour-identical to the old module-global semaphore.
        # `brain_dir=None` → legacy mode: the CLI loads the brain from `cwd` via
        # its default setting-sources. No production surface uses this after the
        # ai/ migration — every provider passes `brain_dir`; retained for
        # tests/back-compat. When set, the brain markdown is read at construction
        # and injected as `system_prompt` with `setting_sources=[]` (disk
        # isolation: no settings/CLAUDE.md auto-load), `skills_roots` → local
        # plugins, `disallowed_tools` reproduces each surface's deny list
        # programmatically (the per-surface `settings.json` files were removed in
        # the ai/ migration).
        # ф2 capture (§4.5): the recorder writes every brain dialog of this
        # surface. recorder REQUIRES surface — capture cannot attribute a
        # dialog without knowing which brain runs (fail loud at construction,
        # like claude_pools.py). recorder=None → capture is a clean no-op.
        if recorder is not None and surface is None:
            raise ValueError(
                "ClaudeProcessManager: recorder requires surface — capture"
                " cannot attribute dialogs without knowing which brain runs"
            )
        if recorder is None:
            logger.debug("claude_capture_off", cwd=cwd)
        self._recorder = recorder
        self._surface = surface
        self._cwd = cwd
        self._max_turns = max_turns
        self._resume_fallback = resume_fallback
        self._tools = tools
        self._model = model
        self._store = session_store
        self._pool = pool
        self._brain_dir = brain_dir
        self._common = common
        self._skills_roots = skills_roots
        self._disallowed = disallowed_tools
        # fix-4 §4.5а: extra read-granted dirs (--add-dir) — the vision manager
        # passes the download tempdir + the local Bot API work dir; every other
        # surface stays cwd-only.
        self._add_dirs = add_dirs
        self._system_prompt = (
            _read_brain(brain_dir, common) if brain_dir is not None else None
        )
        self._system_prompt_mode = system_prompt_mode
        # SDK hooks (e.g. the claim-guard seatbelt) — passed verbatim into
        # ClaudeAgentOptions; None → no hooks, prior behaviour exactly.
        self._hooks = hooks
        self._active: set[int] = set()
        self._pending_stops: set[asyncio.Task[None]] = set()

    @property
    def session_store(self) -> RedisSessionStore | None:
        return self._store

    @property
    def recorder(self) -> DialogRecorder | None:
        return self._recorder

    @property
    def surface(self) -> Surface | None:
        return self._surface

    def _merged_context(self) -> dict[str, str]:
        """The context merged once per dialog (§4.5): model + brain fingerprint.
        A legacy brain_dir=None manager has no system prompt → model alone."""
        ctx: dict[str, str] = {"model": self._model}
        if self._system_prompt is not None:
            digest = hashlib.sha256(self._system_prompt.encode()).hexdigest()
            ctx["brain_version"] = digest[:12]
        return ctx

    async def clear_memory(self, telegram_id: int) -> None:
        """Boundary deletion (design §2.3): transcript keys + session pointer."""
        if self._store is not None:
            await self._store.clear(telegram_id)

    async def stop(self, telegram_id: int, *, reason: StopReason | None = None) -> None:
        # Stop = cancel the in-flight runner task (design §2.2): its aclosing
        # chain closes our generator → the SDK generator → the SDK's internal
        # `finally: await query.close()` terminates the CLI subprocess.
        if telegram_id not in self._active:
            return
        from libs.llm.engine.claude_runner import cancel_pending

        cancel_pending(telegram_id)
        logger.info("claude_process_stopped", tid=telegram_id)
        if reason is not None:
            logger.info(
                "normalizer_process_killed",
                tid=telegram_id,
                model=self._model,
                reason=reason,
            )

    def _on_stop_done(self, task: asyncio.Task[None]) -> None:
        self._pending_stops.discard(task)
        if not task.cancelled() and task.exception() is not None:
            logger.exception("claude_process_stop_error", exc_info=task.exception())

    def stop_background(
        self, telegram_id: int, *, reason: StopReason | None = None
    ) -> None:
        task = asyncio.create_task(
            self.stop(telegram_id, reason=reason),
            name=f"claude-stop-{telegram_id}",
        )
        self._pending_stops.add(task)
        task.add_done_callback(self._on_stop_done)

    async def stop_all(self) -> None:
        for tid in list(self._active):
            await self.stop(tid)

    def _build_options(
        self,
        resume: str | None,
        *,
        remember: bool,
        tool_context: ToolContext | None = None,
    ) -> ClaudeAgentOptions:
        # cast: RedisSessionStore is deliberately duck-typed (only append/load/
        # delete) — the SDK probes optional protocol methods at runtime.
        store = cast("SessionStore | None", self._store if remember else None)
        mcp_servers: dict[str, Any] = {}
        allowed_tools: list[str] = []
        if tool_context is not None:
            # Role-gated assistant tools, assembled per requester (double-locked
            # in build_assistant_server). None when no tool is visible to the role.
            server, names = build_assistant_server(tool_context)
            if server is not None:
                mcp_servers["assistant"] = server
                allowed_tools = names
        if self._system_prompt is not None:
            # Brain-injection mode: the surface's markdown becomes the system
            # prompt; no settings/CLAUDE.md auto-load from disk
            # (`setting_sources=[]`) — only the explicit `plugins` skills roots
            # load — so the bot's own root `CLAUDE.md` (e.g. `/app/CLAUDE.md` in
            # prod) can never leak in. `replace` swaps the whole prompt; `append`
            # keeps the Claude-Code preset + appends.
            sp: str | SystemPromptPreset = (
                self._system_prompt
                if self._system_prompt_mode == "replace"
                else cast(
                    "SystemPromptPreset",
                    {
                        "type": "preset",
                        "preset": "claude_code",
                        "append": self._system_prompt,
                    },
                )
            )
            return ClaudeAgentOptions(
                model=self._model,
                cwd=self._cwd,
                max_turns=self._max_turns,
                tools=_map_tools(self._tools),
                system_prompt=sp,
                setting_sources=[],
                plugins=[{"type": "local", "path": r} for r in self._skills_roots],
                skills="all" if self._skills_roots else None,
                allowed_tools=allowed_tools,
                disallowed_tools=list(self._disallowed),
                add_dirs=list(self._add_dirs),
                mcp_servers=mcp_servers,
                session_store=store,
                resume=resume,
                max_buffer_size=_MAX_BUFFER_SIZE,
                hooks=self._hooks,
            )
        return ClaudeAgentOptions(
            model=self._model,
            cwd=self._cwd,
            max_turns=self._max_turns,
            tools=_map_tools(self._tools),
            # Empty list (not None): the SDK transport does list(allowed_tools),
            # which would crash on None. Empty → no --allowedTools flag, so the
            # no-context normalizer path keeps its prior behaviour exactly.
            allowed_tools=allowed_tools,
            add_dirs=list(self._add_dirs),
            mcp_servers=mcp_servers,
            session_store=store,
            resume=resume,
            max_buffer_size=_MAX_BUFFER_SIZE,
            hooks=self._hooks,
        )

    async def _try_automint_open(self, telegram_id: int) -> DialogHandle | None:
        """§4.5: mint a one-shot dialog for a caller with no frame (engine-
        owned — register=False so a nested read_file send never reuses it).
        try_open DEGRADES to None on a DB failure — a raised open() would
        crash this reply (capture never breaks the answer path). Requires
        self._recorder/self._surface — only called when both are set."""
        assert self._recorder is not None
        assert self._surface is not None  # ctor invariant
        return await self._recorder.try_open(
            DialogMeta(
                surface=self._surface,
                party=party_for_surface(self._surface),
                flow_run_id=str(uuid4()),
                initiator_id=telegram_id,
                context={"automint": True},
            ),
            register=False,
        )

    def _wire_capture(
        self, handle: DialogHandle | None, tool_context: ToolContext | None
    ) -> None:
        """Merge the once-per-dialog context + inject the handle into the
        tool signals (§4.5/§4.6) — no-op when uncaptured."""
        if handle is None:
            return
        handle.merge_context_once(self._merged_context())
        if tool_context is not None:
            tool_context.signals.dialog_id = handle.dialog_id
            tool_context.signals.capture = handle

    async def send(  # noqa: C901, PLR0912, PLR0915
        self,
        telegram_id: int,
        question: str,
        *,
        remember: bool = True,
        on_init: Callable[[], None] | None = None,
        tool_context: ToolContext | None = None,
        media: MediaAttachment | None = None,
        capture: DialogHandle | None = None,
    ) -> AsyncGenerator[StreamEvent]:
        # Process-per-question on the SDK (design §2.2): query() spawns ONE CLI
        # subprocess per call and reaps it. Memory (design §2.1): pointer →
        # resume; sid re-captured from every ResultMessage and overwritten; ANY
        # failure of a resumed attempt → ONE silent fresh retry (warning log,
        # never a banner). `remember=False` (translate turn) = no store, no
        # resume, no pointer write — a self-contained one-shot.
        self._active.add(telegram_id)
        # ф2 capture (§4.5): a framed caller passes its handle; a caller without
        # a frame automints a one-shot dialog (register=False — engine-owned, so
        # a nested read_file send never reuses it). Only open() is awaited on the
        # reply path; every turn write is enqueue-only.
        handle = capture
        automint = False
        try:
            if handle is None and self._recorder is not None:
                handle = await self._try_automint_open(telegram_id)
                automint = handle is not None
            self._wire_capture(handle, tool_context)
            async with self._pool.slot():
                resume_sid = (
                    await self._store.get_pointer(telegram_id)
                    if remember and self._store is not None
                    else None
                )
                logger.info(
                    "claude_process_started",
                    tid=telegram_id,
                    model=self._model,
                    pool=self._pool.name,
                    resumed=resume_sid is not None,
                    sid=resume_sid,
                    question=question,
                    has_media=media is not None,
                )
                attempt_resume = resume_sid
                _capture_message_turn(
                    handle, telegram_id, question, resumed=resume_sid is not None
                )
                while True:  # at most 2 iterations: resumed attempt → fresh retry
                    answer = ""
                    retry_fresh_error: str | None = None
                    options = self._build_options(
                        attempt_resume, remember=remember, tool_context=tool_context
                    )
                    try:
                        # query() is typed AsyncIterator but is an async
                        # generator at runtime — aclosing needs its .aclose.
                        stream_gen = cast(
                            "AsyncGenerator[Any]",
                            query(
                                prompt=(
                                    question
                                    if media is None
                                    else _media_prompt(question, media)
                                ),
                                options=options,
                            ),
                        )
                        async with contextlib.aclosing(stream_gen) as stream:
                            while True:
                                try:
                                    async with asyncio.timeout(_STREAM_IDLE_TIMEOUT):
                                        message = await anext(stream, None)
                                except TimeoutError:
                                    logger.warning(
                                        "claude_process_stream_timeout",
                                        tid=telegram_id,
                                        idle_s=_STREAM_IDLE_TIMEOUT,
                                    )
                                    # A slow model is NOT a resume failure —
                                    # no second (paid) attempt. The literal
                                    # "timeout" is load-bearing: classify_error
                                    # maps it to the timeout banner.
                                    _capture_error_turn(
                                        handle, automint=automint, error="timeout"
                                    )
                                    yield StreamEvent(kind="error", text="timeout")
                                    return
                                if message is None:
                                    break  # stream ended without a result frame
                                match message:
                                    case MirrorErrorMessage() as m:
                                        # Non-fatal memory hole (design §12.11):
                                        # the turn is unaffected; a later resume
                                        # over a holey transcript falls into the
                                        # fresh-session fallback. Must be loud.
                                        logger.warning(
                                            "claude_mirror_append_failed",
                                            tid=telegram_id,
                                            error=m.error,
                                        )
                                    case SystemMessage(subtype="init"):
                                        if on_init is not None:
                                            on_init()
                                    case SystemMessage(subtype="api_retry", data=data):
                                        attempt = data.get("attempt", "?")
                                        max_retries = data.get("max_retries", "?")
                                        status = f"{attempt}/{max_retries}"
                                        yield StreamEvent(kind="retry", text=status)
                                    case SystemMessage(subtype="compact_boundary"):
                                        yield StreamEvent(kind="compacting", text="")
                                    case AssistantMessage(content=blocks):
                                        for block in blocks:
                                            if isinstance(block, TextBlock):
                                                answer = block.text or answer
                                    case ResultMessage() as result:
                                        if result.is_error:
                                            err = (
                                                result.result
                                                or result.subtype
                                                or "Unknown error"
                                            )
                                            subtype = result.subtype
                                            if subtype in TURN_ERROR_SUBTYPES:
                                                # A healthy session that ran out
                                                # of turns: no retry, no pointer
                                                # write — the manager's next
                                                # message resumes THIS session
                                                # with its full memory.
                                                logger.warning(
                                                    "claude_turn_limit",
                                                    tid=telegram_id,
                                                    sid=attempt_resume,
                                                    subtype=subtype,
                                                    max_turns=self._max_turns,
                                                )
                                                _capture_error_turn(
                                                    handle,
                                                    automint=automint,
                                                    error=err,
                                                )
                                                yield StreamEvent(
                                                    kind="error", text=err
                                                )
                                                return
                                            if attempt_resume is not None:
                                                retry_fresh_error = err
                                                break
                                            logger.warning(
                                                "claude_process_stream_error",
                                                tid=telegram_id,
                                                error=err,
                                                subtype=subtype,
                                                api_error_status=result.api_error_status,
                                            )
                                            _capture_error_turn(
                                                handle, automint=automint, error=err
                                            )
                                            yield StreamEvent(kind="error", text=err)
                                            return
                                        if remember and self._store is not None:
                                            # Re-capture + overwrite every
                                            # SUCCESSFUL turn (design §2.1,
                                            # rotation #12235). A failed turn
                                            # must NOT become the resume target:
                                            # the next question would resume a
                                            # broken session and silently burn a
                                            # second (paid) fresh-retry attempt.
                                            await self._store.set_pointer(
                                                telegram_id, result.session_id
                                            )
                                        final = result.result or answer
                                        logger.info(
                                            "claude_process_stream_end",
                                            tid=telegram_id,
                                            answer_len=len(final),
                                        )
                                        _capture_answered_turn(
                                            handle, automint=automint, text=final
                                        )
                                        yield StreamEvent(kind="end", text=final)
                                        return
                                    case _:
                                        # Unknown SDK message (future subtype):
                                        # dropped from the event surface, but
                                        # never invisibly — leave a trace.
                                        logger.debug(
                                            "claude_unknown_message",
                                            tid=telegram_id,
                                            message_type=type(message).__name__,
                                        )
                    except ClaudeSDKError as e:
                        if attempt_resume is not None:
                            retry_fresh_error = str(e)
                        else:
                            logger.warning(
                                "claude_process_stream_error",
                                tid=telegram_id,
                                error=str(e),
                            )
                            _capture_error_turn(handle, automint=automint, error=str(e))
                            yield StreamEvent(kind="error", text=str(e))
                            return
                    if retry_fresh_error is None and attempt_resume is not None:
                        # Dying WITHOUT a result frame on a resumed attempt is a
                        # resume failure too (a corrupt hydrated transcript can
                        # crash the CLI mid-stream) — same silent fresh retry,
                        # never a truncated answer from a broken resume.
                        retry_fresh_error = "stream closed without result"
                    if retry_fresh_error is not None:
                        # A TRUE failure of a resumed attempt (a turn limit
                        # already returned above). Default: ONE silent fresh
                        # retry (design §2.1); never a banner for resume alone.
                        logger.warning(
                            "claude_session_resume_failed",
                            tid=telegram_id,
                            sid=attempt_resume,
                            error=retry_fresh_error,
                        )
                        if self._resume_fallback == "fail_and_clear":
                            # The dead session's pointer + mirror are useless;
                            # dropping them makes the NEXT message rebuild a
                            # full preamble instead of asking a bare question
                            # of a brain with no memory (vision-speed §4.10).
                            if self._store is not None:
                                await self._store.clear(telegram_id)
                            logger.warning(
                                "claude_session_lost",
                                tid=telegram_id,
                                sid=attempt_resume,
                            )
                            _capture_error_turn(
                                handle, automint=automint, error=retry_fresh_error
                            )
                            yield StreamEvent(kind="error", text=retry_fresh_error)
                            return
                        attempt_resume = None
                        continue
                    # Stream closed with no ResultMessage on a FRESH attempt —
                    # same contract as the old stdout-EOF branch: surface what
                    # we have.
                    logger.warning(
                        "claude_process_stdout_closed",
                        tid=telegram_id,
                        answer_len=len(answer),
                    )
                    _capture_answered_turn(handle, automint=automint, text=answer)
                    yield StreamEvent(kind="end", text=answer)
                    return
        finally:
            self._active.discard(telegram_id)
            logger.info("claude_process_finished", tid=telegram_id)
            _close_automint_on_exit(handle, automint=automint)
