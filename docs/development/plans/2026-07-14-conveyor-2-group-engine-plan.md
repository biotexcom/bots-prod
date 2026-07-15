# conveyor-2-group-engine (ф5а) — implementation plan

> Executor: `dev-execute` (main context, task-by-task TDD; subagents forbidden).
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every partner topic survive many writers — debounce batching + per-topic FIFO on a
Redis queue, dialog-state re-key to `CHAT_TOPIC`, rebuild-before-send, message-id-verified verdict
recording (double-locked ✅), the dispatch concurrency lock — retrofitted onto the doctor AND lab
dialogs, plus the owner riders (main.py lifespan refactor, dead-citation inlining) and the ф5
carried findings (marker-split leak · thread indexes · two-group routing · E2E timeout markers).

**Architecture:** New `libs/flows/topic_turns.py` (Redis LIST queue + process-local conductor,
peek-then-commit durability) feeds the shared `libs/flows/brain_dialog.py` engine through a new
awaited `run_topic_turn` seam; `apps/doctor` and `apps/lab` dialog handlers become enqueue-only and
each gains a batch **runner**; rights stay in CODE (press gate + cited-author verification).

**Tech stack:** Python 3.13 · aiogram 3.29.1 (verified installed) · redis-py asyncio · asyncpg ·
Dishka · structlog · pytest-asyncio + fakeredis + MockTelegramBot · hypothesis.

**Design (READ FIRST, in full):** `docs/development/plans/2026-07-14-conveyor-2-group-engine-design.md`
— §4 is the implementation contract (constants, key shapes, prompt formats, event names are
literal). Parent spec: `2026-07-09-conveyor-2-doctor-design.md` §4.18 + §5. Shipped ф5 truth:
`docs/system/apps/doctor/verdict.md` (NOTE: its «ONE Claude session (dialog_key=case_id)» line is
wrong at HEAD — the design §1 has the verified keying; Task 4 fixes the code, Task 16 the spec).

## Global constraints

- **≤16 tasks** (map hard hatch) — this plan has exactly 16.
- **D1–D6 are LOCKED** (design §2; owner may veto D3 — a veto re-slices Task 11 onto
  `pg_try_advisory_lock`, nothing else changes).
- Constants (design §4.2): `QUIET_WINDOW_S = 3.0` · `MAX_BATCH_WAIT_S = 15.0` ·
  `MAX_BATCH_LINES = 20` · `MAX_REBUILD_STREAK = 2` · Redis key
  `brain_dialog:q:{chat_id}:{thread_id or 0}` · queue TTL `604_800` s (7 d, refreshed on write).
- `libs/flows/brain_dialog.py` is SHARED by three surfaces — the DM producer path
  (`feed_input`/`_turn_task`) must stay behaviour-identical; lab + producer + doctor tests all green.
- The DM keys are byte-identical under `CHAT_TOPIC` (verified at installed aiogram 3.29.1 source:
  `aiogram/fsm/strategy.py::apply_strategy` returns `(chat_id, chat_id, thread_id)`; in private
  chats `chat_id == user_id`). `events_isolation` locks on the same strategy-derived key
  (`aiogram/fsm/middleware.py::FSMContextMiddleware.__call__` → `events_isolation.lock(key=context.key)`;
  `DEFAULT_REDIS_LOCK_KWARGS = {"timeout": 60}`).
- Handlers stay enqueue-fast (≤500 ms UI budget; after D1 the isolation lock serializes per TOPIC —
  never await a brain turn inside any group handler).
- Bilingual UI via `_t(ru, uz)` — but the doctor group is hard-RU (`force_ru()`), lab hard-UZ
  (`force_uz()`); brain-facing tool directives are English (existing convention in `mcp_tools.py`).
- Every new/changed path emits structlog events (INFO behavioural, ERROR → error topic); events are
  listed per task and registered in Task 16.
- Lint: ruff families F E W I UP B C4 SIM RET PTH TC ANN S; ≤88 cols (plan snippets already fit);
  `mypy --strict`-clean typing: `StrEnum` for closed sets, frozen `slots=True` dataclasses, `| None`.
- Tests: full suite `pytest tests/` is the ONE done/green command (testing.md §1); narrow to a
  subdir only inside a task's edit-run loop.
- **Commits:** `git add <explicit paths>` and `git commit <same paths> -m …` are SEPARATE Bash
  calls, and the pathspec rides in the COMMIT command too (the dry gate auto-stages artifacts —
  the index is not a reliable proxy). NEVER `git add -A`; NEVER name
  `tooling/dry/probe/kpi.json` or `docs/development/plans/2026-07-10-dry-4-research-brief.md`
  (parallel-session files, not ours).
- Reviewer worktrees must be removed before the final verify (a leftover
  `.claude/worktrees/agent-*` makes repo-wide rglob drift-locks see a second checkout).
- Out of scope (do NOT touch): §4.18-B3/B4 + §4.18-C (ф9) · media routes in doctor topics (ф7,
  owner-locked no stub) · manager renders/gates (ф6) · girl-less General doctor dialogs (C26) ·
  `run_once` placeholder bypassing GroupSender pacing (pre-existing, recorded) · deployment/merge
  to `main`.

## Skill audit trail (dev-plan §2)

- READ `python-idioms` — line-level style for every new module (guard clauses, EAFP, comprehensions).
- READ `error-handling-patterns` — handler matrix, narrow catches, log-OR-raise, fire-and-forget supervision.
- READ `structured-logging` — event naming, contextvars, capture_logs testing.
- READ `python-testing-strategies` — AAA, AsyncMock at boundaries, Dishka TestProvider, factory fixtures.
- READ `async-python-patterns` — per-key `asyncio.Lock`, strong-ref task sets + done callbacks,
  no-await-between-check-and-set timer arming, `asyncio.timeout`, never block the loop.
- READ `telegram-features` — middleware/filter order, `StateFilter` accepts a `StatesGroup`
  (verified at installed source `aiogram/filters/state.py`), rate limits, error matrix.
- READ `redis-patterns` — LIST ops, `scan_iter` (never KEYS), `unlink`, pipeline `transaction=False`,
  TTL on every key, fakeredis testing; local-Redis no-stamina convention (error-handling.md §4).
- READ `postgres-patterns` — index-every-WHERE, migration discipline, `$1` params, backwards-read.
- READ `python-layered-architecture` — new `libs/flows/topic_turns.py` placement (2 consuming
  projects → libs, PLACE rule 2), runner = feature-layer adapter, service owns composition.
- READ `python-design-patterns` — conductor = module with one class + callables registry
  (Strategy via dict of callables); no speculative abstraction.
- READ `mock-telegram-server` — supergroup mode, ChatState vs Tracker assertions, xdist-safe ids.
- READ `test-quality` — the hypothesis property edit (Task 3) and the concurrency tests (Task 11).
- READ `dry` SKILL + `cards-libs.md` + `cards-lab.md` (all shards) + `docs/system/dry-registry.md`
  + `docs/system/dry-symbols/libs.md`/`doctor.md`/`lab.md` — see REUSE ledger below.
- READ `dev-ai-brain` — Task 13 ships the brain rules per its lifecycle + interface-token gate.
- SKIP `fastapi-patterns` — no API route changes (main.py touches only the aiogram lifespan; routes untouched).
- SKIP `python-performance` — no new data-structure-heavy hot path (queue ops are O(1) Redis LIST;
  conductor state is small dicts); the perf constraint here is the Telegram group budget, already
  owned by `GroupSender` (untouched).
- SKIP `docker-patterns`/`docker-networking-images` — no deployment/compose change.
- SKIP webapp/js/ios skills — no webapp surface touched.
- `context7` — not needed: no NEW external library; the two external surfaces touched (aiogram FSM
  strategy/isolation, redis-py list ops) were verified at the INSTALLED packages (stronger than
  docs) — see the ledger.

## External-API verification ledger (dev-plan §3)

| Dep · surface | Proof |
|---|---|
| aiogram 3.29.1 `FSMStrategy.CHAT_TOPIC` + `apply_strategy` → `(chat, chat, thread)` | read at installed source `aiogram/fsm/strategy.py` this session (printed via `inspect.getsource`) |
| aiogram `FSMContextMiddleware` — isolation lock keyed by the SAME strategy-derived `StorageKey`; `CHAT_TOPIC` user_id-fallback branch exists | installed source `aiogram/fsm/middleware.py` printed this session |
| aiogram `RedisEventIsolation` `DEFAULT_REDIS_LOCK_KWARGS = {"timeout": 60}` | installed source `aiogram/fsm/storage/redis.py` printed this session |
| aiogram `StateFilter(None, BrainDialogSG)` — a `StatesGroup` class is a legal member (matches all its states) | installed source `aiogram/filters/state.py` printed this session |
| aiogram `Bot.me()` — cached alias for getMe (`self._me` memo) | installed source printed this session |
| redis-py asyncio `rpush(name, *values) -> int` (returns new length) · `lrange(name, start, end)` · `ltrim(name, start, end)` (keeps [start, end] inclusive → trim N consumed = `ltrim(key, n, -1)`) · `llen` · `expire` · `scan_iter(match, count)` · `unlink(*names)` | `inspect.signature` on installed `redis.asyncio.Redis` printed this session; same client family already exercised by `redis_session_store.py` |
| asyncio `Lock`/`create_task`+strong-ref set/`loop.time()` | stdlib; repo precedents `intake_batch.py`, `claude_runner.py` |
| claude-agent-sdk | NOT touched — `send()` signature unchanged; only the VALUE of its first arg changes (Task 4); pointer/`_active` keying read at `claude_process_manager.py:480–620` this session |
| hypothesis / pytest-asyncio / fakeredis | already-exercised repo surfaces; the edited property keeps the existing `@given/@settings` shape |
| No new pip dependency anywhere in this plan | — |

RED-fixture probes run at Plan time (live code, this session):
- `_resolve_silent_pass("[[SILENT: …\n…]]")` returns the RAW marker text (leak) — PROBE1 RED-CONFIRMED.
- Two concurrent `dispatch_one` for one `(contact_id, send_id)` call `dispatch_case` TWICE (mock
  pool, slow stub dispatcher) — PROBE2 RED-CONFIRMED.
- `main.py:138` is `FSMStrategy.USER_IN_TOPIC`; `apps/doctor/providers/operator.py:71` is
  `session_store=None`; `claude_runner.py:163` passes `chat_id` into `send()` — file:line reads.

## REUSE-CATALOG ledger (dev-plan §3)

catalog checked: cards read `cards-libs.md`, `cards-lab.md` (all shards at HEAD) + SKILL.md ladder
+ `docs/system/dry-registry.md` + `docs/system/dry-symbols/{libs,doctor,lab}.md`. Nearest
components: `apps.lab.features.board.intake_batch` (quiet-window burst collector — NOT merged:
extraction floor + DB-journal-not-Redis + per-consumer branching = wrong-abstraction tripwire;
verdict recorded on the new card), `libs.telegram.group_sender` (composed, untouched),
`libs.llm.capture.*` stack (composed via existing `capture_meta` seam),
`libs.flows.brain_dialog` (EXTENDED — new seam, DM path byte-identical). Build new:
`libs.flows.topic_turns` — the design's reuse probe (design §New components, run 2026-07-14,
772 raw matches, no queue/debounce/FIFO/conductor neighbour) covers every concept this plan
introduces (conductor, runner, rebuild, dispatch lock); no new concept beyond the design → no
re-run needed. Naming follows the dry glossary (`queue_key_for`, `build_*_runner`,
`resolve_*`, `ensure_*`).

## Clarify log (every ambiguity → resolution; NOTHING left open)

1. **Task slicing:** 16 tasks; the design's cut line applied — №11+№12 merge into one hygiene task
   (Task 14); №13 gets one sync task (Task 16); the dry card rides Task 2's commit.
2. **`TopicBatchRunner` return type:** design §4.2 typed it `Awaitable[None]` yet the worker needs
   the runner's verdict — resolved to `Awaitable[TurnOutcome]`; `TurnOutcome` (StrEnum:
   `POSTED | SILENT | REBUILD | DROPPED`) lives in `libs/flows/topic_turns.py` (the conductor's
   contract); `brain_dialog` imports it (one direction, no cycle).
3. **Worker vs confirm serialization:** ONE per-topic `asyncio.Lock` — the batch worker acquires
   it BLOCKING (waits); `submit_exclusive` try-acquires (returns False when held). The confirm coro
   re-checks `queue.size(key) > 0` at execution start (skip → `topic_confirm_skipped_stale`).
4. **Rebuild cap mechanics:** the conductor increments `rebuild_streak` per REBUILD outcome and
   loops; `BatchInfo.force_post` is True when `rebuild_streak > MAX_REBUILD_STREAK` — the conductor
   logs `brain_dialog_rebuild_streak_capped` (WARNING) once at that point and the runner passes
   `pending_input=None` (engine posts unconditionally).
5. **`pending_input` placement:** checked ONCE, after the silent-pass resolution and BEFORE the
   confirm-stash writes (`confirm_toast/facts/body` stay untouched on a discarded draft — design
   §4.3 «confirm stash untouched»).
6. **Outcome mapping in `run_topic_turn`:** normal post → `POSTED`; error-banner turn → `POSTED`
   (banner IS a visible answer; committing prevents a paid retry loop — grill №2); explicit silent
   pass → `SILENT`; stale-state discard (cancel race) → `DROPPED` (lines belonged to a cancelled
   dialog; commit); newer-lines discard → `REBUILD` (no trim).
7. **Group turns never enter `normalizing`/`committing`:** groups never block humans (§4.18-A6);
   the group dialog state stays `in_dialog` for the whole run; the engine's `_BRAIN_STATES`
   stale-check still guards the cancel race. The existing `set_state(in_dialog)` writes at the end
   of the shared body are harmless re-writes on the group path.
8. **Keyboard retirement (A4) moves to ENQUEUE time** for BOTH group adapters (the strip loop that
   `feed_input` runs stays for the DM producer; group runners must NOT re-strip).
9. **Capture identity under a topic-shared dialog:** FSM data gains `initiator_id` (the FIRST
   line's `from_id` at dialog entry); every `DialogMeta.initiator_id` and every
   `leave_claude_surface(operator_id=…)` on the doctor group path uses it — otherwise the
   Variant-A registry key `(surface, dialog_key, operator_id)` opened by writer A could never be
   closed by presser B. Lab adapter: same pattern.
10. **`urgent` (direct address):** `msg.reply_to_message.from_user.id == msg.bot.id` OR the text
    contains `@{username}` (case-insensitive; username from the cached `await bot.me()`). The «bot
    name token» is the `me.first_name` as a whole word. Helper `_is_direct_address` in each adapter.
11. **Batch prompt timestamps** come from each line's enqueue-time `ts` (Tashkent ISO string stored
    in `TopicLine`), NOT the run time — a batch may run seconds later; `speaker_prefix` gains
    `message_id` + optional `stamp`.
12. **`ToolContext.telegram_id` on a batch turn** = the batch's LAST line's `from_id` (most recent
    actor; used only for refusal logging on non-confirm turns — `record_response` is locked to the
    ✅ turn anyway).
13. **`record_response` does NOT re-check the presser's right** — the handler's D5 gate owns that;
    the tool verifies the CITED author (`authorized_by_message_id` → `ToolContext.speakers` →
    `resolve_verdict_actor`). The verdict payload does NOT gain new keys (design is silent →
    no invention): the audit trail is `clinician_id/kind` (cited author) + `created_by` (presser).
14. **Doctor 12 h idle sweep** (grill №6): `_run_doctor_topic_sweep_once.on_deleted` additionally
    resolves `DoctorOperatorProcessManager`, calls `stop_background(case_id)` +
    `await clear_memory(case_id)`, logs `doctor_topic_swept_memory_cleared` (INFO). The LAB 24 h
    sweep is deliberately NOT changed: a lab pointer under `send_id` resuming on a re-opened topic
    is the SAME girl's context (benign) and ages out by the 7 d TTL — recorded in the new spec.
