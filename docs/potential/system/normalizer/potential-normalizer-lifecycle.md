# Normalizer — Model per Flow, Process Lifecycle & Error Matrix

Technical reference for the CLI-normalization process lifecycle, model routing,
and error classification. Engine: `libs/flows/text_input_cli.py` +
`libs/services/claude_process_manager.py`.

## Model per flow

Two `ClaudeProcessManager` subclasses, each its own APP-scope provider
(`potential/providers/normalizer.py`, auto-discovered):

| Manager | Model alias | Used by |
|---|---|---|
| `NormalizerProcessManager` | `sonnet` (default) | every text-input flow except the two below; also QA assistant |
| `TreatmentNormalizerProcessManager` | `opus` | `verdict_treatment_flow.py` + `treatment_prolong_flow.py` only (injected in `stage1_input` + `stage1_confirm`) |

The alias is `opus` (always latest Opus, not pinned to a dated id). Model
selection is a constructor arg on `ClaudeProcessManager`
(`model: str = MODEL_SONNET`); `start()` passes `--model self._model`. **Only the
model differs** — cwd, rules, prompt, supplement-vs-overwrite merge logic,
`existing_text`, `event_context`, and every service write method are identical
between the two managers. Drift-lock: `FromDishka[TreatmentNormalizerProcessManager]`
appears ONLY in the two treatment flow files
(`tests/.../track_b/test_treatment_opus_injection_driftlock.py`).

## "1 flow = 1 session" lifecycle — 4 kill points

The CLI process lives strictly within one flow and is terminated at every
terminal point so a warm process never bleeds one contact's context into the
next flow. `stop(reason=...)` / `stop_background(reason=...)` emit
`normalizer_process_killed`; internal callers (`start`, `stop_all`) pass no
reason and emit only `claude_process_stopped`.

| # | `reason` | Where | Notes |
|---|---|---|---|
| 1 | `fresh_start` | `start_cli_normalization`, the non-correction (first-input) branch — `await stop(tid, reason="fresh_start")` before launching the task | Corrections within a flow do NOT kill (process kept warm). `send()` inside the task auto-starts a fresh process. |
| 2 | `confirm` | end of `handle_confirm_callback`, immediately before returning `CliSaveContext` — `stop_background(tid, reason="confirm")` | Killed ONLY after BOTH fields are captured: the original (in the manager's UI language) and its translation into the other language. Remaining steps (calendar + DB write) use no LLM. |
| 3 | `error` | both error branches: `_normalization_task` (normalization fail) and `handle_confirm_callback` (translation fail) — `stop_background(tid, reason="error")` | Next attempt starts from a clean session. |
| 4 | `cancel` | `NormalizerKillMiddleware` (`libs/middleware/dialog/normalizer_kill.py`) on `fls:cancel`, registered on the pipeline parent router via `parent.callback_query.middleware(...)` | Generic over a tuple of manager types; resolves each from `data["dishka_container"]` and calls `stop_background(tid, reason="cancel")`. Kills BOTH potential managers; a no-op on a non-existent process. `events_isolation` ⇒ a trainee is in at most one flow, so at most one is actually alive. |

Drift-lock for all four reasons:
`tests/libs/flows/test_normalizer_lifecycle_driftlock.py`.

## `_on_entry` scratch reset

`libs/flows/text_input_llm.py::_on_entry` clears `last_normalized_text` (→ `""`),
`correction_count` (→ `0`), and `cli_msg_ids` (→ `[]`) on flow entry. After a
cancel, `set_state(None)` preserves FSM data; without this reset the next flow's
first input would be mistaken for a "correction" of stale text. Safe for every
flow on this router: non-CLI flows re-populate `cli_msg_ids` / `correction_count`
during their own input handling, after this entry reset.

## `cli_msg_ids` on error

- **Normalization error** (`_normalization_task`): the banner message id is
  APPENDED to `cli_msg_ids` (`cli_msg_ids.append(...)`), preserving the
  manager's original input ids so a later Cancel deletes them too.
- **Translation error** (`handle_confirm_callback`): the old messages are deleted
  first (`bot.delete_messages`), then `cli_msg_ids` is overwritten with just the
  banner id — overwrite is correct because the prior ids are already gone. The
  branch fires on an explicit `error` event AND on an **empty** translation
  (`not final_uz`) — an empty result is a #6 crash (serious → topic), never
  saved as a blank Uzbek field; this mirrors `_normalization_task`'s
  `not final_text` guard (design §5 row #6).

## Error matrix

`ClaudeStreamingTemplates.classify_error(text) -> ClassifiedError`. Each branch
builds via `ClassifiedError.of(text, category)`, which derives `severity` from a
single `_SEVERITY: dict[ErrorCategory, ErrorSeverity]` map — so a category can
never be paired with the wrong severity. **Severity drives routing:** `transient`
→ `logger.warning` (banner to the user, NO error topic); `serious` →
`logger.error` (→ Telegram error topic). The CLI engine picks the level by
severity, never a hardcoded level.

Classifier evaluation order (substrings overlap): **#5 → #4 → #1 → #2 → #3 → #6**.

| # | Category | Detect substrings | RU banner | Severity | Topic |
|---|---|---|---|---|---|
| 1 | `server_overloaded` | `overloaded` / `503` / `529` | ⚠️ Сервер временно недоступен.\nПопробуйте через пару минут. | transient | no |
| 2 | `timeout` | `timeout` | ⚠️ Claude не ответил.\nПопробуйте ещё раз. | serious | yes (anomaly) |
| 3 | `rate_limit` | `rate` / `limit` (not `usage`/`credit`) | ⚠️ Лимит запросов исчерпан.\nПопробуйте позже. | transient | no |
| 4 | `credit_limit` | `credit` / `usage limit` | ⚠️ Дневной лимит исчерпан.\nСообщите разработчику. | serious | yes |
| 5 | `auth` | `auth` / `credential` / `api key` / `oauth` | ⚠️ Сбой доступа.\nСообщите разработчику. | serious | yes |
| 6 | `unknown` | else | ⚠️ Сервер временно недоступен.\nПопробуйте через пару минут. | serious | yes |

Each RU banner has a paired UZ string via `_t(ru, uz)`. `_STREAM_TIMEOUT` stays
60s. The QA assistant keeps its own unconditional `logger.error` and uses
`classify_error(...).text` (severity routing is not applied to QA).
