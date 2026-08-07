# System — libs/flows/topic_turns (per-topic queue + conductor)
Shared many-writers engine for group brain dialogs (ф5а D2): a Redis LIST buffers every human line restart-safely; a process-local conductor debounces a burst into ONE batched runner call per topic, FIFO, with rebuild-before-send and startup recovery. Consumed by the doctor and lab dialog adapters. Source of truth: `libs/flows/topic_turns.py`.
Cross-links: `system/apps/doctor/verdict.md`, `system/apps/doctor/core.md`, `system/apps/doctor/observer.md`, `system/apps/lab/general-board.md` (§Lab dialog).

## Value types + constants (`libs/flows/topic_turns.py`)

| Symbol | Meaning |
|---|---|
| `TopicKey(chat_id, thread_id)` | one group topic; `slot` = `thread_id or 0` (the General thread keys slot 0) |
| `TopicLine` | one buffered human line: `message_id`, `from_id`, `text`, `surface`, `ts` (Tashkent ISO at enqueue), `reply_to_message_id`, `reply_quote`, and (f7, additive with `None` defaults — old queued lines still load) `file_id`/`file_kind` for captioned media; JSON round-trip via `dump`/`load` |
| `BatchInfo(waited_s, rebuild_streak, failure_streak)` | per-batch context; `force_post` = `rebuild_streak > MAX_REBUILD_STREAK`; `failure_streak` (f8a §4.5) = consecutive FAILED turns before this one (the runner passes it to the engine so a GROUP turn stays silent) |
| `TurnOutcome` | the runner's verdict: `POSTED` / `SILENT` / `REBUILD` / `DROPPED` / `FAILED` (f8a §4.5 — an engine error on a GROUP turn; `commits_batch` is False for `REBUILD` and `FAILED`, so neither consumes the batch — both re-run) |
| `TopicBatchRunner` | `Callable[[TopicKey, tuple[TopicLine, ...], BatchInfo], Awaitable[TurnOutcome]]` |
| `REBUILD_LINE` | the shared English preamble a rebuilt prompt starts with (`REBUILD: your previous reply was NOT delivered …`) — pinned brain-side by `tests/apps/doctor/test_brain_contract.py` |
| `working_hours_elapsed(since, now)` | the watchman's clock: business time (Asia/Tashkent) inside the 09:00–21:00 `WORKING_DAY` window only, spanning days — so an overnight/weekend gap never false-pages |
| constants | `QUIET_WINDOW_S=3.0` · `MAX_BATCH_WAIT_S=15.0` · `MAX_BATCH_LINES=20` · `MAX_REBUILD_STREAK=2` · `QUEUE_TTL_S=604800` (7 d, refreshed on write) · `_RETRY_BACKOFF_S=(60, 300, 900, 1800, 3600)` (f8a §4.5 escalating retry) · `TURN_HEARTBEAT_KEY="observer:last_turn_done"` · `WORKING_DAY=(9, 21)` |

## Queue (`TopicTurnQueue`, Redis LIST ops only)

