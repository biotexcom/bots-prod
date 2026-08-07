# lab-acceptance-queue — PLAN (the WHOLE row: nine fixes + two rooms + tg_rooms MCP)

> Date: 2026-08-06 · Stage: Plan · **ONE plan for the whole backlog row** (owner's order
> 2026-08-06; the task COUNT is reported to him and he decides any split — the session never
> splits it itself).
> Design: `docs/development/plans/2026-08-06-lab-acceptance-queue-design.md` — READ IN FULL FIRST.
> Decision source: `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §1–§16 (cited as
> «queue §N»).
> Executor: `dev-execute` in a fresh session. Subagents are FORBIDDEN for this work.
> **Task count: 47** (T0 reconcile · T1–T14 the nine fixes · T15–T29 rooms exist ·
> T30–T39 rooms mirror · T40–T46 narrowing + teardown).
> **Executed in THREE fresh sessions — E1 = T0–T14 · LIVE GATE · E2 = T15–T31 · E3 = T32–T46**
> (owner 2026-08-06). The plan itself is NOT split: §0–§6 govern all three. See **§6a**.
>
> **Two gates inside this plan, both blocking:**
> 1. **LIVE GATE** between T14 and T15 (queue §11 (11)): the fixes must be accepted live and the
>    escalation traffic seen calm before the concept half starts.
> 2. **T10's rich-edit probe** gates T13 only (design §2.2 (2)).
>
> **Session model — the OWNER's call 2026-08-06, in chat: every Execute session on Opus 5,
> Post-work on Fable.** That matches `.claude/rules/agent-models.md`'s stage table as written
> (Plan/Execute = Opus 5 + xhigh · Post-work = Fable + ultracode, writer ≠ reviewer).
>
> **DATED OVERRIDE of ONE rule row, by the owner's word.** The same rule carries «any stage that
> authors BRAIN wording landing in the file verbatim → Fable + ultracode», and marks that row as
> WINNING over every other row. Exactly two tasks fall under it — **T12** (the producer brain's
> screen-B delta) and **T41** (the lab-operator brain's refusal-string rules). The owner put them
> on **Opus 5** together with everything else. The rule file is NOT edited; this line is the
> record, and one word from him flips it back. Consequence to carry: on Opus those two tasks must
> lean harder on their brain-contract tests (T12 step 10, T41 test 7) — the tests, not the model,
> are then the only thing standing between a sloppy sentence and production.
>
> This plan deliberately does NOT contain the brain's final sentences — it specifies the DELTA's
> contract (what must be said, what must be deleted, which tests pin it) and leaves the verbatim
> authoring to the Execute session.

---

## 0. Context briefing

### 0.1 What this phase builds

**The nine remaining live-acceptance fixes** (queue §1–§10 minus the shipped №8) and then, behind
a live gate, **the two-rooms concept + the `tg_rooms` MCP**. Phases 1–4 clean the lab/potential
surface the owner rejected on 2026-08-04/05: three card-line deletions, the kind-safe send seam,
the code-owned reply anchors, the both-copies repaint seam, and — on aiogram 3.30 — the two rich
messages (the identity confrontation and the lab checklist card). Phases 5–7 turn each laboratory
into TWO mirrored single-language rooms with one append-only DB feed, kill the relay/belt/confirm/
sweep machinery, narrow Claude to exactly two jobs, and build the owner-invoked
`tooling/mcp/tg_rooms/` on ONE per-environment PyroTGFork userbot.

### 0.2 Stack (unchanged, LOCKED)

Python 3.13 · aiogram 3.29.1 → **3.30.0** at T9 (Bot API 10.1 → 10.2) · asyncpg over local
Postgres (`call_bot` schema) · Redis (FSM + caches) · Dishka DI (APP/REQUEST) · FastAPI webhook ·
structlog · pytest-asyncio (`auto` mode, xdist) · uv. Modular monolith, in-process, ONE uvicorn
worker. No broker, no microservices.

### 0.3 Read FIRST (the executor reads these before task 1)

1. `docs/development/plans/2026-08-06-lab-acceptance-queue-design.md` — the whole spec incl. §5 grill.
2. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §1–§16 — the owner's rulings. §3 is
   the SINGLE source of the accepted confrontation layout; §10 of the accepted card layout.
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
| Card caption budget | `CAPTION_BUDGET = 1024 - 50` | `apps/lab/features/board/intake_render.py:37` |
| `callback_data` | ≤64 UTF-8 bytes | Bot API |
| Album size | 2–10 items, caption on the LAST item | `libs.telegram.media_albums` card |
| Identity search cap | `_LIMIT = 20` → **10** at T11 | `apps/potential/services/identity_search.py:25` |
| Member tag | ≤16 chars, no emoji | queue §16 (6) |
| `ChatPermissions` | EXACTLY 16 fields (verified, §2 row 1) | §2 ledger |
| `ChatAdministratorRights` | EXACTLY 17 fields; we take 7 | §2 ledger |
| Fresh-DB migration count | `applied == 56` → **59** | `tests/libs/test_migrate_fresh_db.py:77` |
| UI latency | operator/manager waits ≤500 ms for any UI response | `architecture.md` |
| Mypy scope | `uv run mypy apps libs main.py` at ZERO | `testing.md` |
| `tests/` mypy ceiling | 27 (shrink-only ratchet) | `testing.md` §28 |
| Test command | `uv run pytest tests/` (full suite, ~30 s) | `testing.md` §1 |

### 0.5 Out of scope

The doctor branch (all of it) · the doctor surface's own two-rooms adoption · deploy / transport
migration · uz-translation glossary QA · identity-layer / person unification ·
`lab_partners.group_id` column DROP (post-big-bang, two-deploy rule) · data migration (prod never
ran the lab correspondence; dev rows drop with the code, queue §11 (10)) · any push or merge to
master without the owner's word.

---

## 1. Skill audit trail (§2 of `dev-plan`)

**Always-read (all four read IN FULL this session):**
- `python-idioms` — READ. Guard clauses over nesting; `dict.get` defaults; `frozenset` constants;
  `StrEnum`/`Literal` for closed sets; f-strings only; `if x is not None` where 0/""/False are
  valid (the `expanded` / `is_open` booleans); no mutable defaults; `enumerate` over
  `range(len)` in the confrontation's candidate numbering.
- `error-handling-patterns` — READ. Every new path takes the handler matrix: narrow catches,
  `raise … from e`, log-OR-raise, `except*` for TaskGroup, no bare `except Exception` in services,
  retry only on external I/O (and never stacked on an SDK that already retries).
- `structured-logging` — READ. Every new flow binds `flow_run_id` at entry and emits a
  `*_started`/`*_completed` pair at INFO; kwargs never f-strings; the userbot session path is
  NEVER logged.
- `python-testing-strategies` — READ. TDD per task, AAA, one concept per test, mock at the
  service boundary, `@pytest_asyncio.fixture`, no sleeps, `auto` mode so no `asyncio` markers.

**File-map matches (READ in full):**
- `telegram-features` — READ. The version gate that decides T9 (Bot API 10.2 → aiogram 3.30.0+),
  the middleware/filter order, the error matrix, `allowed_updates` on `set_webhook`, reactions,
  join requests, the 20/min group budget, and the colored-button `style` field.
- `postgres-patterns` — READ. Three migrations: `bigint`/`text`/`timestamptz`, identity PKs,
  an index on every FK and WHERE column, `$1` params only, JSONB codec already registered,
  N+1 avoided by ONE `UNION ALL` roster query.
- `python-layered-architecture` — READ. The new package `libs/rooms/` is layered
  handler→service→repository; ports (`RoomTranslator`) are `Protocol`s defined WITH the consumer
  and implemented in the adapter. The lifted card-sync seam (T7) is a service-layer module, not a
  service-to-service import.
- `python-design-patterns` — READ. `RoomTranslator` = Adapter over an external API (pattern 9),
  ONE impl so it stays a single-method Protocol. The daemon's command dispatch is a
  dict-of-handlers (pattern 4). The rich builders are plain functions, not classes — «start with
  functions».
- `async-python-patterns` — READ. The daemon uses `asyncio.start_unix_server` + a strong-ref task
  set; every background task is named and supervised; `asyncio.timeout()` never `wait_for`;
  `CancelledError` always re-raised.
- `redis-patterns` — READ. This plan adds NO new Redis STORE (the twin map is the DB feed — C12).
  The only Redis touches are the existing topic-turn queue and the `TopicService` thread cache,
  already keyed per group id.
- `docker-patterns` + `docker-networking-images` — READ. The prod daemon is a compose service:
  exec-form CMD, `init: true`, `restart: unless-stopped`, named volume for the session, log
  rotation, memory limit. No new network topology and no third-party image.
- `test-quality` — READ. Property/mutation targets named for the two pure modules this plan adds
  (`room_permissions` constants; the confrontation's pure `matched_line` composer).
- `mock-telegram-server` — READ. Its coverage table states outright that most admin/chat
  management methods are NOT implemented — the gap T9 and T39 close. Both follow its shape: a
  handler in `tests/mock_server/methods/`, a route key in `server.py::_route_method`, an
  `UpdateBuilder` entry per new update type, a feature test under `tests/mock_server/tests/`,
  then `/mock-sync`.
- `dry` (SKILL.md + all eleven `cards-*.md` shards) — READ IN FULL. See §3.

**Skipped, with proof:**
- `fastapi-patterns` — SKIP: this plan adds NO FastAPI route.
  `grep -rn "APIRouter\|@router.get\|@router.post" libs/api/routes apps/*/api` is untouched by
  every task below; the only `main.py` edit is `set_webhook`'s argument list (T36).
- `python-performance` — SKIP: no hot path. The mirror is I/O-bound behind the paced
  `GroupSender`, the feed writes one row per message, the rich builders run once per card
  repaint, and no loop in this plan runs over more than one lab's rooms (2) or one send's
  candidates (≤10).
- `ios-telegram-style` / `webapp-architecture` / `webapp-styles` / `webapp-testing` /
  `mobile-form-ux` / `js-performance` / `vanilla-js-modern` / `telegram-webapp` — SKIP: no
  webapp file is touched (`git diff --stat` of this plan's file list contains no `webapp/`).
- `tighten-types` / `try-except` — EXECUTE-time audit skills (they edit + verify code); run by
  `dev-execute` on the code written, not plan-reading skills.

**Suggested skill/rule improvement (PROPOSE only — never applied here):**
`dev-plan/file-map.md` has no row for MOCK-SERVER work, yet `testing.md`'s Mock-parity rule is
MANDATORY and this plan owes seven new routes plus two update builders. The
`mock-telegram-server` skill covers it, but nothing in the Plan stage's own file map points at
it — a plan that reads the map literally can miss the parity debt until Execute. A row
«new Telegram API surface / mock parity → `mock-telegram-server`» would close it. (Carried
unchanged from the cancelled plan; still true.)

---

## 2. External-API verification ledger (§3 of `dev-plan`)

Every line PROVEN against a current source THIS session (2026-08-06). "installed" = read off the
package in this worktree via `uv run python -c …`. "3.30 probe" = read off aiogram **3.30.0**
installed into a throwaway venv for exactly this purpose (`uv venv` + `uv pip install
aiogram==3.30`), because the repo still pins 3.29.1 until T9.

### Row 1 — aiogram 3.29.1 (Bot API 10.1) · INSTALLED, this worktree

| Item | Verified value |
|---|---|
| version | `aiogram 3.29.1`, `__api_version__ = 10.1` |
| `ChatPermissions.model_fields` | **16**: `can_add_web_page_previews · can_change_info · can_edit_tag · can_invite_users · can_manage_topics · can_pin_messages · can_react_to_messages · can_send_audios · can_send_documents · can_send_messages · can_send_other_messages · can_send_photos · can_send_polls · can_send_video_notes · can_send_videos · can_send_voice_notes` |
| `ChatAdministratorRights.model_fields` | **17**: `can_change_info · can_delete_messages · can_delete_stories · can_edit_messages · can_edit_stories · can_invite_users · can_manage_chat · can_manage_direct_messages · can_manage_tags · can_manage_topics · can_manage_video_chats · can_pin_messages · can_post_messages · can_post_stories · can_promote_members · can_restrict_members · is_anonymous` |
| `SetChatMemberTag` | `chat_id · user_id · tag (str \| None)` — **EXISTS already**; `tag=None` clears |
| `CreateChatInviteLink` | `chat_id · creates_join_request · expire_date · member_limit · name` |
| `ApproveChatJoinRequest` / `DeclineChatJoinRequest` | `chat_id · user_id` |
| `MessageReactionUpdated` | `chat · message_id · date · user · actor_chat · old_reaction · new_reaction` |
| `ChatJoinRequest` | `chat · from_user · date · bio · invite_link · user_chat_id · query_id` |
| dispatcher observers | `message_reaction` and `chat_join_request` are BOTH registrable |
| `resolve_used_update_types()` | returns ONLY the types with registered handlers |
| `InlineKeyboardButton.style` | **EXISTS** (`str \| None`) — the blue/green button colours need NO bump |
| `Bot.send_rich_message` | **EXISTS** — but see the blocker below |
| `InputRichMessage.model_fields` | **`html · markdown · is_rtl · skip_entity_detection` — NO `blocks`, NO `media`** |
| `InputRichBlock*` classes | **ABSENT** (`dir(aiogram.types)` has `InputRichMessage` + `InputRichMessageContent` and nothing else `InputRich*`) |
| `EditMessageText.rich_message` | **EXISTS** (`InputRichMessage \| None`) — a rich message IS editable |

**The bump's real reason, corrected here (the design said «both need `send_rich_message`»).**
3.29.1 already HAS `send_rich_message`, but its `InputRichMessage` accepts only `html`/`markdown`
— there is no block model at all. The accepted layouts need `InputRichBlockDetails` (collapsed
groups), `InputRichBlockPhoto` (the card's top image / a candidate's passport) and
`InputRichBlockListItem.has_checkbox` (native checkboxes), and **all three arrive with Bot API
10.2 = aiogram 3.30.0**. So T9's bump is not cosmetic: without it T12 and T13 cannot be written
at all.

### Row 2 — aiogram 3.30.0 (Bot API 10.2) · probed in a throwaway venv, 2026-08-06

| Item | Verified value |
|---|---|
| version | `aiogram 3.30.0`, `__api_version__ = 10.2`; `requires_python <3.15,>=3.10`; `aiohttp<3.15,>=3.9.0` (the CVE fix stays satisfied) |
| latest on PyPI | **3.30.0** is the newest release — the pin is `==3.30.0`, not a range |
| `SendRichMessage` fields | `chat_id · rich_message (InputRichMessage, REQUIRED) · business_connection_id · message_thread_id · direct_messages_topic_id · disable_notification · protect_content · allow_paid_broadcast · message_effect_id · suggested_post_parameters · reply_parameters · reply_markup` — **no `parse_mode`**; formatting is blocks or `html`/`markdown` on the payload |
| `Bot.send_rich_message(...)` | `(chat_id, rich_message, business_connection_id=None, message_thread_id=None, direct_messages_topic_id=None, disable_notification=None, protect_content=None, allow_paid_broadcast=None, message_effect_id=None, suggested_post_parameters=None, reply_parameters=None, reply_markup=None, request_timeout=None) -> Message` |
| `InputRichMessage` | `html · markdown · is_rtl · skip_entity_detection · blocks (list[InputRichBlockUnion] \| None) · media (list[InputRichMessageMedia] \| None)` |
| `InputRichBlockParagraph` | `type='paragraph' · text: RichTextUnion` |
| `InputRichBlockDetails` | `type='details' · summary: RichTextUnion · blocks: list[...] · **is_open: bool \| None**` — **COLLAPSED is `is_open=False`** (there is no `is_collapsed` field; the design's wording «COLLAPSED» maps to this) |
| `InputRichBlockPhoto` | `type='photo' · **photo: InputMediaPhoto** · caption: RichBlockCaption \| None` — confirms the kind MUST be resolved first (T4's rule): a document-stored passport cannot ride this block |
| `InputRichBlockList` | `type='list' · items: list[InputRichBlockListItem]` |
| `InputRichBlockListItem` | `blocks: list[...] · **has_checkbox: bool \| None** · **is_checked: bool \| None** · value: int \| None · type: str \| None` — the checkbox lives on the ITEM, not the list |
| `InputRichBlockSectionHeading` | `type='heading' · text · **size: int (REQUIRED, no default)**` |
| `RichTextBold` | `type='bold' · text: RichTextUnion` — bold is a NODE; HTML tags inside a block's text render literally |
| a block's `text` | accepts a LIST mixing plain `str` and RichText nodes — probed: `InputRichBlockParagraph(text=["Прочитал паспорт: ", RichTextBold(text="МУСЛИМА"), "."])` builds and dumps to `{'type':'paragraph','text':['Прочитал паспорт: ',{'type':'bold','text':'МУСЛИМА'},'.']}` |
| block `type` literals | `anchor · animation · audio · blockquote · collage · details · divider · footer · list · map · mathematical_expression · paragraph · photo · pre · pullquote · heading · slideshow · table · thinking · video · voice_note` |
| EDIT path | `EditMessageText.rich_message` — the card repaints via `bot.edit_message_text(chat_id=…, message_id=…, rich_message=InputRichMessage(blocks=[…]), reply_markup=…)`. **The API path EXISTS; whether the FORMATTING survives ten consecutive edits is what T10's live probe answers** (design §2.2 (2)) |

### Row 3 — Telegram Bot API `setWebhook` · core.telegram.org, fetched live

- `allowed_updates`: «Specify an empty list to receive all update types except **chat_member,
  message_reaction and message_reaction_count** (default). If not specified, the previous setting
  will be used.» → **passing a list REPLACES the set** (design grill №10 confirmed).
- `message_reaction`: «The bot must be an **administrator** in the chat and must **explicitly
  specify "message_reaction"** in the list of allowed_updates to receive these updates.»
- `chat_join_request` IS in the default set — once we pass an explicit list it MUST be named or
  the join approver dies silently.
- **In-repo fact:** `main.py:196,235` call `bot.set_webhook(url, secret_token=…, ip_address=…)`
  with NO `allowed_updates` today; `_discover_and_include_features` (`main.py:413`) runs BEFORE
  `_setup_webhook` (`main.py:425`), so `dp.resolve_used_update_types()` sees every router.

### Row 4 — PyroTGFork · PyPI, fetched live 2026-08-06

| Item | Verified value |
|---|---|
| latest release | **2.2.24** — still the newest (re-checked today, not recalled) |
| `requires_python` | `>=3.9` (we run 3.13) |
| yanked | **2.1.33.6** («type»), **2.2.19** (`ValueError … MessageEntityFormattedDate`), **2.2.20** (`TypeError … 'unix_time'`) — **pin exactly `==2.2.24`**, never a range |
| client | `Client(name, api_id=…, api_hash=…, workdir=…, session_string=…, in_memory=…, no_updates=…)`; lifecycle `await start()` / `await stop()` or `async with` |
| raw MTProto | `await client.invoke(raw.functions.…)` |
| methods needed | `create_supergroup()` · `promote_chat_member()` · `set_chat_permissions()` · `create_chat_invite_link()` · `export_chat_invite_link()` · `set_chat_title()` · `set_chat_photo()` |
| handlers | `DeletedMessagesHandler` / `on_deleted_messages()`, `RawUpdateHandler` / `on_raw_update()` |
| errors | Pyrogram-family `RPCError` subclasses (`FloodWait` carries `.value` seconds); the daemon catches `RPCError` per command and answers the socket with a typed error — never crashes the process |

**UNVERIFIABLE AT PLAN (explicit flags, §2 LAW):**
- (a) Whether the HIGH-LEVEL `on_deleted_messages` callback carries a usable `chat.id` for a
  SUPERGROUP deletion could not be settled from a current source. **The plan does not depend on
  it** — T17 observes deletions through `on_raw_update` and reads
  `raw.types.UpdateDeleteChannelMessages(channel_id, messages)`, whose field set IS documented.
  T20's live-fire probe confirms the shape before the mirror trusts it.
- (b) `messages.updatePinnedForumTopic` on General (topic 1) — UNPROVEN; T20's first probe.
  (Name corrected at E2 against the installed 2.2.24 — it is NOT on `channels`; see T16.)
  Failure = cosmetic skip, never a bootstrap abort.
- (c) Every live MTProto call needs the owner's service number + api pair. The DEV half is
  SUPPLIED and already logged in (see the hand-off): account `7172139170`, session
  `/root/.tg_rooms/dev/tg_rooms_dev.session`, pair `TELEGRAM_API_ID=34193717` (queue §15 (5a) DEV
  OVERRIDE). The PROD half is owner-deferred — T20's prod rows stay blocked.
- (d) Whether a rich message's block FORMATTING survives repeated `editMessageText` — T10.

### Row 5 — google-genai (Gemini) · in-repo proven surface

The translator adds NO new client: it takes the SAME `genai.Client` built by
`libs/llm/gemini/client.py::build_gemini_client` (Vertex, service-account ADC,
`HttpRetryOptions(attempts=3, http_status_codes=[408,429,500,502,503,504])` — SDK-NATIVE retry,
never stacked with stamina).

| Item | Proven at |
|---|---|
| call | `await client.aio.models.generate_content(model=…, contents=…, config=…)` — `libs/vision/classifier.py:67` |
| config | `types.GenerateContentConfig(response_mime_type="application/json")` — `libs/vision/classifier.py:62` |
| errors | `google.genai.errors.APIError` — the ONE catch; degrade, never page from the label layer — `libs/vision/classifier.py:70` |
| usage | `resp.usage_metadata` → `libs.llm.gemini.cost.usage_to_cost(usage, model)` → `LlmUsageRecorder.record(...)` — `libs/vision/classifier.py:106-119` |
| model | `settings.gemini_flash_model` = `"gemini-3.5-flash"` — `libs/core/config.py:114` |
| concurrency | the translator gets its OWN module-level `asyncio.Semaphore(4)` (the `REVIEW_SEMAPHORE` precedent — NOT a `ClaudePool`) |
| retry registry | **No new `_EXTERNAL_RETRY_REGISTRY` row** — the row belongs to the CLIENT module (`libs/llm/gemini/client.py`, already listed at `tests/test_rule_guards_drift.py:293`); `gemini_reader.py`/`classifier.py` are the precedent of a consumer module with no row of its own |

### Row 6 — asyncpg / Postgres migrations · in-repo, counted this session

`db/migrate.py:21-30` — `MIGRATION_NAMESPACES` is an insertion-ordered dict applied
**`call_bot` → `potential` → `lab` → `conduit` → `doctor`**. Highest file per namespace TODAY:
`call_bot/026_phone_digits_check.sql` · `lab/011_drop_note_uz.sql` ·
`conduit/011_passport_expiry.sql`. A table's FK targets therefore decide its directory:

| Table | FK targets | Creating migration of each target | Verdict |
|---|---|---|---|
| `rooms` | none | — | **`call_bot/027_rooms.sql`** |
| `room_messages` | `call_bot.rooms` · `call_bot.files` | `call_bot/027` · **`conduit/001_files.sql`** | **`conduit/012_room_messages.sql`** |
| `room_send_surfaces` | `call_bot.lab_sends` · `call_bot.rooms` | **`lab/001_init.sql`** · `call_bot/027` | **`lab/012_room_send_surfaces.sql`** |

Fresh-DB count `tests/libs/test_migrate_fresh_db.py:77` `applied == 56` → **59**
(call_bot 25→26, lab 11→12, conduit 11→12).

### Row 7 — structlog / stamina / dishka · unchanged versions, in-repo patterns reused verbatim.

### Row 8 — systemd (dev daemon) · the unit follows the shipped
`tooling/selfheal/systemd/selfheal-saturday.timer` precedent (a service unit, no timer).

### Row 9 — mock server (`tests/mock_server/`) · in-repo, read this session

Routed today (`server.py::_route_method`): sendMessage · sendMessageDraft · deleteMessage ·
deleteMessages · editMessageText · editMessageReplyMarkup · editMessageCaption ·
editMessageMedia · sendPhoto · sendVideo · sendVideoNote · sendMediaGroup · sendDocument ·
createForumTopic · editForumTopic · editGeneralForumTopic · closeForumTopic · reopenForumTopic ·
deleteForumTopic · hideGeneralForumTopic · pinChatMessage · setMyName/Description/
ShortDescription (+ getters) · answerCallbackQuery · getFile · getMe · setMyCommands ·
deleteMyCommands · setWebhook · deleteWebhook · getUpdates · sendChatAction.
**NOT routed and required by this plan:** `sendRichMessage` (T9) · `setMessageReaction` ·
`approveChatJoinRequest` · `declineChatJoinRequest` · `createChatInviteLink` ·
`setChatMemberTag` (T39). `editMessageText` IS routed but must learn the `rich_message` argument
(T9). The parity drift-lock (`tests/mock_server/tests/test_api_parity_drift.py`) greps
`(\w+\.)?_?bot\.<snake_method>(` across `apps/` + `libs/` and asserts each camelCase name is a key
in the route map — so every new production call MUST land its mock route in the SAME task.

---

## 3. Catalog check (REUSE ledger — §3 of `dev-plan`)

**Cards read (ALL eleven shards + SKILL.md, in full, this session):** `SKILL.md` ·
`cards-lab.md` · `cards-libs.md` · `cards-libs-telegram.md` · `cards-libs-flows.md` ·
`cards-libs-flows-confirm.md` · `cards-libs-llm.md` · `cards-libs-models.md` ·
`cards-libs-repositories.md` · `cards-libs-vision.md` · `cards-potential.md` · `cards-doctor.md`.
**Symbol shards grepped (`docs/system/dry-symbols/`, never read whole):** `rich`, `confront`,
`anchor`, `repaint`, `room`, `mirror`, `translate`, `roster`, `permission`, `invite`, `tag` — no
component builds a rich message, repaints two card copies from one seam, anchors a reply from
code, stores rooms, mirrors messages between groups or drives an MTProto userbot.
**Reuse probe RE-RUN this session** (the design's probe did not name the fixes' own new pieces):
`uv run python -m tooling.dry.probe.reuse_probe "identity confrontation rich message builder,
checklist card rich blocks builder, both-copies card repaint seam, code-owned reply anchor at send
seam, single-line escalation turn, confrontation answer buttons handler, ladder filter removal"`
→ nearest hits are `libs/models/enums.py` (`SpeakerRole`, `Surface`, `FileCategory`) and
`libs/core/config.py` (`LabBindingConfig`, `Settings`); repo-wide duplicate families **22**, ALL
pre-existing potential-pipeline flow/picker/render boilerplate (track_d flow pairs,
archive/return pairs, `sub_*` render pairs, one `redis_call_state` pair) — **none overlaps this
plan's new components**, so no preparatory extraction task is owed.

**REUSED (composed, never re-implemented):**

| Component | Used by | Card |
|---|---|---|
| `libs.telegram.file_send` (`send_file`, `resolve_kind`, `send_as_photo_or_document`, `SendOpts`) | T4's brain photo path, T12's candidate photos, mirrored files | cards-libs-telegram |
| `libs.telegram.media_albums` (`post_file_albums`, `partition_for_albums`, `input_media_for`) | T6's delivery pack, mirrored albums | cards-libs-telegram |
| `libs.telegram.group_sender` | every group post/edit (T6, T7, T30–T38) | cards-libs-telegram |
| `libs.telegram.speech::compose_relayed_speech` | every mirrored human line (T35) | cards-libs-telegram |
| `libs.telegram.board_card` (`topic_jump_button`, `jump_link`, `compose_topic_title`, `card_button_rows`, `bold_card_header`, `compose_card_body`) | twin cards, T13's keyboard rows | cards-libs-telegram |
| `libs.telegram.download` | unchanged; the daemon adds no download | cards-libs-telegram |
| `apps.lab.features.board.card_ops` | EVERY card post/edit — T7's lifted seam calls it, never around it (ast-grep `use-card-ops-edit-card-caption`) | cards-lab |
| `apps.lab.features.board.card_dates` | the header date of every copy (T7, T31) | cards-lab |
| `apps.lab.services.board_service::post_topic_anchor` | the topic copy's post/rebuild | cards-lab |
| `libs.topics.topic_service` | twin topic creation, the General rename | (spec `general-board.md`) |
| `libs.core.uzbek_latin::guard_uzbek_latin` | the translator's UZ output seam (T34) | cards-libs |
| `libs.llm.gemini.client` + `libs.llm.gemini.cost` + `libs.llm.usage.LlmUsageRecorder` | the translator's transport + cost row (T34) | (in-repo, §2 row 5) |
| `libs.flows.delivered_refs` + `record_delivered_ref` | unchanged; the mirror adds no second delivery map | cards-libs-flows |
| `libs.flows.brain_markers` | `[[REPLY:]]` stays an OVERRIDE at T5 — the grammar is untouched | cards-libs-flows |
| `libs.flows.group_confirm::reply_marker_params` | T5 extends it with a code-owned DEFAULT; the validation arm is unchanged | cards-libs-flows-confirm |
| `libs.telegram.direct_address::is_direct_address` | the narrowed brain entry (T40) | cards-libs-telegram |
| `libs.middleware.feature.topic_group_guard` | unchanged structure, wider inputs + one per-surface flag (T27) | (spec) |
| `libs.files.pdf_preview` | unchanged — it already feeds `send_as_photo_or_document` | cards-libs |

**BUILT NEW (no catalog neighbour — each gets its own card at T45):**
`apps/lab/features/board/card_sync.py` (T7 — the both-copies seam) ·
`apps/potential/features/potential_pipeline/render/identity_confrontation.py` (T12) ·
`apps/lab/features/board/rich_card.py` (T13) · `libs/rooms/repo.py` · `libs/rooms/feed.py` ·
`libs/rooms/mirror.py` · `libs/rooms/translator.py` · `libs/rooms/roster.py` ·
`libs/telegram/room_permissions.py` · `tooling/mcp/tg_rooms/`.

**Card UPDATES owed in the SAME commit as their component change (dry SKILL §1):**
- `cards-libs-flows.md` → `libs.flows.brain_reply_send`: its «NOT for / do not merge with:
  `libs.telegram.file_send`» verdict is REVERSED by T4 (the design's fix №1). The card's
  claim and the `test_file_send_guard` allowlist entry go together — T4 edits both.
- `cards-lab.md` → `apps.lab.features.board.card_ops`: its Example cites
  `send_service._edit_board_card`, which T7 retires; the example moves to the new seam.
- `cards-libs-flows.md` → `libs.flows.topic_turns`: T5 adds a per-line `own_batch` flag — a new
  extension point line.

---

## 4. Norms & safeguards (invariants that must never break)

1. **Naming** (the dry glossary's shapes): `build_*` / `render_*` for surfaces, `<x>_for_<y>` for
   maps, `ensure_*` for guards. New public names: `build_identity_confrontation` ·
   `build_rich_card` · `sync_card_copies` · `RoomRef` · `RoomFeed` · `RoomMirror` ·
   `RoomTranslator` · `GeminiTranslator` · `RoomRoster` · `room_send_surfaces` ·
   `ROOM_MEMBER_PERMISSIONS` · `ROOM_BOT_ADMIN_RIGHTS`.
2. **Typing.** Closed sets are `StrEnum`/`Literal`, never bare `str`:
   `RoomLanguage = Literal["ru","uz"]`, `RoomPlace = Literal["general","girl_topic"]`,
   `FeedKind = StrEnum{message,edit,reaction,deletion_note}`,
   `AuthorKind = StrEnum{human,bot_mirror,bot_own}`, `OwnerKind = StrEnum{lab,doctor}`,
   `CardCopy = Literal["board","topic"]`. Constant collections are `frozenset`; in-process shapes
   are frozen `@dataclass(slots=True)`; I/O boundaries are Pydantic; interfaces are `Protocol`;
   absence is `| None` — never a sentinel string. `mypy --strict` clean on first run; no `Any`,
   no bare generics.
3. **Logging.** Every new flow: `bound_contextvars(flow_run_id=str(uuid4()))` at entry, an INFO
   `*_started` and a matching `*_completed`, `contact_id`/`send_id`/`room_id` where known,
   `module=lab` for lab-wired code. Names are analytics keys — add, never rename. The park-wide
   pairing guard (`tests/test_rule_guards_drift.py`) and the lab enumeration
   (`tests/apps/lab/test_logging_events.py`) both apply — a new lab flow adds its row there in
   its own task.
4. **Errors.** Handler matrix per `error-handling.md` §2. Mirror seam: a translation failure
   degrades to the ORIGINAL text + `room_mirror_untranslated` at ERROR — never drop, never block.
   A twin POST failure pages `room_mirror_post_failed` at ERROR and keeps the original standing.
   The DB feed row is written BEFORE the twin post, so a post failure leaves a recoverable row.
5. **No silent bot failure toward a human** — every refusal a person can trigger shows the exact
   string in the exact shape (message vs toast, queue §12 (3)), with a UZ-branch test.
6. **No hardcoded refusal strings in Claude's lane** — including emoji (queue §11 (4)). Code keeps
   the VERDICT value; the sentence is Claude's. This binds T41 and nothing before it.
7. **Secrets.** The userbot session path and the prod bot token NEVER appear in a log line, a test
   fixture, or a repo file. The prod profile blocks `logOut`/`close`/`setWebhook`/`getUpdates`
   IN CODE (queue §15 c1).
8. **Migrations.** Additive only; `lab_partners.group_id`, `lab_sends.topic_thread_id`,
   `lab_sends.board_message_id` and `snapshot.header_message_id` are retired to BACKWARDS-READ
   (no writer after cutover) and dropped in a LATER phase — `database.md` §19 two-deploy. An
   applied migration is NEVER edited (`database.md` §18) — a wrong shape is fixed by a NEW file.
9. **Ratchets.** `tests/tooling/dry/test_size_ratchets.py` (no NEW `# noqa` of a ratcheted family
   — an over-cap signature is fixed by extraction or a param bundle, never a suppression) and
   `tests/test_rule_guards_drift.py::test_no_container_get_in_business_code`. A handler that would
   exceed the 5-dep cap (`handlers.md` §2) takes a bundle key.
   `tests/test_rule_guards_drift.py::test_tests_dir_mypy_errors_do_not_grow` ceiling **27**.
10. **Every lab group edit rides `GroupSender`** — `tests/apps/lab/test_no_direct_group_io.py` is
    the transport lock. The rich sends (T12/T13) go through it too; where `GroupSender` has no
    method for a new API call, the task ADDS it there rather than reaching for the raw `bot`.
11. **The card is posted/edited ONLY through `card_ops`** (ast-grep rule
    `use-card-ops-edit-card-caption`). T13 changes what `card_ops` SENDS (rich instead of a photo
    caption); it never moves the call site out.
12. **Timezone.** Every date a human reads is Tashkent via `libs/core/timezone.py`; the feed's
    `created_at` is `timestamptz` (UTC). `.claude/rules/timezone.md` gains a row ONLY if a new
    human-facing date appears — this plan adds none (the card dates are unchanged).
13. **The 1000-line file cap** (`tooling/dry/size-baseline.json`, shrink-only). Two files are
    already near it — `apps/lab/services/lab_intake_service.py` and `libs/flows/brain_dialog.py`.
    T7 REMOVES ~110 lines from the first (the lifted seam); no task may ADD to either without
    checking `uv run pytest tests/tooling/dry -q` in the same run.

---

## 5. Clarify log — every ambiguity found at Plan and its resolution

C1–C18 are the cancelled plan's rows (`635e7f0ef`), carried with the T0-reconcile amendments
folded in. C19–C30 are this plan's own, raised by the FIX half the cancelled plan never covered.
**The Plan stage asks the owner nothing** — every row below was decided here. Two of them (C19,
C21) were then REPORTED to him in the session's findings table, and he ruled on both the same
day; their rows carry his ruling and his verbatim words.

| id | Question | Resolution (binding) |
|---|---|---|
| **C1** | Which migration NUMBERS are free? | `call_bot` highest is `026`, `lab` `011`, `conduit` `011` → **`call_bot/027_rooms.sql` · `conduit/012_room_messages.sql` · `lab/012_room_send_surfaces.sql`**; fresh-DB `applied == 56` → **59**. |
| **C2** | Which migration NAMESPACE per table? | The FK targets decide (§2 row 6 table). `rooms` has no FK → `call_bot`. `room_messages` FKs `conduit`-created `files` → `conduit`. `room_send_surfaces` FKs `lab`-created `lab_sends` → `lab`. The fresh-DB test is the proof. |
| **C3** | The allowed-set union needs doctors + nurses, but `apps/lab` may not import `apps/doctor`. | The union lives in **`libs/rooms/roster.py`** (`RoomRoster`), reading `lab_partner_operators` + `managers` + `doctor_partners` + `nurses` directly. Both `apps/lab` and (later) `apps/doctor` consume it; no cross-project import. |
| **C4** | The guard's `is_bot` branch only sees `Message` — a REACTION the bot sets on the twin comes back as a `message_reaction` update. | The mirror's reaction arm DROPS an update whose actor is our bot (`upd.user is not None and upd.user.id == bot.id`, or `actor_chat` is the room itself), logging `room_reaction_echo_dropped` at DEBUG. Pinned by a test that feeds the bot's own reaction and asserts zero `setMessageReaction` calls. |
| **C5** | Which PyroTGFork handler observes a supergroup deletion? | **`on_raw_update`** + `raw.types.UpdateDeleteChannelMessages(channel_id, messages)` — a documented field set. The high-level `on_deleted_messages` is NOT relied upon (§2 row 4 flag a). T20 confirms the shape live before the mirror trusts it. |
| **C6** | Are BOT-authored room texts mirrored? | **YES — both rooms, always.** A code-composed string uses its own `_t` half per room; a CLAUDE-composed sentence is translated by the SAME `RoomTranslator`. Anchor = the twin of the message it replies to. Feed rows: `bot_own` (origin) + `bot_mirror` (twin). |
| **C7** | A reschedule reuses the card + topic but writes a NEW `lab_sends` row — who owns the surfaces? | **TRANSFER, in one transaction:** `LabRoomsRepository.transfer_surfaces(old_send_id, new_send_id)` re-points every row (thread/board/header ids preserved); the old send keeps none. Never two live sends pointing at one message id. |
| **C8** | Member-tag words: the owner gave FOUR UZ words but FIVE RU. | Pin UZ chief doctor = **«bosh shifokor»** (13 chars, the standard Uzbek term). Every other word is the owner's verbatim. **NOT brought to the owner** — Uzbek wording is the session's own duty and is never shown to him for veto (his standing order, repeated 2026-08-06). |
| **C9** | `allowed_updates` — how is the list built without killing an unnamed surface? | `allowed_updates=sorted(dp.resolve_used_update_types())` at the ONE `set_webhook` site, computed AFTER router discovery (`main.py:413` precedes `:425`). Drift-locked: a test builds the production dispatcher and asserts the resolved set CONTAINS `message`, `edited_message`, `callback_query`, `chat_join_request`, `message_reaction`. |
| **C10** | Does the translator need its own retry? | No. It rides `build_gemini_client`'s SDK-native `HttpRetryOptions` (never stack stamina — `error-handling.md` §4). No new `_EXTERNAL_RETRY_REGISTRY` row. |
| **C11** | How is a translation call accounted? | `LlmPurpose.TRANSLATE = "translate"` — a NEW member of the existing StrEnum (stored as text, no DB enum), recorded with `provider=GEMINI`, `surface=Surface.LAB_OPERATOR`, `contact_id` when the line belongs to a girl topic. |
| **C12** | Twin lookup — Redis cache or DB? | **DB only** (`room_messages.mirror_of` + index `(room_id, message_id)`). A Redis cache would be a second source of truth for a fact the feed must hold anyway. |
| **C13** | `place` — enum or text? | TEXT values `general` / `girl_topic`, typed in code as a `Literal` (the `brain_dialogs` precedent). `room_id` is an FK to `rooms.id`, never a parallel text enum. |
| **C14** | What happens when the second room's topic creation fails? | `ensure_send_surface` is per-room and idempotent by persisted state. A failed room leaves its `room_send_surfaces` row absent; the watchman sweep re-attempts. The mirror SKIPS a room with no surface row and logs `room_mirror_no_twin_surface` at WARNING — it never posts a girl's line into General. |
| **C15** | The fixes rewrite the seams the concept half names. | **T0 is a mandatory reconcile task** and it runs at the head of EVERY Execute session — E1, E2 and E3 (§6a) — because the tree moves in between. This plan names BEHAVIOUR + symbols, never line numbers, for exactly this reason. |
| **C16** | Does the potential-side manager card lose anything at teardown? | No. The manager keeps send/reschedule/close/change-program; only the lab CORRESPONDENCE arms die (thread performer=lab, unread badges, «Ответить/Прочитано» for lab). The DOCTOR arms are untouched. |
| **C17** | Which language does a Claude answer arrive in? | UZ, as today (`output_language="uz"`, `guard_uzbek_latin` at the engine seam). The RU room receives the translated twin (C6). |
| **C18** | Who resolves a speaker's ROLE for `compose_relayed_speech`? | `RoomRoster.role_of(lab_id, telegram_id)` → `SpeakerRole`, resolved at WRITE time and stored on the feed row (`speaker_role`), so a later role change never rewrites history. |
| **C19** | Fix №3 gives the confrontation NUMBER buttons and «✖️ Совпадений нет», but neither the queue nor the design says what a press DOES — nor what happens when the manager presses nothing. | **RULED BY THE OWNER 2026-08-06 (in chat), both halves.** (a) **The buttons ARE the manager's answer.** A number press = «this is her» → the code commits the link exactly as `link_by_passport(linked_contact_id=…, matched_on=…, confidence="partial", confirmed_same_name=True)` does today, then re-renders her card. «✖️ Совпадений нет» = `IDENTITY_REFUTED` for EVERY listed candidate in one transaction (the pair is never re-asked). Answering in WORDS keeps working — the buttons are the fast path, not the only one. (b) **The turn CANNOT be skipped** (owner verbatim: «она не может пропустить этот ход, Клод скажет нажми одну из кнопок, он умный и должен напомнить, сообщение уже висит»). While the question is open, the brain OPENS every following answer by asking her to press one of the buttons, in HIS OWN words (no hardcoded string — queue §11 (4)), and does NOT carry out the action she asked for until she answers. He never re-posts the confrontation: the message is still hanging in the chat, and a second copy is exactly the noise fix №2 removed. What makes this possible in code: the confrontation writes `IDENTITY_CHECK_PENDING` for every listed candidate at POST time, and the producer's STATE gains an open-question line so the brain sees it on EVERY turn, not only when a fresh `search_identity` runs. |
| **C20** | Who composes the «Совпадает: …» line — code or the brain? Queue §3 (c) says «the brain keeps the sentence-level judgement», but §3's own wording RULE is fully mechanical. | **CODE.** The rule is derivable with no judgement: for each key in `matched_on`, a key the SHOWN passport photo proves (`passport_no`, `dob`) is printed as its bare FIELD NAME; a key no photo can show (`phone`) is printed as its raw VALUE with no label; when the candidate has no photo to show, every key is printed as its raw value. Never both forms for one fact, never the word «телефон» beside digits, never a value legible on the shown photo. What survives on the brain side is the RULE as documentation plus the duty to CALL the tool — no composition. This is what «the LAYOUT is code» means in practice, and it is the only reading under which the 13 probed cases can be pinned by tests. |
| **C21** | If the code posts the confrontation, what stops the brain composing its own screen B on the same turn? | Nothing in code — so **T12 ships a BRAIN DELTA in the same task**: the producer brain's «Identity confrontation — screen B» section (`ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`) stops describing a message and starts describing a CALL (`confront_identity` after `search_identity` when a non-exact match exists) plus silence for that turn, and adds the C19 (b) open-question reminder. `door_brain` is `closed` in the selfheal DB, but that door binds the SELF-REPAIR machine, not a cycle stage's own owner-approved deliverable — the same scope rule the breaker carries, and the live precedent is `9bac8ffb3 feat(lab-dob): the brain delta` (a phase-owned `ai/**` change, 2026-08-05), `0551bb0f3` and `b96134d4c`. The «мозг вне полигона не трогать» rule governs POLYGON findings, not a design-mandated delta. **APPROVED BY THE OWNER 2026-08-06 in chat («да все верно!») after the reasoning above was put to him.** |
| **C22** | Fix №9 says «one reply PER FILE», but `TopicTurnConductor` batches a topic's lines into ONE runner call, so a pack of unclear files yields ONE brain reply. | **Both halves are built.** (a) The ANCHOR becomes code's: `ObserverSeam` gains `default_reply_to: int | None`, and `reply_marker_params` falls back to it when the brain emitted no `[[REPLY:]]`. (b) `TopicLine` gains `own_batch: bool = False`; a line pushed with it is committed as a batch of exactly ONE (the conductor cuts the batch at the first `own_batch` line it peeks past the first position). `_fork_exception` pushes its escalation line with `own_batch=True`, so N unclear files produce N turns, each anchored to its own file. Default `False` keeps the doctor surface byte-identical. |
| **C23** | Fix №2 deletes the render — does the `PendingIdentity` thread die too? | **YES**, the re-grep confirms today's finding: `card.pending_identity` has exactly ONE reader (`build_pending_identity_part`, `render/main_card.py:102`), fed by `card_service.py:116` from `fold.py:224`'s `compute_pending_identity` (`fold.py:140`). The whole thread goes: the two render call sites, the builder, `pending_identity_line`/`pending_identity_full` (`analysis_templates.py:233,240`), the `TrackFold`/`PotentialCardData` field, `compute_pending_identity` and `apps/potential/models/pending_identity.py`. The `identity_check_pending` EVENT and `identity_search`'s `pending` flag STAY. |
| **C24** | T7 lifts `_sync_card`, which carries the F2-62 lost-twin RECREATE. `send_service`'s four board-only tails have no recreate today. Does the lift change their behaviour? | **Yes, deliberately, and it is an improvement the owner's rule requires.** After T7 a came/no-show/rename/program-switch repaint that finds a card gone re-posts it instead of warning. The recreate is already degrade-safe per copy (each arm catches its own `_RECREATE_DEGRADE` + asyncpg errors). The task's tests pin both: all copies repainted on the happy path, and a lost copy recreated without skipping the other. |
| **C25** | Where does the lifted seam LIVE? `_sync_card` is on the APP-scoped `LabIntakeService`; `_edit_board_card` is on the REQUEST-scoped `SendService`. | A new module **`apps/lab/features/board/card_sync.py`** beside `card_ops` (design §4.3: «a small card-sync module beside `card_ops` — not a service-to-service import»). It exposes `sync_card_copies(deps, send_id, group_id, snapshot)` taking a frozen `CardSyncDeps(sender, repo, files, bot)` bundle, so both scopes construct it from what they already hold and neither service imports the other. |
| **C26** | Does the rich card (T13) still ride `card_ops`, and can a rich message even be edited? | Yes to both. `card_ops.post_card_photo` / `edit_card_caption` keep their names and call sites; their BODIES switch to `bot.send_rich_message` / `bot.edit_message_text(rich_message=…)` (both fields verified in §2). The message stops being a photo message, so `editMessageCaption` no longer applies — `edit_card_caption_raw` becomes `edit_card_rich_raw` internally while keeping the same ast-grep-visible call surface. T10's probe decides whether this arm ships at all. |
| **C27** | T13 deletes `board_expanded` — but T7's seam reads it. | T7's seam takes the render as INPUT (`expanded` stays a parameter), so T13's deletion changes the CALLERS, not the seam (design §2.2 (7)). `board_expanded` has **9 production hits** (`board_service.py:439,488,490` · `send_service.py:559` · `models/snapshot.py:106,163` · `lab_intake_service.py:2052` · `lab_repo.py:485,490`) plus 7 test hits; T13 removes all of them and the persisted key, keeping `LabSnapshot`'s backwards-read default so old rows still parse. |
| **C28** | Fix №5 drops the ladder — does anything else read it? | The ladder is one `if` block at `identity_search.py:186-187` with no other consumer; its test is the «Ladder ordering» case, which becomes «everyone found is returned». `_LIMIT` moves 20 → 10 at `:25`. The refuted-pair suppression (`:181-182`) and the `pending` flag STAY. |
| **C29** | Old clients render a rich message as «сообщение не поддерживается». What does the code do? | **Nothing** — there is no client-version signal in the Bot API and a dual-send would double every card forever (design §2.2 (1)). T14 is the ORGANIZATIONAL gate instead: the owner announces the update, and the acceptance probe confirms on real devices before phase 4 closes. Accepted residual: a manager who skips the update sees the stub until they update. |
| **C30** | `libs/flows/brain_reply_send.py` sits in `test_file_send_guard`'s allowlist with the reason «the `[[PHOTO:]]` ids are whitelisted … the group-shaped `send_file` does not fit». T4 reverses that. | The allowlist entry is REMOVED in T4 — and it must be, because the same test carries `test_stale_allowlist_entries`, which reds an entry whose module no longer sends. The dry card `libs.flows.brain_reply_send`'s «NOT for» line is edited in the same commit (dry SKILL §1: a card update ships WITH its component change). |

**Nothing is left open.** C19 and C21 were put to the owner in chat on 2026-08-06 and he RULED on
both — C19 gained its (b) half from his own words, C21 was approved verbatim («да все верно!»).
Neither is a pending veto candidate any more.

---

## 6. Task graph

Stages are the design's seven phases. `[P]` = truly independent of every other `[P]` in the same
phase.

```
T0   reconcile (blocks everything)
P1   T1[P] №2 banner        T2[P] №4 age line      T3[P] №6 reschedule reason
P2   T4 №1 kind-safe send   T5 №9 anchors+own_batch   T6 №9d delivery album
P3   T7 card-sync seam      T8 sweep + drift-lock
P4   T9 aiogram 3.30 + mock   T10 edit probe (gates T13)   T11[P] №5 search
     T12 №3 confrontation + brain delta      T13 №10 rich card      T14 client-update gate
---  LIVE GATE (fixes accepted live, escalations rare — queue §11 (11)) ---
P5   T15[P] permissions   T16[P] pyrotgfork pin   T17 daemon   T18 MCP   T19 units   T20 live-fire
     T21 mig 027 rooms    T22 mig conduit/012 feed   T23 mig lab/012 surfaces   T24 registry
     T25 roster   T26 arrival role gate   T27 General opens   T28 per-room language   T29 join+tags
P6   T30 surfaces per room   T31 repaint-ALL seam   T32 twin links   T33 reschedule reuse
     T34 translator   T35 mirror core   T36 edits+reactions+allowed_updates   T37 deletions
     T38 bot-text twins   T39 mock parity
P7   T40 narrow brain entry   T41 Claude's two jobs   T42 relay teardown (C)   T43 sweep removal
     T44 consumer sweep + deletions (B)   T45 knowledge-sync   T46 green gate
```

**Dependency edges.** T0 → everything · T4 → T12 (a document-stored passport must be kind-resolved
before it can ride `InputRichBlockPhoto`) · T5 → T12 (the confrontation's anchor is the seam's) ·
T7 → T13 (the seam exists before the render it repaints changes) · T9 → T10 → T13, T9 → T12 ·
T11 → T12 (the 10-cap and the ladder-free result set are the builder's input) · T13 → T14 ·
**T14 → LIVE GATE → T15** · T21 → T22 → T23 → T24 → (T25…T33) · T21 → T29 (the invite link is a
`rooms` column) · T25 → T29 · T23+T24 → T30 → T31 → T32 · T23 → T33 · T34 → T35 → T36/T38 ·
T17 → T37 · T29+T35+T36 → T39 (the parity lock can only go red once the production calls exist) ·
T42 AFTER T40/T41 · T44 AFTER T42/T43 (the queue §13 C→B order is load-bearing) · T45/T46 last.
**Not `[P]`:** anything that resolves the Dishka container depends on every task that creates the
files a provider constructor reads (DI §6 trap, repair 89) — T24 resolves the real graph, so it is
never `[P]` against T21–T23.

**Per-task run commands (the norm, so each task body does not repeat it):**
`uv run pytest <the task's named test path> -q` at every TDD step, then `uv run pytest tests/`
(FULL suite) before the task's commit. A task is DONE only with both green;
`uv run mypy apps libs main.py` must stay at ZERO after every task that touches `apps/`/`libs/`.

**Per-task rollback (the norm):** every task is ONE commit and reverts cleanly with
`git revert <sha>`; the three migrations are the exception — an applied migration is never edited
(`database.md` §18), so a wrong shape is fixed by a NEW migration. Review the DDL before
committing T21/T22/T23.

**E2E marker norm:** every NEW E2E test module carries
`pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]` and NO
`xdist_group` (`testing.md` §19, drift-locked by
`tests/test_rule_guards_drift.py::test_e2e_modules_carry_timeout_mark`).

**Boundary guards this plan MUST keep green (checked in the task that touches its package):**
`tests/apps/lab/test_no_direct_group_io.py` (every lab group send/edit rides `GroupSender` — T6,
T7, T13, T30–T38) · `tests/libs/telegram/test_file_send_guard.py` (+ its stale-allowlist arm —
T4) · `tests/apps/lab/features/board/test_card_parse_mode_boundary.py` (the card-HTML vs
plain-site boundary — T13, T35, T38) · `tests/libs/middleware/test_content_filter_drift.py`
(unchanged — no new `waiting_*` state) · `tests/apps/potential/drift_locks/test_one_boundary.py`
(no second `ANALYSIS_ACCEPTED` reader — T12 must not add one) ·
`tests/tooling/dry/test_size_ratchets.py` + `tests/test_skill_size_drift.py` (the 250-line house
cap on any card shard T45 adds) · `tests/mock_server/tests/test_api_parity_drift.py` (T9, T39) ·
`tooling/dry/ast-grep/rules/use-card-ops-edit-card-caption.yml` (T7, T13) ·
`tests/test_rule_guards_drift.py` (flow-event pairing, `container.get`, tests-mypy ceiling).

---

## 6a. Execute sessions — THREE parts, ONE file (owner 2026-08-06)

The owner split Execute into three fresh sessions. The PLAN is not split: §0–§6 govern all three
parts, and duplicating them into three files is how the cancelled plan's part 2 became «not
followable without part 1». Each session `/clear`s, reads this file, and works its own range.

| Session | Range | Tasks | Model | State at its end |
|---|---|---|---|---|
| **E1** | T0 → T14 | 15 | Opus 5 | All nine fixes shipped; stops EXACTLY at the live gate |
| — | **LIVE GATE** | — | — | The owner accepts the fixes live; escalation traffic is calm |
| **E2** | T15 → T31 | 17 | Opus 5 | Rooms exist, a send has its card+topic in EVERY room, and the repaint seam already covers N copies |
| **E3** | T32 → T46 | 15 | Opus 5 | The mirror, the narrowed brain, the teardown, the docs, the green gate |
| — | **Post-work** | — | **Fable** | ONE for the whole row; writer ≠ reviewer |

**Why the second cut falls at T31 and not at T30** (the round-16 boundary): T30 creates the card
and topic in every room, and T31 teaches the seam to repaint all of them. Cutting between them
would leave dev in a «four copies exist, two get repainted» state that the next session would have
to repair before it could start. One extra task buys that away.

**Every session's first act is T0's re-grep** (§7 T0 runs at the head of E1, E2 and E3) — the tree
moves between sessions, and this plan names behaviour and symbols, never line numbers, for exactly
that reason. E2 and E3 additionally re-read the hand-off's `## NOT DONE / residual` before writing
code.

**One Post-work for the whole row.** The design's «seven phases» are internal stages of ONE cycle
phase — one backlog row, one design, one hand-off — so Post-work runs ONCE, after E3, and it is
what deletes the plan, the hand-off and the backlog row.

---

## 7. Tasks

### T0 — Reconcile with the live tree (NO code)

**Why:** this plan is written against `worktree-lab-two-rooms-design` at the base recorded in the
hand-off. Master moves; and the concept half is written against a tree that T1–T14 will have
changed. **T0 runs THREE times — at the head of E1, E2 and E3** (§6a), each time against the tree
that session will actually execute against.

**Steps**
1. `git log --oneline -30 -- apps/lab apps/potential libs/telegram libs/flows` — read what moved.
2. Re-grep every symbol this plan names:
   `grep -rn "force_uz\|no_writing_here\|flood_wait\|board_expanded\|_sync_card\|_edit_board_card\|topic_jump_button\|status_glyph\|ClosedGlyph\|RelayDutyCheck\|LabOverdueTopicSource\|cancelled_by_manager\|build_pending_identity_part\|soft_age_warning\|reason_important" apps/ libs/ --include=*.py`
3. Record every DIVERGENCE from this plan's assumptions in a `## T0 reconcile — run <date>` block
   appended to THIS file, naming the affected task ids.
4. A step this plan calls for that a landed change already did → mark it «already done» and keep
   the grep proof.
5. Full suite on the base: `uv run pytest tests/` — paste the counts into the block.

**DoD:** the reconcile block exists with either «no divergence» or a per-task list; no code was
changed. **Risk/rollback:** none (documentation only).

---

### T1 [P] — №2: the ⚠️ pending-identity banner stops rendering (queue §2)

**Files:** `apps/potential/features/potential_pipeline/render/main_card.py` (delete
`build_pending_identity_part` at `:102-111` and its call at `:96-98`) ·
`render/sub_track_b_menu.py` (delete the import at `:28` and the call at `:99`) ·
`templates/analysis_templates.py` (delete `pending_identity_line` `:233` +
`pending_identity_full` `:240`) · `apps/potential/models/card_data.py` (drop the
`pending_identity` field `:67` + its import `:14`) · `apps/potential/services/card_service.py`
(drop `:116`) · `apps/potential/services/track_state/fold.py` (drop
`compute_pending_identity` `:140-160`, the `TrackFold` field `:94`, the wiring `:224`, the import
`:30`) · DELETE `apps/potential/models/pending_identity.py` · tests
`tests/apps/potential/features/potential_pipeline/render/test_receive_lines.py` (`:303-328`),
`tests/apps/potential/services/track_state/test_fold.py` (`:11,32,40`),
`tests/apps/potential/services/track_state/test_unseen_and_pending.py`.

**Rule (queue §2, owner verbatim «это не надо ни в списке ни в карточке — он зайдёт ещё раз…»):**
the CARD and the track-B submenu stop showing the banner. The `identity_check_pending` EVENT and
`identity_search`'s `pending` flag STAY — they drive the in-dialog reminder.

**Steps (delete-first, prove-by-grep — TDD's red is the EXISTING test going red on purpose)**
1. RED-fixture proof already taken (§9): `build_pending_identity_part` renders today.
2. Rewrite `test_receive_lines.py::test_pending_identity_line_on_card_and_submenu` into
   `::test_no_pending_identity_banner_on_card_or_submenu` — build a card whose events contain an
   unanswered `identity_check_pending` and assert the rendered body and submenu contain NEITHER
   «жду» NOR the other card's id. Run → **FAIL** (the banner still renders).
3. Delete the render pair, the builder and the two templates. Re-run → PASS.
4. Delete the `PendingIdentity` thread (model, fold, field, service line) per the C23 grep.
5. `grep -rn "pending_identity\|PendingIdentity" apps/ libs/ --include=*.py` → **empty**.
6. `uv run pytest tests/apps/potential -q` then the full suite.
7. Commit: `fix(lab-acceptance-queue): T1 №2 the pending-identity banner leaves the card`.

**DoD:** the grep in step 5 returns nothing in `apps/`+`libs/`; a card carrying an unanswered
`identity_check_pending` event renders exactly as one without it; `identity_search(...)` still
returns `pending=True` for that pair (a test asserts it, so the reminder channel is proven alive).
**Risk:** an unanswered dup question now surfaces only at the next dialog action — the owner's
accepted trade-off, stated in the spec sync (T45). **Rollback:** `git revert`.

---

### T2 [P] — №4: the anketa-age warning line dies, the flag lives (queue §4)

**Files:** `apps/potential/features/potential_pipeline/render/main_card.py:73-78` (drop the
`soft_age_warning` branch; `build_main_card_text` returns `f"{header}\n\n{body}"`
unconditionally) · `apps/potential/features/potential_pipeline/templates/main_card.py:34`
(delete `MainCardTemplates.line_anketa_age_unconfirmed`) · its UZ-branch test.

**Rule (design §2.2 (5)):** the `soft_age_warning` FLAG and `services/program_age_block.py` STAY —
`apps/potential/mcp_producer_tools.py:455` (the producer brain's STATE) and
`apps/potential/services/advisor_context.py:411` (the advisor line) read it. The PASSPORT tier
(age >40 by passport DOB → AGE_STOP keyboard + toast) is untouched.

**Steps**
1. Write `tests/apps/potential/features/potential_pipeline/render/test_main_card_age.py::test_anketa_only_over_40_renders_like_any_other_girl` — an `age_block` with
   `soft_age_warning=True, age=42` and assert the rendered text has no «⚠️» line and equals the
   same card built with `soft_age_warning=False`. Run → **FAIL**.
2. Delete the branch + the template. Re-run → PASS.
3. Add `::test_passport_age_stop_is_untouched` — a passport-DOB-driven AGE_STOP card still renders
   its stop keyboard (guard against over-deletion).
4. Add `::test_soft_age_warning_flag_still_reaches_the_advisor_and_the_producer_state` — assert
   `advisor_context` and `mcp_producer_tools` still read the flag (import-level + a value assert).
5. Full suite. Commit: `fix(lab-acceptance-queue): T2 №4 the anketa-age warning line leaves the card`.

**DoD:** `grep -rn "line_anketa_age_unconfirmed" apps/ tests/` → empty;
`grep -rn "soft_age_warning" apps/ --include=*.py` still returns the three non-UI readers.
**Risk:** none beyond the render. **Rollback:** `git revert`.

---

### T3 [P] — №6: the reschedule reason is ALWAYS in the analyses expandable (queue §6)

**Files:** `apps/potential/features/potential_pipeline/render/track_b_analyses_line.py:48-53`
(drop the two `if state.reason_important` ternaries — pass `state.full_ru` / `state.full_uz`
through unconditionally) · `tests/apps/potential/features/potential_pipeline/render/` (the
analyses-line tests).

**Rule (queue §6, owner «переносы-причины анализов пишем в экспандбл»):** F2-33 is reversed for
the ANALYSES track only. The `important` payload flag and `reason_is_important` STAY — История and
the doctor lines keep F2-33 (the owner spoke only about this track).

**Steps**
1. Write `::test_unimportant_reschedule_reason_still_renders_in_the_expandable` — an
   `AnalysesState` with `reason_important=False` and non-empty `full_ru`/`full_uz`; assert the
   returned `TrackLine` carries both. Run → **FAIL** (today both are `""`).
2. Drop the ternaries. Re-run → PASS.
3. Add `::test_the_doctor_line_still_honours_f2_33` — the doctor track's line with
   `reason_important=False` still blanks its accordion (the scope boundary, pinned).
4. Add `::test_an_empty_reason_still_renders_no_accordion` (the `format_full_text_block` no-op).
5. Full suite. Commit: `fix(lab-acceptance-queue): T3 №6 the analyses reschedule reason always shows`.

**DoD:** the four tests green; `grep -n "reason_important" apps/potential/features/potential_pipeline/render/track_b_analyses_line.py` → empty, while
`grep -rn "reason_important\|reason_is_important" apps/potential --include=*.py` still returns the
payload/computation sites.
**Risk:** a long unimportant reason now occupies card space — accepted by the owner.

---

### T4 — №1: the brain's photo sends become kind-safe + the drift-lock (queue §1)

**Files:** `libs/flows/brain_reply_send.py::send_photo` (`:153-183` — both branches) ·
`tests/libs/telegram/test_file_send_guard.py` (**remove** the `libs/flows/brain_reply_send.py`
allowlist entry at `:35-39`) · NEW `tests/libs/flows/test_brain_reply_send_kind.py` ·
`.claude/skills/dry/cards-libs-flows.md` (the `libs.flows.brain_reply_send` card's «NOT for» line
— C30).

**AMENDED at Execute E1 (2026-08-06) — three more files, and why.** The Plan assumed the DM
branch could call `send_as_photo_or_document` as it stands. It cannot: that function and
`FileSendApi` type `thread_id` / `message_thread_id` as a required `int`, because until now every
consumer was a forum topic — the very reason the old allowlist entry read «the DM branch carries
no thread id». Reversing that verdict (C30) therefore MUST widen the port to aiogram's own
`int | None`:
- `libs/telegram/file_send.py` — `FileSendApi`'s three methods, `send_file` and
  `send_as_photo_or_document` take `thread_id: int | None`; a NEW `PhotoLookSource` Protocol is
  defined here (mime + bytes) so `libs/flows` can type the source without importing `apps`
  (`PassportPhotoSource` satisfies it structurally).
- `libs/telegram/group_sender.py` — `send_photo`/`send_video`/`send_document` and
  `_general_to_none` accept `int | None`. Contravariance forces this: a port method typed
  `int | None` cannot be satisfied by an implementation that only accepts `int`. It costs NO
  guarantee — `_general_to_none` already maps the General sentinel (1) to None, so a None thread
  is a wire shape the sender produced anyway.
- `libs/flows/brain_dialog.py` — `BrainTurnDeps.photo_source: PhotoLookSource | None = None`.
Also amended: the dry card for `libs.telegram.file_send` (`cards-libs-telegram.md`) is a FOURTH
card update owed in the same commit — its «group only» wording and the new port are both stale
otherwise.

**Rule (design §4.2, queue §1):** a stored file_id may ride only the method matching the type it
was uploaded as. `send_photo` must resolve the kind first and dispatch through
`libs/telegram/file_send.py`:
- **DM branch** (`deps.group_sender is None`): `send_as_photo_or_document(deps.bot, chat_id,
  file_id, thread_id=…, mime=…, fetch_bytes=…, opts=SendOpts(caption=…, parse_mode=…,
  reply_markup=…, reply_parameters=…))` — the card rule applied to the confrontation: a passport
  sent AS A FILE still SHOWS as a picture, and anything undrawable degrades to a document post
  carrying the same caption and keyboard.
- **GROUP branch**: keep the `GroupSender` transport but choose the method by kind —
  `send_file(deps.group_sender, chat_id, file_id, resolve_kind(file_id, stored_kind=None,
  mime=None), thread_id=…, opts=SendOpts(...))`.

**Interfaces**
```python
# libs/flows/brain_reply_send.py
async def send_photo(
    deps: BrainTurnDeps,
    photo_id: str,
    *,
    caption: str | None = None,
    parse_mode: str | None = None,
    reply_markup: InlineKeyboardMarkup | None = None,
    reply_parameters: ReplyParameters | None = None,
) -> Message: ...
```
The signature does NOT change — only the body. `deps.bot` satisfies `FileSendApi` structurally for
the group-less branch; `mime`/`fetch_bytes` come from a new optional
`BrainTurnDeps.photo_source: PassportPhotoSource | None = None` (default `None` keeps every DM
surface that has no files repo byte-identical, exactly as `post_card_photo` already does).

**TDD**
1. `tests/libs/flows/test_brain_reply_send_kind.py::test_a_document_stored_passport_is_not_sent_as_a_photo`
   — a fake bot whose `send_photo` raises `TelegramBadRequest("Bad Request: can't use file of type
   Document as Photo")` and whose `send_document` succeeds; drive `send_reply` with one
   `BQAC…` id and assert `send_document` was called with the SAME caption + keyboard, and that
   nothing raised. Run → **FAIL** (today the raw `bot.send_photo` propagates — the live crash
   `0350b6ee`).
2. `::test_a_photo_id_still_rides_send_photo` (the normal case, no regression).
3. `::test_the_group_branch_dispatches_by_kind` — a `GroupSender` double; a `BAAC…` (video) id
   goes out via `send_video`, a `BQAC…` via `send_document`.
4. `::test_the_album_arm_is_unchanged` — 2+ ids still ride `send_media_group` with the caption on
   the LAST item and the keyboard on its own trailing message.
5. Rewrite the module + delete the guard allowlist entry. Re-run the four, then
   `uv run pytest tests/libs/telegram/test_file_send_guard.py -q` → green (both the offender scan
   AND `test_stale_allowlist_entries`).
6. Update the dry card's «NOT for» line in the SAME commit.
7. Full suite. Commit: `fix(lab-acceptance-queue): T4 №1 the brain's photo sends resolve the stored kind`.

**DoD:** `grep -rn "bot\.send_photo(\|bot\.send_video(" libs/flows/` → empty;
`test_file_send_guard.py` has SIX allowlist entries (was seven) and is green; the four new tests
green. **Risk:** the DM degrade changes what a manager SEES when a passport was stored as a
document (a document post instead of a crash) — that is the fix. **Rollback:** `git revert`.

---

### T5 — №9 (a)(b)(c): the reply anchor becomes CODE's, and each file gets its own turn

**Files:** `libs/flows/brain_dialog.py` (`ObserverSeam` gains `default_reply_to`;
`_turn_task_body`'s `reply_params` line) · `libs/flows/group_confirm.py::reply_marker_params`
(the default arm) · `libs/flows/topic_turns.py` (`TopicLine.own_batch`; the conductor's batch cut)
· `apps/lab/features/dialog/runner.py::_lab_observer_seam` (compute the default) ·
`apps/lab/services/lab_intake_service.py::_fork_exception` (`own_batch=True`) · NEW
`tests/libs/flows/test_code_owned_reply_anchor.py` · NEW
`tests/apps/lab/services/test_escalation_one_reply_per_file.py` ·
`.claude/skills/dry/cards-libs-flows.md` (the `libs.flows.topic_turns` extension-points line).

**Rule (queue §9, owner «почему реплай не делает — он должен»; design §4.2 (a)(b)(c)):**
anchoring is MECHANICS, not composition. Where the outgoing message was CAUSED by a known source
message, the code sets `reply_parameters` from it; the brain's `[[REPLY:#id]]` stays valid as an
OVERRIDE, never as the only channel. Several unclear files → ONE REPLY PER FILE, each anchored to
its own file.

**Interfaces**
```python
# libs/flows/brain_dialog.py
@dataclass(frozen=True, slots=True)
class ObserverSeam:
    on_reply_posted: OnReplyPosted
    confirm_files: Callable[[str | None], Awaitable[list[FilePair]]] | None = None
    reply_targets: frozenset[int] = frozenset()
    # NEW — the subject this turn is ABOUT, set by the surface that built the batch.
    # None = no known subject (a General line); the marker stays the only channel.
    default_reply_to: int | None = None

# libs/flows/group_confirm.py
def reply_marker_params(
    reply_to_id: int | None,
    reply_targets: frozenset[int],
    log_extra: dict[str, Any],
    *,
    default_reply_to: int | None = None,   # NEW
) -> ReplyParameters | None: ...

# libs/flows/topic_turns.py
@dataclass(frozen=True, slots=True)
class TopicLine:
    ...
    own_batch: bool = False   # NEW — this line is answered ALONE
```
`reply_marker_params` order: a VALID marker wins; an invalid marker still warns and then falls
back to `default_reply_to` (a fabricated id must not cost the anchor); no marker →
`default_reply_to`; neither → `None`. Every returned value carries
`allow_sending_without_reply=True` so a deleted subject never kills the answer.

**Conductor cut (C22):** in `_worker`, after `peek(limit)`, truncate the batch at the FIRST line
whose `own_batch` is True beyond position 0; if position 0 is `own_batch`, the batch is exactly
that one line. `commit(key, n)` trims only what ran. Default `False` → the doctor's batching is
byte-identical (pinned by a test).

**Lab default:** `_lab_observer_seam` computes
`default_reply_to = next((ln.message_id for ln in reversed(lines) if ln.file_id and ln.message_id), None)`
— the newest file-bearing line of the batch, which after the `own_batch` cut is THE file.

**TDD**
1. `test_code_owned_reply_anchor.py::test_a_turn_with_no_marker_anchors_to_the_subject` — build
   deps with `default_reply_to=777`, run a turn whose final text has no `[[REPLY:]]`, assert the
   send carried `ReplyParameters(message_id=777, allow_sending_without_reply=True)`. Run →
   **FAIL** (today `reply_marker_params` returns `None`, RED proof in §9).
2. `::test_a_valid_marker_still_overrides_the_default`.
3. `::test_an_invalid_marker_warns_and_falls_back_to_the_default` — asserts the existing
   `brain_dialog_reply_rejected` WARNING still fires AND the default is used.
4. `::test_a_dm_surface_without_a_seam_is_unchanged` (the `observer_seam is None` path).
5. `tests/libs/flows/test_topic_turns_own_batch.py::test_an_own_batch_line_is_answered_alone` —
   push three lines, the 2nd with `own_batch=True`; assert the first runner call receives ONE
   line (the first), the second call ONE line (the own_batch one), the third the remainder.
6. `::test_the_doctor_batching_is_unchanged` — three plain lines → one runner call of three.
7. `test_escalation_one_reply_per_file.py::test_two_unclear_files_produce_two_anchored_replies` —
   drive `_fork_exception` twice for two files of one send over the mock server, assert TWO bot
   replies, each with `reply_to_message_id` equal to its OWN file's message id. Run → **FAIL**
   today (one batched reply, no anchor).
8. `::test_the_sibling_dedup_still_asks_once_per_pack` — the `deduplicated` arm (§4.6a) is
   untouched: a second sibling-ambiguous file joins the stash silently.
9. Full suite. Commit: `fix(lab-acceptance-queue): T5 №9 the code anchors every answer to its file`.

**DoD:** the nine tests green; `grep -n "default_reply_to" libs/flows/group_confirm.py
libs/flows/brain_dialog.py apps/lab/features/dialog/runner.py` shows the three wiring points;
the doctor's own dialog tests are untouched and green.
**Risk:** the conductor cut is shared machinery — the `own_batch=False` default and the doctor
regression test are the belt. **Rollback:** `git revert` (one commit).

---

### T6 — №9 (d): the lab delivery becomes ONE album with the text anchored to it

**Files:** `apps/lab/services/board_service.py::_post` (`:212-241`) · its tests.

**Rule (queue §9 tail):** `_post` today sends files ONE BY ONE (`send_file` in a loop) and the
text LAST with no album, unlike the brain sender which albums correctly. It becomes
`post_file_albums(self._sender, cfg.group_id, thread_id, files)` + the closing text anchored to
the album's FIRST message id (so the words point at the pack they describe). An explicit
`reply_to` argument still wins — the caller's anchor is a stronger fact than the album's.

**Interfaces**
```python
async def _post(
    self,
    cfg: LabConfig,
    thread_id: int,
    text_uz: str,
    files: list[tuple[str, FileKind]],
    *,
    reply_to: int | None = None,
) -> tuple[int, list[int]]:      # (text message id, file message ids in posted order) — UNCHANGED
```

**TDD**
1. `tests/apps/lab/services/test_board_service_post.py::test_three_files_ride_one_album` — assert
   ONE `sendMediaGroup` call (not three single sends) and that the returned file ids are the
   album's, in order. Run → **FAIL**.
2. `::test_the_text_is_anchored_to_the_album` — the text message's `reply_to_message_id` equals
   the FIRST album id.
3. `::test_an_explicit_reply_to_still_wins`.
4. `::test_a_single_file_still_posts_as_one_message` (`post_file_albums`' own 1-file arm).
5. `::test_mixed_kinds_partition` — a photo + a document produce TWO albums
   (`partition_for_albums`' homogeneity rule) and the text anchors to the FIRST.
6. Full suite. Commit: `fix(lab-acceptance-queue): T6 №9d the delivery pack is one album`.

**DoD:** the five tests green; `tests/apps/lab/test_no_direct_group_io.py` green (the album rides
`GroupSender`); the `deliver` caller's `delivered_refs` rows still record every posted id.
**Risk:** the ids' ORDER is now the album's; the `record_delivered_ref` loop is asserted against
it in test 1. **Rollback:** `git revert`.

---

### T7 — №7/№7a: ONE both-copies card-sync seam, and the four board-only tails ride it

**Files:** NEW `apps/lab/features/board/card_sync.py` · `apps/lab/services/lab_intake_service.py`
(`_sync_card` `:2018-2082` and `_recreate_card` `:2084-…` MOVE out; the four call sites `:1135`,
`:1226`, `:1324`, `:1723` call the seam) · `apps/lab/services/send_service.py` (`_edit_board_card`
`:532-563` DIES; `mark_came:258`, `mark_no_show:283`, `repaint_identity:458`,
`rebuild_send_program:528` call the seam) · NEW `tests/apps/lab/features/board/test_card_sync.py`
· `.claude/skills/dry/cards-lab.md` (the `card_ops` card's Example line — C30's sibling).

**Rule (queue §7, owner's live ruling: «any change to a girl repaints BOTH lab cards AT ONCE — the
manager must never press anything to see the truth»):** ONE seam repaints the pinned topic card
(expanded) and the board card (in its persisted expand state) together, each with its own keyboard,
each through `card_ops`, and each lost copy re-posted per F2-62.

**Interfaces**
```python
# apps/lab/features/board/card_sync.py
@dataclass(frozen=True, slots=True)
class CardSyncDeps:
    sender: GroupSender
    repo: LabRepository
    files: FilesRepo | None = None   # None → no photo re-upload on a recreate
    bot: Bot | None = None

async def sync_card_copies(
    deps: CardSyncDeps,
    *,
    send_id: int,
    group_id: int,
    snapshot: LabSnapshot,
) -> None:
    """Repaint EVERY copy of a send's checklist card from one snapshot."""
```
The body is `_sync_card`'s, verbatim except that `self._sender/_repo/_files/_bot` become
`deps.*` — a MECHANICAL move (the `/prove-pure-move` shape, though this task also rewires callers,
so it is not run through that command). `_recreate_card` moves with it as a private helper.
`SendService` builds `CardSyncDeps(sender=self._sender, repo=self._repo)` (no files repo → its
recreates skip the photo re-upload and degrade to the stored id, exactly as `post_card_photo`
already handles).

**BLAST-GREP (before coding):**
`grep -rn "_sync_card\|_edit_board_card\|_recreate_card" apps/ tests/ --include=*.py` — every hit
is either rewired or deleted; list them in the commit body.

**TDD**
1. `test_card_sync.py::test_mark_came_repaints_both_copies` — a send with a board card AND a
   pinned topic card; press «✅ Keldi»; assert TWO `editMessageCaption` calls, one per message id,
   each with its own keyboard. Run → **FAIL** (today only the board id is edited — RED proof §9).
2. `::test_mark_no_show_repaints_both_copies`.
3. `::test_repaint_identity_repaints_both_copies` (the rename case).
4. `::test_program_switch_repaints_both_copies` — parametrized over 35→12, 12→35 and
   →«сурмама и донор» (queue §7a: «switching in ANY direction … must leave both cards identical»).
   Assert the two captions carry the SAME slot list.
5. `::test_a_lost_topic_copy_is_recreated_and_the_board_copy_still_repaints` (C24).
6. `::test_the_board_copy_keeps_its_persisted_expand_state` (F2-54 — `snapshot.board_expanded`).
7. `::test_the_intake_path_is_unchanged` — the four `lab_intake_service` call sites still repaint
   both copies (the move is behaviour-preserving there).
8. Full suite + `uv run pytest tests/tooling/dry -q` (the size ratchet — `lab_intake_service.py`
   SHRINKS, which the shrink-only baseline accepts).
9. Commit: `fix(lab-acceptance-queue): T7 №7/№7a every card change repaints both copies`.

**DoD:** the seven tests green; `grep -rn "_edit_board_card" apps/ tests/` → no CALL sites (two
prose mentions in the new module's docstring and the replacement method's, naming what they
replaced, are intended); the ast-grep rule `use-card-ops-edit-card-caption` still green.

**DoD CORRECTED at Execute E1 (2026-08-06).** The original line demanded
`grep -c "edit_card_caption\|post_card_photo" apps/lab/services/send_service.py` → **0**, which
contradicts this plan's OWN T8 sweep table two tasks later. Two card writes legitimately stay in
`send_service`: `post_card_photo` in `ensure_send_surface` (that CREATES the board copy — there is
no second copy to repaint yet) and `edit_card_caption_raw` in `cancel_send` (the tombstone, which
T8's table already lists as «legitimately single-copy»). The seam owns REPAINTS; creates and
deliberate single-copy writes are T8's allowlist, not violations. Corrected count: **4** hits (2
imports + 2 calls).

**ALSO at Execute E1 — one behaviour fix inside the lift, deliberately not mechanical.**
`_RECREATE_DEGRADE` gains `TelegramNotFound`. aiogram makes that a SIBLING of
`TelegramBadRequest`, not a subclass, so the inherited tuple let «chat not found» escape. That was
survivable while only the intake path recreated (its caller is a supervised background task), but
T7 hands the recreate to `SendService`'s four tails, where it runs AFTER a COMMITTED transition —
`error-handling.md` §5 forbids a repaint turning a committed came/no-show into an exception, and
`card_ops._EDIT_ERRORS` already lists the type for the edit half. Pinned by
`test_a_failed_recreate_degrades_instead_of_breaking_the_caller`, which found it.
**Risk:** the widest blast radius of the fix half. **Rollback:** one commit, `git revert`.

---

### T8 — the qualitative card-edit sweep + the out-of-seam drift-lock

**Files:** per-site comments in `apps/lab/services/send_service.py`,
`apps/lab/services/board_service.py`, `apps/lab/services/lab_intake_service.py`,
`apps/lab/features/board/handlers.py`, `apps/lab/features/board/card_ops.py` · NEW
`tests/apps/lab/test_card_edit_seam_drift.py`.

**Rule (queue §7, the owner's explicit shape):** «the fix session must sweep QUALITATIVELY, not
just patch the four known sites». Enumerate EVERY lab surface that edits a card and record, per
site, «must touch both copies» or «legitimately single-copy», with a comment INLINING the rule
(`architecture.md`: a code comment cites the invariant's TEXT and a durable id — here the queue's
own rule and this task's commit sha, never a plan section number).

**The sweep list (verified by grep this session; the executor re-greps and amends):**

| Site | Verdict |
|---|---|
| `send_service.mark_came` / `mark_no_show` / `repaint_identity` / `rebuild_send_program` | BOTH — rewired at T7 |
| `lab_intake_service` ×4 (`:1135`, `:1226`, `:1324`, `:1723`) | BOTH — already the seam |
| `board_service.open_topic` → `post_topic_anchor` | single-copy by construction (it CREATES the topic copy; the board copy is untouched and already current) |
| `board_service` list-toggle repaint (`:439`, `:488-490`) | **legitimately single-copy** — a pure keyboard/expand toggle on the PRESSED message; the twin's own expand state is its own (dies at T13 with `board_expanded`) |
| `features/board/handlers.py:258` (`edit_card_caption_raw`) | **legitimately single-copy** — the precomputed toggle path on the pressed message (dies at T13) |
| `send_service.cancel_send`'s tombstone edit | **legitimately single-copy** — the board card's tombstone; the topic copy's fate is the topic's |
| `lab_send_watchman` / the poller's repaint | goes through `lab_intake_service`'s seam — BOTH |

**Drift-lock shape (source-grep, `testing.md` §27):** walk every `apps/lab/**.py`, find each call
to `edit_card_caption` / `edit_card_caption_raw` / `post_card_photo`, and assert the calling module
is `card_sync.py`, `card_ops.py` itself, or listed in `_SINGLE_COPY_ALLOWLIST` (a frozen
`dict[str, str]` of module → recorded reason, SHRINK-ONLY). A stale entry (a module that no longer
calls) reds too — the `test_file_send_guard` precedent.

**TDD**
1. `test_card_edit_seam_drift.py::test_every_card_edit_is_in_the_seam_or_the_allowlist` — write it
   FIRST with an EMPTY allowlist; run → **FAIL**, listing exactly the sites above. That failure IS
   the sweep's evidence — paste it into the commit body.
2. Fill `_SINGLE_COPY_ALLOWLIST` with the recorded single-copy sites + their reasons; add the
   inline comment at each of those sites. Re-run → PASS.
3. `::test_the_allowlist_has_no_stale_entries` — every listed module still contains a card-edit
   call.
4. `::test_the_allowlist_never_grows` — the frozen size is asserted (shrink-only; T13 SHRINKS it
   when the toggles die).
5. Full suite. Commit: `fix(lab-acceptance-queue): T8 lock every card edit to the both-copies seam`.

**DoD:** the four tests green; each allowlisted site carries a one-line comment naming the rule
and this commit's sha (added in an amend after the first commit, or as the task's second commit —
the executor picks one and says which).
**Risk:** an over-broad grep catching a doctor site — the walk is scoped to `apps/lab/**`.

---

### T9 — aiogram 3.29.1 → 3.30.0, mock parity for the rich API, and the ripples

**Files:** `pyproject.toml` (`"aiogram==3.30.0"`, replacing `>=3.29.1`; keep the aiohttp comment
— §2 row 2 proves the CVE floor still holds) · `uv.lock` · NEW
`tests/mock_server/methods/rich_messages.py` · `tests/mock_server/server.py::_route_method` ·
`tests/mock_server/chat_state.py` (a stored message gains `rich_message: dict | None`) ·
`tests/mock_server/validators.py` (a rich message has NO `parse_mode`; its blocks are validated
for the `type` discriminator) · NEW `tests/mock_server/tests/test_rich_messages.py` · run
`/mock-sync`.

**Rule:** the bump is what makes T12 and T13 possible at all (§2 rows 1–2: 3.29.1 has
`send_rich_message` but NO block model). Everything else in the same task is its ripple.

**Steps**
1. `uv add "aiogram==3.30.0"` — EXACT pin (a range would silently take 3.31's field-set changes
   past the permission drift-locks).
2. `uv run python -c "import aiogram; print(aiogram.__version__, aiogram.__api_version__)"` →
   `3.30.0 10.2`. Paste into the commit body.
3. `uv run pytest tests/` — the FULL suite on the bumped runtime BEFORE any new code. Any red
   here is a bump ripple and is fixed in THIS task (that is what the task is for).
4. Mock routes: `sendRichMessage` (stores the message with its `rich_message` payload and returns
   a `Message`), and `editMessageText` learns the `rich_message` argument (it is routed already —
   the handler must accept the new field instead of 400-ing on it).
5. `tests/mock_server/tests/test_rich_messages.py::test_send_rich_message_stores_its_blocks` ·
   `::test_edit_message_text_with_rich_message_replaces_the_blocks` ·
   `::test_a_rich_message_carries_its_reply_markup_and_reply_parameters`.
6. `uv run pytest tests/mock_server -q` + `tests/mock_server/tests/test_api_parity_drift.py`.
7. Run `/mock-sync` and fix whatever it reports.
8. Full suite. Commit: `build(lab-acceptance-queue): T9 aiogram 3.30 + the mock's rich-message half`.

**DoD:** the version probe prints `3.30.0 10.2`; the full suite is green; the three mock tests
green; `grep -n "sendRichMessage" tests/mock_server/server.py` shows the route.
**Risk:** a field-set change in `ChatPermissions`/`ChatAdministratorRights` between 3.29.1 and
3.30 would red T15's drift-locks — but T15 lands LATER and inherits the new truth at birth
(design §4.4 row 7). Re-verify the two field counts on the bumped runtime and, if they moved,
record the new numbers in §0.4 in this same commit.
**Rollback:** `git revert` restores the 3.29.1 pin and the lock.

---

### T10 — the rich-edit survivability probe (LIVE, gates T13 only)

**Not code — a live probe on a dev chat, per design §2.2 (2) and queue §10's «Verify BEFORE
building».** It runs AFTER T9 and BEFORE T13. T12 does not depend on it (a confrontation is posted
once and never edited).

**Protocol**
1. In a dev chat the owner's DEV bot can write to, `send_rich_message` a card-shaped payload: an
   `InputRichBlockPhoto` first, then three `InputRichBlockDetails(is_open=False)` each containing
   an `InputRichBlockList` of `InputRichBlockListItem(has_checkbox=True, is_checked=…)`, plus a
   bold counter paragraph and a `reply_markup` of blue + green buttons.
2. Edit it TEN consecutive times via `bot.edit_message_text(chat_id=…, message_id=…,
   rich_message=…, reply_markup=…)`, flipping one checkbox and the counter each time.
3. After each edit, read the message back (`getChat`-independent: the probe screenshots / reads
   the rendered result on a real client, since the API echo is not evidence of RENDERING).
4. Record, in the hand-off: whether the collapsed state survives, whether the checkboxes survive,
   whether the photo block survives, whether the buttons keep their colours.

**Outcome rule (the owner's, queue §10):** formatting does NOT survive → **№10 is DEAD**, T13 is
dropped, the card stays exactly as it is, and every other task lands unchanged (T7's seam is
render-agnostic by design). Formatting survives → T13 proceeds.

**DoD:** a recorded outcome (survives / does not survive) pasted into the hand-off with the ten
edit results. A green mock-server test is explicitly NOT a substitute — this is the LIVE-FIRE
class (`process.md`): the mock echoes what we send, and what we are testing is what a real client
RENDERS.
**Risk:** needs a live dev chat; it is the only fix-half task that cannot run offline.

---

### T11 [P] — №5: the identity search shows everyone, capped at 10 (queue §5)

**Files:** `apps/potential/services/identity_search.py` (`:25` `_LIMIT = 20` → `10`; `:185-187`
the ladder block DIES) · the ladder test (renamed) · `docs/system/apps/potential/` identity spec
row (synced at T45, not here).

**Rule (queue §5, owner «чтобы показывал всех — и потолок 10»):** (a) the §D-4.12 ladder dies — a
passport-№ hit no longer suppresses phone-only candidates; (b) `_LIMIT = 10`, aligning the cap
with Telegram's 10-photo bound so one message always fits every candidate with a photo. The
refuted-pair suppression and the `pending` flag STAY; the cap-hit log stays.

**TDD**
1. Rename the «Ladder ordering» case to
   `::test_every_found_candidate_is_returned_even_beside_a_passport_hit` — a passport-№ match AND
   a phone-only trash match; assert BOTH are returned. Run → **FAIL** (today the phone-only row is
   dropped — RED proof §9).
2. Delete the ladder block. Re-run → PASS.
3. `::test_the_cap_is_ten` — seed 12 matches, assert 10 returned and
   `identity_search_completed truncated=True` logged.
4. `::test_a_refuted_pair_is_still_suppressed` (unchanged).
5. `::test_the_pending_flag_still_rides_the_row` (the reminder channel T1 depends on).
6. Full suite. Commit: `fix(lab-acceptance-queue): T11 №5 the search returns everyone it found, cap 10`.

**DoD:** the five tests green; `grep -n "_LIMIT" apps/potential/services/identity_search.py` shows
`10`; `grep -n "passport_no\" in c.matched_on" apps/potential/services/identity_search.py` → empty.
**Risk:** more candidates per confrontation — the C39 coverage belt already enforces per-candidate
coverage, and T12's 13-case matrix includes the 10-cap case.

---

### T12 — №3: the confrontation becomes ONE rich message (code-owned layout) + the brain delta

**Depends on:** T4 (kind resolution), T5 (the anchor), T9 (the block model), T11 (the result set).
**Session model:** this task authors BRAIN wording that lands in `ai/**` verbatim. The
`agent-models.md` brain-wording row asks for Fable; the OWNER overrode it 2026-08-06 — this runs
on **Opus 5** with E1 (see the header's dated override). Step 10's brain-contract test is
therefore load-bearing, not decoration.

**Files:** NEW `apps/potential/features/potential_pipeline/render/identity_confrontation.py` ·
NEW `apps/potential/features/potential_pipeline/handlers/identity_answer.py` ·
`apps/potential/features/potential_pipeline/callbacks.py` (a new `IdentityAnswerCb` prefix —
`grep -rn 'prefix=' apps/*/features/*/callbacks.py` FIRST for collision, `handlers.md` §15) ·
`apps/potential/mcp_producer_tools.py` (a new `confront_identity` tool + its registration, AND
the STATE composer's new open-identity-question line — C19 (b)) · NEW
`tests/apps/potential/test_producer_state.py` ·
`ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (the «Identity confrontation —
screen B» section) · NEW `tests/apps/potential/features/potential_pipeline/render/test_identity_confrontation.py` ·
NEW `tests/apps/potential/features/potential_pipeline/handlers/test_identity_answer.py` ·
`tests/apps/potential/test_producer_brain_contract.py` (or the existing brain-contract test).

**THE ACCEPTED LAYOUT (queue §3 is the SINGLE source — reproduce it, do not re-derive):**
- Header paragraph 1: `«Прочитал паспорт: <ИМЯ>.»` with the NAME as a `RichTextBold` node and
  nothing else bold. No passport №, no dob (the manager just sent that photo).
- Header paragraph 2, its own line: the count — `«Похожих девушек две:»` (the numeral in WORDS:
  1 одна · 2 две · 3 три · 4 четыре · 5 пять · 6 шесть · 7 семь · 8 восемь · 9 девять · 10 десять;
  the noun agrees: `девушка/девушки/девушек` via the existing `_plural_ru` helper in
  `libs/core/i18n.py`).
- ONE `InputRichBlockDetails(is_open=False)` per candidate. `summary` = `«N. Имя»` in PLAIN text —
  no bold, no trash glyph, no card id.
- Inside a block: one paragraph `«Совпадает: …»` composed by the C20 rule, then — when the DB has
  one — her passport photo as an `InputRichBlockPhoto`, whose `InputMediaPhoto.media` is the
  stored id ONLY after `resolve_kind(...) == "photo"`; a document-stored passport is EXCLUDED
  from the block (never assumed a photo) and its candidate simply shows no picture.
- `reply_markup`: the number buttons `style="primary"`, FIVE per row (1-5 / 6-10), and ALWAYS a
  last row of its own — `«✖️ Совпадений нет»`.
- Nothing after the last candidate: no how-to-answer instructions, no next-step summary.
- The message REPLIES to the passport that triggered it (T5's seam supplies the id).

**THE WORDING RULE (C20, mechanical):** for each key in `matched_on` — a key the SHOWN photo
proves (`passport_no`, `dob`) prints as its bare FIELD NAME (`номер паспорта` / `день рождения`);
a key no photo can show (`phone`) prints as its RAW VALUE (`998 90 000 03 03`); when the candidate
has NO photo in this message, every key prints as its raw value. Never both forms for one fact,
never the word «телефон» beside the digits, never a value legible on the shown photo. The
candidate's NAME never appears among the matches.

**Interfaces**
```python
# render/identity_confrontation.py  — PURE, no I/O
@dataclass(frozen=True, slots=True)
class ConfrontationCandidate:
    number: int                 # 1-based, what the button says
    contact_id: int
    name: str | None
    matched_on: tuple[MatchKey, ...]
    matched_phone: str | None
    dob: date | None
    photo_file_id: str | None   # already kind-resolved to "photo", else None

def matched_line(c: ConfrontationCandidate) -> str: ...          # the C20 rule, pure + unit-tested
def build_identity_confrontation(
    *, passport_name: str, candidates: Sequence[ConfrontationCandidate]
) -> tuple[InputRichMessage, InlineKeyboardMarkup]: ...
```
```python
# handlers/identity_answer.py
class IdentityAnswerCb(CallbackData, prefix="idans"):
    act: Literal["pick", "none"]
    cid: int      # the picked candidate's contact_id; 0 for "none"
```

**Transport + access.** The confrontation is a **DM** to the manager (the potential pipeline is a
private surface), so it goes out on the raw `bot.send_rich_message` — the 20/min group budget and
`GroupSender` do not apply, and `tests/apps/lab/test_no_direct_group_io.py` is scoped to
`apps/lab` and is untouched. The answer handler is registered on the EXISTING
`potential_pipeline` parent router, so it inherits `ManagerAccessMiddleware` +
`PrivateChatFilter` and needs no new access layer (`middleware.md`'s feature checklist).

**Answer semantics (C19 (a)).** `pick` → commit the link exactly as
`_run_link_by_passport(linked_contact_id=cid, matched_on=…, confidence="partial",
confirmed_same_name=True)` does, then re-render her card. `none` → append `IDENTITY_REFUTED` for
EVERY candidate listed on that message, in ONE transaction. Posting the confrontation appends
`IDENTITY_CHECK_PENDING` for every listed candidate. The pressed message's keyboard is stripped
after either answer. A TYPED answer keeps working through the existing
`record_identity_answer` / `link_by_passport` path — the buttons are the fast lane, not the only
one.

**The open question BLOCKS the next turn (C19 (b) — the owner's ruling, «она не может пропустить
этот ход»).** The manager cannot walk past an unanswered confrontation:
- **Code side.** The producer's STATE composer (`mcp_producer_tools.py`, the same builder that
  already carries `soft_age_warning` at `:455`) gains ONE line while an unanswered
  `IDENTITY_CHECK_PENDING` exists for this girl — naming the card number(s) in question and the
  fact that the message with its buttons is still in the chat. It is derived from the events with
  the SAME predicate `identity_search`'s `pending` SQL uses (`:99-118` — a pending row newer than
  any `contact_link_suspected`/`identity_refuted` for that pair), so there is ONE source of truth
  for «is it still open», not two.
- **Brain side.** While that STATE line is present, the brain OPENS its answer by asking her to
  press one of the buttons and does NOT carry out whatever she asked for. His words, every time
  — no fixed sentence and no fixed emoji live in code (queue §11 (4)); the code supplies only the
  FACT.
- **Never a second confrontation.** The message is already hanging in the chat; the brain reminds,
  it does not re-post (fix-3 §4.3's rule, now enforced by the STATE line rather than by a
  fresh search's `pending` flag).

**The BRAIN DELTA (contract, not wording — the Execute session authors the sentences on Fable).**
In `8-producer.md`'s «Identity confrontation — screen B» section: DELETE the instruction to
compose the message (`[[PHOTO:]]` album + the one sentence + the question) and the ladder's
screen-B prose. REPLACE with two rules — (1) after `search_identity` returns a non-exact match,
CALL `confront_identity` and say NOTHING that turn (the code posts and she answers with buttons);
(2) while the STATE carries the open-identity-question line, ask her to press one of the buttons
before doing anything else, in your own words, and never re-show the confrontation. The
`record_identity_answer` rules for a TYPED answer STAY. The §D-4.12 «A — exact» auto-link arm is
UNCHANGED.

**TDD**
1. `test_identity_confrontation.py` — the **13 probed cases** as a parametrized matrix, each
   asserting the built `InputRichMessage`'s block list and the keyboard shape:
   1 passport № only · 2 dob only · 3 phone only, she HAS a passport · 4 phone only, NO passport ·
   5 passport+dob · 6 passport+phone · 7 dob+phone, no passport · 8 all three · 9 trashed girl
   whose passport photo survived · 10 trashed girl with no photo · 11 two candidates · 12 three at
   once (live + no-passport + trashed) · 13 ten (button rows of five + a lone last row).
   Start with case 11 (the live case) → **FAIL** (module does not exist — the exempt trivially-red
   case), then write the builder, then add the other twelve.
2. `::test_the_matched_line_never_prints_a_value_the_photo_shows` — a candidate WITH a photo and
   `matched_on=("passport_no","dob")` renders «Совпадает: номер паспорта, день рождения» and
   contains neither the number nor the date.
3. `::test_the_matched_line_prints_raw_values_when_no_photo_is_shown`.
4. `::test_the_word_telefon_never_appears` (parametrized over all 13).
5. `::test_a_document_stored_passport_is_excluded_from_the_photo_block` (the T4 rule applied).
6. `::test_the_name_is_the_only_bold_node`.
7. `::test_nothing_follows_the_last_candidate`.
8. `test_identity_answer.py::test_picking_a_number_links_that_candidate` ·
   `::test_no_match_refutes_every_listed_candidate` ·
   `::test_posting_the_confrontation_marks_every_candidate_pending` ·
   `::test_a_second_press_on_a_stripped_keyboard_is_a_no-op_toast` ·
   `::test_a_typed_answer_still_works` (the words channel is not removed).
9. The open-question STATE (C19 (b)):
   `tests/apps/potential/test_producer_state.py::test_an_unanswered_confrontation_shows_in_the_state`
   — events carrying `identity_check_pending` with no later link/refute → the STATE line is
   present and names the card number. Run → **FAIL** (no such line today).
   `::test_a_press_clears_the_state_line` — after `pick` or `none` the line is gone.
   `::test_the_state_line_uses_the_same_predicate_as_the_search` — parametrized over the
   link/refute/newer-pending orderings, the STATE line and `identity_search(...).pending` agree on
   every case (ONE source of truth, not two).
10. Brain-contract test: assert `8-producer.md` no longer contains the `[[PHOTO:` instruction
    inside the screen-B section, names `confront_identity`, and carries the open-question rule;
    and assert NO fixed reminder sentence or emoji was added to `apps/` (the words are Claude's —
    a source-grep over the new STATE builder).
11. Verify on a REAL 3-candidate fixture before closing (queue §3 (e)) — the mock server renders
    the payload and the test asserts the exact block tree.
12. Full suite. Commit: `feat(lab-acceptance-queue): T12 №3 the confrontation is one rich message`.

**DoD:** all 13 cases green; the five handler tests green; the three STATE tests green; the
brain-contract test green; `grep -rn "prefix=\"idans\"" apps/ | wc -l` is 1; a source-grep proves
no fixed reminder sentence or emoji entered `apps/` (the words stay Claude's).
**Risk:** the biggest single behaviour change of the fix half — it moves the answer channel from
prose to buttons AND makes an unanswered question block the next turn. Both halves are the
owner's own ruling (C19), so the risk is execution, not direction. **Rollback:** one commit;
reverting restores the brain's old screen B together with the code.

---

### T13 — №10: the lab checklist card becomes a rich message (GATED by T10)

**Depends on:** T7 (the seam), T9 (the block model), **T10's probe PASSING**. If T10 says the
formatting does not survive, this task is DROPPED and the card stays as it is (owner's rule).

**Files:** `apps/lab/features/board/intake_render.py` (`card_caption` → `card_blocks`) ·
NEW `apps/lab/features/board/rich_card.py` (the block builder) ·
`apps/lab/features/board/card_ops.py` (both post/edit bodies switch to the rich API) ·
`apps/lab/features/board/render.py` (`_list_toggle_btn` DIES; `card_keyboard` loses the toggle;
`[📂 Mavzu]` takes the top row alone) · `apps/lab/features/board/templates.py` (`list_show` /
`list_hide` DIE) · `apps/lab/features/board/callbacks.py` (`LabCardAction.LIST_SHOW` /
`LIST_HIDE` / `TOPIC_LIST_SHOW` / `TOPIC_LIST_HIDE` DIE) ·
`apps/lab/features/board/handlers.py` (the toggle handlers `:~258` DIE) ·
`apps/lab/services/board_service.py` (`:439`, `:488-490` DIE) ·
`apps/lab/services/send_service.py:559` · `apps/lab/services/lab_intake_service.py:2052` ·
`apps/lab/models/snapshot.py` (`board_expanded` `:106`, `:163` DIE — the field is REMOVED, and
`LabSnapshot` keeps `model_config` tolerant so old rows with the key still parse) ·
`apps/lab/repositories/lab_repo.py` (`set_board_expanded` `:485-490` DIES) ·
**`libs/telegram/group_sender.py`** (a `send_rich_message` method joins the paced gateway — norm
10 forbids reaching for the raw `bot` on a lab group send) · `.claude/skills/dry/cards-libs-telegram.md`
(the `libs.telegram.group_sender` card's extension-points line, SAME commit) ·
`tests/apps/lab/test_card_edit_seam_drift.py` (the allowlist SHRINKS) · the snapshot/repo tests.

**THE ACCEPTED LAYOUT (queue §10, probes 4497–4506):**
- The passport photo is the FIRST block (`InputRichBlockPhoto`) — it renders as the message's top
  image (owner accepted probe 4504).
- Zone 1 header (program glyph + short name) and zone 2 (the 8-cell bar + counter + the dated
  state line + the manager) stay byte-identical in WORDING; the counter is **BOLD**
  (`RichTextBold`), never `code` — code renders tap-to-copy, which the owner rejected.
- The three checklist groups become three `InputRichBlockDetails(is_open=False)` titled
  «Tahlillar» / «UZI» / «Anketa» — **no counts in the titles** (owner: «не надо писать сколько
  осталось»). A group with no slots is OMITTED (today's `checklist_blocks` rule).
- Rows become `InputRichBlockListItem(has_checkbox=True, is_checked=slot.filled)` — the typed
  ✅/⬜ glyphs go away.
- Buttons `style="primary"` except the two green `style="success"` URL jumps.
- `[📋 Ro'yxat]` is DELETED; `[📂 Mavzu]` takes the top row of its own. Wording, zone order and
  the arrival buttons are otherwise UNCHANGED («12.07 keldi», «4 / 35», «✅ Keldi» / «❌ Kelmadi»).

**Interfaces**
```python
# apps/lab/features/board/rich_card.py
def build_rich_card(
    send: LabSend,
    snapshot: LabSnapshot,
    *,
    manager: str | None,
    dates: CardDates = NO_CARD_DATES,
    photo_file_id: str | None,
) -> InputRichMessage: ...
```
`card_ops.post_card_photo` keeps its NAME and call sites; its body becomes
`sender.send_rich_message(...)` (a `GroupSender.send_rich_message` method is ADDED in this task so
the transport lock holds — norm 10). `edit_card_caption` / `edit_card_caption_raw` keep their
names and their `bool` return (F2-62); their bodies become
`sender.edit_message_text(..., rich_message=…, reply_markup=…)`. The `expanded` parameter is
REMOVED from every signature — the client expands now.

**BLAST-GREP (before coding):**
`grep -rn "board_expanded\|expanded=\|list_show\|list_hide\|LIST_SHOW\|LIST_HIDE\|card_caption\|CAPTION_BUDGET" apps/ tests/ --include=*.py` — every hit is repointed or deleted (9 production
`board_expanded` hits + 7 test hits counted this session).

**TDD**
1. `tests/apps/lab/features/board/test_rich_card.py::test_the_three_groups_are_collapsed_details`
   — assert three `InputRichBlockDetails` with `is_open=False` and the exact titles, no counts.
   Run → **FAIL** (module does not exist — exempt trivially red).
2. `::test_rows_are_native_checkboxes` — every item has `has_checkbox=True` and `is_checked`
   equals `slot.filled`; no «✅»/«⬜» character appears anywhere in the payload.
3. `::test_the_passport_photo_is_the_first_block`.
4. `::test_the_counter_is_bold_not_code`.
5. `::test_a_program_with_no_anketa_slot_renders_two_groups`.
6. `::test_the_wording_and_zone_order_are_unchanged` — a golden-text assertion on the header +
   state zone against today's `card_caption` output for the same fixture.
7. `tests/apps/lab/features/board/test_card_keyboard.py::test_the_list_toggle_is_gone_and_mavzu_owns_the_top_row`
   · `::test_the_arrival_pair_is_still_blue` · `::test_both_jumps_are_green_url_buttons`.
8. `tests/apps/lab/features/board/test_card_sync.py` (T7's) — re-run unchanged: the seam repaints
   BOTH copies through the new render.
9. `tests/apps/lab/models/test_snapshot.py` — `board_expanded` tests DELETED; add
   `::test_a_legacy_snapshot_with_board_expanded_still_parses`.
10. `grep -rn "board_expanded" apps/ libs/ --include=*.py` → **empty**.
11. Full suite + `uv run pytest tests/mock_server -q` (the rich route from T9 serves the card).
12. Commit: `feat(lab-acceptance-queue): T13 №10 the checklist card is a rich message`.

**DoD:** the eleven test groups green; the greps empty; `test_card_edit_seam_drift`'s allowlist is
SMALLER than after T8 (the toggle sites are gone) and its size assertion is updated in the same
commit; `tests/apps/lab/test_no_direct_group_io.py` green.
**Risk:** the card is the operator's whole screen. **Rollback:** one commit — and T10's gate is
what makes dropping this task cheap.

---

### T14 — the client-update acceptance gate (organizational, closes phase 4)

**Not code (design §2.2 (1)).** The Bot API exposes no client-version signal, so nothing in code
can choose per reader; the audience is clinic-internal and enumerable.

**Steps**
1. List every person who will SEE a rich message: the lab operators of every active lab
   (`lab_partner_operators`), every active manager/trainee, the owner. Produce the list from the
   DB, not from memory.
2. The OWNER announces the client update (≥ the July-2026 generation; his own desktop showed
   «сообщение не поддерживается» on 6.7.5 and rendered correctly on 7.0.8 — queue §3).
3. Acceptance probe on REAL devices: post one confrontation (T12) and one card (T13) into a dev
   room and confirm on at least one operator's phone and one manager's phone that both render.
4. Record the outcome per device in the hand-off.

**DoD:** the enumerated list, the announcement, and a per-device probe result exist in the
hand-off. Until then phase 4 is NOT accepted and the LIVE GATE stays shut.
**Risk:** a manager who skips the update sees the unsupported-message stub — the accepted residual
(design §5.1).

---

## LIVE GATE (blocking, queue §11 (11))

Phases 5–7 must NOT start before: T1–T14 are closed, the fixes have been accepted LIVE by the
owner, and the escalation traffic has been seen CALM (the 2026-08-04 flood came from the broken
read that №8 fixed, not from the surface's normal shape). The executor re-runs **T0** as the first
step of T15 and records the gate's state in the hand-off.

---

### T15 [P] — `libs/telegram/room_permissions.py` + the 17th-switch drift-locks

**Files:** NEW `libs/telegram/room_permissions.py`; NEW
`tests/libs/telegram/test_room_permissions.py`.

**Interfaces**
```python
ROOM_MEMBER_PERMISSIONS: Final[ChatPermissions]          # all 16 fields named explicitly
ROOM_BOT_ADMIN_RIGHTS: Final[ChatAdministratorRights]    # all 17 named; exactly 7 True
USE_INDEPENDENT_CHAT_PERMISSIONS: Final[bool] = True
```
ON (queue §16 (4)): `can_send_messages · can_send_photos · can_send_videos · can_send_documents ·
can_send_audios · can_send_voice_notes · can_send_video_notes · can_react_to_messages ·
can_send_other_messages · can_add_web_page_previews`.
OFF: `can_send_polls · can_edit_tag · can_change_info · can_invite_users · can_pin_messages ·
can_manage_topics`.
Bot admin TRUE (queue §16 (5)): `can_manage_chat · can_delete_messages · can_pin_messages ·
can_manage_topics · can_restrict_members · can_invite_users · can_manage_tags`; every other field
explicitly `False`.

**AMENDMENT (T9's ripple):** the field COUNTS in §0.4 were read off 3.29.1. T9 bumps to 3.30 and
re-verifies them; this task builds against whatever T9 recorded. A grown field set makes the
drift-lock red BY DESIGN and a human decides ON or OFF — that is the lock working, not a defect.

**TDD**
1. `test_room_permissions.py`:
   - `::test_member_permission_field_set_matches_aiogram` — `set(ROOM_MEMBER_PERMISSIONS.model_fields_set) == set(ChatPermissions.model_fields)`.
   - `::test_admin_right_field_set_matches_aiogram` — same against `ChatAdministratorRights`.
   - `::test_pinning_is_off_for_humans` — `can_pin_messages is False` (queue §16 (7): the
     assertion IS the decision).
   - `::test_topic_management_is_off_for_humans` · `::test_invites_are_off_for_humans` ·
     `::test_tag_editing_is_off_for_humans`.
   - `::test_bot_holds_exactly_seven_rights` — the True-valued names equal the frozen 7-name set.
   - `::test_reactions_are_on` — without it nobody can react and the mirror has nothing to mirror.
2. Run → **FAIL** (ImportError — the exempt trivially-red case). Write the module. Re-run → PASS.
3. `uv run pytest tests/libs/telegram/ -q` → green.
4. Commit: `feat(lab-acceptance-queue): T15 room permission constants + the 17th-switch drift-lock`.

**DoD:** `ROOM_MEMBER_PERMISSIONS.model_fields_set` has exactly the aiogram field count; adding a
fake extra field to a copy reds the first test (verify by hand once, do not commit the fake).
**Risk:** pure constants, no runtime consumer yet — revert the file.

---

### T16 [P] — Pin PyroTGFork + its own smoke test

**Files:** `pyproject.toml` (`pyrotgfork==2.2.24`), `uv.lock`; NEW
`tests/tooling/mcp/tg_rooms/test_pyrotgfork_smoke.py`.

**Steps**
1. `uv add "pyrotgfork==2.2.24"` — EXACT pin (2.1.33.6 / 2.2.19 / 2.2.20 are yanked; §2 row 4).
   **Re-check PyPI live before writing the line** (queue §15 (1)'s own rule: never trust a
   snapshot). If a newer non-yanked release exists at Execute time, pin THAT and record the check.
2. Smoke test (no network, no session):
   - imports `from pyrogram import Client, raw`, asserts `Client` is constructible with
     `in_memory=True, api_id=1, api_hash="x", no_updates=True` WITHOUT connecting;
   - asserts `raw.functions.channels.ToggleForum` and
     `raw.functions.messages.UpdatePinnedForumTopic` exist (the two raw calls T17 needs);
     **AMENDED at E2 — the pin lives on `messages`, not `channels`.** Probed against the
     installed 2.2.24: `raw.functions.channels` carries `ToggleForum(channel, enabled, tabs)`
     but NO `UpdatePinnedForumTopic`; the call is
     `raw.functions.messages.UpdatePinnedForumTopic(peer, topic_id, pinned)`. The smoke test
     asserts BOTH halves — that `channels` does not have it and that `messages` does — so the
     record cannot rot back. Note `ToggleForum.tabs` is REQUIRED in this fork (no default);
     T17 passes it explicitly.
   - asserts `raw.types.UpdateDeleteChannelMessages` exists and carries `channel_id` +
     `messages` (C5's contract).
3. Run → PASS. Commit: `build(lab-acceptance-queue): T16 pin pyrotgfork==2.2.24 + its smoke test`.

**DoD:** the smoke test green; `grep -n "pyrotgfork" pyproject.toml` shows an exact `==` pin.
**Risk:** a yanked/broken release — the smoke test is the belt; rollback = drop the dependency.

---

### T17 — The userbot daemon (`tooling/mcp/tg_rooms/daemon/`)

**Files (NEW):** `tooling/mcp/tg_rooms/__init__.py` · `daemon/__init__.py` · `daemon/config.py`
(profile: api id/hash, session path, socket path, DSN — all from env, NEVER a repo file) ·
`daemon/protocol.py` (frozen request/response dataclasses + JSON codec) · `daemon/commands.py`
(the command table) · `daemon/observer.py` (the deletion observer) · `daemon/main.py`
(entrypoint). Tests under `tests/tooling/mcp/tg_rooms/`.

**AMENDED at E2 — an EIGHTH file, `daemon/userbot.py`.** The plan names `UserbotPort` and the
fake that drives the tests, but never the CONCRETE adapter, and without one the daemon cannot
start — which would make T20's live-fire probe impossible to run at all. `userbot.py` is the only
module in the tree that imports pyrogram. It restates NO policy: `_member_permissions()` and
`_bot_privileges()` read T15's drift-locked aiogram constants field-by-field and hand them to
pyrogram's identically-named models, so the 16/17 switches keep ONE source of truth. Probed live
at 2.2.24 while writing it: `set_chat_permissions` does take
`use_independent_chat_permissions`, and pyrogram's `ChatPermissions` / `ChatPrivileges` carry
every aiogram field name (plus one legacy `can_send_media_messages` we never set).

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
`daemon/main.py` = `asyncio.start_unix_server(handler, path=socket_path)`; one strong-ref task set;
`SIGTERM`/`SIGINT` → graceful stop (`await client.stop()`); heartbeat every 60 s writing
`room_daemon_heartbeat` INFO and paging `room_daemon_silent` at ERROR if the client is not
connected.

**ERROR-SURFACING (the daemon runs OUTSIDE the bot process, so nothing forwards for it):**
`daemon/main.py` calls `setup_telegram_error_handler(bot, settings.error_topic_group_id,
settings.error_topic_id)` on its OWN aiogram `Bot` at startup, so every `logger.error` /
`logger.exception` in the daemon reaches the same error topic as the bot's (`error-handling.md`
§3). A daemon whose error topic is unreachable still logs to stdout/journald — it never dies
silently. Every command body is wrapped in `except RPCError as exc: return Reply(ok=False,
error=f"{type(exc).__name__}: {exc}")` — the process never dies on one command. `FloodWait` is
re-raised as a typed error carrying `.value` so the MCP can tell the owner how long to wait.

**Deletion observer (C5):** `@client.on_raw_update()` → if
`isinstance(update, raw.types.UpdateDeleteChannelMessages)`: resolve `chat_id = -100{channel_id}`,
look each message id up in `room_messages`, stamp `deleted_at`, read the twin via `mirror_of`,
delete the twin with the userbot's own creator rights, log `room_deletion_mirrored` INFO (a
`*_started`/`*_completed` pair). A message id not in the feed is ignored at DEBUG
(`room_deletion_unknown_message`).

**TDD**
1. `test_protocol.py` — round-trip encode/decode; an unknown command name yields
   `Reply(ok=False, error="unknown command: …")`. RED (no module) → write → PASS.
2. `test_commands.py` — a `FakeUserbot` implementing `UserbotPort`; assert `create_room_pair`
   calls create→toggle_forum→promote_bot→set_permissions→pin_general IN THAT ORDER for BOTH
   titles, and that a `pin_general` returning False still yields `ok=True` (cosmetic skip).
3. `test_observer.py` — feed a synthetic `UpdateDeleteChannelMessages` with a stub feed; assert
   the feed row is marked and the twin delete is requested exactly once; an unknown id is a no-op.
4. `test_socket.py` — start the server on a `tmp_path` socket, send a `ping`, assert
   `Reply(ok=True)`; a malformed line answers `ok=False` and the server stays up.
5. Full suite. Commit: `feat(lab-acceptance-queue): T17 tg_rooms userbot daemon (socket + commands + deletion observer)`.

**DoD:** every test green; `grep -rn "session" tooling/mcp/tg_rooms | grep -i log` returns nothing
(no session path is ever logged).
**Risk:** the live MTProto half is unproven until T20 — the fake port is explicitly NOT proof
(`process.md` LIVE-FIRE rule). **Rollback:** the daemon has no consumer until T18.

---

### T18 — The `tg_rooms` MCP server

**Files (NEW):** `tooling/mcp/tg_rooms/server.py` (stdio MCP) · `profiles.py` (dev/prod quadruple:
api creds + session + bot token + DSN) · `ops_prod.py` (the FIXED parameterised ssh ops) ·
`guard.py` (forbidden prod-token calls). Tests under `tests/tooling/mcp/tg_rooms/`.

**Tools (queue §15 (3) names kept):** `bootstrap_lab` · `add_manager` · `deactivate_manager` ·
`add_lab_operator` · `remove_lab_operator` · `sync_group_members` · `rename_room` ·
`set_room_photo`. Every tool takes `profile: Literal["dev","prod"]` — **never defaulted**.

**Rules**
- `bootstrap_lab(profile, lab_id, title_uz, title_ru)` — the titles are the OWNER's words at call
  time, never derived from the lab name (queue §15 (2)). It calls the daemon's `create_room_pair`,
  writes the two `rooms` rows and returns BOTH invite links.
- `add_*` writes the DB row and returns the room LINK — it never adds anybody to a group.
- `remove_*` / `deactivate_*` kick via the daemon AND write the DB row.
- `sync_group_members` reports BOTH directions: a stranger in the room, and a roster member who
  has not joined.
- **First-call-on-a-fresh-environment rule (queue §14):** every tool pings the daemon socket first
  and fails with «userbot daemon is not running — start `<unit>`», never an obscure timeout.
- `guard.py` blocks `logOut` / `close` / `setWebhook` / `getUpdates` on the PROD bot token in CODE,
  and logs every prod-targeted call (`tg_rooms_prod_call` INFO).
- Prod DB writes go through `ops_prod.py`'s FIXED parameterised operations over the existing ssh
  host `prod` — **never a SQL string assembled at runtime** (queue §15 c2).
- Registration is LOCAL scope only (`~/.claude.json`) — never a committed `.mcp.json`
  (queue §5a i). The plan does NOT add such a file; the runbook (T45) tells the owner the command.

**TDD**
1. `test_profiles.py` — a missing `profile` argument is a tool ERROR, not a default; dev and prod
   profiles share NO field value.
2. `test_guard.py` — each of the four forbidden methods raises `ForbiddenProdCall`; a permitted
   call passes.
3. `test_ops_prod.py` — every op is a parameterised statement: each SQL constant contains `$1` and
   no op body contains an f-string interpolation (source-grep the module for `f"` inside the SQL
   constants).
4. `test_tools.py` — with a fake daemon socket: `bootstrap_lab` writes exactly two `rooms` rows
   (one per language) and returns two links; a down socket yields the «daemon is not running»
   message.
5. Commit: `feat(lab-acceptance-queue): T18 tg_rooms MCP (profiles, tools, prod guardrails)`.

**DoD:** all tests green; `grep -rn "\.mcp\.json" tooling/mcp/tg_rooms` empty; the estate seeder
never registers `tooling/mcp/**` (verify: `grep -n "tooling/mcp" tooling/selfheal/seed_estate.py`
shows the exclusion, or ADD it in this task if absent — queue §5a).

**AMENDMENTS at E2 — four, each forced by something the plan could not have known.**
1. **An EIGHTH daemon verb, `list_members` (T17's table grows).** `sync_group_members` must report
   «a stranger in the room», and the Bot API has NO call that enumerates a supergroup's members —
   only the userbot can. The seven-verb table could not serve the tool the plan itself specifies.
   `UserbotPort.list_members(chat_id) -> tuple[int, ...]` (bots skipped) joins the table; the
   protocol drift-lock now names eight.
2. **The prod remote command is CONFIGURED, never hardcoded** (`TG_ROOMS_PROD_SSH_HOST` /
   `TG_ROOMS_PROD_REMOTE_CMD`). The plan says «over the existing ssh host `prod`», but the exact
   remote invocation (container name, interpreter) is not readable from this repo, and inventing
   one would be a guess pointed at production. `ProdOpsRunner` refuses to construct without it.
   The payload rides stdin as JSON (`{"sql": …, "params": […]}`) against a FIXED argv, so no tool
   argument ever reaches a shell word or an SQL string.
3. **The seeder exclusion was ADDED** (the plan permitted either) —
   `_UNSEEDED_TOOL_DIRS = {"selfheal", "mcp", "__pycache__"}`, with
   `tests/tooling/mcp/tg_rooms/test_not_seeded.py` holding it. Reason recorded in the code: these
   servers hold an MTProto session and a prod bot token and can create supergroups, kick people
   and rewrite prod rows — the same verify-the-verifier logic that keeps the machine out of its
   own engine.
4. **`mcp>=1.28` becomes an EXPLICIT dependency.** It was present only transitively (via
   `claude-agent-sdk`); `server.py` imports `mcp.server.fastmcp` at runtime, and a runtime import
   resting on somebody else's transitive pin is one relock away from breaking.
**Risk:** a prod-targeted mistake. **Rollback:** the MCP is owner-invoked with no automatic caller;
deleting the directory removes it entirely.

---

### T19 — Deployment units (dev systemd · prod compose)

**Files:** NEW `tooling/mcp/tg_rooms/systemd/tg-rooms-daemon.service` (dev, LAB box);
`deployment/prod/compose.yaml` (+ a `tg-rooms-daemon` service); reuse the app image with a
different CMD (prefer reuse over a new Dockerfile).

**Rules:** exec-form CMD · `init: true` · `restart: unless-stopped` · `stop_grace_period: 30s` ·
named volume for the session dir · `x-logging` rotation (`max-size`/`max-file`) ·
`deploy.resources.limits.memory: 512M` · env from the prod env file, never baked.

**AMENDED at E2 — rotation is journald's, not `max-size`.** Every one of the five services in
`deployment/prod/compose.yaml` already logs with `driver: journald` + a `tag:`, and journald owns
their rotation. `max-size`/`max-file` are `json-file` DRIVER options — journald ignores them — so
a sixth service written the plan's way would be the only one journald never rotates, while
carrying two options that do nothing. The test asserts the real invariant instead: this service
logs to journald with a tag, AND the whole file's driver set is exactly `{journald}` — which reds
if anyone later mixes drivers. `logging.md` §6's «rotation is MANDATORY» is satisfied by
journald, not weakened.
**AMENDMENT (dev workdir, settled 2026-08-06):** the dev unit's `WorkingDirectory` /
`TG_ROOMS_SESSION_DIR` point at `/root/.tg_rooms/dev/` — the session
`tg_rooms_dev.session` (chmod 600) already lives there, OUTSIDE the repo (volume-secret rule).

**TDD:** `tests/deployment/test_tg_rooms_units.py` — parse the compose file (`yaml.safe_load`) and
assert: the service exists, `restart` is `unless-stopped`, a named volume is mounted at the session
path, logging options carry `max-size`, and the command is a LIST (exec form). Parse the systemd
unit and assert `Restart=always` + `ExecStart` points at the daemon entrypoint + the workdir is
outside the repo. RED → write → PASS.
Commit: `feat(lab-acceptance-queue): T19 daemon units (dev systemd + prod compose)`.

**DoD:** the test is green; nothing is deployed (deploy is the owner's ask, `process.md`).

---

### T20 — LIVE-FIRE probe checklist (Execute-time)

**Not code — a checklist executed on the DEV rooms with the dev userbot.** The DEV prerequisites
are MET (hand-off: account `7172139170`, session `/root/.tg_rooms/dev/tg_rooms_dev.session`, pair
`34193717`). The PROD rows stay BLOCKED until the owner supplies the prod number + pair — raise
that as 🔴 at Execute START, not before.

| # | Probe | Pass condition |
|---|---|---|
| 1 | `channels.toggleForum` on a fresh dev supergroup | Topics ON, no participant-count error (queue §15 (4i)) |
| 2 | `messages.updatePinnedForumTopic` on General (topic 1) | pinned, OR a clean error → cosmetic skip recorded |
| 3 | Human deletes a message in a dev room | `UpdateDeleteChannelMessages` arrives with the room's `channel_id` and the message id (C5) |
| 4 | Bot promoted with the 7 rights; `setChatPermissions` written with `use_independent_chat_permissions=True` | `getChat` shows exactly the 16-switch set |
| 5 | Join by link → `chat_join_request` reaches the bot | approve/decline both work; a tag is stamped |
| 6 | A reaction in room A | appears on the twin in room B; the bot's own reaction does NOT loop (C4) |

**DoD:** each row has a recorded outcome (pass / cosmetic-skip / blocked) pasted into the hand-off.
A green fake-port test is explicitly NOT a substitute (`process.md` LIVE-FIRE rule).

### T20 RAN — 2026-08-06, dev userbot `7172139170`, probe room `-1004405154202`

Scripts: `others/t20_live_fire.py` · `t20_probe4.py` · `t20_probe3.py` · `t20_probe3b.py`
(gitignored). The probe room is left standing for inspection.

| # | Probe | Outcome |
|---|---|---|
| 1 | `channels.toggleForum` on a fresh supergroup | **PASS** — topics ON, no participant-count error |
| 2 | `messages.updatePinnedForumTopic` on General (topic 1) | **PASS — it PINS.** The design's «unproven, cosmetic skip if refused» risk is closed: General really can be pinned. The refusal arm stays as a belt |
| 3 | A delete observed as `UpdateDeleteChannelMessages` | **PASS** — `channel_id=4405154202` → `bot_chat_id()` = `-1004349…`-shaped `-1004405154202`, message ids exact. C5's contract holds against the live server |
| 4 | Bot promoted with 7 rights; `setChatPermissions` with `use_independent_chat_permissions=True` | **PASS after two REAL fixes** (below) — `getChat` reads back all 16 switches as sent, and the chat reports exactly the 7 admin rights |
| 5 | Join by link → `chat_join_request` reaches the bot | **BLOCKED** — needs a SECOND human account; the userbot is the room's creator and cannot request to join its own group. Owner-supplied account or a second test number closes it |
| 6 | A reaction in room A appears on the twin in room B | **DEFERRED to E3** — there is no mirror to exercise yet (it is built at T35/T36). Running it here could only test a fake |

**TWO REAL DEFECTS the probes caught — neither was findable offline.**

1. **Six media switches were silently BANNED.** `setChatPermissions` reported success and
   `getChat` then read `can_send_photos/videos/documents/audios/voice_notes/video_notes` back as
   **False**. Cause: pyrogram writes MTProto's LEGACY umbrella `send_media = not
   can_send_media_messages`, and aiogram DROPPED that field when Bot API split media into six
   kinds — so it was absent from our constant, arrived as `None`, and «unknown» writes as
   «banned», overriding the six granular flags sent beside it. A room that cannot carry a photo
   is a room the lab surface cannot use at all, and every offline test was green.
   **Fix:** `_member_permissions()` DERIVES the umbrella from the six kinds. One source of truth
   stays the drift-locked constant; this is its adapter. Guarded offline now by
   `tests/tooling/mcp/tg_rooms/test_permission_translation.py`. Re-probed: all 16 match.
2. **`promote_bot` cannot take a bot ID.** A bare numeric id answers `PEER_ID_INVALID`: a fresh
   MTProto session holds no access hash for a user it has never seen. And a non-member cannot be
   made an administrator. **Fix:** `UserbotPort.promote_bot(chat_id, bot_username)` — resolve by
   `@username`, `add_chat_members` first (tolerating `UserAlreadyParticipant`), then promote.
   The command arg is `bot_username`, and `bootstrap_lab` takes it through.

**One nuance worth carrying into E3's mirror.** The ACTING session gets NO echo of its own
delete — probe 3a (userbot deletes, userbot watches) saw zero updates; 3b (bot deletes, userbot
watches) saw it immediately. So the daemon deleting a twin cannot re-trigger its own observer.
That is the deletion-side analogue of C4's reaction-echo guard, and it comes free.

---

### T21 — Migration `call_bot/027_rooms.sql` + `libs/rooms/repo.py`

**Files:** NEW `db/migrations/call_bot/027_rooms.sql` · NEW `libs/rooms/__init__.py` ·
`libs/rooms/repo.py` · NEW `tests/libs/rooms/test_rooms_repo.py`.

**Schema**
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
    async def active_for(self, owner_kind: OwnerKind, owner_id: int | None = None) -> list[RoomRow]: ...
    async def by_group_id(self, group_id: int) -> RoomRow | None: ...
    async def create(self, *, owner_kind, owner_id, language, group_id) -> int: ...
    async def set_invite_link(self, room_id: int, link: str) -> None: ...
```

**TDD** (real Postgres per `testing.md` §11)
1. `::test_create_and_read_back_a_room_pair` — RED (no table) → migration + repo → PASS.
2. `::test_group_id_is_unique` — a second row with the same `group_id` raises
   `asyncpg.UniqueViolationError`.
3. `::test_by_group_id_returns_none_for_an_unknown_chat`.
4. `::test_active_for_skips_inactive_rooms`.
Commit: `feat(lab-acceptance-queue): T21 mig 027 rooms + RoomsRepository`.

**DoD:** `uv run pytest tests/libs/rooms -q` green; the table shows both indexes.
**Rollback:** an applied migration is never edited — verify the DDL in review BEFORE committing.

---

### T22 — Migration `conduit/012_room_messages.sql` + `libs/rooms/feed.py`

**AMENDED (T0 reconcile D2, now a design fact §2.3 (7)): the namespace is `conduit`, not
`call_bot`** — the table FKs `conduit`-created `files`, and `conduit` runs AFTER `call_bot`.

**Files:** NEW `db/migrations/conduit/012_room_messages.sql` · `libs/rooms/feed.py` ·
`tests/libs/rooms/test_room_feed.py`.

**Schema (append-only)**
`id` identity PK · `room_id bigint NOT NULL REFERENCES call_bot.rooms(id)` · `place text` ·
`contact_id bigint NULL` · `send_id bigint NULL` · `thread_id bigint NULL` ·
`message_id bigint NOT NULL` · `author_id bigint NOT NULL` · `author_kind text` ·
`speaker_role text NULL` (resolved at write time — history never rewrites) · `lang text` ·
`text text` · `file_row_id bigint NULL REFERENCES call_bot.files(id)` ·
`telegram_file_id text NULL` · `reply_to_message_id bigint NULL` ·
`mirror_of bigint NULL REFERENCES call_bot.room_messages(id)` · `kind text` ·
`revises bigint NULL REFERENCES call_bot.room_messages(id)` · `deleted_at timestamptz NULL` (the
deletion MARK — the ONE permitted UPDATE) · `created_at timestamptz NOT NULL DEFAULT now()`.
Indexes: `(room_id, message_id)` · `mirror_of` · `(contact_id, created_at DESC)` ·
`(send_id, created_at)` · `room_id` · `revises`.

**Interfaces**
```python
class RoomFeed:
    async def append(self, row: FeedRow) -> int: ...
    async def twin_of(self, room_id: int, message_id: int) -> FeedRow | None: ...   # both directions
    async def by_message(self, room_id: int, message_id: int) -> FeedRow | None: ...
    async def mark_deleted(self, room_id: int, message_id: int) -> FeedRow | None: ...
    async def rows_for_room(self, room_id: int, *, after_id: int = 0, limit: int = 500) -> list[FeedRow]: ...
```

**TDD**
1. `::test_append_returns_an_id_and_reads_back` — RED → PASS.
2. `::test_twin_lookup_resolves_both_directions`.
3. `::test_an_edit_row_preserves_the_previous_version` — the `revises` row exists and the older row
   is UNCHANGED (the owner's history rule, queue §11 (7)).
4. `::test_mark_deleted_stamps_and_never_erases` — `deleted_at` set, `text` intact.
5. `::test_reconstruction_rebuilds_both_rooms` — a 6-message conversation across two rooms;
   `rows_for_room` returns each room's lines in order with their twins resolvable.
6. `::test_a_file_row_links_to_files_not_a_copy` — `file_row_id` FK set, no bytes stored.
Commit: `feat(lab-acceptance-queue): T22 mig conduit/012 room_messages + RoomFeed`.

**DoD:** all six green; `grep -n "bytea\|BYTEA" db/migrations/conduit/012_room_messages.sql` empty.

---

### T23 — Migration `lab/012_room_send_surfaces.sql` + repository

**AMENDED (T0 reconcile D2): the namespace is `lab`** — the table FKs `lab`-created `lab_sends`.

**Files:** NEW `db/migrations/lab/012_room_send_surfaces.sql` ·
`apps/lab/repositories/lab_rooms_repo.py` · `tests/apps/lab/repositories/test_lab_rooms_repo.py`;
EDIT `tests/libs/test_migrate_fresh_db.py:77` (`applied == 56` → `59`, comment updated with the
three new files and their namespaces).

**Schema**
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

**Interfaces**
```python
class LabRoomsRepository:
    async def surfaces_for(self, send_id: int) -> list[SendSurface]: ...
    async def upsert_surface(self, send_id: int, room_id: int, **ids: int | None) -> None: ...
    async def transfer_surfaces(self, old_send_id: int, new_send_id: int) -> int: ...  # C7
```

**TDD**
1. `::test_surface_rows_are_unique_per_send_and_room` — a second upsert UPDATES, never inserts.
2. `::test_transfer_moves_every_row_to_the_new_send` — ids preserved, old send left with zero rows,
   ONE transaction.
3. `::test_cascade_delete_with_the_send`.
4. `tests/libs/test_migrate_fresh_db.py` — run it; GREEN at **59** (the apply-order proof: a fresh
   DB applies `call_bot/027` before `lab/012` before `conduit/012`, so every FK target exists).
Commit: `feat(lab-acceptance-queue): T23 mig lab/012 room_send_surfaces + repo`.

**DoD:** `uv run pytest tests/libs/test_migrate_fresh_db.py tests/apps/lab/repositories -q` green.

---

### T24 — Registry rework: `LabConfig.rooms`, filters, chat→room resolution

**Files:** `apps/lab/config.py` · `apps/lab/providers/lab.py` ·
`apps/lab/features/board/filters.py` · `apps/lab/features/board/__init__.py` ·
`apps/lab/features/dialog/__init__.py` · `apps/lab/features/dialog/runner.py` (`_cfg_for_chat`) ·
NEW `libs/providers/rooms.py`; EDIT `libs/providers/__init__.py::get_libs_providers` (MANUAL
list — DI §6).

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
`LabProvider.registry` joins `rooms` (`owner_kind='lab'`) to `lab_partners`; a lab with NO room
rows yields NO entry (an unbound bot routes nothing — the shipped empty-registry behaviour).
`LabGroupFilter` takes the union of every lab's `group_ids`. `_cfg_for_chat` becomes
`_cfg_and_room_for_chat(registry, chat_id) -> tuple[LabConfig, RoomRef] | None`.

**BLAST-GREP (mandatory before coding; the counts below were measured at the T0 reconcile and are
re-measured after the fixes land):**
`grep -rn "cfg\.group_id\|\.group_id" apps/lab libs/lab_link tests/apps/lab --include=*.py` —
**50 readers**; every hit is repointed to a `RoomRef` or explicitly kept (a call that genuinely
means «the room this update came from»); list them in the commit body.
`grep -rn "LabConfig(" apps/ tests/ --include=*.py` — **21 construction sites** (test fixtures
included) gain `rooms=`.
Container sites: `grep -rn "make_async_container\|get_libs_providers" main.py tests/ --include=*.py`.

**TDD**
1. `tests/apps/lab/test_config_rooms.py::test_registry_builds_a_two_room_lab` — RED → PASS.
2. `::test_room_for_chat_resolves_each_language`.
3. `::test_a_lab_without_rooms_is_absent_from_the_registry`.
4. `tests/apps/lab/features/board/test_filters.py::test_group_filter_accepts_both_rooms`.
5. Container smoke: `tests/apps/lab/providers/test_providers.py` — resolve `dict[int, LabConfig]`
   from the REAL provider graph against a seeded DB (never `[P]` against T21–T23, DI §6/repair 89).
Commit: `feat(lab-acceptance-queue): T24 rooms registry — a lab is a PAIR of rooms`.

**DoD:** full suite green; `grep -rn "cfg\.group_id" apps/ libs/ --include=*.py` empty.
**Risk:** the widest blast radius of the concept half. **Rollback:** one commit; T25+ do not start.

---

### T25 — `libs/rooms/roster.py` — the union resolver (C3, C18)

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
`is_active` (NURSE). ONE query with `UNION ALL`, never four round-trips (N+1).

**TDD**
1. `::test_lab_operator_of_this_lab_is_allowed` / `::test_operator_of_another_lab_is_refused`.
2. `::test_manager_doctor_nurse_are_allowed` · `::test_inactive_manager_is_refused` ·
   `::test_stranger_is_refused`.
3. `::test_role_of_maps_every_source_to_its_speaker_role` — parametrized over the six roles.
4. `::test_one_query_per_check` — assert the repo issues exactly one `fetch` (spy on the pool).
5. `tests/apps/lab/features/board/test_access.py::test_guard_admits_a_doctor_now`.
Commit: `feat(lab-acceptance-queue): T25 the room roster — one allowed set for four professions`.

**DoD:** the five groups green; `_make_is_allowed` no longer queries `LabPartnersRepository`
directly for membership (it delegates to `RoomRoster`).

---

### T26 — The arrival pair's OPERATOR gate (queue §12 (4)/(5))

**Files:** `apps/lab/features/board/handlers.py` (`on_arrive`, `on_no_show`, and their `_OK`
twins) · `libs/templates/topic_group.py` (NEW `only_operator_presses()`) ·
`tests/apps/lab/features/board/test_arrival_gate.py`.

**Rule (two-step):** membership first (the guard already refuses a stranger with `no_access()` as
a TOAST — `topic_group_guard.py:88`), then the operator test
`LabPartnersRepository.is_operator(user_id, lab_id)`. A doctor/manager/nurse pressing the arrival
pair gets `only_operator_presses()` = `_t(ru="🔴 Эту кнопку нажимает только лаборант",
uz="🔴 Bu tugmani faqat laborant bosadi")` as a TOAST.

**TDD**
1. `::test_lab_operator_may_press_arrive` (green path unchanged).
2. `::test_doctor_pressing_arrive_gets_the_operator_toast` — the EXACT string AND the shape
   (`answerCallbackQuery`, `show_alert=False` — never a message).
3. `::test_stranger_pressing_arrive_gets_no_access` — the guard's string, one toast only.
4. `::test_operator_of_lab_a_cannot_mark_arrival_on_lab_b`.
5. `::test_uz_branch` — `_lang_var.set("uz")` renders the UZ half (`templates.md` §11).
Commit: `feat(lab-acceptance-queue): T26 only a lab operator presses the arrival pair`.

**DoD:** the five tests green; `grep -n "is_operator" apps/lab/features/board/handlers.py` shows
the gate on BOTH `ARRIVE`/`NO_SHOW` and their confirm twins (a confirm press must not bypass it).

---

### T27 — General opens for talk; `no_writing_here` + `flood_wait` die

**Files:** `libs/middleware/feature/topic_group_guard.py` (the General-is-cards-only branch
becomes a per-surface FLAG) · `libs/templates/topic_group.py` (delete `no_writing_here` +
`flood_wait`) · `apps/lab/features/board/handlers.py` (delete the `TelegramRetryAfter` catch) ·
tests.

**AMENDED (T0 reconcile D3): the flag is threaded through FOUR construction sites, not two** —
`grep -rn "TopicGroupGuard(" apps/ libs/ --include=*.py` returns lab board `:70`, lab dialog
`:53`, doctor board `:43`, doctor dialog `:55`. The LAB pair passes
`general_is_cards_only=False`; the DOCTOR pair keeps `True` (the doctor is untouched).

**TDD**
1. `tests/libs/middleware/test_topic_group_guard.py::test_general_talk_is_allowed_when_not_cards_only`
   — an allowed human message in General reaches the handler (RED first).
2. `::test_general_stays_cards_only_for_the_doctor` — the doctor's construction still deletes.
3. `::test_service_plaques_are_still_deleted_in_both_modes`.
4. `::test_stranger_in_general_still_gets_no_access`.
5. `::test_all_four_construction_sites_pass_the_flag_explicitly` (source-grep drift-lock).
6. `grep -rn "no_writing_here\|flood_wait" apps/ libs/ tests/ --include=*.py` → only the removals.
Commit: `feat(lab-acceptance-queue): T27 General becomes a room — cards-only is now per surface`.

**DoD:** the greps empty for production; the doctor's guard tests untouched and green.

**AMENDED at E2 (D-E2-5) — NEITHER template is deleted, and the `flood_wait` catch moves to T30.**
- **`no_writing_here` and `flood_wait` STAY.** Both have live DOCTOR consumers the plan never
  named: `flood_wait` is called by `apps/doctor/features/board/handlers.py:75` (its own
  topic-open flood arm), and `no_writing_here` is called by the SHARED guard —
  `topic_group_guard.py:145`, the very branch this task turns into a per-surface flag, which the
  doctor keeps at `True`. Deleting either would break a surface this phase declares OUT OF SCOPE.
  What T27 removes is the LAB's REACH to `no_writing_here`: with `general_is_cards_only=False`
  the lab never enters that branch. The DoD grep is corrected to «no LAB production hit», and
  `test_general_opens.py::test_the_lab_never_renders_the_cards_only_hint` is what holds it.
- **The lab's `TelegramRetryAfter` catch stays until T30.** It lives inside `on_topic`, the
  handler for `LabCardAction.TOPIC` — and T30 DELETES that handler whole (both jump buttons
  become the green URL variant, the blue create-on-press branch dies). Removing only the catch
  here would leave the still-live handler without its defensive arm for three tasks, for no gain.
  It goes with its handler, in the task that removes the handler.
- **The flag is REQUIRED, with no default.** The plan implies a default `True`; a default is
  exactly how a future surface silently inherits somebody else's answer about whether people may
  talk. All four sites state their answer, a source drift-lock pins the four values, and a test
  asserts the parameter has no default.

---

### T28 — Language follows the ROOM (every `force_uz()` pin)

**Files:** `apps/lab/features/board/render.py` (`force_uz` → `force_lang(language)`) · every call
site.

**Count (measured this session, re-measured at the T15-boundary T0):** `grep -rn "force_uz()"
apps/ libs/ --include=*.py | wc -l` → **31**, distributed `send_service.py` 5 · `board_service.py`
5 · `features/board/render.py` 5 · `lab_intake_service.py` 4 · `features/dialog/handlers.py` 2 ·
`features/board/intake_render.py` 2 · `features/board/intake_batch.py` 2 ·
`features/board/handlers.py` 2 · `intake_queue_poller.py` 1 · `features/dialog/runner.py` 1 ·
`features/board/card_ops.py` 1 · `features/board/__init__.py` 1. **Plan for 31, not the queue's
8** (those were the RENDER pins only).

**Rule:** every render entrypoint receives the `RoomRef` (or its `language`) from the resolved chat
and calls `force_lang(room.language)`. No render may read a global language.

**BLAST-GREP:** `grep -rn "force_uz()" apps/ libs/ tests/ --include=*.py` — EVERY hit is repointed
or justified in the commit body.

**TDD**
1. `tests/apps/lab/features/board/test_room_language.py::test_board_card_renders_ru_in_the_ru_room`
   — RED → PASS.
2. `::test_board_card_renders_uz_in_the_uz_room`.
3. `::test_topic_title_follows_the_room` (both languages).
4. `::test_a_toast_follows_the_room_the_press_came_from`.
Commit: `feat(lab-acceptance-queue): T28 per-room language — the room decides, not the surface`.

**DoD:** no production `force_uz()` call remains except an explicitly-justified one; the four tests
green.

**AMENDED at E2 — the count was 28 (D-E2-1), and `force_uz` is GONE ENTIRELY (0 hits).** The
justified-exception clause is spent differently than the plan expected: instead of leaving a few
`force_uz()` calls standing, the pin became a NAMED CONSTANT with a stated lifetime,
`render.OPERATOR_ROOM_LANGUAGE`. Where each of the 28 landed:
- **Room-resolvable (the majority)** — `force_lang(room.language)` or
  `force_lang(cfg.primary_room.language)` via the new `config.room_language_of(registry, lab_id)`
  (one home, `uz` for an unknown lab so a render degrades instead of raising).
- **Press-resolvable (8 handler sites)** — `_press_language(callback, registry)` /
  `_press_room_language(registry, cb)`: a lab has TWO chats now, and what a presser sees back
  must match the room they are standing in, not the lab's own language.
- **The three LEAF renders** (`topic_title`, `confirm_keyboard`, `card_keyboard`) stopped pinning
  anything. A leaf that re-pinned would silently overrule the room it is being painted into —
  which is the exact regression `test_a_leaf_render_never_re_pins_the_language` holds.
- **The two CARD renders** (`build_rich_card`, `sync_card_copies`) take `language` as a
  PARAMETER. That is the seam T31 iterates when it repaints every copy in its own language.
- **Six operator-pipeline sites** (intake service ×3, burst collector ×2, dead-letter poller ×1)
  use `OPERATOR_ROOM_LANGUAGE`. They work from a `send_id` and would each need a DB read to learn
  their lab; naming the constant makes it ONE greppable decision with a stated end (E3 T35 threads
  the room through the mirror) instead of six scattered `"uz"` literals.

The retired-behaviour sweep ran with it: «hard-UZ» prose in `render.py`, `intake_render.py`,
`send_service.py`, `board_service.py`, `templates.py`, `libs/telegram/board_card.py`,
`libs/core/i18n.py`, `apps/lab/adapters/lab_link.py`, `apps/potential/services/mirror.py` and
`redis_potential_session.py` now describes the room-language world. `templates.py`'s RU half is
no longer «kept only for the spec table» — real people read it.

---

### T29 — Join requests, invite links, member tags

**Files:** NEW `apps/lab/features/rooms/__init__.py` + `join.py`; `libs/rooms/tags.py` (the tag
words); tests.

**Interfaces**
```python
ROOM_TAGS: Mapping[RoomLanguage, Mapping[SpeakerRole, str]]   # ≤16 chars, no emoji
async def on_chat_join_request(event: ChatJoinRequest, roster: RoomRoster, ...) -> None
```
**Tag words (C8):** UZ room — LAB_OPERATOR `laborant` · MANAGER `menejer` · DOCTOR `shifokor` ·
CHIEF_DOCTOR `bosh shifokor` · NURSE `hamshira` · OWNER (no tag).
RU room — LAB_OPERATOR `лаборант` · MANAGER `менеджер` · DOCTOR `врач` · CHIEF_DOCTOR `главврач` ·
NURSE `медсестра` · OWNER (no tag).

**Flow:** `chat_join_request` → resolve the room by `chat.id` → `RoomRoster.role_of` →
`approveChatJoinRequest` + `setChatMemberTag(chat_id, user_id, tag)` when a role resolves;
`declineChatJoinRequest` otherwise. Logs `room_join_request_started` /
`room_join_approved` / `room_join_declined` at INFO with `role` and `room_id`. The invite link is
created by the BOT at bootstrap: `createChatInviteLink(chat_id, creates_join_request=True)` —
`member_limit` is mutually exclusive with it and is NEVER passed — stored via
`RoomsRepository.set_invite_link`.

**TDD**
1. `::test_a_roster_member_is_approved_and_tagged` — parametrized over the six roles × two rooms;
   the EXACT tag string, every tag ≤16 chars, no emoji.
2. `::test_a_stranger_is_declined_and_never_tagged`.
3. `::test_the_owner_is_approved_without_a_tag`.
4. `::test_link_creation_never_passes_member_limit` (source + call assertion).
5. `::test_tag_language_follows_the_room` — the same doctor gets `shifokor` in UZ and `врач` in RU.
Commit: `feat(lab-acceptance-queue): T29 join-by-link approval + member tags per room`.

**DoD:** five tests green; the mock routes for `approveChatJoinRequest` / `declineChatJoinRequest` /
`createChatInviteLink` / `setChatMemberTag` land in T39 — until then these tests drive the handler
with a mocked bot, and T39 makes the E2E path real.

---

### T30 — Card + topic in EVERY active room

**Files:** `apps/lab/services/send_service.py` (`ensure_send_surface`) ·
`apps/lab/services/board_service.py` (`open_topic`, `post_topic_anchor`) ·
`apps/lab/features/board/render.py` (`_mavzu_btn` — the blue branch dies) ·
`libs/telegram/board_card.py` (`topic_jump_button` keeps its signature; only the lab stops passing
`callback_data`) · tests.

**Rule:** `ensure_send_surface(send_id)` loops the lab's ACTIVE rooms and, per room: posts the
board card into that room's General → creates the girl's topic WITH the card (queue §9a i) →
posts + pins the topic card → writes/updates the `room_send_surfaces` row. Every step is idempotent
on the persisted row. Both jump buttons are ALWAYS the green URL variant; the blue create-on-press
branch and the `LabCardAction.TOPIC` handler are DELETED.

**TDD**
1. `::test_a_send_gets_a_card_and_a_topic_in_both_rooms` — RED → PASS.
2. `::test_ensure_is_idempotent` — call it three times, assert exactly two cards and two topics.
3. `::test_a_failed_room_leaves_the_other_intact_and_is_retried` (C14).
4. `::test_the_jump_button_is_always_a_url_button`.
5. `::test_each_room_renders_its_own_language`.
Commit: `feat(lab-acceptance-queue): T30 a send's surfaces exist in every room of its lab`.

**DoD:** the five tests green; `grep -rn "LabCardAction.TOPIC" apps/ tests/ --include=*.py` returns
only the enum member's removal (delete the member too if nothing else reads it).

---

### T31 — The repaint-ALL-copies seam + the N-copies drift-lock

**AMENDED:** this task GENERALIZES T7's two-copy seam to N; it does not build a second one.
`apps/lab/features/board/card_sync.py::sync_card_copies` starts enumerating
`room_send_surfaces` for the send instead of reading `send.board_message_id` +
`snapshot.header_message_id`, and `tests/apps/lab/test_card_edit_seam_drift.py` (T8's) evolves
with it — ONE lock, never two.

**Files:** `apps/lab/features/board/card_sync.py` · `apps/lab/services/send_service.py` ·
`tests/apps/lab/test_card_edit_seam_drift.py` · `tests/apps/lab/features/board/test_card_sync.py`.

**Rule:** ONE seam repaints EVERY copy (topic + board, per room = up to 4 today), each in its
room's language, each through `card_ops`. A card-editing call site OUTSIDE the seam is a
drift-lock violation; the deliberate single-copy sites keep their SHRINK-ONLY allowlist.

**TDD**
1. `::test_every_copy_is_repainted` — 2 rooms × 2 copies; assert 4 edits with the right
   `chat_id`/`message_id` pairs.
2. `::test_a_lost_copy_is_recreated_and_the_others_still_repaint` (the F2-62 rule, per copy).
3. `::test_each_copy_uses_its_room_language`.
4. `::test_the_allowlist_is_still_shrink_only` — the frozen set is ≤ the size it had when this
   task started (after T13 if T13 shipped, after T8 if T10's probe killed it).
Commit: `feat(lab-acceptance-queue): T31 repaint every copy — the N-rooms seam`.

**DoD:** the four tests green; the allowlist never grew.

---

### T32 — Twin links both ways (queue §12 (7))

**AMENDED at Execute (A-E3-1) — the twin room's topic had NO card to put the link on.** T30
teaches `open_topic` to create her topic in EVERY room, but `ensure_topic_anchor` /
`post_topic_anchor` still posted and pinned ONE card, into `cfg.primary_room`, and recorded it only
on `snapshot.header_message_id`. The twin room's topic therefore stood empty — and an empty topic
has nowhere to carry this task's 🗂 button. T32 finishes T30's rule: `ensure_topic_anchor` loops
`cfg.rooms_in_order`, is idempotent per (send, room) on `room_send_surfaces.header_message_id`, and
`post_topic_anchor` takes the `RoomRef` it is speaking into instead of the whole `LabConfig` (a lab
has more than one room, so `cfg` could no longer say which). Only the PRIMARY room still writes the
backwards-read `snapshot.header_message_id`.

**AMENDED at Execute (A-E3-2) — the seam paints BOARD before TOPIC.** The 🗂 link is a URL carrying
the board card's message id, so a board copy that F2-62 had to RE-POST leaves the topic side
pointing at a message that no longer exists. `card_sync._repaint_one_room` therefore paints the
board copy (edit, then recreate if lost) and only then the topic copy, from the board card's
CURRENT id — which is what «rewritten in the SAME operation» means in code. Four existing tests
asserted the old order and were updated with that reason; `_recreate_card` now RETURNS the new
message id so the caller can use it.

**Files:** `apps/lab/features/board/render.py` (the topic card gains «🗂 Карточка» / «🗂 Kartochka»
green URL button) · `apps/lab/features/board/templates.py` · `card_ops.py` (a `card_url`
parameter on both write helpers) · `card_sync.py` (order + the recreate's return) ·
`apps/lab/services/board_service.py` (the per-room anchor) · `.claude/skills/dry/cards-lab.md` ·
tests.

**Rule:** the board card keeps «📂 Топик» → her topic; the topic card gains «🗂 Карточка» → her
board card. Both `style="success"` URL buttons. If the board card is EVER re-posted (T31's
recreate), the topic-side link is rewritten in the SAME operation.

**TDD**
1. `::test_topic_card_links_to_the_board_card`.
2. `::test_board_card_links_to_the_topic`.
3. `::test_a_recreated_board_card_rewrites_the_topic_side_link`.
4. `::test_both_buttons_are_green_url_buttons`.
Commit: `feat(lab-acceptance-queue): T32 the two cards are twins, linked both ways`.

---

### T33 — Reschedule reuses the card + the topic (queue §9a iii, C7)

**AMENDED at Execute (A-E3-3) — the replacement has to be TOLD which round it replaces.** The
plan says «`create_send` for the replacement TRANSFERS the surfaces» but not how it learns the old
send id, and nothing in a fresh `create_send` can derive it. A new keyword `reschedule_of` rides
the `libs/lab_link` port (its `supersedes_send_id` payload key already carried the same fact into
the event store, so the caller has it in hand). Two stores move under it: the per-room rows through
`LabRoomsRepository.transfer_surfaces`, and the BACKWARDS-READ columns through a new
`LabRepository.adopt_surfaces(old, new)` — ONE transaction, no event, and the old row is emptied in
the same step so no two live sends ever point at one message id. The adoption is SYNCHRONOUS inside
`create_send`; a background `ensure_send_surface` that ran before the ids moved would read «no
card» and post a duplicate.

**AMENDED at Execute (A-E3-4) — retiring 📅 kills the whole `cancel_reason` thread.** With
`ClosedGlyph.RESCHEDULED` gone, the reason a cancel carried has no reader left: `status_glyph` and
`topic_title` lose the parameter, `_rename_topic` loses it, and `LabRepository.cancel_reason` — a
query that existed only to keep 📅 stable across a later repaint — is DELETED. Its guard test
(«the reason survives a later repaint») is deleted with it, and the four
`test_reschedule_card_delete_transient_*` cases go too: there is no delete left to be transient.

**AMENDED at Execute (A-E3-5) — the topic rename loops rooms.** `_rename_topic` renamed
`cfg.primary_room` only, so the twin room's title kept the previous state — the same defect T32
found in the anchor. It now walks `cfg.rooms_in_order`, reads each room's thread from
`room_send_surfaces`, renames under that room's `force_lang`, and degrades per room.

**AMENDED at Execute (A-E3-6) — `SendService` loses its raw `Bot`.** The service held one for
exactly one reason: the reschedule's `delete_messages_chunked` call, outside `GroupSender`'s
budget. A reschedule deletes nothing now, so the field was dead — and a service holding a raw
`Bot` it does not use is an invitation to the direct-group-IO regression
`tests/apps/lab/test_no_direct_group_io.py` exists to prevent. Dropped from the constructor, both
providers and every test. The watchman provider's inline `BoardService` gained `rooms=` in the same
edit: without it the sweep's `ensure_topic_anchor` could only ever see the primary room.

**Files:** `apps/lab/services/send_service.py` (`cancel_send`, `create_send`, `_adopt_surfaces`,
`_rename_topic`) · `apps/lab/adapters/lab_link.py` + `libs/lab_link/__init__.py` (the port keyword)
· `apps/potential/mcp_producer_tools.py` (the one caller) · `apps/lab/features/board/render.py`
(`ClosedGlyph` loses `RESCHEDULED`; `status_glyph` stays TOTAL with `assert_never`) ·
`apps/lab/repositories/lab_repo.py` (`adopt_surfaces`, `cancel_reason` deleted) ·
`apps/lab/providers/lab.py` · tests.

**Rule:** `cancel_send(reason="rescheduled")` no longer deletes the board card and no longer
tombstones; `create_send` for the replacement TRANSFERS the surfaces (C7), updates the date,
restores ⏳ and the arrival keyboard. Any OTHER cancel reason keeps today's tombstone. The 📅 glyph
is retired; the surviving set is ⏳ 🔵 🟢 🔴 ❌.

**TDD**
1. `::test_a_reschedule_keeps_the_same_card_and_topic` — ZERO `deleteMessage`, ZERO new
   `sendRichMessage`/`sendPhoto`; the same message ids now belong to the new send.
2. `::test_a_reschedule_restores_the_waiting_glyph_and_the_arrival_buttons`.
3. `::test_a_terminal_close_still_tombstones`.
4. `::test_the_calendar_glyph_is_gone` — `"📅" not in {g.value for g in ClosedGlyph}` and
   `status_glyph` remains total (a new status trips `assert_never`).
5. `::test_the_db_still_writes_one_send_row_per_round` (history completeness).
Commit: `feat(lab-acceptance-queue): T33 a reschedule reuses her card and her topic`.

**DoD:** five tests green; `grep -rn "📅" apps/lab --include=*.py` empty.

---

### T34 — `RoomTranslator` port + `GeminiTranslator`

**Files:** NEW `libs/rooms/translator.py` · `libs/providers/rooms.py` (extend T24's) ·
`libs/models/enums.py` (`LlmPurpose.TRANSLATE`) · `tests/libs/rooms/test_translator.py`.

**Interfaces**
```python
class RoomTranslator(Protocol):
    async def translate(self, text: str, *, source: RoomLanguage, target: RoomLanguage,
                        contact_id: int | None = None) -> str | None: ...
        # None = the engine failed; the caller posts the ORIGINAL and pages

class GeminiTranslator:
    __slots__ = ("_client", "_model", "_recorder")
```
Body: ONE `generate_content` with a plain-text prompt («Translate … into Uzbek (Latin script) /
Russian. Reply with the translation only, no commentary.»), `types.GenerateContentConfig()`,
inside a module-level `asyncio.Semaphore(4)`. `except errors.APIError` → log
`room_translate_failed` at WARNING, return `None`. On success: record usage
(`LlmPurpose.TRANSLATE`), and when `target == "uz"` pass the text through
`guard_uzbek_latin(text, field="translation")` before returning.

**TDD**
1. `::test_translate_returns_the_models_text` (fake client).
2. `::test_an_api_error_returns_none_and_warns` — never raises into the mirror.
3. `::test_uz_output_passes_the_latin_guard` — a Cyrillic answer comes back Latinized.
4. `::test_usage_is_recorded_with_purpose_translate`.
5. `::test_empty_text_short_circuits_without_a_call` (a caption-less file costs nothing).
Commit: `feat(lab-acceptance-queue): T34 the room translator (Gemini Flash behind a narrow port)`.

**DoD:** five tests green; `LlmPurpose.TRANSLATE` exists and NOTHING else changed in the enum.

---

### T35 — The mirror engine (messages · files · albums · replies)

**AMENDED at Execute (A-E3-7) — the mirror handler must not CONSUME the message.** aiogram stops
propagation on the first matching handler, so a mirror that ran first and returned normally would
silently switch off the board's file intake and the dialog's brain entry. It `raise SkipHandler`s
instead, which resumes propagation to the sibling routers. That ordering is also what makes T40
safe: a line is mirrored because it was SAID, not because a later handler chose to act on it.

**AMENDED at Execute (A-E3-8) — the rooms router carries the group filter and the guard.** It runs
FIRST (`PRIORITY` 0), so it cannot inherit the board's access check; without its own, an outsider's
words would be copied into the twin room and only then deleted. The guard is also where the ECHO
protection lives (it drops bot-authored messages before any handler), which is why test 7 pins the
guard's wiring rather than a branch inside the mirror.

**AMENDED at Execute (A-E3-9) — the album test asserts T6's shape, not a caption.**
`post_file_albums` has no caption parameter: the owner's live ruling on queue №9 was «the pack
rides ONE album and the words REPLY to it», which T6 implemented and this reuses verbatim. The test
is `::test_an_album_is_partitioned_and_the_words_anchor_to_it`.

**AMENDED at Execute (A-E3-10) — nine test containers needed `RoomsProvider` + `LlmUsageProvider`.**
`LabProvider.room_mirror` composes `RoomFeed` and `GeminiTranslator`, and dishka validates the WHOLE
graph at container build; `libs/providers/` is never auto-discovered (DI §6). Every test container
that builds the lab graph now lists both, and `apps/lab/features/rooms/handlers.py` imports
`LabRepository` at RUNTIME (a `TYPE_CHECKING` import + `from __future__ import annotations` makes
the annotation a string dishka cannot resolve — nine E2E errors said so).

**Files:** NEW `libs/rooms/mirror.py` · NEW `apps/lab/features/rooms/handlers.py` ·
`apps/lab/features/rooms/__init__.py` (the EXISTING router gains the mirror sub-router, the group
filter and the per-room guard — D-E3-1) · `apps/lab/providers/lab.py` (`room_mirror`) ·
`.claude/skills/dry/cards-libs-rooms.md` · nine test containers · tests.

**Interfaces**
```python
class RoomMirror:
    async def mirror_message(self, *, origin: RoomRef, twin: RoomRef, msg: MirrorMessage) -> None
    async def mirror_edit(self, *, origin: RoomRef, twin: RoomRef, msg: MirrorMessage) -> None
    async def mirror_reaction(self, *, origin: RoomRef, twin: RoomRef, r: MirrorReaction) -> None
```
`MirrorMessage` / `MirrorReaction` are frozen dataclasses of PRIMITIVES — no aiogram types cross
into the service (`handlers.md` §3). The handler translates the aiogram `Message` into them.

**Order:** feed row (origin) → translate → resolve the twin destination (same `place`; a girl topic
maps through `room_send_surfaces`) → post via `GroupSender` using
`compose_relayed_speech(role, name, translated)` / `send_file` / `post_file_albums` with the SAME
`file_id` → feed row (twin, `author_kind='bot_mirror'`, `mirror_of=<origin id>`). Replies:
`reply_parameters` aimed at the twin of the replied-to message (feed lookup); a missing twin drops
the quote and keeps the message.

**Echo:** the guard already drops bot-authored MESSAGES before any handler — pinned by a test here
so a future guard change cannot silently open the loop.

**TDD**
1. `::test_a_uz_line_appears_translated_in_the_ru_room` — the full round trip over the mock
   server; the twin's text and the icon+bold-name shape.
2. `::test_a_file_rides_the_same_file_id` — no re-upload; the kind matches the stored truth.
3. `::test_an_album_is_partitioned_and_captioned_on_the_last_item`.
4. `::test_a_reply_lands_as_a_reply_to_the_twin`.
5. `::test_a_reply_whose_target_was_deleted_keeps_the_message_and_drops_the_quote`.
6. `::test_a_translation_failure_posts_the_original_and_pages` — `room_mirror_untranslated` at
   ERROR, the twin still gets the words.
7. `::test_a_bot_message_never_enters_the_mirror` (echo).
8. `::test_a_girl_topic_line_without_a_twin_surface_is_skipped_loudly` (C14).
9. `::test_both_feed_rows_are_written_before_and_after_the_post`.
Commit: `feat(lab-acceptance-queue): T35 the mirror — every human word reaches both rooms`.

**DoD:** nine tests green; `flow_run_id` present on every emitted event; the pair
`room_mirror_started`/`room_mirror_completed` exists.

---

### T36 — Edits, reactions, and the explicit `allowed_updates` (C4, C9)

**AMENDED at Execute (A-E3-11) — the `setMessageReaction` MOCK ROUTE lands here, not at T39.**
The parity drift-lock greps production `bot.<method>(` calls, so the moment this task's reaction arm
exists the lock is RED and every commit after it would be red until T39. The red-then-green proof
still happened — it is recorded in this task's commit — but the GREEN half has to land in the same
commit, because «a task is DONE only with the full suite green» outranks the order the plan wrote
them in. T39 keeps the rest of its list: the two `UpdateBuilder` entries, the feature tests, the
skill's coverage table and `/mock-sync`.

**AMENDED at Execute (A-E3-12) — the reaction call rides `GroupSender`.** Norms §10: where the
sender has no method for a new API call, the task ADDS it there rather than reaching for the raw
`bot`. `GroupSender.set_message_reaction` is `kind="edit"` — that is what a reaction is to
Telegram's per-chat budget.

**AMENDED at Execute (A-E3-13) — the echo drop is WIDER than C4 asked for.** C4 named the bot's own
reaction; an ANONYMOUS ADMIN's reaction arrives with `user=None` and `actor_chat` set to the chat
itself, which is not a person's act either and has no roster identity to carry. Both are dropped at
the aiogram boundary, where the distinction is visible.

**Files:** `apps/lab/features/rooms/handlers.py` (`edited_message`, `message_reaction`, and the
`_flatten` helper both message arms now share) · `libs/rooms/mirror.py` (`mirror_edit`,
`mirror_reaction`) · `libs/telegram/group_sender.py` (`set_message_reaction`) ·
`main.py` (both `set_webhook` call sites gain `allowed_updates`) · NEW
`tests/test_allowed_updates_drift.py` · NEW `tests/mock_server/methods/reactions.py` +
`tests/mock_server/chat_state.py` + `server.py` (A-E3-11) · tests.

**Rules**
- `set_webhook(..., allowed_updates=sorted(dp.resolve_used_update_types()))` at BOTH call sites
  (`main.py:196` and `:235` — the retry loop must carry the same list or a retry would silently
  narrow the set).
- Edits: append an `edit` feed row (`revises` = the previous row), re-translate,
  `edit_message_text`/`edit_message_caption` on the twin.
- Reactions: `setMessageReaction` with the SAME standard emoji on the twin; a custom/paid emoji the
  bot cannot set is SKIPPED with `room_reaction_unmirrored` INFO; removal mirrors the same way.
  **Echo guard (C4).**

**TDD**
1. `tests/test_allowed_updates_drift.py::test_the_webhook_names_every_update_the_bot_uses` — build
   the production dispatcher, assert the resolved set contains `message`, `edited_message`,
   `callback_query`, `chat_join_request`, `message_reaction`; assert `set_webhook` is called WITH
   `allowed_updates` (spy).
2. `::test_an_edit_is_mirrored_and_the_previous_version_survives`.
3. `::test_a_standard_reaction_is_mirrored`.
4. `::test_a_custom_emoji_reaction_is_skipped_not_crashed`.
5. `::test_removing_a_reaction_is_mirrored`.
6. `::test_the_bots_own_reaction_does_not_loop` (C4).
Commit: `feat(lab-acceptance-queue): T36 edits + reactions mirror; the webhook names its updates`.

**DoD:** six tests green. **Risk:** the `allowed_updates` list REPLACES Telegram's default — the
drift-lock is the only thing standing between a refactor and a dead surface; its failure message
must say so.

---

### T37 — Deletion mirroring (daemon ↔ feed)

**Files:** `tooling/mcp/tg_rooms/daemon/observer.py` (from T17) · `libs/rooms/feed.py`
(`mark_deleted`) · tests.

**Rule:** the daemon stamps `deleted_at` and deletes the TWIN with its own creator rights. The bot
does nothing. A twin that is already gone is success. A delete failure logs
`room_deletion_twin_failed` at ERROR and leaves the mark (deletion is best-effort by design; the
feed still records the truth).

**TDD**
1. `::test_a_human_deletion_marks_the_row_and_deletes_the_twin`.
2. `::test_a_deletion_of_an_unknown_message_is_ignored`.
3. `::test_a_twin_delete_failure_keeps_the_mark_and_pages`.
4. `::test_the_original_row_is_never_erased` (text intact after the mark).
Commit: `feat(lab-acceptance-queue): T37 deletions mirror through the userbot`.

**DoD:** four tests green + T20 probe 3 recorded.

---

### T38 — Bot-authored room texts exist in BOTH rooms (C6)

**AMENDED at Execute (A-E3-14) — the outcome reply takes a COMPOSE CALLABLE, not a rendered
string.** `file_reply` and every notice template is already bilingual, so each room re-renders it
under its own `force_lang`: exact, free, and unlike a translation it cannot drift. `BotText.render`
is therefore the whole code/Claude split, made a CALL-SITE decision — a template returns its own
half, a Claude sentence is handed to the translator, and the mirror never learns which it got.
`_post_outcome_reply`, `post_notice` and `_post_trail_outcome` pass callables now; the poller's
dead-letter line does too.

**AMENDED at Execute (A-E3-15) — the lab is read off the SEND, not threaded through.** The fan-out
needs the lab's rooms, and `intake_file` has only `send_id`. The row is fetched anyway for the
contact id, so `_post_outcome_in_every_room` reads `send.lab_id` itself; one more parameter on four
signatures would have been four more chances to pass the wrong one. A service built WITHOUT a
mirror (every unit test written before this task) still posts its single copy — the operator's own
room must not go quiet for them.

**Files:** `apps/lab/services/lab_intake_service.py` (`_post_outcome_reply`,
`_post_outcome_in_every_room`, `post_notice`, `_post_trail_outcome`) ·
`apps/lab/services/intake_queue_poller.py` · `libs/rooms/mirror.py` (`BotText`, `post_both`,
the shared `_thread_in`) · `apps/lab/providers/intake.py` · `.claude/skills/dry/cards-libs-rooms.md`
· tests.

**Rule:** a bot text a human can read in one room is posted into the twin too. A CODE-composed
string renders its own `_t` half per room (no translation call). A CLAUDE sentence is translated
(C6/C17). The anchor in the twin is the twin of the message the original replies to; when there is
none, the text posts un-anchored rather than not at all. Feed rows: `bot_own` for the origin,
`bot_mirror` for the twin.

**TDD**
1. `::test_a_file_outcome_reply_appears_in_both_rooms_in_each_language`.
2. `::test_a_claude_answer_is_translated_for_the_twin_room`.
3. `::test_the_twin_reply_anchors_to_the_twin_of_the_file`.
4. `::test_a_silent_verdict_stays_silent_in_both_rooms` (the `SILENT_VERDICTS` contract survives).
Commit: `feat(lab-acceptance-queue): T38 the bot's own words reach both rooms too`.

---

### T39 — Mock-server parity for the rooms half (`testing.md` — MANDATORY)

**Files:** NEW `tests/mock_server/methods/reactions.py` · `chat_members.py` (join requests + tags +
invite links); EDIT `tests/mock_server/server.py::_route_method`, `tests/mock_server/updates.py`
(`make_message_reaction_update`, `make_chat_join_request_update`),
`tests/mock_server/chat_state.py` (reaction + member state); NEW
`tests/mock_server/tests/test_reactions.py`, `test_join_requests.py`; EDIT the skill's coverage
table `~/.claude/skills/mock-telegram-server/references/api-coverage.md`; run `/mock-sync`.

**Routes added:** `setMessageReaction` · `approveChatJoinRequest` · `declineChatJoinRequest` ·
`createChatInviteLink` · `setChatMemberTag`. (`sendRichMessage` landed at T9.)

**TDD**
1. `tests/mock_server/tests/test_api_parity_drift.py` — run it FIRST; it must be RED once
   T29/T36 land production calls, and GREEN after this task (that red-then-green IS the proof).
2. `test_reactions.py::test_set_message_reaction_records_the_emoji_on_the_message`.
3. `test_join_requests.py::test_approve_and_decline_are_recorded` +
   `::test_set_chat_member_tag_stores_the_tag`.
4. `::test_create_chat_invite_link_returns_a_link_with_creates_join_request`.
Commit: `test(lab-acceptance-queue): T39 mock-server parity for reactions, join requests and tags`.

**DoD:** `uv run pytest tests/mock_server -q` green AND the parity drift-lock green.

---

### T40 — Narrow the brain entry

**AMENDED at Execute (A-E3-16) — the predicate is `is_direct_address` ALONE, not a second one.**
The plan's «a reply to a bot message OR a direct address» is one condition, because
`is_direct_address` already counts a reply to OUR bot as an address — and it compares against
`msg.bot.id`, which is narrower and more correct than «any bot». Writing a second predicate beside
it would have given the lab and the doctor two definitions of «addressed» that could drift.
Consequence: every line that now enters is urgent, so the debounce only ever applies to the lines
this handler drops before they are queued.

**AMENDED at Execute (A-E3-17) — the handler body moved to a module-level function.** `@inject`
resolves through the container, so the decision could not be exercised without one;
`submit_lab_dialog_line` is now the testable seam and `on_lab_dialog_text` is one line of
delegation (the same shape T35's mirror handler uses). `tests/apps/lab/test_activity_touch_points.py`
follows the body, since the touch is where the body is.

**Files:** `apps/lab/features/dialog/handlers.py` (`submit_lab_dialog_line`) ·
`tests/apps/lab/test_activity_touch_points.py` · `tests/apps/lab/features/dialog/test_lab_dialog.py`
· `tests/apps/lab/e2e/test_lab_dialog_e2e.py` · tests.

**Rule:** a girl-topic human message enters the conductor ONLY when it is a REPLY TO A BOT message
or a direct address (`is_direct_address`). Everything else mirrors without a brain turn. General
lines never enter (unchanged).

**TDD**
1. `::test_a_plain_line_is_mirrored_and_never_reaches_the_conductor` (RED first — today every line
   is submitted; `handlers.py:140`'s unconditional `conductor.submit`).
2. `::test_a_reply_to_a_bot_message_enters_the_conductor`.
3. `::test_a_direct_address_enters_the_conductor_urgently`.
4. `::test_a_reply_to_another_human_does_not_enter`.
Commit: `feat(lab-acceptance-queue): T40 only a reply to the bot (or a direct address) wakes Claude`.

---

### T41 — Claude's two jobs; answers post DIRECTLY

**Session model:** this task rewrites `ai/` lab-operator brain wording that lands verbatim. The
`agent-models.md` brain-wording row asks for Fable; the OWNER overrode it 2026-08-06 — this runs
on **Opus 5** with E3 (see the header's dated override). Test 7 (no hard-coded refusal string or
emoji left in Claude's lane) is therefore load-bearing, not decoration.

**AMENDED at Execute (A-E3-18) — the ✅ press was doing something nobody else was: the SINK write.**
Deleting `_commit_lab_verdict` would have deleted the manager's card badge with it. `FateHookSeams`
gains `answer_posted`, dispatched by the shared hook BEFORE any repo touch (the `mixup_answer`
precedent), and the lab wires it to `sink.lab_message`. «Posted» is the honest moment anyway: the
operator's words already stand in the room, so the manager learning of them cannot wait for a button
nobody presses. `lab_dialog_completed` moved there too — it used to close the pair at the press.

**AMENDED at Execute (A-E3-19) — the confirm screen is declined by a SEAM FLAG, not by deleting the
shared path.** `ObserverSeam.confirm_screen: bool = True`; the lab passes False, the DOCTOR is
byte-identical. `libs/flows/group_confirm.run_turn_with_confirm_lift` STAYS — the doctor drives it,
and a verdict there is a decision somebody signs.

**AMENDED at Execute (A-E3-20) — `libs/flows/observer_proposals.py` crossed the 1000-line cap.**
Norms §9 says extraction, never a suppression: `FateHookSeams`, `NO_SEAMS` and the two `dispatch_*`
guards moved to NEW `libs/flows/fate_seams.py` (968 lines left behind), every importer repointed,
and the module got its own dry card. The card shard was trimmed to stay under the 250-line house cap.

**AMENDED at Execute (A-E3-21) — the second look is capped per FILE, and the refusal is SAID.**
`ToolSignals` gains `read_file_ids`; a second `read_file` on the same file in one turn returns a
sentence to the MODEL («the reading you have is the reading there is — ask the room instead»)
rather than a silent no-op, which would only teach it to try again. A turn carrying two different
documents reads both.

**AMENDED at Execute (A-E3-22) — two drift-locks SHRANK with the brain.** `[[CONFIRM]]` left the
lab-operator brain, so `tests/libs/llm/test_brain_marker_drift.py`'s lab row and
`test_lab_operator_brain_carries_composer_contract` both had to follow — a brain teaching a marker
whose only consumer was deleted is the drift those locks exist to catch, pointed the other way.
Seventeen confirm-press tests were retired with the path they exercised.

**Files:** `apps/lab/features/dialog/runner.py` (drop `run_turn_with_confirm_lift` for the lab) ·
`apps/lab/features/dialog/handlers.py` (the ✅ commit path dies with the confirm) ·
`apps/lab/services/lab_intake_service.py` (the second look: ONE fresh vision call per file,
image-only, no history, no girl name) · the mix-up belt's answer seam
(`FateHookSeams.mixup_answer` → the same `resolve_mixup_answer` contract) re-wired onto the direct
path · the lab-operator brain's refusal-string rules · tests.

**Rules:** answers post directly (no confirm screen). CODE always sets `reply_parameters` (T5's
seam). No hard-coded refusal strings OR emoji in Claude's lane — the code keeps the VERDICT value
for logs/DB/drift-locks and tells Claude the fact. `SelfReportCheck` STAYS on the surface;
`RelayDutyCheck` is unwired here and DELETED at T44 after the consumer sweep.

**TDD**
1. `::test_an_answer_about_a_file_posts_as_a_reply_to_that_file`.
2. `::test_no_confirm_screen_is_ever_posted_on_the_lab_surface`.
3. `::test_a_second_look_runs_once_per_file_and_is_image_only`.
4. `::test_a_second_second_look_is_refused` (the once-per-file rule).
5. `::test_the_mixup_answer_still_resolves_through_the_direct_path` — the lab-dob belt's
   `resolve_mixup_answer` contract is unchanged (its own tests stay green).
6. `::test_self_report_check_is_still_wired`.
7. `::test_no_hardcoded_refusal_string_or_emoji_remains_in_claudes_lane` (source-grep drift-lock
   over the verdict → sentence boundary).
Commit: `feat(lab-acceptance-queue): T41 Claude does exactly two things, and answers land directly`.

**DoD:** seven tests green; the lab-dob mix-up suite still green.

---

### T42 — Relay teardown, step C (UNWIRE — queue §13)

**Files:** `apps/lab/features/dialog/*` · `apps/lab/providers/dialog.py` ·
`apps/lab/services/board_service.py` (delivered-refs relay reads) ·
`apps/potential/features/potential_pipeline/handlers/track_b/thread.py` (the performer=lab arm) ·
the unread counters' lab contribution (`services/track_state/conversation_state.py`,
`models/list_page.py`, `render/list_view.py`, `render/sub_track_b_menu.py`,
`render/main_card.py`) · tests.

**AMENDED at Execute (A-E3-23) — T41 broke the seatbelt's premise, and T42 is what closes it.**
`SelfReportCheck.relay_by_confirm` discharged `travels_out` by reading `[[CONFIRM]]` — the marker
T41 removed from the brain. Left alone it would have blocked EVERY correct reply. Renamed
`relay_by_reply`, and the check became «anything that is not a silent pass carries the words out»,
which is what «the reply IS the outgoing message» means. A new `_is_silent_pass` reads BOTH shapes
of silence (an explicit `[[SILENT:]]` line, and an empty body once markers are stripped).

**AMENDED at Execute (A-E3-24) — the unread badge is unwired at the FOLD, not at the renders.**
`unseen_lab_msgs=0` in `fold_card_states`: the field, the renders that read it and the whole
per-performer conversation fold all stay, so this is genuinely step C. The read WATERMARK still
writes — the doctor lane and the history both rely on it being per-performer.

**Rule:** UNWIRE the lab's use; DELETE NOTHING here (queue §13's fix shape). The DOCTOR arms stay.

**TDD**
1. `::test_the_lab_no_longer_writes_a_thread_message`.
2. `::test_the_doctor_thread_arm_is_untouched`.
3. `::test_the_lab_unread_badge_stops_counting_and_the_doctor_badge_does_not`.
4. `::test_the_manager_card_keeps_send_reschedule_close_and_program` (C16).
Commit: `refactor(lab-acceptance-queue): T42 unwire the lab from the relay (step C)`.

---

### T43 — Sweep removal (queue §9a ii)

**Files:** DELETE `apps/lab/services/topic_sweep_source.py`; `scheduled_jobs.py`
(`_run_lab_topic_sweep_once`, `_close_lab_channel`, the job registration) · `main.py`
(`_post_startup_catchup`'s lab pass) · `apps/lab/providers/lab.py` (`overdue_source`) ·
`apps/lab/repositories/lab_repo.py` (`overdue_topics`, `mark_topic_swept` if orphaned) · tests
(delete the sweep tests, keep `TopicService.sweep`'s own — the doctor still uses it).

**TDD**
1. `::test_no_lab_sweep_job_is_registered` — `all_jobs()` has no `lab-topic-sweep`.
2. `::test_topic_service_sweep_still_serves_the_doctor`.
3. `grep -rn "LabOverdueTopicSource\|_run_lab_topic_sweep_once\|CLOSED_QUIET_HOURS\|CLOSED_CEILING_HOURS" apps/ libs/ tests/ --include=*.py` → empty.
Commit: `refactor(lab-acceptance-queue): T43 topics accumulate — the lab sweep is gone`.

---

### T44 — Consumer sweep + step B deletions (queue §13, order C→B)

**Steps**
1. Re-run the sweep command for EVERY symbol on §13's B list:
   `grep -rn "<symbol>" apps/ libs/ --include="*.py" | grep -v test`.
2. Delete ONLY what shows ZERO consumers: `RelayDutyCheck` + `_relay_duty_violation`
   (`libs/llm/hooks/claim_guard.py` — its sibling arms STAY),
   `TopicGroupTemplates.no_writing_here` / `flood_wait` (already gone at T27),
   `BoardTemplates.cancelled_by_manager` (queue §13 (A) — dead TODAY; delete once a fresh grep
   confirms), `BoardTemplates.list_show`/`list_hide` + `board_expanded` IF T13 has not already
   removed them (the T0 reconcile says which).
3. `uv run pytest tests/` full green after each deletion.

**TDD:** each symbol's deletion is proven by its own grep (pasted in the commit body) plus the full
suite. Add `tests/apps/lab/test_relay_is_gone.py::test_no_module_constructs_a_relay_duty_check` as
the permanent lock.
Commit: `refactor(lab-acceptance-queue): T44 delete what the sweep proves dead (step B)`.

**DoD:** `grep -rn "RelayDutyCheck\|cancelled_by_manager" apps/ libs/ --include=*.py` empty;
`libs/llm/hooks/claim_guard.py` still exports `SelfReportCheck` + the claim arms.

---

### T45 — Knowledge-sync (MANDATORY — the phase changes feature behaviour)

Each step NAMES its template — a bare «sync the docs» is a placeholder (proven fix-3 `3bce22c0`).
Read each template IN FULL and run its self-review gate.

| File | Template (from `harden-skill`) | What lands |
|---|---|---|
| `docs/system/apps/lab/general-board.md` | `spec-template.md` | two rooms, per-room language, the access matrix, twin cards, reschedule reuse, the sweep's removal, **the rich card + the dead `[📋]` toggle** |
| `docs/system/apps/lab/intake.md` | `spec-template.md` | the narrowed brain path, Claude's two jobs, bot texts in both rooms, **the code-owned reply anchor + one turn per unclear file** |
| `docs/system/apps/potential/` (the identity + card specs) | `spec-template.md` | **the rich confrontation and its button answers, the ladder's death and the 10-cap, the three deleted card lines (№2/№4/№6's F2-33 paragraph)** |
| NEW `docs/system/libs/rooms.md` | `spec-template.md` | the rooms registry, the feed, the mirror, the translator port |
| NEW `docs/system/tooling/tg-rooms-mcp.md` | `spec-template.md` | the daemon, the MCP tools, profiles, the prod guardrails, the runbook (unit start, local-scope registration) |
| `docs/system/apps/lab/logging-events.md` | `spec-template.md` | every new event name (a rooms section + the fix half's new events) |
| `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md` | `user-template.md` | what a lab worker / manager / doctor SEES |
| `.claude/skills/dry/` (`cards-lab.md`, `cards-libs.md` + a NEW `cards-libs-rooms.md` if a shard passes 250 lines) | the `dry` skill's card format | one card per NEW component (§3's «BUILT NEW» list) + the three card UPDATES §3 names, if T4/T5/T7 did not already ship them |

**A-E3-25 (T45, executed).** The retired-behaviour sweep found TWO files the table does not
list, and both are now synced: `docs/system/libs/flows/topic-turns.md` (its F2-53 §4 paragraph
said «BOTH group runners» wrap the turn in `run_turn_with_confirm_lift` — the lab stopped at
T41) and `docs/system/apps/lab/logging-events.md`'s inherited topic-engine table (the two
`topic_sweep_*` rows became unreachable on this surface at T43). The manager skill also lost two
strings its table listed that the tree no longer reaches — `use_buttons` (the lab's General is
open since T27, so the hint has no branch left) and «🔴 Девушка ещё не пришла» (gone with the
pre-arrival file refusal, lab-one §4.5) — and gained the two it does reach,
`only_operator_presses` and `topic_opened`.

**A-E3-26 (T46, executed).** Two of the six steps found work the plan did not anticipate.
`/lint`'s format half named twelve of this phase's files (the tree carries 43 unformatted files
in total; only this phase's twelve were touched), and regenerating after it was required because
the line shifts staled the dry symbol shards. Step 6's «update the cards' verified stamps» turned
out to mean sixteen cards carrying the literal `HEAD` — a moving target that can never read as
stale — plus five whose components this phase changed; re-reading those five produced three
CORRECTIONS, not just stamps (the claim_guard card denied the lab wires a self-check, the
group_sender card was missing `set_message_reaction`, the observer_proposals card still claimed
`FateHookSeams`).

Commit: `docs(lab-acceptance-queue): T45 sync the specs, the user skill and the dry cards`.

---

### T46 — Green gate

1. `uv run pytest tests/` — FULL suite (the one canonical command).
2. `uv run mypy apps libs main.py` — ZERO errors.
3. `/lint` on every changed file.
4. `uv run pytest tests/tooling/dry -q` — size ratchets + card freshness.
5. `uv run pytest tests/test_rule_guards_drift.py -q` — the flow-event pairing, the
   `container.get` pins and the `tests/` mypy ceiling (27).
6. Re-run the reuse probe and update the cards' `verified <sha>` stamps.

**DoD:** every command's output pasted into the hand-off (evidence-or-it-didn't-happen).

---

## 8. Spec-coverage map (design §3 row № → task)

| № | Change | Task(s) |
|---|---|---|
| 1 | №2: the ⚠️ pending-identity banner stops rendering | T1 |
| 2 | №4: the anketa-age warning line dies, the flag stays | T2 |
| 3 | №6: the reschedule reason always shows | T3 |
| 4 | №1: kind-safe brain photo send + the drift-lock | T4 |
| 5 | №9: code-owned reply anchors + the delivery album | T5, T6 |
| 6 | №7/№7a: the both-copies repaint seam + sweep + lock | T7, T8 |
| 7 | aiogram 3.30 bump + `/mock-sync` + the rich-edit probe | T9, T10 |
| 8 | №3+№5: the rich confrontation, the ladder's death, cap 10 | T11, T12 |
| 9 | №10: the rich checklist card | T13 |
| 10 | Rooms registry (`rooms` table + `LabConfig.rooms`) | T21, T24 |
| 11 | Message feed (`room_messages`) | T22 |
| 12 | Send surfaces ×N (`room_send_surfaces`) | T23 |
| 13 | Roster union resolver | T25 |
| 14 | Access §12: role gate, General opens, per-room language | T26, T27, T28 |
| 15 | Join requests + member tags | T29 |
| 16 | Permissions §16 + drift-locks | T15 |
| 17 | Userbot daemon | T16, T17 |
| 18 | `tg_rooms` MCP | T18 |
| 19 | Deployment units + the LIVE-FIRE checklist | T19, T20 |
| 20 | Cards in EVERY room + repaint-ALL + twins + reschedule | T30, T31, T32, T33 |
| 21 | `RoomTranslator` + `GeminiTranslator` | T34 |
| 22 | Mirror engine (messages · deletions · bot texts) | T35, T37, T38 |
| 23 | `allowed_updates` + mock parity | T36, T39 |
| 24 | Narrowed brain + Claude's two jobs | T40, T41 |
| 25 | Teardown C→B + sweep removal + knowledge-sync | T42, T43, T44, T45 |
| — | Reconcile with the live tree (C15) | T0 |
| — | The old-client organizational gate (design §2.2 (1)) | T14 |
| — | Green gate | T46 |

**No orphan requirement, no orphan task** — every design change has at least one task, and every
task T0–T46 appears in at least one row. Two tasks serve two rows each (T5 = the anchor for row 5
AND the per-file turn; T45 = the knowledge-sync for rows 1–25) — deliberate, not duplicates.

---

## 9. RED-fixture evidence (probed against the LIVE code this session)

The §6 gate requires a fixture claimed to fail against EXISTING behaviour to be PROVEN red.
«New module → ImportError» cases are exempt (trivially red): **T12** (`identity_confrontation.py`),
**T13** (`rich_card.py`), **T15**, **T16**, **T17**, **T18**, **T21**, **T22**, **T23**, **T25**,
**T34**. The rest were probed:

| Task | Claim | Probe | Result |
|---|---|---|---|
| T1 | the pending-identity banner renders today | `grep -n "build_pending_identity_part" apps/potential/.../render/main_card.py render/sub_track_b_menu.py` | `main_card.py:96,102` + `sub_track_b_menu.py:28,99` → **renders**, the no-banner test starts RED |
| T2 | the anketa-age warning line renders today | `main_card.py:73-78` carries `if blk.soft_age_warning … MainCardTemplates.line_anketa_age_unconfirmed(blk.age)` | RED |
| T3 | an unimportant analyses reason is hidden today | `track_b_analyses_line.py:51-52` — `full_ru=state.full_ru if state.reason_important else ""` | RED |
| T4 | the brain photo path is raw today | `grep -c "deps.bot.send_photo" libs/flows/brain_reply_send.py` | **1** (`:175`) → RED |
| T5 | there is no code-owned anchor today | `uv run python -c "from libs.flows.group_confirm import reply_marker_params; print(reply_marker_params(None, frozenset({777}), {}))"` | prints **`None`** → the default-anchor test starts RED |
| T5 | a line cannot claim its own batch today | `grep -c "own_batch" libs/flows/topic_turns.py` | **0** → RED |
| T6 | the lab delivery posts one-by-one, no album | `grep -c "send_media_group\|post_file_albums" apps/lab/services/board_service.py` | **0** → RED |
| T7 | four send-service tails repaint the board only | `grep -c "_edit_board_card" apps/lab/services/send_service.py` | **5** (1 def + 4 calls at `:258`, `:283`, `:458`, `:528`) → RED |
| T9 | 3.29.1 cannot express the accepted layouts | `uv run python -c "from aiogram import types; print(list(types.InputRichMessage.model_fields))"` | `['html','markdown','is_rtl','skip_entity_detection']` — **no `blocks`**, and no `InputRichBlock*` class exists → the bump is REQUIRED, and T12/T13's first test is trivially red until it lands |
| T11 | the ladder suppresses phone-only candidates | `grep -c 'passport_no" in c.matched_on' apps/potential/services/identity_search.py` | **1** (`:186`) → RED |
| T13 | `board_expanded` is live | `grep -rn "board_expanded" apps/ libs/ --include=*.py \| wc -l` | **9** production hits → RED |
| T26 | the arrival pair has no operator gate | `grep -c "is_operator" apps/lab/features/board/handlers.py` | **0** → RED |
| T27 | General is cards-only for everyone | `topic_group_guard.py:139-142` deletes every human message in the board topic | RED |
| T28 | the lab hard-forces UZ everywhere | `grep -rn "force_uz()" apps/ libs/ --include=*.py \| wc -l` | **31** → RED (and the count is measured, not recalled) |
| T30 | the Mavzu button has a blue create-on-press branch | `apps/lab/features/board/render.py:175-180` → `topic_jump_button(..., callback_data=…)` | RED |
| T33 | 📅 is a live glyph | `ClosedGlyph.RESCHEDULED = "📅"` (`render.py:67`) | RED |
| T36 | `set_webhook` names no update types | `grep -c "allowed_updates" main.py` | **0** → RED |
| T39 | the mock cannot serve reactions | `grep -c "setMessageReaction" tests/mock_server/server.py` | **0** → the parity lock goes RED the moment T29/T36 land their production calls |
| T40 | every girl-topic line reaches the conductor | `apps/lab/features/dialog/handlers.py:140` — `await conductor.submit(...)` is unconditional after the send lookup | RED |

---

## 10. PATH-PIN (every path this plan cites)

**Exists today (verified `ls`/`grep` this session):**
`apps/lab/**` (`config.py` · `providers/lab.py` · `repositories/{lab_repo,lab_partners_repo}.py` ·
`features/board/{__init__,handlers,render,card_ops,card_dates,filters,templates,intake_render,intake_batch,panels,callbacks}.py`
· `features/dialog/{__init__,handlers,runner}.py` ·
`services/{send_service,board_service,lab_intake_service,topic_sweep_source,lab_send_watchman,slot_matcher,send_locks}.py`
· `models/{send,snapshot,enums}.py`) ·
`apps/potential/**` (`services/{identity_search,card_service,advisor_context,program_age_block}.py` ·
`services/track_state/fold.py` · `models/{card_data,pending_identity,identity,enums}.py` ·
`features/potential_pipeline/render/{main_card,sub_track_b_menu,track_b_analyses_line,track_line}.py`
· `features/potential_pipeline/templates/{main_card,analysis_templates}.py` ·
`mcp_producer_tools.py` · `providers/producer.py`) ·
`libs/telegram/{group_sender,file_send,media_albums,speech,board_card,transient_retry,download,dm_files,markdown_html,colored_button,llm_message}.py`
· `libs/flows/{brain_dialog,brain_reply_send,brain_markers,group_confirm,topic_turns,delivered_refs,observer_proposals,press_toast,date_picker,text_input_llm}.py`
· `libs/topics/topic_service.py` · `libs/middleware/feature/topic_group_guard.py` ·
`libs/templates/topic_group.py` · `libs/llm/gemini/{client,config,cost}.py` ·
`libs/llm/hooks/claim_guard.py` · `libs/vision/{classifier,gemini_reader,prompt,prefetch}.py` ·
`libs/core/{uzbek_latin,i18n,timezone,config,date_format,phone}.py` · `libs/models/enums.py` ·
`libs/providers/__init__.py` · `libs/files/pdf_preview.py` · `main.py` · `scheduled_jobs.py` ·
`db/migrate.py` · `db/migrations/call_bot/` (26 files, max `026`) · `db/migrations/lab/`
(11 files, max `011`) · `db/migrations/conduit/` (11 files, max `011`) ·
`tests/mock_server/{server,updates,client,chat_state,validators}.py` ·
`tests/mock_server/tests/test_api_parity_drift.py` · `tests/libs/test_migrate_fresh_db.py` ·
`tests/test_rule_guards_drift.py` · `tests/libs/telegram/test_file_send_guard.py` ·
`tests/apps/lab/test_no_direct_group_io.py` ·
`tests/apps/lab/features/board/test_card_parse_mode_boundary.py` ·
`tests/apps/potential/drift_locks/test_one_boundary.py` ·
`tests/tooling/dry/test_size_ratchets.py` · `tests/test_skill_size_drift.py` ·
`ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` · `deployment/prod/compose.yaml` ·
`deployment/dev/` · `tooling/selfheal/systemd/` (the unit precedent) · `tooling/{dry,selfheal}/` ·
`/root/.tg_rooms/dev/tg_rooms_dev.session` (chmod 600, outside the repo).

**CREATED by this plan (each marked NEW at its task):**
`apps/lab/features/board/card_sync.py` (T7) · `apps/lab/features/board/rich_card.py` (T13) ·
`apps/potential/features/potential_pipeline/render/identity_confrontation.py` (T12) ·
`apps/potential/features/potential_pipeline/handlers/identity_answer.py` (T12) ·
`libs/telegram/room_permissions.py` (T15) · `libs/rooms/` (T21–T25, T34, T35) ·
`libs/providers/rooms.py` (T24/T34) · `apps/lab/features/rooms/` (T29, T35) ·
`apps/lab/repositories/lab_rooms_repo.py` (T23) · `tooling/mcp/` and `tooling/mcp/tg_rooms/**`
(T17, T18, T19) · `db/migrations/call_bot/027_rooms.sql` (T21) ·
`db/migrations/conduit/012_room_messages.sql` (T22) ·
`db/migrations/lab/012_room_send_surfaces.sql` (T23) · `tests/libs/rooms/` ·
`tests/tooling/mcp/tg_rooms/` · `tests/deployment/test_tg_rooms_units.py` ·
`tests/mock_server/methods/{rich_messages,reactions,chat_members}.py` ·
`tests/apps/lab/test_card_edit_seam_drift.py` (T8) · `tests/test_allowed_updates_drift.py` (T36) ·
`tests/apps/lab/test_relay_is_gone.py` (T44) · `docs/system/libs/rooms.md` ·
`docs/system/tooling/tg-rooms-mcp.md` (T45).

**DELETED by this plan:** `apps/potential/models/pending_identity.py` (T1) ·
`apps/lab/services/topic_sweep_source.py` (T43).

---

## Self-verify (gate — Plan)

- [x] **CONSISTENCY: PASS** — every design decision has a task: §2.2 (1) no code fallback → T14;
  §2.2 (2) the probe gates №10 → T10→T13; §2.2 (3) no shared rich builder → two feature-local
  modules (T12 `render/identity_confrontation.py`, T13 `features/board/rich_card.py`), never one;
  §2.2 (4) №9's three seams → T5 (a)(b)(c) + T6 (d); §2.2 (5) the flag stays → T2's third test;
  §2.2 (6) the fold thread dies IF the re-grep confirms → C23 ran it, T1 deletes; §2.2 (7) fix
  order → the §6 graph (T4→T12, T7→T13, T9 opens phase 4); §2.3 (1) Gemini translation → T34;
  §2.3 (2) rooms TABLE + FK → T21/T22; §2.3 (3) roster not pinned to a room → T25/T29; §2.3 (4)
  the userbot deletes the twin → T17/T37; §2.3 (5) per-environment daemon → T17/T19; §2.3 (6) one
  phase staged → the §6 graph; §2.3 (7) the three namespaces → T21/T22/T23; §2.3 (8) member tags →
  T29; §2.3 (9) the dev pair override → T19/T20. Terminology matches the design and the live code
  (`RoomRef`, `place`, `room_send_surfaces`, `SpeakerRole`, `card_ops`, `GroupSender`,
  `CardSyncDeps`).
- [x] **COMPLETENESS: PASS** — §8 maps all 25 design rows plus the reconcile, the client-update
  gate and the green gate; §5's clarify log closes **30** ambiguities and ends with NOTHING open.
  C19 and C21 were put to the owner in chat the same day and he RULED on both: C19 gained its (b)
  half from his own words («она не может пропустить этот ход») and C21 was approved verbatim
  («да все верно!»). Nothing is left pending his veto.
- [x] **GRANULARITY: PASS** — 47 tasks, each independently testable and reviewer-rejectable; the
  largest (T12) is one builder + one handler + one tool + a brain delta with 13 named cases; no
  placeholder text («TBD» / «handle errors» / «etc.») appears anywhere in the file.
- [x] **DEPENDENCY: PASS** — the topological order is stated in §6 with T0 blocking everything,
  T4/T5/T9/T11 before T12, T7/T9/T10 before T13, the LIVE GATE between T14 and T15,
  T21→T22→T23→T24 before every consumer, T34→T35 before T36/T38, and the queue's C→B teardown
  order (T42/T43 before T44). The only container-resolving task (T24) is explicitly not `[P]`
  against the migrations that create the tables its provider reads (DI §6, repair 89).
- [x] **TESTABILITY: PASS** — every task names its test file, its test names and the run-command
  norm (`uv run pytest <path> -q`, then the full suite); each DoD states an observable outcome
  with concrete values (0 greps, 4 edits, 2 rooms, 13 cases, 59 migrations, 16 fields).
- [x] **CONTINUITY-WIRING: PASS** — the continuity/concurrency predicates are wired against the
  REAL substrate, not mocks: the twin map on real Postgres (T22, `testing.md` §11), the mirror
  round-trip over the real mock Telegram server (T35), the daemon's socket protocol against a real
  `asyncio` unix socket on `tmp_path` (T17), the conductor's `own_batch` cut against the REAL
  Redis-backed queue via `fakeredis` (T5, the shipped conductor-test substrate), and the
  both-copies repaint against the real `card_ops` + mock server (T7). Only the outermost transports
  (Telegram HTTP, MTProto, Gemini HTTP) are stubbed.
- [x] **FRESH-EXECUTOR: PASS** — §0.3 names what to read first, §4 fixes the norms, every task
  names exact paths, interfaces with signatures, ordered TDD steps and a DoD; T0 tells the executor
  how to re-ground the plan on a moved tree instead of guessing, and the two gates (LIVE GATE, T10)
  are stated where they bite.
- [x] **SAFETY: PASS** — the per-task rollback norm is in §6 (one commit per task, `git revert`),
  with the migration exception called out (`database.md` §18 — never edit an applied migration; fix
  forward). Irreversible / owner-gated actions are flagged as human checkpoints: T10's live probe,
  T14's device acceptance, T20's live-fire rows (the PROD half BLOCKED on the owner's number/pair,
  raised 🔴 at Execute start), and no deploy/push happens in this phase.
- [N/A] **RELOCATIONS: N/A for source moves; the ONE move is covered.** No file is renamed. T7
  MOVES `_sync_card`/`_recreate_card` out of `lab_intake_service.py` into a NEW module — a move
  WITHIN the repo with no path anyone else cites; its BLAST-GREP step enumerates every caller
  (`grep -rn "_sync_card\|_edit_board_card\|_recreate_card" apps/ tests/`). Two files are DELETED
  (`pending_identity.py` T1, `topic_sweep_source.py` T43) and each task carries the repo-wide grep
  for their consumers plus the tests to delete.
- [x] **OBSERVABILITY: PASS** — §4 norm 3 binds every new flow to `flow_run_id` +
  `*_started`/`*_completed`; the named events are `room_mirror_*`, `room_translate_failed`,
  `room_reaction_unmirrored`, `room_reaction_echo_dropped`, `room_deletion_mirrored`,
  `room_deletion_twin_failed`, `room_join_request_started`/`_approved`/`_declined`,
  `room_daemon_heartbeat`/`_silent`, `tg_rooms_prod_call`, `room_mirror_no_twin_surface`, plus the
  fix half's `lab_card_sync_failed` (kept), `file_send_photo_look_degraded` (kept) and
  `identity_search_completed` (kept, now with the 10-cap). T45 lands them in
  `docs/system/apps/lab/logging-events.md`; the park-wide pairing guard and the lab enumeration
  both apply.
- [x] **ERROR-SURFACING: PASS** — every prod-reachable error path pages the Telegram error topic:
  the mirror's translate/post failures (ERROR), the twin-delete failure (ERROR), the per-copy card
  loss (`lab_card_copy_lost`, kept through T7's lift), the confrontation's link/refute failures
  (T12 catches asyncpg narrowly, replies to the manager and logs), and — the one this gate caught
  — the DAEMON, which runs OUTSIDE the bot process and therefore attaches
  `setup_telegram_error_handler` itself (T17). Human-facing refusals keep bilingual strings with
  UZ-branch tests (T26–T29). T4's DM degrade is a WARNING, not silence: the manager sees the
  document instead of «Не получилось обработать».
- [x] **GROUND-TRUTH: PASS** — §2's ledger is filled for aiogram 3.29.1 (field sets read off the
  INSTALLED package), aiogram 3.30.0 (**probed in a throwaway venv** — every rich-block field name,
  the `is_open` collapse flag, the checkbox fields, the `EditMessageText.rich_message` edit path,
  the `SendRichMessage` signature), the Bot API `setWebhook` contract (fetched live), PyPI for both
  aiogram and PyroTGFork (fetched live today, incl. the three yanked releases), google-genai
  (proven against the in-repo consumer), Postgres/migrations (counted in-repo: order, per-namespace
  maxima, the 56→59 arithmetic) and the mock server (read from source). Four facts carry the
  explicit «unverifiable-at-Plan» flag with the probe that settles each (§2 row 4 (a)–(d)). Internal
  facts carry file:line (`main.py:413` before `:425`, `handlers.py:140`, `topic_group_guard.py:88`
  and `:139-142`, `render.py:67` and `:175-180`, `identity_search.py:25,186`,
  `brain_reply_send.py:175`, `main_card.py:74-76,96,102`, `track_b_analyses_line.py:51-52`,
  `send_service.py:258,283,458,528,559`, `lab_intake_service.py:2018,2052`,
  `test_migrate_fresh_db.py:77`, `test_file_send_guard.py:35-39`, `db/migrate.py:21-30`).
- [x] **CROSS-REFS: PASS** — after the final numbering, every `T<n>` in this file resolves to a
  `### T…` heading (T0–T46, 47 headings, no gap and no duplicate); every `C1`–`C30` reference
  resolves to a row in §5; every «queue §N» and «design §N» points at a real section of those two
  files. The renumbering from the cancelled plan (its T1–T32 → T15–T46) was applied to the §6
  graph, §8's map, §9's table and every in-task cross-reference in one pass, and re-checked after.
- [x] **RED-FIXTURES: PASS** — §9 proves each non-trivial fixture red against the LIVE code, with
  the probe command and its output (1 raw `send_photo` · 0 `own_batch` · `reply_marker_params(None,
  …)` returning `None` · 0 albums in `board_service` · 5 `_edit_board_card` hits · 1 ladder block ·
  9 `board_expanded` hits · 0 `is_operator` · 31 `force_uz()` · 0 `allowed_updates` · 0
  `setMessageReaction` · the unconditional `conductor.submit` at `handlers.py:140` · the live 📅
  glyph · the blue Mavzu branch · General's delete-everything branch · `InputRichMessage` without
  `blocks`). Eleven new-module ImportError cases are listed as exempt.
- [x] **PATH-PIN: PASS** — §10 lists every cited path as verified-existing (`ls`/`grep` this
  session), «created by Task N», or «deleted by Task N», including the three migration files in
  their FK-correct namespaces and the dev session file outside the repo.
- [x] **BLAST-GREP: PASS** — (a) the invalidated counts are named and owned: fresh-DB
  `test_migrate_fresh_db.py:77` `applied == 56` → 59 (T23); the `test_card_edit_seam_drift`
  allowlist size (T8, shrunk at T13, re-asserted at T31); `test_file_send_guard`'s seven allowlist
  entries → six (T4). (b) The two cross-namespace FKs carry their apply-order proof (§2 row 6's
  table + T23's fresh-DB run). (c) No ban-list is both mandated and forbidden — the single-copy
  allowlist (T8) is shrink-only and starts at its measured size; T4 REMOVES a `file_send` allowlist
  entry rather than adding one. (d) Ratchets: no task adds a `# noqa` of a ratcheted family (T7's
  lift SHRINKS `lab_intake_service.py`; `card_ops.py` already carries `# noqa: PLR0913` on two
  pre-existing signatures and T13 does not add a parameter — it REMOVES `expanded`);
  `test_no_container_get_in_business_code` is untouched (the new mirror handler injects via
  `FromDishka`). (e) Boundary guards for every touched package are enumerated in §6 and each is
  assigned to the task that touches its package. DI construction sites: T24 names
  `get_libs_providers()` (MANUAL list, DI §6) and the container test fixtures as grep targets.
- [x] **REUSE-CATALOG: PASS** — §3 names every `cards-*.md` shard read (all eleven + SKILL.md), the
  symbol-shard greps, the RE-RUN reuse probe with its command and its result, the eighteen reused
  components with their cards, the ten genuinely-new ones (each owed a card at T45), and — new in
  this plan — the THREE card UPDATES owed in the same commit as their component change (the
  `brain_reply_send` «NOT for» reversal at T4, the `card_ops` example at T7, the `topic_turns`
  extension point at T5). Nearest neighbours: `libs/models/enums.py` role/surface enums and
  `libs/core/config.py` — neither builds a rich message, repaints two copies, stores rooms or
  drives a userbot, so they are composed, not extended. The 22 repo-wide duplicate families are
  pre-existing potential-pipeline boilerplate; none overlaps this plan, so no preparatory
  extraction task is owed.

---

## T0 reconcile — run 2026-08-06 (session E1)

**Base:** `ca56b476b` on `worktree-lab-two-rooms-design`. `git log --oneline -30 -- apps/lab
apps/potential libs/telegram libs/flows` shows the newest touch is `0daa2ba04` (lab-dob post-work
reviewer harvest) — the same tip the Plan session measured against. **Nothing moved since Plan.**

**Suite on the base:** `uv run pytest tests/` → **9261 passed, 7 skipped, 1 xfailed, 0 failed**
in 36.03 s — byte-identical to the count the hand-off recorded.

**Symbol re-grep (`apps/` + `libs/`, `--include=*.py`) — every §9 RED fixture re-measured:**

| Symbol / claim | Plan says | Measured now | Verdict |
|---|---|---|---|
| `build_pending_identity_part` | renders at `main_card.py:96,102` + `sub_track_b_menu.py:28,99` | identical | match |
| `soft_age_warning` render branch | `main_card.py:73-78` | `main_card.py:74-76` (`:76` is the template call) | match (same branch) |
| `reason_important` ternaries | `track_b_analyses_line.py:51-52` | identical | match |
| `deps.bot.send_photo` in `brain_reply_send.py` | 1 | **1** | match |
| `own_batch` in `topic_turns.py` | 0 | **0** | match |
| albums in `board_service.py` | 0 | **0** | match |
| `_edit_board_card` | 5 (1 def `:532` + calls `:258,283,458,528`) | **5, same lines** | match |
| `_sync_card` | def `:2018`, calls `:1135,1226,1324,1723` | identical | match |
| `board_expanded` production hits | 9 | **9, same lines** | match |
| `_LIMIT` / ladder in `identity_search.py` | `:25` = 20, ladder `:186` | identical | match |
| aiogram | 3.29.1 / API 10.1 | **3.29.1 10.1** | match |
| `force_uz()` calls | 31 | **31** | match |
| `no_writing_here` | 2 | **2** | match |
| `flood_wait` | 4 | **4** | match |
| `test_file_send_guard` allowlist entry for `brain_reply_send.py` | `:35-39` | `:35` | match |

**ONE divergence, and it belongs to T1.** T1's DoD demands
`grep -rn "pending_identity\|PendingIdentity" apps/ libs/ --include=*.py` → EMPTY, but besides the
code thread C23 enumerated there is a PROSE hit the plan never named:
`apps/potential/models/identity.py:3`, a module docstring that lists `PendingIdentity` among the
flows the identity types describe. It is documentation of a type T1 deletes, so T1 rewrites that
docstring in the same commit — the `dev-execute` §6 retired-behaviour sweep would demand it
anyway. No other task is affected.

**Already done: none.** No step this plan calls for has landed since Plan.


---

## T0 reconcile — run 2026-08-06 (session E2, head of T15)

**Base:** `1b7d9d92e` on `worktree-lab-two-rooms-design` (E1's fifteen commits landed on top of
`ca56b476b`). `git log --oneline -20 -- apps/lab apps/potential libs/telegram libs/flows` shows
`006af93fc` (T13) as the newest touch — E1's own tip. Nothing FOREIGN moved.

**Suite on the base:** `uv run pytest tests/` → **9345 passed, 7 skipped, 1 xfailed, 0 failed**
in 34.89 s — identical to the count E1's hand-off recorded.

**LIVE GATE — NOT recorded as accepted.** The owner opened this session with «execute the plan E2
part», which is his word to start; the gate's three waiting items (collapse-after-EDIT on
message 608, the client-update announcement, the per-device look at 2328/2329) are still open and
stay open. Recorded here so the fact is not lost: E2 proceeds on his instruction, not on a passed
gate.

**Symbol re-grep (`apps/` + `libs/`, `--include=*.py`) — every E2 count re-measured:**

| Symbol / claim | Plan says | Measured now | Verdict |
|---|---|---|---|
| `force_uz()` calls | 31 | **28** | **DIVERGENCE — D-E2-1** |
| `board_expanded` production hits | 9 (T13 removes them) | **0** | already done by T13 |
| `_edit_board_card` | retired at T7 | **2, both PROSE** (`card_sync.py:6`, `send_service.py:549` — comments naming what they REPLACED) | already done by T7 |
| `TopicGroupGuard(` construction sites | 4 | **4** (lab board `:70` · lab dialog `:53` · doctor board `:43` · doctor dialog `:55`) | match |
| `no_writing_here` | 2 | **6** (1 guard call + 1 template def + 4 tests) | **DIVERGENCE — D-E2-5** |
| `flood_wait` | 4 | **7** (lab handler 1 + **doctor handler 2** + template def 1 + tests 3) | **DIVERGENCE — D-E2-5** |
| `.group_id` readers (`apps/lab` + `libs/lab_link` + `tests/apps/lab`) | 50 | **53** | **DIVERGENCE — D-E2-4** |
| `LabConfig(` construction sites | 21 | **22** | **DIVERGENCE — D-E2-4** |
| `is_operator` in `features/board/handlers.py` | 0 | **0** (the only lab hits are `board/__init__.py:120` and `dialog/handlers.py:310`) | match — T26's gate is genuinely absent |
| `allowed_updates` in `main.py` | 0 | **0** | match (T36, E3) |
| free migration numbers | `call_bot/027` · `lab/012` · `conduit/012` | highest are `026` / `011` / `011` | match |
| fresh-DB migration count | 56 → 59 | **56** = 25 call_bot + 6 potential + 11 lab + 11 conduit + 3 doctor (counted by file) | match |
| `libs/rooms/` · `tooling/mcp/` · `libs/telegram/room_permissions.py` | NEW | absent | match |
| `pyrotgfork` in `pyproject.toml` | NEW pin | absent | match |

**FIVE divergences, each named to its task.**

- **D-E2-1 (T28) — `force_uz()` is 28, not 31, and the distribution moved.** E1 changed the
  denominator: T13 deleted `intake_render.card_caption` (2 → 1 there) and `card_ops.py`'s pin went
  with it, while T7 and T13 added `card_sync.py` (1) and `rich_card.py` (1). Measured now:
  `features/board/render.py` 5 · `services/send_service.py` 4 · `services/board_service.py` 4 ·
  `services/lab_intake_service.py` 3 · `features/dialog/handlers.py` 2 ·
  `features/board/intake_batch.py` 2 · `features/board/handlers.py` 2 ·
  `services/intake_queue_poller.py` 1 · `features/dialog/runner.py` 1 ·
  `features/board/rich_card.py` 1 · `features/board/intake_render.py` 1 ·
  `features/board/card_sync.py` 1 · `features/board/__init__.py` 1. **T28 plans for 28**, and its
  BLAST-GREP re-measures rather than trusting either number.
- **D-E2-4 (T24) — the blast radius grew by 3 readers and 1 construction site.** T7's `card_sync.py`
  and T13's `rich_card.py` read `.group_id`; one new test fixture builds a `LabConfig`. The task's
  own mandatory BLAST-GREP is the authority; these numbers are only the expectation it checks.
- **D-E2-5 (T27) — the plan's «delete `no_writing_here` + `flood_wait`» would BREAK THE DOCTOR,
  which is out of scope.** Both templates have LIVE DOCTOR consumers that T27 never names:
  `flood_wait` is called by `apps/doctor/features/board/handlers.py:75` (its own topic-open flood
  arm, logged as `doctor_topic_open_flood_wait` at `:71`), and `no_writing_here` is called by the
  SHARED guard at `topic_group_guard.py:145` — the very branch T27 turns into a per-surface flag,
  which the doctor keeps at `True`. **Amendment:** T27 deletes neither template. It deletes the
  LAB's reach to them — the lab pair passes `general_is_cards_only=False` (so the lab never renders
  `no_writing_here`) and `apps/lab/features/board/handlers.py`'s `TelegramRetryAfter` catch is
  removed (so the lab never renders `flood_wait`). The doctor's two call sites and both template
  methods stay, with their tests. T27's DoD grep is corrected to «no LAB production hit», not
  «empty».
- **D-E2-2 (T31, informational) — `board_expanded` is already at 0** and the card-edit seam
  allowlist already shrank 3 → 2 at T13, so T31's `::test_the_allowlist_is_still_shrink_only`
  baselines against **2**.
- **D-E2-3 (T24/T31, informational) — `_edit_board_card` survives only as PROSE** in two comments
  that describe what the seam replaced. Both are deliberate historical references (E1's
  retired-behaviour sweep passed them); no task deletes them.

**Already done by E1:** `board_expanded` removal (T13, C27 discharged) · `_edit_board_card`
retirement (T7) · the card-edit seam and its drift-lock (T7/T8) — T31 GENERALIZES that one seam
rather than building a second.

---

## T0 reconcile — run 2026-08-06 (session E3, head of T32)

**Base:** `a80677832` on `worktree-lab-two-rooms-design` (E2's nineteen commits landed on top of
`1b7d9d92e`). `git log --oneline -30 -- apps/lab apps/potential libs/telegram libs/flows` shows
`f4f6a7dd8` (T31) as the newest touch — E2's own tip. **Nothing FOREIGN moved.**

**Suite on the base:** `uv run pytest tests/` → **9653 passed, 7 skipped, 1 xfailed, 0 failed**
in 36.55 s — identical to the count E2's hand-off recorded.

**LIVE GATE — still NOT recorded as accepted.** The owner opened this session with «execute the
plan E3 part», which is his word to start, exactly as it was for E2. Its three items (message 608
in `-1004349282840`, the client-update announcement, messages 2328/2329 in `-1004395148425`) are
unchanged and still his. Recorded so the fact is not lost: E3 proceeds on his instruction, not on
a passed gate.

**Symbol re-grep (`apps/` + `libs/`, `--include=*.py`) — every E3 fixture re-measured:**

| Symbol / claim | Plan says | Measured now | Verdict |
|---|---|---|---|
| `force_uz()` | 28 at E2's head, retired by T28 | **0** | already done by T28 |
| `board_expanded` | removed at T13 | **0** | already done |
| `no_writing_here` | lab reach dies at T27 | **1 production hit, DOCTOR-side** (`topic_group_guard.py:166`, the `general_is_cards_only=True` branch) | already done by T27 |
| `flood_wait` | lab reach dies at T27 | **2 production hits, both DOCTOR** (`apps/doctor/features/board/handlers.py:71,75`) | already done by T27 |
| `ClosedGlyph.RESCHEDULED` = `📅` | T33 retires it | present (`render.py:83`, used at `:106`) | match — T33's RED fixture |
| `status_glyph` totality | `assert_never` | present (`render.py:110`) | match |
| `card_keyboard(place="topic")` | T32 gives it the 🗂 link | returns an EMPTY keyboard (`render.py:219`) | match — T32's RED fixture |
| `allowed_updates` in `main.py` | 0 | **0**; `set_webhook` at `:196` (retry loop) and `:235` | match — T36's RED fixture |
| `LabRoomsRepository.transfer_surfaces` | T33 needs it | **already built at T23** (`lab_rooms_repo.py:97`) | T33 wires it, never writes it |
| `libs/rooms/` | feed · repo · roster · tags · models exist | **translator.py and mirror.py ABSENT** | match — T34/T35 build them |
| `apps/lab/features/rooms/` | T35 says NEW | **EXISTS** (`__init__.py` + `join.py`, T29's join router) | **DIVERGENCE — D-E3-1** |
| mock routes for the rooms half | T39 adds five | **four already routed at T29** (`approveChatJoinRequest`, `declineChatJoinRequest`, `setChatMemberTag`, `createChatInviteLink`); `sendRichMessage` at T9 | **DIVERGENCE — D-E3-2** |
| `setMessageReaction` in the mock | absent | **absent** | match — T39's real remainder |
| `RelayDutyCheck` | T41 unwires, T44 deletes | def `claim_guard.py:135` + `_relay_duty_violation:415` + kwarg `:570`; ONE construction site (`apps/lab/providers/dialog.py:57`) | match |
| `SelfReportCheck` | stays | `claim_guard.py:85`, constructed at `apps/lab/providers/dialog.py:83` | match |
| `run_turn_with_confirm_lift` | T41 drops it for the lab | `apps/lab/features/dialog/runner.py:47,544` | match |
| `conductor.submit` in the lab dialog | unconditional | `apps/lab/features/dialog/handlers.py:152`, `urgent=await is_direct_address(msg)` already there | match — T40's RED fixture |
| `LabOverdueTopicSource` / the sweep | T43 deletes | `topic_sweep_source.py:48` · provider `lab.py:26,156,160` · `main.py:58,328` · `CLOSED_QUIET_HOURS`/`CLOSED_CEILING_HOURS` `:39,40` | match |
| `BoardTemplates.cancelled_by_manager` | dead today | **1 hit, the definition itself** (`apps/lab/features/board/templates.py:41`) — zero consumers in `apps/`, `libs/` AND `tests/` | match — T44 deletes it |
| `BoardTemplates.list_show` / `list_hide` | T44 deletes IF T13 did not | **the lab's are GONE**; the only hits are the DOCTOR's own (`apps/doctor/features/board/templates.py:45,50`) | already done by T13 |

**TWO divergences, both scope-shrinking, each named to its task.**

- **D-E3-1 (T35) — `apps/lab/features/rooms/` is NOT new.** T29 created the package for the
  join-request router, and its `setup()` is already discovered by `auto_discover`. T35 therefore
  ADDS `handlers.py` to an existing package and EXTENDS its `create_rooms_router()` rather than
  creating a router and a `setup()` that already exist. Building a second router for the same
  package would give the feature two entry points where the plan's own shape says one.
- **D-E3-2 (T39) — four of the five routes T39 owes already exist.** T29 pulled
  `approveChatJoinRequest` / `declineChatJoinRequest` / `setChatMemberTag` / `createChatInviteLink`
  forward because its production calls landed there and the parity drift-lock would otherwise have
  gone red inside T29 (E2 amendment 7). What T39 genuinely still owes: the `setMessageReaction`
  route, the two `UpdateBuilder` entries (`message_reaction`, and `chat_join_request` if absent),
  the reaction state on `ChatState`, `tests/mock_server/tests/test_reactions.py`, the skill's
  coverage table, and `/mock-sync`. Its join-request test still lands — the routes exist, the
  FEATURE test for them does not.

**Already done by E1/E2:** `force_uz` retirement (T28) · `board_expanded` (T13) · the lab's reach
to `no_writing_here`/`flood_wait` (T27) · `transfer_surfaces` (T23) · four of T39's five mock
routes (T29) · the `rooms` feature package (T29).
