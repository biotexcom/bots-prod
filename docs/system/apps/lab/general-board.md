# LAB1 — General board (system reference)

Living technical twin of `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md`. The lab side of the medical
conduit: a private Telegram forum group where a board card tracks every woman sent
to analyses. The DB is the source of truth; the Telegram topic is a disposable
rendering rebuilt 1:1 from `file_id` on demand.

## Project layout

New layered project `lab/` (handlers → services → repositories via Dishka),
discovered by `auto_discover()`. No cross-project imports; libs/MED0 machinery is
reused as-is.

| Screen / concern | File |
|---|---|
| Board card buttons + pre-arrival file reply | `lab/features/board/handlers.py` |
| Card render (caption + keyboard per state) | `lab/features/board/render.py` |
| Program checklists (28-line surrogate, etc.) | `lab/features/board/panels.py` |
| Bilingual strings (`_t(ru, uz)`) | `lab/features/board/templates.py` |
| Callback data (`labc` prefix) | `lab/features/board/callbacks.py` |
| Group filter (chat ∈ registry) | `lab/features/board/filters.py` |
| Router build + guard wiring | `lab/features/board/__init__.py::setup` |
| Post card + status transitions | `lab/services/send_service.py` |
| Topic open / rebuild / jump-link / list toggle | `lab/services/board_service.py` |
| Sweep source (asyncpg adapter) | `lab/services/topic_sweep_source.py` |
| `lab_sends` / `lab_events` access | `lab/repositories/lab_repo.py` |
| Program/status/event enums + `LabSend` | `lab/models/` |
| Registry from `.env` | `lab/config.py` |
| Dishka providers | `lab/providers/lab.py` |
| Migration | `db/migrations/lab/001_init.sql` |
| Sweep job + startup pass | `scheduled_jobs.py`, `main.py` |

## Storage (migration namespace `lab`)

Tables live in the `call_bot` schema; tracked under namespace `lab` in
`call_bot.applied_migrations`. Fresh-DB migration count is **20** (17 call_bot +
2 potential + 1 lab).

`call_bot.lab_sends` — one row per send:
`id`, `lab_id`, `program` (`surrogate` / `surrogate_donor` / `donor`),
`passport_file_id`, `status` (`announced` / `arrived` / `no_show`),
`board_message_id`, `topic_thread_id` (NULL when no live topic), `snapshot` jsonb,
`created_at`, `last_activity_at`. Indexes: `lab_id`, `status`, and the partial
sweep index `(status, last_activity_at) WHERE topic_thread_id IS NOT NULL`.

`call_bot.lab_events` — append-only:
`id`, `send_id` (FK → `lab_sends`, ON DELETE CASCADE), `event_type`, `payload`
jsonb, `created_at`, `created_by` (operator telegram id). Indexes:
`(send_id, created_at)`, `event_type`.

Event types: `announced`, `came`, `no_show`, `topic_created`, `topic_deleted`,
`topic_restored`. Multi-statement writes (row UPDATE + event INSERT) run in one
transaction so status and the event log never diverge. The jsonb codec is
registered per connection (`_init_connection`), so dict payloads pass through
without manual encoding.

## Card states + transitions

Status drives the caption and keyboard (`render.base_caption` / `render.keyboard`):

| Status | Caption shape | Keyboard |
|---|---|---|
| `announced` | `🤰 · 📅 <date> · ⏳ Ждём` | `[📋]` · `[✅][❌]` |
| `arrived` | `🤰 · ✅ Пришла · ⏳ ждём результаты · <date>` | `[📋][📂]` |
| `no_show` | `🤰 · ❌ Не пришла · <date>` | `[📂]` iff a `topic_created` event exists, else empty |

Date via `libs.common.date_format.format_day_month`. Every render forces Uzbek
(`render.force_uz`) — the group is single-language. Buttons are all blue
(`styled_button(style="primary")`); no red, no green (green is reserved for the
later «collected» state).

Confirm flow (decision: writes nothing until commit): `arr`/`nsh` only swap the
keyboard row to a confirm row (no DB write); `cxl` restores the action row;
`arr_ok` → `mark_came`, `nsh_ok` → `mark_no_show`. The list toggle is stateless —
the action (`lshow`/`lhide`) encodes the direction; the base caption is recomputed
from the row each time.

## Topic lifecycle + sweep

- **Create / rebuild** (`board_service.open_topic`): `ensure_personal_topic`
  returns the live thread (Redis cache) or creates one (SET-NX lock serializes a
  race). On a first create the passport is posted + pinned; on a rebuild (a prior
  `topic_created` event exists but the DB thread is NULL after a sweep) it is
  re-posted via `rebuild_from_files`. Either way `set_topic_thread` records the
  thread + a `topic_created` / `topic_restored` event.
- **No-show delete** (immediate): `send_service.mark_no_show` deletes the live
  topic via `topic_service.delete_topic`, clears the Redis cache
  (`forget_thread`), and writes back through `mark_topic_swept`.
- **24h-idle sweep**: `scheduled_jobs._run_lab_topic_sweep_once` runs every 15
  min (`CronTrigger(minute="*/15", timezone=TASHKENT)`) plus a one-shot startup
  catch-up pass in `main.py`. It resolves `TopicService` + `LabRepository` +
  `LabOverdueTopicSource`, then calls `topic_service.sweep(source, now=…,
  on_deleted=…)`. The `on_deleted` write-port NULLs `topic_thread_id` + appends
  `topic_deleted`, so the next sweep cannot re-find the topic (idempotent).
