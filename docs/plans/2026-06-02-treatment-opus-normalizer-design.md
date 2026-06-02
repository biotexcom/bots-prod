# Phase: Opus normalizer for treatment + kill-on-terminal + error standard

**Date:** 2026-06-02
**Project:** potential
**Type:** normalizer improvement (model + process lifecycle + error UX)

## 1. Motivation

Recording a doctor's treatment decisions demands maximum precision. Research on
clinical LLM normalization shows the decisive factor is not translation polish but
**model calibration** — the model must not invent when uncertain. Opus 4.8 is
officially "abstains when uncertain" and posts the lowest incorrect-rate across
models (system card, May 2026). So the two "treatment" flows move to Opus;
everything else stays on Sonnet.

Along the way we close three long-standing defects of the normalizer CLI-process
lifecycle, surfaced during review:
- the process is **never killed** after a task → the same warm process is reused
  across different contacts → **context bleed** from contact A into the
  normalization of contact B (accuracy risk + medical-data mixing);
- on a **normalization error** the message-cleanup list is overwritten → the
  manager's original input stays on screen after "Cancel";
- the error classifier is crude (substrings `timeout`/`limit`) → auth errors and
  the new Agent SDK limit masquerade as "server unavailable", and even transient
  noise is forwarded to the error topic.

## 2. Locked decisions

1. **Opus 4.8 for two flows only:** `verdict_treatment` (1st-doctor treatment
   prescription) and `treatment_prolong` (treatment change). `treatment_cancel` and
   every other flow — Sonnet.
2. **Model via the `opus` alias** (= always latest Opus, currently 4.8). Not pinned
   to `claude-opus-4-8`, so improvements are picked up.
3. **Uzbek translation of treatment also runs on Opus** — it is produced by the
   same process as normalization (inside `handle_confirm_callback`). Bonus: better
   Uzbek for medical text.
4. **kill-on-terminal for BOTH managers** — the process lives strictly within one
   flow, dies on confirm / cancel / error.
5. **Timeout NOT touched** — stays 60 s (tasks are short).
6. **Normal cancel NOT touched** — it already cleans everything and returns to the
   sub-card. We fix only the normalization-error path (one line).
