# Ledger — lab-dob-cross-check · EXECUTE (2026-08-05)

Session model **Opus 5 (1M)** — the owner named it explicitly when starting the session.
`agent-models.md` puts Plan/Execute on Opus 5 + xhigh, which matches; the ONE row that does
not is the brain-wording row, which sends a stage authoring verbatim brain text to Fable +
ultracode. T13 is that task. Reported to the owner in the session's report rather than
self-switched (the rule: the session says so in one line, the owner decides).
Session ran in worktree `lab-dob-design` on `worktree-lab-dob-design` — the backlog row says
the whole cycle runs there and merges ONCE at the end (owner 2026-08-05), which supersedes
the Design hand-off's «merge before Execute» residual. Subagents: ZERO (forbidden for the
WORK of Execute — `process.md` Hard boundaries).

18 tasks (T0a–T0c + T1–T15), 18 feature commits plus 2 plan-amendment commits.

## Step ledger

- [x] Step 1 (`superpowers:executing-plans` — load, review critically, todo per task): DONE —
  invoked the skill; read the plan (1567 lines) and the design (485) IN FULL before touching
  anything, plus queue §8/§9/§11 (4) as the plan's READ-FIRST list demands. `git log` checked
  for already-done tasks: none — the branch held only Design/Plan doc commits. One todo per
  task (18). The skill's worktree / subagent / merge sub-steps skipped per house rules.
  look-back: the critical review paid twice before a line of code — the plan's T0c step 3
  would have handed the MANAGER's passport read a one-field exhaustive schema, and its T0a
  pocket would have been declared but never asked for. Both are recorded as plan amendments
  below, not silently coded around.
- [x] Step 2 (TDD per task — RED, GREEN, REFACTOR): DONE — every task wrote its failing test
  first and the RED was READ, not assumed: `ImportError: cannot import name 'DOB_FIELD'` (T1),
  `AttributeError: REJECTED_WRONG_DOB` (T2), `ImportError: DobMismatch` (T3), 11 red repo
  cases (T4), `TypeError: unexpected keyword 'passport_dob'` (T5), the four
  `FileVerdict − SILENT_VERDICTS` enumerations going `KeyError` exactly as the blast-radius
  table predicted (T2), and so on. DRY in-flow: no third duplicate written, so no extraction
  commit was owed. New public symbols each carry a one-line EN docstring, and their names were
  checked against the `dry` glossary before use (`DOB_FIELD` · `DobMismatch` ·
  `BRAIN_WORDED_VERDICTS` · `MixupOutcome` · `contact_dob` · `arrived_sibling_names` ·
  `resubmit_disarmed` · `MIME_BY_KIND` — nouns for facts, one verb for the one action).
  Repo-wide ratchets (`tests/tooling/dry` + `tests/test_rule_guards_drift.py`) re-run after
  every symbol-adding task, not saved for the end.
  look-back: what I would do differently is the dry symbol shards — I regenerated them by hand
  after the first three tasks before writing a one-line helper. The helper should have been
  the first thing, since every symbol-adding task needs it.
- [x] Step 3 (Verify before claiming done): DONE — invoked
  `superpowers:verification-before-completion` discipline at every task gate: the proving
  command run FRESH, FULL and UNPIPED, its output read. No `| tail` on a proving command.
  `superpowers:systematic-debugging` used on each surprise rather than guess-patching — the
  jsonb double-encode in T4's helper (the pool's JSONB codec re-encodes a Python str bound to
  a jsonb param, so `->>` returned a quoted name), `LabRepository.__slots__` blocking an
  instance-attribute stub in T7, and the C901/PLR0913 ratchets tripping in T3/T11/T12.
  look-back: three times the first red was in my TEST, not the production code. Reading the
  actual failure text instead of assuming the implementation was wrong is what kept those
  cheap.
- [x] Step 4 (Checkpoint commit per green task): DONE — 20 commits, each by explicit pathspec,
  never `git add -u` / `git commit -a`. `96cf39db2` T0a · `19b7353c8` plan amendment (the
  pocket must be asked for) · `589d97b7e` T0b · `3915ca06d` plan correction (the prefetch
  schema arm is LAB-ONLY) · `f235f9540` T0c · `f8f6d56ad` T1 · `ec0563040` T2 · `9d19b2624` T3
  · `98e55966e` T4 · `997e38136` T5 · `6bde14c80` T6 · `846326ab0` T7 · `3d712a75b` T8 ·
  `3083ac679` T9 · `35914933f` T10 · `15f85f599` T11 · `bf294e64d` T12 · `9bac8ffb3` T13 ·
  `d5b3ccd7e` T14 · `156785fad` T15.
  look-back: one wholesale `ruff format` over whole directories reformatted seven files this
  phase never touched. Caught by reading `git status` before the commit and reverted with
  `git checkout --`; the habit is to format only the files the task named.
- [x] Step 5 (Divergence / scope): DONE — TWO divergences found, and the PLAN was amended
  first, in its own commit, before any code. (1) `19b7353c8` — T0a declares a free pocket in
  the schema but T0b never asked the eye to fill it; a declared-and-never-filled pocket is a
  naked promise and queue §8's «a new laboratory needs no schema change» would be inert.
  (2) `3915ca06d` — T0c step 3 said to pass the schema in `VisionPrefetchService._read`, which
  serves the MANAGER's passport prefetch too; unconditional passing would have blanked
  surname/dob/passport_no on every passport read, which is the 2026-08-04 lab break moved one
  surface across. Three smaller in-task deviations are stated in their own commit messages
  rather than hidden: `_with_trail` refactored to take `inp` (it would have hit ruff
  `max-args`), `_record_events` lifted out of `record`'s `mutate` and
  `_dispatch_mixup_answer` out of the fate hook (both C901), because no new `# noqa` of a
  ratcheted family is allowed. No file outside the plan's named set was touched except the two
  stale doc references the retired-behaviour sweep found.
  look-back: the T0c defect is the one that mattered. It was invisible from the task's own
  text and only appeared when I opened `_read` and saw the surface parameter — the lesson is
  that a plan step naming a function is not the same as having read that function.
