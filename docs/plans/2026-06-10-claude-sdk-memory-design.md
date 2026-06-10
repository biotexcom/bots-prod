# Claude SDK Redis-memory + normalizer error/✏️ UX — design (2026-06-10)

Self-contained design for ONE phase. **Scope:** replace the hand-built Redis
`(question, answer)`-pair memory (shipped 2026-06-10 in the `claude-cli-rework`
phase) with **full-transcript memory via the official `claude-agent-sdk` +
a Redis `SessionStore`**, move the engine off hand-rolled subprocess/stream-json
parsing onto the SDK, and ship four owner UX decisions: retry button on error
banners, ALL Claude errors → error topic, two-phase waiting animation with
walking dots, and the uniform "✏️ to type" rule (including the ❓ clarification
screen). Two surfaces as before: QA assistant (`qa/`) + потенциальные normalizer
(`potential/`, two model tiers) through the shared engine in `libs/`.

**Builds on (KEEPS, does not redo)** the executed `claude-cli-rework` phase:
process-per-question, per-read idle-timeout 120 s, `claude_runner.run_once` +
placeholder animation, `claude_banners`, `leave_claude_surface` cleanup helper,
file moves/renames, self-healing busy lock. **Supersedes** ONLY its memory
mechanism (§2.2 of `docs/plans/2026-06-09-claude-cli-rework-design.md`): the
manual full-history prompt feeding is deleted; the «ТЕКУЩИЙ ТЕКСТ» anchor stays
as a cheap safety (see §2.1).

---

## 1. Problem / motivation (evidence)

1. **Prompt-fed memory is poor.** The shipped mechanism stores only `(q, a)`
   text pairs and re-feeds them into each fresh prompt. The model loses its
   tool context — which Skills it opened, what it read — so every assistant
   follow-up re-runs specs-index→skill from scratch (slower, more quota), and
   the normalizer model sees a reconstructed dialog, not its own turns.
2. **Owner decision:** memory must be FULL ("помнил какие скиллы читал"),
   without returning to a long-lived process (stdin-hang #3187) and without
   trusting Claude's on-disk sessions (`cleanupPeriodDays` bugs #23710 silent
   persistence-off at 0, #62272 over-deletion, #59248 silent sweep, #47038
   unbounded growth).
3. **Ecosystem research (2026-06-10, verified in repo code):** every
   production-grade wrapper (claude-code-telegram, claudecodeui,
   claude-code-webui, mpociot Slack bot, happy-cli, opcode) runs
   process-per-message + `resume`; none keeps a warm process. Anthropic's
   `claude-agent-sdk` 0.2.95 ships first-class `session_store`: every
   transcript entry is mirrored to an external store; on resume the SDK
   hydrates the transcript from the store into a temp `CLAUDE_CONFIG_DIR`
   (copying OAuth creds with `refreshToken` redacted so the parent's
   subscription creds can never be revoked) and rm-trees it after the
   subprocess exits. External store = source of truth; disk = ephemeral cache.
4. **Verified LIVE on dev (2026-06-10):** scratch venv, SDK 0.2.95, minimal
   Redis adapter (RPUSH/LRANGE). Turn 1 mirrored 27 transcript entries to
   Redis; local `.jsonl` DELETED; turn 2 `resume` answered from Redis-only
   memory («7421»); Max-subscription OAuth survived the temp config dir.
5. **Owner UX decisions (this conversation):** (a) on recoverable errors the
   manager must be able to retry in place — `[✏️ Исправить] [◀ Отмена]`;
   (b) ALL Claude errors go to the error topic (they are rare; fast reaction
   beats noise-filtering); (c) the waiting animation gets two honest phases
   («запускаюсь» → thinking phrases) with walking dots; (d) ONE rule
   everywhere: typing reaches the model ONLY after the bot asks for text —
   every other screen is buttons-only, including the ❓ clarification screen.

