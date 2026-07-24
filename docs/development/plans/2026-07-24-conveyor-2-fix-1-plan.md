# conveyor-2-fix-1 — rails & belts: implementation plan

**Goal:** ship the repo-wide standards every later fix phase rides — transient Telegram
retry, idempotent multi-step posting, file_id-type discipline, the single formatting
boundary, marker hygiene, group-send routing, the ClaimGuard trigger extensions, the
composed-text belt, one-page-per-stuck-row, group log attribution — exactly design §4.1
items 1–12 of `docs/development/plans/2026-07-24-conveyor-2-fix-design.md`.

**Architecture:** every change extends an existing seam (aiogram session middleware under
everything; `brain_dialog` marker pipeline; `GroupSender`/`media_albums`/`dm_files` album
mechanics; doctor snapshot as the idempotency memory; MCP tool boundary as the belt).
ONE new module (`libs/telegram/transient_retry.py`). No DB migrations — all persistence
additions are additive JSONB/pydantic-snapshot fields (database.md §20 backwards-read).

**Tech stack:** Python 3.13 · aiogram 3.29.1 (Bot API 10.1) · stamina 25.2.0 · asyncpg ·
pydantic snapshots · pytest-asyncio (`pytest tests/`, `-n auto`).

**Executor:** `dev-execute` (main context, TDD per task, commit per green task). Execute
implements against the tests and texts IN THIS PLAN — it never authors brain/rule wording
(design rider R1).

## Context briefing — read FIRST

1. Design: `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` §§2–4.1 + §4.6 + §4.7.
2. Ledger entries (owner decisions, verbatim): `others/acceptance/conveyor-2/conveyor-2-fix.md`
   — F2-01 / 03 / 04 / 10 / 13 / 16 / 18 / 21 / 22 / 27 / 28(intake) / 38(+доп) / 46 / 47 /
   55(caption core) / 59(belt) / 63.
3. Rules that bind this phase: `.claude/rules/error-handling.md` (§4 retry story, §5
   degradation), `.claude/rules/logging.md` (§4 behavioural capture, §13 pairing guard),
   `.claude/rules/architecture.md` (T14 edits it — rules-gate), `.claude/rules/handlers.md`,
   `.claude/rules/middleware.md`, `.claude/rules/testing.md` (§1 canonical command, Mock
   parity, §27 drift-locks), `.claude/rules/templates.md` (§11 bilingual + UZ-branch test).
4. Source anchors (verified 2026-07-24): `libs/flows/brain_dialog.py` (`split_confirm_sentinel:110`,
   `scrub_marker_fragments:166`, `feed_input:456` keyboard strip `:469-476`, marker splits
   `:716-718`), `libs/llm/engine/claude_runner.py` (`run_once:132`, placeholder `:160`,
   group-animation guard `:174-179`), `libs/telegram/group_sender.py` (RetryAfter loop
   `:493-510`), `libs/telegram/media_albums.py`, `libs/telegram/dm_files.py`,
   `apps/doctor/services/board_service.py` (`open_case_surface:202`, `ensure_topic:517`,
   `_rebuild_rounds:570`, `commit_verdict_surface:739`, `_post_items:1068`, `_post_album:1102`,
   `_resend_file:1191`, `record_round:1203`), `apps/doctor/services/delivery.py`
   (`_resolve_video:294`), `apps/doctor/adapters/doctor_link.py` (`dispatch_case:102`),
   `apps/potential/services/doctor_dispatch.py` (`run_sweep_once:296`, APP-scope provider
   `apps/potential/providers/doctor_dispatch.py:19`), `apps/lab/services/send_service.py`
   (`create_send:112`), `apps/lab/services/lab_intake_service.py` (`mark_collected:332`),
   `apps/potential/mcp_producer_tools.py` (`_run_link_by_passport:617`),
   `apps/doctor/mcp_tools.py` (`_run_record_response:309`, sink write `:398-416`),
   `apps/lab/mcp_tools.py` (`_run_collected:282`), `libs/llm/hooks/claim_guard.py`,
   `libs/middleware/dispatcher/logging_context.py`, `libs/templates/claude_banners.py`
   (`classify_error:97`), `tests/mock_server/validators.py`, `tests/mock_server/methods/media.py`,
   `tests/test_rule_guards_drift.py` (`_EXTERNAL_RETRY_REGISTRY:264`), `scheduled_jobs.py`
   (`_run_doctor_dispatch_sweep_once:199`, cron `*/5` `:329`).

### Global constraints
- English only in every artifact; user-facing strings via `_t(ru, uz)` + UZ-branch test
  (templates.md §11). Ledger IDs (`F2-…`) and «…»-quoted owner words stay verbatim.
- `TelegramRetryAfter` is GroupSender's ALONE — the new retry layer never touches it.
- Only edit-class calls retry freely; sends NEVER retry at the session layer (F2-38 scope:
  all four live 2026-07-22 failures were edit-class; a retried confirm screen must NEVER
  duplicate).
