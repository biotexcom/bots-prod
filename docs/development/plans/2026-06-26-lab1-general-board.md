# LAB1 — General board (medtrack lab side) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (project cycle mandates main-context, task-by-task execution; subagents FORBIDDEN in Execute). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the lab side of the medical conduit — a private Telegram forum group where a board card appears for every girl sent to analyses; a whitelisted lab operator confirms `✅ Пришла` / `❌ Не пришла`, opens a per-send ephemeral personal topic, and the bot keeps topics rebuildable 1:1 from the DB by `file_id` and auto-deletes them (24 h idle, immediately on no-show).

**Architecture:** New layered project `lab/` (handlers → services → repositories via Dishka), discovered by `auto_discover()`. Reuses MED0/libs machinery as-is (`TopicService`, `TopicGroupGuard`, `LAB_REGISTRY`/`lab_surface_allowed`, the APScheduler engine). DB is the source of truth (new `lab` migration namespace → `lab_sends` + `lab_events`); the Telegram topic is a disposable rendering. No cross-project imports; no Claude calls (vision = LAB2).

**Tech Stack:** Python 3.13, aiogram 3.25+, asyncpg, Dishka, Redis (FSM + topic cache), APScheduler, structlog, pytest-asyncio + MockTelegramBot.

## Global Constraints

- **Source design:** `docs/plans/2026-06-26-lab1-general-board-design.md` (cited `design §X`); spine `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (cited `reuse §X`). Locked decisions in design §1 do NOT re-open.
- **No cross-project imports** — `lab/` MUST NOT import `potential/` / `call_bot/` / `qa/` / `ad_telegram/` and vice-versa. Shared code → `libs/`. Drift-locked.
- **Bilingual UI** — every operator-facing string via `libs.i18n._t(ru, uz)`; no hardcoded Russian except persisted enum values / log event names / exception messages / comments. The lab group surface renders **hard-UZ** (it is an Uzbek partner; a group message is single-language). RU is kept in the `_t` pair only for the manager-spec "All strings" table.
- **Timezone** — business time via `now_tashkent()` / `business_today()` from `libs/common/timezone.py`. NEVER a naive clock or inline `ZoneInfo`.
- **State persistence** — per-send state in Postgres (`lab_sends`/`lab_events`); the topic thread cache in Redis (`TopicService`). No process-local business state.
- **100% behavioural log** — `module=lab`; business events at INFO with `send_id` + `flow_run_id` and `*_started`/`*_completed` pairs; raw button/message capture inherited from `BehaviourLogMiddleware`. Drift-locked.
- **Board is NOT a Telegram-closed topic** — never "improve" it to closed (a closed topic can't exempt the operator). Buttons blue (`styled_button(style="primary")`); no red anywhere; green reserved for LAB2 «Собрано».
- **DO NOT deploy `master`→`main`** — unbuilt conduit brains (`treatment.md`/`analyses.md`) live on master. LAB1 ships to master only.
- **Claude budget** — LAB1 spawns NO Claude calls; no Agent-SDK draw this phase.
- **Test scope** — default `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/lab/` (~15 s); DB/E2E modules carry `pytestmark = pytest.mark.xdist_group("call_bot_db")`.

---

## Read before executing — skill audit trail

Read IN MAIN CONTEXT (subagents forbidden). Per `.claude/rules/development-plan.md` checklist:

**READ (relevant):**
- `python-layered-architecture` — new `lab/` project layering (Handler→Service→Repository, Protocol interfaces in the service layer, dependency direction down only); confirms the new-project boundary and libs-vs-per-project placement.
- `telegram-features` + `references/forum-topics.md` — the board is a **supergroup forum** (kind 1): bot admin with `can_manage_topics`; methods `createForumTopic`/`deleteForumTopic`/`hideGeneralForumTopic`/`editForumTopic`/`pinChatMessage`/`editMessageCaption`/`editMessageReplyMarkup`/`sendPhoto`; `THREAD_NOT_FOUND`/`TOPIC_DELETED` error matrix (already handled in `TopicService`); 1024-char caption limit; `style="primary"` colored buttons (9.4+).
- `postgres-patterns` — new `lab` migration namespace, `bigint`/`text`/`timestamptz`/`jsonb` types, indexes on every WHERE/FK column (`(status, last_activity_at)` for the sweep — equality-first composite), JSONB codec (already registered via `_init_connection`), `= ANY` over loops, FK `ON DELETE CASCADE`.
- `async-python-patterns` — the sweep job + fire-and-forget renders: strong-ref set + `add_done_callback`; `asyncio.timeout()` not `wait_for`; never block the loop; the sweep is error-isolated per topic.
- `python-testing-strategies` — pyramid (unit services / handler-integration via MockTelegramBot / repo-integration real PG / E2E scenarios); `AsyncMock(spec=…)`; factory fixtures; `xdist_group`.
- `structured-logging` — `structlog.get_logger(__name__)`; snake_case event names; `flow_run_id` via contextvars; `*_started`/`*_completed`; no PII in exception messages (PII allowed in log fields per `logging.md` §2).
- `test-quality` — applied at design level (parametrized edge cases: program variants, topic alive/deleted/swept, confirm-cancel, non-operator deny) and re-run as the post-work `/test-quality` step.

**SKIPPED (proof):**
- `fastapi-patterns` — File Map adds no FastAPI route (the board is webhook→aiogram only; no webapp/API endpoint).
- `redis-patterns` — no new Redis structure; the only Redis use is `TopicService`'s existing thread cache (MED0).
- `docker-patterns` / `docker-networking-images` — no Dockerfile/compose change (one new APScheduler job rides the existing engine).
- `python-performance` — no perf-sensitive path; per-action single-row fetches, sweep is a small indexed scan.
- `python-design-patterns` — no new abstraction/hierarchy beyond the established layered + Protocol pattern already covered by layered-architecture.
- `error-handling-patterns` — covered by `.claude/rules/error-handling.md` (in context); guard/sweep error handling reuses MED0 `TopicService` paths.
- `telegram-webapp` / `ios-telegram-style` / `mobile-form-ux` / `vanilla-js-*` / `webapp-*` / `js-performance` — no webapp/Mini-App surface in LAB1.

---

## Pinned decisions (open items the design left for Plan)

1. **Redis `topic:dueat:*` marker → DROP from the LAB1 flow.** LAB1 never calls `TopicService.arm_delete_timer`. The DB column `lab_sends.last_activity_at` drives the overdue query; the sweep is authoritative. `arm_delete_timer` remains a MED0 library capability (its own test) — leaving an unused public method is not LAB1 dead code; LAB1 simply does not wire it. No accelerator marker, no dead writes.
2. **Sweep cadence = `CronTrigger(minute="*/15", timezone=TASHKENT)`** — mirrors `owner-chat-sweep`. 24 h-idle topics die within ≤ 15 min of becoming due. Plus a **startup pass** (one call in lifespan after `emit_startup`) for topics that came due while the bot was down.
3. **LAB1 "deletable" predicate** — a personal topic (`topic_thread_id IS NOT NULL`), not no-show (`status <> 'no_show'`), idle `last_activity_at <= now - 24h`. LAB1 has no "round open / unanswered question" gate (that lands at LAB2/LAB3) → `is_deletable = True` for every overdue row. **Honest note:** in the normal LAB1 flow the 24 h trigger is mostly dormant (only *abandoned* opened topics); machinery is proven by an integration test against a seeded idle snapshot + the immediate no-show delete (live). Owner's live 24 h test becomes meaningful at LAB2.
4. **Sweep idempotency / DB writeback** — add an optional `on_deleted` async callback to the generic `TopicService.sweep` (libs, backwards-compatible, default `None`). After each successful Telegram delete + Redis-cache clear, the lab job's callback NULLs `lab_sends.topic_thread_id` and appends a `topic_deleted` event, so the next sweep cannot re-find it. This is the proper write-port for ALL surfaces (doctor will need it too) — a general hook, not LAB1 bloat.
5. **Lab binding = `.env`** — a nested `LabBindingConfig` (env prefix `LAB__`) holds `lab_id`/`name`/`group_id`/`board_topic_id`/`operator_telegram_id`/`panel`. A `LabRegistryProvider` (APP scope) assembles `dict[int, LabConfig]` from it at startup (empty/zero in `.env.test` → registry empty → lab router matches no chats). Tests inject a populated registry via a Settings override. No migration; `LabConfig` shape shipped in MED0.
6. **Migration namespace** — register `"lab"` in `db/migrate.py::MIGRATION_NAMESPACES`; tables live in the `call_bot` schema (`call_bot.lab_sends`, `call_bot.lab_events`) like `candidate_events`; tracking row `(namespace='lab', filename='001_init.sql')`. Fresh-DB count **19 → 20**; update every test asserting `== 19`.
7. **`📂 Топик` navigation** — `📂 Топик` stays a **callback** (must re-ensure/rebuild on every press). On press: `ensure_personal_topic` (create + post+pin passport + caption-mirror + `📋 Список` on first; rebuild-by-`file_id` if the DB has a thread but Telegram/Redis lost it), persist `topic_thread_id` + `topic_created`/`topic_restored` event, then post a **transient self-deleting** message into the board topic carrying a URL button `[📂 Открыть топик →]` → `https://t.me/c/{internal}/{thread_id}` (`internal = abs(group_id) - 10**12` for `-100…` ids). Robust to sweeps (always re-ensures); implementable with current Bot API (no server-side "navigate user").
8. **List toggle is stateless** — `[📋 Список]` (`act="lshow"`) edits the caption to append the program panel + swaps the label to `[📋 Скрыть]` (`act="lhide"`), which removes it. No persisted open/closed flag; the button's action encodes direction; the base caption is recomputed from the send row each time.
9. **Confirm flow writes nothing until commit** — `[✅ Пришла]`/`[❌ Не пришла]` only swap the keyboard row (`editMessageReplyMarkup`), no DB write. `[◀ Нет]` restores the action row. `[✅ Да, пришла]` writes `came`; `[❌ Да, не пришла]` writes `no_show` + deletes the topic immediately.
10. **Mock parity already shipped (MED0).** The mock server already routes `createForumTopic`/`deleteForumTopic`/`hideGeneralForumTopic`/`editForumTopic`/`pinChatMessage`/`editMessageCaption`/`editMessageReplyMarkup`/`sendPhoto`, and `MockTelegramBot`/`UpdateBuilder` already accept `chat_type="supergroup"` + `chat_id` + `message_thread_id`. LAB1 adds a **mock-feature test** exercising the lab board flow and runs `/mock-sync` as the gate — no new mock methods needed.
11. **`ContentFilterMiddleware` is DM-only** — it is global on `dp.message.outer_middleware` and would `_block` lab-group messages (state `None`). Fix: early-return for non-private chats so the lab group's `TopicGroupGuard` owns group text. Libs change + unit test.
12. **Operator attribution** — `lab_events.created_by` stores the operator's `telegram_id` (read from `callback.from_user.id` in the handler). The central `button_pressed`/`message_received` capture already binds `user_id` (via `LoggingContextMiddleware`). The lab group does not run `ManagerAccessMiddleware`, so the `manager` pseudonym is not bound — acceptable for LAB1 (external partner; `telegram_id` + `created_by` suffice); recorded so post-work review does not flag it as a silent regression.

