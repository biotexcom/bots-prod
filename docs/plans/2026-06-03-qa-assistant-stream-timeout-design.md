# QA assistant — speed up answers (+ stop cutting live ones) — design (2026-06-03)

Self-contained design for ONE phase. **Scope:** the in-bot AI assistant
(модуль `assistant`, QA) is slow — answers take tens of seconds and a broad
question hit the 60 s cut-off. The real cost is the multi-turn Skills flow
(specs-index → topic skill → answer) plus long output, NOT the model "thinking".
This phase makes the assistant answer FAST (skip the index turn, less thinking,
shorter answers) and, as a safety net, stops the timeout from cutting a live answer.

**INTERNAL infra fix.** No manager-facing behaviour change (the manager just gets
faster answers; the fallback text is unchanged). No `docs/<project>` manager/system
spec pair is rewritten. The assistant's system prompt is a system doc
(`docs/qa/system/assistant-claude.md`) — see "Specs to sync".

---

## Problem (evidence)

Prod, 2026-06-02, trainee **Zaynab** (`tid 8778530878`):

| Time (UTC) | Event |
|---|---|
| 19:31:22 | `claude_process_started` (model `sonnet`, pid 1634) |
| 19:32:43 | Q1 «Potensial anketalar bn qanday ishlash kerak» |
| 19:33:16 | `claude_process_stream_end` — answer 1332 chars, **~33 s** |
| 19:34:38 | Q2 «Hammasini bilmoqchiman» («I want to know everything») |
| 19:35:38 | `claude_process_stream_timeout` — **exactly 60.0 s** later ✗ |
| 19:35:38 | `qa_claude_error error=timeout` → fallback message sent |

Manager saw the bilingual fallback (UZ branch): «⚠️ Claude javob bermadi.\nQaytadan
urinib ko'ring.» (RU twin «⚠️ Claude не ответил.\nПопробуйте ещё раз.» —
`libs/templates/claude_streaming.py:65-69` `error_timeout()`). Even the SUCCESSFUL
Q1 took ~33 s — the assistant is slow in general, not only on the one that timed out.

## Why it is slow (root cause)

1. **Multi-turn Skills flow = several model round-trips.** The assistant is told
   (`docs/qa/system/assistant-claude.md`, the source of `qa-assistant/CLAUDE.md`) to:
   open `specs-index` → find the topic → open the topic skill → answer. That is 2-3
   model turns before any answer text, each re-processing a growing context. This is
   the bulk of the latency.
2. **Whole-answer timeout, not idle.** `libs/services/claude_process_manager.py:18`
   `_STREAM_TIMEOUT = 60`; `:224` `async with asyncio.timeout(_STREAM_TIMEOUT):`
   wraps the **entire** `async for raw_line in proc.stdout` loop — the whole streamed
   answer must finish within 60 s wall-clock. A long-but-healthy answer is cut even
   while the model is actively producing text.

Sonnet itself is NOT thinking for 60 s; the seconds come from turns + output length.

## Decision — 5 changes (4 to speed up, 1 safety net)

### 1. Keep Sonnet, cut thinking via `effort=low`

`--model sonnet` resolves to **Sonnet 4.6**, whose thinking is governed by ADAPTIVE
reasoning controlled by the **effort level** (default `high`). On Sonnet 4.6
`MAX_THINKING_TOKENS` (other than `0`) is IGNORED unless adaptive reasoning is first
disabled (`CLAUDE_CODE_DISABLE_ADAPTIVE_THINKING=1`) — so a naive "thinking budget"
would silently do nothing. The supported lever is the effort level. `low` is
documented as "short, scoped, latency-sensitive tasks that are not
intelligence-sensitive" — exactly this assistant (read a spec → restate it).

- Set `CLAUDE_CODE_EFFORT_LEVEL=low` in the assistant subprocess env (the env var
  takes precedence over all other effort settings).
- `libs/services/claude_process_manager.py` — add a constructor param
  `extra_env: dict[str, str] | None = None`; in `start()` spawn with
  `env={**os.environ, **(self._extra_env or {})}` (MUST merge `os.environ`, not
  replace — the prod CLI needs `CLAUDE_CONFIG_DIR` etc. per the prod-CLI-auth note).
