# System — text normalization (reason notes)

Technical twin of `potential-llm-normalization`. Source of truth: `potential/` +
`libs/` code. The actual normalizer prompts/glossary live under
`docs/potential/system/normalizer/**` — **OUT OF SCOPE** for this phase, fed to a
SEPARATE build (`scripts/setup_potential_normalizer.sh` → `potential-normalizer/`).
Cross-link only; never edit them here.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Text-input CLI flow (normalizer-only, moved out of `libs/`) | `potential/flows/text_input_cli.py` (`start_cli_normalization`, `_normalization_task`, `handle_confirm_callback`, `delete_cli_messages`, `_build_normalizer_prompt`, `_trim_history`) |
| Library text-input LLM router | `libs/flows/text_input_llm.py` (`create_text_input_llm_router`, `TextInputLLMConfig`, `FlowStepCb`/`FlowStepAction` — stay in `libs/`) |
| CLI process manager (process-per-question) | `libs/services/claude_process_manager.py::ClaudeProcessManager` (`send()` spawns→reads→reaps; `_STREAM_IDLE_TIMEOUT`; `MODEL_OPUS`) |
| Run-once helper (placeholder + animation) | `libs/services/claude_runner.py::run_once` (+ `fire_and_forget_stream`, `cancel_pending`, `leave_claude_surface`) |
| Normalizer providers | `potential/providers/normalizer.py` (`NormalizerProcessManager` Opus, `TreatmentNormalizerProcessManager` Opus) |
| Surface error banner | `potential/flows/normalizer_templates.py::NormalizerBannerTemplates.could_not_process` (the `unknown`-category catch-all, with «Отмена») |
| Shared infra banners + classification | `libs/templates/claude_banners.py::ClaudeBannerTemplates` (`classify_error` → `ClassifiedError`) — shared by every Claude-CLI flow |
| Spam guard during processing | `potential/middleware/normalizer_kill.py` (moved out of `libs/`; + content-filter) |
| Per-action prompt | `libs/templates/flows.py::FlowPrompts` / per-action `ActionPrompts` |

## Process-per-question (kills #3187 + the wedge)

`ClaudeProcessManager.send()` spawns a FRESH `claude -p` per call, writes exactly
ONE stdin message, reads stdout to completion, and reaps the process in a
`finally` (`stop_background`). No second stdin write → the Claude-Code stdin-hang
(#3187) cannot occur, and the busy lock is self-healing (process lifetime ==
request). Conversation memory is NOT kept in a warm process or on Claude's disk
(`--resume` is NOT used) — it lives in FSM data and is fed into each fresh prompt.

`run_once(bot, chat_id, process_manager, prompt)` shows a placeholder message +
a waiting animation (a fresh random phrase via `editMessageText` every ~1.5 s),
consumes `send()` via `contextlib.aclosing` (so the process-reap `finally` runs
even on cancel), and returns `(final_text, error)`. The Telegram draft surface
(`stream_to_draft` / `send_message_draft`) is GONE — one editable placeholder is
deleted when the answer is ready and the answer is sent fresh via `send_llm_text`
(paragraph-split for >4096; never truncated).

### Idle-timeout (replaces the whole-answer 60 s cap)

Each stdout read is wrapped in `asyncio.wait_for(proc.stdout.readline(),
_STREAM_IDLE_TIMEOUT)` (120 s). Each line resets the window; it fires ONLY on real
silence → emit `claude_process_stream_timeout` (with `idle_s`) → yield an `error`
event (`"timeout"`) → the process is reaped in `finally`. A long-but-healthy Opus
answer is never cut.

## Two normalizers (both Opus)

Both run the same CLI, cwd = `settings.potential_normalizer_project_path`, same
rules/prompt; ALL normalization runs on Opus 4.8 (design §2.7):
- `NormalizerProcessManager` — Opus, every flow except the two treatment flows
  (wired `model=MODEL_OPUS` in `NormalizerProvider`; the base-class default stays
  sonnet but the provider overrides it).