---

## Spec re-review — "what outcome did we miss?"

Walking design §3 / §8 against the build, the additional outcomes now covered as tasks/tests:
- **Topic open while topic still alive** (no rebuild) → just post the transient jump-link, do NOT re-post the passport (idempotent; Task 12/13).
- **Two operators race `📂 Топик`** → `TopicService` Redis `SET NX` lock serializes create; one user's double-click absorbed by `ThrottleMiddleware` (existing). Test asserts a single `topic_created`.
- **`📂 Топик` on a no-show card** → only present if a topic existed pre-arrival; tapping rebuilds history (Task 13). A no-show with NO prior topic shows no `📂` (state-3 keyboard branch).
- **File dropped in a personal topic before arrival** → reply «🔴 Девушка ещё не пришла» (Task 13 message handler in non-board topic). LAB1 has no slotting.
- **Board caption + panel > 1024** → surrogate+donor (29) is the largest; test asserts ≤ 1024; if a future panel grows, switch `📋` to a separate message (documented, not built).
- **Non-operator presses / types in the group** → `TopicGroupGuard` toast/delete (MED0; wired in Task 14, E2E in Task 19).
- **Stale board card after a sweep** (topic gone, card still shows `📂`) → `📂` is a callback that rebuilds, so no dead button (decision §7).
- **Three program variants** seedable (surrogate / surrogate+donor / donor) → correct card + panel counts (Task 9 test).
- **Trainee surface no longer admits a `laboratory` row** (security) → Task 2.
- **Sweep re-run idempotency** → `on_deleted` writeback (decision §4; Task 4 + Task 16 test).

No missed outcome remains for LAB1's scope. File-recognition edge cases (real/blurry/foreign/stale/duplicate forms) are explicitly the **LAB2** acceptance.

---

## File structure

| Path | Responsibility |
|---|---|
| `db/migrate.py` | **MODIFY** — register `"lab"` namespace |
| `db/migrations/lab/001_init.sql` | **CREATE** — `lab_sends` + `lab_events` + indexes |
| `call_bot/features/trainee/__init__.py` | **MODIFY** — `allowed_roles={TRAINEE}` (security) |
| `libs/middleware/dialog/content_filter.py` | **MODIFY** — DM-only early-return |
| `libs/services/topic_service.py` | **MODIFY** — `sweep(on_deleted=…)` write-port + `forget_thread` |
| `libs/common/date_format.py` | **CREATE** — bilingual `format_day_month` (extracted from potential, used by 2+ projects) |
| `potential/features/potential_pipeline/render/weekday.py` | **MODIFY** — re-export from `libs.common.date_format` (no churn) |
| `lab/__init__.py`, `lab/features/__init__.py`, `lab/features/board/__init__.py` | **CREATE** — package + `auto_discover` + `setup()` |
| `lab/config.py` | **CREATE** — `LabBindingConfig`, `build_lab_registry(settings)` |
| `lab/models/enums.py`, `lab/models/send.py` | **CREATE** — program/status/event enums, `LabSend` model |
| `lab/repositories/lab_repo.py` | **CREATE** — `lab_sends`/`lab_events` CRUD, overdue query, `mark_topic_swept` |
| `lab/services/send_service.py` | **CREATE** — `create_send`, `mark_came`, `mark_no_show` |
| `lab/services/board_service.py` | **CREATE** — post/edit board card, open/rebuild topic, jump-link |
| `lab/services/topic_sweep_source.py` | **CREATE** — `LabOverdueTopicSource` (asyncpg adapter) |
| `lab/features/board/panels.py` | **CREATE** — per-program panel item tuples (sourced from `program-panels.md`) |
| `lab/features/board/templates.py` | **CREATE** — bilingual `_t(ru, uz)` board strings |
| `lab/features/board/render.py` | **CREATE** — caption + keyboard per state + panel block |
| `lab/features/board/callbacks.py` | **CREATE** — `LabCardCb(CallbackData, prefix="labc")` |
| `lab/features/board/handlers.py` | **CREATE** — board callbacks + non-board topic message handler |
| `lab/features/board/filters.py` | **CREATE** — `LabGroupFilter` (chat.id ∈ registry groups) |
| `lab/providers/lab.py` | **CREATE** — Dishka providers (registry, repo, services, TopicService wiring) |
| `main.py` | **MODIFY** — lab providers in container; discover+include lab routers; startup sweep pass |
| `scheduled_jobs.py` | **MODIFY** — `lab-topic-sweep` `ScheduledJob` + `_run_lab_topic_sweep_once` |
| `tests/lab/**` | **CREATE** — unit/handler/E2E mirrors |
| `tests/mock_server/tests/test_lab_board_feature.py` | **CREATE** — mock-feature test |
| `docs/lab/general-board.md` + `docs/lab/system/general-board.md` | **CREATE** — spec pair (FINAL task) |
| `docs/lab/system/logging-events.md` + events-catalog | **CREATE** — event registry |

---

## Task 1: `lab` migration namespace + `lab_sends`/`lab_events` schema

**Files:**
- Modify: `db/migrate.py:21-24` (`MIGRATION_NAMESPACES`)
- Create: `db/migrations/lab/001_init.sql`
- Modify: `tests/libs/test_migrate_fresh_db.py:79` (count 19→20 + table existence)
- Test: `tests/lab/repositories/test_migration_lab_001.py`

**Interfaces:**
- Produces: tables `call_bot.lab_sends`, `call_bot.lab_events`; tracking row `('lab','001_init.sql')`.

- [ ] **Step 1: Write the failing migration regression test.** Append to `tests/libs/test_migrate_fresh_db.py::test_fresh_db_migrations_complete`: change `assert applied == 19` → `assert applied == 20  # 17 call_bot + 2 potential + 1 lab`, and add `"lab_sends", "lab_events"` to the table-existence loop. Create `tests/lab/repositories/test_migration_lab_001.py`:

```python
import asyncpg
import pytest

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def test_lab_tables_present(db_pool: asyncpg.Pool) -> None:
    for table in ("lab_sends", "lab_events"):
        exists = await db_pool.fetchval(
            "SELECT EXISTS(SELECT 1 FROM information_schema.tables "
            "WHERE table_schema='call_bot' AND table_name=$1)", table,
        )
        assert exists is True, f"call_bot.{table} missing"


async def test_lab_sweep_index_present(db_pool: asyncpg.Pool) -> None:
    exists = await db_pool.fetchval(
        "SELECT EXISTS(SELECT 1 FROM pg_indexes WHERE schemaname='call_bot' "
        "AND indexname='idx_lab_sends_sweep')"
    )
    assert exists is True
```

(Use the repo's existing pool fixture name — confirm via `tests/lab/conftest.py`, mirroring `tests/call_bot/repositories/conftest.py`'s `db_pool`/`cleanup_pg`.)

- [ ] **Step 2: Run tests to verify they fail.** Run: `pytest tests/libs/test_migrate_fresh_db.py tests/lab/repositories/test_migration_lab_001.py -v`. Expected: FAIL (count 19; `lab` dir missing).

- [ ] **Step 3: Register the namespace + write the migration.** In `db/migrate.py`:

```python
MIGRATION_NAMESPACES: dict[str, Path] = {
    "call_bot": _ROOT / "call_bot",
    "potential": _ROOT / "potential",
    "lab": _ROOT / "lab",
}
```

Create `db/migrations/lab/001_init.sql`:

