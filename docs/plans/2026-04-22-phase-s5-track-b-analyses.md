# Phase S5 — Track B: Analyses + Treatment + Retake — Implementation Plan

> **For agentic workers:** Per project rule 3.1.4 (no subagents for plan writing or execution). Read the full plan and execute inline in the main context, step-by-step. Steps use checkbox (`- [ ]`) syntax for tracking. After every task: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s) and commit.

**Goal:** Trainees can run the full Track B cycle (`🧪 Анализы → ✅ Пришла → verdict(ok|treatment|rejected) → [treatment cycle: 🧪 Пересдача / 📅 Продлить / ❌ Не лечилась]`) end-to-end. Main-card Track B line renders all 11 active + 4 closed states from `docs/potential/main-card.md §"Все состояния трека Б"`. Three new sub-cards (`Sub-analyses waiting`, `Sub-analyses waiting result`, `Sub-treatment`) wire 3–4 buttons each. Three `DatePickerFlow` instances + three `TextInputWithLLMFlow` instances plus two compound "text → date" two-stage flows (verdict-treatment, treatment-prolong) bolt to the S3 constructors. `compute_track_b` is upgraded from the S2 `EMPTY`-only stub into a full event-fold returning `ANALYSIS_ACTIVE / TREATMENT_ACTIVE / CLOSED_SUCCESS / CLOSED_NEGATIVE` plus all rendering data (appointment dates, retake flag, treatment description bilingual, extension counters, doctor note). `CardMode.REJECTED` (Mode 3) gets its first real rendering path — block + restricted keyboard `[✏️ Изменить] / [🗑 В архив (stub popup)] / [📜 История (stub popup)] / [◀ К списку]`. Mode-guard popups on `PotCard.PERIOD` / `PotCard.ANALYSES` / `PotCard.OTHER` callbacks block Track A/B/C actions when the contact is in Mode 2 / 3 / 5 (cached-keyboard edge case).

**Architecture:** Pure-function event sourcing — `compute_track_b(events, *, now) -> AnalysisTrackState` folds the contact's event log left-to-right (chronological, the order `CandidateEventsRepository.get_for_contact` returns) and returns a frozen dataclass carrying every field the renderer or the next handler needs (active event ids for `previous_event_id` chains, dates, overdue counters, retake flag, treatment bilingual description, extension counter, closed reason). Three new sub-cards (`sub_analyses_waiting.py` for appointment-before-submit; `sub_analyses_result.py` for submitted-awaiting-verdict; `sub_treatment.py` for active treatment) mirror S4's `sub_period.py` / `sub_coke.py` pattern — text builder + keyboard builder + `edit_message` + fire-and-forget with `_pending` task set + `add_done_callback`. Sub-card buttons fire a single new `TrackBSubAction(CallbackData)` class — its handlers either re-render (the `[◀ Назад]` back button), kick off a `DatePickerFlow` / `TextInputWithLLMFlow` constructor instance, or execute a two-stage compound flow. Each flow instance is built once via `create_*_router()` and registered under the existing `potential_pipeline` parent router via `register_all` (S4b contract).

**Scope boundaries (what S5 does NOT do):**
- **Archive flow body** — Mode 3's `[🗑 В архив]` button surfaces a dev-popup stub (same pattern as S2's disabled-action popup). Full archive flow including auto-criteria suggestions + PreconfirmTextInputFlow + `move_to_trash` RPC ships in **S6** (see `archive-flow.md`). The rejection reason is persisted to the `contact_rejected` event payload and will be read by S6 when the archive flow wires the "reuse doctor's reason" branch.
- **History sub-card** — `[📜 История]` click from Mode 3 surfaces the same dev-popup stub; real history render in **S7**.
- **Mode 3 `[↩️ В обзвон]`** — button is NOT shown in Mode 3 per `main-card.md §"Раскладка кнопок" → "🔴 Не подходит"` (врач запретил).
- **Columns `contacts.rejected_at`** — NOT added. S1b architectural decision (architecture §5.5, db/migrations/potential/001_init.sql comment) keeps only `pipeline_added_at` denormalized. Rejection status is derived from `CONTACT_REJECTED` events inside `compute_card_mode` (already implemented in S2). The spec line "Параллельно: `UPDATE contacts SET rejected_at = now()`" in `analyses-flow.md` + `db-schema.md §8` is stale — Task 22 removes it.
- **Track C cross-guards** — `PotCard.OTHER` mode-guard popup is added for consistency, but Track C itself stays a dev-popup stub until S6.
- **Analytics `analytics_translations` table** — `db-schema.md §"analytics_translations"` is future work (post-S7 reports). NOT used by S5. The `reason_ru` + `reason_uz` fields in event payload (written by `TextInputWithLLMFlow`) are sufficient for UI display.

