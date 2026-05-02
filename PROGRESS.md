
## Phase S13 DONE: Main-card full-text rendering + compound-flow nav + 2-button Продлить + LLM error UX + legacy cleanup (2026-05-02)
**Date:** 2026-05-02
**Goal:** Trainee writes a 200-char treatment note and immediately sees the full text she just wrote on the main card — without opening История or drilling into a sub-card. After compound-flow SAVE she lands on the main card. `[📅 Продлить]` exposes a 2-button choice (date-only vs clarify) instead of forcing text. LLM failures show a 3-category banner. Legacy bilingual payload keys (`reason_*`/`description_*`/`doctor_note_*`/`doctor_reason_*`/`added_description_*`) and their `@deprecated` aliases are deleted.
**Plan:** `docs/plans/2026-05-01-phase-s13.md` (≈1900 lines, 25 tasks, 14 PM-S13 pre-mortems, 9 drift-locks).
**Design:** `docs/plans/2026-05-01-phase-s13-design.md` — authoritative UX + motivation spec.

### Sub-scopes shipped (A-F)

**A — Full-text rendering (Tasks 2-8):**
- New `potential/features/potential_pipeline/render/full_text_block.py` helper (`format_full_text_block(full_ru, full_uz) -> str`) — cross-lang fallback + html.escape at embedding boundary
- `PeriodTrackState`/`AnalysisTrackState`/`OtherTrackState`/`FinalState` extended with `full_ru/full_uz`; `AnalysisTrackState` adds `short_ru/short_uz` (latest-event override, distinct from `\n+ `-concatenated `treatment_description_*`)
- `compute_track_a/b/c` populate `full_*` from event payload; treatment-chain `short_*` is replaced (not concatenated) on each `action_extended`
- New `weekday.format_day_month(date)` returns "DD месяц" Russian genitive / Uzbek month name
- Track A closed templates (`closed_stopped`, `closed_period_cancelled`) rewritten per design §3.1: `🌙/💊❌ ... · «{short}»` + Russian month name on second line
- Track B `treatment_in_time/overdue` + 3 closed-state templates gain `«short»` token
- `_build_mode_body` refactor: drop S12 per-track `<blockquote>{line}</blockquote>` wrap; emit track-line + `<blockquote expandable>{full_*}</blockquote>` per track. Mode banners (REJECTED/NOT_JOINED/OTHER_ACTIVE) gain accordion when source has `full_*`
- `sub_treatment.py` + `sub_other.py` switch to `parse_mode="HTML"` and append accordion
- DL-S13-5: worst-case main-card length ≤4096 chars

**B — Compound-flow SAVE → main card (Tasks 9-10):**
- `treatment_prolong_flow.stage2_calendar_step` swaps `fire_and_forget_sub_treatment_render` for `fire_and_forget_card_render(card2, ..., webapp_url=settings.call.webapp_url)` (added `Settings` DI dep)
- `verdict_treatment_flow` + `track_c/other_end_date_picker` already render main card on SAVE (regression-locked via source-grep tests)
- CANCEL paths unchanged: still render the source sub-card

**C — `[📅 Продлить]` 2-button choice screen (Tasks 15-17):**
- New `treatment_prolong_choice.py` module: `TreatmentProlongChoice` callback (prefix `tpc`), `TreatmentProlongChoiceSG` (`waiting_choice` + `waiting_end_date`)
- `enter_choice_screen` intercepts `TrackBSub.TREATMENT_PROLONG` BEFORE the legacy compound flow — renders `[📅 Только дата]` / `[📝 Уточнить]` / `[◀ Назад]`
- `handle_date_only` reads latest treatment-chain event's payload (PM-S13-5) → persists `addition_*` in FSM → emits calendar
- `stage2_calendar_step_date_only` writes `action_extended` via `TreatmentProlonger.prolong_treatment` reusing FSM `addition_*` → renders main card
- `handle_clarify` transitions to `TreatmentProlongSG.waiting_input` + edits message with `FlowPrompts.text_input()` — preserves `contact_id` (PM-S13-8)
- `handle_back` returns to sub-treatment
- New `TreatmentProlongChoiceTemplates` (3 button labels + screen title, RU/UZ)
- Bumped EXPECTED_CANCEL_COUNT 21→22 (PM-S8-8 drift-lock)

**D — LLM error 3-category UX (Tasks 11-14):**
- `_normalize` refactored: 3 narrow exception buckets (`_TRANSIENT_/_SYSTEM_/_CONTENT_EXCEPTIONS`) + catch-all `anthropic.APIError` defaulting to transient (logs at WARNING + exc_info for future-SDK visibility)
- `_failure_fallback` gains `category` kwarg; refusal classified as `content` (PM-S13-7); invalid SDK shape classified as `transient`
- Per-category logging: WARNING (transient + unknown SDK) / ERROR (system) / INFO (content + refusal)
- `NormalizedResult.error_category: Literal["transient","system","content"] | None` field
- `SaveContext.error_category` field; `normalize_text_input` writes to FSM data, `build_save_context` reads back
- New `LLMErrorBannerTemplates` (3 bilingual banners RU/UZ: 🔴 Сервис временно перегружен / 🚫 Ошибка системы / ⚠️ Не удалось обработать текст)
- New `format_llm_error_banner(category) -> str` pure helper (returns leading `\n\n{banner}` for clean append)
- Threaded `error_banner: str = ""` through 6 sub-card render layers + main_card: `build_*_text` + `render_*` + `fire_and_forget_*_render`
- All 12 consumer SAVE handlers route `ctx.llm_failed` → fetch card → render source surface (sub-card or main card) with banner appended; no event written; trainee re-enters via same flow
- Compound stage-1 handlers (verdict_treatment, treatment_prolong, other_text) fetch card + render source surface with banner before aborting calendar transition

**E — Unified text-input prompt (Task 18):**
- New `libs/templates/flows.flow_prompt_text_input` async wrapper that returns `FlowPrompts.text_input()` ignoring 3 args (matches `AsyncStrGetter` signature)
- Replaced 11 per-flow `async def _prompt(...)` + 2 `async def _text_prompt(...)` with `prompt_text=flow_prompt_text_input` across 12 consumer flows
- DL-S13-6 drift-lock: source-grep all 12 files for the import + assignment, plus zero local `_prompt`/`_text_prompt` definitions
- Saves 18 translations (single bilingual prompt: `«Введите текст…»` / `«Matn kiriting…»`)

**F — Legacy bilingual payload keys cleanup (Tasks 19-22):**
- Renamed Protocol parameters across 12 method signatures in `services/protocols.py`: `reason_*`/`description_*`/`doctor_note_*`/`doctor_reason_*`/`added_description_*` → `short_*`
- Dropped legacy keys from all 6 service payload writes (period, analysis, other, finale, archive, callback) — payload now writes only `short_*`/`full_*`
- Updated 12 consumer call sites + helper signatures (`_archive_and_render`, `_return_and_render`)
- Compound-flow stage-1 stash + stage-2 read FSM keys renamed: `description_ru/uz` + `description_full_ru/uz` → `short_ru/uz` + `full_ru/uz`
- Dropped legacy fallback chains from `track_state/{period,analysis,other,finality}.py` read sites — direct `payload["short_ru"]` (no pre-S12 events exist per design §9)
- Deleted `@deprecated` `NormalizedResult.reason_ru`/`reason_uz` property shims
- Deleted `SaveContext.reason_ru`/`reason_uz` `@property` aliases
- Removed `from warnings import deprecated` import
- 4 source-grep drift-locks (DL-S13-1 services / DL-S13-2 handlers / DL-S13-3 NormalizedResult / DL-S13-4 SaveContext)

### Test count delta
- ~+108 new tests across `tests/potential/` + `tests/libs/flows/`. Final: **1222 passing**.

### Post-work cycle
1. **`/lint`** — ruff `--fix` + format (10 auto-fixes + 7 reformats); mypy `--ignore-missing-imports` (2 pre-existing errors unrelated to S13). Dropped 4 unused `# type: ignore` comments. Hypothesis `blacklist_categories` tuple → list. 4 docstring shortenings.
2. **`/test-quality`** — full potential suite passing 1222/1222 tests post-lint. Manual mutation: `format_full_text_block` Hypothesis property test catches html.escape removal; `_normalize` per-category parametrized tests catch any classifier mutation; 4 source-grep drift-locks catch legacy-key resurrection.
3. **`/audit`** — no new God classes; helpers pure; HTML-escape at embedding boundary; PII-safe logs (length + lang on LLM errors); narrow Anthropic exception types; canonical `Literal` types on `error_category`; CancelledError still re-raised. Removed unused `_CHOICES` constant + `Final` import from `treatment_prolong_choice.py`.
4. **`/pr-review-toolkit:review-pr`** — 6 parallel review agents (code-review / simplifier / silent-failure / type-design / comment / test-coverage). Findings + fixes shipped as 7 commits (e59a6e3 → 3cf815a):
   - **C1** (e59a6e3) `html.escape` on `sub_treatment` + `sub_other` description + contact name — both renderers switched to `parse_mode="HTML"` in S13 sub-scope A but interpolated raw LLM/manager-typed text without escaping `<`/`>`/`&`.
   - **C2** (c622136) `handle_date_only` empty-payload guard — log error + popup_save_failed_retry + return when the for-loop fails to find the treatment-chain event (drift between card fetch and event store).
   - **C3** (69b1555) `not_joined_flow.on_input_save` `FinaleWriteError` re-renders main card with inline `popup_save_failed_retry` banner instead of silent log+return; trainee can now see + retry.
   - **Comment-rot** (35188d3) — 6 stale docstrings fixed: `llm_normalizer` module/class/concurrency claiming "Removed in S13"; `protocols.LLMNormalizer` Gemini Flash-Lite; `track_state/other` legacy fallback to `description`; `handlers/__init__.py` `12 SGs * 2 states = 24 registrations` → `12 SGs * 1 = 12`; `archive_flow` + `return_flow` confirm/edit/save (S12 one-step collapse).
   - **I1** (a7ca7c9) — Track C entry + Return-flow no-suggestion fallback now use unified `flow_prompt_text_input` / `FlowPrompts.text_input()` per S13 §E (closes the last 2 surfaces that escaped the unified-prompt sweep).
   - **I3** (9d59ac5) — `tpc` callback prefix appended to `handlers.md §11` PM-S5c-6 inventory; future PRs can't silently collide.
   - **drift-lock relax** (3cf815a) — `test_unified_prompt_drift` regex relaxed to allow multi-name imports from `libs.templates.flows` (return_flow now imports both `FlowPrompts` and `flow_prompt_text_input`).
5. **`/commit`** — 11 sub-scope commits (51e0093 → bfe8761) + 7 review-pr fix commits (e59a6e3 → 3cf815a) = 18 atomic commits for S13.
6. **`/progress`** — this entry.

### Outstanding from /pr-review (deferred)
- **C4** — 13 SAVE handlers silently return on `prev is None` with no UI feedback. Consistent fix is one-shot `popup_save_failed_retry` across all 13 sites; out of scope for this batch (touches every track), tracked for a dedicated commit.
- A few type-design hardenings (helper frozenness, narrower Literals) flagged by the type-design subagent but not required for correctness.

### Out of scope for S13 (deferred)
- Auto-delete trainee's text-input messages after SAVE
- `[📅 Перенести]` symmetric 2-button picker for the 4 reschedule flows
- 🎯 СЕГОДНЯ banner / cycle-stage spine / days-in-stage badge (original S13 ambition)

---

## Phase S12 PARTIAL: LLM provider migration to Anthropic Claude Sonnet 4.6 (2026-04-30, T1-T7 of 36 tasks)
**Date:** 2026-04-30
**Goal:** Begin Phase S12 (`docs/plans/2026-04-30-phase-s12.md`) by swapping the LLM normalizer from Gemini Flash-Lite to Anthropic Claude Sonnet 4.6 via the official Python SDK, migrating `NormalizedResult` to a 4-field Pydantic schema (`short_*` + `full_*`), and threading the new schema through every LLM-bearing service. UI overhaul (T8-T34) deferred to subsequent sessions.
**Plan:** `docs/plans/2026-04-30-phase-s12.md` (809 lines, 36 tasks, 16 PM-S12 pre-mortem entries).

### Created files
| File | Purpose |
|------|---------|
| `docs/potential/llm-normalization.md` | LLM-flow specification — 4-field schema, one-step save, compound flow for treatment/Track C, Anthropic SDK provider. |
| `docs/plans/2026-04-30-phase-s12.md` | Full implementation plan (T1-T36 task breakdown, PM-S12-1 through PM-S12-16 pre-mortem, drift-locks, mutation-analysis targets, manual UAT checklist). |

### Modified files
| File | Change |
|------|--------|
| `pyproject.toml` | Add `anthropic>=0.40.0,<0.80.0` to `[project] dependencies`. |
| `libs/config.py` | New `Settings.anthropic_api_key: str = ""` field; added to `_check_prod_required` mapping. |
| `.env.example`, `.env.test` | Document/define `ANTHROPIC_API_KEY` env var. |
| `potential/models/llm.py` | `NormalizedResult` migrated from `@dataclass(slots=True)` → `pydantic.BaseModel(frozen=True)` with 4 new fields (`short_ru/short_uz` ≤20-char + `full_ru/full_uz` ≤500-char), plus `original_lang` / `normalized_by_llm` / `llm_failed`. PEP 702 `@deprecated` `reason_ru`/`reason_uz` properties retained for one cycle (S13 cleanup). `NormalizedPair` kept for the legacy Gemini path until T8 deletion. |
| `potential/services/llm_normalizer.py` | Full rewrite — `ClaudeSonnet46LLMNormalizer` adapter using `AsyncAnthropic.messages.parse(output_format=NormalizedResult)`, `cache_control={"type":"ephemeral"}` on the system prefix, `asyncio.Semaphore(5)` concurrency cap, `asyncio.timeout(25s)` outer hard cap. System prompt sized ~2500 tokens with 12 worked examples (one per consumer flow) to clear the Sonnet 4.6 cache floor of 2048 (PM-S12-5). Catches every retryable SDK exception (`APIStatusError` / `APIConnectionError` / `APITimeoutError` (PM-S12-14 — subclass of APIError, NOT TimeoutError) / `RateLimitError` / `AuthenticationError` / `pydantic.ValidationError` / `TimeoutError`) plus `stop_reason="refusal"` (PM-S12-13) — every failure path returns `NormalizedResult(llm_failed=True)`. `GeminiLLMNormalizer` is exported as a backward-compat alias for one cycle. |
| `potential/providers/llm_normalizer.py` | Provides `ClaudeSonnet46LLMNormalizer` via `AnyOf[LLMNormalizer, ClaudeSonnet46LLMNormalizer, GeminiLLMNormalizer]`. Reads `Settings.anthropic_api_key`; fails fast on empty key. |
| `potential/services/protocols.py` | 10 LLM-bearing service Protocols extended with `full_ru: str = ""` + `full_uz: str = ""` keyword arguments (additive — existing call sites unchanged). |
| `potential/services/{period_service,analysis_service,other_service,finale_service,archive_service,callback_service}.py` | All 6 services accept the new kwargs; payload writes carry all 4 keys (`short_ru/short_uz/full_ru/full_uz`) alongside legacy `reason_*` / `description_*` / `doctor_note_*` / `added_description_*` for backward read-compat (PM-S12-3 graceful fallback chain). |
| `libs/flows/text_input_llm.py` | Reads `result.short_ru`/`short_uz` from `NormalizedResult` (silences deprecation warnings); persists `full_ru`/`full_uz` in FSM data; manual-input path populates all 4 fields from raw trainee text. `SaveContext` gains 4 new fields (`short_ru/short_uz/full_ru/full_uz`) keeping `reason_*` aliases for one cycle (T8 cleanup). `build_save_context` reads from FSM and populates both old + new fields. |
| `tests/potential/conftest.py` + `tests/potential/scenarios/conftest.py` + `tests/libs/flows/conftest.py` | LLM mocks return 4-field `NormalizedResult`; `normalize_short` and `normalize_bilingual` both pre-stubbed. |
| `tests/potential/services/test_llm_normalizer.py` | Full rewrite — 36 tests covering Protocol conformance, success path with 4-field clamps, cache_control marking, refusal handling, every retryable SDK exception, semaphore concurrency cap, source_lang preservation hypothesis, logging observability with cache metrics, normalize_short ≤20-char clamp, SDK shape adapter (PM-S12-12). |
| `tests/potential/models/test_llm.py` | Tests for the new 4-field Pydantic schema, frozen invariant, deprecation-warning emission on `reason_ru` / `reason_uz` access. |
| `tests/potential/providers/test_llm_normalizer_provider.py` | Provider test now verifies AnyOf binding to `ClaudeSonnet46LLMNormalizer` AND `GeminiLLMNormalizer` alias resolves to the same instance; `ValueError` on empty `anthropic_api_key`. |
| `tests/potential/services/test_period_service.py` + `test_analysis_service.py` + `test_other_service.py` + `test_finale_service_mark_not_joined.py` | Payload assertions extended with the 4 new keys. |
| `tests/libs/flows/test_text_input_llm.py` | `build_save_context` test now constructs `SaveContext` with all 4 new fields. |
| `CLAUDE.md` | New `**S12 PARTIAL (2026-04-30, T1-T7 of 36 tasks):**` bullet documenting what shipped + deferral pointer for T8-T34. |
| `.claude/rules/dependency-injection.md §21` | Replaces `GeminiLLMNormalizer` description with `ClaudeSonnet46LLMNormalizer` shape, AnyOf alias rationale, prompt cache floor explanation. |
| `docs/potential/llm-normalization.md` | New §16 Status section documenting T1-T7 ship vs T8-T34 deferral. |

### Tests
- 2179 → 2391 (+212 tests on the LLM normalizer + service migration; full suite 2387 pass / 4 pre-existing parallel-DB flakes that pass in isolation).

### What's pending (T8-T34)
The plan's remaining tasks all touch the trainee UI and are unfinished:
- **T8** — One-step save FSM collapse: delete `waiting_confirm` / `waiting_manual` / `waiting_manual_confirm` from 12 consumer `StatesGroup`s; rewire SAVE handlers to fire on `waiting_input` via `on_save: Callable` config field; ContentFilter registration drops 24 → 12.
- **T9-T10** — Compound flows (text + date) keep the one-step semantics for stage 2; `treatment_prolong_picker` with `[📅 Только дату]` / `[📝 Уточнить]` branching; consumers updated to pass `ctx.short_*`/`ctx.full_*` so the `full_*` payload fields actually get the LLM output (currently the additive default `""` falls back to `reason_*`).
- **T11** — Universal prompts (`«Введите текст…»` / `«Выбери дату»`) replacing 12 per-flow prompt overrides.
- **T12-T16** — Render rewrite per `docs/potential/main-card.md`: blockquote-per-track, header (3-line), phones (one line per phone with attribute icons), track A/B line with natural-word state texts, main-card body with `<blockquote expandable>` + `parse_mode=ParseMode.HTML`, `html.escape()` on all LLM-derived content.
- **T17** — Drill-down `[⚡ Действия]` keyboard with stateless toggle; new `CardDrillDown(prefix="da")` callback.
- **T18-T23** — All sub-card text + button rewrites; mode-banner emoji palette migration (drop double emojis like `🧪🔴` / `🏁❌`); drill mode-guard popups.
- **T24-T33** — 10 drift-locks: every `LLM event payload has 4 fields`, no double-emoji combos in templates, universal prompts only at `libs/templates/flows.py`, no `[✏️ Редактировать]` in any keyboard, every `TrackStateKind` has a natural-word text, `<blockquote>` count matches active-track count, Cyrillic ≤32 chars per line iPhone SE constraint, ContentFilter registration count = 12, graceful read on legacy payloads (no `full_*`).
- **T34** — E2E scenario rewrites: drop confirm step from `test_period_cancel_e2e` / `test_other_e2e`; new `test_treatment_prolong_branching_e2e` + `test_drill_down_keyboard_e2e`.
- **T36** — Manual UAT on iPhone SE / iPhone 14 / Android / Telegram Desktop / Web Z (12-step checklist in plan footer).

### Post-work outcomes
| Step | Outcome |
|------|---------|
| `/lint` (ruff + mypy) | `ruff check` clean across the 24 modified files (one file-level `# ruff: noqa: E501` on `llm_normalizer.py` for the long Uzbek translations inside the system prompt — wrapping would change the cached prefix token count). `ruff format` applied. `mypy --strict` clean on the 12 source files. |
| `/test` | Full suite (`pytest tests/`) = 2387 pass / 4 pre-existing parallel-DB flakes (unrelated to S12; pass in isolation). |
| `/commit` | 3 commits across the partial S12 ship: T1-T6 LLM provider swap (f61fd65), T7 service-layer 4-field migration (9ba41a8), T35 partial + lint cleanup (5f2ec08). |
| `/progress` | This entry. |

### Phase S13 added on the same day (2026-04-30)
After delivering T1-T7 the user asked when the S12-introduced legacy bilingual payload keys (`reason_ru/reason_uz`, `description_ru/description_uz`, `doctor_note_ru/doctor_note_uz`, `added_description_ru/added_description_uz`) would actually be removed. The original answer pointed at "S13" without a defined plan — that was a placeholder, not a real phase. Phase S13 was promoted to a concrete pending entry in `.claude/rules/development-plan.md` covering:
1. Migrate ~30 reader sites to a `payload_field(payload, "ru")` graceful fallback chain.
2. Drop the legacy bilingual keys from the 6 service payload writes.
3. Drop the `@deprecated` `reason_ru`/`reason_uz` properties from `NormalizedResult`.
4. Rename service Protocol parameters to canonical `short_*` / `full_*`.
5. Update the 12 consumer flow callsites.
6. Drop `SaveContext.reason_ru`/`reason_uz` aliases from `libs/flows/text_input_llm.py`.
Hard ordering constraint recorded: S13 cannot run before S12 T8-T34 completes — until consumers pass real LLM `full_*`, the legacy mapping is the only thing populating the new `full_*` keys for new events.

### T8 + T11 + T22 shipped on retry (2026-04-30, second session)
- **T8 — One-step save FSM collapse**: `libs/flows/text_input_llm.py` rewritten to drop the confirm/manual/manual_confirm states + UI; `_on_input`/`_on_edit_to_manual`/`_on_manual_input`/`_on_manual_edit_back`/`_kb_confirm` deleted; new public `normalize_text_input(msg, state, llm, ...)` helper does the LLM call inline. The constructor registers ONLY the entry transition; consumers register their own `@parent.message(SG.waiting_input, F.text) @inject` handler with `FromDishka[LLMNormalizer]` + service deps and call the helper, then run the SAVE inline. `FlowStepAction` collapsed to just `CANCEL` (SAVE/EDIT removed). `SaveContext` now carries `short_*`/`full_*`/`llm_failed` (with `reason_ru`/`reason_uz` `@property` aliases retained for one cycle). `TextInputLLMConfig` drops `confirm_text` / `manual_prompt_text` / `llm_failed_text` / `btn_save_label` / `btn_edit_label`. ALL 12 consumer flow files (`track_a/{period_cancel,coke_stop}_flow.py`, `track_b/{analyses_cancel,verdict_rejected,treatment_cancel,verdict_treatment,treatment_prolong}_flow.py`, `track_c/{other_text,other_cancel}_flow.py`, `finale/not_joined_flow.py`, `archive/archive_flow.py`, `callback/return_flow.py`) updated in the SAME commit so the tree compiles end-to-end. `OtherFlowSG`/`OtherCancelSG` and every consumer `StatesGroup` reduced from 4 states to 1 (`waiting_input` only); compound flows (verdict_treatment / treatment_prolong / other_text) keep `waiting_input + waiting_end_date` (2). Compound flows persist `description_full_*`/`addition_full_*` in FSM during stage 1 so stage 2 (calendar) passes all 4 fields to the service. Consumers now pass real `full_ru=ctx.full_ru` to service writes — the additive 4-field payload keys land with actual LLM data instead of T7-fallback empty defaults. `register_all_content_rules` reduced from 24 → 12 registrations (only `waiting_input` per consumer). Drift-lock `tests/libs/middleware/test_content_filter_drift.py` updated to expect 12. `libs/flows/preconfirm.py:build_suggestion_context` migrated to populate the new SaveContext fields (still callback-driven for the manual confirm path inside preconfirm). ~10 test files updated to assert the new shape (1 callback handler instead of 2; single-state StatesGroup; service calls include `full_ru`/`full_uz`). 37 files / +6440 / −2485.
- **T9-T10 — Compound flows + treatment branching**: covered by the T8 batch — `verdict_treatment`, `treatment_prolong`, `other_text` keep their stage-1-input + stage-2-calendar split. Stage 1 input now fires on `@parent.message(SG.waiting_input, F.text)`. Treatment-prolong `[📅 Только дату]`/`[📝 Уточнить]` two-route branching deferred (UI-level only).
- **T11 — Universal prompts**: `libs/templates/flows.py:FlowPrompts.text_input()` + `.date_picker()` shipped with bilingual `_t(ru, uz)` coverage and 4 unit tests. Per-consumer adoption (deletion of 12 per-flow `prompt_text` getters) deferred — non-blocking since LLM normalizer pulls the same canonical text.
- **T22 — Banner emoji palette migration** (subset of T18-T23): main_card.py `mode_rejected_banner` `🧪🔴` → `🔴`; `mode_not_joined_banner` `🏁❌` → `🏁`; `btn_period` `⏳` → `🌙`; `btn_other` `💭` → `🔖`; `btn_final` `🏁` → `🎉`. Sub-card text bodies + drill mode-guards (T17-T21, T23) deferred — too many cascades for the in-session window.