```sql
CREATE TABLE IF NOT EXISTS call_bot.lab_sends (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lab_id            bigint      NOT NULL,
    program           text        NOT NULL,
    passport_file_id  text        NOT NULL,
    status            text        NOT NULL DEFAULT 'announced',
    board_message_id  bigint,
    topic_thread_id   bigint,
    snapshot          jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at        timestamptz NOT NULL DEFAULT now(),
    last_activity_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_lab_sends_lab   ON call_bot.lab_sends (lab_id);
CREATE INDEX IF NOT EXISTS idx_lab_sends_status ON call_bot.lab_sends (status);
-- sweep: equality (status) first, range (last_activity_at) last
CREATE INDEX IF NOT EXISTS idx_lab_sends_sweep
    ON call_bot.lab_sends (status, last_activity_at)
    WHERE topic_thread_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS call_bot.lab_events (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    send_id     bigint      NOT NULL REFERENCES call_bot.lab_sends(id) ON DELETE CASCADE,
    event_type  text        NOT NULL,
    payload     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    created_by  bigint
);
CREATE INDEX IF NOT EXISTS idx_lab_events_send ON call_bot.lab_events (send_id, created_at);
CREATE INDEX IF NOT EXISTS idx_lab_events_type ON call_bot.lab_events (event_type);
```

- [ ] **Step 4: Grep for every other `== 19` migration assertion and update.** Run: `grep -rn "== 19\|applied == 19\|19  #" tests/ db/`. Update any additional count assertion (e.g. `tests/libs/test_migrate.py`, the `test_migration_017` doc claim) to 20. Update the laboratory-role doc note only at the spec-sync FINAL task.

- [ ] **Step 5: Run tests to verify they pass.** Run: `pytest tests/libs/test_migrate_fresh_db.py tests/lab/repositories/test_migration_lab_001.py tests/libs/test_migrate.py -v`. Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add db/migrate.py db/migrations/lab/001_init.sql tests/libs/test_migrate_fresh_db.py tests/libs/test_migrate.py tests/lab/
git commit -m "feat(lab): migration namespace + lab_sends/lab_events schema (LAB1)"
```

---

## Task 2: Trainee-surface leak fix (security)

**Files:**
- Modify: `call_bot/features/trainee/__init__.py:42-46`
- Test: `tests/call_bot/features/trainee/test_trainee_access_roles.py`

**Interfaces:**
- Consumes: `ManagerRole.LABORATORY`, `ManagerRole.TRAINEE` from `libs.models.enums`.

- [ ] **Step 1: Write the failing test.**

```python
from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from call_bot.features.trainee import setup


def test_trainee_router_restricts_to_trainee_role() -> None:
    router = setup()
    mws = router.message.outer_middleware
    access = next(m for m in mws if isinstance(m, ManagerAccessMiddleware))
    # the laboratory operator must NOT be admitted to the dialing surface
    from libs.models.enums import ManagerRole
    assert access._allowed_roles == frozenset({ManagerRole.TRAINEE})
```

(Confirm the attribute name `_allowed_roles` against `ManagerAccessMiddleware.__init__`; adjust if it stores differently. Prefer a behavioural assertion if the field is private — e.g. construct a `laboratory` Manager and assert the middleware denies. Mirror `tests/potential/.../test_*access*` if one exists.)

- [ ] **Step 2: Run test → FAIL** (today no `allowed_roles` ⇒ all roles admitted). Run: `pytest tests/call_bot/features/trainee/test_trainee_access_roles.py -v`.

- [ ] **Step 3: Apply the one-line fix.** In `call_bot/features/trainee/__init__.py` add the import `from libs.models.enums import ManagerRole` and:

```python
    access_mw = ManagerAccessMiddleware(
        no_access_text=ManagerAccessTemplates.no_access,
        deactivated_text=ManagerAccessTemplates.deactivated,
        allowed_roles=frozenset({ManagerRole.TRAINEE}),
        data_key="trainee",
    )
```

- [ ] **Step 4: Run test → PASS.** Run: `pytest tests/call_bot/features/trainee/ -v`. Verify no existing trainee handler test broke (trainees still admitted).

- [ ] **Step 5: Commit.**

```bash
git add call_bot/features/trainee/__init__.py tests/call_bot/features/trainee/test_trainee_access_roles.py
git commit -m "fix(trainee): restrict dialing surface to TRAINEE role (lab operator leak, MED0 #1)"
```

---

## Task 3: `ContentFilterMiddleware` is DM-only

**Files:**
- Modify: `libs/middleware/dialog/content_filter.py:83-84`
- Test: `tests/libs/middleware/test_content_filter_dm_only.py`

**Interfaces:**
- Produces: a content filter that passes through any non-private chat untouched (so the lab group's guard owns group text).

- [ ] **Step 1: Write the failing test.**

```python
from unittest.mock import AsyncMock, MagicMock
from aiogram.types import Message
from libs.middleware.dialog.content_filter import ContentFilterMiddleware
from libs.templates.content_filter import ContentFilterTemplates


async def test_group_message_passes_through_untouched() -> None:
    mw = ContentFilterMiddleware(default_msg=ContentFilterTemplates.use_menu_buttons)
    handler = AsyncMock(return_value="handled")
    event = MagicMock(spec=Message)
    event.content_type = "text"
    event.text = "hello"
    event.caption = None
    event.chat = MagicMock(type="supergroup")
    result = await mw(handler, event, {"state": AsyncMock()})
    handler.assert_awaited_once()          # NOT blocked
    assert result == "handled"
```

(Match `ContentFilterMiddleware.__init__`'s real signature — check the constructor in `main.py::create_dp`.)

- [ ] **Step 2: Run test → FAIL** (group text with state=None is blocked, handler not called). Run: `pytest tests/libs/middleware/test_content_filter_dm_only.py -v`.

- [ ] **Step 3: Add the DM-only guard.** In `content_filter.py::__call__`, right after the `isinstance(event, Message)` check:

```python
        if not isinstance(event, Message):
            return await handler(event, data)

        # The content filter is a DM/FSM-flow concept. Group surfaces (the lab
        # board) own their own guard (TopicGroupGuard); never block their text.
        if event.chat.type != "private":
            return await handler(event, data)
```

- [ ] **Step 4: Run test → PASS** + full filter suite. Run: `pytest tests/libs/middleware/ -v`. Expected: PASS (private-chat behaviour unchanged).

- [ ] **Step 5: Commit.**

```bash
git add libs/middleware/dialog/content_filter.py tests/libs/middleware/test_content_filter_dm_only.py
git commit -m "fix(content-filter): pass through non-private chats (lab group surface)"
```

---

## Task 4: `TopicService.sweep` write-port (`on_deleted`) + `forget_thread`

**Files:**
- Modify: `libs/services/topic_service.py` (`sweep`, add `forget_thread`)
- Test: `tests/libs/services/test_topic_service.py` (extend)

**Interfaces:**
- Produces: `TopicService.sweep(source, *, now, on_deleted: Callable[[OverdueTopic], Awaitable[None]] | None = None) -> int` — invokes `on_deleted(item)` after each successful delete + cache-clear; `TopicService.forget_thread(*, group_id, key) -> None` clears the Redis thread cache.

- [ ] **Step 1: Write the failing test.** Add to `tests/libs/services/test_topic_service.py`:

```python
async def test_sweep_invokes_on_deleted_per_deletion(bot_mock, fake_redis) -> None:
    svc = TopicService(bot_mock, fake_redis)
    source = _FakeSource([OverdueTopic(group_id=-100, thread_id=7, key="send:1", is_deletable=True)])
    seen: list[str] = []
    async def cb(item: OverdueTopic) -> None:
        seen.append(item.key)
    n = await svc.sweep(source, now=_DT, on_deleted=cb)
    assert n == 1
    assert seen == ["send:1"]


async def test_sweep_no_callback_when_not_deletable(bot_mock, fake_redis) -> None:
    svc = TopicService(bot_mock, fake_redis)
    source = _FakeSource([OverdueTopic(-100, 7, "send:1", is_deletable=False)])
    seen: list[str] = []
    await svc.sweep(source, now=_DT, on_deleted=lambda i: seen.append(i.key))  # type: ignore[arg-type,func-returns-value]
    assert seen == []
```

(Reuse the module's existing `_FakeSource`, `bot_mock`, `fake_redis`, `_DT` fixtures.)

- [ ] **Step 2: Run test → FAIL** (`sweep` has no `on_deleted` param). Run: `pytest tests/libs/services/test_topic_service.py -k sweep -v`.

- [ ] **Step 3: Implement.** Update `sweep` (keep MED0 behaviour when `on_deleted=None`):

```python
    async def sweep(
        self,
        source: OverdueTopicSource,
        *,
        now: datetime,
        on_deleted: Callable[[OverdueTopic], Awaitable[None]] | None = None,
    ) -> int:
        deleted = 0
        for item in await source.overdue(now):
            if not item.is_deletable:
                continue
            ok = await self.delete_topic(group_id=item.group_id, thread_id=item.thread_id)
            if ok:
                await self.forget_thread(group_id=item.group_id, key=item.key)
                if on_deleted is not None:
                    await on_deleted(item)
                deleted += 1
        logger.info("topic_sweep_run", deleted=deleted, now=now.isoformat())
        return deleted

    async def forget_thread(self, *, group_id: int, key: str) -> None:
        await self._redis.delete(self._thread_key(group_id, key))
```

Add `from collections.abc import Awaitable, Callable` to imports.

- [ ] **Step 4: Run test → PASS** + the full MED0 topic-service suite (`-k topic_service`). Expected: PASS (callback default `None` keeps MED0 green).

- [ ] **Step 5: Commit.**

```bash
git add libs/services/topic_service.py tests/libs/services/test_topic_service.py
git commit -m "feat(libs/topics): sweep on_deleted write-port + forget_thread (LAB1 sweep writeback)"
```

---

## Task 5: Extract `format_day_month` to `libs/` (DRY — used by potential + lab)

**Files:**
- Create: `libs/common/date_format.py`
- Modify: `potential/features/potential_pipeline/render/weekday.py` (re-export)
- Test: `tests/libs/common/test_date_format.py`

**Interfaces:**
- Produces: `format_day_month(d: date, *, today: date | None = None) -> str` (RU `12 июня` / UZ `12 iyun`, year suffix when `d.year != today.year`); bilingual `_MONTH_RU`/`_MONTH_UZ` tuples.

- [ ] **Step 1: Write the failing test.**

```python
from datetime import date
from libs.common.date_format import format_day_month
from libs.i18n import _lang_var


