# conveyor-1-fix-4 — Implementation Plan

> **For the executor:** run via `dev-execute` (TDD, one commit per green task, main
> context only — subagents forbidden). Steps use checkbox (`- [ ]`) syntax.

**Goal:** Close the 10 open findings of the fix-2a and fix-2b+fix-3 live acceptances —
repair the Claude vision fallback (permissions + preamble NOW, direct content blocks
NEXT), stop the false "failed" banner after a delivered lab question, guard the red
«В обзвон» button on AGE_STOP, heal the advisor HISTORY (kind chain-chase + Tashkent
dates), refuse dob-less passports, and land three brain-text rules + two popup texts.

**Architecture:** No new subsystems. Extend `ClaudeProcessManager` (constructor
`add_dirs` passthrough + optional `media:` streaming-input attachment), extract the
shared vision JSON preamble to `libs/vision/prompt.py`, add one `ToolSignals` flag +
one `outcome()` arm for the deliver truth, one shared frozenset for the AGE_STOP
guard/paint, and renderer-side fixes in `advisor_context.py`. Brain files change per
`dev-ai-brain`. Prod is pre-big-bang — **NO deploy from this phase.**

**Tech stack:** Python 3.13, aiogram 3.x, Dishka, asyncpg, claude-agent-sdk 0.2.95
(pinned; verified installed), pytest (`-n auto`, asyncio auto mode).

## Global constraints

- Execute order (design §3): **Task groups follow item order 5 → 1 → 6 → 7 → 8 → 9 → 2 → 3 → 4 → 10** (tasks below are already in this order).
- `max_turns` for the vision manager **STAYS 3** (owner 2026-07-09 «не подымаем») — no task touches it.
- The Claude eye stays OFF `llm_usage` accounting (owner 2026-07-03).
- Suite never spawns a real `claude` CLI (`testing.md` §25) — the live proof is Task 18.
- Media size guard: image > `3_500_000` bytes raw / pdf > `30_000_000` bytes → agentic disk-path degradation (Messages API caps: ~3.75 MB/image, 32 MB/request — claude-api skill §Document & File Input).
- Bilingual UI via `_t(ru, uz)`; brain/tool strings are English (model-facing).
- Test command (testing.md §1): `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/` (fast subset); per-task runs use the narrowest file.
- Test-PG container must be up once: `docker compose -f deployment/dev/compose.test.yaml up -d`.
- Parallel-session hazard: `git add <explicit paths>` and `git commit` in SEPARATE Bash calls.
- Snippets in this plan are ≤ 88 cols and ruff-clean — copy verbatim.

## Context briefing — read FIRST (executor)

1. Design: `docs/development/plans/2026-07-09-conveyor-1-fix-4-design.md` (§4 per-item root causes; §5 grill mitigations are REQUIREMENTS).
2. Hand-off: `docs/development/handoff/conveyor-1-fix-4.md` (LOCKED decisions + GOTCHAS).
3. Rules: `.claude/rules/timezone.md` (Task 13 syncs its registry), `logging.md`, `error-handling.md`, `testing.md`, `handlers.md` §28 (module-level handler extraction), `templates.md` §11.
4. Spike shapes: `others/spike_fix4_direct_image.py` (gitignored — the exact content-block JSON; copied into Task 5 below verbatim).
5. E2E template: `tests/apps/potential/scenarios/test_producer_dialog_e2e.py` (mock manager whose CONFIRMED turn invokes the REAL tool with `kw["tool_context"]`).

**Out of scope** (design §7): WAITING_* catch-all · general-topic DB event home (Конвейер-2) · TRANSFER modal-vs-toast · Claude-eye `llm_usage` · any deploy.

## Skill audit trail (dev-plan §2)

- `python-idioms` — READ in full: guard clauses (Task 14 fail-fast raise), EAFP int-parse in the chain-chase, comprehensions, walrus in guards.
- `error-handling-patterns` — READ in full: exception-type-as-error-code (Task 14 `PassportDobMissingError` slot), log-OR-raise (service raises, tool logs), narrow catches, fail fast.
- `structured-logging` — READ in full: new events named per task (`brain_dialog_outcome_from_deliver_signal`, `vision_claude_input_mode`, `vision_claude_media_too_large`, `advisor_kind_chain_unresolved`), snake_case, kwargs not f-strings.
- `python-testing-strategies` — READ in full: mock at the boundary (spy `manager.send`, `_fake_query`), factory fixtures, parametrized edge cases; project overrides: asyncio auto mode, no markers (testing.md §1).
- `telegram-features` — READ in full (Task 11 touches a callback handler): `CallbackAnswerMiddleware(pre=True)` + `@flags.callback_answer(pre=False)` + `CallbackAnswer.text` contract confirmed (also re-verified via context7, see ledger).
- `async-python-patterns` — READ in full (Task 5 async generator): single-use async generators (fresh generator per `query()` attempt), `aclosing` already used by the manager.
- `claude-api` — READ (mandatory trigger — Claude named): `document` block shape (base64 PDF, no newlines, 32 MB request cap, §Document & File Input), image block shape, size caps used for the Task 6 guard constants.
- `dry` skill + `docs/system/dry-registry.md` — READ (mandatory catalog check, see Reuse check below). Lock-2 consequence: a NEW public `libs/` module MUST ship a dry card in the same commit (`MISSING_CARD_ALLOWLIST` is shrink-only — `tooling/dry/registry/config.py:39`).
- `dev-ai-brain` — READ (Tasks 15–16 edit brains): English prose, `<example>` tags, no CAPS inflation, enforce-in-harness note n/a (text rules only).
- SKIPPED with proof: `postgres-patterns` (no SQL/migration in any task — Task 14 adds a pre-transaction raise only), `redis-patterns` (no Redis state change), `fastapi-patterns` (no api/ route), `docker-*` (no deployment change), `python-layered-architecture` (no new layer/module placement beyond a one-constant module; placement decided in design §3.5), `python-design-patterns` (no new abstraction/class hierarchy — `MediaAttachment` is a frozen value object next to `StreamEvent`), `python-performance` (no hot path; chain-chase is bounded ≤10 hops over an in-memory dict), `test-quality` (no complex new business logic; chain-chase covered by parametrized unit + loop-guard tests), `mock-telegram-server` (no new Telegram API method — deliver/edit already mocked; E2E reuses the existing harness).

## External-API verification ledger (dev-plan §3 — sources cited, not memory)

**claude-agent-sdk 0.2.95 (installed package = ground truth, verified 2026-07-09 this session):**
- [x] Constructor/options: `ClaudeAgentOptions.add_dirs: list[str | Path]` EXISTS (dataclass fields dump of the installed package); maps to repeated `--add-dir <path>` CLI flags (`.venv/.../claude_agent_sdk/_internal/transport/subprocess_cli.py:302-305`).
- [x] Call signature: `query(*, prompt: str | AsyncIterable[dict[str, Any]], options=...)` (installed `inspect.signature`); streaming-input user-message dict shape proven by the spike run (`others/spike_fix4_direct_image.py`, run 2026-07-09: image block → `num_turns=1`, `is_error=False`; `document` PDF block → `num_turns=1`, `is_error=False`).
- [x] Errors: `ClaudeSDKError` — already the caught family in `claude_process_manager.py:418`; no new error surface consumed. `ResultMessage.is_error`/`subtype` handling unchanged.
- [x] Retry: the manager's own resume-fresh retry loop is reused; the SDK adds none we consume. NEW constraint honoured: an async-generator prompt is SINGLE-USE → Task 5 builds a FRESH generator per `query()` attempt inside the retry loop.
- [x] Schema/limits: content-block media caps from claude-api skill §Document & File Input (32 MB request; base64 PDF no newlines) + `shared/model-migration.md` (≤3.75 MB raw per image) → guard constants 3.5 MB / 30 MB with agentic fallback. `document` block absent from CLI docs → degradation path kept as REQUIRED (grill §5.2).
- [x] `max_turns` semantics (a denied tool burns turns via retries) — probe-proven 2026-07-09 (design §4.5 probe chain A/B/C through the real reader; `others/spike_fix4_agentic_turns.py`), matching the official agent-loop doc (design §4.5 External facts).

**aiogram (callback answer, Task 11):**
- [x] `@flags.callback_answer(pre=False)` + injected `CallbackAnswer` with `.text` — context7 `/aiogram/aiogram` (docs/utils/callback_answer.rst) verified this session; pattern already live in `handlers/card.py:483-489` and `producer_dialog.py:342`.

**No other external dep changes.** asyncpg/Redis/Gemini SDK surfaces untouched by every task (Task 1 moves a string constant only — the Gemini call site is byte-identical).

## Reuse check (dry catalog + registry, consulted 2026-07-09 — REUSE-CATALOG)

Каталог проверен: ближайшие — `libs.vision.gemini_reader._NEUTRAL_PROMPT` (reused-by-extract → `libs/vision/prompt.py`, PLACE rule 1: 2nd consumer), `libs.llm.engine.claude_process_manager` (extended: `add_dirs`, `media` — no new module), `libs.files.model` (NOT reused for the attachment — it is a DB row, not an in-memory handle → `MediaAttachment` is a new frozen value object INSIDE `claude_process_manager.py`, next to `StreamEvent`), fold subsystem `track_state/fold.py`/`report/contact_fold.py` (checked: no generic `previous_event_id`-walk helper, their `events_by_id` is contact-keyed → chain-chase is a 1st-consumer NAMED local helper in `advisor_context.py`; extract to `track_state/` only on a 2nd consumer — recorded 1/3), `apps.lab.services.intake_queue_poller._MIME_BY_KIND` (mime knowledge reused as-is: `image/*`/`application/pdf` branches, no new mapping constant), `apps/potential/errors.py` hierarchy (extended, not a new taxonomy). New `libs/vision/prompt.py` gets a dry card in the same commit (lock 2).

## Norms & safeguards

- Every new/changed path emits structlog events (named per task); INFO on prod; never truncate user text; PII allowed in log fields per logging.md §2.
- Exceptions: raise in services, log at the handling layer (tool/handler); `raise X from e` where wrapping; no bare `except Exception` outside existing choke points.
- Typing: `MediaAttachment` frozen `slots=True` dataclass with `kind: Literal["image", "document"]`; `AGE_STOP_BLOCKED_ACTIONS: frozenset[CardAction]`; `add_dirs: tuple[str, ...]`; absence = `| None`.
- Invariants that must not break: plain-string `send()` behaviour byte-identical when `media is None`; Gemini read path byte-identical after the preamble extraction; fold `previous_event_id` contract untouched (renderer-side only); `delivered_message_id` semantics untouched (duplicate-reply suppression); `max_turns=3` untouched.

## Clarify log (every ambiguity → resolution; nothing open)

1. **Where does `MediaAttachment` live?** In `libs/llm/engine/claude_process_manager.py` next to `StreamEvent` (crosses the manager↔reader seam; avoids a new libs module + card). Design §3.5 left the home open; this satisfies lock-2 with zero new modules.
2. **"Bot API work dir when configured"** (hand-off NOT-DONE): pinned as `settings.lab.bot_api_work_dir` included ONLY when `settings.lab.bot_api_base_url` is non-empty (`libs/core/config.py:46,52`) — with cloud Bot API, downloads never land under the work dir, and an `--add-dir` on a non-existent dir is avoided.
3. **Preamble module name:** `libs/vision/prompt.py`, public constant `NEUTRAL_VISION_PROMPT` (was `gemini_reader._NEUTRAL_PROMPT`). Repoint: `tests/libs/vision/test_doc_type_vocabulary.py:14` (only repo-wide consumer — relocation grep this session).
4. **`outcome_ok` closure vs `tool_context`:** `on_confirm` currently defines `outcome_ok` (line 390) before `tool_context` (line 473) — Task 10 moves the `tool_context` construction ABOVE `outcome_ok` for read-order clarity (late binding would work, but a zero-context reader must not have to know that).
5. **Paint assert vs frozenset:** the AGE_STOP keyboard has NO bare `PERIOD`/`ANALYSES` buttons (menu buttons only) — the paint test asserts danger == guarded ∩ present AND pins `frozenset - present == {PERIOD, ANALYSES}` (guarded-only-for-stale-keyboards pair).
6. **TRANSFER behavioural leg:** `on_transfer_screen` is a router closure → Task 11 extracts its body to module-level `handle_transfer_screen` (pure move, handlers.md §28 pattern) so the behavioural sweep covers TRANSFER too.
7. **Two existing passport tests conflict with #9's strict rule:** `test_apply_dobless_reread_keeps_existing_dob` (test_passport_service.py:119 — a dob-less re-read must now refuse) is REPLACED by a raises-test, and `test_apply_name_without_patronymic` (:79 — passes `dob=None` incidentally) gets a real dob. Both handled in Task 14.
8. **Stale docstrings after #1:** `mcp_producer_tools.py` module docstring («`ToolSignals` is never touched») and `producer_outcome.py` + `brain_dialog.py` C7 trust wording → updated in Tasks 8–10 (design §4.1 trust-contract note).
9. **Fresh generator per retry attempt:** the manager's resume-retry loop may call `query()` twice; an async generator is single-use → the media prompt is BUILT INSIDE the loop (Task 5). (Vision runs `remember=False` so no resume today — the invariant still must hold for any future `media` caller.)
10. **Naive fixtures in existing advisor tests:** after Task 13, `_render_event` calls `astimezone` — a naive `created_at` fixture would be machine-tz-dependent (grill §5.5). Verified: both advisor test files already build events with `tzinfo=UTC`; Task 13 Step 4 greps for stragglers and fixes any found.
11. **Backlog seed language** («поднять лимит СРАЗУ») was probe-refuted by the owner-approved amendment — the backlog row cell is corrected at hand-off time (this session), never re-litigated.