- `qa/providers/qa_provider.py` — pass `extra_env={"CLAUDE_CODE_EFFORT_LEVEL": "low"}`.
- Model STAYS `sonnet` (no Haiku). Normalizers UNCHANGED: sonnet / opus, no extra env.
- Plan-step: confirm the prod CLI binary version honours `CLAUDE_CODE_EFFORT_LEVEL`.

### 2. Auto-generated skill map in the system prompt (skip the specs-index turn)

The `specs-index` open is a whole extra round-trip. Inject a topic→skill map directly
into the system prompt so the assistant opens the RIGHT skill on its FIRST turn.

- **Edit the SOURCE, not the generated file.** `qa-assistant/CLAUDE.md` is
  regenerated every deploy by `scripts/setup_qa_assistant.sh:91`, which copies it
  from `docs/qa/system/assistant-claude.md`. All prompt edits go in that source.
- In the source, add marker lines:
  `<!-- SKILL-MAP:START -->` … `<!-- SKILL-MAP:END -->`.
- In `scripts/setup_qa_assistant.sh`, the SAME loop that already builds `specs-index`
  (lines 60-77: per spec, `name` + H1 title, grouped Обзвон/Потенциальные) ALSO emits
  the map block and substitutes it between the markers in the copied
  `qa-assistant/CLAUDE.md`. Map line format: `- <H1 title> → \`<proj>-<base>\``.
  Use the H1 title (short), NOT the long frontmatter `description` — the prompt loads
  every session, so keep it compact.
- The block is REGENERATED (overwritten between markers) each run — never appended.
  New spec in `docs/<proj>/*.md` → it appears in the map automatically next deploy;
  removed spec → it disappears. Same single source as the skills → no drift possible.
- Demote `specs-index` to a FALLBACK ("if nothing in the map matches, open specs-index").

### 3. System-prompt content edits (in the source file)

`docs/qa/system/assistant-claude.md`:
- **Merge** the two near-duplicate knowledge blocks (Обзвон / Потенциальные "open
  specs-index first") into ONE "Knowledge = Skills" block holding the map markers.
- **Match by meaning, RU or UZ** — the map is Russian/English but the manager may ask
  in either; route by meaning, not literal words.
- **Routing ≠ answer language** — choosing a skill from the Russian/English map is
  ROUTING ONLY; the answer language ALWAYS follows the manager's latest message (an
  Uzbek question → a FULL Uzbek answer). Add this to BOTH the Knowledge block and the
  Language section.