def test_format_day_month_ru_uz() -> None:
    _lang_var.set("ru"); assert format_day_month(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 июня"
    _lang_var.set("uz"); assert format_day_month(date(2026, 6, 12), today=date(2026, 6, 1)) == "12 iyun"


def test_format_day_month_other_year_adds_year() -> None:
    _lang_var.set("ru")
    assert format_day_month(date(2025, 6, 12), today=date(2026, 6, 1)) == "12 июня 2025"
```

- [ ] **Step 2: Run test → FAIL** (module missing). Run: `pytest tests/libs/common/test_date_format.py -v`.

- [ ] **Step 3: Move the maps + `format_day_month`/`format_day_month_short` into `libs/common/date_format.py`** (copy `_MONTH_RU`/`_MONTH_UZ`/`_MONTH_SHORT_*` + the two functions from `weekday.py`; depend on `libs.common.timezone.business_today` + `libs.i18n._lang_var`). Then in `weekday.py` replace the moved definitions with re-exports:

```python
from libs.common.date_format import (  # re-export (back-compat for potential)
    _MONTH_RU, _MONTH_UZ, format_day_month, format_day_month_short,
)
```

- [ ] **Step 4: Run tests → PASS** + the potential render suite. Run: `pytest tests/libs/common/test_date_format.py tests/potential/features/potential_pipeline/render/ -v`. Expected: PASS (no behaviour change for potential).

- [ ] **Step 5: Commit.**

```bash
git add libs/common/date_format.py potential/features/potential_pipeline/render/weekday.py tests/libs/common/test_date_format.py
git commit -m "refactor(libs): extract format_day_month to libs/common (shared by potential + lab)"
```

---

## Task 6: Lab models — enums + `LabSend`

**Files:**
- Create: `lab/__init__.py` (empty), `lab/models/__init__.py`, `lab/models/enums.py`, `lab/models/send.py`
- Test: `tests/lab/models/test_send.py`

**Interfaces:**
- Produces:
  - `LabProgram(StrEnum)`: `SURROGATE="surrogate"`, `SURROGATE_DONOR="surrogate_donor"`, `DONOR="donor"`.
  - `LabSendStatus(StrEnum)`: `ANNOUNCED="announced"`, `ARRIVED="arrived"`, `NO_SHOW="no_show"`.
  - `LabEventType(StrEnum)`: `ANNOUNCED`, `CAME`, `NO_SHOW`, `TOPIC_CREATED`, `TOPIC_DELETED`, `TOPIC_RESTORED` (snake_case values).
  - `LabSend(BaseModel)`: `id:int, lab_id:int, program:LabProgram, passport_file_id:str, status:LabSendStatus, board_message_id:int|None, topic_thread_id:int|None, snapshot:dict, created_at:datetime, last_activity_at:datetime`; `model_validate(dict(row))` round-trips an asyncpg Record.

- [ ] **Step 1: Write the failing test.**

```python
from lab.models.enums import LabProgram, LabSendStatus, LabEventType
from lab.models.send import LabSend


def test_enums_values() -> None:
    assert LabProgram.SURROGATE_DONOR == "surrogate_donor"
    assert LabSendStatus.NO_SHOW == "no_show"
    assert set(LabEventType) >= {LabEventType.CAME, LabEventType.TOPIC_RESTORED}


def test_lab_send_round_trips_record_like_dict() -> None:
    row = {"id": 1, "lab_id": 99, "program": "donor", "passport_file_id": "f1",
           "status": "announced", "board_message_id": None, "topic_thread_id": None,
           "snapshot": {}, "created_at": __import__("datetime").datetime.now(__import__("datetime").UTC),
           "last_activity_at": __import__("datetime").datetime.now(__import__("datetime").UTC)}
    send = LabSend.model_validate(row)
    assert send.program is LabProgram.DONOR and send.status is LabSendStatus.ANNOUNCED
```

- [ ] **Step 2: Run test → FAIL** (modules missing). Run: `pytest tests/lab/models/test_send.py -v`.

- [ ] **Step 3: Implement** the enums (PEP 695 `StrEnum`) and the frozen-config-free Pydantic `LabSend` (mirror `Contact.model_validate(dict(row))` from `database.md`).

- [ ] **Step 4: Run test → PASS.** Run: `pytest tests/lab/models/ -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/__init__.py lab/models/ tests/lab/models/
git commit -m "feat(lab): program/status/event enums + LabSend model (LAB1)"
```

---

## Task 7: Lab repository — `lab_sends`/`lab_events` CRUD + overdue + writeback

**Files:**
- Create: `lab/repositories/__init__.py`, `lab/repositories/lab_repo.py`
- Create: `tests/lab/conftest.py` (mirror `tests/call_bot/repositories/conftest.py`: `db_pool`, `cleanup_pg` FK-ordered DELETE of `lab_events` then `lab_sends`)
- Test: `tests/lab/repositories/test_lab_repo.py`

**Interfaces:**
- Produces `LabRepository` (`__slots__`, `Pool` injected) with:
  - `create_send(*, lab_id, program, passport_file_id) -> int` — INSERT `lab_sends` (status announced) + `announced` event in ONE transaction; RETURNING id.
  - `set_board_message_id(send_id, message_id) -> None`.
  - `get(send_id) -> LabSend | None`.
  - `record_event(*, send_id, event_type, created_by, payload=None) -> None`.
  - `mark_came(send_id, *, created_by) -> None` — UPDATE status='arrived', `last_activity_at=now()` + `came` event (one tx).
  - `mark_no_show(send_id, *, created_by) -> None` — UPDATE status='no_show', `last_activity_at=now()` + `no_show` event (one tx).
  - `set_topic_thread(send_id, thread_id, *, restored: bool, created_by) -> None` — UPDATE topic_thread_id + bump last_activity + `topic_created`|`topic_restored` event.
  - `touch_activity(send_id) -> None` — `last_activity_at=now()`.
  - `passport_files(send_id) -> list[FileRef]` — `[FileRef(file_id, "photo", caption)]` for rebuild (LAB1: just the passport).
  - `overdue_topics(cutoff: datetime) -> list[OverdueTopicRow]` — rows where `topic_thread_id IS NOT NULL AND status<>'no_show' AND last_activity_at <= cutoff` (returns `id, lab_id, topic_thread_id`).
  - `mark_topic_swept(send_id) -> None` — UPDATE topic_thread_id=NULL + `topic_deleted` event (one tx) — the sweep write-port target.

- [ ] **Step 1: Write the failing repo test** (real PG). Cover: `create_send` writes a row + `announced` event; `mark_came` flips status + writes `came`; `mark_no_show` flips + writes `no_show`; `set_topic_thread(restored=False)` writes `topic_created`; `overdue_topics` returns only `topic_thread_id IS NOT NULL`, non-no-show, idle rows; `mark_topic_swept` NULLs the thread + writes `topic_deleted` and a re-query of `overdue_topics` returns empty (idempotency).

```python
import pytest
from datetime import timedelta
from libs.common.timezone import now_tashkent
from lab.repositories.lab_repo import LabRepository
from lab.models.enums import LabSendStatus

pytestmark = pytest.mark.xdist_group("call_bot_db")


async def test_create_send_writes_announced_event(db_pool) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="surrogate", passport_file_id="p1")
    send = await repo.get(sid)
    assert send.status is LabSendStatus.ANNOUNCED
    types = [r["event_type"] for r in await db_pool.fetch(
        "SELECT event_type FROM call_bot.lab_events WHERE send_id=$1", sid)]
    assert types == ["announced"]


async def test_overdue_and_sweep_writeback_idempotent(db_pool) -> None:
    repo = LabRepository(db_pool)
    sid = await repo.create_send(lab_id=7, program="donor", passport_file_id="p1")
    await repo.mark_came(sid, created_by=111)
    await repo.set_topic_thread(sid, 55, restored=False, created_by=111)
    # force idle
    await db_pool.execute(
        "UPDATE call_bot.lab_sends SET last_activity_at=$2 WHERE id=$1",
        sid, now_tashkent() - timedelta(hours=25))
    cutoff = now_tashkent() - timedelta(hours=24)
    overdue = await repo.overdue_topics(cutoff)
    assert [r.id for r in overdue] == [sid]
    await repo.mark_topic_swept(sid)
    assert await repo.overdue_topics(cutoff) == []
    assert (await repo.get(sid)).topic_thread_id is None