## Task graph

| Task | Item | Depends on | [P]? |
|---|---|---|---|
| 1 preamble extract | 5а | — | [P] |
| 2 add_dirs passthrough | 5а | — | [P] |
| 3 vision provider add_dirs | 5а | 2 | |
| 4 preamble in Claude eye (agentic) | 5а | 1 | |
| 5 MediaAttachment + send(media=…) | 5б | — | [P] |
| 6 reader media path + size guard | 5б | 1, 4, 5 | |
| 7 ToolSignals.deliver_committed | 1 | — | [P] |
| 8 outcome() deliver arm | 1 | — | [P] |
| 9 deliver tool sets the signal | 1 | 7 | |
| 10 on_confirm consults signal + E2E | 1 | 7, 8, 9 | |
| 11 AGE_STOP guard == paint | 6 | — | [P] |
| 12 advisor kind chain-chase | 7 | — | [P] |
| 13 HISTORY dates in Tashkent | 8 | 12 (same file) | |
| 14 dob-less passport refusal | 9 | — | [P] |
| 15 producer brain: weekday rule | 2 | — | [P] |
| 16 lab-operator brain: not-УЗИ + Latin | 3+4 | — | [P] |
| 17 popup texts + qa-skill sync | 10 | — | [P] |
| 18 final: full suite + lint + LIVE (в) | 5в | all | |

---

### Task 1: Shared vision JSON preamble → `libs/vision/prompt.py`

**Files:**
- Create: `libs/vision/prompt.py`
- Modify: `libs/vision/gemini_reader.py:69-80,138`
- Modify: `tests/libs/vision/test_doc_type_vocabulary.py:14`
- Modify: `.claude/skills/dry/SKILL.md` (new card — same commit, lock 2)

**Interfaces — Produces:** `from libs.vision.prompt import NEUTRAL_VISION_PROMPT` (a `str` constant, text VERBATIM equal to today's `gemini_reader._NEUTRAL_PROMPT`). Tasks 4 and 6 import it.

- [ ] **Step 1: create the module** — move the string byte-for-byte from `gemini_reader.py:69-80`:

```python
"""The shared vision-extraction preamble (fix-4 §4.5а / §3.5 PLACE rule 1).

One constant, TWO consumers — the Gemini eye (`gemini_reader.py`) and the
Claude eye (`claude_reader.py`). Grill §5.3b: the preamble existed only in
the Gemini eye and its absence made every successful Claude read parse as
`unreadable` — a third eye (or a prompt refactor) must not drop it again,
so both eyes import THIS name.
"""

from __future__ import annotations

# Neutral extraction persona (DRAFT — tuned against real LAB samples at
# acceptance, dev-ai-brain). The caller's per-file `prompt` is appended.
NEUTRAL_VISION_PROMPT = (
    "You are a document-reading eye. Transcribe EXACTLY what is printed or shown "
    "in the attached medical file — analysis values with their units and the "
    "reference ranges AS PRINTED, form headers, dates, and any written "
    "conclusion. Do NOT diagnose, interpret, judge, or add anything not present "
    "in the file. Reply with a single JSON object: "
    '{"doc_type": '
    '"<analysis_form|conclusion|ultrasound_video|passport|selfie|receipt|'
    'screenshot|document|other|unreadable>", '
    '"fields": {"<label>": "<value as printed>"}}. '
    'If the file is unreadable, reply {"doc_type": "unreadable", "fields": {}}.'
)
```

- [ ] **Step 2: repoint gemini_reader** — delete `_NEUTRAL_PROMPT` (lines 68-80), add `from libs.vision.prompt import NEUTRAL_VISION_PROMPT` to imports, and change line 138 to `f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}",` — the built `contents` list stays byte-identical.
- [ ] **Step 3: repoint the vocabulary test** — in `tests/libs/vision/test_doc_type_vocabulary.py` change the import to `from libs.vision.prompt import NEUTRAL_VISION_PROMPT` (rename uses in the file accordingly).
- [ ] **Step 4: run** `pytest tests/libs/vision/ -q` → all PASS (extraction is behaviour-neutral; the vocabulary test is the lock).
- [ ] **Step 5: dry card** — append to `.claude/skills/dry/SKILL.md` §3 Cards:

```markdown
### libs.vision.prompt
`libs/vision/prompt.py`
- **Use when:** any vision eye (Gemini / Claude / a future third) needs the
  JSON-extraction preamble — prepend `NEUTRAL_VISION_PROMPT` to the per-file
  prompt. One constant, every eye imports it (fix-4 grill §5.3b parity).
- **Extension points:** the doc_type vocabulary inside the constant —
  drift-locked by `tests/libs/vision/test_doc_type_vocabulary.py`.
- **НЕ для / do not merge with:** per-surface BRAIN prompts (`ai/`), the
  per-file caller `prompt` argument.
- **Example** (from `gemini_reader.read`):
  `f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}"`
```

- [ ] **Step 6: commit** — `git add libs/vision/prompt.py libs/vision/gemini_reader.py tests/libs/vision/test_doc_type_vocabulary.py .claude/skills/dry/SKILL.md` then `git commit -m "refactor(fix-4/5а): extract shared vision preamble to libs/vision/prompt.py"`.

**DoD:** `grep -rn "_NEUTRAL_PROMPT" apps/ libs/ tests/` → zero hits; `pytest tests/libs/vision/ -q` green. **Risk/rollback:** pure move; revert the commit.

### Task 2: `ClaudeProcessManager` gains `add_dirs` passthrough

**Files:**
- Modify: `libs/llm/engine/claude_process_manager.py` (ctor ~:119-165, `_build_options` ~:213-280)
- Test: `tests/libs/llm/engine/test_claude_process_manager.py`

**Interfaces — Produces:** `ClaudeProcessManager(..., add_dirs: tuple[str, ...] = ())` → `ClaudeAgentOptions.add_dirs` (installed SDK field; CLI `--add-dir` per entry). Task 3 consumes.

- [ ] **Step 1: failing test** (append near the options-mapping tests, follow `_fake_query`/`_collect` pattern at :80):

```python
async def test_add_dirs_passthrough_to_options() -> None:
    # fix-4 §4.5а: a headless session denies Read outside its dirs — the
    # vision manager must grant the REAL file homes (probe-proven).
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(
        cwd="/x", add_dirs=("/tmpdir", "/var/lib/telegram-bot-api")
    )
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].add_dirs == ["/tmpdir", "/var/lib/telegram-bot-api"]


async def test_add_dirs_default_empty() -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr)
    assert cap["options"].add_dirs == []
```

- [ ] **Step 2: run** `pytest tests/libs/llm/engine/test_claude_process_manager.py -q -k add_dirs` → FAIL (`TypeError: unexpected keyword argument 'add_dirs'`).
- [ ] **Step 3: implement** — add `"_add_dirs"` to `__slots__`; ctor param `add_dirs: tuple[str, ...] = ()` (comment: `# fix-4 §4.5а: extra read-granted dirs (--add-dir) — the vision manager passes the download tempdir + the local Bot API work dir; every other surface stays cwd-only.`); `self._add_dirs = add_dirs`; in `_build_options` add `add_dirs=list(self._add_dirs),` to BOTH `ClaudeAgentOptions(...)` constructions (brain-injection and legacy branches).
- [ ] **Step 4: run** the two tests → PASS; then `pytest tests/libs/llm/engine/ -q` → PASS (no default-behaviour drift — `add_dirs=[]` is the SDK default).
- [ ] **Step 5: commit** — `git add libs/llm/engine/claude_process_manager.py tests/libs/llm/engine/test_claude_process_manager.py` / `git commit -m "feat(fix-4/5а): add_dirs read-grant passthrough on ClaudeProcessManager"`.

**DoD:** both tests green; existing options tests untouched-green. **Risk:** none for other surfaces (default `()`).

### Task 3: Vision provider passes the real file homes

**Files:**
- Modify: `libs/providers/vision.py` (manager construction :70-79)
- Test: create `tests/libs/providers/test_vision_provider.py`

**Interfaces — Consumes:** Task 2's `add_dirs`. **Produces:** module-level `vision_add_dirs(settings) -> tuple[str, ...]` in `libs/providers/vision.py`.

- [ ] **Step 1: failing tests:**

```python
"""VisionProvider add_dirs (fix-4 §4.5а) — settings-derived, never hardcoded
(grill §5.3a: a missed dir re-creates the disease with green tests)."""

from __future__ import annotations

import tempfile
from pathlib import Path
from unittest.mock import MagicMock

from libs.providers.vision import vision_add_dirs


def _settings(base_url: str) -> MagicMock:
    s = MagicMock()
    s.lab.bot_api_base_url = base_url
    s.lab.bot_api_work_dir = Path("/var/lib/telegram-bot-api")
    return s


def test_add_dirs_cloud_mode_tempdir_only() -> None:
    assert vision_add_dirs(_settings("")) == (tempfile.gettempdir(),)


def test_add_dirs_local_bot_api_adds_work_dir() -> None:
    assert vision_add_dirs(_settings("http://localhost:8081")) == (
        tempfile.gettempdir(),
        "/var/lib/telegram-bot-api",
    )
```

- [ ] **Step 2: run** `pytest tests/libs/providers/test_vision_provider.py -q` → FAIL (ImportError).
- [ ] **Step 3: implement** in `libs/providers/vision.py` (import `tempfile`):

```python
def vision_add_dirs(settings: Settings) -> tuple[str, ...]:
    """The dirs the Claude eye must be able to Read (fix-4 §4.5а): the
    gs://-download scratch + montage home (tempdir), and the local Bot API
    server's on-disk file store when one is configured. Settings-derived —
    a hardcoded path here re-creates the permission-denial disease the
    moment a file home moves (grill §5.3a)."""
    dirs = [tempfile.gettempdir()]
    if settings.lab.bot_api_base_url:
        dirs.append(str(settings.lab.bot_api_work_dir))
    return tuple(dirs)
```

and pass `add_dirs=vision_add_dirs(settings),` in the `ClaudeProcessManager(...)` construction inside `document_reader_service`.
- [ ] **Step 4: run** the new tests → PASS; `pytest tests/libs/vision/ tests/libs/providers/ -q` → PASS.
- [ ] **Step 5: commit** — `git add libs/providers/vision.py tests/libs/providers/test_vision_provider.py` / `git commit -m "feat(fix-4/5а): vision manager granted tempdir + Bot API work dir via add_dirs"`.

**DoD:** helper unit-tested both branches; manager construction carries `add_dirs`. **Risk:** an unset lab config is the cloud branch — covered.

### Task 4: Claude eye prepends the shared preamble (agentic path)

**Files:**
- Modify: `libs/vision/claude_reader.py:135-149` (`_run`)
- Test: `tests/libs/vision/test_claude_reader.py`

**Interfaces — Consumes:** Task 1's `NEUTRAL_VISION_PROMPT`.

- [ ] **Step 1: failing test:**

