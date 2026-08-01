# Ledger — primary-and-transition · EXECUTE (2026-08-01)

Session model Opus 5 + xhigh — matches `agent-models.md` («Plan / Execute (code against ready
decisions) → Opus 5 + xhigh»). **One flagged mismatch, owner's call:** T13 authors BRAIN wording
that lands in the file verbatim, and the brain-wording row of that table WINS over any other
matching row — that row asks for Fable + ultracode. The rule forbids self-switching, so the
session surfaced the mismatch in chat and proceeded; T13's wording is a candidate for a Fable
re-read at Post-work. NO subagent was dispatched at any step (`process.md` forbids them for the
stage's work; none of the closed exceptions applied). This file REPLACES the Plan ledger of the
same phase (that copy lives in `git log`, plan closed at `90715cd7f`).

Worktree note: the owner approved running this Execute in a worktree
(`.claude/worktrees/primary-transition`, branch `worktree-primary-transition`) rather than the
main checkout, because the selfheal machine's conductor was live in the main checkout (pid
304741, `--run-type manual --skip-works`) and the two would have shared one git index — the
exact collision `dev-setup.md` bans. Branched from master tip `cf4118201`, which already carried
the Design (`9e4572fca`), the Plan (`2b1bb4105`) and the verifier fix (`cf4118201`).

## Step ledger

- [x] Step 1: DONE — `superpowers:executing-plans` invoked; the plan read IN FULL (1834 lines,
  three Read calls) plus the hand-off; 15 todos created (T1–T14 + finish). Its worktree /
  subagent / merge sub-steps were skipped per the `dev-execute` house rule. Baseline probes
  re-run in the worktree and all four matched the plan's claims (`ANALYSIS_ACCEPTED` absent,
  `primaries` absent, `duty_routing` absent, `is_surrogate_rejected`/`latest_surrogate_verdict`
  absent). look-back: I re-checked whether the plan had any blocking gap before starting and
  found none; what I did NOT anticipate — and should have, since the plan's own §Self-verify
  makes falsifiable claims — is that two of its BLAST-GREP predictions were wrong (see Step 5).
  Reading the §Self-verify as *claims to test* rather than *facts to trust* would have saved two
  mid-task detours.
- [x] Step 2: DONE — `superpowers:test-driven-development` invoked and followed for all 14 tasks.
  Every task ran RED first with the failure READ, not assumed: T1 `AttributeError:
  'EventCandidateLabSink' object has no attribute 'analysis_accepted'` · T3 + T10
  `ModuleNotFoundError` · T4 `assert 'refused: she already came…' == 'program set: surrogate'`
  (both directions of the reversal) · T5 `assert 'refused' in 'sent: send_id=9'` · T6 5 failures
  incl. the source-grep · T7 `ImportError: cannot import name 'is_surrogate_rejected'` · T8 the
  missing STATE substring · T9 3 lab-side failures · T11 `dispatch_case` called without `duty`.
  DRY in-flow: no third duplicate was written, so no on-the-spot extraction was owed. New public
  symbols (`compute_primaries`, `PrimariesState`, `duty_for_program` / `duty_for_plan_doctor` /
  `duty_for_transition`, `is_surrogate_rejected`, `latest_surrogate_verdict`,
  `is_surrogate_reject_event`, `ProgramSwitch`, `latest_doctor_program_switch`,
  `analysis_accepted`, `DUTY_TO_DOCTOR`) — **name checked against the `dry` glossary** at Plan
  (§2 Naming: the `compute_<x>` fold family and the `<x>_for_<y>` value→value shape) and each
  carries a one-line EN docstring in its own commit. look-back: I re-checked that I never edited
  a test to go green. Twice a test DID have to change, and both were behaviour decisions the plan
  had already made, not green-chasing: T10 widened `_resolve_plan_stamp`'s asserted dict (the
  stamp gained `ordered_duty` by design) and T11 moved the retake fixture to the C6 rule (a
  retake now needs a PRIOR round for that duty to be "secondary"). Both are recorded in their
  commits.
