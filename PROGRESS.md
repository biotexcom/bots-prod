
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

## Phase S3: LLM Infrastructure + 3 FSM Flow Constructors (2026-04-21)
**Date:** 2026-04-21
**Goal:** Ship reusable FSM flow-constructors (`TextInputWithLLMFlow`, `DatePickerFlow`, `PreconfirmTextInputFlow`) and the `LLMNormalizer` Gemini Flash-Lite client. No user-visible UI changes — S4–S6 consume these. Flow state persisted in `RedisStorage` so a bot restart mid-flow continues from the exact same step.
**Plan:** `docs/plans/2026-04-21-phase-s3-llm-and-flow-constructors.md` (12 tasks + pre-mortem hardening + async-safety audit)
### Created files
| File | Purpose |
|------|---------|
| `potential/models/llm.py` | `NormalizedPair` (Pydantic schema for Gemini structured output) + `NormalizedResult` (frozen slots dc with `llm_failed` flag) |
| `potential/services/llm_normalizer.py` | `GeminiLLMNormalizer` — `gemini-2.5-flash-lite`, `stamina.retry_context` (3×, exponential backoff), `asyncio.Semaphore(5)` concurrency bound, graceful degradation on failure returns `llm_failed=True` |
| `potential/providers/llm_normalizer.py` | `LLMNormalizerProvider` (APP scope) — `AnyOf[LLMNormalizer, GeminiLLMNormalizer]` |
| `libs/flows/__init__.py` | Package re-exports + `__all__` |
| `libs/flows/text_input_llm.py` | `FlowStepAction`, `FlowStepCb`, `SaveContext`, `TextInputLLMConfig`, `create_text_input_llm_router` (4-state FSM) |
| `libs/flows/date_picker.py` | `DatePickerConfig`, `create_date_picker_router` (wraps `aiogram_calendar.SimpleCalendar`, graceful locale fallback) |
| `libs/flows/preconfirm.py` | `Suggestion`, `_SuggestionDict`, `SugCb`, `PreconfirmConfig`, `create_preconfirm_router` (step-0 suggestions + nested TextInputWithLLMFlow) |
| `tests/libs/flows/__init__.py` + `conftest.py` | `FlowStates` group, `llm` AsyncMock (spec=GeminiLLMNormalizer), `make_redis_storage` factory for restart-resilience |
| `tests/libs/flows/test_text_input_llm.py` | 12 tests — full-cycle save (ru+uz), llm_failed render, manual-save branch, cancel from 3 states, config validation, empty-text, exception propagation, restart-resilience, hypothesis property |
| `tests/libs/flows/test_date_picker.py` | 5 tests — entry renders calendar, cancel, date select (monkeypatch), month nav, config validation |
| `tests/libs/flows/test_preconfirm.py` | 6 tests — step0 render, pick fast-save, manual transition, cancel, stale-pick swallow, config validation |
| `tests/potential/models/test_llm.py` | 7 model tests (NormalizedPair + NormalizedResult invariants) |
| `tests/potential/services/test_llm_normalizer.py` | 15 tests — success, graceful degradation (retry exhausted / timeout / APIError), edge cases (empty/whitespace), cancellation propagation, bounded concurrency, observability logging, Protocol/concrete parity, hypothesis (source_lang preserved + llm_failed equalizes ru==uz) |
| `tests/potential/providers/test_llm_normalizer_provider.py` | Provider APP-scope singleton + empty-key ValueError guard |
### Modified files
| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `aiogram-calendar>=0.6.0,<0.8.0` (PM-S3-5 pinned to guard against breaking API changes) |
| `potential/services/protocols.py` | Added `LLMNormalizer` Protocol (runtime_checkable, architecture §14.4 swap-provider plan) |
| `tests/potential/conftest.py` | `PotentialMockHolder.llm_normalizer` + `PotentialTestProvider.llm_normalizer` (AnyOf) |
| `tests/potential/providers/test_providers.py` | `_StubInfra.settings` for LLMNormalizerProvider resolution |
| `docs/potential/architecture.md` | §17 Phase S3 marked DONE |
| `.claude/rules/project-structure.md` | Added libs/flows/ + potential/models/llm.py + potential/services/llm_normalizer.py + potential/providers/llm_normalizer.py |
| `.claude/rules/dependency-injection.md` | Added §21 LLMNormalizerProvider |
| `.claude/rules/development-plan.md` | Phase S3 moved out of pending |
### How It Works
1. Consumer (S4-S6) builds a `TextInputLLMConfig` with its own `StatesGroup`, entry_filter, and bilingual text callbacks; wires the router via `create_text_input_llm_router(config, llm=...)`.
2. Entry callback → renders prompt + cancel; user types text → LLM normalizes (`normalize_bilingual(text, source_lang)` → `NormalizedResult`) → confirm card with ✅/✏️/◀.
3. On `llm_failed=True`, the confirm card switches to the failure template so the trainee keeps her original text.
4. ✏️ → manual FSM state → repeat save/cancel on the user's own text (`normalized_by_llm=False`).
5. `state.clear()` BEFORE `on_save` (PM-S3-4) — if the consumer's on_save raises, a retry starts with a fresh FSM.
6. DatePickerFlow wraps `aiogram_calendar.SimpleCalendar`; `_build_calendar` gracefully falls back to English labels if system locale isn't installed (logs `date_picker_locale_fallback`).
7. PreconfirmTextInputFlow adds a step-0 suggestion menu before the inner TextInputWithLLMFlow — pick a suggestion → fast save (LLM skipped); click ✏️ → transition to inner `waiting_input`.
### Key Decisions
- **LLMNormalizer as Protocol + concrete GeminiLLMNormalizer**: enables `AnyOf[...]` DI swap per architecture §14.4 fallback plan (Flash-Lite → full Flash → Claude Haiku 4.5) without touching consumers.
- **Bounded concurrency via asyncio.Semaphore(5)**: mirrors `libs/ocr/gemini_service.py`; prevents stampede across 12 flow instances.
- **`stamina.retry_context` instead of `@stamina.retry`**: gives per-attempt visibility for `llm_call_retried` WARNING log.
- **Graceful degradation returns `NormalizedResult(llm_failed=True)` instead of raising**: architecture §3.12 mandates UX continuity; the flag IS the contract, not a silent default.
- **`state.clear()` BEFORE consumer callbacks**: PM-S3-4 — if on_save / on_suggestion_picked / on_selected raises, the next entry starts fresh rather than risking double-save.
- **`pydantic.ValidationError` added to retryable tuple**: PM-S3-3 — if Gemini SDK drifts from schema-mode, we retry 3× before degrading.
- **`aiogram-calendar>=0.6.0,<0.8.0` pinned**: PM-S3-5 — narrow range guards against breaking API changes until migration is explicitly validated.
- **`entity_id` in SaveContext (not `contact_id`)**: keeps `libs/flows/` domain-agnostic; consumer sets FSM data under `config.entity_id_key` before entry.
### Observability
- `llm_call_succeeded(text_length, original_lang, latency_ms)` at INFO
- `llm_call_retried(attempt)` at WARNING (from stamina retry_context)
- `llm_failed(error, text_length, source_lang)` at ERROR via `logger.exception` (includes traceback → TelegramErrorHandler)
- `pipeline_flow_started/step/cancelled(flow_type, contact_id, telegram_id)` at INFO
- `date_picker_flow_started(flow_type, contact_id, telegram_id)` at INFO
- `date_picker_locale_fallback(requested, error)` at WARNING (safe to ignore in dev; Docker should install ru_RU.UTF-8)
- `flow_input_delete_failed` / `flow_manual_delete_failed` at DEBUG (best-effort delete)
- `preconfirm_stale_pick(telegram_id, idx, available)` at WARNING
### Test Results
- **1596 tests pass, 2 pre-existing flakes** (`test_backfill_creates_added_to_pipeline_for_existing_hot` + `test_single_candidate_end_to_end` — xdist DB-sharing race, not S3-introduced; pass in isolation). +202 new tests since S2 (1394→1596 on green subset).
- New property-based: source_lang preserved under random sampled lang, ru==uz equality invariant under forced degradation, reason_ru matches LLM output for arbitrary Unicode input.
- Restart-resilience test pairs two `Dispatcher` instances against a shared `FakeServer` — state survives teardown.
- mypy + ruff clean on all S3 files (`libs/flows/`, `potential/models/llm.py`, `potential/services/llm_normalizer.py`, `potential/services/protocols.py`, `potential/providers/llm_normalizer.py`).
### Phase 0.5 LLM sanity (architecture §14.4 gate) — PASSED
- 51 realistic uz+ru phrases (medical terms, casual labels, long sentences, edge cases) normalized via live `GEMINI_API_KEY`.
- **Schema fix caught by gate**: initial `NormalizedPair` used `ConfigDict(frozen=True, extra="forbid")` which Pydantic serializes as `additionalProperties: false`. Gemini API rejects this field (HTTP 400 `Unknown name "additional_properties"`). Fixed by dropping `extra="forbid"` (frozen still enforced). Test `test_rejects_extra_fields_preserved_frozen` renamed to `test_preserved_frozen` with comment documenting the constraint.
- **After fix**: 51/51 success (`normalized_by_llm=True`), zero `llm_failed`.
- **Latency**: median 744 ms, p95 2129 ms, max 2440 ms — well under §14.4 targets (median ≤2500ms, p95 ≤5000ms).
- **Quality assessment (manual)**: ≥70% production-ready on both languages. Known errors observed: medical idiom drift (`давление высокое` → `Boshingiz baland` = «голова высокая» вместо `Qon bosimi baland`), 3rd→2nd person shift on some uz passive forms, minor number drift (`через неделю` → `Olti kun` = 6 days). All match the Tandfonline 2025 peer-reviewed finding (§14.1) that ALL top LLMs make systematic morphological errors on Uzbek — not fixed by switching provider. Confirm-step UI (✏️ Исправить) exists for exactly this.
- **Gate decision**: ≥70% OK + latency in spec → Flash-Lite approved for prod rollout.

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
