# System — libs/flows/topic_turns (per-topic queue + conductor)
Shared many-writers engine for group brain dialogs (ф5а D2): a Redis LIST buffers every human line restart-safely; a process-local conductor debounces a burst into ONE batched runner call per topic, FIFO, with rebuild-before-send and startup recovery. Consumed by the doctor and lab dialog adapters. Source of truth: `libs/flows/topic_turns.py`.
Cross-links: `system/apps/doctor/verdict.md`, `system/apps/doctor/core.md`, `system/apps/lab/qa-composer.md` (lab dialog).

## Value types + constants (`libs/flows/topic_turns.py`)

| Symbol | Meaning |
|---|---|
| `TopicKey(chat_id, thread_id)` | one group topic; `slot` = `thread_id or 0` (the General thread keys slot 0) |
| `TopicLine` | one buffered human line: `message_id`, `from_id`, `text`, `surface`, `ts` (Tashkent ISO at enqueue), `reply_to_message_id`, `reply_quote`; JSON round-trip via `dump`/`load` |
| `BatchInfo(waited_s, rebuild_streak)` | per-batch context; `force_post` = `rebuild_streak > MAX_REBUILD_STREAK` |
| `TurnOutcome` | the runner's verdict: `POSTED` / `SILENT` / `REBUILD` / `DROPPED` |
| `TopicBatchRunner` | `Callable[[TopicKey, tuple[TopicLine, ...], BatchInfo], Awaitable[TurnOutcome]]` |
| `REBUILD_LINE` | the shared English preamble a rebuilt prompt starts with (`REBUILD: your previous reply was NOT delivered …`) — pinned brain-side by `tests/apps/doctor/test_brain_contract.py` |
| `SYNTHETIC_CONFIRM_PRESS` | ф6 T15 — the RU INPUT line (`[нажал ✅ на предыдущем экране подтверждения]`) a stale ✅ is re-queued as, so the person's intent survives; both brains match it byte-for-byte (dev-ai-brain drift-lock) and re-present the confirm |
| constants | `QUIET_WINDOW_S=3.0` · `MAX_BATCH_WAIT_S=15.0` · `MAX_BATCH_LINES=20` · `MAX_REBUILD_STREAK=2` · `QUEUE_TTL_S=604800` (7 d, refreshed on write) |

## Queue (`TopicTurnQueue`, Redis LIST ops only)

Key `brain_dialog:q:{chat_id}:{slot}` (`queue_key_for`; `scan_pending` parses with `rsplit(":", 2)` — group chat ids are negative). `push` = RPUSH + EXPIRE (returns new length) · `peek(limit)` reads without removing · `commit(n)` = `LTRIM n..-1` (drops the n consumed) · `size` · `scan_pending` (every non-empty topic key).

**Peek-then-commit durability:** lines are trimmed ONLY after the turn posted/silent/dropped. A crash mid-turn re-runs the whole batch on restart — at-least-once: a duplicated brain reply over a never-lost human line.

## Conductor (`TopicTurnConductor`, process-local BY DESIGN)

Timers, per-topic `asyncio.Lock`s and worker tasks die with the process ON PURPOSE (a lock must die with the process that holds it; a Redis run-flag would add a stuck-topic failure mode). Single process is architecture-LOCKED (`main.py` — one uvicorn worker).