7. **Only serious errors reach the topic.** Transient (overload #1, rate limit #3)
   → `logger.warning`, banner to user, NOT the topic. Serious (timeout #2, Agent SDK
   limit #4, auth #5, crash/empty/unknown #6) → `logger.error` → topic. Full matrix
   in §5.

## 3. Architecture

### 3.1 Opus split (DI)

- `ClaudeProcessManager.__init__` gains `model: str = "sonnet"`; `_model` added to
  `__slots__`; in `start()` `--model sonnet` → `--model self._model`. Default
  unchanged — subclasses passing nothing keep current behaviour.
- Model aliases live as shared constants in `libs/services/claude_process_manager.py`
  (`MODEL_SONNET = "sonnet"`, `MODEL_OPUS = "opus"`) — no magic strings; reusable by
  qa/potential/future projects.
- New marker subclass `TreatmentNormalizerProcessManager(ClaudeProcessManager)` +
  `TreatmentNormalizerProvider` (APP scope, `model=MODEL_OPUS`, same
  `cwd = settings.potential_normalizer_project_path` — same rules/prompt, only the
  model differs). File: `potential/providers/normalizer.py` (next to the existing
  one). Auto-discovery picks it up with no main.py edits.
- The two treatment flows switch the injection `NormalizerProcessManager` →
  `TreatmentNormalizerProcessManager` in `stage1_input` and `stage1_confirm`. The
  helpers `start_cli_normalization` / `handle_confirm_callback` are model-agnostic —
  unchanged.

Rejected: "single manager, model as a `send` param + restart on switch" — the
process would thrash between flows. Two managers are cleaner.

**INVARIANT: only the model changes, data behaviour is untouched.**
- `verdict_treatment`: if active treatment exists → new input **supplements** it
  (merge mode: `existing_text`, prompt "ДЕЙСТВИЕ: дополнение лечения / ТЕКУЩЕЕ
  ЛЕЧЕНИЕ / НОВЫЙ ВВОД", `prompt_treatment_supplement()`). Kept as is.
- `treatment_prolong`: **fully overwrites** treatment (manager sees "⛔ Лечение
  будет перезаписано", new text without the old). Kept as is.
- Prompts, `existing_text` merge, `event_context`, service write methods — NOT
  changed. The edit is strictly `NormalizerProcessManager` →
  `TreatmentNormalizerProcessManager` in the injection.

### 3.2 kill-on-terminal — 4 central points, 0 edits in 21 flows

1. **First input of a flow** (in `start_cli_normalization`, the "not a correction"
   branch) → `await process_manager.stop(tid)` before launching the task →
   guaranteed fresh session. On corrections within a flow the process is NOT touched
   (kept warm).
2. **Confirm** (at the very end of `handle_confirm_callback`) →
   `process_manager.stop_background(tid)`. CRITICAL: kill ONLY after the process has
   produced both `full_ru` (normalization) and `full_uz` (translation at confirm)
   and they have reached the card/DB. No data loss.
3. **Error** (error branches in `_normalization_task` and `handle_confirm_callback`)
   → `process_manager.stop_background(tid)`.
4. **Cancel** → new middleware `libs/middleware/dialog/normalizer_kill.py` catches
   the `fls:cancel` callback of any flow and kills the process on **both** managers
   (`stop_background` on a non-existent process is a no-op; a trainee is in one flow
   at a time, so at most one is alive). The middleware is **generic** — constructed
   with a tuple of manager types to stop, resolved from `data["dishka_container"]`
   (so qa or any project can reuse it with its own manager set). Registered via
   `parent.callback_query.middleware(...)` in `register_all`.

Result: no "straggler" (lingering process) — cancel kills immediately; context is
always clean (fresh start on first input).

### 3.3 Reset flow-scratch FSM keys on entry (correctness, found in review)

`last_normalized_text` / `correction_count` / `cli_msg_ids` are NOT reset on flow
entry. After a cancel (`set_state(None)` preserves data) they leak into the next
flow → `start_cli_normalization` mistakes the first input for a "correction" with
stale text. This is a latent bug today AND it breaks point 3.2.1's "fresh start =
empty `last_normalized`". Fix centrally: clear these three keys in `_on_entry`
(`libs/flows/text_input_llm.py`). One place, fixes both.

### 3.4 Error standard + cleanup

- **Cleanup (the "normalization error" moment):** `text_input_cli.py:194` —
  `cli_msg_ids=[err_msg.message_id]` → append instead of overwrite (keep prior ids,
  add the banner). Then "Cancel" removes the original input too. The translation-
  error path (`:341`) already deletes old messages before the banner — NOT touched.
- **Messages after an error:** already blocked by the content filter (`block_rule`
  on `waiting_llm_review`) and auto-deleted after 3 s — behaviour kept.
- **Classifier + severity:** `classify_error` returns (text, category, severity);
  the caller logs `logger.error` (severity=serious → topic) or `logger.warning`
  (transient → no topic). Matrix in §5.

## 4. File map

| File | Change |
|---|---|
| `libs/services/claude_process_manager.py` | `model` in `__init__`+`__slots__`; `MODEL_SONNET`/`MODEL_OPUS` constants; `--model self._model`; `claude_process_started` logs `model`; `normalizer_process_killed` event |
| `potential/providers/normalizer.py` | `TreatmentNormalizerProcessManager` + `TreatmentNormalizerProvider(model=MODEL_OPUS)` |
| `potential/.../track_b/verdict_treatment_flow.py` | injection → `TreatmentNormalizerProcessManager` (stage1_input, stage1_confirm) |
| `potential/.../track_b/treatment_prolong_flow.py` | same |
| `libs/flows/text_input_llm.py` | `_on_entry` resets `last_normalized_text` / `correction_count` / `cli_msg_ids` |
| `libs/flows/text_input_cli.py` | kill on first input (1), on confirm (2), in error branches (3); fix `:194` to append; call the new classifier+severity |
| `libs/templates/claude_streaming.py` | new texts: auth, Agent SDK limit; `classify_error` → (text, category, severity) |
| `libs/middleware/dialog/normalizer_kill.py` | generic cancel-kill middleware (on `fls:cancel`, kills given manager types) |
| `potential/.../handlers/__init__.py` | register cancel-kill middleware in `register_all` with both potential managers |
| `tests/...` | see §6 |
| `docs/potential/system/normalizer/*` | system spec: Opus model for treatment, "1 flow = 1 session" lifecycle, kill points, error matrix |
| `docs/potential/llm-normalization.md` | one sentence: treatment is handled by a stronger model |

## 5. Error matrix (APPROVED)

6 categories (currently 3). Severity drives routing: **transient** →
`logger.warning`, banner to user, NO topic; **serious** → `logger.error` → error
topic. **Topic: #2, #4, #5, #6. No topic: #1, #3.**

| # | Category | Detect (substrings) | RU text (final) | Severity / topic |
|---|---|---|---|---|
| 1 | Server overloaded | `overloaded`/`503`/`529` | ⚠️ Сервер временно недоступен.\nПопробуйте через пару минут. | transient — NO |
| 2 | Timeout (60 s silence) | `timeout` | ⚠️ Claude не ответил.\nПопробуйте ещё раз. | serious — YES (anomaly) |
| 3 | Rate limit | `rate`/`limit` (not `usage`/`credit`) | ⚠️ Лимит запросов исчерпан.\nПопробуйте позже. | transient — NO |
| 4 | Agent SDK credit limit | `credit`/`usage limit` | ⚠️ Дневной лимит исчерпан.\nСообщите разработчику. | serious — YES |
| 5 | Authorization | `auth`/`credential`/`api key`/`oauth` | ⚠️ Сбой доступа.\nСообщите разработчику. | serious — YES |
| 6 | Crash / empty / unknown | else | ⚠️ Сервер временно недоступен.\nПопробуйте через пару минут. | serious — YES |

**Classifier evaluation order (substrings overlap):** #5 (auth) → #4
(`credit`/`usage limit`) → #1 (`overloaded`/`503`/`529`) → #2 (`timeout`) → #3
(`rate`/`limit`) → else #6. So "usage limit" goes to #4 not #3, and auth is not
captured by anything generic.

Changes vs current: #3 drops the arbitrary "15 minutes" → "later"; #4 and #5 are new
texts (previously masked as #1); severity routing is new (today everything,
including transient, is forwarded). All texts are `_t(ru, uz)` — add UZ branches +
test on implementation.

## 5a. Logging (mandatory per `.claude/rules/logging.md`)

- New event `normalizer_process_killed` with fields `tid`, `model`, `reason` =
  `fresh_start` / `confirm` / `cancel` / `error`. INFO.
- `claude_process_started` — add `model` (sonnet/opus).
- Error event (`normalizer_claude_error` and the confirm-path analogue) — add
  `category` (#1–#6) and `severity` (`transient`/`serious`). Level routing:
  `serious` → `logger.error` (→ topic), `transient` → `logger.warning` (no topic).
- Registry `docs/potential/logging-events.md` — add `normalizer_process_killed` and
  the updated `claude_process_started`.

## 5b. Explicitly NOT in this phase

- No migrations / DB changes.
- `mock_server` untouched — the second manager adds no Telegram methods.
- `_STREAM_TIMEOUT` stays 60 s.
- Data behaviour (supplement/overwrite), prompts, `event_context` — unchanged.

## 6. Tests

- **unit** `test_claude_process_manager.py`: `start()` injects `--model` from the
  constructor (sonnet by default, opus in the subclass); `stop` kills.
- **unit** `test_text_input_cli.py`: first input → `stop` of the old process;
  confirm/error → `stop_background`; correction does NOT kill; fix `:194` — banner
  appended, input preserved in `cli_msg_ids`.
- **unit** `test_text_input_llm.py`: `_on_entry` clears `last_normalized_text` /
  `correction_count` / `cli_msg_ids`.
- **unit** classifier: each category → correct (text, category, severity); UZ branch.
- **middleware** test (`normalizer_kill.py`): `fls:cancel` → `stop_background` on
  all given manager types; other callbacks untouched; generic over manager types.
- **e2e** `tests/mock_server/e2e_harness.py:119`: add a
  `TreatmentNormalizerProcessManager` mock; test that treatment pulls the opus
  manager.
- **drift-lock 1 (severity → topic):** serious (#2,#4,#5,#6) → `logger.error`,
  transient (#1,#3) → `logger.warning`.
- **drift-lock 2 (opus only in treatment):** source grep — injection of
  `TreatmentNormalizerProcessManager` appears ONLY in `verdict_treatment_flow.py`
  and `treatment_prolong_flow.py`; all other flows use `NormalizerProcessManager`.
- **kill-point log:** `normalizer_process_killed` is emitted for all four `reason`
  values (fresh_start/confirm/cancel/error).

## 7. Pre-mortem

- **Cold start every flow** (due to kill) — known ~60-63 s cold `claude -p` issue.
  User decision: do not raise the timeout (tasks are short). If false timeouts
  appear in prod — revisit `_STREAM_TIMEOUT`.
- **Two processes per trainee** during active work — no: kill-on-terminal +
  events_isolation → at most one alive.
- **Stale scratch keys** after cancel — fixed by §3.3 (`_on_entry` reset).
- **`block_rule` already on `waiting_llm_review`** — post-error messages do not pile
  up.
- **QA unaffected** — `qa_provider` builds `ClaudeProcessManager` with no `model` →
  default sonnet; distinct DI types → no collision.

## 8. Out of scope

- Returning to the API (temperature=0) for determinism — separate discussion.
- Opus for non-treatment flows.
- Changing `_STREAM_TIMEOUT`.

## 9. Spec (both drafted; finalized as the last Execute task)

- **Manager** `docs/potential/llm-normalization.md`: one sentence — "treatment
  decisions are handled by a stronger model; higher accuracy, slightly longer
  response". No technical detail, no model/file names.
- **System** `docs/potential/system/normalizer/`: model per flow (Opus:
  verdict_treatment, treatment_prolong; Sonnet: rest); "1 flow = 1 session"
  lifecycle, 4 kill points; error matrix (category → text → severity → topic);
  `_on_entry` scratch-key reset; `cli_msg_ids` overwrite fix on normalization error.