- [x] Step 6 (Pre-hand-off self-audit + docs + retired-behaviour sweep): DONE.
  `tighten-types`: every value this phase adds was already strict — the audit's only change
  was to justify the one `cast` (the stash's `file_kind` back to its Literal after a JSON
  round trip) instead of leaving it as a bare assertion. `try-except`: the phase adds exactly
  ONE block (the `_mixup_answer` seam in `runner.py`); its `except Exception` is the seam
  CONTRACT — a failure must never un-post the reply the room can already read — and it logs at
  ERROR so the fault still reaches the error topic, so it stays as written. NOT a mechanical
  move phase, so `/prove-pure-move` does not apply.
  **DOC SKILLS INVOKED** — `harden-skill` → `spec-template.md`, read IN FULL and its
  self-review gate run, for `docs/system/apps/lab/intake.md` (§2 rules 3a/3b + the
  DISPUTED_MATCH two-source note, §3 the new parameter + the whole answer round, §11 the
  verdict-class table + both payload key sets) and for
  `docs/system/apps/lab/logging-events.md` (eight new event rows with level and keys);
  `harden-skill` → `brain-template.md`, its self-review gate re-run over the T13 edit to
  `ai/surfaces/lab-operator/CLAUDE.md`. `user-template.md` does NOT apply — this phase adds no
  manager-facing surface and no new user-facing string. `.claude/skills/dry/cards-lab.md`
  updated and re-stamped in the same phase as the component change, per the dry skill.
  `.claude/rules/timezone.md` gets NO row and the commit message says why (date-vs-date, no
  clock read).
  **RETIRED-BEHAVIOUR SWEEP** — phrase list: «NO response_schema» (the 2026-08-04 revert's
  comment) · «_MIME_BY_KIND» (the private name) · «four cases» / «one of the four» (the brain's
  old marker framing). Grepped across the diff, `docs/system/` and every touched file: 0 · 2 ·
  0 hits. The two `_MIME_BY_KIND` hits were STALE PROSE in
  `docs/system/libs/vision/vision-capture.md` and `docs/system/apps/lab/intake.md` §7 — fixed
  in `156785fad`. A symbol re-grep alone would NOT have caught them: the name exists, only the
  prose described the private past.
  look-back: the sweep earned its place on the first try. What I nearly missed is that the
  brain's «which of four cases» sentence is itself a retired claim — the fifth case makes it
  false — and it was caught because the phrase list was written BEFORE grepping, not derived
  from what the grep happened to find.
- [x] Step 7 (Finish): DONE — full suite `uv run pytest tests/` **9169 passed**, 7 skipped, 1
  xfailed · `uv run mypy apps libs main.py` **Success, 661 source files** · `mypy tests/` **27**
  (the ceiling, unchanged) · ruff clean on `apps` + `libs` · `libs/flows/observer_proposals.py`
  **991** lines (cap 1000) · `.claude/skills/dry/cards-lab.md` 119 lines (cap 250) · no new
  `# noqa` of C901 / PLR0912 / PLR0913 / PLR0915 · `grep "tug'ilgan sana" apps/ libs/ ai/`
  EMPTY · Cyrillic sweep over all 36 changed files: only phase labels (ф2/ф3) and real printed
  analysis names, both matching the surrounding shipped convention. Hand-off updated to
  `NEXT: Post-work`, backlog row synced. NOT merged — the owner's word.
  look-back: the one thing I checked and re-checked is the flaky gate — four
  `test_board_service.py` tests fail in roughly one full-suite run in three. I proved it is NOT
  this phase's doing (it reproduces on an untouched tree, never in isolation, and its cause is
  a module-level task set gathered across event loops) and journaled it as `repair 545` rather
  than letting a red run pass as «probably fine».

## Selfheal observations journaled this session

**1** — `repair 545` (gate-friction): `tests/apps/lab/services/test_board_service.py` fails
four tests in roughly 1 full-suite run in 3 with `ValueError: The future belongs to a different
loop`, raised by `asyncio.gather` inside `drain_pending_anchor_tasks`
(`apps/lab/services/lab_send_watchman.py:129`). Cause: `_ANCHOR_TASKS` is a MODULE-LEVEL
strong-ref set, so under xdist a task created on one test's event loop survives into a test
running on another loop and the drain gathers a foreign-loop future. Caught on run 2 of 5
captured full-suite runs; never reproduces in isolation (3 clean lab-only runs). NOT this
phase's code — lab-dob-cross-check touches neither the watchman nor board_service.

## NOT claimed

- **T0c's live acceptance is DONE and its output is in the hand-off** — but it read the corpus
  bytes INLINE (`Part.from_bytes`) rather than through a `gs://` URI, because a corpus file has
  no GCS object. The model, the prompt, the schema, the config and the parser were all the
  production ones; the Telegram→topic path was not exercised.
- The disarmed re-run, the mix-up question and the wrong-dob fork are proven by tests against
  the real Postgres, the real FSM storage and the real matcher — but NOT by a live drop into a
  dev lab topic. That is Post-work / owner acceptance.
