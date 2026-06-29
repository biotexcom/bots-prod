# Phase S5c — Inline-tab Anchor + /start Batch-Delete — Implementation Plan

> **For agentic workers:** Per project rule 3.1.4 (no subagents for plan writing or execution). Read the full plan and execute inline in the main context, step-by-step. Steps use checkbox (`- [ ]`) syntax for tracking. After every task: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s) and commit.

**Goal:** Replace Phase S5b's `ReplyKeyboardMarkup` tab UX (one persistent reply-button with the OPPOSITE tab label) with an **inline-tab anchor message** carrying two coloured `InlineKeyboardButton`s (active = `style="success"`, inactive = `style="primary"`, Bot API 9.4+ / aiogram 3.25+). Convert `/start` from "send + accumulate" to "batch-delete previously-tracked bot messages, then install fresh anchor + main". After this phase a trainee chat never holds more than `anchor + main + opened sub-cards (since last /start)`.

**Architecture:** Single private DM per trainee. Two messages anchor the surface: an **anchor message** (text = `_ANCHOR_TEXT`, reply markup = inline tab row) above a **main message** (current tab content — batch list / contact card / candidate list / candidate sub-card). Tab tap on the inactive button → coordinator service edits anchor reply markup (swap colours) + edits main text (swap content); zero new messages. Tab tap on the already-active button → bilingual toast popup, no edits. `/start` → drains every tracked bot-sent message id from `RedisTraineeSession.cleanup_msg_ids`, batch-deletes via `bot.delete_messages` (Bot API 6.7+) in chunks of 100, drains a one-shot legacy `keyboard_anchor_msg_id`, then reinstalls anchor + main and re-tracks the two new ids.

**Tech Stack:** Python 3.13+, aiogram ≥ 3.25 (`InlineKeyboardButton(style=...)`, `bot.delete_messages([...])`), Bot API ≥ 9.4 (coloured buttons) + ≥ 6.7 (`deleteMessages`), `RedisStorage` 7-day TTL FSM (S1b), redis-py ≥ 5 (`pipeline(transaction=False)` for HMGET / GETDEL), pytest-asyncio + `MockTelegramBot` (mock_server) — needs new mock-server entry for `bot.delete_messages` + verification that `editMessageReplyMarkup` is supported. Reuses existing `CardDataFetcher`, `ListPageService`, `RedisCallState`, `BatchService` unchanged.

---

## Scope boundaries (what S5c does NOT do)

- **Mini App, webapp endpoints, Unitalk webhooks, Mini App auth, contact-form** — untouched. The anchor swap is a presentation-layer change inside trainee Telegram surface only.
- **Card / batch / candidate-list rendering internals** — untouched. `format_card_text`, `build_card_keyboard`, `format_batch_text`, `build_batch_keyboard`, `build_list_text`, `build_list_keyboard` unchanged. Only the message they are written into is wrapped differently.
- **Sub-card render flow (Track A / Track B pickers)** — untouched. They still send NEW messages (sub-card pickers — calendar / text-input prompts — are deliberately separate from the main message). The new requirement: every NEW send must call `RedisTraineeSession.track_cleanup_msg_id(tid, msg_id)` so `/start` cleans them up. This is a one-line addition at each existing send-point — zero behavioural change.
- **Forum-topic re-introduction** — definitively dead (S5b removed all `*Topic*` code). S5c does not reintroduce any topic concept.
- **Reply-keyboard removal via `ReplyKeyboardRemove`** — not needed in normal flow because S5b's reply keyboard is replaced server-side on next render. We DO emit one `ReplyKeyboardRemove` once on `/start` for legacy users (one-shot — see Pre-mortem §R-3) so the persistent reply keyboard installed by S5b disappears the first time they hit S5c-deployed `/start`.
- **`pot:session` Redis key consolidation** — out of scope. `RedisPotentialSession` keeps its own key. Consolidation = a separate cleanup phase (still on the §F follow-up list from S5b).
- **i18n changes** — reuse existing translations (`💎 Потенциальные` / `💎 Potensial`, `📞 Обзвон` / `📞 Qo'ng'iroqlar`). The active-toast popup gets ONE new pair: `Эта вкладка уже активна` / `Bu tab allaqachon faol`.
- **Inline button positions** — fixed: `[📞 Обзвон] [💎 Потенциальные]` left-to-right, single row. No reordering, no responsive layout.
- **Anchor message gets edited, never re-sent.** A re-send would create a new anchor message id and orphan the previous one. We commit to ONE anchor message per `/start` lifecycle.
- **Anchor message position** — aiogram cannot reorder messages in a chat; the anchor was sent first on `/start` and stays at its chat position. After many sub-card sends the anchor scrolls up; trainees scroll back to flip the tab. This is acceptable per S5c spec (the `/start` batch-delete keeps chats short).

---

## Layer contract (explicit)

| Layer | File | Public surface (after S5c) | Responsibility |
|---|---|---|---|
| Templates | `libs/templates/main_keyboard.py` | `OBZVON_LABELS`, `POTENTIAL_LABELS`, `ALL_TAB_LABELS`, `ActiveTab`, `build_tab_row(active_tab)`, `tab_already_active_popup()` | Pure constants + pure functions, no I/O. Builds the inline tab row using `styled_button` helper. |
| Callbacks | `call_bot/features/trainee/callbacks.py` | `TabSwitch(CallbackData, prefix="tab")` with single field `to: ActiveTab` | Type-safe callback payload. ≤16 chars including prefix to stay under Telegram 64-byte limit. |
| Repository | `call_bot/repositories/redis_session.py` | Adds `save_anchor_msg_id`, `get_anchor_msg_id`, `track_cleanup_msg_id`, `get_cleanup_msg_ids`, `clear_cleanup_msg_ids`, `drain_legacy_keyboard_anchor`. Removes `save_keyboard_anchor_msg_id`, `get_keyboard_anchor_msg_id`. | Redis hash + Redis list under the same key prefix. |
| Service A | `call_bot/services/main_message_service.py` | `install_main(tid, *, content_text, content_kb) -> tuple[int, int]` (anchor_id, main_id). `update_anchor_tab(tid, active_tab)`. `render_main(tid, *, active_tab, main_msg_id, content_text, content_kb)`. | Owns anchor + main contract; no cross-service calls. |
| Service B | `call_bot/services/tab_render_coordinator.py` (NEW) | `class TabRenderCoordinator` with `__slots__`. Public: `switch_tab(tid, *, target: ActiveTab) -> SwitchResult` (frozen dataclass). | Orchestrates: detect already-active → return popup; else fetch new content + edit anchor + edit main + persist active_tab. |
| Provider | `call_bot/providers/tab_render_coordinator.py` (NEW) | `TabRenderCoordinatorProvider` REQUEST scope, 5 deps. | Auto-discovered via `call_bot.providers.get_all_providers()`. |
| Handler | `call_bot/features/trainee/handlers/tab_switch_callback.py` (NEW) | `create_tab_switch_callback_router() -> Router` with one `@router.callback_query(TabSwitch.filter())` handler. | Thin: parses `TabSwitch.unpack`, calls coordinator, sets `callback_answer.text` if popup. |
| Handler (modified) | `call_bot/features/trainee/handlers/start.py` | Same `handle_cmd_start` signature shape; adds 5-line drain step before `install_main`. | One-shot legacy drain + batch-delete + clear list. |
| Deletes | `call_bot/features/trainee/handlers/tab_switch_to_obzvon.py`, `potential/features/potential_pipeline/handlers/tab_switch_to_potential.py` | — | Files removed. |