- Groups get NO thinking placeholder at all (F2-47 supersedes F2-21's placeholder half).
- Marker stripping is DISPLAY-path only, AFTER parsing; one central marker grammar shared
  by parser and stripper (grill §5.3).
- ClaimGuard patterns must NAME a real tool (grill §5.4); per-shape `alert_event`;
  `stop_hook_active` caps at one retry. Belt escalation everywhere: one free in-turn
  retry → exactly ONE error-topic page, never a stream.
- Brains change ONLY at the Conveyor-5 polygon — this phase writes contract texts into
  `docs/development/conveyor-5-brain-case-bank.md`, never into `ai/**`.
- No DB migrations in this phase; snapshot/payload additions are additive with defaults
  (database.md §19/§20). Fresh-DB migration count test (`tests/libs/test_migrate_fresh_db.py:77`,
  `applied == 47`) must stay untouched — if Execute ever thinks it needs a migration, STOP:
  that contradicts this plan.
- Test command for any done/green claim: `pytest tests/` (testing.md §1). Narrow runs are
  fine inside a task's loop.
- `stamina.set_testing(active=True)` is autouse in the root conftest (attempts=1 → retries
  off). A test that EXERCISES retries wraps itself in
  `with stamina.set_testing(True, attempts=3):` (verified: `set_testing` returns a
  restoring context manager, stamina 25.2.0).
- Dry-card updates ship in the SAME commit as the component change (dry SKILL §1):
  T7 updates `cards-libs.md` (`group_sender`, `media_albums`, `dm_files` caption wording).
  AMENDED at Execute 2026-07-24: a NEW public `libs/` module ALSO owes its own card +
  a shard regen in its own commit — two gates enforce it and the plan named neither
  (`tests/tooling/dry/test_registry_drift.py::test_lock2_every_public_libs_module_has_card_or_allowlisted`
  and `tests/tooling/dry/test_build_symbols.py::test_committed_shards_match_code`, both
  red after T1's module landed). T1 therefore adds the `libs.telegram.transient_retry`
  card and runs `uv run python -m tooling.dry.symbols.build_symbols`.

### Skill audit trail (§2)
- READ python-idioms — every line of new code (guards, walrus-free clarity, comprehensions).
- READ error-handling-patterns — retry policy, narrow catches, log-or-raise, handler matrix.
- READ structured-logging — event naming, contextvars, capture_logs testing.
- READ python-testing-strategies — AAA, AsyncMock at boundaries, factory fixtures, stamina testing.
- READ telegram-features (+ references/throttling.md, references/error-handling.md,
  references/messages.md) — session-middleware retry pattern, full exception tree
  (`TelegramEntityTooLarge` ⊂ `TelegramNetworkError` — excluded from retry), album caption
  semantics ("caption belongs to whichever item has it").
- READ async-python-patterns — supervised tasks, no fire-and-forget, locks.
- READ python-layered-architecture — new libs module placement, Protocol boundaries.
- READ python-design-patterns — middleware = chain of responsibility; functions over classes.
- READ mock-telegram-server — validator wiring, mock-feature tests, /mock-sync.
- READ test-quality — belt/guard tests target business logic; parametrized edge cases.
- SKIP postgres-patterns — no SQL/migration changes (additive JSONB keys only, covered by
  database.md §20).
- SKIP redis-patterns — no new Redis state (FSM stash via existing `state.update_data`;
  in-process paging memory is deliberate lossy per-restart state, architecture.md allows).
- SKIP fastapi-patterns / docker-* / webapp-* / perf — no API routes, no deployment, no
  frontend, no hot-path changes.
- context7/live verification replaced by INSTALLED-PACKAGE probes (stronger — §3 ledger below).

### External-API verification ledger (§3)
Every line verified against the INSTALLED packages on 2026-07-24 (runnable probes, not memory):
- [x] aiogram 3.29.1 / Bot API 10.1 (`aiogram.__version__` probe).
- [x] Session middleware registration: `bot.session.middleware(mw)` —
  `RequestMiddlewareManager.__call__(middleware=None)` doubles as decorator/registrar
  (probe on `AiohttpSession`).
- [x] Middleware call signature: `BaseRequestMiddleware.__call__(self, make_request:
  NextRequestMiddlewareType[TelegramType], bot: Bot, method: TelegramMethod[TelegramType])
  -> Response[TelegramType]` (inspect probe).
- [x] Method identity: `method.__api_method__` strings (`editMessageText`, `sendMessage`,
  `deleteMessage`, `getFile`, `pinChatMessage`, `answerCallbackQuery`, …) — probe printed all.
- [x] Exception tree: `TelegramEntityTooLarge` IS a subclass of `TelegramNetworkError`
  (413 — never retry); `TelegramRetryAfter` is a sibling of Network/Server errors (probe).
  `TelegramNetworkError` wraps `aiohttp.ClientError` + `asyncio.TimeoutError`
  (telegram-features references/error-handling.md §Network errors).
- [x] stamina 25.2.0: `retry_context(on, attempts=10, timeout=45.0, wait_initial=0.1,
  wait_max=5.0, wait_jitter=1.0, wait_exp_base=2)`; `on` accepts a PREDICATE callable —
  probe ran a 3-attempt retry loop on a predicate successfully; `set_testing(testing, *,
  attempts=1, cap=False)` returns a restoring CM (signature probe).
- [x] `BufferedInputFile` re-upload precedent in-repo:
  `apps/qa/features/qa_assistant/handlers/report_handler.py:108`,
  `apps/potential/mcp_tools.py:90`; `bot.download(file, destination=…)` precedent:
  `producer_dialog.py:287`, `lab_intake_service.py:1158`.
- [x] Album caption position: any single item may carry the caption (messages.md reference:
  "Caption: belongs to whichever item has it (usually first)"); caption-on-LAST renders
  under the whole album — proven by the owner's live «ПРОБА-2» (ledger F2-55).
- [x] Claude Agent SDK hook shapes unchanged (`claim_guard.py` reads
  `last_assistant_message` / `stop_hook_active` — existing live-proven code; extensions
  reuse the same fields, no new SDK surface).
- Unverifiable-at-Plan: NONE.

### Reuse-catalog line (§3)
Catalog checked: cards read `cards-lab.md`, `cards-libs-flows.md`, `cards-libs-llm.md`,
`cards-libs.md` (all shards) + `docs/system/dry-registry.md` + `docs/system/dry-symbols/`
{libs,doctor,lab,potential}.md scanned for collisions (`retry`, `idempot`, `reupload`,
`normalize`, `resume` — none clash with the new names). Nearest components and verdicts:
`GroupSender` (extended-by-caller, RetryAfter stays its alone), `media_albums` /
`dm_files` / `board_card` (extended: caption-last + kind-safe re-upload), `claim_guard`
(extended: two new trigger shapes), `topic_turns._log_runner_crash` (the 0→1 paging
precedent T15 copies), `delivery._resolve_video` (the D6 re-upload precedent T8
generalizes), `md_to_telegram_html`/`send_llm_text` (wired, not built). Build-new is
honest ONLY for `libs/telegram/transient_retry.py` (design §New components probe
2026-07-24: no aiogram-session retry exists in the repo; probe report
`others/acceptance/conveyor-2/reuse-probe-2026-07-24.txt`). Plan introduces no concept
the design probe did not cover — no re-run needed.

## Norms & safeguards
- Naming: `build_*`/`render_*` for surfaces, `ensure_*` for idempotent guards (dry glossary).
  New public symbols in this plan: `TelegramTransientRetryMiddleware`, `RETRYABLE_API_METHODS`,
  `ensure_send_surface`, `PendingSurface`, `ExcuseClaim`, `MARKER_LINE_RE`, `composed_ru`/
  `composed_uz` (tool args + payload keys), `brain_input_failed` (template).
- Logging: every new path emits structured events (named per task); event names are
  analytics keys — NEVER rename existing ones (`doctor_dispatch_stuck` keeps its name;
  only its LEVEL policy changes). No new `*_started` without its `*_completed` twin
  (pairing guard `tests/test_rule_guards_drift.py`); this plan adds none.
- Errors: narrow catches only; `raise … from e`; log at the handling site only.
  Prod-reachable error paths end in `logger.error`/`logger.exception` (error topic).
- Typing: `mypy --strict`-clean; frozen dataclasses `slots=True` in-process; `frozenset`
  constants; `Literal`/enums for closed sets; `| None` for absence.
- Lint: ruff families F E W I UP B C4 SIM RET PTH TC ANN S; every code block in this plan
  is ≤88 cols — copy verbatim.
- Invariants that must never break: GroupSender owns RetryAfter; `[[FACTS:]]` is never
  latinized; capture never breaks the answer path; `_edit_message` narrowness (handlers.md
  §18) stays; single-process locks (main.md) stay.

## Clarify log (every ambiguity → resolution; NOTHING open)
1. "2 attempts, ~0.5s backoff" (design item 1) vs owner «пару раз» → pinned: 3 total tries
   (initial + 2 retries), `wait_initial=0.5`, `wait_max=2.0`, `wait_jitter=0.5`,
   `timeout=10.0` — worst case ≈ well under the webhook budget.
2. Which methods retry at the session layer → a frozenset of idempotent `__api_method__`
   names (T1). Sends (`sendMessage`, `sendPhoto`, `sendMediaGroup`, `createForumTopic`, …)
   are NOT in the set — their retry story is the idempotent-posting resume (T11–T13) or a
   later phase's background sender (F2-29, fix-3).
3. `getFile` overlaps lab's stamina download retry (`_download_with_retries`) → accepted
   benign overlap (both narrow, both short); noted in T1 docstring — do NOT remove lab's.
4. Group discriminator for run_once → `chat_id < 0` (same discriminator the animation
   guard already uses at `claude_runner.py:176`).
5. F2-59 doctor FALLBACK string («Врач посмотрел — подходит, замечаний нет» /
   «Shifokor ko'rdi — mos keladi, e'tirozlar yo'q») has NO render site until fix-4 —
   shipping it now would be dead code. Resolution: the belt + storage ship NOW (T16); the
   fallback constant + render land at fix-4 by design (recorded in the case-bank entry
   T21 and the hand-off; matches «closes at фN by design» — no interim stub).
6. Passport normalization needs the transport kind on the producer surface;
   `ToolContext.file_kind` is None there today → T9 stashes `last_file_kind` in FSM beside
   `last_file_id` and passes it into `ToolContext`; the files-row `mime` gates image-ness.
7. A document passport with a NON-image mime (e.g. PDF) cannot become a Telegram photo →
   keep the original file_id + `passport_photo_normalize_failed` WARNING (degrade, never
   block the save). Rare shape; behaviour equals today's.
8. Rebuild resume vs early binding (F2-27 third example): binding happens IMMEDIATELY
   after `ensure_personal_topic` (no orphan window); resume is per-round via an additive
   `rebuilt_in_thread` stamp + a snapshot `rebuild_pending` flag (T12). No DB column, no
   migration.
9. F2-18 recorded-kind hole: `_post_album`/`_post_single` record the ORIGINAL file_id even
   when the item was re-uploaded fresh (upload_path) — a later `_resend_file` would then
   send a video/photo id under kind="document" and crash. T8 records the RESPONSE
   message's actual file id for fresh uploads (fixes the latent D6-video variant of
   F2-28-доп-2 too).
10. F2-01 paging memory lives in-process on the APP-scoped `DoctorDispatchService`
    (provider `apps/potential/providers/doctor_dispatch.py:19` — verified APP scope).
    Restart loses it → at most one extra page per stuck row after a restart. Accepted
    (architecture.md allows lossy process-local caches).
11. Lab all-normal definition for the composed-text belt: `not deviations(snap) and not
    finding_entries(snap)` (`apps/lab/models/snapshot.py:109/:121`). Deviations/findings
    present → composed summary optional (the accordion shows the data itself).
12. The brain-text formatting registry (T6) cannot mechanically FIND unknown send sites —
    it is an enumerated, shrink-forbidden registry of known brain-text sites; every later
    phase that adds a brain-text send site MUST add its row (mirrors R3's living-table
    rule; stated in the test docstring). Lab outcome-reply sites join at fix-3 (F2-50
    flips their parse mode) — listed as documented-pending rows, not asserted.
13. `.claude/rules/architecture.md` edit (T14) rides the rules-gate: green guard tests in
    the SAME commit (T11–T13 resume tests), a selfheal journal row, its own commit.
    selfheal doors=closed concerns the REPAIR machine; this is owner-approved cycle work
    (design `668a45bc`) — if the gate hook still blocks, Execute stops and surfaces a 🔴
    owner-click (never bypasses).
14. Ledger delta sweep (design §4.6 intake rule): ledger read END-TO-END this session —
    newest entries F2-68/F2-69 (2026-07-24) are already dispositioned by the design
    (fix-4/5 + deferred). No unassigned entries. Nothing to intake.
15. `feed_input` total-failure fallback text (F2-38 п.3, owner verbatim «⚠️ не получилось,
    отправь ещё раз») → formal template pinned in T2 (вы-form to match the sibling
    FlowPrompts strings).
16. Excuse-claim matching is case-insensitive (`casefold`) over substring GROUPS (all
    substrings of a group must appear) — «Инструмент … недоступен» capitalized live.

## Task graph (topological; [P] = independently executable)
- T1 transient retry middleware — land FIRST (rails)
- T2 [P] inbound hardening (feed_input)
- T3 [P] marker hygiene (parse-first + display strip)
- T4 [P] group placeholder removal (run_once)
- T5 engine group sends via GroupSender (after T2 + T3 — shares brain_dialog.py)
- T6 [P] formatting boundary + registry drift test
- T7 caption-last albums (before T8 — same functions)
- T8 file-kind discipline: mock validator + delivery re-upload + fresh-id record
  (ONE commit — the validator reddens the false-green mid-task, the delivery fix
  greens it; ends with /mock-sync)
- T9 [P] passport intake normalization
- T10 idempotent dispatch surface (doctor)
- T11 resumable topic rebuild (doctor; after T10 — same snapshot model)
- T12 [P] lab create_send resume
- T13 architecture.md invariant line (after T10–T12 — its guard tests must be green)
- T14 [P] one page per stuck row (dispatch sweep)
- T15 [P] ClaimGuard narration + excuse triggers
- T16 [P] composed-text belt (lab + doctor tools)
- T17 [P] riders: classify_error «timed out» + F2-03 docstring
- T18 [P] group logging attribution
- T19 belt-coverage map + drift test (after T15 + T16 — asserts their guards)
- T20 knowledge-sync (docs/system specs + logging-events registries)
- T21 case-bank duties (with T20)

---

### Task 1: Transient-network retry — session middleware (F2-38 + доп)

**Files:**
- Create: `libs/telegram/transient_retry.py`
- Modify: `libs/providers/infra.py` (bot provider, `Bot(...)` built at `:89-96` — register
  the middleware on its session before returning)
- Modify: `tests/test_rule_guards_drift.py:264` (`_EXTERNAL_RETRY_REGISTRY` — add row)
- Test: `tests/libs/telegram/test_transient_retry.py` (new)

**Interfaces:**
- Produces: `TelegramTransientRetryMiddleware` (aiogram `BaseRequestMiddleware`),
  `RETRYABLE_API_METHODS: frozenset[str]`. Consumed only via session registration —
  no caller changes anywhere.
- Constants (clarify 1): `RETRY_ATTEMPTS = 3`, `WAIT_INITIAL_S = 0.5`, `WAIT_MAX_S = 2.0`,
  `WAIT_JITTER_S = 0.5`, `TIMEOUT_S = 10.0`.

- [ ] **Step 1: failing tests** — write `tests/libs/telegram/test_transient_retry.py`:

```python
"""fix-1 T1 — session-level transient retry (F2-38 + доп).

The four live 2026-07-22 failures (10:27, 10:58, 11:54, 15:19) were all
edit-class calls dying on «Connection reset by peer» — the retry layer must
absorb exactly that class and NOTHING send-shaped."""

from __future__ import annotations

import pytest
import stamina
from aiogram.exceptions import (
    TelegramEntityTooLarge,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.methods import DeleteMessage, EditMessageText, SendMessage

from libs.telegram.transient_retry import (
    RETRYABLE_API_METHODS,
    TelegramTransientRetryMiddleware,
)

pytestmark = pytest.mark.asyncio


def _edit() -> EditMessageText:
    return EditMessageText(chat_id=1, message_id=2, text="x")


def _send() -> SendMessage:
    return SendMessage(chat_id=1, text="x")


class _FakeRequest:
    """Scripted make_request: raises/returns per the outcomes list."""

    def __init__(self, outcomes: list[object]) -> None:
        self.calls = 0
        self._outcomes = outcomes

    async def __call__(self, bot: object, method: object) -> object:
        self.calls += 1
        out = self._outcomes[min(self.calls - 1, len(self._outcomes) - 1)]
        if isinstance(out, BaseException):
            raise out
        return out


def _net(method: object) -> TelegramNetworkError:
    return TelegramNetworkError(
        method=method, message="ClientOSError: Connection reset by peer"
    )


async def test_edit_survives_two_network_resets() -> None:
    mw = TelegramTransientRetryMiddleware()
    method = _edit()
    fake = _FakeRequest([_net(method), _net(method), "ok"])
    with stamina.set_testing(True, attempts=3):
        result = await mw(fake, None, method)  # type: ignore[arg-type]
    assert result == "ok"
    assert fake.calls == 3


async def test_server_error_is_retried() -> None:
    mw = TelegramTransientRetryMiddleware()
    method = _edit()
    err = TelegramServerError(method=method, message="Bad Gateway")
    fake = _FakeRequest([err, "ok"])
    with stamina.set_testing(True, attempts=3):
        assert await mw(fake, None, method) == "ok"  # type: ignore[arg-type]
    assert fake.calls == 2


async def test_send_is_never_retried() -> None:
    """A retried send after an ambiguous death can duplicate a confirm
    screen — sends are OUT of the retry set by design."""
    mw = TelegramTransientRetryMiddleware()
    method = _send()
    fake = _FakeRequest([_net(method)])
    with stamina.set_testing(True, attempts=3), pytest.raises(TelegramNetworkError):
        await mw(fake, None, method)  # type: ignore[arg-type]
    assert fake.calls == 1


async def test_retry_after_propagates_untouched() -> None:
    """Flood control is GroupSender's alone (hand-off gotcha)."""
    mw = TelegramTransientRetryMiddleware()
    method = _edit()
    err = TelegramRetryAfter(
        method=method, message="Too Many Requests: retry after 3", retry_after=3
    )
    fake = _FakeRequest([err])
    with stamina.set_testing(True, attempts=3), pytest.raises(TelegramRetryAfter):
        await mw(fake, None, method)  # type: ignore[arg-type]
    assert fake.calls == 1


async def test_entity_too_large_is_not_retried() -> None:
    """413 subclasses TelegramNetworkError but is a hard failure."""
    mw = TelegramTransientRetryMiddleware()
    method = _edit()
    err = TelegramEntityTooLarge(method=method, message="Request Entity Too Large")
    fake = _FakeRequest([err])
    with stamina.set_testing(True, attempts=3), pytest.raises(TelegramEntityTooLarge):
        await mw(fake, None, method)  # type: ignore[arg-type]
    assert fake.calls == 1


async def test_delete_is_retryable() -> None:
    mw = TelegramTransientRetryMiddleware()
    method = DeleteMessage(chat_id=1, message_id=2)
    fake = _FakeRequest([_net(method), "ok"])
    with stamina.set_testing(True, attempts=3):
        assert await mw(fake, None, method) == "ok"  # type: ignore[arg-type]
    assert fake.calls == 2


def test_retry_set_contains_no_send_class_method() -> None:
    banned_prefixes = ("send", "create", "copy", "forward")
    assert not {
        m for m in RETRYABLE_API_METHODS if m.startswith(banned_prefixes)
    }


def test_bot_provider_registers_the_middleware() -> None:
    """The layer only exists if the ONE Bot construction site wires it."""
    src = Path("libs/providers/infra.py").read_text(encoding="utf-8")
    assert "TelegramTransientRetryMiddleware" in src
```

(add `from pathlib import Path` to the imports.)

- [ ] **Step 2: run — expect FAIL** — `pytest tests/libs/telegram/test_transient_retry.py -v`
  → `ModuleNotFoundError: libs.telegram.transient_retry` (trivially red — new module).
- [ ] **Step 3: implement** `libs/telegram/transient_retry.py`:

```python
"""Transient-network retry for outgoing Telegram calls (fix-1, F2-38 + доп).

ONE aiogram SESSION middleware under every `bot.*` call: a connection reset
or 5xx on an IDEMPOTENT call (edits / deletes / pins / callback answers /
reads) is retried a couple of times with a short backoff, so a stale
connection never costs a visible render (all four live 2026-07-22 failures
were edit-class). SEND-class methods are deliberately NOT retried here — a
retried send after an ambiguous network death can duplicate a confirm
screen; their retry story is the idempotent-posting resume
(architecture.md invariant) or a flow-owned re-check.

`TelegramRetryAfter` (429) is NEVER handled here — flood control belongs to
`GroupSender`'s queue alone. `TelegramEntityTooLarge` (413) subclasses
`TelegramNetworkError` but is a hard failure — the predicate excludes it.

Registered at the ONE Bot construction site (`libs/providers/infra.py`).
Registry row: `tests/test_rule_guards_drift.py::_EXTERNAL_RETRY_REGISTRY`.
Benign overlap: lab intake wraps get_file/download in its own stamina
mini-retry (`lab_intake_service._download_with_retries`) — both are narrow
and short; keep both.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import stamina
import structlog
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import (
    TelegramEntityTooLarge,
    TelegramNetworkError,
    TelegramServerError,
)

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.client.session.middlewares.base import (
        NextRequestMiddlewareType,
    )
    from aiogram.methods import Response, TelegramMethod
    from aiogram.methods.base import TelegramType

logger = structlog.get_logger(__name__)

# Idempotent-class API methods by wire name: a repeat after an ambiguous
# network death changes nothing the first attempt didn't already change.
# Sends/creates are DELIBERATELY absent (double-post hazard, F2-38 scope).
RETRYABLE_API_METHODS: frozenset[str] = frozenset(
    {
        "editMessageText",
        "editMessageCaption",
        "editMessageReplyMarkup",
        "editMessageMedia",
        "deleteMessage",
        "deleteMessages",
        "pinChatMessage",
        "unpinChatMessage",
        "answerCallbackQuery",
        "getFile",
        "editForumTopic",
        "deleteForumTopic",
    }
)

RETRY_ATTEMPTS = 3  # 1 initial try + 2 retries (owner: «пару раз», F2-38)
WAIT_INITIAL_S = 0.5
WAIT_MAX_S = 2.0
WAIT_JITTER_S = 0.5
TIMEOUT_S = 10.0


def _is_transient(exc: BaseException) -> bool:
    """Retryable = network reset / 5xx. Never 413 (a hard failure that
    subclasses the network error) — and RetryAfter is not in these types."""
    if isinstance(exc, TelegramEntityTooLarge):
        return False
    return isinstance(exc, TelegramNetworkError | TelegramServerError)


class TelegramTransientRetryMiddleware(BaseRequestMiddleware):
    """Session-level transient retry for idempotent Telegram calls."""

    async def __call__(
        self,
        make_request: NextRequestMiddlewareType[TelegramType],
        bot: Bot,
        method: TelegramMethod[TelegramType],
    ) -> Response[TelegramType]:
        api_method = method.__api_method__
        if api_method not in RETRYABLE_API_METHODS:
            return await make_request(bot, method)
        attempt = 0
        async for ctx in stamina.retry_context(
            on=_is_transient,
            attempts=RETRY_ATTEMPTS,
            timeout=TIMEOUT_S,
            wait_initial=WAIT_INITIAL_S,
            wait_max=WAIT_MAX_S,
            wait_jitter=WAIT_JITTER_S,
        ):
            with ctx:
                attempt += 1
                if attempt > 1:
                    logger.warning(
                        "telegram_transient_retry",
                        api_method=api_method,
                        attempt=attempt,
                    )
                return await make_request(bot, method)
        raise AssertionError("unreachable — retry_context returns or raises")
```

Register in `libs/providers/infra.py` (inside the `bot` provider, on the built `Bot`'s
session, right before `return`):

```python
        bot = Bot(
            token=settings.bot_token,
            session=session,
            default=DefaultBotProperties(
                parse_mode=ParseMode.HTML,
                link_preview_is_disabled=True,
            ),
        )
        # fix-1 F2-38: transient-network retry under every idempotent call.
        bot.session.middleware(TelegramTransientRetryMiddleware())
        return bot
```

(+ `from libs.telegram.transient_retry import TelegramTransientRetryMiddleware` import.)

Add the registry row in `tests/test_rule_guards_drift.py`:

```python
_EXTERNAL_RETRY_REGISTRY: tuple[tuple[str, str], ...] = (
    ("apps/call_bot/services/unitalk_service.py", "@stamina.retry"),
    ("libs/llm/gemini/client.py", "retry_options"),
    ("libs/storage/gcs.py", "retry=DEFAULT_RETRY"),
    ("libs/telegram/transient_retry.py", "stamina.retry_context"),
)
```

- [ ] **Step 4: run — expect PASS** — `pytest tests/libs/telegram/test_transient_retry.py tests/test_rule_guards_drift.py -v`
- [ ] **Step 5: full suite green** — `pytest tests/` (e2e uses MockTelegramBot's own Bot,
  not InfraProvider — no behavioural change expected; investigate ANY diff).
- [ ] **Step 6: commit** — `git add -A && git commit -m "feat(fix-1): transient-network retry session middleware (F2-38)"`

**DoD:** an `editMessageText` dying twice on `TelegramNetworkError` succeeds on the 3rd
try; `sendMessage` fails on the 1st; `TelegramRetryAfter`/413 pass through untouched;
registry row green. **Risk/rollback:** middleware is one `session.middleware()` line —
revert = drop the registration; no state.

---

### Task 2: Inbound path hardening — `feed_input` never blocks, never silent (F2-38)

**Files:**
- Modify: `libs/flows/brain_dialog.py` (`feed_input:456`)
- Modify: `libs/templates/flows.py` (new `FlowPrompts.brain_input_failed`)
- Test: extend `tests/libs/flows/test_brain_dialog.py`; UZ-branch in the templates test
  file that already covers `FlowPrompts` (locate via
  `grep -rln "brain_could_not_process" tests/` — add beside it).

**Interfaces:**
- Produces: `FlowPrompts.brain_input_failed() -> str` (bilingual). Events:
  `brain_dialog_keyboard_strip_failed` (WARNING, field `failures`),
  `brain_dialog_input_failed` (ERROR via `logger.exception` → error topic).

- [ ] **Step 1: failing tests** (append to `tests/libs/flows/test_brain_dialog.py`; reuse
  the file's existing deps/fixture helpers where equivalent ones exist):

```python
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
    monkeypatch.setattr(
        brain_dialog,
        "fire_and_forget_stream",
        lambda coro, *, tid, name: (fired.append(name), coro.close()),
    )
    deps = await _make_feed_deps(bot)
    with capture_logs() as logs:
        await brain_dialog.feed_input(
            deps, prompt="привет", tool_context=MagicMock(), log_extra={}
        )
    assert fired  # the brain hand-off happened despite the strip failure
    assert any(
        e["event"] == "brain_dialog_keyboard_strip_failed" for e in logs
    )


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
    with capture_logs() as logs:
        await brain_dialog.feed_input(
            deps, prompt="привет", tool_context=MagicMock(), log_extra={}
        )
    assert any(e["event"] == "brain_dialog_input_failed" for e in logs)
    sent = bot.send_message.await_args
    assert sent.kwargs["text"] == FlowPrompts.brain_input_failed()
    kb = sent.kwargs["reply_markup"].inline_keyboard
    assert len(kb) == 1 and len(kb[0]) == 1  # the lone ◀ Отмена row
```

UZ-branch test (templates file):

```python
def test_brain_input_failed_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert "Xabarni qayta ishlab" in FlowPrompts.brain_input_failed()
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: run — expect FAIL** — the first test dies with the raised
  `TelegramNetworkError` (proven red: the live strip loop suppresses ONLY
  `TelegramBadRequest`, `brain_dialog.py:471`); the second dies with `RuntimeError`
  and no fallback; the third with `AttributeError: brain_input_failed`.
- [ ] **Step 3: implement.** In `libs/templates/flows.py` add:

```python
    @staticmethod
    def brain_input_failed() -> str:
        """F2-38 п.3 — the inbound path died even after retries: never dead
        silence; the ◀ cancel keyboard rides along (F2-37: ◀ is eternal)."""
        return _t(
            ru="⚠️ Не получилось обработать сообщение — отправьте ещё раз.",
            uz="⚠️ Xabarni qayta ishlab boʻlmadi — qaytadan yuboring.",
        )
```

In `brain_dialog.py` rename the current `feed_input` body to `_feed_input_body` and wrap:

```python
async def feed_input(
    deps: BrainTurnDeps,
    *,
    prompt: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
) -> None:
    """in_dialog → normalizing, then fire_and_forget_stream(_turn_task). The
    adapter builds `prompt` (C16 blocks) and `tool_context`. F2-38: the
    inbound path NEVER dies silently — cosmetic steps are skipped on any
    error; a total failure shows the bilingual fallback + ◀ and pages."""
    try:
        await _feed_input_body(
            deps, prompt=prompt, tool_context=tool_context, log_extra=log_extra
        )
    except Exception:
        logger.exception("brain_dialog_input_failed", **log_extra)
        try:
            msg = await deps.bot.send_message(
                chat_id=deps.target.chat_id,
                text=FlowPrompts.brain_input_failed(),
                reply_markup=_cancel_keyboard(),
                message_thread_id=deps.target.thread_id,
            )
            await append_dialog_msgs(deps.state, [msg.message_id])
        except Exception:
            # The human got NOTHING — distinguishable from a delivered fallback.
            logger.error("brain_dialog_fallback_send_failed", **log_extra)
```

Inside `_feed_input_body`, replace the strip loop (`:469-476`):

```python
    data = await deps.state.get_data()
    strip_failures = 0
    for mid in data.get("dialog_msg_ids", []):
        try:
            await deps.bot.edit_message_reply_markup(
                chat_id=deps.target.chat_id,
                message_id=int(mid),
                reply_markup=None,
            )
        except TelegramBadRequest:
            continue  # user-message ids / already stripped — routine
        except Exception:  # noqa: BLE001 — cosmetic step must never block (F2-38)
            strip_failures += 1
    if strip_failures:
        logger.warning(
            "brain_dialog_keyboard_strip_failed",
            failures=strip_failures,
            **log_extra,
        )
```

- [ ] **Step 4: run — expect PASS** — `pytest tests/libs/flows/test_brain_dialog.py -v`
- [ ] **Step 5: full suite** — `pytest tests/`
- [ ] **Step 6: commit** — `git commit -m "feat(fix-1): feed_input never blocks on cosmetics, never silent on total failure (F2-38)"`

**DoD:** a network reset during keyboard-strip still hands the message to the brain
(fired stream + WARNING); a total failure shows «⚠️ Не получилось обработать сообщение —
отправьте ещё раз.» with the lone ◀ and pages the error topic. **Risk/rollback:**
wrapper-only change; revert restores the old body.

---

### Task 3: Marker hygiene — parse-first order + display strip of ANY marker (F2-16 + F2-46)

**Files:**
- Modify: `libs/flows/brain_dialog.py` (`scrub_marker_fragments:166`, marker splits
  `:716-730`; new pure `parse_reply_markers` + `MARKER_LINE_RE`)
- Test: extend `tests/libs/flows/test_brain_dialog.py` (pure-function tests)

**Interfaces:**
- Produces: `ParsedReply` (frozen dataclass: `body, toast, facts, photo_id, is_confirm`),
  `parse_reply_markers(final_text: str) -> ParsedReply`, `MARKER_LINE_RE` (the ONE marker
  grammar shared by parser family and scrubber — grill §5.3). `_resolve_photo_marker`
  signature becomes `(deps, photo_id: str | None, log_extra) -> str | None` (whitelist
  enforcement only; the split happens in `parse_reply_markers`).

- [ ] **Step 1: failing tests** (append; all pure — no mocks):

```python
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
    assert parsed.photo_id == "abc123"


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
```

- [ ] **Step 2: run — expect FAIL** — proven red against live code at Plan time
  (probe 2026-07-24): the current pipeline checks CONFIRM FIRST, so the F2-16 text
  yields `is_confirm=False`; `scrub_marker_fragments` keeps `[[REPLY:#5]]` (only the
  four known prefixes are scrubbed). `parse_reply_markers` is a new name → ImportError
  first.
- [ ] **Step 3: implement.** In `brain_dialog.py`:

```python
import re  # top of file

# The ONE marker grammar shared by the parser family and the display
# scrubber (grill §5.3): a marker line opens `[[NAME` with an UPPERCASE
# token, continued by `:` (value markers) or closed by `]]` (bare CONFIRM).
# A human line like `[[«quote»…` does NOT match — no over-stripping.
MARKER_LINE_RE = re.compile(r"^\[\[[A-Z][A-Z0-9_]*(?::|\]\])")


@dataclass(frozen=True, slots=True)
class ParsedReply:
    """The turn's whole-line markers, parsed BEFORE any display concern."""

    body: str
    toast: str | None
    facts: str | None
    photo_id: str | None
    is_confirm: bool


def parse_reply_markers(final_text: str) -> ParsedReply:
    """Parse whole-line markers FIRST, in ANY order (F2-16 + F2-46): strip
    TOAST/FACTS/PHOTO, THEN check the CONFIRM sentinel — a confirm followed
    only by other marker lines is a legal confirm (three live losses on
    2026-07-21/22 were exactly this ordering whim)."""
    body, toast = split_toast_line(final_text)
    body, facts = split_facts_line(body)
    body, photo_id = split_photo_line(body)
    body, is_confirm = split_confirm_sentinel(body)
    return ParsedReply(
        body=body, toast=toast, facts=facts, photo_id=photo_id, is_confirm=is_confirm
    )
```

`scrub_marker_fragments` — replace the prefix check (`:180`) with the grammar:

```python
        stripped = lines[i].strip()
        if MARKER_LINE_RE.match(stripped):
```

(the rest of the function — unterminated-fragment consumption, the WARNING — unchanged;
`_SCRUB_PREFIXES` becomes unused → delete the constant.)

In `_turn_task_body` replace `:716-730` with:

```python
    parsed = parse_reply_markers(final_text)
    body, toast, facts = parsed.body, parsed.toast, parsed.facts
    is_confirm = parsed.is_confirm
    raw_body, raw_toast = body, toast  # post-marker-strip, pre-latinize (O1)
    body, toast = _guard_uz_output(body, toast, lang=lang, log_extra=log_extra)
    _amend_shown_if_rewritten(
        capture, body=body, toast=toast, raw_body=raw_body, raw_toast=raw_toast
    )
    if is_confirm:
        await deps.state.update_data(confirm_toast=toast, confirm_facts=facts)
    photo_id = await _resolve_photo_marker(deps, parsed.photo_id, log_extra)
```

`_resolve_photo_marker` drops its own `split_photo_line` call — it receives the split
value and only enforces the whitelist (same body otherwise, returns `str | None`).

- [ ] **Step 4:** `grep -rn '\[\[CONFIRM' tests/` — update any test that pinned the OLD
  order-sensitivity (a displaced CONFIRM asserted as non-confirm / as visible text) to
  the new contract; list each change in the commit body.
- [ ] **Step 5: run — expect PASS** — `pytest tests/libs/flows/ -v`, then `pytest tests/`.
- [ ] **Step 6: commit** — `git commit -m "feat(fix-1): parse-first marker order + any-marker display strip (F2-16, F2-46)"`

**DoD:** all three live orderings parse as confirms; `[[REPLY:#5]]` and a mid-text
`[[CONFIRM]]` never reach a human; `[[«quote»]]` survives. **Risk/rollback:** pure
reorder + a regex — revert restores the old order; no data shape changes.

**AMENDED at Execute 2026-07-24 (dev-execute §5).** Adding `ParsedReply` +
`parse_reply_markers` pushed `libs/flows/brain_dialog.py` from 987 to 1014 lines,
past the 1000-line cap — `tests/tooling/dry/test_size_ratchets.py::test_no_file_exceeds_cap_outside_allowlist`
went red, and its allowlist is shrink-only (adding a row is forbidden by
`test_allowlist_entries_still_violate`). The gate's own instruction is "split them",
so the marker family — the constants, the five `split_*` functions, `MARKER_LINE_RE`,
`ParsedReply`, `parse_reply_markers`, `scrub_marker_fragments` — moved VERBATIM into
a new `libs/flows/brain_markers.py`. That is the honest home for what this task
creates ("the ONE marker grammar"), not a gate dodge. `brain_dialog` imports only
the three symbols it actually uses (`parse_reply_markers`, `scrub_marker_fragments`,
`split_silent_line`) — no re-export shim; the four test modules that used the moved
names now import them from the owning module. The new module also owes its dry card
(same rule as T1's amendment) — added to `cards-libs-flows.md`.

---

### Task 4: Groups think silently — no placeholder in groups (F2-47 ∩ F2-21)

**Files:**
- Modify: `libs/llm/engine/claude_runner.py` (`run_once:132-241`)
- Test: extend the run_once tests under `tests/libs/llm/engine/`

**Interfaces:** unchanged signature; behaviour: `chat_id < 0` (the same group
discriminator the animation guard already uses at `:176`) → NO placeholder send, NO
animation, NO retry/compacting placeholder edits, NO delete. DM path byte-identical.

- [ ] **Step 1: failing test:**

```python
class _Ev:
    def __init__(self, kind: str, text: str | None) -> None:
        self.kind, self.text = kind, text


def _stream_of(*events: _Ev):
    async def gen(*args: object, **kwargs: object):
        for e in events:
            yield e

    return gen


async def test_group_run_once_sends_nothing_itself() -> None:
    """F2-47 owner verbatim: «в группе… думает тихо под капотом» — the
    engine posts NO placeholder, edits nothing, deletes nothing."""
    bot = AsyncMock()
    mgr = MagicMock()
    mgr.send = _stream_of(_Ev("retry", "1/3"), _Ev("end", "ответ"))
    answer, error = await run_once(bot, -1001234, mgr, "prompt")
    assert (answer, error) == ("ответ", None)
    bot.send_message.assert_not_awaited()
    bot.edit_message_text.assert_not_awaited()
    bot.delete_message.assert_not_awaited()


async def test_dm_run_once_keeps_the_placeholder() -> None:
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=77)
    mgr = MagicMock()
    mgr.send = _stream_of(_Ev("end", "ответ"))
    answer, _ = await run_once(bot, 555, mgr, "prompt")
    assert answer == "ответ"
    bot.send_message.assert_awaited_once()
    bot.delete_message.assert_awaited_once_with(555, 77)
```

- [ ] **Step 2: run — expect FAIL** — proven red at Plan time (probe 2026-07-24): the
  live `run_once` awaited `bot.send_message` for `chat_id=-1001234` (placeholder is
  unconditional at `:160`).
- [ ] **Step 3: implement** — in `run_once`: type the placeholder as
  `placeholder: Message | None = None`; wrap the send (`:159-169`) in
  `if chat_id >= 0:` (group = negative — F2-47: silent thinking); guard the animation
  start with `if placeholder is not None:` (replaces the current `chat_id >= 0` check);
  guard BOTH `retry`/`compacting` placeholder edits and the `finally` delete with
  `if placeholder is not None:`. Update the module + function docstrings («groups think
  silently — fix-1 F2-47; the group turn's ONLY messages are the engine's replies via
  GroupSender»).
- [ ] **Step 4: run — expect PASS**, then `pytest tests/` (existing placeholder tests
  keep passing — DM path untouched; any group-placeholder assertions from earlier
  phases flip to the new contract — enumerate them in the commit body).
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): no thinking placeholder in groups (F2-47)"`

**DoD:** a `chat_id < 0` run performs ZERO bot calls of its own; DM run unchanged.
**Risk/rollback:** guard-only edit; revert restores the placeholder.

---

### Task 5: Engine group sends ride GroupSender (F2-21 residue)

**Files:**
- Modify: `libs/flows/brain_dialog.py` (`BrainTurnDeps`, `_send_reply:400`,
  `_send_banner:444`, the `:908` stale-screen send)
- Modify: `libs/telegram/llm_message.py` (`send_llm_text` / `_send_one` gain
  `sender: GroupSender | None`)
- Modify: `apps/doctor/features/dialog/runner.py` (`BrainTurnDeps(` at `:117`; a
  `GroupSender` is already resolved at `:295`) and
  `apps/lab/features/dialog/runner.py` (`BrainTurnDeps(` at `:171`; sender resolved at
  `:272`) — pass `group_sender=`.
- Test: extend `tests/libs/flows/test_brain_dialog.py` + new drift test
  `tests/libs/flows/test_brain_dialog_group_sender_drift.py`

**Interfaces:**
- `BrainTurnDeps.group_sender: GroupSender | None = None` — set by GROUP runners only;
  DM surfaces (producer) stay None → byte-identical behaviour.
- `send_llm_text(bot, chat_id, text, *, reply_markup=None, message_thread_id=None,
  sender: GroupSender | None = None)` — when `sender` is set, every chunk goes
  `sender.send_message(chat_id, message_thread_id=…, text=html, parse_mode="HTML",
  reply_markup=…)`; the parse-error fallback re-sends the raw chunk with
  `parse_mode=None` through the SAME sender. `message_thread_id` must be non-None when
  `sender` is set (group topics always carry one; General uses the sentinel 1 —
  GroupSender translates).

- [ ] **Step 1: failing tests:**

```python
async def test_group_reply_rides_group_sender() -> None:
    """F2-21 residue: no raw bot.send_* toward a forum group — the engine's
    replies queue through the ONE flood-aware gateway."""
    bot = AsyncMock()
    sender = AsyncMock()
    sender.send_message.return_value = MagicMock(message_id=5)
    deps = _deps_with(  # the file's existing deps builder, extended
        bot=bot,
        target=DialogTarget(chat_id=-100123, thread_id=42),
        observer_seam=ObserverSeam(on_reply_posted=AsyncMock()),
        group_sender=sender,
    )
    ids = await brain_dialog._send_reply(deps, "**ответ**", None, None)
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
    ids = await brain_dialog._send_reply(deps, "ответ", None, None)
    assert ids == [6]
    bot.send_message.assert_awaited_once()
```

Drift test (`tests/libs/flows/test_brain_dialog_group_sender_drift.py`):

```python
"""fix-1 F2-21 residue drift-lock: both GROUP runners hand their GroupSender
to the engine; a runner built without it silently reopens the raw-send hole
(testing.md §27 — source-grep, survives aiogram refactors)."""

from pathlib import Path

_GROUP_RUNNER_FILES = (
    "apps/doctor/features/dialog/runner.py",
    "apps/lab/features/dialog/runner.py",
)


def test_group_runners_pass_group_sender() -> None:
    for rel in _GROUP_RUNNER_FILES:
        src = Path(rel).read_text(encoding="utf-8")
        assert "group_sender=" in src, (
            f"{rel} builds BrainTurnDeps without group_sender= — the engine "
            "would raw-send into the group (F2-21)"
        )
```

- [ ] **Step 2: run — expect FAIL** — `group_sender` is an unknown field (TypeError);
  drift test red.
- [ ] **Step 3: implement:** add the field to `BrainTurnDeps` (TYPE_CHECKING import of
  `GroupSender`); `_send_reply`: pass `sender=deps.group_sender` into `send_llm_text`;
  the photo arm and the over-caption arm route via
  `deps.group_sender.send_photo(chat_id, photo_id, message_thread_id=…, caption=…,
  parse_mode="HTML", reply_markup=…)` when set; `_send_banner` and the `:908` send use
  `deps.group_sender.send_message(...)` when set (defensive — groups are silent-failure
  today, but a future non-silent group banner must not raw-send). `send_llm_text` /
  `_send_one`: the `sender` branch exactly as specified in Interfaces (assert
  `message_thread_id is not None` in the sender branch). Runners: add `group_sender=`
  at both construction sites, using the ALREADY-resolved `GroupSender` in each runner
  (doctor `:295`, lab `:272` — thread it into their deps-builder functions).
- [ ] **Step 4: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): engine group sends ride GroupSender (F2-21)"`

**DoD:** a group-target `_send_reply` performs zero raw `bot.*` calls; DM path
byte-identical; both runners pinned by the drift test. **Risk/rollback:** additive
optional field — revert removes the wiring.

**AMENDED at Execute 2026-07-24 (dev-execute §5) — a THIRD construction site.**
The plan named two `BrainTurnDeps(` sites (the two runners); there is a third:
`apps/doctor/features/dialog/handlers.py:789` builds one for the ✅ CONFIRM path via
the same `_deps()`. It could not be wired: that handler is already AT the
handlers.md §2 five-`FromDishka` cap, and the file's `container.get` count is at its
shrink-only pin (`tests/test_rule_guards_drift.py::_CONTAINER_GET_PINS` — a 6th call
goes red BY DESIGN). Both clean routes are therefore closed at that site. Resolution:
`_deps(group_sender=…)` is OPTIONAL (defaults None), the confirm site omits it with an
explaining comment, and its behaviour is UNCHANGED from today. **Residual (honest):**
the confirm path runs `silent_failure=True`, so its only group send is the rare
«saved but the screen is stale» fallback — that one message still goes raw. Not a
regression (it is today's behaviour), but F2-21 is not 100% closed until that site is
wired; the natural slot is fix-4, which reworks the doctor render path anyway.

---

### Task 6: The ONE brain→human formatting boundary (F2-63)

**Files:**
- Modify: `apps/doctor/services/board_service.py` (`commit_verdict_surface:779`,
  `_repost_round_verdict:655`, `_heal_verdict:694` — the three verdict-record posts)
- Modify: `apps/potential/services/doctor_dispatch.py` (`_build_supplement:462`)
- Test: extend `tests/apps/doctor/services/test_commit_verdict_surface.py` + new
  registry drift test `tests/test_brain_text_boundary.py`

**Interfaces:** verdict-record posts become
`text=md_to_telegram_html(<text>), parse_mode="HTML"` (was raw + `parse_mode=None`).
`_build_supplement` converts `motivation` and each plan-step text through
`md_to_telegram_html` (the `<b>…</b>` header line stays literal — code-authored HTML).

- [ ] **Step 1: failing tests:**

```python
async def test_verdict_record_posts_converted_html(...existing fixtures...) -> None:
    """F2-63 live fact: «Вердикт: **подходит**» reached the doctor with raw
    asterisks — every brain-authored text passes the ONE converter."""
    verdict = RecordedVerdict(
        text="Вердикт: **подходит**",
        kind=DoctorVerdictKind.APPROVED,
        has_treatment=False,
        has_analyses=False,
    )
    await service.commit_verdict_surface(
        case_id=case_id, thread_id=42, verdict=verdict, actor_id=1
    )
    kwargs = sender.send_message.await_args_list[0].kwargs
    assert kwargs["parse_mode"] == "HTML"
    assert "<b>подходит</b>" in kwargs["text"]
    assert "**" not in kwargs["text"]
```

(adapt to the file's existing fixture names — it already builds the service with an
AsyncMock sender.)

Registry drift test `tests/test_brain_text_boundary.py`:

```python
"""fix-1 F2-63 — the ONE brain→human formatting boundary (registry drift-lock).

Every send/edit of BRAIN-AUTHORED text routes through `md_to_telegram_html`
(directly or via `send_llm_text`). This registry enumerates every known
brain-text send site; a site that loses its converter goes red here.
LIVING REGISTRY (rider R3 discipline): every later phase that adds a
brain-text send site adds its row IN THE SAME COMMIT. Documented-pending:
the lab outcome-reply + card verdict-line sites flip to HTML at fix-3
(F2-50) and join then — they are listed, not asserted.
"""

from pathlib import Path

_BRAIN_TEXT_SITES: tuple[tuple[str, str, int], ...] = (
    # (repo-relative file, converter-proof substring, minimum occurrences)
    ("libs/flows/brain_dialog.py", "send_llm_text(", 1),
    ("libs/flows/brain_dialog.py", "md_to_telegram_html(body)", 1),
    ("apps/doctor/services/board_service.py",
     "md_to_telegram_html(verdict_text)", 1),
    # _repost_round_verdict + _heal_verdict both post cv.text:
    ("apps/doctor/services/board_service.py",
     "md_to_telegram_html(cv.text)", 2),
    ("apps/potential/services/doctor_dispatch.py", "md_to_telegram_html(", 1),
)

_PENDING_FIX3 = (
    "apps/lab outcome replies + _STATUS_LINES verdict rows — join at fix-3 (F2-50)",
)


def test_brain_text_sites_keep_their_converter() -> None:
    for rel, marker, min_count in _BRAIN_TEXT_SITES:
        src = Path(rel).read_text(encoding="utf-8")
        assert src.count(marker) >= min_count, (
            f"{rel} lost its brain-text converter ({marker!r} ×{min_count}) — "
            "F2-63: raw brain markdown must never reach a person"
        )
```

- [ ] **Step 2: run — expect FAIL** — board_service has no `md_to_telegram_html` import
  today (verified by grep at Plan time); the unit test sees `parse_mode=None`.
- [ ] **Step 3: implement** — the three posts:

```python
        posted = await self._sender.send_message(
            cfg.tg_group_id,
            message_thread_id=thread_id,
            text=md_to_telegram_html(verdict_text),
            parse_mode="HTML",
        )
```

(same shape with `cv.text` at the two rebuild/heal sites; import
`from libs.telegram.markdown_html import md_to_telegram_html`.) `_build_supplement`:

```python
        lines = [
            f"<b>🥼 Заключение 1-го врача ({_html.escape(name)}):</b>",
            md_to_telegram_html(str(verdict_payload.get("motivation", ""))),
        ]
        for step in verdict_payload.get("plan") or []:
            if isinstance(step, dict) and str(step.get("text_ru", "")):
                lines.append(md_to_telegram_html(str(step["text_ru"])))
```

(`import html as _html` — the doctor name is DB text entering an HTML line.)

- [ ] **Step 4:** `grep -rn "parse_mode" tests/apps/doctor/services/test_commit_verdict_surface.py tests/apps/doctor/ | grep -n "None"`
  — flip any existing assertion that pinned the verdict posts' old `parse_mode=None`
  (enumerate them in the commit body); then run — expect PASS — and `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): brain-text formatting boundary + registry drift-lock (F2-63)"`

**DoD:** a `**подходит**` verdict renders bold in the topic; the registry test guards
all five wired sites. **Risk/rollback:** display-only change (`parse_mode` + escape);
`md_to_telegram_html` escapes first, so no parse-entity regressions are possible by
construction.

---

### Task 7: Album caption rides the LAST item (F2-55 core)

**Files:**
- Modify: `apps/doctor/services/board_service.py` (`_post_album:1102` — caption index)
- Modify: `libs/telegram/dm_files.py` (`_send_album:52` — caption index + module
  docstring's «locked rule 8» wording)
- Modify: `libs/telegram/group_sender.py` (`send_media_group` docstring `:222-225`)
- Modify: `libs/telegram/media_albums.py` (module docstring note: «a caption belongs on
  the LAST item — F2-55»)
- Modify: `.claude/skills/dry/cards-libs.md` (`group_sender` + `media_albums` +
  `dm_files` cards — caption wording; SAME commit, dry SKILL §1)
- Test: extend `tests/libs/telegram/test_dm_files.py` + the `_post_album` coverage in
  `tests/apps/doctor/services/` (beside the existing album tests)

**Interfaces:** unchanged signatures; the caption (when non-empty) attaches to the
LAST album item — Telegram clients render it under the whole pack (owner's live
«ПРОБА-2»); first-position captions rendered MID-pack (the live 18:46 screenshots).

- [ ] **Step 1: failing tests:**

```python
async def test_dm_album_caption_rides_the_last_item() -> None:
    """F2-55: «подпись пачки ложится СНИЗУ — цеплять к последнему файлу» —
    common rule for EVERY bot album with text (doctor, lab, DM relays)."""
    bot = AsyncMock()
    bot.send_media_group.return_value = [MagicMock(message_id=i) for i in (1, 2, 3)]
    files = [("f1", "photo"), ("f2", "photo"), ("f3", "photo")]
    await send_named_dm(bot, 77, "сводка", files)
    media = bot.send_media_group.await_args.kwargs["media"]
    assert [m.caption for m in media] == [None, None, "сводка"]
```

Doctor side (beside the existing album tests, reusing their fixtures):

```python
async def test_doctor_album_caption_on_last_document(...) -> None:
    items = tuple(
        DeliveryItem(file_id=f"document_{i}", kind="document",
                     size_bytes=1, gs_uri=None)
        for i in range(3)
    )
    await service._post_album(cfg, 42, items, "🩸 <b>Анализы</b>")
    media = sender.send_media_group.await_args.kwargs["media"]
    assert media[0].caption is None and media[1].caption is None
    assert media[2].caption == "🩸 <b>Анализы</b>"
    assert media[2].parse_mode == "HTML"
```

- [ ] **Step 2: run — expect FAIL** — proven red at Plan time (probe 2026-07-24: the
  live `_send_album` put the caption on media[0]); doctor `_post_album` pins
  `i == 0` at `:1112-1113`.
- [ ] **Step 3: implement** — `_post_album`: caption/parse_mode condition becomes
  `i == len(chunk) - 1`; `dm_files._send_album`: `text if (i == len(files) - 1 and
  caption_fits) else None`; docstrings + the three dry cards re-worded («caption on the
  LAST item — F2-55, live ПРОБА-2»; dm_files locked rule 8 revised per owner F2-55 —
  note the supersession in the docstring).
- [ ] **Step 4:** `grep -rn "caption" tests/libs/telegram/test_dm_files.py tests/apps/doctor/services/ | grep -in "first\|\[0\]"`
  — flip any old first-item caption expectations; enumerate them in the commit body.
- [ ] **Step 5: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 6: commit** — `git commit -m "feat(fix-1): album captions ride the last item everywhere (F2-55)"`

**DoD:** both album builders caption the last item; cards + docstrings agree.
**Risk/rollback:** rendering-only; revert flips the index back.

---

### Task 8: file_id-type discipline — mock validator + kind-safe re-upload (F2-18 + F2-28-доп)

ONE commit: the validator alone turns the suite honestly red (it kills the false-green
that let TWO bugs reach live groups); the delivery fix turns it green again.

**Files:**
- Modify: `tests/mock_server/validators.py` (new `validate_media_kind`,
  `validate_media_group_kinds`)
- Modify: `tests/mock_server/server.py` (`_validate_send:241` — wire the two validators
  for `sendPhoto` / `sendVideo` / `sendDocument` / `sendMediaGroup`)
- Create: `tests/mock_server/tests/test_media_kind_validation.py`
- Modify: `apps/doctor/services/delivery.py` (`_resolve_photo` new, `_deliver_one:248`
  generalized)
- Modify: `apps/doctor/services/board_service.py` (`_post_album:1102` kind-aware media +
  fresh-id record; `_post_single`/`PostedFile` fresh-id record)
- Test: extend `tests/apps/doctor/services/test_delivery_sender.py`
- Run `/mock-sync` at the end (testing.md Mock parity — MANDATORY).

**Interfaces:**
- Mock: a mock-minted file_id carries its kind prefix (`photo_…`, `video_…`,
  `video_note_…`, `document_…` — `methods/media.py` mints them). The validators reject
  a kind-mismatched REUSE with the real wire texts:
  `"Bad Request: can't use file of type Photo as DocumentAsFile"` (album),
  `"Bad Request: can't use file of type Document as Photo"` (sendPhoto), and the mixed
  album with `"Bad Request: document can't be mixed with other media types"` (live
  ПРОБА). Unknown/fixture ids and `attach://` fresh uploads pass — fresh bytes define
  their own type.
- Delivery: `DoctorDeliveryService._resolve_photo(item, tmp_dir) -> DeliveryItem | None`
  (mirror of `_resolve_video:294` — GCS bytes → `kind="document"`, `upload_path` set;
  None → the photo joins a SEPARATE visual album, dispatch never dies — owner:
  «перезалить!» + the mandatory fallback).
- Board: `_post_album` builds `InputMediaPhoto/Video/Document` BY ITEM KIND (chunks are
  homogeneous by construction: all-visual or all-document); every posted file records
  the RESPONSE message's actual file id when it was a fresh upload (clarify 9 — fixes
  the latent D6-video mis-record too).

- [ ] **Step 1: mock validators + wiring.** `validators.py` append:

```python
_FILE_ID_KIND_PREFIXES: Final[tuple[tuple[str, str], ...]] = (
    ("photo_", "photo"),
    ("video_note_", "video_note"),
    ("video_", "video"),
    ("document_", "document"),
)

_AS_LABEL: Final[dict[str, str]] = {
    "photo": "Photo",
    "video": "Video",
    "document": "DocumentAsFile",
}


def _file_id_kind(file_id: str) -> str | None:
    for prefix, kind in _FILE_ID_KIND_PREFIXES:
        if file_id.startswith(prefix):
            return kind
    return None  # fixture/foreign id — kind unknown, not validated


def validate_media_kind(
    method_kind: str, file_id: object
) -> ValidationError | None:
    """F2-18/F2-28 parity: a stored file_id's TYPE IS FROZEN — reusing a
    photo id as a document (or a document id as a photo) 400s on real
    Telegram. Mock-minted ids carry their kind prefix; unknown ids and
    attach:// fresh uploads pass (fresh bytes define their own type)."""
    if not isinstance(file_id, str) or file_id.startswith("attach://"):
        return None
    actual = _file_id_kind(file_id)
    if actual is None or actual == method_kind:
        return None
    return ValidationError(
        error_code=400,
        description=(
            "Bad Request: can't use file of type "
            f"{actual.replace('_', ' ').title().replace(' ', '')} "
            f"as {_AS_LABEL.get(method_kind, method_kind.title())}"
        ),
    )


def validate_media_group_kinds(media: object) -> ValidationError | None:
    """Album rules real Telegram enforces (live-proven): a document album
    may not mix with other types, and each item's file_id type must match
    its InputMedia type."""
    if isinstance(media, str):
        try:
            media = json.loads(media)
        except json.JSONDecodeError:
            return None
    if not isinstance(media, list):
        return None
    types = {
        str(item.get("type", "")) for item in media if isinstance(item, dict)
    }
    if "document" in types and types - {"document"}:
        return ValidationError(
            error_code=400,
            description=(
                "Bad Request: document can't be mixed with other media types"
            ),
        )
    for item in media:
        if not isinstance(item, dict):
            continue
        err = validate_media_kind(str(item.get("type", "")), item.get("media"))
        if err is not None:
            return err
    return None
```

(add `import json` to the validators module.) Wire in `server.py::_validate_send`
(follow the existing per-method dispatch shape at `:241-305`):

```python
        if method == "sendPhoto" and (
            err := validate_media_kind("photo", data.get("photo"))
        ):
            return _bad(err)
        if method == "sendVideo" and (
            err := validate_media_kind("video", data.get("video"))
        ):
            return _bad(err)
        if method == "sendDocument" and (
            err := validate_media_kind("document", data.get("document"))
        ):
            return _bad(err)
        if method == "sendMediaGroup" and (
            err := validate_media_group_kinds(data.get("media"))
        ):
            return _bad(err)
```

(`_bad` = the file's existing error-response constructor — reuse its exact local name.)

- [ ] **Step 2: mock-feature tests** — `tests/mock_server/tests/test_media_kind_validation.py`
  (follow the existing files' harness in that directory):

```python
"""Mock-feature: file_id-kind validation (F2-18/F2-28 false-green killer).

The real API froze a file_id's type; the mock now mirrors the three
live-proven 400s so a kind-mismatched reuse can never pass tests again."""


def test_photo_id_in_document_album_is_rejected() -> None:
    media = [
        {"type": "document", "media": "document_1"},
        {"type": "document", "media": "photo_2"},
    ]
    err = validate_media_group_kinds(media)
    assert err is not None
    assert "can't use file of type Photo as DocumentAsFile" in err.description


def test_document_mixed_with_photo_album_is_rejected() -> None:
    media = [
        {"type": "document", "media": "document_1"},
        {"type": "photo", "media": "photo_2"},
    ]
    err = validate_media_group_kinds(media)
    assert err is not None
    assert "document can't be mixed" in err.description


def test_fixture_ids_and_fresh_uploads_pass() -> None:
    media = [
        {"type": "document", "media": "acc-fill-1"},
        {"type": "document", "media": "attach://file0"},
    ]
    assert validate_media_group_kinds(media) is None


def test_send_photo_with_document_id_is_rejected() -> None:
    err = validate_media_kind("photo", "document_9")
    assert err is not None
    assert "can't use file of type Document as Photo" in err.description
```

Plus ONE through-the-Bot test in the same file (aiogram translates the 400 —
follow the directory's existing MockBot pattern): send a document album containing a
`photo_…` id and assert `TelegramBadRequest` with the album text.

- [ ] **Step 3: run mock tests green, then the FULL suite and RECORD the reds** —
  `pytest tests/` → the previously false-green doctor delivery/dispatch tests that push
  photo-kind items into document albums now fail with the album 400 — that IS the F2-18
  red state (list every newly-red test in the task notes; expected zone:
  `tests/apps/doctor/`). DO NOT COMMIT YET.
  **AMENDED at Execute 2026-07-24 — the prediction did NOT hold: the validator reddened
  ZERO tests** (`pytest tests/` stayed green at 7675 passed). No existing test ever drove
  a photo-kind id into a document album through the mock — the live bug was reachable
  only in production, which is exactly WHY it shipped. Consequence: the fused-commit
  rationale ("a split would commit a red suite") does not actually apply here; the task
  still ships as one commit because validator + fix are one idea. The RED that proves
  the fix is the Step-4/6 unit set (3 delivery + 2 board tests), all verified red first.
- [ ] **Step 4: delivery failing unit tests** (extend `test_delivery_sender.py`):

```python
async def test_photo_in_document_pack_is_reuploaded_from_gcs(...) -> None:
    """F2-18 owner: «ПЕРЕЗАЛИТЬ!» — a photo blank entering a documents pack
    rides as a fresh document upload (full quality, one pack)."""
    items = (
        DeliveryItem(file_id="photo_1", kind="photo", size_bytes=10,
                     gs_uri="gs://b/p1"),
        DeliveryItem(file_id="document_2", kind="document", size_bytes=10,
                     gs_uri="gs://b/p2"),
    )
    msg = DeliveryMessage(items=items, caption="кровь")
    posted = await service._deliver_one(cfg, case_id=1, thread_id=7, msg=msg)
    blob.download.assert_awaited()  # the photo's bytes were fetched
    sent_items = board.post_to_topic.await_args.kwargs["items"]
    assert all(it.kind == "document" for it in sent_items)
    assert any(it.upload_path for it in sent_items)


async def test_photo_without_gcs_bytes_goes_as_separate_photo_album(...) -> None:
    """gs_uri NULL (backfill window) → separate photo album, dispatch NEVER
    dies (owner's mandatory fallback)."""
    items = (
        DeliveryItem(file_id="photo_1", kind="photo", size_bytes=10, gs_uri=None),
        DeliveryItem(file_id="document_2", kind="document", size_bytes=10,
                     gs_uri="gs://b/p2"),
    )
    msg = DeliveryMessage(items=items, caption="кровь")
    await service._deliver_one(cfg, case_id=1, thread_id=7, msg=msg)
    calls = board.post_to_topic.await_args_list
    assert len(calls) == 2  # document pack + the photo leftover album
    leftover_items = calls[1].kwargs["items"]
    assert [it.kind for it in leftover_items] == ["photo"]


async def test_all_photo_pack_stays_a_native_photo_album(...) -> None:
    """An all-visual pack (anketa sheets) is Telegram-legal as-is — no
    re-upload, no document album."""
    items = tuple(
        DeliveryItem(file_id=f"photo_{i}", kind="photo", size_bytes=1,
                     gs_uri=f"gs://b/{i}")
        for i in range(3)
    )
    msg = DeliveryMessage(items=items, caption="анкета")
    await service._deliver_one(cfg, case_id=1, thread_id=7, msg=msg)
    blob.download.assert_not_awaited()
    sent_items = board.post_to_topic.await_args.kwargs["items"]
    assert all(it.kind == "photo" for it in sent_items)
```

Board fresh-id test (beside the doctor album tests):

```python
async def test_fresh_upload_records_the_response_file_id(...) -> None:
    """Clarify 9: a fresh-bytes upload gets a NEW id of the NEW type — the
    snapshot must record THAT id, or the next rebuild re-sends a photo id
    as a document and dies (the F2-28-доп-2 mechanism)."""
    item = DeliveryItem(file_id="photo_1", kind="document", size_bytes=1,
                        gs_uri="gs://b/1", upload_path="/tmp/x")
    reply = MagicMock(message_id=9)
    reply.document = MagicMock(file_id="document_fresh")
    reply.photo = None
    sender.send_media_group.return_value = [reply, reply]
    posted = await service._post_album(cfg, 7, (item, item), "")
    assert all(p.file_id == "document_fresh" for p in posted)
```

- [ ] **Step 5: implement delivery.** `_resolve_photo` (mirror `_resolve_video`, no size
  cap — blanks are small; keep the same narrow download catch):

```python
    async def _resolve_photo(
        self, item: DeliveryItem, tmp_dir: Path
    ) -> DeliveryItem | None:
        """F2-18: a PHOTO file_id cannot ride inside a documents album — the
        blank's bytes come fresh from GCS and ride as a document (full
        quality, one pack — owner: «перезалить!»). None → the caller posts
        the photo in a SEPARATE visual album; dispatch never dies."""
        if item.gs_uri is None:
            logger.warning(
                "doctor_delivery_photo_fallback",
                file_id=item.file_id,
                reason="no_gs",
            )
            return None
        dest = tmp_dir / item.file_id
        try:
            await self._blob.download(item.gs_uri, dest)
        except (OSError, GoogleAPIError, GoogleAuthError):
            logger.warning(
                "doctor_delivery_photo_fallback",
                file_id=item.file_id,
                reason="download_failed",
            )
            return None
        return DeliveryItem(
            file_id=item.file_id,
            kind="document",
            size_bytes=item.size_bytes,
            gs_uri=item.gs_uri,
            upload_path=str(dest),
        )
```

`_deliver_one` — full replacement:

```python
    async def _deliver_one(
        self,
        cfg: DoctorGroupConfig,
        case_id: int,
        thread_id: int,
        msg: DeliveryMessage,
    ) -> list[PostedFile]:
        items = msg.items
        has_document = any(it.kind == "document" for it in items)
        if len(items) < 2 or not has_document:
            # Single files and all-visual packs are Telegram-legal as-is.
            return await self._board.post_to_topic(
                cfg=cfg, case_id=case_id, thread_id=thread_id,
                items=items, caption=msg.caption,
            )
        # A documents pack: every non-document rides as a fresh upload
        # (F2-18 / D6); unresolvable photos go as a separate visual album.
        posted: list[PostedFile] = []
        leftovers: list[DeliveryItem] = []
        with tempfile.TemporaryDirectory() as tmp:
            album: list[DeliveryItem] = []
            for item in items:
                if item.kind == "document":
                    album.append(item)
                    continue
                if item.kind == "video":
                    resolved = await self._resolve_video(item, Path(tmp))
                    if resolved is not None:
                        album.append(resolved)
                    else:
                        posted.extend(  # D6 fallback: the video alone, first
                            await self._board.post_to_topic(
                                cfg=cfg, case_id=case_id, thread_id=thread_id,
                                items=(item,), caption="",
                            )
                        )
                    continue
                resolved = await self._resolve_photo(item, Path(tmp))
                if resolved is not None:
                    album.append(resolved)
                else:
                    leftovers.append(item)
            posted.extend(
                await self._board.post_to_topic(
                    cfg=cfg, case_id=case_id, thread_id=thread_id,
                    items=tuple(album), caption=msg.caption,
                )
            )
            if leftovers:
                posted.extend(
                    await self._board.post_to_topic(
                        cfg=cfg, case_id=case_id, thread_id=thread_id,
                        items=tuple(leftovers), caption="",
                    )
                )
        return posted
```

- [ ] **Step 6: implement board.** `_post_album` — kind-aware media + fresh-id record
  (caption stays on the LAST item from T7):

```python
    async def _post_album(
        self,
        cfg: DoctorGroupConfig,
        thread_id: int,
        chunk: tuple[DeliveryItem, ...],
        caption: str,
    ) -> list[PostedFile]:
        last = len(chunk) - 1
        media = [
            _album_media(it, caption if (caption and i == last) else None)
            for i, it in enumerate(chunk)
        ]
        msgs = await self._sender.send_media_group(
            cfg.tg_group_id, media, message_thread_id=thread_id
        )
        return [
            PostedFile(
                file_id=_posted_file_id(it, m),
                kind=it.kind,
                caption=caption if i == last else "",
                message_id=m.message_id,
            )
            for i, (it, m) in enumerate(zip(chunk, msgs, strict=True))
        ]
```

Module-level helpers (beside `_reply_to`):

```python
def _album_media(it: DeliveryItem, caption: str | None) -> MediaUnion:
    """One album entry BY ITEM KIND (F2-18 — a photo id must never enter an
    InputMediaDocument). Chunks are homogeneous by construction: the
    delivery layer resolves every non-document out of a documents pack."""
    src = FSInputFile(it.upload_path) if it.upload_path else it.file_id
    parse = "HTML" if caption else None
    if it.kind == "photo":
        return InputMediaPhoto(media=src, caption=caption, parse_mode=parse)
    if it.kind == "video":
        return InputMediaVideo(media=src, caption=caption, parse_mode=parse)
    return InputMediaDocument(media=src, caption=caption, parse_mode=parse)


def _posted_file_id(it: DeliveryItem, m: Message) -> str:
    """Clarify 9: a fresh-bytes upload minted a NEW id of the NEW type —
    record THAT id, or a later re-send dies on the frozen original type
    (the F2-28-доп-2 crash mechanism)."""
    if it.upload_path is None:
        return it.file_id
    if m.document is not None:
        return m.document.file_id
    if m.photo:
        return m.photo[-1].file_id
    if m.video is not None:
        return m.video.file_id
    return it.file_id
```

(`_post_single` passes through `_posted_file_id(item, msg)` too; imports:
`InputMediaPhoto`, `InputMediaVideo`, `MediaUnion` join the existing aiogram imports.)

- [ ] **Step 7: run — expect PASS** — the Step-3 red list green again + new tests green:
  `pytest tests/apps/doctor/ tests/mock_server/ -v`, then FULL `pytest tests/`.
- [ ] **Step 8: run `/mock-sync`** — must report no gaps for the touched methods.
- [ ] **Step 9: commit** — `git commit -m "feat(fix-1): file_id-kind discipline — mock validator + kind-safe re-upload (F2-18, F2-28)"`

**DoD:** the mock rejects kind-mismatched media with the three real wire texts; a
photo+PDF clean pack dispatches as ONE documents pack (photo re-uploaded); gs_uri NULL
degrades to a separate photo album; fresh uploads record their response ids; suite
green END-TO-END in one commit. **Risk/rollback:** delivery change is confined to
`_deliver_one`/`_post_album`; revert restores both; the validator can be reverted
independently (it only ever REJECTS what real Telegram rejects).

---

### Task 9: Passport intake normalization — any transport, photo semantics (F2-28 intake)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
  (file stash `:312-313` area — add `last_file_kind`; `ToolContext(` at `:358` — pass
  `file_kind`)
- Modify: `apps/potential/mcp_producer_tools.py` (`_run_link_by_passport:617` — new
  `_reupload_document_as_photo` helper + call)
- Test: extend the producer-tools tests (locate: `grep -rln "_run_link_by_passport" tests/`)

**Interfaces:**
- Producer FSM stash: `last_file_kind: "photo" | "document"` written beside
  `last_file_id`; `ToolContext.file_kind` now set on the producer surface.
- `_reupload_document_as_photo(ctx: ToolContext, *, mime: str | None,
  log_extra: dict[str, object]) -> str | None` — returns the fresh PHOTO file_id, or
  None (non-image mime / Telegram refusal → keep the document id, WARNING). Events:
  `passport_photo_normalized` (INFO), `passport_photo_normalize_failed` (WARNING).

- [ ] **Step 1: failing tests** (in the producer-tools test file, reusing its ctx/DI
  fakes):

```python
async def test_document_passport_is_reuploaded_as_photo(...) -> None:
    """F2-28 owner verbatim: «бот обязан принять паспорт в любом виде —
    фоткой, файлом, как угодно — и дальше сам разобраться»."""
    ctx = make_ctx(file_id="document_9", file_kind="document")
    ctx.bot.get_file.return_value = MagicMock(file_path="p")
    sent = MagicMock(message_id=5)
    sent.photo = [MagicMock(file_id="photo_fresh")]
    ctx.bot.send_photo.return_value = sent
    files_repo.by_telegram_file_id.return_value = MagicMock(
        id=3, mime="image/png"
    )
    await _run_link_by_passport(_valid_args(), ctx)
    saved = apply_service.apply.await_args.kwargs
    assert saved["telegram_file_id"] == "photo_fresh"
    ctx.bot.delete_message.assert_awaited()  # the flash is removed


async def test_non_image_document_keeps_its_id_with_warning(...) -> None:
    ctx = make_ctx(file_id="document_9", file_kind="document")
    files_repo.by_telegram_file_id.return_value = MagicMock(
        id=3, mime="application/pdf"
    )
    with capture_logs() as logs:
        await _run_link_by_passport(_valid_args(), ctx)
    assert apply_service.apply.await_args.kwargs["telegram_file_id"] == "document_9"
    assert any(
        e["event"] == "passport_photo_normalize_failed" for e in logs
    )


async def test_reupload_refusal_degrades_to_the_original_id(...) -> None:
    """A Telegram refusal must never block the save (degrade, log)."""
    ctx = make_ctx(file_id="document_9", file_kind="document")
    files_repo.by_telegram_file_id.return_value = MagicMock(id=3, mime="image/jpeg")
    ctx.bot.send_photo.side_effect = TelegramBadRequest(
        method=SendMessage(chat_id=1, text="x"), message="PHOTO_INVALID_DIMENSIONS"
    )
    await _run_link_by_passport(_valid_args(), ctx)
    assert apply_service.apply.await_args.kwargs["telegram_file_id"] == "document_9"


async def test_photo_passport_is_untouched(...) -> None:
    ctx = make_ctx(file_id="photo_1", file_kind="photo")
    await _run_link_by_passport(_valid_args(), ctx)
    ctx.bot.send_photo.assert_not_awaited()
```

Producer stash drift (beside the producer-dialog handler tests):

```python
def test_producer_stashes_the_transport_kind() -> None:
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/"
        "producer_dialog.py"
    ).read_text(encoding="utf-8")
    assert "last_file_kind" in src, (
        "producer no longer stashes the transport kind — passport "
        "normalization (F2-28) cannot see documents"
    )
    assert "file_kind=" in src  # threaded into ToolContext
```

- [ ] **Step 2: run — expect FAIL** — the live tool passes `ctx.file_id` straight into
  `apply` (`mcp_producer_tools.py:680`), never re-uploads.
- [ ] **Step 3: implement.** Producer: `await state.update_data(last_file_id=file_id,
  last_file_kind=kind)`; at the ToolContext build read
  `kind = data.get("last_file_kind")` and pass
  `file_kind=str(kind) if kind else None`. Tool helper:

```python
async def _reupload_document_as_photo(
    ctx: ToolContext, *, mime: str | None, log_extra: dict[str, object]
) -> str | None:
    """F2-28 owner rule: a passport sent as an uncompressed DOCUMENT is
    re-uploaded as a PHOTO at save — every downstream post keeps photo
    semantics; the manager never cares which checkbox she used. Bytes come
    fresh from Telegram; the flash message is deleted at once. Non-image
    mime (a rare PDF scan) → None: keep the document id, degrade loudly."""
    if mime is not None and not mime.startswith("image/"):
        logger.warning(
            "passport_photo_normalize_failed", reason="non_image_mime", **log_extra
        )
        return None
    try:
        assert ctx.file_id is not None
        file = await ctx.bot.get_file(ctx.file_id)
        buf = BytesIO()
        await ctx.bot.download(file, destination=buf)
        sent = await ctx.bot.send_photo(
            chat_id=ctx.telegram_id,
            photo=BufferedInputFile(buf.getvalue(), filename="passport.jpg"),
            disable_notification=True,
        )
        photo_id = str(sent.photo[-1].file_id)
        with contextlib.suppress(TelegramBadRequest):
            await ctx.bot.delete_message(ctx.telegram_id, sent.message_id)
    except (TelegramBadRequest, TelegramNetworkError) as e:
        logger.warning(
            "passport_photo_normalize_failed", reason=str(e), **log_extra
        )
        return None
    logger.info("passport_photo_normalized", photo_id=photo_id, **log_extra)
    return photo_id
```

Call site in `_run_link_by_passport` (right after the `file_row` fetch, before `apply`):

```python
        passport_file_id = ctx.file_id
        if ctx.file_kind == "document":
            normalized = await _reupload_document_as_photo(
                ctx,
                mime=file_row.mime if file_row is not None else None,
                log_extra={
                    "manager_id": ctx.telegram_id,
                    "contact_id": contact_id,
                },
            )
            passport_file_id = normalized or ctx.file_id
```

and `apply(..., telegram_file_id=passport_file_id, ...)`. Imports: `BytesIO`,
`BufferedInputFile`, `TelegramBadRequest`, `TelegramNetworkError`, `contextlib`.

- [ ] **Step 4: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): passport intake normalizes documents to photo semantics (F2-28)"`

**DoD:** a document-transport image passport saves a photo-typed id (flash deleted);
PDFs and refusals degrade with a WARNING and never block the save; photo passports
untouched. **Risk/rollback:** the helper is opt-in on `file_kind == "document"`;
revert restores pass-through.

---

### Task 10: Idempotent dispatch surface — post once, resume the rest (F2-27, doctor)

**Files:**
- Modify: `apps/doctor/models/snapshot.py` (`PendingSurface` new; `DoctorCaseSnapshot.
  pending_surfaces`; `CaseRound.rebuilt_in_thread`; `DoctorCaseSnapshot.rebuild_pending`
  — Task 11 uses the last two)
- Modify: `apps/doctor/services/board_service.py` (`open_case_surface:202`,
  `record_round:1203`)
- Test: create `tests/apps/doctor/services/test_board_service_idempotent.py`

**Interfaces:**
- `PendingSurface` (pydantic, frozen): `thread_id: int | None = None`,
  `topic_card_mid: int | None = None`, `board_mid: int | None = None`.
- `DoctorCaseSnapshot.pending_surfaces: dict[str, PendingSurface]` (key `str(send_id)`;
  additive default `{}` — old snapshots parse, database.md §20).
- `open_case_surface` consults + fills the pending entry as each step posts; a retry
  re-posts ONLY the missing steps; `set_topic_thread` moves to IMMEDIATELY after
  `ensure_personal_topic` (bind BEFORE heavy posting — owner: «помнить, что уже
  посчено»); `record_round` pops the entry in the same snapshot mutate.
- Event: `doctor_surface_resumed` (INFO, fields `case_id`, `send_id`, `step`).

- [ ] **Step 1: failing tests** — build a tiny in-memory repo fake (snapshot held in a
  variable; `apply_to_snapshot` applies the fn; `read_snapshot` returns it;
  `set_topic_thread` records calls) — follow the mock style of
  `tests/apps/doctor/services/test_board_service.py`:

```python
async def test_retry_after_board_card_failure_reposts_only_the_board(...) -> None:
    """The 2000-message night (F2-27): anchor+pin posted, board card died →
    the retry must NOT re-post the anchor."""
    sender.send_message.return_value = MagicMock(message_id=201)  # anchor arm
    post_card_photo_mock.side_effect = [TelegramNetworkError(...), MagicMock(message_id=301)]
    with pytest.raises(TelegramNetworkError):
        await service.open_case_surface(case=case, cfg=cfg, cs=cs,
                                        girl_name="A", manager="M")
    anchors_after_first = pin_calls_count()
    surface = await service.open_case_surface(case=case, cfg=cfg, cs=cs,
                                              girl_name="A", manager="M")
    assert pin_calls_count() == anchors_after_first  # anchor NOT re-posted
    assert surface.board_mid == 301


async def test_topic_is_bound_before_any_posting(...) -> None:
    """F2-27 third example: the orphan topic — binding precedes heavy
    posting, so a mid-crash never strands a case-less thread."""
    calls: list[str] = []
    repo.set_topic_thread.side_effect = lambda *a, **k: calls.append("bind")
    post_card_photo_mock.side_effect = lambda *a, **k: calls.append("post")
    ...
    await service.open_case_surface(...)
    assert calls.index("bind") < calls.index("post")


async def test_record_round_clears_the_pending_entry(...) -> None:
    await service.open_case_surface(...)
    await service.record_round(case.id, send_id=cs.send_id, round_no=1,
                               board_mid=301, topic_mid=201, posted=[])
    assert str(cs.send_id) not in held_snapshot.pending_surfaces
```

(The plan shows assertion INTENT with exact expected values; the executor adapts the
fixture plumbing to the file's existing fakes — the three assertions are the contract.)

- [ ] **Step 2: run — expect FAIL** — `PendingSurface` ImportError first; the behaviour
  reds follow (live code re-posts the anchor on every retry — the ledger's 192 anchors /
  576 board cards night).
- [ ] **Step 3: implement.** `snapshot.py` additions:

```python
class PendingSurface(BaseModel):
    """fix-1 F2-27: surface steps already POSTED for a send whose round is
    not yet recorded — the resume memory a retried dispatch consults, so an
    anchor or board card is never posted twice (the 2000-message night)."""

    model_config = ConfigDict(frozen=True)

    thread_id: int | None = None
    topic_card_mid: int | None = None
    board_mid: int | None = None
```

`DoctorCaseSnapshot` gains `pending_surfaces: dict[str, PendingSurface] =
Field(default_factory=dict)`, `rebuild_pending: bool = False`; `CaseRound` gains
`rebuilt_in_thread: int | None = None` (match the file's existing pydantic idiom).

`open_case_surface` — after the existing round short-circuit and header upgrade:

```python
        pending = snapshot.pending_surfaces.get(str(cs.send_id), PendingSurface())
        ...
        thread_id = await self._topics.ensure_personal_topic(...)
        # F2-27: bind BEFORE heavy posting — a mid-crash never strands an
        # orphan topic (the third live example).
        await self._case_repo.set_topic_thread(case.id, thread_id, created_by=0)
        <retitle block unchanged>
        if pending.topic_card_mid is not None and pending.thread_id == thread_id:
            topic_card_mid = pending.topic_card_mid
            logger.info("doctor_surface_resumed", case_id=case.id,
                        send_id=cs.send_id, step="anchor")
        else:
            topic_card_mid = await self._post_anchor(...)
            pending = pending.model_copy(
                update={"thread_id": thread_id, "topic_card_mid": topic_card_mid}
            )
            await self._remember_pending(case.id, cs.send_id, pending)
        if pending.board_mid is not None:
            board_mid = pending.board_mid
            logger.info("doctor_surface_resumed", case_id=case.id,
                        send_id=cs.send_id, step="board")
        else:
            board_mid = await self._post_board_card(...)
            pending = pending.model_copy(update={"board_mid": board_mid})
            await self._remember_pending(case.id, cs.send_id, pending)
        return CaseSurface(board_mid=board_mid, thread_id=thread_id,
                           topic_card_mid=topic_card_mid)
```

with the helper:

```python
    async def _remember_pending(
        self, case_id: int, send_id: int, pending: PendingSurface
    ) -> None:
        """Persist the just-posted surface step (F2-27 resume memory)."""

        def mutate(s: DoctorCaseSnapshot) -> DoctorCaseSnapshot:
            merged = {**s.pending_surfaces, str(send_id): pending}
            return s.model_copy(update={"pending_surfaces": merged})

        await self._case_repo.apply_to_snapshot(case_id, mutate)
```

`record_round`'s `mutate` also drops the entry:

```python
            cleared = {
                k: v for k, v in snap.pending_surfaces.items() if k != str(send_id)
            }
            return snap.model_copy(
                update={"rounds": rounds, "pending_surfaces": cleared,
                        "pinned_message_ids": [*snap.pinned_message_ids, topic_mid]}
            )
```

(the original `set_topic_thread` at `:310` is REMOVED — it moved up.)

- [ ] **Step 4: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): dispatch surface resume memory — post once, retry only the gap (F2-27)"`

**DoD:** a dispatch retry after a files failure re-posts ZERO anchors/boards (the two
resume assertions), binding precedes posting, a completed round clears its memory.
**Risk/rollback:** additive snapshot fields; revert restores the old order (old
snapshots unaffected — fields default).

---

### Task 11: Resumable topic rebuild — bind first, skip re-posted rounds (F2-27 third example)

**Files:**
- Modify: `apps/doctor/services/board_service.py` (`ensure_topic:517`,
  `_rebuild_rounds:570`)
- Test: create `tests/apps/doctor/services/test_board_service_rebuild_resume.py`

**Interfaces:**
- `ensure_topic`: touch-path requires `case.topic_thread_id == thread_id AND not
  snapshot.rebuild_pending`; the rebuild path sets `rebuild_pending=True` + binds
  (`set_topic_thread`) BEFORE `_rebuild_rounds`, clears the flag after `_heal_verdict`.
- `_rebuild_rounds`: a round with `rebuilt_in_thread == thread_id` is SKIPPED (its fresh
  `topic_card_message_id` reused for the reply chain); each fully re-posted round is
  stamped `rebuilt_in_thread=thread_id` + its fresh anchor mid persisted BEFORE the next
  round starts. Event: `doctor_topic_rebuild_resumed` (INFO, `case_id`, `round_no`).

- [ ] **Step 1: failing tests** (same fake-repo harness as Task 10):

```python
async def test_rebuild_binds_the_thread_before_posting(...) -> None:
    """A verdict written into a half-rebuilt topic must route to its case —
    the live orphan cost a doctor's verdict typed into the void."""
    calls: list[str] = []
    repo.set_topic_thread.side_effect = lambda *a, **k: calls.append("bind")
    post_anchor_mock.side_effect = lambda *a, **k: calls.append("post")
    await service.ensure_topic(case_id, operator_id=0)
    assert calls.index("bind") < calls.index("post")


async def test_rebuild_resume_skips_reposted_rounds(...) -> None:
    """Crash after round 1 of 2 → the retry re-posts ONLY round 2."""
    # first run: round-2 files raise
    resend_mock.side_effect = [201, TelegramNetworkError(...)]
    with pytest.raises(TelegramNetworkError):
        await service.ensure_topic(case_id, operator_id=0)
    anchors_first = anchor_post_count()
    resend_mock.side_effect = None
    resend_mock.return_value = 202
    await service.ensure_topic(case_id, operator_id=0)
    # round 1's anchor was NOT posted again:
    assert anchor_post_count() == anchors_first + 1  # only round 2's anchor
    assert held_snapshot.rebuild_pending is False


async def test_clean_topic_touch_path_unchanged(...) -> None:
    """A live, fully-rebuilt topic keeps the cheap touch behaviour."""
    await service.ensure_topic(case_id, operator_id=0)  # completes
    posts_before = anchor_post_count()
    await service.ensure_topic(case_id, operator_id=0)
    assert anchor_post_count() == posts_before  # touch, no re-posting
```

- [ ] **Step 2: run — expect FAIL** — live `ensure_topic` binds at `:564` AFTER
  `_rebuild_rounds:555` (source-anchored red; the bind-order test fails against it),
  and every rebuild walks ALL rounds unconditionally.
- [ ] **Step 3: implement** `ensure_topic` (replacing `:549-568`):

```python
        if case.topic_thread_id == thread_id and not snapshot.rebuild_pending:
            await self._case_repo.touch_activity(case_id)
            logger.info(
                "doctor_topic_opened_completed", case_id=case_id, action="touch"
            )
            return thread_id
        # F2-27: mark + bind BEFORE heavy posting — a mid-crash leaves a
        # case-linked topic (no orphan) and a resumable rebuild.
        await self._case_repo.apply_to_snapshot(
            case_id, lambda s: s.model_copy(update={"rebuild_pending": True})
        )
        await self._case_repo.set_topic_thread(
            case_id, thread_id, created_by=operator_id
        )
        snapshot = await self._case_repo.read_snapshot(case_id)
        await self._rebuild_rounds(case_id, cfg, thread_id, header, snapshot)
        fresh = await self._case_repo.read_snapshot(case_id)
        await self._heal_verdict(
            case_id=case_id, cfg=cfg, thread_id=thread_id, header=header,
            latest=latest_round(fresh),
        )
        await self._case_repo.apply_to_snapshot(
            case_id, lambda s: s.model_copy(update={"rebuild_pending": False})
        )
        logger.info("doctor_topic_opened_completed", case_id=case_id, action="rebuild")
        return thread_id
```

`_rebuild_rounds` loop — before posting a round:

```python
        for rnd in snapshot.rounds:
            if rnd.rebuilt_in_thread == thread_id:
                logger.info(
                    "doctor_topic_rebuild_resumed", case_id=case_id, round_no=rnd.no
                )
                prev_topic_mid = rnd.topic_card_message_id
                cv = verdicts.get(rnd.no)
                prev_tail = cv.tail if cv is not None else ""
                continue
            <existing posting body unchanged>
            # Stamp AFTER the round's posts — the resume skips exactly the
            # fully re-posted rounds; the fresh anchor id joins the snapshot.
            def _stamp(
                s: DoctorCaseSnapshot, no: int = rnd.no, mid: int = topic_mid
            ) -> DoctorCaseSnapshot:
                rounds = [
                    r.model_copy(
                        update={
                            "rebuilt_in_thread": thread_id,
                            "topic_card_message_id": mid,
                        }
                    )
                    if r.no == no
                    else r
                    for r in s.rounds
                ]
                return s.model_copy(update={"rounds": rounds})

            await self._case_repo.apply_to_snapshot(case_id, _stamp)
```

- [ ] **Step 4: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): topic rebuild binds first and resumes per round (F2-27)"`

**DoD:** bind precedes posting; a crash mid-rebuild resumes at the failed round;
completed topics keep the cheap touch path. **Risk/rollback:** additive stamps;
revert restores the late bind (old snapshots parse either way).

---

### Task 12: Lab `create_send` surface resume (F2-27/F2-28 lab half)

**Files:**
- Modify: `apps/lab/services/send_service.py` (`create_send:112` split;
  new `ensure_send_surface`)
- Test: create `tests/apps/lab/services/test_send_service_resume.py` (fixtures from
  `tests/apps/lab/services/test_send_service.py`)

**Interfaces:**
- `SendService.ensure_send_surface(send_id: int, *, resumed: bool = True) -> None` —
  posts ONLY the missing surface half: board card when `send.board_message_id is None`
  (then `set_board_message_id`), eager topic when `send.topic_thread_id is None`
  (existing `_maybe_eager_topic`, which already degrades). Safe to call any number of
  times; the fix-3 background sender (F2-29) becomes its second caller.
- `create_send` keeps its exact signature + events; its posting half now calls
  `ensure_send_surface(send_id, resumed=False)`.
- Event: `lab_send_surface_posted` (INFO, fields `send_id`, `resumed`).

- [ ] **Step 1: failing tests:**

```python
async def test_half_send_is_resumable(...) -> None:
    """F2-28 live shape: board-card crash after the DB commit left
    «пол-отправки»; ensure_send_surface fills ONLY the gap."""
    post_card_photo_mock.side_effect = TelegramBadRequest(
        method=SendMessage(chat_id=1, text="x"),
        message="can't use file of type Document as Photo",
    )
    with pytest.raises(TelegramBadRequest):
        await service.create_send(lab_id=1, program=LabProgram.SURROGATE,
                                  passport_file_id="photo_1")
    send_id = repo_created_send_id()
    assert repo_board_message_id(send_id) is None  # the half-send
    post_card_photo_mock.side_effect = None
    post_card_photo_mock.return_value = MagicMock(message_id=44)
    await service.ensure_send_surface(send_id)
    assert repo_board_message_id(send_id) == 44


async def test_ensure_is_idempotent(...) -> None:
    await service.create_send(...)          # happy path posts everything
    posts = post_card_photo_mock.await_count
    await service.ensure_send_surface(send_id)
    assert post_card_photo_mock.await_count == posts  # nothing re-posted
```

- [ ] **Step 2: run — expect FAIL** — `ensure_send_surface` does not exist
  (AttributeError — trivially red).
- [ ] **Step 3: implement:**

```python
    async def ensure_send_surface(
        self, send_id: int, *, resumed: bool = True
    ) -> None:
        """fix-1 F2-27/F2-28: (re)post the send's surface half — each step
        consults persisted state and fills ONLY the gap, so any retry (the
        fix-3 F2-29 background sender is the coming caller) never duplicates
        a board card or a topic."""
        send = await self._repo.get(send_id)
        assert send is not None
        cfg = self._registry.get(send.lab_id)
        if cfg is None:
            raise LabNotLoadedError(f"lab {send.lab_id} not in the boot registry")
        snapshot = await self._repo.read_snapshot(send_id)
        manager = await self._repo.manager_pseudonym(send_id)
        force_uz()
        if send.board_message_id is None:
            msg = await post_card_photo(
                self._sender,
                group_id=cfg.group_id,
                thread_id=GENERAL_THREAD_ID,
                photo=send.passport_file_id,
                send=send,
                snapshot=snapshot,
                place="board",
                expanded=False,
                jump_url=None,
                manager=manager,
            )
            await self._repo.set_board_message_id(send_id, msg.message_id)
            logger.info(
                "lab_send_surface_posted", send_id=send_id, resumed=resumed
            )
            send = await self._repo.get(send_id)
            assert send is not None
        if send.topic_thread_id is None:
            await self._maybe_eager_topic(
                send, cfg, snapshot, manager,
                board_message_id=send.board_message_id or 0,
            )
```

`create_send` keeps steps 1–3 (row + snapshot + `lab_send_created_started`), then:

```python
            await self.ensure_send_surface(send_id, resumed=False)
            logger.info("lab_send_created_completed", send_id=send_id)
            return send_id
```

(the inline `post_card_photo` + `set_board_message_id` + `_maybe_eager_topic` block is
REPLACED by the call; behaviour on the happy path is byte-equivalent.)

- [ ] **Step 4: run — expect PASS** — new file + `pytest tests/apps/lab/ -v`, then
  `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): lab send surface is resumable (F2-27/F2-28)"`

**DoD:** a board-card crash leaves a half-send that ONE `ensure_send_surface` call
completes; repeat calls post nothing. **Risk/rollback:** extraction + call — revert
inlines the block back.

---

### Task 13: The idempotency invariant line in `architecture.md` (rules-gate)

**Files:**
- Modify: `.claude/rules/architecture.md` (ONE bullet appended)

**Steps:**
- [ ] **Step 1:** verify the guard tests are green:
  `pytest tests/apps/doctor/services/test_board_service_idempotent.py tests/apps/doctor/services/test_board_service_rebuild_resume.py tests/apps/lab/services/test_send_service_resume.py -v` → all PASS.
- [ ] **Step 2:** append the line (verbatim — R1):

```markdown
- **Idempotent multi-step posting** — every multi-step Telegram posting flow persists each surface step's message ids AS IT POSTS and, on retry, re-sends ONLY the not-yet-posted part; created topics are bound to their entity BEFORE heavy posting. A retry must never duplicate an already-posted surface (guards: `tests/apps/doctor/services/test_board_service_idempotent.py`, `tests/apps/doctor/services/test_board_service_rebuild_resume.py`, `tests/apps/lab/services/test_send_service_resume.py`).
```

- [ ] **Step 3:** selfheal journal row for the rules edit (the rules-gate contract:
  promise-adding edit carries green guards + journal + own commit):
  `psql -d selfheal` — insert per the journal procedure in `.claude/rules/selfheal.md`
  / `harden-skill`; reference the three guard tests as the RED→GREEN evidence.
- [ ] **Step 4:** OWN commit — `git add .claude/rules/architecture.md && git commit -m "rules(fix-1): idempotent multi-step posting invariant (F2-27, rules-gate: guards green)"`.
  If the rules-gate hook blocks (doors state), STOP — surface a 🔴 owner-click in the
  session report; never bypass.

**DoD:** the invariant line exists with its three named green guards; own commit.
**Risk/rollback:** `git revert` of the one-line commit.

---

### Task 14: One page per stuck row — the dispatch sweep 0→1 (F2-01)

**Files:**
- Modify: `apps/potential/services/doctor_dispatch.py` (`run_sweep_once:296`,
  `_sweep_forwards:334`, `_dispatch_one_locked:207`, `_forward_locked:389`)
- Test: create `tests/apps/potential/services/test_doctor_dispatch_paging.py`

**Interfaces:**
- The APP-scoped service (provider `apps/potential/providers/doctor_dispatch.py:19` —
  one instance for the process) gains `_row_pages: dict[tuple[int, int], str]` and
  `_forward_pages: dict[int, str]` + ONE helper:

```python
    def _page_row(
        self,
        pages: dict,
        key: object,
        event: str,
        *,
        reason: str,
        exc: bool = False,
        **fields: object,
    ) -> None:
        """F2-01 owner rule «а»: ONE page per stuck row — ERROR (page) on the
        0→1 transition or a CHANGED reason, INFO on every repeat (the
        conductor's `_log_runner_crash` precedent, topic_turns.py:505-519).
        Event names are analytics keys — unchanged; only the level policy is."""
        if pages.get(key) == reason:
            logger.info(event, reason=reason, exc_info=exc or None, **fields)
            return
        pages[key] = reason
        if exc:
            logger.exception(event, reason=reason, **fields)
        else:
            logger.error(event, reason=reason, **fields)
```

- Routing: `_dispatch_one_locked`'s three `logger.error("doctor_dispatch_failed", …,
  reason=…)` → `self._page_row(self._row_pages, (contact_id, send_id),
  "doctor_dispatch_failed", reason=…)`; the sweep's `doctor_dispatch_stuck` →
  `_page_row(..., reason="stuck", pending_for_s=…)`; the `doctor_sweep_item_failed`
  except-branch → `_page_row(..., reason=type(exc).__name__, exc=True)`; forwards
  mirror with `self._forward_pages` keyed by `contact_id`
  (`doctor_forward_failed` / `doctor_forward_stuck` / `doctor_forward_sweep_item_failed`).
- Re-arm: every success path pops its key — `doctor_dispatch_completed`,
  `doctor_dispatch_skipped_duplicate` (`self._row_pages.pop(key, None)`), forward twins
  likewise. Sweep end prunes keys no longer pending:
  `self._row_pages = {k: v for k, v in self._row_pages.items() if k in pending_keys}`
  (and the forward twin) — a row that left the pending set re-pages as a fresh 0→1 if
  it ever sticks again (owner: «или НОВАЯ девушка застряла»).
- Restart loses the memory → at most one extra page per stuck row (clarify 10).

- [ ] **Step 1: failing test:**

```python
"""fix-1 F2-01 — the sweep pages ONCE per stuck row, then stays quiet.

Live fact 2026-07-21: 7 legacy rows × cron */5 = 14 ERROR lines every 5
minutes, forever — the error topic drowned."""


def _stuck_row(contact_id: int = 1, send_id: int = 5) -> dict[str, object]:
    return {
        "contact_id": contact_id,
        "send_id": send_id,
        "collected_at": now_tashkent() - timedelta(hours=2),
    }


@pytest.fixture
def dispatch_stub(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """The service carries __slots__ — patch dispatch_one on the CLASS
    (an instance setattr raises AttributeError; proven by the Plan probe)."""
    stub = AsyncMock(return_value=False)
    monkeypatch.setattr(DoctorDispatchService, "dispatch_one", stub)
    return stub


@pytest.fixture
def service() -> DoctorDispatchService:
    pool = AsyncMock()
    pool.fetch.side_effect = lambda sql, *a: (
        [_stuck_row()] if "analyses_collected" in sql else []
    )
    return DoctorDispatchService(pool, AsyncMock())


async def test_stuck_row_pages_exactly_once(
    service: DoctorDispatchService, dispatch_stub: AsyncMock
) -> None:
    with capture_logs() as logs:
        await service.run_sweep_once()
        await service.run_sweep_once()
    stuck = [e for e in logs if e["event"] == "doctor_dispatch_stuck"]
    assert [e["log_level"] for e in stuck] == ["error", "info"]


async def test_unstuck_then_restuck_pages_again(
    service: DoctorDispatchService, dispatch_stub: AsyncMock
) -> None:
    with capture_logs() as logs:
        await service.run_sweep_once()                 # pages (0→1)
        dispatch_stub.return_value = True
        await service.run_sweep_once()                 # dispatches → re-arms
        dispatch_stub.return_value = False
        await service.run_sweep_once()                 # pages again (new 0→1)
    stuck = [e for e in logs if e["event"] == "doctor_dispatch_stuck"]
    assert [e["log_level"] for e in stuck] == ["error", "error"]
```

- [ ] **Step 2: run — expect FAIL** — proven red at Plan time (probe 2026-07-24: two
  sweep passes over one stuck row emitted `error, error` — the live sweep pages every
  pass, `doctor_dispatch.py:312-318` fires unconditionally past `_STALE_AFTER`).
- [ ] **Step 3: implement** per Interfaces (add the two dicts to `__slots__` + `__init__`;
  thread `pending_keys` from `rows`; forwards likewise).
- [ ] **Step 4: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): one page per stuck dispatch row, 0→1 transition (F2-01)"`

**DoD:** the two tests' exact level sequences; existing event names untouched.
**Risk/rollback:** logging-policy only; revert restores page-every-pass.

---

### Task 15: ClaimGuard — narration + zero-attempt excuse triggers (F2-13 + F2-22)

**Files:**
- Modify: `libs/llm/hooks/claim_guard.py` (`ExcuseClaim` new; `ClaimGuard` gains
  `excuse_claims`)
- Modify: `apps/doctor/providers/operator.py` (`doctor_claim_guard:39` — the new claims)
- Test: extend `tests/libs/llm/hooks/test_claim_guard.py` +
  `tests/apps/doctor/providers/test_operator_claim_guard.py`

**Interfaces:**
- `ExcuseClaim(substrings: tuple[str, ...], retry_reason: str, alert_event: str)` —
  frozen, kw_only. Triggers when ALL substrings appear (casefolded) AND the turn made
  ZERO tool calls. Same block-once/page-on-repeat flow as `ToolClaim`.
- `ClaimGuard(claims, *, surface, excuse_claims: Sequence[ExcuseClaim] = ())`.
- Doctor config (verbatim texts — R1): two narration `ToolClaim`s
  (`alert_event="doctor_tool_call_narrated"`, patterns `"[calling propose_relay"` and
  `'<invoke name="propose_relay"'` — each NAMES the real tool, grill §5.4) with
  `retry_reason`:

```
Your reply NARRATES a propose_relay call as text, but no real propose_relay
call was made this turn — a narrated call delivers nothing. Call
propose_relay NOW with the exact outgoing text, or reply without pretending
a call happened.
```

  and two `ExcuseClaim`s (`alert_event="doctor_tool_excuse_without_attempt"`,
  substring groups `("инструмент", "недоступен")` and `("не получилось отправить",)`)
  with `retry_reason`:

```
Your reply blames a tool («инструмент недоступен» / «не получилось
отправить»), but you made ZERO tool calls this turn — you cannot see the
infrastructure, so never diagnose it. Call the tool you need NOW (e.g.
propose_relay with the exact outgoing text); if you truly cannot proceed,
say what exactly is unclear instead of blaming a tool.
```

- [ ] **Step 1: failing tests** (extend `test_claim_guard.py`, reusing its existing
  `_stop_input`/hook-call helpers if present — otherwise the shapes below):

```python
def _narration_guard() -> ClaimGuard:
    return ClaimGuard(
        (
            ToolClaim(
                claim_substring="[calling propose_relay",
                required_tools=frozenset({"propose_relay"}),
                retry_reason="call it for real",
                alert_event="test_narrated",
            ),
        ),
        surface="test",
        excuse_claims=(
            ExcuseClaim(
                substrings=("инструмент", "недоступен"),
                retry_reason="never diagnose infra",
                alert_event="test_excuse",
            ),
        ),
    )


async def test_narration_without_call_blocks_once() -> None:
    guard = _narration_guard()
    out = await guard.on_stop(
        {"session_id": "s", "last_assistant_message":
         "[calling propose_relay with the text…] готово"},
        None, {},
    )
    assert out == {"decision": "block", "reason": "call it for real"}


async def test_narration_with_a_real_call_passes() -> None:
    guard = _narration_guard()
    await guard.on_tool_use(
        {"tool_name": "mcp__assistant__propose_relay", "session_id": "s"}, None, {}
    )
    out = await guard.on_stop(
        {"session_id": "s", "last_assistant_message": "[calling propose_relay…]"},
        None, {},
    )
    assert out == {}


async def test_excuse_with_zero_attempts_blocks_once() -> None:
    """F2-22 live verbatim: «⚠️ Инструмент отправки сообщения менеджеру
    временно недоступен — попробуйте ещё раз чуть позже» — zero tool events."""
    guard = _narration_guard()
    out = await guard.on_stop(
        {"session_id": "s", "last_assistant_message":
         "⚠️ Инструмент отправки сообщения менеджеру временно недоступен"},
        None, {},
    )
    assert out == {"decision": "block", "reason": "never diagnose infra"}


async def test_excuse_after_any_tool_attempt_passes() -> None:
    guard = _narration_guard()
    await guard.on_tool_use(
        {"tool_name": "read_case_file", "session_id": "s"}, None, {}
    )
    out = await guard.on_stop(
        {"session_id": "s", "last_assistant_message": "инструмент недоступен"},
        None, {},
    )
    assert out == {}


async def test_excuse_repeat_pages_and_passes() -> None:
    guard = _narration_guard()
    with capture_logs() as logs:
        out = await guard.on_stop(
            {"session_id": "s", "stop_hook_active": True,
             "last_assistant_message": "инструмент недоступен"},
            None, {},
        )
    assert out == {}
    assert any(
        e["event"] == "test_excuse" and e["log_level"] == "error" for e in logs
    )


async def test_honest_reply_with_zero_calls_passes() -> None:
    guard = _narration_guard()
    out = await guard.on_stop(
        {"session_id": "s", "last_assistant_message":
         "[[SILENT: сотрудники говорят между собой]]"},
        None, {},
    )
    assert out == {}
```

Provider drift (extend `test_operator_claim_guard.py`):

```python
def test_doctor_guard_carries_the_fix1_trigger_shapes() -> None:
    src = Path("apps/doctor/providers/operator.py").read_text(encoding="utf-8")
    for marker in (
        "[calling propose_relay",
        '<invoke name=\\"propose_relay\\"',
        "doctor_tool_call_narrated",
        "ExcuseClaim",
        "doctor_tool_excuse_without_attempt",
    ):
        assert marker in src, f"doctor guard lost the {marker!r} trigger (F2-13/F2-22)"
```

(adjust the `<invoke` marker's escaping to how the provider literally writes it.)

- [ ] **Step 2: run — expect FAIL** — proven red at Plan time (probe 2026-07-24: the
  live `on_stop` returned `{}` for the excuse text with zero calls); `ExcuseClaim`
  ImportError first.
- [ ] **Step 3: implement.** `claim_guard.py`:

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ExcuseClaim:
    """A fabricated unavailability EXCUSE (F2-22): the reply blames a tool
    while the turn made ZERO tool calls — the brain cannot see infra, so the
    complaint is invented. ALL `substrings` must appear (casefolded)."""

    substrings: tuple[str, ...]
    retry_reason: str
    alert_event: str
```

`ClaimGuard.__init__` gains `excuse_claims: Sequence[ExcuseClaim] = ()` →
`self._excuses = tuple(excuse_claims)` (slots add `_excuses`). In `on_stop`, factor the
verdict into one spot — after the existing `violated` lookup:

```python
        reason: str | None = None
        alert: str | None = None
        claim_label: str | None = None
        if violated is not None:
            reason, alert = violated.retry_reason, violated.alert_event
            claim_label = violated.claim_substring
        else:
            low = text.casefold()
            excuse = next(
                (
                    e
                    for e in self._excuses
                    if not calls
                    and all(s.casefold() in low for s in e.substrings)
                ),
                None,
            )
            if excuse is not None:
                reason, alert = excuse.retry_reason, excuse.alert_event
                claim_label = " + ".join(excuse.substrings)
        if reason is None:
            self._called.pop(session, None)
            return {}
        if input_data.get("stop_hook_active"):
            logger.error(
                alert,
                surface=self._surface,
                session_id=session,
                claim=claim_label,
                tools_called=sorted(calls),
                final_text=text,
            )
            self._called.pop(session, None)
            return {}
        logger.info(
            "claim_guard_retry",
            surface=self._surface,
            session_id=session,
            claim=claim_label,
            tools_called=sorted(calls),
        )
        return {"decision": "block", "reason": reason}
```

(the old tail of `on_stop` is REPLACED by this unified block; the docstring's
"cannot catch the collapse form" paragraph stays — it remains true.)
`doctor_claim_guard()` extends its tuple with the two narration `ToolClaim`s and passes
`excuse_claims=(…)` with the two groups + the verbatim retry reasons above; update its
docstring («three shapes of the same lie: naked claim · narrated call · invented
excuse — F2-13/F2-22, both live-proven 2026-07-21/22»).

- [ ] **Step 4: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): claim-guard narration + zero-attempt excuse triggers (F2-13, F2-22)"`

**DoD:** all six unit shapes green; the doctor provider drift-locked; retry cap and
per-shape alert events intact. **Risk/rollback:** additive claim shapes; revert
removes them — the original silent-claim belt stays live either way.

---

### Task 16: Composed-text belt at the tool boundary (F2-59 mechanism half)

**Files:**
- Modify: `libs/doctor_link/__init__.py` (`DoctorVerdictRecord` — additive optional
  `composed_ru: str | None = None`, `composed_uz: str | None = None`)
- Modify: `apps/doctor/mcp_tools.py` (`_RESPONSE_SCHEMA:49` + `_run_record_response:309`)
- Modify: `apps/potential/adapters/doctor_sink.py` (thread the two fields into the
  `doctor_verdict` event payload — additive keys)
- Modify: `apps/lab/services/lab_intake_service.py` (`mark_collected:332`),
  `apps/lab/mcp_tools.py` (`_COLLECTED_SCHEMA:169` + `_run_collected:282`),
  `libs/lab_link/__init__.py` (`CandidateLabSink.analyses_collected:112` — additive
  params), `apps/potential/adapters/lab_sink.py` (payload keys)
- Test: extend `tests/apps/doctor/services/`-level tool tests (locate:
  `grep -rln "_run_record_response" tests/`), `tests/apps/lab/services/test_lab_intake_service.py`
  + `tests/apps/lab/services/test_intake_collected_sink.py`

**Interfaces:**
- Doctor: `record_response` args gain `composed_ru`/`composed_uz`. REQUIRED exactly for
  a BARE approved verdict (`kind == approved` AND empty plan); refusal (verbatim):

```
refused: a bare approved verdict needs your live summary for the manager
card — pass composed_ru and composed_uz (1–2 human sentences, composed
fresh), then call record_response again
```

  `composed_uz` passes `guard_uzbek_latin(..., field="composed_uz", case_id=case_id)`.
  Stored on `DoctorVerdictRecord` → `doctor_verdict` payload keys `composed_ru`/
  `composed_uz` (additive; fix-4/5 renders read them; the doctor CODE fallback render
  lands at fix-4 by design — clarify 5).
- Lab: `mark_collected(send_id, *, operator_id, dialog_id=None, composed_ru=None,
  composed_uz=None)`. When the panel is ALL-NORMAL (`not deviations(snap) and not
  finding_entries(snap)`) and either text is empty → `{"ok": False, "reason":
  "composed_summary_required"}` — NO event written. The tool relays (verbatim):

```
not collected: composed_summary_required — every result is normal, so pass
composed_ru and composed_uz (your live 1–2 sentence summary for the manager
card) and call mark_collected again
```

  On success the texts ride the `COLLECTED` event payload AND
  `analyses_collected(..., composed_ru=…, composed_uz=…)` into the girl's
  `analyses_collected` event payload (additive). `composed_uz` through
  `guard_uzbek_latin(..., field="composed_uz", send_id=send_id)`.
- Belt escalation: the refusal IS the one free in-turn retry (the model fixes the call);
  a turn that still ends without the record is the outcome seatbelt's page — no new
  paging path needed.

- [ ] **Step 1: failing tests.** Doctor (in the record_response test file, its fixtures):

```python
async def test_bare_approved_without_composed_text_is_refused(...) -> None:
    args = _valid_args(kind="approved", plan=[])
    out = await _run_record_response(args, ctx)
    assert out.get("is_error")
    assert "composed_ru" in out["content"][0]["text"]
    sink.doctor_verdict.assert_not_awaited()


async def test_bare_approved_with_composed_text_commits_them(...) -> None:
    args = _valid_args(kind="approved", plan=[])
    args["composed_ru"] = "Подходит. Претензий нет."
    args["composed_uz"] = "Mos keladi. E'tiroz yo'q."
    out = await _run_record_response(args, ctx)
    assert not out.get("is_error")
    record = sink.doctor_verdict.await_args.args[0]
    assert record.composed_ru == "Подходит. Претензий нет."
    assert record.composed_uz == "Mos keladi. E'tiroz yo'q."


async def test_approved_with_a_plan_needs_no_composed_text(...) -> None:
    args = _valid_args(kind="approved", plan=[_treatment_step()])
    out = await _run_record_response(args, ctx)
    assert not out.get("is_error")
```

Lab (service level, existing snapshot fixtures):

```python
async def test_all_normal_collection_requires_composed_summary(...) -> None:
    fill_all_slots_normal(snapshot)
    out = await service.mark_collected(send_id, operator_id=1)
    assert out == {"ok": False, "reason": "composed_summary_required"}
    assert not repo_has_collected_event(send_id)


async def test_all_normal_with_summary_collects_and_threads_it(...) -> None:
    fill_all_slots_normal(snapshot)
    out = await service.mark_collected(
        send_id, operator_id=1,
        composed_ru="Все анализы в норме.",
        composed_uz="Hamma tahlillar normada.",
    )
    assert out["ok"] is True
    sink_kwargs = sink.analyses_collected.await_args.kwargs
    assert sink_kwargs["composed_ru"] == "Все анализы в норме."


async def test_deviating_panel_collects_without_summary(...) -> None:
    fill_slots_with_one_deviation(snapshot)
    out = await service.mark_collected(send_id, operator_id=1)
    assert out["ok"] is True
```

- [ ] **Step 2: run — expect FAIL** — the live tools accept both shapes without the
  fields (source-anchored: `mcp_tools.py:375-416` has no composed check;
  `mark_collected:332` takes no such kwargs → TypeError first on the lab tests).
- [ ] **Step 3: implement** per Interfaces. Doctor tool — after the plan checks
  (`mcp_tools.py:393`):

```python
    composed_ru = str(args.get("composed_ru") or "").strip()
    composed_uz = str(args.get("composed_uz") or "").strip()
    if kind is DoctorVerdictKind.APPROVED and not plan and not (
        composed_ru and composed_uz
    ):
        return _refuse(
            "missing composed summary",
            "refused: a bare approved verdict needs your live summary for the"
            " manager card — pass composed_ru and composed_uz (1–2 human"
            " sentences, composed fresh), then call record_response again",
            ctx,
        )
    if composed_uz:
        composed_uz = guard_uzbek_latin(
            composed_uz, field="composed_uz", case_id=case_id
        )
```

`DoctorVerdictRecord(..., composed_ru=composed_ru or None,
composed_uz=composed_uz or None)`; schema descriptions:

```python
        "composed_ru": {
            "type": "string",
            "description": (
                "REQUIRED for a bare approved verdict (kind=approved with an "
                "empty plan): your live 1–2 sentence human summary for the "
                "manager's card, Russian. Composed fresh — never a canned "
                "phrase."
            ),
        },
        "composed_uz": {
            "type": "string",
            "description": "the same live summary in Uzbek (Latin script)",
        },
```

Sink adapter: payload gains the two keys when not None. Lab: `mark_collected`'s
`mutate` all-normal check:

```python
            if (
                not deviations(new_snap)
                and not finding_entries(new_snap)
                and not (composed_ru and composed_uz)
            ):
                result.update(ok=False, reason="composed_summary_required")
                captured.append(snapshot)
                return snapshot, []
```

(place the check BEFORE flipping `collected`; import the two helpers; guard the UZ text
at entry; thread both into the `COLLECTED` event payload dict and through
`_report_collected` → `sink.analyses_collected(..., composed_ru=…, composed_uz=…)`;
protocol + adapter signatures gain the two optional params.) Lab tool: schema fields
(same descriptions, lab wording «every result is normal»), `_run_collected` passes them
and maps the refusal reason to the verbatim relay text above.

- [ ] **Step 4: BLAST-GREP** — `grep -rn "DoctorVerdictRecord(" apps libs tests | grep -v __pycache__`
  and `grep -rn "analyses_collected(" apps libs tests | grep -v __pycache__` — every
  construction/impl/test site compiles with the new OPTIONAL params (defaults keep old
  calls valid; fix any `Protocol` impl that must re-declare the signature).
- [ ] **Step 5: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 6: commit** — `git commit -m "feat(fix-1): composed-text belt at the tool boundary (F2-59)"`

**DoD:** the four belt shapes (doctor bare/with-plan, lab all-normal/deviating) behave
exactly as the tests pin; texts persist end-to-end into both event payloads.
**Risk/rollback:** optional params + refusals; revert restores acceptance — no data
migration either way.

---

### Task 17: Riders — «timed out» classification (F2-10) + dialog docstring (F2-03)

**Files:**
- Modify: `libs/templates/claude_banners.py` (`classify_error:109`)
- Modify: `apps/doctor/features/dialog/__init__.py` (docstring line 5)
- Test: extend the claude_banners tests (locate: `grep -rln "classify_error" tests/libs/`)

- [ ] **Step 1: failing test:**

```python
def test_timed_out_phrasing_classifies_as_timeout() -> None:
    """F2-10: an SDK-style «Request timed out» must fire the dedicated
    «⚠️ Claude не ответил.» banner, not the generic fallback (DM surfaces)."""
    assert ClaudeBannerTemplates.classify_error("Request timed out").category == "timeout"
```

- [ ] **Step 2: run — expect FAIL** — proven red at Plan time (probe 2026-07-24:
  `classify_error("Request timed out").category == "unknown"`).
- [ ] **Step 3: implement** — `:109` becomes
  `if "timeout" in low or "timed out" in low:`; and in
  `apps/doctor/features/dialog/__init__.py` the docstring text
  `(duty holders + nurses + the owner)` → `(duty holders + nurses)` (behaviour already
  excludes the owner — `_make_is_allowed`, owner decision 2026-07-17; F2-03).
- [ ] **Step 4: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "fix(fix-1): classify «timed out» as timeout + dialog docstring truth (F2-10, F2-03)"`

**DoD:** the probe string classifies `timeout`; the docstring matches
`_make_is_allowed`. **Risk/rollback:** trivial revert.

---

### Task 18: Group log attribution — bind chat_id + thread (F2-04)

**Files:**
- Modify: `libs/middleware/dispatcher/logging_context.py`
- Test: extend `tests/libs/middleware/` (beside the existing dispatcher-middleware tests)

**Interfaces:** for NON-private chats the middleware additionally binds
`chat_id` + `message_thread_id` (None outside topics). Sources: aiogram's built-in
`UserContextMiddleware` (runs BEFORE user middlewares) sets `data["event_chat"]` and
`data["event_thread_id"]` (verified in the installed aiogram 3.29.1 source —
`EVENT_CHAT_KEY`/`EVENT_THREAD_ID_KEY`, thread only for `is_topic_message`). DM
updates bind NOTHING new (log lines byte-identical).

- [ ] **Step 1: failing test:**

```python
async def test_group_update_binds_chat_and_thread() -> None:
    """F2-04: a group incident must be greppable by its group — the live
    campaign had to getUpdates-fish for chat ids."""
    mw = LoggingContextMiddleware()
    chat = MagicMock()
    chat.id = -100123
    chat.type = "supergroup"
    seen: dict[str, object] = {}

    async def handler(event: object, data: dict[str, object]) -> None:
        seen.update(structlog.contextvars.get_contextvars())

    update = MagicMock(spec=Update)
    update.event_type = "message"
    await mw(
        handler,
        update,
        {"event_from_user": None, "event_chat": chat, "event_thread_id": 42},
    )
    assert seen["chat_id"] == -100123
    assert seen["message_thread_id"] == 42


async def test_private_update_binds_no_chat_keys() -> None:
    mw = LoggingContextMiddleware()
    chat = MagicMock()
    chat.id = 555
    chat.type = "private"
    seen: dict[str, object] = {}

    async def handler(event: object, data: dict[str, object]) -> None:
        seen.update(structlog.contextvars.get_contextvars())

    update = MagicMock(spec=Update)
    update.event_type = "message"
    await mw(handler, update, {"event_from_user": None, "event_chat": chat})
    assert "chat_id" not in seen
```

- [ ] **Step 2: run — expect FAIL** — proven red at Plan time (probe 2026-07-24: the
  live middleware binds only user_id/update_type/flow_run_id).
- [ ] **Step 3: implement** — inside `__call__`, before the bind:

```python
        chat = data.get("event_chat")
        extra: dict[str, Any] = {}
        if chat is not None and getattr(chat, "type", "private") != "private":
            # F2-04: group updates carry their group + topic so any incident
            # is greppable by its chat (logging.md §9 consistent keys).
            extra["chat_id"] = chat.id
            extra["message_thread_id"] = data.get("event_thread_id")
        structlog.contextvars.bind_contextvars(
            user_id=user_id,
            update_type=update_type,
            flow_run_id=str(uuid4()),
            **extra,
        )
```

- [ ] **Step 4: run — expect PASS**, then `pytest tests/`.
- [ ] **Step 5: commit** — `git commit -m "feat(fix-1): group updates bind chat_id + thread into the log context (F2-04)"`

**DoD:** the two tests pin both branches; DM lines unchanged. **Risk/rollback:**
additive bind; trivial revert.

---

### Task 19: Belt-coverage map — the living table + drift test (item 12, riders R3)

**Files:**
- Create: `tests/test_belt_coverage.py`

**Interfaces:** the module IS the living map (rider R3): later phases edit `BELT_ROWS`
in the same commit as any brain-duty change; the drift test keeps every ENFORCEABLE row
wired. The full table (verbatim — this is the map the design demands):

- [ ] **Step 1: write the file** (it must be GREEN immediately — every guard it asserts
  ships in T15/T16 or already exists; run it LAST among the code tasks):

```python
"""Belt-coverage map — «модель отрабатывает всегда» (design §4.1 item 12).

EVERY mandatory brain duty on every surface sits in this table with its
belt tier; every ENFORCEABLE row's guard is source-asserted so it cannot
silently unwire. LIVING TABLE (rider R3): a later phase that adds or
changes a mandatory brain duty updates BELT_ROWS in the SAME commit.

Tiers (design §4.1-12): tool_boundary — the tool refuses incomplete input
(strongest, args visible) · outcome_seatbelt — the ✅ press verifies the
DB outcome (`outcome_ok`) · claim_guard — the Stop-hook said-vs-done belt ·
polygon_only — the code cannot SEE the failure (collapse into another
action, misclassification — no said-vs-done contradiction exists;
`libs/llm/hooks/claim_guard.py` docstring).

Escalation contract on every belt: one free in-turn retry, then exactly
ONE error-topic page — never a stream (owner «верно», 2026-07-24)."""

from dataclasses import dataclass
from pathlib import Path

_TIERS = frozenset(
    {"tool_boundary", "outcome_seatbelt", "claim_guard", "polygon_only"}
)


@dataclass(frozen=True)
class BeltRow:
    duty: str
    surface: str
    tier: str
    guard_file: str  # "" for polygon_only
    guard_marker: str  # substring proving the guard is wired


BELT_ROWS: tuple[BeltRow, ...] = (
    BeltRow(
        "record the verdict after ✅ (never words-only)", "doctor",
        "outcome_seatbelt",
        "apps/doctor/features/dialog/handlers.py", "outcome_ok",
    ),
    BeltRow(
        "record a decision / donor answer after ✅", "doctor",
        "outcome_seatbelt",
        "apps/doctor/mcp_tools_donor.py", "decision_committed",
    ),
    BeltRow(
        "raise the relay for a hand-off (never claim it silently)", "doctor",
        "claim_guard",
        "apps/doctor/providers/operator.py", "[[SILENT: proposal posted",
    ),
    BeltRow(
        "never narrate a tool call as text", "doctor",
        "claim_guard",
        "apps/doctor/providers/operator.py", "[calling propose_relay",
    ),
    BeltRow(
        "never blame an invisible tool with zero attempts", "doctor",
        "claim_guard",
        "apps/doctor/providers/operator.py", "ExcuseClaim",
    ),
    BeltRow(
        "compose the live all-normal summary at collection", "lab",
        "tool_boundary",
        "apps/lab/services/lab_intake_service.py", "composed_summary_required",
    ),
    BeltRow(
        "compose the live bare-approved summary", "doctor",
        "tool_boundary",
        "apps/doctor/mcp_tools.py", "missing composed summary",
    ),
    BeltRow(
        "cite a rights holder for any verdict / decision", "doctor",
        "tool_boundary",
        "apps/doctor/mcp_tools.py", "uncited author",
    ),
    BeltRow(
        "motivation + evidence on every reject", "doctor",
        "tool_boundary",
        "apps/doctor/mcp_tools.py", "empty motivation",
    ),
    BeltRow(
        "deep-read a file before ANY verdict about it (F2-52)", "lab",
        "polygon_only", "", "",
    ),
    BeltRow(
        "deliver answers/asks to the manager — no silent pass (F2-49)", "lab",
        "polygon_only", "", "",
    ),
    BeltRow(
        "relay collapse into another action (F2-PRE1 family)", "doctor",
        "polygon_only", "", "",
    ),
)


def test_every_enforceable_row_is_wired() -> None:
    for row in BELT_ROWS:
        if row.tier == "polygon_only":
            continue
        src = Path(row.guard_file).read_text(encoding="utf-8")
        assert row.guard_marker in src, (
            f"belt UNWIRED: «{row.duty}» ({row.surface}) — {row.guard_file} "
            f"lost {row.guard_marker!r}"
        )


def test_rows_are_well_formed() -> None:
    assert len({(r.duty, r.surface) for r in BELT_ROWS}) == len(BELT_ROWS)
    for row in BELT_ROWS:
        assert row.tier in _TIERS
        assert (row.tier == "polygon_only") == (row.guard_file == "")
```

- [ ] **Step 2: run — expect PASS** — `pytest tests/test_belt_coverage.py -v` (all
  guards exist after T15/T16; a FAIL here means a prior task drifted — fix THAT task).
- [ ] **Step 3: commit** — `git commit -m "feat(fix-1): belt-coverage map + drift lock (design §4.1-12, R3)"`

**DoD:** table complete (9 enforceable + 3 polygon-only rows), both tests green.
**Risk/rollback:** test-only file.

---

### Task 20: Knowledge-sync — specs + logging registries (process gate)

**Files (each synced via the harden-skill template named — Read the template IN FULL +
run its self-review gate before editing):**
- `docs/system/apps/doctor/core.md` — `spec-template.md`: dispatch surface resume
  (pending_surfaces, early binding), rebuild resume, verdict records now HTML-converted.
- `docs/system/apps/doctor/verdict.md` — `spec-template.md`: `record_response`
  composed_ru/uz contract (bare approved).
- `docs/system/apps/lab/intake.md` — `spec-template.md`: `mark_collected`
  composed-summary refusal + payload keys.
- `docs/system/apps/lab/general-board.md` — `spec-template.md`: `ensure_send_surface`
  resume semantics (create_send unchanged happy path).
- `docs/system/libs/llm/engine/surfaces.md` — `spec-template.md`: run_once group
  silence (no placeholder) + `BrainTurnDeps.group_sender` routing; marker parse-first
  order + any-marker display strip.
- `docs/system/apps/doctor/logging-events.md` + `docs/system/apps/lab/logging-events.md`
  (+ the potential registry if `grep -rn "doctor_dispatch_failed" docs/system/apps/potential/`
  shows it keeps the dispatch events): register the NEW events —
  `telegram_transient_retry`, `brain_dialog_keyboard_strip_failed`,
  `brain_dialog_input_failed`, `doctor_surface_resumed`, `doctor_topic_rebuild_resumed`,
  `lab_send_surface_posted`, `passport_photo_normalized`,
  `passport_photo_normalize_failed`, `doctor_delivery_photo_fallback`,
  `doctor_tool_call_narrated`, `doctor_tool_excuse_without_attempt` — and note the
  LEVEL-policy change on `doctor_dispatch_stuck`/`doctor_dispatch_failed` (ERROR on
  0→1, INFO on repeats; names unchanged).

**Steps:**
- [ ] For each file: Read it, Read the template, apply the delta (minimal edits — no
  rewrites), run the template's self-review gate.
- [ ] `pytest tests/` (spec drift-locks, if any, stay green).
- [ ] Commit — `git commit -m "docs(fix-1): sync system specs + logging registries to the shipped rails"`

**DoD:** every behaviour change of T1–T18 is reflected in its spec; every new event
registered. **Risk/rollback:** docs-only.

---

### Task 21: Case-bank duties — the two fix-1 contracts (verbatim — R1)

**Files:**
- Modify: `docs/development/conveyor-5-brain-case-bank.md` (append two entries; follow
  the bank's existing entry format; run the R2 contradiction sweep of the bank first —
  `grep -in "CONFIRM" <bank>` — and resolve any clash IN the same edit)

Append EXACTLY (executor fills the `<sha>` placeholders from the T3/T16 commits):

```markdown
## fix-1 engine contract — marker-order tolerance (F2-16 + F2-46, engine sha <T3-sha>)
Engine fact for every polygon brain (doctor, lab, producer): whole-line
markers now parse FIRST, so `[[CONFIRM]]` is honored in ANY position among
the trailing marker lines (`[[TOAST:]]`, `[[FACTS:]]`, `[[PHOTO:]]`), and
ANY residual `[[…]]` line — known or unknown — is stripped from the
human-visible text (logged `brain_dialog_marker_scrubbed`). A raw marker on
a human screen is an impossible event.
Brain rule stays AS INSURANCE — do not delete at the polygon: emit
`[[CONFIRM]]` as the LAST line of the reply. The lab brain emitted
CONFIRM-first 3/3 on 2026-07-21; pin a worked example with CONFIRM last
(examples anchor stronger than prose in these brains — the F2-15/F2-20
lesson).

## fix-1 composed-text belt — which turns MUST carry a live summary (F2-59, engine sha <T16-sha>)
Mechanical belt at the tool boundary (one free in-turn retry via the tool
refusal, then the outcome seatbelt's single page). Wording duties for the
polygon:
- LAB brain, `mark_collected`: when EVERY collected result is normal (no
  deviations, no УЗИ findings) the call MUST carry `composed_ru` +
  `composed_uz` — a live 1–2 sentence human summary for the manager's card,
  composed fresh each time (principles only, no canned phrases — owner
  doctrine F2-31/F2-59).
- DOCTOR brain, `record_response`: a bare approved verdict (kind=approved,
  empty plan) MUST carry `composed_ru` + `composed_uz` — the manager-card
  accordion text. Refused otherwise; same one-retry contract.
- Creativity boundary (owner): the doctor's words with prescriptions, uzist
  conclusions, numbers and norms are VERBATIM — never paraphrased into a
  summary.
- Emergency fallbacks live in CODE, not in brains: lab — the existing
  «Отклонений не обнаружено — все показатели в норме»; doctor — «Врач
  посмотрел — подходит, замечаний нет» / «Shifokor ko'rdi — mos keladi,
  e'tirozlar yo'q», whose RENDER lands at fix-4 by design (no interim stub).
```

- [ ] Commit (may ride the T20 docs commit or its own):
  `git commit -m "docs(fix-1): case-bank contracts — marker tolerance + composed-text belt"`

**DoD:** both entries present verbatim; no contradiction left standing in the bank
(R2 sweep done). **Risk/rollback:** docs-only.

---

## Spec-coverage map (design §4.1 → tasks; no orphans either way)

| Design item | Task(s) |
|---|---|
| 1 transient retry (F2-38+доп) — outbound layer | T1 |
| 1 inbound hardening (`feed_input`) | T2 |
| 2 idempotent posting — dispatch_case | T10 |
| 2 idempotent posting — topic recreate | T11 |
| 2 idempotent posting — lab create_send | T12 |
| 2 rules line (architecture.md) | T13 |
| 3a media_albums / document-album re-upload | T8 |
| 3b passport intake normalization | T9 |
| 3c re-send by recorded kind (fresh-id record + kind dispatch audit) | T8 |
| 3d mock validator + mock-feature test + /mock-sync | T8 |
| 4 formatting boundary + registry drift test | T6 |
| 5 marker hygiene + order tolerance | T3 |
| 6 group routing: no placeholder / GroupSender residue | T4, T5 |
| 7 ClaimGuard narration + excuse triggers | T15 |
| 8 composed-text belt | T16 |
| 9 one page per stuck row | T14 |
| 10 group logging attribution | T18 |
| 11 riders F2-10 / F2-03 / F2-55-core | T17 (F2-10, F2-03), T7 (F2-55) |
| 12 belt-coverage map + drift test | T19 |
| Case-bank duties (§4.1 tail) | T21 |
| Knowledge-sync gate (process.md) | T20 |

Every task maps back to a design item — no orphan tasks. Hand-off SCOPE items map:
retry layer→T1 · dispatch/topic idempotency→T10/T11 · lab half-send→T12 ·
media re-upload + caption-last→T7/T8 · passport intake→T9 · brain_dialog markers→T3 ·
route-aware placeholder→T4 · claim_guard→T15 · MCP composed-text→T16 · sweep 0→1→T14 ·
chat_id bind→T18 · «timed out»→T17 · docstring→T17 · mock validator→T8 ·
architecture.md line→T13 · belt map→T19.

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every design §4.1 item + hand-off SCOPE item has its task (the
  two-way map above); terminology matches the code (`__api_method__`, `PendingSurface`,
  `ExcuseClaim`, `composed_ru/uz` collide with nothing — dry-symbols scan).
- [x] COMPLETENESS: PASS — coverage map has no orphans in either direction; every task
  names failure paths (degrade branches, refusals, fallbacks) with tests; clarify log
  closes 16/16 ambiguities, none left open, owner asked NOTHING.
- [x] GRANULARITY: PASS — 21 tasks, each with its own test cycle + commit; the one
  deliberately fused task (T8) is fused BECAUSE a split would commit a red suite
  (stated in-task).
- [x] DEPENDENCY: PASS — graph is topological (T5 after T2/T3 shared file; T8 after T7
  shared functions; T11 after T10 shared model; T13 after its guards; T19 after
  T15/T16); [P] marks verified against file overlap.
- [x] TESTABILITY: PASS — every task carries verbatim test code, the run command and
  the expected FAIL→PASS transition.
- [x] FRESH-EXECUTOR: PASS — exact paths with line anchors, full code for every new
  module/function, verbatim texts for every string (R1); grep commands where existing
  expectations must flip (T3-S4, T6-S4, T7-S4, T16-S4).
- [x] SAFETY: PASS — every task ends with a risk/rollback line; the only rules edit
  (T13) has an explicit STOP-on-gate-block instruction; no migrations, no deploys.
- [N/A] RELOCATIONS: N/A — the phase moves/renames NO file (verified: every change is
  in-place; the only new files are new modules/tests).
- [x] OBSERVABILITY: PASS — every new/changed path names its structured events (T1
  `telegram_transient_retry`, T2 strip/input-failed pair, T3 scrub WARN, T8/T9
  normalize/fallback events, T10/T11/T12 resume events, T14 level policy, T15 alert
  events, T20 registers them all); flow correlation rides the existing
  `flow_run_id`/`bound_contextvars` frames.
- [x] ERROR-SURFACING: PASS — every prod-reachable failure ends in `logger.error`/
  `logger.exception` (error topic): T2 pages + shows the bilingual fallback; T8/T9
  degrade with WARNING but the flows' existing failure pages stay; T14 keeps ONE page
  per problem (never zero); belts page via per-shape alert events; no silent path
  added anywhere.
- [x] GROUND-TRUTH: PASS — the §3 ledger is filled per dep with installed-package
  probes (aiogram middleware signature/registration, exception subclassing, method
  names, stamina predicate + set_testing CM, exception constructors); internal facts
  carry file:line anchors read this session (briefing §4); deferrals: none.
- [x] CROSS-REFS: PASS — headings Task 1..21 sequential; scripted sweep found and fixed
  the two stale refs (T22→T21/T16, the `…` path); T-refs now all ≤21; clarify refs
  {1, 5, 9, 10} all exist.
- [x] RED-FIXTURES: PASS — seven behaviour fixtures PROVEN red by live probes
  2026-07-24: T3 (`is_confirm=False` on the F2-16 text; `[[REPLY:#5]]` kept), T4
  (group placeholder sent), T7 (caption on media[0]), T14 (`['error','error']` over two
  sweeps — the probe also caught the `__slots__` patch trap, fixture fixed to
  class-level patch), T15 (excuse → `{}`), T17 (`unknown`), T18 (no chat bind).
  ImportError-class reds (T1, T5, T10-T12 new names, T16 new kwargs) exempt; T2/T6/T9/T11
  bind-order reds are source-anchored (`brain_dialog.py:471`,
  `board_service.py:no md_to_telegram_html import`, `mcp_producer_tools.py:680`,
  `board_service.py:555<564`).
- [x] PATH-PIN: PASS — scripted sweep over every cited `.py`/`.md` path: all exist or
  are in the created-by-task set (fixed the one shorthand qa path).
- [x] BLAST-GREP: PASS — no DI graph change (T1 registers inside the existing
  `InfraProvider.bot`); no migrations (fresh-DB count `applied == 47` untouched — stated
  as a global constraint); `_SCRUB_PREFIXES` has exactly one consumer (safe delete);
  `DoctorVerdictRecord(`/`analyses_collected(` sites enumerated into T16-S4;
  `send_llm_text(` callers (qa ×2, text_input_cli, brain_dialog) unaffected by the
  additive kwarg; `feed_input(` sole caller producer_dialog; scope-lists: the
  `_TG_TYPES_ALLOWLIST` board_service row already covers its (pre-existing) aiogram
  imports — no new forbidden names added.
- [x] REUSE-CATALOG: PASS — the §3 catalog line names all four card shards read, the
  nearest components and per-component verdicts; probe report cited
  (`reuse-probe-2026-07-24.txt`); no new concept beyond the design probe.