- `register_runner(surface, runner)` — one runner per `Surface` (each feature's `setup()` registers its own: `apps/doctor/features/dialog/__init__.py`, `apps/lab/features/dialog/__init__.py`).
- `submit(key, line, urgent=False)` — push + `topic_line_enqueued`, then arm the debounce: deadline = `min(now + QUIET_WINDOW_S, first_at + MAX_BATCH_WAIT_S)`; `urgent` or `len ≥ MAX_BATCH_LINES` flushes now. One timer task per topic, re-reading the deadline each wake (later submits extend it).
- `_worker(key)` — under the topic lock: peek → `topic_batch_started` → runner → `REBUILD` grows the streak and loops on the RE-PEEKED (old + new) lines, `brain_dialog_rebuild_streak_capped` once past the cap; any other outcome commits and resets the streak. A missing runner is a wiring bug: `topic_runner_missing` (ERROR), lines preserved. A runner raise: `topic_batch_failed` (exception), NO commit — restart-safe retry. A `pending` flag closes the empty-peek↔new-submit strand (a line landing in that window re-drains instead of waiting for the next submit). Per-topic transient state (lock · debounce · timer · worker · pending) lives together in one `_TopicRuntime` entry per `TopicKey`; entries are never popped (the Lock must survive a queued waiter — TOCTOU), only the debounce scalars reset on idle exit.
- `try_begin_exclusive(key)` — ф6 T15 read-only pre-check a ✅ handler runs BEFORE any toast: `True` iff the lock is free AND `queue.size == 0` (a clean press), `False` = stale (buffered lines or a turn in flight). It does NOT acquire — `submit_exclusive` re-checks the lock as the TOCTOU belt. On a stale press the handler flashes an honest toast, strips the pressed keyboard (via `GroupSender`), and re-queues the press as the `SYNTHETIC_CONFIRM_PRESS` line (`topic_confirm_skipped_stale` + `synthetic_confirm_line_enqueued`). The doctor runner then drops that synthetic line once the round's verdict is committed (`synthetic_confirm_line_dropped`); the lab has no guard.
- `submit_exclusive(key, coro_factory)` — try-acquire the topic lock: runs confirm-class work only when NO turn is in flight, else returns False (the caller logs `topic_confirm_skipped_stale`).
- `flush_pending_on_startup()` — `topic_queue_recovered` + a worker per pending topic; wired as a lifespan step (`main.py::_post_startup_catchup`, failure → `topic_queue_flush_startup_failed`).
- `shutdown()` — cancels every task (queued lines survive in Redis); driven by `libs/providers/topic_turns.py::TopicTurnsProvider` (APP scope, manual DI §6 registration).

All spawned tasks are supervised: strong-ref set + a done-callback logging `topic_turns_task_failed` (ERROR).

## The engine seam (`libs/flows/brain_dialog.py::run_topic_turn`)

The runner AWAITS one brain turn and gets its `TurnOutcome`. Group semantics: the dialog state stays `in_dialog` for the whole run (a group never content-blocks humans); the rebuild probe (`pending_input`) runs after the silent-pass resolution and BEFORE any confirm-stash write; an error banner is `POSTED` (commit — a banner is a visible answer, no paid retry loop); a stale-state discard (cancel race) is `DROPPED`. The runners' probe is `_newer_lines_pending` = `queue.size > len(batch)` — the batch's OWN uncommitted lines still sit in the queue under peek-then-commit, so a `> 0` probe would rebuild every turn (E2E-caught defect, see the plan's T15 amendment).

## Constraints

- **The General slot-0 collision surface:** only the lab's girl-less general Q&A lives on `(chat, chat, None)` today; a second surface wanting the General thread of the SAME group would share its queue and FSM.
- **The lab 24 h sweep does not clear lab session memory** (deliberate): a re-opened lab topic resumes the same girl's context; the 7 d TTL bounds it. The doctor 12 h sweep DOES clear (`doctor_topic_swept_memory_cleared`) — the doctor holds per-case memory (D6).
- **NOT `apps.lab.features.board.intake_batch`** — that is a per-send file-pack UX collector with DB-journal durability (recorded wrong-abstraction verdict; see the dry card `libs.flows.topic_turns`).
- **`TopicLine` schema evolution across a deploy:** `load` is `cls(**json.loads(raw))` — REMOVING/renaming a field breaks the load of lines queued by the OLD process (worker `TypeError` → batch preserved but stuck until a new submit / TTL). Adding a field needs a default; removals follow the two-step read-both rule (`database.md` §19 applied to the Redis LIST).

## Files

`libs/flows/topic_turns.py` · `libs/providers/topic_turns.py` · `libs/flows/brain_dialog.py::run_topic_turn` · consumers: `apps/doctor/features/dialog/{handlers,runner}.py`, `apps/lab/features/dialog/{handlers,runner}.py` · startup flush: `main.py::_post_startup_catchup` · tests: `tests/libs/flows/test_topic_turns.py`, `tests/libs/flows/test_brain_dialog_topic_turn.py`.
