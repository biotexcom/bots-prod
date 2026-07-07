# Конвейер-1-fix-1 (intake mechanics) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use `dev-execute` (this repo's execute
> stage) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for
> tracking. Subagents are FORBIDDEN for the work itself (process.md).

**Goal:** Make lab intake lose nothing and never lie — one flood-aware `GroupSender`
choke point for ALL lab-group Telegram I/O, archive-first + journal-first intake, the
recorded-file-never-parked invariant with idempotent poller repaint, plus the small
correctness fixes (#7, #6, #12A/E, #13, 14-day freshness, passport date facts in code,
think-hard line).

**Architecture:** `libs/telegram/group_sender.py` (new) = per-chat FIFO queue + one
worker task per chat, pacing ≤18 actions/min, transparent `TelegramRetryAfter`
handling, no-op-edit suppression, edit coalescing. Every lab-group send/edit is
rewired through it (drift-locked). `intake_file` reorders to download → capture →
queue-journal INSERT → placeholder → operator, so a crash at ANY point leaves a
recoverable file. The poller checks the trail before re-running (repaint, never a
second paid operator run).

**Tech Stack:** Python 3.13, aiogram 3.29.1 (Bot API 10.1), asyncpg, Dishka,
structlog, pytest-asyncio (`-n auto`, per-worker Postgres).

**Design:** `docs/development/plans/2026-07-06-conveyor-1-fix-design.md` §3 rows 1–9,
detail §4.1–§4.9, grill §5. Read it FIRST. Every target behaviour there is an OWNER
decision — never re-litigate.

## Global Constraints

