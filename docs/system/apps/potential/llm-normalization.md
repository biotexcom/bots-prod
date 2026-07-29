# System — text normalization (reason notes)

Technical twin of `potential-llm-normalization`. Source of truth: `potential/` +
`libs/` code. The actual normalizer prompts/glossary live under
`docs/system/apps/potential/normalizer/**` — **OUT OF SCOPE** for this phase, fed to a
SEPARATE build (`scripts/setup_potential_normalizer.sh` → `potential-normalizer/`).
Cross-link only; never edit them here.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Text-input CLI flow (normalizer-only, moved out of `libs/`) | `potential/flows/text_input_cli.py` (`start_cli_normalization`, `_normalization_task`, `handle_confirm_callback`, `delete_cli_messages`, `_build_normalizer_prompt`, `_banner_keyboard`) |
| Library text-input LLM router | `libs/flows/text_input_llm.py` (`create_text_input_llm_router`, `TextInputLLMConfig`, `FlowStepCb`/`FlowStepAction` — stay in `libs/`) |
| Engine (Agent SDK, process-per-question) | `libs/llm/engine/claude_process_manager.py::ClaudeProcessManager` (`send()` drives SDK `query()`; `_STREAM_IDLE_TIMEOUT`; `_QUERY_SEMAPHORE`; `clear_memory`; class default `MODEL_SONNET`) |
| Session memory store | `libs/llm/engine/redis_session_store.py::RedisSessionStore` (SDK `SessionStore` adapter: `append`/`load`/`delete` + pointer `get_pointer`/`set_pointer`/`clear`) |
| Run-once helper (placeholder + two-phase animation) | `libs/llm/engine/claude_runner.py::run_once` (+ `fire_and_forget_stream`, `cancel_pending`, `leave_claude_surface`, `_animate`) |
| Normalizer providers | `potential/providers/normalizer.py` (`NormalizerProcessManager` Opus 5, `TreatmentNormalizerProcessManager` Opus 5 — Conveyor-1b: both built from a `SurfaceConfig` via `build_normalizer_config`, surfaces `MANAGER_ANALYSES` / `TREATMENT`; still `RedisSessionStore(surface="norm")`, the two DI keys unchanged; fix-2b §4.1 flipped the model Opus→Sonnet 5, owner 2026-07-27 flipped it back — Opus 5 everywhere) |
| Surface error banner | `potential/flows/normalizer_templates.py::NormalizerBannerTemplates.could_not_process` (the `unknown`-category catch-all, with «Отмена») |
| Shared infra banners + classification | `libs/templates/claude_banners.py::ClaudeBannerTemplates` (`classify_error` → `ClassifiedError`) — shared by every Claude-CLI flow |
| Spam guard during processing | `potential/middleware/normalizer_kill.py` (moved out of `libs/`; + content-filter) |
| Per-action prompt | `libs/templates/flows.py::FlowPrompts` / per-action `ActionPrompts` |
| Curator HISTORY/CURRENT STATE builder | `potential/services/advisor_context.py::AdvisorContextBuilder` (`build_advisor_context`), Protocol `AdvisorContextSource` in `potential/services/protocols.py`, provider `potential/providers/advisor_context.py` (REQUEST scope, auto-discovered) |
| Stale flow-step catch-all (dead `fls:` clicks) | `potential/features/potential_pipeline/handlers/stale_flow_button.py` (`on_stale_flow_button`, `create_stale_flow_button_router`) — included LAST in `register_all` |

## Engine — Agent SDK `query()`, process-per-question (kills #3187 + the wedge)