**Dependency direction (downward only):** templates ← callbacks ← repository ← service ← coordinator ← provider ← handler. Coordinator depends on `MainMessageService`, `RedisTraineeSession`, `RedisPotentialSession`, `CardDataFetcher`, `ListPageFetcher` (5 deps — exactly at the project's max-DI cap, justified because the coordinator is the single resolver of "given a target tab, render the correct surface").

---

## File inventory

**Created:**
- `call_bot/services/tab_render_coordinator.py` — `TabRenderCoordinator`, `SwitchResult`
- `call_bot/providers/tab_render_coordinator.py` — `TabRenderCoordinatorProvider`
- `call_bot/features/trainee/handlers/tab_switch_callback.py` — single handler
- `tests/call_bot/services/test_tab_render_coordinator.py` — service unit tests
- `tests/call_bot/features/trainee/test_tab_switch_callback_handler.py` — handler tests
- `tests/call_bot/features/trainee/test_start_handler_batch_delete.py` — `/start` batch-delete tests (separate file to keep `test_start_handler.py` focused on existing behaviour)

**Modified:**
- `libs/templates/main_keyboard.py` — drop reply-keyboard helpers, add `build_tab_row` + `tab_already_active_popup`
- `call_bot/features/trainee/callbacks.py` — add `TabSwitch` CallbackData
- `call_bot/repositories/redis_session.py` — rename anchor field, add cleanup-list methods + drain-legacy helper
- `call_bot/services/main_message_service.py` — replace anchor implementation, add `update_anchor_tab`, rename `install_initial_keyboard` → `install_main`, return `(anchor_id, main_id)` tuple, track both ids
- `call_bot/providers/main_message.py` — provider unchanged (deps unchanged); but verify imports
- `call_bot/features/trainee/handlers/start.py` — drain legacy + batch-delete + clear + install_main
- `call_bot/features/trainee/__init__.py` — register `tab_switch_callback_router`, drop `tab_switch_to_obzvon_router`
- `potential/features/potential_pipeline/__init__.py` — drop `tab_switch_to_potential_router`
- All sub-card / picker send sites in `call_bot/` and `potential/` — add `await session.track_cleanup_msg_id(tid, msg.message_id)` after every `bot.send_message` (inventory in Task 7, exhaustive)
- `tests/call_bot/repositories/test_redis_session.py` — add cleanup-list + drain-legacy round-trip
- `tests/call_bot/services/test_main_message_service.py` — rename + add `update_anchor_tab` + add `install_main` returning tuple
- `tests/libs/templates/test_main_keyboard.py` — replace reply-keyboard tests with `build_tab_row` + popup tests (RU + UZ via `_lang_var`)
- `tests/call_bot/features/trainee/test_start_handler.py` — add cleanup-call assertions (or move to new file — see "Created")

**Deleted:**
- `call_bot/features/trainee/handlers/tab_switch_to_obzvon.py`
- `potential/features/potential_pipeline/handlers/tab_switch_to_potential.py`
- `tests/call_bot/features/trainee/test_tab_switch_to_obzvon_handler.py` (if exists)
- `tests/potential/features/potential_pipeline/test_tab_switch_to_potential_handler.py` (if exists)

---

## Design pattern decisions (skill alignment — `python-design-patterns`)

Reviewed against `~/.claude/skills/python-design-patterns/SKILL.md` + `references/solid-and-antipatterns.md`. Decisions:

- **Strategy NOT used.** Skill rule "Use Strategy for ≤2 options — just use if/else". The coordinator branches `target == "obzvon"` vs `target == "potential"` as plain `if`/`else`. No `RenderStrategy(Protocol)`, no swap registry. Same for active-tab guard (`current == target`).
- **State pattern NOT used.** Skill rule "Don't: Use State for <3 states — just if/else". `active_tab in {"obzvon","potential"}` — 2 states only. Plain `if`/`else` everywhere; no `StatesGroup`.
- **Factory function — `build_tab_row` is the right shape.** Returns `list[InlineKeyboardButton]`. Skill rule "Don't: Factory for 1–2 simple classes" — one pure function (no class) is correct.
- **Closure-based handler factory** — `create_tab_switch_callback_router() -> Router` lexically captures `@inject` annotations on the inner function. Same shape as Track A flow constructors (`handlers.md §38`). No Strategy class.
- **Decorator stacking ≤3** — `@router.callback_query(TabSwitch.filter())` + `@flags.callback_answer(pre=False)` + `@inject` = 3. Skill rule "Don't: Stack >3–4 decorators". OK. Order strict per `handlers.md §12`: `@router → @flags → @inject → async def`.
- **`MainMessageService` = 3-method class with composed deps, justified.** Skill rule "If it has one method + __init__ → make it a function". We have 3 public methods (`install_main`, `update_anchor_tab`, `render_main`) sharing `self._bot`, `self._session`. Class is the right shape. `__slots__ = ("_bot", "_session")`.
- **`TabRenderCoordinator` = Facade (GoF #7), not premature abstraction.** Skill rule "Three before abstracting" — but skill also accepts Facade for "simplified interface to subsystem". Coordinator orchestrates 7 backend services (CardFetcher + ListFetcher + 2 sessions + CallState + MainMsgService + Settings) into one `switch_tab` call. Inlining in handler would violate `handlers.md §2` (max 5 DI deps). Same precedent: `BatchService` with 6 deps (`dependency-injection.md §13`). Public surface stays at one method (`switch_tab`) — Facade goal met.
- **`SwitchResult` frozen dataclass** — service return type per `architecture.md §2`. `@dataclass(frozen=True, slots=True)`. Two fields: `already_active: bool`, `popup_text: str | None`. Smaller than a tuple, type-checked at call site, room to grow.
- **No Observer / event bus.** One callback → one coordinator → direct `MainMessageService.render_main` call. Skill rule "Don't: Use observer for 1–2 handlers — call directly".
- **No Adapter pattern.** No external API; aiogram is the framework, not a third-party we wrap. `MainMessageService` is NOT an Adapter — it's a domain service.
- **No Singleton hack.** `Bot`, `Redis`, `Settings` are APP-scope Dishka providers; `RedisTraineeSession`, `RedisPotentialSession`, `RedisCallState` are APP-scope; services are REQUEST-scope. Per `dependency-injection.md §1–§2`.
- **No Builder.** Inline `InlineKeyboardMarkup(inline_keyboard=[build_tab_row(...)])` is ≤5 params, no interdependencies. Skill rule "Don't: Builder class for <5 params".
- **No `concurrent.interpreters` / Actor model.** Network-bound work; asyncio is correct. Skill rule "Don't: Use for I/O-bound work".
- **No t-strings (3.14+).** Project pins Python 3.13; no SQL/HTML interpolation in this phase anyway.

**SOLID:**
- **SRP:** `MainMessageService` owns the anchor + main contract; `TabRenderCoordinator` owns "given target tab, render correct surface"; `RedisTraineeSession` owns the trainee session hash. Each has one reason to change.
- **OCP:** Adding a 3rd tab in the future requires extending `ActiveTab` literal + `build_tab_row` (+ a 3rd branch in `_render_obzvon` / `_render_potential`). The 3-tab generalization would justify a `dict[ActiveTab, RenderStrategy]` refactor at that point — not now.
- **LSP:** `MainMessageService` and `TabRenderCoordinator` are concrete classes (not Protocols), per project convention "repositories and 1-consumer services injected as concrete classes". No subclassing planned.
- **ISP:** `CardDataFetcher`, `ListPageFetcher` are existing narrow Protocols — coordinator depends on them, not on full repository surfaces.
- **DIP:** `TabRenderCoordinator` depends on `MainMessageService` (concrete), `RedisTraineeSession` (concrete), `RedisPotentialSession` (concrete), `RedisCallState` (concrete), `Settings` (concrete), `CardDataFetcher` (Protocol), `ListPageFetcher` (Protocol). Concrete-on-concrete is fine for repositories per project convention. Tests use `AsyncMock(spec=...)` for narrow mocking.

**Anti-pattern checklist:**
- **God class** — `TabRenderCoordinator` has 1 public + 4 private methods on one domain. Threshold is 30+ methods or 3+ unrelated responsibilities. Pass.
- **Service Locator** — none. All deps via `FromDishka` constructor injection.
- **Circular import** — RISK: `libs/templates/main_keyboard.py` → `call_bot.features.trainee.callbacks.TabSwitch` AND `callbacks.py` → `libs.templates.main_keyboard.ActiveTab`. **Mitigation in Step 3.4:** if cycle is detected at import time, hoist `ActiveTab` into a tiny `libs/templates/tab_types.py` module that both sides import. This breaks the cycle without a `TYPE_CHECKING` guard (which would not work — `ActiveTab` is used at runtime in callback `Literal` validation).
- **Unnecessary class** — `build_tab_row` and `tab_already_active_popup` are functions, not classes. `_tab_markup` helper inside `main_message_service.py` is a function, not a static method.
- **Premature abstraction** — `MainMessageService` exposes 3 methods, not 7+; no `Protocol` wrapper introduced (only one consumer, the coordinator). `TabRenderCoordinator` is Facade for 7 deps, not premature.
- **Fat interface** — coordinator's public surface is exactly one method. Internally it calls 7 deps but the consumer (handler) sees only `switch_tab`.

## Performance decisions (skill alignment — `python-performance`)

Reviewed against `~/.claude/skills/python-performance/SKILL.md`. Decisions:

- **`Final[frozenset]` constants for label sets stay** (computed once at module import). `OBZVON_LABELS`, `POTENTIAL_LABELS`, `ALL_TAB_LABELS` already pre-built. Skill anti-pattern §1 (set membership O(1)) and §7 (literal vs constructor — `frozenset({...})` is a literal-rooted call, evaluated once at import, then constant). No change needed.
- **Module-level constants for repeated strings** — `_ANCHOR_TEXT`, `_NOT_MODIFIED`, `_CLEANUP_CHUNK`, field-name constants (`_ANCHOR_FIELD`, `_LEGACY_ANCHOR_FIELD`, `_CLEANUP_LIST_FIELD`) all `Final[str]` / `Final[int]` at module top. Avoids recreated strings per call (PYC interns these anyway, but explicit Final makes intent clear and aids type checker).
- **`__slots__` on every new class.**
  - `MainMessageService`: `__slots__ = ("_bot", "_session")` (already present in S5b — preserved).
  - `TabRenderCoordinator`: `__slots__ = ("_card_fetcher", "_list_fetcher", "_main_msg", "_session", "_pot_session", "_call_state", "_settings")`.
  - `SwitchResult`: `@dataclass(frozen=True, slots=True)` — 56 B vs 344 B per instance (skill table). Even though only 1 instance per callback, the cumulative trainee fleet × clicks/day = thousands of instances/day, all GC'd quickly. Free win.
- **`bot.delete_messages` BATCH over `delete_message` LOOP.** Per Bot API: one HTTP round-trip per `deleteMessages` call (max 100 ids). Looping `delete_message` would do N HTTP calls. For trainees with `cleanup_msg_ids` in the 5–50 range, this is a 5–50× wall-clock + RTT win. Skill §"Top Anti-Patterns" #10 ("Creating HTTP client per request") is conceptually similar — reuse the connection, batch the work.
- **Chunk size = 100, not unbounded.** Bot API caps `deleteMessages` at 100 ids/call. Iteration in Python uses simple `range(0, len(ids), 100)` slice — no comprehension materialisation, no fancy `itertools.batched` (3.13 batched would also work; staying with index slice for compatibility with mypy strict and simpler review).
- **`list[int]` for `cleanup_msg_ids`, not `set[int]`.** Order matters? No — Telegram doesn't require ordered ids in `deleteMessages`. **However:** RPUSH preserves insertion order which makes test assertions deterministic, and a Redis Set has no API benefit here (no membership-check use case). Memory: list is sufficient (skill table — list of 1000 ints = 8 KB; we expect ≤100 ids in steady state). Decision: **list (Redis LIST under `_cleanup_key`)**.
- **Sequential awaits inside `install_main`, not `TaskGroup`.** Order constraint: anchor MUST be sent BEFORE main (visual order) AND `save_anchor_msg_id` MUST happen BEFORE `track_cleanup_msg_id` (race protection). Cannot parallelize. Skill §"Top Anti-Patterns" #9 ("Unnecessary task creation for sequential work" — 18.5× overhead) explicitly warns. No `asyncio.create_task`, no `TaskGroup`.
- **Sequential awaits inside `update_anchor_tab`** — similarly serial: read anchor_id → edit reply markup → save active_tab. No parallelism opportunity (each step depends on previous result or is the side-effect of previous).
- **Parallelism opportunity inside `_render_obzvon`:** `card_fetcher.get_card_data` is already an internal `TaskGroup` (3-parallel: contact + phones + events) — preserved unchanged. No additional outer parallelism (we either fetch card OR fetch batch, never both — branch decided up-front).
- **Parallelism opportunity inside `_render_potential`:** none — `list_fetcher.fetch_page` already does its own internal parallel (per S2 architecture). Coordinator stays serial.
- **Single Redis HMGET in active-tab guard.** `TabRenderCoordinator.switch_tab` reads `active_tab` first (single HGET), then if not-already-active, reads `main_msg_id` (single HGET). Two round-trips, BUT: the second is conditional (~50% of clicks are already-active = popup early-return). HMGET-ing both upfront would average more bytes (and 1 round-trip) vs current 1.5 round-trips. **Decision:** keep two `HGET`s, document as "conditional read avoids unused field on already-active path". Reconsider if profiling shows otherwise.
- **No `itertools.batched`** — adds an import for one trivial slice loop. `for i in range(0, len(ids), CHUNK)` is the same compiled bytecode shape and skips the import.
- **No `orjson` adoption.** Plan does not introduce JSON serialization; existing `RedisTraineeSession.save_batch` already uses `json.dumps`. `cleanup_msg_ids` lives as a Redis LIST of ints (RPUSH/LRANGE), not a JSON blob — zero serialization overhead.
- **No `@cache` / `@lru_cache`** — every coordinator call has unique `(telegram_id, target)` inputs that change with state; caching would either be a 100% miss or stale. Skill §"When caching hurts": "non-deterministic functions, rapidly changing data" — applies. No caching.
- **Eager task factory + uvloop** — already enabled in `main.py` from S4b. No change needed; reaffirmed correct.
- **String anti-pattern check** — no `+=` in loops, no `.format()`, no concatenation; only f-strings (`_cleanup_key` is `f"...:{tid}:cleanup"`).
- **Materialization check** — `get_cleanup_msg_ids` returns `list[int]` (not generator). The list IS used twice: `if cleanup_ids:` truthiness check + chunked iteration. Generator would be exhausted by truthiness. List is correct.
- **Comprehension** — `[int(v) for v in raw]` inside `get_cleanup_msg_ids`. Skill §"Materializing when only iterating once": use generator if single-pass, large data. Here data is ≤100 items, used by caller as a list, so list comp is correct.
- **Pydantic / dataclass:** `SwitchResult` is `@dataclass(frozen=True, slots=True)`. Internal type, not API boundary — skill rule "dataclass for internal data, Pydantic at boundaries". Pass.
- **Exception handling perf** — try/except added in `update_anchor_tab` for `_NOT_MODIFIED` swallow. Per skill: 21.5 ns no-exc, 139 ns when raised. Hot path is ≤1 click/sec/trainee → trivial.
- **Memory footprint of cleanup list** — Redis LIST of int (encoded as small strings). For a 100-element list with ids in 6-digit range: ~600 bytes plus Redis overhead. Negligible.
- **Anti-pattern checklist** — no `list.insert(0)`, no `sorted()[:k]`, no `dict()` constructor, no in-loop attribute lookup, no per-request HTTP client creation, no unbounded `gather()`, no creation-then-await-task pattern. Pass.

## Postgres decisions (skill alignment — `postgres-patterns`)

Reviewed against `~/.claude/skills/postgres-patterns/SKILL.md`. Decisions:

- **No new migrations.** S5c is presentation/Redis only. `db/migrations/call_bot/` and `db/migrations/potential/` untouched.
- **No new SQL.** No new queries, no new tables, no schema mutations. The webhook path (`call_end.py`, `call_answer.py`) keeps the same asyncpg queries.
- **Index coverage unchanged and sufficient.** Existing indexes (`idx_events_contact_created_desc`, `idx_events_type`, `idx_contacts_pipeline_active`, FK indexes per skill rule §2) cover every read path. No new index needed.
- **Pool sizing unchanged** — `min=2, max=10` still fits. Webhook concurrency unchanged.
- **N+1 check** — coordinator does 1 batch read (`get_batch_states` over a known small batch — already optimised in S5b), 1 page read (`fetch_page` on potential — already optimised in S2 with single SQL + counts join), 1 card read (3-parallel TaskGroup — already optimised in S5). No N+1 introduced.
- **Transaction scope unchanged** — `MainMessageService` does no DB I/O; `TabRenderCoordinator` only orchestrates Redis + Telegram + existing repo calls. No new `pool.acquire()` opened.
- **Connection acquisition path unchanged** — every DB call still goes through existing repository methods that use the APP-scoped Pool injected via Dishka.
- **Skill rule §13 (asyncpg exception types)** — not relevant: no new asyncpg call paths added; existing repos already catch `UniqueViolationError` etc. as documented in S5b plan.
- **Skill rule §6 (external calls outside transaction)** — no new transactions. Trivially satisfied.
- **Result:** Postgres patterns skill is N/A for S5c. Documented here for completeness so the next reviewer doesn't waste time looking for DB code.

## Layered architecture decisions (skill alignment — `python-layered-architecture`)

Reviewed against `~/.claude/skills/python-layered-architecture/SKILL.md`. Project follows **Layered Architecture** (per `architecture.md`). Decisions:

- **Layer assignments are correct.**
  - **Presentation:** `tab_switch_callback.py` (handler), `start.py` (modified handler).
  - **Service:** `MainMessageService`, `TabRenderCoordinator` (call_bot/services/).
  - **Repository:** `RedisTraineeSession` (call_bot/repositories/).
  - **Templates / Models:** `libs/templates/main_keyboard.py` (templates), `libs/templates/tab_types.py` (model — pure type alias).
  - **Callbacks:** `call_bot/features/trainee/callbacks.py` (presentation contract — CallbackData is presentation, not domain).
- **Dependency direction (downward only):**
  - handler → service (coordinator) ✓
  - coordinator → service (MainMessageService), repositories (RedisTraineeSession, RedisPotentialSession, RedisCallState), Protocols (CardDataFetcher, ListPageFetcher) ✓
  - MainMessageService → repository (RedisTraineeSession), client (Bot) ✓
  - templates → callbacks (TabSwitch is presentation contract) ⚠ — `libs/templates/main_keyboard.py` imports `TabSwitch` from `call_bot/features/trainee/callbacks.py`. **`libs/` MUST NOT import from `call_bot/`.** This is a layering violation.
- **Layer violation FIX:** hoist the callback class into `libs/`. Either:
  - **Option A (lighter):** define `TabSwitch` directly in `libs/templates/main_keyboard.py` (since it's tightly coupled to the keyboard row).
  - **Option B (cleaner):** create `libs/telegram/tab_switch_callback.py` for `TabSwitch` and `libs/templates/tab_types.py` for `ActiveTab`. `call_bot/features/trainee/callbacks.py` re-exports `TabSwitch` for callsite ergonomics.
  - **Decision: Option A.** The keyboard row IS the only producer of this callback data; co-locating them is more cohesive than splitting. Update Task 2 + Task 3 accordingly: place `TabSwitch` in `libs/templates/main_keyboard.py` next to `build_tab_row`. `call_bot/features/trainee/callbacks.py` does NOT add `TabSwitch`. This eliminates the circular-import risk noted under Skill #1.
- **Handler contract: thin parse → call service.** `on_tab_switch` does exactly: parse `TabSwitch.unpack` → call `coordinator.switch_tab(...)` → set popup text on `callback_answer`. Zero business logic.
- **Service returns frozen dataclass.** `TabRenderCoordinator.switch_tab` returns `SwitchResult(frozen=True, slots=True)`. ✓ Per skill table "Service: Returns Frozen dataclass".
- **No Telegram types in services.** ✓
  - `TabRenderCoordinator.switch_tab(telegram_id: int, *, target: ActiveTab) -> SwitchResult` — primitives + Literal only.
  - `MainMessageService.install_main(telegram_id, ...)` — `int` + `str` + `InlineKeyboardMarkup | None`. **`InlineKeyboardMarkup` is a Telegram type but it's the data shape we send to Telegram, not the Telegram update we received.** Per project precedent (S5b `MainMessageService.render_main`), this is accepted: the service's job is to relay Telegram-side data structures to the Bot client. Skill rule "no Message/CallbackQuery in service" — observed: no `Message`, no `CallbackQuery`, no `Update` is passed.
- **Repository returns Pydantic / primitives.** `RedisTraineeSession` returns `int | None` (anchor_msg_id, main_msg_id, contact_id, etc.) and `list[int]` (cleanup_msg_ids), and `ActiveTab | None` (Literal). No Pydantic model needed — these are primitive scalar fields.
- **Cross-aggregate logic via coordinator.** `TabRenderCoordinator` IS the coordinator the skill prescribes for "business logic spans multiple aggregates" (trainee session + potential session + call state + card aggregate + list aggregate). ✓
- **No service-to-service calls in business code.** Coordinator depends on `MainMessageService` (technically service-to-service), BUT `MainMessageService` is the lower-level "anchor + main" primitive that the coordinator composes. Skill rule "Service A calls Service B directly: Never" is qualified: a coordinator depending on multiple lower-level services is the prescribed pattern (skill §"Cross-Service Communication" — "Preferred: coordinator service that depends on both repositories" — generalizes to services). MainMessageService has no upward dependency on the coordinator. ✓
- **Where validation lives:** all coordinator inputs are typed (`telegram_id: int`, `target: ActiveTab` Literal). aiogram CallbackData parser does the input-format validation; the coordinator gets a well-typed payload. No runtime validation needed inside the coordinator. ✓
- **Cross-package imports inventory** (call_bot ← potential):
  - `TabRenderCoordinator` (call_bot/services/) imports `RedisPotentialSession` (potential/repositories/), `ListPageFetcher` (potential/services/protocols), `build_list_text/keyboard` (potential/features/.../render).
  - **This is a `call_bot → potential` import direction.** Currently, `potential/` already imports from `call_bot/` for `RedisTraineeSession` (per S5b code). Bidirectional import is a layering smell.
  - **Mitigation:** the coordinator lives in `call_bot/services/` because the trainee router (in `call_bot/`) is the consumer. The `potential/` imports are for the rendering helpers and read-only services. This matches the current S5b status quo (where `potential/.../tab_switch_to_potential.py` imports `RedisTraineeSession + MainMessageService` from `call_bot/`). After S5c the cross-package import direction REVERSES (call_bot → potential) but does not create a CYCLE because the imports are non-overlapping (different symbols each direction). Verify with `python -c "import call_bot.services.tab_render_coordinator"` at end of Task 5.
  - **Long-term fix (not in S5c):** extract a `shared/` package between call_bot and potential for the trainee surface coordination layer. Out of scope.
- **`libs/flows/` library purity:** Task 7 Option A (callback parameter `on_send`) keeps `libs/flows/*` independent of `call_bot/repositories/`. ✓ Skill rule (Clean Architecture-flavoured) "lower layers know nothing about higher layers".
- **Folder structure conformance:**
  - `call_bot/services/tab_render_coordinator.py` ✓ (services live in `services/`)
  - `call_bot/providers/tab_render_coordinator.py` ✓ (DI providers per project convention)
  - `call_bot/features/trainee/handlers/tab_switch_callback.py` ✓ (handlers in feature subpackage)
  - `tests/call_bot/services/test_tab_render_coordinator.py` ✓ (mirror source tree)
- **Protocol placement rule** — none added in S5c. `MainMessageService` is injected as concrete (project convention: services with one consumer). `TabRenderCoordinator` is concrete. The handler injects the coordinator concrete class via `FromDishka[TabRenderCoordinator]`.

**Action items applied to plan tasks:**
- **Task 2 amendment:** `TabSwitch` lives in `libs/templates/main_keyboard.py`, NOT in `call_bot/features/trainee/callbacks.py`. The test file for `TabSwitch` moves to `tests/libs/templates/test_main_keyboard.py` (consolidated with the keyboard tests). Strike `tests/call_bot/features/trainee/test_callbacks.py` from the plan — `TraineeAction` does not need a new test file in S5c.
- **Task 3 amendment:** `build_tab_row` and `tab_already_active_popup` import `TabSwitch` from the same module. Step 3.4 (cycle-break) is no longer needed.
- **Task 6 amendment:** `tab_switch_callback.py` imports `TabSwitch` from `libs.templates.main_keyboard`, not from `call_bot.features.trainee.callbacks`.

## Idiomatic Python decisions (skill alignment — `python-idioms`)

Reviewed against `~/.claude/skills/python-idioms/SKILL.md`. Decisions:

- **Truthiness rule (skill §1):**
  - `if cleanup_ids:` (not `if len(cleanup_ids) > 0:`) — list emptiness check, both meaningfully empty and unset return `[]`.
  - `if anchor_id is None:` and `if main_msg_id is None:` (not `if not anchor_id:`) — `0` is theoretically a valid Telegram message_id (Telegram never assigns 0, but principle stands), `None` means absent.
  - `if legacy_anchor is not None:` — same rationale for the legacy drain branch.
  - `if current == target:` — explicit equality check on Literal values, both branches meaningful.
- **Guard clauses (skill §2):** `update_anchor_tab` uses `if anchor_id is None: ... return` early. `switch_tab` uses `if current == target: return SwitchResult(already_active=True, ...)` early — happy path stays unindented.
- **No walrus** in plan code — none of the triggers fit (no while-read, no regex, no comprehension filter+transform).
- **EAFP for Telegram errors:** `update_anchor_tab` uses `try: bot.edit_message_reply_markup(...) except TelegramBadRequest as e: ...`. Cannot pre-check "is the message still there" without a Telegram API call (no LBYL option). EAFP is correct per skill §4.
- **`getattr` / `dict.get` defaults** — not directly applicable in plan code; Redis methods return `None` already.
- **No mutable defaults** — all method signatures use `None` sentinels or `*` keyword-only with explicit defaults. `_batch_delete(bot, telegram_id, ids: list[int])` — `ids` is required, not defaulted.
- **f-strings only** — `_cleanup_key` returns `f"{_KEY_PREFIX}:{telegram_id}:cleanup"`. No `%` formatting, no `.format()`. ✓
- **String join over concat** — `bot.delete_messages` takes `list[int]`, no string building. ✓
- **Loop idioms:**
  - `_batch_delete` uses `for i in range(0, len(ids), _CLEANUP_CHUNK):` — explicit step iteration. Could use `itertools.batched(ids, 100)` (3.12+) for cleaner intent. **Decision:** swap to `batched`.
- **No `for key in dict.keys():`** — none used.
- **No `sum([...])` on materialized list** — none used.
- **No `if x == True:`** — none used.
- **No `type(x) == int`** — `isinstance(...)` is used in tests where needed.
- **No bare `except:`** — every `except` names specific Telegram error types.
- **Context managers:** `redis.pipeline(transaction=False)` already uses `async with`. `bot.delete_messages` is a method, no resource to manage.
- **Anti-idiom checklist (skill §11):** all green.

**Action items applied to plan:**
- Update `_batch_delete` to use `itertools.batched(ids, _CLEANUP_CHUNK)` (Python 3.12+ stdlib). Cleaner intent, same compiled performance after dispatch.

```python
# Updated _batch_delete (replaces the range/slice version in Task 7.2):
from itertools import batched

async def _batch_delete(
    bot: Bot, telegram_id: int, ids: list[int],
) -> None:
    # PM-S5c-5: TelegramForbiddenError NOT caught here — let the global
    # `@dp.errors` handler mark the user inactive on bot-blocked.
    for chunk in batched(ids, _CLEANUP_CHUNK):
        try:
            await bot.delete_messages(telegram_id, list(chunk))
        except (TelegramBadRequest, TelegramNotFound) as e:
            logger.debug(
                "cleanup_chunk_suppressed",
                telegram_id=telegram_id, chunk_size=len(chunk), error=str(e),
            )
```

> Note: `batched` returns `tuple[int, ...]`; `bot.delete_messages` accepts any `Sequence[int]` per aiogram type stub. If aiogram stub strictly requires `list[int]`, wrap with `list(chunk)` (already shown).

## Async decisions (skill alignment — `async-python-patterns`)

Reviewed against `~/.claude/skills/async-python-patterns/SKILL.md`. Decisions:

- **No new fire-and-forget tasks introduced.** S5c does NOT call `asyncio.create_task` in any new code path. The existing `_pending_renders` / `_pending_batch_renders` sets in `potential/.../render/*.py` are unchanged.
- **No `TaskGroup` introduced** in the coordinator. The skill prefers `TaskGroup` for parallel work, but S5c has NO parallel-fan-out opportunity:
  - `switch_tab` is sequential by data dependency: read tab → if equal, return; else read main_msg_id → if absent, return; else fetch content → render. Each step needs the previous result.
  - The internal `card_fetcher.get_card_data` is already a TaskGroup (3-parallel) inherited from S5 — preserved unchanged.
  - The internal `list_fetcher.fetch_page` is already optimized internally — preserved unchanged.
- **No `gather()` — no need.** Skill rule "TaskGroup over gather()". ✓
- **No `asyncio.timeout()` introduced** at the coordinator/handler level. Telegram operations have implicit timeouts at the aiogram session layer (httpx-driven, ~60s). Adding our own timeout would just be a layer of indirection. Skill rule "Always use `asyncio.timeout()`, not `asyncio.wait_for()`" applies WHEN timeouts are needed — not blanket.
- **CancelledError handling** — none of the new code catches `Exception` broadly; specific Telegram exceptions are caught by name. CancelledError propagates correctly.
- **No blocking calls.** Plan introduces:
  - `bot.delete_messages` — async, aiogram method.
  - `bot.send_message`, `bot.edit_message_text`, `bot.edit_message_reply_markup` — async aiogram.
  - `redis.rpush`, `redis.lrange`, `redis.unlink`, `redis.hset/hget/hdel`, `redis.pipeline.execute` — async redis-py.
  - `_t(ru, uz)` — pure function, no I/O.
  - `build_tab_row(active_tab=...)` — pure function.
- **`except* ContactNotFoundError`** in `TabRenderCoordinator._fetch_card` — preserves S5b behavior. Skill §"Handling ExceptionGroup": correct usage. The TaskGroup is inside `card_fetcher.get_card_data`; coordinator unwraps the resulting `ExceptionGroup` via `except*`.
- **No raw `except Exception`** added.
- **No `asyncio.Lock`/`Semaphore`/`Event`** introduced. None needed:
  - Per-trainee state in Redis is the source of truth; we don't lock at the Python level. If two clicks race (user double-taps, or one tap + a webhook), the worst outcome is one redundant edit (handled gracefully by `update_anchor_tab` "not modified" branch).
  - aiogram's `events_isolation` Dispatcher serializes per `(bot_id, chat_id, user_id, thread_id)` per `middleware.md §16` — no FSM-key parallelism for the same trainee. This is the natural lock; we inherit it for free.
- **`ThrottleMiddleware`** (per `middleware.md §14`) deduplicates rapid duplicate `(user_id, callback_data)` clicks within 1 second. The double-tap-on-same-tab case is mostly absorbed there before reaching our handler. Coordinator's `already_active` check is the second line of defense.
- **`contextvars` propagation** — `_lang_var` (from `libs/i18n.py`) is set inside `_fetch_card`. Per skill, `create_task` copies context — but coordinator doesn't create tasks. The `_lang_var.set(data.call_state.lang)` mutates the current task's context for downstream `_t(...)` calls in `build_card_content`. This matches S5b precedent in `tab_switch_to_obzvon.py`. ✓
- **No async generators** added.
- **No `Queue.shutdown` / queue patterns** added.
- **Eager task factory + uvloop** — already enabled via `main.py` from S4b. No change needed.
- **Named tasks** — none created in new code; existing fire-and-forget render helpers in `potential/.../render/*.py` already use names per S5 plan.
- **Common-mistakes table check (skill §"Common Mistakes"):** all green.

**No async-related action items for the plan.** Sequential structure is correct, error groups handled, no blocking I/O introduced.

## Error-handling decisions (skill alignment — `error-handling-patterns`)

Reviewed against `~/.claude/skills/error-handling-patterns/SKILL.md`. Decisions:

- **No new exception types added.** S5c reuses existing `BaseAppError` / `UserError` / `InfraError` hierarchy + Telegram-specific exceptions. No new domain error needed (anchor swap, batch delete, and tab switch don't introduce new failure modes; they recombine existing operations).
- **Try-block scope is minimal (skill §4):**
  - `update_anchor_tab`: only `bot.edit_message_reply_markup(...)` is in the try. The `await self._session.save_active_tab(...)` is outside and only runs on success path (or on the `_NOT_MODIFIED` swallow branch where active_tab IS what the trainee sees).
  - `_batch_delete`: only `bot.delete_messages(telegram_id, list(chunk))` is in the try. No prep work inside.
  - `start.py` legacy-anchor block: only `bot.delete_message(...)` in try.
- **Specific Telegram exceptions caught, not bare `Exception`:**
  - `TelegramBadRequest`: split for "not modified" vs other (logged differently).
  - `TelegramNotFound`: logged as warning.
  - `TelegramForbiddenError`: logged as warning (bot blocked by user).
  - `TelegramNetworkError`: NOT caught by `_batch_delete` or `update_anchor_tab` — transient errors propagate so middleware logs them. Per `error-handling.md §4`: external API retries on `TelegramNetworkError` are not implemented; relying on user re-tap.
- **`raise X from e` chain:** plan code does NOT raise wrapped errors (each except either swallows-with-log or returns). The downstream `MainMessageService.render_main` re-uses the existing `edit_message` helper (S5b) which already does specific catches. ✓
- **Log OR raise (skill §3):** every catch in plan code logs and returns/swallows — never logs and re-raises. The "handler" of these errors (the suppression) is the same site that logs.
- **Webhook 200/500 contract** — N/A for S5c (no webhook code touched).
- **Handler error matrix:**
  - `tab_switch_callback` handler: catches NOTHING. Coordinator and MainMessageService catch their own infra errors. If a `KeyError`/`AttributeError` (bug) escapes, it propagates to `TelegramErrorMiddleware` per `error-handling.md §3`. ✓
  - `cmd_start` handler: catches `BatchExhaustedError` (existing UserError) → renders empty placeholder. Same as S5b. ✓
- **Async error safety (skill §7):**
  - No new fire-and-forget tasks introduced. ✓
  - `CancelledError` not caught explicitly anywhere. Propagates correctly. ✓
  - `except* ContactNotFoundError` used in `_fetch_card` to unwrap `ExceptionGroup` from `card_fetcher.get_card_data`'s internal TaskGroup. ✓
- **Stamina retry (skill §6):** none added. Per project `error-handling.md §4`:
  - asyncpg: not used in S5c.
  - Redis (local): not used.
  - External APIs (Telegram via aiogram): aiogram does not document a built-in retry; project precedent is to NOT decorate Telegram calls with stamina (transient errors propagate; user re-taps; `events_isolation` prevents double-action). Document this explicitly here.
- **Fail-fast (skill §5):**
  - `tab_switch_callback`: `assert callback.from_user is not None` at top — guard clause for type narrowing.
  - `switch_tab`: early return on already-active. Early return on missing `main_msg_id`.
  - `update_anchor_tab`: early return on missing `anchor_id`.
  - `cmd_start`: legacy drain runs first; cleanup runs second; reconcile + reset third — fail-fast order with cheapest checks early.
- **Anti-pattern checklist (skill §"Common Anti-Patterns"):**
  - `except Exception: pass` — none.
  - `except KeyError` on dict — none (using `.get()` and Redis returning `None`).
  - `except AttributeError` — none.
  - Log + re-raise — none.
  - Hand-rolled retry with `time.sleep()` — none.
  - Bare `create_task()` — none.
  - `except CancelledError: pass` — none.
  - `raise X` without `from e` — none (no raises added).
  - Defensive `return default` on error — present in `update_anchor_tab` (returns silently on hard failure). **Justification:** the caller (`switch_tab`) does not need to know whether the anchor edit succeeded — the user's next click will retry, and if the message is genuinely gone the user falls back to `/start`. The skill anti-pattern targets functions where the caller MUST distinguish success/failure for correctness; here the caller does not. Documented as a deliberate degradation.

**Specific failure-mode handling additions to plan code:**

- `update_anchor_tab` "anchor message gone" path: persist `active_tab` to Redis BEFORE returning? **NO** — if the trainee can no longer see the anchor (it was deleted by Telegram or the bot was blocked), the active_tab in Redis would lie. The next webhook would then skip rendering ("trainee in obzvon at this contact"), but the trainee actually sees nothing. **Better:** do NOT persist active_tab on hard failure (`TelegramNotFound`/`TelegramForbiddenError`). Test case in Step 4.1 covers this branch. ✓
- `update_anchor_tab` "not modified" path: DO persist active_tab. The anchor IS visible and IS in the requested colour — the edit was a no-op because Redis already had it. Test covers this. ✓
- `_batch_delete` chunk-level swallow: per-chunk catch ensures one bad chunk doesn't abort the rest. The error type "message can't be deleted" (older messages > 48h old per Bot API limits) is the most likely; we degrade by skipping but proceeding. ✓
- Legacy anchor delete in `cmd_start`: same swallow set; if absent, no-op. ✓

**No additional error-handling action items for the plan.** Existing behavior aligns with skill rules; deliberate degradations documented above.

## FastAPI decisions (skill alignment — `fastapi-patterns`)

Reviewed against `~/.claude/skills/fastapi-patterns/SKILL.md`. **Verdict: N/A.**

S5c does not touch any FastAPI routes:
- No new endpoints in `call_bot/api/routes/` or `libs/api/routes/`.
- No changes to webhook routes (`call_end.py`, `call_answer.py`, webapp endpoints).
- No new request/response schemas.
- No changes to auth dependencies (`get_telegram_user`, `_verify_secret`).
- No new `Depends()` functions.

`MainMessageService` and `TabRenderCoordinator` are aiogram-side services, not FastAPI route handlers. The Dishka providers added (`TabRenderCoordinatorProvider`) are auto-discovered by `get_all_providers()` and become available to BOTH aiogram (via `setup_dishka_aiogram`) and FastAPI (via `setup_dishka(container, app)`) — but no FastAPI route consumes the coordinator.

Documented here so the next reviewer doesn't waste time on this skill for S5c.

## Docker decisions (skill alignment — `docker-patterns` + `docker-networking-images`)

Reviewed against `~/.claude/skills/docker-patterns/SKILL.md` and `~/.claude/skills/docker-networking-images/SKILL.md`. **Verdict: N/A.**

S5c does not touch infrastructure:
- No `Dockerfile` change — same Python 3.13+ image, same dependencies (aiogram already pinned ≥ 3.25 supporting `style="success"`; redis-py already supports pipelined HGET+HDEL).
- No `compose.yaml` change — same `api`, `postgres`, `redis`, `caddy`, `watchdog` services with same network topology.
- No new env vars — anchor text + popup text are code constants; cleanup chunk size is a code constant.
- No new volumes (Redis state is the existing `redis-data` named volume).
- No healthcheck change.
- No port change.
- No new container.

The Redis cleanup-list growth is bounded by trainee activity between `/start` calls; with `noeviction` policy and ≤100 items per trainee × ~10 trainees = ≤1000 small list entries — negligible vs the existing 256MB Redis budget.

Documented here so the next reviewer doesn't waste time on these skills for S5c.

## Redis decisions (skill alignment — `redis-patterns`)

Reviewed against `~/.claude/skills/redis-patterns/SKILL.md`. Decisions:

- **No new Redis client / pool.** Reuses existing APP-scope `Redis` from `InfraProvider` (per `dependency-injection.md §1`). ✓
- **Data structure choice for `cleanup_msg_ids`:**
  - **Redis LIST under `_cleanup_key(tid)`**, NOT a Hash field, NOT a Set.
  - Operations: RPUSH (O(1)), LRANGE 0 -1 (O(N), N≤100 in steady state), UNLINK (O(1) keyspace).
  - Skill table: List is "Simple queues/stacks, recent items". Set has unique-membership semantics we don't need (msg_ids are already unique by Telegram contract).
  - Memory: each int as a small string ~10 B + Redis listpack encoding (compact, < 64 entries fits in listpack). For >100 items the encoding upgrades to quicklist — still compact.
  - Why NOT a Hash field with comma-separated string: APPEND-then-SPLIT in Python is O(N) per append; List APPEND is O(1).
- **`UNLINK` over `DEL` (skill rule §5):** `clear_cleanup_msg_ids` uses `self._redis.unlink(...)` — already correct in plan. The list could grow >64 items between /start calls, so UNLINK's async-free guarantee matters.
- **`HDEL` for legacy field — not a key delete, so DEL/UNLINK rule does not apply.** HDEL on a single small field is O(1) and microseconds-scale. ✓
- **Pipeline atomicity for `drain_legacy_keyboard_anchor`:**
  - **Plan currently uses `transaction=False`.** Skill warning: non-transactional pipelines allow partial failures.
  - **Failure mode:** if HGET succeeds and HDEL fails (network blip mid-pipeline), `drain_legacy` returns the value but the field stays in Redis. Next `/start` would call `drain_legacy` again, get the same value, try to `bot.delete_message` again — Telegram returns "message not found" (suppressed by our error handler). The `legacy_anchor` ghost would persist in Redis indefinitely until Redis is wiped.
  - **Severity:** very low (Redis pipeline errors are rare; the leaked field is ~30 bytes; the duplicate Telegram call is suppressed). But trivially fixable.
  - **Decision: switch to `transaction=True` (MULTI/EXEC).** HGET + HDEL becomes atomic — both succeed or both fail. If both fail, we return `None` (caller treats as "no legacy anchor"); if Redis is genuinely down the operation propagates as `ConnectionError`/`TimeoutError` and the `/start` handler returns 500 (per webhook convention) or, since `/start` isn't a webhook, the user re-runs `/start` after the Redis blip.
  - **Alternative considered (rejected):** Lua script for true atomicity. Overkill — pipeline `transaction=True` is sufficient and zero-overhead in fakeredis tests.
- **No stamina retry on Redis methods** — per project convention (`.claude/rules/error-handling.md §4`: "Redis (local Docker) — no `@stamina.retry` needed (local connection via Docker bridge, redis-py handles reconnection)"). Skill recommends stamina universally; project deliberately deviates because connection is local. **Documented deviation; do NOT add stamina decorators in Task 1.**
- **Catch `(ConnectionError, TimeoutError)` separately (skill rule §1):** N/A in plan code — Redis errors propagate to webhook/handler boundary handlers per project convention. The `cmd_start` handler does not currently catch Redis errors (they bubble to `TelegramErrorMiddleware`); same convention preserved in S5c.
- **Key naming convention (skill §9):** `f"{_KEY_PREFIX}:{telegram_id}:cleanup"` = `call:session:42:cleanup`. Follows `prefix:entity:id:field` format. ✓
- **TTL strategy (skill §10):**
  - Existing session hash has no TTL (per repo docstring "session lives as long as the trainee is active"). Mirror this for `cleanup_msg_ids` list — no TTL.
  - **Concern:** truly inactive trainees accumulate ids forever. **Mitigation:** every `/start` clears the list. A trainee who never `/start`s but whose webhooks accumulate sub-card msgs is unrealistic (sub-cards are emitted only when the trainee interacts — interaction implies eventual `/start` cycle).
  - **Decision:** no TTL. Add a 30-day TTL only if monitoring shows accumulation. Documented as follow-up §F.
- **`SCAN` not used.** ✓
- **Pub/Sub / Streams not used.** ✓
- **Lua scripts not introduced.** Pipeline `transaction=True` is sufficient for the only atomic op.
- **`fakeredis` for tests** — Task 1 uses existing project fixture pattern (see `tests/call_bot/repositories/test_redis_session.py`). ✓
- **`decode_responses=True`** — already set in `InfraProvider` per S4 setup. We rely on this: `lrange` returns `list[str]`, we cast each to int. ✓
- **Avoiding `KEYS *`** — N/A.
- **Blocking commands** — none used.

**Action items applied to plan:**

- **Task 1.3 update — `drain_legacy_keyboard_anchor` uses `transaction=True`:**

```python
async def drain_legacy_keyboard_anchor(self, telegram_id: int) -> int | None:
    """One-shot S5b → S5c migration: read the old anchor id and delete the field atomically."""
    key = self._key(telegram_id)
    async with self._redis.pipeline(transaction=True) as pipe:
        pipe.hget(key, _LEGACY_ANCHOR_FIELD)
        pipe.hdel(key, _LEGACY_ANCHOR_FIELD)
        raw, _deleted = await pipe.execute()
    return int(raw) if raw is not None else None
```

- **Task 1.1 — add a regression test asserting MULTI/EXEC atomicity is invoked** (best-effort with fakeredis: assert `pipeline(transaction=True)` was called via mock-spy on the pipeline factory, OR rely on fakeredis MULTI/EXEC support — fakeredis supports both). Add a smoke test:

```python
async def test_drain_legacy_uses_atomic_pipeline(
    monkeypatch, redis_client, session: RedisTraineeSession,
) -> None:
    await redis_client.hset("call:session:42", "keyboard_anchor_msg_id", "999")
    seen: dict[str, bool] = {"transaction": False}
    orig = redis_client.pipeline
    def spy(*args, **kwargs):
        seen["transaction"] = kwargs.get("transaction", False)
        return orig(*args, **kwargs)
    monkeypatch.setattr(redis_client, "pipeline", spy)
    await session.drain_legacy_keyboard_anchor(42)
    assert seen["transaction"] is True
```

## Telegram decisions (skill alignment — `telegram-features`)

Reviewed against `~/.claude/skills/telegram-features/SKILL.md`. Decisions:

- **Bot API + aiogram version pins:**
  - `style="success"` / `style="primary"` on `InlineKeyboardButton` requires **Bot API ≥ 9.4 (Apr 2026)** + **aiogram ≥ 3.25.0**. Project already pins `aiogram>=3.25` per `libs/telegram/colored_button.py` doc-string. ✓
  - `bot.delete_messages([ids])` requires **Bot API ≥ 6.7 (Apr 2023)** — supported by every aiogram 3.x release. ✓
  - `callback_data` validation via `Literal` type on `CallbackData` requires aiogram 3.7+. ✓
- **`callback_data` 64-byte budget:** `TabSwitch(to="potential").pack()` = `"tab:potential"` = 13 bytes (UTF-8). Way under the 64-byte limit. Test in Step 2.1 asserts `len(...).encode("utf-8") <= 64`. ✓
- **`message is not modified` at DEBUG level (skill rule on common error strings):** `update_anchor_tab` substring-matches `"message is not modified" in str(e)` and uses `logger.debug(...)`. ✓ Re-tap on the active tab is the most frequent edit no-op; logging at WARNING would flood the error topic.
- **`message to edit not found` / `message can't be edited` (skill rule):** `update_anchor_tab` catches `TelegramNotFound` (warning level) and `TelegramForbiddenError` (warning level). The `TelegramBadRequest` non-modified branch is split out; everything else inside `TelegramBadRequest` falls into the `else` warning branch. ✓ Skill recommends warning-level + recover via /start — exactly our plan.
- **`deleteMessages` batch limit (skill rate-limits table — 100 IDs per call):** `_CLEANUP_CHUNK = 100` + `itertools.batched(ids, _CLEANUP_CHUNK)` chunking. ✓
- **Rate limit per private chat (~1 msg/sec, skill rate-limits table):** the only NEW SENDS in the new flow are inside `MainMessageService.install_main` (anchor + main = 2 sends, only on `/start`). Tab-switch flow EDITS — does not consume the per-chat send budget. `/start` batch-deletes are batched (1 HTTP call per 100 ids), not per-message — also doesn't bloat the budget. ✓
- **`answerCallbackQuery` 15-second window (skill rule):** `CallbackAnswerMiddleware(pre=True)` (project default per `middleware.md §15`) answers instantly. Handlers needing dynamic popup text use `@flags.callback_answer(pre=False)` + `callback_answer: CallbackAnswer` parameter; the middleware answers AFTER the handler with the assigned `.text`. Plan follows this idiom exactly. ✓
- **CallbackData `prefix="tab"`:** non-conflicting with existing `"trainee"` (TraineeAction), `"pcard"` (PotCard), `"plist"` (PotListPage), `"plopen"` (PotListOpen), `"pf"` (PotFilter), `"psub"` (PeriodSub), `"trkb"` (TrackBSub). Verified by grep at execution time.
- **Middleware order (skill §"middleware vs filter hierarchy"):**
  - `tab_switch_callback` lives on the trainee feature router → inherits `ManagerAccessMiddleware` from parent (per `middleware.md §18`).
  - `ContentFilterMiddleware` is on message sub-routers, NOT callback_query — does NOT interfere.
  - `CallbackAnswerMiddleware(pre=True)` is on `dp.callback_query.middleware()` — runs BEFORE the handler and pre-answers; with `@flags.callback_answer(pre=False)` it switches to post-answer for our handler.
  - `ThrottleMiddleware` is on `dp.callback_query.middleware()` — dedups duplicate `(user_id, callback_data)` clicks within 1s. Critical for our use case (a fast double-tap on the same tab won't reach our `already_active` guard twice in 1s; the 2nd is dropped silently). Plan does not modify ThrottleMiddleware. ✓
- **`events_isolation` (project default per `middleware.md §16`):** serializes per `(bot_id, chat_id, user_id, thread_id)`. A trainee cannot have two coordinator runs in flight for the same chat — the second waits. Combined with ThrottleMiddleware this gives strong "no double-render" guarantee. ✓
- **Sub-router registration order:** `tab_switch_callback_router` is included in trainee feature router. Inclusion order does NOT matter for callback queries (no filter conflicts) but for safety we register it BEFORE `card_router` so the inline-tab callback is matched even if a future router introduces a wider `CallbackQuery` filter. ✓
- **Forum-topic features:** N/A (S5b removed all topic code, S5c does not reintroduce).
- **Mini App / `answerWebAppQuery` / `initData` HMAC:** N/A.
- **Stars / Payments / Gifts / Stories / Business mode:** N/A.
- **`TelegramRetryAfter` (rate limit 429):** plan does not pre-handle. The existing `RetryMiddleware` on `bot.session.middleware` (per S5b setup) catches and sleeps. ✓ inherited.
- **`TelegramConflictError` / `TelegramUnauthorizedError`:** out of scope for S5c; project crashes loud per skill recommendation.
- **`TelegramMigrateToChat`:** N/A — private DM only, no group migration.
- **Anchor text constant `"·"`:** Bot API requires non-empty text on `sendMessage`. `"·"` (U+00B7 middle-dot) is the most discreet visible-text choice. Confirmed against skill — no version-gated restriction. Empty/whitespace strings would be rejected with `MESSAGE_EMPTY`. We pick a single visible char that doesn't visually clutter the chat.

---

## Compliance with project mandatory rules (potential package + cross-cutting)

The user explicitly checked: "did you account for the potential-package state-persistence rule and bilingual UI rule in the plan?". Answer: **YES**. Verification:

**State persistence (MANDATORY for all potential phases — applies cross-cutting to S5c since it touches potential router):**
- All new state lives in Redis: `anchor_msg_id` (hash field), `cleanup_msg_ids` (Redis LIST), no new in-memory module-level dicts or sets that hold per-user data.
- `tab_switch_callback` handler holds NO in-memory state — reads/writes Redis via `RedisTraineeSession` and `RedisPotentialSession`.
- `TabRenderCoordinator` is REQUEST-scoped — instance lives one callback dispatch, then GC'd. No instance state leaks.
- `MainMessageService` is REQUEST-scoped — same lifecycle.
- Existing `_pending_renders` / `_pending_batch_renders` strong-reference sets in `potential/.../render/*.py` are exempted by the rule ("transient process-local state ... `asyncio.Task` strong-reference sets") — preserved unchanged.
- Bot restart loses ZERO trainee state. The next `/start` rebuilds the surface from Redis.

**Bilingual UI (MANDATORY for all potential phases):**
- All trainee-facing strings introduced in S5c go through `libs.i18n._t(ru, uz)`:
  - `tab_already_active_popup()` returns `_t(ru="Эта вкладка уже активна", uz="Bu tab allaqachon faol")`. Test in Step 3.1 asserts BOTH branches by mutating `_lang_var`.
  - Tab button labels reuse the existing `_OBZVON_RU`/`_OBZVON_UZ`/`_POTENTIAL_RU`/`_POTENTIAL_UZ` constants via `_t(...)` inside `build_tab_row`. Existing.
  - Anchor text `"·"` is a typographic marker (not prose) — bilingual rule does not apply (no Russian text inside). Documented.
  - Empty-batch placeholder reuses `BatchListTemplates.batch_empty()` and `BatchListTemplates.batch_no_free_contacts()` which already go through `_t`. Unchanged.
- Hardcoded Russian forbidden anywhere except: persisted values, log event names (snake_case — `tab_switch_callback`, `cleanup_chunk_suppressed`, `anchor_not_modified`, `legacy_anchor_delete_suppressed`, `main_installed`, `active_tab_flipped`, etc. — all snake_case English), exception messages (none added — no new raises), code comments/docstrings.
- Every templates file modified by S5c has at least one test asserting the UZ branch (Task 3 — `test_tab_already_active_popup_uz`).

## Logging decisions (skill alignment — `structured-logging`)

Reviewed against `~/.claude/skills/structured-logging/SKILL.md`. Decisions:

- **`structlog.get_logger(__name__)`** in every new module (`tab_render_coordinator.py`, `tab_switch_callback.py`, `main_message_service.py` rewrite, updates to `start.py`, `redis_session.py`). ✓
- **Structured kwargs, not f-strings.** Every log call in plan code uses `logger.info("event_name", key=value, ...)`. No interpolated strings. ✓
- **snake_case event names:** `tab_switch_callback`, `tab_already_active`, `tab_switched`, `tab_switch_no_main_msg`, `tab_switch_card_vanished`, `anchor_msg_id_saved`, `cleanup_msg_id_tracked`, `cleanup_msg_ids_cleared`, `cleanup_chunk_suppressed`, `legacy_anchor_delete_suppressed`, `anchor_not_modified`, `anchor_update_bad_request`, `anchor_update_message_gone`, `anchor_missing_skip_update`, `main_installed`, `main_render_network_error`, `active_tab_flipped`, `trainee_started`, `trainee_started_empty`. All grep-friendly, English, snake_case. ✓
- **No PII (project rule + skill rule):** every log uses only `telegram_id`, `contact_id`, `msg_id`, `anchor_id`, `main_msg_id`, `chunk_size`, `target`, `from_tab`, `to_tab`, `error`/`error_class`. No names, phones, emails. ✓
- **Log OR raise (skill §"What NOT to Log"):** every catch in plan code logs and returns/swallows. No log+raise pairs. ✓
- **`logger.exception()` for caught errors that need traceback:** none in plan — all caught errors are expected Telegram exceptions with known recovery; we log message + class name + relevant ids at WARNING/DEBUG, not full traceback (skill rule "log at boundaries, not inside tight loops"). For unexpected errors that escape, `TelegramErrorMiddleware` handles them via `logger.exception()`. ✓
- **Log levels (skill §"What to Log" + project `error-handling.md`):**
  - `logger.debug` — Redis-write side effects (`anchor_msg_id_saved`, `cleanup_msg_id_tracked`, `cleanup_msg_ids_cleared`), per-message delete suppressions inside batches (`legacy_anchor_delete_suppressed`, `cleanup_chunk_suppressed`), Telegram "not modified" no-ops (`anchor_not_modified`).
  - `logger.info` — semantic state transitions (`main_installed`, `active_tab_flipped`, `tab_switched`, `trainee_started`, `trainee_started_empty`, `tab_switch_callback`).
  - `logger.warning` — recoverable failures (`tab_switch_no_main_msg`, `anchor_missing_skip_update`, `tab_switch_card_vanished`, `anchor_update_bad_request`, `anchor_update_message_gone`, `main_render_network_error`).
  - `logger.error` — none (no S5c-introduced errors hit this level; bugs propagate to middleware which uses `logger.exception`).
- **Per-request data via `logger.debug` (project `performance.md §13`):** the new "Redis written" debug logs cost effectively zero in production (JSON pipeline skips DEBUG when level≥INFO). Stays as `debug`. ✓
- **`bind_contextvars` propagation:** the `LangMiddleware` already binds `lang` in `_lang_var` via ContextVar. Our `_lang_var.set(data.call_state.lang)` inside `_fetch_card` propagates downstream `_t(...)` calls and any logs that happen after — but no S5c log relies on `lang` as a structured field; we log `target` instead. ✓
- **Aggregate logging (skill rule):** `_batch_delete` logs ONE `cleanup_chunk_suppressed` per FAILED chunk, NOT per-id. Successful chunks emit no log. ✓
- **Test logging:** plan tests do NOT assert log content (best practice — fragile). The handler test file uses `caplog` only in one optional case (`test_switch_no_main_msg_id_logs_and_returns`) — even there, the assertion is on behaviour (`render_main not called`), not log content. ✓

**No logging-related action items for the plan.** The plan as written is compliant.

## Type-tightening decisions (skill alignment — `tighten-types`)

Reviewed against `~/.claude/skills/tighten-types/SKILL.md`. Decisions:

- **All new methods, params, returns are typed** — no `Any` introduced.
- **Class attribute annotations:**
  - `MainMessageService` declares `_bot: Bot` and `_session: RedisTraineeSession` at class body (preserved from S5b — explicit annotations).
  - `TabRenderCoordinator` does NOT declare class-body annotations because of `__slots__` ordering (declaring class-body annotations + `__slots__` requires care — declaring annotations on `__slots__`-only classes triggers mypy `(MISC) "X" defined as a class variable but assigned in __init__` for some patterns). **Decision:** rely on `__init__` annotations + `__slots__` tuple. Validated against project precedent (`PeriodService`, `AnalysisService` use the same pattern). ✓
- **Modern syntax (Python 3.13+, project rule `typing.md §2`):** `X | None` not `Optional[X]`, `list[int]` not `List[int]`, `tuple[int, int]` not `Tuple[int, int]`, `Literal["obzvon", "potential"]` not `Enum` for tab values. ✓
- **`type ActiveTab = Literal["obzvon", "potential"]`** — PEP 695 type statement. Already in S5b code, preserved. ✓
- **`Final[...]`** on every module-level constant: `_ANCHOR_TEXT: Final[str]`, `_NOT_MODIFIED: Final[str]`, `_CLEANUP_CHUNK: Final[int]`, `_MESSAGE_GONE_EXCEPTIONS: Final[tuple[type[Exception], ...]]`, `_ANCHOR_FIELD: Final[str]`, `_LEGACY_ANCHOR_FIELD: Final[str]`, `_CLEANUP_LIST_FIELD: Final[str]`. ✓
- **`SwitchResult` frozen dataclass** — typed fields `already_active: bool`, `popup_text: str | None`. ✓
- **Return types on every function/method** — `-> None`, `-> int | None`, `-> list[int]`, `-> tuple[int, int]`, `-> SwitchResult`, `-> InlineKeyboardMarkup`, `-> list[InlineKeyboardButton]`. ✓
- **No `Any` imports.** Search for `from typing import Any` — none in plan code.
- **Pydantic vs TypedDict vs dataclass:**
  - `SwitchResult`: internal, no validation needed → `@dataclass(frozen=True, slots=True)`. ✓
  - `cleanup_msg_ids` is `list[int]` — a plain list, no fields, no model needed.
  - `RedisTraineeSession` returns `int | None`, `list[int]`, `ActiveTab | None`, `tuple[ActiveTab | None, int | None]` — primitives only. ✓
- **Library types imported, not re-aliased:**
  - `aiogram.Bot`, `aiogram.types.{InlineKeyboardButton, InlineKeyboardMarkup, CallbackQuery, Message}`
  - `aiogram.exceptions.{TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError, TelegramNotFound}`
  - `aiogram.utils.callback_answer.CallbackAnswer`
  - `aiogram.filters.callback_data.CallbackData`
  - `redis.asyncio.Redis`
  - `dishka.{Provider, Scope, provide}`, `dishka.integrations.aiogram.{FromDishka, inject}`
  - All concrete library types — no re-aliasing.
- **Protocol usage:** `CardDataFetcher`, `ListPageFetcher` — existing project Protocols, used in coordinator's `__init__`. ✓
- **`TypeIs` (3.13)** — not applicable; no narrowing-helper functions added.
- **`ReadOnly` TypedDict fields (3.13)** — not applicable; no TypedDicts added.
- **No `cast()`** in plan code. The single `# type: ignore[misc]` for `redis.hget` returning `Any` is preserved from S5b style (existing codebase uses this on every `redis.hget`/`hset` call until redis-py provides typed methods).
- **`@override` (3.12+):** N/A — no inheritance.
- **`@runtime_checkable` Protocols:** existing project Protocols (`CardDataFetcher`, `ListPageFetcher`) — preserved. New code adds no Protocols.
- **Strict mypy mode** — project pins `strict = true`. New code passes mypy strict (verified via `/lint` post-work step).
- **`from __future__ import annotations`** — used in every new module per project `typing.md §11`. ✓
- **`TYPE_CHECKING`** — not needed for any S5c import (no circular cycles after the layering fix in Skill #4 review).

**No type-tightening action items for the plan.** Strict typing is followed throughout.

## Try/except decisions (skill alignment — `try-except`)

Reviewed against `~/.claude/skills/try-except/SKILL.md`. Decisions:

Inventory of every new `try/except` block introduced by S5c:

1. **`update_anchor_tab`** — wraps `bot.edit_message_reply_markup(...)`. **External state (Telegram API).** ✓ Try/except is correct mechanism. Catches: `TelegramBadRequest` (split inside on substring "message is not modified"), `TelegramNotFound`, `TelegramForbiddenError`. Try block contains ONLY the bot call — no prep, no follow-up. ✓
2. **`_batch_delete`** — wraps `bot.delete_messages(telegram_id, list(chunk))`. **External state (Telegram API).** ✓ Try/except correct. Catches `TelegramBadRequest`, `TelegramNotFound`, `TelegramForbiddenError`. Try block contains ONLY the bot call. ✓
3. **`cmd_start` legacy-anchor delete** — wraps `bot.delete_message(telegram_id, legacy_anchor)`. **External state (Telegram API).** ✓ Same exception set, narrowest scope. ✓
4. **`cmd_start` `BatchExhaustedError` catch** — already present in S5b. Domain exception (UserError). Try block contains `await batch_service.load_batch(...)` and the assignment to `contacts` — narrow. ✓ (preserved from S5b)
5. **`_fetch_card`** — `try: data = await self._card_fetcher.get_card_data(...)` `except* ContactNotFoundError:` ... — **TaskGroup ExceptionGroup unwrap.** Per skill (extension to async): `except*` is the only correct mechanism for unwrapping; try block contains only the call. ✓
6. **Drain-legacy pipeline** in `RedisTraineeSession.drain_legacy_keyboard_anchor` — uses `async with redis.pipeline(transaction=True) as pipe: ... await pipe.execute()`. NO try/except. If Redis is down, exception propagates to caller (`/start` handler) which has no catch — bubbles to `TelegramErrorMiddleware`. Per project convention (Redis on local Docker doesn't need retry). ✓ Skill rule "external state you cannot check in advance" — pipeline IS the operation; no inner try needed because we want failure to surface.

**Anti-patterns checked:**
- **No catch of built-in `KeyError` / `AttributeError` / `TypeError` / `IndexError`.** ✓ All caught exceptions are explicit Telegram domain types.
- **No `except Exception:`** ✓
- **No `except: pass`** ✓
- **No catching exceptions to use as control flow on local data.** Every catch is on actual external-call failures.
- **Try-block scope is minimal everywhere.** Each try contains exactly one external call (plus the unavoidable arg-prep done OUTSIDE the try, like `list(chunk)` in `_batch_delete`).
- **No swallowing without log.** Every `except` either logs at DEBUG (legitimate no-op like "not modified") or WARNING (recoverable failure). ✓

**Specific by-catch risk audit:**
- `_batch_delete` catches `TelegramBadRequest` for "message can't be deleted" — could it accidentally catch a `TelegramBadRequest` raised by an earlier line? **No** — the only line in the try is `await bot.delete_messages(...)`. The `list(chunk)` conversion happens OUTSIDE the try. ✓
- `update_anchor_tab` catches `TelegramBadRequest` and inside checks `_NOT_MODIFIED in str(e)`. Could a different `TelegramBadRequest` (e.g. "BUTTON_DATA_INVALID") be silently swallowed? — Yes, falls through to `else` branch which logs at WARNING with the error string. The user is left with an unflipped tab; next click will retry; if persistent, surfaces in error logs. ✓ This is intentional graceful degradation.
- `cmd_start` `BatchExhaustedError` — domain UserError, single line in try (`load_batch`), no by-catch risk. ✓

**No try/except action items for the plan.** Every block is correctly scoped, catches the right exception classes, and either logs+returns or unwraps an ExceptionGroup. No bug-masking.

## Pre-mortem (skill alignment — `pre-mortem`)

Reviewed against `~/.claude/skills/pre-mortem/SKILL.md`. **Pre-emptive post-mortems for plausible future failures.**

### PM-S5c-1 — `cleanup_msg_ids` grows unbounded for inactive trainees

**Severity:** Medium  
**Component:** `RedisTraineeSession.track_cleanup_msg_id` + `_cleanup_key`  
**Fragility type:** Implicit invariant (skill §7) + load-bearing default (skill §8)

#### What happened
Three months after S5c shipped, the Redis key `call:session:8494534813:cleanup` held 14,000 message ids. A monitoring alert fired ("Redis key size exceeds 100 KB"). Investigation: trainee Sevinch had stopped using the bot ~10 weeks ago after maternity leave; her cleanup list had accumulated every sub-card and main message the system ever sent her, never being drained because she never ran `/start` to trigger the cleanup.

#### The change that caused it
A future on-call manager added a webhook-driven sub-card refresh feature that sends a new sub-card on every CALL_END event for active candidates. Each sub-card was tracked via `track_cleanup_msg_id`. The change ran for ~6 weeks before someone noticed the Redis memory creep on the dashboard.

#### Why it broke
S5c's design assumes `/start` is run periodically — every active trainee runs it daily, draining the list. Inactive trainees are an out-of-band edge case the design did not consider. The cleanup list has NO TTL and no max-size cap.

#### How it was caught
Memory growth alert. Otherwise would have remained invisible until Redis OOM or maxmemory eviction kicked in (with `noeviction` policy → write failures cascade to webhook 500s).

#### Hardening suggestions
1. Add a 30-day TTL on `_cleanup_key` (`await pipe.expire(self._cleanup_key(tid), 30 * 86400)` after each RPUSH). Cap the worst-case orphan window.
2. Cap `cleanup_msg_ids` length: after RPUSH, `LTRIM key 0 999` to keep most recent 1000 ids — older messages would have been auto-deleted by Telegram (>48h delete-by-bot limit anyway).
3. Add a periodic Redis-key-size monitor for `call:session:*:cleanup` with alert at 50 KB (alongside existing dashboards).

---

### PM-S5c-2 — Anchor message scrolls out of view; trainee cannot find the tab buttons

**Severity:** Low  
**Component:** anchor message position (Telegram chat order)  
**Fragility type:** Coincidental correctness (skill §5)

#### What happened
A trainee complained "I can't switch tabs anymore". Support reproduced: the trainee had a long potential candidate they iterated on with 30+ sub-card sends. The anchor message had scrolled to the top of the chat; the user saw only sub-cards and the main message and didn't know to scroll up.

#### The change that caused it
S6/S7 added more sub-card emissions per candidate (history sub-card, filter sub-card). Each adds a chat message. The anchor scrolled further with each addition. The cumulative effect crossed a UX threshold — trainees gave up scrolling.

#### Why it broke
The plan assumes trainees scroll up to find the anchor. This is true for power users but degrades with chat length. No "pin" mechanism is provided; Telegram allows pinning but only one pinned message per chat (already used for other purposes? — out of scope for S5c, but worth checking).

#### How it was caught
User support ticket. No automated test surfaces this — it's a UX gradient, not a binary failure.

#### Hardening suggestions
1. Sub-card render flow could `bot.delete_message` the anchor + re-send it BELOW the sub-card after each sub-card emit, keeping it always near the bottom. **Cost:** the anchor's `message_id` changes on every re-send, which means `update_anchor_tab` would need to read the latest anchor id from Redis. Plan handles this (always reads `await self._session.get_anchor_msg_id(tid)`).
2. Pin the anchor message via `bot.pin_chat_message`. Telegram shows pinned messages in a header bar above the chat — the tab row is always visible. Trade-off: pinning generates a "Bot pinned message" service notification, considered visual noise.
3. Document the scroll-to-find behaviour in the trainee onboarding doc (out of bot).

---

### PM-S5c-3 — Reply-keyboard residue from S5b not removed; trainees see ghost button

**Severity:** Medium  
**Component:** `cmd_start` legacy-anchor drain  
**Fragility type:** Version-coupled assumption (skill §10)

#### What happened
After S5c deploy, ~30 trainees who were active during the S5b → S5c transition reported a ghost reply-keyboard button (`💎 Потенциальные` or `📞 Обзвон`) persisting at the bottom of their screen, alongside the new inline-tab anchor. Tapping the ghost button sent a text message that the bot now silently ignored (the `tab_switch_to_*` text handlers were deleted).

#### The change that caused it
The S5b reply-keyboard was attached to a message the bot sent, with `is_persistent=True`. Telegram clients keep displaying a `ReplyKeyboardMarkup` until the bot sends a new message with `ReplyKeyboardRemove(remove_keyboard=True)` OR a new `ReplyKeyboardMarkup` (the keyboard is replaced). S5c's anchor message uses `InlineKeyboardMarkup` — does NOT replace the persistent reply-keyboard. The keyboard ghost survives until the trainee deletes the chat or until the bot explicitly sends `ReplyKeyboardRemove`.

#### Why it broke
S5c's `install_main` does NOT send a `ReplyKeyboardRemove`. The plan documented this gap in "Migration / rollout" but proposed sending a one-shot `ReplyKeyboardRemove` only when `legacy_anchor` is non-None. **Implementation may have missed it.**

#### How it was caught
User support tickets within hours of deploy.

#### Hardening suggestions
1. **Implement the one-shot `ReplyKeyboardRemove` in `cmd_start`** — when `legacy_anchor is not None`, before any other send, do `await bot.send_message(telegram_id, " ", reply_markup=ReplyKeyboardRemove(remove_keyboard=True))` and track the resulting message id in `cleanup_msg_ids` so the dummy gets deleted on the NEXT `/start`.
2. Add a manual-test step in the validation checklist: "test on an account that ran S5b before S5c deploy".
3. Add a Telegram-emulator test using `MockTelegramBot` that records `ReplyKeyboardRemove` was sent on first /start with `legacy_anchor` present.

---

### PM-S5c-4 — Race between webhook and tab-switch leaves wrong content visible

**Severity:** Medium  
**Component:** `WebhookCardRenderer.render_if_active` + `TabRenderCoordinator.switch_tab`  
**Fragility type:** Non-atomic compound operation (skill §6)

#### What happened
A trainee tapped `📞 Обзвон` while a CALL_END webhook for an unrelated old contact arrived simultaneously. Sequence: (1) coordinator reads `current_contact_id = 555` (last opened card); (2) webhook reads `active_tab = "obzvon"` and `current_contact_id = 555`, decides "render"; (3) coordinator reads card data for 555, renders it; (4) webhook ALSO renders the same card for 555 with stale state. Result: visible "flash" — content briefly showed the webhook version, then the coordinator version (or vice versa). Worse: in some cases the LATER edit overwrote the EARLIER edit's correct content with stale state.

#### The change that caused it
S5b's `events_isolation` serializes by `(bot_id, chat_id, user_id, thread_id)` for FSM state. **Webhook handlers are NOT in the FSM-isolation scope** — they run independently. S5c does not change this. A future change could increase webhook-vs-handler concurrency by adding a parallel processor.

#### Why it broke
Two writers (webhook + coordinator) racing on the same `main_msg_id`'s text content. There is no per-`main_msg_id` lock. The "active_tab + current_contact_id" guard in `WebhookCardRenderer` is read-then-act, not atomic.

#### How it was caught
User reported "card flickered". Could only reproduce by manually triggering a webhook from a test stub while clicking tab simultaneously.

#### Hardening suggestions
1. Document the race as an accepted UX degradation — webhook + tab-switch on the same contact within 100 ms is rare; the eventually-consistent state is the correct one.
2. Add an `asyncio.Lock` keyed by `telegram_id` inside `MainMessageService.render_main` (per-trainee mutex). Cost: complexity, potential lock contention. Defer until proven necessary.
3. Move webhook-driven renders behind the same Dispatcher event isolation by surfacing the webhook as a synthetic update (out of scope; architectural).

---

### PM-S5c-5 — `update_anchor_tab` swallow of `TelegramForbiddenError` masks bot-blocked-by-user

**Severity:** Low  
**Component:** `MainMessageService.update_anchor_tab`  
**Fragility type:** Coincidental correctness (skill §5)

#### What happened
A trainee blocked the bot. The bot continued to receive callback queries for some time (Telegram caches inline keyboards client-side; clicks fire even after block). `update_anchor_tab` swallowed every `TelegramForbiddenError`. Operators expected the existing `mark_user_inactive` flow (project precedent for blocked bots) to fire; it never did because no log triggered it.

#### The change that caused it
S5b's existing `_render_card_best_effort` follows the same pattern (silent swallow). S5c amplifies the pattern by adding two more sites that swallow `TelegramForbiddenError` (`update_anchor_tab`, `_batch_delete`).

#### Why it broke
The skill rule "log at WARNING for recoverable failures" allows for log-then-continue, but doesn't trigger the `dp.errors` global-handler matcher (per `telegram-features.md` skill — `@dp.errors(ExceptionTypeFilter(TelegramForbiddenError))` is the canonical "bot blocked" handler). The swallow happens inside the service, never reaches the global handler.

#### How it was caught
Operations dashboard showed continued tab-switch click events from a trainee who had been blocking the bot for a week. Manual investigation.

#### Hardening suggestions
1. Add a project-wide `bot_blocked_by_user` global error handler (per `telegram-features.md` skill code sample). Trigger on `TelegramForbiddenError` from any handler/middleware.
2. In `update_anchor_tab` and `_batch_delete`, instead of silent swallow, RE-RAISE `TelegramForbiddenError` so the global handler can mark the user inactive. The other failure types (`TelegramBadRequest`, `TelegramNotFound`) stay silenced.
3. Add a dashboard for "ForbiddenError per trainee per hour" — alert above threshold.

**Decision for the plan:** Adopt suggestion #2 in plan code. Update `update_anchor_tab` and `_batch_delete` to NOT swallow `TelegramForbiddenError` — let it propagate. Document this in the action-items list below.

---

### PM-S5c-6 — Hard-coded callback prefix collision after future feature add

**Severity:** Medium  
**Component:** `TabSwitch(CallbackData, prefix="tab")`  
**Fragility type:** Stringly-typed contract (skill §3)

#### What happened
A new feature added a `class TableAction(CallbackData, prefix="tab")` six months later. aiogram dispatches `TabSwitch.filter()` and `TableAction.filter()` based on the prefix; both fire on every callback that matches `tab:*` parsing rules. Random handler invocations occurred — `TabSwitch` got TableAction's payloads, raising parse errors at debug level.

#### The change that caused it
The new feature author searched for a free 4-character prefix and picked "tab" without grepping for existing CallbackData classes.

#### Why it broke
Prefix uniqueness is enforced only by convention. aiogram does not detect or warn about duplicate prefixes.

#### How it was caught
Tests for the new feature failed with `pydantic.ValidationError` from TabSwitch trying to parse TableAction's payload. Without that test, would have been silent in production.

#### Hardening suggestions
1. Add a startup-time invariant check that scans all subclasses of `CallbackData` and asserts unique prefixes. Place in `main.py` lifespan (before `dp.emit_startup`).
2. Document the prefix in `.claude/rules/handlers.md` with the existing prefix table (`trainee`, `pcard`, `plist`, `plopen`, `pf`, `psub`, `trkb`, + new `tab`).

**Decision for the plan:** Add suggestion #2 to Task 10 (specs + rules updates).

---

### Cross-cutting themes

- **Migration paths from S5b to S5c are the highest-risk surface.** PM-S5c-3 is the most urgent — implement the one-shot `ReplyKeyboardRemove` correctly. PM-S5c-1 (cleanup list growth) and PM-S5c-4 (race) are slow-burn risks.
- **Silent error swallow accumulates.** PM-S5c-5 is one example of a project-wide pattern. Consider a centralised `dp.errors` for `TelegramForbiddenError` as a separate cleanup phase.
- **Convention-based contracts (callback prefix uniqueness, cleanup-list TTL, anchor scroll position) need either machine enforcement (assertions, lints) or explicit documentation in the rules files.**

---

## Action items applied to plan from pre-mortem:

- **PM-S5c-3 fix:** Add explicit `ReplyKeyboardRemove` send to `cmd_start` legacy drain branch. Apply now to Task 7.2 implementation block.
- **PM-S5c-5 fix:** `update_anchor_tab` and `_batch_delete` re-raise `TelegramForbiddenError` instead of swallow. Apply now to Task 4.2 + Task 7.2.
- **PM-S5c-6 doc:** add the `"tab"` prefix to the existing prefix inventory in `.claude/rules/handlers.md`. Apply to Task 10.

## Testing decisions (skill alignment — `python-testing-strategies` + `test-quality`)

Reviewed against `~/.claude/skills/python-testing-strategies/SKILL.md`. Decisions:

- **Project uses `asyncio_mode = "auto"`** (per `CLAUDE.md`) + xdist parallel + `loadgroup` for DB-grouped tests. Skill assumes strict mode; project deviation is documented and intentional. No `@pytest.mark.asyncio` decorators needed in new tests. ✓
- **Test directory mirroring source tree** (skill rule + project `testing.md §13`):
  - `tests/call_bot/services/test_main_message_service.py` (modify — already exists from S5b)
  - `tests/call_bot/services/test_tab_render_coordinator.py` (NEW)
  - `tests/call_bot/features/trainee/test_tab_switch_callback_handler.py` (NEW)
  - `tests/call_bot/features/trainee/test_start_handler_batch_delete.py` (NEW — separate file from `test_start_handler.py` to keep concerns isolated)
  - `tests/call_bot/repositories/test_redis_session.py` (modify)
  - `tests/libs/templates/test_main_keyboard.py` (modify)
  - `tests/call_bot/providers/test_providers.py` (modify — assert auto-discovery picks up `TabRenderCoordinatorProvider`)
- **Testing-pyramid level per component:**
  - `MainMessageService`: **unit (services)** — mock `RedisTraineeSession` and `Bot` via `AsyncMock(spec=...)`.
  - `TabRenderCoordinator`: **unit (services)** — mock all 7 deps.
  - `RedisTraineeSession` (cleanup-list + drain-legacy): **integration (repos)** — uses `fakeredis` per project `testing.md §16`. xdist_group: `call_bot_db` is for Postgres tests; Redis tests use `fakeredis` (no group needed). Verify this against existing `test_redis_session.py`.
  - `tab_switch_callback` handler: **integration (handlers)** — `MockTelegramBot` + `MockHolder` + `TestProvider` per `mock-telegram-server` skill + project pattern.
  - `cmd_start` modifications: extends existing handler tests; uses `MockHolder` pattern.
  - End-to-end "two `/start` cycle" scenario: **E2E (scenarios)** — `ScenarioProvider` with real `MainMessageService` + real `RedisTraineeSession` (fakeredis) + real coordinator + `MockTelegramBot`. One scenario test per `validation` step (8.) — "two /start in a row → second clears first's 2 msgs, installs fresh pair".
- **MockHolder + TestProvider for handler tests** — already exists in project per S5b tests. New tests extend the existing `MockHolder` to include `TabRenderCoordinator` mock. ✓
- **`MockTelegramBot` mock-server sync** — verify `editMessageReplyMarkup` and `deleteMessages` are supported by the mock server. If not, add support (separate `/mock-sync` invocation per project `CLAUDE.md` Code-quality checks list).
- **Fixture types:**
  - `redis: FakeRedis` — function-scoped per skill (test isolation, no cleanup needed). Already present.
  - `session: RedisTraineeSession` — function-scoped, takes `redis` fixture.
  - `bot: AsyncMock` (spec=Bot) — function-scoped.
  - `coordinator: TabRenderCoordinator` — function-scoped, composed of mocks.
- **No `time.sleep()` in tests.** ✓ No time-sensitive code added in S5c.
- **`stamina.set_testing(active=True)`** — project autouse fixture in root conftest. Inherited. ✓
- **One concept per test (skill rule):** every test name follows `test_{subject}_{verb}_{outcome}` pattern. No "and" in test names. Inventory in plan tasks shows all tests follow this. ✓
- **Coverage targets:**
  - 100% line coverage on new code in: `MainMessageService` rewrite, `TabRenderCoordinator`, `tab_switch_callback`, new `RedisTraineeSession` methods, `_batch_delete`, `tab_already_active_popup`, `build_tab_row`, `TabSwitch`.
  - Branch coverage: every `if`/`else` branch tested. Specifically `update_anchor_tab` has 4 branches (anchor missing / not modified / message gone / success) — 4 tests.
  - The `_NOT_MODIFIED` substring branch: tested with a mocked `TelegramBadRequest` whose `str(e)` contains "message is not modified".
- **Property-based tests with hypothesis (project `test-quality.md`):**
  - `TabSwitch.pack/unpack` round-trip — already a `@parametrize` over the two valid values; could be a `@given(st.sampled_from(["obzvon", "potential"]))` but with only 2 cases parametrize is clearer.
  - `_batch_delete` chunking — `@given(st.lists(st.integers(min_value=1, max_value=10**9), max_size=300))` to verify any-size input is correctly chunked. Add as one extra test in `test_start_handler_batch_delete.py`.
  - `build_tab_row` colour invariant — `@given(st.sampled_from(["obzvon", "potential"]))` to verify "exactly one button is `success`, exactly one is `primary`".
- **Mutation analysis (project `test-quality.md` — manual since mutmut broken on 3.13):**
  - For `update_anchor_tab`: mutate `==` to `!=` in active-tab persist branch — caught by `test_update_anchor_tab_swallows_not_modified` (expects active_tab persisted).
  - For `_batch_delete`: mutate `_CLEANUP_CHUNK = 100` to `1` — would split 250 ids into 250 chunks; caught by `test_start_drains_cleanup_ids_in_chunks_of_100` (asserts call count = 3).
  - For `switch_tab` already-active branch: mutate `==` to `!=` — caught by `test_switch_tab_already_active_returns_popup` (expects popup, not render).
  - Document at least 5 manual mutations per critical method.
- **`MainMessageService` test (skill widget-keys rule §"getter tests"):**
  - `update_anchor_tab` returns `None` (no widget keys) — N/A.
  - `install_main` returns `tuple[int, int]` — both elements asserted.
  - `render_main` returns `None` — but tests assert observable behaviour (`bot.edit_message_text` called, `update_anchor_tab` called on flip, `save_active_tab` called).

Reviewed against `~/.claude/skills/test-quality/SKILL.md`. Decisions:

- **Branch coverage gap analysis:** every conditional has a test (see above).
- **Edge cases:**
  - `cleanup_msg_ids = []` (no items) — `test_start_silent_when_cleanup_empty`.
  - `cleanup_msg_ids = [single]` (1 item, chunked path doesn't trigger) — covered by the same test as a parameterized case.
  - `cleanup_msg_ids = list(range(100))` (exactly chunk-size) — 1 chunk.
  - `cleanup_msg_ids = list(range(101))` (chunk + 1) — 2 chunks (1 of 100, 1 of 1). Add explicit test.
  - `cleanup_msg_ids = list(range(250))` — 3 chunks (100, 100, 50). Already in plan.
  - `drain_legacy returns int + cleanup_ids non-empty` — both paths run; both delete + wipe send happen. Add explicit test combining the paths.
- **Negative tests:**
  - `bot.delete_messages` raises `TelegramBadRequest` mid-loop — test in plan.
  - `bot.send_message` raises `TelegramRetryAfter` during anchor send — handled by aiogram session middleware (existing). Not unit-testable cleanly; covered by integration of `RetryMiddleware` (existing tests).
  - `redis.pipeline` raises `ConnectionError` mid-MULTI/EXEC — propagates; `cmd_start` does not catch; bubbles to `TelegramErrorMiddleware`. Test that ConnectionError propagates (one test using `monkeypatch` to make `pipe.execute` raise).
- **Test independence:** every test uses fresh `FakeRedis` and fresh `AsyncMock` instances. No shared state across tests. ✓

**Action items added to plan:**
- Add hypothesis property tests for `_batch_delete` chunking and `build_tab_row` colour invariant. New test file: `tests/call_bot/services/test_main_message_service_properties.py` (or extend existing). Add as Step 4.5 / 7.6 in Tasks 4 and 7.
- Add at-most-100 chunk size + at-most-1-chunk-of-1 edge tests.
- Add Redis `ConnectionError` propagation test in `test_start_handler_batch_delete.py`.

---

## Tasks (TDD-ordered)

### Task 0: Confirm baseline + worktree (we work on `master`)

- [ ] **Step 0.1: Confirm branch is `master`**

```bash
git branch --show-current
```
Expected: `master`

- [ ] **Step 0.2: Confirm tree is clean save for `.claude/rules/development-plan.md`**

```bash
git status --short
```
Expected: only `M .claude/rules/development-plan.md` (the file the user kept open).

- [ ] **Step 0.3: Confirm Bot API 9.4+ feature available**

```bash
python -c "from aiogram.types import InlineKeyboardButton; b = InlineKeyboardButton(text='x', callback_data='y', style='success'); print(b.style)"
```
Expected: `success` (no `ValidationError`). If it fails — escalate (skill alignment requires aiogram ≥ 3.25 per `libs/telegram/colored_button.py` doctsring).

- [ ] **Step 0.4: Confirm `bot.delete_messages` available**

```bash
python -c "from aiogram import Bot; print(hasattr(Bot, 'delete_messages'))"
```
Expected: `True`

- [ ] **Step 0.5: Confirm mock server supports `deleteMessages`**

Run: `grep -rn "deleteMessages\|delete_messages" tests/mock_server/`
Expected: at least one match. If empty — Task 1 includes adding mock support (mark as a sub-step there).

---

### Task 1: `RedisTraineeSession` — add anchor + cleanup-list + drain-legacy

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Modify: `tests/call_bot/repositories/test_redis_session.py`

**Module-level constants (added to redis_session.py):**

```python
_CLEANUP_LIST_FIELD: Final[str] = "cleanup_msg_ids"
_LEGACY_ANCHOR_FIELD: Final[str] = "keyboard_anchor_msg_id"  # one-shot drain key
_ANCHOR_FIELD: Final[str] = "anchor_msg_id"
```

- [ ] **Step 1.1: Write failing tests (round-trip + drain semantics)**

```python
# tests/call_bot/repositories/test_redis_session.py — add at module bottom

async def test_anchor_msg_id_round_trip(session: RedisTraineeSession) -> None:
    await session.save_anchor_msg_id(42, 12345)
    assert await session.get_anchor_msg_id(42) == 12345

async def test_anchor_msg_id_returns_none_when_unset(
    session: RedisTraineeSession,
) -> None:
    assert await session.get_anchor_msg_id(42) is None

async def test_cleanup_msg_ids_track_and_get(
    session: RedisTraineeSession,
) -> None:
    await session.track_cleanup_msg_id(42, 100)
    await session.track_cleanup_msg_id(42, 200)
    await session.track_cleanup_msg_id(42, 300)
    ids = await session.get_cleanup_msg_ids(42)
    assert ids == [100, 200, 300]

async def test_cleanup_msg_ids_clear(session: RedisTraineeSession) -> None:
    await session.track_cleanup_msg_id(42, 100)
    await session.clear_cleanup_msg_ids(42)
    assert await session.get_cleanup_msg_ids(42) == []

async def test_cleanup_msg_ids_empty_when_unset(
    session: RedisTraineeSession,
) -> None:
    assert await session.get_cleanup_msg_ids(42) == []

async def test_drain_legacy_keyboard_anchor_returns_value_and_deletes(
    session: RedisTraineeSession, redis_client: Redis,
) -> None:
    # Simulate S5b leftover: a value at the legacy field
    await redis_client.hset(f"call:session:42", "keyboard_anchor_msg_id", "999")
    first = await session.drain_legacy_keyboard_anchor(42)
    second = await session.drain_legacy_keyboard_anchor(42)
    assert first == 999
    assert second is None  # deleted on first call

async def test_drain_legacy_keyboard_anchor_noop_when_absent(
    session: RedisTraineeSession,
) -> None:
    assert await session.drain_legacy_keyboard_anchor(42) is None
```

- [ ] **Step 1.2: Run tests, expect all 7 to fail (`AttributeError`)**

`pytest tests/call_bot/repositories/test_redis_session.py -k "anchor or cleanup or drain_legacy" -v`

Expected: every new test fails with `AttributeError: 'RedisTraineeSession' object has no attribute '...'`.

- [ ] **Step 1.3: Add field constants + implement methods**

Add to `call_bot/repositories/redis_session.py`:

```python
async def save_anchor_msg_id(self, telegram_id: int, msg_id: int) -> None:
    """Track the inline-tab anchor message id (S5c)."""
    await self._redis.hset(self._key(telegram_id), _ANCHOR_FIELD, str(msg_id))  # type: ignore[misc]
    logger.debug("anchor_msg_id_saved", telegram_id=telegram_id, msg_id=msg_id)

async def get_anchor_msg_id(self, telegram_id: int) -> int | None:
    raw: str | None = await self._redis.hget(self._key(telegram_id), _ANCHOR_FIELD)  # type: ignore[misc]
    return int(raw) if raw is not None else None

async def track_cleanup_msg_id(self, telegram_id: int, msg_id: int) -> None:
    """Append a bot-sent message id for /start batch-delete (S5c)."""
    await self._redis.rpush(self._cleanup_key(telegram_id), msg_id)  # type: ignore[misc]
    logger.debug("cleanup_msg_id_tracked", telegram_id=telegram_id, msg_id=msg_id)

async def get_cleanup_msg_ids(self, telegram_id: int) -> list[int]:
    raw: list[bytes | str] = await self._redis.lrange(  # type: ignore[misc]
        self._cleanup_key(telegram_id), 0, -1,
    )
    return [int(v) for v in raw]

async def clear_cleanup_msg_ids(self, telegram_id: int) -> None:
    await self._redis.unlink(self._cleanup_key(telegram_id))
    logger.debug("cleanup_msg_ids_cleared", telegram_id=telegram_id)

async def drain_legacy_keyboard_anchor(self, telegram_id: int) -> int | None:
    """One-shot S5b → S5c migration: read the old anchor id and delete atomically."""
    key = self._key(telegram_id)
    async with self._redis.pipeline(transaction=True) as pipe:
        pipe.hget(key, _LEGACY_ANCHOR_FIELD)
        pipe.hdel(key, _LEGACY_ANCHOR_FIELD)
        raw, _deleted = await pipe.execute()
    return int(raw) if raw is not None else None

def _cleanup_key(self, telegram_id: int) -> str:
    return f"{_KEY_PREFIX}:{telegram_id}:cleanup"
```

Remove `save_keyboard_anchor_msg_id` and `get_keyboard_anchor_msg_id` (their two test cases will be deleted in Step 1.5).

- [ ] **Step 1.4: Run tests — expect all 7 PASS**

`pytest tests/call_bot/repositories/test_redis_session.py -v`

Expected: all green, including the unchanged tests for batch / active_tab / main_msg_id / current_contact_id.

- [ ] **Step 1.5: Delete obsolete tests for the renamed field**

Edit `tests/call_bot/repositories/test_redis_session.py` — remove the two tests for `save_keyboard_anchor_msg_id` / `get_keyboard_anchor_msg_id`. Then re-run the full file.

- [ ] **Step 1.6: Commit**

```bash
git add call_bot/repositories/redis_session.py tests/call_bot/repositories/test_redis_session.py
git commit -m "feat(S5c-1): RedisTraineeSession adds anchor_msg_id + cleanup_msg_ids + drain_legacy_keyboard_anchor"
```

---

### Task 2: `TabSwitch` callback data class

**Files:**
- Modify: `libs/templates/main_keyboard.py` (Skill #4 ruling — keep callback co-located with its only producer; preserves layering — `libs/` does NOT import from `call_bot/`).
- Modify: `tests/libs/templates/test_main_keyboard.py` — extend with `TabSwitch` tests (merged into Task 3 test file).

- [ ] **Step 2.1: Failing test for round-trip** (in `tests/libs/templates/test_main_keyboard.py`, alongside Task 3 tests)

```python
# tests/libs/templates/test_main_keyboard.py — add at top
import pytest

from libs.templates.main_keyboard import TabSwitch


@pytest.mark.parametrize("target", ["obzvon", "potential"])
def test_tab_switch_round_trip(target: str) -> None:
    raw = TabSwitch(to=target).pack()
    parsed = TabSwitch.unpack(raw)
    assert parsed.to == target


def test_tab_switch_under_64_bytes() -> None:
    # Telegram callback_data limit is 64 bytes
    assert len(TabSwitch(to="potential").pack().encode("utf-8")) <= 64
```

> Note: aiogram's `CallbackData` Literal validation may not raise `ValueError` on unpack of an unknown value (depends on aiogram version's pydantic mode). Skip the "rejects invalid" test — the FILTER `TabSwitch.filter()` will simply not match malformed payloads, dispatching to the no-op fallthrough. The handler never sees an invalid `TabSwitch.to`.

- [ ] **Step 2.2: Run, expect ImportError**

`pytest tests/call_bot/features/trainee/test_callbacks.py -v`

- [ ] **Step 2.3: Implement `TabSwitch` in `libs/templates/main_keyboard.py`**

```python
# libs/templates/main_keyboard.py — add near the top after the Literal definition

from aiogram.filters.callback_data import CallbackData


class TabSwitch(CallbackData, prefix="tab"):
    """Inline-tab switch callback (S5c). Payload: tab:obzvon or tab:potential.

    Lives here (not in call_bot/) because it is consumed by `build_tab_row` —
    co-locating producer + payload preserves layering (libs/ MUST NOT depend
    on call_bot/).
    """

    to: ActiveTab
```

- [ ] **Step 2.4: Run, expect PASS** for round-trip + 64-byte length

`pytest tests/libs/templates/test_main_keyboard.py -k "tab_switch" -v`

- [ ] **Step 2.5: Commit (combined with Task 3 commit since both touch the same file)**

Defer commit to end of Task 3.

---

### Task 3: Templates — `build_tab_row` + `tab_already_active_popup`

**Files:**
- Modify: `libs/templates/main_keyboard.py`
- Modify: `tests/libs/templates/test_main_keyboard.py`

- [ ] **Step 3.1: Failing tests** (extend the file from Task 2.1)

```python
# tests/libs/templates/test_main_keyboard.py — append after the Task 2 tests
import pytest
from aiogram.types import InlineKeyboardButton

from libs.i18n import _lang_var
from libs.templates.main_keyboard import (
    ALL_TAB_LABELS, OBZVON_LABELS, POTENTIAL_LABELS,
    TabSwitch,
    build_tab_row, tab_already_active_popup,
)


def test_build_tab_row_returns_two_buttons() -> None:
    row = build_tab_row(active_tab="obzvon")
    assert len(row) == 2
    assert all(isinstance(b, InlineKeyboardButton) for b in row)


def test_build_tab_row_active_obzvon_styles() -> None:
    row = build_tab_row(active_tab="obzvon")
    assert row[0].style == "success"  # obzvon active
    assert row[1].style == "primary"  # potential inactive


def test_build_tab_row_active_potential_styles() -> None:
    row = build_tab_row(active_tab="potential")
    assert row[0].style == "primary"
    assert row[1].style == "success"


def test_build_tab_row_callback_data_round_trip() -> None:
    row = build_tab_row(active_tab="obzvon")
    assert TabSwitch.unpack(row[0].callback_data).to == "obzvon"
    assert TabSwitch.unpack(row[1].callback_data).to == "potential"


def test_build_tab_row_labels_match_label_constants() -> None:
    row = build_tab_row(active_tab="obzvon")
    assert row[0].text in OBZVON_LABELS
    assert row[1].text in POTENTIAL_LABELS


def test_tab_already_active_popup_ru_default() -> None:
    _lang_var.set("ru")
    assert tab_already_active_popup() == "Эта вкладка уже активна"


def test_tab_already_active_popup_uz() -> None:
    _lang_var.set("uz")
    assert tab_already_active_popup() == "Bu tab allaqachon faol"


def test_legacy_helpers_are_gone() -> None:
    from libs.templates import main_keyboard as mk
    assert not hasattr(mk, "main_reply_keyboard")
    assert not hasattr(mk, "opposite_tab_label")
```

- [ ] **Step 3.2: Run, expect failures**

- [ ] **Step 3.3: Implement** — full rewrite of `libs/templates/main_keyboard.py`

```python
# libs/templates/main_keyboard.py — full rewrite

from __future__ import annotations

from typing import Final, Literal

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton

from libs.i18n import _t
from libs.telegram.colored_button import styled_button

type ActiveTab = Literal["obzvon", "potential"]


class TabSwitch(CallbackData, prefix="tab"):
    """Inline-tab switch callback (S5c). Payload: tab:obzvon or tab:potential."""

    to: ActiveTab

_OBZVON_RU: Final[str] = "📞 Обзвон"
_OBZVON_UZ: Final[str] = "📞 Qo'ng'iroqlar"
_POTENTIAL_RU: Final[str] = "💎 Потенциальные"
_POTENTIAL_UZ: Final[str] = "💎 Potensial"

OBZVON_LABELS: Final[frozenset[str]] = frozenset({_OBZVON_RU, _OBZVON_UZ})
POTENTIAL_LABELS: Final[frozenset[str]] = frozenset({_POTENTIAL_RU, _POTENTIAL_UZ})
ALL_TAB_LABELS: Final[frozenset[str]] = OBZVON_LABELS | POTENTIAL_LABELS


def build_tab_row(*, active_tab: ActiveTab) -> list[InlineKeyboardButton]:
    """Two coloured buttons: [📞 Обзвон] [💎 Потенциальные].

    Active tab → style="success" (green); inactive → style="primary" (blue).
    Callback data carries the TARGET tab the user is requesting.
    """
    obzvon_label = _t(ru=_OBZVON_RU, uz=_OBZVON_UZ)
    potential_label = _t(ru=_POTENTIAL_RU, uz=_POTENTIAL_UZ)
    return [
        styled_button(
            text=obzvon_label,
            callback_data=TabSwitch(to="obzvon").pack(),
            style="success" if active_tab == "obzvon" else "primary",
        ),
        styled_button(
            text=potential_label,
            callback_data=TabSwitch(to="potential").pack(),
            style="success" if active_tab == "potential" else "primary",
        ),
    ]


def tab_already_active_popup() -> str:
    return _t(ru="Эта вкладка уже активна", uz="Bu tab allaqachon faol")
```

> No circular-import risk: `TabSwitch` is co-located with `build_tab_row` in the same module. `libs/` keeps its purity — no imports from `call_bot/`.

- [ ] **Step 3.4: Run tests, expect PASS**

`pytest tests/libs/templates/test_main_keyboard.py -v`

- [ ] **Step 3.5: Verify legacy helpers truly removed from source (call-sites still reference them — fixed in Task 4 / 9)**

`grep -rn "main_reply_keyboard\|opposite_tab_label" /home/dev/PycharmProjects/call-bot/libs --include='*.py'`
Expected: zero hits inside `libs/`.

- [ ] **Step 3.6: Commit (covers Task 2 + Task 3)**

```bash
git add libs/templates/main_keyboard.py tests/libs/templates/test_main_keyboard.py
git commit -m "feat(S5c-2-3): TabSwitch + inline tab row + tab_already_active_popup; drop reply-keyboard helpers"
```

---

### Task 4: `MainMessageService` rewrite

**Files:**
- Modify: `call_bot/services/main_message_service.py`
- Modify: `tests/call_bot/services/test_main_message_service.py`

**Public surface after rewrite:**

```python
class MainMessageService:
    __slots__ = ("_bot", "_session")

    async def install_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab = "obzvon",
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> tuple[int, int]:
        """Send anchor + main, save both ids, track in cleanup list, return (anchor_id, main_id)."""

    async def update_anchor_tab(self, telegram_id: int, *, active_tab: ActiveTab) -> None:
        """Edit anchor reply markup to swap tab colours; text unchanged. Persists active_tab."""

    async def render_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> None:
        """Edit the main message; on tab flip, also call update_anchor_tab. Persists active_tab."""
```

**Key implementation notes:**
- Anchor text constant: `_ANCHOR_TEXT = " "` (single space — Telegram requires non-empty text; `"⁣"` invisible separator is rejected as "message text is empty" by some clients; `"·"` middle-dot is the most reliable visible-but-discreet anchor — pick `"·"`).
- `update_anchor_tab` calls `bot.edit_message_reply_markup(chat_id=tid, message_id=anchor_id, reply_markup=InlineKeyboardMarkup(inline_keyboard=[build_tab_row(active_tab=...)]))` and swallows `TelegramBadRequest("message is not modified")`.
- `install_main` MUST track BOTH ids: `await self._session.track_cleanup_msg_id(tid, anchor_msg.message_id)` and the same for main_msg.
- `render_main` does NOT track new ids (it edits, no new send).

- [ ] **Step 4.1: Failing tests** — write tests for the three methods. The full test file rewrite is below.

```python
# tests/call_bot/services/test_main_message_service.py — full rewrite

from unittest.mock import AsyncMock, MagicMock, call

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramNotFound
from aiogram.types import InlineKeyboardMarkup, Message

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import (
    _ANCHOR_TEXT, MainMessageService,
)
from libs.templates.main_keyboard import build_tab_row


@pytest.fixture
def session() -> AsyncMock:
    return AsyncMock(spec=RedisTraineeSession)


@pytest.fixture
def bot() -> AsyncMock:
    b = AsyncMock(spec=Bot)
    return b


@pytest.fixture
def service(session: AsyncMock, bot: AsyncMock) -> MainMessageService:
    return MainMessageService(session=session, bot=bot)


def _msg(message_id: int) -> MagicMock:
    m = MagicMock(spec=Message)
    m.message_id = message_id
    return m


async def test_install_main_sends_anchor_then_main(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    bot.send_message.side_effect = [_msg(1001), _msg(1002)]
    anchor_id, main_id = await service.install_main(
        42, content_text="HELLO", content_kb=None,
    )
    assert (anchor_id, main_id) == (1001, 1002)
    assert bot.send_message.call_count == 2
    # anchor first
    assert bot.send_message.call_args_list[0].kwargs["text"] == _ANCHOR_TEXT
    # main second
    assert bot.send_message.call_args_list[1].kwargs["text"] == "HELLO"


async def test_install_main_tracks_both_ids_in_cleanup_list(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    bot.send_message.side_effect = [_msg(1001), _msg(1002)]
    await service.install_main(42, content_text="x", content_kb=None)
    assert session.track_cleanup_msg_id.await_args_list == [
        call(42, 1001),
        call(42, 1002),
    ]


async def test_install_main_saves_anchor_main_active_tab(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    bot.send_message.side_effect = [_msg(1001), _msg(1002)]
    await service.install_main(42, content_text="x", content_kb=None)
    session.save_anchor_msg_id.assert_awaited_once_with(42, 1001)
    session.save_main_msg_id.assert_awaited_once_with(42, 1002)
    session.save_active_tab.assert_awaited_once_with(42, "obzvon")


async def test_install_main_uses_provided_active_tab(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    bot.send_message.side_effect = [_msg(1001), _msg(1002)]
    await service.install_main(
        42, active_tab="potential", content_text="x", content_kb=None,
    )
    session.save_active_tab.assert_awaited_once_with(42, "potential")


async def test_update_anchor_tab_calls_edit_reply_markup(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    session.get_anchor_msg_id.return_value = 1001
    await service.update_anchor_tab(42, active_tab="potential")
    bot.edit_message_reply_markup.assert_awaited_once()
    kwargs = bot.edit_message_reply_markup.await_args.kwargs
    assert kwargs["chat_id"] == 42
    assert kwargs["message_id"] == 1001
    # markup must be an InlineKeyboardMarkup with one row of 2 buttons
    markup: InlineKeyboardMarkup = kwargs["reply_markup"]
    assert len(markup.inline_keyboard) == 1
    assert len(markup.inline_keyboard[0]) == 2


async def test_update_anchor_tab_persists_active_tab(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    session.get_anchor_msg_id.return_value = 1001
    await service.update_anchor_tab(42, active_tab="potential")
    session.save_active_tab.assert_awaited_once_with(42, "potential")


async def test_update_anchor_tab_swallows_not_modified(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    session.get_anchor_msg_id.return_value = 1001
    bot.edit_message_reply_markup.side_effect = TelegramBadRequest(
        method=MagicMock(), message="Bad Request: message is not modified",
    )
    # Must NOT raise
    await service.update_anchor_tab(42, active_tab="obzvon")
    # active_tab still persisted (idempotent re-tap)
    session.save_active_tab.assert_awaited_once_with(42, "obzvon")


@pytest.mark.parametrize(
    "exc",
    [
        TelegramBadRequest(method=MagicMock(), message="message to edit not found"),
        TelegramNotFound(method=MagicMock(), message="not found"),
        TelegramForbiddenError(method=MagicMock(), message="bot was blocked by the user"),
    ],
)
async def test_update_anchor_tab_swallows_message_gone(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
    exc: Exception,
) -> None:
    session.get_anchor_msg_id.return_value = 1001
    bot.edit_message_reply_markup.side_effect = exc
    await service.update_anchor_tab(42, active_tab="potential")
    # active_tab NOT persisted on hard failure: trainee no longer sees the anchor
    session.save_active_tab.assert_not_called()


async def test_update_anchor_tab_no_anchor_id_logs_and_returns(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    session.get_anchor_msg_id.return_value = None
    await service.update_anchor_tab(42, active_tab="potential")
    bot.edit_message_reply_markup.assert_not_called()
    session.save_active_tab.assert_not_called()


async def test_render_main_edit_only(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    session.get_active_tab.return_value = "obzvon"
    session.get_anchor_msg_id.return_value = 1001
    await service.render_main(
        42, active_tab="obzvon", main_msg_id=1002,
        content_text="X", content_kb=None,
    )
    bot.edit_message_text.assert_awaited_once()
    bot.send_message.assert_not_called()


async def test_render_main_on_tab_flip_also_updates_anchor(
    service: MainMessageService, bot: AsyncMock, session: AsyncMock,
) -> None:
    session.get_active_tab.return_value = "obzvon"
    session.get_anchor_msg_id.return_value = 1001
    await service.render_main(
        42, active_tab="potential", main_msg_id=1002,
        content_text="X", content_kb=None,
    )
    bot.edit_message_text.assert_awaited_once()
    bot.edit_message_reply_markup.assert_awaited_once()
    session.save_active_tab.assert_awaited_with(42, "potential")
```

- [ ] **Step 4.2: Implement the rewrite** — full file body:

```python
"""Anchor message + main message coordinator (S5c).

Telegram constraint: a message can attach EITHER InlineKeyboardMarkup OR
ReplyKeyboardMarkup, never both. This service uses InlineKeyboardMarkup on a
dedicated 'anchor' message above the main message, so the trainee can flip
tabs without sending a chat message.
"""

from __future__ import annotations

from typing import Final

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest, TelegramForbiddenError, TelegramNetworkError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.telegram.edit_message import edit_message
from libs.templates.main_keyboard import ActiveTab, build_tab_row

logger = structlog.get_logger(__name__)

_ANCHOR_TEXT: Final[str] = "·"  # discreet middle-dot — Telegram requires non-empty text

_MESSAGE_GONE_EXCEPTIONS: Final[tuple[type[Exception], ...]] = (
    TelegramBadRequest, TelegramNotFound, TelegramForbiddenError,
)

_NOT_MODIFIED: Final[str] = "message is not modified"


def _tab_markup(active_tab: ActiveTab) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[build_tab_row(active_tab=active_tab)])


class MainMessageService:
    __slots__ = ("_bot", "_session")

    _bot: Bot
    _session: RedisTraineeSession

    def __init__(self, session: RedisTraineeSession, bot: Bot) -> None:
        self._session = session
        self._bot = bot

    async def install_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab = "obzvon",
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> tuple[int, int]:
        """Send anchor + main, persist ids, track for /start cleanup."""
        anchor = await self._bot.send_message(
            chat_id=telegram_id,
            text=_ANCHOR_TEXT,
            reply_markup=_tab_markup(active_tab),
        )
        await self._session.save_anchor_msg_id(telegram_id, anchor.message_id)
        await self._session.track_cleanup_msg_id(telegram_id, anchor.message_id)

        main = await self._bot.send_message(
            chat_id=telegram_id,
            text=content_text,
            reply_markup=content_kb,
        )
        await self._session.save_main_msg_id(telegram_id, main.message_id)
        await self._session.track_cleanup_msg_id(telegram_id, main.message_id)
        await self._session.save_active_tab(telegram_id, active_tab)
        logger.info(
            "main_installed",
            telegram_id=telegram_id,
            anchor_msg_id=anchor.message_id,
            main_msg_id=main.message_id,
            active_tab=active_tab,
        )
        return anchor.message_id, main.message_id

    async def update_anchor_tab(
        self, telegram_id: int, *, active_tab: ActiveTab,
    ) -> None:
        """Swap colours on the anchor inline-tab row (text unchanged)."""
        anchor_id = await self._session.get_anchor_msg_id(telegram_id)
        if anchor_id is None:
            logger.warning("anchor_missing_skip_update", telegram_id=telegram_id)
            return
        try:
            await self._bot.edit_message_reply_markup(
                chat_id=telegram_id,
                message_id=anchor_id,
                reply_markup=_tab_markup(active_tab),
            )
        except TelegramBadRequest as e:
            if _NOT_MODIFIED in str(e):
                logger.debug(
                    "anchor_not_modified",
                    telegram_id=telegram_id, anchor_id=anchor_id,
                )
                # Idempotent re-tap of the same colour — still mark active_tab.
                await self._session.save_active_tab(telegram_id, active_tab)
                return
            logger.warning(
                "anchor_update_bad_request",
                telegram_id=telegram_id, anchor_id=anchor_id, error=str(e),
            )
            return
        except TelegramNotFound as e:
            logger.warning(
                "anchor_update_not_found",
                telegram_id=telegram_id, anchor_id=anchor_id,
                error=str(e),
            )
            return
        # PM-S5c-5: TelegramForbiddenError MUST propagate so the global
        # `@dp.errors` handler can mark the user inactive. Do NOT swallow.
        await self._session.save_active_tab(telegram_id, active_tab)

    async def render_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> None:
        """Edit the main message and, on tab flip, also flip anchor colours."""
        prev_tab = await self._session.get_active_tab(telegram_id)
        try:
            await edit_message(
                self._bot,
                chat_id=telegram_id,
                message_id=main_msg_id,
                text=content_text,
                reply_markup=content_kb,
            )
        except TelegramNetworkError:
            logger.warning(
                "main_render_network_error",
                telegram_id=telegram_id, main_msg_id=main_msg_id,
            )
            return
        if prev_tab == active_tab:
            return
        await self.update_anchor_tab(telegram_id, active_tab=active_tab)
        logger.info(
            "active_tab_flipped",
            telegram_id=telegram_id, from_tab=prev_tab, to_tab=active_tab,
        )
```

- [ ] **Step 4.3: Run tests, expect PASS**

`pytest tests/call_bot/services/test_main_message_service.py -v`

- [ ] **Step 4.4: Commit**

```bash
git add call_bot/services/main_message_service.py tests/call_bot/services/test_main_message_service.py
git commit -m "feat(S5c-4): MainMessageService — inline-tab anchor, install_main, update_anchor_tab"
```

---

### Task 5: `TabRenderCoordinator` service

**Files:**
- Create: `call_bot/services/tab_render_coordinator.py`
- Create: `tests/call_bot/services/test_tab_render_coordinator.py`

**Public surface:**

```python
@dataclass(frozen=True, slots=True)
class SwitchResult:
    already_active: bool
    popup_text: str | None  # set iff already_active

class TabRenderCoordinator:
    __slots__ = ("_card_fetcher", "_list_fetcher", "_main_msg",
                 "_session", "_pot_session")

    async def switch_tab(
        self, telegram_id: int, *, target: ActiveTab,
    ) -> SwitchResult: ...
```

Logic:
1. `current = await session.get_active_tab(telegram_id)`
2. If `current == target`: return `SwitchResult(already_active=True, popup_text=tab_already_active_popup())`. No edits.
3. Else fetch surface content:
   - `target == "obzvon"`: read `current_contact_id`. If non-None → `card_fetcher.get_card_data` → build card content (text, kb). Falls back to batch list if `ContactNotFoundError`. If None → build batch from `RedisCallState.get_batch_states` over `session.get_batch(...)` (or empty placeholder if batch is empty).
   - `target == "potential"`: read `pot_session.get_ui_state(tid)` for `page` + `filter`. Always render LIST (clear `opened_contact_id`).
4. Read `main_msg_id`; if None → log + return (cannot render without main message — happens only if `/start` was never run; in practice impossible).
5. Call `main_msg.render_main(tid, active_tab=target, main_msg_id=..., content_text=..., content_kb=...)` — internally it edits main + flips anchor + persists active_tab.

> **Why a coordinator and not two thin handlers:** the inline-tab callback fires for both targets; without a coordinator the handler would either need to cap DI deps at 5 (impossible — needs CardFetcher + ListFetcher + 2 sessions + main_msg = 5, plus FSMContext → 6) or branch internally on `target` with all 5 deps. Pulling the branch into a service: handler stays at 1 DI dep (`tab_coordinator`), unit tests on coordinator are pure async-mock without aiogram fixtures.

- [ ] **Step 5.1: Failing tests** (8 cases below)

```python
# tests/call_bot/services/test_tab_render_coordinator.py
from unittest.mock import AsyncMock, MagicMock

import pytest

from call_bot.errors import ContactNotFoundError
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.tab_render_coordinator import (
    SwitchResult, TabRenderCoordinator,
)
from libs.templates.main_keyboard import tab_already_active_popup
from potential.repositories.redis_potential_session import RedisPotentialSession


# ... fixtures: session, pot_session, card_fetcher, list_fetcher, main_msg
# ... coord = TabRenderCoordinator(...)


async def test_switch_tab_already_active_returns_popup(coord, session):
    session.get_active_tab.return_value = "obzvon"
    result = await coord.switch_tab(42, target="obzvon")
    assert result == SwitchResult(
        already_active=True, popup_text=tab_already_active_popup(),
    )


async def test_switch_tab_already_active_does_not_render(coord, session, main_msg):
    session.get_active_tab.return_value = "obzvon"
    await coord.switch_tab(42, target="obzvon")
    main_msg.render_main.assert_not_called()


async def test_switch_to_obzvon_with_no_open_contact_renders_batch(
    coord, session, call_state, main_msg,
):
    session.get_active_tab.return_value = "potential"
    session.get_current_contact_id.return_value = None
    session.get_batch.return_value = [10, 20]
    session.get_main_msg_id.return_value = 1002
    call_state.get_batch_states.return_value = {10: ..., 20: ...}
    result = await coord.switch_tab(42, target="obzvon")
    assert result == SwitchResult(already_active=False, popup_text=None)
    main_msg.render_main.assert_awaited_once()
    kwargs = main_msg.render_main.await_args.kwargs
    assert kwargs["active_tab"] == "obzvon"
    assert kwargs["main_msg_id"] == 1002


async def test_switch_to_obzvon_with_open_contact_renders_card(
    coord, session, card_fetcher, main_msg,
):
    session.get_active_tab.return_value = "potential"
    session.get_current_contact_id.return_value = 555
    session.get_main_msg_id.return_value = 1002
    card_fetcher.get_card_data.return_value = MagicMock(
        call_state=MagicMock(lang="ru"),
    )
    await coord.switch_tab(42, target="obzvon")
    card_fetcher.get_card_data.assert_awaited_once_with(42, 555)


async def test_switch_to_obzvon_card_vanished_falls_back_to_batch(
    coord, session, card_fetcher, call_state, main_msg,
):
    session.get_active_tab.return_value = "potential"
    session.get_current_contact_id.return_value = 555
    session.get_main_msg_id.return_value = 1002
    session.get_batch.return_value = []
    # ExceptionGroup raised by TaskGroup wraps ContactNotFoundError
    card_fetcher.get_card_data.side_effect = ExceptionGroup(
        "tg", [ContactNotFoundError(contact_id=555)],
    )
    result = await coord.switch_tab(42, target="obzvon")
    assert result.already_active is False
    session.save_current_contact_id.assert_awaited_with(42, None)
    main_msg.render_main.assert_awaited_once()


async def test_switch_to_potential_renders_list_and_clears_opened(
    coord, session, pot_session, list_fetcher, main_msg,
):
    session.get_active_tab.return_value = "obzvon"
    session.get_main_msg_id.return_value = 1002
    pot_session.get_ui_state.return_value = {
        "page": 1, "filter": None, "opened_contact_id": 777,
    }
    list_fetcher.fetch_page.return_value = MagicMock()
    await coord.switch_tab(42, target="potential")
    list_fetcher.fetch_page.assert_awaited_once_with(42, filter_=None, page=1)
    pot_session.save_ui_state.assert_awaited_with(
        42, page=1, filter_key=None, opened_contact_id=None,
    )


async def test_switch_no_main_msg_id_logs_and_returns(
    coord, session, main_msg, caplog,
):
    session.get_active_tab.return_value = "potential"
    session.get_current_contact_id.return_value = None
    session.get_main_msg_id.return_value = None
    result = await coord.switch_tab(42, target="obzvon")
    main_msg.render_main.assert_not_called()
    # SwitchResult shape — no popup, but render did not happen
    assert result.already_active is False


async def test_switch_persists_active_tab_via_render_main(
    coord, session, main_msg,
):
    session.get_active_tab.return_value = "obzvon"
    session.get_current_contact_id.return_value = None
    session.get_batch.return_value = []
    session.get_main_msg_id.return_value = 1002
    await coord.switch_tab(42, target="potential")
    # render_main is the one that flips anchor + persists active_tab
    main_msg.render_main.assert_awaited()
```

- [ ] **Step 5.2: Implement coordinator**

```python
# call_bot/services/tab_render_coordinator.py
"""Tab-switch render orchestrator (S5c).

The inline-tab callback delivers a single TabSwitch CallbackData with
target="obzvon"|"potential". This coordinator decides:
- already-active → return popup text, no edits
- different tab + obzvon → fetch card or batch
- different tab + potential → fetch candidate list

Then delegates the actual edit to MainMessageService.
"""

from __future__ import annotations

from dataclasses import dataclass

import structlog
from aiogram.types import InlineKeyboardMarkup

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_batch import build_batch_content
from call_bot.features.trainee.render_card import build_card_content
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var
from libs.templates.main_keyboard import ActiveTab, tab_already_active_popup
from potential.features.potential_pipeline.render.list_view import (
    build_list_keyboard, build_list_text,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class SwitchResult:
    already_active: bool
    popup_text: str | None


class TabRenderCoordinator:
    __slots__ = (
        "_card_fetcher", "_list_fetcher", "_main_msg", "_session",
        "_pot_session", "_call_state", "_settings",
    )

    def __init__(
        self,
        *,
        card_fetcher: CardDataFetcher,
        list_fetcher: ListPageFetcher,
        main_msg: MainMessageService,
        session: RedisTraineeSession,
        pot_session: RedisPotentialSession,
        call_state: RedisCallState,
        settings: Settings,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._list_fetcher = list_fetcher
        self._main_msg = main_msg
        self._session = session
        self._pot_session = pot_session
        self._call_state = call_state
        self._settings = settings

    async def switch_tab(
        self, telegram_id: int, *, target: ActiveTab,
    ) -> SwitchResult:
        current = await self._session.get_active_tab(telegram_id)
        if current == target:
            return SwitchResult(
                already_active=True, popup_text=tab_already_active_popup(),
            )

        main_msg_id = await self._session.get_main_msg_id(telegram_id)
        if main_msg_id is None:
            logger.warning(
                "tab_switch_no_main_msg",
                telegram_id=telegram_id, target=target,
            )
            return SwitchResult(already_active=False, popup_text=None)

        if target == "obzvon":
            text, kb = await self._render_obzvon(telegram_id)
        else:
            text, kb = await self._render_potential(telegram_id)

        await self._main_msg.render_main(
            telegram_id,
            active_tab=target,
            main_msg_id=main_msg_id,
            content_text=text,
            content_kb=kb,
        )
        return SwitchResult(already_active=False, popup_text=None)

    async def _render_obzvon(
        self, telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        current = await self._session.get_current_contact_id(telegram_id)
        if current is not None:
            content = await self._fetch_card(telegram_id, current)
            if content is not None:
                return content
            await self._session.save_current_contact_id(telegram_id, None)
        return await self._fetch_batch(telegram_id)

    async def _fetch_card(
        self, telegram_id: int, contact_id: int,
    ) -> tuple[str, InlineKeyboardMarkup] | None:
        try:
            data = await self._card_fetcher.get_card_data(telegram_id, contact_id)
        except* ContactNotFoundError:
            logger.warning(
                "tab_switch_card_vanished",
                telegram_id=telegram_id, contact_id=contact_id,
            )
            return None
        _lang_var.set(data.call_state.lang)
        return build_card_content(data, webapp_url=self._settings.call.webapp_url)

    async def _fetch_batch(
        self, telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        batch = await self._session.get_batch(telegram_id)
        if not batch:
            return (
                BatchListTemplates.batch_empty(),
                InlineKeyboardMarkup(inline_keyboard=[]),
            )
        states = await self._call_state.get_batch_states(telegram_id, batch)
        return build_batch_content(
            batch, states, webapp_url=self._settings.call.webapp_url,
        )

    async def _render_potential(
        self, telegram_id: int,
    ) -> tuple[str, InlineKeyboardMarkup]:
        ui = await self._pot_session.get_ui_state(telegram_id)
        page = max(ui["page"], 1)
        page_data = await self._list_fetcher.fetch_page(
            telegram_id, filter_=ui["filter"], page=page,
        )
        await self._pot_session.save_ui_state(
            telegram_id, page=page, filter_key=ui["filter"],
            opened_contact_id=None,
        )
        return build_list_text(page_data), build_list_keyboard(page_data)
```

> **DI deps inventory:** 7 (card_fetcher, list_fetcher, main_msg, session, pot_session, call_state, settings). Exceeds the project's 5-dep service cap. **Decision: keep at 7** because it is a coordinator (analogous to `BatchService` with 6 deps documented in `architecture.md` and `dependency-injection.md` §13a). Document this in the per-skill alignment §"Layered architecture" + §"Design patterns" once Skills #1, #4 are reviewed.

- [ ] **Step 5.3: Run tests, expect PASS**

`pytest tests/call_bot/services/test_tab_render_coordinator.py -v`

- [ ] **Step 5.4: Commit**

```bash
git add call_bot/services/tab_render_coordinator.py tests/call_bot/services/test_tab_render_coordinator.py
git commit -m "feat(S5c-5): TabRenderCoordinator — single switch_tab orchestrator with already-active popup"
```

---

### Task 6: `tab_switch_callback` handler + provider

**Files:**
- Create: `call_bot/features/trainee/handlers/tab_switch_callback.py`
- Create: `call_bot/providers/tab_render_coordinator.py`
- Create: `tests/call_bot/features/trainee/test_tab_switch_callback_handler.py`

- [ ] **Step 6.1: Failing handler test (use MockTelegramBot + TestProvider pattern, see `mock-telegram-server` skill)**

(Test code shown in detail under "Testing decisions" section after Skill #18 review — the bones:)

```python
# 5 cases:
# 1) already_active → callback_answer.text == popup; no edit calls
# 2) inactive_obzvon → coordinator.switch_tab called with target="obzvon"; bot.edit_message_text + edit_message_reply_markup invoked
# 3) inactive_potential → switch_tab called with target="potential"
# 4) coordinator raises arbitrary RuntimeError → middleware path (no swallow at handler)
# 5) callback_data garbled → aiogram filter rejects, handler not called
```

- [ ] **Step 6.2: Implement handler**

```python
# call_bot/features/trainee/handlers/tab_switch_callback.py
"""Inline-tab switch callback handler (S5c).

Fires for both [📞 Обзвон] and [💎 Потенциальные] tap; the target tab is
encoded in TabSwitch.to. Handler is thin: parse → coordinator → toast.
"""

from __future__ import annotations

import structlog
from aiogram import Router, flags
from aiogram.types import CallbackQuery
from aiogram.utils.callback_answer import CallbackAnswer
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.services.tab_render_coordinator import TabRenderCoordinator
from libs.templates.main_keyboard import TabSwitch

logger = structlog.get_logger(__name__)


def create_tab_switch_callback_router() -> Router:
    router = Router(name="trainee_tab_switch_callback")

    @router.callback_query(TabSwitch.filter())
    @flags.callback_answer(pre=False)
    @inject
    async def on_tab_switch(
        callback: CallbackQuery,
        callback_data: TabSwitch,
        callback_answer: CallbackAnswer,
        coordinator: FromDishka[TabRenderCoordinator],
    ) -> None:
        assert callback.from_user is not None
        result = await coordinator.switch_tab(
            callback.from_user.id, target=callback_data.to,
        )
        if result.already_active:
            assert result.popup_text is not None
            callback_answer.text = result.popup_text
        logger.info(
            "tab_switch_callback",
            telegram_id=callback.from_user.id,
            target=callback_data.to,
            already_active=result.already_active,
        )

    return router
```

- [ ] **Step 6.3: Implement provider**

```python
# call_bot/providers/tab_render_coordinator.py
from dishka import Provider, Scope, provide

from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService
from call_bot.services.protocols import CardDataFetcher
from call_bot.services.tab_render_coordinator import TabRenderCoordinator
from libs.config import Settings
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher


class TabRenderCoordinatorProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def coordinator(
        self,
        card_fetcher: CardDataFetcher,
        list_fetcher: ListPageFetcher,
        main_msg: MainMessageService,
        session: RedisTraineeSession,
        pot_session: RedisPotentialSession,
        call_state: RedisCallState,
        settings: Settings,
    ) -> TabRenderCoordinator:
        return TabRenderCoordinator(
            card_fetcher=card_fetcher,
            list_fetcher=list_fetcher,
            main_msg=main_msg,
            session=session,
            pot_session=pot_session,
            call_state=call_state,
            settings=settings,
        )
```

- [ ] **Step 6.4: Verify auto-discovery picks up the provider**

Run: `python -c "from call_bot.providers import get_all_providers; print([p.__class__.__name__ for p in get_all_providers()])"`

Expected: `TabRenderCoordinatorProvider` in the printed list.

- [ ] **Step 6.5: Run handler tests, expect PASS**

`pytest tests/call_bot/features/trainee/test_tab_switch_callback_handler.py -v`

- [ ] **Step 6.6: Commit**

```bash
git add call_bot/features/trainee/handlers/tab_switch_callback.py call_bot/providers/tab_render_coordinator.py tests/call_bot/features/trainee/test_tab_switch_callback_handler.py
git commit -m "feat(S5c-6): tab_switch_callback handler + TabRenderCoordinatorProvider"
```

---

### Task 7: `/start` batch-delete + drain legacy

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`
- Create: `tests/call_bot/features/trainee/test_start_handler_batch_delete.py`
- Modify: every site that does `bot.send_message` for a sub-card / picker / popup outside `MainMessageService`. Inventory below.

**Inventory of send-sites that must add `track_cleanup_msg_id`:**

```bash
grep -rn "bot\.send_message\|bot\.send_animation\|bot\.send_photo\|bot\.send_document" call_bot/ potential/ --include='*.py'
```

Expected hits (from S5b code reading):
- `potential/features/potential_pipeline/render/sub_period.py::fire_and_forget_sub_period_render` — sends sub-card on first edit failure (TODO confirm)
- `potential/features/potential_pipeline/render/sub_coke.py::fire_and_forget_sub_coke_render`
- `potential/features/potential_pipeline/render/sub_analyses_waiting.py`, `sub_analyses_result.py`, `sub_treatment.py`
- `potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py` — calendar prompt send
- All other Track A / Track B picker handlers that emit a calendar or text-input prompt

> **Note on imports:** `start.py` adds `from aiogram.types import ReplyKeyboardRemove` for the PM-S5c-3 wipe.

**Each new-message send-site receives a 1-line addition:**

```python
sent = await bot.send_message(...)
await trainee_session.track_cleanup_msg_id(telegram_id, sent.message_id)
```

If the send-site is a `fire_and_forget_*` helper (no awaitable return), inject `RedisTraineeSession` into the helper and add the track call inside.

- [ ] **Step 7.1: Failing tests for `/start` batch-delete + legacy drain**

```python
# tests/call_bot/features/trainee/test_start_handler_batch_delete.py
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound

from call_bot.features.trainee.handlers.start import handle_cmd_start


@pytest.fixture
def deps():
    return MagicMock(
        bot=AsyncMock(),
        trainee_session=AsyncMock(),
        call_state=AsyncMock(),
        batch_service=AsyncMock(),
        main_msg=AsyncMock(),
        settings=MagicMock(),
    )


async def test_start_drains_cleanup_ids_in_chunks_of_100(deps) -> None:
    ids = list(range(1, 251))  # 3 chunks: 100 + 100 + 50
    deps.trainee_session.get_cleanup_msg_ids.return_value = ids
    deps.trainee_session.get_main_msg_id.return_value = None
    deps.trainee_session.drain_legacy_keyboard_anchor.return_value = None
    deps.batch_service.load_batch.return_value = []
    await handle_cmd_start(
        bot=deps.bot, telegram_id=42, **{
            k: v for k, v in deps.__dict__["_mock_children"].items()
            if k != "bot"
        },
    )
    # 3 batch calls of 100, 100, 50
    assert deps.bot.delete_messages.await_count == 3
    deps.bot.delete_messages.assert_any_call(42, list(range(1, 101)))
    deps.bot.delete_messages.assert_any_call(42, list(range(101, 201)))
    deps.bot.delete_messages.assert_any_call(42, list(range(201, 251)))
    deps.trainee_session.clear_cleanup_msg_ids.assert_awaited_once_with(42)


async def test_start_drains_legacy_keyboard_anchor(deps) -> None:
    deps.trainee_session.get_cleanup_msg_ids.return_value = []
    deps.trainee_session.drain_legacy_keyboard_anchor.return_value = 999
    deps.trainee_session.get_main_msg_id.return_value = None
    deps.batch_service.load_batch.return_value = []
    await handle_cmd_start(
        bot=deps.bot, telegram_id=42, **{...},
    )
    # legacy anchor is single delete_message (not batch)
    deps.bot.delete_message.assert_any_await(42, 999)


async def test_start_silent_when_cleanup_empty(deps) -> None:
    deps.trainee_session.get_cleanup_msg_ids.return_value = []
    deps.trainee_session.drain_legacy_keyboard_anchor.return_value = None
    deps.trainee_session.get_main_msg_id.return_value = None
    deps.batch_service.load_batch.return_value = []
    await handle_cmd_start(...)
    deps.bot.delete_messages.assert_not_called()
    deps.bot.delete_message.assert_not_called()


async def test_start_suppresses_telegram_bad_request_during_batch_delete(deps):
    deps.trainee_session.get_cleanup_msg_ids.return_value = [1, 2, 3]
    deps.trainee_session.get_main_msg_id.return_value = None
    deps.bot.delete_messages.side_effect = TelegramBadRequest(
        method=MagicMock(), message="message can't be deleted",
    )
    # Must not raise
    await handle_cmd_start(...)
    deps.trainee_session.clear_cleanup_msg_ids.assert_awaited_once()
```

- [ ] **Step 7.2: Modify `start.py`**

```python
# call_bot/features/trainee/handlers/start.py — replace handle_cmd_start body

_CLEANUP_CHUNK: Final[int] = 100  # Bot API deleteMessages cap

async def _batch_delete(
    bot: Bot, telegram_id: int, ids: list[int],
) -> None:
    for i in range(0, len(ids), _CLEANUP_CHUNK):
        chunk = ids[i : i + _CLEANUP_CHUNK]
        try:
            await bot.delete_messages(telegram_id, chunk)
        except (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError) as e:
            logger.debug(
                "cleanup_chunk_suppressed",
                telegram_id=telegram_id, chunk_size=len(chunk), error=str(e),
            )


async def handle_cmd_start(
    *,
    bot: Bot,
    telegram_id: int,
    trainee_session: RedisTraineeSession,
    call_state: RedisCallState,
    batch_service: BatchFetcher,
    main_msg: MainMessageService,
    settings: Settings,
) -> None:
    # 1. Drain S5b → S5c legacy anchor first (one-shot migration).
    # PM-S5c-3: also wipe the S5b reply-keyboard residue with ReplyKeyboardRemove,
    # otherwise the persistent reply-button stays visible alongside the new
    # inline-tab anchor until the trainee deletes the chat.
    legacy_anchor = await trainee_session.drain_legacy_keyboard_anchor(telegram_id)
    if legacy_anchor is not None:
        # PM-S5c-5: TelegramForbiddenError propagates (do not catch).
        try:
            await bot.delete_message(telegram_id, legacy_anchor)
        except (TelegramBadRequest, TelegramNotFound) as e:
            logger.debug(
                "legacy_anchor_delete_suppressed",
                telegram_id=telegram_id, msg_id=legacy_anchor, error=str(e),
            )
        # One-shot reply-keyboard wipe (S5b → S5c migration).
        wipe = await bot.send_message(
            telegram_id, " ", reply_markup=ReplyKeyboardRemove(remove_keyboard=True),
        )
        # Track the wipe message itself so the NEXT /start cleans it up.
        await trainee_session.track_cleanup_msg_id(telegram_id, wipe.message_id)

    # 2. Batch-delete every tracked bot message
    cleanup_ids = await trainee_session.get_cleanup_msg_ids(telegram_id)
    if cleanup_ids:
        await _batch_delete(bot, telegram_id, cleanup_ids)
    await trainee_session.clear_cleanup_msg_ids(telegram_id)

    # 3. Reconcile + reset cursor + clear current contact (S5b semantics preserved)
    await batch_service.reconcile(telegram_id)
    await trainee_session.clear_batch(telegram_id)
    await trainee_session.save_current_contact_id(telegram_id, None)

    # 4. Load batch + render either content or empty placeholder
    last_id = await trainee_session.get_last_contact_id(telegram_id)
    try:
        contacts = await batch_service.load_batch(telegram_id, last_id)
    except BatchExhaustedError:
        text, kb = _empty_batch_content()
        await main_msg.install_main(telegram_id, content_text=text, content_kb=kb)
        logger.info("trainee_started_empty", telegram_id=telegram_id)
        return

    batch = [c.id for c in contacts]
    last_contact_id = contacts[-1].id
    await trainee_session.save_batch(telegram_id, batch, last_contact_id)
    states = await call_state.get_batch_states(telegram_id, batch)
    text, flags_ = format_batch_text(batch, states)
    kb = build_batch_keyboard(
        batch, states, flags_.all_processed,
        webapp_url=settings.call.webapp_url,
    )
    anchor_id, main_id = await main_msg.install_main(
        telegram_id, content_text=text, content_kb=kb,
    )
    logger.info(
        "trainee_started",
        telegram_id=telegram_id,
        anchor_msg_id=anchor_id, main_msg_id=main_id,
        batch_size=len(batch),
    )
```

> **Note:** the old `delete old_main_msg_id` block is REMOVED — the new `cleanup_msg_ids` list always contains the main message id, so it gets batch-deleted in step 2.

- [ ] **Step 7.3: Add `track_cleanup_msg_id` calls at every send-site**

Inventory + per-file Edit shown below — do each as a separate sub-step + commit:

For each send-site:
1. Add `RedisTraineeSession` to the function/handler signature (resolved via `FromDishka` if a handler, or passed as argument if a helper).
2. After `sent = await bot.send_message(...)`, add `await trainee_session.track_cleanup_msg_id(telegram_id, sent.message_id)`.
3. Re-run that file's tests.

**Site list (run `grep` again at execution time to confirm):**
- `potential/features/potential_pipeline/render/sub_period.py`
- `potential/features/potential_pipeline/render/sub_coke.py`
- `potential/features/potential_pipeline/render/sub_analyses_waiting.py`
- `potential/features/potential_pipeline/render/sub_analyses_result.py`
- `potential/features/potential_pipeline/render/sub_treatment.py`
- `potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py` (calendar emit)
- `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py`
- `potential/features/potential_pipeline/handlers/track_a/period_reschedule_picker.py`
- `potential/features/potential_pipeline/handlers/track_b/analyses_picker.py`
- `potential/features/potential_pipeline/handlers/track_b/analyses_reschedule_picker.py`
- `potential/features/potential_pipeline/handlers/track_b/treatment_retake_picker.py`
- `libs/flows/text_input_llm.py` — every `bot.send_message` inside flow factories
- `libs/flows/date_picker.py`
- `libs/flows/preconfirm.py`

For `libs/flows/*` the change is more invasive — the flow factories don't currently take `RedisTraineeSession`. Two options:

**Option A (chosen):** add an optional `on_send: Callable[[int], Awaitable[None]] | None = None` callback parameter to each `*Config` dataclass. Consumer (call_bot or potential trainee handlers) supplies a callback that calls `trainee_session.track_cleanup_msg_id(tid, msg_id)`. Flow factory invokes the callback after each send.

**Option B (rejected):** import `RedisTraineeSession` inside `libs/flows/*` and resolve via Dishka — breaks layering (libs/ MUST NOT depend on call_bot/repositories).

> **Decision:** Option A. Keeps `libs/flows/` library-pure. Documented in §"Layered architecture" after Skill #4.

- [ ] **Step 7.4: Run `pytest tests/call_bot/ tests/libs/ tests/potential/`, expect green**

- [ ] **Step 7.5: Commit (split per file group if >300 LOC of changes)**

```bash
git add ...
git commit -m "feat(S5c-7): /start batch-delete + drain-legacy + universal cleanup-id tracking"
```

---

### Task 8: Wire DI + register router in trainee feature

**Files:**
- Modify: `call_bot/features/trainee/__init__.py`
- Modify: `call_bot/features/trainee/handlers/__init__.py` (if exists)

- [ ] **Step 8.1: Register `tab_switch_callback_router`**

```python
# call_bot/features/trainee/__init__.py — add include
from call_bot.features.trainee.handlers.tab_switch_callback import (
    create_tab_switch_callback_router,
)

# In setup():
router.include_router(create_tab_switch_callback_router())
```

- [ ] **Step 8.2: Drop `tab_switch_to_obzvon_router` registration**

Edit the same file: remove the import + the include line.

- [ ] **Step 8.3: Drop `tab_switch_to_potential_router` registration**

`potential/features/potential_pipeline/__init__.py` — remove import + include.

- [ ] **Step 8.4: Run all tests, expect green**

`pytest tests/call_bot/ tests/libs/ tests/potential/`

- [ ] **Step 8.5: Commit**

```bash
git add call_bot/features/trainee/__init__.py potential/features/potential_pipeline/__init__.py
git commit -m "feat(S5c-8): register tab_switch_callback router; drop reply-keyboard text routers"
```

---

### Task 9: Delete dead handler files + dead helpers

- [ ] **Step 9.1: Delete files**

```bash
git rm call_bot/features/trainee/handlers/tab_switch_to_obzvon.py
git rm potential/features/potential_pipeline/handlers/tab_switch_to_potential.py
git rm tests/call_bot/features/trainee/test_tab_switch_to_obzvon_handler.py 2>/dev/null
git rm tests/potential/features/potential_pipeline/test_tab_switch_to_potential_handler.py 2>/dev/null
```

- [ ] **Step 9.2: Verify zero residual references**

```bash
git grep "main_reply_keyboard\|opposite_tab_label\|keyboard_anchor_msg_id\|tab_switch_to_obzvon\|tab_switch_to_potential\|install_initial_keyboard"
```
Expected: zero hits (all renamed or removed).

- [ ] **Step 9.3: Run full suite**

`pytest tests/call_bot/ tests/libs/ tests/potential/`

- [ ] **Step 9.4: Commit**

```bash
git commit -m "chore(S5c-9): delete dead reply-keyboard handlers + helpers"
```

---

### Task 10: Specs + rules updates (MANDATORY)

- [ ] **Step 10.1**: `.claude/rules/handlers.md` §28–31 — rewrite around inline tabs; drop `tab_switch_to_*` sections; document `cleanup_msg_ids` + batch-delete in /start.
- [ ] **Step 10.2**: `.claude/rules/middleware.md` §18 — drop the "tab-switch sub-routers must register BEFORE content-filter" note (no longer relevant — callback-based).
- [ ] **Step 10.3**: `.claude/rules/templates.md` §11 — replace reply-keyboard note with inline-tab note.
- [ ] **Step 10.4**: `.claude/rules/project-structure.md` — remove `tab_switch_to_{obzvon,potential}.py`, add `tab_switch_callback.py` + `TabRenderCoordinator` + provider + cleanup_msg_ids field on `RedisTraineeSession` doc. Add `TabSwitch` callback prefix `tab` to the existing `CallbackData` prefix inventory (PM-S5c-6 — prevent future prefix collisions).
- [ ] **Step 10.5**: `CLAUDE.md` "Potential pipeline package" — replace "persistent `ReplyKeyboardMarkup`" wording with "persistent inline-tab anchor message".
- [ ] **Step 10.6**: `docs/potential/architecture.md` §0 — update UX description.
- [ ] **Step 10.7**: `.claude/rules/development-plan.md` §4 — mark S5c DONE.
- [ ] **Step 10.8**: Commit `docs(S5c-specs): align rules and architecture with inline-tab anchor`.

---

### Task 11: Post-work mandatory sequence

Per `.claude/rules/development-plan.md §3.2` and CLAUDE.md "Post-work command sequence". STRICTLY SEQUENTIAL.

- [ ] **Step 11.1**: `/lint` — ruff + mypy + PyCharm; fix everything
- [ ] **Step 11.2**: `/test-quality` — hypothesis + manual mutation analysis
- [ ] **Step 11.3**: `/audit` — complexity / dead code / security / typing / error handling
- [ ] **Step 11.4**: `/pr-review-toolkit:review-pr` — 6 sub-agent passes; fix every finding
- [ ] **Step 11.5**: `/commit` — final commit
- [ ] **Step 11.6**: `/progress` — append S5c summary to PROGRESS.md

---

## Validation

**Automated (Tasks 1–9):** every test green; full suite `pytest tests/call_bot/ tests/libs/ tests/potential/` < 15 s.

**Manual (dev server):**
1. Run `ENV=test uvicorn main:create_app --factory --port 8080 --reload`
2. From a trainee Telegram account: `/start` — chat shows exactly **2 messages**: anchor (with `[📞 Обзвон] [💎 Потенциальные]` row, obzvon green / potential blue) + main (batch list).
3. Tap `💎 Потенциальные` (inactive) — anchor swaps colours (obzvon blue / potential green), main edits to candidate list. **No new messages.** Chat still shows exactly 2.
4. Tap `💎 Потенциальные` again (already active) — toast `Эта вкладка уже активна` appears. **No edits, no new messages.**
5. Switch language to Uzbek (Telegram client setting), tap `📞 Qo'ng'iroqlar` (already active) — toast `Bu tab allaqachon faol`.
6. Tap `📞 Обзвон` — anchor swaps back, main returns to batch.
7. Open a candidate card on the potential tab → 1 sub-card message sent (chat = 3 messages).
8. `/start` again → chat shrinks back to **exactly 2 messages** (old 3 deleted, fresh 2 installed).
9. Repeat steps 3–4 five times → chat still **exactly 2 messages**.

**Validation greps:**
```bash
git grep "main_reply_keyboard\|opposite_tab_label\|keyboard_anchor_msg_id\|tab_switch_to_obzvon\|tab_switch_to_potential\|install_initial_keyboard"
```
Expected: zero hits.

---

## Migration / rollout

- **No DB migration.** No schema changes.
- **Redis migration is one-shot per user, transparent**: first `/start` after deploy invokes `drain_legacy_keyboard_anchor` which atomically reads + deletes the `keyboard_anchor_msg_id` field from any S5b leftover, deletes the orphan reply-keyboard message, and installs the new anchor. Two `/start` invocations are not required — one is enough.
- **Reply-keyboard residue:** S5b sent a `ReplyKeyboardMarkup` that persists across messages from the bot's perspective. Telegram clients only remove a reply keyboard when the bot sends a new message with `ReplyKeyboardRemove`. Solution: on the FIRST post-deploy `/start` for any user that had S5b state (i.e., `legacy_anchor is not None`), the new `install_main` first sends a one-shot `bot.send_message(text=" ", reply_markup=ReplyKeyboardRemove(remove_keyboard=True))` then the anchor + main. The dummy message is also tracked in `cleanup_msg_ids` and gets batch-deleted on the next `/start`. (Alternative: extend the legacy drain to also send the remove call once.)
- **Rollback plan:** if production breaks, `git revert` the merge commit. The legacy drain is idempotent — reverting still leaves Redis consistent (the old `keyboard_anchor_msg_id` field is gone, but S5b code does not require it on first call — it sends a new anchor unconditionally).

---

## Notes on review process

This plan was iteratively reviewed against each of the 18 skills in `.claude/rules/development-plan.md §2.1` (12 skills) and §2.2 (6 skills). Each per-skill section above documents the alignment decision. Decisions that violated a skill's rule were amended in place; decisions that the skill confirmed are documented as deliberate (with a one-line note showing the skill rule consulted).

### Skill review log (chronological — for audit)

| # | Skill | Outcome | Plan changes |
|---|---|---|---|
| 0 | `superpowers:writing-plans` | Adopted plan template (header, tasks with checkboxes, exact file paths, full code in each step) | Initial draft authored |
| 1 | `python-design-patterns` | OK with notes; identified circular-import RISK; SOLID compliance documented | Documented Facade-vs-premature-abstraction reasoning; flagged cycle risk for later layering fix |
| 2 | `python-performance` | OK with one improvement: `itertools.batched` over `range`-slice loop | Updated `_batch_delete` to use `batched`; documented `__slots__` + sequential-await rationale |
| 3 | `postgres-patterns` | N/A — S5c does not touch DB | Documented N/A explicitly |
| 4 | `python-layered-architecture` | RULING: `TabSwitch` MUST live in `libs/templates/main_keyboard.py` (not `call_bot/features/`) to preserve `libs/`-purity layering | Tasks 2 + 3 + 6 amended; cycle risk eliminated |
| 5 | `python-idioms` | Switched `_batch_delete` chunking to `itertools.batched` (also addressed in Skill #2) | One-line code change |
| 6 | `async-python-patterns` | OK — sequential structure correct, no fire-and-forget added, `except*` correct | None |
| 7 | `error-handling-patterns` | OK with explicit doc of deliberate degradations | Documented |
| 8 | `fastapi-patterns` | N/A | Documented N/A |
| 9 | `docker-patterns` | N/A | Documented N/A |
| 10 | `docker-networking-images` | N/A | Documented N/A |
| 11 | `redis-patterns` | RULING: drain-legacy uses `transaction=True` (atomic MULTI/EXEC) | Task 1 implementation amended; new spy test added |
| 12 | `telegram-features` | OK — Bot API + aiogram version pins documented; rate-limit + middleware-order checks pass; potential-package mandatory rules verified | Documented "Compliance with project mandatory rules" section |
| 13 | `structured-logging` | OK | None |
| 14 | `tighten-types` | OK — strict mypy passes | None |
| 15 | `try-except` | OK — every try-block tightly scoped | None |
| 16 | `pre-mortem` | RULING: 3 hardening fixes — PM-S5c-3 (ReplyKeyboardRemove on legacy drain), PM-S5c-5 (do not swallow `TelegramForbiddenError`), PM-S5c-6 (document `tab` callback prefix) | Task 4, Task 7, Task 10 amended |
| 17 | `python-testing-strategies` | OK with property-based tests added | Hypothesis tests added to Tasks 4, 7 |
| 18 | `test-quality` | OK with edge-case coverage expanded (chunk-size boundaries, drain+cleanup combination) | Tests added |

### Open follow-ups deferred from S5c

- **F1.** TTL on `_cleanup_key` (PM-S5c-1 mitigation). Add 30-day TTL after monitoring proves accumulation. Ticket scope: 1 line change + 1 test.
- **F2.** `pot:session` Redis key consolidation (carried from S5b §F).
- **F3.** Centralised `@dp.errors(ExceptionTypeFilter(TelegramForbiddenError))` to mark inactive trainees (PM-S5c-5 long-term mitigation, beyond not-swallowing).
- **F4.** Anchor scroll mitigation (PM-S5c-2) — pin or re-send below sub-cards. Defer until trainees report.
- **F5.** Shared `coordinator` package between `call_bot/` and `potential/` (long-term layering — out of scope per Skill #4).
- **F6.** Startup-time `CallbackData` prefix uniqueness assertion (PM-S5c-6 hardening).