- **Deletable predicate (LAB1)**: a personal topic, not `no_show`, idle ≥ 24h →
  always deletable (no round-open / unanswered-question gate yet). In the normal
  flow the 24h trigger mostly reaps abandoned opened topics; the immediate
  no-show delete is the live path.
- **Reliability**: only the bot deletes; a delete failure (kicked / lost rights)
  keeps the mark and retries next sweep; "thread not found" is treated as
  already-gone; a stale `file_id` on rebuild posts a placeholder, never crashes
  (all in MED0 `TopicService`).

## Board ↔ topic sync

On `mark_came`, the board card edits to state 2 and — if a topic exists — the
topic title is updated via `edit_forum_topic` to reflect arrival. The pinned
passport caption mirrors the board caption at create/rebuild time.

## Config + registry (DB — `lab_partners`)

Since 1c the registry lives in the SHARED `call_bot.lab_partners` table
(mig `call_bot/019_lab_partners.sql`; columns incl. `group_id`,
`board_topic_id`, `panel`, `language`, and since 1d `general_topic_id` —
mig `call_bot/020_lab_general_topic.sql`). `registry_from_partners`
(`apps/lab/config.py`) assembles `dict[int, LabConfig]` at startup — an empty
table yields an empty registry, so the lab router matches no chats. Adding a
real lab = a `lab_partners` row + an enrolled operator
(`lab_partner_operators`) + bot restart; no `.env` edit.

## Access

`TopicGroupGuard` (MED0) on the lab router: `is_allowed(chat_id, user_id)`
resolves the operator manager from the container per check and applies
`lab_surface_allowed` (owner bypass; otherwise `laboratory` role bound to this
`lab_id`). The board topic is bot-cards-only — text there is deleted with a
self-deleting hint. The board is deliberately NOT a Telegram-closed topic. The
trainee dialing surface is restricted to the `trainee` role so a `laboratory`
operator can never reach it.

## Bot API surface

`createForumTopic`, `deleteForumTopic`, `hideGeneralForumTopic`, `editForumTopic`,
`pinChatMessage`, `editMessageCaption`, `editMessageReplyMarkup`, `sendPhoto`,
`sendMessage` (jump-link + hints). Admin prerequisites (manual, per group,
post-phase): a private supergroup with Topics enabled, the bot promoted admin
with `can_manage_topics` + `can_restrict_members` + `can_delete_messages`.

## Receive milestones → the manager (1d)

`SendService` takes an optional `CandidateLabSink` (`libs/lab_link`): on
`mark_came` → `sink.lab_came`, on `mark_no_show` → `sink.lab_no_show` (both
at `business_today()`); `LabIntakeService._report_collected` sends
`analyses_collected` with the serialized deviations. Sink calls are isolated
(`_report_milestone` catches + logs) — a potential-side failure never breaks
the lab flow. The manager-side effects: `docs/system/apps/potential/lab-receive.md`.

`cancel_send(send_id, *, reason)` (1d Task 10) — the manager's reschedule/
close reaches the lab as a CANCELLED status (`LabSendStatus.CANCELLED` +
`LabEventType.CANCELLED`): idempotent (`lab_send_cancel_noop`), per-reason
board caption (`BoardTemplates.cancelled_rescheduled()` «📅 Ko'chirildi» /
`cancelled_by_manager()` «❌ Bekor qilindi»), the girl's topic deleted.

`BoardService.deliver_message(*, lab_id, send_id, text_uz, files)` posts a
manager message into the girl's topic, or — `send_id=None` — into the lab's
general «❓ Общие вопросы» topic (`_ensure_general_topic` creates it once via
`ensure_personal_topic(key=f"lab_general:{lab_id}")` and persists
`set_general_topic_id`).

## Lab dialog (Q&A composer, 1d Task 15)

`apps/lab/features/dialog/` — operator TEXT in a girl's topic (or the general
topic) runs the `brain_dialog` engine (`LabDialogProcessManager`,
`RedisSessionStore(surface="lab")`, `LabOperatorPool`; provider
`apps/lab/providers/dialog.py`). `dialog_key` = `send.id` (girl topic) or
`-lab_id` (general). First-turn prompt: `ROLE: lab-dialog` + PLACE + INPUT +
REPLY-TO. The confirm is pure-code committed on ✅ (the brain has no tools on
this surface): the UZ body posts into the topic, `[[FACTS: {"text_ru": …}]]`
rides to the sink as `lab_message` — girl topics only; the general topic is
deliver-only (no event, no badge). Files keep the intake path (the board
router wins first-match; the dialog handles TEXT only). Router priority:
`lab_board=0`, `lab_dialog=1`.

## Logging

`module=lab`. Business events at INFO with `send_id` + `flow_run_id`:
`lab_send_created` (`*_started`/`*_completed`), `lab_came`, `lab_no_show`,
`lab_send_cancelled` (+ `lab_send_cancel_noop`), `lab_dialog_started/turn/
confirmed/completed`, `lab_topic_sweep`. Raw button/message capture is inherited from
`BehaviourLogMiddleware`. Full registry: `docs/system/apps/lab/logging-events.md`.

## Scope boundary

LAB1 has no file recognition (vision = LAB2), no manager-side producer/wiring
(LAB3), no `N/M` collected counter or green «collected» state. A file dropped in
a personal topic before arrival gets the 🔴 "she has not arrived yet" reply.