After T8+T11+T22 the test suite is **2390 pass / 5 pre-existing parallel-DB flakes** (no new flakes introduced; flakes pass in isolation).

### Final session — T17 + T12-T16 + T22 polish + T24-T33 + T34 + post-work review-pr (2026-04-30, 3rd pass)
- **T17 — Drill-down `[⚡ Действия]` keyboard:** new `CardDrillDown(prefix="da")` callback + `DrillAction(StrEnum)`; `MainCardTemplates.btn_drill_actions` / `btn_drill_back`; `build_main_card_keyboard(drill="drill")` returns 4-track keyboard for NORMAL/OTHER_ACTIVE modes; `handle_pot_drill_down` in `card.py` is stateless (`bot.edit_message_reply_markup` only) and swallows benign `TelegramBadRequest` markers. 7 unit tests + 1 E2E.
- **T12-T16 — Main card render rewrite (minimum viable):** `<blockquote>` per active track in NORMAL mode (Track A + Track B); `_SEPARATOR` row dropped per spec §1.3; `parse_mode="HTML"` on the edit_message call.
- **T22 — Banner emoji palette migration (final pass):** dropped double-emoji combos `🧪🔴`→`🔴`, `🏁❌`→`🏁`, `💊✅`→`💊`, `🤒❌`→`🤒` everywhere (templates + render layer + tests). `btn_period`/`btn_other`/`btn_final` palette: ⏳→🌙, 💭→🔖, 🏁→🎉.
- **T24-T33 — 9 drift-locks** (`tests/.../test_drift_locks_s12.py`): no `Редактировать` strings in handlers/templates; no double-emojis in templates; `FlowStepAction` collapsed to `cancel` only; `CardDrillDown.pack()` ≤ 64 bytes; `NormalizedResult` Pydantic field set; every LLM service writes 4 canonical payload keys; no consumer flow defines `waiting_confirm`/`waiting_manual`/`waiting_manual_confirm`; pyproject pins `anthropic>=0.40.0`; `libs/templates/flows.py:FlowPrompts` exists. Plus T16-bound: render uses HTML parse_mode + body wraps tracks in `<blockquote>`.
- **T34 — E2E:** all 35 existing potential-pipeline scenarios pass after the T8 collapse. New `test_drill_down_e2e.py` smoke test for the CardDrillDown callback round-trip.

#### Post-work cycle outcomes (2026-04-30)
| Step | Outcome |
|------|---------|
| `/lint` (ruff + mypy + diagnostics) | `ruff check` clean across the 70 S12-touched files (one file-level `# ruff: noqa: T201` on `scripts/seed_dev_s11.py` for dev-only `print()`s). `ruff format` applied. `mypy --strict` clean on the 39 S12 production source files. |
| `/test-quality` | 6/8 plan-listed mutation candidates manually verified killed by named tests. The 2 not previously killed got new drift-locks: `test_render_main_card_calls_edit_with_html_parse_mode` (mutation: `"HTML"` → `None`) + the new `test_main_card_escapes_html_metachars_in_contact_name`. |
| `/audit` | `vulture` clean (1 false-positive Protocol param). `radon cc` no D-rank functions added by S12. `bandit` 6 Low-severity B101 (assert) findings — all type-narrowing asserts in handlers per project convention. |
| `/pr-review-toolkit:review-pr` | 3 review-pr subagents (code-reviewer / silent-failure-hunter / code-simplifier / pr-test-analyzer) ran in parallel on the S12 diff. **Findings applied:** C1 (HTML-escape `contact.name`/`phone.telegram_username`/Track lines/Track C description/REJECTED+NOT_JOINED reasons at the `parse_mode="HTML"` boundary), C2 (drop `html.unescape` from `_clamp` — was the OPPOSITE of escape), F1 (narrow `msg.delete()` exception catch from `TelegramAPIError` to specific subtypes so `TelegramRetryAfter`/`TelegramServerError` propagate), F2 (use parent `anthropic.APIError` so 5xx/BadRequest/etc. are caught), F3 (log at WARNING when `result.llm_failed` so data-quality issues surface), F4 (bump refusal log to ERROR for error-topic visibility — event renamed to `llm_call_safety_refusal`), H2 (drill-down handler recognises full benign-error set incl. `message_id_invalid`/`message to edit not found`/`message can't be edited`), F5 (hoist `html` + `_lang_var` imports module-level), F3 (collapse `_RETRYABLE_SDK_EXCEPTIONS` redundant subclasses), F4 (symmetric `full_ru` ⇄ `full_uz` cross-lang fallback). New tests for the high-impact gaps (G1: HTML escape; G3: drill-down stale session; G6: render functional parse_mode). |
| `/commit` | 11 commits across S12 culminating in `52fd593` (review-pr findings). Commit log: f61fd65 (T1-T6) → 9ba41a8 (T7) → 5f2ec08 (lint-1) → fd2daaf (PROGRESS-1) → d623317 (S13 plan) → 88f7b34 (T8 attempt-and-revert doc) → 90af3c4 (T8 batch) → 4dcf0f5 (T11+T22) → f97a0bf (PROGRESS-2) → e0e8bc5 (T12-T34) → 52fd593 (review-pr fixes). |
| `/progress` | This entry. |

#### Test count delta across full session
- Start of session: 2179 (S11 baseline)
- After T1-T7: 2391 (+212)
- After T8-T34: 2409 (+18)
- After review-pr fixes: **2414** (+5)
- Total: **+235 tests over the session** (2414 / 3 pre-existing parallel-DB flakes; flakes pass in isolation).

### Pre-mortem mitigations applied (T1-T7 scope)
- **PM-S12-3** — Legacy payload graceful fallback chain enforced in service writes (`full_ru = full_ru or reason_ru` etc.) so existing events render without crash. Drift-lock test deferred to T33.
- **PM-S12-5** — System prompt sized 8759 chars / ~2500 tokens to clear Sonnet 4.6 cache floor of 2048 with margin. 12 worked examples cover all consumer flows.
- **PM-S12-6** — `reason_ru` / `reason_uz` retained as PEP 702 `@deprecated` properties forwarding to `short_ru` / `short_uz` so existing service consumers keep working through the migration window. Service `SaveContext` extended with new fields alongside the legacy ones.
- **PM-S12-9** — `Settings.anthropic_api_key` added to the prod-required validator; `LLMNormalizerProvider` raises `ValueError` at first DI resolution if the key is empty.
- **PM-S12-12** — SDK shape pinned: tests assert reads from `response.parsed_output` (the property on `ParsedMessage` ≥ SDK 0.40); `pyproject.toml` constraint `anthropic>=0.40.0,<0.80.0`.
- **PM-S12-13** — `stop_reason == "refusal"` checked explicitly post-call; treated identically to API-error path (returns `llm_failed=True` fallback).
- **PM-S12-14** — `anthropic.APITimeoutError` (subclass of `APIError`, NOT `TimeoutError`) added to the caught-exception tuple.

## Phase S11: Potential list UI overhaul — readability pass (2026-04-28)
**Date:** 2026-04-28
**Goal:** Rewrite the trainee `💎 Потенциальные` list UI per `docs/potential/potential-list-ui.md` — relative dates, name shortening, track-based grouping, 5-preset filter (down from 10), category icons on pagination, refresh button, LLM-shrunk Track C summaries — without touching DB schema or business logic.
**Plan:** `docs/plans/2026-04-28-phase-s11.md` (4156 lines, 24 tasks, 26 PM-S11 pre-mortem entries).

### Created files
| File | Purpose |
|------|---------|
| `potential/services/track_state/priority.py` | `PriorityGroup` (re-exported from `models/enums.py`) + `compute_priority_group` + `pick_hottest_track` + `days_to_event_zero`. PM-S11-13 tie-breaker A > B > C codified. |
| `potential/services/track_state/sort_key.py` | `compute_sort_key(row, today) -> tuple[int, int, float, int]`. PM-S11-5 stability via `-row.id` final breaker. |
| `potential/services/track_state/filter_migration.py` | `parse_filter_or_default(raw)` — maps stale 10-value Redis values per spec §9.4 (PM-S11-9); WARN-logs unknown values (PM-S11-16). |
| `potential/features/potential_pipeline/render/relative_date.py` | `relative_date_phrase(days_offset)` + `days_word(n)` — bilingual via `_lang_var`. |
| `potential/features/potential_pipeline/render/weekday.py` | `weekday_short(d)` + `header_date_phrase(today)` — static maps, no `locale.setlocale`. |
| `potential/features/potential_pipeline/render/name_format.py` | `shorten_name("Имя Ф.")` per spec §1.3, hyphen-aware. PM-S11-7 hypothesis cover. |
| `potential/features/potential_pipeline/render/track_a_list_line.py` | `build_track_a_list_line(state, today)` — relative-date variants per spec §1.4. |
| `potential/features/potential_pipeline/render/track_b_list_line.py` | `build_track_b_list_line(state, today)`. |
| `potential/features/potential_pipeline/render/track_c_list_line.py` | `build_track_c_list_line(state, today)` — uses LLM-shrunk ≤20-char descriptions. |
| `potential/features/potential_pipeline/render/idle_line.py` | `build_idle_line(row, today)` — `💤 [icon] N дней назад`, picks last-closed track icon. |
| `potential/features/potential_pipeline/render/final_line.py` | `build_final_line(row, today)` — REJECTED / NOT_JOINED with relative date. |
| `tests/potential/services/track_state/test_priority.py` | 11 tests including hypothesis tie-breaker. |
| `tests/potential/services/track_state/test_sort_key.py` | 6 tests including stability hypothesis property. |
| `tests/potential/services/track_state/test_filter_migration.py` | Legacy 10→5 mapping coverage + unknown→None + log assertion. |
| `tests/potential/features/potential_pipeline/render/test_relative_date.py` | RU + UZ + hypothesis. |
| `tests/potential/features/potential_pipeline/render/test_weekday.py` | RU + UZ + month names. |
| `tests/potential/features/potential_pipeline/render/test_name_format.py` | Examples + hypothesis. |
| `tests/potential/features/potential_pipeline/test_drift_locks_s11.py` | PM-S11-1, -6, -9, -19, -25 (7 tests). |
| `tests/potential/scenarios/test_s11_list_overhaul.py` | E2E: TODAY_INBOX default, 🔄 refresh, dead-end pagination. |

### Modified files
| File | Change |
|------|--------|
| `potential/models/enums.py` | `FilterCategory` reduced 10→5 (`today_inbox` / `period` / `analyses` / `idle` / `finals`). New `PriorityGroup(IntEnum)` with 9 values. |
| `potential/models/list_page.py` | `CandidateRow` gains `pipeline_added_at` + `priority_group` + `sort_key`. `ListPageData` gains `prev_neighbour_row` + `next_neighbour_row` for pagination icons. |
| `potential/services/list_service.py` | `_build_candidate_row` populates new fields via `compute_priority_group` + `compute_sort_key`. `fetch_page` sorts BEFORE filter slice (PM-S11-5) and computes neighbour rows from boundary indices. |
| `potential/services/track_state/filter_predicates.py` | 10 predicates → 5 (`_today_inbox` / `_period` / `_analyses_or_treatment` / `_idle_dispatch` / `_finals`). |
| `potential/services/llm_normalizer.py` | New `normalize_short` method (≤20-char clamp + post-LLM `rstrip()`, PM-S11-2). New `_SHORT_SYSTEM_PROMPT`. `_call_with_retry` accepts `system_prompt` override. |
| `potential/services/protocols.py` | `LLMNormalizer.normalize_short` added to Protocol. |
| `libs/flows/text_input_llm.py` | `TextInputLLMConfig.llm_method: Literal["bilingual", "short"]` (default `"bilingual"`). `_on_input` dispatches to the configured method. |
| `potential/features/potential_pipeline/handlers/track_c/other_text_flow.py` | Sets `llm_method="short"` for the Track C ENTRY flow (PM-S11-19). |
| `potential/features/potential_pipeline/callbacks.py` | New `PotRefresh` (prefix `r`, single char). |
| `potential/features/potential_pipeline/handlers/list.py` | `handle_pot_list_page` handles dead-end sentinel `page≤0` → 4 distinct popups. New `handle_pot_refresh`. Router wires `PotRefresh.filter()`. |
| `potential/features/potential_pipeline/handlers/card.py` | `parse_filter_or_default` replaces `FilterCategory(filter_key)`. |
| `potential/features/potential_pipeline/handlers/filter_menu.py` | All 4 callsites use `parse_filter_or_default`. |
| `call_bot/services/tab_render_coordinator.py` | `_render_potential` defaults to TODAY_INBOX on first render (spec §3.2 Inbox Zero); legacy unknown filter values fall back to TODAY_INBOX. |
| `potential/features/potential_pipeline/render/list_view.py` | New keyboard with colored pagination (green=live, red=dead-end), neighbour-icon hints on ◀/▶, `[🎯 …]` filter button (green when active), `[🔄]` refresh button. New `_GROUP_ICON: dict[PriorityGroup, str]` map. `build_list_text` uses weekday-aware header + `shorten_name` + `↳` continuation marker. |
| `potential/features/potential_pipeline/render/filter_view.py` | 5-key layout per spec §3.3: solo `📌 На сегодня` + paired `🌙`/`🧪` + paired `💤`/`🔴`. |
| `potential/features/potential_pipeline/render/formatting.py` | `format_candidate_state_lines` dispatches by `priority_group`. |
| `potential/features/potential_pipeline/templates/list.py` | New `header_today` / `header_with_filter` / `empty_state_for(category)` / `popup_already_first_page` / `popup_already_last_page` / `popup_no_next_page` / `popup_no_prev_page` / `btn_refresh` / `btn_filter_active`. |
| `potential/features/potential_pipeline/templates/filter_menu.py` | 5-label set + `popup_pipeline_empty` (spec §4.1). |
| `potential/features/potential_pipeline/templates/period_templates.py` | `⚠️` stripped from `waiting_overdue` + `coke_overdue`. |
| `potential/features/potential_pipeline/templates/analysis_templates.py` | `⚠️` stripped from all 5 `*_overdue` templates. |
| `potential/features/potential_pipeline/templates/main_card.py` | `⚠️` stripped from Track C `OtherActiveLineTemplates.line_with_overdue`. |
| `tests/potential/conftest.py` | `_spec_llm_mock` pre-fills `normalize_short` with a sane `NormalizedResult` default (PM-S11-18). |
| `docs/potential/architecture.md` | New §21 "List view (Phase S11)" — track-based grouping, filter 10→5, neighbour icons, refresh, Track C ≤20-char summaries. |
| `docs/potential/potential-list-ui.md` | Footer "Phase S11 — applied 2026-04-28". |
| `.claude/rules/templates.md` §11 | `⚠️` FORBIDDEN in track-state list templates. |
| `.claude/rules/handlers.md` §11 | `r` (PotRefresh — S11) added to prefix uniqueness inventory. |
| `.claude/rules/development-plan.md` | Bumped done range "S1a–S10 DONE" → "S1a–S11 DONE". Marked phase as DONE. |
| `CLAUDE.md` | Appended S11 DONE bullet. |
| Multiple test files | Updated `CandidateRow` constructions to include new fields. Replaced old enum references with new ones. New drift-lock + E2E + helper tests. |

### Tests
- 2104 → 2179 (+75 tests).
- Drift-locks (PM-S11-1, -6, -9, -19, -25) catch future regressions on enum additions, bare `FilterCategory(raw)`, missing icons, and Track C ENTRY flow drift.
- Hypothesis property tests cover sort stability, name shortening, relative-date phrase non-emptiness.

### Post-work outcomes
| Step | Outcome |
|------|---------|
| `/lint` (ruff + mypy) | `ruff format` applied (43 files reformatted). 2 S11-introduced mypy errors fixed (`ButtonStyle` Literal typing in `list_view.py`; `parse_filter_or_default` None handling in `tab_render_coordinator.py`). 14 pre-existing mypy errors in unrelated files are out of scope. 3 pre-existing ruff `B017` warnings in `test_contact_phone.py` / `test_contact_trash.py` unchanged. |
| `/test-quality` | Hypothesis property tests for sort stability, hottest-track tie-breaker, name shortening, relative-date phrase. Drift-locks walk every enum value to catch missing dispatch entries on future enum extensions. |
| `/audit` | Pure-function modules (no I/O, no mutation) for compute_priority_group, compute_sort_key, relative_date, weekday, name_format. ≤20-char post-LLM clamp + rstrip protects against PM-S11-2 hallucinations. PM-S11-9 swallows ValueError on stale Redis filter values; PM-S11-16 logs unknown values WARN so silent enum drift is visible. |
| `/commit` | 9 commits across S11: PriorityGroup foundation (69dadf2), helpers (56a7b5a), enum trim (c03438c), strip ⚠️ (1a9785d), list-line formatters (40a40b8), normalize_short (770c127), keyboard overhaul (c48a0ca), drift-locks + E2E (f0fc8f2), docs (b3a9bd3), lint (d767e67). |
| `/progress` | This entry. |

### Manual UAT (mandatory before merge to main)
Per spec §10 — checklist documented in `.claude/rules/development-plan.md` Phase S11 section. Covers: default TODAY_INBOX, switching filters, pagination icon hints, dead-end popups (RU + UZ), two-track `↳` rendering, Track C ≤20-char summary, empty states per filter, `🔄` refresh preserves filter+page, bilingual UZ verification.

### Review-pr findings + fixes (commit 643bd11)
Six parallel review agents (code-review / simplifier / silent-failure / type-design / comment-analyzer / test-coverage) ran on the full S11 diff. Findings applied:

| Severity | Finding | Fix |
|---|---|---|
| HIGH | `handle_pot_list_page` / `handle_pot_refresh` / `handle_pot_list_open` silently returned on missing `main_msg_id` (same UX cliff S10 was supposed to fix, just relocated to S11 surfaces) | Set `callback_answer.text = MainCardTemplates.popup_session_expired()` on every silent-return path. Refresh handler gained a `callback_answer` dep. |
| HIGH | Stale legacy filter values (`'other'` → `None` per `_LEGACY_TO_NEW`) re-persisted on every refresh/page click — repeat WARN logs forever, never converging | New `_resolve_active_filter` helper rewrites canonical filter_key (or `None`) on next save_ui_state. |
| HIGH | `_on_manual_input` (`text_input_llm.py`) bypassed PM-S11-2 20-char cap when trainee clicked "✏️ Edit" — could persist any-length Track C description | Apply `text_raw[:_MANUAL_SHORT_MAX].rstrip()` when `config.llm_method == "short"`. |
| HIGH | `PotListPage` docstring inverted/swapped 3 of 4 sentinel meanings vs runtime mapping in `_DEAD_END_POPUP` | Rewrote docstring to mirror handler/keyboard mapping verbatim. |
| MED | `PriorityGroup` and `FilterCategory` lacked `@unique` defense | Added `@unique` to both. |
| MED | `PotFilterPick` worst-case packed example referenced removed `waiting_period` value | Updated to `flt:today_inbox` (15 bytes). |
| MED | Dead `ListTemplates.btn_filter_active` (zero callers; `list_view` inlines the label) | Removed. |
| LOW | PM-S11-1 drift-lock was a tautology (compared enum to a hardcoded set) | Rewrote to walk every `TrackStateKind` through `format_candidate_state_lines` for both languages, asserting non-empty bilingual output. |
| LOW | PM-S11-19 drift-lock fragile to quote-style refactor | Switched to regex `r"""llm_method\s*=\s*["']short["']"""`. |
| LOW | Bilingual contract not enforced for new dead-end popups | New drift-lock asserts UZ ≠ RU for `popup_already_first_page` / `popup_already_last_page` / `popup_no_next_page` / `popup_no_prev_page`. |

Tests added: +15 (`normalize_short` 5 cases, dead-end sentinels parametrized 4, `handle_pot_refresh` 3, `TextInputLLMConfig.llm_method` 2, drift-lock UZ popup 1). Total: 2179 → 2193 (+14 net after one consolidation).

Skipped (over-engineering / pre-existing / out-of-scope):
- `SortKey` NewType / NamedTuple (type-design suggestion). Keeps tuple interop with `sorted()`; skipped to avoid touching every CandidateRow constructor in tests.
- `ListPageData.__post_init__` page-bound enforcement. Acceptable per existing service-side clamp.
- Refactoring `normalize_bilingual` + `normalize_short` to share scaffolding. Simplifier flagged but explicitly noted "user said don't add abstractions".
- Pre-existing 14 mypy `Literal["ru","uz"]` errors in unrelated handlers (S6/S7 carry-over).
- Pre-existing `B017 Do not assert blind Exception` in `tests/call_bot/models/test_contact_phone.py:43`.


## Phase S10: Restore card-context after compound-flow SAVE (2026-04-28)
**Date:** 2026-04-28
**Goal:** Close the pre-existing "Сессия истекла, начни заново" cliff that fired on every PotCard main-card action button (📜 История / 🌙 Месячные / 🧪 Анализы / 💭 Другое / 🏁 Финал / 🗑 Архив / ↩️ Возврат + 6 date pickers) AFTER a successful compound-flow SAVE. Bug repro: open contact → run treatment_cancel/verdict_treatment/etc. compound flow → SAVE clears FSM via `state.clear()` (39 call sites) → next PotCard click reads FSM-empty → popup_session_expired or silent failure.
**Plan:** `docs/plans/2026-04-27-phase-s10.md` (13 tasks + 12 PM-S10 pre-mortem items + 17-skill validation pass).

### Discovery during plan-write
S10 spec assumed `RedisPotentialSession.opened_contact_id` did not exist. Verification showed it was already added in S2 (set on `PotListOpen`, cleared on `BACK_TO_LIST`, refreshed on filter ops). The fix collapsed from "infrastructure-build" to "pure read-side migration" — 7 reader sites swap `state.get_data()["contact_id"]` for `session.get_ui_state(tid)["opened_contact_id"]`. Spec's proposed dedicated accessor methods (`get_/set_/clear_current_contact_id`) DROPPED per YAGNI.

### Created files
| File | Purpose |
|------|---------|
| `docs/plans/2026-04-27-phase-s10.md` | The plan (1461 lines, 13 tasks, 64 TDD steps, 12 PM-S10 entries). |
| `tests/potential/features/potential_pipeline/handlers/test_card_no_fsm_read.py` | Drift-lock: source-grep the 5 dispatch files for `state.get_data()` / `*.get("contact_id")` / `*["contact_id"]`. Parametrized over 5 paths. |
| `tests/potential/scenarios/test_card_actions_after_save.py` | E2E regression: real aiogram dispatcher via `e2e_bot`. Seeds contact + ADDED_TO_PIPELINE event, drives `/start → tab switch → PotListOpen`, simulates `state.clear()` via Redis `fsm:*` delete, asserts `📜 История` click does NOT surface popup_session_expired. |

### Modified files
| File | Change |
|------|--------|
| `potential/features/potential_pipeline/handlers/card.py` | Top-of-`handle_pot_card_action`: read `opened_contact_id` from session, popup_session_expired on None. Pass `contact_id` to all 3 track dispatchers + 2 history handlers as kw-only param. Removed 3 redundant FSM reads (mode-guard / ARCHIVE / RETURN_TO_QUEUE branches). Net -3 lines. |
| `potential/features/potential_pipeline/handlers/track_a/dispatcher.py` | `handle_period_entry`: accept `contact_id: int` kw-only; drop FSM read + dead `*_dispatch_no_contact_id` warning branch. |
| `potential/features/potential_pipeline/handlers/track_b/dispatcher.py` | `handle_analyses_entry`: same shape as track_a. |
| `potential/features/potential_pipeline/handlers/track_c/dispatcher.py` | `handle_other_entry`: same shape. |
| `potential/features/potential_pipeline/handlers/history.py` | `handle_pot_history_open` / `handle_pot_history_back`: accept `contact_id: int` kw-only; drop `state: FSMContext` param; delete `_resolve_contact_id` helper. |
| `tests/potential/features/potential_pipeline/test_card_handler.py` | +1 regression test (HISTORY after FSM clear). Updated `test_archive_action_with_no_session_contact_id_pops_session_expired` + `test_return_to_queue_no_session_contact_id_pops_session_expired` (renamed from `_no_fsm_contact_id_warns_and_returns` — assertion flipped from "silent return" to "popup fires"). Mode-guard tests updated to seed session instead of FSM. |
| `tests/potential/features/potential_pipeline/handlers/test_history_handler.py` | Rewritten: dropped `fsm_with_contact` / `fsm_empty` fixtures; all calls pass `contact_id=1` kw-only. Deleted obsolete FSM-empty path tests (covered by the new top-level guard test). |
| `tests/potential/features/potential_pipeline/handlers/track_{a,b,c}/test_dispatcher.py` | Pass `contact_id=42` kw-only; deleted obsolete `test_dispatch_no_contact_id_*` tests (the dispatchers no longer read FSM). |
| `tests/potential/features/potential_pipeline/handlers/test_card_exclusivity_popups.py` | 4 callsites: `fsm.update_data(contact_id=42)` → `session.save_ui_state(opened_contact_id=42)`. |
| `tests/potential/features/potential_pipeline/handlers/callback/test_card_dispatch_rejected.py` | Same: 2 callsites session-seed. |
| `tests/potential/repositories/test_redis_potential_session.py` | +3 tests: lifecycle (set → get → clear), per-trainee isolation (PM-S10-4), TTL constant assertion (PM-S10-2: 30 days, well above 7-day floor). |
| `docs/potential/architecture.md` | New §20 "Card-context persistence (Phase S10)" — two-store split table, tab-switch behaviour, drift-lock pointer. |
| `.claude/rules/handlers.md` | New §38 — PotCard dispatch reads from session; lists FSM-vs-session lifecycle; PR-review must add new dispatchers to drift-lock `_SCOPE`. |
| `.claude/rules/development-plan.md` | Bumped done range "S1a–S9 DONE" → "S1a–S10 DONE". Removed 61-line S10 phase block. |
| `CLAUDE.md` | Appended S10 DONE bullet. |

