# conveyor-2-group-engine (ф5а) — design

Phase design for the §4.23-A map row ф5а. Parent spec: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
§4.18-A2/A3/A4 + §4.18-B1/B2 (+ the owner riders routed in at ф5's close — see the hand-off
`docs/development/handoff/conveyor-2-group-engine.md`). What ф5 actually built:
`docs/system/apps/doctor/verdict.md`. Written 2026-07-14 in a delegated session (owner: «you know
better what to do in this design»); every autonomous decision is numbered in §2/§4 so the owner can
veto by number.

## 1. Problem

**Context.** ф5 shipped a 1:1 doctor interrogation on deliberately naive group mechanics: the FSM
key is `USER_IN_TOPIC` (`(chat, user, thread)`), so two people writing in one topic hold two dialog
states; a message sent while the brain is streaming falls through `StateFilter(None, in_dialog)`
into the catch-all and is **silently dropped** (`ContentFilterMiddleware` skips non-private chats —
`content_filter.py:88` — so nothing even replies); only the FSM owner can press ✅ on the screen his
own turn produced. The lab dialog shares the same engine and the same holes. Separately, the doctor
dispatch's `_already_sent` is an unlocked pre-side-effect SELECT — two concurrent triggers can
double-post one girl to her doctor.

**Discover also surfaced two live defects in the shipped wiring** (flagged per the pre-mortem
"separate actual bugs" rule; both are fixed by this design, §4.4):
- **The Claude session key is the group chat id, not the dialog key.** `brain_dialog._turn_task_body`
  calls `run_once(deps.bot, deps.target.chat_id, …)` and `run_once` passes that same value into
  `process_manager.send(...)` — the arg that keys the session pointer (`RedisSessionStore` pointer
  `claude:sid:{surface}:{tid}`), the `_active` set and `stop()`. For the DM producer
  `chat_id == dialog_key`, so nothing shows; for the lab composer (which HAS a store,
  `surface="lab"`) every topic of one group shares ONE session pointer, and
  `leave_claude_surface(send_id) → clear_memory(send_id)` clears a key that was never written — the
  next dialog in ANY topic of that group resumes the previous girl's session.
- **The doctor surface cannot hold a multi-turn interrogation live.** `DoctorOperatorProvider`
  passes `session_store=None` (memory-less) and the engine is process-per-question — so turn 2+
  ("INPUT:"-only prompts, `first_turn_done=True`) reaches a fresh process with no case context. The
  ф5 docstrings say "the live interrogation rides the process itself" — that assumption is false at
  source (`claude_process_manager.send` spawns and reaps one CLI subprocess per call; resume happens
  only via a session store). Never caught because E2E mocks the manager (testing.md §25) and the 9/9
  probes drive the brain directly; the flow has never run against a real group (hand-off §NOT DONE).

**Decision drivers.** (a) Correctness under many writers — races are this phase's subject; (b) the
engine is SHARED by three surfaces (doctor, lab, producer) — the DM producer must not change
behaviour; (c) the repo state rule + parent Grill item 4: the buffer/FIFO state lives in Redis,
never process memory; (d) humans are never blocked in a group (§4.18-A6); (e) attribution/rights
verified in CODE by ids, never the model's word (§4.18-B1, F-Z8a); (f) minimal blast radius on
prod DM surfaces (obzvon/potential/qa/ad are live).

**Success criteria.** Two writers in one topic drive ONE dialog and either may act on its screens;
a burst of N lines becomes one brain turn; a line sent mid-run is never dropped or answered out of
order; a prepared reply is discarded when newer lines arrived and rebuilt on the full picture; a
recorded verdict names an authorizing message whose author's right CODE verified; two concurrent
dispatch triggers produce exactly one delivery; a bot restart loses no buffered line; the doctor
interrogation holds context across turns through the real wiring; `main.py::lifespan` clears
C901/PLR0912/PLR0915 with no noqa.

**Out of scope.** §4.18-B3/B4 + §4.18-C (ф9); media routes (ф7); manager renders/gates (ф6);
girl-less General dialogs (C26 status quo; ф8/ф9); deployment (owner big-bang).

## 2. Decision

**Reuse verdict:** extend `libs.flows.brain_dialog` (the shared engine gains the batch-turn seam +
the marker scrubber) and compose with `libs.telegram.group_sender` (all group posts already route
there), `libs.llm.engine.redis_session_store` (new `"doctor"` namespace literal),
`libs.llm.engine.claude_runner` (`run_once` gains the explicit session-key param) and
`libs.llm.mcp.registry` (`ToolContext` gains the code-supplied speaker map); build new
`libs/flows/topic_turns.py` (no catalog neighbour — the reuse probe's 772 raw matches contain no
queue/debounce/FIFO component; the closest in-repo precedent is the lab file-intake burst collector
`apps/lab/features/board/intake_batch.py`, which is NOT merged: its quiet-window loop core is ~5
lines — below the extraction floor — its durability is a DB journal not Redis, and merging would
need per-consumer branches (files-vs-dialog payloads, flush triggers) — the Sandi Metz
wrong-abstraction tripwire; the new card records this verdict). `libs/` placement is mandatory, not
optional: the consumers are `apps/doctor` + `apps/lab` — two projects (PLACE rule 2).