**Layer contract (explicit):**
- `potential/services/track_state/analysis.py` — pure function only. Imports `datetime`, `potential.models.*`. NO side effects, no async, no I/O, no Telegram, no Redis. Signature `compute_track_b(events: Iterable[CandidateEvent], *, now: date) -> AnalysisTrackState`.
- `potential/features/potential_pipeline/render/sub_analyses_waiting.py`, `render/sub_analyses_result.py`, `render/sub_treatment.py`, `render/track_b_line.py` — presentation layer. Imports `aiogram`, `libs.telegram.edit_message`, `libs.i18n`, templates. NO DB, NO Telegram-side-effecting calls except `edit_message`.
- `potential/features/potential_pipeline/handlers/track_b/*.py` — thin handler files (≤5 DI deps each). Read `contact_id` from FSM state data, fetch `PotentialCardData` via `CardFetcher`, call `AnalysisService` / `EventWriter`, then `fire_and_forget_card_render` or sub-card render. NO business rules.
- `potential/services/analysis_service.py` — single class `AnalysisService` orchestrating Track B event append + payload construction. Takes `EventWriter` + `EventBulkWriter` Protocols. Telegram-free (primitives only).
- `AnalysisService` has 9 methods on a single domain (Track B event-write orchestration). This is **deliberately above** the `patterns.md §9` "7+ methods → God class" threshold, justified by: single responsibility, stateless pool-wrapper, zero shared mutable state, proportional to the domain (Track B = 3 sub-aggregates vs Track A's 2). Skill review §5 (patterns) revisits this with a forward-split plan if the class grows again in S6.

**Tech Stack:** Python 3.13+, aiogram 3.27+, `aiogram-calendar>=0.6.0,<0.8.0` (S3), `asyncpg` Pool with the existing `CandidateEventsRepository.append() / append_many() / complete_and_schedule()` methods (no repo additions), `RedisStorage` 7-day TTL FSM (S1b), `events_isolation` Dispatcher serialization (S1b), `pytest-asyncio` + `hypothesis` + `MockTelegramBot`, `LLMNormalizer` Protocol (S3) reused unchanged, Gemini `gemini-2.5-flash-lite` via `GeminiLLMNormalizer`.

---

## Design pattern decisions (skill alignment — `python-design-patterns`)

- **`compute_track_b` = pure function event-fold.** No class wrapper, no Protocol — direct import. Pure, deterministic, trivially testable. Same pattern as `compute_track_a`.
- **Closure-based Strategy** for every flow constructor — the `@inject` SAVE/CANCEL handlers in each flow parent router capture `bot`, `service`, `card_fetcher` lexically; no Strategy class.
- **ISP Protocols by use-case** (project rule `.claude/rules/architecture.md §11` overrides the skill's "Functions for single-method" Strategy default for consistency with S2/S3/S4). Seven Protocols on `AnalysisService` — `AnalysesAppointmentSaver`, `AnalysesRescheduler`, `AnalysisSubmissionMarker`, `AnalysesNoShowCanceller`, `AnalysisVerdictRecorder` (3 verdict methods on same Protocol), `TreatmentProlonger`, `TreatmentCanceller`. All resolve to the same `AnalysisService` via Dishka `AnyOf`, handlers see only their slice. Rationale for the ISP grouping: these are NOT Strategy-pattern (no algorithm swap); they're type-level use-case facades protecting the handler's public DI surface from over-injection. The skill's "Functions for single-method" anti-pattern applies to Strategy classes; ISP Protocols serve a different purpose (interface segregation, tested-mock narrowness).
- **`AnalysisVerdictRecorder` groups 3 methods** (`record_verdict_ok`, `record_verdict_treatment`, `record_verdict_rejected`) deliberately against strict one-method-per-Protocol ISP. Reason: all three are triggered from ONE trainee-facing sub-card ("sub-analyses-result") with 3 buttons; a single handler module (`verdict_*_flow.py` set) may share one resolver. Two Protocols can be defensibly merged when their usage sites are always co-located. If a future phase changes that — e.g., S6 routes `record_verdict_rejected` through an archive-flow orchestrator that does NOT touch the other two — split at that moment.
- **Enum + match dispatch** in `compute_track_b` event-fold — `match event.event_type: case ACTION_SCHEDULED ...`. Python 3.10+ structural matching over a closed `EventType` enum.
- **No State class** — `TrackStateKind` enum + match fold delivers the state-machine guarantees without a class hierarchy. Matches Track A pattern.
- **Closed frozen dataclasses** — `AnalysisTrackState` with all 18 fields is a single product type, not an inheritance tree. Renderer picks which fields to read via `state.kind` + `state.is_retake` + `state.submitted_at is not None` boolean guards. No ADT (Python lacks sum types; Protocol-of-variants is Overkill here).
- **Event-log Immutability** — no mutations on `CandidateEvent` instances (Pydantic `frozen=True`). Fold holds local mutable accumulators + returns `copy.replace(state, ...)` for post-fold fill-ins. No side effects.
- **Two-stage compound flow (NEW pattern in S5):** `verdict_treatment_flow.py` + `treatment_prolong_flow.py` are the first flows combining `TextInputWithLLMFlow` + `DatePickerFlow` stages. Pattern: consumer-owned SAVE handler on TextInputLLM stage stores `description_ru/uz/lang/normalized` in FSM data and transitions to the DatePicker StatesGroup; DatePicker SAVE handler reads FSM data and calls the transactional service method. No new `libs/flows/` abstraction — zero-new-abstraction rule (`.claude/rules/development-plan.md` §S4c hardening) combined with the design-patterns "three-before-abstracting" rule (we have 2 instances in S5; a third would trigger a `libs/flows/text_then_date.py` composite constructor).
- **Mode-guard popup helper** — `popup_if(callback_answer, condition, text)` (S2 `potential/common/popup.py`) is reused unchanged for cached-keyboard guard popups. No new helper, no Strategy class.

---

## Performance decisions (skill alignment — `python-performance`)

- **Module-level `Final[frozenset]` constants** — `_TRACK_B_SCHEDULED_KINDS = frozenset({"analysis", "treatment"})`, `_TRACK_B_REASON_CODES = frozenset({"no_show", "not_treated", "doctor_reject"})`, `_DD_MM_YYYY = "%d.%m.%Y"` — O(1) membership in `_is_track_b`; no per-call allocation.
- **Fold-local mutable accumulators** — `analysis_chain_ids: set[int]`, `treatment_chain_ids: set[int]`, `appointment_event_id: int | None`, etc. `set[int]` for O(1) `previous_event_id in chain` checks. Max ~10 items per contact.
- **`dataclass(frozen=True, slots=True)`** on `AnalysisTrackState`, `AnalysisService`, every new template class. 56B per instance vs 344B plain class.
- **`AnalysisService.__slots__ = ("_bulk", "_writer")`** — two deps, pool-wrapping, stateless.
- **`compute_track_b` returns immutable dataclass** — no mutation per render; handlers rebuild via `CardFetcher.fetch_card` (which runs contact+phones+events in parallel via S2's `asyncio.TaskGroup`).
- **`_pending_sub_analyses_waiting_renders: set[asyncio.Task]`** + `add_done_callback(_pending.discard)` per new render module. O(1) discard. Same pattern as S4's `_pending_sub_period_renders`.
- **`from datetime import timedelta` / `from copy import replace` at module top** — never inside hot-path fold body (skill anti-pattern §6 — local-variable lookup beats LOAD_GLOBAL+LOAD_ATTR).
- **String concatenation** — `"\n".join([...])` in `track_b_line.py` + sub-card text builders; never `+=` in loops.
- **Iterable consumption** — `compute_track_b` materializes `track_events = [e for e in events if _is_track_b(e)]` once at entry (needs length check + single-pass fold). No re-iteration.
- **Log at INFO only on state transition** — `AnalysisService` logs success events once per call, not per-event in the fold. `compute_track_b` has ZERO log calls inside the loop (called ≥1× per render; even DEBUG would be wasteful).
- **No new `lru_cache`** — track state isn't cached; each render recomputes from events (cheap, ≤50 events × microseconds).
- **Keyboard construction** — `InlineKeyboardMarkup(inline_keyboard=[[...], [...]])` built inline per render. No memoization (bilingual text can differ per call).
- **Local `lang` variable in render hot-paths** — each sub-card / track-b-line function MUST cache `lang = _lang_var.get()` once at function entry (LOAD_FAST vs repeated ContextVar.get() — ~50 ns saved per call, but more importantly avoids subtle bug where `_lang_var` changes mid-render if a ContextVar.reset() happens on a sibling task).
- **Dict payload construction** — always `{"kind": "analysis", ...}` LITERAL syntax (single BUILD_MAP opcode), never `dict(kind="analysis", ...)` (function-call overhead).
- **`@functools.cache` / `@lru_cache` intentionally NOT used in S5.** All Track B hot paths (compute_track_b, build_track_b_line, render) take dataclass-typed inputs — not hashable arg-wise, not worth cache-key computation. Pure functions + per-render re-computation is cheaper than cache-key hashing for <50-event folds.
- **Exception-handling performance** — every `try/except` we inherit is already zero-cost when no exception raises (CPython 3.11+ zero-cost try). S5 adds ZERO new try blocks, so no perf impact.
- **`dict[str, Any]` typing** for JSONB payload dicts in `AnalysisService` (consistent with S2/S3/S4). `dict[str, object]` would also work but mypy emits noisier errors on dict-item assignments of mixed str/int/bool/list values.

---

## Postgres decisions (skill alignment — `postgres-patterns`)

- **No new migrations.** S1b's `candidate_events` + indexes (`idx_events_contact_created_desc`, `idx_events_type`, `idx_events_reason_code`, `idx_events_created_by`) cover every Track B read path. No new column on `contacts` (rejected_at intentionally NOT added — see Scope boundaries).
- **All writes use `$1, $2` parameters** through the existing `CandidateEventsRepository.append() / append_many() / complete_and_schedule()`. `AnalysisService` constructs Python `dict` payloads only; asyncpg handles JSONB encoding via `_init_connection` codec (S1b).
- **Short transactions.** Two multi-write Track B paths: verdict-treatment (`ANALYSIS_RESULT` + `ACTION_SCHEDULED(kind=treatment)`) and verdict-rejected (`ANALYSIS_RESULT` + `CONTACT_REJECTED`). Both use `CandidateEventsRepository.append_many` (parameterized, generic 2-event txn). Short transactions; no external calls inside; LLM call finishes BEFORE `on_save` fires; card render is `fire_and_forget_card_render` AFTER write.
- **Use `append_many` not `complete_and_schedule`** — the `complete_and_schedule` method is parameterized but the parameter names (`completed_event_type`, `scheduled_event_type`) are misleading for our S5 use (ANALYSIS_RESULT + ACTION_SCHEDULED or ANALYSIS_RESULT + CONTACT_REJECTED — neither fits the "completion + scheduling" semantics baked into the name). Using the generic `append_many` avoids misnomer-driven readability drag. Out-of-scope rename `complete_and_schedule → append_transactional` noted as follow-up.
- **Indexes cover every Track B query path.** `get_for_contact(contact_id)` uses `idx_events_contact_created_desc`. `get_batch_for_contacts(contact_ids[])` uses leftmost prefix. `EventType`-filtered queries (S7 filter counts) use `idx_events_type`. Worst-case contact has ≤20 Track B events over full pipeline lifetime (initial + retake × 2 + treatment × 2); index scan + fold is microseconds.
- **No N+1 in handlers.** `CardFetcher.fetch_card` runs contact+phones+events in parallel (S2 TaskGroup). `AnalysisService` writes 1 or 2 events per call (2 via `append_many` transaction) — never inside a loop.
- **No `@stamina.retry` on DB writes** (`.claude/rules/database.md §4` — local asyncpg Pool handles reconnection).
- **Specific exception handling at boundary.** `asyncpg.ForeignKeyViolationError` propagates (archived-contact race, PM-S5-5). `TelegramErrorMiddleware` logs once.
- **Payload keys snake_case** — `appointment_date`, `submitted_at`, `verdict`, `doctor_note`, `end_date`, `is_retake`, `previous_treatment_event_id`, `added_description`, `reason_ru`, `reason_uz`, `original_lang`, `normalized_by_llm`. Matches `db-schema.md §"Типы событий"`.
- **JSONB codec auto-registered per connection** (S1b `libs/providers/infra.py::_init_connection`). `AnalysisService` writes plain `dict[str, Any]` payloads; asyncpg serializes transparently.
- **Isolation level — default READ COMMITTED is sufficient.** All Track B txns are INSERT-only (no read-then-write). No SERIALIZABLE needed. `events_isolation` (S1b) serializes parallel clicks per-FSM-key, so one trainee cannot race itself. Two different trainees on the same contact (concurrent re-assignment race, rare) would serialize at the row-level FK lock on `contacts.id` — acceptable; no retry loop added, no deadlock expected.
- **`append_many` row-loop vs `unnest`-single-INSERT — 2-row txn keeps row-loop.** Skill rule "Never INSERT in a loop" applies to unbounded batches (>10 rows). Our S5 use-case is exactly 2 rows per call (verdict_treatment + verdict_rejected). The existing `CandidateEventsRepository.append_many` loop inside `async with conn.transaction()` is idiomatic at 2 rows. Switch to `unnest(...)` would require packaging per-row `event_type` + `payload` into 4 parallel arrays — strictly more code for the same single round-trip. If S8+ introduces a >10-event batch operation, switch then.
- **Test cleanup — existing `cleanup_pg` fixture handles candidate_events FK cascade.** S1b's migration 001 declared `candidate_events.contact_id REFERENCES contacts(id) ON DELETE CASCADE` — deleting a test contact removes its events. No new cleanup code needed in S5 scenario tests. DB tests module-level `pytestmark = pytest.mark.xdist_group("call_bot_db")` (single worker, avoids cleanup races).
- **No partial indexes or GIN on `payload` added in S5.** Existing `idx_events_contact_created_desc (contact_id, created_at DESC)` serves every track-B read (`get_for_contact` scans ≤50 events per contact). GIN on `payload` / partial index `WHERE event_type='contact_rejected'` are S7 filter-category optimizations.
- **Schema change: NONE.** `ReasonCode.NO_SHOW / NOT_TREATED / DOCTOR_REJECT` are Python-side `StrEnum` values stored as TEXT in the `reason_code` payload field; no DB enum type, no CHECK constraint, no migration.

---

## Layered-architecture decisions (skill alignment — `python-layered-architecture`)

- **Pure layered pattern.** Handler (`features/potential_pipeline/handlers/track_b/*`) → Service (`AnalysisService`) → Repository (`CandidateEventsRepository` via `EventWriter` / `EventBulkWriter` Protocols). Dependencies always flow downward.
- **Service returns primitive / tuple**: `int` (event id) or `tuple[int, int]` (two event ids for transactional methods). `compute_track_b` returns frozen dataclass. Repos return `int` (id) or `list[CandidateEvent]` (Pydantic).
- **Handlers stay thin.** `handle_analyses_entry` dispatcher branches on `track_b.kind`. Sub-card single-event handlers follow `parse → fetch → call service → render`. Compound two-stage flow handlers do `stage 1 → transition → stage 2 → service call → render` — presentation orchestration, not business logic.
- **`Bot` lives only in handler closures.** Captured lexically inside `create_*_router` factories. Never crosses into `AnalysisService` — methods take primitives (`int, date, str, bool`).
- **`AnalysisService` depends only on Protocols** (`EventWriter`, `EventBulkWriter`). No ContactReader, no CardFetcher (cross-aggregate composition happens in handlers).
- **Protocol placement** follows project convention — all service Protocols in `potential/services/protocols.py` (same file as S3 `LLMNormalizer` / S2 `CardFetcher`). Consumer-placement is the skill's preference but symmetry with existing code wins here.
- **No service-to-service calls.** `AnalysisService` does not call `PeriodService` / `CardFetcher` / `RedisPotentialSession`. Cross-aggregate composition in handlers only.
- **Handler-as-coordinator, not a coordinator-service class.** Compound two-stage flows (verdict_treatment, treatment_prolong) and single-step service calls (verdict_ok, analyses_submit) all orchestrate `CardFetcher.fetch_card → AnalysisService.<method> → fire_and_forget_card_render` directly from the handler. The skill's "create a coordinator service that depends on both repositories" rule applies when orchestration logic spans ≥3 services AND is reused by multiple handlers. In S5 each orchestration is single-handler + single-service + single-card-render — splitting that into a `TrackBCoordinator` class would add indirection without reuse.
- **Layer return types verified.**
  - `compute_track_b` returns `AnalysisTrackState` — frozen slotted dataclass. Matches skill "Service returns frozen dataclass".
  - `AnalysisService.*` return primitives (`int`) or tuples of primitives (`tuple[int, int]`). Matches the table's "Service returns value objects / primitives" cell.
  - `CandidateEventsRepository.get_for_contact` returns `list[CandidateEvent]` (Pydantic BaseModel). Matches "Repository returns Pydantic BaseModel".
- **Mode-guard logic placement.** `compute_card_mode(events, tracks, final)` (pure function, inherited S2) is the single source of truth for Mode 1-5. Handler checks `card.mode == REJECTED` etc. — this is presentation reading domain state to pick a UI surface, not domain logic in presentation. Mode-transition rules live in `compute_card_mode`; handler only reads the mode enum.
- **Validation placement (S5-specific):**
  - **Handler input format** — none (FSM data is already typed at set-time, no user-text inputs at handler boundary; LLM flow normalizes in `libs/flows/text_input_llm.py`).
  - **Pydantic data shape** — `CandidateEvent` frozen Pydantic model (inherited S1b). `AnalysisTrackState` frozen dataclass.
  - **Business rules** — `compute_track_b`'s chain-membership checks + reason-code validity. `AnalysisService` does not enforce business rules (pure payload construction).
  - **DB constraints** — FK CASCADE on `candidate_events.contact_id` (inherited S1b). No new constraints.
- **No business rule check "trainee owns contact" inside `AnalysisService`.** Authorization is enforced by FSM-per-user key isolation (aiogram FSM key includes `user_id`) + `PotListOpen`'s `assigned_to == telegram_id` gate (S2) + `ManagerAccessMiddleware` + `PrivateChatFilter` + `TopicFilter` (S4b). `created_by` field preserves audit trail.
- **Validation placement:**
  - Input format: not applicable at service boundary (LLM normalizes upstream).
  - Data shape: `CandidateEvent` frozen Pydantic; payload dict validated by repo contract.
  - Business rules: `compute_track_b` enforces "ACTION_EXTENDED only counts if `previous_event_id ∈ active_chain_ids`". `TrackStateKind` transition rules enforced by fold structure.
  - DB constraints: FK violations bubble to middleware (PM-S5-5).

---

## Idiomatic-Python decisions (skill alignment — `python-idioms`)

- **Guard clauses everywhere.** Every Track B handler uses early-return for missing FSM data, missing chain-anchor ids, missing msg_id. Max 2 nesting levels.
- **EAFP via `.get()`** for payload reads (`p.get("kind")`, `p.get("verdict")`, `p.get("previous_event_id")`). JSONB payload is `dict[str, Any]` — missing keys must not raise.
- **No bare `except`** — narrow exceptions only (`TelegramAPIError`, `ContactNotFoundError`, `asyncpg.PostgresError`). Skill "Broad except" anti-pattern audit clean.
- **f-strings everywhere.** No `.format()` or `%`.
- **No mutable defaults.** `AnalysisTrackState` defaults all immutable (`None`, `0`, `""`, `False`, `TrackStateKind.EMPTY`).
- **`is not None` explicit checks** for `date | None`, `int | None`, `str | None` fields throughout. Reason: falsy-check on future int-typed field would silently treat `0` as "absent".
- **`copy.replace()` for post-fold updates** (Python 3.13+) — `state = replace(state, overdue_days=overdue)` instead of full reconstruction. Same pattern as Track A `period.py`.
- **`match` over if-chain** in `compute_track_b` event-fold dispatch.
- **Comprehension for filter** — `track_events = [e for e in events if _is_track_b(e)]` one line, materialized for empty-check guard.
- **`type` alias PEP 695** if needed for internal aliases (`type ChainIds = set[int]`) — optional; use only when used ≥3 times.
- **Anti-idiom scan clean** — no `type(x) ==`, no `except:`, no `if x == True`, no `range(len(...))`, no `for k in d.keys():`, no `sum([list comp])`, no `hasattr`, no `from x import *`, no `is 42`.
- **`is not None` usage audit** — every `date | None` / `int | None` / `str | None` check MUST be explicit `is not None`. Applies to: `state.appointment_date is not None`, `state.treatment_end_date is not None`, `state.submitted_at is not None`, `state.treatment_event_id is not None`, `state.appointment_event_id is not None`, `state.closed_at is not None`. Never rely on truthiness of date/int fields (a future int-typed field could have `0` as a valid value).
- **`int(data.get("contact_id", 0))` 0-sentinel consistent with S4.** The `0` sentinel is safe because `contacts.id` is `bigint GENERATED ALWAYS AS IDENTITY` (starts at 1; SQL standard forbids 0 for IDENTITY). Handler pattern: `entity_id = int(data.get("contact_id", 0))`; `if entity_id == 0: logger.warning("...no_contact_id"); return`. Matches S4 `period_cancel_flow.py:156` and `period_waiting_picker.py:160` pattern for consistency.
- **No `suppress()` / `queue.shutdown()` / `batched()` / `pairwise()`** — none of these 3.13+ idioms fit S5's logic (no cleanup-without-handling, no queue, no chunking, no adjacent-pair iteration).
- **`textwrap.dedent` applied only where multiline RU text would otherwise violate `templates.md §10`** — skill rule "no HTML/Markdown in templates". The Mode 3 banner is 2 lines — f-string with `\n` is fine. No `dedent` added.

---

## Async-pattern decisions (skill alignment — `async-python-patterns`)

- **Fire-and-forget canonical pattern** in each new render module — module-level `_pending_*_renders: set[asyncio.Task]` + `add_done_callback(_pending.discard)` + `_on_*_render_done` logs ERROR if `task.exception()`. Named tasks (`name=f"pot-sub-analyses-waiting-{telegram_id}-{contact.id}"`).
- **No new `TaskGroup` blocks.** `CardFetcher.fetch_card` (S2) is the only TaskGroup we touch.
- **`asyncio.timeout()`** — not added. LLM wrapped in `stamina.retry_context` (S3); Telegram `edit_message` handled by libs/telegram/edit_message.py error matrix (S3). asyncpg Pool `command_timeout=60` (S1b). No new timeout blocks.
- **No new sync primitives.** `events_isolation` (S1b) serializes parallel clicks per FSM key. LLM `asyncio.Semaphore(5)` (S3) untouched.
- **`CancelledError` discipline** — new code MUST NOT catch `CancelledError`. Any `except` in handlers/services lists specific exception classes.
- **No `asyncio.Queue` / async generators** added.
- **`contextvars` propagation** — `_lang_var` (LangMiddleware) propagates automatically into every handler + service log line.
- **No blocking sync calls.** `compute_track_b` is CPU-pure and ≤100 µs for ≤50 events. Date arithmetic is C-level. Acceptable inside event loop.
- **`eager_task_factory` enabled** in `main.py` (S1b). Track B fire-and-forget tasks complete synchronously when Telegram edit is fast — eager factory skips ~8.87 µs scheduling overhead.
- **Two-stage compound flow async-safety** — each stage (TextInputLLM → DatePicker) is a separate FSM state transition; `await state.update_data(...)` between stages is race-free per FSM isolation. No `TaskGroup` or parallel tasks inside the compound flow.
- **Stage 1 SAVE on compound flow is DB-free** — only calls `await state.update_data(...)` + `await state.set_state(...)` + `await edit_message(...)`. No `asyncio.shield` needed (nothing to protect — cancellation at this stage is atomic: either everything succeeded before cancel, or nothing did). The DB write only happens at stage 2 (calendar-pick).
- **Sync primitives intentionally omitted.** No `asyncio.Lock` (events_isolation covers per-FSM-key exclusion). No `asyncio.Semaphore` (LLM's S3 semaphore=5 unchanged; DB writes don't need rate-limiting). No `asyncio.Event` (no pub-sub in S5). No `asyncio.Queue` (no producer-consumer).
- **No `asyncio.shield` in S5** — no critical sections to protect from cancellation mid-flight. The only multi-write path is `append_many` (atomic at Postgres level; a trainee cancel mid-commit either rolls back or commits — no intermediate state).
- **No `aclosing` / async generators** — all service methods return concrete `int | tuple[int, int]`; repo returns `list[CandidateEvent]` materialized.
- **No `asyncio.to_thread` / `run_in_executor`** — no sync I/O calls added in S5.
- **Debug-mode verification during development** — `asyncio.run(main(), debug=True)` (or `PYTHONASYNCIODEBUG=1`) during local test runs will surface any blocking call >100ms in compute_track_b or the render fold. Not required in CI.

## Redis decisions (skill alignment — `redis-patterns`)

- **No new Redis repositories.** Compound flows store stage-1 data in aiogram FSM (backed by `RedisStorage`, inherited S1b). No new `RedisPotentialSession` fields, no new keys, no new pipelines, no Lua scripts, no Pub/Sub, no Streams.
- **Compound flow FSM state footprint per trainee per in-flight flow:** ≤500 bytes (description_ru ~200 chars + description_uz ~200 chars + lang 2 chars + normalized bool + inherited contact_id/entry_msg_id/entry_thread_id ints). Well under any Redis threshold.
- **RedisStorage 7-day TTL (S1b).** Compound flows normally complete in <1 minute; TTL catches abandoned flows. Partial-flow-cancelled data (PM-S5-6) auto-evicted.
- **No PII in FSM data.** `description_ru/uz` are medical descriptions (not PII per `security.md §1` — phone/name/email). Contact data (name, phone) NEVER stored in FSM — handlers re-fetch via `CardFetcher` on every call. FSM only carries `contact_id: int` + entry coordinates.
- **`TimeoutError ≠ ConnectionError`** — skill §1. aiogram's internal RedisStorage already catches both. No new Redis error handling in S5. Middleware catches any leak.
- **No stamina retry on FSM state.** Matches project rule `.claude/rules/error-handling.md §4` — local Docker Redis is reliable enough; webhook boundary returns 500 on Redis down and sender retries.
- **`UNLINK` vs `DEL`** — not applicable (no manual key deletion).
- **No `KEYS *`** scans — aiogram FSM uses explicit keys by `(bot_id, chat_id, user_id, thread_id)` tuple.
- **Key naming** — aiogram FSM already uses `DefaultKeyBuilder(with_destiny=True, with_bot_id=True)` (S1b). No new keys, so no new naming concerns.
- **Pipeline usage** — aiogram's RedisStorage uses pipelining internally for `state.update_data(...)` (multi-field HSET). Not touched by S5.
- **fakeredis testing** — inherited S1b pattern. All FSM-touching tests use `make_redis_storage()` factory from `tests/libs/flows/conftest.py`. Scenario tests use real Redis via `test_pool` (DB tests) + `Storage()` MemoryStorage shim (fast FSM). No new test fixture needed.

---

## Error-handling decisions (skill alignment — `error-handling-patterns`)

- **No new exception hierarchy for S5.** `AnalysisService` is a thin orchestrator — never wraps DB errors. `asyncpg.ForeignKeyViolationError` / `UniqueViolationError` / `SerializationError` propagate unchanged through `EventWriter.append` / `EventBulkWriter.append_many`.
- **Telegram-level errors** — `libs/telegram/edit_message.py` (S2) already handles `"message is not modified"` / `"message to edit not found"` / topic-dead. No new per-handler error handling.
- **`ContactNotFoundError` READ-side race → PM-S5-4.** Handled by `TelegramErrorMiddleware` (S1b). Trainee's next refresh re-fetches the list without the deleted contact.
- **`ForeignKeyViolationError` WRITE-side race → PM-S5-5.** Same as PM-S4-5 — middleware catches, user sees nothing, next refresh shows the new state.
- **Log-or-raise discipline.** `AnalysisService` logs INFO on success (`analyses_appointment_saved`, `analysis_submitted_marked`, etc.). Handler-level WARNING and return on "no active event" guards. On errors, handlers do NOT catch; middleware fires `logger.exception`.
- **Try-block scope minimal.** ZERO new try/except in S5 production code. Inherited narrow blocks from S2/S3 unchanged.
- **Fail-fast validation at function top** — every Track B handler returns early on `msg_id is None`, `contact_id is None`, missing chain-anchor event id.
- **No `@stamina.retry` on DB writes** (per `.claude/rules/database.md §4`).
- **Async error safety** — fire-and-forget with `add_done_callback`; no `CancelledError` swallow; `except*` pattern inherited.
- **Anti-pattern scan clean** — no `except Exception: pass`, no broad `except Exception` in business logic, no `except KeyError` on dict access (use `.get()`), no log-and-re-raise, no bare `create_task`, no `raise X` without `from e`.
- **Handler error matrix audit for S5:**
  - **UserError cases (Catch + reply + return, no log) — ZERO.** No user-input validation at Track B handler boundary (LLM flow normalizes upstream, FSM data is bot-controlled).
  - **InfraError cases (Catch + reply + log) — ZERO.** No new external services to degrade gracefully. LLM already handles its own graceful degradation (S3 `llm_failed=True` rendering).
  - **Bug cases (NOT caught, middleware handles) — ALL S5 exceptions.** TypeError, KeyError (impossible here — we use `.get()`), AttributeError, `asyncpg.ForeignKeyViolationError` (PM-S5-5), `ContactNotFoundError` wrapped in ExceptionGroup (PM-S5-4), `asyncpg.SerializationError` (rare cross-trainee race, see below), `TelegramAPIError` family (inherited from edit_message handler), `RedisError` (inherited from redis-py retries).
- **`asyncpg.SerializationError` (40001) / `DeadlockDetectedError` (40P01) — NOT retried in S5.** Skill recommends retry-on-these; S5 rejects retry because:
  - `events_isolation` (S1b) serializes same-trainee same-contact clicks → single trainee cannot race herself.
  - Cross-trainee races on same contact require trainee reassignment mid-flow (operationally rare).
  - Our transactions are INSERT-only on append-only table — no `UPDATE ... WHERE` conditions to lose a race on.
  - Retry would mask a bug if it surfaces: better to fail loudly in middleware and inspect.
  - Row-level FK lock on `contacts.id` is uncontended (archive event cascades DELETE, which invalidates everything downstream regardless).
- **No `from e` chaining in S5 production** — we don't raise new exceptions. All exceptions propagate unwrapped through `AnalysisService → handler → middleware`.
- **`TelegramErrorMiddleware` categorization** — the middleware catches ALL `Exception` subclasses (including `asyncpg.*` and raw `TelegramAPIError`), logs via `logger.exception` (Sentry/TelegramErrorHandler captures), and returns. From the middleware's perspective S5's rare races are "bugs" not "InfraError" — this is fine; the hierarchy exists for internal categorization, not for the catch-all error boundary.

---

## Telegram-features decisions (skill alignment — `telegram-features`)

- **aiogram "first handler wins" respected.** `PotCard.ANALYSES` routing is added INSIDE S2's `handle_pot_card_action` (Task 12), NOT as a sibling router — otherwise the catch-all `PotCard.filter()` consumes the event. Same pattern as S4's PERIOD branch.
- **Sub-router registration order.** `register_all(router)` extends S4b order with Track B routers AFTER Track A:
  1. start/list/card routers (S2)
  2. Track A routers (S4)
  3. Track B routers (new, this phase):
     - sub-card single-event buttons (TrackBSub back / analysis-submit / verdict-ok)
     - analyses_picker (handles initial + retake via entry_mode FSM field)
     - analyses_reschedule_picker
     - analyses_cancel_flow (TextInputLLM no_show)
     - verdict_treatment_flow (compound text+date)
     - verdict_rejected_flow (TextInputLLM + CONTACT_REJECTED txn)
     - treatment_prolong_flow (compound text+date)
     - treatment_cancel_flow (TextInputLLM not_treated)
  Order within Track B block affects only test discoverability, not runtime behaviour (each uses a distinct `TrackBSub` entry filter).
- **Callback-data bytes under limit.** Worst case: `TrackBSub(action=TrackBSubAction.VERDICT_TREATMENT).pack()` = `trkb:verdict_treatment` = **22 bytes** (64-byte limit, ~2.9× headroom). All 10 `TrackBSubAction` values fit. Test enforces via `test_all_track_b_sub_actions_pack_under_limit`.
- **`CallbackAnswerMiddleware(pre=True)` discipline.** Mode-guard popups use `@flags.callback_answer(pre=False)` + `popup_if(callback_answer, condition, text)`. Handlers without dynamic text use default auto-answer.
- **FSM strategy + events_isolation (S1b) inherited.** All S5 FSMs (8 new StatesGroups: `AnalysesPickerSG`, `AnalysesReschedulePickerSG`, `AnalysesCancelSG`, `VerdictTreatmentSG` (5 states), `VerdictRejectedSG` (4 states), `TreatmentRetakePickerSG`, `TreatmentProlongSG` (5 states), `TreatmentCancelSG`) get per-(bot_id, chat_id, user_id, thread_id) isolation automatically. Parallel click on same sub-card → second click waits ≤60s for first.
- **`edit_message` error matrix inherited** unchanged. Topic-dead session clear handled in `libs/telegram/edit_message.py`.
- **No new `TelegramRetryAfter` handling.** Out-of-scope (S7 session-level middleware).
- **`BUTTON_DATA_INVALID` impossible by construction** — longest pack 22 bytes.
- **`MESSAGE_TOO_LONG` impossible** — sub-card texts ≤150 chars; main-card ≤1200 chars.
- **Rate-limit analysis** — worst-case trainee clicks through 6 Track B states in 5s → 6 `edit_message` calls. Under 1/s per-chat edit tolerance. Acceptable.
- **No `sendMessageDraft` / colored buttons / paid media / stars / forum topic create in Track B** — all out-of-scope. Potential-pipeline topic already exists (S1b).
- **FSM data `contact_id` guard.** Every Track B handler reads `contact_id = int(data.get("contact_id", 0))`; `== 0` triggers warning log + return. Defensive for 7-day TTL expiry edge case.
- **Mode-guard popups on cached keyboards.** If user taps an old Mode 1 keyboard's `[⏳]/[🧪]/[💭]/[🏁]` after the card went to Mode 3/4/5/OTHER_ACTIVE, handlers re-check `card.mode` and popup `⚠️ Девушка уже не подходит` / `⚠️ Девушка уже в программе` / `⚠️ Сначала закрой Другое` / `⚠️ Сначала закрой активные действия`. Text templates bilingual in `MainCardTemplates`.
- **Compound-flow router composition.** `verdict_treatment_flow.py` + `treatment_prolong_flow.py` DO NOT call `create_date_picker_router(...)` — they include ONLY `create_text_input_llm_router(text_cfg)` for the stage-1 (description/addition) text flow. Stage-2 (DatePicker) is emitted MANUALLY inside the consumer's stage-1 SAVE handler: `edit_message(...)` with a fresh `SimpleCalendar(lang).start_calendar()` + a CANCEL-row button appended + `state.set_state(SG.waiting_end_date)`. The stage-2 day-select handler is registered on the same parent router with `StateFilter(SG.waiting_end_date) + SimpleCalendarCallback.filter()` — matching BOTH nav clicks AND day selection; `process_selection` differentiates (return early on `not selected`). This avoids the duplication of libs/flows DatePicker's ENTRY handler (which we'd have to disable anyway via `_NeverEntry` filter).
- **Stage-2 `StateFilter(waiting_end_date) + SimpleCalendarCallback.filter()` does NOT collide with Track A's DatePicker handlers** — Track A uses `PeriodWaitingPickerSG`, `CokeStartPickerSG`, `PeriodReschedulePickerSG` StatesGroups, distinct from `VerdictTreatmentSG.waiting_end_date` / `TreatmentProlongSG.waiting_end_date`. StateFilter narrows per-flow.
- **No `TelegramRetryAfter` session middleware in S5** (per skill's "Central retry" pattern). Out of scope; S7+ session-level retry is an upgrade path if rate-limit errors surface. Current S5 worst-case `≤1 edit per click per chat` is well under the ~1/s per-chat soft limit.
- **No colored buttons (API 9.4+) in S5.** Mode-guard popup text provides the visual "disabled" feedback (no need to paint buttons red).
- **No `sendMessageDraft` / LLM streaming in S5.** Our LLM flow (`TextInputWithLLMFlow`, S3) uses a single-shot normalization + confirmation card — no incremental streaming.
- **No FSM/router name collisions with Track A.** Track B StatesGroups are uniquely named (`AnalysesPickerSG`, `VerdictTreatmentSG`, `TreatmentProlongSG`, etc.). Router names follow the `track_b/` module pattern (`Router(name="verdict_treatment_flow")` etc.).

---

## Structured-logging decisions (skill alignment — `structured-logging`)

- **`structlog.get_logger(__name__)` per module.** Applied to all new files.
- **Event-name catalog (snake_case verb phrases):**
  - Success (INFO, from `AnalysisService`): `analyses_appointment_saved`, `analyses_rescheduled`, `analysis_submitted_marked`, `analyses_cancelled_no_show`, `analysis_verdict_ok_recorded`, `analysis_verdict_treatment_recorded`, `analysis_verdict_rejected_recorded`, `treatment_prolonged`, `treatment_cancelled_not_treated`.
  - Dispatcher (INFO): `track_b_dispatch_picker`, `track_b_dispatch_sub_analyses_waiting`, `track_b_dispatch_sub_analyses_result`, `track_b_dispatch_sub_treatment`.
  - Dispatcher defensive (WARNING): `track_b_dispatch_no_contact_id`, `track_b_dispatch_unknown_kind`.
  - Mode-guard popups (INFO): `mode_guard_popup_rejected`, `mode_guard_popup_in_program`, `mode_guard_popup_not_joined`, `mode_guard_popup_other_active`, `mode_guard_popup_a_b_active`.
  - Missing-active-event guards (WARNING): `analyses_submit_no_active_appointment`, `analyses_reschedule_no_active_appointment`, `analyses_cancel_no_active_appointment`, `verdict_record_no_active_submission`, `treatment_prolong_no_active_treatment`, `treatment_cancel_no_active_treatment`.
  - Compound flow stage transitions (INFO): `verdict_treatment_description_saved`, `treatment_prolong_description_saved` — audit trail for partial-flow completion (trainee enters description but never picks end-date).
  - Render fire-and-forget failures (ERROR via `_on_done`): `background_sub_analyses_waiting_render_failed`, `background_sub_analyses_result_render_failed`, `background_sub_treatment_render_failed` — include `task_name` + `exc_info=task.exception()`.
- **No PII in any logged kwarg.** Only integer IDs (`contact_id`, `telegram_id`, `event_id`, `previous_event_id`), enum values (`verdict`, `kind`). Never `contact.name`, phones, emails, `doctor_note`, `reason_ru/uz` free text. Payload fields are persisted for UI display — NOT logged.
- **Log OR raise, not both.** Services log INFO on success + propagate errors. Handlers log WARNING + return on "no active event" guards. On `ForeignKeyViolationError` / `ContactNotFoundError`, handlers do NOT catch — middleware's `logger.exception` fires.
- **contextvars inherited** — `user_id` + `update_type` bound by `LoggingContextMiddleware` (S1b) propagate automatically.
- **No `log.info` in hot loops.** All Track B handler log calls fire ≤1× per click.
- **DEBUG discipline.** We do NOT add `log.debug` for deterministic data (per-request language, role). Handlers log INFO (state transitions worth auditing).
- **`log.exception` not used directly.** The render-task `_on_done` callback uses `logger.error(..., exc_info=task.exception())` which is the non-catching equivalent.
- **Test assertions on log emission via `structlog.testing.capture_logs`.** PM-S5-N regression tests that need to assert specific WARNING events fired (e.g., `test_analyses_submit_no_active_appointment`) wrap the call in `with capture_logs() as cap:` and assert `cap[0]["event"] == "analyses_submit_no_active_appointment"`. Mirrors `test_handle_warning_test` from S1b. Inherited setup: root conftest disables `cache_logger_on_first_use` for tests so capture_logs sees emitted events.
- **`merge_contextvars` first** in processor chain (inherited `libs/logging_config.py`) — `user_id` / `update_type` from `LoggingContextMiddleware` (S1b) propagates into every Track B service log line automatically.
- **No DropEvent / custom processors** added in S5. Existing noisy-logger suppression covers third-party output.
- **No async-variant `log.ainfo()` migration** — sync `log.info()` is microsecond-fast; the project has standardized on sync calls (S0 baseline). Mixing would break grep-by-call-site consistency.

---

## Type-tightening decisions (skill alignment — `tighten-types`)

- **Modern syntax throughout.** `X | None`, `list[int]`, `dict[str, Any]`, `tuple[int, int]`. `from __future__ import annotations` at the top of every new module.
- **Third-party types imported directly.**
- **`collections.abc` for wide input types** — `compute_track_b(events: Iterable[CandidateEvent], ...)` accepts any iterable.
- **`Final` on module-level constants** — `_TRACK_B_SCHEDULED_KINDS: Final[frozenset[str]]`, `_TRACK_B_REASON_CODES: Final[frozenset[str]]`, `_DD_MM_YYYY: Final[str]`.
- **`AnalysisTrackState` is `@dataclass(frozen=True, slots=True)`** with all 18 fields typed. No `Any`, no missing annotations.
- **`AnalysisService.__slots__ = ("_bulk", "_writer")`** + typed `__init__`.
- **Every `create_*_router` factory, `_make_*` helper, handler function has full signatures.** All end with `-> None`.
- **TypedDict for event payload construction — DEFERRED.** Same decision as S4 Task 17 — `dict[str, Any]` retained for uniformity with S4 patterns. Revisit after S7 when all 12 event types ship.
- **No `Any` in public signatures** except `dict[str, Any]` for JSONB `payload` (Pydantic model field, inherited from S1b).
- **`@overload` — not needed.** No narrowable union returns.
- **No redundant in-body annotations.**
- **`Self`** — not used.
- **`@runtime_checkable` on every new Protocol** (per `patterns.md §2`) — enables isinstance checks in tests and Dishka validation.
- **`@overload` opportunities scanned, none added.** `AnalysisService` methods all have monomorphic return types (`int` or `tuple[int, int]`), no boolean/Literal flags that change return type. `compute_track_b` returns a single `AnalysisTrackState`. No overloads needed.
- **`TypeIs` opportunity rejected.** Could parameterize state-narrowing predicates like `is_analysis_active(state) -> TypeIs[AnalysisTrackState]`, but `AnalysisTrackState` isn't a sum type — narrowing via `state.kind == ANALYSIS_ACTIVE` is sufficient. Adding TypeIs predicates would over-engineer for marginal mypy benefit.
- **Class-body attribute annotations on `AnalysisService` — DEFERRED to mypy strict pass.** S4's `PeriodService` uses `__slots__ = ("_bulk", "_writer")` without explicit class-body annotations; mypy infers from `__init__` signature. If `/lint` flags this in S5, add explicit `_bulk: EventBulkWriter` / `_writer: EventWriter` class-body lines (matches skill rule §1).
- **`Self` (3.11+) — not used.** No fluent-interface methods in S5.
- **`ReadOnly` TypedDict fields** — N/A (no TypedDict usage).
- **`Final` audit complete:** `_TRACK_B_SCHEDULED_KINDS: Final[frozenset[str]]`, `_TRACK_B_CANCEL_REASONS: Final[frozenset[str]]`, `_DD_MM_YYYY: Final[str]`, `_FINALIZATION_MAP` (inherited S2). Module-level constants always typed `Final`.
- **No in-body re-annotations** in any service or compute function. Initial declarations only (`extension_count = 0`, `appointment_date: date | None = None` at fold entry).

---

## Try/except audit decisions (skill alignment — `try-except`)

- **S5 adds ZERO new `try/except` blocks** in production code. Every error path relies on guards + middleware.
- **Inherited try blocks from S2/S3/S4 unchanged.**
- **No `except KeyError / AttributeError / IndexError / TypeError`** anywhere — dict access via `.get(key)` with default.
- **No `except Exception` in business logic.**
- **PM-S5-4 / PM-S5-5 races deliberately NOT caught** — propagate to `TelegramErrorMiddleware`.
- **No nested try/except. No re-raising. No retry loops** (stamina wraps LLM; no other external I/O in S5).
- **Compound-flow stage-1 SAVE — no try around `edit_message`.** `libs/telegram/edit_message.py` (S2) already swallows `TelegramBadRequest("message is not modified")` / `("message to edit not found")` / topic-dead and logs at the appropriate level + clears Redis thread_id. Per-handler try would duplicate that handling without adding value. If `edit_message` raises any unhandled `TelegramAPIError` (e.g. `TelegramRetryAfter`), it propagates to `TelegramErrorMiddleware` — same path as any other handler.
- **No `except KeyError` on `state.get_data()` reads.** `data.get("contact_id", 0)` + sentinel-check pattern preferred (per Idiomatic-Python decisions). `build_date_context` / `build_save_context` (libs/flows helpers) raise `KeyError` if entry_msg_id is missing — that's a programmer error (FSM not initialized), middleware logs.
- **`except* ContactNotFoundError` NOT added in track_b/ handlers.** PM-S5-4 mitigation deliberately does NOT catch — middleware logs and answers the user. Per skill rule §3 "Is the except clause too broad?" the broadest justified except for our context is no-except (let middleware see the unwrapped ExceptionGroup). Adding `except* ContactNotFoundError: pop popup` would be a per-handler UX upgrade better left to S7's "history list with deleted contacts" use-case where the popup actually matters.

---

## Pre-mortem findings (skill alignment — `pre-mortem`)

Fragility catalogue pass — PM-S5-1..10 below.

**PM-S5-1 — Chain-id drift across retake boundaries.** (Fragility type: implicit chain reset / state machine gap.)
- *Scenario:* Developer extends `compute_track_b` for a future "second treatment after first retake was ok" path. They copy the `action_scheduled(kind=treatment)` branch without resetting the `analysis_chain_ids` set, so a later `action_extended` that references a first-cycle analysis still counts as extending the retake cycle's analysis.
- *Why it breaks:* `extension_count` for retake analysis jumps by the number of pre-retake reschedules — `(перенесено 5 раз)` on a retake that was rescheduled once.
- *Hardening:* Document on `compute_track_b`'s docstring the chain-set reset contract: "every `action_scheduled(kind=analysis)` with `is_retake=True` CLEARS `analysis_chain_ids` to {ev.id}; every `action_scheduled(kind=analysis)` with `is_retake=False` also CLEARS (it's a new cycle, old chain is historical)." Add scenario test `test_retake_resets_analysis_chain_ids`.

**PM-S5-2 — `analysis_result(verdict=treatment_needed)` + `action_scheduled(kind=treatment)` ordering contract.** (Fragility type: non-atomic-compound + implicit ordering.)
- *Scenario:* Developer refactors `append_many` to parallel-insert rows (micro-optimization) or reorders them. The transaction atomically commits both events, but their `(created_at, id)` ordering flips.
- *Why it breaks:* `compute_track_b` folds events in `(created_at, id)` ascending order. `analysis_result(treatment_needed)` must arrive BEFORE `action_scheduled(kind=treatment)` so the fold clears `submitted_event_id` first, then installs `treatment_event_id`. Reversed order: fold hits scheduled-treatment first (no active submit chain to attach to), then verdict (which matches nothing). Result: stuck state between ANALYSIS_SUBMITTED and TREATMENT_ACTIVE.
- *Hardening:* Add explicit docstring on `append_many` stating "events are inserted in list order; `(created_at, id)` preserves order". Repo-level integration test `test_append_many_preserves_order`. Scenario test E2E (Task 20) exercises this transaction and asserts `state.kind == TREATMENT_ACTIVE` post-save.

**PM-S5-3 — Scattered JSONB payload key strings (inherited from PM-S4-8).** (Fragility type: stringly-typed contract.)
- *Scenario:* Developer adds a new AnalysisService method (V2 "skip retake" feature) and mistypes `"end_date"` as `"endDate"`. DB accepts; `compute_track_b` reads `date.fromisoformat(p["end_date"])` — raises `KeyError` on all subsequent folds for that contact.
- *Hardening:* Service unit tests assert EXACT `payload` dict equality (per Task 8). Round-trip test (Task 20 E2E) writes via `AnalysisService` + reads via `get_for_contact` + folds via `compute_track_b` + asserts state. Deferred TypedDict plan (inherits PM-S4-8 decision): revisit after S7.

**PM-S5-4 — `ContactNotFoundError` on card-fetch between click and save.** (Fragility type: READ-side race.)
- *Scenario:* Archived or deleted contact between dispatcher open and user save click → `CardFetcher.fetch_card` raises `ExceptionGroup[ContactNotFoundError]`.
- *Mitigation:* none specific; `TelegramErrorMiddleware` catches; no user-visible popup. `CallbackAnswerMiddleware(pre=True)` already answered. Next refresh shows contact gone from list. Acceptable.

**PM-S5-5 — `ForeignKeyViolationError` on archived-contact race.** (Fragility type: WRITE-side race.)
- *Scenario:* Two trainees: A opens card, B archives (cascade `DELETE FROM candidate_events`), A clicks save → `INSERT INTO candidate_events` → `ForeignKeyViolationError`.
- *Mitigation:* none in `AnalysisService` — error propagates through handler to middleware. No pre-check via `compute_finality` because: (a) check would race the same way; (b) extra DB round-trip per click; (c) event-log model already encodes "valid at moment of click". Acceptable.

**PM-S5-6 — Compound flow abandoned between stages.** (Fragility type: FSM state-space explosion.)
- *Scenario:* Trainee enters verdict_treatment → types description → clicks ✅ Save → transitions to DatePicker stage → closes Telegram → 7 days later FSM expires (RedisStorage TTL=7d per S1b). When trainee returns, her `waiting_end_date` state is gone. But no `analysis_result` event was written (stage 1 SAVE only updated FSM data). The card still shows ANALYSIS_SUBMITTED waiting for verdict — nothing was lost.
- *Why it's OK:* Stage 1 SAVE deliberately does NOT write the `analysis_result` event. The write happens only after stage 2 (end_date selected). This is the intended design — partial flow completion = no partial DB state.
- *Hardening:* Add `verdict_treatment_description_saved` INFO log on stage 1 SAVE (see logging catalog) for audit trail. Docstring on compound-flow parent router states the all-or-nothing contract. Test `test_verdict_treatment_cancel_after_stage1_preserves_empty_track_b`.

**PM-S5-7 — Extension-counter display drift when closed records remain on main card.** (Fragility type: state-transition-boundary assumption.)
- *Scenario:* A contact goes through analysis A1 (rescheduled 3 times) → submitted → treatment_needed → treatment T1 → prolonged 2 times → "Не лечилась" → closed_negative. Main-card should show `🤒❌ Лечилась ... (не прошла)` + reason. User clicks `[🧪 Анализы]` again — expects a fresh appointment flow. The closed `treatment_chain_ids` and `extension_count` must reset on the next `action_scheduled(kind=analysis, is_retake=False)`.
- *Hardening:* Docstring on `compute_track_b` — "every fresh `action_scheduled(kind=analysis)` resets state to ANALYSIS_ACTIVE with zeroed counters regardless of prior closed state". Add scenario test `test_new_analyses_cycle_after_closed_treatment_resets_counters`.

**PM-S5-8 — Date arithmetic timezone drift (inherited from PM-S4-10).** (Fragility type: invisible invariant.)
- *Scenario:* Background job writes `action_scheduled(kind=analysis, appointment_date=...)` from UTC rather than `business_today()`-derived. Day-counter off-by-one.
- *Hardening:* Every timestamp/date in Track B write paths MUST come from `business_today()` or user-picked date. Service docstring + unit test patching `business_today` asserts service blindly isoformats arg-provided date.

**PM-S5-9 — Mode guard popup race when Mode-3 event races main-card render.** (Fragility type: cache-coherence race.)
- *Scenario:* Trainee A is viewing Mode 1 card with `[⏳][🧪][💭][🏁]...` keyboard. Concurrent trainee B (admin or parallel session on same contact) fires `[🔴 Не подходит]` flow → `CONTACT_REJECTED` event → `compute_card_mode` returns `REJECTED` on next render. But trainee A's keyboard is still cached. She taps `[⏳ Месячные]`. Handler fetches card → mode=REJECTED → popup `⚠️ Девушка уже не подходит` fires. Handler returns without rendering.
- *Why it's OK:* The popup is the graceful degradation. A's next list refresh shows correct mode.
- *Hardening:* Dedicated test `test_cached_keyboard_click_after_rejection_triggers_popup` — patches `compute_card_mode` to return REJECTED, asserts handler fires popup and does NOT call the service.

**PM-S5-11 — Treatment description concatenation grows unbounded.** (Fragility type: assumption baked into transformation / non-monotonic accumulator.)
- *Scenario:* A motivated trainee on a long-treating contact uses `[📅 Продлить]` 30+ times over months ("add 1 week + metronidazole" → "+ another 2 weeks of clarithromycin" → ...). Each `action_extended` appends a line to `treatment_description_ru/uz`. At render time, sub-treatment shows the full concatenation. After 30 additions, the description string is ~3000 characters; combined with sub-card header + buttons + emoji it could push the Telegram message past the 4096-character text limit, surfacing `MESSAGE_TOO_LONG` from `edit_message`.
- *Why it breaks:* The fold's `treatment_description_ru = f"{treatment_description_ru}\n+ {added_ru}"` accumulates indefinitely. Render layer in `sub_treatment.py` doesn't truncate. Main card already handles its 30-char truncation but sub-treatment renders the full thing intentionally for readability.
- *Hardening:* In `render/sub_treatment.py::build_sub_treatment_text`, cap the description block at 2000 characters (well under the 4096 message limit, leaving headroom for header + buttons), trailing with `\n... (показать всю историю в [📜 История])`. Add a render unit test `test_sub_treatment_truncates_long_description` with a 60-line description input. Optionally surface a HARDENING follow-up: enforce a max-prolong-count per cycle at the service layer (e.g., 20 prolongs → reject with `TooManyProlongsError`); deferred — owner-business decision.

**PM-S5-12 — Mode 3 keyboard `[🗑 В архив]` stub becomes a regression vector when S6 wires the real archive flow.** (Fragility type: stringly-typed contract + handler dispatch order.)
- *Scenario:* S6 implements `archive_flow.py` and registers it on `PotCard.filter(F.action == CardAction.ARCHIVE)`. The S5 handler in `card.py` currently routes ALL `CardAction.ARCHIVE` clicks (regardless of mode) into the dev-popup branch via `_DISABLED_ACTIONS` membership. Developer in S6 removes `ARCHIVE` from `_DISABLED_ACTIONS` and adds the real branch — but forgets to also handle the Mode 3 case where archive should pre-fill the rejection reason from `CONTACT_REJECTED.payload.reason_ru/uz`.
- *Why it breaks:* Trainee on a Mode 3 (rejected) contact taps `[🗑 В архив]`. Archive flow opens with auto-criteria suggestions but does NOT include the doctor's rejection reason as a default suggestion. Trainee re-types the reason from scratch (poor UX, possible inconsistency with rejection event). Spec `archive-flow.md §"Точки входа" §2 → Шаг 1-reject` explicitly requires reusing the doctor's reason.
- *Why it's real:* The S5 plan stubs `[🗑 В архив]` with `popup_archive_coming_soon()` — tightly coupled to "S6 will wire this". The S6 developer might focus on the auto-criteria path and not see the reject-reuse path because there's no test for it in S5.
- *Hardening:* In Task 22 ("Update specs"), explicitly call out in `archive-flow.md` that the Mode 3 entry point MUST read `CONTACT_REJECTED.payload.reason_ru/uz` from the event log to pre-fill the archive reason. Add a comment in `card.py` next to the Mode 3 ARCHIVE stub: `# S6 must read CONTACT_REJECTED reason for Mode 3 entry; see archive-flow.md §"Точки входа"`. Future S6 task list MUST include a regression test `test_archive_from_mode3_pre_fills_doctor_reason`.

**PM-S5-10 — Incomplete `AnalysisTrackState` fields for retake-after-retake edge case.** (Fragility type: spec-vs-state gap.)
- *Scenario:* Spec doesn't forbid a second retake cycle: analysis A1 → submitted → treatment T1 → retake analysis A2 (`is_retake=True, previous_treatment_event_id=T1.id`) → submitted → treatment T2 → retake A3 (second retake). The `previous_treatment_event_id` of A3 points to T2.
- *Why it matters for state:* `is_retake` boolean on `AnalysisTrackState` is enough to render `🧪 Придёт на пересдачу`. But UI spec (analyses-flow.md "Пересдача — переиспользует флоу") suggests "Пересдала" pill in history only. No counter like "retake #2" in the state. Verified OK — state machine handles arbitrary retake chain depth without special-case fields.
- *Hardening:* Hypothesis property `compute_track_b_handles_arbitrary_retake_depth` — generates event sequences with 1-5 retake cycles and asserts fold terminates in a valid kind (never raises, never stuck).

---

## Testing-strategy decisions (skill alignment — `python-testing-strategies`)

- **Testing pyramid:**
  - Unit (services): `test_analysis_service.py` — 9 methods × AsyncMock `EventWriter` + `EventBulkWriter`. Exact payload-shape assertions.
  - Unit (pure functions): `test_analysis.py` — `compute_track_b` ~22 scenarios + 4 Hypothesis properties.
  - Render tests: `test_track_b_line.py`, `test_sub_analyses_waiting_render.py`, `test_sub_analyses_result_render.py`, `test_sub_treatment_render.py` — text + keyboard + UZ branch each.
  - Template tests: `test_templates_analysis.py` — UZ branch per class (per `templates.md §11`).
  - Integration (handlers): `test_dispatcher_track_b.py`, `test_sub_card_buttons_track_b.py`, per-flow tests.
  - E2E scenarios: `test_track_b_full_cycle.py` — 6 full cycles via real `AnalysisService` + `test_pool`:
    1. analysis appointed → submitted → ok
    2. analysis appointed → no_show (cancelled)
    3. analysis appointed → submitted → treatment_needed → prolong → retake → ok
    4. analysis → submitted → treatment_needed → cancel not_treated
    5. analysis → submitted → rejected → Mode 3 render check
    6. analyses reschedule chain (3 reschedules) → submitted → ok
- **`asyncio_mode = "auto"`** — no `@pytest.mark.asyncio` decorators needed (S0 baseline).
- **`stamina.set_testing(True)`** autouse fixture in root conftest (S0). LLM retries disabled.
- **Mock at service boundary** — tests mock `CardFetcher`, `EventWriter`, `EventBulkWriter`, `AnalysisService`, `ListPageFetcher`. Never mock `asyncpg.Pool` or `aiogram.Bot` directly.
- **Factory fixtures** — `make_contact`, `make_event_for_track_b(kind: str, **payload_kwargs)` in `tests/potential/features/potential_pipeline/conftest.py`. Sequential IDs per call.
- **Parametrize dispatcher branches** — `@pytest.mark.parametrize("kind, submitted_at, expected_target", [...])` for Track B dispatcher's 5-way branch (EMPTY/CLOSED → picker, ANALYSIS_ACTIVE+not_submitted → sub_analyses_waiting, ANALYSIS_ACTIVE+submitted → sub_analyses_result, TREATMENT_ACTIVE → sub_treatment).
- **DB tests** `pytestmark = pytest.mark.xdist_group("call_bot_db")` module-level.
- **No sleep in tests.** All mocks use AsyncMock, all dates patched via `business_today`.
- **AAA structure enforced** — every test Arrange / Act / Assert.
- **One concept per test** — test names specific (`test_analysis_active_not_submitted_before_appointment`, `test_closed_success_after_verdict_ok_full_cycle`); none contain "and".
- **`PotentialMockHolder` additions (Task 18).** New field `analysis_service: AsyncMock(spec=AnalysisService)`. `PotentialTestProvider` provides `AnyOf[AnalysisService, AnalysesAppointmentSaver, AnalysesRescheduler, AnalysisSubmissionMarker, AnalysesNoShowCanceller, AnalysisVerdictRecorder, TreatmentProlonger, TreatmentCanceller]` at REQUEST scope, returning the same mock for all aliases (consistent with how S4 handles `PeriodService` + 6 Protocols).
- **Factory fixture `make_event_for_track_b(kind, *, contact_id, event_id, **payload)` lives in `tests/potential/features/potential_pipeline/conftest.py`.** Creates a `CandidateEvent` with `.created_at = business_today()` default (monkeypatchable). Sequential `event_id` via a `_counter = itertools.count(1)`. Used by `compute_track_b` scenario tests + track_b_line tests + sub-card render tests. Identical pattern to S4's Track A factory.
- **Time patching pattern.** Unit tests patch `libs.common.time.business_today` via `monkeypatch.setattr(libs.common.time, "business_today", lambda: date(2026, 4, 22))` — same idiom as S4 PM-S4-10 test. Scenario tests use the REAL `business_today()` (Asia/Tashkent) — date math is service-internal, test only asserts final state.
- **Scenario test fixture inheritance.** `tests/potential/scenarios/test_track_b_full_cycle.py` inherits `test_pool` (real asyncpg from `.env.test`), `cleanup_pg` autouse (deletes in FK order before+after each test per S1b), `stamina_disable` (root conftest). Module-level `pytestmark = pytest.mark.xdist_group("call_bot_db")`.
- **Compound-flow test pattern.** Test `verdict_treatment_flow.py::stage1_save_transition_to_date` with:
  1. Setup FSM state = `VerdictTreatmentSG.waiting_description_confirm`, data = `{contact_id, entry_msg_id, ...description intermediates...}`.
  2. Invoke handler with `AsyncMock` `bot` + `state` + click event (`FlowStepCb(step=SAVE)`).
  3. Assert: `state.get_state() == VerdictTreatmentSG.waiting_end_date`; `state.get_data()` contains `description_ru`, `description_uz`; `bot.edit_message_text` called once with calendar markup.
  Stage 2 test similar, but inject `AnalysisVerdictRecorder` AsyncMock + assert `record_verdict_treatment.assert_awaited_once_with(...)`.
- **MockTelegramBot usage minimized.** Per S4 pattern, Track B handlers are tested via module-level helper functions (`handle_pot_list_open`-style) with AsyncMocks. MockTelegramBot only appears in E2E scenario tests where real dispatch + Dishka container wiring is required.
- **pytest-asyncio `strict` mode vs `auto`.** Project uses `asyncio_mode = "auto"` (S0); `@pytest.mark.asyncio` decorators not required but allowed. Plan code samples use the decorator for explicit-is-better-than-implicit — both forms coexist cleanly.
- **`frozen_now` fixture** — not added (no centralized fixture; each test inlines `monkeypatch.setattr(libs.common.time, "business_today", ...)`). Matches S4 precedent. If several tests need the same date, extract to per-file `frozen_today` fixture locally.

---

## Test-quality decisions (skill alignment — `test-quality`)

- **Hypothesis properties extended:**
  - `compute_track_b_deterministic_on_replay` — same events always yield same state.
  - `compute_track_b_kind_in_valid_subset` — returned kind ∈ {EMPTY, ANALYSIS_ACTIVE, TREATMENT_ACTIVE, CLOSED_SUCCESS, CLOSED_NEGATIVE}.
  - `overdue_days_non_negative`, `treatment_extension_count_non_negative` always ≥ 0.
  - `presence_invariant` — any `ACTION_SCHEDULED(kind=analysis)` in input → final `state.kind != EMPTY`.
  - `retake_depth_property` (PM-S5-10) — generator for 1-5 retake cycles → fold never raises.
  - `extension_count_monotonic_within_cycle` — within a single active `ANALYSIS_ACTIVE` cycle (bounded by SCHEDULED → CLOSE), `extension_count` is non-decreasing across sub-state transitions. Generator: a SCHEDULED event followed by 1-5 EXTENDED events for the same chain, assert monotonic.
  - `treatment_extension_count_monotonic_within_cycle` — analogous for treatment chain.
- **Strategies centralized** — `tests/strategies.py` gets `track_b_event_sequence()`, `track_b_analysis_scheduled()`, `track_b_action_extended()`. Existing `track_a_*` strategies unchanged.
- **Hypothesis settings** — dev profile 50 examples (400 ms deadline), CI 200 examples.
- **Manual mutation analysis targets (8 mutations for Track B):**
  1. **Chain-id reset on new analysis cycle (PM-S5-7):** drop `analysis_chain_ids = {ev.id}` on new `action_scheduled(kind=analysis)` → `test_new_analyses_cycle_after_closed_treatment_resets_counters` must fail.
  2. **Retake flag propagation (PM-S5-1):** drop `is_retake` from `payload.get("is_retake")` read → `test_retake_appointment_has_retake_flag` must fail.
  3. **Payload field name (PM-S5-3):** mistype `"appointment_date"` as `"appointmentDate"` in `save_analyses_appointment` → service unit test asserting exact dict must fail.
  4. **Submit-chain link check:** flip `prev_id in analysis_chain_ids` to `not in` in `analysis_submitted` branch → `test_submit_links_to_active_appointment` must fail.
  5. **Result verdict comparison:** change `verdict == "treatment_needed"` to `verdict == "ok"` in fold → `test_treatment_active_after_treatment_verdict` must fail.
  6. **Days-since-submit boundary:** change `max(0, (now - submitted).days)` to `max(1, ...)` → `test_days_since_submit_zero_on_same_day` must fail.
  7. **Mode-guard popup condition:** change `card.mode == CardMode.REJECTED` to `card.mode == CardMode.NORMAL` in dispatcher → `test_cached_keyboard_click_after_rejection_triggers_popup` must fail.
  8. **Cancel FSM preserve (PM-S4-3 inherited):** change `await state.set_state(None)` to `await state.clear()` in any Track B flow cancel handler → sub-card re-render reads `contact_id=None` → test `test_cancel_preserves_contact_id_for_sub_render` must fail.
- **Test assertion quality** — service unit tests assert EXACT `payload` dict equality, not just `.call_count == 1`.
- **Render tests check full output** — `test_track_b_line.py` asserts exact string match for RU cases + substring for UZ dates — snapshot-style coverage of all 14 main-card states.
- **Scenario tests assert on mocked service call args + post-render card content** — full pipeline from callback to DB payload to re-render.
- **Target 80% manual-mutation kill rate** on `AnalysisService` + `compute_track_b`.
- **9th mutation target (treatment reset on close):** flip `treatment_chain_ids = set()` to keep the set populated after CANCELLED `not_treated` → a later `action_extended` referencing the dead treatment would incorrectly re-open treatment_extension_count tracking → `test_new_analyses_cycle_after_closed_treatment_resets_counters` (Task 3 scenario 18) must fail.
- **Strategies file reuse for S6 / S7.** `tests/strategies.py::track_b_event_sequence()` MUST yield immutable `CandidateEvent` instances — S6 and S7 will compose strategies to build mixed Track A + Track B + Track C event streams for multi-track property tests. Document in the module docstring: "Each strategy returns a list of events appendable to other track strategies without collision (IDs are independent)."
- **Snapshot strategy consistency.** Render tests for track_b_line + sub-cards use EXACT string match for RU + SUBSTRING match for UZ (date iso-format + key term present). Matches S4 precedent. Avoids brittleness on whitespace / emoji encoding between RU and UZ UI while still type-locking the critical parts.

---

## Database invariants (verified — no S5 migration required)

- `candidate_events` table + indexes (S1b) cover every Track B query.
- `contacts.rejected_at` / `archived_at` / `in_program_at` — INTENTIONALLY NOT added (S1b architectural decision). All finalization status derived from events via `compute_card_mode`.
- `EventType` enum carries `ACTION_SCHEDULED` / `ACTION_EXTENDED` / `ANALYSIS_SUBMITTED` / `ANALYSIS_RESULT` / `CONTACT_REJECTED` / `ACTION_CANCELLED`. No new event types.
- `ReasonCode` enum — S4 added PERIOD_STARTED / COKE_COURSE_FINISHED / PERIOD_CANCELLED / STOPPED_COKE. S5 adds:
  - `NO_SHOW = "no_show"` — analyses cancellation
  - `NOT_TREATED = "not_treated"` — treatment cancellation
  - `DOCTOR_REJECT = "doctor_reject"` — doctor rejection
- `TrackStateKind` enum — S2/S4 carry EMPTY / WAITING_PERIOD / COKE_ACTIVE / ANALYSIS_ACTIVE / OTHER_ACTIVE / CLOSED_SUCCESS / CLOSED_NEGATIVE. S5 adds:
  - `TREATMENT_ACTIVE = "treatment_active"` — analysis verdict → treatment in progress

---

## Tasks

**Execution protocol (per task):**
1. Read the task fully before starting.
2. Write failing test FIRST (TDD), verify failure, then implement minimal code to pass.
3. Run `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s). All green.
4. Commit with message `feat(S5-N): <summary>` or `refactor(S5-N): ...` or `docs(S5-N): ...`.
5. Move to next task.

---

### Task 1: Extend `potential/models/enums.py` — `TREATMENT_ACTIVE`, 3 new ReasonCode values

**Files:**
- Modify: `potential/models/enums.py`
- Test: `tests/potential/models/test_enums.py`

- [ ] **Step 1: Write failing test**

```python
# tests/potential/models/test_enums.py (new or extend existing)
from potential.models.enums import ReasonCode, TrackStateKind


def test_treatment_active_kind_exists():
    assert TrackStateKind.TREATMENT_ACTIVE.value == "treatment_active"


def test_no_show_reason_code_exists():
    assert ReasonCode.NO_SHOW.value == "no_show"


def test_not_treated_reason_code_exists():
    assert ReasonCode.NOT_TREATED.value == "not_treated"


def test_doctor_reject_reason_code_exists():
    assert ReasonCode.DOCTOR_REJECT.value == "doctor_reject"
```

- [ ] **Step 2: Run tests, verify fail**

```bash
pytest tests/potential/models/test_enums.py -v
```
Expected: FAIL (missing enum members).

- [ ] **Step 3: Extend `potential/models/enums.py`**

```python
class TrackStateKind(StrEnum):
    EMPTY = "empty"
    WAITING_PERIOD = "waiting_period"
    COKE_ACTIVE = "coke_active"
    ANALYSIS_ACTIVE = "analysis_active"
    TREATMENT_ACTIVE = "treatment_active"  # NEW in S5
    OTHER_ACTIVE = "other_active"
    CLOSED_SUCCESS = "closed_success"
    CLOSED_NEGATIVE = "closed_negative"


class ReasonCode(StrEnum):
    PERIOD_STARTED = "period_started"
    COKE_COURSE_FINISHED = "coke_course_finished"
    PERIOD_CANCELLED = "period_cancelled"
    STOPPED_COKE = "stopped_coke"
    # S5 additions:
    NO_SHOW = "no_show"
    NOT_TREATED = "not_treated"
    DOCTOR_REJECT = "doctor_reject"
```

- [ ] **Step 4: Run tests, verify green + commit.**

```bash
pytest tests/potential/models/test_enums.py -v
pytest tests/call_bot/ tests/libs/ tests/potential/ -q
git add potential/models/enums.py tests/potential/models/test_enums.py
git commit -m "feat(S5-1): add TREATMENT_ACTIVE + 3 ReasonCode values"
```

---

### Task 2: Expand `AnalysisTrackState` dataclass (18 fields)

**Files:**
- Modify: `potential/models/track_state.py`
- Test: `tests/potential/models/test_track_state.py`

- [ ] **Step 1: Write failing test**

```python
# tests/potential/models/test_track_state.py (extend)
from datetime import date

from potential.models.enums import TrackStateKind
from potential.models.track_state import AnalysisTrackState


def test_analysis_state_default_is_empty():
    state = AnalysisTrackState()
    assert state.kind is TrackStateKind.EMPTY
    assert state.appointment_date is None
    assert state.appointment_event_id is None
    assert state.is_retake is False
    assert state.overdue_days == 0
    assert state.extension_count == 0
    assert state.submitted_at is None
    assert state.submitted_event_id is None
    assert state.days_since_submit == 0
    assert state.verdict is None
    assert state.treatment_description_ru == ""
    assert state.treatment_description_uz == ""
    assert state.treatment_end_date is None
    assert state.treatment_event_id is None
    assert state.treatment_extension_count == 0
    assert state.closed_at is None
    assert state.closed_reason_code is None
    assert state.closed_reason_ru == ""
    assert state.closed_reason_uz == ""


def test_analysis_state_is_frozen():
    import dataclasses
    state = AnalysisTrackState()
    with __import__("pytest").raises(dataclasses.FrozenInstanceError):
        state.kind = TrackStateKind.ANALYSIS_ACTIVE  # type: ignore[misc]


def test_analysis_state_carries_all_fields():
    state = AnalysisTrackState(
        kind=TrackStateKind.TREATMENT_ACTIVE,
        treatment_end_date=date(2026, 5, 2),
        treatment_description_ru="бесплодие",
        treatment_description_uz="bepushtlik",
        treatment_event_id=42,
        treatment_extension_count=1,
    )
    assert state.kind is TrackStateKind.TREATMENT_ACTIVE
    assert state.treatment_end_date == date(2026, 5, 2)
    assert state.treatment_extension_count == 1
```

- [ ] **Step 2: Run test, verify fail.**

- [ ] **Step 3: Expand `AnalysisTrackState`**

```python
# potential/models/track_state.py

@dataclass(frozen=True, slots=True)
class AnalysisTrackState:
    kind: TrackStateKind = TrackStateKind.EMPTY

    # ANALYSIS_ACTIVE fields -- appointment phase:
    appointment_date: date | None = None
    appointment_event_id: int | None = None
    is_retake: bool = False
    overdue_days: int = 0
    extension_count: int = 0

    # ANALYSIS_ACTIVE fields -- submitted phase (post [✅ Пришла]):
    submitted_at: date | None = None
    submitted_event_id: int | None = None
    days_since_submit: int = 0

    # Verdict (post analysis_result):
    verdict: str | None = None  # "ok" | "treatment_needed" | "rejected"

    # TREATMENT_ACTIVE fields:
    treatment_description_ru: str = ""
    treatment_description_uz: str = ""
    treatment_end_date: date | None = None
    treatment_event_id: int | None = None
    treatment_extension_count: int = 0

    # CLOSED_* fields (success or negative):
    closed_at: date | None = None
    closed_reason_code: str | None = None
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""
```

- [ ] **Step 4: Run tests, verify green + commit.**

```bash
git add potential/models/track_state.py tests/potential/models/test_track_state.py
git commit -m "feat(S5-2): expand AnalysisTrackState to 18 fields"
```

---

### Task 3: Implement full `compute_track_b` event-fold (pure function) + property tests

**Files:**
- Modify: `potential/services/track_state/analysis.py`
- Test: `tests/potential/services/test_analysis.py`
- Modify: `tests/strategies.py`

- [ ] **Step 1: Write failing tests** — ~22 scenario tests + 4 Hypothesis properties.

Scenarios to cover (each is one `def test_*` — write ALL before implementation):
1. `test_empty_events_returns_empty` — `compute_track_b([], now=...) == AnalysisTrackState()`.
2. `test_only_non_track_b_events_returns_empty` — passing period/coke events through → EMPTY.
3. `test_analysis_appointed_in_time` — `ACTION_SCHEDULED(kind=analysis, appointment_date=today+3)` → `kind=ANALYSIS_ACTIVE`, `appointment_date=today+3`, `overdue_days=0`, `submitted_at is None`, `is_retake=False`.
4. `test_analysis_appointed_overdue` — appointment 5 days in past, no submit → `kind=ANALYSIS_ACTIVE`, `overdue_days=5`, `submitted_at is None`.
5. `test_analysis_reschedule_chain` — SCHEDULED → EXTENDED → EXTENDED → EXTENDED → `extension_count=3`, latest `appointment_date`.
6. `test_analysis_submitted_wait_result` — SCHEDULED → SUBMITTED → `kind=ANALYSIS_ACTIVE`, `submitted_at` set, `days_since_submit=...`.
7. `test_analysis_submitted_overdue_result` — SCHEDULED → SUBMITTED 7 days ago → `days_since_submit=7`.
8. `test_analysis_no_show_closes_negative` — SCHEDULED → ACTION_CANCELLED(no_show) → `kind=CLOSED_NEGATIVE`, `closed_reason_code=no_show`, `closed_reason_ru/uz` set.
9. `test_analysis_verdict_ok_closes_success` — SCHEDULED → SUBMITTED → RESULT(ok) → `kind=CLOSED_SUCCESS`, `verdict=ok`.
10. `test_analysis_verdict_rejected_closes_negative` — SCHEDULED → SUBMITTED → RESULT(rejected) + CONTACT_REJECTED → fold stays in track state kind (rejection is handled at card_mode level). `verdict=rejected`, `closed_reason_code=doctor_reject` if CONTACT_REJECTED also fed (but compute_track_b treats rejection as closed_negative).
11. `test_analysis_verdict_treatment_transitions_to_treatment_active` — SCHEDULED → SUBMITTED → RESULT(treatment_needed) + SCHEDULED(kind=treatment) → `kind=TREATMENT_ACTIVE`, `treatment_end_date` set, `treatment_description_ru/uz` set.
12. `test_treatment_in_time` — end_date in future → `kind=TREATMENT_ACTIVE`, `treatment_end_date` future.
13. `test_treatment_overdue` — end_date 3 days in past → `kind=TREATMENT_ACTIVE`, `overdue_days=3` OR `treatment_end_date` in past (decide via state semantics).
14. `test_treatment_prolong` — TREATMENT scheduled → ACTION_EXTENDED(new_end_date) → `treatment_extension_count=1`, new `treatment_end_date`.
15. `test_treatment_cancel_not_treated_closes_negative` — TREATMENT scheduled → ACTION_CANCELLED(not_treated) → `kind=CLOSED_NEGATIVE`, `closed_reason_code=not_treated`.
16. `test_retake_after_treatment` — TREATMENT scheduled → ACTION_EXTENDED → (no treatment close) → new ACTION_SCHEDULED(kind=analysis, is_retake=True, previous_treatment_event_id=T.id) → `kind=ANALYSIS_ACTIVE`, `is_retake=True`, fresh chain.
17. `test_retake_submitted_verdict_ok` — retake appointed → SUBMITTED → RESULT(ok) → `kind=CLOSED_SUCCESS`, `is_retake` flag preserved in closed state? (Decide: `is_retake` meaningless once CLOSED_SUCCESS — default False on close.)
18. `test_new_analyses_cycle_after_closed_treatment_resets_counters` (PM-S5-7) — closed_negative TREATMENT → new SCHEDULED(kind=analysis, is_retake=False) → `extension_count=0`, `treatment_extension_count=0`, `treatment_description_* == ""`.
19. `test_action_extended_on_period_waiting_ignored_for_track_b` — track A's ACTION_EXTENDED must not fold into track B state.
20. `test_fold_ignores_unknown_kinds` — `ACTION_SCHEDULED(kind="other")` (Track C) → EMPTY.
21. `test_submitted_event_id_is_set` — SCHEDULED → SUBMITTED → `submitted_event_id == <SUBMITTED event id>`.
22. `test_treatment_event_id_is_set` — after verdict_treatment transaction → `treatment_event_id` set.

Hypothesis properties:
- `compute_track_b_deterministic_on_replay` — same event list → same state (2 runs).
- `compute_track_b_kind_in_valid_subset` — returned kind ∈ allowed set.
- `overdue_days_and_treatment_extension_count_non_negative`.
- `presence_invariant_any_analysis_scheduled_means_not_empty`.
- `retake_depth_property` (PM-S5-10) — generator for 1–5 retake cycles terminates in valid kind.

Write each test with realistic `CandidateEvent` instances built via `make_event_for_track_b(...)` factory (defined in conftest — see Task 4).

- [ ] **Step 2: Run tests, verify fail** — all 22 scenarios fail.

- [ ] **Step 3: Implement `compute_track_b`**

Full implementation — mirror `period.py`'s pattern:

```python
# potential/services/track_state/analysis.py

"""compute_track_b -- pure event-sourcing fold for Track B.

The fold processes events chronologically (the order
`CandidateEventsRepository.get_for_contact` returns -- ORDER BY created_at, id)
and keeps only Track B events.

Rules:
- Track B events:
    * ACTION_SCHEDULED with payload.kind == "analysis" -> opens / restarts an
      analysis cycle. Clears all prior chain state (PM-S5-7). is_retake flag
      preserved.
    * ACTION_SCHEDULED with payload.kind == "treatment" -> opens TREATMENT_ACTIVE.
    * ACTION_EXTENDED referencing a Track B analysis event -> extension_count++.
    * ACTION_EXTENDED referencing a Track B treatment event -> treatment_extension_count++,
      may carry added_description which re-derives treatment_description_* via
      concatenation (+"\n" + added_description_*).
    * ANALYSIS_SUBMITTED -> closes appointment waiting, opens submitted-awaiting-result.
    * ANALYSIS_RESULT:
        verdict=ok -> CLOSED_SUCCESS.
        verdict=treatment_needed -> stays ANALYSIS_ACTIVE; followed by
          ACTION_SCHEDULED(kind=treatment) in same txn that installs TREATMENT_ACTIVE.
        verdict=rejected -> CLOSED_NEGATIVE, closed_reason_code='doctor_reject'.
    * ACTION_CANCELLED with reason_code in {no_show, not_treated} -> CLOSED_NEGATIVE.
- Closed states stay until a new ACTION_SCHEDULED(kind=analysis) resets the cycle.

PM-S5-2: ANALYSIS_RESULT(treatment_needed) MUST arrive BEFORE
ACTION_SCHEDULED(kind=treatment) in the event stream (append_many preserves order).

PM-S5-7: every fresh ACTION_SCHEDULED(kind=analysis) CLEARS chain/counters.
"""

from __future__ import annotations

from collections.abc import Iterable
from copy import replace
from datetime import date
from typing import Any, Final

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ReasonCode, TrackStateKind
from potential.models.track_state import AnalysisTrackState

logger = structlog.get_logger(__name__)

_TRACK_B_SCHEDULED_KINDS: Final[frozenset[str]] = frozenset({"analysis", "treatment"})
_TRACK_B_CANCEL_REASONS: Final[frozenset[str]] = frozenset(
    {ReasonCode.NO_SHOW.value, ReasonCode.NOT_TREATED.value},
)


def _is_track_b(event: CandidateEvent) -> bool:
    p: dict[str, Any] = event.payload
    et = event.event_type
    if et == EventType.ACTION_SCHEDULED:
        return p.get("kind") in _TRACK_B_SCHEDULED_KINDS
    if et == EventType.ACTION_CANCELLED:
        return p.get("reason_code") in _TRACK_B_CANCEL_REASONS
    if et in (EventType.ANALYSIS_SUBMITTED, EventType.ANALYSIS_RESULT):
        return True
    return et == EventType.ACTION_EXTENDED  # chain-filtered inside fold


def compute_track_b(
    events: Iterable[CandidateEvent],
    *,
    now: date,
) -> AnalysisTrackState:
    track_events = [e for e in events if _is_track_b(e)]
    if not track_events:
        return AnalysisTrackState()

    state = AnalysisTrackState()
    analysis_chain_ids: set[int] = set()
    appointment_event_id: int | None = None
    submitted_event_id: int | None = None
    is_retake = False
    appointment_date: date | None = None
    extension_count = 0

    treatment_chain_ids: set[int] = set()
    treatment_event_id: int | None = None
    treatment_end_date: date | None = None
    treatment_description_ru = ""
    treatment_description_uz = ""
    treatment_extension_count = 0

    for ev in track_events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED:
            kind = p.get("kind")
            if kind == "analysis":
                appointment_event_id = ev.id
                analysis_chain_ids = {ev.id}
                submitted_event_id = None
                is_retake = bool(p.get("is_retake", False))
                appointment_date = date.fromisoformat(str(p["appointment_date"]))
                extension_count = 0
                # Reset all closed / treatment state for fresh cycle (PM-S5-7).
                treatment_chain_ids = set()
                treatment_event_id = None
                treatment_end_date = None
                treatment_description_ru = ""
                treatment_description_uz = ""
                treatment_extension_count = 0
                state = AnalysisTrackState(
                    kind=TrackStateKind.ANALYSIS_ACTIVE,
                    appointment_date=appointment_date,
                    appointment_event_id=appointment_event_id,
                    is_retake=is_retake,
                    extension_count=0,
                )
            elif kind == "treatment":
                treatment_event_id = ev.id
                treatment_chain_ids = {ev.id}
                treatment_end_date = date.fromisoformat(str(p["end_date"]))
                treatment_description_ru = str(p.get("description_ru", p.get("description", "")))
                treatment_description_uz = str(p.get("description_uz", p.get("description", "")))
                treatment_extension_count = 0
                state = AnalysisTrackState(
                    kind=TrackStateKind.TREATMENT_ACTIVE,
                    treatment_end_date=treatment_end_date,
                    treatment_event_id=treatment_event_id,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    treatment_extension_count=0,
                )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev in analysis_chain_ids and appointment_date is not None:
                extension_count += 1
                analysis_chain_ids.add(ev.id)
                appointment_date = date.fromisoformat(str(p["new_appointment_date"]))
                state = AnalysisTrackState(
                    kind=TrackStateKind.ANALYSIS_ACTIVE,
                    appointment_date=appointment_date,
                    appointment_event_id=appointment_event_id,
                    is_retake=is_retake,
                    extension_count=extension_count,
                )
            elif prev in treatment_chain_ids and treatment_end_date is not None:
                treatment_extension_count += 1
                treatment_chain_ids.add(ev.id)
                treatment_end_date = date.fromisoformat(str(p["new_end_date"]))
                added_ru = str(p.get("added_description_ru", p.get("added_description", "")))
                added_uz = str(p.get("added_description_uz", p.get("added_description", "")))
                if added_ru:
                    treatment_description_ru = f"{treatment_description_ru}\n+ {added_ru}"
                if added_uz:
                    treatment_description_uz = f"{treatment_description_uz}\n+ {added_uz}"
                state = AnalysisTrackState(
                    kind=TrackStateKind.TREATMENT_ACTIVE,
                    treatment_end_date=treatment_end_date,
                    treatment_event_id=treatment_event_id,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                    treatment_extension_count=treatment_extension_count,
                )
            # ACTION_EXTENDED outside both chains -> silently ignored (Track A event).

        elif et == EventType.ANALYSIS_SUBMITTED:
            prev = p.get("previous_event_id")
            if prev in analysis_chain_ids:
                submitted_event_id = ev.id
                analysis_chain_ids.add(ev.id)
                submitted_at = date.fromisoformat(str(p["submitted_at"]))
                state = AnalysisTrackState(
                    kind=TrackStateKind.ANALYSIS_ACTIVE,
                    appointment_date=appointment_date,
                    appointment_event_id=appointment_event_id,
                    is_retake=is_retake,
                    extension_count=extension_count,
                    submitted_at=submitted_at,
                    submitted_event_id=submitted_event_id,
                )

        elif et == EventType.ANALYSIS_RESULT:
            prev = p.get("previous_event_id")
            if prev not in analysis_chain_ids:
                continue
            verdict = p.get("verdict")
            closed_at = ev.created_at.date()
            reason_ru = str(p.get("doctor_note_ru", p.get("doctor_note", "")))
            reason_uz = str(p.get("doctor_note_uz", p.get("doctor_note", "")))
            if verdict == "ok":
                state = AnalysisTrackState(
                    kind=TrackStateKind.CLOSED_SUCCESS,
                    closed_at=closed_at,
                    verdict="ok",
                    submitted_at=state.submitted_at,
                )
                analysis_chain_ids = set()
                appointment_event_id = None
                submitted_event_id = None
                appointment_date = None
                extension_count = 0
            elif verdict == "rejected":
                state = AnalysisTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    closed_at=closed_at,
                    verdict="rejected",
                    closed_reason_code=ReasonCode.DOCTOR_REJECT.value,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                )
                analysis_chain_ids = set()
                appointment_event_id = None
                submitted_event_id = None
                appointment_date = None
                extension_count = 0
            elif verdict == "treatment_needed":
                # State stays ANALYSIS_ACTIVE; next SCHEDULED(kind=treatment) installs
                # TREATMENT_ACTIVE. (PM-S5-2 ordering contract.)
                state = replace(state, verdict="treatment_needed")

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            reason_ru = str(p.get("reason_ru", p.get("reason", "")))
            reason_uz = str(p.get("reason_uz", p.get("reason", "")))
            if rc == ReasonCode.NO_SHOW.value and appointment_event_id is not None:
                state = AnalysisTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    closed_at=ev.created_at.date(),
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                    appointment_date=appointment_date,
                    is_retake=is_retake,
                )
                analysis_chain_ids = set()
                appointment_event_id = None
                submitted_event_id = None
                extension_count = 0
            elif rc == ReasonCode.NOT_TREATED.value and treatment_event_id is not None:
                state = AnalysisTrackState(
                    kind=TrackStateKind.CLOSED_NEGATIVE,
                    closed_at=ev.created_at.date(),
                    closed_reason_code=rc,
                    closed_reason_ru=reason_ru,
                    closed_reason_uz=reason_uz,
                    treatment_end_date=treatment_end_date,
                    treatment_description_ru=treatment_description_ru,
                    treatment_description_uz=treatment_description_uz,
                )
                treatment_chain_ids = set()
                treatment_event_id = None

    # Post-fold fill-ins for active kinds:
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.submitted_at is not None:
            days = max(0, (now - state.submitted_at).days)
            if days != state.days_since_submit:
                state = replace(state, days_since_submit=days)
        elif state.appointment_date is not None:
            overdue = max(0, (now - state.appointment_date).days)
            if overdue != state.overdue_days:
                state = replace(state, overdue_days=overdue)
    elif state.kind == TrackStateKind.TREATMENT_ACTIVE and state.treatment_end_date is not None:
        overdue = max(0, (now - state.treatment_end_date).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)

    return state
```

- [ ] **Step 4: Run tests, verify green + commit.**

```bash
pytest tests/potential/services/test_analysis.py -v
pytest tests/call_bot/ tests/libs/ tests/potential/ -q
git add potential/services/track_state/analysis.py tests/potential/services/test_analysis.py tests/strategies.py
git commit -m "feat(S5-3): implement compute_track_b full event-fold"
```

---

### Task 4: `AnalysisService` with 9 methods + 7 ISP Protocols + provider

**Files:**
- Create: `potential/services/analysis_service.py`
- Modify: `potential/services/protocols.py`
- Create: `potential/providers/analysis_service.py`
- Modify: `potential/providers/__init__.py` (if auto-discovery needs a nudge — check S4's `get_all_providers` mechanism; likely no edit needed)
- Test: `tests/potential/services/test_analysis_service.py`
- Test: `tests/potential/providers/test_analysis_service_provider.py`

- [ ] **Step 1: Write failing test for each method** — AsyncMock `EventWriter` + `EventBulkWriter`; assert EXACT `payload` dict equality.

Template (repeat for each of 9 methods):

```python
# tests/potential/services/test_analysis_service.py
from datetime import date
from unittest.mock import AsyncMock

import pytest

from potential.models.enums import EventType, ReasonCode
from potential.services.analysis_service import AnalysisService


@pytest.fixture
def writer() -> AsyncMock:
    m = AsyncMock()
    m.append = AsyncMock(return_value=42)
    return m


@pytest.fixture
def bulk() -> AsyncMock:
    m = AsyncMock()
    m.append_many = AsyncMock(return_value=[42, 43])
    return m


@pytest.fixture
def service(writer: AsyncMock, bulk: AsyncMock) -> AnalysisService:
    return AnalysisService(writer=writer, bulk=bulk)


async def test_save_analyses_appointment_initial(service, writer) -> None:
    eid = await service.save_analyses_appointment(
        contact_id=1,
        telegram_id=100,
        appointment_date=date(2026, 4, 22),
        is_retake=False,
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_SCHEDULED,
        payload={"kind": "analysis", "appointment_date": "2026-04-22", "is_retake": False},
        created_by=100,
    )


async def test_save_analyses_appointment_retake(service, writer) -> None:
    eid = await service.save_analyses_appointment(
        contact_id=1,
        telegram_id=100,
        appointment_date=date(2026, 5, 5),
        is_retake=True,
        previous_treatment_event_id=12,
    )
    assert eid == 42
    writer.append.assert_awaited_once_with(
        contact_id=1,
        event_type=EventType.ACTION_SCHEDULED,
        payload={
            "kind": "analysis",
            "appointment_date": "2026-05-05",
            "is_retake": True,
            "previous_treatment_event_id": 12,
        },
        created_by=100,
    )


# ...repeat for all 9 methods:
# - save_analyses_appointment (tested above, 2 variants)
# - reschedule_analyses
# - mark_analysis_submitted
# - cancel_analyses_no_show
# - record_verdict_ok
# - record_verdict_treatment (uses bulk.append_many, 2-event txn)
# - record_verdict_rejected (uses bulk.append_many, 2-event txn)
# - prolong_treatment
# - cancel_treatment_not_treated

# Plus PM-S5-8 tz-consistency test:
async def test_save_uses_caller_provided_date_not_business_today(service, writer, monkeypatch) -> None:
    import libs.common.time
    monkeypatch.setattr(libs.common.time, "business_today", lambda: date(2026, 1, 1))
    await service.save_analyses_appointment(
        contact_id=1, telegram_id=100,
        appointment_date=date(2026, 7, 15),
        is_retake=False,
    )
    payload = writer.append.await_args.kwargs["payload"]
    assert payload["appointment_date"] == "2026-07-15"  # unchanged by business_today patch
```

- [ ] **Step 2: Run tests, verify fail.**

- [ ] **Step 3: Implement `AnalysisService` + 7 Protocols.**

`potential/services/protocols.py` — add AFTER existing Track A protocols:

```python
@runtime_checkable
class AnalysesAppointmentSaver(Protocol):
    async def save_analyses_appointment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        appointment_date: date,
        is_retake: bool,
        previous_treatment_event_id: int | None = None,
    ) -> int: ...


@runtime_checkable
class AnalysesRescheduler(Protocol):
    async def reschedule_analyses(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        new_appointment_date: date,
    ) -> int: ...


@runtime_checkable
class AnalysisSubmissionMarker(Protocol):
    async def mark_analysis_submitted(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        submitted_at: date,
    ) -> int: ...


@runtime_checkable
class AnalysesNoShowCanceller(Protocol):
    async def cancel_analyses_no_show(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int: ...


@runtime_checkable
class AnalysisVerdictRecorder(Protocol):
    """Three verdict methods on one Protocol -- trainee's verdict screen has
    three coupled buttons ([✅ Всё ок], [🤒 Лечение], [🔴 Не подходит]);
    handlers for those three buttons all take this same Protocol.
    """

    async def record_verdict_ok(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
    ) -> int: ...

    async def record_verdict_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_analysis_event_id: int,
        doctor_note_ru: str,
        doctor_note_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        treatment_end_date: date,
    ) -> tuple[int, int]: ...

    async def record_verdict_rejected(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        doctor_reason_ru: str,
        doctor_reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> tuple[int, int]: ...


@runtime_checkable
class TreatmentProlonger(Protocol):
    async def prolong_treatment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        added_description_ru: str,
        added_description_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
        new_end_date: date,
    ) -> int: ...


@runtime_checkable
class TreatmentCanceller(Protocol):
    async def cancel_treatment_not_treated(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        previous_event_id: int,
        reason_ru: str,
        reason_uz: str,
        original_lang: str,
        normalized_by_llm: bool,
    ) -> int: ...
```

`potential/services/analysis_service.py`:

```python
"""AnalysisService -- Track B event-write orchestration."""

from __future__ import annotations

from datetime import date

import structlog

from potential.models.enums import EventType, ReasonCode
from potential.repositories.protocols import EventBulkWriter, EventWriter

logger = structlog.get_logger(__name__)


class AnalysisService:
    __slots__ = ("_bulk", "_writer")

    def __init__(
        self,
        *,
        writer: EventWriter,
        bulk: EventBulkWriter,
    ) -> None:
        self._writer = writer
        self._bulk = bulk

    async def save_analyses_appointment(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        appointment_date: date,
        is_retake: bool,
        previous_treatment_event_id: int | None = None,
    ) -> int:
        payload: dict[str, Any] = {
            "kind": "analysis",
            "appointment_date": appointment_date.isoformat(),
            "is_retake": is_retake,
        }
        if is_retake and previous_treatment_event_id is not None:
            payload["previous_treatment_event_id"] = previous_treatment_event_id
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_SCHEDULED,
            payload=payload,
            created_by=telegram_id,
        )
        logger.info(
            "analyses_appointment_saved",
            contact_id=contact_id, telegram_id=telegram_id,
            event_id=eid, is_retake=is_retake,
        )
        return eid

    async def reschedule_analyses(
        self, *, contact_id: int, telegram_id: int,
        previous_event_id: int, new_appointment_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_EXTENDED,
            payload={
                "previous_event_id": previous_event_id,
                "new_appointment_date": new_appointment_date.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info("analyses_rescheduled", contact_id=contact_id, telegram_id=telegram_id, event_id=eid)
        return eid

    async def mark_analysis_submitted(
        self, *, contact_id: int, telegram_id: int,
        previous_event_id: int, submitted_at: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ANALYSIS_SUBMITTED,
            payload={
                "previous_event_id": previous_event_id,
                "submitted_at": submitted_at.isoformat(),
            },
            created_by=telegram_id,
        )
        logger.info("analysis_submitted_marked", contact_id=contact_id, telegram_id=telegram_id, event_id=eid)
        return eid

    async def cancel_analyses_no_show(
        self, *, contact_id: int, telegram_id: int, previous_event_id: int,
        reason_ru: str, reason_uz: str, original_lang: str, normalized_by_llm: bool,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.NO_SHOW.value,
                "reason_ru": reason_ru,
                "reason_uz": reason_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
        logger.info("analyses_cancelled_no_show", contact_id=contact_id, telegram_id=telegram_id, event_id=eid)
        return eid

    async def record_verdict_ok(
        self, *, contact_id: int, telegram_id: int, previous_event_id: int,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ANALYSIS_RESULT,
            payload={
                "previous_event_id": previous_event_id,
                "verdict": "ok",
            },
            created_by=telegram_id,
        )
        logger.info("analysis_verdict_ok_recorded", contact_id=contact_id, telegram_id=telegram_id, event_id=eid)
        return eid

    async def record_verdict_treatment(
        self, *, contact_id: int, telegram_id: int,
        previous_analysis_event_id: int,
        doctor_note_ru: str, doctor_note_uz: str,
        original_lang: str, normalized_by_llm: bool,
        treatment_end_date: date,
    ) -> tuple[int, int]:
        # PM-S5-2: analysis_result MUST arrive BEFORE action_scheduled(kind=treatment).
        # append_many preserves list order.
        ids = await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ANALYSIS_RESULT.value,
                    "payload": {
                        "previous_event_id": previous_analysis_event_id,
                        "verdict": "treatment_needed",
                        "doctor_note_ru": doctor_note_ru,
                        "doctor_note_uz": doctor_note_uz,
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                    },
                    "created_by": telegram_id,
                },
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ACTION_SCHEDULED.value,
                    "payload": {
                        "kind": "treatment",
                        "description_ru": doctor_note_ru,
                        "description_uz": doctor_note_uz,
                        "end_date": treatment_end_date.isoformat(),
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                    },
                    "created_by": telegram_id,
                },
            ]
        )
        logger.info(
            "analysis_verdict_treatment_recorded",
            contact_id=contact_id, telegram_id=telegram_id,
            result_id=ids[0], scheduled_id=ids[1],
        )
        return ids[0], ids[1]

    async def record_verdict_rejected(
        self, *, contact_id: int, telegram_id: int, previous_event_id: int,
        doctor_reason_ru: str, doctor_reason_uz: str,
        original_lang: str, normalized_by_llm: bool,
    ) -> tuple[int, int]:
        # PM-S5-2: analysis_result MUST arrive BEFORE contact_rejected.
        ids = await self._bulk.append_many(
            [
                {
                    "contact_id": contact_id,
                    "event_type": EventType.ANALYSIS_RESULT.value,
                    "payload": {
                        "previous_event_id": previous_event_id,
                        "verdict": "rejected",
                        "doctor_note_ru": doctor_reason_ru,
                        "doctor_note_uz": doctor_reason_uz,
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                    },
                    "created_by": telegram_id,
                },
                {
                    "contact_id": contact_id,
                    "event_type": EventType.CONTACT_REJECTED.value,
                    "payload": {
                        "reason_code": ReasonCode.DOCTOR_REJECT.value,
                        "reason_ru": doctor_reason_ru,
                        "reason_uz": doctor_reason_uz,
                        "original_lang": original_lang,
                        "normalized_by_llm": normalized_by_llm,
                    },
                    "created_by": telegram_id,
                },
            ]
        )
        logger.info(
            "analysis_verdict_rejected_recorded",
            contact_id=contact_id, telegram_id=telegram_id,
            result_id=ids[0], rejection_id=ids[1],
        )
        return ids[0], ids[1]

    async def prolong_treatment(
        self, *, contact_id: int, telegram_id: int, previous_event_id: int,
        added_description_ru: str, added_description_uz: str,
        original_lang: str, normalized_by_llm: bool, new_end_date: date,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_EXTENDED,
            payload={
                "previous_event_id": previous_event_id,
                "new_end_date": new_end_date.isoformat(),
                "added_description_ru": added_description_ru,
                "added_description_uz": added_description_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
        logger.info("treatment_prolonged", contact_id=contact_id, telegram_id=telegram_id, event_id=eid)
        return eid

    async def cancel_treatment_not_treated(
        self, *, contact_id: int, telegram_id: int, previous_event_id: int,
        reason_ru: str, reason_uz: str, original_lang: str, normalized_by_llm: bool,
    ) -> int:
        eid = await self._writer.append(
            contact_id=contact_id,
            event_type=EventType.ACTION_CANCELLED,
            payload={
                "previous_event_id": previous_event_id,
                "reason_code": ReasonCode.NOT_TREATED.value,
                "reason_ru": reason_ru,
                "reason_uz": reason_uz,
                "original_lang": original_lang,
                "normalized_by_llm": normalized_by_llm,
            },
            created_by=telegram_id,
        )
        logger.info("treatment_cancelled_not_treated", contact_id=contact_id, telegram_id=telegram_id, event_id=eid)
        return eid
```

`potential/providers/analysis_service.py`:

```python
"""AnalysisServiceProvider -- AnyOf(AnalysisService + 7 ISP Protocols)."""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from potential.repositories.protocols import EventBulkWriter, EventWriter
from potential.services.analysis_service import AnalysisService
from potential.services.protocols import (
    AnalysesAppointmentSaver,
    AnalysesNoShowCanceller,
    AnalysesRescheduler,
    AnalysisSubmissionMarker,
    AnalysisVerdictRecorder,
    TreatmentCanceller,
    TreatmentProlonger,
)


class AnalysisServiceProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def analysis_service(
        self,
        writer: EventWriter,
        bulk: EventBulkWriter,
    ) -> AnyOf[
        AnalysisService,
        AnalysesAppointmentSaver,
        AnalysesRescheduler,
        AnalysisSubmissionMarker,
        AnalysesNoShowCanceller,
        AnalysisVerdictRecorder,
        TreatmentProlonger,
        TreatmentCanceller,
    ]:
        return AnalysisService(writer=writer, bulk=bulk)
```

- [ ] **Step 4: Run tests + commit.**

```bash
pytest tests/potential/services/test_analysis_service.py tests/potential/providers/test_analysis_service_provider.py -v
pytest tests/call_bot/ tests/libs/ tests/potential/ -q
git add potential/services/analysis_service.py potential/services/protocols.py potential/providers/analysis_service.py tests/potential/services/test_analysis_service.py tests/potential/providers/test_analysis_service_provider.py
git commit -m "feat(S5-4): AnalysisService with 9 methods + 7 ISP protocols + provider"
```

---

### Task 5: `TrackBSub` callback + `TrackBSubAction` StrEnum (10 actions) + 64-byte test

**Files:**
- Modify: `potential/features/potential_pipeline/callbacks.py`
- Test: `tests/potential/features/potential_pipeline/test_callbacks_track_b.py`

- [ ] **Step 1: Write failing test**

```python
# tests/potential/features/potential_pipeline/test_callbacks_track_b.py
import pytest

from potential.features.potential_pipeline.callbacks import (
    TrackBSub,
    TrackBSubAction,
)


@pytest.mark.parametrize("action", list(TrackBSubAction))
def test_all_track_b_sub_actions_pack_under_limit(action: TrackBSubAction) -> None:
    packed = TrackBSub(action=action).pack()
    assert len(packed.encode("utf-8")) <= 64


def test_pack_unpack_roundtrip() -> None:
    packed = TrackBSub(action=TrackBSubAction.VERDICT_TREATMENT).pack()
    parsed = TrackBSub.unpack(packed)
    assert parsed.action is TrackBSubAction.VERDICT_TREATMENT
```

- [ ] **Step 2: Run test, verify fail.**

- [ ] **Step 3: Implement callback**

`potential/features/potential_pipeline/callbacks.py` (add):

```python
class TrackBSubAction(StrEnum):
    """Sub-card actions for Track B (Phase S5).

    Values persisted only in callback_data (no DB implication); safe to rename.
    """

    # Sub-analyses-waiting card (after appointment, before submit):
    WAITING_ARRIVED = "waiting_arrived"       # [✅ Пришла]
    WAITING_RESCHEDULE = "waiting_reschedule"  # [📅 Перенести]
    WAITING_NO_SHOW = "waiting_no_show"        # [❌ Не пришла]
    WAITING_BACK = "waiting_back"              # [◀ Назад]

    # Sub-analyses-result card (submitted, awaiting verdict):
    VERDICT_OK = "verdict_ok"                  # [✅ Всё ок]
    VERDICT_TREATMENT = "verdict_treatment"    # [🤒 Лечение]
    VERDICT_REJECTED = "verdict_rejected"      # [🔴 Не подходит]
    RESULT_BACK = "result_back"                # [◀ Назад]

    # Sub-treatment card:
    TREATMENT_RETAKE = "treatment_retake"      # [🧪 Пересдача]
    TREATMENT_PROLONG = "treatment_prolong"    # [📅 Продлить]
    TREATMENT_CANCEL = "treatment_cancel"      # [❌ Не лечилась]
    TREATMENT_BACK = "treatment_back"          # [◀ Назад]


class TrackBSub(CallbackData, prefix="trkb"):
    """Click on a Track B sub-card button. contact_id read from FSM data."""

    action: TrackBSubAction
```

Add `TrackBSub`, `TrackBSubAction` to the module's `__all__`.

- [ ] **Step 4: Run tests + commit.**

```bash
pytest tests/potential/features/potential_pipeline/test_callbacks_track_b.py -v
git add potential/features/potential_pipeline/callbacks.py tests/potential/features/potential_pipeline/test_callbacks_track_b.py
git commit -m "feat(S5-5): TrackBSub callback + TrackBSubAction (12 actions)"
```

---

### Task 6: Analysis templates (bilingual; 4 template classes + HINT tables)

**Files:**
- Create: `potential/features/potential_pipeline/templates/analysis_templates.py`
- Test: `tests/potential/features/potential_pipeline/test_templates_analysis.py`

- [ ] **Step 1: Write failing tests** — cover every method + UZ branch per `templates.md §11`.

Template classes + HINT tables to create:
- `AnalysisMainLineTemplates` — all 14 main-card status lines for Track B (`analyses_not_scheduled`, `analyses_appointed_in_time(date)`, `analyses_appointed_overdue(date)`, `analyses_submitted_wait_result(submitted_date)`, `analyses_submitted_overdue(submitted_date, days)`, `treatment_in_time(end_date)`, `treatment_overdue(end_date)`, `retake_appointed_in_time(date)`, `retake_appointed_overdue(date)`, `retake_submitted_wait_result(date)`, `retake_submitted_overdue(date, days)`, `closed_analyses_ok(submitted_date)`, `closed_analyses_no_show(appointment_date)`, `closed_treatment_success(start, end, days)`, `closed_treatment_failed(start, end, days, reason_truncated)`, `rejected_by_doctor(date, reason_truncated)`).
- `SubAnalysesWaitingTemplates` — `picker_title_initial()`, `picker_title_retake()`, `picker_title_reschedule()`, `header(appointment_iso, is_retake)`, `header_with_extension(appointment_iso, count_word, is_retake)`, `btn_arrived()`, `btn_reschedule()`, `btn_no_show()`, `btn_back()`, `btn_cancel_step()`.
- `SubAnalysesResultTemplates` — `header_submitted(submitted_iso, is_retake)`, `btn_verdict_ok()`, `btn_verdict_treatment()`, `btn_verdict_rejected()`, `btn_back()`.
- `SubTreatmentTemplates` — `header(end_iso, description, extension_count, count_word)`, `btn_retake()`, `btn_prolong()`, `btn_cancel()`, `btn_back()`, `picker_title_retake()`, `picker_title_prolong()`.
- `AnalysesCancelTemplates` (no_show) — `prompt()`, `confirm(original, normalized)`, `manual_prompt()`, `llm_failed(original)`, `btn_save()`, `btn_edit()`, `btn_cancel()`.
- `VerdictTreatmentTemplates` — `prompt_description()`, `confirm_description(original, normalized)`, `manual_description()`, `llm_failed_description(original)`, `picker_title_end_date(description_preview)`, `btn_save()`, `btn_edit()`, `btn_cancel()`, `btn_cancel_picker()`.
- `VerdictRejectedTemplates` — `prompt()`, `confirm(original, normalized)`, `manual_prompt()`, `llm_failed(original)`, `btn_save()`, `btn_edit()`, `btn_cancel()`.
- `TreatmentProlongTemplates` — `prompt_addition(current_description)`, `confirm_addition(original, normalized)`, `manual_prompt()`, `llm_failed(original)`, `picker_title_new_end(preview)`, `btn_save()`, `btn_edit()`, `btn_cancel()`, `btn_cancel_picker()`.
- `TreatmentCancelTemplates` (not_treated) — `prompt()`, `confirm(original, normalized)`, `manual_prompt()`, `llm_failed(original)`, `btn_save()`, `btn_edit()`, `btn_cancel()`.
- `RejectedBannerTemplates` (Mode 3) — `banner(rejection_date, reason_truncated)`, `btn_edit()`, `btn_archive_stub()`, `btn_history_stub()`, `btn_back_to_list()`, `popup_archive_coming_soon()`, `popup_history_coming_soon()`.
- `ANALYSES_WAITING_HINTS_RU` / `_UZ` — list of `HintRule`s matching `docs/potential/analyses-flow.md "Подсказка динамическая"` table.
- `ANALYSES_RESULT_HINTS_RU` / `_UZ` — hint for "сдала, ждём результат" N-days table.
- `TREATMENT_HINTS_RU` / `_UZ` — "лечится до ..." N-days table.

Each method tested for RU+UZ branch via `_lang_var.set("uz")` (per `templates.md §11`).

Test file skeleton (expand to full coverage):

```python
# tests/potential/features/potential_pipeline/test_templates_analysis.py
from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.analysis_templates import (
    AnalysisMainLineTemplates,
    SubAnalysesWaitingTemplates,
    # ... all classes
)


def test_main_line_empty_ru_uz() -> None:
    _lang_var.set("ru")
    assert "не назначено" in AnalysisMainLineTemplates.analyses_not_scheduled()
    _lang_var.set("uz")
    assert "tayinlanmagan" in AnalysisMainLineTemplates.analyses_not_scheduled()
    _lang_var.set("ru")  # cleanup


# ... repeat for every method in every class
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Implement templates** — full bilingual via `_t(ru, uz)` and `@dataclass(frozen=True, slots=True)`.

(Implementation is ~500 LOC — follow S4's `period_templates.py` structure. Include HintTables using `potential/common/hints.py::HintRule + HintTable`.)

- [ ] **Step 4: Run tests + commit.**

```bash
git add potential/features/potential_pipeline/templates/analysis_templates.py tests/potential/features/potential_pipeline/test_templates_analysis.py
git commit -m "feat(S5-6): bilingual analysis templates + HINT tables"
```

---

### Task 7: Main-card keyboard Mode 3 + MainCardTemplates popup additions

**Files:**
- Modify: `potential/features/potential_pipeline/render/main_card.py`
- Modify: `potential/features/potential_pipeline/templates/main_card.py`
- Test: `tests/potential/features/potential_pipeline/test_main_card_mode3.py`

- [ ] **Step 1: Write failing tests**

```python
# tests/potential/features/potential_pipeline/test_main_card_mode3.py
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)
from potential.models.enums import CardMode


def test_mode_3_keyboard_has_4_buttons() -> None:
    kb = build_main_card_keyboard(mode=CardMode.REJECTED)
    flat = [b for row in kb.inline_keyboard for b in row]
    texts = [b.text for b in flat]
    assert len(flat) == 4
    # Buttons: [✏️ Изменить] + [🗑 В архив] + [📜 История] + [◀ К списку]
    assert any("✏️" in t for t in texts)
    assert any("🗑" in t for t in texts)
    assert any("📜" in t for t in texts)
    assert any("◀" in t for t in texts)


def test_mode_3_banner_renders_with_reason() -> None:
    from potential.features.potential_pipeline.templates.main_card import (
        MainCardTemplates,
    )
    banner = MainCardTemplates.mode_3_banner(date_iso="21.04.2026", reason="бесплодие 2 степени")
    assert "Не подходит" in banner
    assert "21.04.2026" in banner
    assert "бесплодие 2 степени" in banner
```

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Implement**

Add to `MainCardTemplates`:
- `mode_3_banner(date_iso, reason)` — bilingual.
- `mode_4_banner(in_program_date_iso)` — Mode 4 ("В программе").
- `mode_5_banner(reason, date_iso)` — Mode 5 ("Не попала").
- `popup_rejected_no_tracks()` — `⚠️ Девушка уже не подходит`.
- `popup_in_program()` — `⚠️ Девушка уже в программе`.
- `popup_not_joined()` — `⚠️ Девушка уже не попала в программу — треки недоступны`.
- `popup_other_active_blocks_ab()` — `⚠️ Сначала закрой "Другое"`.
- `popup_ab_active_blocks_other()` — `⚠️ Сначала отмени активные действия`.
- `popup_archive_coming_soon()` — `🛠 Архив скоро` (stub).
- `popup_history_coming_soon()` — `🛠 История скоро` (stub).
- `btn_edit_contact_webapp()`, `btn_archive()`, `btn_history()`, `btn_back_to_list()` — bilingual labels.

Extend `build_main_card_keyboard(mode: CardMode, webapp_url: str | None)` — the `[✏️ Изменить]` button is a `WebAppInfo(url=webapp_url)` button, so the keyboard builder needs the URL (analogous to S1b's `build_batch_keyboard` taking `webapp_url`). Branch:
```python
def build_main_card_keyboard(
    *,
    mode: CardMode,
    webapp_url: str | None,
) -> InlineKeyboardMarkup:
    if mode == CardMode.REJECTED:
        rows = []
        if webapp_url:
            rows.append([InlineKeyboardButton(
                text=MainCardTemplates.btn_edit_contact_webapp(),
                web_app=WebAppInfo(url=webapp_url),
            )])
        rows.append([InlineKeyboardButton(
            text=MainCardTemplates.btn_archive(),
            callback_data=PotCard(action=CardAction.ARCHIVE).pack(),
        )])
        rows.append([InlineKeyboardButton(
            text=MainCardTemplates.btn_history(),
            callback_data=PotCard(action=CardAction.HISTORY).pack(),
        )])
        rows.append([InlineKeyboardButton(
            text=MainCardTemplates.btn_back_to_list(),
            callback_data=PotCard(action=CardAction.BACK_TO_LIST).pack(),
        )])
        return InlineKeyboardMarkup(inline_keyboard=rows)
    # similar for IN_PROGRAM (Mode 4), NOT_JOINED (Mode 5); NORMAL keeps existing 8-button layout
```

The caller (render_main_card / fire_and_forget_card_render) resolves `Settings` from Dishka once at handler level and forwards `settings.call.webapp_url`. If URL is None (dev without ngrok), the edit button is omitted; trainee still sees data, just cannot tap through to the webapp. No popup; it's a clean degradation (`settings.call.webapp_url` is validated as required in production deploy).

Extend `_build_mode_body(card: PotentialCardData) -> str`:
```python
if card.mode == CardMode.REJECTED:
    # find last CONTACT_REJECTED event to extract reason/date
    rejected_ev = next(
        (e for e in reversed(card.events) if e.event_type == EventType.CONTACT_REJECTED),
        None,
    )
    date_iso = rejected_ev.created_at.strftime(_DD_MM_YYYY) if rejected_ev else ""
    reason = str(rejected_ev.payload.get("reason_ru", "")) if rejected_ev else ""
    if _lang_var.get() == "uz":
        reason = str(rejected_ev.payload.get("reason_uz", "")) if rejected_ev else ""
    # truncate to 30 chars per main-card.md
    if len(reason) > 30:
        reason = reason[:30] + "..."
    return MainCardTemplates.mode_3_banner(date_iso=date_iso, reason=reason)
# similar IN_PROGRAM / NOT_JOINED
```

- [ ] **Step 4: Run tests + commit.**

```bash
git add potential/features/potential_pipeline/render/main_card.py potential/features/potential_pipeline/templates/main_card.py tests/potential/features/potential_pipeline/test_main_card_mode3.py
git commit -m "feat(S5-7): main-card Mode 3 keyboard + banner + popup templates"
```

---

### Task 8: `track_b_line.py` renderer (14 state lines)

**Files:**
- Create: `potential/features/potential_pipeline/render/track_b_line.py`
- Test: `tests/potential/features/potential_pipeline/test_track_b_line.py`

- [ ] **Step 1: Write failing tests** — full output RU + UZ substring for each of 14 states per `main-card.md §"Все состояния трека Б"`.

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Implement `build_track_b_line(state: AnalysisTrackState) -> str`**

```python
# potential/features/potential_pipeline/render/track_b_line.py
from __future__ import annotations

from typing import Final

from libs.i18n import _lang_var, _plural_ru, _plural_uz
from potential.features.potential_pipeline.templates.analysis_templates import (
    AnalysisMainLineTemplates,
)
from potential.models.enums import ReasonCode, TrackStateKind
from potential.models.track_state import AnalysisTrackState

_DD_MM_YYYY: Final[str] = "%d.%m.%Y"


def build_track_b_line(state: AnalysisTrackState) -> str:
    """Return a single main-card Track B status line per main-card.md."""
    if state.kind == TrackStateKind.EMPTY:
        return AnalysisMainLineTemplates.analyses_not_scheduled()

    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        return _build_analysis_active_line(state)

    if state.kind == TrackStateKind.TREATMENT_ACTIVE:
        return _build_treatment_active_line(state)

    if state.kind == TrackStateKind.CLOSED_SUCCESS:
        return _build_closed_success_line(state)

    # CLOSED_NEGATIVE
    return _build_closed_negative_line(state)


def _build_analysis_active_line(state: AnalysisTrackState) -> str:
    is_retake = state.is_retake
    if state.submitted_at is not None:
        submitted_iso = state.submitted_at.strftime(_DD_MM_YYYY)
        days = state.days_since_submit
        if days >= 5:
            return (
                AnalysisMainLineTemplates.retake_submitted_overdue(submitted_iso, days)
                if is_retake
                else AnalysisMainLineTemplates.analyses_submitted_overdue(submitted_iso, days)
            )
        return (
            AnalysisMainLineTemplates.retake_submitted_wait_result(submitted_iso)
            if is_retake
            else AnalysisMainLineTemplates.analyses_submitted_wait_result(submitted_iso)
        )

    assert state.appointment_date is not None
    appt_iso = state.appointment_date.strftime(_DD_MM_YYYY)
    if state.overdue_days > 0:
        return (
            AnalysisMainLineTemplates.retake_appointed_overdue(appt_iso)
            if is_retake
            else AnalysisMainLineTemplates.analyses_appointed_overdue(appt_iso)
        )
    return (
        AnalysisMainLineTemplates.retake_appointed_in_time(appt_iso)
        if is_retake
        else AnalysisMainLineTemplates.analyses_appointed_in_time(appt_iso)
    )


def _build_treatment_active_line(state: AnalysisTrackState) -> str:
    assert state.treatment_end_date is not None
    end_iso = state.treatment_end_date.strftime(_DD_MM_YYYY)
    if state.overdue_days > 0:
        return AnalysisMainLineTemplates.treatment_overdue(end_iso)
    return AnalysisMainLineTemplates.treatment_in_time(end_iso)


def _build_closed_success_line(state: AnalysisTrackState) -> str:
    if state.verdict == "ok" and state.submitted_at is not None:
        submitted_iso = state.submitted_at.strftime(_DD_MM_YYYY)
        return AnalysisMainLineTemplates.closed_analyses_ok(submitted_iso)
    # closed_success without verdict=ok is unexpected; render fallback
    return AnalysisMainLineTemplates.analyses_not_scheduled()


def _build_closed_negative_line(state: AnalysisTrackState) -> str:
    reason = state.closed_reason_ru if _lang_var.get() != "uz" else state.closed_reason_uz
    if len(reason) > 30:
        reason = reason[:30] + "..."
    rc = state.closed_reason_code
    if rc == ReasonCode.NO_SHOW.value and state.appointment_date is not None:
        return AnalysisMainLineTemplates.closed_analyses_no_show(
            state.appointment_date.strftime(_DD_MM_YYYY),
            reason_truncated=reason,
        )
    if rc == ReasonCode.NOT_TREATED.value and state.treatment_end_date is not None:
        # For treatment_failed need start date. We lack that in AnalysisTrackState;
        # expose as closed_at - treatment_duration? Simplest: use closed_at as the
        # treatment end + compute days via a separate helper.
        # DESIGN DECISION: we do NOT show exact start date here -- renderer shows
        # "Лечилась до {end_iso} (не прошла)" + reason. If UX needs "-дата start"
        # that's a spec refinement for S5.9 post-review.
        end_iso = state.treatment_end_date.strftime(_DD_MM_YYYY)
        return AnalysisMainLineTemplates.closed_treatment_failed(
            end_iso=end_iso,
            reason_truncated=reason,
        )
    if rc == ReasonCode.DOCTOR_REJECT.value:
        # Mode 3 handles doctor_reject at card-mode level (banner replaces tracks).
        # Falling here means the fold produced CLOSED_NEGATIVE before mode switched;
        # render the "rejected" line as a safety fallback.
        return AnalysisMainLineTemplates.rejected_by_doctor(
            date_iso=state.closed_at.strftime(_DD_MM_YYYY) if state.closed_at is not None else "",
            reason_truncated=reason,
        )
    return AnalysisMainLineTemplates.analyses_not_scheduled()
```

- [ ] **Step 4: Run tests + commit.**

```bash
git add potential/features/potential_pipeline/render/track_b_line.py tests/potential/features/potential_pipeline/test_track_b_line.py
git commit -m "feat(S5-8): track_b_line renderer for 14 main-card states"
```

---

### Task 9: Wire Track B line into main card + formatting layer

**Files:**
- Modify: `potential/features/potential_pipeline/render/formatting.py`
- Modify: `potential/features/potential_pipeline/render/main_card.py`
- Test: `tests/potential/features/potential_pipeline/test_main_card_tracks.py`

- [ ] **Step 1: Write failing test** asserting Mode 1 renders BOTH Track A + Track B lines (ORDER: A first, B second per `main-card.md §"Нижний блок — состояние треков"`).

- [ ] **Step 2: Run, verify fail.**

- [ ] **Step 3: Implement** — `format_candidate_state_lines(track_a, track_b, track_c)` in `formatting.py` returns `"<a_line>\n<b_line>"` (drop C line in Mode 1 because C is exclusive). Update `_build_mode_body` in `main_card.py` to call both `build_track_a_line` + `build_track_b_line` in Mode 1/NORMAL.

- [ ] **Step 4: Run tests + commit.**

---

### Task 10: Sub-card renders — `sub_analyses_waiting.py` + `sub_analyses_result.py` + `sub_treatment.py`

**Files:**
- Create: `potential/features/potential_pipeline/render/sub_analyses_waiting.py`
- Create: `potential/features/potential_pipeline/render/sub_analyses_result.py`
- Create: `potential/features/potential_pipeline/render/sub_treatment.py`
- Test: 3 matching test files

Each file mirrors S4's `sub_period.py` pattern: `build_sub_*_text` + `build_sub_*_keyboard` + `render_sub_*` + `fire_and_forget_sub_*_render` + `_pending_*_renders: set[Task]` + `_on_*_render_done` + `drain_pending_*_renders`.

- [ ] **Step 1: Failing tests for each** (~6 tests each: text+keyboard+RU+UZ+hint+fire-and-forget).
- [ ] **Step 2: Run fail.**
- [ ] **Step 3: Implement** all three.
- [ ] **Step 4: Run + commit** once.

```bash
git commit -m "feat(S5-10): sub-card renders (analyses waiting/result + treatment)"
```

---

### Task 11: Track B dispatcher `handle_analyses_entry`

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_b/__init__.py`
- Create: `potential/features/potential_pipeline/handlers/track_b/dispatcher.py`
- Test: `tests/potential/features/potential_pipeline/handlers/track_b/test_dispatcher.py`

Mirrors S4's `track_a/dispatcher.py`. Logic:

```python
if track_b.kind in (EMPTY, CLOSED_SUCCESS, CLOSED_NEGATIVE):
    await enter_analyses_picker(callback, state, contact_id, is_retake=False)
elif track_b.kind == ANALYSIS_ACTIVE:
    if track_b.submitted_at is not None:
        await render_sub_analyses_result(...)
    else:
        await render_sub_analyses_waiting(...)
elif track_b.kind == TREATMENT_ACTIVE:
    await render_sub_treatment(...)
else:
    logger.warning("track_b_dispatch_unknown_kind", ...)
```

- [ ] **Step 1–4** — TDD flow, parametrized test over 5 kinds × 2 submit states.

---

### Task 12: Wire `PotCard.ANALYSES` in `handlers/card.py`

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/card.py`
- Test: `tests/potential/features/potential_pipeline/test_card_handler.py`

- [ ] Remove `CardAction.ANALYSES` from `_DISABLED_ACTIONS`.
- [ ] Add `if action == CardAction.ANALYSES:` branch calling `handle_analyses_entry` (same lazy-import pattern as PERIOD).
- [ ] Add mode-guard branch BEFORE PERIOD/ANALYSES/OTHER/FINAL dispatch:
  ```python
  if card.mode in (CardMode.REJECTED, CardMode.IN_PROGRAM, CardMode.NOT_JOINED):
      if action in (CardAction.PERIOD, CardAction.ANALYSES, CardAction.OTHER, CardAction.FINAL):
          # popup based on mode
          popup_if(callback_answer, condition=True, text=<mode-specific>)
          return
  ```
  Note: `handle_pot_card_action` must fetch `card` once and pass `card.mode` to the mode-guard. This adds `card_fetcher` dependency to the existing handler (already present in S4). The extra fetch is absorbed — it's the same fetch the dispatcher would have done.
- [ ] Add tests for: ANALYSES delegates to dispatcher; Mode 3 blocks PERIOD/ANALYSES/OTHER/FINAL clicks with popup; Mode-guard popup copy matches template.

- [ ] **Step 4: Run + commit.**

```bash
git commit -m "feat(S5-12): wire ANALYSES action + mode-guard popups"
```

---

### Task 13: Analyses picker (initial + retake + reschedule)

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_b/analyses_picker.py` — serves BOTH initial scheduling (`is_retake=False`) and retake (`is_retake=True`, triggered from sub-treatment `[🧪 Пересдача]`).
- Create: `potential/features/potential_pipeline/handlers/track_b/analyses_reschedule_picker.py` — DatePicker for `[📅 Перенести]` on sub-analyses-waiting.
- Test: 2 matching test files.

Mirrors S4's `period_waiting_picker.py` + `period_reschedule_picker.py`. Key difference:

- `enter_analyses_picker(callback, state, contact_id, *, is_retake: bool, previous_treatment_event_id: int | None = None)` — takes retake flag; stores in FSM data.
- `on_calendar_step` SAVE handler calls `saver.save_analyses_appointment(contact_id, telegram_id, appointment_date=chosen, is_retake=is_retake_flag, previous_treatment_event_id=prev_tid)` reading retake flag from FSM data.

- [ ] **Steps 1–4** — TDD per handler.

---

### Task 14: Sub-analyses-waiting button handlers — `[✅ Пришла]` / `[❌ Не пришла]` flow + `[◀ Назад]`

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_b/analyses_submit.py` — `[✅ Пришла]` single-event handler (writes `analysis_submitted`).
- Create: `potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py` — `[❌ Не пришла]` TextInputWithLLMFlow (writes `action_cancelled(no_show)`).
- Create: `potential/features/potential_pipeline/handlers/track_b/sub_card_buttons_track_b.py` — `WAITING_BACK` / `RESULT_BACK` / `TREATMENT_BACK` handlers (re-render main card).
- Test: 3 matching test files.

`analyses_submit.py` — single `@inject` handler on `TrackBSub.filter(F.action == TrackBSubAction.WAITING_ARRIVED)`:
- Fetch card, read `track_b.appointment_event_id`.
- Call `marker.mark_analysis_submitted(..., previous_event_id=appointment_event_id, submitted_at=business_today())`.
- Re-fetch + `fire_and_forget_card_render`.

`analyses_cancel_flow.py` — mirrors S4's `period_cancel_flow.py`:
- `AnalysesCancelSG(waiting_input, waiting_confirm, waiting_manual, waiting_manual_confirm)`.
- `create_text_input_llm_router(config)` with `entry_filter=TrackBSub.filter(F.action == WAITING_NO_SHOW)`.
- Consumer SAVE handler reads `ctx.reason_ru/uz` + `appointment_event_id` from card → `canceller.cancel_analyses_no_show(...)` → re-render main card.
- Consumer CANCEL handler → `state.set_state(None)` → re-render sub_analyses_waiting.

`sub_card_buttons_track_b.py` — three back-to-main handlers.

- [ ] **Steps 1–4.**

---

### Task 15: Sub-analyses-result button handlers — 3 verdicts

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_b/verdict_ok.py` — `[✅ Всё ок]` single-event handler (writes `analysis_result(verdict=ok)`).
- Create: `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py` — `[🤒 Лечение]` COMPOUND flow: text input (description) → date picker (end_date) → `append_many` txn.
- Create: `potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py` — `[🔴 Не подходит]` TextInputLLMFlow → `append_many` txn (analysis_result + contact_rejected).
- Test: 3 matching test files.

`verdict_ok.py` — pattern identical to `analyses_submit.py` but uses `recorder.record_verdict_ok`.

`verdict_treatment_flow.py` — NEW compound-flow pattern:

```python
class VerdictTreatmentSG(StatesGroup):
    waiting_description_input = State()
    waiting_description_confirm = State()
    waiting_description_manual = State()
    waiting_description_manual_confirm = State()
    waiting_end_date = State()


def create_verdict_treatment_router() -> Router:
    """Compound flow: TextInputWithLLM (description) -> DatePicker (end_date).

    Stage 1 SAVE stores description in FSM data + transitions to waiting_end_date.
    Stage 2 (calendar select) reads description + end_date + submits
    record_verdict_treatment (append_many 2-event txn: analysis_result +
    action_scheduled(kind=treatment)).
    """
    parent = Router(name="verdict_treatment_flow")

    # Stage 1: TextInputWithLLM for description
    text_cfg = TextInputLLMConfig(
        states=VerdictTreatmentSG,  # only the first 4 states used
        entry_filter=TrackBSub.filter(F.action == TrackBSubAction.VERDICT_TREATMENT),
        prompt_text=<VerdictTreatmentTemplates.prompt_description>,
        confirm_text=<VerdictTreatmentTemplates.confirm_description>,
        manual_prompt_text=<VerdictTreatmentTemplates.manual_description>,
        llm_failed_text=<VerdictTreatmentTemplates.llm_failed_description>,
        btn_save_label=<VerdictTreatmentTemplates.btn_save>,
        btn_edit_label=<VerdictTreatmentTemplates.btn_edit>,
        btn_cancel_label=<VerdictTreatmentTemplates.btn_cancel>,
    )
    parent.include_router(create_text_input_llm_router(text_cfg))

    # Stage 1 SAVE handler -- stores description to FSM data + transitions
    @parent.callback_query(
        StateFilter(
            VerdictTreatmentSG.waiting_description_confirm,
            VerdictTreatmentSG.waiting_description_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.SAVE),
    )
    @inject
    async def stage1_save_transition_to_date(
        cb: CallbackQuery,
        state: FSMContext,
        bot: FromDishka[Bot],
    ) -> None:
        ctx = await build_save_context(cb, state)
        await state.update_data(
            description_ru=ctx.reason_ru,
            description_uz=ctx.reason_uz,
            description_lang=ctx.original_lang,
            description_normalized=ctx.normalized_by_llm,
        )
        await state.set_state(VerdictTreatmentSG.waiting_end_date)
        # Edit message to DatePicker for end_date
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        kb = await calendar.start_calendar()
        kb.inline_keyboard.append([
            InlineKeyboardButton(
                text=VerdictTreatmentTemplates.btn_cancel_picker(),
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ])
        description_preview = ctx.reason_ru if lang != "uz" else ctx.reason_uz
        await edit_message(
            bot, chat_id=ctx.telegram_id, message_id=ctx.entry_msg_id,
            text=VerdictTreatmentTemplates.picker_title_end_date(description_preview),
            reply_markup=kb,
        )
        logger.info(
            "verdict_treatment_description_saved",
            contact_id=ctx.entity_id, telegram_id=ctx.telegram_id,
        )

    # Stage 1 CANCEL handler -- return to sub_analyses_result
    @parent.callback_query(
        StateFilter(
            VerdictTreatmentSG.waiting_description_input,
            VerdictTreatmentSG.waiting_description_confirm,
            VerdictTreatmentSG.waiting_description_manual,
            VerdictTreatmentSG.waiting_description_manual_confirm,
        ),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage1_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        # Return to sub_analyses_result -- preserve FSM data for sub-card read
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(contact_id=entity_id, telegram_id=telegram_id)
        fire_and_forget_sub_analyses_result_render(
            bot, telegram_id, contact=card.contact, state=card.track_b, msg_id=entry_msg_id,
        )

    # Stage 2: calendar select -- read description + submit txn
    @parent.callback_query(
        StateFilter(VerdictTreatmentSG.waiting_end_date),
        SimpleCalendarCallback.filter(),
    )
    @inject
    async def stage2_calendar_step(
        cb: CallbackQuery,
        callback_data: SimpleCalendarCallback,
        state: FSMContext,
        recorder: FromDishka[AnalysisVerdictRecorder],
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        lang = _lang_var.get()
        calendar = build_calendar(lang)
        selected, chosen = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        description_ru = str(data.get("description_ru", ""))
        description_uz = str(data.get("description_uz", ""))
        description_lang = str(data.get("description_lang", "ru"))
        description_normalized = bool(data.get("description_normalized", False))

        card = await card_fetcher.fetch_card(contact_id=entity_id, telegram_id=telegram_id)
        prev = card.track_b.submitted_event_id
        if prev is None:
            logger.warning(
                "verdict_record_no_active_submission",
                telegram_id=telegram_id, contact_id=entity_id,
            )
            await state.clear()
            return
        await state.clear()
        await recorder.record_verdict_treatment(
            contact_id=entity_id, telegram_id=telegram_id,
            previous_analysis_event_id=prev,
            doctor_note_ru=description_ru, doctor_note_uz=description_uz,
            original_lang=description_lang, normalized_by_llm=description_normalized,
            treatment_end_date=chosen,
        )
        card2 = await card_fetcher.fetch_card(contact_id=entity_id, telegram_id=telegram_id)
        fire_and_forget_card_render(bot, telegram_id, card2, msg_id=entry_msg_id)

    # Stage 2 CANCEL -- return to sub_analyses_result, data preserved
    @parent.callback_query(
        StateFilter(VerdictTreatmentSG.waiting_end_date),
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    @inject
    async def stage2_cancel(
        cb: CallbackQuery,
        state: FSMContext,
        card_fetcher: FromDishka[CardFetcher],
        bot: FromDishka[Bot],
    ) -> None:
        data = await state.get_data()
        telegram_id = cb.from_user.id
        entity_id = int(data.get("contact_id", 0))
        entry_msg_id = int(data.get("entry_msg_id", 0))
        await state.set_state(None)
        card = await card_fetcher.fetch_card(contact_id=entity_id, telegram_id=telegram_id)
        fire_and_forget_sub_analyses_result_render(
            bot, telegram_id, contact=card.contact, state=card.track_b, msg_id=entry_msg_id,
        )

    return parent
```

`verdict_rejected_flow.py` — standard TextInputWithLLMFlow. SAVE handler calls `recorder.record_verdict_rejected(...)` (2-event txn: analysis_result + contact_rejected). After success, `fire_and_forget_card_render(...)` re-renders in Mode 3.

- [ ] **Steps 1–4 per file** — TDD covering:
  - `test_verdict_ok_writes_result_event_and_renders_main`.
  - `test_verdict_treatment_stage1_stores_description_and_transitions_to_date_picker`.
  - `test_verdict_treatment_stage1_cancel_returns_to_sub_result`.
  - `test_verdict_treatment_stage2_calendar_pick_writes_txn_and_renders_main` (mocks recorder.record_verdict_treatment).
  - `test_verdict_treatment_stage2_cancel_returns_to_sub_result` (PM-S5-6 — partial flow cancellation does NOT write).
  - `test_verdict_rejected_save_writes_txn_and_renders_mode3`.
  - PM-S5-6: `test_verdict_treatment_abandoned_between_stages_writes_nothing`.

---

### Task 16: Sub-treatment button handlers — `[🧪 Пересдача]` / `[📅 Продлить]` / `[❌ Не лечилась]`

**Files:**
- Create: `potential/features/potential_pipeline/handlers/track_b/treatment_retake_picker.py` — `[🧪 Пересдача]` → DatePicker → `save_analyses_appointment(is_retake=True, previous_treatment_event_id=...)`.
- Create: `potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py` — `[📅 Продлить]` COMPOUND text+date flow → `prolong_treatment(...)`.
- Create: `potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py` — `[❌ Не лечилась]` TextInputWithLLMFlow → `cancel_treatment_not_treated(...)`.
- Test: 3 matching test files.

`treatment_retake_picker.py` — reuses `analyses_picker.py::enter_analyses_picker` pattern with `is_retake=True`, `previous_treatment_event_id=track_b.treatment_event_id`. Entry: `TrackBSub.filter(F.action == TREATMENT_RETAKE)`.

`treatment_prolong_flow.py` — IDENTICAL compound-flow structure to `verdict_treatment_flow.py` but calls `prolonger.prolong_treatment(...)` at stage 2 instead.

`treatment_cancel_flow.py` — standard TextInputWithLLMFlow wrapping `canceller.cancel_treatment_not_treated(...)`.

- [ ] **Steps 1–4 per file.**

---

### Task 17: Register all Track B routers in `register_all`

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/__init__.py`
- Test: `tests/potential/features/potential_pipeline/test_register_all_track_b.py`

Add all 9 new Track B routers to `register_all(router)` after existing Track A routers. Registration order within Track B block (Task 15 commentary):
1. `create_sub_card_buttons_track_b_router()` — WAITING_BACK / RESULT_BACK / TREATMENT_BACK single-event handlers.
2. `create_analyses_submit_router()` — WAITING_ARRIVED.
3. `create_verdict_ok_router()` — VERDICT_OK.
4. `create_analyses_picker_router()` — entry via dispatcher's `enter_analyses_picker` call (no CallbackData filter — `_NeverEntry()` sentinel like S4 `period_waiting_picker`).
5. `create_analyses_reschedule_picker_router()` — WAITING_RESCHEDULE.
6. `create_analyses_cancel_flow_router()` — WAITING_NO_SHOW.
7. `create_verdict_treatment_flow_router()` — VERDICT_TREATMENT.
8. `create_verdict_rejected_flow_router()` — VERDICT_REJECTED.
9. `create_treatment_retake_picker_router()` — TREATMENT_RETAKE.
10. `create_treatment_prolong_flow_router()` — TREATMENT_PROLONG.
11. `create_treatment_cancel_flow_router()` — TREATMENT_CANCEL.

- [ ] Regression test assert: `router.callback_query._handlers` count matches expected (sum of S2+S4+S5 handlers). Extend S4's analog test.
- [ ] **Commit.**

---

### Task 18: `PotentialMockHolder` + `PotentialTestProvider` analyis_service wiring

**Files:**
- Modify: `tests/potential/conftest.py`
- Ensure: `AnalysisService` AsyncMock + all 7 Protocols registered via `AnyOf[...]`.

Mirrors S4's `period_service` conftest wiring.

- [ ] **Commit.**

---

### Task 19: Scenario tests — 6 full cycles E2E via `test_pool` + real service

**Files:**
- Create: `tests/potential/scenarios/test_track_b_full_cycle.py`

Module-level `pytestmark = pytest.mark.xdist_group("call_bot_db")`.

Scenarios (expand each into a single test using the REAL `AnalysisService(writer=repo, bulk=repo)` + `test_pool`):

1. `test_analyses_cycle_appointed_submitted_ok` — schedule → submit → verdict_ok → state=CLOSED_SUCCESS.
2. `test_analyses_cycle_no_show` — schedule → cancel_no_show → state=CLOSED_NEGATIVE, reason_code=no_show.
3. `test_analyses_cycle_treatment_retake_ok` — schedule → submit → verdict_treatment → prolong ×1 → retake_schedule → submit → verdict_ok.
4. `test_analyses_cycle_treatment_cancel_not_treated` — schedule → submit → verdict_treatment → cancel_not_treated → state=CLOSED_NEGATIVE, reason_code=not_treated.
5. `test_analyses_cycle_rejected_flips_card_mode` — schedule → submit → verdict_rejected → `compute_card_mode` returns REJECTED.
6. `test_analyses_reschedule_chain` — schedule → reschedule ×3 → submit → verdict_ok → `extension_count==3` at submit-time (in intermediate state).

Each scenario uses real DB writes and asserts on compute_track_b + compute_card_mode outputs.

- [ ] **Commit.**

---

### Task 20: PM-S5 regression tests

**Files:**
- Modify: `tests/potential/repositories/test_candidate_events_repo.py`
- Modify: `tests/potential/services/test_analysis_service.py`

Add:
- **PM-S5-2 regression** (`test_candidate_events_repo.py`): `test_append_many_preserves_order_for_verdict_treatment` — write `[ANALYSIS_RESULT, ACTION_SCHEDULED]` via `append_many`, read via `get_for_contact`, assert order.
- **PM-S5-3 regression** (`test_analysis_service.py`): already covered by exact-dict assertions in Task 4 unit tests.
- **PM-S5-7 regression** (`test_analysis.py`): test_new_analyses_cycle_after_closed_treatment_resets_counters from Task 3 covers this.
- **PM-S5-8 regression** (`test_analysis_service.py`): test_save_uses_caller_provided_date_not_business_today from Task 4 covers.
- **PM-S5-9 regression** (`test_card_handler.py`): add `test_cached_keyboard_click_after_rejection_triggers_popup`.
- **PM-S5-10 Hypothesis property** (`test_analysis.py`): covered by `retake_depth_property` from Task 3.
- **PM-S5-11 regression test** (`test_sub_treatment_render.py`): `test_sub_treatment_truncates_long_description` — build `AnalysisTrackState` with `treatment_description_ru` = 60 lines × 50 chars = 3000 chars; assert rendered text length ≤ 3500 chars and ends with the "show full history" hint.
- **PM-S5-12 regression test (documentation only)** — PM entry + spec note in Task 22 suffice for S5; actual test belongs in S6 when archive flow is wired.

- [ ] **Commit.**

---

### Task 21: Track A dispatcher Mode-guard cross-check

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/card.py` (possibly split to helper module)
- Test: `tests/potential/features/potential_pipeline/test_card_handler_mode_guard.py`

Ensure Mode 3 (REJECTED) / Mode 4 (IN_PROGRAM) / Mode 5 (NOT_JOINED) / Mode 2 (OTHER_ACTIVE) all correctly block `PotCard.PERIOD` (already implemented in S4 without mode-check) via the new mode-guard branch from Task 12.

Parametrized test: `(mode, action) → popup_text` across 4×4 = 16 cases.

- [ ] **Commit.**

---

### Task 22: Update specs + rules + PROGRESS.md

**Files:**
- Modify: `docs/potential/analyses-flow.md` — remove all "Параллельно: UPDATE contacts SET rejected_at" lines; match implementation (event-only).
- Modify: `docs/potential/db-schema.md` — remove `rejected_at / archived_at / in_program_at` rows from the `contacts` table; add note referring to §5.5 architecture decision. Update event-payload examples to use `reason_ru` + `reason_uz` + `original_lang` + `normalized_by_llm` field names (kills the "Примеры ниже используют старые имена" stale warning).
- Modify: `docs/potential/main-card.md` — verify Track B states table matches implemented `compute_track_b`; verify Mode 3 render matches Task 7 output.
- Modify: `docs/potential/architecture.md` — mark S5 DONE in §17.
- Modify: `.claude/rules/development-plan.md` — mark S5 DONE; move description from "Pending" to completed-reference section.
- Modify: `.claude/rules/project-structure.md` — add all new Track B files to the tree.
- Modify: `.claude/rules/dependency-injection.md` — add `§23 AnalysisServiceProvider` documentation (mirrors S4's §22).
- Modify: `.claude/rules/handlers.md` — add `§37-39`: Track B handler patterns (dispatcher inside handle_pot_card_action, compound two-stage flow contract, Mode-guard popups).
- Modify: `CLAUDE.md` — update potential-pipeline section to note Track B shipped.

- [ ] **Commit.**

---

### Task 23: Post-work sequence (from `development-plan.md §3.2`)

- [ ] `/lint` — ruff + mypy + PyCharm diagnostics. Fix all findings. Main context only.
- [ ] `/test-quality` — Hypothesis + manual mutation analysis on the 8 targets from "Test-quality decisions". Main context only.
- [ ] `/audit` — complexity, dead code, security, typing, error handling. Main context only.
- [ ] `/pr-review-toolkit:review-pr` — **subagents REQUIRED** (the ONLY step with subagents). 6-pass parallel review. Fix every finding.
- [ ] `/commit` — final commit with review summary. Main context only.
- [ ] `/progress` — update PROGRESS.md with S5 completion entry. Main context only.

---

## Risks & follow-ups

- **Rename `complete_and_schedule` → `append_transactional`** in `CandidateEventsRepository`. Parameter names are misleading for S5's analysis_result+contact_rejected txn. Not blocking; add to post-S5 cleanup.
- **TypedDict for event payloads** — still deferred. Revisit after S7 when all 12 event types ship.
- **`cancel_treatment_not_treated` does not clear `treatment_end_date`** — when the card shows `🤒❌ Лечилась ... (не прошла)` it still needs the end date + start date. Task 3's `_build_closed_negative_line` currently renders without start date (there's no `treatment_start_date` field). If UX needs "Лечилась 21.04–02.05", S5 adds `treatment_start_date: date | None` to `AnalysisTrackState`. Decision for initial plan: omit — iteration 1 renders only end date + reason. Spec refinement noted.
- **Archive flow body (S6)** — when S6 wires real archive, the `[🗑 В архив]` button on Mode 3 needs to pass the rejection reason to the archive flow. Task 22 notes `contact_rejected.payload.reason_ru/uz/original_lang/normalized_by_llm` as the inherited payload.
- **Cancel preserves data pattern** — confirmed per PM-S4-3. Must NOT regress in Track B.

---

## Self-review checklist (pre-handoff to skill iteration)

- [x] Spec coverage: Track B states (14), Mode 3, all 3 verdicts, retake cycle, treatment prolong/cancel, no_show — all mapped to tasks.
- [x] No `TBD` / `implement later` placeholders in code snippets.
- [x] Type consistency: `AnalysisService` method names match Protocol method names throughout (`save_analyses_appointment`, `record_verdict_treatment`, etc.).
- [x] Callback prefix uniqueness: `trkb` (TrackBSub) vs `psub` (PeriodSub) — distinct.
- [x] PM-S5-N items each have a regression test listed.
- [x] Bilingual via `_t(ru, uz)` for every trainee-facing string.
- [x] Post-work `/lint /test-quality /audit /pr-review-toolkit:review-pr /commit /progress` sequence included as Task 23.
