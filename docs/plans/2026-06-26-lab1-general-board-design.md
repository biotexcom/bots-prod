# Design — LAB1: General board (medtrack lab side)

> **Phase:** medtrack / LAB1 (first user-facing lab surface). **Cycle step:** Design.
> **Sources:** `docs/plans/2026-06-18-lab-system-unified-design.md` §3 (board) + §6 (phasing) +
> §0a (decisions log); `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (reuse spine);
> MED0 system docs `docs/libs/topics/{topic-service,group-guard}.md` + `docs/libs/access/laboratory-role.md`.
> **Builds on:** MED0 foundation (commit `bf4e0cd9`) — `TopicService`, `TopicGroupGuard`,
> `ManagerRole.LABORATORY`, `managers.lab_id` (migration 017), `LAB_REGISTRY`/`lab_surface_allowed`.
> **This design DRAFTS both specs** (manager + system) per the dev-cycle; they are FINALIZED as the
> last Execute task.

## 0. What LAB1 is (one paragraph)

LAB1 builds the **lab side** of the medical conduit: a private Telegram **forum group** where a card
appears for every girl sent to analyses. A whitelisted **lab operator** (role `laboratory`) confirms
`✅ Пришла` / `❌ Не пришла`, opens the girl's **per-send personal topic**, and the bot keeps topics
**ephemeral** (deleted 24 h after last activity, immediately on no-show) and **rebuildable 1:1 from the
DB by `file_id`**. No file **recognition** (LAB2), no manager-side **producer/wiring** (LAB3). The board
reaches "Пришла + open topic"; the `N/M` counter and `🟢 Собрано` are LAB2.

## 1. Decisions log (this session, 2026-06-26) — OVERRIDES the older design where they conflict

1. **Lab binding = `.env`, real group AFTER the phase.** The lab's coordinates (group id, board topic id,
   operator telegram_id) are `.env` / `.env.test` variables; `LAB_REGISTRY` is assembled at startup from
   them. During the phase, `.env.test` holds empty/placeholder values and tests run on the mock Telegram
   server — NO real group needed to build or test. The real lab is bound post-phase by editing `.env` +
   enrolling the operator row (no migration; `LAB_REGISTRY` shape shipped in MED0). Panels (28/29/10 items,
   §3.5) are non-secret seed data in code.
2. **No `/lab_test` bot command.** The card-seeding LOGIC (`create_send`) is built because the automated
   E2E tests and the future LAB3 producer both call it — but it is NOT wrapped in a permanent bot command.
   The post-phase manual run is seeded by the test session calling `create_send` directly (small dev
   script / service call). Cleaner: no temporary command rotting in the handler tree to delete in LAB3.
3. **Trainee-surface leak (MED0 #1) fixed.** `call_bot/features/trainee/__init__.py` builds
   `ManagerAccessMiddleware` with NO `allowed_roles` → a `laboratory` row would be admitted to the dialing
   surface. Fix (one line): `allowed_roles=frozenset({ManagerRole.TRAINEE})` (parity with
   `potential/features/potential_pipeline`). The lab operator sees ONLY its group.
4. **Role↔lab invariant (MED0 #2) = resolver, not model.** No strict `model_validator` on `Manager`
   (it would break `tests/libs/test_lab_registry.py`, which deliberately builds `MANAGER + lab_id`). The
   sole guard stays `lab_surface_allowed` (already denies the bad case) PLUS a check at the enrol/write
   path. Model stays flexible; security unaffected.
5. **Auto-delete reuses the EXISTING scheduler (MED0 #3 resolved).** The DB-sweep is the authoritative and
   only required deletion path. Built by adding ONE `ScheduledJob` to `scheduled_jobs.py::all_jobs()`
   (engine = `libs/scheduler/scheduler.py`, Tashkent cron, `EVENT_JOB_ERROR`→error-topic — all existing).
   The Redis `topic:dueat:*` marker is resolved at Plan: either kept only as an accelerator the sweep also
   checks, or its write is dropped — no dead code either way.
6. **Final handoff → fresh test session (per design §0d).** Post-work ends with a handoff so the owner can,
   in a clean session, run the acceptance script: the assistant drives every LAB1 variant, the owner does
   the manual run on the live group. **Scope boundary made explicit:** rich file-recognition edge cases
   (real forms, blurry/foreign/stale/duplicate) are the **LAB2** acceptance — LAB1 has no vision. LAB1's
   file test is light: passport rebuild-by-`file_id`, and "file dropped before Пришла → «сначала отметьте
   Пришла»".

## 2. Architecture

- **New project `lab/`** (layered handlers → services → repositories via Dishka). Discovered by
  `auto_discover()` like other feature packages; own providers in `lab/providers/` (one file, zero edits
  elsewhere — DI rule #6). **No cross-project imports** (drift-locked): `lab/` MUST NOT import `potential/`
  / `call_bot/` and vice-versa. LAB1 needs no cross-project seam yet (the `lab_link` ports land at LAB3).
- **Reused as-is from MED0/libs (no new machinery):** `TopicService` (create/delete/rebuild/sweep),
  `TopicGroupGuard` + `TopicGroupTemplates`, `LAB_REGISTRY` + `lab_surface_allowed`, `ManagerRole.LABORATORY`,
  `managers.lab_id`, `styled_button`, `schedule_delete`, the APScheduler engine + `scheduled_jobs.py`,
  `_t(ru, uz)` + `LangMiddleware`, `BehaviourLogMiddleware`, `now_tashkent`/`business_today`.
- **Config = data.** `LabConfig(lab_id, name, group_id, board_topic_id, panel)` built from `.env`; adding a
  lab = a config row + an operator manager row, no schema change. Validation is lab-agnostic.
- **Storage = the lab's OWN store** (new namespace `db/migrations/lab/`), NOT `candidate_events`. The
  manager-card-driving events join `candidate_events` only at LAB3 (via `lab_link`); LAB1 writes only the
  lab store.

### 2.1. File map (LAB1 slice — refined at Plan)

| Path | What |
|---|---|
| `lab/__init__.py` + `lab/features/board/__init__.py::setup()` | router, discovered by `auto_discover()` |
| `lab/config/` (or `libs/lab_registry.py` + Settings) | assemble `LabConfig` rows from `.env` |
| `lab/models/` | send record, program enum, status enum, lab event enum |
| `lab/features/board/handlers.py` | board card buttons: `📋 Список` toggle, `✅/❌` confirm, `📂 Топик` |
| `lab/features/board/templates.py` | bilingual `_t(ru, uz)` strings (board header, card lines, buttons) |
| `lab/features/board/render.py` | the ONE card/topic-header render (board ↔ topic mirror) |
| `lab/services/send_service.py` | `create_send(program)` + status transitions (came / no_show) |
| `lab/services/board_service.py` | post/edit board card, post+pin passport in topic |
| `lab/services/topic_sweep_source.py` | asyncpg `OverdueTopicSource` adapter (overdue + deletable) |
| `lab/repositories/` | append-only event + JSONB snapshot read/write |
| `lab/providers/` | Dishka providers (config, services, repos, `TopicService`, guard wiring) |
| `db/migrations/lab/001_init.sql` | events + snapshot tables (new namespace) |
| `call_bot/features/trainee/__init__.py` | **EDIT**: add `allowed_roles=frozenset({ManagerRole.TRAINEE})` |
| `scheduled_jobs.py` | **EDIT**: add `lab-topic-sweep` `ScheduledJob` + startup pass |
| `tests/mock_server/methods/forum.py` + `server.py` | add `deleteForumTopic` + `hideGeneralForumTopic` |
| `tests/lab/...` | unit + handler (MockTelegramBot) + E2E happy/no-show + rebuild |
| `docs/lab/general-board.md` + `docs/lab/system/general-board.md` | spec pair (FINAL Execute task) |

## 3. Board behaviour (drives the MANAGER spec)

The board is a permanent dedicated topic `🧪 Анализы`; General is hidden once via `hideGeneralForumTopic`.
A pinned header (posted once, then `pinChatMessage`) explains the flow in Uzbek (RU kept in the `_t` pair).
Buttons are **blue** by default (`styled_button(style="primary")`); **no red** anywhere; the yes/no confirm
is blue. The ONLY green exception: `📋 Список` turns green when everything is collected (LAB2).

### 3.1. Card states + every button outcome

| # | State | Caption (RU canonical) | Buttons |
|---|---|---|---|
| 1 | Ждём | `🤰 · 📅 12 июня · ⏳ Ждём` | `[📋 Список]` · `[✅ Пришла]` `[❌ Не пришла]` |
| 2 | Пришла, ждём результаты | `🤰 · ✅ Пришла · 12 июня · ⏳ ждём результаты` | `[📋 Список]` `[📂 Топик]` |
| — | (Собираем N/M, Собрано N/N) | LAB2 — counter + 🟡/🟢 | — |
| 3 | Не пришла (terminal) | `🤰 · ❌ Не пришла · 12 июня` | `[📂 Топик]` ONLY if a topic already existed; else none |

**Button outcomes (all pressable ONLY by `laboratory`; others → toast «нет доступа»):**
- `[📋 Список]` — toggle `📋 Список` ↔ `📋 Скрыть`; edits the caption to reveal/hide the program's panel as
  a checklist. In LAB1 all items are **plain** (no 🟢 yet — collection is LAB2). Surrogate = 28 items
  (~880 chars, fits the 1024 caption); if a panel grows past the limit, switch to a separate message.
  Identical on the board card and inside the topic.
- `[✅ Пришла]` / `[❌ Не пришла]` — ALWAYS confirm. On press only the button row swaps in place (same card,
  caption untouched), all blue:
  - `[✅ Пришла]` → `[✅ Да, пришла]` `[◀ Нет]`
  - `[❌ Не пришла]` → `[❌ Да, не пришла]` `[◀ Нет]`
  - during confirm there is no `📋` button; `[◀ Нет]` restores the action row.
- `[✅ Да, пришла]` → state 2; writes `came`; if a topic already exists (pre-arrival), its header is edited
  `⏳ Ждём` → `✅ Пришла · ⏳ ждём результаты` (board↔topic sync).
- `[❌ Да, не пришла]` → terminal "Не пришла" card; writes `no_show`; the personal topic is **deleted
  immediately**. `[📂 Топик]` stays ONLY if a topic existed (rebuild history). A later visit = a brand-new
  card; the no-show card is never revived.
- `[📂 Топик]` — single entry across Пришла/Не-пришла-with-prior-topic. Topic alive → jump; deleted →
  **rebuild 1:1 from the DB by `file_id`** (passport pinned + the card-mirrored caption + `📋 Список`),
  then jump. Idempotent: one user's double-click absorbed by `ThrottleMiddleware`; two users racing to
  first-create serialized by the `TopicService` Redis lock.

### 3.2. Personal topic (per send)

Created on the first `📂 Топик` press (in LAB3 also on the first girl-specific question). On creation the
bot posts the passport photo and **pins** it as the anchor; its caption mirrors the board card 1:1 + a
single `📋 Список` button. Title = `<status> 🤰 <ФИО> <round date>` (plain text; LAB2 adds the status
circle). A file dropped **before** arrival → reply «🔴 Девушка ещё не пришла» (not slotted; LAB1 has no
slotting anyway). **LAB1 builds:** create topic, post+pin passport with the board-mirrored caption +
`📋 Список`, navigate. Intake/validation/checklist = LAB2.

### 3.3. Topic lifecycle + auto-delete (reuses the existing scheduler)

- **Source of truth = DB** (append-only events + JSONB snapshot). The Telegram topic is disposable.
- **`❌ Не пришла` → delete immediately** (button handler path, fully live + E2E tested in LAB1).
- **24 h-idle sweep** — built + wired in LAB1 by adding ONE `ScheduledJob` (`id="lab-topic-sweep"`,
  `CronTrigger(minute="*/15", timezone=TASHKENT)` — interval finalized at Plan) whose func mirrors
  `_run_owner_chat_sweep_once`: open `container()`, resolve `TopicService` + the asyncpg
  `OverdueTopicSource` adapter, call `topic_service.sweep(source, now=now_tashkent())`. **Startup pass**:
  one call in lifespan to clean topics that came due while the bot was down. Engine, error→topic, timezone,
  misfire — all existing.
- **Deletable predicate (LAB1):** a personal topic, not no-show (already deleted), idle ≥ 24 h, with no
  unanswered question. Since LAB1 has no long-lived "collected" state (LAB2), in practice the sweep reaps
  only **abandoned** topics (opened then left). The richer "collected + re-arm 24 h on every activity"
  semantics layer in at LAB2 when the counter exists. **Honest note:** in the normal LAB1 flow the natural
  24 h trigger is mostly dormant; LAB1 proves the machinery via integration tests against a seeded idle
  snapshot + the immediate no-show delete. Owner's live 24 h test becomes meaningful at LAB2.
- **Reliability** — only the bot deletes; delete-fail (kicked/lost rights) → keep the mark, log to error
  topic, retry next sweep; "thread not found" = treat as already-gone + clean the mark (all in MED0
  `TopicService.delete_topic`). Rebuild re-posts each file by `file_id`; a stale id → «файл недоступен»
  placeholder + log, never crashes (MED0 `rebuild_from_files`).

## 4. Access + roles

- `TopicGroupGuard` (MED0) attached to the lab group with `is_allowed = lab_surface_allowed` (bound to the
  lab) + `board_topic_id` from config. Buttons/text only by `laboratory`; others → toast «нет доступа» /
  text deleted + self-deleting hint. Board topic = bot cards only → all text deleted (lab → «Пользуйтесь
  кнопками 👇»; outsider → «🔴 У вас нет доступа»). The board is deliberately **NOT a Telegram-closed
  topic** — never "improve" it to closed.
- **All active managers are added as read-only observers** (they never type/press; the guard denies them).
- **Trainee-surface fix (§1.3)** — `allowed_roles={TRAINEE}` on the dialing router.
- **Invariant (§1.4)** — resolver + enrol-path check, no model validator.
- **Group bootstrap (manual, owner, per group — prerequisite, post-phase):** create a PRIVATE supergroup,
  enable Topics, add the bot, promote it admin (`can_manage_topics` + `can_restrict_members` +
  `can_delete_messages`). Then the bot auto-runs `setChatPermissions` / `hideGeneralForumTopic` /
  `createForumTopic`(board) / pin header. No bot/MTProto can create the group.

## 5. Storage (event + JSONB skeleton)

New namespace `db/migrations/lab/001_init.sql` (applied in filename order by the existing runner; composite
PK in an `applied_migrations` analogue or the shared call_bot tracker — decided at Plan).

- **`lab_sends`** — one row per send: `id bigint generated`, `lab_id bigint`, `program text`
  (surrogate/surrogate_donor/donor), `passport_file_id text`, `status text` (announced/arrived/no_show),
  `board_message_id bigint`, `topic_thread_id bigint NULL`, `created_at timestamptz`,
  `last_activity_at timestamptz`, `snapshot jsonb`. Indexes on `lab_id`, `status`,
  `(status, last_activity_at)` for the sweep.
- **`lab_events`** — append-only: `id bigint generated`, `send_id bigint REFERENCES lab_sends(id)`,
  `event_type text`, `payload jsonb`, `created_at timestamptz`, `created_by bigint` (operator telegram_id).
  Indexes on `(send_id, created_at)`, `event_type`.
- **LAB1 event types** (snake_case, persistent — analytics keys): `announced`, `came`, `no_show`,
  `topic_created`, `topic_deleted`, `topic_restored` (each with `send_id`). Slot/value/collected events =
  LAB2. JSONB snapshot in LAB1 carries identity-light data (program, passport `file_id`, arrival,
  `topic_thread_id`); per-slot `extracted` sub-object = LAB2.

## 6. Logging (per `.claude/rules/logging.md`)

`module=lab`. Behavioural capture inherited from `BehaviourLogMiddleware` (the new board buttons captured
centrally as `button_pressed` / `popup_shown`). Business events at INFO with `send_id` + `flow_run_id`:
`lab_send_created` (`*_started`/`*_completed` pair for `create_send`), `lab_came`, `lab_no_show`,
`lab_topic_created`/`_deleted`/`_restored` (the last three already emitted inside `TopicService`).
Drift-lock: every flow has both `*_started` AND `*_completed`. New event names added to
`docs/lab/system/logging-events.md` (created this phase).

## 7. Specs to draft (FINALIZED as the FINAL Execute task)

- **`docs/lab/general-board.md`** (MANAGER/lab spec → a QA Skill via `setup_qa_assistant.sh`): English
  skeleton — board card states, every button + every outcome, confirm screens, list toggle, topic
  navigation, no-show, 24 h cleanup as the operator sees it; STRICT-RULE banner; screen mock-ups in fences
  with English placeholders; **`## All strings (RU / UZ)`** table with UZ **verbatim from**
  `lab/features/board/templates.py` (authored at spec-sync — grep the `_t(ru, uz)` pairs). ≤ 500 lines.