**D1 — dialog-state re-key: global `FSMStrategy.CHAT_TOPIC` (chosen).** Verified at source
(`aiogram/fsm/strategy.py`): `CHAT_TOPIC` maps to `(chat_id, chat_id, thread_id)`, and in a private
chat `chat_id == user_id`, so **every DM surface keeps byte-identical storage keys** — obzvon,
potential, qa, ad_telegram FSM state survives the switch untouched (no orphaned prod keys). Group
semantics change exactly where wanted: the only `StatesGroup` used in group chats is
`BrainDialogSG` (verified by grep — qa is `PrivateChatFilter`-gated). `events_isolation` locks on
the same strategy-derived key (`fsm/middleware.py:41`), so handler execution serializes per topic
for free. Matrix (weights before scoring; scores 1–5):

| criterion (weight) | O1 global CHAT_TOPIC | O2 manual per-dialog FSMContext | O3 dialog state out of FSM into Redis hash |
|---|---|---|---|
| race-correctness incl. isolation alignment (30) | 5 | 2 | 3 |
| blast radius on shared engine + DM surfaces (25) | 5 | 3 | 2 |
| aiogram idiom alignment (StateFilter, content filter, injected `state`) (20) | 5 | 1 | 1 |
| test/migration cost (15) | 4 | 3 | 2 |
| future flexibility (10) | 3 | 4 | 4 |
| **total** | **470** | **225** | **215** |

O2 (a hand-built `FSMContext` with a custom destiny) leaves `StateFilter`, the content filter and
`events_isolation` reading the OLD per-user context — every gate would need re-plumbing. O3 throws
away the engine's FSM seam entirely (all three surfaces churn). Sensitivity: O1 wins under any
plausible re-weighting; its one real cost — a FUTURE group surface wanting per-user flows would
have to opt out — is recorded as a comment at the `create_dp` site. **Risk consciously accepted:**
group FSM state becomes topic-shared for everything, which is exactly §4.18-A3's demand.

**D2 — batching/FIFO mechanism: Redis queue + process-local conductor (chosen).** A per-topic Redis
LIST holds the lines (parent Grill 4 hard constraint — restart-safe); debounce timers, the
per-topic exclusive lock and worker tasks stay process-local (single process is architecture-LOCKED;
a Redis run-flag would add the stuck-topic failure mode a crash-released asyncio lock cannot have).
Rejected: reusing `events_isolation` as the FIFO (brain runs are background tasks — they escape the
handler lock); Redis Streams/consumer groups (multi-consumer machinery for a single-process bot);
a DB journal à la `intake_batch` (heavier than the transient dialogue needs; Grill 4 names Redis).

**D3 — double-dispatch lock: per-key `asyncio.Lock` (chosen — deviates from the two options named
in the hand-off; OWNER-APPROVED 2026-07-14 same day, «тот что ты выбрал» — the veto point is
closed).** The window to close is two
concurrent triggers in ONE event loop (inline `fire_dispatch` + the */5 sweep + startup catch-up —
all the same process; `main.md` pins single process/single worker as CRITICAL and CLAUDE.md locks
the stack in-process). Matrix:

| criterion (weight) | asyncio per-key lock | `pg_try_advisory_lock` (session, held over Telegram I/O) | unique `DISPATCH_STARTED` claim row |
|---|---|---|---|
| closes the named window (35) | 5 | 5 | 5 |
| operational failure modes (25) | 5 (lock dies with the process AND with the competing tasks) | 3 (unlock discipline; pinned pool connection for seconds) | 2 (crash-orphaned claim BLOCKS the sweep → girl stuck until a reaper runs — a new failure mode worse than the duplicate it prevents) |
| simplicity (20) | 5 (~15 lines, module-local) | 2 | 2 (migration + staleness reaper) |
| DB-rule compliance (database.md §10: no external I/O inside a held tx/conn) (10) | 5 | 3 | 3 |
| survives future multi-process (10) | 1 | 5 | 5 |
| **total** | **460** | **370** | **345** |