Key `brain_dialog:q:{chat_id}:{slot}` (`queue_key_for`; `scan_pending` parses with `rsplit(":", 2)` — group chat ids are negative). `push` = RPUSH + EXPIRE (returns new length) · `peek(limit)` reads without removing · `commit(n)` = `LTRIM n..-1` (drops the n consumed) · `size` · `scan_pending` (every non-empty topic key). f8a §4.5 heartbeat: `touch_heartbeat` writes `now_tashkent()` ISO to `TURN_HEARTBEAT_KEY` on every successful commit; `heartbeat_at` reads it back (the watchman's liveness probe).

**Peek-then-commit durability:** lines are trimmed ONLY after the turn posted/silent/dropped. A crash mid-turn re-runs the whole batch on restart — at-least-once: a duplicated brain reply over a never-lost human line.

## Conductor (`TopicTurnConductor`, process-local BY DESIGN)

Timers, per-topic `asyncio.Lock`s and worker tasks die with the process ON PURPOSE (a lock must die with the process that holds it; a Redis run-flag would add a stuck-topic failure mode). Single process is architecture-LOCKED (`main.py` — one uvicorn worker).

- `register_runner(surface, runner)` — one runner per `Surface` (each feature's `setup()` registers its own: `apps/doctor/features/dialog/__init__.py`, `apps/lab/features/dialog/__init__.py`).
- `submit(key, line, urgent=False)` — push + `topic_line_enqueued`, then arm the debounce: deadline = `min(now + QUIET_WINDOW_S, first_at + MAX_BATCH_WAIT_S)`; `urgent` or `len ≥ MAX_BATCH_LINES` flushes now. One timer task per topic, re-reading the deadline each wake (later submits extend it).
- `_worker(key)` — under the topic lock: peek → `topic_batch_started` → runner → `REBUILD` grows the streak and loops on the RE-PEEKED (old + new) lines, `brain_dialog_rebuild_streak_capped` once past the cap; `FAILED` (f8a §4.5) does NOT commit and arms the retry (`_arm_retry` — bump `failure_streak`, schedule `next_retry_at` on `_RETRY_BACKOFF_S[min(streak, len)-1]`, `topic_retry_armed`), staying SILENT; any other (committing) outcome commits, then `_on_commit` resets the streak, touches the heartbeat, and logs `topic_retry_recovered` if it recovered from a prior failure. A missing runner is a wiring bug: `topic_runner_missing` (ERROR), lines preserved. A runner RAISE (not a FAILED return) is `_log_runner_crash` → `topic_batch_failed` (exception), NO commit — restart-safe retry. A `pending` flag closes the empty-peek↔new-submit strand. Per-topic transient state (lock · debounce · timer · worker · pending · `failure_streak` · `next_retry_at`) lives together in one `_TopicRuntime` entry per `TopicKey`; entries are never popped (the Lock must survive a queued waiter — TOCTOU), only the debounce scalars reset on idle exit.
- `retry_pending()` — f8a §4.5: the per-minute cron (`scheduled_jobs.py::_run_observer_retry_once`) walks `scan_pending`; for each topic whose `next_retry_at` has ELAPSED it logs `topic_retry_attempt` + spawns a worker (a healthy turn then recovers via `_on_commit`).
- `run_exclusive(key, coro_factory)` — f7 §4.5: spawn a supervised task that AWAITS the topic lock (never a try-acquire), then runs the press body under it. An in-flight turn finishes first; a racing line neither blocks nor voids the press — the observer supersedes the proposal later (locked rule 5, commit-what-is-on-screen).
- `flush_pending_on_startup()` — `topic_queue_recovered` + a worker per pending topic; wired as a lifespan step (`main.py::_post_startup_catchup`, failure → `topic_queue_flush_startup_failed`).
- `shutdown()` — cancels every task (queued lines survive in Redis); driven by `libs/providers/topic_turns.py::TopicTurnsProvider` (APP scope, manual DI §6 registration).

All spawned tasks are supervised: strong-ref set + a done-callback logging `topic_turns_task_failed` (ERROR).

## The engine seam (`libs/flows/brain_dialog.py::run_topic_turn`)

The runner AWAITS one brain turn and gets its `TurnOutcome`. Group semantics: the dialog state stays `in_dialog` for the whole run (a group never content-blocks humans); the rebuild probe (`pending_input`) runs after the silent-pass resolution and BEFORE any confirm-stash write; a stale-state discard (cancel race) is `DROPPED`. f8a §4.5: on a GROUP turn (`run_topic_turn` receives `failure_streak`), an engine error posts NO banner and returns `FAILED` (`brain_dialog_claude_error_retry`) — a room of humans must never see the observer's plumbing; the conductor retries silently. (A DM surface keeps the f7 behaviour: an error banner is `POSTED`, a visible answer with no paid retry loop.) The runners' probe is `_newer_lines_pending` = `queue.size > len(batch)` — the batch's OWN uncommitted lines still sit in the queue under peek-then-commit, so a `> 0` probe would rebuild every turn (E2E-caught defect).

**F2-53 §4 — button lift/restore around every group turn (fix-2; the DOCTOR's alone since T41).** The lab has no confirm screen any more (`ObserverSeam.confirm_screen=False`), so it no longer wraps its turn at all — there is nothing to lift. The doctor runner wraps its `run_topic_turn` call in `libs/flows/group_confirm.py::run_turn_with_confirm_lift(proposals, sender, chat_id, thread_id, *, log_extra, run)`: it LIFTS every pending confirm's keyboard BEFORE the turn (`lift_pending_confirm_keyboards`) and RESTORES it only on a `POSTED`/`SILENT` outcome (`restore_pending_confirm_keyboards`). A `FAILED` turn leaves the buttons lifted (the conductor's retry turn owns the eventual restore or supersede); `REBUILD` loops inside the worker; `DROPPED` is a dead topic. This is the mechanical half of the F2-53 §4 contract — the button lifts when someone writes after it and returns when the re-judged turn changed nothing.

## Quiet-death watchman + retry cron (f8a §4.5)

Two `scheduled_jobs.py` jobs guard the silent-retry loop (both Asia/Tashkent):
`_run_observer_retry_once` (every minute) calls `conductor.retry_pending()` so a FAILED topic re-runs once its backoff elapses; `_run_observer_watchman_once` (every 30 min) pages the error topic (`observer_watchman_stalled`, ERROR) when work is queued (`scan_pending`) AND the heartbeat is missing or `working_hours_elapsed(heartbeat, now) ≥ 2 h` — so a silent engine death is caught within a couple of working hours without false-paging overnight. The watchman's clock uses `working_hours_elapsed`; the timezone registry row lives in `.claude/rules/timezone.md`.

## Constraints

- **The General slot-0 collision surface:** only the lab's girl-less general Q&A lives on `(chat, chat, None)` today; a second surface wanting the General thread of the SAME group would share its queue and FSM. f8c (LAB PARITY): the same slot-0 now also carries girl-less file glances (a `[file f<id>]` marker line, captioned media enqueued as a `TopicLine` with `file_id`/`file_kind`) and lab→manager/doctor relay proposals — so the General runner is a full observer turn, not only text Q&A.
- **The lab 24 h sweep does not clear lab session memory** (deliberate): a re-opened lab topic resumes the same girl's context; the 7 d TTL bounds it. The doctor 12 h sweep DOES clear (`doctor_topic_swept_memory_cleared`) — the doctor holds per-case memory (D6).
- **NOT `apps.lab.features.board.intake_batch`** — that is a per-send file-pack UX collector with DB-journal durability (recorded wrong-abstraction verdict; see the dry card `libs.flows.topic_turns`).
- **`TopicLine` schema evolution across a deploy:** `load` is `cls(**json.loads(raw))` — REMOVING/renaming a field breaks the load of lines queued by the OLD process (worker `TypeError` → batch preserved but stuck until a new submit / TTL). Adding a field needs a default; removals follow the two-step read-both rule (`database.md` §19 applied to the Redis LIST).

## Files

`libs/flows/topic_turns.py` · `libs/providers/topic_turns.py` · `libs/flows/brain_dialog.py::run_topic_turn` · consumers: `apps/doctor/features/dialog/{handlers,runner}.py`, `apps/lab/features/dialog/{handlers,runner}.py` · startup flush: `main.py::_post_startup_catchup` · tests: `tests/libs/flows/test_topic_turns.py`, `tests/libs/flows/test_brain_dialog_topic_turn.py`.
