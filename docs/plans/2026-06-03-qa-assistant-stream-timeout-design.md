# QA assistant stream timeout — design (2026-06-03)

Self-contained design for ONE phase. **Scope:** the in-bot AI assistant
(модуль `assistant`, QA) times out on long-but-healthy answers. Fix the timeout
to fire only on a real hang, and (secondary) make the assistant answer more
compactly so it finishes faster.

Specs (manager + system pair) — see "Specs to sync" at the end: this is an
INTERNAL infra fix with no manager-facing behaviour change, so no `docs/<project>`
manager/system pair is rewritten; the only doc touched is the assistant's own
system prompt (`qa-assistant/CLAUDE.md`).

---

## Problem (evidence)

Prod, 2026-06-02, trainee **Zaynab** (`tid 8778530878`), assistant session:

| Time (UTC) | Event |
|---|---|
| 19:31:22 | `claude_process_started` (model `sonnet`, pid 1634) |
| 19:32:43 | Q1 «Potensial anketalar bn qanday ishlash kerak» |
| 19:33:16 | `claude_process_stream_end` — answer 1332 chars, **~33 s** ✓ |
| 19:34:38 | Q2 «Hammasini bilmoqchiman» («I want to know everything») |
| 19:35:38 | `claude_process_stream_timeout` — **exactly 60.0 s** later ✗ |
| 19:35:38 | `qa_claude_error error=timeout` → fallback message sent |

The manager received the bilingual fallback (UZ branch, her interface lang):

> ⚠️ Claude javob bermadi.
> Qaytadan urinib ko'ring.

(RU twin: «⚠️ Claude не ответил.\nПопробуйте ещё раз.» —
`libs/templates/claude_streaming.py:65-69` `error_timeout()`.)

## Root cause

`libs/services/claude_process_manager.py`:
- `:18` `_STREAM_TIMEOUT: int = 60`
- `:224` `async with asyncio.timeout(_STREAM_TIMEOUT):` wraps the **entire**
  `async for raw_line in proc.stdout` loop — i.e. the **whole streamed answer
  must complete within 60 s wall-clock** of the message being written to stdin.
  Only the `result`/`end` event (`:243-250`) does `return`.

This is a **per-message, whole-answer** deadline, NOT an idle/inactivity timeout.
It is reset fresh per message (`:205-207` reuses the live process; nothing
accumulates), so the 1st and 2nd message each get an independent 60 s.

Why the 2nd failed and not the 1st — three factors stacked on this message, not
a structural defect of "the 2nd request":
1. **Broad question.** Q1 ended by offering "which stage do you want detail on?";
   Q2 = «хочу узнать всё» → the model attempts a full-pipeline answer, longer than
   the 33 s Q1 answer → generation wall-time crosses 60 s.
2. **Larger context on turn 2.** The 2nd turn carries the skill body + Q1 + the
   1332-char A1 + Q2 → more input tokens → slower time-to-first-token and slower
   throughput.
3. **Prod CLI is the Max-subscription `claude` binary, not the API** — generally
   slower and can queue. 60 s wall-clock for a full "tell me everything" answer is
   simply too tight.

The streaming itself was healthy (the model was producing text); the deadline cut
a live answer off.

## Decision — two changes

### 1. PRIMARY — idle (inactivity) timeout, not whole-answer timeout

Reset the deadline on every received stream line instead of bounding the whole
answer. A live model emits deltas continuously; only a genuinely stuck process is
silent for a long stretch.

- Replace the single `async with asyncio.timeout(_STREAM_TIMEOUT)` wrapping the
  whole `async for` with a per-read inactivity deadline:
  - Convert `async for raw_line in proc.stdout:` into an explicit loop that reads
    one line via `await asyncio.wait_for(proc.stdout.readline(), _STREAM_IDLE_TIMEOUT)`.
  - Each successful read = activity → the next read gets a fresh `_STREAM_IDLE_TIMEOUT`.
  - `readline()` returning `b""` = stdout EOF (process exited) → fall through to
    the existing `stderr`/`claude_process_stdout_closed` path (`:266-` onward),
    unchanged.
  - `asyncio.TimeoutError` from `wait_for` = the model produced NOTHING for the
    whole idle window → real hang → keep the existing error path
    (`logger.warning("claude_process_stream_timeout")` + `yield StreamEvent(kind="error", text="timeout")`).
- Constant: rename `_STREAM_TIMEOUT` → `_STREAM_IDLE_TIMEOUT` and keep the value
  generous (60 s). No healthy model is silent for 60 s; this only catches a dead
  or wedged process.
- **Belt-and-braces absolute cap (optional, decide at plan):** an overall hard
  ceiling (e.g. 300 s) so a pathological 1-byte-every-59-s drip cannot stream
  forever and pin a process. If added, it is a separate `asyncio.timeout` around
  the whole loop at a high value, distinct from the idle deadline.