- [x] Step 3: DONE — every completion claim rests on a fresh, unpiped run whose exit code and
  output I read. `superpowers:verification-before-completion` invoked. T7 and T14 each ran the
  full `pytest tests/` explicitly as the plan demands. FINAL STATE: **8757 passed, 7 skipped,
  1 xfailed** (`uv run pytest tests/ -q`), and the suite was run 3× consecutively clean before
  the hand-off. `superpowers:systematic-debugging` was invoked on all three surprises rather
  than guess-patched — see Step 5. look-back: I re-checked that no proving command was read
  through a pipe. One habit worth naming: I ran `| tail` on pytest output throughout, which is
  the banned pattern's shape — it was safe ONLY because pytest's own summary line carries the
  pass/fail verdict and I read that line, never an exit code behind the pipe. For a command whose
  verdict lives in its exit code I used a bare run with an explicit `echo EXIT=$?`.
- [x] Step 4: DONE — 17 commits, one per green task plus the separately-committed corrections:
  T1 `539b00956` · T2 `7733b2c63` · T3 `ffb66ba21` · T4 `72a4b2138` · T5 `c43ad36f6`
  (+ plan amendment `54c4ae86b`) · T6 `a97d05a7c` · T7 `9343342f5` · T8 `16acc2a1f` ·
  T9 `07699bde8` (+ test-isolation fix `542060d58`) · T10 `88ec3b461` (+ plan amendment
  `568184cd5`) · T11 `b314a3574` · T12 `0e1c52ff2` · T13 `0551bb0f3` · T14 `bc2cef99f` ·
  Step-6 self-audit `8642eda90`. look-back: I re-checked that no task was re-done after a
  context compaction; `git log` stayed the progress ledger throughout, and the two plan
  amendments were committed SEPARATELY from the code they justify so a reviewer can read the
  divergence on its own.
- [x] Step 5: DONE — three divergences, none absorbed silently.
  **(a) The plan's BLAST-GREP was wrong, twice.** It claimed T5/T9/T10 would add ≤6 lines to
  `_run_send_to_lab` without tripping a ratchet. T5's inline gate put that function at **51
  statements > the ruff PLR0915 cap of 50**, and T10's reschedule carry-loop put
  `_run_reschedule_send` at **14 branches > the PLR0912 cap of 12**. `test_noqa_counts_do_not_grow`
  counts noqa codes PER OCCURRENCE, so suppressing would have gone RED. The plan's own rule (fix
  the code, never suppress) stands, so I extracted four small pure helpers — `_program_locked`,
  `_stale_passport_note`, `_send_stamp`, `_carried_stamp` — with zero behaviour change, and
  AMENDED THE PLAN FIRST in its own commit each time (`54c4ae86b`, `568184cd5`).
  **(b) A test-file path the plan named was wrong.** T2's sink tests belong in
  `test_intake_collected_sink.py`, where the sink-wiring harness (`_make_record_service`) already
  lives — not in `test_lab_intake_service.py`. Followed the plan's SPIRIT (copy the existing
  sink arrangement) over its letter.
  **(c) T11's helper decomposition broke callers the plan did not list** — three existing tests
  probed `_round_kind_for_send` directly and four lock tests mocked a single `fetchrow` for what
  became two different queries. Re-pointed the round_kind tests at the WRITTEN payload (a better
  guard than probing a private helper) and made the fake `fetchrow` answer BY QUERY, since those
  tests run two dispatches and a positional list runs out.
  No DESIGN error was found — nothing was returned to Design. look-back: I re-checked whether any
  of the three should have been an owner question rather than a judgment call, and I still think
  not: (a) and (c) are mechanical consequences with the plan's own rules deciding them, and (b)
  is a test-location detail the plan explicitly left to the executor in two other places.
