# Claude CLI rework — process-per-question + Opus 4.8 + Redis-memory + one-message + idle-timeout — design (2026-06-09)

Self-contained design for ONE phase. **Scope:** the bot drives Claude through the
**Claude Code CLI** (`claude -p`), not the HTTP API. Two surfaces use it — the QA
assistant (`qa/`) and the потенциальные text normalizer (`potential/`, two model
tiers) — through a shared engine in `libs/`. Today both occasionally **wedge**: an
answer flashes and vanishes, then every next message hits a permanent "wait, Claude
is answering" stub. This phase fixes the wedge at the root, moves all normalization
to Opus 4.8, replaces token-streaming with a single formatted message, and untangles
the shared engine from the normalizer feature.

**Supersedes** `docs/plans/2026-06-03-qa-assistant-stream-timeout-design.md` (+ its
plan) — that design kept streaming, kept one long-lived process, and added
`effort=low` for QA. This phase reverses all three. The old design + plan are
DELETED; its backlog row is replaced.

---

## 1. Problem (evidence + root cause)

Three failures stack into the symptom managers see (ask Q1 → works; ask Q2 → answer
flashes then disappears; afterwards every message → "подождите, Claude отвечает"
forever):

1. **Claude Code stdin-hang (#3187).** The shared `ClaudeProcessManager` keeps ONE
   long-lived `claude -p` per user and feeds each new question into its stdin
   (`libs/services/claude_process_manager.py:204-217`). Claude Code has a known,
   open bug: with `stream-json` stdin, the first message is answered but the
   **second message makes the process freeze silently** (no output, no error) —
   GitHub anthropics/claude-code #3187. The normalizer hits the same on its 2nd
   correction (warm-process reuse, `text_input_cli.py:125-132`).
2. **Answer "disappears".** The answer streams into a Telegram **draft**
   (`send_message_draft`), then the `finally` clears that draft with a zero-width
   space (`claude_streaming.py:116-119`), and the real message is sent separately —
   but only if FSM state is still `waiting_response` (`qa/.../handler.py:57-59`). If
   the process froze or state changed, the draft is wiped and no real message is
   ever sent.
3. **Permanent stub.** The "busy" lock is the `waiting_response` content-filter rule
   (`qa/.../handlers/__init__.py`). State is reset to `waiting_question` **only on
   the happy path** (`handler.py:65`). The silent early-return (`:59`) and any
   exception leave the lock stuck — and log NOTHING, which is why these never
   reached the error topic.

**Cost note (subscription, not API):** prod runs the CLI under a Max 20x
subscription (OAuth creds in the claude-auth volume, `CLAUDE_CONFIG_DIR`). Tokens are
NOT billed per-token; the constraint is **quota** (weekly "All models" + session).
Current weekly usage ~5% — ample headroom for moving all normalization to Opus.
⚠️ From 2026-06-15 `claude -p` draws from a separate monthly "Agent SDK" credit pool
(verify the new Usage line post-15th).

## 2. Decision — the new architecture

### 2.1 Process-per-question (kills #3187 + the wedge)
Stop holding a long-lived process. **Each question spawns a fresh `claude -p`, reads
its stdout to completion, the process exits.** No 2nd stdin message → #3187 cannot
occur. The process lifetime == the request, so the "busy" lock is self-healing
(see 2.5). Applies to BOTH surfaces and BOTH normalizer tiers.

### 2.2 Memory in Redis, NOT Claude's disk sessions (no `--resume`)
We do NOT use `--resume`. Claude Code's on-disk session store (`~/.claude/projects/
*.jsonl`) is cleaned by `cleanupPeriodDays`, which has multiple open cleanup bugs
(#62272, #59248, #23710) → unreliable, leaves orphaned files. Instead we keep the
conversation in **Redis** (which we already use, has TTL, and we already clear at
flow boundaries) and **feed the accumulated history into the prompt of each fresh
process**. Zero disk, nothing to sweep.

- **Assistant:** store the FULL visit history as `(question, answer)` pairs in
  `RedisQASession` (today it stores only msg-ids). Feed all pairs into each new
  prompt. Soft cap ~20 pairs / ~6000 chars (marathon guard). Cleared on tab-leave
  (existing `cleanup()`) + trimmed by the cap.
- **Normalizer:** the full correction dialog goes into the prompt (today it carries
  only `last_normalized_text` — we expand to the full chronology so the model sees
  how the text evolved), BUT with an explicit **"current text to edit = this"**
  anchor at the end so it can never resurrect an old wrong draft into a clinical
  record. Soft cap ~8 steps / ~3500 chars. Cleared on flow end (successful save
  after calendar, OR cancel on any button) + reset at a new normalization start.

### 2.3 One final message, no streaming draft
Remove token-streaming and the draft surface entirely. While Claude works, show a
**waiting animation on a normal placeholder message**; when the answer is ready,
**replace the placeholder with one formatted message** (Markdown→HTML, bold/italic
as today). One surface → nothing to "disappear". Over-4096 answers are already split
by paragraph in `send_llm_text` (`libs/telegram/llm_message.py`) — unchanged.

### 2.4 Waiting animation (shared, ~1.5 s cadence)
Reuse `libs/templates/waiting_phrases.py` **unchanged and shared** by both surfaces
(random, bilingual). The animation edits the placeholder message with a new random
phrase **~every 1.5 s** (the safe `editMessageText` rate — replaces the old draft
that could update faster). Each phrase's emoji (🔍/🧠/🍳…) is the "thinking icon".
On answer-ready the placeholder is edited into the final answer; on error it is
edited/replaced into the banner. Same look-and-feel as the current treatment
(`waiting_animation`), just on an editable message instead of a draft.

### 2.5 Self-healing lock
"Busy" stays the **FSM state** (`waiting_response` / `waiting_normalizing`) set
SYNCHRONOUSLY in the handler before the background task spawns — this is what the
content-filter blocks on, and setting it synchronously avoids a spawn-race (a pure
`is_alive` check would read false in the window between "message accepted" and
"process spawned", letting two answers start). The fix is two-fold:
1. **Always reset in `finally`** — success, error, crash, idle-kill all free the lock
   (the assistant lacks this today; the normalizer already transitions out of busy
   BEFORE sending its banner/card per "Bug 8 + C1" — we keep that discipline).
2. **Self-heal a stranded flag** — when a new message arrives and the FSM says busy
   but there is NO live process AND NO pending runner task for this tid, treat it as
   free (the stored flag lost sync — recover instead of blocking forever).
The normalizer already keeps its 20×3 busy/review/input state machine (drift-lock 60)
— unchanged; we only add the `finally` guarantee and the self-heal sanity check.

### 2.6 Idle-timeout 120 s (replaces the whole-answer 60 s)
`_STREAM_TIMEOUT=60` today wraps the WHOLE answer (`claude_process_manager.py:224`) —
it cuts a long-but-healthy Opus answer. Replace with a **per-read idle deadline**:
`await asyncio.wait_for(proc.stdout.readline(), 120)`. Each line resets the window;
fires ONLY on real silence. On fire: **kill the process → reset busy → send the
bilingual banner → log to the error topic.** 120 s covers Opus thinking before its
first token; with process-per-question real hangs are nearly gone, so this is a
last-resort safety net.

### 2.7 All normalization → Opus 4.8
`NormalizerProvider` switches the regular normalizer to `model=MODEL_OPUS` (the
treatment tier is already Opus). The CLI alias `opus` resolves to current Opus =
**4.8**; no model-string change needed. We do NOT set `CLAUDE_CODE_EFFORT_LEVEL` for
normalizers — default (high) is the quality we want; `low` would defeat the reason
for Opus. (The old design's `effort=low` for QA is dropped — speed now comes from
the simpler engine, not from cutting thinking.)

### 2.8 Two surface-specific banners
Keep the shared infra banners (overload/rate/auth/credit) in `libs`. Split the
generic "couldn't answer" banner per surface:
- **Normalizer** (has a Cancel button): RU «⚠️ Не получилось обработать. Попробуйте
  ещё раз или нажмите «Отмена».» / UZ «⚠️ Qayta ishlab bo'lmadi. Qaytadan urinib
  ko'ring yoki «Bekor qilish» tugmasini bosing.»
- **Assistant** (just re-ask): RU «⚠️ Не получилось ответить. Задайте вопрос ещё
  раз.» / UZ «⚠️ Javob berib bo'lmadi. Savolni qaytadan yuboring.»

### 2.9 Answer-length guidance (prompt, not a hard cap)
In the manager-language. Assistant `CLAUDE.md`: normal 5–8 sentences; "расскажи
подробно" → up to ~20–25 sentences in short bullets, may split into 2 messages.
Normalizer stays terse (a clinical note). Phrased in **sentences, not tokens** (the
model can't count its own tokens; sentence guidance holds far better). The 4096-split
is the hard backstop.

### 2.10 Split the engine from the normalizer feature
- **Engine stays shared in `libs/`** — used by all three consumers (QA + 2
  normalizers): `claude_process_manager.py`, the run-once helper, the infra banners,
  and `FlowStepCb`/`FlowStepAction` (the latter because `libs/flows/date_picker.py`
  + `preconfirm.py` depend on it, and **libs MUST NOT import from `potential`**).
- **Normalizer feature moves to `potential/`** — `libs/flows/text_input_cli.py` →
  `potential/flows/text_input_cli.py` (+ the normalizer-only middleware
  `libs/middleware/dialog/normalizer_kill.py` → `potential/`), so future
  normalizer-only edits never touch libs or the assistant.
- **Renames** (no streaming any more): `libs/services/claude_streaming.py` →
  `claude_runner.py`; `libs/templates/claude_streaming.py` → `claude_banners.py`.
  `claude_process_manager.py` and `waiting_phrases.py` keep their names.

**Explicitly OUT of scope** (a later phase, not a "future" backlog item here): the
`❓`-clarification keyboard gaining «Исправить» (today only «Отмена»). Not needed for
the wedge fix and not done now.

## 3. File map

| File | Change |
|---|---|
| `libs/services/claude_process_manager.py` | process-per-question (`send()` spawns→reads→exits; drop warm-reuse + most `stop*` bookkeeping, keep idle-kill + shutdown cleanup); `_STREAM_TIMEOUT 60`→idle `_STREAM_IDLE_TIMEOUT 120` via per-read `wait_for(readline())`; kill+log on idle; `model=opus` honoured (2.1, 2.6, 2.7) |
| `libs/services/claude_streaming.py` → **`libs/services/claude_runner.py`** | rename; rewrite `stream_to_draft`→`run_once(...) -> (text, error)`: run process + animate placeholder via `editMessageText` (~1.5 s) + return final text/error; drop draft API; `_pending` set→`dict[tid, Task]` for per-tid cancel; add shared `leave_claude_surface(tid, managers, clear_memory)` cleanup helper (2.3, 2.4, 4.1) |
| `libs/templates/claude_streaming.py` → **`libs/templates/claude_banners.py`** | rename; keep shared infra banners + `classify_error`; the two surface-specific "couldn't answer" banners live in their own surfaces' templates (2.8) |
| cleanup call sites — QA tab enter/leave, normalizer entry (`start_cli_normalization`) + Cancel/save, and the call_bot `/start` onboarding | wire `leave_claude_surface` at each: entry = clean slate, exit = hygiene, `/start` = clean BOTH surfaces. **Confirm the `/start` call site at plan** — it already drains trainee state; add the claude cleanup there (4.1) |
| `libs/templates/waiting_phrases.py` | unchanged, shared by both (2.4) |
| `libs/flows/text_input_cli.py` → **`potential/flows/text_input_cli.py`** | move; rewire to `run_once`; full-history prompt + current-text anchor; Redis-history clear boundaries; normalizer banner (2.2, 2.8); update ~7 consumer imports |
| `libs/middleware/dialog/normalizer_kill.py` → **`potential/middleware/normalizer_kill.py`** | move (normalizer-only); update wiring import |
| `qa/features/qa_assistant/handlers/handler.py` | rewrite: `run_once`, single message, `finally` state-reset, self-healing busy (FSM flag + liveness self-heal per §2.5), banner, Redis history feed (2.1, 2.3, 2.5) |
| `qa/repositories/redis_qa_session.py` | store `(question, answer)` history pairs + soft cap; clear on tab-leave (2.2) |
| `qa/providers/qa_provider.py` | UNCHANGED — already `tools="Skill", max_turns=None`; process-per-question is engine-level. The old design's `effort=low`/`max_turns=4` were never applied, so nothing to revert. |
| `potential/providers/normalizer.py` | regular normalizer `model=MODEL_OPUS` (2.7) |
| `potential/features/potential_pipeline/handlers/**` (~7) | update `text_input_cli` import path (2.10) |

## 3.1 Old code to DELETE (dead after the rework — don't forget)

Line numbers are point-in-time hints; the plan pins exact ranges.

| Dead code | Where | Why dead |
|---|---|---|
| `bot.send_message_draft` — all 5 calls | `claude_streaming.py:38,93,116,127`; `text_input_cli.py:363` | no draft surface any more |
| `stream_to_draft` | `claude_streaming.py:47-134` | replaced by `run_once` |
| `waiting_animation` (draft version) | `claude_streaming.py:32-44` | rewritten to edit a placeholder message |
| `_DRAFT_INTERVAL`, `_DRAFT_MIN_CHARS` | `claude_streaming.py:21-22` | draft-throttle constants, unused |
| `ClaudeStreamingTemplates.thinking_prefix()` («🤔 ») | `claude_streaming.py` templates:118 | only fed the deleted thinking-draft |
| whole-answer `asyncio.timeout(_STREAM_TIMEOUT)` block + `_STREAM_TIMEOUT` const | `claude_process_manager.py:18,224` | replaced by per-read idle deadline |
| per-token delta yields (`thinking += …; yield`, `answer += …; yield text`) in `send()` | `claude_process_manager.py:235-240` | `run_once` ignores deltas; keep only `answer` accumulation + the `retry`/`compacting`/`end`/`error` yields |
| warm-vs-cold prompt branch + `stop(reason="fresh_start")` | `text_input_cli.py:123-145` | no warm process; always build the full-history prompt; entry-cleanup clears Redis |
| translate-step draft animation (`draft_id`, `waiting_animation`, `send_message_draft("​")`) | `text_input_cli.py:337-363` | replaced by the placeholder edit |
| silent early-return `if current != waiting_response: return` | `qa/.../handler.py:57-59` | THE root of the permanent stub — removed; `finally` replaces it |
| scattered `stop_background(reason="confirm"/"error")` | `text_input_cli.py:214,381,423` | process exits per question; cleanup helper + idle-kill cover kills — keep only where an explicit immediate kill is still wanted |

KEPT (not dead): `fire_and_forget_stream` / `drain_pending_streams` stay (still need
fire-and-forget), but `_pending: set` → `dict[tid, Task]`. `drain_pending_streams` is
referenced by the mock client `_drain_all_renders` (`testing.md` §21) — keep it wired
under the new module name.

## 4. Memory model (Redis) — boundaries

| | Store | Feed | Soft cap | Cleared when |
|---|---|---|---|---|
| Assistant | `RedisQASession` `(q,a)` pairs | all pairs into each prompt | ~20 pairs / ~6000 chars | `leave_claude_surface` (§4.1) on tab-leave/entry/`/start` + cap trim + TTL |
| Normalizer | FSM data (RedisStorage) full dialog | full chronology + "current text = X" anchor | ~8 steps / ~3500 chars | `leave_claude_surface` (§4.1) on save-after-calendar / Cancel / new-normalization entry + cap trim + TTL |

State persistence rule (`.claude/rules/development-plan.md`): all per-session state
in Redis — satisfied (Redis history survives bot restart; only the OS process is
ephemeral, which is correct).

### 4.1 Unified catch-all cleanup (one helper, fires on entry AND every exit)
Today cleanup is fragmented and misses edge cases: `NormalizerKillMiddleware` fires
only on the `fls:cancel` button; `QATabService.cleanup()` only on QA-tab leave;
`/start` mid-run kills nothing. A user pressing `/start` while the assistant or a
normalizer is mid-answer leaves an orphan animation editing a placeholder and a
stuck lock.

ONE shared helper `leave_claude_surface(tid, managers, clear_memory)` does four
things (identical shape for both surfaces; only the managers + memory-clearer differ):
1. **Cancel the tid's in-flight runner task** (so a stray animation stops editing the
   placeholder after the user left).
2. **`stop_background(tid)` on the surface's process manager(s)** — a no-op (free) if
   no live process, per the existing `normalizer_kill` design.
3. **Clear the surface's Redis memory** (QA `(q,a)` pairs / normalizer FSM history).
4. **Reset FSM / busy state** to the surface's idle state.

Triggers:
- **On ENTRY (bulletproof safety net):** QA-tab enter + normalizer first input call
  the cleanup FIRST. However the previous visit ended (crash, `/start`, force-quit,
  tab-switch we failed to intercept), the next entry starts clean. This is the
  catch-all that does not depend on perfectly intercepting every exit.
- **On normal EXIT (immediate hygiene + free quota):** tab-leave, Cancel,
  save-after-calendar.
- **On `/start` MID-RUN (abnormal):** the global `/start` handler stops ALL claude
  managers for the tid + clears BOTH memories + cancels the in-flight task.
  `stop_background` being free on an absent process means `/start` can blindly clean
  both surfaces with zero cost.

`NormalizerKillMiddleware` (Cancel-button) is folded into / kept as a redundant
safety net for this helper. The in-flight task is tracked per-tid (extend the
existing `_pending` set in `claude_runner.py` to a `dict[tid, Task]`) so cleanup can
cancel exactly that user's task. With process-per-question the live-process window is
only the few seconds of an answer, so in practice cleanup mostly just clears Redis +
resets state; the process-kill + task-cancel matter for the `/start`-mid-answer race.

## 5. Error handling & banners (bilingual — MANDATORY)

- Every user-facing string via `libs.i18n._t(ru, uz)`; UZ taken verbatim from the
  rendering code, never invented (`.claude/rules/templates.md`). The two new banners
  (2.8) ship as `_t` pairs in their surface's templates.
- Banner severity routing is unchanged: `classify_error` → `timeout`/`unknown`/`auth`
  /`credit` = serious → `logger.error` → Telegram error topic; `overloaded`/`rate` =
  transient → `logger.warning` (`libs/templates/claude_banners.py`).
- **No silent dead-end** (`.claude/rules/error-handling.md` §3, `logging.md` §5):
  EVERY terminal path — idle-timeout, process crash, empty output, the assistant's
  former silent early-return — MUST (a) reply with a bilingual banner and (b) log at
  the right level. The silent `return` at `handler.py:59` is removed; a `finally`
  guarantees the lock is freed and the path is logged.

## 6. Logging (structlog — bilingual context, MANDATORY)

Per `.claude/rules/logging.md`: `module` tag (`assistant` for qa, `potential` for
normalizer), full untruncated user text, manager + contact attribution via
`BehaviourLogMiddleware` (inherited — handlers emit business events only),
`flow_run_id` per request, INFO-level behavioural capture.

Event registry updates (`docs/logging-events.md` + `docs/potential/system/logging-events.md`):
- Keep stable names: `claude_process_started`, `claude_process_stream_end`,
  `claude_process_stream_timeout` (meaning shifts to "idle window elapsed"; add
  `idle_s` field), `qa_answer_sent`, `qa_claude_error`, `normalizer_claude_error`.
- New/changed: `claude_process_finished` (process-per-question exit), and an explicit
  log on EVERY dead-end so the error topic is never blind (the old silent-return gap).
- "Bilingual logging" clarification: log EVENT NAMES stay snake_case English; the
  USER-FACING strings they reference (banners, answers, phrases) are RU/UZ via `_t`
  and are logged in full (PII allowed in log fields per `logging.md` §2, secrets
  never).

## 7. Timezone

No business-date logic here. The idle-timeout uses a monotonic loop deadline
(`asyncio.wait_for`), NOT a wall clock — no `now_tashkent()`/`business_today()`
needed, no `timezone.md` table row to add.

## 8. Specs to sync — manager + system PAIRS that 100% change

Per CLAUDE.md SPEC SYNC (two synced specs per feature; manager = clean prose + RU/UZ
tables, becomes a Skill; system = technical). FINAL task of Execute refreshes these
to match shipped code:

| Spec | Type | What changes |
|---|---|---|
| `docs/qa/assistant.md` | MANAGER (→Skill) | waiting animation (rotating phrases ~1.5 s), ONE formatted answer (no live typing), the new "couldn't answer — ask again" banner, answer-length behaviour (short vs detailed), memory = within-visit only (cleared on tab-leave). All on-screen RU/UZ strings in the «Все строки (RU / UZ)» table, UZ verbatim from code. |
| `docs/qa/system/assistant-claude.md` | SYSTEM (=qa-assistant `CLAUDE.md` source) | length guidance (5–8 / detailed ≤~25, in manager language); remove streaming-era wording; banner on dead-end. Stays English; Cyrillic only inside RU/UZ tables (drift-lock `tests/libs/docs/`). |
| `docs/qa/system/claude-code-errors-and-compaction.md` | SYSTEM — **MAJOR rewrite** | 395 lines of streaming-era scenarios (sendMessageDraft, thinking-deltas, #10 draft-HTML-fallback) → rewrite for: one placeholder message + animation, idle-timeout 120 s (not 60), kill-on-hang, process-per-question, dead-end-always-logged. **Fix the stale #9**: it documents "ответ обрезается до 4096 с ⚠️" but the code SPLITS by paragraph into multiple messages (`send_llm_text`) — correct the spec to "splits, never truncates". Keep #2 `api_retry` / #3 `compact_boundary` (still emitted; shown on the placeholder, not a draft). |
| `docs/potential/llm-normalization.md` | MANAGER (→Skill) | Opus 4.8 for all normalization; one message + animation; the normalizer banner with «Отмена»; memory across corrections within one normalization, cleared on save/cancel. RU/UZ table refreshed from code. |
| `docs/potential/system/llm-normalization.md` | SYSTEM | process-per-question, Redis full-history + current-text anchor, idle-timeout, file move to `potential/flows/text_input_cli.py` + middleware to `potential/`, model=opus (both tiers); update the Screens↔files table paths + rename `claude_streaming`→`claude_runner`/`claude_banners`. Keep the 20×3 busy-state machine + OUTPUT-LANGUAGE/translate-turn description. |
| `docs/potential/system/normalizer/potential-normalizer-claude.md` | SYSTEM (separate `potential-normalizer/` build) | one-line additions only: the normalizer reads the FULL correction history but edits the **"ТЕКУЩИЙ ТЕКСТ (правим его): …"** anchor (never an old draft); stay terse. Normally out-of-scope, but the anchor convention is the model's contract — minimal touch. |
| `docs/logging-events.md`, `docs/potential/system/logging-events.md` | SYSTEM | new/changed events from §6. |

**Skills regeneration (MANDATORY):** the manager specs above ARE the in-bot
assistant's Skills. `scripts/setup_qa_assistant.sh` copies each `docs/{call,potential}/*.md`
→ `qa-assistant/.claude/skills/<proj>-<base>/SKILL.md` (non-recursive; `system/` never
copied; `SKILL_PROJECTS=(call potential)`). After editing the manager specs, the
generator reproduces the skills on the next build — NO manual skill edits. `docs/qa/assistant.md`
is the assistant's own self-description, NOT a skill it reads — leave `SKILL_PROJECTS`
as is (the assistant must not read its own spec — avoids recursion).

**How to write the skills (English + RU/UZ table — MANDATORY):** manager specs are
ALL English prose + English mock-ups; EVERY on-screen RU/UZ string lives ONLY in the
per-skill «Все строки (RU / UZ)» table, UZ taken verbatim from the `_t(ru=…, uz=…)`
in the feature's templates (grep first — sourcing from code doubles as a drift audit).
Enforced by the drift-lock test in `tests/libs/docs/` (fails on Cyrillic outside the
RU/UZ tables). The two new banners and any new phrase strings must be added to the
matching tables in the same change.

## 8.1 Claude instruction `.md` files — English prose (MANDATORY)

Both surfaces' Claude instruction files must follow the project ENGLISH-SKILLS rule
(CLAUDE.md): ALL prose/instructions in English. Sources the build copies into the
model's `CLAUDE.md`:
- Assistant: `docs/qa/system/assistant-claude.md` → `qa-assistant/CLAUDE.md`.
- Normalizer: `docs/potential/system/normalizer/*.md` → `potential-normalizer/CLAUDE.md`.

**Audited current state:**
- `assistant-claude.md` — 15/51 Cyrillic lines: Russian SECTION HEADERS («Обзвон
  knowledge = Skills»…) + inline fallback PROSE. All of it is instruction → convert to
  English. The two RU/UZ refusal OUTPUT strings («Я отвечаю только про…» / UZ twin)
  move into a clearly-labeled bilingual strings block (the model emits the
  manager's-language form), never inline Russian prose.
- `potential-normalizer-claude.md` — 1 Cyrillic line (the forbidden-filler list
  "Готово/Принято/…"); the rest of the Russian lives in `*-glossary.md` /
  `*-examples.md` / `*-tracks.md`.

**CARVE-OUT — unavoidable RU/UZ DOMAIN DATA stays** (it is the language the model
operates on, not sloppy prose): the normalizer's medical glossary, the RU/UZ
input/output EXAMPLES, the exact Russian FILLER WORDS it must never output, and any
on-screen RU/UZ label the model must reproduce. These stay in clearly-labeled DATA
sections (glossary / examples / strings), isolated from the English instruction prose.
Forcing them to English would break medical normalization (the model processes
Russian/Uzbek clinical text).

**Rule of thumb:** instructions = English; data the model reads or emits = its native
RU/UZ, quarantined in labeled sections. Part of the spec-sync FINAL task. A drift-lock
(extend `tests/libs/docs/`) can assert no Russian outside the labeled data/strings
sections of these instruction files.

## 9. Shared-impact — `libs/` touches three consumers

`run_once` + the idle-timeout live in the shared engine and affect QA + both
normalizers. The idle-timeout is **strictly safer** for all (a slow-but-healthy
Opus run is no longer cut at 60 s). Process-per-question removes warm-reuse for all
three identically. The two normalizer providers differ only by `model`; nothing in
their flows relied on the 60 s ceiling.

## 10. Testing

- `tests/libs/services/test_claude_process_manager.py`: idle-timeout (drip lines with
  gaps < window, total > old 60 s → NO cut → end); silent past window → kill + error
  event + `idle_s`; process spawned per `send()` and exits; faked clock, no real
  sleep (`testing.md` §14).
- `tests/libs/services/test_claude_runner.py` (renamed): `run_once` animates the
  placeholder (mock `editMessageText`), returns `(text, error)`, no draft API call.
- `qa`: handler frees the lock in `finally` on every path (success/error/crash);
  single `send_llm_text`; Redis history fed + capped + cleared on tab-leave.
- `potential/flows`: full-history prompt + current-text anchor; clear on save/cancel;
  Opus model selected; import path updated; existing CONFIRM/CANCEL/EDIT handlers
  still wired (source-grep drift-lock unaffected).
- Banner RU/UZ branch tests via `_lang_var.set("uz")`.
- Docs drift-lock (`tests/libs/docs/`) green after spec edits.

## 11. Deploy notes

- All pure committed code/config (model alias, idle-timeout, Redis memory) → built
  into the image, identical on prod. The claude-auth volume + `CLAUDE_CONFIG_DIR`
  preserved (env merge if any extra_env is ever added — none needed now).
- Opus for all normalization raises weekly-quota draw; current ~5% leaves headroom.
- Post-2026-06-15: confirm the new "Agent SDK" Usage line has budget for the heavier
  Opus load.

## 12. Edge cases — does NOT break current behaviour

Reviewed against the live code + the three system specs:

1. **No hidden API normalizer.** `LLMNormalizer`/`AsyncAnthropic`/`normalize_bilingual`
   do NOT exist in prod code — ALL normalization is the CLI path. "All → Opus 4.8" is
   one provider line; no second path to update. (DI-rule #15's `ClaudeSonnet46LLMNormalizer`
   is stale/aspirational — note, not blocking.)
2. **Answer > 4096 with one placeholder.** `send_llm_text` splits by paragraph into
   N messages. The placeholder is ONE message → it cannot hold N chunks. Resolution:
   **delete the placeholder, then send all chunks fresh** (uniform, no "first-chunk-
   in-placeholder" special case); track every sent id for tab-leave deletion. The
   spec's old "truncate to 4096" (#9) is wrong and is corrected to "split".
3. **`api_retry` / `compact_boundary` still emitted.** `parse_stream_line` keeps
   handling them; `run_once` shows «⏳ Повторная попытка…» / «🔄 Контекст сжимается…»
   on the placeholder (not a draft). Compaction is now rare (fresh small-context
   process per question) but still handled.
4. **Normalizer translate-turn** (`handle_confirm_callback`) is a SEPARATE
   `send()` with a self-contained `TRANSLATE TO …` prompt — works fine as its own
   fresh process; it stays the one turn NOT prefixed with `OUTPUT-LANGUAGE`. The
   empty-translation guard + serious-severity log are kept.
5. **OUTPUT-LANGUAGE + UI-language placement** unchanged: the full history + the
   current-text anchor are prepended; the existing `OUTPUT-LANGUAGE: {current_lang()}`
   prefix and `handle_confirm_callback`'s `current_lang()` keying are untouched, so
   `full_ru`/`full_uz` placement does not regress.
6. **Clarification `❓`** → still returns to `waiting_input` with only «Отмена»; the
   manager's next message is a normal dialog turn now captured in the history.
   (Adding «Исправить» to `❓` is explicitly a LATER phase.)
7. **Treatment-merge** (active treatment + doctor verdict → MERGE) still works — it
   is a prompt instruction; full history + anchor only add context, the merge prompt
   is unchanged.
8. **Busy-state spam guard** (`waiting_normalizing`→`translation_in_progress`,
   `waiting_response`→block) stays — it is the intended "wait, answering" stub DURING
   real work; only the never-reset bug is fixed (§2.5). The 20×3=60 content-filter
   drift-lock count is unchanged.
9. **Orphan animation after an un-intercepted exit** (e.g. `/start` mid-answer before
   cleanup runs): the placeholder edit hits `TelegramBadRequest`/`TelegramNotFound`,
   already suppressed → harmless; the next entry-cleanup (§4.1) resets state. No
   stuck lock, no crash.
10. **Skills flow per question.** With process-per-question each follow-up re-runs
    specs-index→topic→answer from a fresh process (no warm "skill already open"
    memory) — slightly slower follow-ups, but correct (conversational continuity comes
    from the Redis history in the prompt, not from a warm process). Accepted trade
    (correctness > speed). The system prompt's `specs-index`-first flow is unchanged.
11. **`stop_all()` on shutdown / `events_isolation`** unchanged — still valid with
    short-lived processes.
12. **Bot restart mid-answer:** the OS process dies (fine — ephemeral), Redis history
    survives, the next message starts a fresh process with full context. State-
    persistence rule honoured.
13. **Placeholder send fails** (bot blocked / `TelegramForbiddenError` on the first
    `send_message`): abort the run, log at error, free the lock — never silently die.
14. **Redis history TTL.** The `(q,a)` pairs / normalizer dialog carry a TTL (match
    the FSM 7-day safety net) so an abandoned session expires even if no explicit
    cleanup ran — belt to the entry-cleanup's braces.
15. **Cap-trim drops WHOLE pairs.** The soft cap removes the oldest complete `(q,a)`
    pair(s), never half a pair, so the fed history stays coherent.
16. **Animation↔answer ordering.** On answer-ready: cancel the animation task FIRST,
    THEN delete the placeholder + send the final message(s) — a late animation edit
    racing the delete only hits a suppressed `TelegramBadRequest`.
17. **Cleanup enumerates ALL three managers.** `leave_claude_surface` / `/start`
    iterate the QA + Sonnet + Opus manager types (as `normalizer_kill` already does);
    `stop_background` on an absent process is free, so over-cleaning is safe.

## 13. Open / finalise at plan step

- Exact soft-cap numbers (assistant ~20 pairs/~6000 chars; normalizer ~8 steps/~3500
  chars) — confirm or tune.
- Animation cadence exact value (~1.5 s) vs `editMessageText` flood limits — confirm
  in the plan with the mock server.
- The exact `/start` call site to hook `leave_claude_surface` (it already drains
  trainee state in call_bot — find it at plan and add the claude cleanup).
- Redis history TTL value (lean: match the FSM 7-day safety net).