```

- [ ] **Step 2: Run test → FAIL.** Run: `pytest tests/lab/repositories/test_lab_repo.py -v`.

- [ ] **Step 3: Implement `LabRepository`** with asyncpg `$1` params, transactions for multi-statement writes (INSERT row + event), `LabSend.model_validate(dict(row))`. Define a small `@dataclass(frozen=True, slots=True) OverdueTopicRow(id:int, lab_id:int, topic_thread_id:int)`. Import `FileRef` from `libs.services.topic_service`.

- [ ] **Step 4: Run test → PASS.** Run: `pytest tests/lab/repositories/ -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/repositories/ tests/lab/conftest.py tests/lab/repositories/
git commit -m "feat(lab): LabRepository — sends/events CRUD, overdue query, sweep writeback"
```

---

## Task 8: Board templates (bilingual) + UZ test

**Files:**
- Create: `lab/features/board/__init__.py` (placeholder — `setup` added in Task 14), `lab/features/board/templates.py`
- Test: `tests/lab/features/board/test_templates.py`

**Interfaces:**
- Produces `BoardTemplates` (`@dataclass(frozen=True, slots=True)`, `@staticmethod`s returning `_t(ru, uz)`): button labels (`list_show`, `list_hide`, `came`, `not_came`, `confirm_came`, `confirm_not_came`, `back_no`, `topic`, `open_topic`), caption fragments (`waiting()`, `arrived_waiting_results()`, `not_came()`), `not_arrived_yet()` (🔴 reply when a file is dropped pre-arrival), `board_header()`, and a `card_line(program_emoji, date_str, tail)` formatter. UZ strings VERBATIM (authored at spec-sync from this file's `_t` pairs).

- [ ] **Step 1: Write the failing UZ-branch test** (mandatory per `templates.md`):

```python
from libs.i18n import _lang_var
from lab.features.board.templates import BoardTemplates


def test_button_labels_uz_branch() -> None:
    _lang_var.set("uz")
    assert BoardTemplates.came() == "✅ Keldi"          # adjust to the real UZ string
    assert BoardTemplates.confirm_came() == "✅ Ha, keldi"
    _lang_var.set("ru")
    assert BoardTemplates.came() == "✅ Пришла"
```

- [ ] **Step 2: Run test → FAIL.** Run: `pytest tests/lab/features/board/test_templates.py -v`.

- [ ] **Step 3: Implement `BoardTemplates`.** RU canonical from design §3.1 (`📋 Список`/`📋 Скрыть`, `✅ Пришла`/`❌ Не пришла`/`✅ Да, пришла`/`❌ Да, не пришла`/`◀ Нет`/`📂 Топик`/`📂 Открыть топик →`, `⏳ Ждём`, `✅ Пришла · ⏳ ждём результаты`, `❌ Не пришла`, `🔴 Девушка ещё не пришла`, board header). Provide UZ for each via `_t`. Strings are the single source the spec "All strings" table is built from at the FINAL task.

- [ ] **Step 4: Run test → PASS.** Run: `pytest tests/lab/features/board/test_templates.py -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/features/board/__init__.py lab/features/board/templates.py tests/lab/features/board/test_templates.py
git commit -m "feat(lab): bilingual board templates + UZ test (LAB1)"
```

---

## Task 9: Panels + render (caption + keyboard per state + panel block)

**Files:**
- Create: `lab/features/board/panels.py`, `lab/features/board/callbacks.py`, `lab/features/board/render.py`
- Test: `tests/lab/features/board/test_render.py`

**Interfaces:**
- `lab/features/board/panels.py` — `PANELS: dict[LabProgram, tuple[str, ...]]` transcribed from `docs/potential/system/normalizer/program-panels.md` (surrogate ≈ 28, surrogate_donor ≈ 29, donor ≈ 10 items), rendered as a plain checklist (no marks in LAB1). `panel_block(program) -> str`.
- `lab/features/board/callbacks.py` — `class LabCardCb(CallbackData, prefix="labc"): act: str; sid: int` (acts: `lshow`/`lhide`/`arr`/`nsh`/`arr_ok`/`nsh_ok`/`cxl`/`topic`).
- `lab/features/board/render.py`:
  - `program_emoji(program) -> str` (LAB1: `🤰` for all; placeholder for future).
  - `base_caption(send: LabSend) -> str` — state 1 `🤰 · 📅 <date> · ⏳ Ждём`; state 2 `🤰 · ✅ Пришла · <date> · ⏳ ждём результаты`; state 3 `🤰 · ❌ Не пришла · <date>`. `<date>` via `libs.common.date_format.format_day_month(send.created_at.date())`.
  - `caption(send, *, show_panel: bool) -> str` — base + (panel block when `show_panel`).
  - `keyboard(send, *, show_panel, confirm: Literal["none","came","no_show"]="none", topic_alive: bool=False) -> InlineKeyboardMarkup` — all `styled_button(style="primary")`. State 1: `[📋][✅ Пришла][❌ Не пришла]`; confirm rows per design §3.1; state 2: `[📋][📂 Топик]`; state 3: `[📂 Топик]` only if a topic existed.
  - `force_uz()` context helper — sets `_lang_var.set("uz")` (lab surface is hard-UZ); every render entrypoint calls it.

- [ ] **Step 1: Write the failing render tests.**

```python
from lab.features.board.render import base_caption, caption, keyboard
from lab.features.board.panels import PANELS
from lab.models.enums import LabProgram


def test_panel_counts() -> None:
    assert len(PANELS[LabProgram.SURROGATE]) == 28
    assert len(PANELS[LabProgram.SURROGATE_DONOR]) == 29
    assert len(PANELS[LabProgram.DONOR]) == 10


def test_caption_with_largest_panel_fits_1024(make_lab_send) -> None:
    send = make_lab_send(program=LabProgram.SURROGATE_DONOR, status="arrived")
    assert len(caption(send, show_panel=True)) <= 1024


def test_state1_keyboard_has_three_blue_buttons(make_lab_send) -> None:
    send = make_lab_send(program=LabProgram.DONOR, status="announced")
    kb = keyboard(send, show_panel=False)
    flat = [b for row in kb.inline_keyboard for b in row]
    assert len(flat) == 3
    assert all(b.style == "primary" for b in flat if b.callback_data)


def test_confirm_came_row(make_lab_send) -> None:
    send = make_lab_send(status="announced")
    kb = keyboard(send, show_panel=False, confirm="came")
    texts = [b.text for row in kb.inline_keyboard for b in row]
    assert any("Да" in t or "Ha" in t for t in texts)  # ✅ Да, пришла / ◀ Нет
