# Normalizer — Model per Flow, Process Lifecycle & Error Matrix

Technical reference for the CLI-normalization process lifecycle, model routing,
and error classification. Engine: `potential/flows/text_input_cli.py` +
`libs/llm/engine/claude_process_manager.py` (Agent SDK `query()` since the
2026-06-10 claude-sdk-memory phase).

## Model per flow

Two `ClaudeProcessManager` subclasses, each its own APP-scope provider
(`potential/providers/normalizer.py`, auto-discovered):

| Manager | Model alias | Used by |
|---|---|---|
| `NormalizerProcessManager` | `opus` | every text-input flow except the two below |
| `TreatmentNormalizerProcessManager` | `opus` | `verdict_treatment_flow.py` + `treatment_prolong_flow.py` only (injected in `stage1_input` + `stage1_confirm`) |

Since fix-2b §4.1 (owner 2026-07-07) ALL normalization ran on Sonnet 5 (QA
alone stayed Opus) — **superseded 2026-07-27 (`77a5e772`): every brain surface
runs Opus 5; the Конвейер-5 bake-off is the final pre-prod check** — the two classes survive only as separate Dishka DI keys
(separate APP-scope instances, enumerable by `NormalizerKillMiddleware`).
**Conveyor-1b:** both providers now build their manager from a `SurfaceConfig`
via `build_normalizer_config` (surfaces `MANAGER_ANALYSES` / `TREATMENT`,
registered idempotently on resolve); the two Dishka keys and the shared `"norm"`
memory namespace are UNCHANGED — only the construction path moved onto the
registry (fix-2b flipped the model Opus→Sonnet 5 inside the builder;
2026-07-27 flipped it back — the builder passes `MODEL_OPUS`). The alias is
`opus` (always the latest Opus, not pinned to a dated id); model selection
is a constructor arg on
`ClaudeProcessManager` mapped onto `ClaudeAgentOptions.model`. **Only the DI
key differs** — cwd, rules, prompt, supplement-vs-overwrite merge logic,
`existing_text`, `event_context`, session-store surface (`norm`, shared — one
memory per manager-person), and every service write method are identical.
Drift-lock: `FromDishka[TreatmentNormalizerProcessManager]` appears ONLY in the
two treatment flow files
(`tests/.../track_b/test_treatment_opus_injection_driftlock.py`).
The QA assistant wires its own `ClaudeProcessManager` (default `sonnet`,
`tools="Skill"`, surface `qa`) in `qa/providers/qa_provider.py`.

**CALENDAR strip + weekday seatbelt (ф6 T13).** The first-input prompt of both
producer surfaces carries a two-week `CALENDAR:` strip (`apps/potential/common/calendar_strip.py::calendar_strip`, clock = `business_today()`) so the model resolves a named weekday by LOOKUP on the grid, not arithmetic — wired into `producer_dialog._first_turn_prompt` (replacing the bare `TODAY:` line) and `text_input_cli._build_normalizer_prompt` (first-input branch only; corrections stay lean). Deterministic seatbelt: `producer_dialog.on_confirm` runs `weekday_mismatch(last_input_text, FACTS.appointment_date)` before committing — the ✅ is refused ONLY when every weekday the text names clashes with the picked date; a text also naming the RIGHT day passes (live 2026-08-01: any-clash flagging looped forever — the press re-reads the same text, so «one extra confirm turn» never terminated). A refusal feeds a `SEATBELT:` directive back and re-presents the confirm (`facts_weekday_refused`).

## Process-per-question — no warm process, one explicit kill point

`send()` drives SDK `query()`: ONE CLI subprocess per question, reaped in the
SDK's `finally` when the stream ends (success, error, idle timeout, or
cancellation via the `aclosing` chain). Context bleed between flows is
structurally impossible — continuity within a flow is the SDK session memory
(Redis transcript + `resume`), deleted at the design §2.3 boundaries.

The only surviving explicit kill is the Cancel safety net:
`NormalizerKillMiddleware` (`potential/middleware/normalizer_kill.py`) on
`fls:cancel`, registered on the pipeline parent router. Generic over a tuple of
manager types; resolves each from `data["dishka_container"]`, calls
`stop_background(tid, reason="cancel")` (emits `normalizer_process_killed`) AND
`clear_memory(tid)` so the cancelled note's session memory cannot leak into the
next normalization. Redis/connection failures inside that housekeeping are
caught and logged (`normalizer_cancel_kill_failed`) — the manager's Cancel
handler ALWAYS still runs; leftover memory expires by TTL and the next entry
catch-all clears it. The historical `fresh_start` / `confirm` / `error` kill
reasons are gone — those boundaries now delete MEMORY, not processes
(`leave_claude_surface` on fresh entry, `clear_memory` at the confirm boundary).