What this fixes: long-but-progressing answers (exactly Zaynab's «расскажи всё»)
no longer get cut; the timeout fires ONLY on a real hang. Same behaviour for the
1st message and every subsequent message.

### 2. SECONDARY — make the assistant answer compactly

`qa-assistant/CLAUDE.md` (the assistant's system prompt) already has under
`## Style`: «Be concise — 3-5 sentences max unless the user asks for details».
It is too weak for an open-ended "tell me everything" question. Strengthen it:
- For a broad/open question, give a SHORT structured overview (a few bullets) and
  OFFER to drill into one part — do NOT dump the entire feature in one answer.
- Keep the existing 3-5-sentence default and the "write button names in full" rule.

This reduces output length → faster completion → fewer near-misses even before the
idle window is reached. It is a mitigation, NOT the fix — the model may still go
long, so it rides ON TOP of change 1, never instead of it.

## Files affected

| File | Change |
|---|---|
| `libs/services/claude_process_manager.py:18,224-264` | whole-answer `asyncio.timeout` → per-read idle `asyncio.wait_for`; rename constant; preserve EOF + timeout error paths; (optional) absolute cap |
| `qa-assistant/CLAUDE.md` (`## Style`) | strengthen brevity rule for broad questions (overview + offer to drill down) |

## Shared-impact — MANDATORY (this is a `libs/` change)

`ClaudeProcessManager` is shared by THREE consumers (all via the same `send()`
and the same `_STREAM_TIMEOUT`):
1. **QA assistant** — `qa/providers/qa_provider.py` (`tools="Skill"`, `max_turns=None`).
2. **Potential normalizer (sonnet)** — `potential/providers/normalizer.py`
   `NormalizerProcessManager`.
3. **Treatment normalizer (opus)** — `potential/providers/normalizer.py`
   `TreatmentNormalizerProcessManager`.

The idle-timeout is **strictly safer for all three**: normalizers also stream and
want the answer to COMPLETE; today a slow-but-healthy normalization is cut at 60 s
wall-clock and surfaces as an LLM-error banner to the trainee. After the change a
normalization is cut only on a true hang. Verify (at plan) that no normalizer flow
relies on 60 s as a hard upper bound (it should not — `claude_streaming.py:64`
just iterates `send()` and renders deltas). The brevity prompt change (2) touches
ONLY `qa-assistant/CLAUDE.md` and does not affect the normalizer prompts.

## Edge cases / safety

- **Real hang** (process alive but model silent / wedged) → no line for the idle
  window → `asyncio.TimeoutError` → existing timeout error path → fallback message.
  Protection preserved.
- **Process crash mid-stream** → `readline()` returns `b""` → existing
  `claude_process_stdout_closed` path (stderr drained, error yielded). Preserved.
- **Cancel** (`normalizer_cancel_kill` / user cancels) → unchanged; `stop()` still
  terminates the process and `send()`'s generator is closed by the consumer.
- **Logging** — keep the event name `claude_process_stream_timeout` (analytics key
  stability per `logging.md` §8); its MEANING shifts from "answer exceeded 60 s" to
  "process silent for 60 s". Optionally add a field (e.g. `idle_s`) to make the new
  meaning explicit. `qa_claude_error` / `qa_answer_sent` unchanged.
- **Fallback message** — unchanged (`error_timeout()` RU/UZ pair). Still shown on a
  real hang.

## Tests

- Unit (`tests/libs/services/test_claude_process_manager.py` or new): feed `send()`
  a fake `proc.stdout` whose `readline()`:
  - drips valid stream-json lines with gaps SHORTER than the idle window but a
    TOTAL duration LONGER than the old 60 s → asserts it does NOT time out and
    yields the `end` event (regression test for Zaynab's case). Use
    `freezegun`/monkeypatched clock or a controllable async stub — NO real sleeps
    (`testing.md` §14).
  - goes silent (no line) past the idle window → asserts `claude_process_stream_timeout`
    + an `error`/`timeout` StreamEvent.
  - returns `b""` (EOF) → asserts the stdout-closed path.
- The drip stub must not use wall-clock sleeps; drive the idle deadline via the
  patched clock so the test is fast and deterministic.

## Open / finalise at plan step

- Idle window value (keep 60 s vs lower, e.g. 45 s) — 60 s is safe.
- Whether to add the absolute hard cap (300 s) and its value.
- Whether to add an `idle_s` field to `claude_process_stream_timeout`.
- Exact wording of the strengthened brevity rule in `qa-assistant/CLAUDE.md`.

## Specs to sync — manager + system PAIR

**None.** This is an internal infra fix:
- No manager-facing behaviour changes (the manager simply gets the answer instead
  of the timeout fallback). The fallback message text is unchanged.
- The assistant has no `docs/<project>/<feature>.md` of its own — its knowledge is
  the call/potential manager specs it reads as Skills; none of those change.
- The only "prompt" edited is `qa-assistant/CLAUDE.md` (the assistant's system
  prompt), which is source, not a `docs/` spec.

If, at plan, an `idle_s` field is added, append it to the assistant's
`logging-events` reference if one exists for the `assistant` module.