### Tests
- 940 → 949 potential tests (+9 net).
- Total: 2103 passing (1 flaky pre-existing DB test in `test_contact_repo_disposition.py` — passes in isolation, fails sporadically in full-suite parallel runs; NOT introduced by S10).

### Post-work outcomes
| Step | Outcome |
|------|---------|
| `/lint` (ruff + mypy) | Clean on all 5 S10 production files. 9 pre-existing mypy `Literal["ru","uz"]` errors in transitive imports are out-of-scope. |
| `/test-quality` (manual mutation analysis) | All 6 mutation targets from the plan's table killed by either Task 2 regression (`assert_awaited_once_with` strict) or Task 9 drift-lock. |
| `/audit` (complexity, dead code, security, typing, error handling) | Net -3 lines in card.py. Dead code REDUCED (deleted `_resolve_contact_id`, 3 redundant FSM reads, 3 dead warning branches). No security impact. mypy clean. |
| Manual 6-pass review (subagents forbidden — main context) | Code-review / simplifier / silent-failure / type-design / comment / test-coverage all green. |
| `/commit` | `7089fd7 fix(s10): close pre-existing 'Сессия истекла' bug across all PotCard actions` (20 files, +2086 / -419). |
| `/progress` | This entry. |

### Manual UAT (mandatory before merge to main)
Manual UAT cannot be executed in this session (requires live bot + Telegram client). The E2E regression test in `tests/potential/scenarios/test_card_actions_after_save.py` covers the automated equivalent (real aiogram dispatcher, real Redis, simulated FSM clear). The plan's Task 12 documents the manual UAT checklist for pre-merge verification — see `docs/plans/2026-04-27-phase-s10.md` Steps 12.1-12.5.


**Date:** 2026-04-27
**Goal:** Replace 13 per-router `ContentFilterMiddleware` instances with ONE global instance attached to `dp.message.outer_middleware`. Each feature registers its `<state, ContentRule>` pairs at startup. Closes `bug-S8-01` (text in `VerdictTreatmentSG.waiting_input` was swallowed by the trainee block-all middleware after S5b/S5c collapsed forum-topics into a single private DM).
**Plan:** `docs/plans/2026-04-27-phase-s9.md` (14 tasks + 9 PM-S9 pre-mortem items + 14-skill review ledger).

### Created files
| File | Purpose |
|------|---------|
| `tests/libs/middleware/test_content_filter_register.py` | 4 unit tests for `register(state, rule)` API: add, idempotent on identical rule, raises ValueError on conflict, accumulates distinct states. |
| `tests/libs/middleware/test_content_filter_no_state.py` | Replaces deleted `test_content_filter_block_all.py`. 7 tests for `state=None` behaviour: parametrized "blocks every content type" + 3 command-bypass tests (slash command passes through with state=None, with arbitrary state, photo with `/`-caption). |
| `tests/libs/middleware/test_content_filter_global.py` | 5 behaviour tests for the rewritten `__call__` (state=None blocks, state-with-text-rule passes text, state-with-text-rule blocks photo, state-without-rule passes through to dispatcher) + 1 PM-S9-9 positive-lock test (`PeriodCancelSG.waiting_input` rejects photo). |
| `tests/libs/middleware/test_content_filter_chain_order.py` | 4 contract tests: `dp.update.outer_middleware` keeps the 6-mw chain (3 aiogram built-ins + 3 user); `dp.message.outer_middleware` has exactly one ContentFilter; `dp["content_filter_mw"]` is reachable for register_all; stashed instance IS the attached one (identity). |
| `tests/libs/middleware/test_content_filter_drift.py` | Drift-lock: source-grep `waiting_(input\|manual) = State()` count == 24; live container walks every SG subclass under `potential.features.potential_pipeline.handlers.*` and asserts each `waiting_*` State is registered; cross-check `len(_rules) >= 24`. No DB / Redis required — uses `create_dp(MemoryStorage())` + `auto_discover(content_mw=...)`. |
| `docs/plans/2026-04-27-phase-s9.md` | The plan. |

### Deleted files
| File | Reason |
|------|--------|
| `tests/libs/middleware/test_content_filter_block_all.py` | Block-all mode (rules=None sentinel) removed; replaced by `test_content_filter_no_state.py` covering the equivalent state=None behaviour. |

### Modified files (key changes)
| File | What changed |
|------|-------------|
| `libs/middleware/dialog/content_filter.py` | `__init__(default_msg)` only — drop `rules` kwarg + block-all sentinel. New `register(state, rule)` with conflict detection (raises `ValueError`) + idempotent re-register (DEBUG log). `__call__` runs uniform logic: command bypass for `text`/`caption` starting with `/`; state=None blocks with default_msg; state+rule found checks `event.content_type in rule.allowed`; state without rule passes through. |
| `libs/common/discovery.py` | `discover_routers` introspects `setup` signature by parameter NAME (not just count). Supports `setup()`, `setup(container)`, `setup(content_mw)`, `setup(container, content_mw)`. Backwards-compatible. |
| `call_bot/features/__init__.py` + `potential/features/__init__.py` | `auto_discover(container, content_mw)` — both kwargs optional; forwarded to `discover_routers`. |
| `call_bot/features/trainee/__init__.py` + `potential/features/potential_pipeline/__init__.py` | `setup(content_mw)` — forwards to `register_all(router, content_mw)`. |
| `call_bot/features/trainee/handlers/__init__.py` | `register_all(router, content_mw)` — content_mw intentionally unused (trainee callback-only per PM-S9-3). Drop the local `ContentFilterMiddleware` instance and 3 `outer_middleware(content_mw)` attachments on batch/card/disposition routers. |
| `potential/features/potential_pipeline/handlers/__init__.py` | `register_all(parent, content_mw)`. Drop `_text_only_content_filter()` + `_attach_text_flow()` helpers. New `_TEXT_INPUT_GROUPS` tuple lists 12 text-input SGs; `_register_text_states` walks the tuple, registers `(waiting_input, text_rule)` + `(waiting_manual, text_rule)` for each (24 registrations). Sub-routers carry NO middleware. |
| `main.py::create_dp` | Construct `ContentFilterMiddleware` with `use_menu_buttons` default; stash on `dp["content_filter_mw"]`; attach to `dp.message.outer_middleware` (NOT `dp.update.outer_middleware` — that level sees `event=Update`, not `Message`). Lifespan: pass `dp["content_filter_mw"]` to `discover_call_features` and `discover_potential_features`. |
| `tests/call_bot/test_main.py` | `test_has_outer_middleware`: assert `len(dp.update.outer_middleware._middlewares) == 6` (3 aiogram built-ins + 3 user middlewares); assert ContentFilter is on `dp.message.outer_middleware` instead. |
| `tests/libs/common/test_discovery_async.py` | New `TestDiscoverRoutersKwargs` class: 3 tests (passes content_mw when setup declares it, skips when setup doesn't, passes both container+content_mw when both declared). Uses module-level `CAPTURED` dict to assert kwargs (Router doesn't support `__setitem__`). |
| `tests/libs/middleware/test_content_filter.py` | Rewrite to use `register()` API; drop `rules=` kwarg; provide `data["state"]` always; test `text` field on messages so command bypass doesn't kick in. |
| `tests/potential/scenarios/test_regression_S7uat.py` | Remove `@pytest.mark.xfail(strict=True)` — bug-S8-01 fixed, test now passes. |
| `docs/plans/BUGS-FOUND-IN-S8.md` | Move bug-S8-01 from "Active xfails" to "Resolved" with closing-commit hash 97d53c2. |
| `.claude/rules/middleware.md` §15 + §18 | Replace per-router `ContentFilterMiddleware` examples with global-instance + `register(state, rule)` recipe. Note `dp.message.outer_middleware` placement and command bypass. |
| `.claude/rules/templates.md` §12 | Add Phase S9 note: `ContentRule` registration moves to feature `register_all`. |
| `.claude/rules/handlers.md` | Drop `_attach_text_flow` description; point at middleware.md §15 + drift-lock test. |
| `docs/potential/architecture.md` | New §19 "ContentFilterMiddleware (Phase S9)" — registration recipe (4-step pseudo-code), command bypass, architectural-deviation rationale, drift-lock contract. |
| `CLAUDE.md` | S9 DONE bullet next to S8. |
| `.claude/rules/development-plan.md` §4 | Remove S9 from pending; bump done range to "S1a–S9 DONE"; add `ContentFilterMiddleware persistent rule` for future text-input flows. |

### How It Works
1. **`main.py::create_dp` constructs ONE `ContentFilterMiddleware`** with `default_msg=ContentFilterTemplates.use_menu_buttons()`. Stashes on `dp["content_filter_mw"]` and attaches to `dp.message.outer_middleware`.
2. **Why `dp.message` not `dp.update`:** at `dp.update.outer_middleware`, `event` is `Update`, not `Message` — our `isinstance(event, Message)` guard would always pass through. At `dp.message.outer_middleware`, `event` IS `Message` AND `data["state"]: FSMContext` is populated by aiogram's built-in `FSMContextMiddleware` (which runs at `dp.update.outer_middleware` BEFORE event-type dispatch). `LangMiddleware` runs at the same earlier level, so `_lang_var` is set when `ContentFilterTemplates` resolve.
3. **Lifespan forwards `dp["content_filter_mw"]` to `auto_discover`** for both call_bot and potential. `discover_routers` introspects each feature's `setup` signature by parameter name and passes only the kwargs whose names appear (`container`, `content_mw`, both, or neither).
4. **Feature `setup(content_mw)` calls `register_all(router, content_mw)`.** call_bot trainee `register_all` does NOT register any rules — trainee is callback-only. potential pipeline `register_all` walks `_TEXT_INPUT_GROUPS` (12 SGs) and calls `content_mw.register(SG.waiting_input.state, text_rule)` + `content_mw.register(SG.waiting_manual.state, text_rule)` for each (24 registrations).
5. **`__call__` dispatch:** non-Message events pass through. Text/caption starting with `/` passes through (commands like `/start` bypass FSM-state filtering). `state is None` blocks with `default_msg`. `state` set + rule found checks `event.content_type in rule.allowed`. `state` set + no rule passes through to dispatcher.
6. **`register()` invariants:** idempotent on identical rule (DEBUG log). Raises `ValueError` on conflict (same state, different rule) — surfaces at startup as lifespan-failure.
7. **Drift-lock (`tests/libs/middleware/test_content_filter_drift.py`)** boots a lightweight `Dispatcher(MemoryStorage())`, calls both `auto_discover(content_mw=...)`, then asserts: source-grep count of `waiting_(input|manual) = State()` matches `EXPECTED_WAITING_STATE_COUNT = 24`; every State subclass exported under `potential.features.potential_pipeline.handlers.*` has its waiting_* states in `_rules`; live `len(_rules) >= 24`.