```python
async def test_run_prepends_shared_preamble_agentic(tmp_path: Path) -> None:
    # fix-4 §4.5а probe B: without the JSON preamble a successful Claude
    # read returns markdown → parse_ok=False → false `unreadable`.
    from libs.vision.prompt import NEUTRAL_VISION_PROMPT

    f = tmp_path / "f.bin"
    f.write_bytes(b"x")
    captured: dict[str, str] = {}

    async def _gen(tid: int, prompt: str, **kw: object) -> AsyncIterator[StreamEvent]:
        captured["prompt"] = prompt
        yield StreamEvent(kind="end", text='{"doc_type":"passport","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock())
    await reader.read(
        ref=FileRef(gs_uri=None, mime="application/octet-stream", local_path=f),
        prompt="read it",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    assert captured["prompt"].startswith(NEUTRAL_VISION_PROMPT)
    assert "read it" in captured["prompt"]
    assert f"The file to read is on disk at: {f}" in captured["prompt"]
```

- [ ] **Step 2: run** `pytest tests/libs/vision/test_claude_reader.py -q -k preamble` → FAIL (prompt does not start with the preamble).
- [ ] **Step 3: implement** — in `_run`, import the constant and build:

```python
        full_prompt = (
            f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}\n\n"
            f"The file to read is on disk at: {input_path}"
        )
```

(mime note: `application/octet-stream` keeps the agentic path in Task 6 — this test stays valid after Task 6.)
- [ ] **Step 4: run** `pytest tests/libs/vision/test_claude_reader.py -q` → PASS.
- [ ] **Step 5: commit** — `git add libs/vision/claude_reader.py tests/libs/vision/test_claude_reader.py` / `git commit -m "fix(fix-4/5а): Claude eye prepends the shared JSON preamble"`.

**DoD:** preamble asserted on the agentic prompt; existing reader tests green. **Risk:** none — additive prompt text.

### Task 5: `MediaAttachment` + `send(media=…)` streaming input

**Files:**
- Modify: `libs/llm/engine/claude_process_manager.py` (new dataclass + helper + `send` param; `query(` call site :324-327)
- Test: `tests/libs/llm/engine/test_claude_process_manager.py`

**Interfaces — Produces:**
```python
@dataclass(frozen=True, slots=True)
class MediaAttachment:
    data: bytes
    media_type: str
    kind: Literal["image", "document"]
```
`send(telegram_id, question, *, remember=True, on_init=None, tool_context=None, media: MediaAttachment | None = None)`. Task 6 consumes.

- [ ] **Step 1: failing tests:**

```python
async def test_send_media_none_keeps_plain_string_prompt() -> None:
    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr, q="hello")
    assert cap["prompt"] == "hello"  # byte-identical legacy behaviour


async def test_send_media_builds_streaming_input_block() -> None:
    # fix-4 §4.5б — the exact spike-proven shape
    # (others/spike_fix4_direct_image.py, SDK 0.2.95, num_turns=1).
    import base64

    fake, cap = _fake_query([_result()])
    mgr = ClaudeProcessManager(cwd="/x")
    media = MediaAttachment(data=b"\x89PNG", media_type="image/png", kind="image")
    with patch("libs.llm.engine.claude_process_manager.query", fake):
        await _collect(mgr, q="read", media=media)
    prompt = cap["prompt"]
    assert not isinstance(prompt, str)
    msgs = [m async for m in prompt]
    assert msgs == [
        {
            "type": "user",
            "message": {
                "role": "user",
                "content": [
                    {"type": "text", "text": "read"},
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": base64.standard_b64encode(b"\x89PNG").decode(),
                        },
                    },
                ],
            },
            "parent_tool_use_id": None,
        }
    ]
```

- [ ] **Step 2: run** `pytest tests/libs/llm/engine/test_claude_process_manager.py -q -k media` → FAIL (`ImportError: MediaAttachment` / unexpected kwarg).
- [ ] **Step 3: implement** — in `claude_process_manager.py` add `import base64`; after `StreamEvent`:

```python
@dataclass(frozen=True, slots=True)
class MediaAttachment:
    """One in-memory file handed DIRECTLY to the model as a streaming-input
    content block (fix-4 §4.5б; spike others/spike_fix4_direct_image.py —
    image AND `document` PDF proven on SDK 0.2.95, num_turns=1). `kind`
    picks the block type; `media_type` is the exact IANA mime."""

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
```

`send` gains `media: MediaAttachment | None = None`; the `query(` call inside the while-loop becomes:

```python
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
```

Also extend the `claude_process_started` log kwargs with `has_media=media is not None` (observability — a media turn must be reconstructable).
- [ ] **Step 4: run** `pytest tests/libs/llm/engine/test_claude_process_manager.py -q` → PASS (whole file — proves zero legacy drift).
- [ ] **Step 5: commit** — `git add libs/llm/engine/claude_process_manager.py tests/libs/llm/engine/test_claude_process_manager.py` / `git commit -m "feat(fix-4/5б): MediaAttachment streaming-input content blocks on send()"`.

**DoD:** exact block shape pinned; plain-string path byte-identical. **Risk:** generator reuse on retry — guarded by construction inside the loop (test above covers the shape; the retry path reuses `_fake_query`-covered flow).

### Task 6: Claude eye hands the file directly (mime→block + size guard)

**Files:**
- Modify: `libs/vision/claude_reader.py` (`read` + `_run`)
- Test: `tests/libs/vision/test_claude_reader.py`

**Interfaces — Consumes:** Task 5's `MediaAttachment`, Task 1's preamble.

- [ ] **Step 1: failing tests:**

```python
async def test_media_path_image(tmp_path: Path) -> None:
    f = tmp_path / "p.png"
    f.write_bytes(b"\x89PNG")
    mgr = AsyncMock(spec=ClaudeProcessManager)

    async def _gen(tid: int, prompt: str, **kw: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="end", text='{"doc_type":"passport","fields":{}}')

    mgr.send.side_effect = _gen
    reader = ClaudeVisionReader(manager=mgr, blob=AsyncMock())
    await reader.read(
        ref=FileRef(gs_uri=None, mime="image/png", local_path=f),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )
    media = mgr.send.call_args.kwargs["media"]
    assert media is not None
    assert (media.kind, media.media_type, media.data) == ("image", "image/png", b"\x89PNG")
    prompt = mgr.send.call_args.args[1]
    assert "The file to read is on disk at:" not in prompt


def _reader_with_spy() -> tuple[ClaudeVisionReader, AsyncMock]:
    async def _gen(tid: int, prompt: str, **kw: object) -> AsyncIterator[StreamEvent]:
        yield StreamEvent(kind="end", text='{"doc_type":"passport","fields":{}}')

    mgr = AsyncMock(spec=ClaudeProcessManager)
    mgr.send.side_effect = _gen
    return ClaudeVisionReader(manager=mgr, blob=AsyncMock()), mgr


async def _read(reader: ClaudeVisionReader, *, mime: str, path: Path) -> None:
    await reader.read(
        ref=FileRef(gs_uri=None, mime=mime, local_path=path),
        prompt="read",
        telegram_id=1,
        contact_id=None,
        surface=Surface.LAB_OPERATOR,
    )


async def test_media_path_pdf_is_document(tmp_path: Path) -> None:
    f = tmp_path / "f.pdf"
    f.write_bytes(b"%PDF")
    reader, mgr = _reader_with_spy()
    await _read(reader, mime="application/pdf", path=f)
    media = mgr.send.call_args.kwargs["media"]
    assert (media.kind, media.media_type) == ("document", "application/pdf")


async def test_media_path_montage_is_jpeg_image(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # video/* routes through the montage → the ATTACHED file is the JPEG.
    v = tmp_path / "v.mp4"
    v.write_bytes(b"vid")
    montage = tmp_path / "m.jpg"
    montage.write_bytes(b"jpeg")
    monkeypatch.setattr(
        "libs.vision.claude_reader.extract_montage",
        AsyncMock(return_value=montage),
    )
    reader, mgr = _reader_with_spy()
    await _read(reader, mime="video/mp4", path=v)
    media = mgr.send.call_args.kwargs["media"]
    assert (media.kind, media.media_type, media.data) == (
        "image", "image/jpeg", b"jpeg",
    )


async def test_oversized_image_degrades_to_agentic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # grill §5.2/§5.3: an oversized direct block would 400 and reproduce the
    # false-«unreadable» class — the deterministic guard falls back to the
    # disk-path prompt (healed by add_dirs).
    monkeypatch.setattr("libs.vision.claude_reader._MAX_IMAGE_BYTES", 2)
    f = tmp_path / "big.png"
    f.write_bytes(b"\x89PNG")
    reader, mgr = _reader_with_spy()
    await _read(reader, mime="image/png", path=f)
    assert mgr.send.call_args.kwargs["media"] is None
    assert "The file to read is on disk at:" in mgr.send.call_args.args[1]


async def test_unsupported_mime_stays_agentic(tmp_path: Path) -> None:
    f = tmp_path / "f.bin"
    f.write_bytes(b"x")
    reader, mgr = _reader_with_spy()
    await _read(reader, mime="application/octet-stream", path=f)
    assert mgr.send.call_args.kwargs["media"] is None
    assert "The file to read is on disk at:" in mgr.send.call_args.args[1]
```

(refactor `test_media_path_image` from Step 1 onto the same `_reader_with_spy`/`_read` helpers.)
- [ ] **Step 2: run** `pytest tests/libs/vision/test_claude_reader.py -q -k "media or oversized or unsupported"` → FAIL (`send` called without `media` kwarg).
- [ ] **Step 3: implement** in `claude_reader.py`:

```python
# fix-4 §4.5б size guard — below the Messages API caps (~3.75 MB/image raw,
# 32 MB/request): an oversized block would 400 and reproduce the exact
# false-«unreadable» class this fixes (grill §5.2). Over the guard → the
# agentic disk-path degradation (healed by add_dirs, §4.5а).
_MAX_IMAGE_BYTES = 3_500_000
_MAX_PDF_BYTES = 30_000_000


def _media_for(mime: str, input_path: Path, telegram_id: int) -> MediaAttachment | None:
    if mime == "application/pdf":
        limit, kind = _MAX_PDF_BYTES, "document"
    elif mime.startswith("image/"):
        limit, kind = _MAX_IMAGE_BYTES, "image"
    else:
        return None
    try:
        size = input_path.stat().st_size
        if size > limit:
            logger.warning(
                "vision_claude_media_too_large",
                tid=telegram_id,
                mime=mime,
                size=size,
                limit=limit,
            )
            return None
        data = input_path.read_bytes()
    except OSError as exc:
        # The vision contract never crashes into read_file — a vanished /
        # unreadable scratch file degrades to the agentic path (whose own
        # failure surfaces as a structured `unreadable`).
        logger.warning(
            "vision_claude_media_read_failed", tid=telegram_id, error=str(exc)
        )
        return None
    return MediaAttachment(data=data, media_type=mime, kind=kind)
```

`read()`: compute `input_mime = "image/jpeg" if ref.mime.startswith("video/") else ref.mime` and pass it to `_run(telegram_id, prompt, input_path, input_mime)`. `_run` becomes:

```python
    async def _run(
        self, telegram_id: int, prompt: str, input_path: Path, mime: str
    ) -> tuple[str, str]:
        media = _media_for(mime, input_path, telegram_id)
        base = f"{NEUTRAL_VISION_PROMPT}\n\n{prompt}"
        full_prompt = (
            base
            if media is not None
            else f"{base}\n\nThe file to read is on disk at: {input_path}"
        )
        logger.info(
            "vision_claude_input_mode",
            tid=telegram_id,
            mode="media" if media is not None else "agentic",
            mime=mime,
        )
        answer = ""
        error_text = ""
        async with contextlib.aclosing(
            self._manager.send(telegram_id, full_prompt, remember=False, media=media)
        ) as stream:
            async for ev in stream:
                if ev.kind == "end":
                    answer = ev.text
                elif ev.kind == "error":
                    error_text = ev.text
        return answer, error_text
```