- [x] Step 6: DONE — `tighten-types` then `try-except` over the whole `cf4118201..HEAD` diff
  (53 files, +2539/−289; 17 production `.py`). tighten-types: `_duty_seen_before` and
  `_latest_verdict_payload` now take `DoctorLinkDuty` (a closed Literal) instead of bare `str`;
  the two stamp builders return `dict[str, int | DoctorLinkDuty]` instead of `dict[str, Any]`.
  try-except: the phase added exactly 3 catches and **zero `except Exception`** / zero bare
  except (`git diff | grep '^+.*except '`); `primaries._send_id` dropped its
  KeyError-on-dict-access for `.get()` + a None guard, leaving only `int()`'s own
  validation-as-parsing errors — and I removed the `# type: ignore` my first attempt introduced
  rather than shipping it. The sink hook's 4-type catch was left as-is: it is the mandated mirror
  of the shipped `_report_blood` contract, logs at ERROR through `logger.exception`, and lets a
  BUG propagate. `/prove-pure-move` NOT run — correctly, this is a logic-changing phase, not a
  mechanical move. **Retired-behaviour sweep:** marker phrases = `switch_after_came` ·
  "after she came"/"after-came"/"once she has come" · "only/non-ANNOUNCED" as the rebuildable
  status · `_round_kind_for_send`/`_latest_d1_verdict_payload`/`_DUTY_TO_DOCTOR` ·
  "`is_retake` alone decides secondary". Hits: 0 · 1 (correct new-world wording) · **3 STALE,
  fixed** · 0 · 0. **Doc skills invoked, read IN FULL via Read:**
  `harden-skill/spec-template.md` (73 lines) → drove `docs/system/apps/potential/track-b.md`
  (new §Primaries), `events-catalog.md`, `lab-receive.md`, `docs/system/libs/lab-link.md`, both
  `logging-events.md`; `harden-skill/brain-template.md` (126 lines) → the second pass over T13's
  brain text. `user-template.md` NOT applicable — this phase adds no manager-facing screen or
  button (design §7). look-back: the sweep is what justified this step. T14's symbol greps had
  already gone green, yet three prose sites still told a future reader that only an ANNOUNCED
  send is re-cut — the template's own gate says symbol re-greps check that NAMES exist, not what
  prose CLAIMS, and that is exactly the gap that fired here.
- [x] Step 7: DONE — all 14 tasks complete and the suite green from Step 6; this ledger written
  and staged; hand-off re-aimed at `NEXT: Post-work` via `dev-hand-off`; backlog row synced;
  committed (pre-authorized, never asked). look-back: before writing this I re-checked the two
  things most likely to be quietly wrong at hand-off time — that every NOT-DONE item really is
  recorded (the reschedule carry-forward hole C9, the pre-existing mypy error in
  `test_mcp_producer_ask_doctor.py`, the one observed E2E flake, the model mismatch) and that no
  claim here lacks its evidence. Both hold; the residuals are in the hand-off, not softened.

## NOT DONE / residual (carried into the hand-off)

- `reschedule_send` still loses accepted fills on a post-arrival re-dispatch (C9) — PRE-EXISTING,
  deliberately out of scope, block E owns it. T10 fixed only the two STAMP losses beside it.
- `tests/apps/potential/test_mcp_producer_ask_doctor.py:170` carries a mypy error
  (`"_Staging | None"` vs `"StagingStore | None"`) that is PRE-EXISTING — proven by stashing this
  phase's changes and re-running mypy on the untouched file. Not mine, not touched.
- One observed flake: `tests/apps/potential/scenarios/test_producer_dialog_e2e.py::
  test_two_faces_arrive_as_one_album_with_a_trailing_keyboard` failed once in ~4 full-suite runs
  and passes in isolation; 3 consecutive clean full runs followed. NOT attributed and NOT fixed.
- A SECOND flake WAS found, attributed and fixed in its own commit (`542060d58`): the doctor-tool
  drift-lock read the module-level MCP registry that other suites clear between their own tests.
  Measured — 0 failures in 6 runs at the phase base `cf4118201`, 1 in 3 at `16acc2a1f`, 8/8 clean
  after the fix.