```

Add a `make_lab_send` factory fixture to `tests/lab/conftest.py`.

- [ ] **Step 2: Run tests → FAIL.** Run: `pytest tests/lab/features/board/test_render.py -v`.

- [ ] **Step 3: Implement `panels.py` (transcribe item lists from `program-panels.md`), `callbacks.py`, `render.py`.** If transcription nudges a count off 28/29/10, reconcile the design note at spec-sync; assert the largest caption ≤ 1024 (if it ever exceeds, render the panel as a separate message — out of LAB1 scope, document only).

- [ ] **Step 4: Run tests → PASS.** Run: `pytest tests/lab/features/board/test_render.py -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/features/board/panels.py lab/features/board/callbacks.py lab/features/board/render.py tests/lab/features/board/test_render.py tests/lab/conftest.py
git commit -m "feat(lab): board render — captions, keyboards, program panels (LAB1)"
```

---

## Task 10: `send_service` — `create_send`, `mark_came`, `mark_no_show`

**Files:**
- Create: `lab/services/__init__.py`, `lab/services/send_service.py`
- Test: `tests/lab/services/test_send_service.py`

**Interfaces:**
- `SendService` (`__slots__`; deps: `LabRepository`, `Bot`, `LabRegistry`) with:
  - `create_send(*, lab_id, program, passport_file_id) -> int` — repo.create_send → render state-1 card → `bot.send_photo(chat_id=cfg.group_id, message_thread_id=cfg.board_topic_id, photo=passport_file_id, caption=…, reply_markup=…, parse_mode=None)` → repo.set_board_message_id. Logs `lab_send_created` (`*_started`/`*_completed`, `send_id`, `flow_run_id`). Returns `send_id`.
  - `mark_came(send_id, *, operator_id) -> None` — repo.mark_came → edit board card to state 2 (`editMessageCaption` + `editMessageReplyMarkup`); if a topic exists, edit its header (`editForumTopic`) + the pinned passport caption (board↔topic sync). Logs `lab_came`.
  - `mark_no_show(send_id, *, operator_id) -> None` — repo.mark_no_show → edit board card to state 3 → if `topic_thread_id` set: `topic_service.delete_topic` + `repo.mark_topic_swept` (immediate). Logs `lab_no_show`.

Mock `LabRepository`, `Bot`, `TopicService` with `AsyncMock(spec=…)`; `LabRegistry` = a real `{lab_id: LabConfig(...)}`.

- [ ] **Step 1: Write failing unit tests.** Assert: `create_send` calls `send_photo` with the board group/topic + sets board_message_id; `mark_came` edits caption to the state-2 string + writes via repo; `mark_no_show` deletes the topic when present and not when absent; each logs `*_started`+`*_completed` (use `structlog.testing.capture_logs`).

- [ ] **Step 2: Run tests → FAIL.** Run: `pytest tests/lab/services/test_send_service.py -v`.

- [ ] **Step 3: Implement `SendService`.** Wrap renders with `force_uz()`. Bind `flow_run_id` (`structlog.contextvars.bound_contextvars(flow_run_id=…)` — a per-call uuid; for `create_send`, derive from `send_id` after insert or a uuid before). Use `logger.info("lab_send_created_started"/"…_completed", send_id=…)`.

- [ ] **Step 4: Run tests → PASS.** Run: `pytest tests/lab/services/test_send_service.py -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/services/__init__.py lab/services/send_service.py tests/lab/services/test_send_service.py
git commit -m "feat(lab): SendService — create_send + came/no_show transitions (LAB1)"
```

---

## Task 11: `board_service` — topic open / rebuild / jump-link + list toggle

**Files:**
- Create: `lab/services/board_service.py`
- Test: `tests/lab/services/test_board_service.py`

**Interfaces:**
- `BoardService` (`__slots__`; deps: `LabRepository`, `TopicService`, `Bot`, `LabRegistry`):
  - `open_topic(send_id, *, operator_id) -> int` — resolve `cfg`; `thread_id = topic_service.ensure_personal_topic(group_id=cfg.group_id, key=f"send:{send_id}", name=_title(send))`. If the send had NO live thread before (DB `topic_thread_id` was None) → first-create OR rebuild: post+pin passport (`send_photo` + `pin_chat_message`) with the board-mirrored caption + `[📋 Список]`, then `repo.set_topic_thread(send_id, thread_id, restored=<had a prior topic_created event>, created_by=operator_id)`. If the send already had this exact live `topic_thread_id` (cached) → no re-post; just `repo.touch_activity`. Returns `thread_id`.
  - `rebuild_if_missing(...)` is folded into `open_topic` via `topic_service.rebuild_from_files` when a created topic id differs from the DB's last known (i.e., Redis miss → new thread) — post the passport via `rebuild_from_files(files=repo.passport_files(send_id))`.
  - `jump_link(group_id, thread_id) -> str` — `f"https://t.me/c/{abs(group_id) - 10**12}/{thread_id}"`.
  - `toggle_list(send_id, *, show: bool) -> tuple[str, InlineKeyboardMarkup]` — recompute caption(show_panel=show) + keyboard with the swapped `📋` label.

(Determining first-create vs rebuild: query whether a `topic_created` event already exists for the send → if yes, this is `topic_restored`; else `topic_created`.)

- [ ] **Step 1: Write failing unit tests.** Mock `TopicService` (`ensure_personal_topic` returns a thread id; `rebuild_from_files`), `LabRepository`, `Bot`. Assert: first `open_topic` posts+pins passport and writes `topic_created`; a second call with the same cached thread does NOT re-post; after a simulated sweep (DB thread None, prior `topic_created` event exists) `open_topic` writes `topic_restored` and re-posts via `rebuild_from_files`; `jump_link(-1001234567890, 55)` is correct; `toggle_list` returns a caption containing a panel item when `show=True`.

- [ ] **Step 2: Run tests → FAIL.** Run: `pytest tests/lab/services/test_board_service.py -v`.

- [ ] **Step 3: Implement `BoardService`** (wrap renders in `force_uz()`).

- [ ] **Step 4: Run tests → PASS.** Run: `pytest tests/lab/services/test_board_service.py -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/services/board_service.py tests/lab/services/test_board_service.py
git commit -m "feat(lab): BoardService — topic open/rebuild, jump-link, list toggle (LAB1)"
```

---

## Task 12: `LabOverdueTopicSource` (asyncpg adapter)

**Files:**
- Create: `lab/services/topic_sweep_source.py`
- Test: `tests/lab/services/test_topic_sweep_source.py`

**Interfaces:**
- `LabOverdueTopicSource(repo: LabRepository, registry: LabRegistry)` implements `OverdueTopicSource`:
  - `async overdue(now) -> list[OverdueTopic]` — `rows = await repo.overdue_topics(now - timedelta(hours=24))`; for each map `lab_id → cfg.group_id` via registry (skip unknown labs), build `OverdueTopic(group_id=cfg.group_id, thread_id=row.topic_thread_id, key=f"send:{row.id}", is_deletable=True)`.
- `send_id_from_key(key: str) -> int` helper (`int(key.split(":")[1])`) — used by the sweep writeback.

- [ ] **Step 1: Write failing unit test.** Mock `repo.overdue_topics` → two rows (one lab in registry, one not). Assert only the registry-known lab yields an `OverdueTopic` with the right `group_id`, `key="send:<id>"`, `is_deletable=True`. Assert `send_id_from_key("send:42") == 42`.

- [ ] **Step 2: Run test → FAIL.** Run: `pytest tests/lab/services/test_topic_sweep_source.py -v`.

- [ ] **Step 3: Implement** (24 h cutoff via `now - timedelta(hours=24)`; the caller passes `now=now_tashkent()`).

- [ ] **Step 4: Run test → PASS.** Run: `pytest tests/lab/services/test_topic_sweep_source.py -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/services/topic_sweep_source.py tests/lab/services/test_topic_sweep_source.py
git commit -m "feat(lab): LabOverdueTopicSource asyncpg adapter for the sweep (LAB1)"
```

---

## Task 13: Board handlers (callbacks + pre-arrival file reply)

**Files:**
- Create: `lab/features/board/handlers.py`
- Test: `tests/lab/features/board/test_handlers.py` (MockTelegramBot, supergroup)

**Interfaces:**
- `register_all(router: Router, board: BoardService, send_svc: SendService) -> None` (or resolve via `@inject` + `FromDishka[...]`). Handlers (thin — parse → service → render), all keyed on `LabCardCb`:
  - `act="lshow"`/`"lhide"` → `board.toggle_list(sid, show=…)` → `edit_message_caption` + `edit_message_reply_markup`.
  - `act="arr"` → swap to the came-confirm row (`edit_message_reply_markup`, no DB write).
  - `act="nsh"` → swap to the no-show-confirm row.
  - `act="cxl"` → restore the action row (fetch send for state).
  - `act="arr_ok"` → `send_svc.mark_came(sid, operator_id=cb.from_user.id)`.
  - `act="nsh_ok"` → `send_svc.mark_no_show(sid, operator_id=cb.from_user.id)`.
  - `act="topic"` → `thread = board.open_topic(sid, operator_id=cb.from_user.id)` → post a transient self-deleting message into the board topic with a `[📂 Открыть топик →]` URL button (`board.jump_link(...)`) + `schedule_delete`.
  - A message handler `F.is_topic_message & ~F.chat... board topic` for a file dropped in a personal topic before arrival → reply `BoardTemplates.not_arrived_yet()` (🔴). LAB1 has no slotting; the board-topic text is handled by `TopicGroupGuard`.

Renders via `fire_and_forget_render()` where edit-only; `schedule_delete` for the transient jump message.

- [ ] **Step 1: Write failing handler-integration tests** with `MockTelegramBot(user_id=<operator>, chat_id=<group>, chat_type="supergroup", message_thread_id=<board>)` and a `MockHolder`+`TestProvider` wiring real `BoardService`/`SendService` over mocked repo/TopicService (or real services + `AsyncMock` repo). Cover: pressing `✅ Пришла` shows the confirm row (no DB write yet); `[◀ Нет]` restores; `[✅ Да, пришла]` calls `mark_came`; `📋 Список` reveals a panel item in the caption; `📂 Топик` posts a jump-link message. Use the `mock-telegram-server` skill for the API.

- [ ] **Step 2: Run tests → FAIL.** Run: `pytest tests/lab/features/board/test_handlers.py -v`.

- [ ] **Step 3: Implement `handlers.py`** (decorator order `@router.callback_query` → `@inject`; `assert isinstance(event, ...)` narrowing; `CallbackAnswerMiddleware(pre=True)` already auto-answers).

- [ ] **Step 4: Run tests → PASS.** Run: `pytest tests/lab/features/board/test_handlers.py -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/features/board/handlers.py tests/lab/features/board/test_handlers.py
git commit -m "feat(lab): board callback handlers — confirm flow, list toggle, topic open (LAB1)"
```

---

## Task 14: Lab config, providers, group filter, `setup()` + `auto_discover`

**Files:**
- Create: `lab/config.py`, `lab/features/board/filters.py`, `lab/providers/__init__.py`, `lab/providers/lab.py`, `lab/features/__init__.py`
- Modify: `lab/features/board/__init__.py` (`async def setup(container)`)
- Modify: `libs/config.py` (add `LabBindingConfig` + `lab: LabBindingConfig` field)
- Test: `tests/lab/test_config.py`, `tests/lab/providers/test_lab_providers.py`, `tests/lab/features/board/test_setup.py`

**Interfaces:**
- `libs/config.py`: `class LabBindingConfig(BaseModel)` (frozen) — `lab_id:int=0, name:str="", group_id:int=0, board_topic_id:int=0, operator_telegram_id:int=0, panel:str=""`; `Settings.lab: LabBindingConfig = LabBindingConfig()` (env prefix `LAB__`).
- `lab/config.py`: `type LabRegistry = dict[int, LabConfig]`; `build_lab_registry(settings: Settings) -> LabRegistry` — `{}` when `settings.lab.group_id == 0`, else one `LabConfig` row.
- `lab/providers/lab.py`: `LabProvider(Provider)` — APP: `LabRegistry` (from Settings), `LabRepository`, `TopicService` (already provided in libs? if not, provide `TopicService(bot, redis)`), `SendService`, `BoardService`, `LabOverdueTopicSource`. `get_all_providers() -> list[Provider]`.
- `lab/features/board/filters.py`: `LabGroupFilter(BaseFilter)` — passes iff `event.chat.id in {cfg.group_id for cfg in registry.values()}` (registry injected via `data["dishka_container"]`); empty registry → matches nothing.
- `lab/features/board/__init__.py`: `async def setup(container) -> Router` — resolve `LabRegistry`; build `Router(name="lab_board")`; attach `LabGroupFilter` (message+callback); for the single configured lab attach `TopicGroupGuard(is_allowed=_make_is_allowed(container, registry), board_topic_id=cfg.board_topic_id)` (outer message+callback); call `register_all`. `_make_is_allowed` closure: resolve `ManagerAuthChecker` from the container per call, `manager = await checker.get_by_telegram_id(user_id)`; map `chat_id → lab_id` via registry; return `manager is not None and lab_surface_allowed(manager, lab_id)`.
- `lab/features/__init__.py`: `auto_discover(container, content_mw)` mirroring `potential/features/__init__.py`; `PRIORITY = {"lab_board": 0}`.

- [ ] **Step 1: Write failing tests.** `test_config.py`: `build_lab_registry` empty when group_id 0, one row otherwise. `test_lab_providers.py`: container built from `get_libs_providers()+lab.get_all_providers()+test infra` resolves `SendService`/`BoardService`/`LabRegistry`. `test_setup.py`: `await setup(container)` returns a `Router(name="lab_board")` carrying a `TopicGroupGuard` outer middleware when a lab is configured; with empty registry the router still builds (guard absent / filter matches nothing).

- [ ] **Step 2: Run tests → FAIL.** Run: `pytest tests/lab/test_config.py tests/lab/providers/ tests/lab/features/board/test_setup.py -v`.

- [ ] **Step 3: Implement** config, registry builder, providers, filter, `setup()`. `TopicService` may already be provided by libs — check `libs/providers/`; if not, add a libs APP provider `TopicService(bot, redis)` (preferred — it is libs machinery) and consume it in `LabProvider`.

- [ ] **Step 4: Run tests → PASS.** Run: `pytest tests/lab/ -v`.

- [ ] **Step 5: Commit.**

```bash
git add lab/config.py lab/providers/ lab/features/__init__.py lab/features/board/__init__.py lab/features/board/filters.py libs/config.py tests/lab/test_config.py tests/lab/providers/ tests/lab/features/board/test_setup.py
git commit -m "feat(lab): config, providers, group filter, setup() + auto_discover (LAB1)"
```

---

## Task 15: Wire lab into `main.py` (container + router discovery)

**Files:**
- Modify: `main.py` (imports, container assembly ~409, discovery+include ~271-288)
- Test: `tests/lab/scenarios/test_lab_wiring_smoke.py` (or assert in an existing app-boot smoke test)

**Interfaces:**
- Consumes: `lab.providers.get_all_providers`, `lab.features.auto_discover`.

- [ ] **Step 1: Write a failing smoke test** asserting `make_async_container(*get_libs_providers(), *get_lab_providers(), <infra>)` resolves `SendService`, and that `discover_lab_features` returns one router named `lab_board`. (Mirror the structure of existing boot smoke tests; keep external boundaries overridden.)

- [ ] **Step 2: Run test → FAIL.** Run: `pytest tests/lab/scenarios/test_lab_wiring_smoke.py -v`.

- [ ] **Step 3: Wire `main.py`.** Add imports:

```python
from lab.providers import get_all_providers as get_lab_providers
from lab.features import auto_discover as discover_lab_features
```

In `make_async_container(...)` add `*get_lab_providers()`. In the lifespan after the other discoveries:

```python
        lab_routers = await discover_lab_features(container, content_mw)
        logger.info("features_discovered", ..., lab=len(lab_routers))