- [ ] **Step 4: run** `pytest tests/libs/vision/ -q` → PASS (Task 4's agentic-preamble test now runs the octet-stream branch and still passes; the pre-existing tests pass `media=None`-compatible mocks — `AsyncMock.send` accepts the kwarg).
- [ ] **Step 5: commit** — `git add libs/vision/claude_reader.py tests/libs/vision/test_claude_reader.py` / `git commit -m "feat(fix-4/5б): direct image/PDF content blocks with size-guard degradation"`.

**DoD:** four mime branches pinned (image / pdf / montage / other) + guard trip; `vision_claude_input_mode` emitted on every read. **Risk:** oversized files — guarded; block rejected by a future SDK — degradation path intact (grill §5.2), live-verified in Task 18.

### Task 7: `ToolSignals.deliver_committed`

**Files:**
- Modify: `libs/llm/mcp/registry.py:37-48`
- Test: `tests/libs/llm/mcp/test_registry.py`

**Interfaces — Produces:** `ToolSignals.deliver_committed: bool = False`. Tasks 9–10 consume.

- [ ] **Step 1: failing test:**

```python
def test_tool_signals_fresh_per_context_and_deliver_flag_defaults_false() -> None:
    # fix-4 §4.1 grill §5.8: a reused ToolContext would leak a stale
    # deliver_committed into a later confirm — signals are per-confirm.
    a = ToolContext(telegram_id=1, bot=MagicMock(), container=MagicMock())
    b = ToolContext(telegram_id=1, bot=MagicMock(), container=MagicMock())
    assert a.signals is not b.signals
    assert a.signals.deliver_committed is False
```

- [ ] **Step 2: run** `pytest tests/libs/llm/mcp/test_registry.py -q -k deliver_flag` → FAIL (`AttributeError: deliver_committed`).
- [ ] **Step 3: implement** — add to `ToolSignals`:

```python
    # fix-4 §4.1: code-set truth for the EVENT-LESS general deliver (C26 —
    # a girl-less message has no DB home). Set by _run_deliver_to_topic
    # strictly AFTER a successful Telegram dispatch — as model-proof as a
    # DB row. Per-confirm: ToolContext builds a fresh ToolSignals, so no
    # stale flag can leak across turns.
    deliver_committed: bool = False
```

and update the `ToolSignals` class docstring first line («Mutable side-channel …») to mention it carries delivery truth signals, not only the delivered-message id.
- [ ] **Step 4: run** → PASS. **Step 5: commit** `git add libs/llm/mcp/registry.py tests/libs/llm/mcp/test_registry.py` / `git commit -m "feat(fix-4/1): ToolSignals.deliver_committed code-set flag"`.

**DoD:** field + freshness pinned. **Risk:** none (additive default-False).

### Task 8: `outcome()` gains the girl-bound deliver arm

**Files:**
- Modify: `apps/potential/services/producer_outcome.py` (docstring :1-6, `outcome()` :59-92)
- Test: `tests/apps/potential/services/test_producer_outcome.py`

**RED-proven this session:** post-snapshot `LAB_MESSAGE(direction="manager")` → `ok=False` today (probe run 2026-07-09).

- [ ] **Step 1: failing tests** (the file's real helpers: `_event(event_id, event_type, payload)` positional; `_service(*, events_after=…)`; `_outcome(svc) -> (ok, sent)`; the pre-snapshot pattern mirrors :96):

```python
async def test_manager_deliver_event_arm() -> None:
    # fix-4 §4.1 DB arm: a delivered girl-bound lab question IS an outcome.
    svc = _service(
        events_after=[_event(1, EventType.LAB_MESSAGE, {"direction": "manager"})]
    )
    assert await _outcome(svc) == (True, False)


async def test_lab_direction_message_is_not_an_outcome() -> None:
    # The receive loop writes lab-direction rows concurrently and they are
    # NOT confirm-gated — they must not fake an outcome (grill §5.7).
    svc = _service(
        events_after=[_event(1, EventType.LAB_MESSAGE, {"direction": "lab"})]
    )
    ok, _sent = await _outcome(svc)
    assert ok is False


async def test_pre_snapshot_manager_deliver_does_not_count() -> None:
    # Mirrors test_pre_snapshot_event_does_not_count (:96): the SAME event
    # visible at snapshot time is not a fresh outcome.
    events = AsyncMock()
    old = _event(5, EventType.LAB_MESSAGE, {"direction": "manager"})
    events.get_for_contact.side_effect = [[old], [old]]
    program = AsyncMock()
    program.get_program_type.side_effect = [None, None]
    passports = AsyncMock()
    passports.max_id_for_contact.side_effect = [44, 44]
    svc = ProducerOutcomeService(events=events, program=program, passports=passports)
    snap = await svc.take_snapshot(101)
    result = await svc.outcome(101, snap)
    assert result.ok is False
```
- [ ] **Step 2: run** `pytest tests/apps/potential/services/test_producer_outcome.py -q` → the three FAIL (first asserts `ok is True`, gets False).
- [ ] **Step 3: implement** — in `outcome()` after the `if new_sends or linked:` block:

```python
        delivered = any(
            e.id > snap.max_event_id
            and e.event_type == EventType.LAB_MESSAGE
            and e.payload.get("direction") == "manager"
            for e in evs
        )
        if delivered:
            # fix-4 §4.1: a delivered girl-bound lab question (written by
            # _run_deliver_to_topic ONLY) is a confirm outcome. Direction
            # filter is mandatory — lab-direction rows arrive concurrently
            # from the receive loop and are not confirm-gated.
            return ConfirmOutcome(ok=True, sent=False)
```

Update the module docstring truth sentence to: `The truth is a committed DB trace OR a code-set post-success delivery signal (ToolSignals.deliver_committed, fix-4 §4.1) — the brain's reply text never is.` Also extend the `outcome()` docstring arm list with the deliver arm.
- [ ] **Step 4: run** file → PASS. **Step 5: commit** `git add apps/potential/services/producer_outcome.py tests/apps/potential/services/test_producer_outcome.py` / `git commit -m "fix(fix-4/1): LAB_MESSAGE(direction=manager) DB arm in ProducerOutcomeService"`.

**DoD:** three tests green incl. the direction negative. **Risk:** an unrelated LAB_MESSAGE writer appearing later — none exists today (grep: only `_run_deliver_to_topic` writes direction=manager).

### Task 9: Deliver tool sets the signal BEFORE the event append

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py` (module docstring :9-10; `_run_deliver_to_topic` :969-995)
- Test: `tests/apps/potential/test_mcp_producer_tools.py`

- [ ] **Step 1: failing tests** (deliver section ~:1054; use the file's `_Mocks`/`_ctx` harness):

```python
async def test_deliver_sets_deliver_committed_signal(
    mocks: _Mocks, container: AsyncContainer, tools: dict[str, AssistantTool]
) -> None:
    mocks.dispatcher.deliver.return_value = 333
    ctx = _ctx(container)
    await tools["deliver_to_topic"].run({"text_uz": "Savol?", "general": True,
                                         "lab_id": 1}, ctx)
    assert ctx.signals.deliver_committed is True


async def test_deliver_signal_set_even_when_event_append_crashes(
    mocks: _Mocks, container: AsyncContainer, tools: dict[str, AssistantTool]
) -> None:
    # fix-4 §4.1 grill §5.9: delivered = truth even if the append crashes —
    # the signal is set BEFORE the append, so the confirm still resolves ok.
    mocks.dispatcher.deliver.return_value = 333
    mocks.events.append.side_effect = RuntimeError("db down")
    ctx = _ctx(container)  # girl-bound (contact_id set by the harness)
    with pytest.raises(RuntimeError):
        await tools["deliver_to_topic"].run({"text_uz": "Savol?"}, ctx)
    assert ctx.signals.deliver_committed is True
```

(adapt fixture names to the file's actual fixtures — the deliver tests at :1072-1096 show them; girl-bound `_ctx` must carry `contact_id` + a card with a send, mirroring `test_deliver_resolves_active_send_topic`.)
- [ ] **Step 2: run** → FAIL (`deliver_committed is False`).
- [ ] **Step 3: implement** — in `_run_deliver_to_topic`, immediately after `topic_message_id = await dispatcher.deliver(...)`:

```python
        # fix-4 §4.1: the delivery is COMMITTED the moment the Telegram call
        # returns — record the code-set truth BEFORE the event append (an
        # append crash must not turn a real delivery into a failure banner;
        # same principle as brain_dialog_success_render_failed).
        ctx.signals.deliver_committed = True
```

Add `general=general` to the `producer_tool_deliver_completed` log kwargs. Replace the module-docstring sentence «`ToolSignals` is never touched: the ✅ toast is the brain's pre-composed [[TOAST: …]], flashed on press.» with: «`ToolSignals` carries only CODE-set facts: `deliver_committed` (set by `deliver_to_topic` strictly after a successful dispatch, fix-4 §4.1) and `photo_file_ids`; the ✅ toast stays the brain's pre-composed [[TOAST: …]], flashed on press.»
- [ ] **Step 4: run** `pytest tests/apps/potential/test_mcp_producer_tools.py -q` → PASS. **Step 5: commit** `git add apps/potential/mcp_producer_tools.py tests/apps/potential/test_mcp_producer_tools.py` / `git commit -m "fix(fix-4/1): deliver tool records deliver_committed before the event append"`.

**DoD:** both tests green; docstring truthful. **Risk:** none — flag write is unconditional after success, read only by Task 10.

### Task 10: `on_confirm` consults the signal + trust-comment sync + E2E

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:384-501` (`on_confirm`)
- Modify: `libs/flows/brain_dialog.py:485` (C7 comment only)
- Test: `tests/apps/potential/scenarios/test_producer_dialog_e2e.py`

**Interfaces — Consumes:** Tasks 7–9.

- [ ] **Step 1: failing E2E tests** — extend `test_producer_dialog_e2e.py`. Reuse its `_seed_lab`/`_seed_girl`/`_enter_dialog_and_type` helpers and mirror `_brain` (:116-140 — the mocked manager whose CONFIRMED turn invokes the REAL tool with `kw["tool_context"]`). Add a deliver-brain factory + two tests:

```python
def _deliver_brain(*, lab_id: int, general: bool) -> Any:
    """Turn 1 → a deliver confirm; the CONFIRMED turn invokes the REAL
    deliver_to_topic tool (fix-4 §4.1)."""

    async def _send(chat_id: int, prompt: str, **kw: Any) -> AsyncIterator[StreamEvent]:
        await asyncio.sleep(0)
        if prompt == "CONFIRMED":
            tool = next(t for t in all_tools() if t.name == "deliver_to_topic")
            # lab_id in BOTH shapes: the seeded girl has no active send, so
            # _latest_send_target finds none and the tool needs the arg.
            args: dict[str, Any] = {
                "text_uz": "Savol bor?",
                "text_ru": "Вопрос",
                "lab_id": lab_id,
            }
            if general:
                args["general"] = True
            out = await tool.run(args, kw["tool_context"])
            assert "delivered" in out["content"][0]["text"], out
            yield StreamEvent(kind="end", text="готово")
            return
        yield StreamEvent(
            kind="end",
            text="Передаю вопрос лаборатории.\n[[TOAST: Отправляю…]]\n[[CONFIRM]]",
        )

    return _send


async def test_deliver_girl_bound_confirm_no_banner(e2e_bot, test_pool) -> None:
    # Writes LAB_MESSAGE(direction=manager) → the Task 8 DB arm → collapse,
    # no banner, no brain_dialog_outcome_missing (was F-2A-2 live).
    lab_id = await _seed_lab(test_pool)
    contact_id, _pid = await _seed_girl(test_pool)
    # wire the mocked manager exactly as the happy-path test does, with
    # _deliver_brain(lab_id=lab_id, general=False)
    await _enter_dialog_and_type(e2e_bot, contact_id)
    await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())
    row = await test_pool.fetchrow(
        "SELECT payload FROM call_bot.candidate_events "
        "WHERE contact_id = $1 AND event_type = 'lab_message'",
        contact_id,
    )
    assert row is not None
    # test_pool has the JSONB codec (_init_connection) → payload is already a
    # dict; do NOT json.loads it (that crashes on a dict). [amended at Execute]
    assert row["payload"]["direction"] == "manager"
    for msg in e2e_bot.get_conversation():
        assert FlowPrompts.brain_could_not_process() not in (msg.text or "")


async def test_deliver_general_confirm_no_banner(e2e_bot, test_pool) -> None:
    # general=True writes NO event (C26) — the outcome resolves via the
    # code-set deliver_committed signal, never a banner.
    lab_id = await _seed_lab(test_pool)
    contact_id, _pid = await _seed_girl(test_pool)
    # wire _deliver_brain(lab_id=lab_id, general=True)
    await _enter_dialog_and_type(e2e_bot, contact_id)
    await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CONFIRM).pack())
    count = await test_pool.fetchval(
        "SELECT count(*) FROM call_bot.candidate_events "
        "WHERE contact_id = $1 AND event_type = 'lab_message'",
        contact_id,
    )
    assert count == 0
    for msg in e2e_bot.get_conversation():
        assert FlowPrompts.brain_could_not_process() not in (msg.text or "")
```

(Adapt the manager-mock wiring + `get_conversation`/pool fixture names to the module's exact fixtures — the happy-path test at :155 shows the authoritative shape, including how `_brain` is installed on the mocked `NormalizerProcessManager`. The girl-bound case needs NO active send: `_latest_send_target` finds none → the tool falls back to args `lab_id`, so pass `"lab_id": lab_id` in the girl-bound args too. The deliver call inside the mocked turn goes through the harness's `LabDispatcher` — the same boundary the happy-path `send_to_lab` already exercises.)
- [ ] **Step 2: run** `pytest tests/apps/potential/scenarios/test_producer_dialog_e2e.py -q` → girl-bound test may already PASS after Task 8 (DB arm) — the GENERAL test must FAIL (banner + `brain_dialog_outcome_missing`). Expected red: the general one.
- [ ] **Step 3: implement** in `on_confirm`: move the `tool_context = ToolContext(...)` block (currently :472-486) to just AFTER the snapshot (`snapshot = await outcome_service.take_snapshot(...)`), then define:

```python
        async def outcome_ok() -> bool:
            out = await outcome_service.outcome(contact_id, snapshot)
            if not out.ok and tool_context.signals.deliver_committed:
                # fix-4 §4.1: the event-less GENERAL deliver — the code-set
                # post-success signal is as model-proof as a DB row (set by
                # our tool strictly after the Telegram call returned).
                logger.info("brain_dialog_outcome_from_deliver_signal", **log_extra)
                out = ConfirmOutcome(ok=True, sent=False)
            outcome_box.append(out)
            return out.ok
```

In `libs/flows/brain_dialog.py:485` change the comment to: `# C7 (fix-4 §4.1): a committed DB trace OR a code-set post-success delivery signal is the truth — the brain's reply text never is.`
- [ ] **Step 4: run** the E2E file → PASS; then `pytest tests/apps/potential/features/potential_pipeline/handlers/track_b/ tests/libs/flows/ -q` → PASS.
- [ ] **Step 5: commit** — `git add apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py libs/flows/brain_dialog.py tests/apps/potential/scenarios/test_producer_dialog_e2e.py` / `git commit -m "fix(fix-4/1): confirm outcome honours deliver_committed — no false banner after a delivered lab question"`.

**DoD:** both E2E green; `brain_dialog_outcome_from_deliver_signal` visible in the general run's captured logs. **Risk:** signal-only rescue masking a genuinely-failed turn — impossible by construction (the flag is set only after `dispatcher.deliver()` returned).

### Task 11: AGE_STOP — guard == paint (`AGE_STOP_BLOCKED_ACTIONS`)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/callbacks.py` (constant next to `CardAction`, :129-146)
- Modify: `apps/potential/features/potential_pipeline/handlers/card.py` (`_blocking_popup` :68-72; RETURN_TO_QUEUE arm :384; extract `handle_transfer_screen` from :429-463)
- Modify: `apps/potential/features/potential_pipeline/render/main_card.py:325-369` (AGE_STOP keyboard styling derives from the set)
- Test: create `tests/apps/potential/features/potential_pipeline/handlers/test_age_stop_guard_behaviour.py`; extend `tests/apps/potential/features/potential_pipeline/render/test_age_stop.py`

**RED-proven this session:** `_blocking_popup(AGE_STOP card, RETURN_TO_QUEUE)` → `None` (probe run 2026-07-09).

- [ ] **Step 1: the constant** in `callbacks.py` (after `CardAction`):

```python
# fix-4 §4.6: ONE source of truth for "red on an AGE_STOP card" — the popup
# guard (handlers/card.py) AND the keyboard danger paint (render/main_card.py)
# both derive from this set, so a future red button either joins it (and the
# behavioural drift-lock sweep) or the paint assert fails. PERIOD/ANALYSES
# have no button on the AGE_STOP keyboard (menu buttons only) but stay
# guarded: a cached pre-AGE_STOP keyboard can still send them.
AGE_STOP_BLOCKED_ACTIONS: frozenset[CardAction] = frozenset(
    {
        CardAction.PERIOD,
        CardAction.PERIOD_MENU,
        CardAction.ANALYSES,
        CardAction.ANALYSES_MENU,
        CardAction.OTHER,
        CardAction.FLIGHT,
        CardAction.DIF,
        CardAction.TRANSFER,
        CardAction.RETURN_TO_QUEUE,
    }
)
```

- [ ] **Step 2: failing behavioural drift-lock** (new file):

```python
"""fix-4 §4.6 behavioural drift-lock: on an AGE_STOP card EVERY action in
AGE_STOP_BLOCKED_ACTIONS pops and enters NO flow (set-equality alone can go
green with a missing guard — grill §5.4)."""

from __future__ import annotations

from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.potential.features.potential_pipeline.callbacks import (
    AGE_STOP_BLOCKED_ACTIONS,
    CardAction,
    PotCard,
)
from apps.potential.features.potential_pipeline.handlers.card import (
    handle_pot_card_action,
    handle_transfer_screen,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)

# _card() fixture: copy the AGE_STOP card builder from
# tests/.../render/test_age_stop.py:_card (age=42, mode=CardMode.AGE_STOP).


def _callback(action: CardAction) -> MagicMock:
    cb = MagicMock()
    cb.from_user.id = 777
    cb.message.message_id = 5
    cb.answer = AsyncMock()
    cb.bot = MagicMock()
    return cb


@pytest.mark.parametrize(
    "action",
    sorted(AGE_STOP_BLOCKED_ACTIONS - {CardAction.TRANSFER}, key=str),
)
async def test_age_stop_action_pops_and_enters_no_flow(action: CardAction) -> None:
    card = _card()
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    state = AsyncMock()
    callback_answer = MagicMock()
    await handle_pot_card_action(
        _callback(action),
        PotCard(action=action),
        callback_answer,
        state,
        session=session,
        list_fetcher=AsyncMock(),
        card_fetcher=fetcher,
    )
    assert callback_answer.text == MainCardTemplates.popup_age_stop(42)
    state.set_state.assert_not_awaited()  # no flow entered


async def test_age_stop_transfer_pops_and_shows_no_screen() -> None:
    card = _card()
    session = AsyncMock()
    session.get_ui_state.return_value = {"opened_contact_id": 42}
    fetcher = AsyncMock()
    fetcher.fetch_card.return_value = card
    cb = _callback(CardAction.TRANSFER)
    with patch(
        "apps.potential.features.potential_pipeline.handlers.transfer_flow"
        ".show_transfer_screen",
        new=AsyncMock(),
    ) as screen:
        await handle_transfer_screen(
            cb, session=session, card_fetcher=fetcher, manager_repo=AsyncMock()
        )
    cb.answer.assert_awaited_once_with(
        MainCardTemplates.popup_age_stop(42), show_alert=True
    )
    screen.assert_not_awaited()
```

(NB: the parametrized sweep's popup source differs per arm — `_TRACK_ACTIONS` arms answer via `_blocking_popup`; the RETURN_TO_QUEUE arm answers via its new explicit check — both set `callback_answer.text` to the SAME `popup_age_stop` string, which is what the test pins. `safe_fetch_card` delegates to `card_fetcher.fetch_card` — the mock above serves both paths.)
- [ ] **Step 3: run** `pytest tests/apps/potential/features/potential_pipeline/handlers/test_age_stop_guard_behaviour.py -q` → FAIL: RETURN_TO_QUEUE case gets `popup_active_tracks`/None instead of `popup_age_stop`; `handle_transfer_screen` ImportError.
- [ ] **Step 4: implement:**
  - `card.py`: import `AGE_STOP_BLOCKED_ACTIONS`; `_blocking_popup` first branch becomes `if card.mode is CardMode.AGE_STOP and action in AGE_STOP_BLOCKED_ACTIONS:` (drop the inline `_TRACK_ACTIONS | {TRANSFER}` union).
  - RETURN_TO_QUEUE arm (:384): FIRST check, before the doctor-rejected check:

```python
        if card.mode is CardMode.AGE_STOP:
            # fix-4 §4.6: red must behave red — В обзвон pops, never opens
            # the return flow (C11: only Архив moves a >40 girl).
            callback_answer.text = MainCardTemplates.popup_age_stop(
                display_age(card.contact) or 0
            )
            logger.info(
                "action_blocked_popup",
                telegram_id=telegram_id,
                contact_id=contact_id,
                action=action.value,
            )
            return
```

  - Extract `handle_transfer_screen(callback, *, session, card_fetcher, manager_repo)` as a module-level function = the VERBATIM body of `on_transfer_screen` (:437-463, pure move — the AGE_STOP alert check stays as-is); the router closure KEEPS the name `on_transfer_screen` and becomes a one-line delegate (mirror `on_back_to_list` / `handle_pot_card_back_to_list`) — `tests/.../test_card_handler.py:248` asserts registration order BY that name.
  - `render/main_card.py` AGE_STOP branch: add

```python
        def _stop_style(action: CardAction) -> ButtonStyle:
            return "danger" if action in AGE_STOP_BLOCKED_ACTIONS else "primary"
```

and replace every hardcoded `"danger"` in the `rows_stop` block (and `return_stop`) with `_stop_style(<that button's CardAction>)` — visual output unchanged, provenance now the shared set.
- [ ] **Step 5: paint assert** — append to `tests/.../render/test_age_stop.py` (add imports: `AGE_STOP_BLOCKED_ACTIONS`, `PotCard` from the callbacks module):

```python
def test_age_stop_keyboard_paint_matches_guard_set() -> None:
    kb = build_main_card_keyboard(_card())
    danger: set[CardAction] = set()
    normal: set[CardAction] = set()
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data is None:
                continue  # ✏️ WebApp button has no callback action
            action = PotCard.unpack(btn.callback_data).action
            target = danger if getattr(btn, "style", None) == "danger" else normal
            target.add(action)
    present = danger | normal
    assert danger == AGE_STOP_BLOCKED_ACTIONS & present
    assert normal & AGE_STOP_BLOCKED_ACTIONS == set()
    # the ONLY guarded actions without a button are the stale-keyboard pair
    assert AGE_STOP_BLOCKED_ACTIONS - present == {
        CardAction.PERIOD,
        CardAction.ANALYSES,
    }
```

- [ ] **Step 6: run** `pytest tests/apps/potential/features/potential_pipeline/handlers/test_age_stop_guard_behaviour.py tests/apps/potential/features/potential_pipeline/render/test_age_stop.py tests/apps/potential/features/potential_pipeline/handlers/ -q` → PASS (incl. `test_transfer.py` after the extraction).
- [ ] **Step 7: commit** — `git add apps/potential/features/potential_pipeline/callbacks.py apps/potential/features/potential_pipeline/handlers/card.py apps/potential/features/potential_pipeline/render/main_card.py tests/apps/potential/features/potential_pipeline/handlers/test_age_stop_guard_behaviour.py tests/apps/potential/features/potential_pipeline/render/test_age_stop.py` / `git commit -m "fix(fix-4/6): AGE_STOP guard==paint via AGE_STOP_BLOCKED_ACTIONS + behavioural drift-lock"`.

**DoD:** parametrized behavioural sweep green over the whole frozenset; paint assert green; RETURN_TO_QUEUE pops. **Risk:** transfer_flow tests referencing the closure — extraction keeps the router handler name; run the handlers dir to confirm.

### Task 12: Advisor HISTORY — `_DATE_KEYS` + kind chain-chase + writer drift-lock

**Files:**
- Modify: `apps/potential/services/advisor_context.py` (`_DATE_KEYS` :92-104; new helper; `build_advisor_context` :381)
- Test: `tests/apps/potential/services/test_advisor_context.py` + create `tests/apps/potential/services/test_advisor_writer_payload_shapes.py`

**RED-proven this session:** `_date({"new_scheduled_date": …})` → `"?"`; ACTION_EXTENDED renders `action rescheduled to ?`.

- [ ] **Step 1: failing tests** (the file's real helpers: `_event(id_=, event_type=, payload=, created_at=)` · `_card(events=…)` · `_builder_for(card)`; render via `await builder.build_advisor_context(contact_id=1, telegram_id=42)` — mirror `test_history_lines_are_dated_english` at :125):

```python
async def test_doctor_reschedule_resolves_kind_and_date_via_chain() -> None:
    # fix-4 §4.7: reschedule_doctor writes {previous_event_id,
    # new_scheduled_date} with NO kind (analysis_service.py:426-431).
    events = [
        _event(id_=1, event_type=EventType.ADDED_TO_PIPELINE,
               created_at=datetime(2026, 6, 1, tzinfo=UTC)),
        _event(id_=2, event_type=EventType.ACTION_SCHEDULED,
               payload={"kind": "doctor_1st", "scheduled_date": "2026-07-01"},
               created_at=datetime(2026, 6, 2, tzinfo=UTC)),
        _event(id_=3, event_type=EventType.ACTION_EXTENDED,
               payload={"previous_event_id": 2,
                        "new_scheduled_date": "2026-07-15"},
               created_at=datetime(2026, 7, 1, tzinfo=UTC)),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "doctor 1st visit rescheduled to 2026-07-15" in out
    assert "rescheduled to ?" not in out


async def test_chain_chase_crosses_cycle_boundary() -> None:
    # grill §5.1: the parent ACTION_SCHEDULED lives in the PREVIOUS cycle —
    # the index is built from the FULL list, not the _current_cycle slice.
    events = [
        _event(id_=1, event_type=EventType.ACTION_SCHEDULED,
               payload={"kind": "doctor_2nd", "scheduled_date": "2026-06-01"},
               created_at=datetime(2026, 5, 1, tzinfo=UTC)),
        _event(id_=2, event_type=EventType.ADDED_TO_PIPELINE,
               created_at=datetime(2026, 6, 1, tzinfo=UTC)),
        _event(id_=3, event_type=EventType.ACTION_EXTENDED,
               payload={"previous_event_id": 1,
                        "new_scheduled_date": "2026-07-15"},
               created_at=datetime(2026, 7, 1, tzinfo=UTC)),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "doctor 2nd visit rescheduled to 2026-07-15" in out


async def test_chain_loop_falls_back_generic_no_hang() -> None:
    events = [
        _event(id_=1, event_type=EventType.ADDED_TO_PIPELINE,
               created_at=datetime(2026, 6, 1, tzinfo=UTC)),
        _event(id_=2, event_type=EventType.ACTION_EXTENDED,
               payload={"previous_event_id": 3, "new_date": "2026-07-15"},
               created_at=datetime(2026, 7, 1, tzinfo=UTC)),
        _event(id_=3, event_type=EventType.ACTION_EXTENDED,
               payload={"previous_event_id": 2, "new_date": "2026-07-15"},
               created_at=datetime(2026, 7, 2, tzinfo=UTC)),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "rescheduled to 2026-07-15" in out  # returned — bounded, no hang


async def test_period_completed_renders_kind_via_chain() -> None:
    # period_service.complete_period_waiting: {previous_event_id,
    # reason_code, period_date} — no kind (period_service.py:74-78).
    events = [
        _event(id_=1, event_type=EventType.ADDED_TO_PIPELINE,
               created_at=datetime(2026, 6, 1, tzinfo=UTC)),
        _event(id_=2, event_type=EventType.ACTION_SCHEDULED,
               payload={"kind": "period_waiting",
                        "expected_date": "2026-07-05"},
               created_at=datetime(2026, 6, 2, tzinfo=UTC)),
        _event(id_=3, event_type=EventType.ACTION_COMPLETED,
               payload={"previous_event_id": 2,
                        "reason_code": "period_started",
                        "period_date": "2026-07-06"},
               created_at=datetime(2026, 7, 6, tzinfo=UTC)),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "period waiting completed" in out
```
- [ ] **Step 2: run** → FAIL (`action rescheduled to ?` / `action completed`).
- [ ] **Step 3: implement:**
  - `_DATE_KEYS` becomes (comment kept):

```python
_DATE_KEYS: tuple[str, ...] = (
    "new_appointment_date",
    "new_expected_date",
    "new_start_date",
    "new_end_date",
    "new_scheduled_date",
    "new_date",
    "appointment_date",
    "expected_date",
    "start_date",
    "end_date",
    "scheduled_date",
    "period_date",
    "date",
)
```

  - add `from dataclasses import replace` and the helper (module level, near `_kind`):

```python
_KIND_CHASE_MAX_HOPS = 10


def _resolve_kind_via_chain(
    ev: CandidateEvent, events_by_id: dict[int, CandidateEvent]
) -> CandidateEvent:
    """fix-4 §4.7: ACTION_* follow-ups deliberately carry no `kind` (folds
    chain by previous_event_id — the writer contract is untouched); resolve
    the EFFECTIVE kind for RENDERING by walking the chain. The index is
    built from the FULL event list (grill §5.1: a reschedule may chain into
    a previous cycle). Bounded + visited-set against corrupt loops;
    unresolvable → today's generic fallback. 1st consumer of an event-chain
    walk — extract to track_state/ only on a 2nd (dry ladder 1/3)."""
    p = ev.payload or {}
    if p.get("kind") or not p.get("previous_event_id"):
        return ev
    visited: set[int] = set()
    cur = p
    for _ in range(_KIND_CHASE_MAX_HOPS):
        try:
            prev_id = int(cur.get("previous_event_id", 0)) or None
        except (TypeError, ValueError):
            prev_id = None
        if prev_id is None or prev_id in visited:
            break
        visited.add(prev_id)
        parent = events_by_id.get(prev_id)
        if parent is None:
            break
        kind = (parent.payload or {}).get("kind")
        if kind:
            # payload COPY — CandidateEvent.payload is a live shared dict
            # (its own docstring forbids in-place mutation).
            return replace(ev, payload={**p, "kind": str(kind)})
        cur = parent.payload or {}
    logger.debug("advisor_kind_chain_unresolved", event_id=ev.id)
    return ev
```

  - in `build_advisor_context` (:381):

```python
        events_by_id = {e.id: e for e in card.events}
        events = [
            _resolve_kind_via_chain(ev, events_by_id)
            for ev in _current_cycle(card.events)
        ]
```

- [ ] **Step 4: run** `pytest tests/apps/potential/services/test_advisor_context.py -q` → PASS (existing + new).
- [ ] **Step 5: writer-shape drift-lock** — create `test_advisor_writer_payload_shapes.py`: a parametrized test enumerating the LITERAL payload dicts every ACTION_* writer appends (verified against the services this session):

```python
# (writer, event_type, parent kind for event id 2, follow-up payload —
#  the LITERAL dict the writer appends, expected rendered fragment)
_WRITER_SHAPES: tuple[
    tuple[str, EventType, str, dict[str, object], str], ...
] = (
    ("period_service.complete_period_waiting", EventType.ACTION_COMPLETED,
     "period_waiting",
     {"previous_event_id": 2, "reason_code": "period_started",
      "period_date": "2026-07-06"}, "period waiting completed"),
    ("period_service.reschedule_waiting_period", EventType.ACTION_EXTENDED,
     "period_waiting",
     {"previous_event_id": 2, "new_expected_date": "2026-07-20",
      "full_ru": "", "full_uz": ""},
     "period waiting rescheduled to 2026-07-20"),
    ("period_service.cancel_waiting_period", EventType.ACTION_CANCELLED,
     "period_waiting",
     {"previous_event_id": 2, "reason_code": "period_cancelled",
      "full_ru": "", "full_uz": "", "original_lang": "ru",
      "normalized_by_llm": False}, "period waiting cancelled"),
    ("period_service.finish_coke", EventType.ACTION_COMPLETED,
     "coke_course",
     {"previous_event_id": 2, "reason_code": "coke_course_finished",
      "end_date": "2026-07-30"}, "contraceptive course completed"),
    ("period_service.stop_coke", EventType.ACTION_CANCELLED,
     "coke_course",
     {"previous_event_id": 2, "reason_code": "stopped_coke",
      "stop_date": "2026-07-12", "full_ru": "", "full_uz": ""},
     "contraceptive course cancelled"),
    ("other_service.complete_other", EventType.ACTION_COMPLETED,
     "other",
     {"previous_event_id": 2, "reason_code": "done",
      "completion_date": "2026-07-12"}, "Other blocker completed"),
    ("other_service.reschedule_other", EventType.ACTION_EXTENDED,
     "other",
     {"previous_event_id": 2, "new_end_date": "2026-08-01",
      "full_ru": "", "full_uz": ""},
     "Other blocker rescheduled to 2026-08-01"),
    ("analysis_service.reschedule_doctor", EventType.ACTION_EXTENDED,
     "doctor_1st",
     {"previous_event_id": 2, "new_scheduled_date": "2026-07-15",
      "full_ru": "", "full_uz": ""},
     "doctor 1st visit rescheduled to 2026-07-15"),
    ("analysis_service.prolong_treatment", EventType.ACTION_EXTENDED,
     "treatment",
     {"previous_event_id": 2, "new_end_date": "2026-08-15",
      "full_ru": "", "full_uz": "", "original_lang": "ru",
      "normalized_by_llm": False}, "treatment rescheduled to 2026-08-15"),
    ("analysis_service.cancel_treatment_not_treated",
     EventType.ACTION_CANCELLED, "treatment",
     {"previous_event_id": 2, "reason_code": "not_treated",
      "cancel_date": "2026-07-12", "full_ru": "", "full_uz": "",
      "original_lang": "ru", "normalized_by_llm": False},
     "treatment cancelled"),
    ("dif_service auto-stop coke", EventType.ACTION_CANCELLED,
     "coke_course",
     {"reason_code": "stopped_coke", "stop_date": "2026-07-12",
      "previous_event_id": 2, "auto_trigger": "dif_injected"},
     "contraceptive course cancelled"),
    ("mcp close_send", EventType.ACTION_CANCELLED,
     "analysis",  # carries its own kind — the chase is a no-op here
     {"kind": "analysis", "reason_code": "no_show",
      "cancel_date": "2026-07-12", "supersedes_send_id": 9,
      "full_ru": "r", "full_uz": "u"}, "analyses cancelled"),
)
```

The parametrized test builds, per case,
`[_event(id_=1, ADDED_TO_PIPELINE), _event(id_=2, ACTION_SCHEDULED, payload={"kind": <parent kind>, "scheduled_date": "2026-07-01"}), _event(id_=3, <event_type>, payload=<follow-up>)]`
(tz-aware UTC `created_at` on all three), renders via `_builder_for(_card(events=…))` and asserts the expected fragment appears, `"rescheduled to ?"` does not, and no line starts with a bare `"action "` for event 3. Header comment: **«new ACTION_* writer ⇒ add its literal payload shape here — mirrors the `_DATE_KEYS` comment contract»** (import the helpers from `test_advisor_context` or duplicate the 3 small builders locally — mirror-the-source-tree rule keeps this file next to it either way).
- [ ] **Step 6: run** the new file → PASS. **Step 7: commit** `git add apps/potential/services/advisor_context.py tests/apps/potential/services/test_advisor_context.py tests/apps/potential/services/test_advisor_writer_payload_shapes.py` / `git commit -m "fix(fix-4/7): advisor HISTORY kind chain-chase + new date keys + writer-shape drift-lock"`.

**DoD:** live shapes render with concrete kind+date; loop bounded; drift-lock enumerates all 12 shapes. **Risk:** perf — index build is O(n) per card fetch on the dialog's FIRST input only (caller-gated), n ≈ tens.

### Task 13: HISTORY line dates in Tashkent + timezone registry sync

**Files:**
- Modify: `apps/potential/services/advisor_context.py:214-215` (`_render_event`)
- Modify: `tests/apps/potential/services/test_advisor_context.py` (+ tz-aware fixture sweep), `tests/apps/potential/services/test_advisor_context_receive.py` (same sweep)
- Modify: `.claude/rules/timezone.md` (registry row — applied-sync exception; list in hand-off «⚠️ Owner — proposals»)

**RED-proven this session:** 21:30 UTC event rendered `2026-07-08` (UTC date), desired `2026-07-09`.

- [ ] **Step 1: failing test:**

```python
async def test_history_dates_render_in_tashkent_night_event() -> None:
    # fix-4 §4.8 / grill §5.5: tz-AWARE UTC fixture — naive would make
    # astimezone system-tz-dependent and the test flaky off-UTC.
    events = [
        _event(id_=1, event_type=EventType.ADDED_TO_PIPELINE,
               created_at=datetime(2026, 7, 8, 21, 30, tzinfo=UTC)),
    ]
    builder = _builder_for(_card(events=events))
    out = await builder.build_advisor_context(contact_id=1, telegram_id=42)
    assert "2026-07-09 — added to pipeline" in out  # 02:30 Tashkent next day
```

- [ ] **Step 2: run** → FAIL (`2026-07-08`).
- [ ] **Step 3: implement** — `_render_event` becomes (same pattern as `_passport_part` :259):

```python
def _render_event(ev: CandidateEvent) -> str:
    # fix-4 §4.8: manager-facing chronology dates in business time — the
    # exact pattern _passport_part already uses (timezone.md registry row).
    local_date = ev.created_at.astimezone(TASHKENT).date()
    return f"{local_date.isoformat()} — {_render_body(ev)}"
```

- [ ] **Step 4: fixture sweep** — verify NO naive event `created_at` remains in either advisor test file (`grep -n "created_at=datetime(" tests/apps/potential/services/test_advisor_context*.py | grep -v tzinfo` → must be empty; the files already use `tzinfo=UTC` — fix any straggler to a tz-aware daytime hour so asserted dates are unchanged: a 00:00 UTC fixture is +05:00 Tashkent, same date). Run `pytest tests/apps/potential/services/test_advisor_context.py tests/apps/potential/services/test_advisor_context_receive.py -q` → PASS.
- [ ] **Step 5: registry sync** — add to `.claude/rules/timezone.md` reference-map table (keep-in-sync clause mandates same-change):

```markdown
| Advisor HISTORY line dates (`apps/potential/services/advisor_context.py::_render_event`) | **Asia/Tashkent** | `ev.created_at.astimezone(TASHKENT).date()` from `libs/core/timezone.py` | Manager-facing chronology — a 21:30 UTC event is the NEXT business day in UZ |
```

- [ ] **Step 6: commit** — `git add apps/potential/services/advisor_context.py tests/apps/potential/services/test_advisor_context.py tests/apps/potential/services/test_advisor_context_receive.py .claude/rules/timezone.md` / `git commit -m "fix(fix-4/8): advisor HISTORY dates in Tashkent + timezone.md registry row (applied-sync)"`.

**DoD:** night-event test green; no naive event fixtures remain in the two files (`grep -n "created_at=datetime(" | grep -v tzinfo` → empty). **Risk:** none — display boundary only; DB stays UTC (timezone.md #2).

### Task 14: Belt — a dob-less passport is never saved

**Files:**
- Modify: `apps/potential/errors.py`, `apps/potential/services/passport_service.py:32-61`, `apps/potential/mcp_producer_tools.py` (link tool :568-581), `apps/potential/mcp_producer_messages.py`
- Test: `tests/apps/potential/services/test_passport_service.py` (replace :119-…), `tests/apps/potential/test_mcp_producer_tools.py`

- [ ] **Step 1: failing tests** (the file's real helpers: `make_contact_id(pool)`, `_service(pool)`; the tool file's `_link_args(**over)` at :284 + `_ctx(container, file_id=…)`):

```python
# test_passport_service.py — REPLACES test_apply_dobless_reread_keeps_existing_dob
async def test_apply_refuses_dob_none_new_passport(pg_pool: asyncpg.Pool) -> None:
    # fix-4 §4.9 (owner: «нечитаемый паспорт не принимаем»): a dob-less row
    # would let the age gate (contact_passports.dob) and the card
    # (contacts.date_of_birth) diverge.
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    with pytest.raises(PassportDobMissingError):
        await svc.apply(
            contact_id=cid,
            surname="Каримова",
            given_name="Азиза",
            patronymic=None,
            dob=None,
            passport_no="AB9999999",
            doc_type="id_card",
            mrz=None,
            telegram_file_id="tgfile-9",
            file_row_id=None,
            created_by=900001,
        )
    count = await pg_pool.fetchval(
        "SELECT count(*) FROM call_bot.contact_passports WHERE contact_id = $1",
        cid,
    )
    assert count == 0  # nothing persisted


async def test_apply_refuses_dob_none_reread_of_known_passport(
    pg_pool: asyncpg.Pool,
) -> None:
    # Deliberate (design §4.9): an unreadable read must not refresh
    # passport freshness either — the re-read path refuses too.
    cid = await make_contact_id(pg_pool)
    svc = _service(pg_pool)
    await _apply(svc, cid, mrz=None)  # seeds AB7654321 with a real dob
    with pytest.raises(PassportDobMissingError):
        await svc.apply(
            contact_id=cid,
            surname="Каримова",
            given_name="Азиза",
            patronymic=None,
            dob=None,
            passport_no="AB7654321",  # the SAME № — the reuse path
            doc_type="id_card",
            mrz=None,
            telegram_file_id="tgfile-2",
            file_row_id=None,
            created_by=900001,
        )


# test_mcp_producer_tools.py
async def test_link_refuses_when_service_raises_dob_missing(
    mocks: _Mocks, container: AsyncContainer, tools: dict[str, AssistantTool]
) -> None:
    mocks.apply.apply.side_effect = PassportDobMissingError("dob missing")
    out = await tools["link_by_passport"].run(
        _link_args(), _ctx(container, file_id="tg-passport-1")
    )
    text = out["content"][0]["text"]
    assert text == ProducerMsg.PASSPORT_DOB_UNREADABLE
    assert "is_error" not in out  # a refusal is a NORMAL relayed result
```

Also update TWO more tests that pass `dob=None` today and will now raise (both assert something OTHER than dob) — [3rd one found at Execute; the plan/GOTCHA named only 2]: `test_apply_name_without_patronymic` (:79 — asserts the name only) AND `test_insert_runs_on_the_transaction_connection` (:145 — asserts `conn` threading): give BOTH `dob=date(2000, 1, 2)`.
- [ ] **Step 2: run** → FAIL (ImportError `PassportDobMissingError` — trivially red, new-symbol exemption).
- [ ] **Step 3: implement:**
  - `errors.py` (+ `__all__` entry, alphabetical):

```python
class PassportDobMissingError(PotentialError):
    """fix-4 §4.9: a passport read without a DOB is not saved — the send/
    reschedule age gates key on `contact_passports.dob` while the card
    keys on `contacts.date_of_birth`; a dob-less row lets them diverge
    (AGE_STOP card + passing gate). Raised by `PassportApplyService.apply`
    (the single choke point — covers every future caller, incl. the
    reuse/re-read path: an unreadable read must not refresh freshness);
    `link_by_passport` translates it to a brain refusal (re-shoot)."""
```

  - `passport_service.py` — first statement of `apply` (fail fast, before the reuse lookup; message PII-free):

```python
        if dob is None:
            raise PassportDobMissingError(
                f"passport save refused: dob missing (contact {contact_id})"
            )
```

  - `mcp_producer_messages.py`:

```python
    PASSPORT_DOB_UNREADABLE = (
        "refused: the date of birth was not readable — the passport was NOT "
        "saved; ask the manager for a clearer photo showing the DOB"
    )
```

  - `mcp_producer_tools.py` link tool — wrap ONLY the `apply_service.apply(...)` call:

```python
        try:
            passport_id, mrz_ok = await apply_service.apply(
                # the EXISTING kwargs block from mcp_producer_tools.py:570-581
                # moves here UNCHANGED (contact_id … created_by)
            )
        except PassportDobMissingError:
            return _refuse(
                ctx,
                "link_by_passport",
                contact_id,
                "dob missing",
                reply=ProducerMsg.PASSPORT_DOB_UNREADABLE,
            )
```

- [ ] **Step 4: run** `pytest tests/apps/potential/services/test_passport_service.py tests/apps/potential/test_mcp_producer_tools.py -q` → PASS (incl. the deleted old test gone).
- [ ] **Step 5: commit** — `git add apps/potential/errors.py apps/potential/services/passport_service.py apps/potential/mcp_producer_tools.py apps/potential/mcp_producer_messages.py tests/apps/potential/services/test_passport_service.py tests/apps/potential/test_mcp_producer_tools.py` / `git commit -m "fix(fix-4/9): refuse saving a passport without a DOB (single choke point + tool refusal)"`.

**DoD:** service raises for BOTH new-№ and re-read; tool relays the refusal; invariant gained: every saved passport carries a DOB. **Risk:** legitimate dob-less flows — none exist (the tool already refused present-but-unparseable dob; absent-dob saves were the hole).

### Task 15: Producer brain — named-weekday rule + weekday belt

**Files:**
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (§The target set item 3; §The fact-sheet on every confirm)

Per `dev-ai-brain` (English prose, `<example>`, no CAPS inflation). No unit test can pin model behaviour — verification = live R2 re-run (Task 18 records it as an acceptance item).

- [ ] **Step 1: replace item 3** of «The target set for a send» with:

```markdown
3. **Appointment date** — when she goes to the lab. Resolve relative dates
   against TODAY. For a NAMED weekday, derive TODAY's weekday from the
   TODAY date first: «эта / в эту пятницу» = the nearest upcoming Friday
   strictly after TODAY; «следующая пятница» = the Friday of the FOLLOWING
   week — the same for every named weekday.
   <example>
   TODAY: 2026-07-09 (Thursday). «отправь её в эту пятницу» → Friday
   2026-07-10, not 2026-07-11 (that off-by-one happened live and put her
   a day late).
   </example>
```

- [ ] **Step 2: add the belt** to «The fact-sheet on every confirm», after the first sentence:

```markdown
The date line always prints the weekday next to the resolved date
(«пятница, 10 июля») — the manager instantly catches a wrong resolution.
```

- [ ] **Step 3: verify structure** — `pytest tests/apps/potential/ -q -k drift` → PASS (no drift-lock pins this file's wording; confirm none broke).
- [ ] **Step 4: commit** — `git add ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` / `git commit -m "docs(fix-4/2): producer brain — named-weekday resolution rule + weekday belt on confirm"`.

**DoD:** both texts landed verbatim. **Verification:** live acceptance R2 re-run (hand-off records). **Risk:** none (prompt-only; belt makes residual visible).

### Task 16: Lab-operator brain — not-УЗИ verdict + 100% Latin `seen_description`

**Files:**
- Modify: `ai/surfaces/lab-operator/CLAUDE.md` (§What arrived file bullets; §Language)

Preserves the `test_lab_operator_brain_drift.py` anchors (record-first rule + intent fork substrings stay, order unchanged).

- [ ] **Step 1 (#3):** insert a new bullet AFTER the unreadable-form bullet («a form it could not read…») and BEFORE «not a result form»:

```markdown
  - **a video that is NOT an ultrasound** (read-file says the clip shows
    something else) → record-analysis with `is_ultrasound=false`, and
    `unreadable` NOT set — the code then answers «Bu UZI videosi emas».
    `unreadable=true` is reserved for a file (form OR video) that genuinely
    could not be read at all — never for a readable video of the wrong thing.
```

- [ ] **Step 2 (#4):** extend §Language — after the first sentence add:

```markdown
The 100% Latin rule covers `seen_description` text copied FROM the document
too: transliterate Cyrillic abbreviations («УЗИ» → «UZI»), as-printed patient
names («Рахмонова Озода» → «Rahmonova Ozoda») and units («мМЕ/л» → «mME/l»,
«п/зр» → «p/zr»). The source printing Cyrillic never excuses Cyrillic in your
output — zero Cyrillic characters, always.
```

- [ ] **Step 3: run** `pytest tests/apps/lab/ -q` → PASS (drift-lock anchors intact).
- [ ] **Step 4: commit** — `git add ai/surfaces/lab-operator/CLAUDE.md` / `git commit -m "docs(fix-4/3,4): lab-operator brain — not-ultrasound verdict routing + Latin seen_description"`.

**DoD:** both rules landed; existing `_STATUS_LINES[FileVerdict.NOT_AN_ULTRASOUND]` template renders once the brain stops mapping to `unreadable`. **Verification:** O3 re-run (not_uzi.mp4) + `lab_sends.snapshot->trail` retro-scan at the next acceptance (hand-off records).

### Task 17: Popup texts (owner wording) + qa-skill sync

**Files:**
- Modify: `apps/potential/features/potential_pipeline/templates/main_card.py:153-181`
- Modify: `tests/apps/potential/features/potential_pipeline/test_templates_main_card.py:91-107`, `tests/apps/potential/features/potential_pipeline/render/test_age_stop.py:116-119` (assertions unchanged unless they pin dropped text)
- Modify: `tests/apps/potential/features/potential_pipeline/handlers/test_dif_program_guard.py:83` [found at Execute — plan missed it]: `test_donor_program_pops` asserts the OLD «Донорам ДИФ не колют» donor popup → align to «не колется» (string alignment, not coverage loss).
- Modify: `ai/surfaces/qa-assistant/potential/skills/potential-main-card-buttons/SKILL.md:196,198` (knowledge-sync, `dev-manager-skill` scope)

- [ ] **Step 1: failing test tweaks** — extend `test_popup_age_stop_texts`:

```python
def test_popup_age_stop_texts() -> None:
    ru = MainCardTemplates.popup_age_stop(46)
    assert ru == "🔴 По паспорту ей 46 — программы доступны до 40."
    _lang_var.set("uz")
    try:
        assert (
            MainCardTemplates.popup_age_stop(46)
            == "🔴 Pasport bo'yicha u 46 yoshda — dasturlar 40 yoshgacha."
        )
    finally:
        _lang_var.set("ru")


def test_popup_dif_blocked_bilingual() -> None:
    _lang_var.set("ru")
    assert MainCardTemplates.popup_dif_blocked_donor() == "⚠️ Донорам ДИФ не колется"
    assert "Киеве" in MainCardTemplates.popup_dif_blocked_surrogate_donor()
    _lang_var.set("uz")
    assert (
        MainCardTemplates.popup_dif_blocked_donor()
        == "⚠️ Donorlarga DIF qilinmaydi"
    )
    assert "Kiyev" in MainCardTemplates.popup_dif_blocked_surrogate_donor()
```

- [ ] **Step 2: run** `pytest tests/apps/potential/features/potential_pipeline/test_templates_main_card.py -q` → FAIL (old texts).
- [ ] **Step 3: implement** (owner wording VERBATIM, design §4.10):

```python
    @staticmethod
    def popup_age_stop(age: int) -> str:
        # fix-4 §4.10 (owner text): one sentence — the ✏️/архив hint dropped.
        # Stays a toast (middleware.md §5).
        return _t(
            ru=f"🔴 По паспорту ей {age} — программы доступны до 40.",
            uz=f"🔴 Pasport bo'yicha u {age} yoshda — dasturlar 40 yoshgacha.",
        )

    @staticmethod
    def popup_dif_blocked_donor() -> str:
        # fix-4 §4.10 (owner text — «не колется», not «не колют»).
        return _t(
            ru="⚠️ Донорам ДИФ не колется",
            uz="⚠️ Donorlarga DIF qilinmaydi",
        )
```

(`popup_dif_blocked_surrogate_donor` UNTOUCHED.)
- [ ] **Step 4: qa-skill sync** — in `ai/surfaces/qa-assistant/potential/skills/potential-main-card-buttons/SKILL.md` replace the two table rows (:196 age-stop, :198 dif-donor) with the new RU/UZ strings verbatim.
- [ ] **Step 5: run** `pytest tests/apps/potential/features/potential_pipeline/ -q` → PASS (Task 11's behavioural sweep compares via `MainCardTemplates.popup_age_stop(42)` — text-change-proof).
- [ ] **Step 6: commit** — `git add apps/potential/features/potential_pipeline/templates/main_card.py tests/apps/potential/features/potential_pipeline/test_templates_main_card.py ai/surfaces/qa-assistant/potential/skills/potential-main-card-buttons/SKILL.md` / `git commit -m "fix(fix-4/10): popup texts per owner wording + qa-skill sync"`.

**DoD:** exact strings pinned RU+UZ; qa skill rows match code; `grep -rn "не колют" ai/ apps/` → only `popup_dif_blocked_surrogate_donor`'s untouched wording remains (it says «колют позже в Киеве» — expected).

### Task 18: Final gate — full suite, lint, LIVE broken-Gemini verification (5в)

**Files:** none new (evidence into the hand-off).

- [ ] **Step 1:** `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/ tests/apps/lab/ -q` → ALL PASS (record the count).
- [ ] **Step 2:** cross-cutting safety: `pytest tests/ -q` → ALL PASS.
- [ ] **Step 3:** `/lint` (ruff + mypy) on every touched file → clean.
- [ ] **Step 4 — LIVE (в), MANDATORY (owner):** broken-Gemini run on LAB dev:
  - script: `others/acceptance/conveyor-1/runs/2026-07-09_fix-2b-3/artifacts/run_dev_brokengem.sh` (breaks the Gemini eye; uses the raster form asset from the same `artifacts/` dir);
  - drive: send the raster form + a passport photo + a PDF + the УЗИ video through the lab/producer intake;
  - expected evidence (paste file:line / log lines into the hand-off): `vision_fallback` fires → `vision_claude_input_mode mode=media` → `vision_claude_completed parse_ok=True` for photo AND PDF AND montage; the form is READ (not «unreadable»); `num_turns` stays ≤ 3 on any agentic fallback.
  - Also re-check items #2 (R2 scenario — «эта пятница» resolves to the nearest Friday, weekday printed on confirm) and #3 (O3 — not_uzi.mp4 → «Bu UZI videosi emas») live; #4 via `lab_sends.snapshot->trail` retro-scan. Record what was and wasn't reachable in the hand-off NOT-DONE block.
- [ ] **Step 5 — knowledge-sync gate (process.md, before the hand-off):** sync the system specs to the shipped code (`dev-system-spec`): `docs/system/libs/vision/vision-capture.md` (Claude eye: `add_dirs` read grant, shared preamble, direct image/PDF content blocks + size-guard degradation, `max_turns` stays 3); `docs/system/apps/potential/producer-dialog.md` + `lab-receive.md` (a delivered lab question now counts as a confirm outcome — DB arm + `deliver_committed`); `docs/system/apps/potential/card-modes.md` / `main-card.md` (AGE_STOP: RETURN_TO_QUEUE pops; `AGE_STOP_BLOCKED_ACTIONS` is the canonical set; new popup wordings). Manager skill already synced in Task 17.
- [ ] **Step 6:** update hand-off (`dev-hand-off`): checklist Execute row + evidence, «⚠️ Owner — proposals» gains `applied-sync: timezone.md advisor-HISTORY row (Task 13)`; set `NEXT: Post-work`; update the backlog row; commit (docs only).

**DoD:** suite + lint green with evidence; live (в) evidence recorded or explicitly listed NOT-DONE with reason. **Risk:** the live run needs the LAB bot + Bot API container — if unavailable, the item is written NOT DONE (never claimed).

---

## Spec-coverage map (design → tasks)

| Design item | Tasks |
|---|---|
| §4.5а permissions (`add_dirs`) | 2, 3 |
| §4.5а shared preamble (both eyes) | 1, 4, 6 |
| §4.5б direct content blocks + degradation | 5, 6 |
| §4.5в live broken-Gemini verification | 18 |
| §4.1 deliver outcome (DB arm · signal · consult · comments · E2E) | 8 · 7+9 · 10 · 8-10 · 10 |
| §4.6 AGE_STOP guard==paint + behavioural drift-lock | 11 |
| §4.7 `_DATE_KEYS` + chain-chase + writer drift-lock | 12 |
| §4.8 Tashkent dates + timezone.md row | 13 |
| §4.9 dob-less passport refusal | 14 |
| §4.2 weekday rule + belt | 15 (+18 live) |
| §4.3 not-УЗИ verdict | 16 (+18 live) |
| §4.4 Latin seen_description | 16 (+18 live) |
| §4.10 popup texts + manager-skill sync | 17 |
| §5 grill mitigations | 5.1→12 · 5.2/5.3→6 · 5.3a→3 · 5.3b→1,4,6 · 5.4→11 · 5.5→13 · 5.6→14 · 5.7→8 · 5.8→7 · 5.9→9 · 5.10 (cap stays 3)→no task touches max_turns |

No orphan requirement; no orphan task.

## RED-fixture probe evidence (run 2026-07-09, this session, live code)

- #1: post-snapshot `LAB_MESSAGE(direction=manager)` → `outcome().ok == False` (in-memory stub probe).
- #6: `_blocking_popup(AGE_STOP card, RETURN_TO_QUEUE)` → `None`.
- #7: `_date({"new_scheduled_date": …})` → `"?"`; ACTION_EXTENDED renders `action rescheduled to ?`.
- #8: `datetime(2026,7,8,21,30,tzinfo=UTC)` renders `2026-07-08` (UTC date, not Tashkent's 07-09).
- #10: old texts confirmed at `templates/main_card.py:159` («Проверьте данные…») / `:171` («не колют»).
- Exempt (new-symbol → trivially red): Task 2 (`add_dirs` kwarg TypeError), Task 5 (`MediaAttachment` ImportError), Task 7 (`deliver_committed` AttributeError), Task 14 (`PassportDobMissingError` ImportError), Task 3 (`vision_add_dirs` ImportError).

## Suggested skill/rule improvements (owner decides — none applied)

- `handlers.md` §32 mode-guard wording could name `AGE_STOP_BLOCKED_ACTIONS` as the canonical set after this phase ships (row-level sync, propose at Post-work).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §4 item + §5 grill mitigation maps to a task (Spec-coverage map); terminology matches code (`AGE_STOP_BLOCKED_ACTIONS`, `deliver_committed`, `NEUTRAL_VISION_PROMPT` consistent across tasks); the trust-contract comment sync covers all three stale sites (producer_outcome · mcp_producer_tools docstring · brain_dialog :485).
- [x] COMPLETENESS: PASS — no orphan requirement/task; gaps found and closed during the gate: 2nd conflicting passport test (`test_apply_name_without_patronymic`), `OSError` in `_media_for`, knowledge-sync step for 4 system specs (Task 18 Step 5), registration-order lock on `on_transfer_screen` name.
- [x] GRANULARITY: PASS — 18 tasks, each one commit with its own red→green cycle; no placeholder (scan: only an explicit "existing kwargs move unchanged" edit directive remains).
- [x] DEPENDENCY: PASS — task graph topo-valid (6←1,4,5; 9←7; 10←7,8,9; 13←12); every [P] verified independent; no migrations (two-deploy rule N/A).
- [x] TESTABILITY: PASS — every code task has the failing test IN FULL + run cmd + expected FAIL/PASS; brain tasks (15–16) name their run-cmd structure checks + the live verification that replaces impossible unit tests (design-stated).
- [x] FRESH-EXECUTOR: PASS — snippets use the REAL helper signatures (verified against `test_producer_outcome.py`, `test_advisor_context.py`, `test_passport_service.py`, `test_mcp_producer_tools.py`, `test_producer_dialog_e2e.py`, `test_claude_process_manager.py` this session); exact file:line anchors throughout.
- [x] SAFETY: PASS — no irreversible action (no deploy, no migration, no data op); risky tasks carry rollback notes; Task 18's live run is read-only against LAB dev.
- [x] RELOCATIONS: PASS — `_NEUTRAL_PROMPT` grepped repo-wide (1 test consumer → Task 1 repoint); `on_transfer_screen` grepped (registration-order test pinned by name — Task 11 keeps the closure name); old popup wordings grepped (qa-skill rows :196/:198 → Task 17); no file moves.
- [x] OBSERVABILITY: PASS — new events named per task: `has_media` (T5), `vision_claude_input_mode` + `vision_claude_media_too_large` + `vision_claude_media_read_failed` (T6), `general` on deliver-completed (T9), `brain_dialog_outcome_from_deliver_signal` (T10), `action_blocked_popup` reuse (T11), `advisor_kind_chain_unresolved` (T12, DEBUG — render helper, not behaviour).
- [x] ERROR-SURFACING: PASS — no new silent path: size-guard/OSError degrade with WARNING then ride the existing vision escalation choke; deliver append-crash keeps the existing `mcp_tool_crashed` route while the signal kills the false banner; `PassportDobMissingError` is a logged tool refusal (business, not error-topic).
- [x] GROUND-TRUTH: PASS — External-API ledger filled for both named deps with sources: installed claude-agent-sdk 0.2.95 (dataclass fields, `query` signature, `--add-dir` transport mapping), spike runs (content blocks), context7 aiogram (callback_answer), claude-api skill (media caps); nothing deferred silently — the only Execute-time verification is the mandatory live (в), explicitly flagged.
- [x] CROSS-REFS: PASS — post-edit grep of every `Task N` pointer: all 40+ references target the intended task; §-references point at design sections.
- [x] RED-FIXTURES: PASS — probes RUN against live code this session (#1 outcome=False, #6 popup=None, #7 `?`, #8 UTC date, #10 old strings at :159/:171); new-symbol cases listed exempt.
- [x] PATH-PIN: PASS — all cited paths `ls`-verified this session; exactly the four «Create:» files are absent (marked created-by-Task 1/3/11/12).
- [N/A] BLAST-GREP: N/A — no task adds a Dishka dependency or changes the container graph (VisionProvider edited in place with an optional ctor param; no new provider key, no new injected type).
- [x] REUSE-CATALOG: PASS — the Reuse check section names the nearest components and the reuse/build verdicts (extract preamble · extend manager · MediaAttachment new-in-module · chain-chase 1st-consumer 1/3 · `_MIME_BY_KIND` knowledge reused · errors hierarchy extended); lock-2 card task included (Task 1 Step 5).