- Group flood budget: **20 msgs/min per group, sends AND edits share it**
  (tdlib/td#3034). Sender paces at `MAX_ACTIONS_PER_MINUTE = 18`.
- Same-message edit spacing: `SAME_MESSAGE_EDIT_SPACING_S = 1.1` (heuristic margin —
  no documented per-message number exists).
- `TelegramRetryAfter` never propagates out of the sender; retry_after ≥
  `LARGE_RETRY_AFTER_S = 10` additionally halves the drain rate for
  `HALVED_DRAIN_WINDOW_S = 60.0` s.
- Freshness: single `MAX_AGE_DAYS = 14` (owner: «2 weeks covers holidays»). Undated
  forms stay accepted.
- `FileVerdict.ACCEPTED_STALE` is KEPT legacy-read (LAB dev data contains it; prod has
  no lab rows); NO writer may emit it (drift-locked). Do NOT purge LAB dev DB.
- Every send stamps an explicit `message_thread_id` (topic inheritance unconfirmed).
- `editForumTopic`: omitted `icon_custom_emoji_id` KEEPS the icon; empty string
  STRIPS it (never pass `""`).
- Enqueue predicate: real technical failure ONLY (`error_text` non-empty); NEVER
  after a recorded trail; clean no-trail turn → fallback reply + WARNING, no retry.
- Lab group renders hard-UZ; every new string via `_t(ru, uz)` + UZ-branch test.
- All business time via `libs/core/timezone.py`; sender pacing uses an injectable
  monotonic clock (NOT the business clock — pacing is transport, not business time).
- Test run (testing.md §1): `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/`
  — plus `pytest tests/apps/lab/` for every lab task (lab suite is not in the default
  trio; run it explicitly).
- mypy strict-clean, ruff clean (`/lint` at the end of each task's green step).
- Commits: one per green task (pre-authorized Execute checkpoints).

## Skill audit trail (dev-plan §2)

- READ `python-idioms` — every code line: guard clauses, EAFP, comprehensions,
  f-strings, suppress, walrus.
- READ `error-handling-patterns` — sender error routing (RetryAfter transparent,
  BadRequest pass-through), log-OR-raise, narrow catches, no bare `except`.
- READ `structured-logging` — event naming, bound_contextvars, boundary logging;
  new events registered in `logging-events.md`.
- READ `python-testing-strategies` — AAA, factory fixtures, AsyncMock at boundaries,
  no sleep in tests (injectable clock/sleeper for the sender).
- READ `telegram-features` (+ `references/rate-limits.md`, `references/forum-topics.md`)
  — flood limits, error matrix, editForumTopic icon gotcha, service-message fields,
  RetryAfter semantics (aiogram never auto-retries user calls).
- READ `async-python-patterns` — worker-task lifecycle, strong refs, Queue/deque +
  Event, drain-then-cancel shutdown, injectable sleeper, CancelledError re-raise.
- READ `python-design-patterns` — GroupSender = Facade over Bot for group I/O;
  `GroupApi` Protocol (structural, consumer-side); no speculative abstraction.
- READ `python-layered-architecture` — placement: transport gateway in
  `libs/telegram/`, Protocol lives with consumer (`libs/topics/topic_service.py`).
- READ `postgres-patterns` — migration (DROP NOT NULL is safe online), $1 params,
  short transactions.
- READ `mock-telegram-server` — mock routes `editForumTopic` + `pinChatMessage`
  (verified `tests/mock_server/server.py:178,187`) — no mock-parity additions needed.
- SKIP `redis-patterns` — no new Redis state (sender queues are process-local
  transient UI transport; DB journal is the restart-recovery source — CLAUDE.md
  «State» rule satisfied by the queue journal, Change D).
- SKIP `fastapi-patterns` — no API routes touched.
- SKIP `docker-patterns` / `docker-networking-images` — no deployment change.
- SKIP `python-performance` — no hot path (≤20 actions/min by definition).
- SKIP `test-quality` — logic is covered by parametrized unit + drift-locks; no new
  complex pure-domain algorithm beyond slotting (already property-tested).
- `tighten-types` / `try-except` — Execute-time audit skills, run there.

## External-API verification ledger (dev-plan §3)

All verified 2026-07-06 against the INSTALLED package (`uv run python`, aiogram
3.29.1, `__api_version__` 10.1) — signatures printed live, not recalled:

- [x] `TelegramRetryAfter(method, message, retry_after)` — `retry_after: int`
  instance attr (source inspected). Test construction pattern:
  `TelegramRetryAfter(method=None, message="...", retry_after=N)` (established in
  `tests/libs/middleware/test_error_handler.py:34`).
- [x] Exceptions module: `TelegramBadRequest`, `TelegramNotFound`,
  `TelegramForbiddenError`, `TelegramRetryAfter`, `TelegramAPIError` — all present.
- [x] `Bot.edit_forum_topic(chat_id, message_thread_id, name=None,
  icon_custom_emoji_id=None) -> bool` — omitted kwargs keep current values.
- [x] `Bot.pin_chat_message(chat_id, message_id, business_connection_id=None,
  disable_notification=None) -> bool` — NO `message_thread_id` param (pin is
  chat-wide by message id).
- [x] `Bot.create_forum_topic(chat_id, name, icon_color=None,
  icon_custom_emoji_id=None) -> ForumTopic`.
- [x] `Bot.send_message / send_photo / send_document / send_video` — all accept
  `message_thread_id`, `parse_mode`, `reply_markup`; return `Message`.
- [x] `Bot.edit_message_text(text, chat_id, message_id, parse_mode, reply_markup)
  -> Message | bool`; `edit_message_caption`, `edit_message_reply_markup` same shape.
- [x] Service content types (aiogram `ContentType` enum, printed):
  `forum_topic_created/edited/closed/reopened`, `general_forum_topic_hidden/unhidden`,
  `pinned_message`, `new_chat_members`, `left_chat_member`,
  `message_auto_delete_timer_changed`, `delete_chat_photo`, `new_chat_photo`.
- [x] Retry semantics: aiogram auto-retries 429 ONLY inside the polling loop — we
  run webhooks; every user-initiated call raises `TelegramRetryAfter`
  (telegram-features skill, error matrix + rate-limits reference).
- [x] Flood numbers: 20 msgs/min/group; sends+edits share the budget
  (tdlib/td#3034, design-verified 2026-07-06); «message is not modified» raised on
  no-op edits; callback answer window ~10–15 s.
- [x] Mock server routes `createForumTopic` / `editForumTopic` / `pinChatMessage`
  (`tests/mock_server/server.py:178-187`, handlers in `methods/forum.py`) — closes
  the hand-off's READ-FIRST item 9.
- [x] `lab_intake_queue.reply_message_id` is `bigint NOT NULL`
  (`db/migrations/lab/002_intake_queue.sql:13`) — migration required (Task 11).
- [x] Library evaluation for pacing: `aiolimiter` is NOT a dependency; evaluated
  and REJECTED — `AsyncLimiter` has no external pause (RetryAfter must freeze the
  whole queue) and no drain-rate halving; the worker is already serialized, so a
  sliding-window timestamp deque (~15 lines) is simpler and fully testable with an
  injected clock. `stamina` (installed) retries by re-calling — wrong shape for a
  paced FIFO queue. No new dependency.
- [x] `libs/core/mrz.py` VERIFIES check digits but does NOT parse dates — Task 18
  adds date extraction (TD3 line2 spans: dob `[13:19]`, expiry `[21:27]`, `YYMMDD`).
- [x] asyncpg: `ALTER TABLE … ALTER COLUMN … DROP NOT NULL` is metadata-only
  (postgres-patterns; no rewrite, safe at startup migration).

## Clarify log (dev-plan §5) — every fork closed, NOTHING open

1. **Design's `_svc` description vs code.** Design §4.4 says ManagerAccessMiddleware
   «already keeps» forum service types; the actual list
   (`libs/middleware/feature/manager_access.py:139`) is only
   `("pinned_message", "delete_chat_photo", "new_chat_photo")`. Resolution: the new
   shared frozenset is the UNION (all 12 service types from the verified
   `ContentType` list above); both middlewares use it. Widening
   ManagerAccessMiddleware is safe: its `_svc` check only affects PRIVATE chats
   (group messages pass through at the next check anyway), and forum service types
   do not occur in plain private DMs.
2. **HeaderAnimator vs the drift-lock.** The animator's direct
   `bot.edit_message_text` (`intake_render.py:109`) would violate Task 10's
   drift-lock. The animator is DELETED only in fix-2 (§4.11 #10.2a). Resolution:
   in fix-1 the animator is constructed with the sender (one-line swap); its ticks
   coalesce per message id, so queue depth stays 1 and the pace caps the dots.
3. **`apps/lab/features/dialog/handlers.py:206`** (`cb.bot.send_message` into the
   lab group on ✅ commit) is not in the design's consumer list but IS direct group
   I/O — rewired through the sender (grill #10 inversion: keeping ANY direct call
   guarantees failure).
4. **TopicService transport.** Design: topic creation/rebuild rides the sender.
   Resolution: `GroupApi` Protocol defined in `libs/topics/topic_service.py`
   (consumer side); `TopicService.__init__(bot: GroupApi, redis)` — aiogram `Bot`
   satisfies it structurally (existing non-lab constructions unchanged), the lab
   provider passes the `GroupSender`. Param keeps the name `bot` (it is the
   bot-shaped transport; renaming would churn 13 call sites for no information).
5. **«Large retry_after» threshold** (design gives no number): `retry_after ≥ 10 s`
   → drain rate halves (9/min) for the next 60 s. Constants named in code.
6. **Journal-first mechanics** (Change D concretized): `intake_file` (attempt 0)
   INSERTs the queue row right after capture with `reply_message_id=NULL`,
   `next_attempt_at = now + 300 s` (`JOURNAL_GRACE_S`); after the placeholder posts,
   `set_queue_reply(queue_id, reply_id)` fills the anchor; success → `mark_done`;
   clean no-trail turn → `mark_done` + fallback reply (returns True — nothing to
   retry); engine failure (`error_text`) → `redue(queue_id, now + interval,
   category)` (NO second INSERT). On `attempt > 0` the poller owns the row —
   `intake_file` never touches the queue (today's contract kept). One row per file.
7. **Brain freshness text** (`ai/surfaces/lab-operator/CLAUDE.md:83-84,92-95`) still
   teaches the 1-week/2-month bands — synced to the 14-day rule in Task 17
   (knowledge-sync gate; design §4.7 listed only spec/docs sites).
8. **`unreadable` gate placement:** FIRST gate in `apply_slotting` (before the
   video and `is_form` gates) — an unreadable file yields no reliable
   `is_ultrasound`/`name_match`, so no later gate may fire. Satisfies the design's
   «checked before the `is_form` gate; slots untouched».
9. **MRZ date parsing pivots** (Task 18): dob `YY` → `20YY` when
   `YY ≤ today.year % 100`, else `19YY`; expiry `YY` → always `20YY`. Issue date is
   NOT in the MRZ (TD3 has none) — `issue_in_future` comes only from printed fields.
10. **Pacing implementation:** hand-rolled sliding-window deque inside the single
    per-chat worker (see ledger — aiolimiter rejected). Clock (`time.monotonic`)
    and sleeper (`asyncio.sleep`) are constructor-injectable for tests.
11. **Placeholder text after the reorder:** the placeholder now posts AFTER
    download+capture, so the «uploading» stage has no message; attempt-0 posts
    `recognizing()` (photo/PDF) / `video_checking()` (video) directly. The
    `uploading()` / `video_uploading()` templates stay (poller re-runs still edit
    the existing reply through `_ensure_reply`'s `uploading_text` param).
12. **#12B brain rule** («record it as seen» before the intent fork) is ALREADY
    APPLIED (`ai/surfaces/lab-operator/CLAUDE.md:53-63`, committed `c96be667`) —
    Task 15 only drift-locks it; Execute smoke-tests it live.
13. **`advisor_context.py::PASSPORT_FRESH_DAYS = 60`** is PASSPORT-read freshness
    (a different concept) — NOT touched by the 14-day analysis rule. Do not «unify».
14. **Coalesced-edit await semantics:** a superseded edit's future resolves with
    `None` immediately (design: «resolves normally, marked superseded»).
15. **Sender shutdown:** provider `yield`s, then `await sender.stop()` — drain up
    to 5 s, then cancel workers and cancel leftover futures.
16. **`_ACCEPT_VERDICTS`** keeps `ACCEPTED_STALE` (legacy trail reads) — comment
    updated, drift-lock asserts no WRITER emits it.
17. **Retry intervals import direction:** `lab_intake_service` imports
    `RETRY_TRANSIENT_S` / `RETRY_CREDIT_S` from `intake_queue_poller` — safe, the
    poller imports the service only lazily inside functions (no cycle).
18. **`QueueRow.file_kind` / poller mime derivation** — untouched (GOTCHA: keep the
    video absolute-path branch and photo/PDF scratch branch intact).

## Norms & Safeguards

- Naming: snake_case events; new events registered in
  `docs/system/apps/lab/logging-events.md` in the same task that adds them.
- Sender events: `group_send_retry_after` (WARNING, `chat_id`, `retry_after`,
  `kind`), `group_send_dropped_coalesced` (DEBUG), `group_send_dropped_noop`
  (DEBUG), `group_send_queue_depth_high` (WARNING at >20), `group_sender_stopped`
  (INFO, `pending`).
- Intake events: `lab_intake_render_failed` (ERROR, exception), `lab_intake_no_trail`
  (WARNING), `lab_intake_retry outcome=repainted` (INFO), `group_message_ignored`
  (INFO, guard).
- Invariants that must never break: (a) a file with a `files` row + GCS blob exists
  BEFORE any operator run; (b) after a trail entry exists the file NEVER enters the
  queue for a re-run — render failures are logged, never parked; (c) `intake_file`
  never raises into its supervising caller; (d) per-message FIFO in the sender —
  coalescing only DROPS superseded edits, never reorders.
- Error surfacing: every prod-reachable error path emits `logger.error` /
  `logger.exception` (→ `TelegramErrorHandler` → error topic). The no-trail fallback
  reply is the bilingual user-facing surface for the operator.
- No PII in exception messages; log fields may carry names per logging.md §2.
- Security: no SQL interpolation ($1 params only); no new secrets; no new inputs
  beyond Telegram updates already gated by the guard.
- Risk & rollback: every task is one green commit — rollback = `git revert` of
  that commit. The ONLY schema change (Task 11) is a metadata-only
  `DROP NOT NULL` — backward-read-safe for the not-yet-deployed lab code (prod
  predates `lab_intake_queue` entirely, design §4.13 note); reverse migration if
  ever needed = backfill NULLs then re-add the constraint in a NEW migration
  (database.md §18 — never edit an applied one). Nothing here touches prod data;
  NOTHING is deployed by this phase (master only).

## File map (created / modified)

| File | Task | Change |
|---|---|---|
| `libs/telegram/service_messages.py` | 1 | NEW — `SERVICE_CONTENT_TYPES` frozenset |
| `libs/middleware/feature/manager_access.py` | 1 | use shared frozenset |
| `libs/middleware/feature/topic_group_guard.py` | 2 | ignore bot + service messages |
| `libs/middleware/dispatcher/error_handler.py` | 3 | `_call_guarded` helper |
| `libs/telegram/group_sender.py` | 4–6 | NEW — the flood-aware sender |
| `libs/topics/topic_service.py` | 7 | `GroupApi` Protocol; `bot: GroupApi` |
| `apps/lab/providers/group_sender.py` | 7 | NEW — APP-scope provider |
| `apps/lab/providers/lab.py` | 7/9 | topic/send/board providers get the sender |
| `apps/lab/providers/intake.py` | 8 | intake service gets the sender |
| `apps/lab/services/lab_intake_service.py` | 8/12/13/14 | sender rewire; reorder; split |
| `apps/lab/features/board/intake_render.py` | 8 | animator drives the sender |
| `apps/lab/features/board/handlers.py` | 9 | premature reply + card edits via sender |
| `apps/lab/services/board_service.py` | 9 | sends/pin via sender |
| `apps/lab/services/send_service.py` | 9 | card posts/edits/rename via sender |
| `apps/lab/features/dialog/handlers.py` | 9 | ✅-commit group post via sender |
| `tests/apps/lab/test_no_direct_group_io.py` | 10 | NEW drift-lock |
| `db/migrations/lab/005_queue_reply_nullable.sql` | 11 | NEW migration |
| `apps/lab/repositories/lab_repo.py` | 11 | `enqueue(due_at, NULL reply)` + `set_queue_reply` + `redue`; `QueueRow.reply_message_id: int \| None` |
| `apps/lab/services/intake_queue_poller.py` | 14 | trail-repaint before re-run |
| `apps/lab/features/board/templates.py` | 13/17 | `could_not_process()`; REJECTED_OLD text |
| `libs/vision/gemini_reader.py` | 15 | widened doc_type list |
| `ai/mcp/document-reader/CLAUDE.md` | 15 | canonical types line |
| `ai/surfaces/lab-operator/CLAUDE.md` | 16/17 | unreadable rule; 14-day text |
| `apps/lab/mcp_tools.py` | 16 | optional `unreadable` in `_RECORD_SCHEMA` |
| `apps/lab/services/slotting.py` | 16/17 | unreadable gate; `MAX_AGE_DAYS=14` |
| `apps/lab/models/enums.py` | 17 | `Freshness.STALE` deleted; legacy comments |
| `libs/core/passport_dates.py` | 18 | NEW — date facts |
| `libs/llm/mcp/tools/read_file.py` | 18 | append `date_checks` for passports |
| `ai/common/rules/passport-authenticity.md` | 18 | date-logic → date_checks line |
| `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` | 18 | same |
| `apps/potential/.../track_b/producer_dialog.py` | 19 | THINK_HARD_LINE |
| `docs/system/apps/lab/intake.md` + `logging-events.md` | 12/17 | spec sync |

## Task graph

Order: 1 → 2; 3 `[P]`; 4 → 5 → 6 → 7 → {8, 9} → 10; 11 → 12 → 13 → 14;
15 `[P]`, 16 `[P]`, 17 `[P]`, 18 `[P]`, 19 `[P]`; 20 last (after 14).
`[P]` = independent of the sender/journal chains; any order.
Task 12 depends on 8 (sender-based `_ensure_reply`) AND 11 (repo journal methods).

**Execution batches (owner 2026-07-07): Execute runs as TWO sessions of 10.**
- **Batch A = Tasks 1–10** — guard (#6) + middleware (#7) + the whole
  GroupSender chain incl. its drift-lock. Self-contained: suite green, all
  lab-group I/O flood-safe, no half-state.
- **Batch B = Tasks 11–20** — journal-first intake chain + the five `[P]`
  tasks + the regression pins. Only cross-batch dependency: Task 12 consumes
  Task 8's sender helpers (satisfied — A lands first).
At the end of session A: update the hand-off (Execute checkpoint «done through
Task 10», commit hash), keep `NEXT: Execute (batch B, Tasks 11–20)`, commit,
`/clear`. The Execute stage tick in the checklist happens only when Task 20 is
green.

---

### Task 1: Shared service-message frozenset

**Files:**
- Create: `libs/telegram/service_messages.py`
- Modify: `libs/middleware/feature/manager_access.py:139-141`
- Test: `tests/libs/telegram/test_service_messages.py` (new),
  `tests/libs/middleware/test_manager_access.py` (existing stays green)

**Interfaces:**
- Produces: `SERVICE_CONTENT_TYPES: frozenset[str]` — importable by both
  middlewares (Task 2 consumes it).

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/telegram/test_service_messages.py
"""SERVICE_CONTENT_TYPES — one shared list for both group/DM middlewares."""

from aiogram.enums import ContentType

from libs.telegram.service_messages import SERVICE_CONTENT_TYPES


def test_covers_forum_and_chat_service_types() -> None:
    expected = {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.FORUM_TOPIC_EDITED,
        ContentType.FORUM_TOPIC_CLOSED,
        ContentType.FORUM_TOPIC_REOPENED,
        ContentType.GENERAL_FORUM_TOPIC_HIDDEN,
        ContentType.GENERAL_FORUM_TOPIC_UNHIDDEN,
        ContentType.PINNED_MESSAGE,
        ContentType.NEW_CHAT_MEMBERS,
        ContentType.LEFT_CHAT_MEMBER,
        ContentType.MESSAGE_AUTO_DELETE_TIMER_CHANGED,
        ContentType.DELETE_CHAT_PHOTO,
        ContentType.NEW_CHAT_PHOTO,
    }
    assert {ContentType(v) for v in SERVICE_CONTENT_TYPES} == expected


def test_is_a_frozenset_of_plain_values() -> None:
    # Message.content_type returns the str value — membership must work on str.
    assert isinstance(SERVICE_CONTENT_TYPES, frozenset)
    assert "pinned_message" in SERVICE_CONTENT_TYPES
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/libs/telegram/test_service_messages.py -v`
Expected: FAIL — `ModuleNotFoundError: libs.telegram.service_messages`

- [ ] **Step 3: Implement**

```python
# libs/telegram/service_messages.py
"""Service-message content types shared by the group/DM middlewares.

ONE list (design §4.4): `TopicGroupGuard` silently ignores these in the lab
group; `ManagerAccessMiddleware` passes them through in private chats. Values
mirror aiogram's ContentType service members (verified against aiogram 3.29.1).
"""

from aiogram.enums import ContentType

SERVICE_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        ContentType.FORUM_TOPIC_CREATED,
        ContentType.FORUM_TOPIC_EDITED,
        ContentType.FORUM_TOPIC_CLOSED,
        ContentType.FORUM_TOPIC_REOPENED,
        ContentType.GENERAL_FORUM_TOPIC_HIDDEN,
        ContentType.GENERAL_FORUM_TOPIC_UNHIDDEN,
        ContentType.PINNED_MESSAGE,
        ContentType.NEW_CHAT_MEMBERS,
        ContentType.LEFT_CHAT_MEMBER,
        ContentType.MESSAGE_AUTO_DELETE_TIMER_CHANGED,
        ContentType.DELETE_CHAT_PHOTO,
        ContentType.NEW_CHAT_PHOTO,
    }
)
```

(`ContentType` is a `StrEnum`-like — members compare equal to their `str` values, so
membership checks on `message.content_type` work for both enum and raw str.)

In `manager_access.py`, replace the local tuple (lines 139-141):

```python
        _svc = ("pinned_message", "delete_chat_photo", "new_chat_photo")
        if event.content_type in _svc:
            return await handler(event, data)
```

with:

```python
        if event.content_type in SERVICE_CONTENT_TYPES:
            return await handler(event, data)
```

and add the import at the top: `from libs.telegram.service_messages import
SERVICE_CONTENT_TYPES`.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/libs/telegram/test_service_messages.py tests/libs/middleware/test_manager_access.py -v`
Expected: ALL PASS (manager-access behaviour widens only for service types absent
in private DMs).

- [ ] **Step 5: Commit**

```bash
git add libs/telegram/service_messages.py libs/middleware/feature/manager_access.py \
  tests/libs/telegram/test_service_messages.py
git commit -m "feat(lab-fix1): shared SERVICE_CONTENT_TYPES frozenset (#6a)"
```

---

### Task 2: TopicGroupGuard ignores bot-authored + service messages (#6)

**Files:**
- Modify: `libs/middleware/feature/topic_group_guard.py:88-119` (`_on_message`)
- Test: `tests/libs/middleware/test_topic_group_guard.py` (extend)

**Interfaces:**
- Consumes: `SERVICE_CONTENT_TYPES` (Task 1).
- Produces: guard semantics — bot-authored OR service message in the guarded group →
  return `None` (no delete, no hint, NOT passed to handlers), INFO
  `group_message_ignored`.

- [ ] **Step 1: Write the failing tests** (append to the existing test module,
  reusing its fixtures/builders — read the module first and follow its message
  factory; the assertions below are the contract)

```python
async def test_bot_service_message_is_ignored(guard, handler) -> None:
    # forum_topic_created arrives authored by OUR bot on every topic creation
    msg = make_message(
        chat_id=GROUP_ID,
        thread_id=BOARD_TOPIC_ID,
        from_user=make_user(is_bot=True),
        content_type="forum_topic_created",
        text=None,
    )
    result = await guard(handler, msg, {})
    assert result is None
    handler.assert_not_awaited()          # NOT passed through
    msg.delete.assert_not_awaited()       # no delete attempt
    msg.answer.assert_not_awaited()       # no «нет доступа» hint


async def test_foreign_bot_photo_is_ignored_not_intaken(guard, handler) -> None:
    # Bot API 10.0: bots can see certain other bots' group messages — a foreign
    # bot's photo must NOT reach handlers (paid intake).
    msg = make_message(
        chat_id=GROUP_ID,
        thread_id=GIRL_TOPIC_ID,
        from_user=make_user(is_bot=True),
        content_type="photo",
    )
    result = await guard(handler, msg, {})
    assert result is None
    handler.assert_not_awaited()


async def test_human_junk_text_still_deleted(guard, handler) -> None:
    # regression: the existing delete+hint path must survive
    msg = make_message(
        chat_id=GROUP_ID,
        thread_id=BOARD_TOPIC_ID,
        from_user=make_user(is_bot=False),
        content_type="text",
        text="junk",
    )
    await guard(handler, msg, {})
    msg.delete.assert_awaited_once()
```

- [ ] **Step 2: Run to verify the new tests fail**

Run: `pytest tests/libs/middleware/test_topic_group_guard.py -v`
Expected: the two new `ignored` tests FAIL (today the guard delete-attempts and
posts the hint — proven red by probe P3 in the Self-verify block); the regression
test PASSES already.

- [ ] **Step 3: Implement** — at the top of `_on_message`, before the board-topic
  branch:

```python
        if (msg.from_user is not None and msg.from_user.is_bot) or (
            msg.content_type in SERVICE_CONTENT_TYPES
        ):
            # Bot-authored + service messages are silently IGNORED (design §4.4):
            # nothing here is ours to delete (undeletable service lines, admin
            # bots) nor to process (a foreign bot's file must never reach the
            # paid intake — Bot API 10.0 lets bots see certain bot messages).
            logger.info(
                "group_message_ignored",
                chat_id=msg.chat.id,
                content_type=msg.content_type,
                from_bot=bool(msg.from_user and msg.from_user.is_bot),
            )
            return None
```

Import `SERVICE_CONTENT_TYPES` from `libs.telegram.service_messages`.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/libs/middleware/test_topic_group_guard.py -v` → ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/feature/topic_group_guard.py \
  tests/libs/middleware/test_topic_group_guard.py
git commit -m "fix(lab-fix1): guard ignores bot/service messages (#6, F-C2)"
```

---

### Task 3: `_call_guarded` — the retry branch gets the same catches (#7) `[P]`

**Files:**
- Modify: `libs/middleware/dispatcher/error_handler.py`
- Test: `tests/libs/middleware/test_error_handler.py` (extend)

**Interfaces:**
- Produces: unchanged middleware contract; internally BOTH the first attempt and the
  post-RetryAfter retry run through one guarded call.

- [ ] **Step 1: Write the failing tests**

```python
class TestRetryBranchGuarded:
    async def test_retry_stale_callback_swallowed(self, event, data) -> None:
        # F-C3: flood → sleep 17s → re-run → answerCallbackQuery «query is too
        # old» FROM THE RETRY must be swallowed at DEBUG, not raised.
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(
            side_effect=[
                TelegramRetryAfter(method=None, message="flood", retry_after=17),  # type: ignore[arg-type]
                TelegramBadRequest(
                    method=None,  # type: ignore[arg-type]
                    message="query is too old and response timeout expired",
                ),
            ],
        )
        with patch("libs.middleware.dispatcher.error_handler.asyncio.sleep"):
            result = await middleware(handler, event, data)
        assert result is None
        assert handler.await_count == 2

    async def test_retry_forbidden_swallowed(self, event, data) -> None:
        middleware = TelegramErrorMiddleware()
        handler = AsyncMock(
            side_effect=[
                TelegramRetryAfter(method=None, message="flood", retry_after=5),  # type: ignore[arg-type]
                TelegramForbiddenError(method=None, message="Forbidden"),  # type: ignore[arg-type]
            ],
        )
        with patch("libs.middleware.dispatcher.error_handler.asyncio.sleep"):
            result = await middleware(handler, event, data)
        assert result is None

    async def test_retry_unexpected_bug_still_logged_swallowed(
        self, event
    ) -> None:
        middleware = TelegramErrorMiddleware()
        data = {"event_from_user": MagicMock(id=1), "bot": AsyncMock()}
        handler = AsyncMock(
            side_effect=[
                TelegramRetryAfter(method=None, message="flood", retry_after=5),  # type: ignore[arg-type]
                ValueError("bug in handler"),
            ],
        )
        with patch("libs.middleware.dispatcher.error_handler.asyncio.sleep"):
            result = await middleware(handler, event, data)
        assert result is None
```

- [ ] **Step 2: Run to verify fail**

Run: `pytest tests/libs/middleware/test_error_handler.py -v`
Expected: the three new tests FAIL — the retry call sits inside
`except TelegramRetryAfter`, its exceptions bypass the sibling `except` clauses
(proven red by probe P2). Existing tests PASS.

- [ ] **Step 3: Implement** — restructure the middleware:

```python
class TelegramErrorMiddleware(BaseMiddleware):
    """Global middleware: Telegram API errors + unhandled exception logging.

    - TelegramRetryAfter: sleep + 1 retry (the retry runs through the SAME
      guarded call — design fix-1 §4.3); a second RetryAfter re-raises.
    - TelegramBadRequest "message is not modified" / "query is too old": swallow.
    - TelegramForbiddenError: log warning, swallow.
    - Any other Exception: logger.exception, swallow.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await self._call_guarded(handler, event, data)
        except TelegramRetryAfter as e:
            logger.warning("telegram_retry_after", retry_after=e.retry_after)
            await asyncio.sleep(e.retry_after)
            try:
                return await self._call_guarded(handler, event, data)
            except TelegramRetryAfter:
                logger.error("telegram_retry_after_twice", retry_after=e.retry_after)
                raise

    async def _call_guarded(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        """One attempt with the full BadRequest/Forbidden/bug handling.
        TelegramRetryAfter deliberately propagates — the caller owns it."""
        try:
            return await handler(event, data)
        except TelegramRetryAfter:
            raise
        except TelegramBadRequest as e:
            msg = str(e)
            if "message is not modified" in msg:
                logger.debug("telegram_message_not_modified")
                return None
            if "query is too old" in msg:
                logger.debug("stale_callback_query_ignored")
                return None
            raise
        except TelegramForbiddenError:
            logger.warning("telegram_user_blocked_bot")
            return None
        except Exception:
            user = data.get("event_from_user")
            user_id: int | None = user.id if user else None
            logger.exception("unhandled_error", user_id=user_id)
            return None
```

Note: `except TelegramRetryAfter: raise` BEFORE the broad `except Exception` keeps
the retry ownership in `__call__` (RetryAfter must not be swallowed as
`unhandled_error`). Other `TelegramBadRequest` strings still propagate out of
`_call_guarded` AND out of `__call__` (unchanged contract — the existing
`test_raises_other_bad_requests` pins it).

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/libs/middleware/test_error_handler.py -v` → ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/middleware/dispatcher/error_handler.py \
  tests/libs/middleware/test_error_handler.py
git commit -m "fix(lab-fix1): error-middleware retry runs guarded (#7, F-C3)"
```

---

### Task 4: GroupSender core — queue, worker, API, shutdown (#14 Change A, part 1)

**Files:**
- Create: `libs/telegram/group_sender.py`
- Test: `tests/libs/telegram/test_group_sender.py` (new)

**Interfaces (produced — Tasks 5-9, 12-14 rely on these exact signatures):**

```python
class GroupSender:
    def __init__(
        self,
        bot: Bot,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None: ...
    async def send_message(self, chat_id: int, *, message_thread_id: int,
        text: str, parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None) -> Message: ...
    async def send_photo(self, chat_id: int, photo: str, *,
        message_thread_id: int, caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None) -> Message: ...
    async def send_document(self, chat_id: int, document: str, *,
        message_thread_id: int, caption: str | None = None,
        parse_mode: str | None = None) -> Message: ...
    async def send_video(self, chat_id: int, video: str, *,
        message_thread_id: int, caption: str | None = None,
        parse_mode: str | None = None) -> Message: ...
    async def edit_message_text(self, chat_id: int, message_id: int, text: str,
        *, parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None) -> None: ...
    async def edit_message_caption(self, chat_id: int, message_id: int,
        caption: str, *, parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None) -> None: ...
    async def edit_message_reply_markup(self, chat_id: int, message_id: int,
        reply_markup: InlineKeyboardMarkup | None) -> None: ...
    async def pin_chat_message(self, chat_id: int, message_id: int, *,
        disable_notification: bool = True) -> None: ...
    async def create_forum_topic(self, chat_id: int, name: str, *,
        icon_color: int | None = None,
        icon_custom_emoji_id: str | None = None) -> ForumTopic: ...
    async def edit_forum_topic(self, chat_id: int, message_thread_id: int, *,
        name: str | None = None,
        icon_custom_emoji_id: str | None = None) -> None: ...
    async def delete_forum_topic(self, chat_id: int,
        message_thread_id: int) -> None: ...
    async def hide_general_forum_topic(self, chat_id: int) -> None: ...
    async def stop(self) -> None: ...   # drain ≤5 s, then cancel
```

Semantics: awaiting a send resolves with the sent `Message` after the queue
executes it; `BadRequest`/`NotFound`/`Forbidden` re-raise into the awaiting caller;
`TelegramRetryAfter` NEVER reaches the caller (Task 5).

- [ ] **Step 1: Write the failing tests**

```python
# tests/libs/telegram/test_group_sender.py
"""GroupSender — per-chat FIFO queue over the bot (fix-1 §4.1)."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest

from libs.telegram.group_sender import GroupSender


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock(spec=Bot)
    b.send_message.return_value = MagicMock(message_id=7)
    return b


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest_asyncio.fixture
async def sender(bot: AsyncMock, clock: FakeClock) -> GroupSender:
    async def instant_sleep(seconds: float) -> None:
        clock.now += seconds  # advance virtual time instead of waiting

    s = GroupSender(bot, clock=clock, sleeper=instant_sleep)
    yield s
    await s.stop()


async def test_send_returns_the_sent_message(sender, bot) -> None:
    msg = await sender.send_message(-100, message_thread_id=5, text="hi")
    assert msg.message_id == 7
    bot.send_message.assert_awaited_once_with(
        chat_id=-100, message_thread_id=5, text="hi",
        parse_mode=None, reply_markup=None,
    )


async def test_fifo_order_within_a_chat(sender, bot) -> None:
    order: list[str] = []

    async def record(**kwargs) -> MagicMock:
        order.append(kwargs["text"])
        return MagicMock(message_id=1)

    bot.send_message.side_effect = record
    await asyncio.gather(
        sender.send_message(-100, message_thread_id=1, text="a"),
        sender.send_message(-100, message_thread_id=1, text="b"),
        sender.send_message(-100, message_thread_id=1, text="c"),
    )
    assert order == ["a", "b", "c"]


async def test_bad_request_reraises_to_the_caller(sender, bot) -> None:
    bot.edit_message_text.side_effect = TelegramBadRequest(
        method=None, message="Bad Request: message to edit not found"  # type: ignore[arg-type]
    )
    with pytest.raises(TelegramBadRequest):
        await sender.edit_message_text(-100, 9, "x")


async def test_stop_drains_pending_items(bot, clock) -> None:
    async def instant_sleep(seconds: float) -> None:
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=instant_sleep)
    fut = asyncio.ensure_future(
        s.send_message(-100, message_thread_id=1, text="last")
    )
    await s.stop()
    assert (await fut).message_id == 7
```

- [ ] **Step 2: Run to verify fail**

Run: `pytest tests/libs/telegram/test_group_sender.py -v`
Expected: FAIL — `ModuleNotFoundError: libs.telegram.group_sender`.

- [ ] **Step 3: Implement the core**

```python
# libs/telegram/group_sender.py
"""GroupSender — the ONE flood-aware gateway for forum-group sends/edits
(Конвейер-1-fix-1 design §4.1, Change A).

Telegram gives every group ONE ~20-actions/minute budget SHARED by sends and
edits (TDLib maintainer, tdlib/td#3034). This class is the single choke point:
a per-chat FIFO queue drained by one worker task per chat, paced at
MAX_ACTIONS_PER_MINUTE, with ≥ SAME_MESSAGE_EDIT_SPACING_S between edits of the
same message. `TelegramRetryAfter` pauses the WHOLE per-chat queue and retries
the item transparently (the caller never sees the 429 — the PTB "global brake"
model); a large retry_after additionally halves the drain rate for a minute.
No-op edits are suppressed locally; a newer queued edit for the same message
DROPS the older waiting one (coalescing) — drops never reorder, per-message
FIFO holds. BadRequest / NotFound / Forbidden re-raise into the awaiting
caller: business handling stays at the call site.

The Конвейер-2 doctor group is the second consumer (rule-of-two → libs).
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import structlog
from aiogram.exceptions import TelegramRetryAfter

if TYPE_CHECKING:
    from aiogram import Bot
    from aiogram.types import ForumTopic, InlineKeyboardMarkup, Message

logger = structlog.get_logger(__name__)

# 20 msgs/min per group, sends+edits SHARED (tdlib/td#3034) — 18 leaves headroom.
MAX_ACTIONS_PER_MINUTE = 18
PACING_WINDOW_S = 60.0
# Heuristic same-message edit spacing — no documented per-message number exists.
SAME_MESSAGE_EDIT_SPACING_S = 1.1
# retry_after at/above this halves the drain rate for HALVED_DRAIN_WINDOW_S.
LARGE_RETRY_AFTER_S = 10
HALVED_DRAIN_WINDOW_S = 60.0
QUEUE_DEPTH_WARN = 20
DRAIN_TIMEOUT_S = 5.0

type EditKey = tuple[int, int]  # (chat_id, message_id)


@dataclass(slots=True)
class _Action:
    run: Callable[[], Awaitable[Any]]
    future: asyncio.Future[Any]
    kind: str  # "send" | "edit" | "topic" | "pin" — logging + pacing label
    edit_key: EditKey | None = None  # set → coalescible (edits only)
    content_hash: str | None = None  # set → no-op-suppressible
    superseded: bool = False


class GroupSender:
    __slots__ = (
        "_bot",
        "_clock",
        "_halved_until",
        "_last_content",
        "_last_edit_at",
        "_queues",
        "_sent_at",
        "_sleeper",
        "_stopping",
        "_wakeups",
        "_workers",
    )

    def __init__(
        self,
        bot: Bot,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._bot = bot
        self._clock = clock
        self._sleeper = sleeper
        self._queues: dict[int, deque[_Action]] = {}
        self._wakeups: dict[int, asyncio.Event] = {}
        self._workers: dict[int, asyncio.Task[None]] = {}
        self._sent_at: dict[int, deque[float]] = {}
        self._halved_until: dict[int, float] = {}
        self._last_edit_at: dict[EditKey, float] = {}
        self._last_content: dict[EditKey, str] = {}
        self._stopping = False

    # ------------------------------------------------------------------ #
    # Public API — mirrors the aiogram calls the lab uses today.          #
    # ------------------------------------------------------------------ #
    async def send_message(
        self,
        chat_id: int,
        *,
        message_thread_id: int,
        text: str,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> Message:
        return await self._submit(
            chat_id,
            kind="send",
            run=lambda: self._bot.send_message(
                chat_id=chat_id,
                message_thread_id=message_thread_id,
                text=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
            ),
        )

    # send_photo / send_document / send_video follow the same shape —
    # implement all three now (signatures from the Interfaces block above),
    # each a lambda over the matching self._bot call with kind="send".

    async def edit_message_text(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        *,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> None:
        key = (chat_id, message_id)
        await self._submit(
            chat_id,
            kind="edit",
            edit_key=key,
            content_hash=_content_hash("text", text, reply_markup),
            run=lambda: self._bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=text,
                parse_mode=parse_mode,
                reply_markup=reply_markup,
            ),
        )

    # edit_message_caption / edit_message_reply_markup follow the same shape
    # (content_hash prefixes "caption" / "markup" so cross-kind edits of one
    # message never false-dedup).

    async def pin_chat_message(
        self, chat_id: int, message_id: int, *, disable_notification: bool = True
    ) -> None:
        await self._submit(
            chat_id,
            kind="pin",
            run=lambda: self._bot.pin_chat_message(
                chat_id=chat_id,
                message_id=message_id,
                disable_notification=disable_notification,
            ),
        )

    async def create_forum_topic(
        self,
        chat_id: int,
        name: str,
        *,
        icon_color: int | None = None,
        icon_custom_emoji_id: str | None = None,
    ) -> ForumTopic:
        return await self._submit(
            chat_id,
            kind="topic",
            run=lambda: self._bot.create_forum_topic(
                chat_id=chat_id,
                name=name,
                icon_color=icon_color,
                icon_custom_emoji_id=icon_custom_emoji_id,
            ),
        )

    # edit_forum_topic / delete_forum_topic / hide_general_forum_topic follow
    # the same shape with kind="topic". edit_forum_topic passes kwargs through
    # UNCHANGED — an omitted icon_custom_emoji_id must stay omitted (None =
    # keep the icon; "" would strip it).

    async def stop(self) -> None:
        """Drain up to DRAIN_TIMEOUT_S, then cancel workers + leftover futures."""
        self._stopping = True
        for wake in self._wakeups.values():
            wake.set()
        workers = [t for t in self._workers.values() if not t.done()]
        if workers:
            try:
                async with asyncio.timeout(DRAIN_TIMEOUT_S):
                    await asyncio.gather(*workers, return_exceptions=True)
            except TimeoutError:
                for t in workers:
                    t.cancel()
        pending = sum(len(q) for q in self._queues.values())
        for queue in self._queues.values():
            while queue:
                action = queue.popleft()
                if not action.future.done():
                    action.future.cancel()
        logger.info("group_sender_stopped", pending=pending)

    # ------------------------------------------------------------------ #
    # Internals.                                                          #
    # ------------------------------------------------------------------ #
    async def _submit(
        self,
        chat_id: int,
        *,
        kind: str,
        run: Callable[[], Awaitable[Any]],
        edit_key: EditKey | None = None,
        content_hash: str | None = None,
    ) -> Any:
        loop = asyncio.get_running_loop()
        action = _Action(
            run=run,
            future=loop.create_future(),
            kind=kind,
            edit_key=edit_key,
            content_hash=content_hash,
        )
        queue = self._queues.setdefault(chat_id, deque())
        wake = self._wakeups.setdefault(chat_id, asyncio.Event())
        # Coalescing lands in Task 6 — this task appends unconditionally.
        queue.append(action)
        if len(queue) > QUEUE_DEPTH_WARN:
            logger.warning(
                "group_send_queue_depth_high", chat_id=chat_id, depth=len(queue)
            )
        wake.set()
        if chat_id not in self._workers or self._workers[chat_id].done():
            self._workers[chat_id] = asyncio.create_task(
                self._worker(chat_id), name=f"group-sender-{chat_id}"
            )
        return await action.future

    async def _worker(self, chat_id: int) -> None:
        queue = self._queues[chat_id]
        wake = self._wakeups[chat_id]
        while True:
            while not queue:
                if self._stopping:
                    return
                wake.clear()
                await wake.wait()
            action = queue.popleft()
            if action.superseded:
                continue  # its future was already resolved at supersede time
            await self._execute(chat_id, action)
            if self._stopping and not queue:
                return

    async def _execute(self, chat_id: int, action: _Action) -> None:
        # Pacing + no-op suppression land in Tasks 5-6; core = run + route errors.
        while True:
            try:
                result = await action.run()
            except TelegramRetryAfter as exc:
                logger.warning(
                    "group_send_retry_after",
                    chat_id=chat_id,
                    retry_after=exc.retry_after,
                    kind=action.kind,
                )
                await self._sleeper(exc.retry_after)
                continue  # retry the SAME item; queue stays paused behind it
            except asyncio.CancelledError:
                if not action.future.done():
                    action.future.cancel()
                raise
            except Exception as exc:  # BadRequest/NotFound/Forbidden/bugs
                if not action.future.done():
                    action.future.set_exception(exc)
                return
            if not action.future.done():
                action.future.set_result(result)
            return


def _content_hash(
    kind: str, body: str, markup: InlineKeyboardMarkup | None
) -> str:
    markup_repr = markup.model_dump_json() if markup is not None else ""
    return f"{kind}\x00{body}\x00{markup_repr}"
```

The `# ... follow the same shape` comments name EXACTLY which methods to write out
in full — write them (no stubs left); signatures are pinned in the Interfaces block.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/libs/telegram/test_group_sender.py -v` → ALL PASS.
Also: `uv run mypy libs/telegram/group_sender.py` → clean.

- [ ] **Step 5: Commit**

```bash
git add libs/telegram/group_sender.py tests/libs/telegram/test_group_sender.py
git commit -m "feat(lab-fix1): GroupSender core — per-chat FIFO queue (#14)"
```

---

### Task 5: GroupSender pacing + RetryAfter pause + halved drain + edit spacing

**Files:**
- Modify: `libs/telegram/group_sender.py` (`_execute`)
- Test: `tests/libs/telegram/test_group_sender.py` (extend)

- [ ] **Step 1: Write the failing tests**

```python
async def test_pacing_caps_at_18_actions_per_minute(bot, clock) -> None:
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    for i in range(19):
        await s.send_message(-100, message_thread_id=1, text=f"m{i}")
    # the 19th action must have waited for the window to free up
    assert sleeps, "action 19 within one minute must sleep"
    await s.stop()


async def test_retry_after_pauses_and_retries_transparently(bot, clock) -> None:
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    bot.send_message.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=34),  # type: ignore[arg-type]
        MagicMock(message_id=42),
    ]
    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    msg = await s.send_message(-100, message_thread_id=1, text="x")
    assert msg.message_id == 42          # delivered after the pause, no exception
    assert 34 in sleeps
    await s.stop()


async def test_same_message_edits_are_spaced(bot, clock) -> None:
    sleeps: list[float] = []

    async def recording_sleep(seconds: float) -> None:
        sleeps.append(seconds)
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=recording_sleep)
    await s.edit_message_text(-100, 9, "v1")
    await s.edit_message_text(-100, 9, "v2")  # same message — must be spaced
    assert any(s_ >= 1.0 for s_ in sleeps)
    await s.stop()
```

- [ ] **Step 2: Run to verify fail**

Run: `pytest tests/libs/telegram/test_group_sender.py -v`
Expected: the three new tests FAIL (`test_retry_after...` may pass from Task 4's
retry loop — if it does, keep it as a pin, not a red).

- [ ] **Step 3: Implement** — extend `_execute`; insert BEFORE the run loop:

```python
    async def _execute(self, chat_id: int, action: _Action) -> None:
        await self._pace(chat_id, action)
        while True:
            try:
                result = await action.run()
            except TelegramRetryAfter as exc:
                logger.warning(
                    "group_send_retry_after",
                    chat_id=chat_id,
                    retry_after=exc.retry_after,
                    kind=action.kind,
                )
                if exc.retry_after >= LARGE_RETRY_AFTER_S:
                    # the server said «slow down», not just «wait» — halve the
                    # drain rate for the next minute
                    self._halved_until[chat_id] = (
                        self._clock() + exc.retry_after + HALVED_DRAIN_WINDOW_S
                    )
                await self._sleeper(exc.retry_after)
                continue
            ...  # (rest unchanged from Task 4)
            self._record_sent(chat_id, action)
            return

    def _effective_limit(self, chat_id: int) -> int:
        if self._clock() < self._halved_until.get(chat_id, 0.0):
            return MAX_ACTIONS_PER_MINUTE // 2
        return MAX_ACTIONS_PER_MINUTE

    async def _pace(self, chat_id: int, action: _Action) -> None:
        sent = self._sent_at.setdefault(chat_id, deque())
        while True:
            now = self._clock()
            while sent and now - sent[0] > PACING_WINDOW_S:
                sent.popleft()
            wait = 0.0
            if len(sent) >= self._effective_limit(chat_id):
                wait = sent[0] + PACING_WINDOW_S - now
            if action.edit_key is not None:
                last = self._last_edit_at.get(action.edit_key)
                if last is not None:
                    spacing = last + SAME_MESSAGE_EDIT_SPACING_S - now
                    wait = max(wait, spacing)
            if wait <= 0:
                return
            await self._sleeper(wait)

    def _record_sent(self, chat_id: int, action: _Action) -> None:
        now = self._clock()
        self._sent_at.setdefault(chat_id, deque()).append(now)
        if action.edit_key is not None:
            self._last_edit_at[action.edit_key] = now
```

(`self._record_sent(chat_id, action)` runs on EVERY non-429 outcome — success
AND BadRequest/NotFound/Forbidden — because a rejected request still consumed a
budget slot server-side. Place it after the `run()` attempt in both the success
path and the exception branch, before the `return`.)

- [ ] **Step 4: Run to verify pass** — `pytest tests/libs/telegram/test_group_sender.py -v` → ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/telegram/group_sender.py tests/libs/telegram/test_group_sender.py
git commit -m "feat(lab-fix1): GroupSender pacing + retry-after brake (#14)"
```

---

### Task 6: GroupSender no-op suppression + edit coalescing

**Files:**
- Modify: `libs/telegram/group_sender.py` (`_submit`, `_execute`)
- Test: `tests/libs/telegram/test_group_sender.py` (extend)

- [ ] **Step 1: Write the failing tests**

```python
async def test_noop_edit_is_suppressed_locally(sender, bot) -> None:
    await sender.edit_message_text(-100, 9, "same")
    await sender.edit_message_text(-100, 9, "same")  # identical — never sent
    assert bot.edit_message_text.await_count == 1


async def test_newer_edit_coalesces_the_waiting_one(bot, clock) -> None:
    release = asyncio.Event()

    async def slow_first_call(**kwargs):
        await release.wait()
        return MagicMock(message_id=1)

    bot.send_message.side_effect = slow_first_call
    bot.edit_message_text.return_value = MagicMock()

    async def instant_sleep(seconds: float) -> None:
        clock.now += seconds

    s = GroupSender(bot, clock=clock, sleeper=instant_sleep)
    blocker = asyncio.ensure_future(
        s.send_message(-100, message_thread_id=1, text="blocker")
    )
    await asyncio.sleep(0)  # let the worker pick up the blocker
    e1 = asyncio.ensure_future(s.edit_message_text(-100, 9, "v1"))
    await asyncio.sleep(0)
    e2 = asyncio.ensure_future(s.edit_message_text(-100, 9, "v2"))
    await asyncio.sleep(0)
    release.set()
    await asyncio.gather(blocker, e1, e2)
    # v1 was superseded while waiting; only v2 reached Telegram
    assert bot.edit_message_text.await_count == 1
    assert bot.edit_message_text.call_args.kwargs["text"] == "v2"


async def test_sends_never_coalesce(sender, bot) -> None:
    await sender.send_message(-100, message_thread_id=1, text="a")
    await sender.send_message(-100, message_thread_id=1, text="a")
    assert bot.send_message.await_count == 2
```

- [ ] **Step 2: Run to verify fail** — the first two FAIL (Task 4 appends
  unconditionally and never suppresses).

- [ ] **Step 3: Implement**

In `_submit`, before `queue.append(action)`:

```python
        if edit_key is not None:
            for waiting in queue:
                if waiting.edit_key == edit_key and not waiting.superseded:
                    waiting.superseded = True
                    if not waiting.future.done():
                        waiting.future.set_result(None)
                    logger.debug(
                        "group_send_dropped_coalesced",
                        chat_id=chat_id,
                        message_id=edit_key[1],
                    )
```

In `_execute`, FIRST line (before `_pace`):

```python
        if (
            action.edit_key is not None
            and action.content_hash is not None
            and self._last_content.get(action.edit_key) == action.content_hash
        ):
            # a no-op edit still burns a budget slot AND raises
            # «message is not modified» server-side — drop it locally
            logger.debug(
                "group_send_dropped_noop",
                chat_id=chat_id,
                message_id=action.edit_key[1],
            )
            if not action.future.done():
                action.future.set_result(None)
            return
```

And in the success path (after `future.set_result(result)`):

```python
            if action.edit_key is not None and action.content_hash is not None:
                self._last_content[action.edit_key] = action.content_hash
```

Sends that return a `Message` also seed `_last_content` for that new message when
they carry text — SKIP that (YAGNI: the first edit after a send is never a no-op in
our flows; seeding would need the send's content hash keyed by an id we only learn
after the call).

- [ ] **Step 4: Run to verify pass** — full sender suite green.

- [ ] **Step 5: Commit**

```bash
git add libs/telegram/group_sender.py tests/libs/telegram/test_group_sender.py
git commit -m "feat(lab-fix1): GroupSender no-op suppression + coalescing (#14)"
```

---

### Task 7: `GroupApi` Protocol, TopicService transport, Dishka provider

**Files:**
- Modify: `libs/topics/topic_service.py` (Protocol + annotation),
  `apps/lab/providers/lab.py` (topic_service provider)
- Create: `apps/lab/providers/group_sender.py`
- Test: `tests/libs/topics/test_topic_service.py` (stays green — Bot satisfies the
  Protocol), `tests/apps/lab/providers/test_lab_providers.py` (extend: resolve
  `GroupSender`)

**Interfaces:**
- Produces: `GroupApi` Protocol (in `libs/topics/topic_service.py`) — the exact
  transport subset TopicService drives; `GroupSenderProvider` (APP scope).

- [ ] **Step 1: Write the failing test** (append to
  `tests/apps/lab/providers/test_lab_providers.py`, reusing its container fixture
  pattern — an APP-scope resolve):

```python
async def test_group_sender_resolves_at_app_scope() -> None:
    from libs.telegram.group_sender import GroupSender

    container = make_async_container(_InfraTestProvider(), *get_all_providers())
    sender = await container.get(GroupSender)
    assert isinstance(sender, GroupSender)
    await container.close()
```

(Use the module's existing infra-mock provider class name — read the file; it
already provides `Bot` at line 33.)

- [ ] **Step 2: Run to verify fail**

Run: `pytest tests/apps/lab/providers/test_lab_providers.py -v`
Expected: new test FAILS (`NoFactoryError` for `GroupSender`).

- [ ] **Step 3: Implement**

`apps/lab/providers/group_sender.py` (new file — auto-discovered, zero edits
elsewhere, DI rule 6):

```python
"""GroupSender DI — ONE APP-scoped instance for the whole process; per-chat
queues keep the labs (and the future doctor group) independent. Lifecycle:
yield + drain ≤5 s + cancel on shutdown (design §4.1)."""

from __future__ import annotations

from collections.abc import AsyncIterator

from aiogram import Bot
from dishka import Provider, Scope, provide

from libs.telegram.group_sender import GroupSender


class GroupSenderProvider(Provider):
    @provide(scope=Scope.APP)
    async def group_sender(self, bot: Bot) -> AsyncIterator[GroupSender]:
        sender = GroupSender(bot)
        yield sender
        await sender.stop()
```

`libs/topics/topic_service.py` — add the Protocol (below the imports) and retype
the constructor; NO call-site changes (13 existing `TopicService(bot, redis)`
constructions keep passing a `Bot`, which satisfies the Protocol structurally):

```python
class GroupApi(Protocol):
    """The bot-shaped transport subset TopicService drives. Satisfied by BOTH
    aiogram `Bot` (direct — tests, non-flood surfaces) and
    `libs.telegram.group_sender.GroupSender` (paced — lab, doctor). Topic
    creation/rebuild are group actions on the same 20/min budget (design §4.1),
    so the lab provider passes the sender here."""

    async def create_forum_topic(
        self,
        chat_id: int,
        name: str,
        *,
        icon_color: int | None = None,
        icon_custom_emoji_id: str | None = None,
    ) -> ForumTopic: ...

    async def delete_forum_topic(
        self, chat_id: int, message_thread_id: int
    ) -> bool | None: ...

    async def hide_general_forum_topic(self, chat_id: int) -> bool | None: ...

    async def send_message(
        self,
        chat_id: int,
        *,
        message_thread_id: int,
        text: str,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> Message: ...

    async def send_photo(
        self,
        chat_id: int,
        photo: str,
        *,
        message_thread_id: int,
        caption: str | None = None,
        parse_mode: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
    ) -> Message: ...

    async def send_video(
        self,
        chat_id: int,
        video: str,
        *,
        message_thread_id: int,
        caption: str | None = None,
        parse_mode: str | None = None,
    ) -> Message: ...

    async def send_document(
        self,
        chat_id: int,
        document: str,
        *,
        message_thread_id: int,
        caption: str | None = None,
        parse_mode: str | None = None,
    ) -> Message: ...
```

`TopicService.__init__(self, bot: GroupApi, redis: Redis, *, lock_ttl: int = 10)`
— annotation only; the attribute and all call sites keep the `_bot` name.
NOTE: `TopicService._send_one` currently calls `send_photo(..., caption=...)`
positionally-compatible kwargs — verify each internal call passes
`message_thread_id` (they all do today).

`apps/lab/providers/lab.py` — repoint the topic provider:

```python
    @provide(scope=Scope.APP)
    def topic_service(self, sender: GroupSender, redis: Redis) -> TopicService:
        # The lab's topic actions ride the paced sender (design §4.1) — topic
        # creation and rebuild share the same 20/min group budget.
        return TopicService(sender, redis)
```

(import `GroupSender`; `Bot` import stays for other providers).

If mypy flags a `GroupApi` incompatibility (e.g. `Bot.delete_forum_topic` returns
`bool` vs the Protocol's `bool | None` — fine; or a param typed narrower), adjust
the PROTOCOL (never the aiogram side) until BOTH `Bot` and `GroupSender` satisfy
it; the two pins are the provider test above and
`uv run mypy libs/topics/ apps/lab/providers/ libs/telegram/group_sender.py`.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/apps/lab/providers/test_lab_providers.py tests/libs/topics/ -v`
→ ALL PASS. `uv run mypy libs/topics/topic_service.py apps/lab/providers/` → clean.

- [ ] **Step 5: Commit**

```bash
git add libs/topics/topic_service.py apps/lab/providers/group_sender.py \
  apps/lab/providers/lab.py tests/apps/lab/providers/test_lab_providers.py
git commit -m "feat(lab-fix1): GroupApi Protocol + GroupSender provider (#14)"
```

---

### Task 8: Rewire LabIntakeService + HeaderAnimator through the sender

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py` (`__init__`, `_ensure_reply`,
  `_ensure_header`, `_edit`, `_sync_header`, `_park_unexpected`),
  `apps/lab/features/board/intake_render.py` (`HeaderAnimator`),
  `apps/lab/providers/intake.py`
- Test: `tests/apps/lab/services/conftest.py` (fixture gains the sender),
  `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/features/board/test_intake_render.py`

**Interfaces:**
- Consumes: `GroupSender` (Tasks 4-7).
- Produces: `LabIntakeService.__init__(…, sender: GroupSender)` (keyword, after
  `capture`); `HeaderAnimator(sender: GroupSender)`.

- [ ] **Step 1: Update the shared fixture** — in
  `tests/apps/lab/services/conftest.py::make_intake_service` add:

```python
        from libs.telegram.group_sender import GroupSender
        sender = GroupSender(bot)  # real sender over the mocked bot — existing
        # `bot.send_message`/`bot.edit_message_text` assertions keep working
        svc = LabIntakeService(
            repo=repo, operator=AsyncMock(spec=ClaudeProcessManager), bot=bot,
            redis=FakeRedis(server=FakeServer(), decode_responses=True),
            container=AsyncMock(), capture=capture, sender=sender,
        )
```

(also return/stash `sender` if a test needs `await sender.stop()`; simplest: the
fixture keeps a list of created senders and stops them in teardown.)

- [ ] **Step 2: Write ONE new failing test** (in
  `test_lab_intake_service.py`) pinning that a group edit rides the sender:

```python
async def test_reply_edit_survives_retry_after(make_intake_service) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    svc._bot.edit_message_text.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=1),  # type: ignore[arg-type]
        MagicMock(),
    ]
    # direct helper call: the sender must absorb the 429 and retry
    await svc._edit(-100, 5, "text")
    assert svc._bot.edit_message_text.await_count == 2
```

(the sender's default sleeper sleeps 1 real second here — acceptable for one test;
alternatively construct the fixture's GroupSender with an instant sleeper — do
that: `GroupSender(bot, sleeper=_instant)` with `async def _instant(s): pass` in
the conftest.)

- [ ] **Step 3: Run to verify fail** — `_edit` today catches only
  `_EDIT_ERRORS`; `TelegramRetryAfter` propagates → test FAILS with the raised
  exception.

- [ ] **Step 4: Implement**

`lab_intake_service.py`:
- `__init__` gains `sender: GroupSender` (stored `self._sender`; `__slots__` +=
  `"_sender"`); `self._animator = HeaderAnimator(sender)`.
- `_ensure_reply`: `msg = await self._sender.send_message(chat_id=group_id,
  message_thread_id=thread_id, text=uploading_text, parse_mode=None)`.
- `_ensure_header`: same swap (send via sender; keep `_EDIT_ERRORS` catch —
  sender re-raises them).
- `_edit`: `await self._sender.edit_message_text(group_id, message_id, text,
  parse_mode=None)` (keep the `_EDIT_ERRORS` catch + warning).
- `_sync_header`: board-caption edit via
  `self._sender.edit_message_caption(group_id, send.board_message_id, caption,
  parse_mode=None)` (keep `suppress`).
- `_park_unexpected` final edit via the sender (keep `suppress`).
- The video/photo `get_file` + `download` calls KEEP using `self._bot` (file API
  is not group I/O — no flood budget).

`intake_render.py::HeaderAnimator`:
- constructor takes the sender: `def __init__(self, sender: GroupSender) -> None`;
  `_loop` calls `await self._sender.edit_message_text(group_id, message_id,
  with_dots(base_text, tick), parse_mode=None)`.
- drop `TelegramRetryAfter` from `_TG_EDIT_ERRORS` (the sender never raises it);
  keep BadRequest/NotFound in the continue-catch.
- module docstring notes: the animator rides the paced sender; its ticks coalesce
  per message id (fix-2 deletes it entirely).

`apps/lab/providers/intake.py`: `intake_service(…, sender: GroupSender, …)` →
pass through.

- [ ] **Step 5: Run to verify pass**

Run: `pytest tests/apps/lab/ -v` → ALL PASS (update any test constructing
`LabIntakeService`/`HeaderAnimator` directly: `tests/apps/lab/e2e/test_intake_flow.py`,
`tests/apps/lab/features/board/test_intake_render.py` — add the sender kwarg /
swap the bot arg).

- [ ] **Step 6: Commit**

```bash
git add apps/lab/services/lab_intake_service.py \
  apps/lab/features/board/intake_render.py apps/lab/providers/intake.py \
  tests/apps/lab/
git commit -m "feat(lab-fix1): intake + animator ride the GroupSender (#14)"
```

---

### Task 9: Rewire board handlers, BoardService, SendService, lab-dialog commit

**Files:**
- Modify: `apps/lab/features/board/handlers.py` (`on_topic` transient block stays —
  fix-2 removes it; `on_premature_file` reply, `_edit_card`, `_edit_markup`),
  `apps/lab/services/board_service.py` (constructor `bot` → `sender`),
  `apps/lab/services/send_service.py` (constructor `bot` → `sender`),
  `apps/lab/features/dialog/handlers.py` (✅-commit group post),
  `apps/lab/providers/lab.py` (send/board providers)
- Test: `tests/apps/lab/services/test_board_service.py`, `test_send_service.py`,
  `test_deliver.py`, `test_cancel_send.py`, `test_intake_collected_sink.py`,
  `tests/apps/lab/features/board/test_handlers.py`,
  `tests/apps/lab/features/dialog/test_lab_dialog.py`,
  `tests/apps/lab/e2e/` (constructor updates)

**Interfaces:**
- Produces: `BoardService(…, sender: GroupSender, …)` (replaces `bot`);
  `SendService(…, sender: GroupSender, …)` (replaces `bot`); board handlers inject
  `FromDishka[GroupSender]` for `_edit_card`/`_edit_markup`/premature reply; the
  dialog ✅-commit handler injects `FromDishka[GroupSender]`.

Per-callsite swaps (all keep their existing narrow catches — the sender re-raises
BadRequest/NotFound/Forbidden):
- `board_service.deliver_message`: `send_photo`/`send_document`/`send_message` →
  sender (thread id already explicit).
- `board_service.open_topic` first-create branch: `send_photo` + `pin_chat_message`
  → sender (`disable_notification=True` on the pin — silences the push; the one
  «pinned message» service line per topic lifetime is accepted, design §4.11).
- `send_service.create_send`: board-card `send_photo` → sender
  (`message_thread_id=cfg.board_topic_id`).
- `send_service.mark_came`: `edit_forum_topic` → sender (kwargs unchanged — omit
  `icon_custom_emoji_id`); `_edit_board_card` edits → sender.
- `send_service.cancel_send`: caption edit → sender.
- `board/handlers.py::on_premature_file`:
  `await message.reply(BoardTemplates.not_arrived_yet())` →
  `await sender.send_message(message.chat.id,
  message_thread_id=thread_id, text=BoardTemplates.not_arrived_yet(),
  parse_mode=None)` (closes F-C3-kin; reply-anchoring returns in fix-2's ladder).
- `board/handlers.py::_edit_card`/`_edit_markup`: module-level helpers gain a
  `sender` first param (handlers pass their injected instance);
  `message.edit_caption(...)` → `sender.edit_message_caption(message.chat.id,
  message.message_id, caption, reply_markup=kb, parse_mode=None)`; markup swap →
  `sender.edit_message_reply_markup(...)`.
- `dialog/handlers.py` ✅-commit (`:206`): `cb.bot.send_message(chat_id=cfg.group_id,
  message_thread_id=thread_id, …)` → injected sender, same kwargs.
- `on_topic`'s transient `message.answer(topic_ready)` + `schedule_delete` is a
  DM-pattern flood source that fix-2 REPLACES with the green/blue button — in
  fix-1 route it through the sender (`sender.send_message(chat.id,
  message_thread_id=cfg.board_topic_id …` — wait, it posts into the board topic
  where the card lives: use `message.message_thread_id` from the callback's
  message, falling back to `cfg.board_topic_id`) so the drift-lock holds. Keep
  `schedule_delete` (delete calls are not paced — deletes are outside the design's
  send/edit budget scope and stay direct).

- [ ] **Step 1: Update tests to the new constructors** — every direct construction
  in the listed test files swaps `bot=` for `sender=GroupSender(bot,
  sleeper=_instant)` (keep the SAME `bot` AsyncMock so all existing
  `bot.<method>.assert_*` assertions keep passing). Add one new failing test in
  `test_send_service.py`:

```python
async def test_board_card_post_rides_the_sender(...) -> None:
    # RetryAfter on the board-card photo post must be absorbed, not raised
    bot.send_photo.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=1),  # type: ignore[arg-type]
        MagicMock(message_id=77),
    ]
    send_id = await send_service.create_send(...)
    assert bot.send_photo.await_count == 2
```

- [ ] **Step 2: Run to verify fail** — constructor TypeErrors + the new test red.

- [ ] **Step 3: Implement the swaps** (list above; providers in `lab.py` inject
  `sender: GroupSender` instead of `bot: Bot` for both services).

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/apps/lab/ -v` → ALL PASS.
Run: `pytest tests/apps/potential/ -q` → green (SendService is constructed via DI
in potential's lab_sink path — the provider change covers it; fix any direct
constructions the run surfaces).

- [ ] **Step 5: Commit**

```bash
git add apps/lab/ tests/apps/lab/
git commit -m "feat(lab-fix1): all lab-group I/O rides the GroupSender (#14)"
```

---

### Task 10: Drift-lock — no direct group I/O in `apps/lab` outside the sender

**Files:**
- Create: `tests/apps/lab/test_no_direct_group_io.py`

- [ ] **Step 1: Write the drift-lock (it must PASS immediately after Task 9 —
  a source-grep, testing.md §27 style)**

```python
"""Drift-lock (design grill §5.10): keeping ANY direct bot.send/edit call into
the lab group would guarantee the F-C7/F-C4 class returns. Every group send /
edit / pin / topic call in apps/lab must ride the GroupSender."""

import re
from pathlib import Path

LAB_SRC = Path("apps/lab")

# Direct-transport calls forbidden outside the sender. get_file/download are
# file API (no group budget); delete_message/schedule_delete are out of the
# send+edit budget scope (design §4.1).
_FORBIDDEN = re.compile(
    r"(?:_bot|\bbot|message|msg|cb\.bot|callback\.bot)\s*\.\s*"
    r"(send_message|send_photo|send_document|send_video|edit_message_text|"
    r"edit_message_caption|edit_message_reply_markup|pin_chat_message|"
    r"create_forum_topic|edit_forum_topic|reply|answer)\s*\("
)

_ALLOWED_SUBSTRINGS = (
    "self._sender.",  # the rewired call sites
    "sender.",
)


def test_no_direct_group_io_outside_group_sender() -> None:
    offenders: list[str] = []
    for path in LAB_SRC.rglob("*.py"):
        for lineno, line in enumerate(
            path.read_text().splitlines(), start=1
        ):
            stripped = line.lstrip()
            if stripped.startswith(("#", '"', "'")):
                continue  # comments/docstrings may cite old call shapes
            if any(s in line for s in _ALLOWED_SUBSTRINGS):
                continue
            if _FORBIDDEN.search(line):
                offenders.append(f"{path}:{lineno}: {line.strip()}")
    assert not offenders, "\n".join(offenders)
```

- [ ] **Step 2: Run** — `pytest tests/apps/lab/test_no_direct_group_io.py -v`.
Expected: PASS. If it flags a line Task 8/9 missed, that line is a REAL finding —
rewire it (do not whitelist it) and re-run.

- [ ] **Step 3: Commit**

```bash
git add tests/apps/lab/test_no_direct_group_io.py
git commit -m "test(lab-fix1): drift-lock — no direct group I/O in apps/lab"
```

---

### Task 11: Queue-journal repo layer — migration + `set_queue_reply` + `redue`

**Files:**
- Create: `db/migrations/lab/005_queue_reply_nullable.sql`
- Modify: `apps/lab/repositories/lab_repo.py` (`QueueRow`, `enqueue`, + 2 methods)
- Test: `tests/apps/lab/repositories/test_lab_repo_intake.py` (extend)

**Interfaces (produced):**

```python
@dataclass(frozen=True, slots=True)
class QueueRow:
    ...
    reply_message_id: int | None   # was int

async def enqueue(self, *, send_id: int, file_id: str, file_kind: str,
    thread_id: int, reply_message_id: int | None, category: str,
    next_attempt_at: datetime | None = None) -> int
async def set_queue_reply(self, queue_id: int, reply_message_id: int) -> None
async def redue(self, queue_id: int, *, next_attempt_at: datetime,
    category: str) -> None
```

- [ ] **Step 1: Write the migration**

```sql
-- db/migrations/lab/005_queue_reply_nullable.sql
-- fix-1 Change C/D: the queue row is now INSERTed BEFORE the placeholder posts
-- (journal-first), so the reply anchor starts NULL and is filled in when the
-- placeholder message id is known. Metadata-only ALTER — no table rewrite.
ALTER TABLE call_bot.lab_intake_queue
    ALTER COLUMN reply_message_id DROP NOT NULL;
```

- [ ] **Step 2: Write the failing tests**

```python
async def test_enqueue_accepts_null_reply_and_future_due(
    db_pool, cleanup_lab
) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p")
    due = now_tashkent() + timedelta(seconds=300)
    qid = await repo.enqueue(
        send_id=sid, file_id="f1", file_kind="photo", thread_id=10,
        reply_message_id=None, category="transient", next_attempt_at=due,
    )
    # not due yet
    assert qid not in {r.id for r in await repo.claim_due(now=now_tashkent())}
    rows = await repo.claim_due(now=due + timedelta(seconds=1))
    row = next(r for r in rows if r.id == qid)
    assert row.reply_message_id is None


async def test_set_queue_reply_fills_the_anchor(db_pool, cleanup_lab) -> None:
    ...  # enqueue with None as above
    await repo.set_queue_reply(qid, 555)
    row = next(r for r in await repo.claim_due(now=due + timedelta(seconds=1))
               if r.id == qid)
    assert row.reply_message_id == 555


async def test_redue_moves_due_and_category(db_pool, cleanup_lab) -> None:
    ...  # enqueue due now
    later = now_tashkent() + timedelta(seconds=3600)
    await repo.redue(qid, next_attempt_at=later, category="credit_limit")
    assert qid not in {r.id for r in await repo.claim_due(now=now_tashkent())}
    row = next(r for r in await repo.claim_due(now=later + timedelta(seconds=1))
               if r.id == qid)
    assert row.category == "credit_limit"
```

(fill the `...` with the same enqueue arrange as the first test — write them out
in full in the test file.)

- [ ] **Step 3: Run to verify fail**

Run: `pytest tests/apps/lab/repositories/test_lab_repo_intake.py -v`
Expected: FAIL — `enqueue` has no `next_attempt_at` param; NULL insert violates
NOT NULL until the migration applies (test template DB re-migrates per session —
`tests/conftest.py::worker_db_url` applies pending migrations automatically).

- [ ] **Step 4: Implement** — `QueueRow.reply_message_id: int | None`;
  `enqueue` inserts `next_attempt_at=COALESCE($7, now())`:

```python
    async def enqueue(
        self,
        *,
        send_id: int,
        file_id: str,
        file_kind: str,
        thread_id: int,
        reply_message_id: int | None,
        category: str,
        next_attempt_at: datetime | None = None,
    ) -> int:
        """Insert the file's queue-journal row (fix-1 Change D: created BEFORE
        the placeholder, due in JOURNAL_GRACE_S — a crash anywhere later means
        the poller finds the file). Returns the queue row id."""
        queue_id: int = await self._pool.fetchval(
            """
            INSERT INTO call_bot.lab_intake_queue
                (send_id, file_id, file_kind, thread_id, reply_message_id,
                 category, next_attempt_at)
            VALUES ($1, $2, $3, $4, $5, $6, COALESCE($7, now()))
            RETURNING id
            """,
            send_id, file_id, file_kind, thread_id, reply_message_id,
            category, next_attempt_at,
        )
        return queue_id

    async def set_queue_reply(self, queue_id: int, reply_message_id: int) -> None:
        await self._pool.execute(
            "UPDATE call_bot.lab_intake_queue SET reply_message_id=$2 WHERE id=$1",
            queue_id, reply_message_id,
        )

    async def redue(
        self, queue_id: int, *, next_attempt_at: datetime, category: str
    ) -> None:
        """Re-arm the existing journal row after a failed attempt-0 run — the
        journal never gets a second row for the same file (Change D)."""
        await self._pool.execute(
            "UPDATE call_bot.lab_intake_queue "
            "SET next_attempt_at=$2, category=$3 WHERE id=$1",
            queue_id, next_attempt_at, category,
        )
```

- [ ] **Step 5: Run to verify pass** —
`pytest tests/apps/lab/repositories/ tests/apps/lab/services/test_intake_poller.py -v`
→ ALL PASS (poller tests pass `reply_message_id=20` explicitly — unchanged).

- [ ] **Step 6: Commit**

```bash
git add db/migrations/lab/005_queue_reply_nullable.sql \
  apps/lab/repositories/lab_repo.py tests/apps/lab/repositories/
git commit -m "feat(lab-fix1): queue journal repo — NULL reply + redue (C/D)"
```

---

### Task 12: `intake_file` archive-first + journal-first reorder (Changes B + D)

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py` (`intake_file`,
  `_on_failure`, `_park_unexpected`)
- Test: `tests/apps/lab/services/test_lab_intake_service.py` (extend/adjust)
- Docs: `docs/system/apps/lab/intake.md` (the numbered flow §3 rewritten to the
  new order — same task, knowledge-sync gate)

**Interfaces:**
- Consumes: Task 11 repo methods; Task 8 sender helpers.
- Produces: new `intake_file` order (download → capture → journal INSERT →
  placeholder → set_queue_reply → header → operator); constant
  `JOURNAL_GRACE_S = 300`; `_on_failure(…, queue_id: int | None)` /
  `_park_unexpected(…, queue_id: int | None)` (replacing the `enqueue: bool`
  params).

- [ ] **Step 1: Write the failing tests**

```python
_FILE_REF = FileRef(gs_uri="gs://b/k", mime="application/pdf", file_id="x")


async def test_capture_and_journal_precede_the_placeholder(
    make_intake_service,
) -> None:
    # F-C7 root: the placeholder used to be FIRST; now file safety comes first.
    # Engine-error stub (NOT no-trail) so this test also survives Task 13's
    # no-trail → mark_done change: an engine failure keeps the row queued.
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    order: list[str] = []

    async def record_capture(**kw):
        order.append("capture")
        return _FILE_REF

    async def record_placeholder(**kw):
        order.append("placeholder")
        return MagicMock(message_id=5)

    svc._capture.capture.side_effect = record_capture
    svc._bot.send_message.side_effect = record_placeholder
    _stub_operator_error(svc, "Claude down")
    await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="photo",
        group_id=-100, thread_id=9, operator_id=1,
    )
    assert order[:2] == ["capture", "placeholder"]
    # the journal row exists and now anchors the posted placeholder
    rows = await repo.claim_due(
        now=now_tashkent() + timedelta(days=1), limit=10
    )
    assert any(r.file_id == "f1" and r.reply_message_id == 5 for r in rows)


async def test_success_marks_the_journal_row_done(make_intake_service) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_trail(svc, repo, send_id, file_id="f1")
    resolved = await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="photo",
        group_id=-100, thread_id=9, operator_id=1,
    )
    assert resolved is True
    rows = await repo.claim_due(
        now=now_tashkent() + timedelta(days=1), limit=10
    )
    assert not [r for r in rows if r.file_id == "f1"]  # done, never due


async def test_engine_failure_redues_the_same_row(make_intake_service) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_error(svc, "Claude down")           # error_text non-empty
    await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="photo",
        group_id=-100, thread_id=9, operator_id=1,
    )
    rows = await repo.claim_due(
        now=now_tashkent() + timedelta(days=1), limit=10
    )
    assert len([r for r in rows if r.file_id == "f1"]) == 1  # ONE row, re-dued


async def test_poller_rerun_never_touches_the_queue(make_intake_service) -> None:
    # attempt > 0: the poller owns the row — intake must not insert/mark.
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_no_trail(svc)
    await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="photo",
        group_id=-100, thread_id=9, operator_id=1,
        reply_message_id=5, attempt=1,
    )
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "f1"]
```

Write the three `_stub_operator_*` helpers in
`tests/apps/lab/services/conftest.py` (Task 20 reuses them): they set
`svc._operator.send` to an async-generator mock — `_no_trail` yields an `end`
event only; `_error` yields an `error` event with the given text; `_records_trail`
yields `end` AND (side effect) writes a trail via
`await svc.record(send_id=…, inp=SlottingInput(file_id=…, name_match=True,
is_form=True, in_panel=True, form_date=None, decisions=[SlotDecision(
panel_item=<first panel item>, analysis_name="OAK")], seen_description="ok"),
operator_id=1)` before the generator ends. Follow the existing stub pattern in
`test_lab_intake_service.py` (it already fakes the operator stream).

- [ ] **Step 2: Run to verify fail**

Run: `pytest tests/apps/lab/services/test_lab_intake_service.py -v`
Expected: new tests FAIL — today the placeholder posts before capture, no journal
row exists on success paths, `_on_failure` INSERTs (a second row per failure).

- [ ] **Step 3: Implement** — reorder `intake_file` (keeping the video/photo
  branch split intact — GOTCHA `lab_intake_service.py:272-330`):

```python
JOURNAL_GRACE_S = 300  # the journal row comes due 5 min after capture — a crash
                        # anywhere later means the poller finds the file (D).
```

New body sketch (the executor writes the full method — the ORDER and queue calls
are the contract):

```python
        queue_id: int | None = None
        with bound_contextvars(flow_run_id=str(uuid4()), lab_send_id=send_id):
            logger.info("lab_intake_started", file_kind=file_kind, attempt=attempt)
            try:
                # 1. DOWNLOAD (no UI yet — nothing to lose a file over)
                if file_kind == "video":
                    file = await self._bot.get_file(file_id)
                    if not file.file_path:
                        raise VideoExtractError("get_file returned no file_path")
                    local_file = Path(file.file_path)
                    capture_path = local_file
                else:
                    file = await self._bot.get_file(file_id)
                    if file.file_path and Path(file.file_path).is_absolute():
                        local_file = Path(file.file_path)
                    await self._bot.download(file, destination=str(scratch))
                    capture_path = scratch
                # 2. CAPTURE — archive-first (Change B): files row + GCS blob
                if attempt == 0:
                    await self._capture.capture(...)  # unchanged kwargs
                    # 3. JOURNAL (Change D): the row exists BEFORE any UI/operator
                    queue_id = await self._repo.enqueue(
                        send_id=send_id, file_id=file_id, file_kind=file_kind,
                        thread_id=thread_id, reply_message_id=reply_id,
                        category="transient",
                        next_attempt_at=now_tashkent()
                        + timedelta(seconds=JOURNAL_GRACE_S),
                    )
                    logger.info("lab_intake_journaled", queue_id=queue_id)
                # 4. PLACEHOLDER — rides the sender, cannot 429 into the catch-all
                placeholder = (
                    BoardTemplates.video_checking()
                    if file_kind == "video"
                    else BoardTemplates.recognizing()
                )
                reply_id = await self._ensure_reply(
                    group_id, thread_id, reply_id, uploading_text=placeholder
                )
                if queue_id is not None:
                    await self._repo.set_queue_reply(queue_id, reply_id)
                # 5. HEADER + ANIMATOR + OPERATOR — unchanged from today
                ...
                trail = _last_trail(snapshot, file_id)
                if trail is not None:
                    ...  # Task 13 splits the render into its own try/except
                    if queue_id is not None:
                        await self._repo.mark_done(queue_id)
                    logger.info("lab_intake_completed", outcome=trail.verdict.value)
                    return True
                await self._on_failure(
                    send_id, file_id, file_kind, group_id, thread_id, reply_id,
                    error_text or "no_trail", queue_id=queue_id,
                )
                ...
            except Exception:
                logger.exception("lab_intake_unexpected", attempt=attempt)
                await self._park_unexpected(
                    send_id, file_id, file_kind, group_id, thread_id, reply_id,
                    queue_id=queue_id,
                )
                return False
            finally:
                ...  # animator stop + unlink — unchanged
```

`_on_failure` (Task 13 finalizes the no-trail branch; this task lands the redue):

```python
    async def _on_failure(self, ..., error_text: str, *, queue_id: int | None) -> None:
        classified = ClaudeBannerTemplates.classify_error(error_text)
        category = (
            "credit_limit" if classified.category == "credit_limit" else "transient"
        )
        if queue_id is not None:
            seconds = (
                RETRY_CREDIT_S if category == "credit_limit" else RETRY_TRANSIENT_S
            )
            await self._repo.redue(
                queue_id,
                next_attempt_at=now_tashkent() + timedelta(seconds=seconds),
                category=category,
            )
            ...  # FILE_QUEUED event via apply_to_snapshot — as today
        await self._throttled_error_topic(classified, error_text)
        await self._edit(group_id, reply_id, BoardTemplates.queued_line())
```

(import `RETRY_CREDIT_S`/`RETRY_TRANSIENT_S` from
`apps.lab.services.intake_queue_poller` — no cycle: the poller imports the service
only lazily inside its functions.)

`_park_unexpected(…, queue_id: int | None)` — drops the `if reply_id is None:
return` guard AND the INSERT: `if queue_id is not None: suppress(PG errors) →
redue(queue_id, now + RETRY_TRANSIENT_S, "transient")`; the queued-line edit runs
only `if reply_id is not None` (via the sender, suppress `_EDIT_ERRORS`).

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/apps/lab/ -v` → ALL PASS (adjust existing intake tests that
asserted the OLD order/`enqueue=` kwargs — enumerated blast:
`test_lab_intake_service.py`, `test_lab_intake_video.py`,
`e2e/test_intake_flow.py`).

- [ ] **Step 5: Sync `docs/system/apps/lab/intake.md`** — rewrite the §3 numbered
  flow to: download → capture (attempt 0) → journal INSERT (due +5 min) →
  placeholder (via sender) → set_queue_reply → header → operator → trail →
  mark_done/redue; add `lab_intake_journaled` to `logging-events.md`.

- [ ] **Step 6: Commit**

```bash
git add apps/lab/services/lab_intake_service.py tests/apps/lab/ \
  docs/system/apps/lab/intake.md docs/system/apps/lab/logging-events.md
git commit -m "feat(lab-fix1): archive-first + journal-first intake (B+D, F-C7)"
```

---

### Task 13: Recorded-never-parked + no-trail fallback reply (#11, #12E)

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py` (the after-record render
  block + `_on_failure` no-trail branch),
  `apps/lab/features/board/templates.py` (`could_not_process`)
- Test: `tests/apps/lab/services/test_lab_intake_service.py`,
  `tests/apps/lab/features/board/test_templates.py`

**Interfaces:**
- Produces: `BoardTemplates.could_not_process() -> str`; the invariant: trail
  exists → NEVER re-queued; render failures → `lab_intake_render_failed` ERROR +
  `return True`.

- [ ] **Step 1: Write the failing tests**

```python
async def test_render_failure_after_record_never_parks(
    make_intake_service,
) -> None:
    # F-C4: the verdict edit blowing up must NOT queue a re-run (false Dublikat)
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_trail(svc, repo, send_id, file_id="f1")
    svc._bot.edit_message_text.side_effect = RuntimeError("render bug")
    resolved = await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="photo",
        group_id=-100, thread_id=9, operator_id=1,
    )
    assert resolved is True                      # a RENDER failure ≠ processing
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "f1"]   # done, not re-dued


async def test_clean_no_trail_turn_gets_fallback_reply_not_queue(
    make_intake_service,
) -> None:
    # C-1: the brain asked a question (no trail, no error) — no paid re-run
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_no_trail(svc)
    resolved = await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="photo",
        group_id=-100, thread_id=9, operator_id=1,
    )
    assert resolved is True
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "f1"]
    last_edit = svc._bot.edit_message_text.call_args.kwargs["text"]
    assert last_edit == BoardTemplates.could_not_process()


async def test_final_check_runs_even_when_render_fails(
    make_intake_service,
) -> None:
    # self-review find §4.2: the LAST file records; the reply edit crashes; the
    # completeness check must still fire (no more files are coming).
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_full_panel(svc, repo, send_id, file_id="f1")
    svc._bot.edit_message_text.side_effect = RuntimeError("render bug")
    final_check = AsyncMock()
    svc.final_check = final_check  # type: ignore[method-assign]
    await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="photo",
        group_id=-100, thread_id=9, operator_id=1,
    )
    final_check.assert_awaited_once()
```

(`_stub_operator_records_full_panel` = `_stub_operator_records_trail` but the
record's `decisions` fill EVERY panel item of the DONOR program — build the list
from `build_initial_snapshot(LabProgram.DONOR, "X").slots`.)

UZ-branch template test (in `test_templates.py`, following its existing pattern):

```python
def test_could_not_process_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        text = BoardTemplates.could_not_process()
    finally:
        _lang_var.reset(token)
    assert "tushunolmadim" in text.lower()
```

- [ ] **Step 2: Run to verify fail** — today: render exception → catch-all →
  parked (probe P4 pins the current parking); no-trail → queued line + queue row.

- [ ] **Step 3: Implement**

Template:

```python
    @staticmethod
    def could_not_process() -> str:
        # fix-1 §4.5E: the last-resort per-file reply when a clean operator
        # turn recorded nothing — replaces the false «queued» promise.
        return _t(
            ru=(
                "Не удалось понять этот файл. Если это анализ — пришлите "
                "бланк чётче. Если это сообщение менеджеру — напишите, "
                "что передать."
            ),
            uz=(
                "Bu faylni tushunolmadim. Tahlil bo'lsa — blankani aniqroq "
                "qilib qayta yuboring. Menejerga xabar bo'lsa — nima "
                "yetkazishni yozing."
            ),
        )
```

`intake_file` after-record branch — wrap the WHOLE render in its own guard:

```python
                if trail is not None:
                    try:
                        await self._edit(
                            group_id, reply_id,
                            file_reply(trail.verdict, trail.seen_description),
                        )
                        await self._sync_header(
                            send_id, group_id, header_id, snapshot
                        )
                    except Exception:
                        # A recorded file is NEVER parked (#11): anything failing
                        # after the trail is a RENDER failure — loud, not queued.
                        logger.exception("lab_intake_render_failed")
                    if is_complete(snapshot) and not snapshot.collected:
                        await self.final_check(
                            send_id, group_id=group_id, operator_id=operator_id
                        )
                    if queue_id is not None:
                        await self._repo.mark_done(queue_id)
                    logger.info(
                        "lab_intake_completed", outcome=trail.verdict.value
                    )
                    return True
```

No-trail split in the not-recorded branch:

```python
                if error_text:
                    await self._on_failure(
                        send_id, file_id, file_kind, group_id, thread_id,
                        reply_id, error_text, queue_id=queue_id,
                    )
                    logger.info("lab_intake_completed", outcome="queued")
                    return False
                # clean turn, nothing recorded: the operator handled it as a
                # dialog (or a brain gap) — last-resort reply, NO paid re-run.
                logger.warning("lab_intake_no_trail", file_id=file_id)
                await self._edit(
                    group_id, reply_id, BoardTemplates.could_not_process()
                )
                if queue_id is not None:
                    await self._repo.mark_done(queue_id)
                logger.info("lab_intake_completed", outcome="no_trail_fallback")
                return True
```

(`final_check` inside the trail branch stays OUTSIDE the render try/except — the
test above pins it.)

- [ ] **Step 4: Run to verify pass** — `pytest tests/apps/lab/ -v` → ALL PASS.

- [ ] **Step 5: Sync docs** — `logging-events.md`: add `lab_intake_render_failed`
  (ERROR), `lab_intake_no_trail` (WARNING), `outcome=no_trail_fallback`;
  `intake.md` §3 items 5-6 updated to the split.

- [ ] **Step 6: Commit**

```bash
git add apps/lab/services/lab_intake_service.py \
  apps/lab/features/board/templates.py tests/apps/lab/ \
  docs/system/apps/lab/intake.md docs/system/apps/lab/logging-events.md
git commit -m "fix(lab-fix1): recorded files never parked + no-trail fallback (#11/#12E)"
```

---

### Task 14: Poller repaint-from-trail (#12C)

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py` (new `repaint_from_trail`),
  `apps/lab/services/intake_queue_poller.py` (`_poll_due`)
- Test: `tests/apps/lab/services/test_intake_poller.py`,
  `tests/apps/lab/services/test_lab_intake_service.py`

**Interfaces:**
- Produces:

```python
async def repaint_from_trail(self, *, send_id: int, file_id: str,
    group_id: int, thread_id: int, reply_id: int | None,
    operator_id: int) -> bool
```

Returns True (and repaints reply + header, runs `final_check` when complete) when
a trail entry for `file_id` exists; False (nothing done) otherwise.

- [ ] **Step 1: Write the failing tests**

```python
# test_lab_intake_service.py
async def test_repaint_from_trail_repaints_without_operator(
    make_intake_service,
) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    await _write_trail(svc, repo, send_id, file_id="f1")   # via svc.record(...)
    done = await svc.repaint_from_trail(
        send_id=send_id, file_id="f1", group_id=-100, thread_id=9,
        reply_id=None, operator_id=0,
    )
    assert done is True
    svc._operator.send.assert_not_called()          # NO second paid run
    svc._bot.send_message.assert_awaited()          # NULL reply → posted anew


async def test_repaint_returns_false_without_trail(make_intake_service) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    done = await svc.repaint_from_trail(
        send_id=send_id, file_id="ghost", group_id=-100, thread_id=9,
        reply_id=5, operator_id=0,
    )
    assert done is False


# test_intake_poller.py
async def test_poller_repaints_instead_of_rerunning(
    db_pool, cleanup_lab
) -> None:
    repo = LabRepository(db_pool)
    _sid, qid = await _enqueue(repo)
    intake = AsyncMock()
    intake.repaint_from_trail.return_value = True
    await _poll_due(repo, _REGISTRY, intake, now=now_tashkent())
    intake.intake_file.assert_not_awaited()          # false-Dublikat regression
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert qid not in {r.id for r in rows}           # mark_done ran
```

Existing poller tests: add `intake.repaint_from_trail.return_value = False` to
each (the AsyncMock would otherwise return a truthy Mock and skip `intake_file`).

- [ ] **Step 2: Run to verify fail** — `repaint_from_trail` does not exist.

- [ ] **Step 3: Implement**

Service:

```python
    async def repaint_from_trail(
        self,
        *,
        send_id: int,
        file_id: str,
        group_id: int,
        thread_id: int,
        reply_id: int | None,
        operator_id: int,
    ) -> bool:
        """#12C: a queued row whose file ALREADY has a trail is a RENDER debt,
        not a processing debt — repaint from the trail, never re-run the paid
        operator. Idempotent by construction."""
        force_uz()
        snapshot = await self._repo.read_snapshot(send_id)
        trail = _last_trail(snapshot, file_id)
        if trail is None:
            return False
        with bound_contextvars(lab_send_id=send_id):
            await self._ensure_reply(
                group_id, thread_id, reply_id,
                uploading_text=file_reply(trail.verdict, trail.seen_description),
            )
            await self._sync_header(
                send_id, group_id, snapshot.header_message_id, snapshot
            )
            if is_complete(snapshot) and not snapshot.collected:
                await self.final_check(
                    send_id, group_id=group_id, operator_id=operator_id
                )
        return True
```

(`_ensure_reply` with a text param already covers both edit-existing and
post-new-when-NULL — exactly the Change C recovery.)

Poller — in `_poll_due`, before the `intake_file` call:

```python
            repainted = await intake.repaint_from_trail(
                send_id=row.send_id, file_id=row.file_id,
                group_id=cfg.group_id, thread_id=row.thread_id,
                reply_id=row.reply_message_id, operator_id=_SYSTEM_OPERATOR,
            )
            if repainted:
                await repo.mark_done(row.id)
                logger.info(
                    "lab_intake_retry", queue_id=row.id, outcome="repainted"
                )
                continue
```

- [ ] **Step 4: Run to verify pass** — `pytest tests/apps/lab/ -v` → ALL PASS.

- [ ] **Step 5: Sync docs** — `logging-events.md`: `lab_intake_retry` outcomes
  gain `repainted`; `intake.md` poller paragraph updated.

- [ ] **Step 6: Commit**

```bash
git add apps/lab/services/lab_intake_service.py \
  apps/lab/services/intake_queue_poller.py tests/apps/lab/ \
  docs/system/apps/lab/intake.md docs/system/apps/lab/logging-events.md
git commit -m "fix(lab-fix1): poller repaints recorded files (#12C, F-C4)"
```

---

### Task 15: Vision doc_type vocabulary + brain drift-locks (#12A/B) `[P]`

**Files:**
- Modify: `libs/vision/gemini_reader.py:75-79` (`_NEUTRAL_PROMPT`),
  `ai/mcp/document-reader/CLAUDE.md` (canonical types line)
- Test: `tests/libs/vision/test_doc_type_vocabulary.py` (new),
  `tests/apps/lab/test_lab_operator_brain_drift.py` (new)

- [ ] **Step 1: Write the failing drift-locks**

```python
# tests/libs/vision/test_doc_type_vocabulary.py
"""Both eyes name the SAME doc_type set (fix-1 §4.5A). The Gemini in-prompt
literal and the Claude fallback's brain (document-reader CLAUDE.md) must carry
the identical 10-token vocabulary, or classification silently diverges by eye."""

from pathlib import Path

CANON = (
    "analysis_form|conclusion|ultrasound_video|passport|selfie|receipt|"
    "screenshot|document|other|unreadable"
)


def test_gemini_prompt_carries_the_canonical_set() -> None:
    src = Path("libs/vision/gemini_reader.py").read_text()
    assert CANON in src.replace('"\n    \'"', "")  # the literal, fence-joined


def test_document_reader_brain_carries_the_canonical_set() -> None:
    brain = Path("ai/mcp/document-reader/CLAUDE.md").read_text()
    canonical_line = " · ".join(CANON.split("|"))
    assert canonical_line in brain


# tests/apps/lab/test_lab_operator_brain_drift.py
"""#12B: the lab-operator brain must record a non-form as seen BEFORE the
intent fork (rule applied c96be667) — a regression to ask-first re-opens the
C-1 park/re-run/paid-double-read cascade."""

from pathlib import Path


def test_record_as_seen_precedes_the_intent_fork() -> None:
    brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
    record_pos = brain.find("record it as seen")
    fork_pos = brain.find("act on intent")
    assert record_pos != -1, "the record-first rule vanished"
    assert fork_pos != -1, "the intent fork vanished"
    assert record_pos < fork_pos
```

Note on the Gemini assertion: the `_NEUTRAL_PROMPT` literal is split across
quoted fragments — write the test against the JOINED runtime value instead:

```python
def test_gemini_prompt_carries_the_canonical_set() -> None:
    from libs.vision.gemini_reader import _NEUTRAL_PROMPT

    assert (
        '"<analysis_form|conclusion|ultrasound_video|passport|selfie|receipt|'
        'screenshot|document|other|unreadable>"' in _NEUTRAL_PROMPT
    )
```

(use THIS runtime form, drop the source-grep form.)

- [ ] **Step 2: Run to verify fail** — the Gemini prompt today carries only 6
  tokens; the brain has no canonical line. The #12B lock PASSES already (rule
  applied) — keep it as a pin.

- [ ] **Step 3: Implement**

`gemini_reader.py` — the doc_type fragment of `_NEUTRAL_PROMPT` becomes:

```python
    '{"doc_type": '
    '"<analysis_form|conclusion|ultrasound_video|passport|selfie|receipt|'
    'screenshot|document|other|unreadable>", '
```

`ai/mcp/document-reader/CLAUDE.md` — append to «Types and what to extract» a
closing canonical line (and two new type bullets):

```markdown
- **selfie / screenshot** → say which it is and describe in one line what it shows;
  extract nothing else.
- **document** (any other paper/PDF that is none of the above) → its title/heading,
  date if any, and a one-line description.

Canonical `doc_type` values (use EXACTLY one): analysis_form · conclusion ·
ultrasound_video · passport · selfie · receipt · screenshot · document · other ·
unreadable
```

(`unreadable` stays the control-flow sentinel — `document_reader.py:38` untouched.)

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/libs/vision/test_doc_type_vocabulary.py tests/apps/lab/test_lab_operator_brain_drift.py tests/libs/llm/engine/ -v` → ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/vision/gemini_reader.py ai/mcp/document-reader/CLAUDE.md \
  tests/libs/vision/test_doc_type_vocabulary.py \
  tests/apps/lab/test_lab_operator_brain_drift.py
git commit -m "feat(lab-fix1): widened doc_type vocabulary, both eyes (#12A)"
```

---

### Task 16: `unreadable` outcome for `record_analysis` (#13) `[P]`

**Files:**
- Modify: `apps/lab/mcp_tools.py` (`_RECORD_SCHEMA`, `_run_record`),
  `apps/lab/services/slotting.py` (`SlottingInput`, `apply_slotting`),
  `ai/surfaces/lab-operator/CLAUDE.md:52` (the «could not read» bullet)
- Test: `tests/apps/lab/services/test_slotting.py`,
  `tests/apps/lab/test_mcp_tools.py`

- [ ] **Step 1: Write the failing tests**

```python
# test_slotting.py
def test_unreadable_records_trail_without_touching_slots() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    inp = SlottingInput(
        file_id="f1", name_match=False, is_form=False, in_panel=False,
        form_date=None, decisions=[],
        seen_description="rasm xira — qayta yuboring", unreadable=True,
    )
    new_snap, verdict = apply_slotting(
        snap, inp, today=date(2026, 7, 6), operator_id=1,
        now=datetime(2026, 7, 6, 12, 0, tzinfo=TASHKENT),
    )
    assert verdict is FileVerdict.UNREADABLE
    assert new_snap.trail[-1].verdict is FileVerdict.UNREADABLE
    assert all(not s.filled for s in new_snap.slots)


# test_mcp_tools.py
def test_record_schema_required_list_unchanged() -> None:
    # old queued rows re-run against the SAME contract — `unreadable` optional
    assert _RECORD_SCHEMA["required"] == [
        "send_id", "file_id", "name_match", "is_form", "in_panel",
        "is_ultrasound", "seen_description", "slots",
    ]
    assert _RECORD_SCHEMA["properties"]["unreadable"]["type"] == "boolean"
```

- [ ] **Step 2: Run to verify fail** — `SlottingInput` has no `unreadable`
  field (TypeError — proven red by probe P5); the schema has no such property.

- [ ] **Step 3: Implement**

`slotting.py`:

```python
@dataclass(frozen=True, slots=True)
class SlottingInput:
    ...
    # fix-1 #13: the file WAS a form/document but could not be read (blur,
    # crop, glare) — resend clearer. Checked FIRST: an unreadable file yields
    # no reliable is_form/name_match, so no later gate may fire.
    unreadable: bool = False
```

In `apply_slotting`, the FIRST gate:

```python
    if inp.unreadable:
        return reject(FileVerdict.UNREADABLE)
```

`mcp_tools.py` — schema property:

```python
        "unreadable": {
            "type": "boolean",
            "description": (
                "The file WAS a form/document but could not be read (blurry, "
                "cropped, glare) — the reply asks to resend clearer."
            ),
        },
```

`_run_record`: `unreadable=bool(args.get("unreadable", False)),` in the
`SlottingInput` construction.

`ai/surfaces/lab-operator/CLAUDE.md` — the bullet at line 52 becomes:

```markdown
  - **a form it could not read** (read-file returned `unreadable`, or the data is
    hopelessly blurry/cropped) → record it immediately: record-analysis with
    `unreadable=true` (NOT `is_form=false`) and your one-line reason as
    `seen_description` («xira / qirqilgan — qayta yuboring»). The code prints
    «⚠️ O'qib bo'lmadi» + your line; never call a real-but-blurred form «not an
    analysis».
```

(the on-screen render needs ZERO change — `file_reply` already composes
label + reason; `_STATUS_LINES[UNREADABLE]` exists.)

- [ ] **Step 4: Run to verify pass** —
`pytest tests/apps/lab/services/test_slotting.py tests/apps/lab/test_mcp_tools.py -v`
→ ALL PASS.

- [ ] **Step 5: Commit**

```bash
git add apps/lab/mcp_tools.py apps/lab/services/slotting.py \
  ai/surfaces/lab-operator/CLAUDE.md tests/apps/lab/
git commit -m "feat(lab-fix1): unreadable record outcome (#13, C-2)"
```

---

### Task 17: Freshness — single 14-day threshold (D4) `[P]`

**Files:**
- Modify: `apps/lab/services/slotting.py`, `apps/lab/models/enums.py`,
  `apps/lab/features/board/templates.py:156-158`,
  `apps/lab/services/lab_intake_service.py:63` (comment only),
  `ai/surfaces/lab-operator/CLAUDE.md:83-84,92-95`,
  `docs/system/apps/lab/intake.md` (freshness row), `logging-events.md:35`
- Test: `tests/apps/lab/services/test_slotting.py`,
  `tests/apps/lab/models/test_enums.py`,
  `tests/apps/lab/features/board/test_templates.py`,
  `tests/apps/lab/test_no_stale_writer.py` (new drift-lock)

- [ ] **Step 1: Write the failing tests**

```python
# test_slotting.py — REPLACE the old parametrize rows
@pytest.mark.parametrize(
    ("age_days", "expected"),
    [
        (0, Freshness.FRESH),
        (14, Freshness.FRESH),      # boundary: exactly 2 weeks → accepted
        (15, Freshness.TOO_OLD),    # boundary: 15 days → rejected
        (61, Freshness.TOO_OLD),
    ],
)
def test_classify_freshness_14_day_threshold(age_days, expected) -> None:
    today = date(2026, 7, 6)
    assert classify_freshness(today - timedelta(days=age_days), today) is expected


def test_10_day_old_form_is_plain_accepted() -> None:
    # was ACCEPTED_STALE under the 7/60 bands — the band is DEAD
    ...  # apply_slotting with form_date 10 days back → FileVerdict.ACCEPTED
    assert verdict is FileVerdict.ACCEPTED
    assert new_snap.slots_filled_slot.stale is False


# tests/apps/lab/test_no_stale_writer.py
"""D4 drift-lock: ACCEPTED_STALE is legacy-read ONLY — no writer may emit it."""

import re
from pathlib import Path

_ALLOWED = {
    Path("apps/lab/models/enums.py"),           # the member itself
    Path("apps/lab/features/board/templates.py"),  # legacy-trail render
    Path("apps/lab/services/lab_intake_service.py"),  # _ACCEPT_VERDICTS read
}


def test_no_writer_emits_accepted_stale() -> None:
    offenders = [
        f"{p}:{n}"
        for p in Path("apps").rglob("*.py")
        if p not in _ALLOWED
        for n, line in enumerate(p.read_text().splitlines(), start=1)
        if "ACCEPTED_STALE" in line
    ]
    assert not offenders, offenders
```

Also update `test_enums.py` (drop any `Freshness.STALE` assertion; keep
`FileVerdict.ACCEPTED_STALE.value == "accepted_stale"` — legacy-read) and
`test_templates.py` (REJECTED_OLD now says «2 haftadan eski» — assert the new UZ
text). Rewrite `test_stale_marks_slot` into
`test_10_day_old_form_is_plain_accepted` above.

- [ ] **Step 2: Run to verify fail** — probe P1 proves `classify_freshness(10
  days)` returns STALE today; the parametrize rows and the drift-lock are red
  (`apply_slotting` writes ACCEPTED_STALE at `slotting.py:168`).

- [ ] **Step 3: Implement**

`slotting.py`:

```python
# fix-1 D4 (owner 2026-07-06): «Старше 2 недель не принимаем — 2 недели дают
# запас на праздники». The 8-60-day «accepted-stale» band is DEAD; its enum
# members stay legacy-read only.
MAX_AGE_DAYS = 14


def classify_freshness(form_date: date, today: date) -> Freshness:
    """≤14d FRESH · else TOO_OLD (rejected). Undated forms never reach here —
    the caller treats form_date=None as FRESH (unchanged behaviour)."""
    return (
        Freshness.FRESH
        if (today - form_date).days <= MAX_AGE_DAYS
        else Freshness.TOO_OLD
    )
```

In `apply_slotting`: delete the `stale = freshness is Freshness.STALE` line and
the `ACCEPTED_STALE` selection; slots are written with `"stale": False`
(the `Slot.stale` field STAYS for snapshot-parse compat); the verdict is plainly
`FileVerdict.ACCEPTED`.

`enums.py`: delete `Freshness.STALE`; update both enums' comments:

```python
class Freshness(StrEnum):
    """Form age vs today (fix-1 D4): single 14-day threshold."""

    FRESH = "fresh"      # ≤ 14 days (or undated)
    TOO_OLD = "too_old"  # > 14 days (rejected)
```

```python
    ACCEPTED_STALE = "accepted_stale"  # legacy-read, NO writer (fix-1 D4) —
    # LAB dev snapshots/trails contain it; prod has no lab rows
```

`templates.py`: `REJECTED_OLD` → `_t(ru="⛔ Старше 2 недель", uz="⛔ 2 haftadan
eski")`; the `ACCEPTED_STALE` line stays (legacy-trail rendering).

`lab_intake_service.py:63` comment: `# ACCEPTED_STALE: legacy-read only (D4)`.

`ai/surfaces/lab-operator/CLAUDE.md`:
- lines 83-84 → `- **check freshness** against today — ≤ 2 weeks: fine; older
  than 2 weeks: not counted (keep the file for history);`
- per-file reply list (92-95): drop «accepted, older than a week»; «not counted —
  older than 2 months» → «not counted — older than 2 weeks».

Docs: `intake.md` freshness bullet → `MAX_AGE_DAYS=14; ≤14d ACCEPTED · >14d
REJECTED_OLD; ACCEPTED_STALE legacy-read`; `logging-events.md:35` outcome list
keeps `accepted_stale` marked `(legacy)`.

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/apps/lab/ -v` → ALL PASS (the run enumerates every other test
still constructing STALE fixtures — fix each to the new bands; expected files:
`test_slotting.py`, `test_slotting_provenance.py`, `test_enums.py`,
`test_templates.py`, possibly `e2e/test_intake_flow.py`).

- [ ] **Step 5: Commit**

```bash
git add apps/lab/ ai/surfaces/lab-operator/CLAUDE.md tests/apps/lab/ \
  docs/system/apps/lab/intake.md docs/system/apps/lab/logging-events.md
git commit -m "feat(lab-fix1): single 14-day freshness threshold (D4)"
```

---

### Task 18: Passport date facts computed by code (#2) `[P]`

**Files:**
- Create: `libs/core/passport_dates.py`
- Modify: `libs/llm/mcp/tools/read_file.py` (`_run`),
  `ai/common/rules/passport-authenticity.md` («Date logic» bullet),
  `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` («Reading a
  passport» section)
- Test: `tests/libs/core/test_passport_dates.py` (new),
  `tests/libs/llm/mcp/test_read_file_tool.py` (extend)

**Interfaces (produced):**

```python
@dataclass(frozen=True, slots=True)
class PassportDateChecks:
    age: int | None
    expired: bool | None
    issue_in_future: bool | None
    date_order_ok: bool | None

def passport_date_checks(
    fields: dict[str, str], *, today: date
) -> PassportDateChecks | None
```

Sources, in order: an MRZ TD3 data line found among the field VALUES (dob
`[13:19]`, expiry `[21:27]`, `YYMMDD`; dob pivot: `20YY` when
`YY ≤ today.year % 100` else `19YY`; expiry always `20YY`), else label-matched
printed fields. Nothing parseable → `None` (the block is omitted from the tool
result). Unparseable single member → that member `None`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/libs/core/test_passport_dates.py
"""#2: RELATIVE-date reasoning moves to CODE — models are unreliable at
temporal arithmetic (live: called a past issue date «in the future»)."""

from datetime import date

import pytest

from libs.core.passport_dates import PassportDateChecks, passport_date_checks

TODAY = date(2026, 7, 6)


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        (  # printed RU labels, dd.mm.yyyy — the live-acceptance shape
            {
                "Дата рождения": "12.03.1991",
                "Дата выдачи": "06.10.2025",
                "Действителен до": "06.10.2035",
            },
            PassportDateChecks(
                age=35, expired=False, issue_in_future=False, date_order_ok=True
            ),
        ),
        (  # expired document
            {"Дата рождения": "01.01.1990", "Действителен до": "01.01.2020"},
            PassportDateChecks(
                age=36, expired=True, issue_in_future=None, date_order_ok=None
            ),
        ),
        (  # issue in the future (forgery signal)
            {"Дата выдачи": "01.01.2027"},
            PassportDateChecks(
                age=None, expired=None, issue_in_future=True, date_order_ok=None
            ),
        ),
        (  # MRZ TD3 line 2 wins over printed junk (dob 910312, expiry 351006)
            {
                "MRZ": "AB12345671UZB9103122F3510061<<<<<<<<<<<<<<06",
                "Дата рождения": "not-a-date",
            },
            PassportDateChecks(
                age=35, expired=False, issue_in_future=None, date_order_ok=None
            ),
        ),
        (  # UZ labels + ISO format
            {"Tug'ilgan sanasi": "1991-03-12"},
            PassportDateChecks(
                age=35, expired=None, issue_in_future=None, date_order_ok=None
            ),
        ),
    ],
)
def test_passport_date_checks(fields, expected) -> None:
    assert passport_date_checks(fields, today=TODAY) == expected


def test_nothing_parseable_returns_none() -> None:
    assert passport_date_checks({"garbage": "zzz"}, today=TODAY) is None


def test_age_boundary_day_before_birthday() -> None:
    checks = passport_date_checks(
        {"date of birth": "07.07.1991"}, today=TODAY
    )
    assert checks is not None and checks.age == 34  # birthday tomorrow
```

(the MRZ fixture line is 44 chars — count them when writing the test; positions:
`[13:19]`=dob YYMMDD, `[21:27]`=expiry YYMMDD per `libs/core/mrz.py` spans.)

`tests/libs/llm/mcp/test_read_file_tool.py` — extend with:

```python
async def test_passport_read_appends_date_checks(...) -> None:
    # facts.doc_type == "passport" → the tool result carries date_checks
    ...  # reuse the module's existing service-mock harness; the mocked
    # DocumentReaderService.read returns DocumentFacts(doc_type="passport",
    # fields={"Дата рождения": "12.03.1991"}, parse_ok=True)
    payload = json.loads(result["content"][0]["text"])
    assert payload["date_checks"]["age"] == 35
    assert payload["date_checks"]["expired"] is None


async def test_non_passport_read_has_no_date_checks(...) -> None:
    ...  # doc_type="analysis_form" → "date_checks" not in payload
```

- [ ] **Step 2: Run to verify fail** — `ModuleNotFoundError:
  libs.core.passport_dates` (new-module exemption); the read_file tests fail on
  the missing key.

- [ ] **Step 3: Implement**

`libs/core/passport_dates.py` — full module:

```python
"""Passport date facts computed by CODE (fix-1 #2, dev-ai-brain Hard rule 4:
deterministic math in code, judgment in the brain). Live evidence: the brain
called issue date 06.10.2025 «in the future» while it was in the past — models
are unreliable at temporal arithmetic. Equality comparison (print vs MRZ) stays
brain-side; everything RELATIVE lands here and rides the read_file result as
`date_checks`."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from libs.models.age import age_from_dob

# TD3 (2×44 passport booklet) data-line shape; spans per libs/core/mrz.py.
_MRZ_TD3_LINE2 = re.compile(r"^[A-Z0-9<]{44}$")
_DOB_SPAN = slice(13, 19)
_EXPIRY_SPAN = slice(21, 27)

_BIRTH_KEYS = ("дата рождения", "tug'ilgan", "tugilgan", "date of birth", "birth")
_ISSUE_KEYS = ("дата выдачи", "berilgan", "date of issue", "issue")
_EXPIRY_KEYS = (
    "действителен до", "срок действия", "amal qilish", "muddati",
    "date of expiry", "expiry", "valid until",
)

_PRINTED_FORMATS = (
    re.compile(r"^(?P<d>\d{2})\.(?P<m>\d{2})\.(?P<y>\d{4})$"),   # dd.mm.yyyy
    re.compile(r"^(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})$"),      # ISO
    re.compile(r"^(?P<d>\d{2})/(?P<m>\d{2})/(?P<y>\d{4})$"),      # dd/mm/yyyy
)


@dataclass(frozen=True, slots=True)
class PassportDateChecks:
    age: int | None
    expired: bool | None
    issue_in_future: bool | None
    date_order_ok: bool | None


def passport_date_checks(
    fields: dict[str, str], *, today: date
) -> PassportDateChecks | None:
    """Ready-made date facts for a passport read. MRZ dates win over printed
    ones (machine strip beats OCR of decorative fonts); an unparseable member
    is None; nothing parseable at all → None (the caller omits the block)."""
    dob, expiry = _from_mrz(fields, today=today)
    printed_dob = _printed(fields, _BIRTH_KEYS)
    printed_issue = _printed(fields, _ISSUE_KEYS)
    printed_expiry = _printed(fields, _EXPIRY_KEYS)
    dob = dob or printed_dob
    expiry = expiry or printed_expiry
    issue = printed_issue  # the MRZ carries NO issue date (TD3)
    if dob is None and expiry is None and issue is None:
        return None
    order_ok: bool | None = None
    if dob is not None and issue is not None and expiry is not None:
        order_ok = dob < issue < expiry
    return PassportDateChecks(
        age=age_from_dob(dob, today=today) if dob is not None else None,
        expired=(expiry < today) if expiry is not None else None,
        issue_in_future=(issue > today) if issue is not None else None,
        date_order_ok=order_ok,
    )


def _from_mrz(
    fields: dict[str, str], *, today: date
) -> tuple[date | None, date | None]:
    for value in fields.values():
        for line in str(value).splitlines():
            line = line.strip()
            if _MRZ_TD3_LINE2.match(line) and line[_DOB_SPAN].isdigit():
                return (
                    _yymmdd(line[_DOB_SPAN], pivot_year=today.year),
                    _yymmdd(line[_EXPIRY_SPAN], pivot_year=None),
                )
    return None, None


def _yymmdd(raw: str, *, pivot_year: int | None) -> date | None:
    """YYMMDD → date. pivot_year set (dob): 20YY when YY ≤ today's YY else
    19YY; pivot_year None (expiry): always 20YY."""
    if not raw.isdigit():
        return None
    yy, mm, dd = int(raw[0:2]), int(raw[2:4]), int(raw[4:6])
    century = 2000
    if pivot_year is not None and yy > pivot_year % 100:
        century = 1900
    try:
        return date(century + yy, mm, dd)
    except ValueError:
        return None


def _printed(fields: dict[str, str], keys: tuple[str, ...]) -> date | None:
    for label, value in fields.items():
        low = label.lower()
        if not any(k in low for k in keys):
            continue
        parsed = _parse_printed(str(value).strip())
        if parsed is not None:
            return parsed
    return None


def _parse_printed(raw: str) -> date | None:
    for fmt in _PRINTED_FORMATS:
        if m := fmt.match(raw):
            try:
                return date(int(m["y"]), int(m["m"]), int(m["d"]))
            except ValueError:
                return None
    return None
```

`read_file.py::_run` — after `facts = await service.read(...)`:

```python
    payload: dict[str, Any] = {
        "doc_type": facts.doc_type,
        "fields": facts.fields,
        "structured": facts.structured,
        "parse_ok": facts.parse_ok,
    }
    if facts.doc_type == "passport":
        checks = passport_date_checks(facts.fields, today=business_today())
        if checks is not None:
            # fix-1 #2: relative-date facts computed by CODE — the brain
            # STATES them, never computes (models fail temporal arithmetic).
            payload["date_checks"] = dataclasses.asdict(checks)
    return {"content": [{"type": "text", "text": json.dumps(payload,
                                                            ensure_ascii=False)}]}
```

(imports: `dataclasses`, `from libs.core.passport_dates import
passport_date_checks`, `from libs.core.timezone import business_today`.)

Brain rules — add ONE line each:
- `passport-authenticity.md`, the «Date logic» bullet becomes:

```markdown
- Date logic. The date checks are computed FOR you and arrive in the read_file
  result (`date_checks`: expired, issue-in-future, age, date order). State them
  from there — NEVER compute or compare dates yourself. If `date_checks` is
  absent, say the dates were unreadable.
```

- `8-producer.md`, in «Reading a passport» after the verbatim-extraction sentence:

```markdown
The `date_checks` block in the read_file result carries the computed date facts
(expired / issue-in-future / age / date order) — state them from there, never do
date math yourself; absent block = say the dates were unreadable.
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/libs/core/test_passport_dates.py tests/libs/llm/mcp/ -v`
→ ALL PASS. `uv run mypy libs/core/passport_dates.py libs/llm/mcp/tools/read_file.py`
→ clean.

- [ ] **Step 5: Commit**

```bash
git add libs/core/passport_dates.py libs/llm/mcp/tools/read_file.py \
  ai/common/rules/passport-authenticity.md \
  ai/surfaces/potential-normalizer/.claude/rules/8-producer.md \
  tests/libs/core/test_passport_dates.py tests/libs/llm/mcp/
git commit -m "feat(lab-fix1): passport date facts computed in code (#2)"
```

---

### Task 19: Think-hard line on file-carrying producer turns (#4) `[P]`

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
- Test: `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_think_hard.py` (new)

**Interfaces (produced):**

```python
THINK_HARD_LINE: str  # module constant
def _with_think_hard(prompt: str, *, has_file: bool) -> str
```

- [ ] **Step 1: Write the failing test**

```python
"""#4: adaptive-thinking steering — CODE appends ONE constant line on the turn
that CARRIES a file (deliberately NOT the sticky last_file_id, which stays set
for the rest of the dialog and would escalate every later turn)."""

import re
from pathlib import Path

from apps.potential.features.potential_pipeline.handlers.track_b.producer_dialog import (
    THINK_HARD_LINE,
    _with_think_hard,
)


def test_file_turn_gets_the_line() -> None:
    out = _with_think_hard("ROLE: producer\nINPUT: [файл получен]", has_file=True)
    assert out.endswith("\n" + THINK_HARD_LINE)


def test_text_turn_stays_untouched() -> None:
    prompt = "INPUT: привет"
    assert _with_think_hard(prompt, has_file=False) == prompt


def test_handler_routes_through_the_helper() -> None:
    # drift-lock (testing.md §27 style): the dialog handler must call the
    # helper with the THIS-turn file flag, not last_file_id.
    src = Path(
        "apps/potential/features/potential_pipeline/handlers/track_b/"
        "producer_dialog.py"
    ).read_text()
    assert re.search(
        r"_with_think_hard\(\s*prompt,\s*has_file=bool\(msg\.photo or "
        r"msg\.document\)\s*\)",
        src,
    )
```

- [ ] **Step 2: Run to verify fail** — ImportError on `THINK_HARD_LINE`.

- [ ] **Step 3: Implement** — module level in `producer_dialog.py`:

```python
# fix-1 #4 (adaptive-thinking steering, platform.claude.com §Tuning): heavy
# turn ≡ THIS message carries a file. All other turns stay untouched (latency
# + the shared $200/mo pool; thinking tokens are billed output).
THINK_HARD_LINE = (
    "Think hard about this turn: it carries a file — read it carefully, "
    "check the document's authenticity, and walk the identity ladder "
    "before you answer."
)


def _with_think_hard(prompt: str, *, has_file: bool) -> str:
    return f"{prompt}\n{THINK_HARD_LINE}" if has_file else prompt
```

In `on_dialog_input`, right before `feed_input(...)` (AFTER both prompt branches):

```python
        prompt = _with_think_hard(prompt, has_file=bool(msg.photo or msg.document))
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/apps/potential/features/potential_pipeline/handlers/track_b/test_think_hard.py -v`
→ PASS; `pytest tests/apps/potential/ -q` → green.

- [ ] **Step 5: Commit**

```bash
git add apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py \
  tests/apps/potential/features/potential_pipeline/handlers/track_b/test_think_hard.py
git commit -m "feat(lab-fix1): think-hard line on file-carrying turns (#4)"
```

---

### Task 20: Regression integration — F-C7 + single-vision-run (success criteria)

**Files:**
- Create: `tests/apps/lab/services/test_intake_regressions.py`

**Interfaces:**
- Consumes: everything above; pins the design's success criteria.

- [ ] **Step 1: Write the tests** (green expected — they pin the finished
  behaviour; if any is RED it found a real integration bug in Tasks 4-14):

```python
"""Live-acceptance regressions (design §1 success criteria).

F-C7 (16:33): broken PDF + TelegramRetryAfter 34s at the FIRST group send →
file lost with zero trace. Now: capture + journal happen BEFORE any group I/O,
and the 429 is absorbed by the sender.

F-C4 (15:19): recorded file + RetryAfter at the verdict edit → parked →
re-run → false «🔁 Dublikat». Now: one paid operator run, ever.
"""

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

from aiogram.exceptions import TelegramRetryAfter

from apps.lab.models.enums import LabProgram
from apps.lab.repositories.lab_repo import LabRepository
from apps.lab.services.intake_queue_poller import _poll_due
from libs.core.timezone import now_tashkent


async def test_fc7_flood_at_first_send_loses_nothing(
    make_intake_service,
) -> None:
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    svc._bot.send_message.side_effect = [
        TelegramRetryAfter(method=None, message="flood", retry_after=34),  # type: ignore[arg-type]
        MagicMock(message_id=5),
    ]
    _stub_operator_records_trail(svc, repo, send_id, file_id="f1")
    resolved = await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="document",
        group_id=-100, thread_id=9, operator_id=1, mime="application/pdf",
    )
    assert resolved is True
    svc._capture.capture.assert_awaited_once()      # archived BEFORE the flood
    assert svc._bot.send_message.await_count == 2   # absorbed + retried
    # journal closed (done) — nothing left behind
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert not [r for r in rows if r.file_id == "f1"]


async def test_fc4_cascade_runs_vision_exactly_once(
    make_intake_service, db_pool, cleanup_lab
) -> None:
    # intake records the trail; the verdict edit crashes; the journal row is
    # left queued (simulated crash before mark_done) — the poller must REPAINT,
    # never re-run the operator.
    svc, repo, send_id = await make_intake_service(LabProgram.DONOR)
    _stub_operator_records_trail(svc, repo, send_id, file_id="f1")
    qid = await repo.enqueue(
        send_id=send_id, file_id="f1", file_kind="photo", thread_id=9,
        reply_message_id=None, category="transient",
    )
    registry = {1: LabConfig(lab_id=1, name="L", group_id=-100,
                             board_topic_id=2, panel="donor")}
    # write the trail through one real intake run
    await svc.intake_file(
        send_id=send_id, file_id="f1", file_kind="photo",
        group_id=-100, thread_id=9, operator_id=1,
    )
    operator_runs_before = svc._operator.send.call_count
    await _poll_due(repo, registry, svc, now=now_tashkent())
    assert svc._operator.send.call_count == operator_runs_before  # NO re-run
    rows = await repo.claim_due(now=now_tashkent() + timedelta(days=1))
    assert qid not in {r.id for r in rows}          # repainted + done
```

(import the `_stub_operator_*` helpers from `test_lab_intake_service.py` or move
them into `tests/apps/lab/services/conftest.py` in Task 12 — do the conftest move
so both modules share them.)

- [ ] **Step 2: Run**

Run: `pytest tests/apps/lab/services/test_intake_regressions.py -v`
Expected: PASS. A failure here = an integration bug in Tasks 4-14; fix THERE.

- [ ] **Step 3: Full sweep**

Run: `pytest tests/apps/lab/ tests/apps/call_bot/ tests/libs/ tests/apps/potential/`
Expected: ALL PASS (~15 s + lab suite).
Run: `/lint` (ruff + mypy on the changed files) → clean.

- [ ] **Step 4: Commit**

```bash
git add tests/apps/lab/services/test_intake_regressions.py tests/apps/lab/services/conftest.py
git commit -m "test(lab-fix1): F-C7 + false-Dublikat regressions pinned"
```

---

## Spec-coverage map (design §3 rows 1–9 → tasks)

| Design item | Task(s) |
|---|---|
| Row 1 / §4.1 A — GroupSender (queue, pacing, RetryAfter, no-op, coalescing, ordering) | 4, 5, 6 |
| §4.1 A — DI (libs class, lab provider, lifecycle drain) | 7 |
| §4.1 A — consumers rewired (intake, animator, board handlers, board/send services, dialog commit, topics) | 8, 9 |
| §4.1 A — logging events (`group_send_retry_after`, `…_dropped_coalesced`, depth) | 4-6 (emit) + 12/13 (registry sync) |
| §4.1 B — archive-first (capture before first UI) | 12 |
| §4.1 C — park without a reply (NULL anchor + recovery) | 11, 12, 14 |
| §4.1 D — journal-first (row before operator, mark_done, redue) | 11, 12 |
| §4.1 drift-lock (grill §5.10) | 10 |
| Row 2 / §4.2 — enqueue predicate (`error_text` only) | 12, 13 |
| §4.2 — recorded-never-parked + render-failure split | 13 |
| §4.2 — poller trail check → repaint, idempotent | 14 |
| §4.2 — `final_check` survives render failures (both branches) | 13, 14 |
| Row 3 / §4.3 — middleware retry guarded (#7) | 3 |
| Row 4 / §4.4 — guard ignores bot + service messages (#6) + shared `_svc` | 1, 2 |
| Row 5 / §4.5 A — widened doc_type vocabulary, both eyes + drift-lock | 15 |
| §4.5 B — «handled ≡ trail» brain rule (applied `c96be667`) drift-lock | 15 |
| §4.5 C — enqueue on real failure only | 13 (same predicate) |
| §4.5 D — re-check on human initiative only | no code (design: B+C close it) — pinned by 13's no-requeue tests |
| §4.5 E — last-resort `could_not_process` reply | 13 |
| Row 6 / §4.6 — `unreadable` outcome (#13) | 16 |
| Row 7 / §4.7 — 14-day freshness, STALE band dead, legacy-read, docs+brain sync | 17 |
| Row 8 / §4.8 — `passport_date_checks` + read_file `date_checks` + brain lines | 18 |
| Row 9 / §4.9 — think-hard line (#4) | 19 |
| §1 success criteria — forced RetryAfter loses nothing; one vision run | 20 |
| Migration nullability (hand-off SCOPE note) | 11 |

Out of scope (fix-2 / lab-access-mcp / Z-gaps): design §3 rows 10-14 — reply
ladder, checklist card, Mavzu button, titles/icons/👶, `lab_partners.panel` drop,
bootstrap, userbot. The `HeaderAnimator` DELETION is fix-2 (§4.11); fix-1 only
re-transports it (clarify #2).

## Test scope

Per-task: the commands in each task. Final sweep (Task 20 step 3): the full
default trio + `tests/apps/lab/` explicitly. The suite needs the test-PG container
(`docker compose -f deployment/dev/compose.test.yaml up -d` — normally already
running on LAB).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision of §3 rows 1-9 / §4.1-§4.9 maps to a
  task (see Spec-coverage map); terminology matches the design (GroupSender,
  journal-first, repaint, `MAX_AGE_DAYS`, `date_checks`, `THINK_HARD_LINE`) and the
  existing code (`_ensure_reply`, `_last_trail`, `claim_due`, `force_uz`).
- [x] COMPLETENESS: PASS — coverage map has no orphan requirement and no orphan
  task; every branch/error path has a named test (RetryAfter, BadRequest
  pass-through, no-trail, render-failure, NULL-reply recovery, boundary 14/15,
  MRZ vs printed vs garbage); the Clarify log closes all 18 forks, none open.
- [x] GRANULARITY: PASS — 20 tasks, each independently testable + rejectable, each
  ends in its own commit; the sender split 4/5/6 keeps every step reviewable.
- [x] DEPENDENCY: PASS — Task graph is topologically valid (1→2; 4→5→6→7→{8,9}→10;
  11→12→13→14; 15-19 `[P]`; 20 last); Task 12's Step-1 test was made
  Task-13-proof (engine-error stub); the single migration is one deploy
  (backward-read-safe, prod predates the table).
- [x] TESTABILITY: PASS — every task states the exact test file, run command and
  expected FAIL/PASS output; regression tests pin F-C7 and false-Dublikat.
- [x] FRESH-EXECUTOR: PASS — exact paths + line anchors, full signatures in every
  Interfaces block, full code for every new module, per-callsite swap lists for
  the rewires, stub-helper contracts spelled out; no knowledge assumed beyond the
  repo + design doc.
- [x] SAFETY: PASS — per-task commits = rollback units; the only schema change is
  metadata-only DROP NOT NULL with the reverse path recorded (Norms «Risk &
  rollback»); no prod-facing or irreversible action in the phase.
- [N/A] RELOCATIONS: N/A — no file is moved or renamed in this phase (new files +
  in-place edits only); constructor-signature blast is covered by BLAST-GREP.
- [x] OBSERVABILITY: PASS — every new path emits structured events
  (`group_send_retry_after`/`_dropped_coalesced`/`_dropped_noop`/`_queue_depth_high`/
  `group_sender_stopped`, `lab_intake_journaled`, `lab_intake_render_failed`,
  `lab_intake_no_trail`, `outcome=no_trail_fallback|repainted`,
  `group_message_ignored`) with correlating ids (`flow_run_id`/`lab_send_id`
  contextvars already bound); registry sync into `logging-events.md` is a step of
  Tasks 12/13/14.
- [x] ERROR-SURFACING: PASS — `lab_intake_render_failed` = logger.exception →
  error topic; engine failures keep the throttled `log_claude_error` choke point;
  the operator-facing bilingual fallback is `could_not_process()` (no silent
  failure toward the group); retry-dead path unchanged (`lab_intake_retry_dead`
  ERROR).
- [x] GROUND-TRUTH: PASS — External-API ledger filled for aiogram 3.29.1 (every
  signature printed from the installed package: RetryAfter attr source,
  edit_forum_topic, pin_chat_message, create_forum_topic, send/edit family,
  ContentType service members), flood numbers per telegram-features skill +
  design-verified tdlib/td#3034, mock-server routing verified at server.py:178/187,
  queue nullability read from 002_intake_queue.sql:13, aiolimiter/stamina
  evaluated and rejected with reasons; nothing deferred to Execute.
- [x] CROSS-REFS: PASS — grepped every `Task N` pointer in the finished doc after
  final numbering (list reviewed 2026-07-06): all point at the intended tasks;
  §-refs point at the design doc sections; coverage-map rows match headings.
- [x] RED-FIXTURES: PASS — probes RUN against live code 2026-07-06:
  P1 `classify_freshness(10d) == STALE` (Task 17 red), P2 middleware retry raised
  BadRequest «query is too old» out of the retry branch (Task 3 red), P3 guard
  delete-attempted + hinted on a bot-authored `forum_topic_created` (Task 2 red),
  P5 `SlottingInput(unreadable=…)` → TypeError (Task 16 red), P6
  `THINK_HARD_LINE` ImportError (Task 19 red). Exempt as trivially red: Tasks 4-7
  (new module/provider — ModuleNotFoundError/NoFactoryError), Task 8/9/12/13
  Step-1 tests (constructor gains `sender=` kwarg → TypeError until implemented;
  journal asserts need Task 11's methods), Task 11 (enqueue lacks
  `next_attempt_at` → TypeError), Task 14 (`repaint_from_trail` AttributeError),
  Task 15 (`_NEUTRAL_PROMPT` carries only 6 tokens — gemini_reader.py:76 read
  this session), Task 18 (new module + read_file payload has no `date_checks`
  key — read_file.py:50-65 read this session). Tasks 10 and 20 are declared
  PASS-expected locks, not red fixtures.
- [x] PATH-PIN: PASS — every cited existing path verified with a single `ls` sweep
  (56 paths, zero MISSING, 2026-07-06); created paths are explicitly marked
  `Create:` in their tasks (service_messages.py, group_sender.py,
  providers/group_sender.py, 005_queue_reply_nullable.sql, passport_dates.py + 7
  new test files).
- [x] BLAST-GREP: PASS — construction sites of every changed constructor
  enumerated by grep: `LabIntakeService(` → providers/intake.py,
  tests/apps/lab/services/conftest.py, e2e/test_intake_flow.py;
  `BoardService(`/`SendService(` → providers/lab.py, test_board_service,
  test_cancel_send, test_deliver, test_intake_collected_sink, test_send_service;
  `TopicService(` → providers/lab.py + tests/libs/topics/test_topic_service.py
  (13 sites — NO change needed: Bot satisfies GroupApi structurally);
  `HeaderAnimator(` → lab_intake_service.py + test_intake_render.py; container
  graphs: lab tests supply Bot (test_lab_providers.py:33) so the auto-discovered
  GroupSenderProvider resolves; Task 9 Step 4 runs the potential suite for the
  lab_sink path.