```

Include the lab routers in the `chain(...)` — place lab AFTER call/qa/potential (private-DM surfaces) since lab is filtered to its own group and won't collide; `LabGroupFilter` ensures it only consumes lab-group updates.

- [ ] **Step 4: Run test → PASS.** Run: `pytest tests/lab/scenarios/test_lab_wiring_smoke.py -v` + a quick app import (`python -c "import main"`).

- [ ] **Step 5: Commit.**

```bash
git add main.py tests/lab/scenarios/test_lab_wiring_smoke.py
git commit -m "feat(lab): wire lab providers + router discovery into main.py (LAB1)"
```

---

## Task 16: Sweep job + startup pass

**Files:**
- Modify: `scheduled_jobs.py` (`_run_lab_topic_sweep_once` + `all_jobs`)
- Modify: `main.py` (startup pass after `emit_startup`)
- Test: `tests/lab/scenarios/test_lab_sweep_job.py` (real PG + fakeredis + mocked Bot)

**Interfaces:**
- `_run_lab_topic_sweep_once(app: FastAPI) -> None` — mirror `_run_owner_chat_sweep_once`: open `container()`, resolve `TopicService`, `LabRepository`, `LabRegistry`; build `LabOverdueTopicSource`; `now = now_tashkent()`; `await topic_service.sweep(source, now=now, on_deleted=lambda item: repo.mark_topic_swept(send_id_from_key(item.key)))`. Error-isolated; logs `lab_topic_sweep_started`/`_completed`.
- `all_jobs(app)` gains `ScheduledJob(id="lab-topic-sweep", func=_run_lab_topic_sweep_once, trigger=CronTrigger(minute="*/15", timezone=TASHKENT), args=(app,))`.
- `main.py` startup pass: after `await dp.emit_startup(...)`, `await _run_lab_topic_sweep_once(app)` (one-shot catch-up; wrapped so a failure logs but does not crash startup).

- [ ] **Step 1: Write a failing integration test.** Seed via `LabRepository`: a send with `topic_thread_id` set, idle 25 h, status arrived → `_run_lab_topic_sweep_once(app)` deletes the Telegram topic (assert `bot.delete_forum_topic` called) and NULLs the DB thread (assert `overdue_topics` now empty). A second send fresh (idle 1 h) is untouched. A no-show send is excluded. Build `app.state.dishka_container` from a test container (mirror `ad_telegram` E2E infra; mock `Bot` with `AsyncMock`).

- [ ] **Step 2: Run test → FAIL.** Run: `pytest tests/lab/scenarios/test_lab_sweep_job.py -v`.

- [ ] **Step 3: Implement** the job (in `scheduled_jobs.py`, local imports inside the function like the siblings) + the startup pass in `main.py`.

- [ ] **Step 4: Run test → PASS.** Run: `pytest tests/lab/scenarios/test_lab_sweep_job.py -v`.

- [ ] **Step 5: Commit.**

```bash
git add scheduled_jobs.py main.py tests/lab/scenarios/test_lab_sweep_job.py
git commit -m "feat(lab): 24h-idle topic sweep job + startup catch-up pass (LAB1)"
```

---

## Task 17: Mock-feature test + `/mock-sync`

**Files:**
- Create: `tests/mock_server/tests/test_lab_board_feature.py`

**Interfaces:**
- Consumes: existing mock methods (all present — decision §10).

- [ ] **Step 1: Write the mock-feature test.** Drive `MockTelegramBot` in supergroup mode through the lab API surface directly against the mock (no full dp): `bot.send_photo(... message_thread_id=board ...)`, `edit_message_caption`, `edit_message_reply_markup`, `create_forum_topic`, `pin_chat_message`, `delete_forum_topic`, `hide_general_forum_topic`, `edit_forum_topic` — asserting the `ChatState`/`RequestTracker` records each. This proves the mock is a 100% replacement for what LAB1 actually calls.

- [ ] **Step 2: Run test → PASS** (methods already routed). Run: `pytest tests/mock_server/tests/test_lab_board_feature.py -v`.

- [ ] **Step 3: Run `/mock-sync`** (the gate) and fix any discrepancy it surfaces. If `/mock-sync` flags a method LAB1 calls but the mock cannot serve, add it under `tests/mock_server/methods/` + register in `server.py::_route_method` (testing.md mock-parity rule).

- [ ] **Step 4: Commit.**

```bash
git add tests/mock_server/tests/test_lab_board_feature.py
git commit -m "test(lab): mock-feature coverage for the board flow + /mock-sync gate (LAB1)"
```

---

## Task 18: E2E scenarios — lifecycle / no-show / rebuild / access

**Files:**
- Create: `tests/lab/scenarios/conftest.py` (lab E2E harness — mirror `tests/ad_telegram/scenarios/conftest.py`, inject a populated `Settings.lab` for the test group)
- Create: `tests/lab/scenarios/test_lab_board_e2e.py`

**Interfaces:**
- `lab_e2e_bot` fixture: real `SendService`/`BoardService`/`LabRepository` + real PG + fakeredis; `Bot`=MockTelegramBot in supergroup mode; `Settings` overridden so `LAB__` binds the mock group/topic/operator; lab router discovered + included; `TopicGroupGuard` live. Module markers: `pytestmark = [pytest.mark.xdist_group("call_bot_db"), pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]`. Ensure `_drain_all_renders` covers any new `fire_and_forget_*` module the lab adds (register it — no auto-discovery; testing.md #21).

- [ ] **Step 1: Write failing E2E tests.**
  1. **Lifecycle:** `create_send(SURROGATE)` → board card present (state 1, 3 buttons) → operator clicks `✅ Пришла` → confirm row → `✅ Да, пришла` → caption = state 2, buttons `[📋][📂]`; events `announced`,`came` written.
  2. **No-show + immediate delete:** `create_send` → `❌ Не пришла` → `❌ Да, не пришла` → caption state 3; if a topic existed it is deleted (`delete_forum_topic` called); `no_show` event written.
  3. **Topic create + rebuild-by-file_id:** `create_send` → `✅ Пришла` → `📂 Топик` → passport posted+pinned (assert `send_photo`+`pin_chat_message` into the new thread) + `topic_created`; simulate sweep (`mark_topic_swept` + delete) → `📂 Топик` again → passport re-posted via `rebuild_from_files` + `topic_restored`.
  4. **Access:** a non-operator `user_id` clicks a board button → `TopicGroupGuard` toast (assert no state change, `group_access_denied` logged); a non-operator types in the board topic → message deleted + hint.
  5. **Program variants:** seed all three programs → assert correct panel counts on `📋 Список`.

- [ ] **Step 2: Run tests → FAIL.** Run: `pytest tests/lab/scenarios/test_lab_board_e2e.py -v`.

- [ ] **Step 3: Make them pass.** Per testing.md #22 hybrid policy: quick fixes inline; any big/ambiguous bug → `@pytest.mark.xfail(strict=True, reason="bug-NN, see BUGS-FOUND.md")` + log (cap 5 active xfails).

- [ ] **Step 4: Run tests → PASS.** Run: `pytest tests/lab/scenarios/ -v`.

- [ ] **Step 5: Commit.**

```bash
git add tests/lab/scenarios/conftest.py tests/lab/scenarios/test_lab_board_e2e.py
git commit -m "test(lab): E2E — lifecycle, no-show, topic rebuild, access (LAB1)"
```

---

## Task 19: Logging-events registry + drift-lock

**Files:**
- Create: `docs/lab/system/logging-events.md`
- Modify: the flow-event drift-lock test that enumerates flow modules (find via `grep -rn "_started\|_completed" tests/libs/logging/`)
- Test: extend the existing logging drift-lock to include `lab` flow modules

**Interfaces:**
- Event registry: `lab_send_created` (`_started`/`_completed`), `lab_came`, `lab_no_show`, `lab_topic_sweep` (`_started`/`_completed`), plus the `TopicService`-emitted `topic_created`/`topic_deleted`/`topic_restored`/`topic_sweep_run`/`topic_create_race_lost`/`topic_restore_file_unavailable`/`topic_delete_failed`, and the central `button_pressed`/`message_received`/`popup_shown`/`group_access_denied`/`group_text_deleted`.

- [ ] **Step 1: Write/extend the failing drift-lock.** Add `lab` flow modules to the test that asserts every flow has both `*_started` AND `*_completed` (per `logging.md` §13). If the suite parametrizes flow packages, add `lab/services/`.

- [ ] **Step 2: Run → FAIL.** Run: `pytest tests/libs/logging/ -v`.

- [ ] **Step 3: Author `docs/lab/system/logging-events.md`** (the canonical event table for `module=lab`) and ensure `SendService`/`_run_lab_topic_sweep_once` emit the matching `*_started`/`*_completed` pairs.

- [ ] **Step 4: Run → PASS.** Run: `pytest tests/libs/logging/ -v`.

- [ ] **Step 5: Commit.**

```bash
git add docs/lab/system/logging-events.md tests/libs/logging/
git commit -m "docs(lab): module=lab logging-events registry + drift-lock (LAB1)"
```

---

## Task 20 (FINAL): Spec pair + `SKILL_PROJECTS += lab` + events-catalog

> Per the dev-cycle, the FINAL Execute task writes the synced spec PAIR matching shipped code 100%, registers `lab` for the QA-assistant Skills, and refreshes the laboratory-role doc count.

**Files:**
- Create: `docs/lab/general-board.md` (MANAGER spec → QA Skill), `docs/lab/system/general-board.md` (SYSTEM spec)
- Modify: `setup_qa_assistant.sh` (`SKILL_PROJECTS=(... lab)`)
- Modify: `tests/libs/docs/test_manager_skills_english_only.py` (`SKILL_PROJECTS += "lab"`), `tests/libs/docs/test_no_trainee_in_skill_sources.py` + `tests/libs/docs/test_docs_flat_clean.py` (`_SKILL_PROJECTS += "lab"`)
- Modify: `docs/libs/access/laboratory-role.md` (migration count 19→20 note)
- Create/Modify: the lab events-catalog entry (alongside `docs/lab/system/logging-events.md`)

**Interfaces:**
- The manager spec is a self-contained `SKILL.md`-shaped file (≤ 500 lines, YAML frontmatter `description`, STRICT-RULE banner, English prose + English mock-ups, a `## All strings (RU / UZ)` table with UZ VERBATIM from `lab/features/board/templates.py`).

