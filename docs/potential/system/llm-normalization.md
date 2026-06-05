# System — text normalization (reason notes)

Technical twin of `potential-llm-normalization`. Source of truth: `potential/` +
`libs/` code. The actual normalizer prompts/glossary live under
`docs/potential/system/normalizer/**` — **OUT OF SCOPE** for this phase, fed to a
SEPARATE build (`scripts/setup_potential_normalizer.sh` → `potential-normalizer/`).
Cross-link only; never edit them here.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Text-input CLI flow | `libs/flows/text_input_cli.py` (`start_cli_normalization`, `handle_confirm_callback`, `delete_cli_messages`) |
| Library text-input LLM router | `libs/flows/text_input_llm.py` (`create_text_input_llm_router`, `TextInputLLMConfig`, `FlowStepCb`/`FlowStepAction`) |
| CLI process manager | `libs/services/claude_process_manager.py::ClaudeProcessManager` (`MODEL_OPUS`) |
| Normalizer providers | `potential/providers/normalizer.py` (`NormalizerProcessManager` Sonnet, `TreatmentNormalizerProcessManager` Opus) |
| Error banner + classification | `libs/templates/claude_streaming.py::ClaudeStreamingTemplates` (`classify_error` → `ClassifiedError`) — shared by every Claude-CLI flow |
| Flow screen | `render/flow_screen.py::build_flow_screen_text` |
| Spam guard during processing | `libs/middleware/dialog/normalizer_kill.py` (+ content-filter) |
| Unified prompt | `libs/templates/flows.py::flow_prompt_text_input` / `FlowPrompts` |

## Two normalizers (model split)

Both run the same CLI, cwd = `settings.potential_normalizer_project_path`, same rules/prompt; only the model differs:
- `NormalizerProcessManager` — **Sonnet**, every flow except the two treatment flows.
- `TreatmentNormalizerProcessManager` — **Opus** (`MODEL_OPUS`), ONLY `verdict_treatment` + `treatment_prolong` (Opus abstains-when-uncertain → safer for a doctor's treatment text). Both APP-scope, `stop_all()` on shutdown.

## Flow (confirm-before-save)

1. Action button → `waiting_input` (the flow screen shows the slim header + the per-action prompt — Bug 3, `ActionPrompts` via `static_prompt`, not the generic `flow_prompt_text_input`).
2. Trainee text → set `waiting_normalizing` (Bug 8 — the busy window) → `start_cli_normalization` streams the CLI result → on success set `waiting_llm_review` with `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`.

**Bug 8 — busy state split.** `waiting_normalizing` (model streaming, no reply_markup on the draft) and `waiting_llm_review` (the confirm card) are now distinct states with distinct content-filter rules: `waiting_normalizing` → `translation_in_progress` («❗Дождитесь ответа модели»); `waiting_llm_review` → `use_menu_buttons` («👆 Используйте кнопки меню»). Previously the confirm card reused `translation_in_progress`, wrongly telling the manager to "wait for the model" after it had already answered. All 20 text-input `StatesGroup`s carry `waiting_normalizing` between `waiting_input` and `waiting_llm_review`; `_register_text_states` registers all three; the content-filter drift-lock counts 20×3 = 60. The transitions live in `libs/flows/text_input_cli.py` (`replace("waiting_input", "waiting_normalizing")` before streaming; busy→review on success, busy→input on a clarification).
3. `[✏️ Исправить]` → re-prompt, re-normalize (loop). `[◀ Отмена]` → source surface, nothing written. `[✅ Подтверждаю]` (`handle_confirm_callback`) → the consumer's SAVE path (date picker for the 18 calendar flows, confirmation card for archive/return, direct save for coke-extend).
4. Clarification (`❓`) → only `[◀ Отмена]` shown; the answer re-enters normalization.

Nothing is written to `candidate_events` until the consumer's SAVE — the normalizer only produces `full_ru/full_uz` text. See each track twin for which event the SAVE writes.

**Language placement (UI-language output).** The normalizer emits its normalized text in the manager's UI language: `start_cli_normalization` prepends `OUTPUT-LANGUAGE: {current_lang()}` to EVERY normalize prompt (all four prompt-build branches), and `docs/potential/system/normalizer/potential-normalizer-claude.md` § Language honours that directive (translating if the manager typed another language). So `last_normalized_text` is ALWAYS in the UI language. `handle_confirm_callback` then keys the stored fields off `current_lang()` (UNCHANGED): an Uzbek UI → note in `full_uz`, `TRANSLATE TO RUSSIAN` fills `full_ru`; a Russian UI → note in `full_ru`, `TRANSLATE TO UZBEK LATIN` fills `full_uz`. The translate turn is the ONLY turn NOT prefixed with `OUTPUT-LANGUAGE` (it states its own target). The empty-translation guard checks the translated field. `original_lang` / `description_lang` (passed via `current_lang()`) are now metadata only — display no longer depends on them. Round-trip note (accepted): only when typed language ≠ UI language is the second, manager-invisible field produced by translating the UI-language normalization (typed → UI → other); meaning is preserved. This completes commits `600514d8` (placement by `current_lang()`) and `c0cfb722`; the normalizer now agrees with the placement instead of emitting input-language text.

## Error categories

On a Claude-process error, `text_input_cli.py` calls `ClaudeStreamingTemplates.classify_error(error_text)` → `ClassifiedError(text, category, severity)`. Six `category` values (`auth`, `credit_limit`, `server_overloaded`, `timeout`, `rate_limit`, `unknown`) map to two `severity` values via `_SEVERITY`: **transient** (`server_overloaded`, `rate_limit`) → `logger.warning`, banner only (NO error topic); **serious** (`timeout`, `credit_limit`, `auth`, `unknown`) → `logger.error` (→ Telegram error topic). The bilingual `⚠️`-prefixed banner `text` is appended to the SOURCE surface (sub-card or main card); the failed process is killed (`stop_background`); no event is written; the trainee re-enters via the same button. Banner strings are static `_t(ru, uz)` (no HTML-escape needed).

## Notes

- Treatment merge: when a treatment is already active and the trainee adds text from the doctor verdict, the CLI is asked to MERGE existing + new into one description (see `system/track-b.md`).
- Spam during processing: incoming text while the model streams is blocked instantly with `❗Дождитесь ответа модели` / `❗Model javobini kuting` (bilingual via `_lang_var`).
- The `event_context` string passed to `start_cli_normalization` (e.g. `"причина архивации"`) only tags the flow for the CLI; it is not stored.