**Cost note:** subscription Max 20x, ~5 % weekly draw. Resume re-sends the
transcript each turn and a known CLI bug (#42338) often breaks the prompt
cache on resume — token draw per question rises. Acceptable headroom; verify
the separate "Agent SDK" usage pool after 2026-06-15 (carried over from the
previous design).

## 2. Decisions

### 2.1 Memory = `claude-agent-sdk` + `RedisSessionStore`
- New dependency `claude-agent-sdk` (pins/bundles its own CLI — see §13).
- New `libs/services/redis_session_store.py`: adapter implementing the SDK
  `SessionStore` protocol — `append(key, entries)` → `RPUSH` JSON lines,
  `load(key)` → `LRANGE` (None when empty). Key =
  `claude:tr:{project_key}:{session_id}:{subpath|-}`; TTL 7 d refreshed on
  append (matches the FSM safety net). `delete` implemented for explicit
  cleanup.
- Per-surface session pointer `claude:sid:{surface}:{tid}` (surface =
  `qa` | `norm`), TTL 7 d. **Re-captured from every `ResultMessage` and
  overwritten** — defends against session-id rotation (ecosystem pattern;
  CLI issue #12235).
- Each question: pointer present → `resume=<sid>`; absent → fresh session.
  **ANY resume failure → log `claude_session_resume_failed` (warning), retry
  once with no `resume` (fresh session), store the new id.** CLI errors are
  too generic to classify (claude-code-telegram precedent) — never a banner
  for a resume failure alone.
- The normalizer prompt KEEPS the explicit «ТЕКУЩИЙ ТЕКСТ (правим его): …»
  anchor before each turn — with full memory it is redundant in the happy
  path but it is the only guard on the resume-failure fallback path, and it
  costs one line.
- The hand-built history plumbing from `claude-cli-rework` (qa `(q,a)` pair
  store/feed/cap; normalizer full-history prompt assembly) is DELETED (§3.1).

### 2.2 Engine moves onto the SDK
`ClaudeProcessManager.send()` internals are rewritten from
`create_subprocess_exec` + hand stream-json parsing to SDK `query()` with
`ClaudeAgentOptions(model=…, cwd=…, session_store=…, resume=…,
max_buffer_size…)`. `query()` spawns ONE CLI subprocess per call and reaps it —
process-per-question semantics are preserved by construction. The public event
surface (`end` / `error` / `retry` / `compacting` events consumed by
`run_once`) is UNCHANGED — consumers don't move. The per-read idle deadline
(120 s, kill + banner + error topic) wraps the SDK message iterator instead of
`readline()`. Exact SDK mapping for `api_retry` / `compact_boundary` system
messages and the kill mechanics on idle are pinned at Plan (§13).

### 2.3 Memory deletion boundaries (same map, new payload)
`leave_claude_surface` gains one step: delete the surface's transcript keys +
session pointer. Triggers unchanged from the shipped phase:

| Boundary | Surface | Note |
|---|---|---|
| `[✅ Подтверждаю]` (after translate turn) | normalizer | ONE call site (`handle_confirm_callback`) — Claude's role ends here; the ~30 calendar SAVE handlers are NOT touched |
| `[◀ Отмена]` (any point) | normalizer | existing kill middleware path |
| new normalization entry | normalizer | catch-all clean slate |
| QA tab leave + QA tab enter | assistant | existing `QATabService.cleanup` + entry catch-all |
| `/start` | both | blind clean of both surfaces |
| Redis TTL 7 d | both | abandoned sessions self-expire |
| `cleanupPeriodDays: 7` | local disk cache | sweeps the ephemeral local copies; NEVER 0 (#23710 silently disables persistence) |

### 2.4 Error banners — retry in place
Six categories (`claude_banners.classify_error`, texts unchanged):

- **Recoverable** — `server_overloaded`, `timeout`, `rate_limit`, `unknown`
  (incl. the normalizer's «Не получилось обработать…») → keyboard
  `[✏️ Исправить] [◀ Отмена]`. `✏️` fires the existing edit handler →
  `waiting_input` → «Введите текст…» — the manager retries without leaving the
  flow. With SDK memory the dialog context survives the retry.
- **Fatal** — `credit_limit`, `auth` («Сообщите разработчику») → only
  `[◀ Отмена]` (retry is pointless).
- Assistant: unchanged — banner text instead of the answer, no buttons, next
  question types straight away.

### 2.5 ALL Claude errors → error topic
The transient/serious ROUTING split is removed: every classified category in
both surfaces logs at `logger.error` → `TelegramErrorHandler` → error topic
(owner: errors are rare, reaction speed wins; duplicate suppression already
guards a burst). `category` stays as a log field; `_SEVERITY` and the
`severity`-based log-level switch are deleted (`ClassifiedError` keeps only
`text` + `category`, or `severity` becomes vestigial — pin at Plan).
`.claude/rules/templates.md` §14's "severity routing" description becomes
stale → the rule mirror is updated by the OWNER (rules files are not editable
by the phase; flag in handoff).

### 2.6 Uniform ✏️ rule — ❓ screen included
The ❓ clarification screen changes from «type your answer directly» to
buttons-only, same as every other model-output screen:

```
❓ Уточните: доксициклин на сколько дней?

[✏️ Исправить]  [◀ Отмена]
```

- FSM: clarification now lands in `waiting_llm_review` (NOT `waiting_input`) —
  the existing review content-rule blocks typed text with «👆 Используйте
  кнопки меню»; `✏️` → `waiting_input` → «Введите текст…» → the manager's
  answer goes to the model as before (the ❓ turn is in session memory).
- Zero new FSM states; the 20×3=60 content-filter drift-lock count is
  unchanged.
- This ABSORBS the old design's deferred «Исправить on ❓» follow-up phase.
- THE rule, stated once: **typing reaches the model only from
  `waiting_input`; every other screen answers with a block notice.**

### 2.7 Two-phase waiting animation + walking dots (RU/UZ)
- **Phase 1 — launching** (placeholder send → SDK `init` message):
  `⏳ Запускаюсь` / `⏳ Ishga tushyapman` (new `_t` pair).
- **Phase 2 — thinking** (after `init`): existing 31 bilingual phrases.
- **Dots walk in both phases:** every 1.5 s tick edits the placeholder; the
  suffix cycles `.` → `..` → `...`; the phrase itself advances every 4th tick
  (phase 2 only). Same 1.5 s `editMessageText` cadence — flood budget
  unchanged.
- `retry` / `compacting` statuses overwrite the animation text as today.

## 3. File map

| File | Change |
|---|---|
| `pyproject.toml` | + `claude-agent-sdk` dependency |
| `libs/services/redis_session_store.py` (NEW) | `RedisSessionStore` (append/load/delete, TTL) + session-pointer helpers (get/set/clear per surface) (2.1) |
| `libs/providers/` (claude provider file) | provide the store at APP scope (Redis from `InfraProvider`); wire into manager options (2.1) |
| `libs/services/claude_process_manager.py` | `send()` internals → SDK `query()`; resume/sid-capture/fallback logic; idle deadline wraps the SDK iterator; same outward events (2.1, 2.2) |
| `libs/services/claude_runner.py` | two-phase animation + walking dots; phase flip on `init`; `leave_claude_surface` + memory-delete step (2.3, 2.7) |
| `libs/templates/waiting_phrases.py` | launch-phrase `_t` pair + dot-cycling helper (2.7) |
| `libs/templates/claude_banners.py` | drop severity routing (all → error) (2.5) |
| `qa/features/qa_assistant/handlers/handler.py` + `qa/repositories/redis_qa_session.py` | delete `(q,a)` history store/feed/cap; resume via session pointer; log-level change (2.1, 2.5) |
| `potential/flows/text_input_cli.py` | delete full-history prompt assembly (keep «ТЕКУЩИЙ ТЕКСТ» anchor); banner keyboards `[✏️][◀]` vs `[◀]`; ❓ → `waiting_llm_review` + `[✏️][◀]` keyboard; log-level change (2.1, 2.4, 2.6) |
| `potential/providers/normalizer.py`, `qa/providers/qa_provider.py` | pass `session_store` option (2.1) |
| claude-auth volume `settings.json` (deploy) | `cleanupPeriodDays: 7` (2.3) |

## 3.1 Code shipped on 2026-06-10 that this phase DELETES

| Dead code | Where | Why |
|---|---|---|
| qa `(q,a)` pair storage + prompt feeding + soft cap | `qa/repositories/redis_qa_session.py`, `qa/.../handler.py` | SDK store replaces |
| normalizer full-history prompt chronology assembly | `potential/flows/text_input_cli.py` | SDK store replaces (anchor line stays) |
| `_SEVERITY` map + severity-routed log-level switches | `libs/templates/claude_banners.py`, both surfaces' error paths | all errors → error topic |
| hand stream-json parsing in `send()` (NDJSON readline loop, `parse_stream_line` internals that the SDK now owns) | `libs/services/claude_process_manager.py` | SDK `query()` owns transport |

Exact line ranges pinned at Plan (the executed phase's code is fresh).

## 4. Memory model (Redis) — revised

| | Store | Written by | Fed by | Cleared when |
|---|---|---|---|---|
| Transcript | `claude:tr:{project_key}:{sid}:{subpath|-}` (LIST of JSONL entries) | SDK mirror (automatic, ~100 ms batches) | SDK `load()` on resume → temp config dir | §2.3 boundaries + TTL 7 d |
| Session pointer | `claude:sid:{qa|norm}:{tid}` (STRING) | our code, re-captured every turn | next turn's `resume=` | same boundaries + TTL 7 d |
| FSM (unchanged) | RedisStorage | aiogram | flow logic | `state.clear()` at SAVE/CANCEL + TTL |

State-persistence rule: bot restart loses only the OS process; transcript +
pointer survive → the next message resumes with full memory.

## 5. Errors & banners (bilingual — MANDATORY)

- All banner strings unchanged, `_t` pairs verbatim in `claude_banners.py` +
  the surface templates; the ❓/banner keyboards reuse existing
  `FlowPrompts.confirm/edit/cancel` labels — no new strings except the
  launch phrase pair (2.7).
- No silent dead-end (unchanged guarantee): every terminal path = banner +
  log; the busy lock frees in `finally`; entry-cleanup self-heals.
- Resume-failure is deliberately INVISIBLE to the manager (fresh session +
  warning log) — worst case the model forgets the visit's earlier turns; the
  normalizer's anchor keeps the draft safe.

## 6. Logging (structlog) — full coverage, MANDATORY

Per `.claude/rules/logging.md`, restated explicitly so nothing is assumed:

- **Every new/changed code path in this phase MUST emit structlog events** —
  store adapter (append failures, load size), resume decision (resumed /
  fresh / fallback), every deletion boundary, idle-kill, every banner shown.
  A path without logs is a rejected change.
- **Logs are FULL, never truncated** — the manager's question, the model's
  answer, the normalized text are logged in their entirety (PII in log
  FIELDS allowed per logging.md §2; secrets never; transcripts logged as
  size+sid, not raw dumps — binary-blob rule).
- **Module tags**: `assistant` (qa), `potential` (normalizer) via logger
  names — unchanged inheritance.
- **Attribution**: `manager_id` + pseudonym + `contact_id` come from
  `BehaviourLogMiddleware` contextvars (inherited — handlers emit business
  events only); `flow_run_id` binds per request.
- **100 % behavioural capture at INFO**: every manager input, button press,
  banner, popup, animation-replaced-by-answer is reconstructable —
  `BehaviourLogMiddleware` covers raw capture; this phase's business events
  cover the rest. **No silent dead-end**: every terminal path (error, idle
  kill, resume fallback, placeholder send failure) logs at its level AND
  answers the manager.
- New events: `claude_session_resumed` (sid, surface), `claude_session_resume_failed`
  (warning — the ONE non-error event), `claude_session_cleared` (boundary tag).
- Changed: every `classify_error` consumer logs at `logger.error` (2.5).
- Kept: `claude_process_started/finished`, `claude_process_stream_timeout`
  (idle), `qa_answer_sent`, `qa_claude_error`, `normalizer_claude_error`.
- Registry updates: `docs/logging-events.md` + `docs/potential/system/logging-events.md`.

## 7. Timezone
None — TTLs are relative; no business dates. No `timezone.md` row.

## 8. Specs to sync (manager + system PAIRS) — 100 % match, MANDATORY

**The FINAL task of Execute brings EVERY touched spec pair to 100 % match
with the shipped code — no stale sentence survives.** If a behaviour this
phase ships is not covered by an existing pair, the pair is EXTENDED; if a
touched feature has no pair at all, a NEW pair is CREATED
(`docs/<project>/<feature>.md` + `docs/<project>/system/<feature>.md`) — never
bloat a neighbouring file. Both specs below are DRAFTED here (the table is the
draft scope), RE-REVIEWED at Plan («what result did we miss?»), FINALIZED as
Execute's last task.

| Spec | Type | What changes |
|---|---|---|
| `docs/qa/assistant.md` | MANAGER (→Skill) | two-phase animation (launching → thinking, walking dots); memory = full within a visit (assistant remembers the whole conversation incl. what it looked up), cleared on tab-leave/`/start`; banner instead of answer on failure, just re-ask. RU/UZ table: + launch phrase. |
| `docs/qa/system/assistant-claude.md` | SYSTEM (assistant `CLAUDE.md` source) | note: conversational continuity is native session memory now (no history-in-prompt preamble). |
| `docs/qa/system/claude-code-errors-and-compaction.md` | SYSTEM | engine = Agent SDK (`query()` + session_store), resume semantics, all-errors→topic, two-phase animation; drop the just-written history-feeding description. |
| `docs/potential/llm-normalization.md` | MANAGER (→Skill) | §2.5 ❓ screen: buttons `[✏️][◀]`, typing blocked, ✏️ to answer; §2.6 error: recoverable show `[✏️ Исправить][◀ Отмена]`, fatal `[◀ Отмена]`; animation phases + dots; model remembers ALL corrections of the current note. RU/UZ tables refreshed from code. |
| `docs/potential/system/llm-normalization.md` | SYSTEM | SDK memory model (§4 table), deletion boundaries, banner keyboards, ❓ state change to `waiting_llm_review`, all-errors→topic. |
| `docs/potential/system/normalizer/potential-normalizer-claude.md` | SYSTEM (separate build) | one line: the dialog history is the session's own turns now; the «ТЕКУЩИЙ ТЕКСТ» anchor remains the editing contract. |
| `docs/logging-events.md`, `docs/potential/system/logging-events.md` | SYSTEM | §6 events. |

**Skill style (restated — MANDATORY, mirror of CLAUDE.md § ENGLISH SKILLS):**
a manager spec IS the in-bot assistant's Skill — one self-contained
`SKILL.md` ≤ 500 lines, YAML frontmatter with a `description` of when it is
relevant, NO bundled sub-files, NO code/variable names/DB columns. ALL prose
AND screen mock-ups in **English** (English placeholders, transliterated
sample names, English dates); on-screen labels referenced in prose as
emoji + English word (`✏️ Edit`). **EVERY Russian/Uzbek on-screen string
lives ONLY in the per-skill `## Все строки (RU / UZ)` table** (grouped:
buttons / popups / prompts / statuses) — **Uzbek VERBATIM from the rendering
code** (`grep` the feature's `_t(ru=…, uz=…)` FIRST; sourcing from code
doubles as a drift audit), never invented or machine-translated. No Cyrillic
anywhere outside those tables — enforced by the drift-lock in
`tests/libs/docs/`. **This phase's new strings** (the launch phrase pair
«⏳ Запускаюсь…» RU/UZ) and the keyboard rows that now appear on banners and
the ❓ screen MUST be added to the matching tables in the same change; the
banner/button labels themselves reuse existing `_t` pairs — copy them from
code, not from this design.

**Skills regeneration:** `setup_qa_assistant.sh` reproduces every
`qa-assistant/.claude/skills/<proj>-<feature>/SKILL.md` from the flat manager
specs (non-recursive; `system/` never copied) — NO manual skill edits, edit
the spec and regenerate.

## 9. Shared impact — `libs/` touches three consumers
The SDK transport + store affect QA and both normalizer tiers identically;
the surfaces differ only in model + cwd + surface key. Banner-keyboard and
❓-screen changes are normalizer-only. Animation change is shared (both
surfaces use `run_once`).

## 10. Testing

- `redis_session_store`: append/load round-trip vs fakeredis; TTL set;
  delete; subpath keying (main vs subagent).
- `claude_process_manager`: SDK `query()` mocked — resume passed when pointer
  exists; sid re-captured + overwritten; resume-failure → ONE fresh retry +
  warning event; idle deadline kills + error event.
- `claude_runner`: phase-1 text until `init`, phase-2 phrases after; dot
  suffix cycles `.`/`..`/`...`; phrase advances every 4th tick; cadence 1.5 s
  (faked clock).
- `text_input_cli`: recoverable banner carries `[✏️][◀]`, fatal `[◀]`;
  ✏️ from banner → `waiting_input`; ❓ sets `waiting_llm_review` + `[✏️][◀]`;
  typed text on ❓ blocked (content-filter integration); anchor still
  prepended; UZ branches via `_lang_var.set("uz")`.
- Error routing: every category → `logger.error` (both surfaces).
- Cleanup: `leave_claude_surface` deletes transcript + pointer keys.
- Drift-locks: content-filter 20×3=60 unchanged; docs Cyrillic lock green.

## 11. Deploy notes

- New dependency in the image; decide bundled-vs-system CLI (§13) so prod
  doesn't run two CLI versions.
- claude-auth volume keeps OAuth creds; `CLAUDE_CONFIG_DIR` unchanged;
  add `cleanupPeriodDays: 7` to its `settings.json`.
- Quota: resume + cache-bust #42338 raises draw; ~5 % baseline leaves room;
  check the "Agent SDK" usage line after 2026-06-15.
- Sequencing: the `claude-cli-rework` phase finishes its post-work FIRST
  (separate session, already queued); this phase's Plan/Execute start after.

## 12. Edge cases

1. **Resume fails** (expired TTL, corrupt entries, CLI 400 on bad tool_use
   id — SDK issue #856): fallback §2.1 — fresh session, warning, manager sees
   a normal answer; normalizer draft protected by the anchor + FSM
   `last_normalized_text`.
2. **Bot restart mid-answer:** process dies; transcript (Redis) + pointer
   survive; next message self-heals the lock and resumes with full memory.
3. **`/start` mid-answer:** task cancelled, processes stopped, BOTH surfaces'
   transcript+pointer deleted — unchanged §4.1 semantics, one extra delete.
4. **Mirror lag:** SDK appends in ~100 ms batches and flushes on subprocess
   exit BEFORE `query()` completes; the next turn's `load()` runs in the SDK
   parent after that flush — no lost-tail race in process-per-question usage.
   (`session_store_flush` mode pinned at Plan.)
5. **Concurrent surfaces:** separate `{surface}` pointer keys + separate
   `project_key` (different cwd per consumer) — cross-contamination
   impossible by keying.
6. **Session-id rotation on resume** (#12235): re-capture-and-overwrite every
   turn (2.1) makes rotation harmless; stale transcript lists expire by TTL.
7. **Translate-turn** stays a separate self-contained `send()` — it may run
   session-less (no resume) since it states its own full contract; pin at
   Plan whether to resume (cheaper: no).
8. **❓ then Cancel:** unchanged — cancel cleans messages + memory; the
   manager's never-sent answer is simply dropped.
9. **Long visit growth:** transcript grows within a visit; CLI auto-compacts
   (`compact_boundary` still surfaced on the placeholder); boundaries clear
   at visit end — no unbounded growth.
10. **Local disk copies** of non-resumed first turns live under the normal
    `CLAUDE_CONFIG_DIR` until `cleanupPeriodDays` sweeps them — cache only,
    never read by us.

## 13. Open / finalise at Plan

- SDK transport details: how `api_retry` / `compact_boundary` arrive
  (SystemMessage subtypes vs hook events) and how the 120 s idle kill
  terminates `query()` cleanly (iterator close vs client interrupt).
- Bundled vs system CLI: `cli_path` option — prod image already ships a CLI;
  pick ONE source of truth and pin its version.
- `session_store_flush` mode value.
- Whether the translate turn resumes the session (lean: no).
- `ClassifiedError.severity` field: delete vs keep-as-vestigial-label.
- Exact Redis key names + `project_key` values per consumer.
- `.claude/rules/templates.md` §14 severity-routing wording is owner-edited
  (rules files are out of phase scope) — include in handoff.