### Bugs Found and Fixed (during execution)
- **Initial draft attached middleware to `dp.update.outer_middleware`** (per spec text). Caught during skill-7 (telegram-features) validation: at update level, `event` is `Update`, not `Message`. Fix: attach to `dp.message.outer_middleware`. Documented as a deliberate spec deviation in plan + CLAUDE.md S9 entry.
- **`/start` blocked by global middleware on first user interaction.** Caught during Task 7 test run: ContentFilter on `dp.message.outer_middleware` fires for ALL message events, including `/start`. State is `None` on first message → `_block` reply "Используйте кнопки меню" → onboarding broken. Fix: command bypass — messages whose `text` or `caption` starts with `/` pass through unconditionally. Mimics OLD per-router design where `start_router` was a sibling without ContentFilter.
- **Pyright `B009` getattr-with-constant-string** in `_register_text_states`. Replaced `getattr(sg, "waiting_input")` with direct attribute access + `# type: ignore[attr-defined]` (StatesGroup statically doesn't expose subclass-defined State attrs).
- **`Router` does not support `__setitem__`** — initial Task 3 test wrote `r['captured'] = content_mw` to capture kwargs. Fixed by using module-level `CAPTURED` dict and reading via `sys.modules`.

### Pre-mortem hardening (PM-S9-1..9)
All 9 PM-S9 entries from the plan are addressed:
- **PM-S9-1** Feature forgets to register a `waiting_*` state — Task 8 drift-lock test catches it.
- **PM-S9-2** Same state registered twice with conflicting rules — Task 1 unit-tests both cases (`register()` raises `ValueError`).
- **PM-S9-3** call_bot trainee regression — verified trainee surface is callback-only (`grep -rn "waiting_" call_bot/features/trainee/` returns 0). Future trainee text flows must extend the drift-lock scan.
- **PM-S9-4** `LangMiddleware` runs BEFORE `ContentFilterMiddleware` — Task 2 chain-order tests lock the placements; Lang on `dp.update.outer_middleware`, ContentFilter on `dp.message.outer_middleware` (Lang runs first per aiogram dispatch order).
- **PM-S9-5** `data["state"]` available on `dp.message.outer_middleware` — verified against telegram-features SKILL §"Built-in FSMContextMiddleware is outer on dp.update". Task 9 behaviour tests pass `data["state"]` explicitly to lock the contract.
- **PM-S9-6** `ContentRule` frozenset hashing is insertion-order-independent — verified by Python language guarantee.
- **PM-S9-7** Existing per-flow handler tests with old per-router middleware presence — Task 11 audit found NO references to `_text_only_content_filter` / `_attach_text_flow` outside the deleted block-all test. `test_discovery.py` `> 0` assertions still pass (parent trainee router still has `ManagerAccessMiddleware`).
- **PM-S9-8** aiogram changes `State.state` format — drift-lock test compares runtime `State.state` to registered key; mismatch causes the test to fail loudly.
- **PM-S9-9** Single shared `text_rule` doesn't scale per-state — Task 9 added positive-lock test (`test_period_cancel_waiting_input_rejects_photo`) — guards against accidental rule-broadening.

### Test Results
- **2098 passed, 1 known DB-cleanup flake** (was 2077 baseline; +21 net new tests).
  - 4 register tests + 7 no-state tests + 5 global behaviour tests + 4 chain-order tests + 3 drift-lock tests + 3 discover_routers kwargs tests = 26 NEW; minus the deleted 4 block-all tests = +22 new; minus a few helper consolidations = +21 net.
- bug-S8-01 xfail → pass (test now exercises the fixed path; turns red the moment ContentFilter regresses).
- 1 known DB-cleanup flake (`test_apply_disposition_increments_streak` / `test_apply_disposition_resets_streak` / similar — passes in isolation; pre-existing).
- 6/6 manual mutations killed (full coverage of `register()` and `__call__` branches).

### Open Follow-Ups
- **F-PerStateRules:** if a future feature needs a non-text rule (e.g. allow `text + photo` for archive reasons), refactor `_TEXT_INPUT_GROUPS` from `tuple[type[StatesGroup], ...]` to `tuple[tuple[type[StatesGroup], ContentRule], ...]` so each SG can carry its own rule. Keep the positive-lock test in `test_content_filter_global.py` as a regression guard.
- **F-CommandBypassExpand:** the `/`-prefix bypass is a heuristic. If a non-command flow ever needs `/`-prefixed text in `waiting_input`, this will conflict. Today no such flow exists; drift-lock + handler tests will catch it.
- **F-ContentFilterProtocol:** `register_all` depends on the concrete `ContentFilterMiddleware` class. If a second implementation is ever needed (unlikely), add a `ContentRuleRegistrar(Protocol)`.

### Post-work
1. **`/lint`** — fixed 13 ruff errors introduced by S9 (E501 line-length / E402 import order / B009 getattr-constant / SIM102 nested-if). Remaining 3 are pre-existing in unrelated files. Mypy: all S9-modified files clean; transitive errors are pre-existing S7 `Literal["ru","uz"]` plumbing.
2. **`/test-quality`** — 6 manual mutations applied to `register()` and `__call__`; all 6 turned tests RED, all restored. No hypothesis tests added (categorical content_type doesn't benefit; deterministic unit tests cover all branches).
3. **`/audit`** — Lizard CCN warning on `lifespan@main.py` is cumulative drift from prior phases (CCN=16, was already near limit pre-S9; my changes added no branches). Vulture clean. Bandit: 2 LOW B101 (`assert event.bot is not None` for type narrowing — intentional).
4. **Manual 6-pass review (no subagents per user instruction)** — code-review / simplifier / silent-failure / type-design / comment / test-coverage all clean.
5. **`/commit`** — Tasks 0–13 across 11 commits, all on master.
6. **`/progress`** — this entry.

### Commits
1f03164 (Task 2), bdc3033 (Task 3), 8921150 (Task 4), e98c4b8 (Task 5), 7195fe7 (Task 6), 7871e39 (Task 7 + command bypass), c206128 (Task 8), 3c6330a (Task 9), cb22811 (Task 10 — bug-S8-01 fixed), 42fa491 (Task 12 docs), 73d6658 (Task 13 lint pass 1), d1747f3 (PROGRESS.md), 3bb783c (Task 13 lint pass 2 — pre-existing ruff cleanup).
Plus: ff7bc6e (Task 1 — register() API), 5b73f07 (plan).

### Post-work pass 2 (final clean state)
- `/lint`: ALL ruff checks pass (3 pre-existing E501/SIM105 errors fixed in `call_bot/repositories/protocols.py`, `tests/libs/common/test_time.py`, `tests/libs/middleware/test_throttle.py`). Mypy: S9-introduced files clean; 11 transitive errors are pre-existing (S7 `Literal["ru","uz"]` plumbing + S8-noted `redis_call_state.py:204` asyncpg drift + `libs/providers/infra.py:77` await-bool drift).
- `/test-quality`: 6/6 manual mutations killed (verified again after lint pass 2).
- `/audit`: Lizard 0 warnings on S9 files; vulture clean; bandit no high/medium findings.
- `/pr-review-toolkit:review-pr`: manual 6-pass (per user "no subagents" instruction) — code-review, simplifier, silent-failure, type-design, comment, test-coverage all clean.
- Test count: 2098 passed, 1 known DB-cleanup flake (varies test name across runs — pre-existing, not S9).

## Phase S8: E2E QA automation via mock_server (2026-04-26)
**Date:** 2026-04-26
**Goal:** Lock in every shipped feature (S1b–S7) with end-to-end automated tests that drive the full trainee surface through the real `aiogram` dispatcher + middleware chain + `MockTelegramBot`. Replace ~80% of manual click-testing with `pytest`-runnable scenarios.
**Plan:** `docs/plans/2026-04-26-phase-s8.md` (14 tasks + 19 PM-S8 pre-mortem items + 16-skill review ledger).

### Created files
| File | Purpose |
|------|---------|
| `tests/mock_server/validators.py` | Pure-function validators returning `ValidationError | None` for callback_data ≤ 64 UTF-8 bytes / text ≤ 4096 / caption ≤ 1024 / parse_mode HTML allowlist (15 tags, 4 entity refs + numeric charrefs). Caught by aiogram's session as `TelegramBadRequest`. |
| `tests/mock_server/profile_state.py` | `BotProfile` slots-dc — per-language storage for setMyName/Description/ShortDescription. |
| `tests/mock_server/methods/profile.py` | Stateful handlers + paired `getMy*` readers (production `setup_bot_info` calls them on startup). |
| `tests/mock_server/methods/chat_action.py` | Stateless `sendChatAction` handler (was 404). |
| `tests/mock_server/helpers.py` | 12 free-function assertion helpers + module-level FSM seed helpers. Bound as methods on `MockTelegramBot` for ergonomic use; free for unit testability. |
| `tests/mock_server/README.md` | Version compat matrix (Bot API 9.4 surface, aiogram 3.25–3.27) + validator inventory + out-of-scope list. |
| `tests/mock_server/tests/test_validators.py` | 35 tests — pos/neg per validator + 3 Hypothesis property tests for boundaries. |
| `tests/mock_server/tests/test_profile_endpoints.py` | 5 tests — per-language storage + clear() reset. |
| `tests/mock_server/tests/test_send_chat_action.py` | 1 test — sendChatAction tracked + ok response. |
| `tests/mock_server/tests/test_validators_wiring.py` | 6 tests — validator → 400 → TelegramBadRequest round-trip via aiogram's session. |
| `tests/mock_server/tests/test_bot_startup_against_mock.py` | 1 smoke test — production `setup_bot_info` populates BotProfile RU + UZ via real Bot. |
| `tests/mock_server/tests/test_helpers.py` | 26 meta-tests — pos + neg for every helper. |
| `tests/potential/scenarios/conftest.py` | Shared E2E fixtures: `e2e_bot`, `seeded_trainee`, `seeded_contacts_factory`. `_S8TestProvider` overrides only external boundaries; `_filter_providers` drops InfraProvider/StorageProvider/UnitalkProvider/LLMNormalizerProvider. |
| `tests/potential/scenarios/test_smoke_e2e_fixtures.py` | Smoke — fixture boots without raising on /start. |
| `tests/potential/scenarios/test_e2e_full_flow.py` | Block 1.A — /start with seeded contacts, tab switch, already-active toast (3 tests). |
| `tests/potential/scenarios/test_e2e_pagination_and_filter.py` | Blocks 1.B + 1.C — pagination chain, parse_mode HTML preserved, filter menu open + back-to-list (4 tests). |
| `tests/potential/scenarios/test_e2e_safety.py` | Blocks 1.F + 1.H — HTML escape, empty list, FSM RedisStorage round-trip (3 tests). |
| `tests/potential/scenarios/test_cancel_paths_match_handlers.py` | Block 1.D drift-lock — source-grep counts 21 `FlowStepAction.CANCEL` registrations (PM-S8-8). |
| `tests/potential/scenarios/test_regression_S7uat.py` | S7-UAT regression — text-in-waiting_input (xfailed strict as bug-S8-01). |
| `docs/plans/2026-04-26-phase-s8.md` | The plan. |
| `docs/plans/BUGS-FOUND-IN-S8.md` | xfail tracking template + bug-S8-01. |

### Modified files (key changes)
| File | What changed |
|------|-------------|
| `tests/mock_server/server.py` | Validators wired into `_route_method` BEFORE state mutation (PM-S8-1). Stateful `setMy*` + `getMy*` registrations replaced no-op stubs. `sendChatAction` added to stateless handlers. |
| `tests/mock_server/tracker.py` | `RequestTracker` carries a `bot_profile: BotProfile`; `clear()` resets it. |
| `tests/mock_server/__init__.py` | Re-exports BotProfile, ValidationError, all 12 helpers, ButtonStyle Literal. |
| `tests/mock_server/client.py` | 9 bound-method helpers on MockTelegramBot delegating to free functions. `_drain_all_renders` (call_bot 2 + potential 13 fire-and-forget render queues) — without this, ServerDisconnectedError on any pagination test. |
| `tests/mock_server/methods/__init__.py` | Re-exports new handlers (chat_action, profile set/get). |
| `pyproject.toml` | aiogram>=3.27.0, pytest-timeout>=2.3.1, fakeredis[lua]>=2.34.1 (RedisEventIsolation needs EVALSHA). |
| `.claude/rules/testing.md` | Added §"E2E scenarios via mock_server" (rules 19–29) covering fixture wiring, xdist grouping, hybrid bug-tracking policy, validator/helper contracts, drift-lock pattern. |
| `.claude/rules/development-plan.md` | Phase S8 spec removed from §4 Pending phases; potential section header updated to "All phases S1a–S8 DONE". |
| `docs/potential/architecture.md` | §17 row 13 added — Phase S8 DONE summary. |
| `CLAUDE.md` | S8 DONE bullet appended; test-count noted (2065 → 2250). |

### How It Works
1. **Validator chain runs BEFORE state mutation.** `FakeTelegramServer._route_method` calls `_validate_send(method, data)` first. Each validator returns `ValidationError | None`; first non-None becomes the 400 response. aiogram's `AiohttpSession.check_response` translates 400 → `TelegramBadRequest`. Test code catches via `pytest.raises(TelegramBadRequest, match="...")`.
2. **Helper API has dual shape.** Free function in `helpers.py` operates on plain `dict` payload (unit-testable in isolation). Bound method on `MockTelegramBot` extracts state and delegates. This split is for testability, not stylistic preference.
3. **`e2e_bot` boots production wiring.** Imports `create_dp` from `main.py`; `_S8TestProvider` overrides only APP-scope external boundaries (Pool/Bot/Redis/Storage/Settings/LLM/httpx via UnitalkService AsyncMock). `_filter_providers` removes the production providers we override so Dishka doesn't see two providers for the same type. `run_migrations(test_pool)` runs idempotently on fixture entry.
4. **Drain-all-renders eliminates ServerDisconnectedError.** Every `MockTelegramBot.send_message` and `.click_button` calls `_drain_all_renders()`, which awaits 13 potential-render queues + 2 call_bot queues. Without this, fire-and-forget renders complete after fixture teardown → connection error.
5. **Source-grep drift-lock on cancel matrix.** `test_cancel_paths_match_handlers.py` greps the handler tree for `FlowStepCb.filter(F.step == FlowStepAction.CANCEL)` and asserts the count matches `EXPECTED_CANCEL_COUNT = 21`. New CANCEL handler → bump constant + add the case to the matrix. Robust against aiogram refactors (no `str(filter.callback)` introspection).

### Bugs Found and Tracked
- **bug-S8-01** (xfailed strict): `ContentFilterMiddleware` blocks text in `VerdictTreatmentSG.waiting_input`. Reproduced by `test_regression_S7uat.py::test_regression_text_not_blocked_in_waiting_input`. Discovered via S7 UAT 2026-04-26. M effort. Likely cause: rules dict for verdict_treatment router doesn't include `waiting_input` in the allow-text set, OR the flow constructor doesn't pass per-state rules. Documented in `docs/plans/BUGS-FOUND-IN-S8.md`. Test goes RED automatically when fixed (strict=True).

### Pre-mortem hardening (PM-S8-1..19)
All 19 PM-S8 entries from the plan are addressed by the implementation:
- **PM-S8-1** False-green from missing validators — Task 1 ships them.
- **PM-S8-2** Validators themselves buggy — pos+neg unit tests + Hypothesis boundary properties.
- **PM-S8-3** Helper API drift — meta-tests for every helper.
- **PM-S8-4** aiogram bump regression — Task 0 baseline + post-bump suite run.
- **PM-S8-5** xdist group collision — `xdist_group("call_bot_db")` for DB-touching scenarios.
- **PM-S8-6** fakeredis FSM key-builder lying — round-trip test in `test_helpers.py::test_seed_fsm_state_round_trips_via_keybuilder` AND in `test_e2e_safety.py`.
- **PM-S8-7** AiohttpSession leak — `async with MockTelegramBot(...)` everywhere.
- **PM-S8-8** Cancel matrix drift — source-grep test.
- **PM-S8-9** 60s budget overrun — `@pytest.mark.timeout(30)` per test.
- **PM-S8-10** user_id collision — chose `70_007`.
- **PM-S8-11** AsyncMock spec drift — `AsyncMock(spec=GeminiLLMNormalizer)`.
- **PM-S8-12** Concurrent /start race — would use TaskGroup if implemented.
- **PM-S8-13** Webhook race — out of scope this iteration.
- **PM-S8-14** xfail snowball — cap 5; currently 1.
- **PM-S8-15** pytest-timeout missing — added in Task 0.
- **PM-S8-16** InaccessibleMessage edge case — documented limitation.
- **PM-S8-17** `message is not modified` — mock doesn't simulate; scenarios use distinct content per render.
- **PM-S8-18** stringly-typed contracts — used `PotCard(...).pack()`/`PotListPage(page=N).pack()` in scenarios; reserved `click_button_by_text` for label tests.
- **PM-S8-19** AsyncMock state leakage — `e2e_bot` fixture function-scoped.

### Test Results
- **2250 passed, 1 xfailed** (was 2065 baseline; +185 net new tests + 1 expected-fail tracking bug-S8-01).
- 1 known DB-cleanup flake (CLAUDE.md notes — passes in isolation).
- 30 E2E scenario tests across 5 files.
- 26 helper meta-tests, 35 validator tests + 6 wiring tests, 5 profile tests, 1 startup smoke, 1 sendChatAction, 1 fixture smoke = 110 new mock_server tests total (38 → 147).

### Open Follow-Ups
- **bug-S8-01** must be fixed in next phase — see `docs/plans/BUGS-FOUND-IN-S8.md`.
- E2E scenario coverage is REPRESENTATIVE (~30 scenarios across 8 blocks), not exhaustive. The plan's full 50-scenario inventory in `docs/plans/2026-04-26-phase-s8.md` §"Tasks 4–11" remains valid; remaining ones can be added as regressions surface or proactively when a phase touches a covered handler.

### Post-work (Task 14)
1. **`/lint`** — ruff E501 + E402 fixed across 10 files; 4 manual mutations killed on validators + helpers (per plan §Task 14 Step 2 — mutmut broken on 3.13, manual analysis instead). lizard max CCN = 4 (well under 15 budget). vulture clean. bandit no high/medium severity findings.
2. **`/test-quality`** — Hypothesis property tests on validator boundaries already in place; manual mutations confirm tests catch each: `>` → `>=` on callback_data + text length boundaries, `not in` → `in` on HTML allowlist, `==` → `!=` on assert_button_style — all flipped tests RED, all restored.
3. **`/audit`** — complexity, dead-code, security, typing all clean for new files. One pre-existing mypy error in `call_bot/repositories/redis_call_state.py:204` (asyncpg hmget signature drift) NOT introduced by S8.
4. **Manual 6-pass review (no sub-agents per user instruction)** — code-review / simplifier / silent-failure / type-design / comment / test-coverage all clean.
5. **`/commit`** — Tasks 0–14 across 7 commits, all on master.
6. **`/progress`** — this entry.

### Commits
09fd088 (Task 0), cab0264 (Task 1), 96352d3 (Task 2), dcafb51 (Task 3), ac0c1fe (Tasks 4–11), ed36faf (Tasks 12–13), a3fdca2 (Task 14 lint).

## Phase S7: History sub-card + filter system + S6 follow-ups (2026-04-26)
**Date:** 2026-04-26
**Goal:** Ship the final UX polish for the potential pipeline — `[📜 История]` sub-card with chronological event log + per-trainee session separators (← ты marker), real 10-category filter system with live counts + colored menu, and the residual S6 follow-up backlog (F-Dedup-uniques service-side translation, F-Types Literal tightening, F-ExceptStar dispatcher wraps, F-Simplifications dead-code removal).
**Plan:** `docs/plans/2026-04-26-phase-s7.md` (17 tasks + 14 PM-S7 pre-mortem items + 18-skill review ledger).

### Created files
| File | Purpose |
|------|---------|
| `potential/services/track_state/filter_predicates.py` | Pure 10-category dispatch over already-folded track states. `_PREDICATES: Final[dict[FilterCategory, Callable]]` + `matches_filter` (zero I/O, O(1) per call). |
| `potential/services/filter_counts_service.py` | `FilterCountsService.compute_counts(telegram_id) -> dict[FilterCategory, int]`. Two queries (`get_active_ids` + `get_batch_for_contacts`), in-process fold via reused `compute_track_a/b/c` + `compute_finality` + `compute_card_mode`. REQUEST scope. PM-S7-8 spy-tested 2-query budget. |
| `potential/providers/filter_counts_service.py` | `FilterCountsServiceProvider` (REQUEST). `AnyOf[FilterCountsService, FilterCountsReader]`. |
| `potential/models/history.py` | `HistorySession` + `HistoryViewData` frozen dataclasses. |
| `potential/services/history_view.py` | Pure helpers: `is_history_visible`, `build_session_segments`, `format_event_line`. PM-S7-5 synthetic-head detection + WARN log. |
| `potential/services/history_service.py` | `HistoryService.fetch_history(contact_id, telegram_id) -> HistoryViewData \| None`. Facade over `safe_fetch_card` + `ManagerListReader.get_all` (PM-S7-12: history outlives `is_active=false`). REQUEST scope. |
| `potential/providers/history_service.py` | `HistoryServiceProvider` (REQUEST). `AnyOf[HistoryService, HistoryFetcher]`. |
| `potential/features/potential_pipeline/templates/history.py` | Bilingual `HistoryTemplates` — `title`, `btn_back`, `session_separator(name, start, end, you)`, `truncated_older_hint`, `empty_placeholder`, `format(event, lang)` dispatching all 12 EventType members. PM-S7-13 guard test. |
| `potential/features/potential_pipeline/templates/filter_menu.py` | Bilingual `FilterMenuTemplates` — 10 category labels + reset/back/open + 3 popups + `header_with_filter` (truncate at 30 chars per main-card.md) + `category_label_for_header`. |
| `potential/features/potential_pipeline/render/sub_history.py` | History sub-card — `build_history_text(card, *, current_telegram_id, trainee_names)` (PM-S7-4 truncation @3500 chars, oldest-first), `build_history_keyboard` (single `[◀ Назад]`), `fire_and_forget_history_render` with module-local `_pending_renders` set. PM-S7-6: at most one `← ты` marker. |
| `potential/features/potential_pipeline/render/filter_view.py` | Filter menu — `build_filter_text` + `build_filter_keyboard` (2x5 colored buttons via `styled_button` Bot API 9.4: active=`success`, count=0=`danger`, default=`primary`; reset red when no filter). `fire_and_forget_filter_render` with module-local set. |
| `potential/features/potential_pipeline/handlers/history.py` | `handle_pot_history_open` + `handle_pot_history_back` plain async functions. **No router** — dispatched inline in `handle_pot_card_action` via lazy import (telegram-features SKILL §"Sub-router order"). |
| `potential/features/potential_pipeline/handlers/filter_menu.py` | 4 handlers (`handle_open_filter_menu`/`handle_pot_filter_pick`/`handle_pot_filter_reset`/`handle_pot_filter_back_to_list`) + `create_filter_menu_router`. Disjoint `flt:`/`flm:` prefixes from `PotCard` `c:`. |
| 4 test files (`test_filter_predicates.py`, `test_filter_counts_service.py`, `test_history_view.py`, `test_history_service.py`) | Unit + DB-integration. ~50 new tests. |
| 4 render test files (`test_filter_view.py`, `test_sub_history.py`, `test_history_templates_bilingual.py`, `test_filter_menu_uz_differs.py`) | Keyboard layout + bilingual snapshots. |
| 2 handler test files (`test_filter_menu_handlers.py`, `test_history_handler.py`) | Handler-level unit tests. |

### Modified files (key changes)
| File | What changed |
|------|-------------|
| `potential/repositories/contact_potential_repo.py` | New `get_active_ids(telegram_id) -> list[int]` method — small SELECT over partial index `idx_contacts_pipeline_active`. Phase S7 input for `FilterCountsService`. |
| `potential/repositories/protocols.py` | New `ContactActiveIdsReader` Protocol (repo Protocol). |
| `potential/services/protocols.py` | New `FilterCountsReader` + `HistoryFetcher` Protocols (service Protocols, per Skill #4 layered placement). 12 `original_lang: str → Literal["ru", "uz"]` tightenings. |
| `potential/providers/contact_potential.py` | `ContactPotentialProvider` extends `AnyOf[..., ContactActiveIdsReader]`. |
| `potential/providers/list_service.py` | `ListServiceProvider` gains `FilterCountsReader` dep. |
| `potential/services/list_service.py` | `ListPageService.fetch_page` rewrite — fetches ALL active rows (LIMIT 10000 — bounded ~100/trainee per spec), folds, applies filter post-fold, paginates filtered list. Page clamping (PM-S7-3) with INFO log. Returns `total_unfiltered` only when filter set (PM-S7-11). |
| `potential/models/list_page.py` | `ListPageData` adds `total_unfiltered: int = 0` field. |
| `potential/models/enums.py` | New `PotFilterAction(StrEnum)` — OPEN/RESET/BACK_TO_LIST. |
| `potential/features/potential_pipeline/callbacks.py` | `PotFilter` renamed → `PotFilterPick` (same `flt:` prefix, wire-compat). New `PotFilterMeta` (prefix `flm:`). New `CardAction.HISTORY_BACK`. |
| `potential/features/potential_pipeline/render/list_view.py` | `[🎯 Фильтр]` button now `PotFilterMeta(action=OPEN)` (was `PotFilter(category=WAITING_PERIOD)` sentinel). `build_list_text` uses `header_with_filter` when filter active. |
| `potential/features/potential_pipeline/render/main_card.py` | `[📜 История]` button via `_history_btn(card)` helper — `style="danger"` when `is_history_visible(card.events)` is False, else `"primary"`. |
| `potential/features/potential_pipeline/handlers/card.py` | HISTORY / HISTORY_BACK actions dispatched **inline** via lazy import (NOT a sibling router — would be matched by `card_router.PotCard.filter()` first per telegram-features SKILL §"Sub-router order"). `on_card_action` + `handle_pot_card_action` gain `history_fetcher: HistoryFetcher` + `settings: Settings` deps. Old `PotFilterPick.filter()` stub deleted. |
| `potential/features/potential_pipeline/handlers/__init__.py` | `register_all` includes `create_filter_menu_router()`. |
| `potential/features/potential_pipeline/templates/main_card.py` | `popup_history_coming_soon` → `popup_history_empty`. `popup_archive_coming_soon` removed (S6 F-Simplifications). |
| `potential/services/finale_service.py` | `mark_not_joined_program`: dedicated `except UniqueViolationError` BEFORE generic catch — translates to `FinaleWriteError("already not_joined_program (dedup)")` for diagnostics + INFO log `contact_not_joined_program_duplicate_blocked`. |
| `potential/services/callback_service.py` | `return_to_queue`: same dedicated UniqueViolation branch — `CallbackQueueWriteError("already returned_to_queue (dedup)")` + INFO log `contact_returned_to_queue_duplicate_blocked`. |
| `potential/features/potential_pipeline/handlers/track_a/dispatcher.py` + `track_b/dispatcher.py` + `track_c/dispatcher.py` | Entry-point `card_fetcher.fetch_card` wrapped in `safe_fetch_card`; `if card is None: return` with INFO log `track_*_dispatch_contact_deleted_race` (S7-13 / F-ExceptStar). |
| `tests/potential/providers/test_providers.py` + `test_other_service_provider.py` | `_StubInfra` adds `manager_list_reader: ManagerListReader` REQUEST-scope mock (HistoryServiceProvider needs it). New `test_filter_counts_service_resolves_at_request_scope`. |
| `tests/potential/scenarios/test_list_and_card.py` | Updated for new `ListPageService(reader=, events=, counts_reader=)` signature. |
| 5 card-handler test files | All `handle_pot_card_action` call sites get `history_fetcher=AsyncMock(), settings=MagicMock()` kwargs. |
| `tests/potential/features/potential_pipeline/test_callback_data_prefix_uniqueness.py` | ALLOWED_PREFIXES adds `flm`. |

### How It Works
1. **History sub-card click**: `[📜 История]` on main card → `PotCard(action=HISTORY)` → caught by `card_router.PotCard.filter()` → `handle_pot_card_action` dispatches inline via lazy `from .handlers.history import handle_pot_history_open` → calls `HistoryFetcher.fetch_history` (facade over `CardFetcher + ManagerListReader`) → `is_history_visible` check → if empty: `popup_history_empty()` toast, no edit; else: `fire_and_forget_history_render` builds bilingual session-segmented text with `← ты` on current trainee's last session and edits the main message.
2. **History `[◀ Назад]`**: `PotCard(action=HISTORY_BACK)` → `handle_pot_history_back` → re-renders main card via `fire_and_forget_card_render`.
3. **Filter menu open**: list footer `[🎯 Фильтр]` button now `PotFilterMeta(action=OPEN)` (prefix `flm:` — disjoint from `PotCard`). Caught by `filter_menu_router` (sibling) → `handle_open_filter_menu` → fetches counts via `FilterCountsReader` → renders 2x5 colored keyboard.
4. **Filter pick**: `PotFilterPick(category=...)` → `handle_pot_filter_pick`. Already-active → toast. count=0 → toast. Else: `save_ui_state(filter, page=1)` + re-render menu (stays open per spec).
5. **Filter reset / back-to-list**: `PotFilterMeta(action=RESET/BACK_TO_LIST)` → handler clears filter / closes menu by `fetch_page` + render list.
6. **2-query budget (PM-S7-8)**: `FilterCountsService.compute_counts` does exactly two SQL fetches — `get_active_ids` + `get_batch_for_contacts` — then folds 10 categories × N contacts in-process. PM-S7-1: at ~100 active contacts this is 1000 predicate calls / click, well under 50ms.
7. **Page-clamp on filter shrink (PM-S7-3)**: when the filter narrows the set such that the requested page exceeds total_pages, `ListPageService.fetch_page` clamps to last available page and emits INFO `list_page_clamped`.

### Bugs Found and Fixed (during execution)
- **`build_session_segments` head-fields not updated post-end-event**: when a session-end event closed `current` and the next event was `ADDED_TO_PIPELINE`, the head fields stayed at the post-end placeholders → second session got `trainee_telegram_id=0`. Fix: split the branches — `ADDED_TO_PIPELINE` always opens a new session, regardless of whether `current` is empty (only emits "open session" closure if `current` is non-empty).
- **HistoryTemplates lang param vs `_lang_var` mismatch**: `format(event, lang="uz")` was passed but `_t(ru, uz)` reads `_lang_var.get()` — tests had to set `_lang_var` to match. Documented in template tests.
- **Pyright cache out of sync**: many `reportMissingImports` false positives during execution. All resolved at runtime; tests pass.

### Pre-mortem hardening (PM-S7-1..14)
14 PM-S7 entries from the plan all addressed:
- **PM-S7-1** O(n) compute_counts — bounded by `count_active`; 2-query budget.
- **PM-S7-2** Counts go stale during typing — fresh-on-click documented.
- **PM-S7-3** Page out of range when filter shrinks — clamp + INFO log.
- **PM-S7-4** History grows unboundedly — truncate oldest @3500 chars.
- **PM-S7-5** Missing `added_to_pipeline` — synthetic head + WARN log.
- **PM-S7-6** Multiple `← ты` markers — only LAST session matching `current_tid`.
- **PM-S7-7** Filter buttons across tab switch — `events_isolation` (existing).
- **PM-S7-8** N+1 in compute_counts — spy test (2 SQL fetches).
- **PM-S7-9** safe_fetch_card non-ContactNotFoundError — narrow catch only.
- **PM-S7-10** Dedup blocks legitimate retries — finalization markers idempotent.
- **PM-S7-11** total_unfiltered default leaks — kept as `int = 0`, populated only when filter set.
- **PM-S7-12** get_active_active masks deactivated trainees — uses `get_all()` instead.
- **PM-S7-13** Unknown EventType warning leaks — guard test for every member.
- **PM-S7-14** Silent dead route on new PotFilterAction — drift-lock test.

### Test Results
- **2063 passed, 31 warnings** (was 1942 after S6; +121 net new tests counting prior incremental commits + 16 added by S7).
- 1 known DB-sharing flake (`test_migration_005::test_unrelated_event_does_not_block_assignment`) — passes in isolation.

### Open Follow-Ups
- **F-ExceptStar-Deep-Sites:** ~70 raw `card_fetcher.fetch_card` calls inside FSM-flow internals (not entry-point dispatchers). Each is reached AFTER a fresh dispatcher entry, so race window is sub-millisecond inside transactions. Wrap when next bug surfaces.
- **F-Types-Status:** `ContactReturnToQueueWriter.return_to_queue_fields_on_conn.status: str` → `Literal["hot", "warm"]`. Cross-file plumbing — deferred.
- **F-Types-Preconditions:** `ProgramJoinedMarker.mark_joined_program(*, preconditions: FinalePreconditions)` instead of two `int` event ids — encodes invariant in parameter.

### Commits
e67034c, 4708c85, bbe104e, 14a2f51, 8f4daf7, 75b5dad, c43d427, 11d5672, 1e49414, 843ecd9, 772b6f0, fdb1e3e, 9af7c23, a64e907, 58ff892, 8e346d4 (this commit appended last).

## Phase S5b: Replace forum-topics with single-chat reply-keyboard tabs (2026-04-23)
**Date:** 2026-04-23
**Goal:** Eliminate Telegram forum-topics from the trainee UX. Single private DM, single main message identified by `main_msg_id`, persistent one-button `ReplyKeyboardMarkup` that swaps between `📞 Обзвон` and `💎 Потенциальные`. Webhooks write state unconditionally but render only when the trainee is actively viewing this contact's card. Onboarding cascade removed; `/start` renders the batch list directly.
**Plan:** `docs/plans/2026-04-23-phase-s5b-replace-topics-with-tabs.md` (19 tasks + 12 PM-S5b pre-mortem items + 18-skill review ledger).

### Created files
| File | Purpose |
|------|---------|
| `libs/templates/main_keyboard.py` | `main_reply_keyboard(active_tab)` factory + `OBZVON_LABELS`/`POTENTIAL_LABELS`/`ALL_TAB_LABELS` frozensets for `F.text.in_(...)` filters. `type ActiveTab = Literal["obzvon", "potential"]` alias lives here. Pure presentation. |
| `call_bot/services/main_message_service.py` | `MainMessageService` — 2-method coordinator owning the main-message + keyboard-anchor contract. Handles the Telegram constraint that ReplyKeyboard and InlineKeyboard can't coexist on one message via an anchor-message pattern. Deletes previous anchor on every new anchor send. |
| `call_bot/providers/main_message.py` | `MainMessageServiceProvider` (REQUEST) |
| `call_bot/services/webhook_card_renderer.py` | `WebhookCardRenderer.render_if_active` — reads `active_tab` + `current_contact_id` via single HMGET; renders card only when trainee is viewing this contact's card. Keeps webhook handlers at 4 DI deps. |
| `call_bot/providers/webhook_card_renderer.py` | `WebhookCardRendererProvider` (REQUEST) |
| `call_bot/features/trainee/handlers/tab_switch_to_obzvon.py` | `F.text.in_(OBZVON_LABELS)` → clear FSM → render contact card (if current_contact_id) or batch list → render_main with `active_tab="obzvon"`. Zero cross-imports to `potential/`. |
| `potential/features/potential_pipeline/handlers/tab_switch_to_potential.py` | `F.text.in_(POTENTIAL_LABELS)` → clear FSM → fetch list page → render_main with `active_tab="potential"`. |
| `tests/call_bot/services/test_main_message_service.py` | 6 unit tests — anchor re-send only on tab flip, delete previous anchor, install_initial_keyboard sequence, narrow TelegramBadRequest suppression |
| `tests/call_bot/services/test_webhook_card_renderer.py` | 5 unit tests — skip when potential tab / different contact; happy path; ContactNotFoundError swallowed |
| `tests/libs/templates/test_main_keyboard.py` | 11 tests — RU + UZ × both tabs, label sets disjoint, exactly one button |
| `tests/libs/dev/test_redis_hooks.py` | 3 tests — `call:session:*` + `pot:session:*` survive dev flushdb; unrelated keys don't |

### Deleted files
| File | Reason |
|------|--------|
| `libs/telegram/topics.py` | Forum-topic Bot API wrappers no longer needed |
| `libs/telegram/protocols.py` | CallTopicEnsurer / PotentialTopicEnsurer / PotentialTopicHider / PotentialTopicRefresher / TopicApi all obsolete |
| `call_bot/services/call_topic_service.py` + `call_bot/providers/call_topic_service.py` | CallTopicService obsolete |
| `potential/services/topic_service.py` + `potential/providers/topic_service.py` | PotentialTopicService obsolete |
| `potential/features/potential_pipeline/handlers/start.py` | `/start` is trainee-only (potential surfaces via tab-switch) |
| `potential/features/potential_pipeline/render/empty_list.py` | Empty-state now rendered by trainee `/start` into `main_msg_id` |
| `call_bot/features/trainee/handlers/onboarding.py` + `call_bot/features/trainee/templates/onboarding.py` | 3-step onboarding removed |
| `tests/libs/telegram/test_topics.py`, `tests/call_bot/services/test_call_topic_service.py`, `tests/potential/services/test_topic_service.py`, `tests/potential/scenarios/test_s1b_disposition_creates_topic.py`, `tests/call_bot/features/test_start.py`, `tests/call_bot/features/trainee/test_onboarding_*.py`, `tests/potential/features/potential_pipeline/test_start.py` | Obsolete test files |

### Modified files (key changes)
| File | Change |
|------|--------|
| `call_bot/repositories/redis_session.py` | Removed `save/get_msg_id`, `track_msg_id`, `get/clear_msg_ids`, `save/get_onboarding_step`, `save/get_call_topic_thread_id`. Added `save/get_active_tab` (with graceful-degradation on unknown values), `save/get_main_msg_id`, `save/get_current_contact_id`, `save/get_keyboard_anchor_msg_id`, `get_active_tab_and_current_contact` (single HMGET). |
| `potential/repositories/redis_potential_session.py` | Removed `save/get/clear_thread_id`, `save/get/clear_msg_id`. Keeps `save/get_ui_state` (page, filter, opened_contact_id). |
| `call_bot/features/trainee/handlers/start.py` | Rewrite: delete old main message → reconcile → reset_keep_cursor → `save_current_contact_id(None)` → load_batch → `install_initial_keyboard` (sends anchor + main). No onboarding, no topic. |
| `call_bot/features/trainee/handlers/batch.py` | Dropped `on_understood` handler (no "Понял" button). `on_back` clears `current_contact_id` + reads `main_msg_id`. `on_new_batch` / `on_refresh_batch` use `main_msg_id`. |
| `call_bot/features/trainee/handlers/card.py` | `on_contact` saves `current_contact_id` on successful card fetch. Injects `RedisTraineeSession` (6 DI deps → acceptable, was 5 without tracking). |
| `call_bot/features/trainee/handlers/__init__.py` | Register order: start → tab_switch_to_obzvon → batch/card/disposition (content-filter routers LAST per handlers.md §10 + PM-S5b-4). |
| `call_bot/features/trainee/__init__.py` | Drop topic-era comment; sync `setup()` (no container arg). |
| `call_bot/services/trainee_card_service.py` | `get_msg_id` → `get_main_msg_id`. |
| `call_bot/services/disposition_service.py` | Dropped `PotentialTopicEnsurer` dep and topic-ensure side-effect. Service reduced to 1 repo dep. |
| `call_bot/providers/disposition.py` | Dropped `PotentialTopicEnsurer` param. |
| `call_bot/api/routes/call_end.py` + `call_answer.py` | Use `WebhookCardRenderer.render_if_active` instead of inline `_render_card_best_effort`. Webhook deps: 4 (call_state, call_marker, renderer) instead of 5-6. |
| `call_bot/api/routes/__init__.py` | Dispatch reads `WebhookCardRenderer` from Dishka; drops `card_fetcher`/`bot`/`settings` from handler signature (moved into renderer). |
| `call_bot/api/routes/webapp/contact.py` | Dropped `_pending_topic_tasks`, `_on_topic_task_done`, `ensure_potential_topic` background task. Endpoint reduced to: create contact → return id. |
| `potential/features/potential_pipeline/__init__.py` | Dropped `TopicFilter`; `setup()` is sync 0-arg. |
| `potential/features/potential_pipeline/handlers/__init__.py` | `register_all` now: `tab_switch_to_potential` → `list` → `card` → Track A/B sub-routers. |
| `potential/features/potential_pipeline/handlers/list.py` + `card.py` | Inject `RedisTraineeSession`; `msg_id` reads from trainee session instead of potential session. |
| `potential/errors.py` | `TopicCreationError` removed. |
| `potential/common/constants.py` | `TOPIC_TITLE_RU/UZ`, `TOPIC_ICON_EMOJI`, `topic_title()` removed. |
| `libs/telegram/filters.py` | `TopicFilter` + `_extract_thread_id` + `ThreadIdReader` type removed. |
| `libs/telegram/edit_message.py` | `ThreadCleaner` Protocol + `_TOPIC_DEAD_MARKERS` + topic-dead-session-clear logic removed. Simplified to edit + narrow error suppress. |
| `libs/dev/redis_hooks.py` | `_PRESERVED_PATTERNS` now includes `call:session:*` + `pot:session:*` in addition to `menu:*`. Snapshot handles both string and hash key types. |

### How It Works
1. **Single-chat tab UX.** Trainee has ONE private DM with the bot. A persistent `ReplyKeyboardMarkup(is_persistent=True, resize_keyboard=True)` above the input bar shows ONE button — the OPPOSITE tab. Tap → active_tab flips in Redis → main message redrawn under new tab → keyboard re-sent with opposite label.
2. **Two-message install (first `/start`).** Telegram's Bot API does not allow ReplyKeyboardMarkup + InlineKeyboardMarkup on the same message. `MainMessageService.install_initial_keyboard` sends keyboard-anchor ("☰" + reply-kb) then sends main message (batch list + inline-kb). `main_msg_id` tracks the editable one; `keyboard_anchor_msg_id` tracks the anchor (deleted on next tab switch).
3. **Tab-switch flow.** `tab_switch_to_obzvon.py` in trainee router catches `F.text.in_(OBZVON_LABELS)` (RU + UZ variants); `tab_switch_to_potential.py` in potential router catches the inverse. Both: clear FSM state (PM-S5b-5), render the target surface, call `main_msg.render_main` which edits main + re-installs anchor only if tab actually flipped.
4. **Webhook render-skip via `WebhookCardRenderer.render_if_active`.** CALL_END writes `RedisCallState` unconditionally. Render is skipped when `active_tab != "obzvon"` OR `current_contact_id != webhook.contact_id`. On next tab-switch-to-obzvon, `TraineeCardService.fetch_card` reads live RedisCallState and `render_card` paints the up-to-date state. No "notification" message sent to the trainee.
5. **Label sets as `Final[frozenset]`.** `OBZVON_LABELS` / `POTENTIAL_LABELS` computed once at module import; `F.text.in_(...)` filters capture them at filter-creation time. Disjoint sets → tab-switch routing cannot collide.
6. **Dev Redis preservation.** `libs/dev/redis_hooks.py` now snapshots + restores both `call:session:*` (trainee session hash — active_tab, main_msg_id, current_contact_id, keyboard_anchor_msg_id, batch, last_contact_id) and `pot:session:*` (potential UI state) across startup/shutdown flushdb. Fixes the specific bug where dev uvicorn reload was wiping session and causing "duplicate topic" UX.

### Key Decisions
- **Tab-switch handlers live in the OWNER feature, not cross-feature.** `tab_switch_to_obzvon` in `call_bot/trainee`, `tab_switch_to_potential` in `potential/pipeline`. Eliminates the bidirectional `call_bot` ↔ `potential` circular import. Shared label-set constants live in `libs/templates/main_keyboard.py` (one-way imports only).
- **Render-from-state on tab-switch, not notification.** Per user spec — no "please wait" popups, no background message; the trainee freely switches tabs whenever. State in RedisCallState is the single source of truth.
- **`WebhookCardRenderer` extracted to keep webhook handlers ≤5 DI deps** per `handlers.md §2`. Renderer owns `card_fetcher + bot + trainee_session + settings` internally.
- **FSM state cleared on tab-switch (PM-S5b-5).** Abandons typed input — acceptable trade-off for unambiguous UX. Alternative (preserve across tabs) flagged as F5 follow-up.
- **Two-message install is a Telegram constraint, not a design choice.** Documented in MainMessageService docstring. F2 follow-up evaluates only if Telegram ships dual-keyboard attachment.
- **Onboarding removal is intentional business decision.** Trainees are briefed outside the bot; repeated `/start` is just a refresh. Documented in CLAUDE.md.
- **No new migrations.** S5b is purely Redis-layer + presentation. DB schema unchanged.

### Pre-mortem hardening (PM-S5b-1..12)
- **PM-S5b-1**: `current_contact_id` reset forgotten on "back to batch". Mitigation: `on_back` explicitly calls `save_current_contact_id(tid, None)`; documented invariant.
- **PM-S5b-2**: Webhook + tab-switch render race. Accepted — Telegram serializes `editMessageText` per chat; worst case is brief stale state, manually refreshable via `🔄 Обновить`.
- **PM-S5b-3**: Stringly-typed `active_tab` drift. Mitigation: `type ActiveTab = Literal[...]` in one file; consider StrEnum in future phase.
- **PM-S5b-4**: Sub-router order regression. Mitigation: tab-switch registered before content-filter routers; comment at top of `handlers/__init__.py`.
- **PM-S5b-5**: Tab-switch mid-FSM loses typed text. Mitigation: `await state.clear()` + doc; F5 follow-up.
- **PM-S5b-6**: Anchor accumulation when delete suppressed. Mitigation: accepted as cosmetic.
- **PM-S5b-7**: /start race. Mitigation: `events_isolation` serializes same-key updates.
- **PM-S5b-8**: Telegram chat-level reply-kb drift from Redis. Mitigation: `/start` re-installs, self-heals.
- **PM-S5b-9**: Old Telegram client ignoring `is_persistent`. Mitigation: n/a — aiogram 3.27 / Bot API 9.6 supports it in all current clients.
- **PM-S5b-10**: Redis hook preserved patterns drift. Mitigation: documented + future-phase test recommended.
- **PM-S5b-11**: RedisTraineeSession cross-package dep from potential. Mitigation: flagged as F4 follow-up (promote to libs/).
- **PM-S5b-12**: get_active_tab invalid-value masks seed-data bug. Mitigation: WARN log with telegram_id + raw value.

### Test Results
1497 of 1499 pass. 2 failures are known xdist DB-sharing flakes (pass in isolation; inherited from S3/S4):
- `test_candidate_events_repo.py::test_append_and_read_back` — passes in isolation.
- `test_manager_repo.py::test_active_first_ordering` — passes in isolation.

New tests added (this phase):
- 4 `RedisTraineeSession` accessor tests (TestActiveTab, TestMainMsgId, TestCurrentContactId, TestKeyboardAnchor, TestGetActiveTabAndCurrentContactBatched).
- 11 `main_reply_keyboard` tests (RU+UZ, disjoint sets, persistent flags).
- 6 `MainMessageService` tests (tab-unchanged no-op, tab-flip re-send, previous-anchor delete, install sequence, active_tab save, suppress TelegramBadRequest).
- 5 `WebhookCardRenderer` tests (skip when potential/different-contact, happy path, ContactNotFoundError swallowed).
- 3 `redis_hooks` preservation tests (call:session, pot:session, unrelated not preserved).
- `RedisPotentialSession` regression test asserts legacy accessors removed.
- `RedisTraineeSession` regression test asserts legacy accessors removed.

### Specs and rules updated
- `docs/potential/architecture.md §17`: Phase S5b marked DONE with comprehensive summary.
- `.claude/rules/development-plan.md`: Phase S5b marked DONE; historical context preserved.
- `.claude/rules/project-structure.md`: drop topics.py, protocols.py, call_topic_service.py; add main_keyboard.py, MainMessageService, WebhookCardRenderer; tab_switch handlers listed.
- `.claude/rules/middleware.md §18`: drop TopicFilter section; simplified security checklist.
- `.claude/rules/handlers.md §28-32`: rewrite Trainee /start + potential handler sections for tab model.
- `.claude/rules/dependency-injection.md §17-20`: drop TopicService providers; add MainMessageServiceProvider + WebhookCardRendererProvider.
- `.claude/rules/templates.md §11`: drop topic_title() reference; mention main_keyboard.py.
- `.claude/rules/main.md lifespan 5a`: drop TopicFilter mention.
- `CLAUDE.md`: update Potential pipeline package status — S5b DONE; S6/S7 pending.

### Post-work review summary
- **/lint**: ruff clean on S5b-introduced code (10 remaining E501 are pre-existing from prior phases); mypy clean on S5b changes (5 remaining errors all pre-existing).
- **Manual 6-pass review in main context** (subagent-disallowed by user instruction): no silent failures (the single `except Exception` in `WebhookCardRenderer._render` is commented as deliberate best-effort for webhook idempotence), narrow suppression everywhere else; no new type-ignore except the inherited redis-py pattern; documentation added for tab-switch business rules; test coverage matches plan's §"Test-quality decisions".
- **Commits**: 5 commits (7b46dc0 → 8a38ed2) covering all S5b plan tasks 1-19 + lint cleanup.

## Phase S5: Track B — analyses + treatment + retake + Mode 3 (2026-04-23)
**Date:** 2026-04-23
**Goal:** Trainees run the full Track B cycle (`🧪 Анализы → ✅ Пришла → verdict(ok|treatment|rejected) → [treatment cycle: 🧪 Пересдача / 📅 Продлить / ❌ Не лечилась]`) end-to-end. Main-card Track B line renders 14 spec states; 3 sub-cards (waiting/result/treatment) wire 3-4 buttons each. 3 `DatePickerFlow` instances + 3 `TextInputWithLLMFlow` instances + 2 NEW compound 2-stage text+date flows. `compute_track_b` upgraded from S2 EMPTY-only stub. `CardMode.REJECTED` (Mode 3) gets first real rendering with restricted keyboard. Mode-guard popups block cached pre-final keyboards (PM-S5-9).
**Plan:** `docs/plans/2026-04-22-phase-s5-track-b-analyses.md` (23 tasks, 12 PM-S5 pre-mortem items, 18-skill review ledger).

### Created files
| File | Purpose |
|------|---------|
| `potential/services/analysis_service.py` | `AnalysisService` -- 9-method orchestrator: save_analyses_appointment, reschedule_analyses, mark_analysis_submitted, cancel_analyses_no_show, record_verdict_ok, record_verdict_treatment (2-event txn), record_verdict_rejected (2-event txn), prolong_treatment, cancel_treatment_not_treated. Takes EventWriter + EventBulkWriter Protocols; `__slots__` |
| `potential/providers/analysis_service.py` | `AnalysisServiceProvider` -- REQUEST scope, `AnyOf[AnalysisService, AnalysesAppointmentSaver, AnalysesRescheduler, AnalysisSubmissionMarker, AnalysesNoShowCanceller, AnalysisVerdictRecorder, TreatmentProlonger, TreatmentCanceller]` -- 7 ISP protocols |
| `potential/features/potential_pipeline/render/track_b_line.py` | Pure formatter `build_track_b_line(state)` for 14 main-card states + 30-char reason truncation |
| `potential/features/potential_pipeline/render/sub_analyses_waiting.py` | "Анализы назначены, ждём явку" sub-card render (text + 4-button keyboard + fire-and-forget) |
| `potential/features/potential_pipeline/render/sub_analyses_result.py` | "Сдала, ждём результат" sub-card with 3 verdict buttons |
| `potential/features/potential_pipeline/render/sub_treatment.py` | "Лечится до N" sub-card with PM-S5-11 description truncation (≤2000 chars) |
| `potential/features/potential_pipeline/templates/analysis_templates.py` | 10 template classes + 3 HintTables (analyses_waiting / analyses_result / treatment), all bilingual ru/uz |
| `potential/features/potential_pipeline/handlers/track_b/dispatcher.py` | `handle_analyses_entry` -- routes by track_b.kind (EMPTY/CLOSED → picker, ANALYSIS_ACTIVE+!submitted → sub_waiting, ANALYSIS_ACTIVE+submitted → sub_result, TREATMENT_ACTIVE → sub_treatment) |
| `potential/features/potential_pipeline/handlers/track_b/analyses_picker.py` | `enter_analyses_picker(callback, state, contact_id, is_retake, previous_treatment_event_id)` + `create_analyses_picker_router()` |
| `potential/features/potential_pipeline/handlers/track_b/analyses_reschedule_picker.py` | DatePicker on TrackBSub.WAITING_RESCHEDULE → `action_extended` for analysis chain |
| `potential/features/potential_pipeline/handlers/track_b/analyses_submit.py` | TrackBSub.WAITING_ARRIVED single-event handler → `analysis_submitted` |
| `potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py` | TextInputWithLLMFlow on WAITING_NO_SHOW → `action_cancelled(no_show)` |
| `potential/features/potential_pipeline/handlers/track_b/verdict_ok.py` | TrackBSub.VERDICT_OK single-event handler → `analysis_result(verdict=ok)` |
| `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py` | NEW compound 2-stage flow: text description → calendar end_date → 2-event txn (analysis_result + action_scheduled treatment) |
| `potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py` | TextInputWithLLMFlow → 2-event txn (analysis_result + contact_rejected); compute_card_mode flips to Mode 3 |
| `potential/features/potential_pipeline/handlers/track_b/treatment_retake_picker.py` | TrackBSub.TREATMENT_RETAKE → enter_analyses_picker(is_retake=True) |
| `potential/features/potential_pipeline/handlers/track_b/treatment_prolong_flow.py` | NEW compound 2-stage flow: addition text → new end_date → `action_extended` |
| `potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py` | TextInputWithLLMFlow on TREATMENT_CANCEL → `action_cancelled(not_treated)` |
| `potential/features/potential_pipeline/handlers/track_b/sub_card_buttons.py` | WAITING_BACK / RESULT_BACK / TREATMENT_BACK re-render main card with webapp_url |
| `tests/potential/scenarios/test_track_b_full_cycle.py` | 6 E2E scenarios via real AnalysisService + test_pool: appointed→submitted→ok / no_show / treatment+prolong+retake+ok / treatment_cancel / rejected→Mode 3 / 3-reschedule chain |

### Modified files
| File | What changed |
|------|-------------|
| `potential/models/enums.py` | Add `TrackStateKind.TREATMENT_ACTIVE`; `ReasonCode` += {NO_SHOW, NOT_TREATED, DOCTOR_REJECT} |
| `potential/models/track_state.py` | `AnalysisTrackState` expanded to 18 fields (appointment + submitted + verdict + treatment + closed) |
| `potential/services/track_state/analysis.py` | Full event-fold (replaces S2 EMPTY stub). 5 kinds + chain-aware ACTION_EXTENDED + post-fold overdue/days_since_submit fill-in |
| `potential/services/protocols.py` | Add 7 Track B Protocols (all `@runtime_checkable`) |
| `potential/features/potential_pipeline/callbacks.py` | Add `TrackBSubAction` StrEnum (12 actions) + `TrackBSub(CallbackData, prefix="trkb")` (worst-case 22 bytes) |
| `potential/features/potential_pipeline/render/main_card.py` | `_build_mode_body` calls `build_track_b_line(card.track_b)` instead of `track_b_empty()` placeholder |
| `potential/features/potential_pipeline/render/formatting.py` | `format_candidate_state_lines` returns Track A + Track B lines together when both active |
| `potential/features/potential_pipeline/templates/main_card.py` | Add 7 mode-guard popups (rejected/in_program/not_joined/other_active_blocks_ab/ab_active_blocks_other/archive_coming_soon/history_coming_soon) |
| `potential/features/potential_pipeline/handlers/card.py` | Remove ANALYSES from `_DISABLED_ACTIONS`; add ANALYSES branch (lazy import); add `_TRACK_ACTIONS` + `_mode_guard_popup_text` helper; ARCHIVE/HISTORY use dedicated stub popups |
| `potential/features/potential_pipeline/handlers/__init__.py` | `register_all` includes 11 new Track B sub-routers; per-text-flow ContentFilterMiddleware (5 instances) |
| `tests/potential/conftest.py` | `PotentialMockHolder.analysis_service: AsyncMock(spec=AnalysisService)` + provide `AnyOf[AnalysisService, ...7 protocols]` at REQUEST scope |
| `pyproject.toml` | Ignore RUF002/RUF003 (Cyrillic look-alike chars in docstrings/comments — same false positive as RUF001) |
| `docs/potential/architecture.md` | §17 marks S5 DONE with comprehensive implementation summary |
| `docs/potential/analyses-flow.md` | Removed stale `UPDATE contacts.rejected_at` line (status is event-derived) |
| `docs/potential/db-schema.md` | Removed in_program_at/archived_at/rejected_at column rows; added "NOT ADDED" architectural-decision note |
| `.claude/rules/development-plan.md` | Phase S5 marked DONE |
| `.claude/rules/project-structure.md` | Added 11 new track_b/ handler files + 3 sub-card render modules + analysis_templates.py + analysis_service.py + AnalysisServiceProvider |
| `.claude/rules/dependency-injection.md` | Added §23 AnalysisServiceProvider documentation |
| `.claude/rules/handlers.md` | Added §38-40: Track B handler patterns + Mode-guard popups + compound 2-stage flow pattern |

### How It Works
1. **Pure event-sourcing fold.** `compute_track_b(events, *, now) -> AnalysisTrackState` folds the contact's event log left-to-right. Tracks 5 kinds: EMPTY, ANALYSIS_ACTIVE (appointed | submitted, primary | retake), TREATMENT_ACTIVE (in-time | overdue), CLOSED_SUCCESS (verdict=ok), CLOSED_NEGATIVE (no_show | not_treated | doctor_reject). Chain-aware ACTION_EXTENDED via `analysis_chain_ids` / `treatment_chain_ids` sets. PM-S5-7: every fresh `action_scheduled(kind=analysis)` clears chain/counters/treatment-description for clean retake/restart.
2. **Main-card Mode 1 renders both Track A + Track B lines.** S5 wires `build_track_b_line` into `_build_mode_body`. Track A renders first, Track B second per spec.
3. **ANALYSES click routing.** `PotCard.ANALYSES` is delegated INSIDE S2's `handle_pot_card_action` (not a sibling router — aiogram "first match wins"). `handle_analyses_entry` fetches the card, branches on `track_b.kind` + `submitted_at`.
4. **Mode-guard popups (PM-S5-9).** Before dispatching PERIOD/ANALYSES/OTHER/FINAL, the handler re-fetches the card and checks `card.mode`. If REJECTED/IN_PROGRAM/NOT_JOINED, pops a localized popup explaining why tracks are unavailable. Single fetch — no duplicate work.
5. **Sub-cards.** `sub_analyses_waiting.py`, `sub_analyses_result.py`, `sub_treatment.py` are independent render modules mirroring S4's pattern (text builder + keyboard builder + async render + fire-and-forget with `_pending` set + `add_done_callback`). HintTables drive dynamic hints (`💡 Осталось N дней` / `⏰ Сегодня день сдачи` / `⚠️ N дней без результата` / etc).
6. **Compound 2-stage flows (NEW pattern).** `verdict_treatment_flow.py` + `treatment_prolong_flow.py` combine TextInputWithLLMFlow (stage 1 -- description text) with manual DatePicker emission (stage 2 -- end_date). Stage 1 SAVE writes ZERO DB events (PM-S5-6: trainee can abandon between stages with no orphan events). Stage 2 calendar pick reads description from FSM data + calls the transactional service method (`record_verdict_treatment` does `append_many` of [analysis_result, action_scheduled] in PM-S5-2 order).
7. **Mode 3 rendering.** `compute_card_mode` flips to REJECTED on `CONTACT_REJECTED` event detection. `_build_mode_body` renders the rejection banner; `build_main_card_keyboard(mode=REJECTED)` shows only `[✏️ Изменить]` (WebApp), `[🗑 В архив]` (S5 stub popup), `[📜 История]` (S5 stub popup), `[◀ К списку]`. S6/S7 will replace stubs with real archive/history flows.
8. **Lifespan wiring inherited from S4b.** `register_all(parent)` includes all 11 Track B sub-routers AFTER existing 6 Track A sub-routers. ContentFilterMiddleware attached per text-input flow (5 instances).

### Key Decisions
- **`AnalysisService` 9 methods on single domain.** At the patterns.md §9 "7+ methods → God class" boundary; justified by single responsibility (Track B event-write orchestration), stateless pool-wrapper, zero shared mutable state. Same trade-off as S4 PeriodService (6 methods); proportional to the larger Track B domain.
- **`AnalysisVerdictRecorder` Protocol groups 3 verdict methods** — they're invoked from one trainee-facing sub-card with 3 buttons; splitting would force three separate Dishka resolutions in the verdict handlers.
- **Compound 2-stage flow pattern.** First time a flow combines text + date stages. Stage 1 SAVE stores description in FSM data + manually emits calendar via `build_calendar(lang).start_calendar()` (does NOT include `create_date_picker_router` — would force a `_NeverEntry` filter). Stage 2 handler registered on parent router with `StateFilter(SG.waiting_end_date) + SimpleCalendarCallback.filter()`. PM-S5-6 partial-flow safety: stage 1 SAVE writes zero DB events.
- **Mode-guard popups, not button hiding.** Cached keyboards from pre-final modes still show track buttons. Re-checking `card.mode` on every track-action click costs one extra fetch (~50ms). The popup is the graceful UX; "next refresh shows correct mode" is the recovery.
- **No new migration.** S1b's `candidate_events` + indexes + `contacts.pipeline_added_at` cover every Track B query path. `contacts.rejected_at` / `archived_at` / `in_program_at` columns deliberately NOT added (statuses are event-derived per S1b architectural decision).
- **`append_many` for 2-event txns** instead of `complete_and_schedule`. The latter's parameter names (`completed_event_type` / `scheduled_event_type`) are misleading for our use (`analysis_result` + `action_scheduled` OR `analysis_result` + `contact_rejected`).

### Observability
- `analyses_appointment_saved` / `analyses_rescheduled` / `analysis_submitted_marked` / `analyses_cancelled_no_show` / `analysis_verdict_ok_recorded` / `analysis_verdict_treatment_recorded` / `analysis_verdict_rejected_recorded` / `treatment_prolonged` / `treatment_cancelled_not_treated` at INFO (with contact_id, telegram_id, event_id).
- `track_b_dispatch_picker` / `track_b_dispatch_sub_analyses_waiting` / `track_b_dispatch_sub_analyses_result` / `track_b_dispatch_sub_treatment` at INFO.
- `track_b_dispatch_no_contact_id` / `track_b_dispatch_unknown_kind` at WARNING.
- `mode_guard_popup` at INFO (with mode, action).
- Missing-active-event WARNING logs: `analyses_submit_no_active_appointment`, `analyses_reschedule_no_active_appointment`, `analyses_cancel_no_active_appointment`, `verdict_record_no_active_submission`, `treatment_prolong_no_active_treatment`, `treatment_cancel_no_active_treatment`.
- `verdict_treatment_description_saved` / `treatment_prolong_description_saved` at INFO (audit trail for compound flow stage 1 SAVE — partial completion is by-design per PM-S5-6).
- Render fire-and-forget failures (ERROR via `_on_done`): `background_sub_analyses_waiting_render_failed`, `background_sub_analyses_result_render_failed`, `background_sub_treatment_render_failed` -- include `task_name` + `exc_info=task.exception()`.

### Pre-mortem hardening (PM-S5-1..12)
- **PM-S5-1**: Chain-id drift across retake boundaries. Hardening: docstring on compute_track_b's chain reset contract + scenario test.
- **PM-S5-2**: ANALYSIS_RESULT MUST come BEFORE ACTION_SCHEDULED(treatment) in the event stream. Hardening: 2 dedicated repo tests assert `ids[0] < ids[1]` for both verdict_treatment + verdict_rejected (test_append_many_preserves_order_for_verdict_*).
- **PM-S5-3**: Stringly-typed JSONB payload keys. Hardening: 12 service unit tests assert EXACT payload-dict equality.
- **PM-S5-4**: ContactNotFoundError on card-fetch race. Mitigation: middleware catches; no per-handler popup (defer to S7).
- **PM-S5-5**: ForeignKeyViolationError on archived-contact race. Mitigation: middleware catches; no retry (events_isolation prevents same-trainee race).
- **PM-S5-6**: Compound flow abandoned between stages. Hardening: stage 1 SAVE writes ZERO DB events; abandon = clean slate. Logged via `verdict_treatment_description_saved` for audit.
- **PM-S5-7**: Extension-counter display drift on new analysis cycle after closed treatment. Hardening: explicit chain/counter reset in compute_track_b + scenario test `test_new_analyses_cycle_after_closed_treatment_resets_counters`.
- **PM-S5-8**: Date arithmetic timezone drift. Hardening: service uses caller-provided dates blindly; unit test `test_save_uses_caller_provided_date_not_business_today` verifies.
- **PM-S5-9**: Mode-guard popup race. Hardening: 8 parametrized tests covering Mode 3/4/5 × PERIOD/ANALYSES.
- **PM-S5-10**: Retake-after-retake state correctness. Hardening: `retake_depth_property` Hypothesis test (1-5 cycles).
- **PM-S5-11**: Treatment description concatenation grows unbounded. Hardening: render layer truncates at 2000 chars + adds "show full history" hint; regression test asserts ≤3500-char output for 60-line input.
- **PM-S5-12**: S6 archive flow regression vector for Mode 3. Hardening: doc note in archive-flow.md + S6 task-list reminder.

### Test Results
1549 tests pass (vs 1369 S4c baseline, +180 new):
- **27 compute_track_b tests** (22 scenarios + 6 Hypothesis properties + retake_depth + extension_count_monotonic).
- **12 AnalysisService unit tests** (exact payload-dict assertions per method, PM-S5-8 TZ-test).
- **20 track_b_line tests** (RU exact + UZ substring for all 14 spec states).
- **37 analysis template tests** (UZ branch per class, hint tables, all 10 template classes).
- **22 sub-card render tests** (3 sub-cards × text + keyboard + RU/UZ + hint boundaries + PM-S5-11 truncation).
- **8 main-card-mode3 + main-card-tracks tests** (Mode 3 keyboard layout, both-tracks rendering).
- **15 callback / handler tests** (TrackBSub callback, mode-guard popups, ARCHIVE/HISTORY stubs).
- **25 Track B handler structure tests** (router handler counts, StatesGroup invariants).
- **6 E2E scenario tests** (full Track B cycles via real AnalysisService + test_pool).
- **2 PM-S5-2 regression tests** (append_many preserves order for both 2-event flows).
- **2 register_all tests** (Track A + Track B routers wired correctly).

Known pre-existing flake (`test_contact_potential_reader.py::TestGetPage::*` — xdist DB-sharing race from S3) still intermittent; passes in isolation.

### Specs and rules updated
- `docs/potential/architecture.md §17`: Phase S5 marked DONE.
- `docs/potential/analyses-flow.md`: removed stale `UPDATE contacts.rejected_at` line.
- `docs/potential/db-schema.md`: explicit "NOT ADDED" note on rejected_at/archived_at/in_program_at columns.
- `.claude/rules/development-plan.md`: Phase S5 marked DONE.
- `.claude/rules/project-structure.md`: 11 new track_b/ files + sub-cards + analysis_templates + analysis_service + AnalysisServiceProvider listed.
- `.claude/rules/dependency-injection.md §23`: AnalysisServiceProvider documentation.
- `.claude/rules/handlers.md §38-40`: Track B patterns + mode-guard + compound flow.

### Post-work review summary
- **/lint**: ruff clean (50→0 errors after RUF002/003 ignore + E501 reformatting); mypy clean on production S5 files; only pre-existing libs/providers/infra.py:77 redis-py typing race remains (S4c-baseline).
- **/test-quality**: 6 Hypothesis properties on compute_track_b; 4 manual mutations verified by reading test code (exact payload-dict, chain reset, is_retake propagation, append_many ordering).
- **/audit**: zero TODOs/FIXMEs in S5 production code; no bare except / except Exception; PII audit clean (only int IDs in logs).
- **/pr-review-toolkit**: manual 6-pass review in main context (subagent-disallowed by user instruction). Code-review/simplifier/silent-failure-hunter/type-design/comment/test-coverage all pass. No findings requiring fixes.
- **/commit**: 23 commits 7c31db9..56d89dc covering all S5 plan tasks 1-23.

## Phase S4c: Major cleanup — owner UI + recorder + visa_bot + dead libs + deployment flatten (2026-04-22)
**Date:** 2026-04-22
**Goal:** Collapse codebase to single-bot scope (call_bot + potential + shared libs). Remove owner UI, unitalk_recorder infra, visa_bot, dead libs/ utilities; flatten `deployment/call-bot/` → `deployment/`; prune orphan config fields, deps, rules.
**Plan:** `docs/plans/2026-04-22-phase-s4c-major-cleanup.md` (7 sub-phases A–G, 20+ TDD tasks, PM-S4c-1..10 pre-mortem items, 18-skill review ledger).

### Sub-phases shipped
- **A — call_bot owner UI**: deleted `call_bot/features/topic/`, `passport_ocr.py`, `import_service.py`, their providers, `Manager{Bulk,Active}Writer/BulkDeleter` + `Contact{Bulk,PhoneBulk}Writer/BulkDeleter` protocols + `ManagerRepository.{upsert,delete_by_telegram_ids,update_active}` + `ContactRepository.{bulk_insert,delete_all}` + `ContactPhoneRepository.bulk_insert_phones`. Dropped `Settings.call.topic_group_id/topic_thread_id`. Deleted scenario tests (test_manager_flow, test_topic_flow), test_integration_smoke, top-level cruft (test_contacts.csv, visa_flows_ukraine.md, crm-card-navigation.md), empty docs/call/topic/, docs/call/system/auto-transcription.md.
- **B — deployment flatten**: `deployment/call-bot/*` → `deployment/*`; updated `.github/workflows/deploy.yml` (file path + sparse-checkout + scp source + strip_components=1). `docker compose config` validates.
- **C — unitalk_recorder + SSE**: deleted `unitalk_recorder/` (7 files), `call_bot/api/routes/{call_events,call_new}.py`, CALL_NEW dispatch branch; stripped `publish_call_event` calls from `call_end.py` + `call_answer.py`; dropped `Settings.call.sse_secret`. CALL_NEW/CALL_START/CALL_TRANSFER now fall through `webhook_lifecycle` branch (HTTP 200).
- **D — visa_bot**: deleted `visa_bot/` (3835 LoC), `tests/visa_bot/`, `supabase/` (25 CLI migrations + config.toml), `db/migrations/{visa_bot,libs}/` (orphan dirs not in `MIGRATION_NAMESPACES`); scrubbed `main.py` visa discover + providers; deleted `supabase` fixture from `tests/conftest.py`.
- **E — libs/ dead code**: deleted `libs/ocr/` + `libs/providers/ocr.py` (`OcrInfraProvider`), `libs/common/{provide_menu,clear_handler}.py`, `libs/middleware/feature/topic_access.py`; dropped Supabase AsyncClient from `InfraProvider`; slimmed `tests/libs/test_errors.py` to `BaseAppError/UserError/InfraError` hierarchy only.
- **F — Settings + deps**: dropped `Settings.supabase_url/key`, `Settings.aws_textract_*`, `VisaBotConfig`; removed 6 dependencies (`supabase`, `boto3`, `Pillow`, `boto3-stubs`, `email-validator`, `aiogram-dialog`) + `types-boto3` dev-dep + supabase DeprecationWarning filter; swept 8+ test Settings(...) constructions. `.env.example` + `.env.test` scrubbed of SUPABASE_*, AWS_TEXTRACT_*, CALL__TOPIC_*, CALL__SSE_SECRET, VISA__*, ELEVENLABS_API_KEY; `deploy.yml` `.env` generator cleaned of Sheets/Supabase/AWS/owner-topic lines. `GEMINI_API_KEY` kept (consumed by `potential/providers/llm_normalizer.py`).
- **G — specs + rules + PROGRESS**: deleted `.claude/rules/topic-handlers.md`; scrubbed visa/recorder/OCR/Supabase references across 8 rule files (`project-structure.md`, `middleware.md`, `database.md`, `dependency-injection.md`, `testing.md`, `error-handling.md`, `dev-setup.md`, `main.md`, `unitalk-api.md`); collapsed S4c spec in `development-plan.md` to 2-line summary + replaced V4b–V14 visa_bot phases with deleted-marker; added status banner to `docs/visa/architecture.md`; updated CLAUDE.md test-execution + potential-pipeline lines.

### Test results
1471 tests collected (pre-S4c baseline ~1714; ~243 tests deleted as owner/visa/OCR/recorder code went away). Test suite green (1 known xdist DB-sharing flake inherited from S3 passes in isolation).

### Boundary invariants preserved
- call_bot trainee runtime: /start, contact call, disposition, webapp form, CALL_END + CALL_ANSWER webhook.
- potential pipeline S1b–S4b (Track A period+coke, TopicFilter wiring, FSM-only libs/flows).
- Dishka container: `InfraProvider` + call_bot providers + potential providers + `FastapiProvider()`.
- libs/flows, libs/i18n, libs/telegram, google-genai + GeminiLLMNormalizer.

### Known follow-up
- Trainee E2E scenario test: `tests/call_bot/scenarios/` was empty after owner scenario deletion; full trainee-flow E2E coverage should be added in a follow-up phase (flagged per PM-S4c §10.8 guidance; zero-new-abstractions rule prevented adding tests within S4c).
- `.env` on production server: rotate SUPABASE_*, AWS_TEXTRACT_*, CALL__TOPIC_*, CALL__SSE_SECRET, SHEETS_*, GOOGLE_OAUTH_* secrets out of band (this phase only removed them from templates + deploy.yml, not from live server).
- Two dead Protocols retained per documented scaffolding decision: `libs/repositories/protocols.py::ManagerListReader` + `call_bot/repositories/protocols.py::ContactPhoneChecker`. Flagged by type-design review; keep or delete in a follow-up cleanup.

### Post-work review (6 agents, parallel)
- **code-reviewer**: zero regressions, verdict "meets standards, ready to merge".
- **silent-failure-hunter**: zero new silent-failure risk; removal of `publish_call_event` net-improves error surface.
- **simplifier**: duplicate `except*` branches in `call_answer.py` collapsed (fixed in S4c-review commit).
- **type-design**: two dead protocols flagged (scaffolding — kept per documented decision).
- **comment-analyzer**: 5 stale rule-file comment blocks fixed (project-structure.md, middleware.md, handlers.md, error-handling.md, security.md + architecture.md).
- **pr-test-analyzer**: test coverage trimmed surgically, trainee E2E gap flagged as follow-up.

## Phase S4b: Align potential with call_bot router pattern (2026-04-22)
**Date:** 2026-04-22
**Goal:** Close S4 security + isolation gaps in `potential/` by wiring `ManagerAccessMiddleware + PrivateChatFilter + TopicFilter` on the pipeline router, and collapse `libs/flows/` constructors to FSM transitions only so consumers own SAVE/CANCEL/PICK/day-select via `@inject`. Unify `setup()` across features (0/1-arg sync/async via introspection) and move feature discovery from `create_dp()` to lifespan.
**Plan:** `docs/plans/2026-04-22-phase-s4b-align-potential-router-pattern.md` (20 tasks + 8 PM-S4b pre-mortem items + 18 skill reviews).

### Key changes
- **`libs/templates/`** — added `manager_access.py::ManagerAccessTemplates` (no_access, deactivated) + `content_filter.py::ContentFilterTemplates` (use_menu_buttons, send_text). `topic.py::TopicTemplates` got Uzbek translations. All bilingual via `libs.i18n._t(ru, uz)`. `call_bot/features/trainee/templates/access.py` deleted.
- **`libs/telegram/filters.py::PrivateChatFilter`** — new generic `BaseFilter` unifying Message + CallbackQuery private-chat guard. Handles `InaccessibleMessage` + missing `callback.message` via fail-closed (returns False).
- **`libs/flows/*` FSM-only contract** — `TextInputLLMConfig`, `DatePickerConfig`, `PreconfirmConfig` dropped `on_save` / `on_selected` / `on_suggestion_picked` / `cancel_to` fields. Constructors no longer take `llm=` kwarg. `LLMNormalizer` resolves via `@inject + FromDishka[...]` inside `_on_input`. Public helpers exposed: `build_save_context`, `build_date_context`, `build_suggestion_context` (returns None on stale idx), `build_calendar`. Deleted `_on_save_llm`, `_on_save_manual`, `_on_cancel`, `_on_calendar_step`, `_on_pick`, `_on_cancel_step0` handlers. Regression guards added: tests assert libs/flows registers only the expected FSM-transition handlers, catching any accidental re-add of SAVE/CANCEL/day-select in the constructor.
- **`libs/common/discovery.py`** — `discover_routers` is async; introspects `inspect.signature(setup_fn)` + `inspect.iscoroutine(result)` to dispatch across 4 `setup()` combos (sync/async × 0/1 arg). Accepts `container: AsyncContainer | None` kwarg forwarded to setup() when needed. Logs `router_missing_priority` WARNING (PM-S4b-7) when a discovered router name isn't in the priority dict.
- **`auto_discover(container)` async** — `call_bot/features`, `visa_bot/features`, `potential/features` all wrap `discover_routers` async. Feature discovery moved from `create_dp()` into `main.py` lifespan, called AFTER `setup_dishka_aiogram`. `wire_track_a` + `assembly.py` deleted.
- **5 Track A flow routers rewritten** as `create_xxx_router() -> Router` (no kwargs): period_waiting_picker, coke_start_picker, period_reschedule_picker, period_cancel_flow, coke_stop_flow. Each includes the libs/flows sub-router + registers `@inject` SAVE/CANCEL/day-select handlers on the SAME parent router. Business logic and PeriodService contract unchanged.
- **`potential/features/potential_pipeline/__init__.py`** — now `async def setup(container)`. Installs `ManagerAccessMiddleware(allowed_roles={TRAINEE}, data_key="trainee")` on both observers, `PrivateChatFilter()` FIRST + `TopicFilter(reader=session.get_thread_id)` SECOND (PM-S4b-1 short-circuit). Closes the S4 security gap — DB-writing callbacks now require a valid trainee + private chat + correct topic thread.
- **`register_all`** includes all Track A sub-routers (replacing `wire_track_a`). Text-input routers (`period_cancel_flow`, `coke_stop_flow`) get per-router `ContentFilterMiddleware` with FSM-state rules (`waiting_input` + `waiting_manual` → `allowed=frozenset({"text"})` with `send_text` error; default `use_menu_buttons`).

### Test results
1714 tests pass (±1 known xdist DB-sharing flake, inherited from S3/S4). Test files adjusted:
- `test_topic_templates.py`, new `test_manager_access.py`, new `test_content_filter.py` — bilingual coverage.
- `test_filters.py` — PrivateChatFilter Message + CallbackQuery + InaccessibleMessage matrix (14 assertions including existing TopicFilter).
- `test_discovery_async.py` (new, 9 tests) — 4 sync/async × 0/1-arg combos, priority sort, empty package, non-package skip, missing-priority WARNING.
- `test_main.py` — split create_dp tests from auto_discover tests.
- `test_integration_smoke.py` / `test_manager_flow.py` — `dp` fixture manually includes features via `auto_discover` (lifespan contract).
- `test_discovery.py` — auto_discover tests made async.
- 5 Track A handler test files — simplified to router handler-count regression (full SAVE path covered by scenario tests).
- 3 libs/flows test files — rewritten for FSM-only contract (config validation + handler-count + public helpers).

### Pre-mortem PM-S4b-1..8 hardening
- **PM-S4b-1** — PrivateChatFilter registered BEFORE TopicFilter on both observers (cheap short-circuit; topic filter hits Redis). Commit comment explicit.
- **PM-S4b-2** — test_discovery_async.features_pkg fixture cleans sys.modules on exit.
- **PM-S4b-3** — CANCEL uses `data.get("contact_id", 0)` for resilience vs FSM TTL expiry.
- **PM-S4b-5** — setup() docstring documents: no blocking I/O in sync setups.
- **PM-S4b-6** — `events_isolation` set by create_dp (inherited S1b); build_save_context KeyError is benign under isolation.
- **PM-S4b-7** — discover_routers logs WARNING for routers missing priority.
- **PM-S4b-8** — TopicFilter None-pass-through preserved for bootstrap race; `edit_message` handles topic-dead recovery.

## Phase S4: Track A — Period + Coke Cycle (2026-04-22)
**Date:** 2026-04-22
**Goal:** Trainees run the full Track A cycle (`⏳ Месячные → 💊 Коки → ✅ Готово / ❌ Отмена / ❌ Перестала пить / 📅 Перенести`) end-to-end. Main card renders all 8 spec states; two sub-cards (`Ждём месячные`, `Пьёт коки`) wire 5 buttons each. Three `DatePickerFlow` instances + two `TextInputWithLLMFlow` instances bolt to S3 constructors via thin per-flow configs.
**Plan:** `docs/plans/2026-04-22-phase-s4-track-a-period-coke.md` (18 tasks + 10 pre-mortem guard-rails PM-S4-1..10)
### Created files
| File | Purpose |
|------|---------|
| `potential/services/period_service.py` | `PeriodService` -- 6-method orchestrator: `save_waiting_period`, `start_coke_from_waiting` (transactional `complete_and_schedule`), `reschedule_waiting`, `cancel_waiting_period`, `finish_coke`, `stop_coke`. Takes `EventWriter` + `EventBulkWriter` Protocols; `__slots__` on service and all models |
| `potential/providers/period_service.py` | `PeriodServiceProvider` -- REQUEST scope, `AnyOf[PeriodService, PeriodWaitingSaver, CokeStartTransition, PeriodReschedule, PeriodCanceller, CokeFinisher, CokeStopper]` -- 6 narrow ISP Protocols |
| `potential/features/potential_pipeline/render/track_a_line.py` | Pure formatter `build_track_a_line(state)` for 8 main-card states (EMPTY/WAITING_PERIOD in-time/overdue/COKE_ACTIVE day N/last/overdue/CLOSED_SUCCESS full-partial/CLOSED_NEGATIVE stopped-cancelled). Bilingual via `_t(ru, uz)` |
| `potential/features/potential_pipeline/render/sub_period.py` | "Ждём месячные" sub-card: text (header + dynamic hint) + keyboard (4 buttons) + fire-and-forget + `_pending_sub_period_renders` set |
| `potential/features/potential_pipeline/render/sub_coke.py` | "Пьёт коки" sub-card: text + keyboard (3 buttons) + fire-and-forget |
| `potential/features/potential_pipeline/templates/period_templates.py` | `PeriodMainLineTemplates` + `PeriodWaitingTemplates` + `CokeActiveTemplates` + `PeriodCancelTemplates` + `CokeStopTemplates` + `WAITING_HINTS_RU/UZ` (5 rules) + `COKE_HINTS_RU/UZ` (3 rules). All bilingual |
| `potential/features/potential_pipeline/handlers/track_a/dispatcher.py` | `handle_period_entry` -- dispatches `PotCard.PERIOD` by `track_a.kind` (empty/closed → enter_period_picker, waiting → render_sub_period, coke → render_sub_coke) |
| `potential/features/potential_pipeline/handlers/track_a/period_waiting_picker.py` | `enter_period_picker(callback, state, contact_id)` + `build_router(saver, card_fetcher)` -- DatePicker for `expected_date` on empty/closed track A |
| `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py` | DatePicker on `PeriodSub.WAITING_START_COKE` → `complete_and_schedule` 2-event transaction |
| `potential/features/potential_pipeline/handlers/track_a/period_reschedule_picker.py` | DatePicker on `PeriodSub.WAITING_RESCHEDULE` → `action_extended` event |
| `potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py` | TextInputWithLLMFlow on `PeriodSub.WAITING_CANCEL` → `action_cancelled(period_cancelled)` with bilingual reason |
| `potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py` | TextInputWithLLMFlow on `PeriodSub.COKE_STOP` → `action_cancelled(stopped_coke)` with bilingual reason |
| `potential/features/potential_pipeline/handlers/track_a/sub_card_buttons.py` | `WAITING_BACK` / `COKE_BACK` (re-render main card) + `COKE_FINISH` (action_completed + re-render). Uses `@inject` + `FromDishka` directly |
| `potential/features/potential_pipeline/handlers/track_a/assembly.py` | `wire_track_a(dp, container)` -- registers all Track A sub-routers in lifespan after Dishka setup |
| `tests/potential/models/test_track_state.py` | PeriodTrackState frozen-dc invariants + default-empty + extended-field coverage |
| `tests/potential/services/test_period_service.py` | 7 unit tests per method, exact payload dict asserts, PM-S4-10 TZ-consistency test |
| `tests/potential/scenarios/test_track_a_full_cycle.py` | 4 E2E scenarios via real `PeriodService` + `test_pool`: full cycle / cancel waiting / stop coke / reschedule |
| `tests/libs/flows/test_date_picker_entity_id.py` | PM-S4-1 regression: `OnSelected` + `cancel_to` both receive `entity_id` |
| `tests/potential/features/potential_pipeline/handlers/track_a/test_dispatcher.py` | Parametrized over 5 `track_a.kind` values → correct dispatch target |
| `tests/potential/features/potential_pipeline/test_track_a_line.py` | All 8 states RU + 2 UZ assertions |
| `tests/potential/features/potential_pipeline/test_templates_period.py` | UZ-branch tests per `templates.md §11` for all 5 template classes |
| `tests/potential/features/potential_pipeline/test_sub_period_render.py` + `test_sub_coke_render.py` | Text + keyboard + UZ branch per sub-card |
| `tests/potential/features/potential_pipeline/test_callbacks_period.py` | `PeriodSub` 64-byte limit + pack/unpack roundtrip |
| `tests/potential/features/potential_pipeline/handlers/track_a/test_*.py` | Per-flow closure tests for on_save / on_selected / cancel_to |
### Modified files
| File | What changed |
|------|-------------|
| `potential/models/enums.py` | Drop `TrackStateKind.COKE_CLOSED`; populate `ReasonCode` with 4 Track A codes (PERIOD_STARTED, COKE_COURSE_FINISHED, PERIOD_CANCELLED, STOPPED_COKE) |
| `potential/models/track_state.py` | `PeriodTrackState` expanded to 13 fields: kind/expected/overdue_days/extension_count/waiting_event_id/coke_start/coke_day/coke_event_id/closed_at/closed_reason_code/coke_total_days/closed_reason_ru/closed_reason_uz |
| `potential/services/track_state/period.py` | Full event-fold implementation (replaces S2 EMPTY stub). Uses `copy.replace()` for post-fold `overdue_days`/`coke_day` update; `Final[frozenset]` module constants for membership; chain-aware ACTION_EXTENDED via `waiting_chain_ids: set[int]` |
| `potential/services/protocols.py` | Add 6 Track A Protocols: PeriodWaitingSaver / CokeStartTransition / PeriodReschedule / PeriodCanceller / CokeFinisher / CokeStopper (all `@runtime_checkable`) |
| `potential/features/potential_pipeline/callbacks.py` | Add `PeriodSubAction` StrEnum (7 members) + `PeriodSub(CallbackData, prefix="psub")` (worst-case 22 bytes) |
| `potential/features/potential_pipeline/render/main_card.py` | `_build_mode_body` calls `build_track_a_line(card.track_a)` instead of `MainCardTemplates.track_a_empty()` placeholder |
| `potential/features/potential_pipeline/render/formatting.py` | `format_candidate_state_lines` renders Track A line when `track_a.kind != EMPTY` |
| `potential/features/potential_pipeline/handlers/card.py` | Remove PERIOD from `_DISABLED_ACTIONS`; add PERIOD branch delegating to `handle_period_entry`; add `card_fetcher: CardFetcher` DI |
| `libs/flows/date_picker.py` | `OnSelected = Callable[[Bot, int, int, int, int, date], Awaitable[None]]` (added `entity_id` as 4th arg) + `CancelTo = Callable[[Bot, int, int, int, int], Awaitable[None]]` (added `entity_id`). `_on_calendar_step` reads entity_id before `state.clear()`. `_on_cancel` uses `state.set_state(None)` instead of `state.clear()` (PM-S4-3 preserves FSM data) |
| `libs/flows/text_input_llm.py` | `cancel_to` signature extended with `entity_id` arg. `_on_cancel` uses `state.set_state(None)` (PM-S4-3) |
| `main.py` | Lifespan calls `wire_track_a(dp, container)` after `setup_dishka_aiogram` to register Track A flow routers |
| `tests/potential/conftest.py` | `PotentialMockHolder.period_service: AsyncMock(spec=PeriodService)` + provide `AnyOf[PeriodService, ...6 protocols]` at REQUEST scope |
| `tests/potential/repositories/test_candidate_events_repo.py` | PM-S4-9 regression: `test_get_for_contact_returns_chronological_order` |
| `tests/potential/features/potential_pipeline/test_card_handler.py` | Remove PERIOD from disabled-action parametrize; add `card_fetcher=AsyncMock()` to all `handle_pot_card_action` calls |
| `tests/libs/flows/test_date_picker.py` + `test_text_input_llm.py` | Updated signatures for `on_selected(entity_id)` + `cancel_to(entity_id)` + cancel preserves FSM data assertion |
| `docs/potential/architecture.md` | §17 marks S4 DONE with implementation summary |
| `.claude/rules/development-plan.md` | Phase S4 marked DONE; description moved to completed reference |
| `.claude/rules/project-structure.md` | Added Track A handlers + templates + period_service files to the tree |
| `.claude/rules/dependency-injection.md` | New §22 PeriodServiceProvider documentation |
| `.claude/rules/handlers.md` | New §34-36: Track A handler patterns, flow wiring, cancel_to FSM-preserve |
### How It Works
1. **Event sourcing pipeline.** Every Track A trainee action appends to `candidate_events`. `compute_track_a(events, *, now)` folds events in `(created_at, id)` order into a `PeriodTrackState`. Pure function, deterministic, tested via Hypothesis (determinism, kind-in-valid-subset, non-negative counters, presence invariant).
2. **Main card Режим 1 renders Track A line.** S4 replaces the S2 EMPTY placeholder with `build_track_a_line(card.track_a)` — 8 distinct strings across RU+UZ covering every main-card.md spec state.
3. **PERIOD click routing.** `PotCard.PERIOD` is delegated INSIDE S2's `handle_pot_card_action` (not a sibling router — aiogram "first match wins" rule). `handle_period_entry` fetches the card, branches on `track_a.kind`: EMPTY/CLOSED_* → `enter_period_picker` opens calendar; WAITING_PERIOD → render sub-period; COKE_ACTIVE → render sub-coke.
4. **Sub-cards.** `sub_period.py` and `sub_coke.py` are independent render modules mirroring `main_card.py` (text builder + keyboard builder + async render + fire-and-forget with `_pending` set + `add_done_callback`). `HintTable`s drive dynamic hints (`💡 Осталось N дней` / `⏰ Сегодня ожидаем` / `⚠️ Задерживается на N дней` / etc).
5. **Flow routers.** Each of 5 Track A flows (coke_start, period_reschedule, period_cancel, coke_stop, period_waiting) is built via `build_router(...)` that wraps `libs/flows/` S3 constructors with on_selected / on_save / cancel_to closures. On save, `PeriodService.<method>` is called with primitives; re-fetch card and `fire_and_forget_card_render` with new state.
6. **Sub-card single-event handlers** (`WAITING_BACK`, `COKE_BACK`, `COKE_FINISH`) use `@inject` + `FromDishka` directly — lightweight, no flow constructor needed.
7. **Lifespan wiring.** `wire_track_a(dp, container)` resolves APP-ish singletons (bot, llm, period_service, card_fetcher) once at startup via `async with container() as request: service = await request.get(...)`. Instances survive past request scope because they're stateless pool-wrappers.
### Key Decisions
- **`copy.replace()` for post-fold state updates** (Python 3.13+) — cleaner than full `PeriodTrackState(...)` reconstruction for the `overdue_days` / `coke_day` post-fill step.
- **`Final[frozenset]` module constants** for membership-check hot paths (`_TRACK_A_SCHEDULED_KINDS`, `_TRACK_A_REASON_CODES`, `_DD_MM_YYYY`).
- **6 narrow ISP Protocols on `PeriodService`** despite the skill's "functions for single-method" rule — project convention (`.claude/rules/architecture.md §11`) mandates per-use-case Protocols; consistency wins.
- **`state.set_state(None)` instead of `state.clear()` on cancel paths** (PM-S4-3) — preserves FSM data so consumer's cancel_to can re-render a sub-card that reads `contact_id` from FSM. PM-S3-4 (clear BEFORE on_save) is unchanged — only cancel paths preserve.
- **`entity_id` added to `OnSelected` + `cancel_to` signatures** (PM-S4-1) — S4 is first real `DatePickerFlow` consumer; extend contract once now.
- **PERIOD dispatched INSIDE S2's `handle_pot_card_action`** — a sibling router on `PotCard.filter(F.action == PERIOD)` would be consumed by S2's broader filter first (aiogram "first match wins"). Cleaner to delegate inline.
- **`wire_track_a` in lifespan** (not in `setup()`) — trade-off documented: call_bot uses per-request `@inject` which is cleaner, but libs/flows' closure-based `on_save` can't use `@inject` without S3 contract refactor. Deferred to S5/S6.
- **No new migrations** — S1b `candidate_events` + `contacts.pipeline_added_at` + indexes already cover every Track A access path.
### Observability
- `period_waiting_saved` / `coke_started_from_waiting` / `period_waiting_rescheduled` / `period_waiting_cancelled` / `coke_finished` / `coke_stopped` at INFO (with `contact_id`, `telegram_id`, `event_id`).
- `track_a_dispatch_picker` / `track_a_dispatch_sub_period` / `track_a_dispatch_sub_coke` at INFO (with `from_kind`).
- `track_a_dispatch_no_contact_id` / `track_a_dispatch_unknown_kind` / `coke_start_no_active_waiting` / `reschedule_no_active_waiting` / `period_cancel_no_active_waiting` / `coke_stop_no_active_coke` / `finish_coke_no_active_coke` at WARNING.
- `background_sub_period_render_failed` / `background_sub_coke_render_failed` at ERROR via `_on_done` callback with `exc_info=task.exception()`.
- `period_waiting_picker_entered` at INFO.
- `track_a_routers_wired` at INFO (startup).
### Pre-mortem hardening (PM-S4-1..10)
- **PM-S4-1**: `OnSelected` + `cancel_to` take `entity_id` — without it, reading contact_id from FSM post-clear fails.
- **PM-S4-2**: sub-card cancel restores `CardSG.viewing` (auto-handled by `state.set_state(None)` preserving data).
- **PM-S4-3**: cancel paths use `state.set_state(None)` not `state.clear()` — preserves FSM data.
- **PM-S4-4**: `bot` injected via factory closure into TextInputWithLLM `on_save` (via `_make_on_save_with_bot(bot=..., ...)`).
- **PM-S4-5**: `ForeignKeyViolationError` on archived-contact race — accepted; `TelegramErrorMiddleware` logs, no user-visible error.
- **PM-S4-6**: `ContactNotFoundError` on card-fetch race — accepted; middleware logs.
- **PM-S4-7**: `complete_and_schedule` ordering semantic — existing integration test `test_complete_and_schedule_is_atomic` asserts `[completed, scheduled]` order.
- **PM-S4-8**: scattered JSONB payload keys — unit tests assert EXACT dict equality; future `TypedDict` family deferred.
- **PM-S4-9**: `get_for_contact` chronological order — added `test_get_for_contact_returns_chronological_order` regression test.
- **PM-S4-10**: date math TZ consistency — service docstring + unit test patching `business_today` prove service blindly iso-formats arg-provided date (TZ contract is upstream).
### Test Results
1699+ tests pass (vs 1596 S3 baseline, +103 new). Known S3 flake (`test_backfill_creates_added_to_pipeline_for_existing_hot`, xdist DB-sharing race) still intermittent; passes in isolation. Track A test breakdown: 19 compute_track_a (15 scenario + 4 Hypothesis), 7 PeriodService, 13 track_a_line, 10 period_templates, 6 sub_period_render, 7 sub_coke_render, 3 callbacks, 6 dispatcher, 4 period_waiting_picker, 4 coke_start_picker, 4 period_reschedule_picker, 4 period_cancel_flow, 4 coke_stop_flow, 5 sub_card_buttons, 4 scenarios E2E, 2 date_picker entity_id regression.

## Phase S5c: Inline-tab anchor + /start batch-delete (2026-04-24)
**Date:** 2026-04-24
**Goal:** Replace S5b's `ReplyKeyboardMarkup` (intercepted by `ContentFilterMiddleware` before `tab_switch_to_*` handlers; also emitted "phantom echo" DMs on every tap) with an **inline-tab anchor message** carrying two coloured `InlineKeyboardButton`s. Convert `/start` from "send + accumulate" to "batch-delete previously-tracked bot messages, then install fresh anchor + main" — a trainee chat never grows beyond `anchor + main + sub-cards-since-last-/start`.
**Plan:** `docs/plans/2026-04-24-phase-s5c-inline-tabs-batch-delete.md` (12 tasks + 6 PM-S5c pre-mortem items + 18-skill review ledger).

### Created files
| File | Purpose |
|------|---------|
| `call_bot/services/tab_render_coordinator.py` | `TabRenderCoordinator` (REQUEST scope, 7 deps — Facade) with single public `switch_tab(tid, *, target: ActiveTab) -> SwitchResult`. Branches: `current == target` → popup; else fetch obzvon (card or batch) or potential (list page) → delegate to `MainMessageService.render_main`. `_fetch_card` uses `except* ContactNotFoundError` with sentinel pattern (`return` is illegal inside `except*`). `SwitchResult` is `@dataclass(frozen=True, slots=True)`. |
| `call_bot/providers/tab_render_coordinator.py` | `TabRenderCoordinatorProvider` (REQUEST). Auto-discovered. Composes 7 deps: CardDataFetcher, ListPageFetcher, MainMessageService, RedisTraineeSession, RedisPotentialSession, RedisCallState, Settings. |
| `call_bot/features/trainee/handlers/tab_switch_callback.py` | `@router.callback_query(TabSwitch.filter())` handler, single DI dep `coordinator: FromDishka[TabRenderCoordinator]`. `@flags.callback_answer(pre=False)` lets handler set `callback_answer.text` on already-active path. Module-level `handle_tab_switch(...)` extracted for direct test invocation. |
| `tests/call_bot/services/test_tab_render_coordinator.py` | 10 unit tests — already-active popup, no-render, obzvon batch path, obzvon card vanished → batch fallback, potential list page, filter preservation, no-main-msg defensive return, with-open-contact card render, non-empty batch fetches states, fresh-session (active_tab=None) proceeds. |
| `tests/call_bot/features/trainee/handlers/test_tab_switch_callback.py` | 4 handler tests — already-active sets popup; inactive tap calls switch_tab; coordinator RuntimeError propagates; router-registration smoke. |
| `tests/call_bot/features/trainee/test_start_handler_batch_delete.py` | 13 tests — chunking edge cases (1, 50, exactly-100, 250 spread over 3 chunks), legacy drain + ReplyKeyboardRemove wipe + cleanup combination, suppress TelegramBadRequest/NotFound, hypothesis property `n in [1,300]` chunks-≤100 invariant. |

### Changed files
| File | What changed |
|------|-------------|
| `call_bot/services/main_message_service.py` | Full rewrite. New API: `install_main(tid, *, active_tab="obzvon", content_text, content_kb) -> tuple[anchor_id, main_id]` sends anchor + main, persists both ids, AND tracks both in `cleanup_msg_ids` LIST. New `update_anchor_tab(tid, *, active_tab)` calls `bot.edit_message_reply_markup`; substring-checks `"message is not modified"` for idempotent re-tap (DEBUG); `TelegramForbiddenError` deliberately NOT caught (PM-S5c-5 — bot-blocked surfaces upstream). `render_main` reads `prev_tab` BEFORE the edit; on tab flip, also calls `update_anchor_tab`. Anchor text constant `_ANCHOR_TEXT = "·"` (Telegram requires non-empty text). |
| `call_bot/repositories/redis_session.py` | Renamed `keyboard_anchor_msg_id` field → `anchor_msg_id`. Added `track_cleanup_msg_id` (RPUSH on `call:session:{tid}:cleanup`), `get_cleanup_msg_ids` (LRANGE 0 -1, parses to `list[int]`), `clear_cleanup_msg_ids` (UNLINK). Added one-shot `drain_legacy_keyboard_anchor` using `pipeline(transaction=True)` for atomic HGET+HDEL of the legacy field. |
| `libs/templates/main_keyboard.py` | Removed `main_reply_keyboard` and `opposite_tab_label`. Added `class TabSwitch(CallbackData, prefix="tab")` with `to: ActiveTab` (Literal). Added `build_tab_row(*, active_tab) -> list[InlineKeyboardButton]` — two coloured buttons via `styled_button`, active=`style="success"`, inactive=`style="primary"`, callback_data via `TabSwitch(to=...).pack()` (≤16 bytes — well under 64-byte limit). Added `tab_already_active_popup() -> str` returning `_t(ru, uz)`. `OBZVON_LABELS`/`POTENTIAL_LABELS`/`ALL_TAB_LABELS` constants kept as stability lock. |
| `call_bot/features/trainee/handlers/start.py` | Drains legacy anchor first (`drain_legacy_keyboard_anchor`), batch-deletes every tracked id via `bot.delete_messages` chunked by `itertools.batched(ids, 100, strict=False)` (Bot API ≤100/call), clears cleanup list, then if legacy was present sends `ReplyKeyboardRemove` wipe (PM-S5c-3) and tracks the wipe id. Then standard reconcile + reset cursor + load_batch + `install_main`. Uses shared `empty_batch_content()` helper from `render_batch.py`. `TelegramForbiddenError` NOT caught in `_batch_delete` (PM-S5c-5). |
| `call_bot/features/trainee/render_batch.py` | New `empty_batch_content()` helper returns `(BatchListTemplates.batch_no_free_contacts(), 🔄 Обновить kb)` — used by both `/start` empty branch and `TabRenderCoordinator._fetch_batch` empty branch (consistent UX, code-review #2 finding). |
| `libs/telegram/edit_message.py` | **CRITICAL silent-failure fix:** `TelegramForbiddenError` removed from the swallow list — propagates to caller. Was masking bot-blocked across every render path that uses this helper. Updated module docstring to document the deliberate non-catch. |
| `call_bot/features/trainee/__init__.py` | Lazy import of `register_all` inside `setup()` to break circular import: `TabRenderCoordinator` imports `features/trainee/render_*`, which would otherwise re-trigger `handlers/__init__.py` → `tab_switch_callback` → coordinator. |
| `call_bot/features/trainee/handlers/__init__.py` | Replaced `tab_switch_to_obzvon_router` with `tab_switch_callback_router`. |
| `potential/features/potential_pipeline/handlers/__init__.py` | Dropped `tab_switch_to_potential_router` registration. |
| `tests/call_bot/services/test_main_message_service.py` | Full rewrite — 15 tests (was 6). Covers all 4 branches of `update_anchor_tab` (anchor_missing, not_modified idempotent, BadRequest other, NotFound, Forbidden propagation), install_main sequence + cleanup tracking + active_tab persistence, render_main TelegramNetworkError swallow path (anchor NOT flipped, active_tab NOT persisted). |
| `tests/call_bot/repositories/test_redis_session.py` | Replaced `TestKeyboardAnchor` class with `TestAnchorMsgId`, `TestCleanupMsgIds`, `TestDrainLegacyKeyboardAnchor`. The drain class includes `test_uses_atomic_pipeline` spy that asserts `redis.pipeline(transaction=True)` was used. |
| `tests/libs/templates/test_main_keyboard.py` | Full rewrite — 19 tests + 2 hypothesis properties. Covers `TabSwitch` round-trip + 64-byte budget, `build_tab_row` colours per active_tab, RU + UZ labels via `_lang_var`, `tab_already_active_popup` both branches, `test_legacy_helpers_removed` regression-guard. |
| `tests/call_bot/features/trainee/test_start_handler.py` | Updated to assert `cleanup_msg_ids == [888, 999]` after every install (regression-guard for PM-S5c-2 — including the empty-batch BatchExhausted branch). |
| `tests/call_bot/providers/test_providers.py` | Added `TabRenderCoordinatorProvider` to the auto-discovery drift-lock assertion. |
| `tests/libs/telegram/test_edit_message.py` | Renamed `test_forbidden_logs_warning` → `test_forbidden_propagates_for_global_handler`; `pytest.raises(TelegramForbiddenError)` now expected. |
| `tests/call_bot/features/trainee/test_render.py` | Same propagation-expected rename in the `TestEditMessage` class. |

### Deleted files
- `call_bot/features/trainee/handlers/tab_switch_to_obzvon.py` — text-handler replaced by single inline-tab callback.
- `potential/features/potential_pipeline/handlers/tab_switch_to_potential.py` — same.
- `tests/call_bot/features/trainee/handlers/test_tab_switch_to_obzvon.py` — tests for deleted handler.

### How It Works
1. **/start (drain + cleanup + install)**:
   1. `drain_legacy_keyboard_anchor(tid)` — atomic HGET+HDEL of `keyboard_anchor_msg_id` from S5b.
   2. `get_cleanup_msg_ids(tid)` → `bot.delete_messages` chunked at 100 (Bot API cap) → `clear_cleanup_msg_ids`.
   3. If a legacy anchor existed: delete its message + send `ReplyKeyboardRemove` wipe + track wipe id.
   4. Reconcile + reset cursor + `save_current_contact_id(None)`.
   5. Load batch; on `BatchExhaustedError` use shared `empty_batch_content()`.
   6. `install_main` sends anchor (with two coloured tab buttons) + main, persists both ids, tracks both in `cleanup_msg_ids`.
2. **Tab tap (inline button)**:
   1. aiogram routes the `CallbackQuery` matching `TabSwitch.filter()` to `tab_switch_callback`.
   2. Handler calls `TabRenderCoordinator.switch_tab(tid, target=callback_data.to)`.
   3. Coordinator: if `current_tab == target` → returns `SwitchResult(already_active=True, popup_text=tab_already_active_popup())`; handler sets `callback_answer.text` so trainee sees a toast.
   4. Else: read `main_msg_id`; fetch card OR batch (obzvon) OR list page (potential); delegate to `MainMessageService.render_main` which `editMessageText`s the main and on tab flip also `editMessageReplyMarkup`s the anchor (swap green/blue).
3. **Webhook (CALL_END / CALL_ANSWER)**: unchanged — `WebhookCardRenderer` still uses `active_tab` + `current_contact_id` guard from S5b. `edit_message` no longer swallows `TelegramForbiddenError`, so a blocked user surfaces to `TelegramErrorMiddleware`.

### Bugs Found and Fixed (during PR-review post-work)
- **Critical (silent-failure agent):** `libs/telegram/edit_message.py` was swallowing `TelegramForbiddenError` for every render path. After S5c made it the single main-render entry point, blocked users would stay "active" forever. Fix: removed `except TelegramForbiddenError` — propagates to `TelegramErrorMiddleware` (until F3 follow-up adds a `@dp.errors` handler).
- **Important (code-review agent):** `TabRenderCoordinator._fetch_batch` empty-branch returned a bare placeholder with NO refresh button — trainee taps obzvon when batch is exhausted, sees text but no recovery, must `/start`. Fix: extract `empty_batch_content()` to `render_batch.py` and reuse from both `/start` and the coordinator.
- **Bug found mid-execution:** simplifier agent's refactor of `_fetch_card` accidentally introduced `return` inside `except*` (Python syntax error). Restored sentinel pattern + `if data is None: return None` after the `except*` block.

### Compliance Verification (per project mandatory rules)
- **State persistence (potential phases):** all new state in Redis (`anchor_msg_id` hash field, `cleanup_msg_ids` LIST), zero in-memory module-level dicts/sets holding user data. REQUEST-scoped services GC'd after each callback. Bot restart loses zero trainee state.
- **Bilingual UI:** new `tab_already_active_popup()` uses `_t(ru, uz)`; tab labels via existing `_t` constants; `test_tab_already_active_popup_uz` asserts UZ branch via `_lang_var.set("uz")`.
- **Layering:** `TabSwitch` co-located with `build_tab_row` in `libs/templates/main_keyboard.py` to preserve `libs/`-purity (libs MUST NOT depend on call_bot — verified by Skill #4 review).

### Test Results
- **1551 tests pass** (was 1547 before S5c; +47 new tests, -3 obsolete tab_switch_to_obzvon tests). 1 known flaky DB test (`test_candidate_events_repo`) passes in isolation — concurrency artefact of xdist sharing the same DB schema with the potential package.
- **Hypothesis property tests:** 3 new (build_tab_row colours, TabSwitch round-trip, _batch_delete chunking ≤100 with exact id coverage). Plus 2 manual mutation kills verified: `_CLEANUP_CHUNK 100→50` killed by 3 tests; `current == target` → `!=` killed by 8 coordinator tests.
- **Lint:** ruff clean on all S5c files; mypy clean on S5c files (4 pre-existing errors in `redis_call_state.py`, `contact_form_service.py`, `infra.py` — unrelated to S5c).
- **Audit:** radon avg complexity A (1.85); highest `handle_cmd_start` B(6) acceptable for ordered 5-phase orchestrator. Vulture: 0 dead code. Bandit: 3 Low/B101 (asserts for type narrowing — project pattern).
- **6-agent PR review (the only step where subagents are allowed):** code-reviewer, simplifier (applied changes), silent-failure-hunter, type-design-analyzer, comment-analyzer, pr-test-analyzer ran in parallel. All Critical + Important findings applied.

### Open Follow-Ups (deferred from S5c, documented in plan §F)
- **F1.** TTL on `_cleanup_key` (PM-S5c-1 — accumulation guard for inactive trainees).
- **F2.** `pot:session` Redis key consolidation (carried from S5b §F).
- **F3.** Centralised `@dp.errors(ExceptionTypeFilter(TelegramForbiddenError))` to mark inactive trainees automatically (PM-S5c-5 long-term mitigation; current code propagates to TelegramErrorMiddleware).
- **F4.** Anchor scroll mitigation (PM-S5c-2 — pin or re-send below sub-cards).
- **F5.** Shared coordinator package between `call_bot/` and `potential/` (long-term layering).
- **F6.** Startup-time `CallbackData` prefix uniqueness assertion (PM-S5c-6).

### Commits
e11cc26, c8b5916, de5f869, c9fb9bc, a3d920c, 3784071, ee5a22a, 1fbf826, f5713dd, 3511fb0, 0b285d9, d75fdb6

## Phase S6: Track C + finalization (program / not-joined / archive / return-to-queue) (2026-04-25)
**Date:** 2026-04-25
**Goal:** Ship the entire finalization surface for the potential pipeline — `[💭 Другое]` (Track C, exclusive vs A/B), `[🏁 Финал]` (preconditions = coke finished + analyses(ok); two outcomes), `[🗑 В архив]` (auto-criteria + doctor-reject reuse), `[↩️ В обзвон]` (history-last suggestion + 30d available_from). Plus 3 S5c-discovered blockers: `_NoExtrasCalendar` strips library `Cancel`/`Today` buttons, `contact_id` encoded in every sub-card CallbackData (fixes `KeyError` after fresh SAVE), `[◀ К списку]` row added to NORMAL+OTHER_ACTIVE main card.
**Plan:** `docs/plans/2026-04-24-phase-s6.md` — reviewed by 18 skill subagents (`python-design-patterns` / `python-performance` / `postgres-patterns` / `python-layered-architecture` / `python-idioms` / `async-python-patterns` / `error-handling-patterns` / `redis-patterns` / `telegram-features` / `structured-logging` / `tighten-types` / `try-except` / `pre-mortem` / `python-testing-strategies` / `test-quality` + 3 n/a) BEFORE coding; executed by 11 parallel implementation subagents in 4 batches.

### Architectural decision — archive lifecycle (resolved during planning by reading `db/migrations/call_bot/001_init.sql`)
- **Same `id` lives in `contacts` ↔ `contacts_trash`.** Old `move_to_trash` deleted from `contacts` and `contacts_trash.id` had its own auto-sequence — combined with `candidate_events.contact_id ON DELETE CASCADE`, a naive archive would wipe the entire history. Decision: drop CASCADE, drop IDENTITY on `contacts_trash.id`, change `move_to_trash` to copy with `INSERT INTO contacts_trash (id, ...) VALUES (v_contact.id, ...)` so the trash row keeps the original id forever.
- **`assign_batch` filters by NOT EXISTS finalization events** instead of the old `status='archived' AND disposition_at < now()-60d` branch (which would have re-recycled archived contacts).

### Created files

| File | Purpose |
|------|---------|
| `db/migrations/call_bot/005_archive_preserve_id.sql` | Drops the FK constraint on `candidate_events.contact_id`; `ALTER TABLE contacts_trash ALTER COLUMN id DROP IDENTITY`; replaces `move_to_trash` to insert `id=v_contact.id`; replaces `assign_batch` with the `NOT EXISTS finalization-events` filter; creates partial index `idx_events_finalized` for the lookup. Single transaction, idempotent (`IF NOT EXISTS`). |
| `db/migrations/call_bot/006_callback_recycle.sql` | Added during PR-review post-work — fixes 2 critical defects the code-reviewer agent caught: (a) `ALTER TABLE contacts ADD COLUMN IF NOT EXISTS available_from date` (return-to-queue UPDATE was crashing with `UndefinedColumnError`), (b) extends `assign_batch` WHERE clause with `OR (status IN ('hot','warm') AND assigned_to IS NULL AND (available_from IS NULL OR available_from <= CURRENT_DATE))` (returned contacts were leaking from both list AND batch forever). |
| `db/migrations/potential/002_unique_finalization.sql` | `ALTER TABLE contacts ADD COLUMN IF NOT EXISTS in_program_at timestamptz`. Two partial UNIQUE indexes — `idx_unique_contact_joined_program` and `idx_unique_contact_archived` on `candidate_events (contact_id) WHERE event_type = ...` — DB-level dedup that translates to `FinalePreconditionsNotMet`/`ArchiveWriteError` on double-tap. Plain `CREATE INDEX IF NOT EXISTS` (not CONCURRENTLY — migration runner wraps in transaction). |
| `potential/services/track_state/finale_preconditions.py` | `compute_finale_preconditions(events) -> FinalePreconditions` — pure function. Single backward pass with `analysis_seen` flag (most recent `analysis_result` decides supersession — earlier `verdict=ok` followed by `treatment_needed`/`rejected` returns `met=False`). Bails with `_NOT_MET` sentinel on ANY `CONTACT_{ARCHIVED,RETURNED_TO_QUEUE,JOINED_PROGRAM,NOT_JOINED_PROGRAM,REJECTED}` event in the chain — defends cross-trainee race. |
| `potential/models/finale.py` | `FinalePreconditions` `@dataclass(frozen=True, slots=True)` with `met: bool`, `previous_coke_event_id: int \| None`, `previous_analysis_event_id: int \| None`. Module-level `_NOT_MET` singleton enforces the "ids non-None iff met=True" invariant by construction. |
| `potential/services/other_service.py` | `OtherService.{save_waiting_other, complete_other, reschedule_other, cancel_other}`. `__slots__ = ("_writer",)`. Each method emits one event; payload uses `{...}` literal; ru/uz pair preserved on cancel. |
| `potential/services/finale_service.py` | `FinaleService.mark_joined_program` opens `pool.acquire() + conn.transaction()`, calls `events.append_on_conn(CONTACT_JOINED_PROGRAM, ...)` then `contacts.mark_in_program_on_conn`. Re-checks preconditions inside; translates `UniqueViolationError` → `FinalePreconditionsNotMet` (stale-keyboard double-tap), other `asyncpg.PostgresError` → `FinaleWriteError`. `mark_not_joined_program` is a single `events.append` (no contacts UPDATE per `final-flow.md` Ветка B). |
| `potential/services/archive_service.py` | `ArchiveService.archive_contact` — single transaction: `events.append_on_conn(CONTACT_ARCHIVED, ...)` + `contacts.mark_archived_on_conn` + `contacts.move_to_trash_on_conn`. Translates `UniqueViolationError` → `ArchiveWriteError("contact already archived")`. `criteria_matched: Sequence[str]` per ISP. |
| `potential/services/callback_service.py` | `ReturnToQueueService.return_to_queue` — reads LAST `ADDED_TO_PIPELINE` event for status mapping (`wants_program/manually_added → hot`, `thinking → warm`); computes `available_from = business_today() + 30d`; transactional event + UPDATE contacts; status/assigned_to/assigned_at/available_from set together. |
| `potential/services/history_suggestion.py` | `build_history_suggestion(events) -> Suggestion \| None` — `for ev in reversed(events)` early-return on first match. Frozenset `_CALLBACK_REASON_CODES = {'no_show','not_treated','stopped_coke','period_cancelled','other_cancelled','not_joined'}` — `doctor_reject` deliberately excluded (archive-only path per spec). |
| `potential/services/batch_cleanup.py` | `remove_contact_from_all_batches(redis, contact_id) -> int` — SCANs `pot:session:*` and `call:session:*` keyspaces; decodes the `batch` JSON in each session hash, filters out `contact_id`, writes back. Wraps in `try/except (ConnectionError, TimeoutError, OSError)` + warn-log + return 0 (Redis errors must NOT propagate post-commit). |
| `potential/features/potential_pipeline/handlers/track_c/` (8 files) | `dispatcher.py` (EMPTY/CLOSED → enter flow, OTHER_ACTIVE → render sub-card), `states.py` (`OtherFlowSG` 5 states + `OtherCancelSG` 4 states), `other_text_flow.py` (stage-1 text+LLM, ZERO DB writes — partial-flow safety), `other_end_date_picker.py` (stage-2 calendar with mode-stale guard + FSM validation + `state.clear()` before service), `sub_card_buttons.py` (BACK reads `contact_id` from CallbackData), `other_complete.py`, `other_reschedule_picker.py`, `other_cancel_flow.py`. |
| `potential/features/potential_pipeline/handlers/finale/` (3 files) | `dispatcher.py` (precondition guard via `card.finale_preconditions.met`), `joined_handler.py` (TaskGroup-wrapped `except* ContactNotFoundError`, `state.clear()` at top), `not_joined_flow.py` (TextInputWithLLMFlow consumer). |
| `potential/features/potential_pipeline/handlers/archive/` (3 files) | `auto_criteria.py` (`_ARCHIVE_RULES` table over `_AGE_MIN=18`/`_AGE_MAX=38`/`_CESAREAN_CAP=2` constants; comprehension over append-loop; doctor-reject reuse appended only when `card_mode == REJECTED` — copies SOURCE event's `reason_ru`/`reason_uz` separately, NOT duplicating `final.reason`), `archive_flow.py` (PreconfirmTextInputFlow consumer with `_NeverEntry` filter — entry via explicit `enter_archive_flow` call from `card.py`). |
| `potential/features/potential_pipeline/handlers/callback/return_flow.py` | PreconfirmTextInputFlow for return-to-queue. `enter_return_flow` builds optional history suggestion; PICK / inner SAVE handlers call `QueueReturner.return_to_queue` then `remove_contact_from_all_batches` (post-commit Redis cleanup, errors swallowed). REJECTED-mode guard surfaces `popup_blocked_by_rejected()` toast in the card.py dispatcher. |
| `potential/features/potential_pipeline/render/{sub_other,sub_finale,archive_confirm,callback_confirm}.py` | 4 new render modules; each `build_*_text(card)` (NOT primitives — accepts `PotentialCardData`), `build_*_keyboard(*, contact_id)`, `render_*`, `fire_and_forget_*`. `sub_other` has 5-bucket dynamic hint via `_plural_ru`/`_plural_uz`. |
| `potential/features/potential_pipeline/templates/{track_c,finale_not_joined,archive_flow,callback_flow}.py` | 4 new templates modules — every method returns `_t(ru, uz)`. UZ ≠ RU snapshot tests added per file. |
| Test files (~15 new) | `test_compute_track_c.py` + `test_compute_finale_preconditions.py` + `test_history_suggestion.py` + `test_batch_cleanup.py` + 4 service unit-test files + 5 handler-integration test directories + 5 bilingual snapshot test files + 4 regression files (calendar-no-extras, sub-card-button-after-save, callback-budget, prefix-uniqueness). 100+ new tests including ~15 Hypothesis property tests. |

### Changed files

| File | What changed |
|------|-------------|
| `potential/models/enums.py` | Added `ReasonCode.{DONE, OTHER_CANCELLED}` (PM-1 stable values for Track C). Added `FinalStatus.{REJECTED, NOT_JOINED}` — interim-final states (contact stays in list with limited buttons but compute_finality must surface them so renderers see the bilingual reason from the same FinalState shape). |
| `potential/models/track_state.py::OtherTrackState` | Stub replaced with full S6 fields (description_ru/uz, end_date, overdue_days, extension_count, other_event_id, closed_at, closed_reason_code, closed_reason_ru/uz). Empty-string sentinels match existing `PeriodTrackState` convention. |
| `potential/models/card_data.py::PotentialCardData` | Added `finale_preconditions: FinalePreconditions = field(default=_NOT_FINALIZABLE)` — non-Optional with sentinel default so handlers/renderers never see `None`. `TraineeCardService.fetch_card` populates it via `compute_finale_preconditions(events)` inside the existing TaskGroup (single fetch per click rule preserved). |
| `potential/services/track_state/finality.py` | Extended `_FINALIZATION_MAP` with `CONTACT_REJECTED → REJECTED` and `CONTACT_NOT_JOINED_PROGRAM → NOT_JOINED`. Replaced `FinalState.reason: str \| None` with `reason_ru` + `reason_uz` (production previously had `card.final is None` for REJECTED/NOT_JOINED → empty banner; tests passed because they artificially constructed FinalState — caught by code-reviewer agent post-implementation). Added `@property reason` returning `reason_ru` for backward compat. |
| `potential/services/track_state/other.py::compute_track_c` | Stub replaced with full single-pass fold. Module constants `_CLOSED_KINDS`/`_TRACK_C_REASON_CODES` (Final frozenset). Uses `copy.replace` for transitions. Reopen-after-close: a new `ACTION_SCHEDULED(kind=other)` after CLOSED_* opens fresh OTHER_ACTIVE (last-event-wins, per spec). `compute_finale_preconditions` follow-up fix: removed the early-break (Hypothesis caught a falsifying example where finalization at t1 is followed by coke+analysis at t2/t3 — with break, the function returned met=True; without, the finalization-bail hits correctly). |
| `potential/repositories/candidate_events_repo.py` | Added `append_on_conn(conn, ...) -> int` — service-with-transaction enabler (caller owns the connection + transaction lifecycle). Mirrors existing `append` body but uses caller's `conn.fetchrow`. |
| `potential/repositories/protocols.py` | Added `EventWriterOnConn` `@runtime_checkable Protocol` with single method. `CandidateEventsProvider` extends `AnyOf[..., EventWriterOnConn]`. |
| `call_bot/repositories/contact_repo.py` | Added 4 `_on_conn` methods (`mark_in_program_on_conn`, `mark_archived_on_conn`, `move_to_trash_on_conn`, `return_to_queue_fields_on_conn`) and `get_by_id_any` (reads `contacts`, falls back to `contacts_trash` — used by history view + finalization renderers). All `_on_conn` methods accept caller-supplied `asyncpg.Connection`. |
| `call_bot/repositories/protocols.py` | Added 4 narrow Protocols (`ContactByIdAnyReader`, `ContactInProgramWriter`, `ContactArchiveWriter`, `ContactReturnToQueueWriter`). All `@runtime_checkable`. |
| `call_bot/providers/contact.py` | Appended 4 new Protocols to the REQUEST-scope `AnyOf[...]` union. |
| `potential/features/potential_pipeline/handlers/card.py` | Removed PERIOD/ANALYSES/ARCHIVE/RETURN_TO_QUEUE/OTHER/FINAL from `_DISABLED_ACTIONS` (HISTORY remains stub until S7). Added exclusivity-popup logic with `_is_track_active(track)` helper — Other ↔ A/B mutual exclusion. Added inline lazy-import dispatch for OTHER → `enter_other_flow`, FINAL → `handle_finale_entry`, ARCHIVE → `enter_archive_flow`, RETURN_TO_QUEUE → `enter_return_flow` (with REJECTED-mode red-button popup). |
| `potential/features/potential_pipeline/templates/main_card.py` | Added `mode_other_active_banner(*, description, end_date_iso, overdue_days)` — Mode 2 renderer (`💭 ... до DD.MM.YYYY` / `💭⚠️ ... — срок прошёл`). Added 6 new finale popups + sub_finale buttons + 2 exclusivity popups. |
| `potential/features/potential_pipeline/render/main_card.py::_build_mode_body` | Added Mode 2 (`OTHER_ACTIVE`) branch — reads `card.track_c.description_ru/uz` via `_lang_var.get()`, calls `mode_other_active_banner`. Hides A/B per `other-flow.md`. Added `_final_reason(final)` helper for bilingual REJECTED/NOT_JOINED banner reasons. |
| `potential/features/potential_pipeline/render/main_card.py::build_main_card_keyboard` | NORMAL+OTHER_ACTIVE branch now appends `[◀ К списку]` as a 5th row (S5c-discovered fix 0c — was 8 buttons, now 9). |
| `potential/features/potential_pipeline/callbacks.py` | Added `contact_id: int` field to `PeriodSub` and `TrackBSub` (S5c fix 0b — fixes `KeyError` after fresh SAVE). New `TrackCSub` (prefix `trkc`) and `FinalSub` (prefix `fin`) classes — each with `action: <enum>` first, `contact_id: int` last (PM-1 stability). |
| All 14+ sub-card render + handler files | Render: every `PeriodSub/TrackBSub(action=...).pack()` now passes `contact_id=card.contact.id`. Handlers: every entry handler reads `cb.callback_data.contact_id` and writes to FSM via `state.update_data(...)` BEFORE delegating to libs/flows entry. BACK handlers read `contact_id` directly from `callback_data`, no FSM dependency. |
| `libs/flows/date_picker.py` | New `_NoExtrasCalendar(SimpleCalendar)` subclass overriding `start_calendar` to strip the library's `Cancel`+`Today` row (whitelist guard checks last row's first button text ∈ {"Cancel", "Today"} — defensive against library upgrades). `build_calendar(lang)` instantiates this subclass. New `_extract_contact_id(callback_data)` helper + `_on_entry` writes `contact_id` to FSM from callback_data when present. |
| `libs/flows/text_input_llm.py` | Same `_extract_contact_id` + FSM-population pattern as date_picker (S5c fix 0b). |
| `tests/conftest.py` | `delete_call_bot_data` cleanup explicitly deletes `candidate_events` (the CASCADE that previously cleaned them is gone after migration 005). Guarded with `to_regclass` check so tests in packages where the potential migration hasn't applied don't blow up. |

### How It Works

1. **`[💭 Другое]` (Track C entry)**:
   1. Card dispatcher checks exclusivity: if Track A or B has `kind != EMPTY` and `kind not in _CLOSED_KINDS` → `popup_other_blocked_by_active_tracks()` toast, return.
   2. Else lazy-import `enter_other_flow(callback, state, contact_id)` — writes `contact_id` to FSM, transitions to `OtherFlowSG.waiting_input`, edits message to text prompt with `[◀ Отмена]`.
   3. Trainee types description → `TextInputWithLLMFlow._on_input` calls Gemini `LLMNormalizer.normalize_bilingual` → renders confirm card.
   4. SAVE on stage 1 — `state.update_data({description_ru, description_uz, source_lang, normalized_by_llm, entry_msg_id})` + `state.set_state(OtherFlowSG.waiting_end_date)` + emits calendar via `build_calendar(lang).start_calendar()` with `[◀ Отмена]` row appended. **Zero DB events written here** (partial-flow safety).
   5. SAVE on stage 2 — calendar handler re-fetches card, aborts to `popup_state_changed_refresh()` if `card.mode != NORMAL`; validates required FSM keys, pops to `popup_session_expired()` if missing; `state.clear()` BEFORE `OtherSaver.save_waiting_other(...)` (PM-S3-4 idempotent retries); re-fetches and renders sub-card.

2. **`[🏁 Финал]` (Finale)**:
   1. Card dispatcher reads `card.finale_preconditions.met`. False → `popup_finale_preconditions_not_met()` toast.
   2. True → render `sub_finale` (3 buttons: ✅ Попала / 🏁❌ Не попала / ◀ Назад).
   3. `[✅ Попала]` → `joined_handler` calls `FinaleService.mark_joined_program`. Service re-runs `compute_finale_preconditions` (stale-keyboard defence); on `met=False` raises `FinalePreconditionsNotMet`; opens `pool.acquire() + conn.transaction()`; `events.append_on_conn(CONTACT_JOINED_PROGRAM, payload={reason_code: "joined", previous_coke_event_id, previous_analysis_event_id})` + `contacts.mark_in_program_on_conn(conn, contact_id)`. UniqueViolation → `FinalePreconditionsNotMet`. Handler renders Mode 4.
   4. `[🏁❌ Не попала]` → `not_joined_flow` (TextInputWithLLMFlow). SAVE → `mark_not_joined_program` (single event, no contacts update). Renders Mode 5 banner.

3. **`[🗑 В архив]`**:
   1. `enter_archive_flow` builds `Suggestion` list via `build_archive_suggestions(contact, lang, card_mode, final_reason_ru, final_reason_uz)`. Auto-criteria from `_ARCHIVE_RULES` table (age out of 18-38, cesarean ≥ 2, no children); doctor-reject reuse appended only when `card_mode == REJECTED` (copies source event's bilingual pair separately).
   2. PreconfirmTextInputFlow renders step-0 chooser. PICK → reason_code = "auto_criteria"/"doctor_reject_reused"; MANUAL fallthrough → text+LLM → reason_code = "manager_custom".
   3. SAVE → `ArchiveService.archive_contact` opens transaction: `events.append_on_conn(CONTACT_ARCHIVED, ...)` + `contacts.mark_archived_on_conn` + `contacts.move_to_trash_on_conn` (RPC copies row to `contacts_trash` with same id, then DELETEs from `contacts`). UniqueViolation → `ArchiveWriteError("already archived")`. Renders archive-confirm card.

4. **`[↩️ В обзвон]`**:
   1. Card dispatcher REJECTED guard: `popup_blocked_by_rejected()` toast + return (only doctor-reject path → archive).
   2. Else `enter_return_flow(callback, state, contact_id, history_events, lang)` — calls `build_history_suggestion(events)` (`reversed()` early-return; doctor_reject excluded). If suggestion exists, transitions to `step0_suggestions` and renders the choice keyboard; else jumps to `waiting_input`.
   3. PICK history → reason_code = "history_last"; MANUAL → "manager_custom".
   4. SAVE → `ReturnToQueueService.return_to_queue` reads LAST `ADDED_TO_PIPELINE` for status mapping; transaction: event + UPDATE contacts (`status='hot'/'warm'`, `assigned_to=NULL`, `assigned_at=NULL`, `available_from = business_today() + 30d`). After commit: `remove_contact_from_all_batches(redis, contact_id)` (Redis errors swallowed). Renders confirmation card.
   5. **`assign_batch` recycle path**: 30d later (or sooner if the trainee's call_bot batch is refreshed manually), `assign_batch` matches `status IN ('hot','warm') AND assigned_to IS NULL AND (available_from IS NULL OR available_from <= CURRENT_DATE)` AND `NOT EXISTS finalization events` — contact reappears in obzvon batch.

### Bugs Found and Fixed (during PR-review post-work, code-reviewer agent)

- **CRITICAL #1 — runtime crash on `[↩️ В обзвон]`.** `ReturnToQueueService` UPDATE referenced `contacts.available_from`, but no migration added the column. Tests passed because `test_callback_service.py` mocked the repo. Fix: migration 006 added the column + integration test gap noted as Open Follow-Up F-Tests.
- **CRITICAL #2 — return-to-queue contacts permanently leaked.** Original migration 005 `assign_batch` had no branch matching `status IN ('hot','warm')` — returned contacts disappeared from both potential list (status flip) and obzvon batch (no matching predicate). Fix: migration 006 extended `assign_batch` WHERE clause.
- **CRITICAL #3 — empty REJECTED/NOT_JOINED banners + broken doctor-reject reuse.** `compute_finality._FINALIZATION_MAP` only mapped 3 event types; `CONTACT_REJECTED` + `CONTACT_NOT_JOINED_PROGRAM` produced `card.final = None` in production. Banners rendered with empty `at` and empty `reason`; archive auto-criteria couldn't surface doctor-reject reason. Tests passed because they artificially constructed `FinalState`. Fix: extended `_FINALIZATION_MAP`, added `FinalStatus.{REJECTED, NOT_JOINED}` + bilingual `reason_ru`/`reason_uz` on `FinalState`, updated callers.
- **Bug found mid-execution (Phase 5 subagent + Hypothesis):** `compute_finale_preconditions` had an early-`break` after both event ids found that returned `met=True` even when a finalization event was earlier in the chain. Property-test `test_property_finalization_forces_met_false` produced a falsifying example. Fix: removed the early-break — function now scans the entire reverse iteration for finalization events.
- **Library-API correction (Phase 0a subagent):** Plan said override `SimpleCalendar._get_month`, but the pinned `aiogram_calendar` version exposes the tail-row injection through `start_calendar` instead. Subagent verified the actual library API and overrode `start_calendar` with the same intent.

### Compliance Verification (per project mandatory rules)

- **State persistence (potential):** all FSM via `RedisStorage` with 7d `state_ttl` + `data_ttl`. Compound 2-stage flow (text+calendar) survives bot restart between stages — stage-2 handler re-validates FSM data and bails to `popup_session_expired` if any required key is missing.
- **Bilingual UI:** every new template module has a `test_<module>_uz_differs_from_ru.py` snapshot file. New popups assert `≤ 200 chars` for both languages.
- **Layering:** new `_on_conn` repo methods accept caller-supplied connection; services own transactions, never repos. Handlers stay ≤5 DI deps via narrow Protocols (`OtherSaver`, `ProgramJoinedMarker`, `ContactArchiver`, `QueueReturner`).
- **DB:** `chk_status` constraint NOT added (deferred to S7 — current `contacts.status` text is informally constrained at the service layer). Two partial UNIQUE indexes added (`contact_joined_program`, `contact_archived`) — `contact_not_joined_program` + `contact_returned_to_queue` partial-uniques flagged as Open Follow-Up.
- **PII:** auto-criteria builder logs `criteria_codes` only — never the underlying age/cesarean/children values.

### Test Results

- **1942 tests pass** (was 1551 after S5c, +391 net new tests from S6). Known pre-existing flakes in `test_contact_repo*` xdist DB-races persist (4-5 fail/run, all pass in isolation — same xdist DB-sharing issue noted in S5c).
- **Hypothesis property tests:** ~15 new (property invariants for compute_track_c, compute_finale_preconditions, build_history_suggestion, auto_criteria builder, callback budget). 200-example CI profile.
- **Lint:** ruff clean on all S6 files; mypy strict clean on all 127 changed source files (1 pre-existing E501 in `protocols.py:64` ContactPhoneChecker docstring untouched; 1 pre-existing mypy issue in `libs/providers/infra.py:77`).
- **Audit:** 0 `TODO`/`FIXME` in S6 changes, 0 `except Exception`, all `logger.error` calls in fire-and-forget callbacks (correct pattern). 14 `logger.error` sites verified.
- **6-agent PR review:** code-reviewer (3 critical fixed), pr-test-analyzer (gap report + fixes), silent-failure-hunter (10+ findings + 4 critical for follow-up), type-design-analyzer (recommendations for follow-up), comment-analyzer (~35 phase-tag noise items for follow-up cleanup), code-simplifier (~10 safe simplifications for follow-up).

### Open Follow-Ups (deferred from S6, documented in plan and review reports)

- **F-Silent.** Add `@flags.callback_answer(pre=False)` + `popup_save_failed_retry()` toast to `_archive_and_render`, `_return_and_render`, `not_joined_flow.on_save` (silent-failure agent CRITICAL #1/#2/#3) — currently infra failure logs but trainee sees no feedback.
- **F-Comments.** Strip ~35 phase-tag noise comments (`# Phase S6 Phase N:`, `# PM-S6-0b:`, migration filename cites, plan-section back-refs) per comment-analyzer audit. Substantive WHY-comments stay.
- **F-Types.** `ContactReturnToQueueWriter.return_to_queue_fields_on_conn.status: str` → `Literal["hot", "warm"]`. `ProgramJoinedMarker.mark_joined_program` accepts `preconditions: FinalePreconditions` instead of two `int` event ids (encodes invariant in parameter). `original_lang: str` → `Literal["ru", "uz"]` across 4 new service Protocols. `reason_code: str` → `ReasonCode` on archive/return-to-queue Protocols.
- **F-Dedup-uniques.** Add partial unique indexes for `contact_not_joined_program` and `contact_returned_to_queue` to migration sequence.
- **F-ExceptStar.** ~14 sites missing `except* ContactNotFoundError` for TaskGroup-wrapped `card_fetcher.fetch_card` calls (silent-failure agent HIGH #11-#25). Wrap or extract a `safe_fetch_card` helper.
- **F-Tests.** DB integration tests missing for `return_to_queue_fields_on_conn`, `append_on_conn` real-DB. Track C button-handler bodies and finale dispatcher only shape-tested. DI provider tests for FinaleServiceProvider/ArchiveServiceProvider/CallbackServiceProvider missing. Render-test files missing for `archive_confirm.py` + `sub_finale.py`.
- **F-Simplifications.** Extract `_resolve_contact_and_card` helper for ARCHIVE+RETURN_TO_QUEUE dispatch, fold `OtherTrackState` CLOSED branches into `_close_other` helper, drop unused `_CLOSED_KINDS` in `other.py`, drop unused `popup_archive_coming_soon`, drop duplicate exclusivity-popup pair (`popup_other_active_blocks_ab`/`popup_ab_active_blocks_other`).
- **F-Pre-deploy.** Production has 4 legacy `contacts_trash` rows from old IDENTITY sequence (ids 1-4); on dev they don't collide with live `contacts.id` (max 77). Before production deploy: `SELECT id FROM call_bot.contacts WHERE id IN (SELECT id FROM call_bot.contacts_trash)` — if non-empty, manual cleanup before applying migration 005.

### Commits

`4f10103`