Drift-locks: `tests/potential/flows/test_normalizer_lifecycle_driftlock.py`
(kill-middleware wiring, no deliberate kills in the flow, error routing) and
`tests/potential/middleware/test_normalizer_kill.py`.

## `_on_entry` scratch reset

`libs/flows/text_input_llm.py::_on_entry` clears `last_normalized_text` (→ `""`),
`correction_count` (→ `0`), and `cli_msg_ids` (→ `[]`) on flow entry. After a
cancel, `set_state(None)` preserves FSM data; without this reset the next flow's
first input would be mistaken for a "correction" of stale text. The empty
`last_normalized_text` is also the entry catch-all trigger in
`start_cli_normalization` — a fresh flow runs `leave_claude_surface` (cancel
stray runner, reap orphan process, delete SDK session memory). Safe for every
flow on this router: non-CLI flows re-populate `cli_msg_ids` /
`correction_count` during their own input handling, after this entry reset.

## `cli_msg_ids` on error

- **Normalization error** (`_normalization_task`): the banner message id is
  APPENDED to `cli_msg_ids` (`cli_msg_ids.append(...)`), preserving the
  manager's original input ids so a later Cancel deletes them too.
- **Translation error** (`handle_confirm_callback` → `_confirm_callback_body`):
  the old messages are deleted first (`bot.delete_messages`, suppressing
  `TelegramBadRequest` / `TelegramNotFound` / `TelegramRetryAfter` so a flood
  blip can't kill the recovery banner), then `cli_msg_ids` is overwritten with
  just the banner id — overwrite is correct because the prior ids are already
  gone. The branch fires on an explicit `error` event AND on an **empty**
  translation (`not translated`) — an empty result routes to the error topic
  like every category (#6 `unknown`), never saved as a blank field; this
  mirrors `_normalization_task`'s `not final_text` guard. The session memory is
  NOT cleared — the manager retries by WRITING (fix-5 T6b: the restored review
  state accepts typed text) and the dialog context survives.
- **Unexpected raise in the confirm/translate window**: the last-resort guard
  in `handle_confirm_callback` logs `normalizer_confirm_failed`, restores the
  flow's `pre_confirm_state`, and appends a recoverable banner — the manager is
  never stranded in `waiting_translation` (no cancel handler there).

## Error matrix

`ClaudeBannerTemplates.classify_error(text) -> ClassifiedError` in
`libs/templates/claude_banners.py`. `ClassifiedError` stores only `category`;
`text` is a property DERIVED from it via the `_BANNER_BY_CATEGORY` table, so a
wrong text↔category pairing is unrepresentable. The former transient/serious
severity split is DELETED (2026-06-10 design §2.5): **EVERY category routes to `logger.error` → the Telegram error
topic** through the single choke point `log_claude_error(...)`; `category`
stays as a log field. The user-facing banner comes from
`classified.banner_or(<surface fallback>)`: `unknown` shows the surface's own
«could not …» wording, every other category shows its shared banner. Both
surfaces (normalizer + QA assistant) use `banner_or`.

Classifier evaluation order (substrings overlap): **#5 → #4 → #1 → #2 → #3 → #6**.
Bare `limit` / bare `rate` (e.g. "buffer limit exceeded") is NOT a rate limit —
falls to #6 `unknown` → the surface's own fallback via `banner_or`.

| # | Category | Detect substrings | Banner (English meaning) | Keyboard (normalizer) |
|---|---|---|---|---|
| 1 | `server_overloaded` | `overloaded` / `503` / `529` | server temporarily unavailable, try in a couple of minutes | `[◀]` |
| 2 | `timeout` | `timeout` | Claude did not answer, try again | `[◀]` |
| 3 | `rate_limit` | `rate limit` / `rate_limit` / `ratelimit` / `429` | request limit reached, try later | `[◀]` |
| 4 | `credit_limit` | `credit` / `usage limit` | daily limit reached, tell the developer | `[◀]` |
| 5 | `auth` | `auth` / `credential` / `api key` / `oauth` | access failure, tell the developer | `[◀]` |
| 6 | `unknown` | else | the SURFACE's own fallback via `banner_or` | `[◀]` |

Each banner is a `_t(ru, uz)` pair in `claude_banners.py` (canonical RU/UZ
strings live in the manager spec's "All strings" table). fix-5 T6b: EVERY
category's banner carries `[◀ Отмена]` only — the manager retries a recoverable
error by WRITING (the review state accepts typed text; session memory intact),
while fatal categories (`credit_limit`, `auth` — `_FATAL_CATEGORIES` in
`text_input_cli.py`, kept as the semantic split even though the keyboards now
coincide) have nothing to retry. The per-read idle deadline is
`_STREAM_IDLE_TIMEOUT = 120 s` (kills the stream, yields the literal `timeout`
error text that classifies to #2). The QA assistant has no buttons — banner
text instead of the answer; the next question just types away.