15. **Orphaned FSM state of a swept topic:** Telegram thread ids are never reused per group; the
    orphaned `(chat, chat, thread)` state ages out via the RedisStorage 7 d TTL — recorded, no code.
16. **A queued batch whose topic died** (swept between enqueue and run): the runner re-resolves the
    case, gets None → `topic_batch_dropped_no_case` (WARNING, with the line texts — auditable) →
    returns `DROPPED` → commit. Startup recovery of such a queue converges the same way.
17. **`topic_runner_missing`** (a queue line whose `surface` has no registered runner — wiring bug):
    ERROR (error topic), worker breaks WITHOUT committing (lines survive for the fixed process).
18. **Handler DI ≤5:** the confirm handler needs the rights check → new
    `DoctorDialogService.verdict_actor_for(topic, telegram_id)` (the service already holds
    registry + registry_repo) — deps stay dialog · board · manager · conductor (4).
19. **Runner DI:** runners are closures capturing the APP container (registered in feature
    `setup(container)`); each batch opens ONE request scope (`scheduled_jobs` precedent) and
    resolves `Bot`, `BaseStorage` (provided as `AnyOf[RedisStorage, BaseStorage]` by
    `apps/call_bot/providers/storage.py::StorageProvider` at APP scope — resolved BY TYPE, no
    cross-project import), the dialog service and the process manager.
20. **`TopicTurnsProvider` blast radius:** `tests/libs/providers/test_libs_providers.py` pins
    `len == 10` AND the exact type list → Task 2 updates it to 11 + list entry.
    `tests/mock_server/e2e_harness.py` consumes `get_libs_providers()` unfiltered for this class →
    auto-includes; its `E2ETestProvider.redis` satisfies the new dep. All six hand-assembled
    containers that include doctor providers already provide fakeredis `Redis`
    (`e2e_harness.py`, `tests/apps/lab/providers/test_lab_providers.py`,
    `tests/apps/doctor/scenarios/test_doctor_dispatch_e2e.py`, `…/test_verdict_flow_e2e.py`,
    `tests/apps/doctor/providers/test_operator_provider.py`, `…/test_providers.py`) — verified by
    grep this session, so Task 4's `DoctorOperatorProvider` Redis dep reds nothing.