`ClaudeProcessManager.send()` drives SDK `query(prompt,
ClaudeAgentOptions(model, cwd, max_turns, tools, session_store, resume,
max_buffer_size))`: the SDK spawns ONE CLI subprocess per call (the bundled
self-contained binary in site-packages — no system npm CLI, no Node) and reaps
it in its own `finally`. Process-per-question holds by construction; the
stdin-hang (#3187) cannot occur; the busy lock is self-healing. The hand-rolled
stream-json parsing is GONE — `api_retry`/`compact_boundary` arrive as
`SystemMessage` subtypes, the answer as `ResultMessage`. The emitted event
alphabet toward consumers is UNCHANGED: `{retry, compacting, end, error}`
(drift-locked). A global `asyncio.Semaphore(2)` bounds concurrent CLI processes
across ALL managers (RAM cap; the 3rd simultaneous question queues behind the
animation). `stop(tid)` = cancel the runner task (`cancel_pending`) — the
aclosing chain closes the SDK generator which reaps the CLI; `is_alive` and the
`expected` reap-guard are deleted.

`run_once(bot, chat_id, process_manager, prompt, remember=True)` shows a
placeholder + the TWO-PHASE animation (`_animate`): phase 1 until the SDK `init`
message (side-channel `on_init` → `asyncio.Event`) shows the launch phrase
`⏳ Запускаюсь`/`⏳ Ishga tushyapman`; phase 2 the 31 thinking phrases. Dots walk
`.`→`..`→`...` each 1.5 s tick; the phrase advances every 4th tick. It consumes
`send()` via `contextlib.aclosing` (cleanup runs even on cancel) and returns
`(final_text, error)`. The answer is sent fresh via `send_llm_text`
(paragraph-split for >4096; never truncated).

### Idle-timeout (per-read)

Each SDK message read is wrapped in `asyncio.timeout(_STREAM_IDLE_TIMEOUT)`
(120 s). Each message resets the window; it fires ONLY on real silence → emit
`claude_process_stream_timeout` (with `idle_s`) → yield an `error` event
(`"timeout"`) → closing the iterator reaps the CLI. An idle timeout is NOT
treated as a resume failure (no paid second attempt). A long-but-healthy Opus 5
answer is never cut.

## Two normalizers (both Opus 5)

Both run the same CLI, cwd = `settings.potential_normalizer_project_path`, same
rules/prompt; ALL normalization runs on Opus 5 (owner 2026-07-27 — Opus 5
everywhere, superseding the fix-2b §4.1 Sonnet split). **Conveyor-1b** unified
both onto a `SurfaceConfig`: each provider calls
`build_normalizer_config(surface=…)`
(`MANAGER_ANALYSES` / `TREATMENT`) — `model=MODEL_OPUS`, `tools=""`,
`DENY_ALL_FS`, and `"norm"` memory reproduced exactly; the two Dishka keys and the
≈20 flow injections are unchanged.
- `NormalizerProcessManager` — Opus 5, every flow except the two treatment
  flows. The model lives in `build_normalizer_config` (`model=MODEL_OPUS`); the
  base-class default stays `MODEL_SONNET`, so the builder's explicit value is
  what makes the surface Opus.
- `TreatmentNormalizerProcessManager` — Opus 5 (`MODEL_OPUS`), ONLY
  `verdict_treatment` + `treatment_prolong`. Both APP-scope, `stop_all()` on
  shutdown.

## Memory — SDK session store (full transcript) + current-text anchor

| | Store | Written by | Fed by | Cleared when |
|---|---|---|---|---|
| Transcript | `claude:tr:norm:{sid}:{subpath\|-}` (Redis LIST of JSONL entries, TTL 7 d refreshed on append) | SDK mirror (automatic, batched per turn) | SDK `load()` on resume → temp config dir | deletion boundaries below + TTL |
| Session pointer | `claude:sid:norm:{tid}` (STRING, TTL 7 d) | engine — re-captured from EVERY `ResultMessage` and overwritten (session-id-rotation defence) | next turn's `resume=` | same boundaries + TTL |
| FSM scratch (`last_normalized_text`, `correction_count`, `cli_msg_ids`) | aiogram RedisStorage | flow logic | prompt anchor / save context | `state.clear()` at SAVE/CANCEL + 7-d TTL |

Both normalizer tiers share surface `norm` (same cwd/model — one memory per
manager-person). Resume failure (ANY SDK exception or `ResultMessage.is_error`
on a resumed attempt) → ONE silent fresh retry + `claude_session_resume_failed`
warning — never a banner; worst case the model forgets earlier turns and the
anchor keeps the draft safe. A dropped mirror batch surfaces as
`MirrorErrorMessage` → `claude_mirror_append_failed` warning (memory hole; the
turn itself unaffected).

`_build_normalizer_prompt` (smart-normalizer Part A — all labels ENGLISH, keyed
on `last_normalized_text`):
- **First input** (`last_normalized == ""`): `ACTION: {action}` + optional
  `CURRENT TREATMENT: {existing_text}` + the curator `advisor_block`
  (`HISTORY:\n…\nCURRENT STATE:\n…`) + `INPUT: {raw}`. The whole prompt is
  prefixed with `OUTPUT-LANGUAGE: {current_lang()}`.
- **Every later correction**: ONLY `MANAGER REQUEST: {raw}` +
  `CURRENT TEXT (edit this): {last_normalized}` — NO history block (D11: the SDK
  session memory carries the chronology; the anchor is the resume-failure guard).

**ACTION keys** are English, switched from the old Russian `event_context`
literals across every flow call site (the fix-2 screen deletions shrank the set
— the count lives in the drift-lock, not here). The literal-to-key mapping is the `actions` rule table
(`docs/system/apps/potential/normalizer/potential-normalizer-actions.md`); a drift-lock
(`tests/apps/potential/flows/test_advisor_wiring_drift.py`) asserts every call site
passes `advisor=` and that the code keys equal the table keys. The treatment
verdict flow picks `treatment addition` vs `new treatment` by `existing_text`;
the ✏️ Изменить flow passes `treatment modification` + the current treatment.

**Advisor builder.** On the FIRST input only, `start_cli_normalization` awaits
`AdvisorContextBuilder.build_advisor_context(contact_id, telegram_id)` — ONE card
fetch → an English chronology bounded by the LATEST `added_to_pipeline` (D13:
nothing from a previous cycle, not even a marker; `contact_reassigned` renders as
a transfer line INSIDE the chronology; `full_ru` note texts quoted verbatim) +
a `CURRENT STATE` line from the card fold. A DB blip
(`asyncpg.PostgresError`/`InterfaceError`) is caught, logged once
(`advisor_context_failed`), and the flow DEGRADES to a history-less prompt — never
a dead-end. Corrections never call the builder (D11).

### Deletion boundaries (design §2.3) — `clear_memory(tid)` on the manager

| Boundary | Call site |
|---|---|
| Fresh normalization ENTRY (`if not last_normalized`) | `start_cli_normalization` → `leave_claude_surface` (cancels runner, stops queries, clears memory, resets FSM scratch) |
| `[✅ Подтверждаю]` after a successful translate turn | `handle_confirm_callback` → `await process_manager.clear_memory(tid)` |
| `[◀ Отмена]` at any point | `NormalizerKillMiddleware` → `stop_background(reason="cancel")` + `clear_memory` per manager type |
| `/start` | frees the lock only (`cancel_pending` + FSM→None); memory dies at the next surface-entry catch-all |
| Redis TTL 7 d | abandoned sessions self-expire |

## Flow (confirm-before-save)

1. Action button → `waiting_input` (the flow screen shows the slim header + the
   per-action prompt — `ActionPrompts` via `static_prompt`).
2. Trainee text → set `waiting_normalizing` (Bug 8 — the busy window) →
   `start_cli_normalization` fires `_normalization_task` (→ `run_once`) → on
   success set `waiting_llm_review` with `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`.

**Bug 8 — busy state split.** `waiting_normalizing` (model working, placeholder
shown, no confirm/edit/cancel handler can fire) and `waiting_llm_review` (the
confirm card) are distinct states with distinct content-filter rules:
`waiting_normalizing` → `translation_in_progress` («❗Дождитесь ответа модели»);
`waiting_llm_review` → `use_menu_buttons` («👆 Используйте кнопки меню»). All 20
text-input `StatesGroup`s carry `waiting_normalizing` between `waiting_input` and
`waiting_llm_review`; the content-filter drift-lock counts 20×3 = 60.

3. `[✏️ Исправить]` → re-prompt, re-normalize (loop; the session remembers every
   prior turn). `[◀ Отмена]` → source surface, nothing written. `[✅ Подтверждаю]`
   (`handle_confirm_callback`) → the consumer's SAVE path.
4. Clarification (`❓`) → lands in `waiting_llm_review` (NOT `waiting_input` — the
   uniform ✏️ rule, design §2.6) with `_banner_keyboard(None)` =
   `[✏️ Исправить] [◀ Отмена]`; typed text is blocked by the review content-rule;
   `✏️` → `waiting_input` → the answer re-enters normalization (the ❓ turn is in
   session memory).

Nothing is written to `candidate_events` until the consumer's SAVE — the
normalizer only produces `full_ru/full_uz` text.

**Curator (smart-normalizer Part A).** The model now sees the girl's chronology,
so a `❓` can be a VALIDATION question (the action contradicts HISTORY) as well as
a completeness question — it cites the specific fact and asks once. The manager
overrides by answering via `✏️` ("yes I'm sure…") → the model accepts and
normalizes. **Confirm question is code-appended bold** (D10):
`FlowPrompts.confirm_question()` returns `**Подтверждаешь?**` /
`**Tasdiqlaysizmi?**` — the Markdown form is mandatory because `send_llm_text`
html-escapes the whole text BEFORE converting the Markdown subset (a literal
`<b>` tag would render as visible text); `strip_confirm_line` / `_CONFIRM_RE`
strip the MODEL's output only and are untouched.

**Language placement (UI-language output).** `start_cli_normalization` prepends
`OUTPUT-LANGUAGE: {current_lang()}` to EVERY normalize prompt branch, so
`last_normalized_text` is ALWAYS in the UI language. `handle_confirm_callback`
keys the stored fields off `current_lang()` (UNCHANGED): UZ UI → note in
`full_uz`, `TRANSLATE TO RUSSIAN` fills `full_ru`; RU UI → note in `full_ru`,
`TRANSLATE TO UZBEK LATIN` fills `full_uz`. The translate turn is its own fresh
`run_once` process, is the ONLY turn NOT prefixed with `OUTPUT-LANGUAGE` (it
states its own target), and runs MEMORY-LESS (`remember=False`: no
`session_store`, no `resume`, no pointer write — a self-contained one-shot that
leaves no garbage transcripts). The empty-translation guard checks the
translated field.

## Error categories & banners

On a Claude-process error, `_normalization_task` / `handle_confirm_callback` call
`ClaudeBannerTemplates.classify_error(error_text)` → `ClassifiedError(text,
category)`. Six `category` values (`auth`, `credit_limit`, `server_overloaded`,
`timeout`, `rate_limit`, `unknown`); the transient/serious severity split is
DELETED (design §2.5) — `log_claude_error` is the ONE routing choke point and it
is `logger.error` unconditionally → EVERY category reaches the Telegram error
topic. The generic `unknown` catch-all shows the surface banner
`NormalizerBannerTemplates.could_not_process()`; specific categories show their
shared infra banner.

**Banner keyboards (`_banner_keyboard(category)`, design §2.4):**
- recoverable (`server_overloaded`, `timeout`, `rate_limit`, `unknown`, `None` =
  unclassified crash) → `[✏️ Исправить] [◀ Отмена]` — `✏️` fires the existing
  review→input edit handler so the manager retries in place; the session memory
  survives the retry.
- fatal (`credit_limit`, `auth` — `_FATAL_CATEGORIES`) → `[◀ Отмена]` only.

The banner is sent on the SOURCE surface (the flow leaves the busy window for
`waiting_llm_review` BEFORE sending — the translation-error branch restores
`pre_confirm_state` first, design edge 13); no event is written. Process-per-
question already reaped the process — no deliberate `stop_background` kill
remains in the CLI (the only deliberate kill is the Cancel-button
`normalizer_kill` middleware, `reason="cancel"`, which also clears memory).

## Stale flow buttons (dead `fls:` clicks)

A confirm card / banner / ❓ screen outlives its flow on `/start` mid-dialog,
FSM Redis TTL (7 d), or a restart. The three buttons used to die three ways:
`✏️` stripped the keyboard then silently returned; `◀`/`✅` matched NO handler
(every live CANCEL/CONFIRM is state-filtered — handlers-potential.md §34 pattern; BOTH
steps drift-locked by `test_cancel_handlers_have_state_filter.py`).

ONE behaviour now, two touch points:
1. `✏️` — the stale branch of `handle_edit_callback`
   (`potential/flows/text_input_cli.py`): state is `None` or not
   `waiting_llm_review` → strip + `normalizer_stale_flow_button` (INFO) +
   `_send_session_expired_notice()` (module-private helper shared with the
   confirm missing-contact guard; its lazy import of `MainCardTemplates` breaks
   the cycle: importing `templates.main_card` initializes the feature package
   `__init__`, which imports `handlers`, which imports back into this module).
   The parent-level EDIT registration itself is drift-locked
   (`test_parent_level_edit_handler_is_registered`).
2. `◀`/`✅` — `create_stale_flow_button_router()`: single handler on a bare
   `FlowStepCb.filter()` (no step filter, no StateFilter), included as the
   FINAL `include_router` of `register_all`. aiogram dispatches the parent's
   own handlers first (the edit handler claims every EDIT), then sub-routers in
   include order — every live state-filtered handler claims its click before
   the catch-all, so it only ever sees orphaned clicks. Include-order +
   no-narrowing-filters drift-locks:
   `tests/apps/potential/features/potential_pipeline/handlers/test_stale_flow_button.py`.

Contract (both touch points): strip the clicked message's keyboard via the
bot-level `edit_message_reply_markup` (an `InaccessibleMessage` carries only
`message_id`; best-effort — suppress `TelegramBadRequest` / `TelegramNotFound`
/ `TelegramForbiddenError`; skipped when `cb.message is None`) → send the
notice (the load-bearing part; a failed send propagates to
`TelegramErrorMiddleware`). NO
FSM cleanup (the flow is dead; clearing could wipe a different live flow's
scratch), NO message delete (the note text is the manager's context). The
`NormalizerKillMiddleware` stop/clear housekeeping that now runs on a stale
`fls:cancel` is a no-op on a dead flow — harmless. Cross-flow case (a DIFFERENT
flow is live and an OLD message's `◀` is tapped): the live flow's cancel
handler fires — pre-existing shared-callback semantics, unchanged.

## Notes

- Treatment merge: when a treatment is already active and the trainee adds text
  from the doctor verdict, the CLI is asked to MERGE existing + new into one
  description (see `system/track-b.md`). All normalization is Opus 5 (owner
  2026-07-27), so there is no per-flow model difference.
- Spam during processing: incoming text while the model works is blocked instantly
  with `❗Дождитесь ответа модели` / `❗Model javobini kuting`.
- The `event_context` string passed to `start_cli_normalization` is the English
  ACTION key — it becomes the `ACTION:` line of the prompt and is logged on
  `normalizer_input_received` (alongside the full untruncated `prompt` field); it
  is never persisted to the DB.