- `TreatmentNormalizerProcessManager` — Opus (`MODEL_OPUS`), ONLY
  `verdict_treatment` + `treatment_prolong`. Both APP-scope, `stop_all()` on
  shutdown.

## Memory — full correction chronology + current-text anchor (FSM data)

`_build_normalizer_prompt` builds the prompt from FSM data:
- **First input** (`normalizer_history == []`): a plain `КОНТЕКСТ`/`ВВОД` body, or
  a `ДЕЙСТВИЕ: дополнение лечения` body when `existing_text` is set.
- **Every later correction**: the full `ИСТОРИЯ ПРАВОК` chronology (each
  `{"in": raw, "out": normalized}` step) PLUS a `ТЕКУЩИЙ ТЕКСТ (правим его): …`
  anchor carrying `last_normalized_text` — the model edits THIS text, never an
  old draft. `_normalization_task` appends the step on success; `_trim_history`
  drops oldest WHOLE steps over the soft cap (8 steps / 3500 chars).

The history is reset at a fresh normalization ENTRY (first input calls
`leave_claude_surface` → `state.update_data(normalizer_history=[],
last_normalized_text="", correction_count=0)`), and the shared FSM is reset by
`/start` (which also `cancel_pending(tid)`). Cleared on save-after-calendar /
Cancel via the same catch-all + FSM `RedisStorage` 7-day TTL.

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

3. `[✏️ Исправить]` → re-prompt, re-normalize (loop, history grows). `[◀ Отмена]`
   → source surface, nothing written. `[✅ Подтверждаю]` (`handle_confirm_callback`)
   → the consumer's SAVE path.
4. Clarification (`❓`) → only `[◀ Отмена]` shown; the answer re-enters normalization.

Nothing is written to `candidate_events` until the consumer's SAVE — the
normalizer only produces `full_ru/full_uz` text.

**Language placement (UI-language output).** `start_cli_normalization` prepends
`OUTPUT-LANGUAGE: {current_lang()}` to EVERY normalize prompt branch, so
`last_normalized_text` is ALWAYS in the UI language. `handle_confirm_callback`
keys the stored fields off `current_lang()` (UNCHANGED): UZ UI → note in
`full_uz`, `TRANSLATE TO RUSSIAN` fills `full_ru`; RU UI → note in `full_ru`,
`TRANSLATE TO UZBEK LATIN` fills `full_uz`. The translate turn is its own fresh
`run_once` process and is the ONLY turn NOT prefixed with `OUTPUT-LANGUAGE` (it
states its own target). The empty-translation guard checks the translated field.

## Error categories & banners

On a Claude-process error, `_normalization_task` / `handle_confirm_callback` call
`ClaudeBannerTemplates.classify_error(error_text)` → `ClassifiedError(text,
category, severity)`. Six `category` values (`auth`, `credit_limit`,
`server_overloaded`, `timeout`, `rate_limit`, `unknown`) map to two `severity`
values via `_SEVERITY`: **transient** (`server_overloaded`, `rate_limit`) →
`logger.warning`, banner only; **serious** (`timeout`, `credit_limit`, `auth`,
`unknown`) → `logger.error` (→ Telegram error topic). The generic `unknown`
catch-all shows the surface banner `NormalizerBannerTemplates.could_not_process()`
(«…или нажмите «Отмена».»); specific categories show their shared infra banner.
The banner is sent on the SOURCE surface with a `[◀ Отмена]` button; no event is
written; the trainee re-enters via the same button. Process-per-question already
reaped the process in `run_once`'s `finally` — no deliberate `stop_background`
kill remains in the CLI (the only deliberate kill is the Cancel-button
`normalizer_kill` middleware, `reason="cancel"`).

## Notes

- Treatment merge: when a treatment is already active and the trainee adds text
  from the doctor verdict, the CLI is asked to MERGE existing + new into one
  description (see `system/track-b.md`). All normalization is Opus, so there is no
  longer a per-flow model difference.
- Spam during processing: incoming text while the model works is blocked instantly
  with `❗Дождитесь ответа модели` / `❗Model javobini kuting`.
- The `event_context` string passed to `start_cli_normalization` only tags the
  flow for the CLI; it is not stored.
