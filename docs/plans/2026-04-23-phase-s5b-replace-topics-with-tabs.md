# Phase S5b — Replace forum-topics with single-chat reply-keyboard tabs — Implementation Plan

> **For agentic workers:** Per project rule 3.1.4 (no subagents for plan writing or execution). Read the full plan and execute inline in the main context, step-by-step. Steps use checkbox (`- [ ]`) syntax for tracking. After every task: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s) and commit.

**Goal:** Trainees use a single private DM with a persistent one-button `ReplyKeyboardMarkup` to switch between two tabs: `📞 Обзвон` (call work) and `💎 Потенциальные` (pipeline candidates). One main message in the root DM is rewritten on every tab switch / batch render / contact card render / candidate-list render / sub-card render / FSM picker render. Forum-topics are completely removed (`createForumTopic`, `closeForumTopic`, `reopenForumTopic`, `deleteForumTopic`, `message_thread_id` arguments, topic services, topic providers, topic protocols, `TopicFilter`). Onboarding (3-step "Список контактов / Как звонить / После звонка" + "Понял" cascade) is removed; `/start` shows the batch list (or empty placeholder) directly. Webhook `CALL_END` / `CALL_ANSWER` write to `RedisCallState` always; render only when `active_tab == "obzvon"` AND `current_contact_id == webhook.contact_id`. Free switching: trainee tabs to `💎 Потенциальные` whenever; on return, `TraineeCardService.fetch_card` reads live `RedisCallState` and `render_card` paints the up-to-date state.

**Architecture:** Single main message per chat, identified by `main_msg_id` in Redis. `RedisTraineeSession` gains `active_tab: "obzvon" | "potential"`, `main_msg_id: int`, `current_contact_id: int | None`. `RedisPotentialSession` deprecates its own `msg_id` and `thread_id` fields (the main_msg_id field on `RedisTraineeSession` is the single source of truth). The `📞 Обзвон` tab handler renders the contact card if `current_contact_id is not None` else the batch list. The `💎 Потенциальные` tab handler ALWAYS renders the candidate list (page + filter from session) — never restores an opened candidate card. ONE persistent reply-keyboard above the input bar shows the OPPOSITE tab (the action you can take, not an "active marker"). Reply keyboard is sent on first `/start` and re-sent on each tab switch; never `ReplyKeyboardRemove`-d. New tab-switch handlers use `Message.text` filters (`F.text.in_({...})`) accepting both RU and UZ labels.

**Tech Stack:** Python 3.13+, aiogram 3.27+ (`ReplyKeyboardMarkup`, `KeyboardButton`, `is_persistent=True`, `resize_keyboard=True`, no forum-topic Bot API methods used after S5b), `asyncpg` Pool (no schema changes), `RedisStorage` 7-day TTL FSM (S1b), `events_isolation` Dispatcher serialization (S1b), pytest-asyncio + `MockTelegramBot` (mock_server) — needs new mock-server entries for `sendMessage` with `reply_markup=ReplyKeyboardMarkup`, no new aiogram-calendar usage. Reuses existing `TraineeCardService`, `BatchService`, `ListPageService`, `RedisCallState` unchanged.

---

## Scope boundaries (what S5b does NOT do)
- **Onboarding, "Понял", `OnboardingTemplates`, `save_onboarding_step` / `get_onboarding_step`** — fully deleted. The trainee is briefed outside the bot.
- **Two-Redis-key cleanup (`pot:session:{tid}` → fold into `trainee:session:{tid}`)** — DO NOT consolidate the Redis keys in this phase. Both keys keep their own data (TTLs, namespaces) but `pot:session.thread_id` and `pot:session.msg_id` fields are removed; the new `main_msg_id` lives on `trainee:session`. Folding into one repository class is a separate cleanup, not in S5b scope (out-of-scope to keep diff focused; see "Follow-up" §F).
- **Mini App refactor** — Mini App keeps its current behavior. After Mini App close, the existing `PUT /api/webapp/form/{id}` flow already triggers a card re-render (best-effort); we add `active_tab`-aware filtering inside the existing `_render_card_best_effort` helper but do NOT touch any Mini App code.
- **`ReplyKeyboardRemove` for special states** — intentionally never sent. The reply-keyboard is persistent throughout the entire session.
- **i18n re-translation** — reuse existing translations (`💎 Потенциальные` / `💎 Potensial`, `📞 Обзвон` / `📞 Qo'ng'iroqlar`). Tab handlers use `F.text.in_({...})` with both language variants.
- **Notification messages on background webhooks** — explicitly NOT added (the user spec calls these out as removed). Decision is "render-from-state on switch", not "ping the trainee". Cancellable in S6 if the user changes the spec.
- **Inline-tab keyboard variant with active-marker** — explicitly rejected. Reply-keyboard with one swap-button is the chosen UX.

## Layer contract (explicit)
- `libs/templates/main_keyboard.py` — pure function `main_reply_keyboard(active_tab: Literal["obzvon", "potential"]) -> ReplyKeyboardMarkup`. Returns one-button keyboard with the OPPOSITE tab label via `_t(ru, uz)`. `is_persistent=True`, `resize_keyboard=True`. No I/O, no DB, no Telegram calls. Called inline from handlers/services that need to send/refresh the keyboard.
- `call_bot/services/main_message_service.py` (NEW) — thin coordinator. Single method `render_main(bot, telegram_id, *, active_tab, content_text, content_kb)` → edits `main_msg_id` (no fallback send) AND re-sends the persistent reply-keyboard via `bot.send_message(chat_id=tid, text=" ", reply_markup=main_reply_keyboard(active_tab))` ONLY when `active_tab` actually changed (tracked in Redis). Pure orchestration; no business rules. NOT used for batch / card / list re-renders themselves (those still call `_edit_message`); used ONLY for the explicit tab-switch handlers + first-`/start` keyboard install. Splitting render-content (each feature owns it) from main-message-+-keyboard semantics keeps the coordinator surface minimal.
- `call_bot/repositories/redis_session.py` — gains `save/get_active_tab`, `save/get_main_msg_id`, `save/get_current_contact_id` accessors. Removes `save/get/clear_thread_id` (call topic) and `save/get_call_topic_thread_id` and onboarding-step accessors and `track_msg_id` / `get_msg_ids` / `clear_msg_ids` (those existed only for onboarding cleanup; `main_msg_id` replaces the bulk-msgs concept).
- `potential/repositories/redis_potential_session.py` — removes `save/get/clear_thread_id` (used by topic filter — gone) AND `msg_id` accessors (folded into `RedisTraineeSession.main_msg_id`). Keeps `save/get_ui_state` (`page` + `filter` + `opened_contact_id`) — those drive in-tab list pagination + filter UI.
- `call_bot/api/routes/call_end.py` + `call_answer.py` — webhook handlers gain `active_tab` + `current_contact_id` check before invoking `_render_card_best_effort`. State write to `RedisCallState` is unconditional.
- `call_bot/features/trainee/handlers/start.py` — reduced to: `reconcile` → `reset_keep_cursor` → `load_batch` → render batch list (or empty-state) → set `active_tab="obzvon"`, save `main_msg_id`, send reply keyboard. No topic creation, no onboarding call.
- Tab-switch handlers (NEW): `F.text.in_({"📞 Обзвон", "📞 Qo'ng'iroqlar"})` in `potential` router, `F.text.in_({"💎 Потенциальные", "💎 Potensial"})` in `trainee` router. Each: flips `active_tab` in Redis → renders the target content → re-sends reply-keyboard (the visible button now shows the OTHER tab).
- All other handlers (call card, batch, candidate list, sub-cards, pickers) STAY IN THEIR CURRENT FILES. They lose the `thread_id` / `message_thread_id` arguments and read/write `main_msg_id` instead of the per-feature `msg_id`. Pure rename + dependency simplification, no logic change.

---

## Design pattern decisions (skill alignment — `python-design-patterns`)

- **Tab-switch handlers stay inside the OWNER feature, not cross-feature.** Both tab-switch handlers (`F.text == "📞 Обзвон"` and `F.text == "💎 Потенциальные"`) attach to the feature router that renders the SURFACE the user lands on. Tap `📞 Обзвон` → trainee router (renders contact card or batch). Tap `💎 Потенциальные` → potential router (renders candidate list). This eliminates the bidirectional cross-package import (`call_bot` ↔ `potential`) that would be a circular-dependency anti-pattern (skill §"Anti-Patterns" + `architecture.md §1`). The shared label sets (`obzvon_labels()`, `potential_labels()`) live in `libs/templates/main_keyboard.py`, which both features import (one-way down the dependency graph).
- **Routing order matters but never conflicts.** Trainee router includes `F.text.in_(obzvon_labels())`; potential router includes `F.text.in_(potential_labels())`. The two label sets are disjoint, so aiogram's "first match wins" never matters here — each tap routes to exactly one handler. This is verified by a regression test in Task 7.
- **`MainMessageService` = 2-method class with composed deps, justified.** Skill rule "If it has one method + __init__ → make it a function" — we have TWO public methods (`render_main`, `install_initial_keyboard`) plus shared deps (session + bot), so a class is justified. Consistent with PeriodService (6 methods) / AnalysisService (9 methods) / TraineeCardService (multi-method) precedent. Class has `__slots__ = ("_bot", "_session")`.
- **`main_reply_keyboard` = pure factory function.** Returns `ReplyKeyboardMarkup`. No state, no class — the skill's "Pattern 4: Factory Method" notes "Don't: Factory for 1–2 simple classes". One function is the right shape.
- **Active-tab "State machine" with 2 states uses if/else, not State pattern.** Skill rule "Don't: Use State for <3 states — just if/else" applies — `active_tab in {"obzvon", "potential"}`. Two `if active_tab == "obzvon":` branches in the webhook + tab-switch handlers; no `StatesGroup`, no transition table.
- **Strategy pattern NOT used for render-target selection.** The webhook decides "render or skip" based on `active_tab + current_contact_id` — that's a simple guard, not a Strategy swap. Same for the tab handlers — render branch is decided by `current_contact_id is not None` (contact card vs batch list). One `if`/`else`, not a `RenderStrategy(Protocol)`.
- **Observer pattern NOT introduced for webhook → render flow.** The webhook still writes `RedisCallState` then conditionally calls `render_card`. We do NOT introduce an event bus dispatching to multiple handlers. Skill rule "Don't: Use observer for 1–2 handlers — call directly".
- **No new Protocols added in S5b.** `MainMessageService` is injected as the concrete class (not a Protocol) — only one consumer (tab-switch handlers + `/start`). Skill rule "Three before abstracting". `RedisTraineeSession` is also injected as concrete (codebase convention: repositories are concrete, services use ISP Protocols only when ≥2 handlers need narrow slices).
- **Closure-based handler factories** — `def create_tab_switch_to_potential_router() -> Router:` lexically captures Dishka deps via `@inject` annotations on the inner function. Same pattern as Track A flow constructors (S4b). No Strategy class.
- **No abstraction for the dual-edit problem.** `MainMessageService.install_initial_keyboard` does ONE `send_message` (with reply keyboard) + ONE `edit_message_text` (to attach inline kb if present). This is a Telegram API limitation (cannot attach `ReplyKeyboardMarkup` and `InlineKeyboardMarkup` simultaneously to a single message), not a design choice — extracting it into a Strategy would obscure the underlying constraint. Documented in `Follow-up §F2`.
- **Anti-pattern check — God class** — `RedisTraineeSession` after S5b has ~11 public methods on a single domain (trainee session Redis hash). Skill threshold is 30+ methods or 3+ unrelated responsibilities. This is fine. `MainMessageService` has 2 methods on one domain — well under any threshold.
- **Anti-pattern check — Service Locator** — none used. All deps injected via Dishka `@inject + FromDishka[...]`.
- **Anti-pattern check — Premature Abstraction** — `MainMessageService` is the FIRST coordinator of its kind (one phase). The "Three before abstracting" rule would push us to inline the logic in handlers, but the dual-write semantics (edit main + send keyboard) are non-trivial enough to warrant a single source of truth. If S6/S7 don't add a second use case, evaluate inlining in a future cleanup phase.

---

## Performance decisions (skill alignment — `python-performance`)

- **Module-level `Final[frozenset]` for label sets.** Compute `_OBZVON_LABELS = frozenset({...})` and `_POTENTIAL_LABELS = frozenset({...})` ONCE at module import in `libs/templates/main_keyboard.py`. Pass directly to `F.text.in_(_POTENTIAL_LABELS)` (NOT via the `obzvon_labels()` / `potential_labels()` helper functions, which would allocate a new frozenset per filter creation). The helpers stay for tests / future-callers; handlers use the constants directly. Reason: skill anti-pattern §1 (set membership O(1)) + §7 (literal vs constructor) + Final[frozenset] avoids repeated allocation.
- **`opposite_tab_label()` cached locals.** Inside `main_reply_keyboard(active_tab)`, do `lang = _lang_var.get()` ONCE at function entry — but since the function only calls `_t(...)` ONCE inside `opposite_tab_label`, this is moot for keyboard construction. The principle still applies inside any future hot path that calls multiple `_t(...)` functions in one call.
- **HMGET batched read in webhook.** `_should_render_card` reads `active_tab` + `current_contact_id` from the SAME Redis hash. Use `HMGET` (one round-trip) instead of two `HGET` calls. Add a new `RedisTraineeSession.get_active_tab_and_current_contact(telegram_id) -> tuple[str | None, int | None]` method to keep handler code clean. Reason: skill §"Top Anti-Patterns" + project performance.md §8 ("Parallel independent I/O" — but here even sequential, two-roundtrip → one-roundtrip is a clear win for a path called on every CALL_END/CALL_ANSWER).
- **`MainMessageService.render_main` — sequential is correct.** The edit-message → send-keyboard → save-active-tab chain has a real ordering constraint: keyboard send MUST succeed before we mark the tab as flipped in Redis (otherwise a transient Telegram failure leaves Redis lying about what the user sees). Cannot parallelize. Same reasoning kills any "use TaskGroup" temptation here.
- **`MainMessageService` instances** — REQUEST scope, two slots. Cheap. `__slots__ = ("_bot", "_session")`.
- **Webhook render-skip path is faster, not slower.** Today, every CALL_END unconditionally fetches CardData (3-parallel TaskGroup: contact + phones + events) + renders the card. After S5b, that work is SKIPPED whenever the trainee is away from this contact's card — saving ~1× DB pool checkout + 3 parallel queries + 1 Redis fetch + 1 Telegram edit. Net latency budget for "common case: trainee in potential tab" goes from ~80 ms to ~5 ms.
- **No new fire-and-forget sets.** The existing `_pending_renders` / `_pending_batch_renders` / `_pending_topic_tasks` pattern stays. The `_pending_topic_tasks` set in `webapp/contact.py` is REMOVED entirely (no more topic-ensure background work).
- **No materialized lists where generators suffice.** Tab-switch handler builds `text` and `kb` from `page_data` (already a frozen dataclass — no extra materialization). No new comprehensions in hot paths.
- **`__slots__ = ("_bot", "_session")` on MainMessageService** — 56B vs 344B per instance. REQUEST scope = one per webhook/click; multiplied by trainee fleet, marginal but free.
- **Eager task factory + uvloop** — already enabled via main.py (S4b). No change needed.
- **No new orjson / msgspec adoption** — not in S5b scope.
- **No new caching** — nothing in S5b benefits from `@cache` / `@lru_cache`. Tab/main_msg lookups are per-event Redis reads (cache invalidation is hard on a write-through path; not worth it for ≤2 ms HGETs).
- **Anti-pattern check** — no `list.insert(0)`, no `+=` in loops, no `sorted()[:k]`, no `dict()` constructor, no in-loop attribute lookup, no per-request HTTP client creation, no unbounded `gather()`.
- **`set` for membership in `_PIPELINE_DISPOSITIONS` (existing) is preserved** — disposition_service drops the field but keeps the constant.
- **Removed allocations** — the deletion of `OnboardingTemplates`, `CallTopicService`, `PotentialTopicService`, `_pending_topic_tasks` removes both code AND per-call instances. Net memory + import-time win.

---

## Postgres decisions (skill alignment — `postgres-patterns`)

- **No new migrations.** S5b is purely a presentation/Redis change. No new tables, no schema mutations. The existing `db/migrations/call_bot/` and `db/migrations/potential/` directories are untouched.
- **No new SQL.** Affected service paths (`DispositionService.apply_disposition`, `webapp.contact.create_contact`, `call_end.handle_call_end`) keep the SAME asyncpg queries; only Telegram-facing branches around them are removed.
- **Index coverage unchanged and sufficient.** `idx_events_contact_created_desc`, `idx_events_type`, `idx_contacts_pipeline_active` cover every existing read path and remain sufficient. No new index needed.
- **DB load DROPS, not rises.** When the trainee is in the potential tab, `handle_call_end` skips `CardDataFetcher.get_card_data` entirely (3 parallel queries: contact + phones + events). Each "trainee away" webhook saves ~1 pool checkout + ~3 queries.
- **`call_marker.mark_called` (DB write) stays unconditional** — independent of `active_tab`. Per-contact "called" record is required regardless of UI presence.
- **`move_to_trash` RPC (used by TRASH dispositions) stays unconditional.**
- **Connection pool sizing unchanged.** Existing min=2/max=10 still fits — webhook concurrency drops, not rises.
- **Test cleanup.** No new tables → existing `cleanup_pg` fixture handles all rows. New tests for `_should_render_card` use mocked `RedisCallState` + mocked `CardDataFetcher` — no DB needed for those tests. Module-level `pytestmark = pytest.mark.xdist_group("call_bot_db")` marker stays on tests that DO touch the pool.
- **No SerializationError / DeadlockDetectedError considerations.** No new transactions introduced; the removed transactional path (`disposition_service.apply_disposition` no longer triggers a topic-create side effect) has FEWER moving pieces, not more.
- **No new JSONB payload types.** `candidate_events.payload` schema unchanged.
- **No new keyset pagination, UPSERT, batch insert, FOR UPDATE, advisory lock paths.**
- **`rejected_at` / `archived_at` / `in_program_at` columns stay NOT-ADDED** (S1b architectural decision preserved).
- **Test marker** — webhook tests that mock the pool but call `RedisTraineeSession.get_active_tab_and_current_contact_id` need `pytest.mark.xdist_group("call_bot_db")` IF they touch the real pool; pure-AsyncMock variants do NOT need the marker.