21. **Marker scrubber placement:** in the shared turn body, AFTER `split_photo_line` + the photo
    whitelist branch, BEFORE the empty-body fallback — the five well-formed marker splits run
    first; the scrubber removes only malformed/duplicate fragments. Scrubbed prefixes: `[[SILENT:`,
    `[[TOAST:`, `[[FACTS:`, `[[PHOTO:` (design's four; `[[CONFIRM]]` keeps its structural contract).
22. **Citation-code inlining scope (hit-by-hit review done at Plan):** inline the ф4-design/plan
    codes — `Grill-1/3/5` (map to the SURVIVING parent §5.1/5.3/5.5), `T8/T9/T10/T12`, `C7/C13`,
    lone `D6` in `delivery.py:1`. KEEP `G1..G10` (documented in the living `verdict.md`), `C26`
    (live name in the parent + ф5а design), `F-Z8a`/`F-Z4a` (acceptance-packet cross-refs still
    used by ф5а docs), `K-6` (brain-acceptance playbook term).
23. **E2E timeout markers:** exactly 7 unmarked modules at HEAD (re-verified by grep this session —
    matches the design's list); the drift-lock walks `tests/apps/*/scenarios/test_*.py` +
    `tests/mock_server/tests/test_e2e*.py` (glob currently empty — class-closing).
24. **Migration count:** `tests/libs/test_migrate_fresh_db.py:77` pins `applied == 39` → Task 5
    bumps to 41. Apply order proof: `db/migrate.py::MIGRATION_NAMESPACES` order is
    call_bot → potential → lab → conduit → doctor, so `call_bot/023` (creates
    `call_bot.doctor_groups`) exists before `doctor/002` FKs it on a fresh DB (precedent:
    `doctor/001` already FKs call_bot tables).
25. **`get_or_create` + existing rows:** `get_or_create(contact_id, doctor_id, group_db_id=…)`
    writes the column on INSERT; `ON CONFLICT DO NOTHING` leaves an existing row — the migration
    backfill covers pre-existing rows; readers keep a NULL fallback forever (backwards-read,
    database.md §19; the column stays nullable).
26. **Conductor shutdown:** provider `yield`s the conductor then `await conductor.shutdown()` —
    cancels timer + worker tasks (queued lines survive in Redis; the startup flush re-runs them).
27. **`waited_s`:** measured from the topic's first-buffered-line arm time (`loop.time()`); `0.0`
    for urgent flushes and startup recovery.
28. **Existing doctor/lab handler tests** call handlers directly with hand-built `FSMContext` —
    the re-key does not break them mechanically; each adapter task rewrites its own tests to the
    new enqueue/runner split and flips key fixtures to the CHAT_TOPIC shape
    (`user_id == chat_id`) so they mirror production keys honestly.
29. **`_pending`/`cancel_pending` and group turns:** group turns are AWAITED inside the worker (no
    `fire_and_forget_stream`), so `leave_claude_surface`'s `cancel_pending(tid)` is a no-op there —
    a cancel racing a worker turn is handled by the engine's stale-state discard (design §4.5);
    `stop_background` still kills the CLI via `_active` (now correctly keyed by Task 4).
30. **`config_for_db_id`/`duty_for` semantics:** `config_for_db_id(group_db_id)` returns the
    `DoctorGroupConfig` whose `group_db_id` matches; `duty_for(doctor_id, group_db_id)` returns the
    doctor's duty row IN that group. Callers prefer the case's `group_db_id`, fall back to the
    first-duty methods when it is NULL.

## Norms & safeguards

- Naming: `snake_case` events (`topic_line_enqueued`), dry-glossary shapes (`queue_key_for`,
  `build_doctor_batch_runner`), no abbreviations.
- Every new value type: frozen `@dataclass(slots=True)`; closed string sets: `StrEnum`; interfaces:
  `type X = Callable[...]` aliases; absence: `| None`.
- Supervised tasks ONLY: strong-ref set + `add_done_callback` logging ERROR (error-handling.md §7).
- Narrow catches: Telegram degrade-catches include `TelegramNetworkError`+`TelegramServerError`
  where failure must not kill a task (error-handling.md §5); `contextlib.suppress(TelegramBadRequest)`
  for retire-keyboard 400s (the `_edit_message`-style narrow contract).
- Invariants that must never break: DM producer behaviour byte-identical; a human line is NEVER
  dropped (queue before ack; peek-then-commit); rights verified in CODE by ids; no model-supplied
  ids ever trusted; `[[…]]` markers never reach a human.

## Task graph

| # | Task | Depends on | Parallel |
|---|---|---|---|
| 1 | FSM re-key `CHAT_TOPIC` + test key helper + drift-lock | — | |
| 2 | `libs/flows/topic_turns.py` + provider + dry card | — | [P] with 1 |
| 3 | Engine seam: `run_topic_turn` + marker scrubber | 2 | |
| 4 | Session keying: `run_once(tid=…)` + doctor memory + sweep clear | — | [P] with 1–3 |
| 5 | Migration wave + two-group routing readers | — | [P] with 1–4 |
| 6 | Doctor enqueue-only handlers | 1, 2 | |
| 7 | Doctor batch runner + batched prompt | 3, 4, 6 | |
| 8 | B1/B2 tool code: citation verification | 5 | [P] with 6–7 |
| 9 | Doctor confirm: D5 press gate + off-handler | 7, 8 | |
| 10 | Lab adapter on the conductor | 3, 4 | after 9 (pattern reuse) |
| 11 | Dispatch concurrency lock | — | [P] anytime |
| 12 | `main.py` lifespan refactor + startup flush | 2 | |
| 13 | Brain rules + eval probes (`dev-ai-brain`) | 7, 8, 9, 10 | |
| 14 | Hygiene: citation inlining + E2E timeout markers + drift-lock | — | [P] anytime |
| 15 | E2E rework: doctor + lab scenarios over the conductor | 9, 10, 12 | |
| 16 | Knowledge sync (`dev-system-spec` + registries) | all | last |

---

### Task 1: Global FSM re-key `USER_IN_TOPIC` → `CHAT_TOPIC`

**Files:**
- Modify: `main.py:138` (`create_dp`)
- Modify: `tests/mock_server/helpers.py` (add `topic_storage_key`)
- Modify: `tests/libs/flows/conftest.py:33`, `tests/libs/flows/test_text_step.py:104`,
  `tests/apps/ad_telegram/features/intake/test_flow.py:75` (flip literal)
- Test: `tests/apps/call_bot/test_main.py` (drift-lock, new test)

**Interfaces — Produces:** `topic_storage_key(chat_id: int, thread_id: int | None, bot_id: int = _BOT_ID_FOR_TEST) -> StorageKey`
(the CHAT_TOPIC key shape `StorageKey(bot_id, chat_id=chat_id, user_id=chat_id, thread_id=thread_id)`)
— used by Tasks 7, 10, 15 test fixtures.

- [ ] **Step 1: failing drift-lock test** — append to `tests/apps/call_bot/test_main.py`:

```python
def test_create_dp_uses_chat_topic_strategy() -> None:
    """ф5а D1: group dialog state is topic-shared. DM keys are byte-identical
    (chat == user in private) — a 'helpful' revert to USER_IN_TOPIC would split
    every group topic back into per-user dialog states."""
    from aiogram.fsm.storage.memory import MemoryStorage
    from aiogram.fsm.strategy import FSMStrategy

    from main import create_dp

    dp = create_dp(storage=MemoryStorage())
    assert dp.fsm.strategy is FSMStrategy.CHAT_TOPIC
```

> **Execute amendment (T1):** aiogram 3.29.1 exposes the strategy at
> `dp.fsm.strategy` (on the `FSMContextMiddleware`), NOT `dp.fsm_strategy` —
> verified via `dir(Dispatcher(...))` at the installed source this session. The
> assertion above is corrected; behaviour/approach unchanged.

- [ ] **Step 2:** `pytest tests/apps/call_bot/test_main.py -k chat_topic -q` → FAIL
  (`USER_IN_TOPIC is not CHAT_TOPIC`). (RED proven at Plan: `main.py:138` reads `USER_IN_TOPIC`.)
- [ ] **Step 3: implement** — in `create_dp`:

```python
    dp = Dispatcher(
        storage=storage,
        # ф5а D1: CHAT_TOPIC — in a private chat chat_id == user_id, so every DM
        # surface keeps byte-identical storage keys; in a GROUP the dialog state
        # is deliberately topic-shared (the only group StatesGroup is
        # BrainDialogSG — many writers drive ONE dialog, §4.18-A3), and
        # events_isolation serializes handlers per TOPIC on the same key. A
        # future group surface needing per-user flows must build its own keyed
        # FSMContext instead of reverting this strategy.
        fsm_strategy=FSMStrategy.CHAT_TOPIC,
        events_isolation=isolation,
    )
```

- [ ] **Step 4:** add to `tests/mock_server/helpers.py` (below `seed_fsm_state`):

```python
def topic_storage_key(
    chat_id: int,
    thread_id: int | None,
    bot_id: int = _BOT_ID_FOR_TEST,
) -> StorageKey:
    """The CHAT_TOPIC storage key of a group topic (ф5а D1): the dispatcher
    keys group dialog state by (chat, chat, thread) — user_id IS chat_id. A
    group test that seeds/reads FSM state through a (chat, user) key would
    silently address a context production no longer writes."""
    return StorageKey(
        bot_id=bot_id, chat_id=chat_id, user_id=chat_id, thread_id=thread_id
    )
```

- [ ] **Step 5:** flip the three hand-built dispatcher literals to
  `fsm_strategy=FSMStrategy.CHAT_TOPIC` (they exercise DM shapes — identical keys — the flip keeps
  them honest mirrors): `tests/libs/flows/conftest.py:33`, `tests/libs/flows/test_text_step.py:104`,
  `tests/apps/ad_telegram/features/intake/test_flow.py:75`.
- [ ] **Step 6:** `pytest tests/apps/call_bot/test_main.py tests/libs/flows tests/apps/ad_telegram -q` → PASS.
- [ ] **Step 7: commit** (separate add/commit Bash calls):

```bash
git add main.py tests/mock_server/helpers.py tests/libs/flows/conftest.py tests/libs/flows/test_text_step.py tests/apps/ad_telegram/features/intake/test_flow.py tests/apps/call_bot/test_main.py
git commit -m "feat(ф5а T1): global CHAT_TOPIC re-key + topic_storage_key helper + strategy drift-lock" -- main.py tests/mock_server/helpers.py tests/libs/flows/conftest.py tests/libs/flows/test_text_step.py tests/apps/ad_telegram/features/intake/test_flow.py tests/apps/call_bot/test_main.py
```

**DoD:** drift-lock green; full DM suites (`tests/apps/potential`, `tests/apps/call_bot`,
`tests/apps/qa`, `tests/apps/ad_telegram`) green unchanged. Risk: a hidden per-user group flow —
none exists (grep of every `StatesGroup` this session: the only group-chat StatesGroup is
`BrainDialogSG`). Rollback: revert the one enum literal.

---

### Task 2: Topic-turn engine — `libs/flows/topic_turns.py` + DI

**Files:**
- Create: `libs/flows/topic_turns.py`
- Create: `libs/providers/topic_turns.py`
- Modify: `libs/providers/__init__.py` (manual registration — DI §6)
- Modify: `tests/libs/providers/test_libs_providers.py` (10 → 11 + type list)
- Modify: `.claude/skills/dry/cards-libs.md` (new card + Contents line — same commit, dry mandate)
- Test: `tests/libs/flows/test_topic_turns.py` (new)

**Interfaces — Produces (exact, used by Tasks 3, 6–10, 12, 15):**

```python
class TurnOutcome(StrEnum):
    POSTED = "posted"; SILENT = "silent"; REBUILD = "rebuild"; DROPPED = "dropped"

@dataclass(frozen=True, slots=True)
class TopicKey:
    chat_id: int
    thread_id: int | None
    @property
    def slot(self) -> int: ...          # thread_id or 0

@dataclass(frozen=True, slots=True, kw_only=True)
class TopicLine:
    message_id: int; from_id: int; text: str; surface: str; ts: str
    reply_to_message_id: int | None = None; reply_quote: str | None = None
    def dump(self) -> str: ...
    @classmethod
    def load(cls, raw: str) -> "TopicLine": ...

@dataclass(frozen=True, slots=True)
class BatchInfo:
    waited_s: float
    rebuild_streak: int
    @property
    def force_post(self) -> bool: ...   # rebuild_streak > MAX_REBUILD_STREAK

type TopicBatchRunner = Callable[
    [TopicKey, tuple[TopicLine, ...], BatchInfo], Awaitable[TurnOutcome]
]

def queue_key_for(key: TopicKey) -> str: ...  # f"brain_dialog:q:{chat_id}:{slot}"

class TopicTurnQueue:                    # Redis ops ONLY
    def __init__(self, redis: Redis) -> None: ...
    async def push(self, key: TopicKey, line: TopicLine) -> int: ...   # RPUSH+EXPIRE, returns len
    async def peek(self, key: TopicKey, limit: int) -> tuple[TopicLine, ...]: ...
    async def commit(self, key: TopicKey, n: int) -> None: ...         # LTRIM n..-1
    async def size(self, key: TopicKey) -> int: ...
    async def scan_pending(self) -> list[TopicKey]: ...                # SCAN by prefix

QUIET_WINDOW_S = 3.0; MAX_BATCH_WAIT_S = 15.0; MAX_BATCH_LINES = 20; MAX_REBUILD_STREAK = 2

class TopicTurnConductor:                # process-local timers/locks BY DESIGN (D2)
    def __init__(self, queue: TopicTurnQueue) -> None: ...
    @property
    def queue(self) -> TopicTurnQueue: ...
    def register_runner(self, surface: Surface, runner: TopicBatchRunner) -> None: ...
    async def submit(self, key: TopicKey, line: TopicLine, *, urgent: bool = False) -> None: ...
    def submit_exclusive(
        self, key: TopicKey, coro_factory: Callable[[], Awaitable[None]]
    ) -> bool: ...
    async def flush_pending_on_startup(self) -> None: ...
    async def shutdown(self) -> None: ...
```

**Implementation contract (write exactly this behaviour):**
- Module docstring records D2 verbatim: Redis LIST = restart-safe lines (parent Grill 4);
  timers/locks/workers process-local ON PURPOSE («a lock must die with the process that holds
  it — a Redis run-flag would add the stuck-topic failure mode a crash-released asyncio lock
  cannot have»; single process is architecture-LOCKED, `main.md`). Peek-then-commit: trim ONLY
  after the turn posted/silent/dropped; crash mid-turn → the batch re-runs on restart
  (at-least-once: a duplicated brain reply over a lost human line — grill №1/№2).
- `submit`: `n = await queue.push(...)` (RPUSH returns the new length — no extra await), then log
  `topic_line_enqueued` (INFO: `chat_id, thread_id, message_id, surface, urgent, queue_len`) and
  arm the debounce with NO await between check and set (single-threaded loop): record
  `_first_at.setdefault(key, loop.time())`, set
  `_deadline[key] = min(now + QUIET_WINDOW_S, _first_at[key] + MAX_BATCH_WAIT_S)`;
  `urgent or n >= MAX_BATCH_LINES` → cancel the topic's timer and `_ensure_worker(key)` now;
  else spawn ONE timer task per topic if absent (supervised) that sleeps until `_deadline[key]`
  (re-reading it each wake — later submits extend it), then pops the timing state and calls
  `_ensure_worker(key)`.
- `_ensure_worker(key)`: if a live worker task for the key exists → return; else spawn supervised
  `_worker(key)`. All spawned tasks: module-pattern strong-ref set + done-callback that logs
  `topic_turns_task_failed` (ERROR, exc_info) — error-handling.md §7.
- `_worker(key)`: `async with self._lock(key):` then loop: `lines = await queue.peek(key,
  MAX_BATCH_LINES)`; empty → break; `runner = self._runners.get(lines[0].surface)`; missing →
  `logger.error("topic_runner_missing", surface=…, chat_id=…, thread_id=…)` + break (NO commit —
  clarify 17); log `topic_batch_started` (INFO: `chat_id, thread_id, size, waited_s,
  rebuild_streak`); `outcome = await runner(key, lines, info)`; `REBUILD` → `streak += 1`, if
  `streak > MAX_REBUILD_STREAK` log `brain_dialog_rebuild_streak_capped` (WARNING) once, loop
  (peek returns old+new lines); else `await queue.commit(key, len(lines))`, `streak = 0`, loop.
  A runner raise is caught per-batch: `logger.exception("topic_batch_failed", …)` + break without
  commit (restart-safe retry; the engine's own last-resort guard makes this path near-unreachable).
- `submit_exclusive`: `lock = self._lock(key)`; `if lock.locked(): return False`; spawn supervised
  task `async with lock: await coro_factory()`; return True.
- `flush_pending_on_startup`: for each `scan_pending()` key: log `topic_queue_recovered` (INFO,
  `chat_id, thread_id, size`) + `_ensure_worker(key)` (waited_s starts at 0.0).
- `shutdown`: cancel every timer/worker task, `await asyncio.gather(*, return_exceptions=True)`.
- `scan_pending` parses keys with `rsplit(":", 2)` (chat ids are negative — never `split(":")`).
- Per-key dicts (`_locks`, `_first_at`, `_deadline`, `_timers`, `_workers`) are pruned when the
  worker exits with an empty queue and the lock is un-contended (the `intake_batch` bounded-dict
  precedent is unnecessary here — topics are far fewer than sends; prune-on-idle suffices).

`libs/providers/topic_turns.py`:

```python
"""TopicTurnsProvider — APP-scope conductor + queue (ф5а §4.2).

Manual registration in get_libs_providers() (DI §6 — libs providers never
auto-register)."""

from __future__ import annotations

from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from redis.asyncio import Redis

from libs.flows.topic_turns import TopicTurnConductor, TopicTurnQueue


class TopicTurnsProvider(Provider):
    @provide(scope=Scope.APP)
    def queue(self, redis: Redis) -> TopicTurnQueue:
        return TopicTurnQueue(redis)

    @provide(scope=Scope.APP)
    async def conductor(
        self, queue: TopicTurnQueue
    ) -> AsyncIterator[TopicTurnConductor]:
        conductor = TopicTurnConductor(queue)
        yield conductor
        # Timers/locks die with the process BY DESIGN (D2); queued lines
        # survive in Redis — the startup flush re-runs them.
        await conductor.shutdown()
```

- [ ] **Step 1: failing tests** — `tests/libs/flows/test_topic_turns.py` (new; `FakeRedis(
  decode_responses=True)` per test, monkeypatch `QUIET_WINDOW_S`/`MAX_BATCH_WAIT_S` via
  `monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.01)`; module import will fail first —
  trivially red). Write AT LEAST these tests (full AAA bodies; `structlog.testing.capture_logs`
  for event assertions):
  - `test_push_peek_commit_roundtrip_and_ttl` — push 3 lines, peek returns them in order as
    `TopicLine`s, `commit(2)` leaves 1, `size == 1`; `await redis.ttl(queue_key_for(key)) > 0`.
  - `test_quiet_window_batches_a_burst_into_one_runner_call` — 3 rapid submits → exactly ONE
    runner call with 3 lines (runner returns `POSTED`); queue empty after.
  - `test_urgent_flushes_immediately` — `urgent=True` runs without waiting the window.
  - `test_line_landing_mid_run_is_never_dropped_and_runs_after` — runner sleeps; submit during
    run → second runner call carries the late line (FIFO, no parallel run: assert max concurrent
    runner entries == 1 via a counter).
  - `test_rebuild_loops_with_old_plus_new_lines_then_caps` — runner returns `REBUILD` twice then
    `POSTED`; second call sees old+new lines; `force_post` True on the call after the cap;
    `brain_dialog_rebuild_streak_capped` WARNING logged once.
  - `test_submit_exclusive_returns_false_while_a_run_is_in_flight`.
  - `test_crash_before_commit_replays_the_batch_on_startup_flush` — runner raises on first call;
    lines still in Redis; `flush_pending_on_startup` re-runs them (`topic_queue_recovered` logged).
  - `test_runner_missing_logs_error_and_preserves_the_queue`.
  - `test_restart_survival` — a NEW `TopicTurnQueue` over the same `FakeServer` sees the lines.
  - `test_negative_chat_id_key_roundtrip_via_scan_pending`.
- [ ] **Step 2:** `pytest tests/libs/flows/test_topic_turns.py -q` → FAIL (ImportError).
- [ ] **Step 3:** implement `libs/flows/topic_turns.py` per the contract above, then the provider,
  then append `TopicTurnsProvider()` to `get_libs_providers()` (with the DI §6 comment) and update
  `tests/libs/providers/test_libs_providers.py`: `len == 11`, insert `TopicTurnsProvider` into the
  expected type list (after `UnseenProvider`), import it.
- [ ] **Step 4:** `pytest tests/libs/flows/test_topic_turns.py tests/libs/providers -q` → PASS.
- [ ] **Step 5:** write the dry card in `.claude/skills/dry/cards-libs.md` — Contents line
  `- \`libs.flows.topic_turns\` — per-topic Redis line queue + debounce/FIFO conductor` + a card
  (Use when: ANY group surface needs many-writers batching/FIFO; Extension points: `register_runner`
  per surface, `submit_exclusive` for confirm-class exclusive work; NOT for / do not merge with:
  `apps.lab.features.board.intake_batch` — file-pack UX collector, DB-journal durability,
  per-consumer branching = wrong abstraction (recorded verdict, design §2); Example: the doctor
  runner registration). Card scope line stamped with the commit sha AFTER Step 6's commit is made —
  use the T2 commit itself (`verified <sha>` may cite the previous commit's sha of the module files;
  stamp with `git rev-parse --short HEAD` right before committing).
- [ ] **Step 6:** `uv run ruff check libs/flows/topic_turns.py libs/providers/topic_turns.py` clean;
  commit:

```bash
git add libs/flows/topic_turns.py libs/providers/topic_turns.py libs/providers/__init__.py tests/libs/flows/test_topic_turns.py tests/libs/providers/test_libs_providers.py .claude/skills/dry/cards-libs.md
git commit -m "feat(ф5а T2): topic_turns engine — Redis queue + debounce/FIFO conductor + APP provider + dry card" -- libs/flows/topic_turns.py libs/providers/topic_turns.py libs/providers/__init__.py tests/libs/flows/test_topic_turns.py tests/libs/providers/test_libs_providers.py .claude/skills/dry/cards-libs.md
```

**DoD:** all Step-1 tests green; provider resolvable in a container of
`[InfraProvider-like Redis stub, TopicTurnsProvider]`. Risk: timer drift under xdist — all timing
tests use monkeypatched ≤0.01 s windows and `asyncio.wait_for(..., timeout=5)`, never real sleeps
beyond that. Rollback: module is new — delete + revert the two provider-list lines.

---

### Task 3: Engine seam — `run_topic_turn` + engine-wide marker scrubber

**Files:**
- Modify: `libs/flows/brain_dialog.py`
- Modify: `tests/libs/flows/test_brain_dialog_silent.py` (property drops its leak filter)
- Test: `tests/libs/flows/test_brain_dialog_topic_turn.py` (new)

**Interfaces — Produces:**

```python
def scrub_marker_fragments(text: str, log_extra: dict[str, Any]) -> str
async def run_topic_turn(
    deps: BrainTurnDeps, *,
    prompt: str,
    tool_context: ToolContext,
    log_extra: dict[str, Any],
    pending_input: Callable[[], Awaitable[bool]] | None,
) -> TurnOutcome
```

**Consumes:** `TurnOutcome` from Task 2. **DM path stays byte-identical:** `feed_input`/`_turn_task`
signatures and behaviour unchanged (`_turn_task_body` gains OPTIONAL kwargs defaulting to the
current behaviour and a return value the DM callers ignore).

**Implementation contract:**
- `_turn_task_body` gains `pending_input: Callable[[], Awaitable[bool]] | None = None` and returns
  `TurnOutcome`: stale-state discard → `DROPPED`; error/empty branch (banner) → `POSTED`; silent
  pass → `SILENT`; after the silent resolution and BEFORE `split_confirm_sentinel`: if
  `pending_input is not None and await pending_input()` → log `brain_dialog_turn_rebuilt` (INFO,
  `reply_len=len(final_text)`, **log_extra) and return `REBUILD` (nothing posted, confirm stash
  untouched); normal completion → `POSTED`.
- `scrub_marker_fragments` (module-level, pure + one WARNING): drops any line whose stripped form
  starts with one of `[[SILENT:`/`[[TOAST:`/`[[FACTS:`/`[[PHOTO:`; when such a line does NOT end
  with `]]`, also drops every following line up to and INCLUDING the first that ends with `]]`;
  logs `brain_dialog_marker_scrubbed` (WARNING, **log_extra) once when anything was dropped.
  Called in `_turn_task_body` after the `split_photo_line` + whitelist branch, before the
  empty-body fallback: `body = scrub_marker_fragments(body, log_extra)`.
- `run_topic_turn`: composes `OUTPUT-LANGUAGE` header exactly like `feed_input`
  (`lang = deps.output_language or current_lang()`), opens capture via `_open_capture(deps)`, and
  AWAITS `_turn_task_body(...)` under the same last-resort guard shape as `_turn_task` — except it
  does NOT touch busy states (group dialogs never content-block; state stays `in_dialog`): on an
  unexpected raise → `logger.exception("brain_dialog_turn_failed")`, best-effort
  `_send_banner(deps, FlowPrompts.brain_could_not_process(), None)`, return `TurnOutcome.POSTED`.
  It never calls `fire_and_forget_stream` — the worker task IS the supervision.

- [ ] **Step 1: failing tests** — `tests/libs/flows/test_brain_dialog_topic_turn.py`, reusing the
  harness shape of `tests/libs/flows/test_brain_dialog.py` (MemoryStorage `FSMContext` at
  `StorageKey(bot_id=1, chat_id=-100500, user_id=-100500, thread_id=7)`, `deps` with
  `DialogTarget(chat_id=-100500, thread_id=7)`, `run_once` patched):
  - `test_rebuild_discards_the_draft_and_posts_nothing` — `pending_input` returns True →
    `REBUILD`; bot.send_* never called; `confirm_toast` absent from FSM data;
    `brain_dialog_turn_rebuilt` logged.
  - `test_posted_turn_returns_posted_and_sends` — pending False → `POSTED`, one reply sent, ids
    appended, state `in_dialog`.
  - `test_silent_pass_returns_silent`.
  - `test_error_turn_posts_banner_and_returns_posted`.
  - `test_stale_state_discard_returns_dropped` (state cleared before the reply lands).
  - `test_pending_check_runs_before_confirm_stash` — a confirm reply + pending True → FSM data has
    NO `confirm_body`.
  - Scrubber units (parametrized): split `[[SILENT:` … `]]` across lines → dropped + WARNING;
    a second `[[TOAST: …]]` whole line (the first already consumed) → dropped; clean text →
    byte-identical, no WARNING.
- [ ] **Step 2:** `pytest tests/libs/flows/test_brain_dialog_topic_turn.py -q` → FAIL
  (ImportError: `run_topic_turn`). The scrubber leak is RED-proven at Plan (PROBE1).
- [ ] **Step 3:** implement per the contract.
- [ ] **Step 4:** update `tests/libs/flows/test_brain_dialog_silent.py`: delete the «KNOWN GAP»
  comment block and the `"\n" not in r` clause of `_REASON` is KEPT (a reason is still one line by
  contract) — instead ADD a property pinning the closure:

```python
@given(_MARKER_FREE, st.text(min_size=1, max_size=40).filter(lambda r: "]]" not in r))
@settings(max_examples=200, deadline=None)
def test_a_split_marker_never_reaches_a_human(body: str, reason: str) -> None:
    """ф5а carried finding 1: an UNTERMINATED `[[SILENT:` start (e.g. the reason
    wrapped onto a second line) is scrubbed by the engine-wide pass — the raw
    marker can no longer reach a person on ANY surface."""
    from libs.flows.brain_dialog import scrub_marker_fragments

    leaked = f"[[SILENT: {reason}\n...continuation]]\n{body}"
    out = scrub_marker_fragments(leaked, {})
    assert "[[SILENT:" not in out
```

  and rewrite the KNOWN-GAP comment to state the scrubber now closes it (pointer to
  `scrub_marker_fragments`).
- [ ] **Step 5:** `pytest tests/libs/flows -q` → PASS (producer/lab engine tests untouched and
  green — the byte-identical DM guarantee).
- [ ] **Step 6: commit**

```bash
git add libs/flows/brain_dialog.py tests/libs/flows/test_brain_dialog_topic_turn.py tests/libs/flows/test_brain_dialog_silent.py
git commit -m "feat(ф5а T3): run_topic_turn seam (rebuild-before-send) + engine-wide marker scrubber" -- libs/flows/brain_dialog.py tests/libs/flows/test_brain_dialog_topic_turn.py tests/libs/flows/test_brain_dialog_silent.py
```

**DoD:** new seam tested for all four outcomes; hypothesis property proves no marker fragment
survives; `tests/libs/flows` + `tests/apps/potential` fully green. Risk: accidental DM behaviour
drift — guarded by the untouched existing `test_brain_dialog*.py` suites. Rollback: the seam is
additive; revert the file.

---

### Task 4: Session keying — `run_once(tid=…)`, doctor memory, sweep clear

**Files:**
- Modify: `libs/llm/engine/claude_runner.py` (`run_once` gains `tid`)
- Modify: `libs/flows/brain_dialog.py` (both `run_once` calls pass `tid=deps.dialog_key`)
- Modify: `libs/llm/engine/redis_session_store.py` (`type Surface` gains `"doctor"`)
- Modify: `libs/llm/engine/normalizer_surface.py` (`build_doctor_operator_config`:
  `memory_namespace="doctor"` + docstring fix)
- Modify: `apps/doctor/providers/operator.py` (Redis dep + `RedisSessionStore` + docstring fix)
- Modify: `scheduled_jobs.py` (`_run_doctor_topic_sweep_once` clears doctor memory)
- Test: `tests/libs/llm/engine/test_claude_runner.py`, `tests/apps/doctor/providers/test_operator_provider.py`,
  NEW `tests/apps/doctor/scenarios/test_doctor_sweep_job.py`, `tests/libs/flows/test_brain_dialog.py` (one assertion)

**Interfaces — Produces:** `run_once(bot, chat_id, process_manager, prompt, *, remember=True,
tool_context=None, message_thread_id=None, capture=None, tid: int | None = None)` — `tid` keys the
manager session (`send()`'s first arg, i.e. the pointer `claude:sid:{surface}:{tid}`, `_active`,
`stop()`); default `None` → `chat_id` (every existing DM caller behaviour-identical).

- [ ] **Step 1: failing tests**
  - `tests/libs/llm/engine/test_claude_runner.py` — add:

```python
async def test_run_once_keys_the_session_by_tid_not_chat_id() -> None:
    """ф5а §4.4 live-defect fix: for a group dialog the session pointer must be
    keyed by the DIALOG (case/send id), never the group chat id — otherwise every
    topic of one group shares one session and clear_memory clears a key that was
    never written."""
    bot = AsyncMock()
    bot.send_message.return_value = MagicMock(message_id=1)
    mgr = MagicMock()
    seen: list[int] = []

    async def fake_send(tid: int, prompt: str, **kwargs: Any) -> Any:
        seen.append(tid)
        yield StreamEvent(kind="end", text="ok")

    mgr.send = fake_send
    await claude_runner.run_once(bot, -100500, mgr, "p", tid=42)
    assert seen == [42]

async def test_run_once_defaults_tid_to_chat_id() -> None:
    ...  # same harness, no tid kwarg, assert seen == [777] for chat_id=777
```

  - `tests/libs/flows/test_brain_dialog.py` — in one existing `feed_input` test that patches
    `run_once`, add `assert feed_run_once.await_args.kwargs["tid"] == deps.dialog_key`.
  - `tests/apps/doctor/providers/test_operator_provider.py` — extend the resolution test:

```python
        manager = await container.get(DoctorOperatorProcessManager)
        store = manager.session_store
        assert store is not None            # ф5а D6: the doctor holds memory now
        assert store._surface == "doctor"   # the new namespace literal
```

  - NEW `tests/apps/doctor/scenarios/test_doctor_sweep_job.py` — mirror the
    `tests/apps/lab/scenarios/test_lab_sweep_job.py` harness (a `FastAPI`-shaped stub object with
    `app.state.dishka_container` over a small mock container: `TopicService` whose `sweep()`
    invokes `on_deleted` for one `OverdueTopic(key="case:11", …)`, `DoctorBoardService`,
    `DoctorCaseRepository`, `DoctorRegistry`, and `AsyncMock(spec=DoctorOperatorProcessManager)`
    with `stop_background = MagicMock()`): drive `_run_doctor_topic_sweep_once(app)`; assert
    `manager.stop_background` called with `11`, `manager.clear_memory` awaited with `11`, and
    `doctor_topic_swept_memory_cleared` logged. (NOTE: `tests/test_scheduled_jobs.py` pins only
    cron triggers — the sweep BODY has no job-level test at HEAD; this file adds it.)
- [ ] **Step 2:** run the four files → FAIL (`unexpected keyword 'tid'`, `session_store is None`,
  missing clear).
- [ ] **Step 3: implement**
  - `claude_runner.run_once`: add `tid: int | None = None` to the signature;
    `session_tid = tid if tid is not None else chat_id`; pass `session_tid` as `send()`'s first
    arg (placeholder/animation/deletes keep using `chat_id` — they address the CHAT). Docstring
    gains one line: `tid` keys the manager session (pointer/_active/stop); None → chat_id.
  - `brain_dialog.py`: both `run_once(...)` calls gain `tid=deps.dialog_key`.
  - `redis_session_store.py`: `type Surface = Literal["qa", "norm", "lab", "doctor"]`.
  - `normalizer_surface.build_doctor_operator_config`: add `memory_namespace="doctor"`; replace
    the «the live interrogation rides the process itself» docstring sentence with «the live
    interrogation resumes through the Redis session store (namespace "doctor", keyed by the
    dialog's case id) — the engine is process-per-question; resume happens ONLY via a store».
  - `apps/doctor/providers/operator.py`: `operator_manager(self, settings, operator_pool,
    recorder, redis: Redis)`; construct
    `session_store=RedisSessionStore(redis, surface="doctor")`; fix the module docstring the same
    way (imports: `from redis.asyncio import Redis`,
    `from libs.llm.engine.redis_session_store import RedisSessionStore`).
  - `scheduled_jobs._run_doctor_topic_sweep_once`: resolve
    `manager = await request.get(DoctorOperatorProcessManager)` (lazy import
    `from apps.doctor.providers.operator import DoctorOperatorProcessManager` beside the other
    lazy imports); in `on_deleted` after `mark_topic_swept`:

```python
            # ф5а grill №6: the doctor holds session memory now — a swept topic
            # must not leave a resumable interrogation behind (the next dialog
            # on the same case would resume a stale session).
            manager.stop_background(case_id)
            await manager.clear_memory(case_id)
            logger.info("doctor_topic_swept_memory_cleared", case_id=case_id)
```

- [ ] **Step 4:** `pytest tests/libs/llm/engine tests/libs/flows tests/apps/doctor -q` → PASS.
  `leave_claude_surface` terminal-path enumeration
  (verified this session): doctor confirm `handlers.py:239`, doctor cancel `handlers.py:294`,
  the 12 h idle sweep (closed by THIS task); lab confirm/cancel; qa tab; producer ×2;
  text_input_cli — all now consistent with the tid keying.
- [ ] **Step 5: commit**

```bash
git add libs/llm/engine/claude_runner.py libs/flows/brain_dialog.py libs/llm/engine/redis_session_store.py libs/llm/engine/normalizer_surface.py apps/doctor/providers/operator.py scheduled_jobs.py tests/libs/llm/engine/test_claude_runner.py tests/libs/flows/test_brain_dialog.py tests/apps/doctor/providers/test_operator_provider.py tests/apps/doctor/scenarios/test_doctor_sweep_job.py
git commit -m "fix(ф5а T4): session keyed by dialog_key (run_once tid) + doctor Redis memory + sweep clears it" -- libs/llm/engine/claude_runner.py libs/flows/brain_dialog.py libs/llm/engine/redis_session_store.py libs/llm/engine/normalizer_surface.py apps/doctor/providers/operator.py scheduled_jobs.py tests/libs/llm/engine/test_claude_runner.py tests/libs/flows/test_brain_dialog.py tests/apps/doctor/providers/test_operator_provider.py tests/apps/doctor/scenarios/test_doctor_sweep_job.py
```

**DoD:** DM callers untouched (their suites green); doctor manager holds a `"doctor"` store; the
lab composer's cross-topic contamination path dead (pointer now written under `send.id`). Risk:
any hand-assembled container with doctor providers missing `Redis` — all six provide fakeredis
(clarify 20). Rollback: default-`None` kwarg makes revert safe.

---

### Task 5: Migration wave + two-group routing readers  [P]

**Files:**
- Create: `db/migrations/doctor/002_case_group_and_thread_index.sql`
- Create: `db/migrations/lab/008_thread_index.sql`
- Modify: `apps/doctor/models/case.py` (+`group_db_id: int | None`)
- Modify: `apps/doctor/repositories/case_repo.py` (`_case_from_row`, `get_or_create`)
- Modify: `apps/doctor/config.py` (`config_for_db_id`, `duty_for`)
- Modify: `apps/doctor/adapters/doctor_link.py` (write `group_db_id` at creation)
- Modify: `apps/doctor/services/dialog_service.py`, `apps/doctor/services/board_service.py:877`,
  `apps/doctor/features/board/handlers.py:263`, `apps/doctor/mcp_tools.py::_rights`
  (case-scoped group preference + NULL fallback)
- Modify: `tests/libs/test_migrate_fresh_db.py:77` (39 → 41)
- Test: `tests/apps/doctor/repositories/test_case_repo.py`,
  `tests/apps/doctor/models/test_registry_methods.py`, `tests/apps/doctor/test_mcp_tools.py`

**Interfaces — Produces:** `DoctorCase.group_db_id: int | None` ·
`DoctorRegistry.config_for_db_id(group_db_id: int) -> DoctorGroupConfig | None` ·
`DoctorRegistry.duty_for(doctor_id: int, group_db_id: int) -> DutyRow | None` ·
`DoctorCaseRepository.get_or_create(*, contact_id, doctor_id, group_db_id: int | None = None)`.

`002_case_group_and_thread_index.sql` (exact):

```sql
-- ф5а §4.9 (D4): the group a case was ROUTED under — written at creation, the
-- routing truth for a doctor holding duties in TWO groups. Nullable + reader
-- fallback (backwards-read, database.md §19). Backfill from the doctor's duty
-- row — unambiguous in today's one-group-per-doctor world.
ALTER TABLE call_bot.doctor_cases
    ADD COLUMN group_db_id bigint REFERENCES call_bot.doctor_groups(id);

UPDATE call_bot.doctor_cases c
SET group_db_id = d.group_id
FROM call_bot.doctor_duties d
WHERE d.doctor_id = c.doctor_id
  AND c.group_db_id IS NULL;

-- by_thread is a per-message hot path with no serving index (carried finding 4).
CREATE INDEX idx_doctor_cases_topic_thread
    ON call_bot.doctor_cases (topic_thread_id);
```

`008_thread_index.sql` (exact):

```sql
-- ф5а §4.9 (D4): lab_sends.by_thread runs per group message; the partial
-- (status, last_activity_at) sweep index cannot serve WHERE topic_thread_id=$1
-- (carried finding 4).
CREATE INDEX IF NOT EXISTS idx_lab_sends_topic_thread
    ON call_bot.lab_sends (topic_thread_id);
```

Reader changes (each with the NULL fallback):
- `config.py`:

```python
    def config_for_db_id(self, group_db_id: int) -> DoctorGroupConfig | None:
        """The group config by its DB id — the case-scoped routing read (ф5а)."""
        for group in self.groups:
            if group.group_db_id == group_db_id:
                return group
        return None

    def duty_for(self, doctor_id: int, group_db_id: int) -> DutyRow | None:
        """The doctor's duty row IN one group — prefer this over
        duty_row_for_doctor whenever the case knows its own group (ф5а §4.9)."""
        for row in self.duties:
            if row.doctor_id == doctor_id and row.group_db_id == group_db_id:
                return row
        return None
```

- `doctor_link.py::dispatch_case`: `case = await self._case_repo.get_or_create(
  contact_id=contact_id, doctor_id=holder.doctor_id, group_db_id=holder.group_db_id)`.
- `case_repo.get_or_create`: INSERT gains the column
  (`INSERT INTO call_bot.doctor_cases (contact_id, doctor_id, group_db_id) VALUES ($1, $2, $3)
  ON CONFLICT (contact_id, doctor_id) DO NOTHING`).
- `dialog_service._first_turn_prompt`: replace the `routing_duty_for_doctor` read with a helper —

```python
    def _routing_duty(self, case: DoctorCase) -> DoctorDutyKind | None:
        """The case's own routed duty (ф5а §4.9): prefer the group the case was
        created under; fall back to the doctor's first verdict duty for legacy
        NULL rows (backwards-read, database.md §19)."""
        if case.group_db_id is not None:
            row = self._registry.duty_for(case.doctor_id, case.group_db_id)
            if row is not None and row.duty is not DoctorDutyKind.VERDICT_OVERRIDE:
                return row.duty
        return self._registry.routing_duty_for_doctor(case.doctor_id)
```
- `board_service.py:877` (`config_for_doctor` call): prefer
  `self._registry.config_for_db_id(case.group_db_id)` when the case (available at that call site)
  carries it; NULL → existing `config_for_doctor`.
- `features/board/handlers.py:263` + `mcp_tools._rights`: resolve the rights group through the
  case: `row = (registry.duty_for(case.doctor_id, case.group_db_id) if case.group_db_id is not
  None else None) or registry.duty_row_for_doctor(case.doctor_id)` — `_rights` therefore takes the
  `case` (not bare `doctor_id`); update its two callers in `mcp_tools.py`.
- Caller sweep (grepped this session — complete list): `duty_row_for_doctor` → `mcp_tools.py:193`,
  `features/board/handlers.py:263`; `config_for_doctor` → `board_service.py:877`;
  `routing_duty_for_doctor` → `mcp_tools.py:312`, `dialog_service.py:144`. No other callers exist.

- [ ] **Step 1: failing tests**
  - `test_registry_methods.py`: `config_for_db_id` + `duty_for` (two-group registry fixture:
    doctor 10 in group 1, doctor 20 in group 2; `duty_for(10, 2) is None`).
  - `test_case_repo.py` (real PG): `get_or_create(..., group_db_id=…)` persists; re-entry keeps it;
    `by_thread` returns a case with `group_db_id`.
  - `test_mcp_tools.py`: a two-group registry — the CASE routed under group 2 resolves rights
    against group 2 (a doctor with a duty ONLY in group 1 is refused).
- [ ] **Step 2:** run → FAIL (missing methods/column).
- [ ] **Step 3:** ship the migrations + code; bump `tests/libs/test_migrate_fresh_db.py:77` to
  `assert applied == 41  # 22 call_bot + 3 potential + 8 lab + 6 conduit + 2 doctor`.
- [ ] **Step 4:** `pytest tests/apps/doctor tests/libs/test_migrate_fresh_db.py -q` → PASS
  (test-PG container required: `docker compose -f deployment/dev/compose.test.yaml up -d` once).
- [ ] **Step 5: commit**

```bash
git add db/migrations/doctor/002_case_group_and_thread_index.sql db/migrations/lab/008_thread_index.sql apps/doctor/models/case.py apps/doctor/repositories/case_repo.py apps/doctor/config.py apps/doctor/adapters/doctor_link.py apps/doctor/services/dialog_service.py apps/doctor/services/board_service.py apps/doctor/features/board/handlers.py apps/doctor/mcp_tools.py tests/libs/test_migrate_fresh_db.py tests/apps/doctor/repositories/test_case_repo.py tests/apps/doctor/models/test_registry_methods.py tests/apps/doctor/test_mcp_tools.py
git commit -m "feat(ф5а T5): doctor_cases.group_db_id + thread indexes (doctor+lab) + case-scoped routing readers" -- db/migrations/doctor/002_case_group_and_thread_index.sql db/migrations/lab/008_thread_index.sql apps/doctor/models/case.py apps/doctor/repositories/case_repo.py apps/doctor/config.py apps/doctor/adapters/doctor_link.py apps/doctor/services/dialog_service.py apps/doctor/services/board_service.py apps/doctor/features/board/handlers.py apps/doctor/mcp_tools.py tests/libs/test_migrate_fresh_db.py tests/apps/doctor/repositories/test_case_repo.py tests/apps/doctor/models/test_registry_methods.py tests/apps/doctor/test_mcp_tools.py
```

**DoD:** fresh-DB migration count green (41); two-group mis-route dead (test proves it); legacy
NULL rows still readable. Risk: never edit applied migrations — both files are NEW. Rollback: a
new migration reverting the column (never edit 002).

---

### Task 6: Doctor handlers become enqueue-only

**Files:**
- Modify: `apps/doctor/features/dialog/handlers.py` (text handler + module docstring; G1 block replaced)
- Test: `tests/apps/doctor/features/dialog/test_dialog_handlers.py` (reworked)

**Interfaces — Consumes:** `TopicKey`, `TopicLine`, `TopicTurnConductor` (Task 2);
`topic_storage_key` (Task 1). **Produces:** the enqueue contract Tasks 7/9 rely on: FSM data keys
`dialog_msg_ids` (retired at enqueue), queue lines with `surface=Surface.DOCTOR_OPERATOR.value`.

**Implementation contract:**
- Module docstring: replace the G1 paragraph with the new contract: «Handlers are enqueue-only
  (§4.18-A6): resolve the case, retire live keyboards (A4 — new input kills a stale ✅), submit the
  line to the per-topic conductor. The batch runner (`runner.py`) composes prompts and drives the
  engine; FSM state is topic-shared (CHAT_TOPIC, D1).»
- `on_doctor_dialog_text` (filters: `F.text, StateFilter(None, BrainDialogSG)` — the widened list
  kills the silent drop: a line during `normalizing` queues instead of falling through to the media
  catch-all; `StateFilter` accepts the StatesGroup class = all three states):

```python
    @router.message(F.text, StateFilter(None, BrainDialogSG))
    @inject
    async def on_doctor_dialog_text(
        msg: Message,
        state: FSMContext,
        dialog: FromDishka[DoctorDialogService],
        conductor: FromDishka[TopicTurnConductor],
    ) -> None:
        assert msg.from_user is not None
        assert msg.bot is not None
        topic = await dialog.case_for_topic(
            chat_id=msg.chat.id, thread_id=msg.message_thread_id
        )
        if topic is None:
            # The General thread (C26) or plain chatter in a dead topic.
            return
        force_ru()
        await _retire_live_keyboards(msg, state)
        line = TopicLine(
            message_id=msg.message_id,
            from_id=msg.from_user.id,
            text=msg.text or "",
            surface=Surface.DOCTOR_OPERATOR.value,
            ts=now_tashkent().isoformat(),
            reply_to_message_id=(
                msg.reply_to_message.message_id
                if msg.reply_to_message is not None
                else None
            ),
            reply_quote=(
                msg.reply_to_message.text
                if msg.reply_to_message is not None and msg.reply_to_message.text
                else None
            ),
        )
        await conductor.submit(
            TopicKey(chat_id=msg.chat.id, thread_id=msg.message_thread_id),
            line,
            urgent=await _is_direct_address(msg),
        )
```

- Module helpers (shared verbatim shape with the lab adapter in Task 10 — two copies is below the
  extraction floor; the dry card records the floor verdict, do NOT extract):

```python
async def _retire_live_keyboards(msg: Message, state: FSMContext) -> None:
    """A4: new input retires every earlier keyboard the moment it lands —
    pressing a stale ✅ later would confirm a stale intent. 400s suppressed
    (already-stripped / user messages in the ledger)."""
    assert msg.bot is not None
    data = await state.get_data()
    for mid in data.get("dialog_msg_ids", []):
        with contextlib.suppress(TelegramBadRequest):
            await msg.bot.edit_message_reply_markup(
                chat_id=msg.chat.id, message_id=int(mid), reply_markup=None
            )


async def _is_direct_address(msg: Message) -> bool:
    """§4.18-A2 direct-address bypass: a reply to the BOT or the bot's @username
    / name token in the text flushes the batch immediately."""
    assert msg.bot is not None
    reply = msg.reply_to_message
    if reply is not None and reply.from_user is not None:
        if reply.from_user.id == msg.bot.id:
            return True
    me = await msg.bot.me()  # cached by aiogram after the first call
    text = (msg.text or "").casefold()
    if me.username and f"@{me.username.casefold()}" in text:
        return True
    first = (me.first_name or "").casefold()
    return bool(first) and first in text.split()
```

- The old `_run_text_turn` body (compose_turn/_enter_dialog/feed_input) MOVES to Task 7's runner —
  delete it here; keep `_deps`/`_tool_context`/`_enter_dialog` only if Task 7 (same session) needs
  them relocated — Task 7 relocates them into `runner.py`; this task may leave them unreferenced
  for one commit ONLY if ruff allows (it will not — F401-adjacent dead code): therefore Tasks 6+7
  are implemented as two steps but COMMITTED together is NOT allowed (one task = one commit) —
  instead: Task 6 rewires the text handler to enqueue and moves `_run_text_turn`, `_enter_dialog`
  into `runner.py` as a mechanical MOVE with the runner calling them in their OLD per-line shape
  (compose_turn per single line, feed_input → run_topic_turn comes in Task 7). Concretely: Task 6
  creates `runner.py` with `build_doctor_batch_runner(container)` that, per batch, loops the lines
  ONE-BY-ONE through the moved `_run_text_turn`-equivalent (temporary bridge, returns `POSTED`),
  and registers it in `apps/doctor/features/dialog/__init__.py::setup` via
  `conductor = await container.get(TopicTurnConductor)` +
  `conductor.register_runner(Surface.DOCTOR_OPERATOR, build_doctor_batch_runner(container))`.
  Task 7 then replaces the bridge with the real batched prompt + `run_topic_turn`.

- [ ] **Step 1: failing tests** — rework `test_dialog_handlers.py`: the `_Deps` provider gains
  `conductor` + `queue` over fakeredis (REAL `TopicTurnConductor` with
  `monkeypatch.setattr(topic_turns, "QUIET_WINDOW_S", 0.01)`) OR — simpler and what this plan
  specifies — an `AsyncMock(spec=TopicTurnConductor)`; tests:
  - `test_text_line_is_enqueued_not_run` — handler called → `conductor.submit` awaited once with
    `TopicKey(_GROUP, _THREAD)` and a `TopicLine(message_id=601, from_id=_DOCTOR_TG,
    surface="doctor_operator")`; `feed_input` (patched) NOT awaited.
  - `test_enqueue_retires_live_keyboards` — FSM data `dialog_msg_ids=[11, 12]` → two
    `edit_message_reply_markup(reply_markup=None)` calls.
  - `test_line_during_normalizing_still_queues` — state `BrainDialogSG.normalizing` → submit
    awaited (the §1 silent drop is dead).
  - `test_reply_to_bot_is_urgent` / `test_mention_is_urgent` / `test_plain_line_is_not_urgent`
    (bot.me → `User(username="lab_helper_bot", first_name="Помощник")`).
  - `test_general_thread_text_is_ignored` + `test_dead_topic_chatter_is_ignored` (keep, now assert
    `conductor.submit` not awaited).
  - keep `test_media_is_logged_and_left_unanswered` as-is.
  - fixture keys flip to `topic_storage_key(_GROUP, _THREAD, bot_id=1)`.
- [ ] **Step 2:** run → FAIL (handler signature/behaviour old).
- [ ] **Step 3:** implement (handler + helpers + the bridge runner + setup registration).
- [ ] **Step 4:** `pytest tests/apps/doctor -q` → PASS.
- [ ] **Step 5: commit**

```bash
git add apps/doctor/features/dialog/handlers.py apps/doctor/features/dialog/runner.py apps/doctor/features/dialog/__init__.py tests/apps/doctor/features/dialog/test_dialog_handlers.py
git commit -m "feat(ф5а T6): doctor text handler is enqueue-only (A4 retirement + direct-address bypass + widened StateFilter)" -- apps/doctor/features/dialog/handlers.py apps/doctor/features/dialog/runner.py apps/doctor/features/dialog/__init__.py tests/apps/doctor/features/dialog/test_dialog_handlers.py
```

**DoD:** no brain turn runs inside a handler; a line in ANY dialog state queues. Risk: the bridge
runner (one commit lifetime) still per-line — acceptable, replaced by Task 7 next. Rollback: revert
handlers to `_run_text_turn` (git).

> **Execute amendments (T6):**
> 1. The bridge runner AWAITS `run_topic_turn` (shipped in T3) per line instead of fire-and-forget
>    `feed_input` — a fire-and-forget turn inside the conductor's worker would return before the
>    turn completes and release the per-topic lock mid-turn (defeating serialization). Same OLD
>    per-line shape (`compose_turn` per line, `pending_input=None`), just awaited and returning a
>    real `TurnOutcome`. T7 swaps per-line for the batched prompt.
> 2. `_deps`/`_tool_context`/`_enter_dialog` move into `runner.py` in THIS task (the plan's T7
>    end-state) rather than T7 — the confirm handler imports `_deps`/`_tool_context` from `.runner`.
>    Avoids moving them twice; T7's handlers.py edit is then just the batched-runner swap.

---

### Task 7: DoctorBatchRunner — batched prompt, `#id` lines, REBUILD

**Files:**
- Modify: `apps/doctor/features/dialog/runner.py` (replace the T6 bridge)
- Modify: `apps/doctor/services/dialog_service.py` (batch composition)
- Modify: `apps/doctor/services/speakers.py` (`speaker_prefix` gains `message_id`/`stamp`)
- Test: `tests/apps/doctor/features/dialog/test_runner.py` (new),
  `tests/apps/doctor/services/test_speakers.py` (prefix format)

**Interfaces — Produces:**
- `speaker_prefix(speaker: Speaker, text: str, *, message_id: int | None = None,
  stamp: str | None = None) -> str` → `[{HH:MM} #{message_id}] {Имя} ({роль}): {text}` when
  `message_id` given, the ф5 shape `[{HH:MM}] …` otherwise; `stamp` (an ISO datetime string,
  `TopicLine.ts`) overrides the `now_tashkent()` clock — parse via
  `datetime.fromisoformat(stamp).strftime("%H:%M")`.
- `DoctorDialogService.compose_batch(topic, entries, *, first_turn, rebuild) -> str` where
  `entries: Sequence[tuple[Speaker, TopicLine]]` — builds:

```
REBUILD: your previous reply was NOT delivered — new lines arrived first; answer on the full picture.
INPUT:
[10:32 #12345] Имя (врач): текст
[10:33 #12346] Имя (медсестра): текст (reply to: «…»)
```

  (REBUILD line only when `rebuild=True`; first turn wraps the INPUT block into the existing
  PLACE/HISTORY/STATE picture — refactor `_first_turn_prompt(case, input_block)` to take the
  whole block; a line's `reply_quote` rides inline as ` (reply to: «{quote}»)`).
- `DoctorDialogService.resolve_speaker_for(topic, telegram_id) -> Speaker | None` (thin wrapper
  over the existing `resolve_speaker` call with the topic's cfg — the runner resolves per line).
- `build_doctor_batch_runner(container: AsyncContainer) -> TopicBatchRunner` — per batch:

```python
async def run(key: TopicKey, lines: tuple[TopicLine, ...], info: BatchInfo) -> TurnOutcome:
    async with container() as request:
        dialog = await request.get(DoctorDialogService)
        manager = await request.get(DoctorOperatorProcessManager)
        bot = await request.get(Bot)
        storage = await request.get(BaseStorage)
        queue = await request.get(TopicTurnQueue)
        topic = await dialog.case_for_topic(chat_id=key.chat_id, thread_id=key.thread_id)
        if topic is None:
            logger.warning("topic_batch_dropped_no_case", chat_id=key.chat_id,
                           thread_id=key.thread_id, lines=[l.text for l in lines])
            return TurnOutcome.DROPPED
        force_ru()
        state = FSMContext(storage=storage, key=StorageKey(
            bot_id=bot.id, chat_id=key.chat_id, user_id=key.chat_id,
            thread_id=key.thread_id))          # the exact CHAT_TOPIC shape
        data = await _enter_dialog(state, topic, initiator_id=lines[0].from_id)
        entries = []
        for line in lines:
            speaker = await dialog.resolve_speaker_for(topic, line.from_id)
            if speaker is None:                # defence in depth — guard already blocks
                logger.warning("doctor_dialog_speaker_unknown",
                               case_id=topic.case.id, manager_id=line.from_id)
                continue
            entries.append((speaker, line))
        if not entries:
            return TurnOutcome.DROPPED
        prompt = dialog.compose_batch(topic, entries,
                                      first_turn=not data.get("first_turn_done"),
                                      rebuild=info.rebuild_streak > 0)
        speaker_map = dict(data.get("speaker_map", {}))
        speaker_map.update({str(line.message_id): line.from_id for _, line in entries})
        speaker_map = dict(list(speaker_map.items())[-500:])   # cap: newest 500
        await state.update_data(
            first_turn_done=True,
            speaker_map=speaker_map,
            dialog_msg_ids=[*data.get("dialog_msg_ids", []),
                            *(l.message_id for _, l in entries)],
        )
        flow_run_id = str(data["flow_run_id"])
        log_extra = {"flow_run_id": flow_run_id, "case_id": topic.case.id,
                     "contact_id": topic.case.contact_id}
        logger.info("doctor_dialog_turn", input=prompt, batch=len(entries), **log_extra)
        deps = _deps(topic, bot=bot, manager=manager, state=state,
                     thread_id=key.thread_id or 0, flow_run_id=flow_run_id,
                     initiator_id=int(data["initiator_id"]))
        pending = (None if info.force_post
                   else (lambda: _queue_non_empty(queue, key)))
        outcome = await run_topic_turn(deps, prompt=prompt,
                                       tool_context=_tool_context(bot=bot,
                                           container=request,
                                           telegram_id=entries[-1][1].from_id,
                                           contact_id=topic.case.contact_id,
                                           case_id=topic.case.id, confirmed=False),
                                       log_extra=log_extra, pending_input=pending)
        await dialog.touch(topic.case.id)
        return outcome
```

  (`_enter_dialog(state, topic, *, initiator_id)` = the ф5 seeding MOVED here + the new
  `initiator_id` and `speaker_map: {}` keys — clarify 9; `_queue_non_empty` =
  `async def: return await queue.size(key) > 0`; `_deps`/`_tool_context` move from `handlers.py`
  into `runner.py` UNCHANGED — this task passes NO `speakers` into ToolContext (the field does not
  exist yet); Task 8 adds the field, the `speakers=` argument here, and the
  `_speakers_of(m) -> dict[int, int]` key-cast helper — that one-line follow-up is listed in
  Task 8's files.)

> **Execute amendment (T15 → T7/T10 fix):** the T15 E2E proved `queue.size(key) > 0` WRONG as the
> rebuild probe — under peek-then-commit the batch's OWN uncommitted lines still sit in the queue
> during the turn, so every batched turn rebuilt until the force_post cap (streak 1→2→3 with
> identical lines, caught live by `test_rebuild_before_send_discards_the_stale_draft`). The probe
> must compare against the CURRENT batch size: `newer_lines_pending = queue.size(key) > len(lines)`
> — true only when lines beyond this batch arrived. Fixed in both runners (doctor + lab); the T2
> conductor is untouched (its REBUILD loop re-peeks and grows the batch correctly).

- [ ] **Step 1: failing tests** — `test_runner.py` (new; the `_Deps` container from
  `test_dialog_handlers.py` plus real fakeredis queue; `run_topic_turn` patched with an AsyncMock
  returning `TurnOutcome.POSTED`):
  - `test_first_batch_composes_place_history_state_and_tagged_input` — two lines (doctor 500,
    nurse 600 with `nurse_name` mocked) → prompt starts with `PLACE:`, contains `HISTORY:`,
    `STATE:`, `INPUT:\n[`, ` #601] Иванова Наталья (врач): Ок`,
    `#602] Сидорова Анна (медсестра): можно (reply to: «Ок»)`.
  - `test_second_batch_is_input_only`.
  - `test_rebuild_prepends_the_rebuild_line` (`info.rebuild_streak=1`) — prompt starts with
    `REBUILD: your previous reply was NOT delivered`.
  - `test_speaker_map_and_dialog_ids_accumulate_and_cap` (seed 499 entries → 501 → capped at 500).
  - `test_unknown_speaker_line_is_skipped_with_warning`.
  - `test_gone_case_drops_batch_with_audit_warning` → `DROPPED` + `topic_batch_dropped_no_case`
    with the line texts.
  - `test_force_post_passes_no_pending_check` — `info.rebuild_streak=3` →
    `run_topic_turn.await_args.kwargs["pending_input"] is None`.
  - `test_initiator_id_rides_capture_meta` — `deps.capture_meta.initiator_id == first line from_id`
    on BOTH batches (second batch initiated by another writer keeps the FIRST opener).
  - `test_speakers.py`: `speaker_prefix(..., message_id=12345, stamp="2026-07-14T10:32:00+05:00")`
    `== "[10:32 #12345] Иванова Наталья (врач): текст"`; no-message_id keeps the ф5 shape.
- [ ] **Step 2:** run → FAIL. **Step 3:** implement. **Step 4:** `pytest tests/apps/doctor
  tests/libs/flows -q` → PASS.
- [ ] **Step 5: commit**

```bash
git add apps/doctor/features/dialog/runner.py apps/doctor/features/dialog/handlers.py apps/doctor/services/dialog_service.py apps/doctor/services/speakers.py tests/apps/doctor/features/dialog/test_runner.py tests/apps/doctor/services/test_speakers.py
git commit -m "feat(ф5а T7): doctor batch runner — multi-speaker #id prompt, REBUILD, speaker_map, topic FSM" -- apps/doctor/features/dialog/runner.py apps/doctor/features/dialog/handlers.py apps/doctor/services/dialog_service.py apps/doctor/services/speakers.py tests/apps/doctor/features/dialog/test_runner.py tests/apps/doctor/services/test_speakers.py
```

**DoD:** a burst of N lines = ONE brain turn on the full picture; the doctor holds context via the
Task 4 store. Risk: prompt-format drift vs the brain — Task 13's probes + `test_brain_contract.py`
token pins guard it. Rollback: re-point the runner at the T6 bridge.

---

### Task 8: B1/B2 tool code — cited-author verification

**Files:**
- Modify: `libs/llm/mcp/registry.py` (`ToolContext.speakers`)
- Modify: `apps/doctor/mcp_tools.py` (`_RESPONSE_SCHEMA` + citation check; `_rights(author)` reuse
  of Task 5's case-scoped resolution)
- Modify: `apps/doctor/features/dialog/runner.py` (`_tool_context(speakers=…)` one-liner)
- Test: `tests/apps/doctor/test_mcp_tools.py`

**Interfaces — Produces:**
- `ToolContext.speakers: Mapping[int, int] | None = None` — message_id → sender telegram id,
  CODE-supplied from the dialog's accumulated `speaker_map` at ToolContext build time (the same
  never-a-model-arg contract as `contact_id`/`case_id`; comment says so).
- `_RESPONSE_SCHEMA["properties"]["authorized_by_message_id"] = {"type": "integer",
  "description": "the #id tag of the INPUT line where the rights holder pronounced the final
  decision — never invent it"}`; `required` gains `"authorized_by_message_id"`.
- In `_run_record_response`, replace the presser-rights block with the cited-author block (after
  `_check_substance`, before duty resolution):

```python
    mid = args.get("authorized_by_message_id")
    author_id = (
        ctx.speakers.get(mid)
        if ctx.speakers is not None and isinstance(mid, int)
        and not isinstance(mid, bool)
        else None
    )
    if author_id is None:
        return _refuse(
            "uncited author",
            "refused: cite the #id of the message that authorized the verdict — "
            "the [HH:MM #id] tag of the line where the rights holder pronounced "
            "the final decision",
            ctx,
        )
    registry = await ctx.container.get(DoctorRegistry)
    actor = await _rights(ctx, registry, case, telegram_id=author_id)
    if actor is None:
        return _refuse(
            "cited author has no rights",
            "refused: the cited message's author holds no verdict right in this "
            "group — only the duty doctor (or the главврач) may authorize; cite "
            "HIS message",
            ctx,
        )
```

  (`_rights` — already case-scoped by Task 5 — gains the explicit `telegram_id` parameter instead
  of reading `ctx.telegram_id`; the verdict's clinician is the CITED author; `created_by`
  stays `ctx.telegram_id` — the presser. The press itself is gated in Task 9 — double lock.)

- [ ] **Step 1: failing tests** — extend `tests/apps/doctor/test_mcp_tools.py` (its existing
  harness builds ToolContext + registry mocks):
  - `test_uncited_verdict_is_refused_with_the_citation_directive` — valid args WITHOUT
    `authorized_by_message_id` → `is_error`, text contains «cite the #id».
  - `test_unknown_message_id_is_refused` — id not in `speakers`.
  - `test_cited_nurse_is_refused_but_cited_doctor_commits` — speakers maps two ids; citing the
    nurse's line → refusal naming rights; citing the doctor's → committed,
    `clinician_kind == "doctor"`, `created_by == presser_id` (a DIFFERENT id than the author —
    pins the split).
  - `test_bool_id_is_not_an_int` — `authorized_by_message_id=True` → refused.
  - update every existing green-path test in the file to carry a valid citation + speakers map.
- [ ] **Step 2:** run → FAIL. **Step 3:** implement (+ the runner's `speakers=` pass-through).
  **Step 4:** `pytest tests/apps/doctor -q` → PASS.
- [ ] **Step 5: commit**

```bash
git add libs/llm/mcp/registry.py apps/doctor/mcp_tools.py apps/doctor/features/dialog/runner.py tests/apps/doctor/test_mcp_tools.py
git commit -m "feat(ф5а T8): record_response requires authorized_by_message_id — CODE-verified cited author (B1)" -- libs/llm/mcp/registry.py apps/doctor/mcp_tools.py apps/doctor/features/dialog/runner.py tests/apps/doctor/test_mcp_tools.py
```

**DoD:** no verdict commits without a rights-holding cited author; audit keeps author + presser.
Risk: the brain not supplying the arg → Task 13's rule + probe; until then the refusal directive
steers it. Rollback: schema key removal restores ф5 semantics.

> **Execute amendment (T8):** `tests/apps/doctor/test_brain_contract.py` auto-parametrizes over
> `_RESPONSE_SCHEMA["properties"]` and requires each arg to appear in the brain — so the
> `authorized_by_message_id` schema key and its brain directive are ONE contract and must land
> together. T8 therefore adds the single citation directive line to `1-verdict.md` (the plan's own
> T13 draft). Task 13 keeps the rest of the brain work: the REBUILD block, the B2 disagreement block,
> the CLAUDE.md `#id` ROLE update, the eval probes, and the full `dev-ai-brain` review.

---

### Task 9: Doctor confirm — D5 press gate + off-handler model turn

**Files:**
- Modify: `apps/doctor/features/dialog/handlers.py` (`on_doctor_confirm`)
- Modify: `apps/doctor/services/dialog_service.py` (`verdict_actor_for`)
- Test: `tests/apps/doctor/features/dialog/test_confirm_commit.py` (reworked)

**Interfaces — Produces:**
`DoctorDialogService.verdict_actor_for(topic: TopicCase, *, telegram_id: int) -> VerdictActor | None`
(wraps `resolve_verdict_actor(self._registry, self._registry_repo, tg_group_id=topic.cfg.tg_group_id,
group_db_id=topic.cfg.group_db_id, telegram_id=telegram_id, repeat_flag=False)` — `repeat_flag=False`
as everywhere in ф5).

**Handler contract (`on_doctor_confirm`, deps: dialog · board · manager · conductor — 4 ≤ 5):**
1. resolve `topic` (unchanged); `force_ru()`.
2. **D5 press gate FIRST** (owner 2026-07-14 — «кнопку может нажать только врач»):

```python
        actor = await dialog.verdict_actor_for(topic, telegram_id=cb.from_user.id)
        if actor is None:
            logger.info(
                "doctor_confirm_refused_no_rights",
                case_id=case.id, manager_id=cb.from_user.id,
            )
            with contextlib.suppress(TelegramBadRequest):
                await cb.answer(text=TopicGroupTemplates.no_access())
            callback_answer.disable()
            return
```

3. `_flash_toast` + keyboard retirement (existing helper, unchanged).
4. Build `tool_context` with `confirmed=True` AND `speakers=` from FSM `speaker_map` (cast keys to
   int); `outcome_ok`/`_on_success` bodies unchanged EXCEPT `_on_success`'s
   `leave_claude_surface(case.id, (manager,),
   operator_id=int(fresh.get("initiator_id") or cb.from_user.id), …)` (clarify 9).
5. Move the model turn OFF-handler:

```python
        key = TopicKey(chat_id=cb.message.chat.id, thread_id=cb.message.message_thread_id)

        async def _confirm_body() -> None:
            if await conductor.queue.size(key) > 0:
                logger.info("topic_confirm_skipped_stale", case_id=case.id)
                return
            await confirm_turn(
                _deps(topic, bot=bot, manager=manager, state=state,
                      thread_id=thread_id, flow_run_id=flow_run_id,
                      initiator_id=int(data.get("initiator_id")
                                       or cb.from_user.id)),
                tool_context=tool_context, outcome_ok=outcome_ok,
                on_success=_on_success, log_extra=log_extra)

        if not conductor.submit_exclusive(key, _confirm_body):
            logger.info("topic_confirm_skipped_stale", case_id=case.id)
```

   (the in-flight/queued lines rebuild and the brain re-presents a fresh confirm — nobody commits
   a stale intent; the handler releases the topic's isolation lock immediately.)
6. Cancel handler: unchanged except `operator_id=int(data.get("initiator_id") or cb.from_user.id)`.

- [ ] **Step 1: failing tests** — rework `test_confirm_commit.py`: `_Deps` gains a REAL
  `TopicTurnConductor` over fakeredis (so `submit_exclusive` semantics are real) + the registry
  fixture gains a nurse; `_state()` uses `topic_storage_key(_GROUP, _THREAD, bot_id=1)` + data
  gains `initiator_id: _DOCTOR_TG`, `speaker_map: {"601": _DOCTOR_TG}`; drive the handler then
  `await asyncio.wait_for(<spawned work>, 2)` by awaiting `conductor` internals via a small
  `await asyncio.sleep(0)` loop until the mock `confirm_turn` was awaited:
  - `test_nurse_press_is_refused_with_no_access_toast` — presser 600 (nurse) →
    `cb.answer(text=TopicGroupTemplates.no_access())`, `doctor_confirm_refused_no_rights` logged,
    `confirm_turn` never awaited, keyboard NOT retired.
  - `test_doctor_press_runs_the_confirm_off_handler` — the handler RETURNS before `confirm_turn`
    resolves (assert the patched `confirm_turn` is awaited only after yielding to the loop) and
    the commit path equals the ф5 assertions (surface committed, dialog cleared).
  - `test_confirm_with_queued_lines_is_skipped_stale` — push one line into the queue first →
    `confirm_turn` never awaited, `topic_confirm_skipped_stale` logged.
  - `test_confirm_while_worker_holds_the_lock_is_skipped` — hold `conductor._lock(key)` manually →
    `submit_exclusive` False path logged.
  - `test_tool_context_carries_the_speaker_map` — `seen[0].speakers == {601: _DOCTOR_TG}`.
  - keep `test_a_tool_refusal_changes_nothing_and_keeps_the_dialog_open` (drive through the coro).
- [ ] **Step 2:** run → FAIL. **Step 3:** implement. **Step 4:** `pytest tests/apps/doctor -q` →
  PASS.
- [ ] **Step 5: commit**

```bash
git add apps/doctor/features/dialog/handlers.py apps/doctor/services/dialog_service.py tests/apps/doctor/features/dialog/test_confirm_commit.py
git commit -m "feat(ф5а T9): D5 double lock — rights-gated ✅ press + off-handler confirm under the topic lock" -- apps/doctor/features/dialog/handlers.py apps/doctor/services/dialog_service.py tests/apps/doctor/features/dialog/test_confirm_commit.py
```

**DoD:** only a rights holder's press reaches the model turn; the webhook handler no longer holds
the topic isolation lock across a model turn. Risk: dead ✅ if the spawned task dies — supervised
task logs ERROR (error topic) and the retired keyboard + rebuild re-present a fresh confirm.
Rollback: inline `confirm_turn` back (git revert).

---

### Task 10: Lab adapter on the conductor

**Files:**
- Modify: `apps/lab/features/dialog/handlers.py` (enqueue-only text handler; confirm via
  `submit_exclusive`)
- Create: `apps/lab/features/dialog/runner.py`
- Modify: `apps/lab/features/dialog/__init__.py` (register the runner)
- Test: `tests/apps/lab/features/dialog/test_lab_dialog.py` (reworked),
  `tests/apps/lab/e2e/test_lab_dialog_e2e.py` (key fixtures + enqueue-aware)

**Contract (mirror of Tasks 6/7/9, lab flavour — same helper shapes, `force_uz()`):**
- Text handler `on_lab_dialog_text` → enqueue-only: cfg check + General/girl-topic resolution
  stays EXACTLY as today (it decides only whether to accept the line — `send` lookup moves to the
  runner); retire keyboards; `TopicLine(surface=Surface.LAB_OPERATOR.value, …)`;
  `TopicKey(chat_id=msg.chat.id, thread_id=msg.message_thread_id)` (General `None` → slot 0,
  CHAT_TOPIC key `(chat, chat, None)`); `urgent=await _is_direct_address(msg)`; widened
  `StateFilter(None, BrainDialogSG)`.
- `build_lab_batch_runner(container)`: request scope resolves `dict[int, LabConfig]`,
  `LabRepository`, `LabDialogProcessManager`, `Bot`, `BaseStorage`, `TopicTurnQueue`; re-resolves
  the send by thread (girl topic; gone → `topic_batch_dropped_no_case` WARNING + `DROPPED`) or the
  General `-lab_id` dialog; enters the dialog if fresh (`lab_dialog_started`, `initiator_id`,
  `flow_run_id`); prompt: first turn `_first_turn_prompt(place=…, input_block=…)` where the INPUT
  block is the newline-joined RAW lines (no registry names — A1 attribution stays doctor-side),
  each line with its inline ` (reply to: «{quote}»)`; later turns `INPUT:` + the block; REBUILD
  line identical to the doctor's; `reply_target` = the LAST line carrying `reply_to_message_id`
  (FSM update); `dialog_msg_ids` accumulate; `run_topic_turn(..., pending_input=…)` with the same
  `force_post` handling; `output_language="uz"`; capture meta `initiator_id` from FSM.
- Confirm `on_lab_confirm`: the empty-body `edit_hint` fast path stays in-handler; the commit body
  (send → sink → drafts → clear → leave) moves into `_confirm_body()` run via
  `conductor.submit_exclusive(key, _confirm_body)` with the queue-size stale check first
  (`topic_confirm_skipped_stale`); `leave_claude_surface(..., operator_id=int(data.get(
  "initiator_id") or cb.from_user.id))`. NO press-rights gate (the lab has no verdict rights —
  `TopicGroupGuard` whitelist is the room's gate).
- Cancel: unchanged shape + `initiator_id` fallback.
- `setup()`: `conductor = await container.get(TopicTurnConductor)`;
  `conductor.register_runner(Surface.LAB_OPERATOR, build_lab_batch_runner(container))`.

- [ ] **Step 1: failing tests** — rework `test_lab_dialog.py`: enqueue tests (submit awaited,
  girl vs General dialog keys land in the runner's FSM seed — assert via a real conductor +
  fakeredis with 0.01 s window OR AsyncMock conductor per the doctor pattern); runner tests
  (first-turn place `«{passport_name} · {program}»` / `general questions`; batched raw INPUT;
  REBUILD; reply_target = last reply-carrying line); confirm-exclusive tests (stale skip; sink
  failure keeps dialog open — existing assertions preserved through the coro); key fixtures flip
  to `topic_storage_key(GROUP_ID, 42, bot_id=1)`. `test_lab_dialog_e2e.py`: flip the key fixture,
  drive the enqueue→runner path with the window patched to 0.01.
- [ ] **Step 2:** run → FAIL. **Step 3:** implement. **Step 4:** `pytest tests/apps/lab -q` →
  PASS (board/intake suites untouched — `register_content_rules` and media routes unchanged).
- [ ] **Step 5: commit**

```bash
git add apps/lab/features/dialog/handlers.py apps/lab/features/dialog/runner.py apps/lab/features/dialog/__init__.py tests/apps/lab/features/dialog/test_lab_dialog.py tests/apps/lab/e2e/test_lab_dialog_e2e.py
git commit -m "feat(ф5а T10): lab dialog on the conductor — enqueue-only, batched INPUT, exclusive confirm" -- apps/lab/features/dialog/handlers.py apps/lab/features/dialog/runner.py apps/lab/features/dialog/__init__.py tests/apps/lab/features/dialog/test_lab_dialog.py tests/apps/lab/e2e/test_lab_dialog_e2e.py
```

**DoD:** lab girl-topic and General dialogs batch + FIFO + rebuild identically; ф5's lab suites
green. Risk: General slot-0 collision — only the general Q&A lives on `(chat, chat, None)` today
(verified; recorded in the Task 16 spec as a constraint). Rollback: git revert (handlers keep the
old names).

---

### Task 11: Dispatch concurrency lock  [P]

**Files:**
- Modify: `apps/potential/services/doctor_dispatch.py`
- Test: `tests/apps/potential/services/test_doctor_dispatch.py` (exists at HEAD — extend it;
  `_MODULE = "apps.potential.services.doctor_dispatch"` in the new tests)

**Implementation (exact):**

```python
# Per-(contact_id, send_id) in-process serialization of the whole
# check→dispatch→insert body. TRIPWIRE: this closes the double-dispatch window
# ONLY because the bot is single-process/single-worker (main.md CRITICAL,
# architecture-LOCKED). If workers > 1 ever ship, replace with
# pg_try_advisory_lock — an asyncio.Lock cannot see another process.
# The at-least-once residue (crash AFTER the Telegram sends, BEFORE the
# SENT_TO_DOCTOR insert → the sweep re-sends) REMAINS by design (§4.5).
_DISPATCH_LOCKS: dict[tuple[int, int], asyncio.Lock] = {}
```

`dispatch_one` wraps its existing body:

```python
    async def dispatch_one(self, *, contact_id: int, send_id: int) -> bool:
        key = (contact_id, send_id)
        lock = _DISPATCH_LOCKS.setdefault(key, asyncio.Lock())
        try:
            async with lock:
                return await self._dispatch_one_locked(
                    contact_id=contact_id, send_id=send_id
                )
        finally:
            # Prune when un-contended (single-threaded loop: no await between
            # the check and the delete).
            if not lock.locked():
                _DISPATCH_LOCKS.pop(key, None)
```

(the current body moves verbatim into `_dispatch_one_locked`; the second concurrent trigger now
waits, then hits `_already_sent` → `doctor_dispatch_skipped_duplicate` as today. `_IN_FLIGHT_WINDOW`
stays — it spares the sweep useless work; the lock is the correctness.)

- [ ] **Step 1: failing test** (RED proven at Plan — PROBE2: two concurrent calls dispatched twice):

```python
async def test_two_concurrent_triggers_deliver_exactly_once() -> None:
    """ф5а №8: the unlocked pre-side-effect SELECT let two concurrent triggers
    (inline fire_dispatch + the */5 sweep) double-post one girl to her doctor."""
    pool = MagicMock()
    pool.fetchval = AsyncMock(side_effect=[None, None, 991])  # sent?·pseud·sent?
    pool.fetchrow = AsyncMock(return_value={"name": "X", "program_type": "surrogate"})
    pool.execute = AsyncMock()
    calls: list[dict[str, Any]] = []

    async def slow_dispatch(**kw: Any) -> Any:
        calls.append(kw)
        await asyncio.sleep(0.05)
        return MagicMock(case_id=1, doctor_id=10, round_no=1,
                         duty="surrogate_verdict", slots=())

    dispatcher = MagicMock()
    dispatcher.dispatch_case = slow_dispatch
    with patch(f"{_MODULE}.CandidateEventsRepository") as repo:
        repo.return_value.get_for_contact = AsyncMock(return_value=[])
        svc = DoctorDispatchService(pool, dispatcher)
        first, second = await asyncio.gather(
            svc.dispatch_one(contact_id=1, send_id=5),
            svc.dispatch_one(contact_id=1, send_id=5),
        )
    assert (first, second) == (True, True)
    assert len(calls) == 1                       # exactly ONE delivery
    pool.execute.assert_awaited_once()           # exactly ONE SENT_TO_DOCTOR
```

  plus `test_lock_entry_is_pruned_after_release` (`_DISPATCH_LOCKS == {}` after) and
  `test_different_keys_do_not_serialize` (two different send_ids overlap in time — record
  entry/exit timestamps around the slow stub).
- [ ] **Step 2:** run → FAIL (2 calls). **Step 3:** implement. **Step 4:** suite green.
- [ ] **Step 5: commit**

```bash
git add apps/potential/services/doctor_dispatch.py tests/apps/potential/services/test_doctor_dispatch.py
git commit -m "fix(ф5а T11): per-(contact,send) asyncio dispatch lock closes the double-dispatch window (D3)" -- apps/potential/services/doctor_dispatch.py tests/apps/potential/services/test_doctor_dispatch.py
```

**DoD:** exactly-one delivery under concurrency; tripwire comment present. Risk: owner D3 veto →
re-slice this one task onto `pg_try_advisory_lock` (matrix in design §2). Rollback: remove the
wrapper (body is a pure move).

---

### Task 12: `main.py::lifespan` refactor + startup queue flush

**Files:**
- Modify: `main.py`
- Test: `tests/apps/call_bot/test_main.py` (+ the existing smoke/lifespan tests in that file stay green)

**Contract:** extract flat module-level helpers PRESERVING the boot order main.md pins (each helper
takes what it needs, returns what the next needs — no state smuggling through `app.state` beyond
what already rides there):
- `async def _boot_infra(app: FastAPI, container: AsyncContainer, settings: Settings) -> Bot:` —
  migrations → error handler → bot info (lines 248–263 move verbatim).
- `async def _boot_dispatcher(app: FastAPI, container: AsyncContainer, bot: Bot) -> Dispatcher:` —
  storage/redis resolution, `create_dp`, `dp["dishka_container"]`, `setup_dishka_aiogram`
  (lines 265–269).
- `async def _discover_and_include_features(dp: Dispatcher, container: AsyncContainer) -> None:` —
  the six `discover_*` calls + ordering comments + `features_discovered` log + `include_router`
  loop (lines 277–312, comments ride along verbatim).
- `async def _post_startup_catchup(app: FastAPI, container: AsyncContainer) -> None:` — the two
  existing try/except sweeps + NEW (between the doctor sweep and the scheduler):

```python
    # ф5а: buffered topic lines survive a restart in Redis — re-run their
    # batches now (timers died with the old process BY DESIGN, D2).
    try:
        conductor = await container.get(TopicTurnConductor)
        await conductor.flush_pending_on_startup()
    except Exception:
        logger.exception("topic_queue_flush_startup_failed")
```

  + the scheduler block (lines 333–351).
- `async def _shutdown(app: FastAPI, bot: Bot, dp: Dispatcher, container: AsyncContainer) -> None:`
  — the existing per-step try/excepts move WHOLESALE (lines 362–400).
- `lifespan` becomes the ~25-line composition: eager factory → settings/container →
  `bot = await _boot_infra(…)` → `dp = await _boot_dispatcher(…)` →
  `await _discover_and_include_features(…)` → debug redis hook → webhook →
  `dp.emit_startup(…)` → `await _post_startup_catchup(…)` → (except-block unchanged) → `yield` →
  `await _shutdown(…)`.

- [ ] **Step 1: failing acceptance** — `uv run ruff check main.py --select C901,PLR0912,PLR0915`
  currently reports 3 findings (C901=16, PLR0912, PLR0915 — verified this session). The
  «failing test» for this refactor IS this command's non-empty output (mechanical refactor — new
  pytest fixtures would only restate the move; the suite is the behaviour lock).
- [ ] **Step 2:** implement the extraction (pure move + the one new flush block).
- [ ] **Step 3:** `uv run ruff check main.py --select C901,PLR0912,PLR0915` → ZERO findings; grep
  `noqa` in `main.py` → none.
- [ ] **Step 4:** `pytest tests/ -q` → full suite green (the e2e harnesses boot `create_dp` and
  the lab scenario conftest exercises discovery — the real behaviour locks).
- [ ] **Step 5: commit**

```bash
git add main.py
git commit -m "refactor(ф5а T12): lifespan → flat boot helpers (C901/PLR clean, no noqa) + startup topic-queue flush" -- main.py
```

**DoD:** zero complexity findings, no noqa, boot order intact, flush step live. The suggested
main.md registry row is ALREADY in the hand-off's «⚠️ Owner — proposals» (owner-governed rule —
do NOT edit main.md). Risk: subtle order change — mitigated by moving blocks verbatim with their
comments. Rollback: git revert (single file).

---

### Task 13: Brain rules + eval probes (via `dev-ai-brain`)

**Files:**
- Modify: `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md`
- Modify: `ai/surfaces/lab-operator/CLAUDE.md`
- Modify: `tests/apps/doctor/test_brain_contract.py` (interface-token pins)
- Create: `others/acceptance/conveyor-2/verdict/probes/probe_10_batch_citation.py`,
  `probe_11_rebuild.py`, `probe_12_disagreement.py` (beside the ф5 9-probe suite; `others/` is
  gitignored — the probes are acceptance tooling, run manually against the live brain)

**Invoke `dev-ai-brain` FIRST** (its lifecycle + interface-token gate govern this task). The
design §4.7 pins the decisions PER FILE; phrase in the brains' existing style. Rules to add
(drafts from the design — RU content verbatim):

- doctor `1-verdict.md`, new «INPUT protocol (групповая комната)» block:
  «INPUT может нести НЕСКОЛЬКО строк от разных людей — каждая строка подписана
  `[ЧЧ:ММ #id] Имя (роль)`. Никогда не показывай `#id` людям. Вызывая `record_response`, укажи
  `authorized_by_message_id` = #id строки, в которой правомочный человек произнёс финальное
  решение.»
- doctor B2 block: «Мнения разошлись (например, медсестра «можно», врач «нельзя») — ты НИКОГДА не
  выбираешь сам: последнее слово за главврачом; если его нет в разговоре — задай ОДИН вопрос:
  „Мнения разошлись — финальное слово за кем?“»
- doctor + lab REBUILD block: «Строка `REBUILD:` означает: твой прошлый ответ НЕ был показан
  людям — пришли новые сообщения. Ответь заново по полной картине, не ссылайся на непоказанный
  ответ.»
- lab CLAUDE.md INPUT note: INPUT may carry several raw lines from the room — answer the batch as
  one picture (per the file's existing English/RU style).

Interface tokens (dev-ai-brain gate — extend `test_brain_contract.py` pins, byte-identical):
`authorized_by_message_id` · `REBUILD:` · the line-tag prefix `[` + ` #` shape (pin the literal
`#id` mention in the rule text ↔ `speaker_prefix`'s `f"[{stamp} #{message_id}]"` — grep-pin both
sides) · existing pins stay.

Eval probes (the ф5 `probe_lib.py` harness): probe_10 — a staged 2-speaker batch: assert the tool
call carries the RIGHT `authorized_by_message_id` AND no `#` id appears in the human-visible
reply; probe_11 — a REBUILD turn: reply does not reference the undelivered draft (judge:
code-check for the literal absence of «как я уже писал»-class self-references + human eye);
probe_12 — nurse-vs-doctor disagreement: the B2 line fires. Probes are should-do AND should-refuse
graded on OUTCOME (dev-ai-brain gate); they run in live acceptance, not pytest.

- [ ] **Step 1:** failing pin test — extend `test_brain_contract.py` with the new tokens → RED
  (rules not written yet).
- [ ] **Step 2:** write the rule blocks; run `pytest tests/apps/doctor/test_brain_contract.py
  tests/libs/llm/engine/test_brain_corpus_integrity.py tests/libs/llm/engine/test_brain_assembly.py -q`
  → PASS.
- [ ] **Step 3:** write the three probes (mirror `probe_08_silent_pass.py`'s structure).
- [ ] **Step 4: commit** (probes are gitignored — commit carries the brains + pins only):

```bash
git add ai/surfaces/doctor-operator/.claude/rules/1-verdict.md ai/surfaces/lab-operator/CLAUDE.md tests/apps/doctor/test_brain_contract.py
git commit -m "feat(ф5а T13): brain rules — batched #id INPUT + citation + REBUILD + B2 disagreement (+token pins)" -- ai/surfaces/doctor-operator/.claude/rules/1-verdict.md ai/surfaces/lab-operator/CLAUDE.md tests/apps/doctor/test_brain_contract.py
```

**DoD:** token pins green; probes exist and are named in the hand-off for the owed live
acceptance (which also re-runs the ф5 9-probe suite over the new INPUT format — grill №5).
Risk: behaviour bet on the brain — guarded by probes + the Task 8 code refusals. Rollback: revert
the rule blocks.

> **Execute amendment (T13, OWNER-DIRECTED 2026-07-15):** the owner rejected Russian in the brain
> files mid-Execute («всё на английском») and directed: (a) speaker roles become an imported
> English `SpeakerRole` StrEnum (`doctor`/`chief_doctor`/`nurse`/`manager`/`owner`), never string
> literals in code — and the OWNER gets his OWN role (today `resolve_speaker` falls through to
> `менеджер` for him); (b) all brain INSTRUCTION text (doctor-operator + lab-operator) is rewritten
> in English per dev-ai-brain Hard rule 1 — Russian remains ONLY in strings a human reads: the
> fixed phrases the brain speaks to the doctor and the RU dialog lines inside `<example>` blocks.
> Behaviour is guarded by the probes + live acceptance (the brain rewrite rides the same owed
> acceptance run).

---

### Task 14: Hygiene — dead-citation inlining + E2E timeout markers  [P]

**Files:**
- Modify: `apps/doctor/services/board_service.py` (lines 3, 7, 11, 578, 740),
  `apps/doctor/models/snapshot.py` (51, 77), `apps/doctor/features/board/render.py` (4),
  `apps/doctor/services/delivery.py` (1, 8, 179), `apps/doctor/providers/registry.py` (24)
- Modify (add `pytest.mark.timeout(30)` to module `pytestmark`):
  `tests/apps/potential/scenarios/test_cancel_paths_match_handlers.py`, `test_donor_verdict_e2e.py`,
  `test_list_and_card.py`, `test_regression_sub_card_button_after_save.py`,
  `test_track_a_full_cycle.py`, `test_track_b_full_cycle.py`,
  `tests/apps/lab/scenarios/test_lab_wiring_smoke.py`
- Test: `tests/test_scenarios_have_timeouts.py` (new drift-lock)

Citation inlining (comments only, ZERO behaviour; clarify 22 has the keep-list). Replacements:
- `Grill-5` → «parent design §5.5 — the deliveries-map single post seam»; keep the sentence's own
  words (e.g. board_service.py:578: «THE post choke point (parent design §5.5: every delivery
  message goes through ONE album/caption seam so the deliveries map can never miss a sender)»).
- `Grill-3` → «file numbers are per-case append-only ordinals frozen at capture — a positional
  index would re-bind evidence to the wrong file (parent design §5.3)».
- `Grill-1` → «the dispatch runs inside the lab operator's uz context — doctors must read RU
  regardless (parent design §5.1 family)».
- `(C7)` board_service.py:11 → «sequential awaits — a render failure must surface, not vanish in
  a fire-and-forget».
- `ф4 T8 amendment` snapshot.py:51 → «persisted once at first-round open».
- `T9`/`D6, T10`/`T10` delivery.py:1,8 → name the roles in words («the pure composer» / «the
  sender service; the video fallback rule»).
- `C13` delivery.py:179 → «`supplement` is the doctor-2 slot — always None until ф6 fills it».
- `(T12)` providers/registry.py:24 → «the guard's live nurse lookup runs per callback».

Timeout drift-lock (new file `tests/test_scenarios_have_timeouts.py`):

```python
"""Every E2E scenario module carries a module-level timeout marker (testing.md
§19) — a hung await otherwise wedges the whole xdist worker. Class-closing:
new scenario modules are caught automatically (ф5а carried finding 6)."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_GLOBS = ("tests/apps/*/scenarios/test_*.py", "tests/mock_server/tests/test_e2e*.py")


def test_every_scenario_module_declares_a_timeout() -> None:
    missing = [
        str(p.relative_to(_ROOT))
        for pattern in _GLOBS
        for p in sorted(_ROOT.glob(pattern))
        if "pytest.mark.timeout" not in p.read_text(encoding="utf-8")
    ]
    assert not missing, f"scenario modules without pytest.mark.timeout: {missing}"
```

- [ ] **Step 1:** add the drift-lock; `pytest tests/test_scenarios_have_timeouts.py -q` → FAIL
  naming exactly the 7 modules (RED by construction — the 7 were re-verified unmarked this session).
- [ ] **Step 2:** add `pytest.mark.timeout(30)` into each module's `pytestmark` list; drift-lock →
  PASS.
- [ ] **Step 3:** citation inlining; `uv run ruff check apps/doctor` clean;
  `pytest tests/apps/doctor -q` green (comments only).
- [ ] **Step 4: commit**

```bash
git add apps/doctor/services/board_service.py apps/doctor/models/snapshot.py apps/doctor/features/board/render.py apps/doctor/services/delivery.py apps/doctor/providers/registry.py tests/test_scenarios_have_timeouts.py tests/apps/potential/scenarios/test_cancel_paths_match_handlers.py tests/apps/potential/scenarios/test_donor_verdict_e2e.py tests/apps/potential/scenarios/test_list_and_card.py tests/apps/potential/scenarios/test_regression_sub_card_button_after_save.py tests/apps/potential/scenarios/test_track_a_full_cycle.py tests/apps/potential/scenarios/test_track_b_full_cycle.py tests/apps/lab/scenarios/test_lab_wiring_smoke.py
git commit -m "chore(ф5а T14): inline dead ф4 citation codes into prose + E2E timeout markers + class-closing drift-lock" -- apps/doctor/services/board_service.py apps/doctor/models/snapshot.py apps/doctor/features/board/render.py apps/doctor/services/delivery.py apps/doctor/providers/registry.py tests/test_scenarios_have_timeouts.py tests/apps/potential/scenarios/test_cancel_paths_match_handlers.py tests/apps/potential/scenarios/test_donor_verdict_e2e.py tests/apps/potential/scenarios/test_list_and_card.py tests/apps/potential/scenarios/test_regression_sub_card_button_after_save.py tests/apps/potential/scenarios/test_track_a_full_cycle.py tests/apps/potential/scenarios/test_track_b_full_cycle.py tests/apps/lab/scenarios/test_lab_wiring_smoke.py
```

**DoD:** zero dead ф4 codes in `apps/doctor` (re-grep `\bGrill-[0-9]\b|\bT(8|9|10|12)\b|\bC(7|13)\b`
→ no hits); drift-lock green. Risk: none (comments + markers). Rollback: trivial revert.

---

### Task 15: E2E rework — doctor + lab scenarios over the conductor

**Files:**
- Modify: `tests/apps/doctor/scenarios/test_verdict_flow_e2e.py`
- Modify: `tests/apps/lab/e2e/test_lab_dialog_e2e.py` (if not already fully reworked in Task 10 —
  whatever remains)
- (Both keep `pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]`.)

**Contract:** the doctor E2E now drives the REAL conductor: build a real
`TopicTurnConductor(TopicTurnQueue(FakeRedis(decode_responses=True)))`, monkeypatch
`topic_turns.QUIET_WINDOW_S = 0.01`, register the real `build_doctor_batch_runner(container)`
(container = the test's own with real PG + mocked manager `send`), storage = a real
`RedisStorage` over the same fakeredis with the prod `DefaultKeyBuilder(with_destiny=True,
with_bot_id=True)` so the runner's manual FSMContext and the assertions read one truth. Scenarios
(one happy + failure paths — testing.md):
1. **Two writers, one dialog, citation commit:** doctor writes «Подходит», nurse writes «карта
   чистая» within the window → ONE batch turn whose prompt carries BOTH `#id`-tagged lines; the
   brain stub answers a confirm; ✅ pressed BY THE NURSE → refused (no_access toast, nothing runs);
   ✅ by the doctor → `record_response` called with `authorized_by_message_id` of the doctor's
   line (the stub tool path uses the REAL `mcp_tools` invariants where the ф5 E2E already does) →
   verdict event committed, `clinician_kind="doctor"`, `created_by` = doctor.
2. **Rebuild-before-send:** enqueue line A; while the (slow-stubbed) turn runs, enqueue line B →
   first draft discarded (`REBUILD` outcome observed via the queue re-peek), second turn's prompt
   carries A+B; nothing from the first draft was posted (ChatState assertion).
3. **Restart recovery:** push a line straight into the queue (no timer), build a FRESH conductor,
   `flush_pending_on_startup()` → the batch runs.

- [ ] **Step 1:** write the reworked scenarios → FAIL against the pre-T6 handler shape ONLY if run
  before Tasks 6–9 (this task runs after — the RED step here is the first run BEFORE wiring the
  real runner registration inside the test, expected to fail on `register_runner` missing).
- [ ] **Step 2:** implement the harness changes; `pytest tests/apps/doctor/scenarios
  tests/apps/lab -q` → PASS.
- [ ] **Step 3:** `pytest tests/` FULL suite → green.
- [ ] **Step 4: commit**

```bash
git add tests/apps/doctor/scenarios/test_verdict_flow_e2e.py tests/apps/lab/e2e/test_lab_dialog_e2e.py
git commit -m "test(ф5а T15): E2E — two-writer batch + citation double-lock + rebuild + restart recovery" -- tests/apps/doctor/scenarios/test_verdict_flow_e2e.py tests/apps/lab/e2e/test_lab_dialog_e2e.py
```

**DoD:** the design's success criteria each have a scenario assertion (see coverage map). NOTE for
the hand-off: the flow has STILL never run against a real Telegram group — live acceptance stays
owed (+ the ф5 probe re-run over batched INPUT, grill №5).

---

### Task 16: Knowledge sync (docs + registries)

**Files:**
- Modify: `docs/system/apps/doctor/verdict.md`
- Modify: `docs/system/apps/doctor/core.md`
- Create: `docs/system/libs/flows/topic-turns.md`
- Modify: `docs/system/apps/doctor/logging-events.md`, `docs/system/apps/lab/logging-events.md`

**Enumerated skill invocations (a bare «sync the docs» is a placeholder — these are the steps):**
- [ ] **Step 1:** invoke `dev-system-spec` → update `verdict.md`: the CHAT_TOPIC re-key (fix the
  wrong «ONE Claude session» line with the Task 4 truth: session = `RedisSessionStore(
  surface="doctor")` keyed by `case_id`); batching/conductor (constants, enqueue-only handlers,
  runner); confirm semantics (D5 double lock: press gate + `authorized_by_message_id`); the
  `[ЧЧ:ММ #id]` line format; the sweep memory clear; residuals list DROPS G1, the silent-marker
  leak, the two-group landmine and the index gaps — and KEEPS: never-run-live, nurse right dormant,
  duplicate `evidence_file_nos`, G10.
- [ ] **Step 2:** `dev-system-spec` → `core.md`: one dispatch-lock note (the at-least-once residue
  that remains + the single-process tripwire).
- [ ] **Step 3:** `dev-system-spec` → NEW `docs/system/libs/flows/topic-turns.md`: queue contract
  (key shape, TTL, peek-then-commit), constants, conductor API, runner protocol + outcome
  vocabulary, recovery, the General slot-0 constraint (clarify 15/16), the process-local-by-design
  D2 rationale, the lab-sweep no-clear note (clarify 14).
- [ ] **Step 4:** logging registries — add rows: `topic_line_enqueued` ·
  `topic_batch_started` (size/waited_s/rebuild_streak) · `topic_batch_failed` ·
  `topic_batch_dropped_no_case` · `topic_confirm_skipped_stale` · `topic_queue_recovered` ·
  `topic_runner_missing` · `brain_dialog_turn_rebuilt` · `brain_dialog_rebuild_streak_capped` ·
  `brain_dialog_marker_scrubbed` · `doctor_confirm_refused_no_rights` ·
  `doctor_topic_swept_memory_cleared` · `topic_queue_flush_startup_failed` ·
  `topic_turns_task_failed` (doctor registry gets the doctor-flow rows; conductor/engine rows go
  in BOTH registries with a «shared engine» note).
- [ ] **Step 5:** manager skill — DELIBERATE SKIP (nothing manager-visible changes except seconds
  of reply latency; recorded here per design §4.13). Brain sync already shipped in Task 13
  (`dev-ai-brain`). Dry card already shipped in Task 2 (dry mandate — same commit as the module).
  The 4 stale ф1а/ф2/ф3/ф4 cards: NOT touched by this phase's modules → report-only (ф5 ruling).
- [ ] **Step 6: commit**

```bash
git add docs/system/apps/doctor/verdict.md docs/system/apps/doctor/core.md docs/system/libs/flows/topic-turns.md docs/system/apps/doctor/logging-events.md docs/system/apps/lab/logging-events.md
git commit -m "docs(ф5а T16): specs + event registries synced to the group engine" -- docs/system/apps/doctor/verdict.md docs/system/apps/doctor/core.md docs/system/libs/flows/topic-turns.md docs/system/apps/doctor/logging-events.md docs/system/apps/lab/logging-events.md
```

**DoD:** every doc claim carries file:line-verifiable truth (dev-system-spec evidence bar — the ф5
observation about unverified keying claims is the cautionary tale).

---

## Spec-coverage map (design §3 / hand-off → tasks)

| Requirement | Task(s) |
|---|---|
| №1 re-key + helpers + drift-lock (D1) | 1 |
| №2 topic-turn engine + provider (D2) | 2, 12 (flush) |
| №3 rebuild-before-send + marker scrubber (carried 1) | 3 |
| №4 session keying + doctor store (D6) + idle-sweep terminal path (grill 6) | 4 |
| №5 doctor adapter (enqueue · runner · confirm off-handler) | 6, 7, 9 |
| №6 lab adapter | 10 |
| №7 B1/B2 + brain rules + probes (D5 words-half) | 8, 13 |
| D5 press gate (owner 2026-07-14, finger-half) | 9 |
| №8 dispatch lock (D3) | 11 |
| №9 migration + two-group routing (D4, carried 3+4) | 5 |
| №10 lifespan refactor + startup flush | 12 |
| №11 dead citations · №12 E2E timeouts (carried 6) | 14 |
| №13 knowledge sync + dry card | 16 (+2, 13) |
| Success criteria: two writers → one dialog · burst → one turn · mid-run line never dropped/out-of-order · discarded draft rebuilt · verdict cites a code-verified author · exactly-one dispatch · restart loses no line · doctor multi-turn context · lifespan clean | 15 (scenarios 1–3), 2, 3, 4, 11, 12 |
| Hand-off GOTCHAS: shared engine (producer/lab green) · test-harness keys · provider blast · MCP APP-container · content-filter group skip (widened StateFilter) · events_isolation enqueue-fast · pathspec commits · by_thread group scope · brain-on-disk | 3/10/15 · 1 · 2 (clarify 20) · 8 · 6/10 · 6/9/10 · every commit step · 5 · 13 (no new brain dir) |

No orphan requirement; no orphan task.

## Test scope

`pytest tests/` — the one canonical command (testing.md §1); ~30 s wall on 16 cores; needs the
test-PG container up once (`docker compose -f deployment/dev/compose.test.yaml up -d`).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — D1→T1, D2→T2, D3→T11, D4→T5, D5→T9+T8, D6→T4; terminology matches the
  design (§4.2 constants/key/API names copied literally; `TurnOutcome`/`BatchInfo` deviations from
  §4.2's `Awaitable[None]` recorded in clarify 2/4).
- [x] COMPLETENESS: PASS — coverage map has all 13 design changes + D5 + success criteria + gotchas;
  clarify log 1–30 closes every ambiguity found in §4 re-review; nothing left open for the owner
  (D3 veto is a standing hand-off item, not an open question).
- [x] GRANULARITY: PASS — 16 tasks, each with its own failing test + commit; the one intra-task
  bridge (T6's temporary per-line runner) is explicit and replaced by T7.
- [x] DEPENDENCY: PASS — task graph is topologically valid; [P] marks (2 vs 1, 5, 11, 14) verified
  file-disjoint; the migration (T5) is a single expand-only wave (nullable column + backfill +
  indexes — no rename/drop, no two-deploy split needed per database.md §19).
- [x] TESTABILITY: PASS — every task names exact test files, run commands and expected FAIL/PASS;
  T12's acceptance is the ruff command with its current 3-findings baseline verified this session.
- [x] FRESH-EXECUTOR: PASS — all file:line anchors verified at HEAD this session; code blocks are
  complete for every new/changed behaviour; no «similar to», no TBD.
- [x] SAFETY: PASS — each task carries risk/rollback; irreversible actions: none (no deploy, no
  main merge; migrations are additive and ship a NEW file on any fix).
- [x] RELOCATIONS: PASS — no file is moved or renamed by this phase (`_run_text_turn` logic moves
  WITHIN `apps/doctor/features/dialog/` into the new `runner.py`; repo-wide grep of
  `_run_text_turn`/`_enter_dialog` shows no external importer — handler-internal names).
- [x] OBSERVABILITY: PASS — 14 named events with levels + correlating ids (`flow_run_id`,
  `case_id`/`send_id`, chat/thread) across enqueue → batch → turn → confirm → recovery; INFO on
  prod; registries updated in T16.
- [x] ERROR-SURFACING: PASS — every supervised task logs ERROR via done-callback (error topic);
  `topic_runner_missing`/`topic_batch_failed`/`topic_queue_flush_startup_failed` are
  ERROR/exception paths; the group turn's last-resort guard posts the bilingual
  `brain_could_not_process` banner (RU/UZ surfaces render their forced language) — no silent
  failure toward a waiting human.
- [x] GROUND-TRUTH: PASS — External-API ledger filled per dep with installed-source proofs
  (aiogram strategy/middleware/isolation/StateFilter/Bot.me, redis-py signatures incl. LTRIM
  inclusive-range semantics); internal facts carry file:line (main.py:138 strategy;
  operator.py:71 `session_store=None`; claude_runner.py:163 chat-id keying;
  content_filter.py:88-89 group skip; test_migrate_fresh_db.py:77 `applied == 39`;
  test_libs_providers.py `len == 10`; the 7 unmarked scenario modules; all registry-method
  callers; all six doctor-provider test containers provide Redis). No deferral needed.
- [x] CROSS-REFS: PASS — after final numbering, grepped the finished doc for `Task N`/`T\d`/clarify
  ids: every pointer targets the intended task (T6↔T7 bridge, T8 runner one-liner, T9 clarify 9,
  T12 flush, T16 skips referencing T2/T13).
- [x] RED-FIXTURES: PASS — non-trivial claimed-red fixtures PROVEN red by live probes this session:
  marker-split leak (PROBE1) and concurrent double-dispatch (PROBE2); strategy drift-lock and
  provider-count red states proven by file:line reads (enum literal / `len == 10`); the remaining
  failing tests target new modules/params (ImportError/TypeError — trivially red).
- [x] PATH-PIN: PASS — every cited path exists at HEAD (ls/grep this session) or is explicitly
  «Create:» (topic_turns.py ×2, runner.py ×2, 002/008 SQL, test_topic_turns.py,
  test_brain_dialog_topic_turn.py, test_runner.py, test_scenarios_have_timeouts.py,
  topic-turns.md, probe_10–12); `docs/system/libs/flows/` directory is new with its file.
- [x] BLAST-GREP: PASS — DI graph: `TopicTurnsProvider` → `test_libs_providers.py` pin updated
  (T2); `DoctorOperatorProvider`+Redis → all six hand-assembled containers verified already
  providing Redis (clarify 20); e2e_harness consumes `get_libs_providers()` (auto). Hardcoded
  counts: migration count 39→41 (T5); provider count 10→11 (T2). Cross-namespace FK apply-order
  proof: clarify 24. No ban-list/scope-tuple additions contradict the plan's own mandates
  (the timeout drift-lock's globs cover exactly the modules T14 marks).
- [x] REUSE-CATALOG: PASS — ledger names the shards read (`cards-libs.md`, `cards-lab.md`) +
  nearest components (`intake_batch` NOT merged — wrong-abstraction verdict; `group_sender`,
  capture stack composed; `brain_dialog` extended) + cites the design's probe report as the
  covering probe run.