- **`docs/lab/system/general-board.md`** (SYSTEM): screens↔files, the `lab_sends`/`lab_events` schema +
  JSONB shape, topic lifecycle/sweep, `LabConfig` from `.env`, Bot API methods + admin prerequisites,
  error paths, the board↔topic sync contract.
- **`SKILL_PROJECTS` gains `lab`** in `tests/libs/docs/` (the English-skills drift-lock parametrizes over
  it) — same phase. **events-catalog + logging-events** for `lab`.

### 7.1. MANAGER spec draft (skeleton — strings RU canonical, UZ at spec-sync)

Card states + button outcomes = §3.1. Confirm screens = §3.1. List toggle = §3.1. Topic = §3.2.
No-show + cleanup = §3.3. RU strings to table at spec-sync (UZ verbatim from `templates.py`): board header
(§3.2 of the design doc fence), `📋 Список`/`📋 Скрыть`, `✅ Пришла`/`❌ Не пришла`/`✅ Да, пришла`/
`❌ Да, не пришла`/`◀ Нет`/`📂 Топик`, caption fragments (`⏳ Ждём`, `✅ Пришла · ⏳ ждём результаты`,
`❌ Не пришла`), `🔴 Девушка ещё не пришла`, guard texts (reused `TopicGroupTemplates`).