Sensitivity: only un-locking the single-process architecture flips this — the lock site carries a
tripwire comment («single-process assumption; if workers > 1 ever, replace with
pg_try_advisory_lock»). The at-least-once residue (crash AFTER Telegram sends, BEFORE the
`SENT_TO_DOCTOR` insert → the sweep re-sends) remains by design — only the claim row could close
it, at the stuck-girl cost; the parent §4.5 trade-off stays for that path and no ф5 write assumes
single delivery. The migration ships regardless (D4's indexes) so "no migration" was never a
differentiator.

**D4 — the two-group landmine + missing indexes ride the same migration.** `doctor_cases` gains
`group_db_id` (the group the case was ROUTED under — written at creation, the routing truth) plus
the `topic_thread_id` index; `lab_sends` gains its `topic_thread_id` index (both `by_thread`
lookups are per-message hot paths with no serving index — carried findings 3+4).

**D5 — B1 mechanics: the ✅ press is rights-gated in code, AND the authorizing message id is a
required tool argument (owner decision 2026-07-14: «кнопку может нажать только врач»).** After the
re-key anyone in the room can physically REACH the button, so `on_doctor_confirm` runs
`resolve_verdict_actor` on the PRESSER first — no verdict right → the existing no-access toast
(`TopicGroupTemplates.no_access`), nothing else runs (the same gate the board kind-tap already
carries). The brain still never attributes — it CITES: `record_response` verifies the cited
message's sender against the registry, the verdict's clinician is the cited author, and the
presser is recorded as `created_by`. Double lock: the finger AND the words must each belong to a
rights holder.

**D6 — doctor gets session memory (`"doctor"` namespace), and the session key becomes the dialog
key for every surface.** This is not scope creep: §4.18-A3's "one FIFO run per topic over ONE
Claude session" requires a working per-dialog session, and the current keying is the live defect
described in §1. `run_once` gains an explicit `tid` (defaults to `chat_id` — every existing DM
caller is behaviour-identical).

## 3. Changes — overview

| № | What changes | Files (primary) |
|---|---|---|
| 1 | Global FSM re-key `USER_IN_TOPIC` → `CHAT_TOPIC` + comment; test key helpers + drift-lock | `main.py`, `tests/mock_server/helpers.py`, `tests/libs/flows/conftest.py`, `tests/apps/lab/features/dialog/test_lab_dialog.py`, `tests/apps/ad_telegram/features/intake/test_flow.py`, new drift-lock test |
| 2 | New topic-turn engine: Redis queue + debounce + per-topic FIFO/exclusive lock + startup recovery; APP-scope provider (manual `get_libs_providers` registration — DI §6) | new `libs/flows/topic_turns.py`, new `libs/providers/topic_turns.py`, `libs/providers/__init__.py` |
| 3 | Shared engine: batch-turn seam with rebuild-before-send (`pending_input` check between `run_once` and posting); unterminated-marker scrubber (carried finding 1) | `libs/flows/brain_dialog.py`, `tests/libs/flows/test_brain_dialog_silent.py` |
| 4 | Session keying fix: `run_once(tid=…)`; doctor `RedisSessionStore(surface="doctor")` (+ literal); lab store now actually keyed by `dialog_key` | `libs/llm/engine/claude_runner.py`, `libs/llm/engine/redis_session_store.py`, `libs/llm/engine/normalizer_surface.py`, `apps/doctor/providers/operator.py` |
| 5 | Doctor adapter on the conductor: enqueue-only handlers, batch runner (multi-speaker prompt, `#id` lines, REBUILD), confirm off-handler under the topic lock, `speaker_map` | `apps/doctor/features/dialog/handlers.py`, new `apps/doctor/features/dialog/runner.py`, `apps/doctor/services/dialog_service.py`, `apps/doctor/services/speakers.py` |
| 6 | Lab adapter on the conductor: same shape (batched INPUT, REBUILD, quick-path confirm under the topic lock) | `apps/lab/features/dialog/handlers.py`, new `apps/lab/features/dialog/runner.py` |
| 7 | B1/B2: `record_response` requires `authorized_by_message_id`; `ToolContext.speakers`; brain-rule additions (batch INPUT · citation · REBUILD · B2 disagreement) via `dev-ai-brain` + eval probes | `apps/doctor/mcp_tools.py`, `libs/llm/mcp/registry.py`, `ai/surfaces/doctor-operator/`, `ai/surfaces/lab-operator/` |
| 8 | Double-dispatch: per-`(contact_id, send_id)` asyncio keyed lock around check→send→insert | `apps/potential/services/doctor_dispatch.py` |
| 9 | Migration: `doctor_cases.group_db_id` + backfill + `topic_thread_id` indexes (doctor + lab); case-scoped routing readers | new `db/migrations/doctor/002_case_group_and_thread_index.sql`, new `db/migrations/lab/008_thread_index.sql`, `apps/doctor/config.py`, `apps/doctor/models/case.py`, `apps/doctor/services/dialog_service.py` |
| 10 | `main.py::lifespan` complexity refactor (C901 16→≤10 · PLR0912 15→≤12 · PLR0915 90→≤50, NO noqa) + new startup step: flush pending topic queues | `main.py` |
| 11 | Inline the dead ф4 plan-citation codes into prose (comments only, zero behaviour) | `apps/doctor/services/board_service.py`, `apps/doctor/models/snapshot.py`, `apps/doctor/features/board/render.py` (+ precise grep at Plan) |
| 12 | E2E timeout markers on the 7 unmarked scenario modules + a drift-lock closing the class (testing.md §19) | `tests/apps/potential/scenarios/*` (6), `tests/apps/lab/scenarios/test_lab_wiring_smoke.py`, new drift-lock test |
| 13 | Knowledge sync: `verdict.md`/`core.md` updates, new `docs/system/libs/flows/topic-turns.md`, logging-events registries, dry card for the new module (+ restamp any touched carded module) | `docs/system/…`, `.claude/skills/dry/cards-*.md` |

## 4. Detail

### 4.1. Re-key (№1)

`create_dp` sets `fsm_strategy=FSMStrategy.CHAT_TOPIC` with a comment stating: DM keys are
byte-identical (chat==user in private), group FSM state is deliberately topic-shared for the
brain-dialog surfaces, and a future group surface needing per-user flows must build its own keyed
context. Test-side: `tests/mock_server/helpers.py` gains `topic_storage_key(bot_id, chat_id,
thread_id)` next to the existing DM helper; every group-dialog test that seeds/inspects FSM state
migrates to it (the current `StorageKey(chat_id, user_id)` builds would silently read a context the
dispatcher no longer writes). The two hand-built dispatchers in `tests/libs/flows/` and the
ad_telegram flow test flip their literal to `CHAT_TOPIC` (they exercise DM shapes — identical
keys — the flip keeps them honest mirrors of prod). A new drift-lock asserts
`create_dp(...).fsm_strategy is FSMStrategy.CHAT_TOPIC` so a "helpful" revert cannot slip through.
Relocation-completeness grep (`USER_IN_TOPIC`, `StorageKey(`) counted 6 + 10 sites; the Plan tasks
each one.

### 4.2. Topic-turn engine (№2) — `libs/flows/topic_turns.py`

**Value types.** `TopicKey` (frozen: `chat_id`, `thread_id: int | None`) and `TopicLine` (frozen:
`message_id`, `from_id`, `text`, `reply_to_message_id: int | None`, `reply_quote: str | None`,
`surface: str`, `ts: str`). Redis key `brain_dialog:q:{chat_id}:{thread_id or 0}` — a LIST of JSON
lines, TTL 7 d refreshed on write (matches the FSM safety net; a dead topic's leftovers age out).

**`TopicTurnQueue`** (Redis ops only): `push(key, line)` (RPUSH+EXPIRE), `peek(key, limit)`
(LRANGE), `commit(key, n)` (LTRIM), `size(key)`, `scan_pending()` (SCAN by prefix — startup
recovery). **Peek-then-commit is the durability contract:** lines are trimmed ONLY after the turn
that consumed them posted (or explicitly folded them into the next batch) — a crash mid-turn
re-runs the batch on restart (at-least-once: a duplicated brain reply is chosen over a lost human
line; grill №2).

**`TopicTurnConductor`** (APP scope; process-local timers/locks by design — see D2): per-topic
`asyncio.Lock` + debounce state + supervised worker tasks (strong-ref set + done-callback ERROR
logging, error-handling.md §7). API:
- `register_runner(surface: Surface, runner: TopicBatchRunner)` — called by each feature's
  `setup()`; `TopicBatchRunner = Callable[[TopicKey, list[TopicLine], BatchInfo], Awaitable[None]]`.
- `submit(key, line, *, urgent: bool)` — push to Redis, then arm/extend the debounce
  (`QUIET_WINDOW_S = 3.0`, hard caps `MAX_BATCH_WAIT_S = 15.0` from the first buffered line and
  `MAX_BATCH_LINES = 20`); `urgent=True` (direct address) flushes now. The timer-spawn decision runs
  with NO await between check and set (single-threaded loop = race-free; grill red-team).
- `submit_exclusive(key, coro_factory) -> bool` — try-acquire the topic lock; False when a run is
  in flight (caller logs and skips); True → spawn the supervised task running the coro under the
  lock. The confirm path and the batch worker share this ONE serialization point.
- `flush_pending_on_startup()` — `scan_pending()`, route each non-empty queue to its surface's
  runner (the surface tag rides in every line). Called from lifespan startup beside the other
  catch-up sweeps; a restart therefore loses timers but never lines (grill №1 of parent §5.4).

**Worker loop** (inside the conductor, one per topic while work exists): under the topic lock —
`peek` up to `MAX_BATCH_LINES` → hand to the runner → the runner reports whether the turn POSTED
(or silent-passed) or was DISCARDED for rebuild → on posted/silent: `commit(n)`; on rebuild: no
trim, increment `rebuild_streak`, loop immediately (the next peek returns old+new lines — the brain
re-reads the full picture; its session memory makes the repetition coherent). `rebuild_streak` >
`MAX_REBUILD_STREAK = 2` → post the draft anyway + `brain_dialog_rebuild_streak_capped` WARNING
(cost brake on the $200/mo pool; grill №3). Queue empty after commit → worker exits, lock releases.

**DI.** `TopicTurnsProvider` (`libs/providers/topic_turns.py`, APP scope: Redis + the conductor) —
added BY HAND to `get_libs_providers()` (DI §6: libs providers never auto-register). Runners are
closures capturing the APP container (feature `setup(container)` already holds it); they open a
request scope internally per batch — the `scheduled_jobs` precedent.

### 4.3. Engine seam: rebuild-before-send + marker scrubber (№3)

The turn core of `_turn_task_body` is factored so both paths share it: the DM path keeps
`feed_input`/`_turn_task` byte-for-byte behaviour (busy FSM window, fire-and-forget, same logs);
the group path gets `run_topic_turn(deps, *, prompt, tool_context, log_extra, pending_input) ->
TurnOutcome` (awaited by the runner, not fire-and-forget — the worker task IS the supervision).
`pending_input: Callable[[], Awaitable[bool]]` is checked ONCE, after `run_once` returns and before
`_send_reply`: True → log `brain_dialog_turn_rebuilt` (INFO, with sizes) and return
`TurnOutcome.REBUILD` — nothing posted, confirm stash untouched. A confirm reply that gets
discarded retires nothing (it never rendered); the pending lines' flush retires earlier keyboards
exactly like today's strip-then-think.

**Marker scrubber (carried finding 1, engine-wide).** After the existing whole-line splits, a final
pass drops any line that STARTS WITH a known marker prefix (`[[SILENT:` / `[[TOAST:` / `[[FACTS:` /
`[[PHOTO:`) even when unterminated — and, for an unterminated start, every following line up to and
including the first that ends with `]]` — logging `brain_dialog_marker_scrubbed` (WARNING). The raw
marker can no longer reach a human on ANY of the three surfaces; the hypothesis property in
`test_brain_dialog_silent.py` drops its documented-leak filter and asserts no leak instead.

### 4.4. Session keying (№4)

`run_once` gains keyword `tid: int | None = None`; it passes `tid if tid is not None else chat_id`
into `process_manager.send(...)` (and the engine passes `deps.dialog_key`). Every existing DM
caller (producer, qa, obzvon report, vision) is untouched — default preserves behaviour. Effects on
group dialogs: the session pointer, `_active` bookkeeping and `stop()` are finally keyed by the
SAME id that `fire_and_forget_stream`/`leave_claude_surface` already use, so `clear_memory` clears
what was written and `stop_background` stops what runs. The lab composer's cross-topic
contamination dies with it. `type Surface` in `redis_session_store.py` gains `"doctor"`;
`build_doctor_operator_config` sets `memory_namespace="doctor"`; `DoctorOperatorProvider`
constructs `RedisSessionStore(redis, surface="doctor")` (provider signature gains `Redis` — a
graph-wide event: every hand-assembled test container including doctor providers must supply it;
the GOTCHA is called out for Plan). The misleading "rides the process itself" docstrings
(provider + `normalizer_surface`) are rewritten to name the store. A new integration test drives
two engine turns through a stub manager asserting turn-2 resumes (pointer read/written under
`case_id`).

### 4.5. Doctor adapter (№5)

**Handlers become enqueue-only** (A6 — no long work under the per-topic isolation lock). The text
handler: resolve `case_for_topic` (General/dead topic → return, nothing queued) → retire live
keyboards (A4: retirement at ENQUEUE time — `dialog_msg_ids` markup stripped, suppressed 400s) →
`conductor.submit(key, line, urgent=…)`. `urgent` = the message replies to a BOT message or
mentions the bot (`@username` entity or the bot name token) — §4.18-A2 direct-address bypass.
`StateFilter` widens to all `BrainDialogSG` states + None (a line during `normalizing` queues
instead of falling to the media catch-all — the silent drop of §1 dies here). The G1 docstring at
the top of `handlers.py` is replaced by the new contract.

**`DoctorBatchRunner`** (`features/dialog/runner.py`, registered for `Surface.DOCTOR_OPERATOR` in
`setup()`): opens a request scope; re-resolves the case (authoritative at run time; gone → log
`topic_batch_dropped_no_case` WARNING with the lines — auditable, then commit); builds the manual
topic `FSMContext` (`StorageKey(bot_id, chat_id=chat, user_id=chat, thread_id=…)` — the exact
CHAT_TOPIC shape; production precedent `ad_telegram/features/intake/handlers.py:138`); enters the
dialog if fresh (`flow_run_id`, `doctor_dialog_started` — `_enter_dialog` moves here); resolves
each line's speaker (`resolve_speaker`; unknown → line skipped with WARNING, defence in depth);
accumulates `speaker_map[str(message_id)] = from_id` into FSM data (capped at the newest 500);
appends the batch's human message ids to `dialog_msg_ids`; composes the batched prompt; calls
`run_topic_turn` with `pending_input = queue.size(key) > 0`.

**Batched prompt format** (first turn keeps the PLACE/HISTORY/STATE picture, later turns
INPUT-only; REBUILD prepended when the previous draft was discarded):

```
REBUILD: your previous reply was NOT delivered — new lines arrived first; answer on the full picture.
INPUT:
[10:32 #12345] Имя (врач): текст
[10:33 #12346] Имя (медсестра): текст (reply to: «…»)
```

`speaker_prefix` gains the message id — `[{HH:MM} #{message_id}] {Имя} ({роль}): {text}`; a line's
`reply_quote` rides inline as ` (reply to: «…»)` (the single-line `REPLY-TO:` block does not scale
to a batch).

**Confirm** (`on_doctor_confirm`): FIRST the D5 rights gate — `resolve_verdict_actor` on the
presser (`repeat_flag=False`, as everywhere in ф5); no right → `TopicGroupTemplates.no_access()`
toast + `doctor_confirm_refused_no_rights` (INFO) and STOP (owner decision 2026-07-14: only a
rights holder presses). Then flash the toast + retire the pressed keyboard immediately
(existing `_flash_toast`), then `conductor.submit_exclusive(key, confirm_coro)`. False (run in
flight) or a non-empty queue at execution start → log `topic_confirm_skipped_stale` (INFO) and end:
the in-flight/queued lines rebuild and the brain re-presents a fresh confirm — nobody ever commits
a stale intent (A4), and the model-turn no longer runs INSIDE the handler (it used to hold the
webhook + the topic's isolation lock for the whole turn). Cancel stays in-handler (fast deletes +
`state.clear()` + `leave_claude_surface`); a cancel racing a worker turn is already handled by the
engine's stale-state discard (`_BRAIN_STATES` check); queued lines survive a cancel and open a
fresh dialog (nothing is ever dropped).

### 4.6. Lab adapter (№6)

Same shape, lab flavour: enqueue-only text handler (girl topics AND the General `-lab_id` dialog —
`thread_id=None` maps to queue slot 0 and the CHAT_TOPIC key `(chat, chat, None)`); `LabBatchRunner`
composes `INPUT:` as the newline-joined raw lines (the lab room has no registry names — A1
attribution stays doctor-side; per-line ` (reply to: «…»)` inline), REBUILD identical; `reply_target`
(the Q↔A anchor) = the LAST line carrying a reply. The ✅ commit is pure code (one send + sink
insert — fast), so it runs inline inside `submit_exclusive`'s coro; skipped-when-busy logs the same
`topic_confirm_skipped_stale`. Both features' `setup()` register their runners; `register_content_rules`
stays as-is (groups never content-block — the rules keep guarding the DM producer).

### 4.7. B1/B2 — message-id-verified recording + brain rules (№7)

`_RESPONSE_SCHEMA` gains required `authorized_by_message_id: integer`. `ToolContext` gains
`speakers: Mapping[int, int] | None = None` (message_id → sender telegram id; CODE-supplied from
the dialog's accumulated `speaker_map` at ToolContext build time — same never-a-model-arg contract
as `contact_id`/`case_id`). `record_response` resolves the cited sender and runs
`resolve_verdict_actor` on HIM — an unknown/uncited id refuses with the directive «cite the #id of
the message that authorized the verdict»; the presser stays `created_by` (audit trail keeps both),
and the press ITSELF is rights-gated in the handler (D5, owner 2026-07-14 — only a rights holder
presses; double lock: finger AND words). The board kind-tap path is untouched (a tap IS the
actor's own act).

**Brain rule additions** (Execute ships them via `dev-ai-brain` with eval probes; drafts):
- doctor `1-verdict.md` (or CLAUDE.md INPUT protocol block): «INPUT может нести НЕСКОЛЬКО строк от
  разных людей — каждая строка подписана `[ЧЧ:ММ #id] Имя (роль)`. Никогда не показывай `#id`
  людям. Вызывая `record_response`, укажи `authorized_by_message_id` = #id строки, в которой
  правомочный человек произнёс финальное решение.»
- B2: «Мнения разошлись (например, медсестра «можно», врач «нельзя») — ты НИКОГДА не выбираешь
  сам: последнее слово за главврачом; если его нет в разговоре — задай ОДИН вопрос: „Мнения
  разошлись — финальное слово за кем?“»
- REBUILD (doctor + lab): «Строка `REBUILD:` означает: твой прошлый ответ НЕ был показан людям —
  пришли новые сообщения. Ответь заново по полной картине, не ссылайся на непоказанный ответ.»
Eval probes assert: no `#id` leaks into a human-visible reply; the citation lands in the tool arg;
a REBUILD turn does not reference the undelivered draft; the B2 line fires on a staged disagreement.

### 4.8. Dispatch lock (№8)

`doctor_dispatch.py` gains a module-local keyed lock: `_dispatch_locks: dict[tuple[int, int],
asyncio.Lock]` acquired for the whole `dispatch_one` body (check → dispatch → insert), entry
deleted after release when un-contended. The second concurrent trigger waits, then hits
`_already_sent` → skip (log `doctor_dispatch_skipped_duplicate` as today). The tripwire comment
records the single-process assumption + the pg_try_advisory_lock successor. `_IN_FLIGHT_WINDOW`
stays (it spares the sweep useless work; the lock is the correctness). A test drives two concurrent
`dispatch_one` calls against a slow stub dispatcher and asserts exactly one delivery + one event.

### 4.9. Migration + two-group routing (№9)

`db/migrations/doctor/002_case_group_and_thread_index.sql`: `ALTER TABLE call_bot.doctor_cases ADD
COLUMN group_db_id bigint REFERENCES call_bot.doctor_groups(id)`; backfill from the doctor's duty
row (one-group world today — unambiguous); `CREATE INDEX idx_doctor_cases_topic_thread ON
call_bot.doctor_cases(topic_thread_id)`. `db/migrations/lab/008_thread_index.sql`: the same index
for `lab_sends(topic_thread_id)` (its partial `(status, last_activity_at)` index cannot serve
`WHERE topic_thread_id=$1`). Case creation (the dispatcher, doctor side) writes `group_db_id` = the
duty row it routed by. Readers: `DoctorCase` gains the field; `DoctorRegistry` gains
`config_for_db_id(group_db_id)` + `duty_for(doctor_id, group_db_id)`; `dialog_service`
(`routing_duty_for_doctor` call) and any `config_for_doctor`/`duty_row_for_doctor` caller prefer
the case's own group and fall back to first-duty when NULL (backwards-read, database.md §19). Plan
tasks a repo-wide grep of both registry methods so no caller is missed. The column stays nullable —
legacy LAB rows may pre-date the backfill's assumptions and the fallback keeps them alive.

### 4.10. `main.py::lifespan` refactor (№10)

Extract flat helpers, preserving the boot ORDER main.md pins: `_boot_infra(app)` (migrations,
error handler, bot info), `_boot_dispatcher(app)` (storage/dp/dishka wiring),
`_discover_and_include_features(dp, container, content_mw)`, `_post_startup_catchup(app)` (the two
sweeps + NEW: `conductor.flush_pending_on_startup()` + scheduler), `_shutdown(app, …)` (the
existing per-step try/excepts move wholesale). Acceptance: `ruff check main.py --select
C901,PLR0912,PLR0915` reports ZERO findings, no noqa anywhere in the file; the full suite green.
main.md itself is owner-governed and carries no sync clause → NOT edited; the new startup step is
listed in «⚠️ Owner — proposals» as a suggested main.md row.

### 4.11. Dead citation codes (№11)

Precise grep at Plan (`\bGrill-[0-9]\b`, `\bT[0-9]+\b`, `\bC[0-9]+\b` scoped to `apps/doctor/`,
reviewed hit-by-hit — the T/C patterns collide with living cross-refs elsewhere). Known sites:
`board_service.py` (Grill-5 ×2, Grill-3), `models/snapshot.py` (Grill-3), `features/board/render.py`
(Grill-1). Each becomes the REASON in words (e.g. Grill-3 → «file numbers are per-case append-only
ordinals frozen at capture — a positional index would re-bind evidence to the wrong file»); where
the meaning matches the SURVIVING parent §5 grill items, the prose may cite `parent design §5.N`
explicitly. Comments only; zero behaviour; the `prove-pure-move`-style diff check is unnecessary —
`pytest` + `ruff` suffice.

### 4.12. E2E timeout markers (№12)

Add `pytest.mark.timeout(30)` to the module-level `pytestmark` of the 7 unmarked scenario modules
(enumerated at HEAD: `tests/apps/potential/scenarios/test_cancel_paths_match_handlers.py`,
`test_donor_verdict_e2e.py`, `test_list_and_card.py`, `test_regression_sub_card_button_after_save.py`,
`test_track_a_full_cycle.py`, `test_track_b_full_cycle.py`, `tests/apps/lab/scenarios/test_lab_wiring_smoke.py`).
A drift-lock walks `tests/**/scenarios/test_*.py` (+ `tests/mock_server/tests/test_e2e*.py`) and
asserts the marker — closing the class, not the instances (carried finding 6).

### 4.13. Knowledge sync (№13)

- `docs/system/apps/doctor/verdict.md`: re-key + batching + confirm semantics + `#id` lines +
  `authorized_by_message_id` invariant + the `"doctor"` session store; residuals list drops G1, the
  silent-marker leak, the two-group landmine and the index gaps (all closed here).
- `docs/system/apps/doctor/core.md`: the dispatch lock note (the at-least-once residue that remains).
- NEW `docs/system/libs/flows/topic-turns.md`: the engine spec (queue contract, debounce constants,
  peek-then-commit durability, recovery, runner protocol).
- `docs/system/apps/doctor/logging-events.md` + the lab events registry: `topic_line_enqueued`,
  `topic_batch_started` (size/waited_s/rebuild_streak), `brain_dialog_turn_rebuilt`,
  `brain_dialog_rebuild_streak_capped`, `topic_batch_dropped_no_case`, `topic_confirm_skipped_stale`,
  `brain_dialog_marker_scrubbed`, `topic_queue_recovered`, `doctor_confirm_refused_no_rights`.
- dry: new card for `libs.flows.topic_turns` (records the intake_batch NOT-merged verdict); restamp
  any carded module this phase edits; the 4 stale cards from the hand-off are restamped ONLY if
  their modules are touched (report-only otherwise, as ф5 ruled).
- Manager skill: NO update — nothing manager-visible changes except a few seconds of reply latency
  (recorded here as the deliberate skip).

## 5. Grill results

Run 2026-07-14 (pre-mortem design-grill ≥5 causes · red-team · inversion · prerequisite
feasibility). Mitigations marked M are baked into §4.

1. **Crash mid-turn eats a doctor's words** — a popped batch dies with the process. M (§4.2):
   peek-then-commit; trim only after post/silent; the duplicate-reply residue of a crash between
   post and trim is ACCEPTED (a repeated answer over a lost line) and logged.
2. **Rebuild starvation burns the $200 pool** — a busy room discards every draft forever. M (§4.2):
   `MAX_REBUILD_STREAK = 2` then post + WARNING; batching itself cuts baseline turn count vs
   today's turn-per-message.
3. **The re-key silently blinds the test harness** — `StorageKey(chat, user)` helpers read a
   context the dispatcher no longer writes; tests pass vacuously. M (§4.1): `topic_storage_key`
   helper + per-site migration + the strategy drift-lock.
4. **A future "restart-safety improvement" moves the run-flag/lock into Redis** — a crash then
   leaves the topic stuck forever (the claim-row disease). M (§4.2/D2): the process-local-by-design
   comment on the conductor + this section; locks must die with the process that holds them.
5. **`#id` prompt lines change brain behaviour** (ids echoed to humans, citation misses). M (§4.7):
   eval probes ship WITH the rule edits (dev-ai-brain), asserting no-leak + correct citation; the
   live-acceptance scene re-runs the ф5 probe suite over the new INPUT format.
6. **A terminal path forgets the new session memory** — the next dialog on the same case resumes a
   stale interrogation. M (§4.4): Plan enumerates every `leave_claude_surface` site (confirm,
   cancel, idle sweep) + a test that a post-confirm dialog starts fresh; the idle-sweep path is
   explicitly verified at Plan (it predates doctor memory).
7. **Red-team, isolation semantics:** CHAT_TOPIC serializes ALL same-topic handler work (incl. two
   operators' simultaneous file drops in one lab topic). Enqueue/submit handlers are ms-fast by
   design (§4.5/§4.6); `submit_file` journals one INSERT — measured shape unchanged; the 60 s Redis
   lock timeout semantics are aiogram's existing contract, unchanged. ACCEPTED.
8. **Red-team, General-thread key collision:** in the lab group, General text (`thread_id=None`)
   and any future thread-less flow share the `(chat, chat, None)` FSM key. Today only the general
   Q&A dialog lives there (verified); recorded as a constraint in the new spec. ACCEPTED.
9. **Inversion sweep** — the failure-guaranteeing moves are all absent: no in-memory buffer (Redis,
   Grill-4 constraint honoured); no brain-attributed rights (B1 code map); no blocking humans in
   groups (enqueue always accepted; busy states no longer gate group input); no parallel runs per
   topic (single conductor lock); no model-guessed ids anywhere (ToolContext stays code-supplied).
10. **Prerequisite feasibility** — no owner-side or external setup: `FSMStrategy.CHAT_TOPIC` and
    the isolation keying verified at installed-source (`aiogram/fsm/strategy.py`,
    `fsm/middleware.py:41`, `DEFAULT_REDIS_LOCK_KWARGS = {"timeout": 60}`); Redis/session-store/
    migration runners all exist; brain edits are additive. No new external bet → no spike needed;
    the load-bearing internal claims (session keying, memory-less doctor, content-filter group
    skip, silent drop path) were each verified at file:line during Discover.

## 6. Self-review

Passed 2026-07-14: **contradictions** — D1..D6 re-checked against §4 (the confirm-rights change D5
is stated in both §2 and §4.7 identically; the at-least-once residue is stated identically in D3,
§4.8 and §4.13); **duplication** — §4 cites the parent/verdict.md instead of restating them;
**ambiguity** — constants, key shapes, prompt formats and event names are spelled literally;
**scope** — one coherent phase; §3 has 13 numbered changes and the Plan must fit ≤16 tasks (map
rule) — if slicing exceeds 16, STOP and return to the owner for a re-slice (the likely cut line:
№11+№12 merge into one hygiene task; №13 rides the tasks it documents); **outcome coverage** —
every hand-off «Carried finding» is either fixed here (1, 3, 4) or explicitly ruled (5 —
restamp-only-if-touched; 6 — fixed by №12; 2 — owner-closed, no stub, ф7); **unproven assumptions**
— none left load-bearing: the two §1 defect claims and every re-key claim carry file:line evidence;
the one behavioural bet (brains under the new INPUT format) is guarded by eval probes shipped with
the rule edits. Language: English throughout, verbatim RU strings where they are UI/brain content.

## 7. Out of scope

- §4.18-B3 (assembled-motivation confirm) + B4 + §4.18-C repeat-entry — ф9; do not pull forward.
- Media in doctor topics (ф7 by owner decision 2026-07-14 — no interim stub, no temporary reply).
- Manager renders, plan hints, gates/toasts, rounds 2+ (ф6).
- Girl-less General dialogs for the doctor groups (C26 status quo until ф8/ф9).
- `run_once` placeholder posts bypassing `GroupSender` pacing — pre-existing on all group turns,
  net-IMPROVED by batching (fewer turns); left for a later phase (recorded as an observation).
- Deployment (owner big-bang). No merge to `main`.

## New components/concepts

Probe run 2026-07-14: `uv run python -m tooling.dry.probe.reuse_probe "topic turn queue, debounce
batch of group messages, per-topic FIFO worker, group dialog conductor, dispatch concurrency lock,
rebuild before send, message buffer redis, batched brain turn" --area libs/flows --area libs/llm
--area apps/doctor --area apps/lab`:

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [symbols] `LabBindingConfig` — Lab INFRA settings (env prefix: LAB__)… · libs/core/config.py:33
  [registry] `libs.core.timezone` — Timezone helpers — the single source of truth for clocks… · libs/core/timezone.py
  [symbols] `Disposition` — Disposition after a call… · libs/models/enums.py:118
  [symbols] `Surface` — Which BRAIN is running… · libs/models/enums.py:15
  [symbols] `edit_keyboard` / `edit_message` · libs/telegram/edit_message.py
  [registry] `libs.telegram.edit_message` — Edit-only message update with safe error swallowing.
  showing 7 of 772 raw matches
== similar FEATURES ==
  [features] Advisor history scoping · General board · Log Module Tag · Redis keys (call_bot /
  Потенциальные) · Track A · Track B — showing 7 of 43 raw matches
== duplicate families in your area ==
families in your area: 0 (repo total: 34)
```

No queue/debounce/FIFO/conductor neighbour exists in the catalog or the raw matches — the new
`libs.flows.topic_turns` is **build new (no catalog neighbour — the probe's matches are generic
config/enum/edit helpers)**, composing the carded `libs.telegram.group_sender`,
`libs.llm.capture.*` stack and extending `libs.flows.brain_dialog` /
`libs.llm.engine.redis_session_store` / `libs.llm.mcp.registry` per §2. The in-repo pattern
precedent (`apps.lab.features.board.intake_batch`) is deliberately NOT merged (wrong-abstraction
tripwire + extraction floor) — the verdict is recorded on the new module's dry card.