- **Cross-topic** — if a question spans both features, open BOTH skills.
- **Don't announce the skill** — open it and answer; no "сейчас открою скилл…".
- **Broad vs specific brevity** — broad question ("расскажи всё" / "hammasini
  bilmoqchiman") → SHORT structured overview + offer to drill in; specific question →
  3-5 sentences. Never dump the whole feature.
- Keep STRONG: "always open the matching skill first; answer strictly from it" — this
  is the counter-weight to `effort=low` + concise (so the model does not under-open or
  give thin answers).

### 4. Cap `max_turns` (safety against runaway loops)

`qa_provider.py` builds the manager with `max_turns=None` (uncapped). With the map the
assistant needs ~2 turns (open skill → answer), 3 with the fallback. Cap at a small
value (start **4-5**) so a misrouting loop cannot burn many turns.

- ⚠️ Too low cuts the answer off BEFORE it is produced (open-skill turn + possible
  fallback + answer). Pick the value with a test that the happy path and the
  fallback path both complete. `max_turns` limits agentic TOOL turns, not thinking.

### 5. SAFETY NET — idle timeout instead of whole-answer timeout

So a long-but-healthy answer is NEVER cut; the timeout fires ONLY on a real hang.

- `libs/services/claude_process_manager.py:18,224-264` — replace the single
  `async with asyncio.timeout(_STREAM_TIMEOUT)` wrapping the whole loop with a
  per-read inactivity deadline: read each line via
  `await asyncio.wait_for(proc.stdout.readline(), _STREAM_IDLE_TIMEOUT)`.
  - Each received line = activity → next read gets a fresh window.
  - `readline()` → `b""` = stdout EOF → existing `claude_process_stdout_closed`
    path (`:266-`), unchanged.
  - `asyncio.TimeoutError` = silent for the whole window = real hang → existing path
    (`logger.warning("claude_process_stream_timeout")` + error StreamEvent "timeout").
- Rename `_STREAM_TIMEOUT` → `_STREAM_IDLE_TIMEOUT`, keep 60 s.
- ⚠️ On timeout the process is currently NOT killed (`send()` just returns) — a wedged
  generation lingers and the next message interleaves on its stdin. Since we touch this
  path, **kill/restart the process on idle-timeout** (call `stop(tid)`); the next
  `send()` auto-restarts via `is_alive` (`:205-207`). Decide final at plan.
- Optional absolute cap (e.g. 300 s) so a 1-token-per-59-s drip cannot stream forever.

## Files affected

| File | Change |
|---|---|
| `docs/qa/system/assistant-claude.md` | SOURCE prompt: merge knowledge blocks, add SKILL-MAP markers, match-by-meaning, routing≠language, cross-topic, don't-announce, broad-vs-specific brevity (2, 3) |
| `scripts/setup_qa_assistant.sh` | emit the map block and substitute it between the SKILL-MAP markers in the generated `qa-assistant/CLAUDE.md`, from the existing specs-index loop (2) |
| `qa/providers/qa_provider.py` | `extra_env={"CLAUDE_CODE_EFFORT_LEVEL":"low"}` + `max_turns=4` (1, 4) |
| `libs/services/claude_process_manager.py` | `extra_env` ctor param + env merge in `start()` (1); whole-answer `asyncio.timeout` → per-read idle `asyncio.wait_for`, rename constant, kill on timeout (5) |

## Shared-impact — MANDATORY (this touches `libs/`)

`ClaudeProcessManager` is shared by THREE consumers via `send()`:
1. **QA assistant** — `qa/providers/qa_provider.py`.
2. **Potential normalizer (sonnet)** — `potential/providers/normalizer.py`.
3. **Treatment normalizer (opus)** — same file.

- Changes 1 (effort env) and 4 (max_turns) apply ONLY to the QA consumer via its
  provider — normalizers pass no `extra_env` and keep their model + uncapped turns.
- Change 5 (idle timeout) is in the SHARED `send()` and affects all three — and is
  **strictly safer** for normalizers too (today a slow-but-healthy normalization is
  cut at 60 s wall-clock → LLM-error banner; after, only a true hang cuts it). Verify
  at plan that no normalizer flow relies on 60 s as a hard upper bound — it should not
  (`claude_streaming.py:64` just iterates `send()`).
- The `extra_env` param defaults to `None` → normalizers' `start()` behaviour is byte
  -for-byte unchanged. The kill-on-timeout also helps normalizers (no wedged process).

## Edge cases / safety

- **Pause before the FIRST token** — idle-timeout only helps once output starts; if a
  turn is silent >60 s before its first line it still times out. `effort=low` + the map
  (one fewer turn) make this rare but it is the remaining risk window.
- **No absolute cap** — without the optional 300 s ceiling, a pathological slow drip
  streams forever ("typing…" stuck). Decide at plan.
- **`readline()` 64 KB line limit** — same risk as today (old code reads the same
  stream); the final `result` line carries the whole answer text. Note, not a regression.
- **`effort=low` + concise → under-seeking** — model might open fewer skills or answer
  thin. Mitigation: keep "always open the matching skill, answer strictly from it"
  strong; if answers go thin in prod, relax brevity BEFORE relaxing the open-skill rule.
- **CLI honours `CLAUDE_CODE_EFFORT_LEVEL`** — depends on the prod binary version; verify.
- **Env merge** — `start()` MUST merge `os.environ` (prod needs `CLAUDE_CONFIG_DIR`),
  never replace it.
- **Logging** — keep event name `claude_process_stream_timeout` (analytics key
  stability, `logging.md` §8); meaning shifts to "silent for the idle window".
  Optionally add an `idle_s` field. `qa_claude_error` / `qa_answer_sent` unchanged.

## Tests

- `tests/libs/services/test_claude_process_manager.py`:
  - idle-timeout: fake `proc.stdout.readline()` that drips valid stream-json lines with
    gaps SHORTER than the window but TOTAL duration LONGER than the old 60 s → asserts
    NO timeout, yields `end` (regression for Zaynab). Drive the deadline via a
    controllable clock — NO real `sleep` (`testing.md` §14).
  - silent past the window → `claude_process_stream_timeout` + error StreamEvent;
    assert the process is stopped (kill-on-timeout).
  - `readline()` → `b""` (EOF) → stdout-closed path.
  - `start()` injects `extra_env` merged onto `os.environ` only when provided; absent
    → no env override.
- `qa_provider` builds the manager with `extra_env={"CLAUDE_CODE_EFFORT_LEVEL":"low"}`
  and `max_turns=4`.
- `setup_qa_assistant.sh` (shell/integration): after running, `qa-assistant/CLAUDE.md`
  has the map between the markers, one line per spec in `docs/{call,potential}/*.md`,
  every named skill exists under `.claude/skills/`; re-running rebuilds the block
  identically (idempotent), and adding a temp spec adds exactly one line.

## Deploy — commit once, works identically on the server

Everything ships as committed code/config; nothing is set up by hand on the server:
- **`effort` env + `max_turns` + idle-timeout** are pure code in `qa_provider.py` /
  `claude_process_manager.py` → built into the image, identical on prod.
- **SKILL-MAP** source is `docs/qa/system/assistant-claude.md` (committed) and the
  generator is `scripts/setup_qa_assistant.sh` (committed). `deployment/Dockerfile`
  runs that script at BUILD time every deploy, so `qa-assistant/CLAUDE.md` is
  regenerated on the server with the same map. `.dockerignore` already un-ignores
  `!docs/qa`, `!docs/call`, `!docs/potential` (so the source + specs are in the build
  context) — VERIFY the markers survive the copy and the build still finds the source.
- **Env merge** — `start()` merges `os.environ`, so the prod-only `CLAUDE_CONFIG_DIR`
  (claude-auth volume, per the prod-CLI-auth note) is preserved alongside the injected
  `CLAUDE_CODE_EFFORT_LEVEL`.
- **CLI version (VERIFIED 2026-06-03):** prod runs `claude` **2.1.156**, which
  honours `CLAUDE_CODE_EFFORT_LEVEL`. `deployment/Dockerfile:57` installs
  `@anthropic-ai/claude-code` UNPINNED (always latest on rebuild), so the version only
  moves forward → the env var keeps working. Risk effectively closed.
- **Not a single point of failure:** the speed-up rests on THREE independent legs —
  `effort=low` (flag-dependent, verified supported), the topic MAP (one fewer turn,
  works on ANY CLI version), and BREVITY (shorter answers, CLI-independent). Even if
  `effort=low` were ignored, legs 2-3 still speed the assistant up. Do NOT bet the
  whole win on the one flag.

## Open / finalise at plan step

- Confirm `CLAUDE_CODE_EFFORT_LEVEL` honoured by the prod CLI binary version.
- `max_turns` value (start 4; verify happy + fallback paths complete).
- Idle window value (keep 60 s) and whether to add the 300 s absolute cap.
- Kill-vs-keep the process on idle-timeout (lean kill).
- Whether to add an `idle_s` field to `claude_process_stream_timeout`.

## Specs to sync — manager + system PAIR

**None (internal infra).**
- No manager-facing behaviour change (faster answers; same fallback text).
- The assistant has no `docs/<project>/<feature>.md` of its own — its knowledge is the
  call/potential manager specs it reads as Skills; none change.
- `docs/qa/system/assistant-claude.md` is the assistant's system prompt (a `system/`
  doc), edited here as code, not as a manager spec.
- If an `idle_s` field is added, append it to the `assistant` module's logging-events
  reference if one exists.
