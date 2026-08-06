# lab-two-rooms — PLAN

> Date: 2026-08-06 · Stage: Plan (design APPROVED by the owner 2026-08-06, commit `653ab36cd`).
> Design: `docs/development/plans/2026-08-06-lab-two-rooms-design.md` (READ IN FULL FIRST).
> Decisions source: `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §11–§16.
> Executor: `dev-execute` in a fresh session. Subagents are FORBIDDEN for this work.
> **START GATE (unchanged, queue §11 (11)):** Execute must not BEGIN before fixes №1–№10 are
> closed and live traffic has been seen with escalations rare. T0 is the reconcile that
> re-grounds this plan on the post-fix tree.

---

## 0. Context briefing

### 0.1 What this phase builds

Each laboratory becomes TWO mirrored single-language Telegram forum rooms (UZ: lab workers +
managers · RU: doctor, head doctor, nurses). The bot mirrors messages (translated), files (same
`file_id`), replies, edits and reactions both ways; the userbot mirrors deletions. One
append-only DB feed records both rooms. The relay machinery, its belt, the confirm screens, the
topic sweep and the reschedule's card churn are deleted. Claude does exactly two things. The
same phase builds the owner-invoked MCP `tooling/mcp/tg_rooms/` on ONE per-environment
PyroTGFork userbot that both observes deletions and executes commands.

### 0.2 Stack (unchanged, LOCKED)

Python 3.13 · aiogram 3.29.1 (Bot API 10.1) · asyncpg over local Postgres (`call_bot` schema) ·
Redis (FSM + caches) · Dishka DI (APP/REQUEST) · FastAPI webhook · structlog · pytest-asyncio
(`auto` mode, xdist) · uv. Modular monolith, in-process, ONE uvicorn worker. No broker, no
microservices.

### 0.3 Read FIRST (the executor reads these before task 1)

1. `docs/development/plans/2026-08-06-lab-two-rooms-design.md` — the whole spec incl. §5 grill.
2. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §11–§16 — the owner's rulings.
3. `docs/system/apps/lab/general-board.md` + `docs/system/apps/lab/intake.md` — the live surface.
4. `.claude/rules/`: `architecture.md` · `database.md` · `dependency-injection.md` ·
   `error-handling.md` · `handlers.md` (+ `handlers-potential.md`) · `logging.md` ·
   `middleware.md` · `templates.md` · `testing.md` · `timezone.md` · `security.md` · `main.md`.
5. `.claude/skills/dry/cards-*.md` — every shard (they are small).

### 0.4 Global constraints (exact values)

| Constraint | Value | Source |
|---|---|---|
| Group send/edit budget | ~20 actions/min per chat, sends+edits SHARED; `GroupSender` paces at 18 | `libs/telegram/group_sender.py:48` |
| Message text / caption | 4096 / 1024 chars | Bot API |
| `callback_data` | ≤64 UTF-8 bytes | Bot API |
| Album size | 2–10 items, caption on the LAST item | `libs.telegram.media_albums` card |
| Member tag | ≤16 chars, no emoji | queue §16 (6) |
| `ChatPermissions` | EXACTLY 16 fields (verified in aiogram 3.29.1) | §2 ledger |
| `ChatAdministratorRights` | EXACTLY 17 fields; we take 7 | §2 ledger |
| Freshness / panel counts | untouched by this phase | `intake.md` §5 |
| UI latency | trainee/operator waits ≤500 ms for any UI response | `architecture.md` |
| Mypy scope | `uv run mypy apps libs main.py` at ZERO | `testing.md` |
| Test command | `uv run pytest tests/` (full suite, ~30 s) | `testing.md` §1 |

### 0.5 Out of scope

Fixes №1–№10 (their own execution track, land BEFORE this phase) · the doctor surface's own
two-rooms adoption (a later phase reuses `rooms` + `libs/rooms/` + the MCP core with a doctor
arm) · deploy / transport migration · uz-translation glossary QA · identity-layer · data
migration (prod never ran the lab correspondence; dev rows drop with the code, queue §11 (10)).

---

## 1. Skill audit trail (§2 of `dev-plan`)

**Always-read (all four read IN FULL this session):**
- `python-idioms` — READ. Every new module is written to it: guard clauses, `dict.get` defaults,
  `frozenset` constants, `StrEnum`/`Literal` for closed sets, f-strings, no mutable defaults.
- `error-handling-patterns` — READ. Drives every new path's catch matrix: narrow catches,
  `raise … from e`, log-OR-raise, `except*` for TaskGroup, no bare `except Exception` in
  services, retry only on external I/O.
- `structured-logging` — READ. Every new flow emits `*_started`/`*_completed` with
  `flow_run_id`; `bound_contextvars` at flow entry; kwargs never f-strings; no secrets
  (the userbot session path is NEVER logged).
- `python-testing-strategies` — READ. TDD per task, AAA, one concept per test, mock at the
  service boundary, `@pytest_asyncio.fixture`, no sleeps.

**File-map matches (READ in full):**
- `python-layered-architecture` — READ. New package `libs/rooms/` is layered
  handler→service→repository; ports (`RoomTranslator`) are `Protocol`s defined with the
  CONSUMER (the mirror), implemented in the adapter (`GeminiTranslator`).
- `python-design-patterns` — READ. `RoomTranslator` = Adapter over an external API (pattern 9);
  ONE impl today, so it stays a single-method Protocol, not a class hierarchy. Daemon command
  dispatch = dict-of-handlers (pattern 4), not a class per command.
- `async-python-patterns` — READ. Daemon uses `asyncio.start_unix_server` + a strong-ref task
  set; every background task is named and supervised; `asyncio.timeout()` never `wait_for`;
  `CancelledError` always re-raised.
- `telegram-features` — READ (+ the verified facts in §2). Middleware/filter order, the error
  matrix, reactions, join requests, `allowed_updates` replace semantics, rate limits.
- `postgres-patterns` — READ. Three migrations: `bigint`/`text`/`timestamptz`, identity PKs,
  indexes on every FK and WHERE column, `$1` params only, JSONB codec already registered.
- `redis-patterns` — READ. No new Redis STORE is added by this phase (the twin map is the DB
  feed — C12). The only Redis touch is the existing `TopicService` thread cache, now keyed per
  ROOM group id, which it already is (`topic:thread:{group_id}:{key}`).
- `docker-patterns` — READ. Prod daemon is a compose service: exec-form CMD, `init: true`,
  `restart: unless-stopped`, named volume for the session, log rotation, resource limits.
- `test-quality` — READ. Mutation/property targets named for the two pure modules this phase
  adds (`room_permissions` constants; the mirror's twin-resolution pure helpers).
- `mock-telegram-server` — READ (`~/.claude/skills/mock-telegram-server/SKILL.md`, 250 lines).
  Its coverage table states outright that «most admin/chat management methods» are NOT
  implemented — which is exactly the gap T25 closes. T25 follows its shape: a handler in
  `tests/mock_server/methods/`, a route key in `server.py::_route_method`, an `UpdateBuilder`
  entry per new update type, a feature test under `tests/mock_server/tests/`, then `/mock-sync`.
  Assertions use ChatState for «what did the room see» and the Tracker for «did the bot call
  setMessageReaction». Cross-checked against the live source (§2 ledger row 8) — the skill's
  method list and `server.py` agree.

**Skipped, with proof:**
- `fastapi-patterns` — SKIP: this phase adds NO FastAPI route.
  `grep -rn "APIRouter\|@router.get\|@router.post" libs/api/routes apps/*/api` is untouched by
  every task below; the only `main.py` edit is the `set_webhook` argument (T23).
- `python-performance` — SKIP: no hot path. The mirror is I/O-bound behind the paced
  `GroupSender` (≤20 actions/min per chat), the feed writes one row per message, and the daemon
  handles single updates. No loop in this plan runs over more than the rooms of one lab (2).
- `docker-networking-images` — SKIP: no new network topology and no third-party image. The prod
  daemon runs OUR image on the EXISTING compose network (`deployment/prod/compose.yaml`), the
  dev daemon is a plain systemd unit on the LAB box.
- `ios-telegram-style` / `webapp-*` / `mobile-form-ux` / `js-performance` /
  `vanilla-js-modern` / `telegram-webapp` — SKIP: no webapp file is touched.
- `tighten-types` / `try-except` — Execute-time audit skills (run by `dev-execute` on the code
  written), not plan-reading skills.

---

## 2. External-API verification ledger (§3 of `dev-plan`)

Every line PROVEN against a current source THIS session (2026-08-06). "installed" = read off the
package in this worktree via `uv run python -c …`.

### Row 1 — aiogram 3.29.1 (Bot API 10.1) · installed

| Item | Verified value |
|---|---|
| version | `aiogram 3.29.1`, `__api_version__ = 10.1` |
| `ChatPermissions.model_fields` | **16**: `can_add_web_page_previews · can_change_info · can_edit_tag · can_invite_users · can_manage_topics · can_pin_messages · can_react_to_messages · can_send_audios · can_send_documents · can_send_messages · can_send_other_messages · can_send_photos · can_send_polls · can_send_video_notes · can_send_videos · can_send_voice_notes` |
| `ChatAdministratorRights.model_fields` | **17**: `can_change_info · can_delete_messages · can_delete_stories · can_edit_messages · can_edit_stories · can_invite_users · can_manage_chat · can_manage_direct_messages · can_manage_tags · can_manage_topics · can_manage_video_chats · can_pin_messages · can_post_messages · can_post_stories · can_promote_members · can_restrict_members · is_anonymous` |
| `SetChatPermissions` | `chat_id · permissions · use_independent_chat_permissions` |
| `SetMessageReaction` | `chat_id · message_id · reaction · is_big` |
| `SetChatMemberTag` | `chat_id · user_id · tag (str \| None)` — **EXISTS in 3.29.1**; `tag=None` clears |
| `CreateChatInviteLink` | `chat_id · creates_join_request · expire_date · member_limit · name` |
| `ApproveChatJoinRequest` / `DeclineChatJoinRequest` | `chat_id · user_id` |
| `MessageReactionUpdated` | `chat · message_id · date · user · actor_chat · old_reaction · new_reaction` |
| `ChatJoinRequest` | `chat · from_user · date · bio · invite_link · user_chat_id · query_id` |
| dispatcher observers | `message_reaction` and `chat_join_request` are BOTH registrable observers (`sorted(Dispatcher().observers)` contains them) |
| `resolve_used_update_types()` | returns ONLY the types with registered handlers (probe: a dispatcher with one `message` handler returns `['message']`) |

### Row 2 — Telegram Bot API `setWebhook` · core.telegram.org, fetched live

- `allowed_updates`: «Specify an empty list to receive all update types except **chat_member,
  message_reaction and message_reaction_count** (default). If not specified, the previous
  setting will be used.» → **passing a list REPLACES the set** (design grill №4 confirmed).
- `message_reaction`: «The bot must be an **administrator** in the chat and must **explicitly
  specify "message_reaction"** in the list of allowed_updates to receive these updates.»
- `chat_join_request` IS in the default set — so once we pass an explicit list it MUST be named
  or the join approver dies silently.
- **In-repo fact:** `main.py:196,235` call `bot.set_webhook(url, secret_token=…, ip_address=…)`
  with NO `allowed_updates` today; `_discover_and_include_features` (`main.py:413`) runs BEFORE
  `_setup_webhook` (`main.py:425`), so `dp.resolve_used_update_types()` sees every router.

### Row 3 — PyroTGFork · PyPI + docs, fetched live 2026-08-06

| Item | Verified value |
|---|---|
| latest release | **2.2.24** (newest; the queue's 2026-05-16 date stands) |
| `requires_python` | `>=3.9` (we run 3.13) |
| yanked | 2.2.19 (`ValueError` MessageEntityFormattedDate) and 2.2.20 (`TypeError … 'unix_time'`) — **pin exactly `==2.2.24`**, never a range |
| client | `Client(name, api_id=…, api_hash=…, workdir=…, session_string=…, in_memory=…, no_updates=…)`; lifecycle `await start()` / `await stop()` or `async with` |
| raw MTProto | `await client.invoke(raw.functions.…)` |
| methods needed | `create_supergroup()` · `promote_chat_member()` · `set_chat_permissions()` · `create_chat_invite_link()` · `export_chat_invite_link()` · `set_chat_title()` · `set_chat_photo()` — all present |
| handlers | `DeletedMessagesHandler` / `on_deleted_messages()`, `RawUpdateHandler` / `on_raw_update()` — both present |
| errors | Pyrogram-family `RPCError` subclasses (`FloodWait` carries `.value` seconds); the daemon catches `RPCError` per command and answers the socket with a typed error — never crashes the process |

**UNVERIFIABLE AT PLAN (explicit flags, §2 LAW):**
- (a) Whether the HIGH-LEVEL `on_deleted_messages` callback carries a usable `chat.id` for a
  SUPERGROUP deletion could not be settled from a current source. **The plan does not depend on
  it** — T4 observes deletions through `on_raw_update` and reads
  `raw.types.UpdateDeleteChannelMessages(channel_id, messages)`, whose field set IS documented.
  A live-fire probe (T7) confirms the shape before the mirror trusts it.
- (b) `channels.updatePinnedForumTopic` on General (topic 1) — UNPROVEN by design §4.7; T7's
  first probe. Failure = cosmetic skip, never a bootstrap abort.
- (c) Every live MTProto call needs the owner-supplied service number + api pair, which exist
  only at Execute (design grill №11). T7 is the live-fire checklist that covers them.

### Row 4 — google-genai (Gemini) · in-repo proven surface

The translator adds NO new client: it takes the SAME `genai.Client` built by
`libs/llm/gemini/client.py::build_gemini_client` (Vertex, service-account ADC,
`HttpRetryOptions(attempts=3, http_status_codes=[408,429,500,502,503,504])` — SDK-NATIVE retry,
never stacked with stamina).

| Item | Proven at |
|---|---|
| call | `await client.aio.models.generate_content(model=…, contents=…, config=…)` | `libs/vision/classifier.py:67` |
| config | `types.GenerateContentConfig(response_mime_type="application/json")` | `libs/vision/classifier.py:62` |
| errors | `google.genai.errors.APIError` — the ONE catch; degrade, never page from the label layer | `libs/vision/classifier.py:70` |
| usage | `resp.usage_metadata` → `libs.llm.gemini.cost.usage_to_cost(usage, model)` → `LlmUsageRecorder.record(...)` | `libs/vision/classifier.py:106-119` |
| model | `settings.gemini_flash_model` = `"gemini-3.5-flash"` (design §2.1's «3.5 Flash») | `libs/core/config.py:114` |
| concurrency | `GEMINI_VISION_SEMAPHORE` exists for vision; the translator gets its OWN module-level `asyncio.Semaphore(4)` (a bare semaphore, the `REVIEW_SEMAPHORE` precedent — NOT a ClaudePool) |
| retry registry | **No new `_EXTERNAL_RETRY_REGISTRY` row** — the row belongs to the CLIENT module (`libs/llm/gemini/client.py`, already listed at `tests/test_rule_guards_drift.py:293`); `gemini_reader.py` and `classifier.py` set the precedent of a consumer module with no row of its own. |

### Row 5 — asyncpg / Postgres · in-repo

`db/migrations/call_bot/` holds **25 files**, highest number **026** (`026_phone_digits_check.sql`).
**The design's `024–026` are TAKEN** → this plan uses **027 / 028 / 029** (C1). Fresh-DB count
`tests/libs/test_migrate_fresh_db.py:77` is `applied == 56` (25 call_bot + 6 potential + 11 lab +
11 conduit + 3 doctor) → becomes **59**.

### Row 6 — structlog / stamina / dishka · unchanged versions, in-repo patterns reused verbatim.

### Row 7 — systemd (dev daemon) · the unit follows the shipped
`tooling/selfheal/systemd/selfheal-saturday.timer` precedent (a service unit, no timer).

### Row 8 — mock server (`tests/mock_server/`) · in-repo, read this session

Routed today (`server.py::_route_method`): sendMessage · sendMessageDraft · deleteMessage ·
deleteMessages · editMessageText · editMessageReplyMarkup · editMessageCaption ·
editMessageMedia · sendPhoto · sendVideo · sendVideoNote · sendMediaGroup · sendDocument ·
createForumTopic · editForumTopic · editGeneralForumTopic · closeForumTopic · reopenForumTopic ·
deleteForumTopic · hideGeneralForumTopic · pinChatMessage · setMyName/Description/
ShortDescription (+ getters) · answerCallbackQuery · getFile · getMe · setMyCommands ·
deleteMyCommands · setWebhook · deleteWebhook · getUpdates · sendChatAction.
**NOT routed and required by this phase:** `setMessageReaction` · `approveChatJoinRequest` ·
`declineChatJoinRequest` · `createChatInviteLink` · `setChatMemberTag`.
The parity drift-lock (`tests/mock_server/tests/test_api_parity_drift.py`) greps
`(\w+\.)?_?bot\.<snake_method>(` across `apps/` + `libs/` and asserts each camelCase name is a
key in the route map — so every new production call MUST land its mock route in the SAME task.

---

## 3. Catalog check (REUSE ledger — §3 of `dev-plan`)

**Cards read (ALL shards, in full, this session):** `cards-lab.md` · `cards-libs.md` ·
`cards-libs-telegram.md` · `cards-libs-flows.md` · `cards-libs-flows-confirm.md` ·
`cards-libs-llm.md` · `cards-libs-models.md` · `cards-libs-repositories.md` ·
`cards-libs-vision.md` · `cards-potential.md` · `cards-doctor.md` · `SKILL.md`.
**Symbol shards grepped:** `docs/system/dry-symbols/` for `room`, `mirror`, `translate`,
`roster`, `permission`, `invite`, `tag` — no component stores rooms, mirrors messages between
groups, translates between languages or drives an MTProto userbot.
**Reuse probe RE-RUN this session** (the design's probe did not cover the plan's new names):
`uv run python -m tooling.dry.probe.reuse_probe "room registry table, room message feed
append-only, mirror message between two groups, translate text between languages adapter,
userbot MTProto daemon, join request approval roster, chat permissions constant drift lock,
member tag by role, per-room language render, twin card surfaces per room"` →
nearest hits are `libs/core/i18n.py` (`current_lang` / `detect_lang` / `lang_preserved`) and the
`libs/models/enums.py` role enums; the 22 repo-wide duplicate families are ALL pre-existing
potential-pipeline flow/picker boilerplate + one `redis_call_state` pair — **none overlaps this
phase**, so no preparatory extraction task is owed.

**REUSED (composed, never re-implemented):**

| Component | Used by | Card |
|---|---|---|
| `libs.telegram.group_sender` | every room post/edit (paced, RetryAfter-absorbing) | cards-libs-telegram |
| `libs.telegram.file_send` (`send_file`, `resolve_kind`, `send_as_photo_or_document`) | mirrored files + card posts | cards-libs-telegram |
| `libs.telegram.media_albums` (`post_file_albums`, `partition_for_albums`) | mirrored albums | cards-libs-telegram |
| `libs.telegram.speech::compose_relayed_speech` | every mirrored human line (icon + bold name + words) | cards-libs-telegram |
| `libs.telegram.board_card` (`topic_jump_button`, `compose_topic_title`, `jump_link`) | twin cards + always-green jump buttons | cards-libs-telegram |
| `libs.topics.topic_service` (`ensure_personal_topic`, `bootstrap_board`) | twin topic creation, General rename | (libs, no card — spec `general-board.md`) |
| `libs.core.uzbek_latin::guard_uzbek_latin` | UZ translator output at the mirror seam | cards-libs |
| `libs.llm.gemini.client::build_gemini_client` + `libs.llm.gemini.cost` | translator transport + cost row | (in-repo, §2 row 4) |
| `libs.llm.usage.LlmUsageRecorder` | translation cost accounting | (in-repo) |
| `apps.lab.features.board.card_ops` | EVERY card post/edit (ast-grep enforced) | cards-lab |
| `apps.lab.features.board.card_dates` | the header date of every room's copy | cards-lab |
| `libs.flows.delivered_refs` + `record_delivered_ref` | unchanged; the mirror does NOT add a second delivery map | cards-libs-flows |
| `libs.telegram.direct_address::is_direct_address` | the narrowed brain entry (T27) | cards-libs-telegram |
| `libs.middleware.feature.topic_group_guard` | unchanged structure, wider inputs | (spec) |

**BUILT NEW (no catalog neighbour — each gets its own card in T32):** `libs/rooms/repo.py` ·
`libs/rooms/feed.py` · `libs/rooms/mirror.py` · `libs/rooms/translator.py` ·
`libs/rooms/roster.py` · `libs/telegram/room_permissions.py` · `tooling/mcp/tg_rooms/`.

---

## 4. Norms & safeguards (invariants that must never break)

1. **Naming.** `RoomRef` · `RoomFeed` · `RoomMirror` · `RoomTranslator` · `GeminiTranslator` ·
   `RoomRoster` · `room_send_surfaces` · `ROOM_MEMBER_PERMISSIONS` · `ROOM_BOT_ADMIN_RIGHTS`.
   Verbs follow the dry glossary: `build_*` / `render_*` for surfaces, `<x>_for_<y>` for maps,
   `ensure_*` for guards.
2. **Typing.** Closed sets are `StrEnum`/`Literal`, never bare `str`: `RoomLanguage = Literal["ru","uz"]`,
   `RoomPlace = Literal["general","girl_topic"]`, `FeedKind = StrEnum{message,edit,reaction,deletion_note}`,
   `AuthorKind = StrEnum{human,bot_mirror,bot_own}`, `OwnerKind = StrEnum{lab,doctor}`.
   Constant collections are `frozenset`; in-process shapes are frozen `@dataclass(slots=True)`;
   I/O boundaries are Pydantic; interfaces are `Protocol`; absence is `| None` — never a sentinel
   string. `mypy --strict` clean on first run; no `Any`, no bare generics.
3. **Logging.** Every new flow: `bound_contextvars(flow_run_id=str(uuid4()))` at entry, an
   INFO `*_started` and a matching `*_completed`, `contact_id`/`send_id`/`room_id` where known,
   `module=lab` for lab-wired code. Names are analytics keys — add, never rename. The park-wide
   pairing guard (`tests/test_rule_guards_drift.py`) and the lab enumeration
   (`tests/apps/lab/test_logging_events.py`) both apply.
4. **Errors.** Handler matrix per `error-handling.md` §2. Mirror seam: a translation failure
   degrades to the ORIGINAL text + `room_mirror_untranslated` at ERROR (error topic) — never
   drop, never block. A twin POST failure pages `room_mirror_post_failed` at ERROR and keeps the
   original standing. A DB feed write failure is the ONE thing that must not lose a human word:
   the feed row is written BEFORE the twin post, so a post failure leaves a recoverable row.
5. **No silent bot failure toward a human** — every refusal a person can trigger shows the exact
   string in the exact shape (message vs toast, queue §12 (3)), with a UZ-branch test.
6. **No hardcoded refusal strings in Claude's lane** — including emoji (queue §11 (4)). Code
   keeps the VERDICT value; the sentence is Claude's.
7. **Secrets.** The userbot session path and the prod bot token NEVER appear in a log line, a
   test fixture, or a repo file. The prod profile blocks `logOut`/`close`/`setWebhook`/
   `getUpdates` IN CODE (queue §15 c1).
8. **Migrations.** Additive only; `lab_partners.group_id`, `lab_sends.topic_thread_id`,
   `lab_sends.board_message_id` and `snapshot.header_message_id` are retired to BACKWARDS-READ
   (no writer after cutover) and dropped in a LATER phase — `database.md` §19 two-deploy.
9. **Ratchets.** `tests/tooling/dry/test_size_ratchets.py` (no new `# noqa` of a ratcheted
   family; an over-cap signature is fixed by extraction or a param bundle, never a suppression)
   and `tests/test_rule_guards_drift.py::test_no_container_get_in_business_code`. A handler that
   would exceed the 5-dep cap (`handlers.md` §2) takes a bundle key like
   `apps/lab/providers/confirm_deps.py::LabConfirmDeps`.
10. **Every lab group edit rides `GroupSender`** — `tests/apps/lab/test_no_direct_group_io.py`
    is the transport lock; the mirror and the room bootstrap obey it.
11. **The card is posted/edited ONLY through `card_ops`** (ast-grep rule
    `use-card-ops-edit-card-caption`).
12. **Timezone.** Every date a human reads is Tashkent via `libs/core/timezone.py`; the feed's
    `created_at` is `timestamptz` (UTC). New rows added to `.claude/rules/timezone.md` ONLY if a
    new human-facing date appears — this phase adds none (the card dates are unchanged).

---

## 5. Clarify log — every ambiguity found at Plan and its resolution

| id | Question | Resolution (binding) |
|---|---|---|
| **C1** | Design §3 says migrations `call_bot/024–026`. | **TAKEN** by `024_phone_limit_10` / `025_phone_digit_lookup` / `026_phone_digits_check`. Use **027 rooms · 028 room_messages · 029 room_send_surfaces**; bump `test_migrate_fresh_db.py` 56 → 59. |
| **C2** | Which migration NAMESPACE? | `call_bot` (not `lab`): `rooms` is generic and the doctor joins it as a VALUE (`owner_kind`), exactly like `lab_partners` (mig `call_bot/019`). |
| **C3** | The allowed-set union needs doctors + nurses, but `apps/lab` may not import `apps/doctor` (`architecture.md`). | The union lives in **`libs/rooms/roster.py`** (`RoomRoster`), reading `lab_partner_operators` + `managers` + `doctor_partners` + `nurses` directly. Both `apps/lab` and (later) `apps/doctor` consume it; no cross-project import. |
| **C4** | Design §4.3 claims echo is impossible via the guard's `is_bot` branch. That branch only sees `Message` — a **reaction** the BOT sets on the twin can come back as a `message_reaction` update. | The mirror's reaction arm DROPS an update whose actor is our bot (`upd.user is not None and upd.user.id == bot.id`, or `actor_chat` is the room itself), logging `room_reaction_echo_dropped` at DEBUG. Pinned by a test that feeds the bot's own reaction and asserts zero `setMessageReaction` calls. |
| **C5** | Which PyroTGFork handler observes a supergroup deletion? | **`on_raw_update`** + `raw.types.UpdateDeleteChannelMessages(channel_id, messages)` — a documented field set. The high-level `on_deleted_messages` is NOT relied upon (§2 row 3 flag a). T7 confirms the shape live before the mirror trusts it. |
| **C6** | Are BOT-authored room texts (a per-file outcome reply, Claude's answer, the collected notice) mirrored? The design only states the rule for human messages and cards. | **YES — both rooms, always.** A bot text visible in one room is posted by CODE into the twin room too, in the twin's language: a code-composed string uses its own `_t` half; a CLAUDE-composed sentence is translated by the SAME `RoomTranslator` (his words, rendered in the reader's language). Anchor = the twin of the message it replies to (`room_messages.mirror_of`). Feed rows: `author_kind='bot_own'` (origin) + `'bot_mirror'` (twin). This satisfies the design's own driver «the mirror must not lie — both rooms identical in meaning» and queue §11 (2). |
| **C7** | A reschedule reuses the SAME card + topic but still writes a NEW `lab_sends` row (queue §9a iii). `room_send_surfaces` is keyed `(send_id, room_id)` — who owns the surfaces after the switch? | **TRANSFER, in one transaction:** `LabRoomsRepository.transfer_surfaces(old_send_id, new_send_id)` re-points every row (thread/board/header ids preserved) and the old send keeps none. Never two live sends pointing at one message id. |
| **C8** | Member-tag words: the owner gave FOUR UZ words («laborant / menejer / shifokor / hamshira») but FIVE RU («лаборант / менеджер / врач / главврач / медсестра»). | Pin UZ chief doctor = **«bosh shifokor»** (13 chars, the standard Uzbek term). Every other word is the owner's verbatim. **🟡 flagged to the owner for veto in the session report** — a veto changes ONE constant + its test. |
| **C9** | `allowed_updates` — how is the list built without killing an unnamed surface? | `allowed_updates=sorted(dp.resolve_used_update_types())` at the ONE `set_webhook` site, computed AFTER router discovery (verified `main.py:413` precedes `main.py:425`). Drift-locked: a test builds the production dispatcher and asserts the resolved set CONTAINS `message`, `edited_message`, `callback_query`, `chat_join_request`, `message_reaction`. |
| **C10** | Does the translator need its own retry? | No. It rides `build_gemini_client`'s SDK-native `HttpRetryOptions` (never stack stamina — `error-handling.md` §4). No new `_EXTERNAL_RETRY_REGISTRY` row (the client module already holds it; `gemini_reader`/`classifier` are the precedent). |
| **C11** | How is a translation call accounted? | `LlmPurpose.TRANSLATE = "translate"` — a NEW member of the existing StrEnum (stored as text, no DB enum), recorded with `provider=GEMINI`, `surface=Surface.LAB_OPERATOR`, `contact_id` when the room line belongs to a girl topic. |
| **C12** | Twin lookup — Redis cache or DB? | **DB only** (`room_messages.mirror_of` + index `(room_id, message_id)`). A Redis cache would be a second source of truth for a fact the feed must hold anyway (design §4.2). |
| **C13** | `place` — enum or text? | TEXT values `general` / `girl_topic`, typed in code as a `Literal` (the `brain_dialogs` precedent, design §2.2). `room_id` is an FK to `rooms.id`, never a parallel text enum. |
| **C14** | What happens to a girl topic that exists in ONE room when the second room's topic creation fails? | `ensure_send_surface` is per-room and idempotent by persisted state (the `IS NULL` gate, F2-27/F2-28 contract). A failed room leaves its `room_send_surfaces` row absent; the watchman sweep (`LabSendWatchmanService`) re-attempts it. The mirror SKIPS a room with no surface row and logs `room_mirror_no_twin_surface` at WARNING — it never posts a girl's line into General. |
| **C15** | Fixes №1–№10 land FIRST and rewrite the card into a rich message, deleting `board_expanded` and the `[📋]` toggle. Several tasks below name those seams. | **T0 is a mandatory reconcile task**: re-grep every seam this plan names, record what moved, and amend the affected task bodies BEFORE writing code. This plan names BEHAVIOUR + symbols, never line numbers, for exactly this reason. |
| **C16** | Does the potential-side manager card lose anything? | No. The manager keeps send/reschedule/close/change-program; only the lab CORRESPONDENCE arms die (thread performer=lab, unread badges, «Ответить/Прочитано» for lab). The DOCTOR arms are untouched (queue §13 C). |
| **C17** | Which language does a Claude answer arrive in? | UZ, as today (`output_language="uz"`, `guard_uzbek_latin` at the engine seam). The RU room receives the translated twin (C6). No brain-bundle change is in this phase's scope. |
| **C18** | Who resolves a speaker's ROLE for `compose_relayed_speech`? | `RoomRoster.role_of(telegram_id, lab_id)` → `SpeakerRole`: `lab_partner_operators` → LAB_OPERATOR · `managers.role == owner` → OWNER · `manager/trainee` → MANAGER · `nurses` → NURSE · `doctor_partners.medical_role == 'chief_doctor'` → CHIEF_DOCTOR · other doctor → DOCTOR. Resolved at WRITE time and stored on the feed row (`speaker_role`), so a later role change never rewrites history. |

**Nothing is left open.** Every row above is decided; C8 is the single owner-veto candidate and
is reported in chat, not blocking.

---

## 6. Task graph

Stages are the design's S0–S6. `[P]` = truly independent of every other `[P]` in the same stage.

```
T0  reconcile (blocks everything)
S0  T1[P] permissions constants   T2[P] pyrotgfork pin+smoke   T3 daemon   T4 MCP   T5 units   T6 live-fire checklist
S1  T7 mig 027 rooms+repo   T8 mig 028 feed   T9 mig 029 surfaces   T10 registry rework
S2  T11 roster   T12 arrival role gate   T13 General opens   T14 per-room language   T15 join+tags
S3  T16 surfaces per room   T17 repaint-all-copies   T18 twin links   T19 reschedule reuse
S4  T20 translator   T21 mirror core   T22 edits+reactions+allowed_updates   T23 deletions   T24 bot-text twins   T25 mock parity
S5  T26 narrow brain entry   T27 Claude's two jobs   T28 relay teardown (C)   T29 sweep removal
S6  T30 consumer sweep + deletions (B)   T31 docs + cards + logging registry   T32 full green
```

Dependencies: T0 → everything · T7 → T8 → T9 → T10 → (T11…T19) · T7 → T15 (the invite link is a
`rooms` column) · T11 → T15 (the roster decides approve/decline) · T9+T10 → T16 → T17 → T18 ·
T9 → T19 · T20 → T21 → T22/T24 · T3 → T23 · T15+T21+T22 → T25 (the parity lock can only go red
once the production calls exist) · T28 AFTER T26/T27 (unwire only what nothing needs) · T30
AFTER T28/T29 (the queue §13 C→B order is load-bearing) · T31/T32 last.
**Not `[P]`:** anything that resolves the Dishka container depends on every task that creates the
files a provider constructor reads (DI §6 trap, repair 89) — T10 resolves the real graph, so it
is never `[P]` against T7–T9.

**Per-task run commands (the norm, so each task body does not repeat it):**
`uv run pytest <the task's named test path> -q` at every TDD step, then
`uv run pytest tests/ ` (full suite) before the task's commit. A task is DONE only with both
green; `uv run mypy apps libs main.py` must stay at ZERO after every task that touches
`apps/`/`libs/`.

**Per-task rollback (the norm):** every task is ONE commit and reverts cleanly with
`git revert <sha>`; the three migrations are the exception — an applied migration is never
edited (`database.md` §18), so a wrong shape is fixed by a NEW migration. Review the DDL before
committing T7/T8/T9.

**E2E marker norm:** every NEW E2E test module carries
`pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]` and NO
`xdist_group` (`testing.md` §19, drift-locked by
`tests/test_rule_guards_drift.py::test_e2e_modules_carry_timeout_mark`).

**Boundary guards this phase MUST keep green (check each in the task that touches its package):**
`tests/apps/lab/test_no_direct_group_io.py` (every lab group send/edit rides `GroupSender`) ·
`tests/libs/telegram/test_file_send_guard.py` (no hardcoded single-kind send of a stored id) ·
`tests/apps/lab/features/board/test_card_parse_mode_boundary.py` (the card-HTML vs plain-site
boundary — a NEW bot-text send site must be classified there, T21/T24) ·
`tests/libs/middleware/test_content_filter_drift.py` (unchanged — no new `waiting_*` state) ·
`tests/tooling/dry/test_size_ratchets.py` + `tests/test_skill_size_drift.py` (the 250-line house
cap on any card shard T31 adds).

---

## 7. Tasks

### T0 — Reconcile with the post-fixes tree (NO code)

**Why:** fixes №1–№10 land before this phase and rewrite the card render, delete
`board_expanded` + the `[📋]` toggle, and change `_sync_card`'s twin rule (queue §7/§10).

**Steps**
1. `git log --oneline -30 -- apps/lab libs/telegram libs/flows` — read what the fixes changed.
2. Re-grep each symbol this plan names:
   `grep -rn "force_uz\|no_writing_here\|flood_wait\|board_expanded\|_sync_card\|topic_jump_button\|status_glyph\|ClosedGlyph\|RelayDutyCheck\|LabOverdueTopicSource\|cancelled_by_manager" apps/ libs/ --include=*.py`.
3. Record every DIVERGENCE from this plan's assumptions in a new
   `## T0 reconcile` block appended to THIS file, naming the task ids affected.
4. If a fix already deleted something this plan deletes → mark that step «already done» and keep
   the grep proof.

**DoD:** the reconcile block exists in this plan with either «no divergence» or a per-task list;
no code was changed. **Risk/rollback:** none (documentation only).

---

### T1 [P] — `libs/telegram/room_permissions.py` + drift-locks

**Files:** NEW `libs/telegram/room_permissions.py`; NEW
`tests/libs/telegram/test_room_permissions.py`.

**Interfaces**
```python
ROOM_MEMBER_PERMISSIONS: Final[ChatPermissions]   # all 16 fields named explicitly
ROOM_BOT_ADMIN_RIGHTS: Final[ChatAdministratorRights]  # all 17 named; 7 True
USE_INDEPENDENT_CHAT_PERMISSIONS: Final[bool] = True
```
ON (queue §16 (4)): `can_send_messages · can_send_photos · can_send_videos ·
can_send_documents · can_send_audios · can_send_voice_notes · can_send_video_notes ·
can_react_to_messages · can_send_other_messages · can_add_web_page_previews`.
OFF: `can_send_polls · can_edit_tag · can_change_info · can_invite_users · can_pin_messages ·
can_manage_topics`.
Bot admin TRUE (queue §16 (5)): `can_manage_chat · can_delete_messages · can_pin_messages ·
can_manage_topics · can_restrict_members · can_invite_users · can_manage_tags`; every other
field explicitly `False`.

**TDD**
1. Write `tests/libs/telegram/test_room_permissions.py`:
   - `test_member_permission_field_set_matches_aiogram` — `set(ROOM_MEMBER_PERMISSIONS.model_fields_set) == set(ChatPermissions.model_fields)` (a 17th switch reds).
   - `test_admin_right_field_set_matches_aiogram` — same against `ChatAdministratorRights`.
   - `test_pinning_is_off_for_humans` — `ROOM_MEMBER_PERMISSIONS.can_pin_messages is False`
     (queue §16 (7): the assertion IS the decision).
   - `test_topic_management_is_off_for_humans`, `test_invites_are_off_for_humans`,
     `test_tag_editing_is_off_for_humans`.
   - `test_bot_holds_exactly_seven_rights` — the True-valued names equal the frozen 7-name set.
   - `test_reactions_are_on` — `can_react_to_messages is True` (without it nobody can react and
     the mirror has nothing to mirror).
2. Run `uv run pytest tests/libs/telegram/test_room_permissions.py` → **FAIL** (ImportError:
   module does not exist — the exempt trivially-red case).
3. Write the module. Re-run → PASS.
4. `uv run pytest tests/libs/telegram/ -q` → green.
5. Commit: `feat(lab-two-rooms): T1 room permission constants + the 17th-switch drift-lock`.

**DoD:** `ROOM_MEMBER_PERMISSIONS.model_fields_set` has exactly 16 names; adding a fake 17th
field to a copy makes `test_member_permission_field_set_matches_aiogram` red (verify by hand
once, do not commit the fake).
**Risk/rollback:** pure constants, no runtime consumer yet — revert the file.

---

### T2 [P] — Pin PyroTGFork + its own smoke test

**Files:** `pyproject.toml` (dependency `pyrotgfork==2.2.24`), `uv.lock`; NEW
`tests/tooling/mcp/tg_rooms/test_pyrotgfork_smoke.py`.

**Steps**
1. `uv add "pyrotgfork==2.2.24"` — EXACT pin (2.2.19/2.2.20 were yanked; §2 row 3).
2. Smoke test (no network, no session):
   - imports `from pyrogram import Client, raw` and asserts `Client` is constructible with
     `in_memory=True, api_id=1, api_hash="x", no_updates=True` WITHOUT connecting;
   - asserts `raw.functions.channels.ToggleForum` and
     `raw.functions.channels.UpdatePinnedForumTopic` exist (the two raw calls T3 needs);
   - asserts `raw.types.UpdateDeleteChannelMessages` exists and its `__slots__`/annotations
     carry `channel_id` and `messages` (C5's contract).
3. Run → PASS. Commit: `build(lab-two-rooms): T2 pin pyrotgfork==2.2.24 + its smoke test`.

**DoD:** `uv run pytest tests/tooling/mcp/tg_rooms/test_pyrotgfork_smoke.py -q` green;
`grep -n "pyrotgfork" pyproject.toml` shows `==2.2.24`.
**Risk:** a yanked/broken release — the smoke test is the belt; rollback = drop the dependency.

---

### T3 — The userbot daemon (`tooling/mcp/tg_rooms/daemon/`)

**Files (NEW):** `tooling/mcp/tg_rooms/__init__.py` · `daemon/__init__.py` · `daemon/config.py`
(profile: api id/hash, session path, socket path, DSN — all from env, NEVER a repo file) ·
`daemon/protocol.py` (frozen request/response dataclasses + JSON codec) ·
`daemon/commands.py` (the command table) · `daemon/observer.py` (deletion observer) ·
`daemon/main.py` (entrypoint). Tests under `tests/tooling/mcp/tg_rooms/`.

**Interfaces**
```python
type CommandName = Literal["create_room_pair","set_permissions","promote_bot",
                           "pin_general","rename_room","set_room_photo","ping"]

@dataclass(frozen=True, slots=True)
class Command:  name: CommandName; args: Mapping[str, object]
@dataclass(frozen=True, slots=True)
class Reply:    ok: bool; result: Mapping[str, object] | None; error: str | None

class UserbotPort(Protocol):           # the fake the tests drive
    async def create_supergroup(self, title: str) -> int: ...
    async def toggle_forum(self, chat_id: int) -> None: ...
    async def promote_bot(self, chat_id: int, bot_id: int) -> None: ...
    async def set_permissions(self, chat_id: int) -> None: ...
    async def pin_general(self, chat_id: int) -> bool: ...   # False = cosmetic skip
    async def set_title(self, chat_id: int, title: str) -> None: ...
    async def set_photo(self, chat_id: int, path: str) -> None: ...
```
`daemon/main.py` = `asyncio.start_unix_server(handler, path=socket_path)`; one strong-ref task
set; `SIGTERM`/`SIGINT` → graceful stop (`await client.stop()`); heartbeat every 60 s writing
`room_daemon_heartbeat` INFO and paging `room_daemon_silent` at ERROR if the client is not
connected.
**ERROR-SURFACING (the daemon runs OUTSIDE the bot process, so nothing forwards for it):**
`daemon/main.py` calls `setup_telegram_error_handler(bot, settings.error_topic_group_id,
settings.error_topic_id)` on its OWN aiogram `Bot` at startup, so every `logger.error` /
`logger.exception` in the daemon reaches the same error topic as the bot's
(`error-handling.md` §3 — «a tool running OUTSIDE the bot process attaches the handler itself»).
A daemon whose error topic is unreachable still logs to stdout/journald — it never dies silently. Errors: every command body is wrapped in `except RPCError as exc: return
Reply(ok=False, error=f"{type(exc).__name__}: {exc}")` — the process never dies on one command.
`FloodWait` is re-raised as a typed error carrying `.value` so the MCP can tell the owner how
long to wait.

**Deletion observer (C5):** `@client.on_raw_update()` → if
`isinstance(update, raw.types.UpdateDeleteChannelMessages)`: resolve `chat_id = -100{channel_id}`,
look each message id up in `room_messages`, stamp `deleted_at`, read the twin via `mirror_of`,
delete the twin with the userbot's own creator rights, log
`room_deletion_mirrored` INFO (`*_started`/`*_completed` pair). A message id not in the feed is
ignored at DEBUG (`room_deletion_unknown_message`).

**TDD**
1. `tests/tooling/mcp/tg_rooms/test_protocol.py` — round-trip encode/decode; an unknown command
   name yields `Reply(ok=False, error="unknown command: …")`. RED (no module) → write → PASS.
2. `tests/tooling/mcp/tg_rooms/test_commands.py` — a `FakeUserbot` implementing `UserbotPort`;
   assert `create_room_pair` calls create→toggle_forum→promote_bot→set_permissions→pin_general
   IN THAT ORDER for BOTH titles, and that a `pin_general` returning False still yields
   `ok=True` (cosmetic skip, design §4.7). RED → write → PASS.
3. `tests/tooling/mcp/tg_rooms/test_observer.py` — feed a synthetic
   `UpdateDeleteChannelMessages` into the observer with a stub feed; assert the feed row is
   marked and the twin delete is requested exactly once; assert an unknown id is a no-op.
4. `tests/tooling/mcp/tg_rooms/test_socket.py` — start the server on a `tmp_path` socket, send a
   `ping`, assert `Reply(ok=True)`; assert a malformed line answers `ok=False` and the server
   stays up.
5. Full suite green. Commit: `feat(lab-two-rooms): T3 tg_rooms userbot daemon (socket + commands + deletion observer)`.

**DoD:** every test above green; `grep -rn "session" tooling/mcp/tg_rooms | grep -i log` returns
nothing (no session path is ever logged).
**Risk:** the live MTProto half is unproven until T6 — the fake port is explicitly NOT proof
(`process.md` LIVE-FIRE rule). **Rollback:** the daemon has no consumer until T4.

---

### T4 — The `tg_rooms` MCP server

**Files (NEW):** `tooling/mcp/tg_rooms/server.py` (stdio MCP) · `profiles.py` (dev/prod
quadruple: api creds + session + bot token + DSN) · `ops_prod.py` (the FIXED parameterised ssh
ops) · `guard.py` (forbidden prod-token calls). Tests under `tests/tooling/mcp/tg_rooms/`.

**Tools (queue §15 (3) names kept):** `bootstrap_lab` · `add_manager` · `deactivate_manager` ·
`add_lab_operator` · `remove_lab_operator` · `sync_group_members` · `rename_room` ·
`set_room_photo`. Every tool takes `profile: Literal["dev","prod"]` — **never defaulted**.

**Rules**
- `bootstrap_lab(profile, lab_id, title_uz, title_ru)` — titles are the OWNER's words, never
  derived from the lab name (queue §15 (2)). It calls the daemon's `create_room_pair`, then
  writes the two `rooms` rows and returns BOTH invite links.
- `add_*` writes the DB row and returns the room LINK — it never adds anybody to a group
  (queue §15 (3)/§6).
- `remove_*`/`deactivate_*` kick via the daemon AND write the DB row.
- `sync_group_members` reports BOTH directions: a stranger in the room, and a roster member who
  has not joined.
- **First-call-on-a-fresh-environment rule (queue §14):** every tool pings the daemon socket
  first and fails with «userbot daemon is not running — start `<unit>`», never an obscure
  timeout.
- `guard.py` blocks `logOut` / `close` / `setWebhook` / `getUpdates` on the PROD bot token in
  CODE, and logs every prod-targeted call (`tg_rooms_prod_call` INFO).
- Prod DB writes go through `ops_prod.py`'s FIXED parameterised operations over the existing
  ssh host `prod` — **never a SQL string assembled at runtime** (queue §15 c2).
- Registration is LOCAL scope only (`~/.claude.json`) — never a committed `.mcp.json`
  (queue §5a i). The plan does NOT add such a file; the runbook (T31) tells the owner the
  command.

**TDD**
1. `test_profiles.py` — a missing `profile` argument is a tool ERROR, not a default;
   dev and prod profiles share NO field value (assert on a fixture pair).
2. `test_guard.py` — each of the four forbidden methods raises `ForbiddenProdCall`; a permitted
   call passes. RED → write → PASS.
3. `test_ops_prod.py` — every op is a parameterised statement: assert each SQL constant contains
   `$1` and that no op body contains an f-string interpolation (source-grep the module for
   `f"` inside the SQL constants).
4. `test_tools.py` — with a fake daemon socket: `bootstrap_lab` writes exactly two `rooms` rows
   (one per language) and returns two links; a down socket yields the «daemon is not running»
   message.
5. Commit: `feat(lab-two-rooms): T4 tg_rooms MCP (profiles, tools, prod guardrails)`.

**DoD:** all tests green; `grep -rn "\.mcp\.json" tooling/mcp/tg_rooms` empty; the estate seeder
never registers `tooling/mcp/**` (verify: `grep -n "tooling/mcp" tooling/selfheal/seed_estate.py`
shows the exclusion, or add it in this task if absent — queue §5a).
**Risk:** a prod-targeted mistake. **Rollback:** the MCP is owner-invoked and has no automatic
caller; deleting the directory removes it entirely.

---

### T5 — Deployment units (dev systemd · prod compose)

**Files:** NEW `tooling/mcp/tg_rooms/systemd/tg-rooms-daemon.service` (dev, LAB box);
`deployment/prod/compose.yaml` (+ a `tg-rooms-daemon` service); NEW
`deployment/prod/Dockerfile.tg-rooms` if the prod daemon needs its own image, otherwise reuse
the app image with a different CMD (prefer reuse).

**Rules:** exec-form CMD · `init: true` · `restart: unless-stopped` ·
`stop_grace_period: 30s` · named volume for the session dir · `x-logging` rotation ·
`deploy.resources.limits` (memory 512M) · env from the prod env file, never baked.

**TDD:** `tests/deployment/test_tg_rooms_units.py` — parse the compose file (`yaml.safe_load`)
and assert: the service exists, `restart` is `unless-stopped`, a named volume is mounted at the
session path, logging options carry `max-size`, and the command is a LIST (exec form). Parse the
systemd unit and assert `Restart=always` + `ExecStart` points at the daemon entrypoint.
RED → write → PASS. Commit: `feat(lab-two-rooms): T5 daemon units (dev systemd + prod compose)`.

**DoD:** the test is green; nothing is deployed (deploy is the owner's ask, `process.md`).

---

### T6 — LIVE-FIRE probe checklist (Execute-time, owner prerequisites)

**Not code — a checklist executed on the DEV rooms with the owner's service number.**
Blocking prerequisites (design grill №11, raise as 🔴 at Execute START, not before): two service
numbers · two my.telegram.org api pairs · prod secret placement.

| # | Probe | Pass condition |
|---|---|---|
| 1 | `channels.toggleForum` on a fresh dev supergroup | Topics ON, no participant-count error (queue §15 (4i)) |
| 2 | `channels.updatePinnedForumTopic` on General (topic 1) | pinned, OR a clean error → cosmetic skip recorded (design §4.7) |
| 3 | Human deletes a message in a dev room | `UpdateDeleteChannelMessages` arrives with the room's `channel_id` and the message id (C5 contract) |
| 4 | Bot promoted with the 7 rights; `setChatPermissions` written with `use_independent_chat_permissions=True` | `getChat` shows exactly the 16-switch set |
| 5 | Join by link → `chat_join_request` reaches the bot | approve/decline both work; a tag is stamped |
| 6 | A reaction in room A | appears on the twin in room B; the bot's own reaction does NOT loop (C4) |

**DoD:** each row has a recorded outcome (pass / cosmetic-skip / blocked) pasted into the
hand-off. A green fake-port test is explicitly NOT a substitute (`process.md` LIVE-FIRE rule).

---

### T7 — Migration 027 `rooms` + `libs/rooms/repo.py`

**Files:** NEW `db/migrations/call_bot/027_rooms.sql` · NEW `libs/rooms/__init__.py` ·
`libs/rooms/repo.py` · NEW `tests/libs/rooms/test_rooms_repo.py`; EDIT
`tests/libs/test_migrate_fresh_db.py` (56 → 59 lands in T9 with the last migration — see DoD).

**Schema (design §4.1)**
```sql
CREATE TABLE call_bot.rooms (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_kind  text   NOT NULL,               -- 'lab' today, 'doctor' later
    owner_id    bigint NULL,                   -- lab_partners.id for owner_kind='lab'
    language    text   NOT NULL,               -- 'ru' | 'uz'
    group_id    bigint NOT NULL UNIQUE,
    invite_link text   NULL,
    is_active   boolean NOT NULL DEFAULT true,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_rooms_owner ON call_bot.rooms (owner_kind, owner_id);
```
(`group_id` is already UNIQUE — no second index; `database.md` §1 is satisfied by the unique
constraint's implicit index.)

**Interfaces**
```python
@dataclass(frozen=True, slots=True)
class RoomRef: room_id: int; group_id: int; language: RoomLanguage

class RoomsRepository:
    async def active_for(self, owner_kind: OwnerKind) -> list[RoomRow]: ...
    async def by_group_id(self, group_id: int) -> RoomRow | None: ...
    async def create(self, *, owner_kind, owner_id, language, group_id) -> int: ...
    async def set_invite_link(self, room_id: int, link: str) -> None: ...
```

**TDD** (real Postgres per `testing.md` §11)
1. `test_rooms_repo.py::test_create_and_read_back_a_room_pair` — RED (no table) → migration +
   repo → PASS.
2. `::test_group_id_is_unique` — a second row with the same `group_id` raises
   `asyncpg.UniqueViolationError`.
3. `::test_by_group_id_returns_none_for_an_unknown_chat`.
4. `::test_active_for_skips_inactive_rooms`.
Commit: `feat(lab-two-rooms): T7 mig 027 rooms + RoomsRepository`.

**DoD:** `uv run pytest tests/libs/rooms -q` green; `psql` on the test DB shows the table with
the two indexes. **Rollback:** a NEW migration would be needed to drop it — so verify the shape
in review BEFORE committing (`database.md` §18: never edit an applied migration).

---

### T8 — Migration 028 `room_messages` + `libs/rooms/feed.py`

**Files:** NEW `db/migrations/call_bot/028_room_messages.sql` · `libs/rooms/feed.py` ·
`tests/libs/rooms/test_room_feed.py`.

**Schema (design §4.2 verbatim, typed)**
`id` identity PK · `room_id bigint NOT NULL REFERENCES call_bot.rooms(id)` · `place text` ·
`contact_id bigint NULL` · `send_id bigint NULL` · `thread_id bigint NULL` ·
`message_id bigint NOT NULL` · `author_id bigint NOT NULL` · `author_kind text` ·
`speaker_role text NULL` · `lang text` · `text text` · `file_row_id bigint NULL REFERENCES
call_bot.files(id)` · `telegram_file_id text NULL` · `reply_to_message_id bigint NULL` ·
`mirror_of bigint NULL REFERENCES call_bot.room_messages(id)` · `kind text` ·
`revises bigint NULL REFERENCES call_bot.room_messages(id)` · `deleted_at timestamptz NULL` ·
`created_at timestamptz NOT NULL DEFAULT now()`.
Indexes: `(room_id, message_id)` · `mirror_of` · `(contact_id, created_at DESC)` ·
`(send_id, created_at)` · `room_id` (FK, `database.md` §1).

**Interfaces**
```python
class RoomFeed:
    async def append(self, row: FeedRow) -> int: ...
    async def twin_of(self, room_id: int, message_id: int) -> FeedRow | None: ...   # via mirror_of, both directions
    async def by_message(self, room_id: int, message_id: int) -> FeedRow | None: ...
    async def mark_deleted(self, room_id: int, message_id: int) -> FeedRow | None: ...  # the ONE permitted UPDATE
    async def rows_for_room(self, room_id: int, *, after_id: int = 0, limit: int = 500) -> list[FeedRow]: ...
```

**TDD**
1. `::test_append_returns_an_id_and_reads_back` — RED → PASS.
2. `::test_twin_lookup_resolves_both_directions` — original→mirror AND mirror→original.
3. `::test_an_edit_row_preserves_the_previous_version` — the `revises` row exists and the older
   row is UNCHANGED (the owner's history rule, queue §11 (7)).
4. `::test_mark_deleted_stamps_and_never_erases` — `deleted_at` set, `text` intact.
5. `::test_reconstruction_rebuilds_both_rooms` — write a 6-message conversation across two rooms
   and assert `rows_for_room` returns each room's lines in order with their twins resolvable
   (the design's own success criterion).
6. `::test_a_file_row_links_to_files_not_a_copy` — `file_row_id` FK is set, no bytes stored.
Commit: `feat(lab-two-rooms): T8 mig 028 room_messages + RoomFeed`.

**DoD:** all six green; `grep -n "bytea\|BYTEA" db/migrations/call_bot/028_room_messages.sql`
empty (the feed REFERENCES capture, never duplicates it — design §4.2).

---

### T9 — Migration 029 `room_send_surfaces` + repository

**Files:** NEW `db/migrations/call_bot/029_room_send_surfaces.sql` ·
`apps/lab/repositories/lab_rooms_repo.py` · `tests/apps/lab/repositories/test_lab_rooms_repo.py`;
EDIT `tests/libs/test_migrate_fresh_db.py` (`applied == 56` → `59`, comment updated with the
three new files).

**Schema (design §4.5)**
```sql
CREATE TABLE call_bot.room_send_surfaces (
    send_id           bigint NOT NULL REFERENCES call_bot.lab_sends(id) ON DELETE CASCADE,
    room_id           bigint NOT NULL REFERENCES call_bot.rooms(id),
    thread_id         bigint NULL,
    board_message_id  bigint NULL,
    header_message_id bigint NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (send_id, room_id)
);
CREATE INDEX idx_room_send_surfaces_room ON call_bot.room_send_surfaces (room_id);
CREATE INDEX idx_room_send_surfaces_thread ON call_bot.room_send_surfaces (room_id, thread_id);
```
**Apply-order proof (BLAST-GREP b):** 029 FKs `call_bot.lab_sends`, which lives in the **`lab`**
namespace. `db/migrate.py` pins namespace order — **verify before writing**:
`grep -n "NAMESPACES\|namespace" db/migrate.py`. If `call_bot` runs BEFORE `lab` on a fresh DB,
this table MUST move to `db/migrations/lab/012_room_send_surfaces.sql` instead (same DDL, same
tests, `applied` becomes 59 either way). **The fresh-DB test is the proof** — it runs migrations
on an empty database, so a wrong namespace goes RED there, not in production.

**Interfaces**
```python
class LabRoomsRepository:
    async def surfaces_for(self, send_id: int) -> list[SendSurface]: ...
    async def upsert_surface(self, send_id: int, room_id: int, **ids) -> None: ...
    async def transfer_surfaces(self, old_send_id: int, new_send_id: int) -> int: ...  # C7
```

**TDD**
1. `::test_surface_rows_are_unique_per_send_and_room` — a second upsert UPDATES, never inserts.
2. `::test_transfer_moves_every_row_to_the_new_send` — ids preserved, old send left with zero
   rows, ONE transaction.
3. `::test_cascade_delete_with_the_send`.
4. `tests/libs/test_migrate_fresh_db.py` — run it; it must be GREEN at 59.
Commit: `feat(lab-two-rooms): T9 mig 029 room_send_surfaces + repo`.

**DoD:** `uv run pytest tests/libs/test_migrate_fresh_db.py tests/apps/lab/repositories -q` green.

---

### T10 — Registry rework: `LabConfig.rooms`, filters, chat→room resolution

**Files:** `apps/lab/config.py` · `apps/lab/providers/lab.py` · `apps/lab/features/board/filters.py` ·
`apps/lab/features/board/__init__.py` · `apps/lab/features/dialog/__init__.py` ·
`apps/lab/features/dialog/runner.py` (`_cfg_for_chat`) · NEW `libs/providers/rooms.py`; EDIT
`libs/providers/__init__.py::get_libs_providers` (MANUAL list — DI §6).

**Interfaces**
```python
@dataclass(frozen=True, slots=True)
class LabConfig:
    lab_id: int
    name: str
    rooms: Mapping[RoomLanguage, RoomRef]      # replaces group_id / language
    @property
    def group_ids(self) -> frozenset[int]: ...
    def room_for_chat(self, chat_id: int) -> RoomRef | None: ...
def registry_from_partners(rows, room_rows) -> LabRegistry: ...
```
`LabProvider.registry` joins `rooms` (owner_kind='lab') to `lab_partners`; a lab with NO room
rows yields NO entry (an unbound bot routes nothing — the shipped empty-registry behaviour).
`LabGroupFilter` takes the union of every lab's `group_ids`. `_cfg_for_chat` becomes
`_cfg_and_room_for_chat(registry, chat_id) -> tuple[LabConfig, RoomRef] | None`.

**BLAST-GREP (mandatory before coding):**
`grep -rn "cfg.group_id\|\.group_id" apps/lab libs/lab_link tests/apps/lab --include=*.py` —
EVERY hit is either repointed to a `RoomRef` or explicitly kept (a call that genuinely means
«the room this update came from»). List them in the commit body.
`grep -rn "LabConfig(" apps/ tests/ --include=*.py` — every construction site (test fixtures
included) gains `rooms=`.
Container sites: `grep -rn "make_async_container\|get_libs_providers" main.py tests/ --include=*.py`.

**TDD**
1. `tests/apps/lab/test_config_rooms.py::test_registry_builds_a_two_room_lab` — RED → PASS.
2. `::test_room_for_chat_resolves_each_language`.
3. `::test_a_lab_without_rooms_is_absent_from_the_registry`.
4. `tests/apps/lab/features/board/test_filters.py::test_group_filter_accepts_both_rooms`.
5. Container smoke: `tests/apps/lab/providers/test_providers.py` — resolve `dict[int, LabConfig]`
   from the real provider graph against a seeded DB.
Commit: `feat(lab-two-rooms): T10 rooms registry — a lab is a PAIR of rooms`.

**DoD:** full suite green; no production symbol reads `LabConfig.group_id` any more
(`grep -rn "cfg\.group_id" apps/ libs/ --include=*.py` empty).
**Risk:** the widest blast radius in the phase. **Rollback:** this task is one commit; revert it
and T11+ do not start.

---

### T11 — `libs/rooms/roster.py` — the union resolver (C3, C18)

**Files:** NEW `libs/rooms/roster.py` · `tests/libs/rooms/test_roster.py`; EDIT
`apps/lab/features/board/__init__.py::_make_is_allowed`.

**Interfaces**
```python
class RoomRoster:
    async def is_allowed(self, lab_id: int, telegram_id: int) -> bool: ...
    async def role_of(self, lab_id: int, telegram_id: int) -> SpeakerRole | None: ...
    async def members(self, lab_id: int) -> list[RosterMember]: ...   # sync_group_members
```
Sources: `lab_partner_operators` (LAB_OPERATOR) · `managers` where `is_active` and
`role IN ('manager','trainee')` (MANAGER) or `role='owner'` (OWNER) · `doctor_partners` where
`is_active` (CHIEF_DOCTOR when `medical_role='chief_doctor'`, else DOCTOR) · `nurses` where
`is_active` (NURSE). ONE query with `UNION ALL`, never four round-trips (N+1,
`postgres-patterns` §5).

**TDD**
1. `::test_lab_operator_of_this_lab_is_allowed` / `::test_operator_of_another_lab_is_refused`
   (per-lab isolation, queue §12 (5)).
2. `::test_manager_doctor_nurse_are_allowed`, `::test_inactive_manager_is_refused`,
   `::test_stranger_is_refused`.
3. `::test_role_of_maps_every_source_to_its_speaker_role` — parametrized over the six roles.
4. `::test_one_query_per_check` — assert the repo issues exactly one `fetch` (spy on the pool).
5. `tests/apps/lab/features/board/test_access.py::test_guard_admits_a_doctor_now` — the guard's
   own path through `_make_is_allowed`.
Commit: `feat(lab-two-rooms): T11 the room roster — one allowed set for four professions`.

**DoD:** the five test groups green; `_make_is_allowed` no longer queries
`LabPartnersRepository` directly for membership (it delegates to `RoomRoster`).

---

### T12 — The arrival pair's OPERATOR gate (queue §12 (4)/(5))

**Files:** `apps/lab/features/board/handlers.py` (`on_arrive`, `on_no_show`, and their `_OK`
twins) · `libs/templates/topic_group.py` (NEW `only_operator_presses()`) ·
`tests/apps/lab/features/board/test_arrival_gate.py`.

**Rule (two-step, queue §12 (4)):** membership first (the guard already refuses a stranger with
`no_access()` as a TOAST — verified `topic_group_guard.py:88`), then the operator test:
`LabPartnersRepository.is_operator(user_id, lab_id)`. A doctor/manager/nurse pressing the
arrival pair gets `only_operator_presses()` = `_t(ru="🔴 Эту кнопку нажимает только лаборант",
uz="🔴 Bu tugmani faqat laborant bosadi")` as a TOAST.

**TDD**
1. `::test_lab_operator_may_press_arrive` (green path unchanged).
2. `::test_doctor_pressing_arrive_gets_the_operator_toast` — asserts the EXACT string AND the
   shape (`answerCallbackQuery`, `show_alert=False` — never a message).
3. `::test_stranger_pressing_arrive_gets_no_access` — the guard's string, one toast only.
4. `::test_operator_of_lab_a_cannot_mark_arrival_on_lab_b` (per-lab isolation).
5. `::test_uz_branch` — `_lang_var.set("uz")` renders the UZ half (`templates.md` §11).
Commit: `feat(lab-two-rooms): T12 only a lab operator presses the arrival pair`.

**DoD:** the five tests green; `grep -n "is_operator" apps/lab/features/board/handlers.py` shows
the gate on BOTH `ARRIVE`/`NO_SHOW` and their confirm twins (a confirm press must not bypass it).

---

### T13 — General opens for talk; `no_writing_here` + `flood_wait` die

**Files:** `libs/middleware/feature/topic_group_guard.py` (delete the General-is-cards-only
branch) · `libs/templates/topic_group.py` (delete `no_writing_here` + `flood_wait`) ·
`apps/lab/features/board/handlers.py` (delete the `TelegramRetryAfter` catch in `on_topic` —
which dies wholly in T16 anyway) · tests.

**Care:** the guard is SHARED with the doctor surface. The General branch must become
configurable, not deleted for everyone: `TopicGroupGuard(..., board_topic_id=…,
general_is_cards_only: bool = True)` — the LAB passes `False`, the doctor keeps `True`.
Verify the doctor's construction sites first:
`grep -rn "TopicGroupGuard(" apps/ libs/ --include=*.py`.

**TDD**
1. `tests/libs/middleware/test_topic_group_guard.py::test_general_talk_is_allowed_when_not_cards_only`
   — an allowed human message in General reaches the handler (RED first).
2. `::test_general_stays_cards_only_for_the_doctor` — the doctor's construction still deletes.
3. `::test_service_plaques_are_still_deleted_in_both_modes`.
4. `::test_stranger_in_general_still_gets_no_access`.
5. `grep -rn "no_writing_here\|flood_wait" apps/ libs/ tests/ --include=*.py` → only the removals.
Commit: `feat(lab-two-rooms): T13 General becomes a room — cards-only mode is now per surface`.

**DoD:** the greps are empty for production; the doctor's guard tests are untouched and green.

---

### T14 — Language follows the ROOM (every `force_uz()` pin)

**Files:** `apps/lab/features/board/render.py` (`force_uz` → `force_lang(language)`, keep a thin
`force_uz()` only if a caller genuinely has no room) · every call site.

**Count correction (measured this session, not recalled):** queue §12 (2) names EIGHT
`force_uz()` pins — those are the RENDER pins. `grep -rn "force_uz()" apps/lab --include=*.py`
returns **31** call sites today (renders + handler/service hoists + the dialog surface).
Plan for 31, not 8; the executor re-counts at T0 because the fixes may add or remove some.

**Rule:** every render entrypoint receives the `RoomRef` (or its `language`) from the resolved
chat and calls `force_lang(room.language)`. No render may read a global language.

**BLAST-GREP:** `grep -rn "force_uz()" apps/ libs/ tests/ --include=*.py` — EVERY hit is either
repointed or justified in the commit body.

**TDD**
1. `tests/apps/lab/features/board/test_room_language.py::test_board_card_renders_ru_in_the_ru_room`
   — RED → PASS.
2. `::test_board_card_renders_uz_in_the_uz_room`.
3. `::test_topic_title_follows_the_room` (both languages).
4. `::test_a_toast_follows_the_room_the_press_came_from`.
Commit: `feat(lab-two-rooms): T14 per-room language — the room decides, not the surface`.

**DoD:** no production `force_uz()` call remains except an explicitly-justified one;
the four tests green.

---

### T15 — Join requests, invite links, member tags

**Files:** NEW `apps/lab/features/rooms/__init__.py` + `join.py`; `libs/rooms/tags.py`
(the tag words); tests.

**Interfaces**
```python
ROOM_TAGS: Mapping[RoomLanguage, Mapping[SpeakerRole, str]]   # ≤16 chars, no emoji
async def on_chat_join_request(event: ChatJoinRequest, roster: RoomRoster, ...) -> None
```
**Tag words (C8):**
UZ room — LAB_OPERATOR `laborant` · MANAGER `menejer` · DOCTOR `shifokor` ·
CHIEF_DOCTOR `bosh shifokor` · NURSE `hamshira` · OWNER (no tag).
RU room — LAB_OPERATOR `лаборант` · MANAGER `менеджер` · DOCTOR `врач` ·
CHIEF_DOCTOR `главврач` · NURSE `медсестра` · OWNER (no tag).

**Flow:** `chat_join_request` → resolve the room by `chat.id` → `RoomRoster.role_of` →
`approveChatJoinRequest` + `setChatMemberTag(chat_id, user_id, tag)` when a role resolves;
`declineChatJoinRequest` otherwise. Logs `room_join_approved` / `room_join_declined` INFO with
`role` and `room_id` (a pair with `room_join_request_started`).
The invite link itself is created by the BOT at bootstrap: `createChatInviteLink(chat_id,
creates_join_request=True)` — `member_limit` is mutually exclusive with it and is NEVER passed
(queue §6) — and stored via `RoomsRepository.set_invite_link`.

**TDD**
1. `::test_a_roster_member_is_approved_and_tagged` — parametrized over the six roles × two
   rooms; asserts the EXACT tag string and that every tag is ≤16 chars with no emoji.
2. `::test_a_stranger_is_declined_and_never_tagged`.
3. `::test_the_owner_is_approved_without_a_tag`.
4. `::test_link_creation_never_passes_member_limit` (source + call assertion).
5. `::test_tag_language_follows_the_room` — the same doctor gets `shifokor` in UZ and `врач` in RU.
Commit: `feat(lab-two-rooms): T15 join-by-link approval + member tags per room`.

**DoD:** five tests green; the mock routes for `approveChatJoinRequest` /
`declineChatJoinRequest` / `createChatInviteLink` / `setChatMemberTag` land in T25 — until then
these tests drive the handler with a mocked bot, and T25 makes the E2E path real.

---

### T16 — Card + topic in EVERY active room (design §4.5)

**Files:** `apps/lab/services/send_service.py` (`ensure_send_surface`) ·
`apps/lab/services/board_service.py` (`open_topic`, `post_topic_anchor`) ·
`apps/lab/features/board/render.py` (`_mavzu_btn` — the blue branch dies) ·
`libs/telegram/board_card.py` (`topic_jump_button` keeps its signature; only the lab stops
passing `callback_data`) · tests.

**Rule:** `ensure_send_surface(send_id)` loops the lab's ACTIVE rooms and, per room:
posts the board card into that room's General → creates the girl's topic WITH the card
(queue §9a i) → posts + pins the topic card → writes/updates the `room_send_surfaces` row.
Every step is idempotent on the persisted row (the `IS NULL` gate contract). Both jump buttons
are ALWAYS the green URL variant; the blue create-on-press branch and `LabCardAction.TOPIC`
handler are DELETED.

**TDD**
1. `::test_a_send_gets_a_card_and_a_topic_in_both_rooms` — RED → PASS.
2. `::test_ensure_is_idempotent` — call it three times, assert exactly two cards and two topics.
3. `::test_a_failed_room_leaves_the_other_intact_and_is_retried` (C14) — one room's post raises
   a transient; the other room's row exists; the watchman re-attempt fills the gap.
4. `::test_the_jump_button_is_always_a_url_button` — no callback variant is ever built.
5. `::test_each_room_renders_its_own_language`.
Commit: `feat(lab-two-rooms): T16 a send's surfaces exist in every room of its lab`.

**DoD:** the five tests green; `grep -rn "LabCardAction.TOPIC" apps/ tests/ --include=*.py`
returns only the enum member's removal (delete the member too if nothing else reads it).

---

### T17 — The repaint-ALL-copies seam + the N-copies drift-lock

**Files:** `apps/lab/services/lab_intake_service.py` (`_sync_card` → `_sync_all_cards`) ·
`apps/lab/services/send_service.py` (`_edit_board_card`) · NEW
`tests/apps/lab/test_card_repaint_all_copies_drift.py`.

**Rule:** ONE seam enumerates `room_send_surfaces` for the send and repaints EVERY copy
(topic + board, per room = up to 4 today), each in its room's language, each through
`card_ops`. A card-editing call site OUTSIDE the seam is a drift-lock violation; deliberate
single-copy sites keep a SHRINK-ONLY allowlist.

**Drift-lock shape (source-grep, per `testing.md` §27):** walk `apps/lab/**.py`, find every call
to `edit_card_caption` / `edit_card_caption_raw` / `post_card_photo`, and assert each module is
either the seam, `card_ops` itself, or in `_SINGLE_COPY_ALLOWLIST` (frozen, shrink-only).

**TDD**
1. `::test_every_copy_is_repainted` — 2 rooms × 2 copies; assert 4 edits with the right
   `chat_id`/`message_id` pairs.
2. `::test_a_lost_copy_is_recreated_and_the_others_still_repaint` (the F2-62 rule, per copy).
3. `::test_the_drift_lock_reds_on_a_new_out_of_seam_edit` — add a temporary module in `tmp_path`?
   No: assert the allowlist is exactly the expected frozenset, so ADDING a site without
   updating the allowlist fails.
4. `::test_each_copy_uses_its_room_language`.
Commit: `feat(lab-two-rooms): T17 repaint every copy — the N-rooms seam + its drift-lock`.

**DoD:** the four tests green; the allowlist has ≤ the number of entries it had at T0.

---

### T18 — Twin links both ways (queue §12 (7))

**Files:** `apps/lab/features/board/render.py` (the topic card gains «🗂 Карточка» /
«🗂 Kartochka» green URL button) · `apps/lab/features/board/templates.py` · tests.

**Rule:** the board card keeps «📂 Топик»→her topic; the topic card gains «🗂 Карточка»→her board
card. Both `style="success"` URL buttons. If the board card is EVER re-posted (T17's recreate),
the topic-side link is rewritten in the SAME operation.

**TDD**
1. `::test_topic_card_links_to_the_board_card`.
2. `::test_board_card_links_to_the_topic`.
3. `::test_a_recreated_board_card_rewrites_the_topic_side_link` (the queue's own warning).
4. `::test_both_buttons_are_green_url_buttons`.
Commit: `feat(lab-two-rooms): T18 the two cards are twins, linked both ways`.

---

### T19 — Reschedule reuses the card + the topic (queue §9a iii, C7)

**Files:** `apps/lab/services/send_service.py` (`cancel_send`, `create_send`) ·
`apps/lab/adapters/lab_link.py` · `apps/lab/features/board/render.py` (`ClosedGlyph` loses
`RESCHEDULED`; `status_glyph` stays TOTAL with `assert_never`) ·
`apps/lab/repositories/lab_rooms_repo.py` (`transfer_surfaces`) · tests.

**Rule:** `cancel_send(reason="rescheduled")` no longer deletes the board card and no longer
tombstones; `create_send` for the replacement TRANSFERS the surfaces (C7), updates the date,
restores ⏳ and the arrival keyboard. Any OTHER cancel reason keeps today's tombstone.
The 📅 glyph is retired; the surviving set is ⏳ 🔵 🟢 🔴 ❌.

**TDD**
1. `::test_a_reschedule_keeps_the_same_card_and_topic` — assert ZERO `deleteMessage` and ZERO new
   `sendPhoto`; the same message ids now belong to the new send.
2. `::test_a_reschedule_restores_the_waiting_glyph_and_the_arrival_buttons`.
3. `::test_a_terminal_close_still_tombstones`.
4. `::test_the_calendar_glyph_is_gone` — `"📅" not in {g.value for g in ClosedGlyph}` and
   `status_glyph` remains total (a new status trips `assert_never`).
5. `::test_the_db_still_writes_one_send_row_per_round` (history completeness).
Commit: `feat(lab-two-rooms): T19 a reschedule reuses her card and her topic`.

**DoD:** five tests green; `grep -rn "📅" apps/lab --include=*.py` empty.

---

### T20 — `RoomTranslator` port + `GeminiTranslator`

**Files:** NEW `libs/rooms/translator.py` · NEW `libs/providers/rooms.py` (or extend the one
created in T10) · `libs/models/enums.py` (`LlmPurpose.TRANSLATE`) ·
`tests/libs/rooms/test_translator.py`.

**Interfaces**
```python
class RoomTranslator(Protocol):
    async def translate(self, text: str, *, source: RoomLanguage, target: RoomLanguage,
                        contact_id: int | None = None) -> str | None: ...
        # None = the engine failed; the caller posts the ORIGINAL + pages
class GeminiTranslator:  __slots__ = ("_client","_model","_recorder")
```
Body: one `generate_content` with a plain-text prompt («Translate … into Uzbek (Latin script) /
Russian. Reply with the translation only, no commentary.»), `types.GenerateContentConfig()`,
inside a module-level `asyncio.Semaphore(4)`. `except errors.APIError` → log
`room_translate_failed` WARNING, return `None`. On success: record usage
(`LlmPurpose.TRANSLATE`), and when `target == "uz"` pass the text through
`guard_uzbek_latin(text, field="translation")` before returning.

**TDD**
1. `::test_translate_returns_the_models_text` (fake client).
2. `::test_an_api_error_returns_none_and_warns` — never raises into the mirror.
3. `::test_uz_output_passes_the_latin_guard` — a Cyrillic answer comes back Latinized.
4. `::test_usage_is_recorded_with_purpose_translate`.
5. `::test_empty_text_short_circuits_without_a_call` (a caption-less file costs nothing).
Commit: `feat(lab-two-rooms): T20 the room translator (Gemini Flash behind a narrow port)`.

**DoD:** five tests green; `LlmPurpose.TRANSLATE` exists and NOTHING else changed in the enum.

---

### T21 — The mirror engine (messages · files · albums · replies)

**Files:** NEW `libs/rooms/mirror.py` · NEW `apps/lab/features/rooms/handlers.py` ·
`apps/lab/features/rooms/__init__.py` (router `setup()` discovered by `auto_discover`) · tests.

**Interfaces**
```python
class RoomMirror:
    async def mirror_message(self, *, origin: RoomRef, twin: RoomRef, msg: MirrorMessage) -> None
    async def mirror_edit(self, *, origin: RoomRef, twin: RoomRef, msg: MirrorMessage) -> None
    async def mirror_reaction(self, *, origin: RoomRef, twin: RoomRef, r: MirrorReaction) -> None
```
`MirrorMessage` / `MirrorReaction` are frozen dataclasses of PRIMITIVES — no aiogram types cross
into the service (`handlers.md` §3). The handler translates the aiogram `Message` into them.

**Order (design §4.3):** feed row (origin) → translate → resolve twin destination
(same `place`; a girl topic maps through `room_send_surfaces`) → post via `GroupSender` using
`compose_relayed_speech(role, name, translated)` / `send_file` / `post_file_albums` with the
SAME `file_id` → feed row (twin, `author_kind='bot_mirror'`, `mirror_of=<origin id>`).
Replies: `reply_parameters` aimed at the twin of the replied-to message (feed lookup); a missing
twin drops the quote and keeps the message.

**Echo:** the guard already drops bot-authored MESSAGES before any handler — pinned by a test
here so a future guard change cannot silently open the loop.

**TDD**
1. `::test_a_uz_line_appears_translated_in_the_ru_room` — the full round trip over the mock
   server; assert the twin's text and the icon+bold-name shape.
2. `::test_a_file_rides_the_same_file_id` — no re-upload; the kind matches the stored truth.
3. `::test_an_album_is_partitioned_and_captioned_on_the_last_item`.
4. `::test_a_reply_lands_as_a_reply_to_the_twin`.
5. `::test_a_reply_whose_target_was_deleted_keeps_the_message_and_drops_the_quote`.
6. `::test_a_translation_failure_posts_the_original_and_pages` —
   `room_mirror_untranslated` at ERROR, the twin still gets the words.
7. `::test_a_bot_message_never_enters_the_mirror` (echo).
8. `::test_a_girl_topic_line_without_a_twin_surface_is_skipped_loudly` (C14).
9. `::test_both_feed_rows_are_written_before_and_after_the_post`.
Commit: `feat(lab-two-rooms): T21 the mirror — every human word reaches both rooms`.

**DoD:** nine tests green; `flow_run_id` present on every emitted event; the pair
`room_mirror_started`/`room_mirror_completed` exists.

---

### T22 — Edits, reactions, and the explicit `allowed_updates` (C4, C9)

**Files:** `apps/lab/features/rooms/handlers.py` (`edited_message`, `message_reaction`) ·
`main.py` (`_setup_webhook` gains `allowed_updates`) · NEW
`tests/test_allowed_updates_drift.py` · tests.

**Rules**
- `set_webhook(..., allowed_updates=sorted(dp.resolve_used_update_types()))` at BOTH call sites
  (`main.py:196` and `main.py:235` — the retry loop must carry the same list or a retry would
  silently narrow the set).
- Edits: append an `edit` feed row (`revises` = the previous row), re-translate,
  `edit_message_text`/`edit_message_caption` on the twin.
- Reactions: `setMessageReaction` with the SAME standard emoji on the twin; a custom/paid emoji
  the bot cannot set is SKIPPED with `room_reaction_unmirrored` INFO; removal mirrors the same
  way (the update carries old/new lists). **Echo guard (C4).**

**TDD**
1. `tests/test_allowed_updates_drift.py::test_the_webhook_names_every_update_the_bot_uses` —
   build the production dispatcher, assert the resolved set contains `message`,
   `edited_message`, `callback_query`, `chat_join_request`, `message_reaction`; assert
   `set_webhook` is called WITH `allowed_updates` (spy).
2. `::test_an_edit_is_mirrored_and_the_previous_version_survives`.
3. `::test_a_standard_reaction_is_mirrored`.
4. `::test_a_custom_emoji_reaction_is_skipped_not_crashed`.
5. `::test_removing_a_reaction_is_mirrored`.
6. `::test_the_bots_own_reaction_does_not_loop` (C4).
Commit: `feat(lab-two-rooms): T22 edits + reactions mirror; the webhook names its updates`.

**DoD:** six tests green. **Risk:** the `allowed_updates` list REPLACES Telegram's default — the
drift-lock is the only thing standing between a refactor and a dead surface; its failure message
must say so.

---

### T23 — Deletion mirroring (daemon ↔ feed)

**Files:** `tooling/mcp/tg_rooms/daemon/observer.py` (from T3) · `libs/rooms/feed.py`
(`mark_deleted`) · tests.

**Rule:** the daemon stamps `deleted_at` and deletes the TWIN with its own creator rights
(design §2.4). The bot does nothing. A twin that is already gone is success. A delete failure
logs `room_deletion_twin_failed` at ERROR and leaves the mark (the next human action does not
retry — deletion is best-effort by design; the feed still records the truth).

**TDD**
1. `::test_a_human_deletion_marks_the_row_and_deletes_the_twin`.
2. `::test_a_deletion_of_an_unknown_message_is_ignored`.
3. `::test_a_twin_delete_failure_keeps_the_mark_and_pages`.
4. `::test_the_original_row_is_never_erased` (text intact after the mark).
Commit: `feat(lab-two-rooms): T23 deletions mirror through the userbot`.

**DoD:** four tests green + T6 probe 3 recorded.

---

### T24 — Bot-authored room texts exist in BOTH rooms (C6)

**Files:** `apps/lab/services/lab_intake_service.py` (`_post_outcome_reply`,
`_post_trail_outcome`) · `libs/rooms/mirror.py` (a `post_both` helper) ·
`apps/lab/features/dialog/*` (Claude's answers) · tests.

**Rule:** a bot text a human can read in one room is posted into the twin too.
A CODE-composed string renders its own `_t` half per room (no translation call). A CLAUDE
sentence is translated (C6/C17). The anchor in the twin is the twin of the message the original
replies to; when there is none, the text posts un-anchored rather than not at all.
Feed rows: `bot_own` for the origin, `bot_mirror` for the twin.

**TDD**
1. `::test_a_file_outcome_reply_appears_in_both_rooms_in_each_language`.
2. `::test_a_claude_answer_is_translated_for_the_twin_room`.
3. `::test_the_twin_reply_anchors_to_the_twin_of_the_file`.
4. `::test_a_silent_verdict_stays_silent_in_both_rooms` (the `SILENT_VERDICTS` contract survives).
Commit: `feat(lab-two-rooms): T24 the bot's own words reach both rooms too`.

---

### T25 — Mock-server parity (`testing.md` §Mock parity — MANDATORY)

**Files:** NEW `tests/mock_server/methods/reactions.py` · `chat_members.py` (join requests +
tags + invite links); EDIT `tests/mock_server/server.py::_route_method`,
`tests/mock_server/updates.py` (`make_message_reaction_update`,
`make_chat_join_request_update`), `tests/mock_server/chat_state.py` (reaction + member state);
NEW `tests/mock_server/tests/test_reactions.py`, `test_join_requests.py`; EDIT the skill's
coverage table `~/.claude/skills/mock-telegram-server/references/api-coverage.md` (the five new
methods move out of «Not implemented»); run `/mock-sync`.

**Routes added:** `setMessageReaction` · `approveChatJoinRequest` · `declineChatJoinRequest` ·
`createChatInviteLink` · `setChatMemberTag`.

**TDD**
1. `tests/mock_server/tests/test_api_parity_drift.py` — run it FIRST; it must be RED once T15/T22
   land production calls, and GREEN after this task (that red-then-green IS the proof).
2. `test_reactions.py::test_set_message_reaction_records_the_emoji_on_the_message`.
3. `test_join_requests.py::test_approve_and_decline_are_recorded` +
   `::test_set_chat_member_tag_stores_the_tag`.
4. `::test_create_chat_invite_link_returns_a_link_with_creates_join_request`.
Commit: `test(lab-two-rooms): T25 mock-server parity for reactions, join requests and tags`.

**DoD:** `uv run pytest tests/mock_server -q` green AND the parity drift-lock green.

---

### T26 — Narrow the brain entry (design §4.6)

**Files:** `apps/lab/features/dialog/handlers.py::on_lab_dialog_text` · tests.

**Rule:** a girl-topic human message enters the conductor ONLY when it is a REPLY TO A BOT
message or a direct address (`is_direct_address`). Everything else mirrors without a brain turn.
General lines never enter (unchanged).

**TDD**
1. `::test_a_plain_line_is_mirrored_and_never_reaches_the_conductor` (RED first — today every
   line is submitted).
2. `::test_a_reply_to_a_bot_message_enters_the_conductor`.
3. `::test_a_direct_address_enters_the_conductor_urgently`.
4. `::test_a_reply_to_another_human_does_not_enter`.
Commit: `feat(lab-two-rooms): T26 only a reply to the bot (or a direct address) wakes Claude`.

---

### T27 — Claude's two jobs; answers post DIRECTLY

**Files:** `apps/lab/features/dialog/runner.py` (drop `run_turn_with_confirm_lift` for the lab) ·
`apps/lab/features/dialog/handlers.py` (the ✅ commit path dies with the confirm) ·
`apps/lab/services/lab_intake_service.py` (second look: one fresh vision call per file,
image-only, no history, no girl name) · the mix-up belt's answer seam re-wired onto the direct
path (`FateHookSeams.mixup_answer` → the same `resolve_mixup_answer` contract) · tests.

**Rules:** answers post directly (no confirm screen). CODE always sets `reply_parameters`
(queue §9 anchor rule). `SelfReportCheck` STAYS on the surface; `RelayDutyCheck` is unwired here
and DELETED in T30 after the consumer sweep.

**TDD**
1. `::test_an_answer_about_a_file_posts_as_a_reply_to_that_file` (the anchor is code's).
2. `::test_no_confirm_screen_is_ever_posted_on_the_lab_surface`.
3. `::test_a_second_look_runs_once_per_file_and_is_image_only`.
4. `::test_a_second_second_look_is_refused` (the once-per-file rule).
5. `::test_the_mixup_answer_still_resolves_through_the_direct_path` — the lab-dob belt's
   `resolve_mixup_answer` contract is unchanged (its own tests stay green).
6. `::test_self_report_check_is_still_wired`.
Commit: `feat(lab-two-rooms): T27 Claude does exactly two things, and answers land directly`.

**DoD:** six tests green; `tests/apps/lab/.../test_*mixup*` and the lab-dob suite still green.

---

### T28 — Relay teardown, step C (unwire — queue §13)

**Files:** `apps/lab/features/dialog/*` · `apps/lab/providers/dialog.py` ·
`apps/lab/services/board_service.py` (delivered-refs relay reads) ·
`apps/potential/features/potential_pipeline/handlers/track_b/thread.py` (performer=lab arm) ·
the unread counters' lab contribution (`services/track_state/conversation_state.py`,
`models/list_page.py`, `render/list_view.py`, `render/sub_track_b_menu.py`,
`render/main_card.py`) · tests.

**Rule:** UNWIRE the lab's use; DELETE NOTHING here (queue §13 fix shape). The DOCTOR arms stay.

**TDD**
1. `::test_the_lab_no_longer_writes_a_thread_message` — a lab answer produces no
   performer=lab thread row.
2. `::test_the_doctor_thread_arm_is_untouched` (the doctor's own tests stay green).
3. `::test_the_lab_unread_badge_stops_counting_and_the_doctor_badge_does_not`.
4. `::test_the_manager_card_keeps_send_reschedule_close_and_program` (C16).
Commit: `refactor(lab-two-rooms): T28 unwire the lab from the relay (step C)`.

---

### T29 — Sweep removal (queue §9a ii)

**Files:** DELETE `apps/lab/services/topic_sweep_source.py`; `scheduled_jobs.py`
(`_run_lab_topic_sweep_once`, `_close_lab_channel`, the job registration) · `main.py`
(`_post_startup_catchup`'s lab pass) · `apps/lab/providers/lab.py` (`overdue_source`) ·
`apps/lab/repositories/lab_repo.py` (`overdue_topics`, `mark_topic_swept` if orphaned) · tests
(delete the sweep tests, keep `TopicService.sweep`'s own — the doctor still uses it).

**TDD**
1. `::test_no_lab_sweep_job_is_registered` — assert `all_jobs()` has no `lab-topic-sweep`.
2. `::test_topic_service_sweep_still_serves_the_doctor` (the shared engine survives).
3. `grep -rn "LabOverdueTopicSource\|_run_lab_topic_sweep_once\|CLOSED_QUIET_HOURS\|CLOSED_CEILING_HOURS" apps/ libs/ tests/ --include=*.py` → empty.
Commit: `refactor(lab-two-rooms): T29 topics accumulate — the lab sweep is gone`.

---

### T30 — Consumer sweep + step B deletions (queue §13, order C→B)

**Steps**
1. Re-run the sweep command for EVERY symbol on §13's B list:
   `grep -rn "<symbol>" apps/ libs/ --include="*.py" | grep -v test`.
2. Delete ONLY what shows ZERO consumers: `RelayDutyCheck` + `_relay_duty_violation`
   (`libs/llm/hooks/claim_guard.py` — its sibling arms STAY),
   `TopicGroupTemplates.no_writing_here` / `flood_wait` (already gone at T13),
   `BoardTemplates.cancelled_by_manager` (queue §13 A — delete once a fresh grep confirms),
   `BoardTemplates.list_show`/`list_hide` + `board_expanded` IF fixes №7/№10 have not already
   removed them (T0 says which).
3. `uv run pytest tests/ ` full green after each deletion.

**TDD:** the deletion of each symbol is proven by its own grep (pasted in the commit body) plus
the full suite. Add `tests/apps/lab/test_relay_is_gone.py::test_no_module_constructs_a_relay_duty_check`
as the permanent lock.
Commit: `refactor(lab-two-rooms): T30 delete what the sweep proves dead (step B)`.

**DoD:** `grep -rn "RelayDutyCheck\|cancelled_by_manager" apps/ libs/ --include=*.py` empty;
`libs/llm/hooks/claim_guard.py` still exports `SelfReportCheck` + the claim arms.

---

### T31 — Knowledge-sync (MANDATORY — the phase changes feature behaviour)

Each step NAMES its template (a bare «sync the docs» is a placeholder — proven fix-3 `3bce22c0`):

| File | Template (from `harden-skill`) | What lands |
|---|---|---|
| `docs/system/apps/lab/general-board.md` | `spec-template.md` | two rooms, per-room language, the access matrix, twin cards, reschedule reuse, the sweep's removal |
| `docs/system/apps/lab/intake.md` | `spec-template.md` | the narrowed brain path, Claude's two jobs, bot texts in both rooms |
| NEW `docs/system/libs/rooms.md` | `spec-template.md` | the rooms registry, the feed, the mirror, the translator port |
| NEW `docs/system/tooling/tg-rooms-mcp.md` | `spec-template.md` | the daemon, the MCP tools, profiles, the prod guardrails, the runbook (unit start, local-scope registration) |
| `docs/system/apps/lab/logging-events.md` | `spec-template.md` | every new event name (rooms section) |
| `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md` | `user-template.md` | what a lab worker/manager/doctor SEES |
| `.claude/skills/dry/cards-libs.md` (+ a NEW `cards-libs-rooms.md` if the shard passes 250 lines) | the `dry` skill's card format | one card per NEW component (§3's «BUILT NEW» list) |
| `.claude/rules/testing.md` | — | NO edit owed (the mock-parity rule already covers T25) |

Read each template IN FULL and run its self-review gate. Commit:
`docs(lab-two-rooms): T31 sync the specs, the user skill and the dry cards`.

---

### T32 — Green gate

1. `uv run pytest tests/` — FULL suite (the one canonical command).
2. `uv run mypy apps libs main.py` — ZERO errors.
3. `/lint` on every changed file.
4. `uv run pytest tests/tooling/dry -q` — size ratchets + card freshness.
5. Re-run the reuse probe and update the cards' `verified <sha>` stamps.
**DoD:** every command's output pasted into the hand-off (evidence-or-it-didn't-happen).

---

## 8. Spec-coverage map (design §3 change № → task)

| № | Change | Task(s) |
|---|---|---|
| 1 | `rooms` table + registry rework | T7, T10 |
| 2 | `room_messages` feed | T8 |
| 3 | Mirror engine | T21, T22, T24 |
| 4 | `RoomTranslator` + `GeminiTranslator` | T20 |
| 5 | `allowed_updates` + join approver | T22, T15 |
| 6 | Access §12: union, role gate, General, language | T11, T12, T13, T14 |
| 7 | Card surfaces ×N + repaint-all-copies | T16, T17, T18 |
| 8 | Reschedule reuses card + topic | T19 |
| 9 | Topic deletion removed | T29 |
| 10 | Relay teardown | T28, T30 |
| 11 | Narrowed brain path | T26, T27 |
| 12 | Userbot daemon | T2, T3, T5, T6, T23 |
| 13 | `tg_rooms` MCP | T4, T5 |
| 14 | Permissions + drift-locks + tags | T1, T15 |
| 15 | Dead-code sweep | T30 |
| 16 | Capture alignment (feed references, never duplicates) | T8, T24 |
| — | Reconcile with the post-fixes tree (C15) | T0 |
| — | Mock parity (`testing.md` MANDATORY) | T25 |
| — | Knowledge sync | T31 |
| — | Green gate | T32 |

**No orphan requirement, no orphan task** — every design change has at least one task, and every
task T0–T32 appears in at least one row. Two tasks serve two changes each (T15 = join approval
for №5 AND member tags for №14; T5 = the daemon's units for №12 AND the MCP's for №13) — that is
a deliberate overlap, not a duplicate.

---

## 9. RED-fixture evidence (probed against the LIVE code this session)

The §6 gate requires a fixture claimed to fail against EXISTING behaviour to be PROVEN red.
«New module → ImportError» cases (T1, T2, T3, T4, T7, T8, T9, T11, T20) are exempt (trivially
red). The rest were probed:

| Task | Claim | Probe | Result |
|---|---|---|---|
| T12 | the arrival pair has no operator gate today | `grep -c "is_operator" apps/lab/features/board/handlers.py` | **0** → the gate is genuinely absent; the refusal test starts RED |
| T14 | the lab hard-forces UZ everywhere | `grep -rn "force_uz()" apps/lab --include=*.py \| wc -l` | **31** → a per-room render test starts RED (and the count correction above is measured, not recalled) |
| T22 | `set_webhook` names no update types | `grep -c "allowed_updates" main.py` | **0** → the drift-lock starts RED |
| T25 | the mock cannot serve reactions | `grep -c "setMessageReaction" tests/mock_server/server.py` | **0** → the parity lock goes RED the moment T22 lands its production call |
| T26 | every girl-topic line reaches the conductor today | `apps/lab/features/dialog/handlers.py:140` — `await conductor.submit(...)` is unconditional after the send lookup | RED |
| T19 | 📅 is a live glyph | `ClosedGlyph.RESCHEDULED = "📅"` (`apps/lab/features/board/render.py:67`) | RED |
| T13 | General is cards-only | `libs/middleware/feature/topic_group_guard.py:141-157` deletes EVERY human message in General | RED |
| T16 | the Mavzu button has a blue create-on-press branch | `apps/lab/features/board/render.py:175-180` → `topic_jump_button(..., callback_data=…)` | RED |

## 10. PATH-PIN (every path this plan cites)

**Exists today (verified `ls`/`grep` this session):** `apps/lab/**` (config.py · providers/lab.py ·
repositories/{lab_repo,lab_partners_repo}.py · features/board/{__init__,handlers,render,card_ops,
card_dates,filters,templates,intake_batch,panels}.py · features/dialog/{__init__,handlers,runner}.py ·
services/{send_service,board_service,lab_intake_service,topic_sweep_source,lab_send_watchman}.py) ·
`libs/telegram/{group_sender,file_send,media_albums,speech,board_card,transient_retry,download}.py` ·
`libs/topics/topic_service.py` · `libs/middleware/feature/topic_group_guard.py` ·
`libs/templates/topic_group.py` · `libs/llm/gemini/{client,config,cost}.py` ·
`libs/vision/{classifier,gemini_reader}.py` · `libs/core/{uzbek_latin,i18n,timezone,config}.py` ·
`libs/models/enums.py` · `libs/providers/__init__.py` · `main.py` · `scheduled_jobs.py` ·
`db/migrations/call_bot/` (25 files, max 026) · `db/migrations/lab/` (11 files) ·
`tests/mock_server/{server,updates,client,chat_state}.py` ·
`tests/mock_server/tests/test_api_parity_drift.py` · `tests/libs/test_migrate_fresh_db.py` ·
`tests/test_rule_guards_drift.py` · `deployment/prod/compose.yaml` · `deployment/dev/` ·
`tooling/selfheal/systemd/` (the unit precedent) · `tooling/{dry,selfheal}/`.

**CREATED by this plan (each marked NEW at its task):** `libs/rooms/` (T7–T11, T20, T21) ·
`libs/telegram/room_permissions.py` (T1) · `libs/providers/rooms.py` (T10/T20) ·
`apps/lab/features/rooms/` (T15, T21) · `apps/lab/repositories/lab_rooms_repo.py` (T9) ·
`tooling/mcp/` and `tooling/mcp/tg_rooms/**` (T3, T4, T5) ·
`db/migrations/call_bot/{027,028,029}_*.sql` (T7–T9) · `tests/libs/rooms/` ·
`tests/tooling/mcp/tg_rooms/` · `tests/deployment/test_tg_rooms_units.py` ·
`tests/mock_server/methods/{reactions,chat_members}.py` ·
`docs/system/libs/rooms.md` · `docs/system/tooling/tg-rooms-mcp.md` (T31).

**Namespace caveat (T9):** `db/migrations/lab/012_room_send_surfaces.sql` is the ALTERNATIVE path
if `db/migrate.py`'s namespace order applies `call_bot` before `lab`; the fresh-DB test decides,
and T9 says so in its own body.

---

## Self-verify (gate — Plan)

- [x] **CONSISTENCY: PASS** — every design decision has a task: §2.1 Gemini translation → T20;
  §2.2 rooms TABLE + FK → T7/T8; §2.3 roster not pinned to a room → T11/T15; §2.4 the userbot
  deletes the twin → T3/T23; §2.5 per-environment daemon → T3/T5; §2.6 one phase staged S0–S6 →
  the §6 graph. Terminology matches the design and the live code (`RoomRef`, `place`,
  `room_send_surfaces`, `SpeakerRole`, `card_ops`, `GroupSender`).
- [x] **COMPLETENESS: PASS** — §8 maps all 16 design changes plus mock parity, knowledge sync,
  reconcile and the green gate; §5's clarify log closes 18 ambiguities and ends with NOTHING
  open (C8 is a reported owner-veto candidate, not a blocker).
- [x] **GRANULARITY: PASS** — 33 tasks, each independently testable and reviewer-rejectable;
  the largest (T21) is one module + one router with nine named tests; no placeholder text
  («TBD» / «handle errors» / «etc.») appears anywhere in the file.
- [x] **DEPENDENCY: PASS** — the topological order is stated in §6 with T0 blocking everything,
  T7→T8→T9→T10 before every consumer, T20→T21 before T22/T24, and the queue's C→B teardown
  order (T28/T29 before T30). The only container-resolving task (T10) is explicitly not `[P]`
  against the migrations that create the tables its provider reads (repair 89's trap).
- [x] **TESTABILITY: PASS** — every task names its test file, its test names and the run command
  norm (`uv run pytest <path> -q`, then the full suite); each DoD states an observable outcome
  with concrete values (16 fields, 4 repaints, 2 rooms, 0 greps).
- [x] **CONTINUITY-WIRING: PASS** — the three continuity predicates are wired against the REAL
  substrate, not mocks: the twin map is tested on real Postgres (T8, `testing.md` §11 repo
  tests), the mirror round-trip runs over the real mock Telegram server (T21), and the daemon's
  socket protocol is tested against a real `asyncio` unix socket on `tmp_path` (T3). Only the
  outermost transports (Telegram HTTP, MTProto, Gemini HTTP) are stubbed.
- [x] **FRESH-EXECUTOR: PASS** — §0.3 names what to read first, §4 fixes the norms, every task
  names exact paths, interfaces with signatures, ordered TDD steps and a DoD; T0 tells the
  executor how to re-ground the plan on the post-fixes tree instead of guessing.
- [x] **SAFETY: PASS** — the per-task rollback norm is stated in §6 (one commit per task,
  `git revert`), with the migration exception called out (`database.md` §18 — never edit an
  applied migration; fix forward). The irreversible/owner-gated actions are flagged as human
  checkpoints: T6's live-fire probes need the owner's service numbers and api pairs (🔴 at
  Execute start), and no deploy/push happens in this phase.
- [N/A] **RELOCATIONS: N/A** — this phase MOVES and RENAMES no file. It DELETES one
  (`apps/lab/services/topic_sweep_source.py`, T29) and that task carries the repo-wide grep for
  every consumer plus the tests to delete; new files are all additive.
- [x] **OBSERVABILITY: PASS** — §4 norm 3 binds every new flow to `flow_run_id` +
  `*_started`/`*_completed`; the named events are `room_mirror_*`, `room_translate_failed`,
  `room_reaction_unmirrored`, `room_reaction_echo_dropped`, `room_deletion_mirrored`,
  `room_deletion_twin_failed`, `room_join_approved`/`_declined`, `room_daemon_heartbeat`/
  `_silent`, `tg_rooms_prod_call`, `room_mirror_no_twin_surface`; T31 lands them in
  `docs/system/apps/lab/logging-events.md` (analytics keys — add, never rename).
- [x] **ERROR-SURFACING: PASS** — every prod-reachable error path pages the Telegram error
  topic: the mirror's translate/post failures (ERROR), the twin-delete failure (ERROR), the
  card-copy loss (the shipped F2-62 rule, kept per copy in T17), and — the one this gate
  caught — the DAEMON, which runs OUTSIDE the bot process and therefore attaches
  `setup_telegram_error_handler` itself (T3). Human-facing refusals keep bilingual strings with
  UZ-branch tests (T12–T15).
- [x] **GROUND-TRUTH: PASS** — §2's ledger is filled for aiogram (installed, field sets read off
  the package), the Bot API `setWebhook` contract (fetched live), PyroTGFork (PyPI + docs,
  fetched live, exact pin + the yanked pair), google-genai (proven against the in-repo
  consumer), Postgres/migrations (counted in-repo) and the mock server (read from source). Three
  facts carry the explicit «unverifiable-at-Plan» flag with the probe that settles them (T6).
  Internal facts carry file:line (`main.py:413` before `:425`, `handlers.py:140`,
  `topic_group_guard.py:88`, `render.py:67`, `test_migrate_fresh_db.py:77`,
  `test_rule_guards_drift.py:293`).
- [x] **CROSS-REFS: PASS** — after the final numbering, `grep -o "T[0-9]\+"` yields exactly
  T0–T32 and every one has a `### T…` heading; every `C1`–`C18` reference resolves to a row in
  §5 (one stale `C13`→`C12` pointer was found by this pass and fixed); every `§N` points at the
  design's or the queue's real section.
- [x] **RED-FIXTURES: PASS** — §9 proves each non-trivial fixture red against the LIVE code
  (`is_operator` count 0 · 31 `force_uz()` sites · 0 `allowed_updates` · 0 `setMessageReaction`
  in the mock · the unconditional `conductor.submit` at `handlers.py:140` · the live 📅 glyph ·
  General's delete-everything branch · the blue Mavzu branch). New-module ImportError cases are
  listed as exempt.
- [x] **PATH-PIN: PASS** — §10 lists every cited path as either verified-existing (`ls`/`grep`
  this session) or «created by Task N», including the T9 namespace alternative.
- [x] **BLAST-GREP: PASS** — (a) the invalidated count is named: `test_migrate_fresh_db.py:77`
  `applied == 56` → 59 (T9); (b) the cross-namespace FK carries its apply-order proof and its
  alternative path (T9); (c) no ban-list is both mandated and forbidden — the new drift-lock
  allowlist (T17) is shrink-only and starts at its T0 size; (d) the ratchets are named in §4
  norm 9 (no new `# noqa` of a ratcheted family; `container.get` stays out of business code — the
  mirror handler injects via `FromDishka`, and a >5-dep handler takes a bundle key like
  `LabConfirmDeps`); (e) the boundary guards for every touched package are enumerated in §6
  (`test_no_direct_group_io` · `test_file_send_guard` · `test_card_parse_mode_boundary` ·
  `test_content_filter_drift` · the size/skill-cap ratchets), each assigned to the task that
  touches its package. DI construction sites: T10 names `get_libs_providers()` (MANUAL list,
  DI §6) and the container test fixtures as grep targets.
- [x] **REUSE-CATALOG: PASS** — §3 names every `cards-*.md` shard read (all eleven + SKILL.md),
  the symbol-shard greps, the RE-RUN reuse probe with its command and its result, the fourteen
  reused components with their cards, and the seven genuinely-new ones (each owed a card in
  T31). Nearest neighbours: `libs/core/i18n.py` (language helpers) and `libs/models/enums.py`
  (role enums) — neither stores rooms, mirrors messages, translates between groups or drives a
  userbot, so they are composed, not extended. The 22 repo-wide duplicate families are
  pre-existing potential-pipeline boilerplate; none overlaps this phase, so no preparatory
  extraction task is owed.

**Suggested rule/skill improvement (PROPOSE only — never applied here):**
`dev-plan/file-map.md` has no row for MOCK-SERVER work, yet `testing.md`'s Mock-parity rule is
MANDATORY and this phase owes five new routes plus two update builders. The `mock-telegram-server`
skill exists and covers it, but nothing in the Plan stage's own file map points at it — a plan
that reads the map literally can miss the parity debt until Execute. A row «new Telegram API
surface / mock parity → `mock-telegram-server`» would close that.