- [ ] **Step 1: Write the failing drift-locks first.** Add `"lab"` to `SKILL_PROJECTS` in `test_manager_skills_english_only.py` and `_SKILL_PROJECTS` in `test_no_trainee_in_skill_sources.py` + `test_docs_flat_clean.py`, and add `lab` to the bash `SKILL_PROJECTS` array. Run the docs drift-lock suite → it FAILS (no `docs/lab/general-board.md` yet; English-only/STRICT-banner/one-string-one-table not satisfied).

- [ ] **Step 2: Run → FAIL.** Run: `pytest tests/libs/docs/ -v`.

- [ ] **Step 3: Author the spec pair.**
  - `docs/lab/general-board.md` — MANAGER spec from design §7.1: board card states + every button outcome (§3.1), confirm screens, list toggle, topic navigation, no-show, 24 h cleanup as the operator sees it. English skeleton; STRICT-RULE banner; screen mock-ups in fences (English placeholders, transliterated sample names, English dates e.g. `📅 12 June`); a `## All strings (RU / UZ)` section grouped (buttons / captions / prompts) — **grep `lab/features/board/templates.py` for the `_t(ru=…, uz=…)` pairs and copy UZ VERBATIM** (this doubles as a drift audit: fix any wrong label found). One string lives in exactly ONE table; condition/logic tables reference strings by emoji + English meaning.
  - `docs/lab/system/general-board.md` — SYSTEM spec from design §7.2: screens↔files (§2.1), `lab_sends`/`lab_events` schema + JSONB shape (§5), topic lifecycle/sweep (`on_deleted` writeback, decision §4), `LabConfig` from `.env` (decision §5), Bot API surface + admin prerequisites (§4), error paths, the board↔topic sync contract.
- [ ] **Step 4: Update `docs/libs/access/laboratory-role.md`** migration-count note (19 → 20). Verify `setup_qa_assistant.sh` generates a `lab-general-board` skill (idempotent loop). Run the full docs suite + `bash setup_qa_assistant.sh` smoke (or its test) to confirm the lab skill builds.

- [ ] **Step 5: Run → PASS.** Run: `pytest tests/libs/docs/ -v && pytest tests/lab/ tests/libs/ -q`.

- [ ] **Step 6: Commit.**

```bash
git add docs/lab/ setup_qa_assistant.sh tests/libs/docs/ docs/libs/access/laboratory-role.md
git commit -m "docs(lab): manager+system spec pair, SKILL_PROJECTS += lab, events catalog (LAB1)"
```

- [ ] **Step 7: Delete the LAB1 backlog row** from `.claude/rules/development-plan.md` (the ONLY permitted touch on that file — `CLAUDE.md` §Phase completion). Commit separately:

```bash
git add .claude/rules/development-plan.md
git commit -m "chore(plan): mark LAB1 complete — remove backlog row"
```

---

## Self-review (run before handoff)

**Spec coverage** (design §3/§4/§5/§6/§8):
- §3.1 card states + every button outcome → Tasks 9 (render) + 13 (handlers) + 18 (E2E). ✓
- §3.2 personal topic (create + pin passport + caption mirror + `📋`) → Tasks 11 + 13. ✓
- §3.3 topic lifecycle: immediate no-show delete (Task 10), 24 h sweep + startup pass (Task 16), rebuild-by-`file_id` (Task 11), reliability via MED0 `TopicService` (reused). ✓
- §4 access: `TopicGroupGuard` wiring (Task 14), trainee-leak fix (Task 2), resolver invariant (reused `lab_surface_allowed`), board-NOT-closed (render uses `createForumTopic` board, never close). ✓
- §5 storage: schema + indexes (Task 1), events (Tasks 7/10/11). ✓
- §6 logging `module=lab` + drift-lock (Task 19). ✓
- §8 acceptance variants → Task 18 E2E + the post-work fresh-session acceptance handoff. ✓
- Cross-cutting: ContentFilter DM-only (Task 3), sweep writeback (Task 4), date DRY (Task 5), mock parity (Task 17), spec pair + SKILL_PROJECTS (Task 20). ✓

**Placeholder scan:** panel item strings (Task 9) are sourced from `program-panels.md` at build time — flagged, not a placeholder; UZ template strings (Task 8) authored from code at spec-sync — flagged per the bilingual rule. No "TBD/handle errors" left.

**Type consistency:** `LabCardCb(act,sid)`, `LabSend`, `LabRegistry=dict[int,LabConfig]`, `OverdueTopicRow(id,lab_id,topic_thread_id)`, `OverdueTopic(group_id,thread_id,key,is_deletable)` (MED0), `key="send:{id}"` ↔ `send_id_from_key`, `format_day_month`, `sweep(on_deleted=…)` — names match across Tasks 4/6/7/9/12/13/16. ✓

---

## Execution handoff

Plan complete and saved to `docs/plans/2026-06-26-lab1-general-board.md`. Per the project cycle this Plan step ends here; the next session runs **Execute** with `superpowers:executing-plans` (main context, task-by-task, subagents forbidden), then a CLEAN-session **Post-work** (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`), then the §0d fresh-session acceptance run. DO NOT deploy `master`→`main`.

Handoff message for the next session:

```
Phase medtrack/LAB1 — continue with EXECUTE. Read:
- CLAUDE.md
- .claude/rules/development-plan.md (END TO END)
- docs/plans/2026-06-26-lab1-general-board-design.md
- docs/plans/2026-06-26-lab1-general-board.md  ← this plan (TDD tasks 1–20)

Use superpowers:executing-plans. Work task-by-task in MAIN CONTEXT (subagents forbidden in Execute). TDD: failing test → run-fail → implement → run-pass → commit per the steps.
Done so far: Design + Plan committed.
Next: Task 1 (lab migration namespace + lab_sends/lab_events schema).
Watch out for: NO master→main deploy; lab group surface is hard-UZ; ContentFilter DM-only fix (Task 3) is a prerequisite for any lab-group test; mock methods already exist (Task 17 is a test + /mock-sync, not new methods); fresh-DB migration count is 19→20 (grep all assertions); Task 20 is the FINAL spec-pair + SKILL_PROJECTS += lab.
```
```
```