### 7.2. SYSTEM spec draft (skeleton)

Screens↔files = §2.1. Schema = §5. Lifecycle/sweep = §3.3 + MED0 `topic-service.md`. Config = §1.1 + §4.
Bot API surface: `createForumTopic`, `deleteForumTopic`, `hideGeneralForumTopic`, `editForumTopic`,
`pinChatMessage`, `editMessageCaption`, `editMessageReplyMarkup`, `sendPhoto`. Admin prerequisites = §4.
Error paths = §3.3 reliability. Board↔topic sync contract = §3.1/§3.2.

## 8. Acceptance + handoff (post-work → fresh session, per design §0d)

LAB1 acceptance is **technical/UI** (no document-driven variants — that's LAB2):
1. Card lifecycle: seed via `create_send` → card on board → `✅ Пришла` confirm → state 2; `❌ Не пришла`
   confirm → terminal + topic deleted.
2. Topic: `📂 Топик` creates + pins passport; delete it; `📂 Топик` again → rebuilt 1:1 by `file_id`.
3. 24 h sweep machinery: integration test against a seeded idle snapshot; startup pass; no-show immediate
   delete live.
4. Access: a non-`laboratory` press → toast; board text deleted; trainee surface no longer admits a
   `laboratory` row.
5. All 3 program variants (surrogate / surrogate+donor / donor) seedable → correct card + list (28/29/10).
The handoff tells the owner: bind the real lab (`.env` + enrol operator), then run the manual cycle.
**File-recognition edge cases are the LAB2 handoff.**

## 9. Skill audit (Design-level — full audit re-run at Plan)

Read in main context for this design: **python-layered-architecture** (new `lab/` project layering, libs
reuse vs per-project, monorepo direction), **telegram-features** (forum topics — create/delete/hide/pin,
admin rights, supergroup), **postgres-patterns** (new `lab` migration namespace, indexes for the sweep
query, JSONB snapshot), **async-python-patterns** (the sweep job + fire-and-forget render). Consulted from
rules already in context: **structured-logging** (new `module=lab` events + drift-lock),
**middleware.md/handlers.md** (new feature-package checklist), **timezone.md** (sweep window via
`now_tashkent`). The Plan step re-runs the full checklist with its own audit trail.

## 10. Pre-mortem / risks

- **Sweep dormant in LAB1** (no "collected" until LAB2) → mitigated: machinery built + integration-tested
  against a seeded snapshot; the live owner 24 h test is meaningful at LAB2 (stated honestly, §3.3).
- **`db/migrations/lab/` namespace is new** → the migration runner must register the `lab` namespace
  (mirror `call_bot`/`potential`); verify the fresh-DB count + drift-lock at Plan.
- **Mock parity** → `deleteForumTopic` + `hideGeneralForumTopic` added + a mock-feature test + `/mock-sync`
  in this phase (testing.md mock-parity rule).
- **Board caption 1024-char limit** → surrogate panel ~880 chars fits; if a future panel grows, `📋 Список`
  switches to a separate message (decided, §3.1).
- **DO NOT deploy `master`→`main`** — unbuilt conduit brains (`treatment.md`/`analyses.md`) live on master.
- **Claude budget** — LAB1 spawns NO Claude calls (vision = LAB2); no Agent-SDK draw this phase.