---

## Layered-architecture decisions (skill alignment — `python-layered-architecture`)

- **Layered architecture (the project's existing baseline) preserved.** Handler → Service → Repository → External Client. Dependencies point DOWN. S5b touches handlers (tab switch, /start, webhook), services (MainMessageService NEW; DispositionService SIMPLIFIED), and repositories (RedisTraineeSession EXTENDED, RedisPotentialSession TRIMMED).
- **Cross-package direction after S5b: only `potential/` → `call_bot/`.** The S5b-removed cross-imports (`call_bot/services/disposition_service.py` → `potential.errors`, `call_bot/api/routes/webapp/contact.py` → `potential.errors`, `call_bot/features/trainee/handlers/start.py` → `potential.repositories.protocols`) reduce the call_bot ↔ potential coupling to ZERO upward (call_bot → potential) after S5b. Potential still imports call_bot for the shared trainee session — this is acceptable as `potential` is the later bounded context layered on top of `call_bot` infrastructure (DDD-style "shared kernel" pattern from §2.1 of the skill).
- **Tab-switch-to-potential handler at `potential/features/potential_pipeline/handlers/`** — keeps render dependencies (`list_view`, `ListPageFetcher`) inside potential; only the cross-context imports (`RedisTraineeSession`, `MainMessageService`) are external. Documented at the top of the new file.
- **Tab-switch-to-obzvon handler at `call_bot/features/trainee/handlers/`** — zero cross-imports (renders trainee batch/card from local modules).
- **Handler contracts.** `cmd_start` after S5b: 5 steps (delete → reconcile → reset → load → install). At the project handler-thinness ceiling (`handlers.md §1`), but no extraction warranted — none of the steps share orchestration or invariants.
- **Service contracts.**
  - `MainMessageService.render_main` returns `None`. Pure I/O coordination.
  - `MainMessageService.install_initial_keyboard` returns `int` (the new `main_msg_id`). Primitive return — matches skill table "Service returns: Frozen dataclass" relaxed for "single int identifier" precedent (PeriodService, AnalysisService methods returning event id).
  - `RedisTraineeSession.get_active_tab_and_current_contact` returns `tuple[Literal[...] | None, int | None]`. Tuple of primitives — aligns with skill table.
- **Repository contracts.** `RedisTraineeSession` exposes typed accessors only (`Literal["obzvon", "potential"] | None` / `int | None`). No raw dict / no `Any`. Skill rule "Repository = data access only" preserved.
- **No business logic in handler.** The `_should_render_card` guard in webhook is a presentation-level filter ("does this contact's UI need refresh"), NOT a business rule (the BUSINESS rule is "always persist call result regardless of UI"). State write to `RedisCallState` is the business invariant; render is presentation concern. Skill rule "Validation placement: Handler/Presentation = format" upheld.
- **No Telegram types in services.** `MainMessageService.render_main` takes `telegram_id: int`, `active_tab: ActiveTab` (a `Literal` type alias), `main_msg_id: int`, `content_text: str`, `content_kb: InlineKeyboardMarkup | None`. The `InlineKeyboardMarkup` and `Bot` ARE Telegram types — but the project precedent (`TraineeCardService.fetch_card` returns `CardData` with no Bot, but consumers like `render_card` pass `Bot` — render layer). MainMessageService is RENDER layer, not domain service. So Telegram types are allowed (skill rule applies to DOMAIN services).
- **`MainMessageService` placement: `call_bot/services/`.** Is it a domain service or a render service? It's a "presentation coordinator" — owns the main-message + keyboard contract. Two homes considered:
  - `call_bot/services/main_message_service.py` (chosen) — services/ already houses `TraineeCardService` (also a presentation-coordinator that fetches data for rendering). Symmetric.
  - `call_bot/features/trainee/main_message_service.py` — feature-local. Rejected: tab-switch in `potential/` also uses it (cross-feature shared = belongs higher up).
- **`MainMessageService` Protocol?** NO. Single concrete class, two consumers (trainee /start handler + tab-switch handlers). Skill rule "Three before abstracting". If S6/S7 add a third consumer, evaluate Protocol extraction then.
- **`format_empty_batch_message()` helper in templates.** When `/start` sees no free contacts, the helper is a pure-function template (lives in `call_bot/features/trainee/templates/batch_list.py`), NOT in the handler. Builds text + InlineKeyboardMarkup with `🔄 Обновить` button. Handler stays thin.
- **Repository protocols stay narrow.** No new ISP-Protocol slices for `RedisTraineeSession.get_active_tab_*` — direct concrete injection (codebase convention for repositories per `architecture.md §11`). Service-layer protocols are where ISP applies.
- **Layer return-type table (verified):**
  - Handler → returns Telegram response or `None` (existing pattern).
  - `MainMessageService.render_main / install_initial_keyboard` → `None` / `int`.
  - `_should_render_card` → `bool` (helper inside webhook handler module, not a service method).
  - `RedisTraineeSession.*` → primitives (`int`, `str`, `Literal`, `tuple[...]`).
- **No Unit-of-Work introduced.** S5b has no multi-repo atomic write. The existing transactional paths (event append_many) untouched.
- **No new event bus.** Webhook → render is direct call, conditional. Skill rule "Don't use observer for 1–2 handlers".
- **Follow-up F4** — promote `RedisTraineeSession` to `libs/repositories/redis_trainee_session.py` (shared kernel). Out of S5b scope; flagged in §"Follow-up".

---

## Idiom decisions (skill alignment — `python-idioms`)

- **`type ActiveTab = Literal["obzvon", "potential"]` defined ONCE.** In `libs/templates/main_keyboard.py`. Imported by `RedisTraineeSession`, `MainMessageService`, webhook handlers, tests. No string-Literal duplication. Skill rule §11 anti-idioms ("repeated literal types are typos waiting to happen").
- **`is not None` check for nullable ids.** `if old_msg_id is not None:` (NOT `if old_msg_id:` — 0 isn't a valid Telegram message id but the explicit check makes intent clear). Skill rule §1 truthiness.
- **`contextlib.suppress` for best-effort deletes.** `cmd_start` deletion of old main message uses `with contextlib.suppress(TelegramAPIError):`. Skill rule §10 — replaces `try/except/pass`.
- **Guard clauses in tab-switch handlers.** `if main_msg_id is None: log + return` at the top, then happy path unindented. Skill rule §2 — max 2 nesting levels.
- **`match` statement for current_contact branch in tab-switch-to-obzvon.** Replaces `if/else` chain — clearer intent for "open contact card vs render batch list" dispatch:
  ```python
  match await trainee_session.get_current_contact_id(tid):
      case None:
          # render batch list
          ...
      case int(cid):
          # render contact card for cid
          ...
  ```
  Aligns with skill §"Modern features" (3.10+ structural matching where Enum-style branches exist).
- **No `dict.get(...) or default`.** Skill rule §7 — `raw or None` would treat `"0"` (string) as falsy. Use explicit `if raw is not None:` for Redis HGET reads.
- **`async with` for `RedisStorage` pipeline.** Existing pattern in `redis_session.py` preserved. No new bare try/finally introduced.
- **f-strings only.** `f"render-{telegram_id}"` task name, `f"{webapp_url}/?contact_id={contact_id}"` (existing). Skill rule §8.
- **`removeprefix/removesuffix`** — n/a in S5b (no string parsing introduced).
- **`enumerate` / `zip(strict=True)` / `pairwise` / `batched`** — n/a in S5b.
- **No `range(len(...))`** — verified in code samples.
- **No `.keys()` redundancy** — verified in code samples.
- **No `type(x) ==` / `is` for non-singletons.** All comparisons use `==` for strings, `is` only for `None` (Literal Singleton).
- **`Final[frozenset]` constants at module level** — `_OBZVON_LABELS`, `_POTENTIAL_LABELS` in `main_keyboard.py`. Skill rule §"3.13 features" + python-performance §1.
- **Anti-idiom: `text=" "` in `install_initial_keyboard`** (the dual-message workaround for "send keyboard then attach inline kb"). Mark with a comment explaining the Telegram API constraint:
  ```python
  # Telegram does not allow attaching ReplyKeyboardMarkup AND InlineKeyboardMarkup
  # to a single message. Send empty placeholder with reply_keyboard, then edit
  # to attach the inline keyboard + real text. The placeholder is invisible to
  # the user (replaced before the next paint).
  ```
  Skill rule §11 — never silently leave magic values.
- **`with suppress(...)` for batch delete in `cmd_start`** — covers `TelegramAPIError` (parent class catches `BadRequest`, `Forbidden`, `NotFound`).
- **`copy.replace()` / `__replace__`** — n/a in S5b (no frozen-dataclass mutations introduced beyond existing `CardData`/`CardFlags`).
- **`TypeIs`** — n/a (no type-narrowing functions introduced).
- **`queue.shutdown()` (3.13)** — n/a.

---

## Async decisions (skill alignment — `async-python-patterns`)

- **No new `TaskGroup` instances introduced.** The existing `CardDataFetcher.get_card_data` 3-parallel TaskGroup remains; we just call it less often (only when `active_tab == "obzvon" and current_contact_id == contact_id`).
- **Fire-and-forget patterns: deleted, not added.** The S5b deletion of `webapp/contact.py::_pending_topic_tasks` REMOVES the only fire-and-forget set in that endpoint. The existing `_pending_renders` / `_pending_batch_renders` (in render modules) stay unchanged. No new background-task pattern introduced.
- **`asyncio.timeout()` for any new long awaits** — none introduced. The existing `asyncio.timeout(10)` in `call_answer.py::handle_call_answer` stays.
- **`MainMessageService.render_main` is sequential, not parallel.** The 3-step chain (edit → send keyboard → save active_tab) has a real ordering dependency: keyboard send must SUCCEED before we mark active_tab as flipped (otherwise Redis lies about what user sees). Skill rule "TaskGroup for parallel work" — not applicable when there's order constraint.
- **No `wait_for()`, no `gather()` introduced.**
- **No new `Lock` / `Semaphore` / `Event` introduced.**
- **`events_isolation` (already set on Dispatcher) protects tab-switch concurrency.** Two `📞 Обзвон` taps in 100ms both hit the trainee router. aiogram's FSM-key isolation (chat_id + user_id) serializes them — second tap awaits first. Same protection covers consecutive `/start` clicks. The webhook handler is a SEPARATE path (FastAPI route, no FSM isolation), but it READS-ONLY from RedisCallState; the worst case is "render runs twice". Render is idempotent (edits the same message to the same content).
- **Webhook ↔ tab-switch race is acceptable by design.**
  - Webhook arrives at t=0, reads `active_tab="potential"` → skips render. Writes RedisCallState.
  - Tab-switch fires at t=10ms, reads RedisCallState (has webhook's update) → renders correctly.
  - Reverse race: tab-switch fires at t=0, flips active_tab to "obzvon", renders main message. Webhook arrives at t=10ms, reads `active_tab="obzvon"` AND `current_contact_id` matches → renders the card again with the webhook's now-applied state.
  - Either order → trainee sees correct final state. No mutex needed.
  - The ONLY pathological case: tab-switch fires, reads card state from RedisCallState (snapshot S0), starts rendering. Webhook arrives, writes new state S1, also fires render → renders with S1. Tab-switch's render finishes after, OVERWRITES with S0 (stale).
  - Solution candidates: (a) tab-switch's render is idempotent and runs LAST (Telegram preserves order within a single chat); (b) skip-render-on-stale via revision token. (a) is sufficient because Telegram's `editMessageText` is sequential per-chat (no overlap on the wire). Render order is determined by `await` order, which `events_isolation` only guarantees for FSM-key-shared updates. The webhook IS NOT FSM-isolated — so its render CAN interleave.
  - Documented as PM-S5b-2 (race) in the pre-mortem section. No mutex added (would impose 100% serialization for a 1% edge case).
- **Tab-spam protection NOT added in S5b.** Per the user spec: rely on `events_isolation` to serialize same-key text updates. Add a per-text throttle (similar to `ThrottleMiddleware`) only if production shows wasted renders.
- **`asyncio.create_task` audit.** S5b ADDS NO NEW `create_task` calls. The `_pending_renders` / `_pending_batch_renders` sets in `render_card.py` / `render_batch.py` stay unchanged. Webhook deletes the topic-ensure set. Net delta: −1 fire-and-forget pattern.
- **CancelledError safety** — no new `try/except CancelledError` introduced. No new `shield()` calls.
- **`to_thread` / `run_in_executor`** — n/a.
- **`Queue.shutdown` (3.13)** — n/a.
- **Eager task factory** — set globally in main.py (S4b); still applies to all new tasks.
- **`contextvars` propagation** — `_lang_var` (set by `LangMiddleware`) propagates across the new tab-switch handlers and webhook render branches via the standard `create_task` context-copy semantics. No manual passing.
- **Anti-pattern check** — no `time.sleep`, no sync I/O in async functions, no `wait_for`, no bare `except` in async paths, no fire-and-forget without strong-reference set.

---

## Error-handling decisions (skill alignment — `error-handling-patterns`)

- **Exception-hierarchy delta is purely deletions.** `TopicCreationError` (in `potential/errors.py`) is removed. All three callers (`call_bot/services/disposition_service.py`, `call_bot/api/routes/webapp/contact.py`, `call_bot/features/trainee/handlers/start.py`) delete their `try/except TopicCreationError:` blocks. No new exception types introduced in S5b.
- **Orphan import audit.** After deletion, `git grep TopicCreationError` must return only test files or historical `docs/plans/`. Task 14 includes this verification.
- **`RedisTraineeSession.get_active_tab` graceful degradation on unknown value.**
  ```python
  async def get_active_tab(self, telegram_id: int) -> ActiveTab | None:
      raw = await self._redis.hget(self._key(telegram_id), "active_tab")
      if raw is None:
          return None
      if raw not in {"obzvon", "potential"}:
          logger.warning("active_tab_invalid", telegram_id=telegram_id, raw=raw)
          return None
      return raw  # type: ignore[return-value]
  ```
  Invalid Redis data → WARN + None (callers default to "obzvon" behavior). Skill §6 graceful degradation. Catch is narrow — only the known "wrong enum value" case; `RedisError` still propagates.
- **RedisError still propagates at webhook boundary (500 response).** `handle_call_end` keeps its existing `try/except RedisError:` on `call_state.set_result` → 500. The new `get_active_tab_and_current_contact` call is BEFORE the state write; if Redis is down we CAN'T decide render or skip, so return 500 and let Telegram retry the webhook.
- **Handler error matrix preserved.** `cmd_start`, tab-switch handlers, webhook handlers — each follows the existing matrix (`UserError` → reply+return, `InfraError` → log+reply+return, bugs → middleware).
- **Log OR raise, not both** — no new double-logging introduced. `MainMessageService.render_main` raises on persistent failure; no `logger.error` + re-raise inside.
- **`try` block scope: minimal.** `cmd_start` uses `with contextlib.suppress(TelegramAPIError):` ONLY around the `delete_message` call (existing pattern). No wide try blocks added.
- **Retry with stamina: none added.** No new external I/O paths. The existing `stamina.retry_context` inside `PotentialTopicService` / `CallTopicService` is DELETED along with the services.
- **Async error safety:**
  - `_pending_topic_tasks` set in `webapp/contact.py` REMOVED entirely. No replacement.
  - No new fire-and-forget tasks.
  - No new `asyncio.CancelledError` catches.
  - No new `TaskGroup` → no new `except*`.
- **Webhook `_render_card_best_effort` still wraps render errors** (inherited). Skill §3 "log at the handling site" preserved.
- **`_should_render_card` raises `RedisError` on Redis outage.** Propagates to the outer `handle_call_end` try/except RedisError, which returns 500. This is correct "fail fast at system boundary" behavior.
- **No silent swallowing.** `contextlib.suppress(TelegramAPIError)` in `cmd_start` is a documented best-effort cleanup for a message that may already be deleted — the skill specifically lists this as the correct use of `suppress`.
- **Anti-pattern check** — no `except Exception: pass`, no bare `except`, no `except` in the middle of logic, no log+raise duplication, no hand-rolled retry.
- **Tests must verify the graceful-degradation path:**
  - `test_get_active_tab_invalid_value_returns_none_and_logs_warning` — seed Redis with `hset(key, "active_tab", "wat")`; `get_active_tab` returns None; log emits `active_tab_invalid`.
  - Task 1 adds this test.

---

## FastAPI decisions (skill alignment — `fastapi-patterns`)

- **Webhook handler DI-count review.** Adding `trainee_session: RedisTraineeSession` directly to `handle_call_end` (Task 5 first draft) would push deps to 6 — violates `.claude/rules/handlers.md §2` (max 5 DI deps per handler). **Fix:** extract `WebhookCardRenderer` service that wraps the conditional-render helper. New DI count:
  - `handle_call_end`: `call_state, call_marker, settings, render_coordinator` (4 deps).
  - `WebhookCardRenderer` owns `(card_fetcher, bot, trainee_session, settings)` internally.
- **Webhook `Response` pattern preserved.** 500 on Redis write failure (retryable), 200 on everything else (including render skip). Skill §"Pattern 6: Webhook Endpoints" unchanged.
- **`DishkaRoute` on webhook + webapp routers preserved.** No changes to `route_class`.
- **`webapp/contact.py` endpoint simplification.** After S5b, the endpoint body is: parse → call `contact_creator.create_contact` → catch `PhoneValidationError` → return `{"contact_id": ...}`. No background task, no `_pending_topic_tasks` strong-reference set, no `_on_topic_task_done` callback, no `TopicCreationError` import. Cleaner, fewer moving pieces.
- **`response_model` + `from_attributes=True` UNTOUCHED.** No new response schemas in S5b.
- **`Depends(get_telegram_user)` UNTOUCHED.** Webapp auth dependency unchanged.
- **`HTTPException(status_code=422, detail=exc.message) from None` UNTOUCHED.** Existing `PhoneValidationError` path in `webapp/contact.py` preserved.
- **App factory `create_app()` UNTOUCHED.** No new routers, no new providers (MainMessageServiceProvider is APP-discovered via `call_bot/providers/__init__.py::get_all_providers`).
- **`FastapiProvider()` still last.** Preserved. The `WebhookCardRenderer` provider is registered alongside existing call_bot providers.
- **`_verify_secret` dependency unchanged.** Webhook secret header validation path is outside S5b scope.
- **`RequestValidationError` handler unchanged.** Malformed webhook payloads still return 200 (no sender retry storms).
- **No new routes. No new response models. No new schemas. No new body types.**

---

## Docker decisions (skill alignment — `docker-patterns`)

- **Zero Docker changes in S5b.** The phase is code + Redis-state only. No Dockerfile, no `deployment/compose.yaml`, no healthcheck, no volume, no restart-policy, no signal-handling mutations.
- **No new dependencies added to `pyproject.toml`.** `ReplyKeyboardMarkup` / `KeyboardButton` are built-in aiogram types, already in the lockfile.
- **No new system packages.** No need to rebuild the image; after S5b the normal deploy flow (`git merge master` → `main` → push → CI/CD) rebuilds via existing multi-stage Dockerfile.
- **Image-size delta: slightly SMALLER.** Deletion of `libs/telegram/topics.py`, `call_bot/services/call_topic_service.py`, `potential/services/topic_service.py`, `call_bot/features/trainee/handlers/onboarding.py`, `call_bot/features/trainee/templates/onboarding.py` trims a few hundred lines of Python → marginal .pyc savings but real test-suite runtime drop (~0.3s on 1549 tests baseline).
- **Graceful shutdown unchanged.** `stop_grace_period: 30s` + uvicorn's `--timeout-graceful-shutdown` handle the lifespan shutdown chain that S4b established. S5b does NOT add background tasks that need extra drain time (the removed `_pending_topic_tasks` had 10s drain; now it's zero).
- **`init: true` / tini — unchanged.**
- **Healthcheck — unchanged.** `/health` endpoint is unaffected.
- **`depends_on: service_healthy` — unchanged.**
- **Restart policy — unchanged.**
- **Non-root user — unchanged.**
- **Log rotation — unchanged.**
- **BuildKit cache mounts — unchanged.**
- **Security hardening — unchanged.**
- **Dev Redis hook change (`libs/dev/redis_hooks.py`) is LOCAL DEV ONLY.** Prod uses real Redis with persistence (AOF+RDB); the hook never runs (`if settings.debug` guard in `main.py`). Task 16 touches dev-only code; no prod container config change.
- **BotFather "Threaded Mode" requirement REMOVED.** `docs/dev-setup.md` update (Task 18). Anyone setting up a dev bot no longer needs to enable Threaded Mode in @BotFather. Prod bot unchanged (already enabled — the setting is harmless after S5b since we simply don't create topics).

---

## Docker-networking decisions (skill alignment — `docker-networking-images`)

- **No compose-level changes.** S5b does not touch `deployment/compose.yaml`, networks, volumes, or ports.
- **`postgres`, `redis`, `api`, `caddy`, `watchdog` services unchanged.** No new services, no network additions.
- **`redis` volume (`redis-data`) stays mounted.** Redis persistence (AOF+RDB) preserves the new `active_tab` + `main_msg_id` + `current_contact_id` fields across container restarts — important because these fields must survive the exact scenario the forum-topics bug exposed (dev uvicorn flush was losing session state and recreating topics).
- **Redis `maxmemory 256mb` + `noeviction` unchanged.** The new Redis fields are per-trainee, ≤100 bytes each. Fleet of 10 trainees = ~1KB total. No memory pressure.
- **`127.0.0.1`-bound ports unchanged.** Postgres at `127.0.0.1:5432`, Redis at `127.0.0.1:6379` — only accessible from host, not public.
- **Healthchecks unchanged.** `pg_isready` / `redis-cli PING` still valid.
- **`depends_on` + `service_healthy` unchanged.** Still correct for startup ordering.
- **`caddy` reverse proxy unchanged.** Webhook `/webhook/telegram` + `/webhook/unitalk` + Mini App `/webapp` routes are the same.
- **DNS resolution (container names → hostnames) unaffected.**
- **No network isolation changes.** `internal: true` backend networks (if any) stay the same.
- **Resource limits unchanged.** No additional workload.
- **Log rotation unchanged.**
- **`watchdog` Telegram-alert container unchanged.** Continues to monitor die/oom events.
- **No netshoot or other debugging image needed.** S5b regressions are code bugs, not networking.

---

## Redis decisions (skill alignment — `redis-patterns`)

- **Key-prefix verification (MAJOR).** The actual Redis prefix for `RedisTraineeSession` is `call:session:*` (see `call_bot/repositories/redis_session.py::_KEY_PREFIX`), NOT `trainee:session:*` (as phrased in the user spec). The S5b plan uses the real prefix in all `redis_hooks.preserved_keys` updates and tests. Do NOT accidentally introduce a second prefix.
- **Data structure: Hash (unchanged).** Adding 3 new fields (`active_tab`, `main_msg_id`, `current_contact_id`) to the existing `call:session:{tid}` hash. Hash is correct per skill §7 decision table ("object with fields"). 50-70% memory savings vs separate String keys.
- **HMGET for batched read.** `get_active_tab_and_current_contact` uses `HMGET key field1 field2` — one network round-trip. Skill §8 "Pipeline for batching — prefer non-transactional" applies; HMGET is the simpler primitive for 2 fields of the same hash.
- **HSET / HDEL for writes.** Single-command writes → no pipeline needed for the new accessors. The existing `save_batch` already uses a non-transactional pipeline; new methods stay simple.
- **No `@stamina.retry` on Redis ops.** Per `.claude/rules/error-handling.md §4`, local Docker Redis uses redis-py's built-in reconnection; retries are a webhook HTTP-boundary concern (existing `try/except RedisError:` returns 500). Skill rule §3 conflicts with project rule → project rule wins for local Docker Redis.
- **`RedisError` catches both `ConnectionError` and `TimeoutError`.** Skill §1 warns that `TimeoutError` is NOT a `ConnectionError` subclass — but both ARE `RedisError` subclasses. The existing webhook code catches `RedisError` — this covers both. ✓
- **`OSError` not caught in addition.** Skill §"Common Gotchas" rule 9 notes first connect can be raw OSError. This applies to COLD startup, not runtime webhook. Existing pattern is acceptable; not changed in S5b.
- **No KEYS → `scan_iter` only.** `libs/dev/redis_hooks.py` ALREADY uses `scan_iter("menu:*")` (skill §4 ✓). Task 16 ADDS `scan_iter("call:session:*")` + `scan_iter("pot:session:*")` patterns — stays correct.
- **UNLINK for reset.** `RedisTraineeSession.reset` already uses `unlink` (skill §5 ✓). Unchanged.
- **TTL on trainee session — DELIBERATELY NONE.** The trainee session hash has no TTL (S1b decision: session lives as long as trainee is active). Adding TTL would wipe `active_tab`/`main_msg_id` mid-session. NOT added in S5b.
- **TTL on potential session — UNCHANGED** (30 days, refreshed on write via pipeline `HSET + EXPIRE`).
- **Dev Redis hook preserved-keys pattern.** Task 16 changes `libs/dev/redis_hooks.py`:
  ```python
  _PRESERVED_PATTERNS: Final[tuple[str, ...]] = (
      "menu:*",
      "call:session:*",     # S5b — preserve active_tab + main_msg_id + current_contact_id across dev reloads
      "pot:session:*",      # S5b — preserve UI state (page, filter, opened_contact_id)
  )
  ```
  This fixes the specific bug the user described (dev uvicorn reload losing session → duplicate tabs).
- **Pub/Sub vs Streams** — n/a (S5b adds neither).
- **Lua scripts** — n/a. The tab-switch decision is a simple HMGET + branch; no atomic read-modify-write needed. (If a future phase needs "swap active_tab ONLY IF current value is X", wrap in a Lua script.)
- **Memory** — 3 new fields × ~20 bytes × N trainees = negligible (< 1 KB for 10-person team).
- **`decode_responses=True` preserved** (existing redis client config).
- **Testing with `fakeredis`** — existing `FakeRedis(decode_responses=True)` fixture used unchanged. New tests for active_tab/main_msg_id/current_contact_id round-trip use the same fixture.
- **Pipeline retry bug (redis-py #2973)** — n/a in S5b (no new pipelines added).
- **`ConnectionPool` sizing** — unchanged (existing InfraProvider config).
- **`health_check_interval=30` + `socket_timeout=5` + `socket_keepalive=True`** — preserved (existing `.claude/rules/database.md §21`).

---

## Telegram decisions (skill alignment — `telegram-features`)

- **Hard Telegram constraint: ONE reply_markup per message.** `sendMessage.reply_markup` is a union of (`InlineKeyboardMarkup | ReplyKeyboardMarkup | ReplyKeyboardRemove | ForceReply`). Cannot attach ReplyKeyboard AND InlineKeyboard to the same message. Consequence: the "main message" that holds the INLINE contact/candidate/sub-card buttons is a SEPARATE message from the one that installs the ReplyKeyboard.
- **`editMessageReplyMarkup` cannot set a ReplyKeyboardMarkup.** Bot API: `editMessageReplyMarkup.reply_markup` is `InlineKeyboardMarkup` ONLY. Reply-keyboard is a chat-level, send-time-only attachment. Consequence: once the main message is sent with `InlineKeyboardMarkup`, the reply-keyboard installation MUST be a SEPARATE send.
- **Two-message first-/start design (revised):**
  1. Send keyboard anchor: `bot.send_message(chat_id, text="...", reply_markup=ReplyKeyboardMarkup(...))` — one-line text (e.g. "Меню:" / "Menyu:"). Save `keyboard_anchor_msg_id` in Redis.
  2. Send main message: `bot.send_message(chat_id, text=batch_text, reply_markup=InlineKeyboardMarkup(...))`. Save `main_msg_id`.
  Result: chat shows two messages (anchor above, main below). Keyboard is visible (anchored chat-level). Anchor is minor historical clutter.
- **Tab-switch updates:**
  1. Edit main message: `bot.edit_message_text(chat_id, main_msg_id, new_text, reply_markup=new_inline_kb)`.
  2. Send new keyboard anchor: `bot.send_message(text="...", reply_markup=ReplyKeyboardMarkup(new))`. Save new `keyboard_anchor_msg_id`.
  3. Delete PREVIOUS keyboard anchor (tracked): `bot.delete_message(chat_id, old_anchor_msg_id)`. Best-effort — `contextlib.suppress(TelegramAPIError)`.
  Chat-level reply-keyboard is automatically REPLACED by step 2 (newest `sendMessage` with `reply_markup=ReplyKeyboardMarkup` wins at chat level). Step 3 keeps chat clean.
- **New Redis field: `keyboard_anchor_msg_id: int | None` on `RedisTraineeSession`.** Used to delete the previous anchor. Nullable (first /start has no prior anchor).
- **`install_initial_keyboard` revised signature** — must return both `main_msg_id` (for later edits) AND track `keyboard_anchor_msg_id` internally via `RedisTraineeSession`.
- **Tab-switch handler order in sub-routers (CRITICAL).** Must register BEFORE any sub-router with `ContentFilterMiddleware`:
  - `trainee/handlers/__init__.py::register_all`:
    1. `create_start_router()`
    2. `create_tab_switch_to_obzvon_router()` ← NEW, catches `F.text.in_(_OBZVON_LABELS)` BEFORE content filter can block it.
    3. `create_batch_router()` with content_mw.
    4. `create_card_router()` with content_mw.
    5. `create_disposition_router()` with content_mw.
    (Onboarding router DELETED in Task 15.)
  - `potential/features/potential_pipeline/handlers/__init__.py::register_all`:
    1. `create_tab_switch_to_potential_router()` ← NEW, catches `F.text.in_(_POTENTIAL_LABELS)`.
    2. `create_list_router()` callback-only.
    3. `create_card_router()` callback-only.
    4. All Track A/B routers (some with text-flow content_mw).
    (`create_start_router()` DELETED from potential — `/start` is trainee-only; potential no longer has a `/start` entry.)
- **`F.text.in_(frozenset)` filter mechanics.** aiogram's `F.text.in_(collection)` generates a filter that calls `text in collection` per event — O(1) for frozenset. The frozenset is captured at filter creation (module load), not re-built per event. Module-level `_OBZVON_LABELS = frozenset({...})` is the right idiom.
- **Sub-router order regression test.** Add to `tests/call_bot/features/trainee/handlers/test_register_all.py`: assert `create_tab_switch_to_obzvon_router` is registered at position 1 (0-indexed, after start). Same for potential.
- **FSM clear on tab-switch (BUSINESS RULE).** If the trainee is mid-FSM (e.g. `VerdictTreatmentSG.waiting_input`) and taps a tab-switch button, the text-flow router WOULD handle their tap as the LLM input (because content filter allows `text` content in that state). This is a UX bug — we want tab-switch to win. Fix:
  - Tab-switch handlers register BEFORE text-flow routers (see above) → tab-switch FIRES on the tab button text regardless of FSM state.
  - In the tab-switch handler, call `await state.clear()` — abandons FSM data (typed description lost). This is a trade-off: user loses in-progress input, but the UX is unambiguous.
  - Document as PM-S5b-5. Alternative ("preserve FSM across tabs") is out of scope and adds significant complexity (save typed description to a scratch field, restore on re-entry).
- **`MESSAGE_THREAD_INVALID` / `THREAD_NOT_FOUND` errors — no longer possible after S5b.** Zero `message_thread_id` in any send. The existing try/except clauses in render modules stay (defensive — they're cheap no-ops).
- **`createForumTopic` / `closeForumTopic` / `reopenForumTopic` / `deleteForumTopic` — zero calls after S5b.**
- **`get_chat().has_topics_enabled` — zero calls after S5b.** (Would be used pre-create to confirm user opted in to topics; we don't create any, so unnecessary.)
- **BotFather "Threaded Mode" setting is now HARMLESS.** If left enabled on prod bot, nothing breaks (we simply don't create any topics). `docs/dev-setup.md` drops the "must enable Threaded Mode" requirement.
- **`ReplyKeyboardMarkup(is_persistent=True)` — aiogram 3.x ✓** (no version gate needed).
- **`KeyboardButton` minimal usage** — just `text=...`. No `request_contact`, no `request_location`, no `request_poll`, no `web_app`, no `request_chat` — all the way clear of Bot API 9.x request_* additions.
- **`ThrottleMiddleware` covers only `callback_query`** — text taps NOT debounced. Per user spec, leave as-is; rely on `events_isolation` to serialize same-key updates.
- **Webhook `secret_token` preserved.** `X-Telegram-Bot-Api-Secret-Token` header still validated on `/webhook/telegram`.
- **`allowed_updates=dp.resolve_used_update_types()` preserved.** After S5b: `["message", "callback_query"]` (no new update types introduced).
- **`dp.emit_startup()` chain in main.py unchanged.**
- **Rate limits** — no new high-frequency send paths. 2 messages on first /start + 2 messages per tab-switch (edit + new anchor + delete old anchor = 3 Telegram calls, well under 30/sec bot-wide limit).
- **Deep links** — n/a.
- **Inline mode** — n/a.
- **Bot commands** — `/start` is the only command. No changes to `setMyCommands`.
- **Mini App `initData` validation** — unchanged (webapp is not in S5b scope beyond dropping topic-ensure).
- **`CallbackAnswerMiddleware(pre=True)` preserved.** New tab-switch handlers are `message` handlers, not `callback_query` — middleware doesn't apply.
- **Error handling matrix (webhooks)** — preserved: `RedisError` → 500, everything else → 200. New tab-switch handlers follow the general handler matrix (errors propagate to `TelegramErrorMiddleware`).
- **Test coverage: reply keyboard assertions.** Mock server test fixtures (`MockTelegramBot` / `FakeTelegramServer`) need to support `sendMessage` with `reply_markup=ReplyKeyboardMarkup`. Verify this works — if not, extend mock_server in Task 4b.

---

## Logging decisions (skill alignment — `structured-logging`)

- **Every new module imports `logger = structlog.get_logger(__name__)`.** Skill rule §1.
- **Event name taxonomy (snake_case, grep-friendly).**

| Level | Event | Fires where | kwargs |
|---|---|---|---|
| DEBUG | `active_tab_saved` | `RedisTraineeSession.save_active_tab` | `telegram_id`, `tab` |
| DEBUG | `main_msg_id_saved` | `RedisTraineeSession.save_main_msg_id` | `telegram_id`, `msg_id` |
| DEBUG | `current_contact_id_saved` | `RedisTraineeSession.save_current_contact_id` | `telegram_id`, `contact_id` |
| DEBUG | `keyboard_anchor_saved` | `RedisTraineeSession.save_keyboard_anchor_msg_id` | `telegram_id`, `msg_id` |
| WARNING | `active_tab_invalid` | `RedisTraineeSession.get_active_tab` on corrupt data | `telegram_id`, `raw` |
| INFO | `active_tab_flipped` | `MainMessageService.render_main` after tab change | `telegram_id`, `from_tab`, `to_tab` |
| INFO | `main_message_installed` | `MainMessageService.install_initial_keyboard` | `telegram_id`, `main_msg_id` |
| INFO | `trainee_started` | `/start` handler after successful install | `telegram_id`, `main_msg_id` |
| INFO | `tab_switched_to_potential` | potential-side tab-switch handler | `telegram_id` |
| INFO | `tab_switched_to_obzvon` | trainee-side tab-switch handler | `telegram_id`, `rendered=card/batch` |
| WARNING | `tab_switch_no_main_msg` | handlers when `main_msg_id` is missing | `telegram_id` |
| INFO | `webhook_render_skipped_inactive` | `WebhookCardRenderer.render_if_active` when tab≠obzvon or contact≠current | `telegram_id`, `contact_id`, `active_tab`, `current_contact_id` |
| WARNING | `webhook_contact_not_found` | existing — kept | `contact_id`, `telegram_id` |
| DEBUG | `main_message_edited` | (optional) `MainMessageService.render_main` edit path | `telegram_id`, `main_msg_id` |

- **No PII.** All new log events use only `telegram_id` (int), `contact_id` (int), `msg_id` (int), `tab` (enum string), `from_tab`/`to_tab` (enum strings). Zero names/phones/emails. Skill §"What NOT to Log" rule 1.
- **No secrets.** `ReplyKeyboardMarkup` button texts are hardcoded UI strings, not secrets.
- **No f-strings as log messages.** All new log calls use kwargs only. Skill §"Structured kwargs — never f-strings".
- **Log at boundaries, not in hot paths.**
  - Entry to /start, tab-switch, webhook — INFO.
  - Redis save operations — DEBUG (per-request chatter, shouldn't flood prod).
  - FSM state reset on tab-switch — DEBUG.
- **Log OR raise, not both.** No new double-logging in new code. The `active_tab_invalid` WARNING at Redis-read time is informational (repo returns None, caller handles as "no tab") — no exception raised. The webhook's existing `RedisError` → 500 path already logs once via middleware.
- **`log.exception()` for caught errors.** No new catch-and-log points introduced. Existing webhook `_render_card_best_effort` uses `logger.exception` (inherited).
- **contextvars.** `LoggingContextMiddleware` (existing `libs/middleware/dispatcher/logging_context.py`) binds `user_id` + `update_type` on every update; new handlers automatically see them in log output. `_lang_var` (language) is propagated via `LangMiddleware`. No new contextvars introduced.
- **Test assertions using `capture_logs`.**
  - `test_tab_switch_emits_tab_switched_event` — assert `{"event": "tab_switched_to_potential", "telegram_id": 111, "log_level": "info"}` captured.
  - `test_webhook_render_skip_logs_inactive_event` — assert `webhook_render_skipped_inactive` captured with correct fields.
  - `test_invalid_active_tab_logs_warning` — stale Redis data → WARNING event.
  - These follow the S5 pattern of using `from structlog.testing import capture_logs`.
- **No changes to `setup_logging` / `logging_config.py`.** Processors, `ExceptionRenderer`, `JSONRenderer` for prod unchanged.
- **No changes to noisy-logger suppressions** (httpx, aiogram.event, hpack all still at WARNING).
- **Telegram error topic handler (`TelegramErrorHandler`) unchanged.** All `logger.error`/`logger.exception` ≥ ERROR auto-forward to the error Telegram topic.
- **No PrintLogger / WriteLogger concerns.** Existing ProcessorFormatter+JSONRenderer path preserved.
- **Canonical log line pattern — not adopted in S5b.** Existing per-step logging pattern stays. Adding canonical logs is a separate observability phase.

---

## Typing decisions (skill alignment — `tighten-types`)

- **Class-body annotations on every new `__slots__` class.** Precedent: `PotentialTopicService` / `CallTopicService` in existing code both declare class-body types above `__slots__`. S5b new classes follow suit:
  ```python
  class MainMessageService:
      _bot: Bot
      _session: RedisTraineeSession
      __slots__ = ("_bot", "_session")
      # ...

  class WebhookCardRenderer:
      _bot: Bot
      _card_fetcher: CardDataFetcher
      _session: RedisTraineeSession
      _settings: Settings
      __slots__ = ("_bot", "_card_fetcher", "_session", "_settings")
      # ...
  ```
- **`type ActiveTab = Literal["obzvon", "potential"]` alias defined ONCE.** In `libs/templates/main_keyboard.py` (module top). Imported everywhere else. Skill §5 (redundant in-body annotations — treat repeat Literal as symptom of missing alias).
- **`Final[...]` on module constants.**
  - `_OBZVON_RU: Final[str]`, `_OBZVON_UZ: Final[str]`, `_POTENTIAL_RU: Final[str]`, `_POTENTIAL_UZ: Final[str]` in `main_keyboard.py`.
  - `_OBZVON_LABELS: Final[frozenset[str]]`, `_POTENTIAL_LABELS: Final[frozenset[str]]`.
  - `_ANCHOR_TEXT: Final[str] = "☰"` in `main_message_service.py`.
  - `_PRESERVED_PATTERNS: Final[tuple[str, ...]]` in `redis_hooks.py` (Task 16).
- **No `Optional[X]`.** Plan uses `X | None` throughout.
- **No `typing.List` / `typing.Dict` / `typing.Tuple`.** Plan uses `list[...]` / `dict[...]` / `tuple[...]`.
- **No `Any` in new signatures.** The `# type: ignore[misc]` / `[return-value]` / `[assignment]` comments used for `redis-py` HGET typing are inherited from the existing codebase pattern (redis-py's async return types are under-annotated upstream). No NEW `# type: ignore` suppressions expected outside these Redis-read paths.
- **Pydantic models vs TypedDict for new data** — NONE introduced in S5b. `active_tab`/`main_msg_id`/`current_contact_id` are primitives. The `tuple[ActiveTab | None, int | None]` return of `get_active_tab_and_current_contact` is a 2-tuple of primitives — a NamedTuple would add ergonomics (`.tab` / `.current_contact_id`) but matches the single-call-site pattern poorly (only the `WebhookCardRenderer` unpacks this). Keep as plain tuple.
- **`-> None` on every non-returning method.** Verified in new code.
- **`Self` / fluent interface** — n/a.
- **`collections.abc.Sequence` / `Mapping`** — n/a (no new iterable parameters).
- **`TypedDict.PotentialUIState`** (existing) unchanged.
- **No `Any` in repo protocol signatures.** `RedisTraineeSession` methods use precise types (`ActiveTab | None`, `int | None`).
- **`@overload` — n/a.** Only `get_active_tab` could theoretically be overloaded on a sentinel flag, but no callers need that flexibility.
- **`TYPE_CHECKING` imports for circular deps** — `call_bot/services/webhook_card_renderer.py` imports `RedisTraineeSession`, `CardDataFetcher`, `Bot`, `Settings`. No circular risk (trainee session doesn't know about the renderer). `TYPE_CHECKING` not needed.
- **`LSP` check** — new types are `ActiveTab` (Literal), which is a union. `Literal["obzvon"] | Literal["potential"]` supports `==` comparisons. No inheritance-based violations.
- **mypy strict mode: no new `# type: ignore` except the existing redis-py pattern.** Task 19 verification step grep for `# type: ignore` in S5b-new files — acceptable only when copy-pasted from existing Redis-access idiom.
- **pyright strict mode** — same discipline.

---

## try/except decisions (skill alignment — `try-except`)

- **Every new try/except is minimally scoped.** Checklist applied to each new block:
  - `MainMessageService._install_anchor` `contextlib.suppress(...)` — wraps ONLY `delete_message` of the PREVIOUS anchor. Nothing else in the block.
  - `cmd_start` `contextlib.suppress(...)` — wraps ONLY `delete_message` of the old `main_msg_id`. Nothing else.
  - `WebhookCardRenderer.render_if_active` `except* ContactNotFoundError` — wraps ONLY `card_fetcher.get_card_data(...)`. The `render_card(...)` call is outside the try/except, so any bug in rendering propagates (middleware catches).
- **Narrow the `suppress` exception types — NOT `TelegramAPIError` (too broad).** `TelegramAPIError` is the parent of `TelegramNetworkError` (transient — we'd WANT to retry or log, not silently swallow). Use specific types:
  ```python
  with contextlib.suppress(TelegramBadRequest, TelegramNotFound, TelegramForbiddenError):
      await self._bot.delete_message(...)
  ```
  - `TelegramBadRequest("message to delete not found")` — correct to suppress.
  - `TelegramNotFound` — correct to suppress.
  - `TelegramForbiddenError` — trainee blocked the bot; suppress the delete, the next attempt to message will ALSO raise `TelegramForbiddenError` and the outer middleware handles.
  - `TelegramNetworkError` / `TelegramServerError` — NOT suppressed; they indicate a real transient; let them propagate (middleware handles).
- **`contextlib.suppress` is the right tool for best-effort cleanup (skill §1.A, external state).** Message deletion is TOCTOU-prone (Telegram might have already garbage-collected the message / user deleted it / topic was removed — ALL legitimate "gone" states that would fail the precondition check).
- **`except* ContactNotFoundError` in `WebhookCardRenderer`** — this is because `get_card_data` uses `asyncio.TaskGroup` internally and wraps errors in `ExceptionGroup`. `except* ContactNotFoundError` is the idiomatic narrow catch for that. Single exception type. Skill §"Narrow the exception" rule ✓.
- **No new bare `except:`.** Verified.
- **No new `except Exception:` in the middle of logic.** The existing `except* Exception:` in webhook `_render_card_best_effort` is being FOLDED into `WebhookCardRenderer.render_if_active`. Must decide: keep the broad catch, or narrow.
  - **Decision: narrow to `except* (ContactNotFoundError,)` ONLY; let other exceptions propagate.** The existing broad catch (`except* Exception: logger.exception("webhook_render_failed")`) is a common "webhook boundary doesn't let unexpected failures retry" pattern. BUT per skill §4 "returns a default value" masks caller visibility. The webhook ALREADY returns 200 after state-write success; render failure should be ERROR-logged by middleware (the `TelegramErrorHandler` forwards ERROR+ logs to the error topic). Removing the broad catch lets the middleware handle it uniformly.
  - **Counter-point:** if render raises, the webhook would return 500 (FastAPI default behavior for uncaught exception). Telegram would retry the webhook → RedisCallState already has the state, so the duplicate webhook is idempotent (just writes the same result) but triggers a second render attempt, which may also fail → retry storm.
  - **Resolution:** keep the broad catch for render ONLY (not state write). `try/except* Exception: logger.exception("webhook_render_failed")` around `render_card` only. Matches existing code; minimal blast radius. Add a comment explaining the "webhook is idempotent for state but should not retry on render bugs".
- **No new catches of `KeyError` / `AttributeError` / `IndexError` / `TypeError`.** Verified — these are bug exceptions; plan catches none.
- **`except ValueError`** — n/a (no new parsing).
- **`except asyncpg.PostgresError`** — webhook path unchanged.
- **`except RedisError`** — webhook path unchanged.
- **`else` clause usage.** Not required for any new block (narrow catches don't benefit from else here).
- **Nested try/except** — none introduced.
- **Retries** — no new hand-rolled retries; see error-handling section.
- **Masking failure audit:**
  - `contextlib.suppress` on delete → intentional, documented, narrow. ✓
  - `except* ContactNotFoundError` → logs a WARNING, returns (explicit no-op). ✓
  - `except* Exception` on render → logs with `logger.exception`, returns 200 (idempotent webhook retry behavior). Commented for future readers. ✓
- **Test coverage for try/except branches:**
  - `test_anchor_delete_suppresses_already_gone_error` — MockBot raises `TelegramBadRequest("message to delete not found")`; verify no exception escapes.
  - `test_anchor_delete_propagates_network_error` — MockBot raises `TelegramNetworkError`; verify it IS raised (not suppressed).
  - `test_render_skipped_on_contact_not_found_logs_warning` — card_fetcher raises `ContactNotFoundError`; verify WARN log.
  - `test_render_failure_does_not_500_the_webhook` — render_card raises unexpected error; verify webhook still returns 200 AND error is logged.

---

## Pre-mortem (skill alignment — `pre-mortem`) — PM-S5b-1..12

### PM-S5b-1 — Forgotten `current_contact_id` reset on "back to batch"
**Severity:** High · **Fragility:** Invisible invariant + semantic coupling.
A future refactor of the trainee card's `on_back` handler (or a new "return to batch" path) forgets `trainee_session.save_current_contact_id(tid, None)`. Next webhook for the old contact still renders a card (because current_contact_id still equals it), overwriting the batch message the trainee now sees. Hardening: add a regression test `test_on_back_clears_current_contact_id`; document the invariant `current_contact_id is None iff main_msg_id shows batch or list` in a comment at the top of `redis_session.py`; consider an explicit `MainMessageService.render_batch(...)` method that atomically edits + clears current_contact_id to close the coupling.

### PM-S5b-2 — Render race: webhook + tab-switch both edit main_msg_id
**Severity:** Medium · **Fragility:** Non-atomic compound + shared mutable state.
Tab-switch-to-obzvon fires at t=0, reads RedisCallState snapshot S0, starts `edit_message_text`. Webhook arrives at t=10ms, writes S1 to RedisCallState, fires its own `edit_message_text`. Telegram processes both; the later one wins. If webhook's edit lands first, tab-switch's edit overwrites with stale S0. Hardening: (a) render in tab-switch is on the fast path — add an explicit re-fetch of CallState immediately before `edit_message_text`; (b) accept the rare UI drift and rely on the trainee tapping `🔄 Обновить`; (c) add a scenario test asserting "edit order = call order" and document the limitation in the webhook module docstring.

### PM-S5b-3 — Stringly-typed `active_tab` drift
**Severity:** Medium · **Fragility:** Stringly-typed contract.
Someone adds a third tab (e.g. `"settings"`) to the `Literal["obzvon", "potential"]` alias without touching every `if active_tab == "obzvon"` / `match active_tab:` branch. Redis now stores `"settings"`, consumers fall into `else` branches that assume "potential", trainees see wrong surface. Hardening: (a) make `ActiveTab` a StrEnum instead of Literal so a new member surfaces via `mypy`'s exhaustiveness check; (b) every `if active_tab == ...` uses `match ... case "obzvon" | "potential":` with a `case _:` that raises — exhaustiveness becomes a test failure. For S5b scope, Literal is sufficient; flag for S5c revisit.

### PM-S5b-4 — Sub-router order regression blocks tab-switch tap
**Severity:** High · **Fragility:** Implicit ordering dependency.
A future developer alphabetizes `register_all` or moves the batch router above tab-switch for "cleaner grouping". `ContentFilterMiddleware` on batch router now eats `💎 Потенциальные` text taps with the "use menu buttons" reply. Hardening: (a) Task 18 adds a test `test_register_all_tab_switch_first` asserting position; (b) at the top of `handlers/__init__.py::register_all`, add an inline comment referencing handlers.md §10 + this PM; (c) consider wiring the tab-switch handler on the PARENT router (outside any sub-router content-filter middleware) — that makes the ordering irrelevant.

### PM-S5b-5 — Tab-switch mid-FSM loses typed text
**Severity:** Medium · **Fragility:** Assumption baked into a data transformation.
Trainee types 800-char treatment description, mid-`VerdictTreatmentSG.waiting_input`. Taps `📞 Обзвон` reply-keyboard button. Tab-switch handler clears FSM state (per S5b business rule). Description is lost. Trainee re-enters flow later, finds empty input. Hardening: (a) document the behavior in `docs/potential/other-flow.md` + `archive-flow.md`; (b) for users who complain, add a scratch-field "last unsaved description" that rehydrates on FSM re-entry — out of S5b scope, flag as F5; (c) alternative: tab-switch handler preserves FSM state and renders the target surface WITHOUT clearing — but then a subsequent text tap inside the OTHER tab might be misinterpreted as FSM input. Trade-off noted in plan.

### PM-S5b-6 — Anchor message accumulation when delete silently fails
**Severity:** Low · **Fragility:** Implicit resource lifecycle.
User revokes "who can message me" → `TelegramForbiddenError` on `delete_message`. The anchor delete is suppressed. Over time, dozens of anchor messages accumulate in chat history. Chat UX degrades. Hardening: (a) log the suppressed error at DEBUG (so we have visibility if we ever care); (b) accept as cosmetic degradation — the chat-level reply-keyboard is what matters, old anchors are inert chat history; (c) a cleanup script could periodically `deleteMessages` old anchors using `message_tracker` — out of S5b scope.

### PM-S5b-7 — Manual deletion of main message + user /start race
**Severity:** Medium · **Fragility:** Non-atomic compound.
Trainee manually deletes the main message from chat. Sends `/start`. `cmd_start` reads old `main_msg_id`, tries `delete_message` → suppressed. Then `install_initial_keyboard` sends new anchor + new main message. Works correctly. BUT: concurrent `/start` taps: both read the SAME old main_msg_id, both try delete, both call `install_initial_keyboard`, two main messages created, only the LAST one's id saved in Redis. The first "orphan" main message is untrackable but still receives taps — its contact-button callbacks fire but their edits go to the NEW `main_msg_id` (because handlers read from Redis). Hardening: (a) `events_isolation` on `Dispatcher` MUST be enabled (it is, per S1b); (b) regression test: two concurrent /start updates to the same key are serialized → only one install runs.

### PM-S5b-8 — Telegram chat-level reply keyboard drifts from Redis
**Severity:** Medium · **Fragility:** Invisible invariant — external system (Telegram) state vs Redis state.
Dev reloads Redis (or prod Redis restore from backup). Redis now has `active_tab="obzvon"` for trainee A. But Telegram's chat-level reply keyboard still shows `📞 Обзвон` (because the last `sendMessage` with reply_markup was for the potential-tab state). Trainee sees "📞 Обзвон" button while Redis says they ARE in obzvon. They tap "📞 Обзвон" → trainee router handler fires → flips to obzvon (no-op), re-sends keyboard with `💎 Потенциальные`. Net: one wasted tap, state self-heals. Hardening: (a) `/start` always re-installs keyboard via `install_initial_keyboard`, which force-syncs Telegram state → makes /start the recovery mechanism; (b) document in plan Validation §"Live test: Redis flush while bot is running".

### PM-S5b-9 — Trainee uses Telegram "Hide" button on reply keyboard
**Severity:** Low · **Fragility:** Version-coupled assumption.
`ReplyKeyboardMarkup(is_persistent=True)` — the `is_persistent` flag was added in Bot API 7.0+. User's OLD Telegram client (pre-7.0) might not honor it; the user could then hide the keyboard with the "Hide keyboard" option → no way to switch tabs. Hardening: (a) our bot runs on aiogram 3.27 / Bot API 9.6 — `is_persistent=True` is well-supported in all current clients; (b) document a "pin this message" or "/start fixes the keyboard" recovery in the bot's description (`bot_info.py`); (c) MINIMUM Bot API version check is out of scope (we don't gate by client version).

### PM-S5b-10 — Redis hook `_PRESERVED_PATTERNS` drift
**Severity:** Medium · **Fragility:** Version-coupled assumption + implicit invariant.
A future phase adds a new Redis key prefix (e.g. `trainee:prefs:*`) without updating `_PRESERVED_PATTERNS` in `libs/dev/redis_hooks.py`. Dev reloads wipe those keys. Bug only surfaces in dev; prod unaffected. Hardening: (a) add a test that enumerates all `_PREFIX`/`_KEY_PREFIX` constants across the repo and asserts each is in `_PRESERVED_PATTERNS`. The test can use `ast.parse` + grep-of-constants for discovery. (b) Alternatively, preserve ALL keys on dev reload except an explicit deny list — inverts the default to "safe by default".

### PM-S5b-11 — `RedisTraineeSession` cross-package dependency from `potential/`
**Severity:** Medium · **Fragility:** Shared mutable state across packages.
F4 (move `RedisTraineeSession` to `libs/`) is flagged as out-of-scope. Until then, `potential/features/potential_pipeline/handlers/tab_switch_to_potential.py` imports `call_bot.repositories.redis_session.RedisTraineeSession`. A future refactor of call_bot (e.g. collapse `redis_session` into another file) silently breaks the potential-side import. Hardening: (a) add a regression import test in `tests/potential/`: `from call_bot.repositories.redis_session import RedisTraineeSession` — breaks CI if the import surface moves; (b) prioritize F4 in a follow-up phase.

### PM-S5b-12 — `get_active_tab` invalid-value graceful fallback masks seed-data bug
**Severity:** Low · **Fragility:** Coincidental correctness.
Someone accidentally writes `"unknown"` to Redis via a test seeder or a manual `redis-cli hset`. `get_active_tab` returns None (with a WARN log). Callers default to "obzvon" behavior. The `WARN` lands in the error Telegram topic, but operators ignore it ("probably noise"). Weeks later, a real production drift shows up and the fallback silently covers it. Hardening: (a) make the warning include the telegram_id so patterns are visible; (b) in dev/staging, promote `active_tab_invalid` to ERROR so it gets attention; (c) in tests, assert that the `raw` value is in the schema before storing — catches test-seeding bugs at the test layer.

---

## Test-design decisions (skill alignment — `python-testing-strategies`)

- **Testing pyramid compliance.**
  - Unit (services): `test_main_message_service.py` (3 tests), `test_webhook_card_renderer.py` (4 tests), `test_main_keyboard.py` (4 tests).
  - Unit (repos): `test_redis_session.py` extended for new accessors (4 new tests) + `_redis_hooks.py` test (2 tests).
  - Integration (handlers): `test_start.py` rewritten for onboarding-free path (3 tests) + `test_tab_switch_to_obzvon.py` (3 tests) + `test_tab_switch_to_potential.py` (3 tests).
  - Integration (webhooks): `test_call_end.py` updated for active-tab filter (4 new tests), `test_call_answer.py` updated (2 new tests).
  - E2E scenario: `test_s5b_tab_lifecycle.py` — `/start → tap potential → render list → tap obzvon → render card → webhook while away → tap obzvon → card shows webhook state`.
- **`asyncio_mode = "auto"` preserved (project-level).** No `@pytest.mark.asyncio` markers added. Skill's "strict mode" recommendation conflicts with project convention; project wins (documented in CLAUDE.md).
- **`@pytest_asyncio.fixture` for async fixtures.** All new async fixtures use this decorator.
- **Mock at service boundaries.** All new tests mock the injected dependencies (`RedisTraineeSession`, `CardDataFetcher`, `Bot`), not Redis internals or Telegram HTTP.
- **`AsyncMock(spec=ClassName)`** everywhere for mock type-safety. Enables `spec_set` if we want to forbid typos.
- **`FakeRedis(decode_responses=True)`** function-scoped fixture for repo tests — each test gets a fresh Redis. Matches existing pattern.
- **`MockTelegramBot` for handler tests.** `FakeTelegramServer` must support `sendMessage` with `reply_markup=ReplyKeyboardMarkup(...)`. Verify in Task 4c:
  - If it does NOT: extend `tests/mock_server/` to track the latest chat-level reply-keyboard on `ChatState`. Add assertion helpers: `assert_reply_keyboard_button(chat_id, "💎 Потенциальные")`, `get_last_reply_keyboard(chat_id)`, `reply_keyboard_installed(chat_id)`.
  - Mock-sync tracking: existing skill `mock-telegram-server` covers this (cross-check in `/mock-sync`).
- **`MockHolder` extension.** Add `main_message_service: AsyncMock(spec=MainMessageService)` and `webhook_card_renderer: AsyncMock(spec=WebhookCardRenderer)` to the holder. `TestProvider` wires them at REQUEST scope.
- **Factory fixtures.** Reuse existing `make_contact`, `make_state` from root conftest. No new factory needed.
- **`stamina.set_testing(active=True)`** autouse fixture preserved (root conftest). No new external-I/O path needs disabling retry.
- **`freezegun` / `frozen_now`** — not needed (S5b has no time-dependent logic).
- **One concept per test.** Verified in test names (each asserts ONE behavior; no "and" compound names).
- **Parametrize edge cases.**
  - Tab-switch: parametrize over `(RU, UZ)` labels — 4 tests total for both tabs × both languages.
  - Active-tab filter: parametrize over `(active_tab, current_contact_id, webhook_contact_id)` → expected (render | skip).
  - Redis graceful degradation: parametrize over invalid active_tab values (`""`, `"wat"`, `"obzvo"` typo, `None`).
- **conftest layering.** Tests added to existing directory structure:
  - `tests/call_bot/services/test_main_message_service.py` — new file, no new conftest.
  - `tests/call_bot/services/test_webhook_card_renderer.py` — same.
  - `tests/call_bot/features/trainee/handlers/test_tab_switch_to_obzvon.py` — new file, inherits existing `tests/call_bot/features/trainee/conftest.py`.
  - `tests/potential/features/potential_pipeline/handlers/test_tab_switch_to_potential.py` — inherits existing `tests/potential/conftest.py` (`PotentialTestProvider`).
  - `tests/call_bot/scenarios/test_s5b_tab_lifecycle.py` — new (call_bot/scenarios/ is currently empty per S4c follow-up note; this populates it).
- **No `asyncio.sleep` in tests.** Verified.
- **DB tests module-level marker.** Any test file touching `test_pool` (real asyncpg) MUST have `pytestmark = pytest.mark.xdist_group("call_bot_db")`. S5b doesn't add DB-repo tests directly, but scenario test MAY touch DB via `CardDataFetcher` — if so, add the marker.
- **Scenario test wires real services + mocked Telegram.** Via `ScenarioProvider` (existing pattern from S5 `test_track_b_full_cycle.py`). Real `RedisTraineeSession` + real `RedisPotentialSession` + real `MainMessageService` + mocked `Bot` (MockTelegramBot).
- **No test data helpers introduced.** Reuse `make_contact`, `make_state`, `make_card_data`.
- **Dishka TestProvider.** Existing `TestProvider` in `tests/call_bot/conftest.py` gains new `@provide` methods:
  ```python
  @provide(scope=Scope.REQUEST)
  def main_message_service(self) -> MainMessageService:
      return self._holder.main_message_service

  @provide(scope=Scope.REQUEST)
  def webhook_card_renderer(self) -> WebhookCardRenderer:
      return self._holder.webhook_card_renderer
  ```
- **Test names must match behavior.**
  - `test_render_main_noop_when_tab_unchanged` ✓
  - `test_render_main_resends_anchor_on_tab_flip` ✓
  - `test_install_initial_keyboard_sends_anchor_then_main` ✓
  - etc.
- **CLAUDE.md `[tool.pytest]` config unchanged.** No new ini options.

---

## Test-quality decisions (skill alignment — `test-quality`)

- **`mutmut` NOT used (CLAUDE.md project rule: broken on Python 3.13).** Manual mutation analysis is the substitute.
- **Hypothesis property-based tests where they pay off.**
  - `test_active_tab_roundtrip` — `@given(st.sampled_from(["obzvon", "potential"]))` — for any valid tab, `save_active_tab → get_active_tab` roundtrips. Catches regressions in serialization layer (e.g. someone adds a `str.lower()` call).
  - `test_active_tab_invalid_returns_none` — `@given(st.text().filter(lambda s: s not in {"obzvon", "potential"}))` — for any invalid string, `get_active_tab` returns None. Catches the graceful-degradation contract regression.
  - `test_main_reply_keyboard_one_button` — `@given(st.sampled_from(["obzvon", "potential"]))` — for any valid tab, the keyboard has exactly one button (`len == 1` in both dimensions). Catches accidental multi-button additions.
  - `test_opposite_tab_idempotent` — `@given(st.sampled_from(["obzvon", "potential"]))` — `opposite(opposite(x)) == main_reply_keyboard(x).keyboard` shape equals original: the RU/UZ label pair is stable.
  - `test_should_render_decision` — `@given(st.sampled_from(["obzvon", "potential", None]), st.integers(min_value=1), st.integers(min_value=1))` — property: render ⟺ tab=="obzvon" and current==contact_id.
- **`@settings(max_examples=50)` for dev, `max_examples=200` for CI** — existing conftest profile (S3 baseline) applies.
- **`@settings(suppress_health_check=[HealthCheck.too_slow])`** on webhook tests — they fire mock Bot calls which can be slow.
- **Manual mutation analysis — 6 critical mutations to verify tests kill.**

| # | File | Line mutation | Expected test behavior |
|---|------|--------------|------------------------|
| 1 | `webhook_card_renderer.py` | `active_tab != "obzvon"` → `active_tab == "obzvon"` (flip inequality) | `test_render_skipped_on_active_tab_potential` fails |
| 2 | `webhook_card_renderer.py` | `current != contact_id` → `current == contact_id` (flip inequality) | `test_render_skipped_when_current_contact_differs` fails |
| 3 | `main_message_service.py` | `if prev_tab == active_tab: return` → `if prev_tab != active_tab: return` | `test_render_main_resends_anchor_on_tab_flip` fails |
| 4 | `main_message_service.py` | remove `await self._session.save_active_tab(...)` at end of render_main | `test_render_main_saves_new_active_tab` fails |
| 5 | `redis_session.py::get_active_tab` | `raw not in {"obzvon", "potential"}` → `raw in {"obzvon", "potential"}` | `test_get_active_tab_invalid_returns_none` fails |
| 6 | `redis_session.py::get_active_tab_and_current_contact` | `raw[0], raw[1]` → `raw[1], raw[0]` (swap tuple order) | `test_hmget_returns_tab_first` fails |

Each mutation must be read-and-reason-about by the implementer during `/test-quality`. If a mutation SURVIVES (tests still pass), write the missing assertion.

- **Boundary values to test explicitly.**
  - `active_tab` in Redis: `None`, `""`, `"obzvon"`, `"potential"`, `"unknown"`, `"OBZVON"` (case).
  - `current_contact_id` in Redis: missing, `0`, `1`, `2147483647` (int max).
  - `main_msg_id`: missing, valid.
  - `keyboard_anchor_msg_id`: missing, valid.
  - Webhook `contact_id` vs `current_contact_id`: equal, differ-by-one, current missing.
- **Roundtrip properties.**
  - Active-tab hash round-trips through Redis unchanged.
  - `save → get → save` is idempotent.
- **Idempotence properties.**
  - Two consecutive `/start` calls with no user state change → same final Redis state.
  - Two consecutive tab-switches to the SAME tab → second is a no-op (anchor not re-sent).
- **No mutation on handlers** (per skill — handlers are thin, no business logic to mutate). Handler coverage verified by scenario tests.
- **No mutation on repos** (per skill — data access).
- **Mock verification assertions in unit tests.**
  - `mock_session.save_active_tab.assert_awaited_once_with(tid, "potential")` — specific kwargs, not just "called".
  - `mock_bot.send_message.assert_awaited_once_with(chat_id=tid, text=_ANCHOR_TEXT, reply_markup=...)` — full kwargs.
  - `mock_bot.delete_message.assert_awaited_once_with(tid, old_anchor_id)` — verifies deletion of the previous anchor.
- **Negative-path tests for every catch clause** (matches try/except decisions section).
- **Scenario test mutation coverage.**
  - `test_s5b_tab_lifecycle` exercises: `/start → tap potential → tap obzvon → call → refresh → tap potential → webhook → tap obzvon`.
  - Verifies: each handler fires, Redis state transitions match expectations, MockTelegramBot sees expected messages in correct order.
  - Mutation defense: removing any of the 6 key writes (save_active_tab, save_main_msg_id, save_current_contact_id, save_keyboard_anchor_msg_id, delete_message, render_main) breaks ≥1 assertion in this test.
- **Hypothesis profile** — existing `dev` and `ci` profiles preserved.
- **Coverage metric (informal).** No formal line-coverage target for S5b. Per-module coverage verified via manual mutation list above.

---

## Files to delete

**Production code (call_bot):**
- `call_bot/features/trainee/handlers/onboarding.py` — entire file (router + `send_onboarding` + `_kb_next` + `_kb_understood` + `on_next_step`).
- `call_bot/features/trainee/templates/onboarding.py` — `OnboardingTemplates` class (`step_contacts`, `step_calling`, `step_disposition`, `btn_next`, `btn_understood`).
- `call_bot/features/trainee/templates/__init__.py` — drop `OnboardingTemplates` re-export.
- `call_bot/services/call_topic_service.py` — `CallTopicService`.
- `call_bot/providers/call_topic_service.py` — `CallTopicServiceProvider`.

**Production code (potential):**
- `potential/services/topic_service.py` — `PotentialTopicService`.
- `potential/providers/topic_service.py` — `TopicServiceProvider`.
- `potential/errors.py::TopicCreationError` — class. (file kept; only the class is removed.)
- `potential/common/constants.py::TOPIC_TITLE_RU`, `TOPIC_TITLE_UZ`, `TOPIC_ICON_EMOJI`, `topic_title()` — kept the rest of the file (PAGE_SIZE).

**Production code (libs):**
- `libs/telegram/topics.py` — entire file.
- `libs/telegram/protocols.py` — `CallTopicEnsurer`, `PotentialTopicEnsurer`, `PotentialTopicHider`, `PotentialTopicRefresher`, `TopicApi` Protocols (the file ends up empty except for module docstring; delete the file too).
- `libs/telegram/filters.py::TopicFilter` (keep `PrivateChatFilter`).

**Tests:**
- `tests/libs/telegram/test_topics.py`
- `tests/call_bot/services/test_call_topic_service.py`
- `tests/potential/services/test_topic_service.py`
- `tests/potential/scenarios/test_s1b_disposition_creates_topic.py`
- TopicFilter cases in `tests/libs/telegram/test_filters.py`
- ALL onboarding tests across `tests/call_bot/features/trainee/handlers/` (test_start.py onboarding assertions, test_onboarding_handlers.py if exists, test_templates_onboarding.py)
- Any scenario test that walks through onboarding (search for `step_contacts` / `step_calling` / `step_disposition` / `btn_understood`)

## Files to rewrite (no API breakage, just thread_id removal + active_tab logic)

| File | What changes |
|------|--------------|
| `call_bot/features/trainee/__init__.py::setup` | Drop topic filters; remove `container` arg if no longer needed (becomes sync `def setup() -> Router` again); add tab-switch handler register |
| `call_bot/features/trainee/handlers/start.py::cmd_start` | Reduced to: delete old main message → reconcile → reset_keep_cursor → load_batch (or empty-state placeholder with `🔄 Обновить`) → set `active_tab="obzvon"`, save `main_msg_id`, send reply keyboard `[💎 Потенциальные]` |
| `call_bot/features/trainee/handlers/batch.py` | Drop `thread_id`; `render_batch_list` edits `main_msg_id` (read from `RedisTraineeSession.get_main_msg_id`) |
| `call_bot/features/trainee/render_batch.py` | `render_batch_list(...)` signature unchanged but `msg_id` argument is now `main_msg_id` |
| `call_bot/features/trainee/handlers/card.py` | All callbacks (`on_contact`, `on_call`, `on_refresh`, `on_disposition`, `on_back`) read `main_msg_id` from `RedisTraineeSession`; on `on_contact` set `current_contact_id`; on `on_back` clear it |
| `call_bot/features/trainee/render_card.py` | Same — drop `thread_id`; uses `main_msg_id` |
| `call_bot/api/routes/call_end.py` | `_render_card_best_effort` checks `active_tab == "obzvon"` AND `current_contact_id == contact_id` before rendering. State write to RedisCallState unconditional |
| `call_bot/api/routes/call_answer.py` | Same active-tab + current-contact check before render |
| `call_bot/api/routes/webapp/contact.py` | Drop `_pending_topic_tasks` set + `ensure_potential_topic` call (no topic to ensure). Endpoint reduced |
| `call_bot/services/disposition_service.py` | Drop `_potential_topic` field + constructor arg + `ensure_potential_topic` call. Class slots reduced to `("_repo",)` |
| `call_bot/providers/disposition.py` | Drop `PotentialTopicEnsurer` dep |
| `call_bot/providers/__init__.py` (`get_all_providers`) | Drop `CallTopicServiceProvider` |
| `call_bot/repositories/redis_session.py` | Add `save/get_active_tab`, `save/get_main_msg_id`, `save/get_current_contact_id`. Remove `save/get_call_topic_thread_id`, `save/get_onboarding_step`, `track/get/clear_msg_ids`, `save/get_msg_id` (rename to `main_msg_id`) |
| `potential/features/potential_pipeline/__init__.py::setup` | Drop `TopicFilter`; router becomes a tab-handler container; `setup` keeps async + container (still needs container to resolve session for tab-switch handler IF it pre-resolves); BUT the tab-switch handler can use `@inject` so `setup` becomes sync 0-arg again. Confirm in §13 (telegram-features) review |
| `potential/features/potential_pipeline/handlers/start.py` | Replaced by tab-switch handler — `F.text.in_({"💎 Потенциальные", "💎 Potensial"})` flips active_tab to "potential" + renders list |
| `potential/features/potential_pipeline/render/empty_list.py` | Drop `thread_id` parameter; edits `main_msg_id` (read via injected RedisTraineeSession or passed in by caller) |
| All Track A/B `enter_*_picker` handlers | Drop `thread_id`; render into `main_msg_id` |
| `potential/repositories/redis_potential_session.py` | Remove `save/get/clear_thread_id` + `msg_id` accessors. Keep `save/get_ui_state`, `unlink` |
| `libs/dev/redis_hooks.py` | Add `trainee:session:*` to `preserved_keys` so `active_tab` and `main_msg_id` survive dev reloads (replaces the `menu:*`-only preservation) |
| `main.py` | Drop the `setup_bot_info` topic mention if any; verify `auto_discover` still wires `potential_pipeline` |

## Files to create

| File | Purpose |
|------|---------|
| `libs/templates/main_keyboard.py` | `main_reply_keyboard(active_tab) -> ReplyKeyboardMarkup` — one-button keyboard with the OPPOSITE tab label. Pure presentation |
| `call_bot/services/main_message_service.py` | `MainMessageService` thin coordinator — `render_main(bot, telegram_id, *, active_tab, content_text, content_kb)` writes to `main_msg_id` + re-sends reply-keyboard ONLY when active_tab changed |
| `call_bot/providers/main_message.py` | `MainMessageServiceProvider` — REQUEST scope, `MainMessageService(RedisTraineeSession, Bot)` with `__slots__` |
| `call_bot/features/trainee/handlers/tab_switch.py` | Handler: `F.text.in_({"💎 Потенциальные", "💎 Potensial"})` → flip → render candidate list (page + filter from `RedisPotentialSession.get_ui_state`). Lives in trainee router because the trigger ARRIVES on the trainee root |
| `potential/features/potential_pipeline/handlers/tab_switch.py` | Handler: `F.text.in_({"📞 Обзвон", "📞 Qo'ng'iroqlar"})` → flip → render contact-card or batch (depending on `current_contact_id`). Lives in potential router because the trigger ARRIVES while the trainee is in the "potential" tab |

## Spec / rules updates (MANDATORY per rule 1.1)

- `docs/potential/architecture.md` — rewrite §6 "Topics" → "Tabs"; update §17 (mark S5b DONE on completion); remove all `PotentialTopicService` references; document `active_tab` + `main_msg_id` Redis layout.
- `docs/potential/main-card.md`, `potential-list-ui.md`, `period-flow.md`, `analyses-flow.md`, `other-flow.md`, `final-flow.md`, `archive-flow.md`, `callback-flow.md`, `history.md` — replace any "topic" wording with "tab"; verify no flow assumes thread isolation.
- `docs/potential/db-schema.md` — verify (no topic mention expected).
- `docs/call/trainee/call.md` — drop "📞 Обзвон topic" mentions; describe the tab.
- `.claude/rules/middleware.md` — remove §18 (TopicFilter), rewrite §19 security checklist (drop topic-filter row, keep `PrivateChatFilter` + `ManagerAccessMiddleware`); add new row for tab-switch handler scope.
- `.claude/rules/handlers.md` — rewrite §28-31 (trainee /start two-topic flow, disposition triggers topic creation, webapp endpoint topic ensure) for the new tab model; remove §32 (potential /start handler) — replaced by tab-switch handler.
- `.claude/rules/dependency-injection.md` — drop §17-21 (TopicService providers); add `MainMessageServiceProvider` entry.
- `.claude/rules/project-structure.md` — remove `libs/telegram/topics.py`, `libs/telegram/protocols.py`, `*_topic_service.py`, `topic_service.py` providers, onboarding handler/templates; add `main_keyboard.py` + main-message coordinator + tab handlers + tab_switch.py files.
- `.claude/rules/dev-setup.md` — remove "Threaded Mode in BotFather" requirement.
- `.claude/rules/main.md` — drop potential topic creation in lifespan section; clarify that `auto_discover` still runs in lifespan.
- `.claude/rules/templates.md` — drop §11 mention of `topic_title()`.
- `CLAUDE.md` — potential pipeline section: remove topic-related sentences, mention single-chat tab UX.
- `development-plan.md` — Phase S5b marked DONE; Phases S6 / S7 must be re-read and updated to reference `main_msg_id` and tab handlers instead of topic threads.

---

## Tasks

### Task 1 — Add Redis accessors for `active_tab` / `main_msg_id` / `current_contact_id`

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Test: `tests/call_bot/repositories/test_redis_session.py`

**Concept:** before any handler can use the new state, the repository methods must exist + persist correctly. Leftmost step in TDD chain.

- [ ] **Step 1: Write the failing test**

```python
async def test_save_get_active_tab(test_redis: Redis) -> None:
    session = RedisTraineeSession(test_redis)
    await session.save_active_tab(123, "obzvon")
    assert await session.get_active_tab(123) == "obzvon"
    await session.save_active_tab(123, "potential")
    assert await session.get_active_tab(123) == "potential"


async def test_get_active_tab_missing_returns_none(test_redis: Redis) -> None:
    session = RedisTraineeSession(test_redis)
    assert await session.get_active_tab(999) is None


async def test_save_get_main_msg_id(test_redis: Redis) -> None:
    session = RedisTraineeSession(test_redis)
    await session.save_main_msg_id(123, 4242)
    assert await session.get_main_msg_id(123) == 4242


async def test_save_get_current_contact_id(test_redis: Redis) -> None:
    session = RedisTraineeSession(test_redis)
    assert await session.get_current_contact_id(123) is None
    await session.save_current_contact_id(123, 17)
    assert await session.get_current_contact_id(123) == 17
    await session.save_current_contact_id(123, None)
    assert await session.get_current_contact_id(123) is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/repositories/test_redis_session.py::test_save_get_active_tab -v`
Expected: FAIL with `AttributeError: 'RedisTraineeSession' object has no attribute 'save_active_tab'`

- [ ] **Step 3: Implement accessors**

Add to `call_bot/repositories/redis_session.py`:

```python
async def save_active_tab(
    self, telegram_id: int, tab: Literal["obzvon", "potential"]
) -> None:
    await self._redis.hset(self._key(telegram_id), "active_tab", tab)
    logger.debug("active_tab_saved", telegram_id=telegram_id, tab=tab)

async def get_active_tab(self, telegram_id: int) -> Literal["obzvon", "potential"] | None:
    raw: str | None = await self._redis.hget(self._key(telegram_id), "active_tab")  # type: ignore[misc]
    if raw is None:
        return None
    if raw not in {"obzvon", "potential"}:
        logger.warning("active_tab_invalid", telegram_id=telegram_id, raw=raw)
        return None
    return raw  # type: ignore[return-value]

async def save_main_msg_id(self, telegram_id: int, msg_id: int) -> None:
    await self._redis.hset(self._key(telegram_id), "main_msg_id", str(msg_id))
    logger.debug("main_msg_id_saved", telegram_id=telegram_id, msg_id=msg_id)

async def get_main_msg_id(self, telegram_id: int) -> int | None:
    raw: str | None = await self._redis.hget(self._key(telegram_id), "main_msg_id")  # type: ignore[misc]
    return int(raw) if raw is not None else None

async def save_current_contact_id(
    self, telegram_id: int, contact_id: int | None
) -> None:
    if contact_id is None:
        await self._redis.hdel(self._key(telegram_id), "current_contact_id")
    else:
        await self._redis.hset(
            self._key(telegram_id), "current_contact_id", str(contact_id)
        )
    logger.debug(
        "current_contact_id_saved",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )

async def get_current_contact_id(self, telegram_id: int) -> int | None:
    raw: str | None = await self._redis.hget(
        self._key(telegram_id), "current_contact_id"
    )  # type: ignore[misc]
    return int(raw) if raw is not None else None

async def save_keyboard_anchor_msg_id(self, telegram_id: int, msg_id: int) -> None:
    """Track the last keyboard-anchor message so the next tab-switch can delete it."""
    await self._redis.hset(
        self._key(telegram_id), "keyboard_anchor_msg_id", str(msg_id)
    )

async def get_keyboard_anchor_msg_id(self, telegram_id: int) -> int | None:
    raw: str | None = await self._redis.hget(
        self._key(telegram_id), "keyboard_anchor_msg_id"
    )  # type: ignore[misc]
    return int(raw) if raw is not None else None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/repositories/test_redis_session.py -v`
Expected: PASS (4 new tests pass; existing tests untouched).

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/redis_session.py tests/call_bot/repositories/test_redis_session.py
git commit -m "feat(S5b-01): add active_tab/main_msg_id/current_contact_id accessors to RedisTraineeSession"
```

---

### Task 2 — Drop call-topic + onboarding accessors from `RedisTraineeSession`

**Files:**
- Modify: `call_bot/repositories/redis_session.py`
- Test: `tests/call_bot/repositories/test_redis_session.py`

**Concept:** delete now-orphan accessors (`save/get_call_topic_thread_id`, `save/get_onboarding_step`, `track/get/clear_msg_ids`, `save/get_msg_id` — last is renamed to `main_msg_id` in Task 1's accessors).

- [ ] **Step 1: Write the failing test (asserts removal — call signature absent)**

```python
def test_redis_trainee_session_does_not_expose_call_topic_or_onboarding() -> None:
    forbidden = {
        "save_call_topic_thread_id",
        "get_call_topic_thread_id",
        "save_onboarding_step",
        "get_onboarding_step",
        "track_msg_id",
        "get_msg_ids",
        "clear_msg_ids",
        "save_msg_id",
        "get_msg_id",
    }
    public = {n for n in dir(RedisTraineeSession) if not n.startswith("_")}
    leaked = forbidden & public
    assert not leaked, f"these accessors must be removed in S5b: {leaked}"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/repositories/test_redis_session.py::test_redis_trainee_session_does_not_expose_call_topic_or_onboarding -v`
Expected: FAIL with `AssertionError: these accessors must be removed in S5b: {...}`

- [ ] **Step 3: Delete the accessors**

In `call_bot/repositories/redis_session.py`, delete every method named in the `forbidden` set. Update `reset_keep_cursor` to drop the `msg_id`/`onboarding_step` field-list (only `batch` remains in that hdel).

```python
async def reset_keep_cursor(self, telegram_id: int) -> None:
    """Reset session but preserve last_contact_id, active_tab, main_msg_id, current_contact_id."""
    await self._redis.hdel(self._key(telegram_id), "batch")
    logger.info("session_reset_keep_cursor", telegram_id=telegram_id)
```

- [ ] **Step 4: Run full repo tests to verify nothing else broke**

Run: `pytest tests/call_bot/repositories/test_redis_session.py -v`
Expected: PASS (the removal-assertion test passes; pre-existing tests for `save_batch` / `get_last_contact_id` / `reset` / `reset_keep_cursor` still pass).

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/redis_session.py tests/call_bot/repositories/test_redis_session.py
git commit -m "refactor(S5b-02): remove call-topic + onboarding accessors from RedisTraineeSession"
```

---

### Task 3 — Add `main_reply_keyboard()` template factory

**Files:**
- Create: `libs/templates/main_keyboard.py`
- Test: `tests/libs/templates/test_main_keyboard.py`

**Concept:** pure presentation factory for the persistent reply-keyboard. Returns a one-button keyboard with the OPPOSITE tab label. RU + UZ via `_t`.

- [ ] **Step 1: Write the failing test**

```python
import pytest
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from libs.i18n import _lang_var
from libs.templates.main_keyboard import main_reply_keyboard


def test_obzvon_active_shows_potentialnye_button() -> None:
    _lang_var.set("ru")
    kb = main_reply_keyboard("obzvon")
    assert isinstance(kb, ReplyKeyboardMarkup)
    assert kb.is_persistent is True
    assert kb.resize_keyboard is True
    assert kb.keyboard == [[KeyboardButton(text="💎 Потенциальные")]]


def test_potential_active_shows_obzvon_button() -> None:
    _lang_var.set("ru")
    kb = main_reply_keyboard("potential")
    assert kb.keyboard == [[KeyboardButton(text="📞 Обзвон")]]


def test_uz_branch() -> None:
    _lang_var.set("uz")
    assert main_reply_keyboard("obzvon").keyboard == [[KeyboardButton(text="💎 Potensial")]]
    assert main_reply_keyboard("potential").keyboard == [[KeyboardButton(text="📞 Qo'ng'iroqlar")]]


@pytest.mark.parametrize("active_tab", ["obzvon", "potential"])
def test_keyboard_is_one_button(active_tab: str) -> None:
    _lang_var.set("ru")
    kb = main_reply_keyboard(active_tab)  # type: ignore[arg-type]
    assert len(kb.keyboard) == 1
    assert len(kb.keyboard[0]) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/libs/templates/test_main_keyboard.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'libs.templates.main_keyboard'`

- [ ] **Step 3: Create the file**

`libs/templates/main_keyboard.py`:

```python
"""Reply-keyboard factory for the single-chat tab UX (Phase S5b)."""

from __future__ import annotations

from typing import Final, Literal

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from libs.i18n import _t

# Stored in Redis as the single source of truth — DB string, NOT bilingual.
type ActiveTab = Literal["obzvon", "potential"]

# Module-level constants (python-performance §1) — avoid per-call allocation.
_OBZVON_RU: Final[str] = "📞 Обзвон"
_OBZVON_UZ: Final[str] = "📞 Qo'ng'iroqlar"
_POTENTIAL_RU: Final[str] = "💎 Потенциальные"
_POTENTIAL_UZ: Final[str] = "💎 Potensial"


def opposite_tab_label(active_tab: ActiveTab) -> str:
    """Returns the label for the OPPOSITE tab (the visible button = the action)."""
    if active_tab == "obzvon":
        return _t(ru=_POTENTIAL_RU, uz=_POTENTIAL_UZ)
    return _t(ru=_OBZVON_RU, uz=_OBZVON_UZ)


def all_tab_labels() -> frozenset[str]:
    """Return all 4 button labels (RU + UZ × both tabs) — used by F.text filters."""
    return frozenset({_OBZVON_RU, _OBZVON_UZ, _POTENTIAL_RU, _POTENTIAL_UZ})


def obzvon_labels() -> frozenset[str]:
    return frozenset({_OBZVON_RU, _OBZVON_UZ})


def potential_labels() -> frozenset[str]:
    return frozenset({_POTENTIAL_RU, _POTENTIAL_UZ})


def main_reply_keyboard(active_tab: ActiveTab) -> ReplyKeyboardMarkup:
    """Build a one-button persistent reply-keyboard showing the OPPOSITE tab."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=opposite_tab_label(active_tab))]],
        is_persistent=True,
        resize_keyboard=True,
    )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/libs/templates/test_main_keyboard.py -v`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add libs/templates/main_keyboard.py tests/libs/templates/test_main_keyboard.py
git commit -m "feat(S5b-03): add main_reply_keyboard factory with RU+UZ labels"
```

---

### Task 4 — Add `MainMessageService` coordinator

**Files:**
- Create: `call_bot/services/main_message_service.py`
- Create: `call_bot/providers/main_message.py`
- Test: `tests/call_bot/services/test_main_message_service.py`

**Concept:** thin coordinator owning "main message + reply-keyboard" semantics. ONLY used at tab-switch and on first `/start` install — feature renderers continue calling `_edit_message` directly. Avoids over-abstraction (KISS / patterns §1).

- [ ] **Step 1: Write the failing test**

```python
from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram import Bot

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService


@pytest.fixture
def session_mock() -> AsyncMock:
    s = AsyncMock(spec=RedisTraineeSession)
    s.get_active_tab = AsyncMock(return_value="obzvon")
    s.save_active_tab = AsyncMock()
    return s


@pytest.fixture
def bot_mock() -> MagicMock:
    b = MagicMock(spec=Bot)
    b.edit_message_text = AsyncMock()
    b.send_message = AsyncMock(return_value=MagicMock(message_id=999))
    return b


async def test_render_main_when_tab_unchanged_does_not_resend_keyboard(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    svc = MainMessageService(session_mock, bot_mock)
    await svc.render_main(123, active_tab="obzvon", main_msg_id=4242, content_text="x", content_kb=None)
    bot_mock.edit_message_text.assert_awaited_once()
    bot_mock.send_message.assert_not_awaited()  # tab unchanged → no resend
    session_mock.save_active_tab.assert_not_awaited()


async def test_render_main_when_tab_changed_resends_keyboard(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value="obzvon")
    svc = MainMessageService(session_mock, bot_mock)
    await svc.render_main(123, active_tab="potential", main_msg_id=4242, content_text="x", content_kb=None)
    bot_mock.edit_message_text.assert_awaited_once()
    bot_mock.send_message.assert_awaited_once()  # tab flipped → resend
    session_mock.save_active_tab.assert_awaited_once_with(123, "potential")


async def test_install_initial_keyboard_on_first_start(
    session_mock: AsyncMock, bot_mock: MagicMock
) -> None:
    session_mock.get_active_tab = AsyncMock(return_value=None)  # never set
    svc = MainMessageService(session_mock, bot_mock)
    await svc.install_initial_keyboard(123, content_text="hello", content_kb=None)
    # First /start: send the initial main message + reply-keyboard, save msg_id
    bot_mock.send_message.assert_awaited_once()
    session_mock.save_main_msg_id.assert_awaited_once_with(123, 999)
    session_mock.save_active_tab.assert_awaited_once_with(123, "obzvon")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/services/test_main_message_service.py -v`
Expected: FAIL — module / class missing.

- [ ] **Step 3: Implement the service**

`call_bot/services/main_message_service.py`:

```python
"""Coordinator for the single main-message + persistent reply-keyboard (S5b).

TELEGRAM CONSTRAINT: a single message can attach EITHER InlineKeyboardMarkup
OR ReplyKeyboardMarkup, never both. `editMessageReplyMarkup` cannot set a
ReplyKeyboard (it's a chat-level, send-time-only attachment). Therefore:
- Main message = send with InlineKeyboardMarkup (carries the batch/card/list
  buttons), editable via `editMessageText` across the session.
- Keyboard anchor = separate message sent with ReplyKeyboardMarkup. Installs
  / replaces the chat-level reply-keyboard.

Previous anchor is deleted on every new anchor send, to keep the chat clean.
"""

from __future__ import annotations

import contextlib
from typing import Final

import structlog
from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
)
from aiogram.types import InlineKeyboardMarkup

from call_bot.repositories.redis_session import RedisTraineeSession
from libs.telegram.edit_message import edit_message
from libs.templates.main_keyboard import ActiveTab, main_reply_keyboard

logger = structlog.get_logger(__name__)

# Minimal text the keyboard-anchor message shows. Kept neutral so it doesn't
# clutter the chat with stale info after subsequent tab switches delete it.
_ANCHOR_TEXT: Final[str] = "☰"


class MainMessageService:
    """Owns the main-message + reply-keyboard contract."""

    _bot: Bot
    _session: RedisTraineeSession
    __slots__ = ("_bot", "_session")

    def __init__(self, session: RedisTraineeSession, bot: Bot) -> None:
        self._session = session
        self._bot = bot

    async def _install_anchor(self, telegram_id: int, active_tab: ActiveTab) -> None:
        """Send the anchor message with the new reply-keyboard; delete the previous anchor."""
        new_anchor = await self._bot.send_message(
            chat_id=telegram_id,
            text=_ANCHOR_TEXT,
            reply_markup=main_reply_keyboard(active_tab),
        )
        prev_anchor = await self._session.get_keyboard_anchor_msg_id(telegram_id)
        if prev_anchor is not None:
            # Narrow suppression: only "message already gone" states.
            # TelegramNetworkError / TelegramServerError propagate — they're real transients.
            with contextlib.suppress(
                TelegramBadRequest, TelegramNotFound, TelegramForbiddenError
            ):
                await self._bot.delete_message(telegram_id, prev_anchor)
        await self._session.save_keyboard_anchor_msg_id(telegram_id, new_anchor.message_id)

    async def render_main(
        self,
        telegram_id: int,
        *,
        active_tab: ActiveTab,
        main_msg_id: int,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> None:
        """Edit the main message and (only on tab change) re-install the anchor."""
        await edit_message(
            self._bot,
            chat_id=telegram_id,
            message_id=main_msg_id,
            text=content_text,
            reply_markup=content_kb,
        )

        prev_tab = await self._session.get_active_tab(telegram_id)
        if prev_tab == active_tab:
            return

        await self._install_anchor(telegram_id, active_tab)
        await self._session.save_active_tab(telegram_id, active_tab)
        logger.info(
            "active_tab_flipped",
            telegram_id=telegram_id,
            from_tab=prev_tab,
            to_tab=active_tab,
        )

    async def install_initial_keyboard(
        self,
        telegram_id: int,
        *,
        content_text: str,
        content_kb: InlineKeyboardMarkup | None,
    ) -> int:
        """First-/start: send keyboard anchor + main message, save ids, default active_tab=obzvon."""
        await self._install_anchor(telegram_id, "obzvon")
        main_msg = await self._bot.send_message(
            chat_id=telegram_id,
            text=content_text,
            reply_markup=content_kb,
        )
        await self._session.save_main_msg_id(telegram_id, main_msg.message_id)
        await self._session.save_active_tab(telegram_id, "obzvon")
        return main_msg.message_id
```

`call_bot/providers/main_message.py`:

```python
"""Dishka provider for MainMessageService."""

from __future__ import annotations

from aiogram import Bot
from dishka import Provider, Scope, provide

from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.main_message_service import MainMessageService


class MainMessageServiceProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def main_message_service(
        self, session: RedisTraineeSession, bot: Bot
    ) -> MainMessageService:
        return MainMessageService(session, bot)
```

Register in `call_bot/providers/__init__.py::get_all_providers` (auto-discovered already if file is in providers/ dir — confirm convention).

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/services/test_main_message_service.py -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/main_message_service.py call_bot/providers/main_message.py tests/call_bot/services/test_main_message_service.py
git commit -m "feat(S5b-04): add MainMessageService coordinator + provider"
```

---

### Task 5 — Extract `WebhookCardRenderer` + webhook handlers gain active-tab filter

**Files:**
- Create: `call_bot/services/webhook_card_renderer.py` — `WebhookCardRenderer` wrapping conditional-render logic
- Create: `call_bot/providers/webhook_card_renderer.py` — `WebhookCardRendererProvider` (REQUEST scope)
- Modify: `call_bot/api/routes/call_end.py` (drop `_render_card_best_effort`, inject coordinator)
- Modify: `call_bot/api/routes/call_answer.py` (same)
- Test: `tests/call_bot/services/test_webhook_card_renderer.py` (NEW, 4 tests)
- Test: `tests/call_bot/api/routes/test_call_end.py` (update fixtures, add active-tab tests)
- Test: `tests/call_bot/api/routes/test_call_answer.py` (same)

**Concept:** unconditional state write to `RedisCallState`; render only when `active_tab == "obzvon"` AND `current_contact_id == webhook.contact_id`. **DI-count discipline (handlers.md §2):** injecting `RedisTraineeSession` DIRECTLY into webhook handlers would push them to 6 deps (over the 5-cap). Instead, extract a `WebhookCardRenderer` service that owns `(card_fetcher, bot, trainee_session, settings)` and exposes a single `render_if_active(telegram_id, contact_id)` method. Webhook handlers gain ONE dep (the coordinator) and drop the ones the coordinator now owns (`card_fetcher, bot, settings`).

- [ ] **Step 1: Write the failing test**

```python
# In test_call_end.py
async def test_render_skipped_when_active_tab_is_potential(
    handle_call_end_setup: ..., session: RedisTraineeSession,
) -> None:
    await session.save_active_tab(TELEGRAM_ID, "potential")
    await session.save_current_contact_id(TELEGRAM_ID, CONTACT_ID)

    # Run handler with payload(state=ANSWER, cause=16) ...
    # Assert: card_fetcher NOT called, render_card NOT called.
    # Assert: call_state.set_result WAS called (state still persisted).


async def test_render_skipped_when_current_contact_differs(
    handle_call_end_setup: ..., session: RedisTraineeSession,
) -> None:
    await session.save_active_tab(TELEGRAM_ID, "obzvon")
    await session.save_current_contact_id(TELEGRAM_ID, OTHER_CONTACT_ID)

    # Run handler with payload(contact_id=CONTACT_ID, ...)
    # Assert: render NOT called; state still persisted.


async def test_render_runs_when_active_tab_obzvon_and_current_contact_matches(
    handle_call_end_setup: ..., session: RedisTraineeSession,
) -> None:
    await session.save_active_tab(TELEGRAM_ID, "obzvon")
    await session.save_current_contact_id(TELEGRAM_ID, CONTACT_ID)

    # Run handler.
    # Assert: render_card called once.
```

- [ ] **Step 2: Run tests to verify they fail**

Expected: handler still calls render unconditionally → assertions fail.

- [ ] **Step 3a: Add single-HMGET accessor on `RedisTraineeSession`**

```python
async def get_active_tab_and_current_contact(
    self, telegram_id: int
) -> tuple[ActiveTab | None, int | None]:
    """Single HMGET — used by webhook to decide whether to render."""
    raw = await self._redis.hmget(
        self._key(telegram_id), "active_tab", "current_contact_id"
    )
    tab_raw, contact_raw = raw[0], raw[1]
    tab: ActiveTab | None = tab_raw if tab_raw in {"obzvon", "potential"} else None  # type: ignore[assignment]
    contact_id = int(contact_raw) if contact_raw is not None else None
    return tab, contact_id
```

- [ ] **Step 3b: Create `WebhookCardRenderer` service**

`call_bot/services/webhook_card_renderer.py`:

```python
"""Coordinator for webhook-triggered card re-render (S5b)."""

from __future__ import annotations

import structlog
from aiogram import Bot

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.render_card import render_card
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from libs.config import Settings
from libs.i18n import _lang_var

logger = structlog.get_logger(__name__)


class WebhookCardRenderer:
    _bot: Bot
    _card_fetcher: CardDataFetcher
    _session: RedisTraineeSession
    _settings: Settings
    """Render the contact card after a webhook, but ONLY when the trainee is
    actively viewing this contact's card. Otherwise skip — state has been
    persisted to RedisCallState; the next card fetch will pick it up.
    """

    __slots__ = ("_bot", "_card_fetcher", "_session", "_settings")

    def __init__(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
    ) -> None:
        self._card_fetcher = card_fetcher
        self._bot = bot
        self._session = trainee_session
        self._settings = settings

    async def render_if_active(self, telegram_id: int, contact_id: int) -> None:
        """No-op when trainee is in the potential tab or viewing a different contact."""
        active_tab, current = await self._session.get_active_tab_and_current_contact(
            telegram_id
        )
        if active_tab != "obzvon" or current != contact_id:
            logger.info(
                "webhook_render_skipped_inactive",
                telegram_id=telegram_id,
                contact_id=contact_id,
                active_tab=active_tab,
                current_contact_id=current,
            )
            return

        try:
            data = await self._card_fetcher.get_card_data(telegram_id, contact_id)
        except* ContactNotFoundError:
            logger.warning(
                "webhook_contact_not_found",
                contact_id=contact_id,
                telegram_id=telegram_id,
            )
            return

        _lang_var.set(data.call_state.lang)
        await render_card(
            self._bot,
            telegram_id,
            data,
            webapp_url=self._settings.call.webapp_url,
        )
```

Provider at `call_bot/providers/webhook_card_renderer.py`:

```python
from dishka import Provider, Scope, provide

from aiogram import Bot
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher
from call_bot.services.webhook_card_renderer import WebhookCardRenderer
from libs.config import Settings


class WebhookCardRendererProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def webhook_card_renderer(
        self,
        card_fetcher: CardDataFetcher,
        bot: Bot,
        trainee_session: RedisTraineeSession,
        settings: Settings,
    ) -> WebhookCardRenderer:
        return WebhookCardRenderer(card_fetcher, bot, trainee_session, settings)
```

- [ ] **Step 3c: Wire webhook handlers**

In `call_bot/api/routes/call_end.py`:

```python
async def handle_call_end(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    call_marker: ContactCallMarker,
    renderer: WebhookCardRenderer,
) -> Response:
    # ... meta parsing + state write + mark_called + alerts (unchanged) ...
    await renderer.render_if_active(telegram_id, contact_id)
    return Response(status_code=200)
```

Same change in `call_answer.py` (the 10s timeout wrapping moves INTO the renderer: `async with asyncio.timeout(10): ...`).


async def handle_call_end(
    payload: CallEndPayload,
    *,
    call_state: RedisCallState,
    card_fetcher: CardDataFetcher,
    bot: Bot,
    call_marker: ContactCallMarker,
    settings: Settings,
    trainee_session: RedisTraineeSession,
) -> Response:
    # ... existing meta parsing + state write + mark_called + alerts ...
    if await _should_render_card(
        session=trainee_session, telegram_id=telegram_id, contact_id=contact_id
    ):
        await _render_card_best_effort(...)
    else:
        logger.info(
            "webhook_render_skipped_inactive_tab_or_contact",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
    return Response(status_code=200)
```

Update `__init__.py` route binding (add `RedisTraineeSession` `FromDishka` arg).

Same change in `call_answer.py`.

- [ ] **Step 4: Run tests**

Expected: 3 new tests pass + existing tests still pass (existing tests need updating to set active_tab="obzvon" + current_contact_id).

- [ ] **Step 5: Commit**

```bash
git add call_bot/api/routes/call_end.py call_bot/api/routes/call_answer.py tests/call_bot/api/routes/
git commit -m "feat(S5b-05): webhook renders only when trainee is in obzvon tab with this contact open"
```

---

### Task 6 — Replace trainee `/start` onboarding cascade with direct batch render + reply-keyboard

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py`
- Test: `tests/call_bot/features/trainee/handlers/test_start.py`

**Concept:** `/start` → reconcile → reset_keep_cursor → load_batch → install initial main message with reply-keyboard. No onboarding. Empty-state placeholder if no free contacts.

- [ ] **Step 1: Write the failing test**

```python
async def test_start_renders_batch_directly_without_onboarding(...) -> None:
    # Set up: trainee with new batch fetched.
    # Run /start.
    # Assert: bot.send_message called ONCE with reply_markup that is a ReplyKeyboardMarkup.
    # Assert: saved active_tab=obzvon, main_msg_id=<msg.message_id>.
    # Assert: NO call to OnboardingTemplates / send_onboarding (those classes are gone).
    # Assert: NO call to ensure_call_topic / ensure_potential_topic.


async def test_start_empty_state_when_no_free_contacts(...) -> None:
    # batch_service.load_batch returns None (BatchExhaustedError → None per existing handler contract).
    # Assert: bot.send_message called once with empty-state text + 🔄 Обновить inline button + reply-keyboard.


async def test_repeated_start_idempotent_refresh(...) -> None:
    # Run /start twice.
    # Assert: same chat receives the (potentially edited) main message; old main_msg_id deletes/edits accordingly.
    # Assert: keyboard NOT sent twice (already installed; tab unchanged).
```

- [ ] **Step 2: Run test to verify it fails**

Expected: existing handler still calls `send_onboarding` etc.

- [ ] **Step 3: Rewrite `cmd_start`**

```python
@router.message(CommandStart())
@inject
async def cmd_start(
    message: Message,
    trainee_session: FromDishka[RedisTraineeSession],
    batch_service: FromDishka[BatchFetcher],
    main_msg_service: FromDishka[MainMessageService],
    settings: FromDishka[Settings],
) -> None:
    assert message.from_user is not None
    assert message.bot is not None
    telegram_id = message.from_user.id

    # Drop the old main message if present.
    old_msg_id = await trainee_session.get_main_msg_id(telegram_id)
    if old_msg_id is not None:
        with contextlib.suppress(
            TelegramBadRequest, TelegramNotFound, TelegramForbiddenError
        ):
            await message.bot.delete_message(telegram_id, old_msg_id)

    await batch_service.reconcile(telegram_id)
    await trainee_session.reset_keep_cursor(telegram_id)
    await trainee_session.save_current_contact_id(telegram_id, None)

    batch = await batch_service.load_batch(telegram_id)
    if batch is None:
        text, kb = format_empty_batch_message()  # NEW pure helper in templates
    else:
        states = await batch_service.fetch_states(telegram_id, batch)  # see Task 9
        text, flags = format_batch_text(batch, states)
        kb = build_batch_keyboard(
            batch, states, flags.all_processed, webapp_url=settings.call.webapp_url
        )

    main_msg_id = await main_msg_service.install_initial_keyboard(
        telegram_id, content_text=text, content_kb=kb
    )
    logger.info("trainee_started", telegram_id=telegram_id, main_msg_id=main_msg_id)
```

- [ ] **Step 4: Run tests**

Expected: 3 new tests pass.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/start.py tests/call_bot/features/trainee/handlers/test_start.py
git commit -m "refactor(S5b-06): /start renders batch list directly with reply-keyboard, no onboarding"
```

---

### Task 7 — Tab-switch handler in POTENTIAL router (`💎 Потенциальные`)

**Files:**
- Create: `potential/features/potential_pipeline/handlers/tab_switch_to_potential.py`
- Modify: `potential/features/potential_pipeline/handlers/__init__.py` (register)
- Test: `tests/potential/features/potential_pipeline/handlers/test_tab_switch_to_potential.py`

**Concept:** trainee taps `💎 Потенциальные` (visible while in `obzvon` tab). The handler attaches to the POTENTIAL router because the user is switching INTO the potential surface — the rendering code (candidate list) lives in `potential/`. This avoids `call_bot` → `potential` cross-imports. → flip to "potential" → render candidate list (page + filter from `RedisPotentialSession.get_ui_state`) → re-send keyboard now showing `📞 Обзвон`.

**Architectural note:** routing-order regression — both routers (trainee + potential_pipeline) now receive ALL private-DM messages (TopicFilter is gone). Aiogram dispatches in registration order. Trainee router never matches `F.text.in_(potential_labels())`, and potential router never matches `F.text.in_(obzvon_labels())`, so the disjoint label sets eliminate ambiguity. **Test:** add `test_tab_text_routing_does_not_collide` asserting that sending `💎 Потенциальные` while in obzvon FSM state does NOT match any trainee handler.

- [ ] **Step 1: Write the failing test**

```python
async def test_tab_switch_to_potential_flips_state_and_renders_list(...) -> None:
    await trainee_session.save_active_tab(TID, "obzvon")
    await trainee_session.save_main_msg_id(TID, 4242)
    await pot_session.save_ui_state(TID, page=2, filter_key="OVERDUE", opened_contact_id=999)

    # Send Message(text="💎 Потенциальные").
    # Assert: list_fetcher.fetch_page(TID, filter_=OVERDUE, page=2) called.
    # Assert: bot.edit_message_text called with main_msg_id=4242.
    # Assert: trainee_session.save_active_tab(TID, "potential") called.
    # Assert: bot.send_message called with reply-keyboard showing "📞 Обзвон".


async def test_tab_switch_to_potential_uz_label_works(...) -> None:
    # F.text="💎 Potensial" → same handler fires.


async def test_tab_switch_to_potential_does_not_restore_opened_contact(...) -> None:
    # opened_contact_id=999 in pot session. After tab switch: still on the LIST, not contact 999's card.
    # Assert: render of candidate-list, NOT card_service.fetch_card.
```

- [ ] **Step 2: Run tests, verify failure (file does not exist).**

- [ ] **Step 3: Implement the handler**

```python
"""Tab-switch handler: trainee taps 💎 Потенциальные → switch to potential surface."""
# potential/features/potential_pipeline/handlers/tab_switch_to_potential.py

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.redis_session import RedisTraineeSession  # cross-package import: trainee's session is the canonical store for active_tab/main_msg_id (Layer note in §"Layered-architecture decisions")
from call_bot.services.main_message_service import MainMessageService
from libs.templates.main_keyboard import potential_labels
from potential.features.potential_pipeline.render.list_view import (
    build_list_text, build_list_keyboard,
)
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import ListPageFetcher

logger = structlog.get_logger(__name__)


def create_tab_switch_to_potential_router() -> Router:
    router = Router(name="potential_tab_switch_to_potential")

    @router.message(F.text.in_(potential_labels()))
    @inject
    async def on_switch(
        message: Message,
        trainee_session: FromDishka[RedisTraineeSession],
        pot_session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
    ) -> None:
        assert message.from_user is not None
        tid = message.from_user.id
        main_msg_id = await trainee_session.get_main_msg_id(tid)
        if main_msg_id is None:
            logger.warning("tab_switch_no_main_msg", telegram_id=tid)
            return

        ui = await pot_session.get_ui_state(tid)
        page_data = await list_fetcher.fetch_page(
            tid, filter_=ui["filter"], page=max(ui["page"], 1)
        )
        text = build_list_text(page_data)
        kb = build_list_keyboard(page_data)

        await main_msg.render_main(
            tid,
            active_tab="potential",
            main_msg_id=main_msg_id,
            content_text=text,
            content_kb=kb,
        )
        logger.info("tab_switched_to_potential", telegram_id=tid)

    return router
```

Register in `potential/features/potential_pipeline/handlers/__init__.py::register_all`.

- [ ] **Step 4: Run tests**

Expected: 3 tests pass.

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/tab_switch.py call_bot/features/trainee/handlers/__init__.py tests/call_bot/features/trainee/handlers/test_tab_switch.py
git commit -m "feat(S5b-07): trainee tab-switch handler renders potential list on '💎 Потенциальные' tap"
```

---

### Task 8 — Tab-switch handler in TRAINEE router (`📞 Обзвон`)

**Files:**
- Create: `call_bot/features/trainee/handlers/tab_switch_to_obzvon.py`
- Modify: `call_bot/features/trainee/handlers/__init__.py` (register)
- Test: `tests/call_bot/features/trainee/handlers/test_tab_switch_to_obzvon.py`

**Concept:** trainee taps `📞 Обзвон` (visible while in `potential` tab) → handler attaches to TRAINEE router because the user is switching INTO the trainee surface. → flip to "obzvon" → if `current_contact_id is not None`: render contact card (live state from `RedisCallState`); else render batch list. → re-send keyboard now showing `💎 Потенциальные`. NO cross-import to `potential/`.

- [ ] **Step 1: Write the failing test**

```python
async def test_tab_switch_to_obzvon_renders_contact_when_current_set(...) -> None:
    await trainee_session.save_active_tab(TID, "potential")
    await trainee_session.save_main_msg_id(TID, 4242)
    await trainee_session.save_current_contact_id(TID, 17)

    # Run.
    # Assert: card_fetcher.get_card_data(TID, 17) called → render_card.


async def test_tab_switch_to_obzvon_renders_batch_when_no_current_contact(...) -> None:
    await trainee_session.save_current_contact_id(TID, None)

    # Run.
    # Assert: batch_service.fetch_batch_states(...) → render_batch_list.


async def test_tab_switch_to_obzvon_uz_label_works(...) -> None:
    # F.text="📞 Qo'ng'iroqlar" fires same handler.
```

- [ ] **Step 2-5: Implement, test, commit (same shape as Task 7).**

---

### Task 9 — Add `BatchFetcher.fetch_states` for tab-switch use

**Files:**
- Modify: `call_bot/services/batch_service.py` (extract / promote a public state-fetcher)
- Modify: `call_bot/services/protocols.py` (`BatchFetcher` Protocol gains `fetch_states`)
- Test: `tests/call_bot/services/test_batch_service.py`

**Concept:** today, `format_batch_text` needs `dict[int, ContactState]`. The trainee-tab-switch handler needs the same. Promote whatever existing helper produces it (or add) to a public method on `BatchFetcher`.

- [ ] Standard TDD steps...

---

### Task 10 — Drop forum-topic creation from disposition + webapp

**Files:**
- Modify: `call_bot/services/disposition_service.py` (drop `_potential_topic` field)
- Modify: `call_bot/providers/disposition.py` (drop `PotentialTopicEnsurer` dep)
- Modify: `call_bot/api/routes/webapp/contact.py` (drop `_pending_topic_tasks`)
- Test: update `tests/call_bot/services/test_disposition_service.py` and `tests/call_bot/api/routes/webapp/test_contact.py`

**Concept:** topic-creation calls are now no-ops. Disposition only writes DB; webapp only writes DB.

- [ ] Standard TDD steps...

---

### Task 11 — Refactor potential pipeline router (drop TopicFilter, add tab-switch handler)

**Files:**
- Modify: `potential/features/potential_pipeline/__init__.py`
- Modify: `potential/features/potential_pipeline/handlers/__init__.py`
- Test: `tests/potential/features/potential_pipeline/test_setup.py`

**Concept:** `setup` no longer wires `TopicFilter`; gains tab-switch handler. Stays async (still resolves session for ContentFilter rules) OR becomes sync 0-arg if introspection allows — confirm during execution.

- [ ] Standard TDD steps...

---

### Task 12 — Drop `thread_id` parameters from potential pipeline render functions

**Files:**
- Modify: `potential/features/potential_pipeline/render/empty_list.py`
- Modify: `potential/features/potential_pipeline/render/list_view.py` (`fire_and_forget_list_render`)
- Modify: `potential/features/potential_pipeline/render/main_card.py` (`fire_and_forget_card_render`)
- Modify: `potential/features/potential_pipeline/render/sub_*.py` (4 sub-cards)
- Modify: ALL Track A/B handlers that pass `thread_id`
- Test: update affected test files

**Concept:** `message_thread_id` argument disappears from `bot.send_message` / `bot.edit_message_text` calls; messages now go to the root DM.

- [ ] Standard TDD steps (per-render-module increment to keep diffs reviewable).

---

### Task 13 — Drop `thread_id` from RedisPotentialSession + drop msg_id (folded into RedisTraineeSession.main_msg_id)

**Files:**
- Modify: `potential/repositories/redis_potential_session.py`
- Test: `tests/potential/repositories/test_redis_potential_session.py`

- [ ] Standard TDD steps...

---

### Task 14 — Delete topic services + providers + protocols + filter

**Files:**
- Delete: `libs/telegram/topics.py`
- Delete: `libs/telegram/protocols.py`
- Modify: `libs/telegram/filters.py` (drop `TopicFilter`)
- Delete: `call_bot/services/call_topic_service.py`
- Delete: `call_bot/providers/call_topic_service.py`
- Delete: `potential/services/topic_service.py`
- Delete: `potential/providers/topic_service.py`
- Modify: `potential/errors.py` (drop `TopicCreationError`)
- Modify: `potential/common/constants.py` (drop topic constants)
- Delete: `tests/libs/telegram/test_topics.py`
- Delete: `tests/call_bot/services/test_call_topic_service.py`
- Delete: `tests/potential/services/test_topic_service.py`
- Delete: `tests/potential/scenarios/test_s1b_disposition_creates_topic.py`
- Modify: `tests/libs/telegram/test_filters.py` (drop TopicFilter cases)

**Concept:** zero references should remain to these symbols anywhere in the production code. Run `git grep -E '(create_forum_topic|TopicFilter|TopicEnsurer|TopicService|topic_service|TopicCreationError|message_thread_id|thread_id)' call_bot/ potential/ libs/` and assert it's empty in production paths (test files allowed only if they test the legacy behavior is gone).

- [ ] Standard TDD steps.

---

### Task 15 — Delete onboarding handler + templates + tests

**Files:**
- Delete: `call_bot/features/trainee/handlers/onboarding.py`
- Delete: `call_bot/features/trainee/templates/onboarding.py`
- Modify: `call_bot/features/trainee/templates/__init__.py` (drop OnboardingTemplates re-export)
- Modify: `call_bot/features/trainee/handlers/__init__.py` (drop onboarding sub-router include)
- Modify: `call_bot/features/trainee/callbacks.py` — drop `next_step` / `understood` action handlers IF the action enum is restricted (or leave as orphan strings, since `TraineeAction` accepts free `str`)
- Delete tests for onboarding handlers + templates

- [ ] Standard TDD steps.

---

### Task 16 — Update `libs/dev/redis_hooks.py` to preserve session keys across dev reload

**Files:**
- Modify: `libs/dev/redis_hooks.py`
- Test: `tests/libs/dev/test_redis_hooks.py` (NEW or extended)

**Concept:** today the dev startup hook flushes Redis but only preserves `menu:*` keys. After flush, `call:session:{tid}` (the trainee session hash) is gone — `active_tab`, `main_msg_id`, and `current_contact_id` reset. This causes the very bug the user described (post-reload duplicate-tab placement). Fix: add `call:session:*` and `pot:session:*` to the preserve list.

**REAL prefix names (verified in source):**
- `call_bot/repositories/redis_session.py::_KEY_PREFIX = "call:session"` → keys are `call:session:{tid}`.
- `potential/repositories/redis_potential_session.py::_PREFIX = "pot:session"` → keys are `pot:session:{tid}`.
- DO NOT use `trainee:session:*` (does not exist).

```python
# libs/dev/redis_hooks.py
_PRESERVED_PATTERNS: Final[tuple[str, ...]] = (
    "menu:*",
    "call:session:*",
    "pot:session:*",
)


async def _save_preserved(redis: Redis) -> dict[str, str | dict[str, str]]:
    """Read all preserved keys + their values/hashes."""
    saved: dict[str, str | dict[str, str]] = {}
    for pattern in _PRESERVED_PATTERNS:
        async for key in redis.scan_iter(pattern):
            key_type = await redis.type(key)
            if key_type == "string":
                value = await redis.get(key)
                if value is not None:
                    saved[key] = value
            elif key_type == "hash":
                hash_value = await redis.hgetall(key)
                if hash_value:
                    saved[key] = hash_value
    return saved


async def _restore_preserved(redis: Redis, saved: dict[str, str | dict[str, str]]) -> None:
    for key, value in saved.items():
        if isinstance(value, dict):
            await redis.hset(key, mapping=value)
        else:
            await redis.set(key, value)
```

- [ ] **Step 1: Failing test**

```python
async def test_preserves_call_session_hashes_across_flush(test_redis: FakeRedis) -> None:
    await test_redis.hset("call:session:111", mapping={
        "active_tab": "obzvon",
        "main_msg_id": "4242",
        "current_contact_id": "17",
        "batch": "[1,2,3]",
    })
    await test_redis.set("menu:something", "x")

    saved = await _save_preserved(test_redis)
    await test_redis.flushdb()
    await _restore_preserved(test_redis, saved)

    assert await test_redis.hget("call:session:111", "active_tab") == "obzvon"
    assert await test_redis.hget("call:session:111", "main_msg_id") == "4242"
    assert await test_redis.hget("call:session:111", "current_contact_id") == "17"
    assert await test_redis.hget("call:session:111", "batch") == "[1,2,3]"
    assert await test_redis.get("menu:something") == "x"


async def test_does_not_preserve_unrelated_keys(test_redis: FakeRedis) -> None:
    await test_redis.set("foo:bar", "x")
    saved = await _save_preserved(test_redis)
    await test_redis.flushdb()
    await _restore_preserved(test_redis, saved)
    assert await test_redis.get("foo:bar") is None
```

- [ ] **Step 2-5: Implement, run, commit.**

---

### Task 17 — Wire feature setup updates in `__init__.py`s and discover

**Files:**
- Modify: `call_bot/features/trainee/__init__.py::setup` — drop `container` argument if no longer needed; reconfirm sync vs async via `inspect.signature` introspection in `discover_routers`
- Modify: `potential/features/potential_pipeline/__init__.py::setup` — same

- [ ] Standard TDD steps.

---

### Task 18 — Specs + rules updates

**Files:**
- `docs/potential/architecture.md` — rewrite §6 + §17
- `docs/potential/main-card.md`, `potential-list-ui.md`, `period-flow.md`, `analyses-flow.md`, `other-flow.md`, `final-flow.md`, `archive-flow.md`, `callback-flow.md`, `history.md` — replace topic → tab
- `docs/potential/db-schema.md` — verify
- `docs/call/trainee/call.md` — drop topic mentions
- `.claude/rules/middleware.md` — remove §18 (TopicFilter), update §19 security checklist
- `.claude/rules/handlers.md` — rewrite §28-32
- `.claude/rules/dependency-injection.md` — drop §17-21, add MainMessageServiceProvider entry
- `.claude/rules/project-structure.md` — full reconciliation
- `.claude/rules/dev-setup.md` — remove "Threaded Mode" requirement
- `.claude/rules/main.md` — drop topic creation references in lifespan
- `.claude/rules/templates.md` — drop §11 mention of `topic_title()`
- `CLAUDE.md` — potential pipeline section update
- `.claude/rules/development-plan.md` — Phase S5b marked DONE; re-read S6/S7 + update terminology

- [ ] Standard TDD steps (no test for documentation; verification = `git grep` for stale terms).

---

### Task 19 — Validation + post-work

- [ ] Run `pytest tests/call_bot/ tests/libs/ tests/potential/`. All green.
- [ ] `git grep -E '(create_forum_topic|TopicFilter|TopicEnsurer|TopicService|TopicCreationError|message_thread_id)' call_bot/ potential/ libs/ main.py` — empty in production code.
- [ ] Live test on dev: `/start`, taps, webhook delivery while in potential tab.
- [ ] Run `/lint`, fix.
- [ ] Run `/test-quality`, address findings.
- [ ] Run `/audit`, address findings.
- [ ] Manual 6-pass review (subagents disallowed by user instruction).
- [ ] `/commit` final.
- [ ] `/progress` update PROGRESS.md.

---

## Test plan summary

| Layer | What | Where |
|------|------|------|
| Repository | active_tab / main_msg_id / current_contact_id round-trip | `tests/call_bot/repositories/test_redis_session.py` |
| Repository | removed accessors no longer in dir() | `tests/call_bot/repositories/test_redis_session.py` |
| Template | RU + UZ for both tabs, persistent + resize flags | `tests/libs/templates/test_main_keyboard.py` |
| Service | MainMessageService — keyboard re-send only on tab change | `tests/call_bot/services/test_main_message_service.py` |
| Webhook | render skipped on potential tab / different contact | `tests/call_bot/api/routes/test_call_end.py`, `test_call_answer.py` |
| Webhook | state still persisted regardless of tab | same |
| Handler | `/start` renders batch directly + installs reply keyboard | `tests/call_bot/features/trainee/handlers/test_start.py` |
| Handler | tab-switch flips active_tab + renders correct surface | new `test_tab_switch.py` (call_bot + potential) |
| Handler | UZ label fires same handler | same |
| Scenario | full flow: /start → tab → switch back → contact open → call → tab away → tab back shows result | new `tests/call_bot/scenarios/test_s5b_tab_lifecycle.py` |
| Scenario | webhook race: state set while tab is potential, then switch to obzvon, contact open → render shows the result | same |
| Negative | redis hook preserves `trainee:session:*` after dev flush | `tests/libs/dev/test_redis_hooks.py` |
| Removal | `git grep` post-state for forbidden terms | manual check (Task 19) |

---

## Follow-up (out of S5b scope)

- **F1.** Fold `RedisPotentialSession` into `RedisTraineeSession` (single Redis key per trainee) — diff would balloon S5b; do as a separate cleanup phase.
- **F2.** Re-evaluate the `MainMessageService.install_initial_keyboard` 2-message-edit path (one `send_message` + one `edit_message_text`) — Telegram API does not allow attaching `ReplyKeyboardMarkup` AND `InlineKeyboardMarkup` simultaneously, so two writes are unavoidable for the first batch render. Optimization candidate ONLY if Telegram ships dual-keyboard attachment.
- **F3.** S6 + S7 plans must be re-read for stale "topic" / "thread_id" wording before they ship — flagged in Task 18.
- **F4.** Promote `RedisTraineeSession` to `libs/repositories/redis_trainee_session.py` (shared kernel) so `potential/` no longer reaches into `call_bot/repositories/` for shared infrastructure. Out of S5b scope; would balloon the diff.

---
