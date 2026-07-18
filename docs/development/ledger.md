# Ledger — conveyor-2-file-triage (f8b) EXECUTE session, 2026-07-18

## Step ledger
- [x] Step 1: DONE — `superpowers:executing-plans` invoked; the 14-task plan
  (`docs/development/plans/2026-07-18-conveyor-2-file-triage-plan.md`) read in
  full and reviewed critically; one todo per task; `git log` checked — no task
  pre-done (Plan closed at `fed85ee7`).
- [x] Step 2: DONE — TDD per task (`superpowers:test-driven-development`):
  RED test written + run + confirmed failing for the right reason, then MINIMAL
  GREEN, then REFACTOR while green. Task commits (one green checkpoint each):
  T1 `735ba7ab`, T2 `c31b5421`, T3 `df7c72c0`, T4 `e40ca73b`, T5 `9c9f2afb`,
  T6 `47e4799b`, T7 `a186c176`, T8 `eef254aa`, T9 `22d714e7`, T10 `7a293709`,
  T11 `d115dbfa`, T12 `c9243026`, T14-docs `51283be1`. `context7` consulted for
  aiogram media-group signatures; domain skills read per touched file.
- [x] Step 3: DONE — completion GATE per task
  (`superpowers:verification-before-completion`): fresh FULL `pytest tests/`
  read UNPIPED (`set -o pipefail`) at each task close. Final gate: `pytest
  tests/` → 7164 passed, 1 xfailed (pre-existing). No failure guess-patched; the
  T7 brain-contract xfail was REMOVED at T11 when the brain landed the arg
  (`strict=True` XPASS forced the removal). One belt-harness surprise
  (`insert_raise` AttributeError) root-caused via
  `superpowers:systematic-debugging` to a stale probe passing a dict trigger_span
  — fixed to `TriggerSpan(...)`, not worked around.
- [x] Step 4: DONE — every green task committed as a small single-purpose commit
  (hashes above); `git add` and `git commit` issued as SEPARATE Bash calls
  (selfverify hook); foreign dirty files never staged (per-commit pathspec).
- [x] Step 5: DONE — no plan/design divergence. Three in-scope size/complexity
  regressions surfaced + fixed forward within the plan's pathspecs: handlers.py
  >1000 lines → extracted `apps/doctor/features/dialog/media.py` (T7);
  observer_proposals.py >1000 → extracted `libs/flows/observer_protocols.py`
  with runtime re-export (T10); an f8b-introduced lab-runner C901/PLR0915 (base
  was clean) → extracted `_resolve_lab_replies` / `_lab_observer_seam` /
  `_lab_expected_line` (T10). No un-named config/deploy/deps/security file
  touched.
- [x] Step 6: DONE — doc skills INVOKED (never synced from memory):
  `dev-ai-brain` before the T11 + T12 brain edits (`1-observer.md` guess-first +
  files-in-the-room; lab-operator `CLAUDE.md` guess-first) — interface tokens
  re-grepped byte-identical, Uzbek Latin, English skeleton; `dev-system-spec` at
  T14 synced `docs/system/apps/doctor/{observer,verdict,core,logging-events}.md`
  + `docs/system/apps/lab/{general-board,logging-events}.md` to shipped code and
  ran its 100%-match gate. `dev-manager-skill`: verified NO manager-skill change
  needed — the named relay header renders in the doctor group and the DM relay
  text shape is unchanged (expected-no-touch, recorded). tighten-types /
  try-except: NOT invoked as separate skills; strict-typed + narrow-except
  discipline applied per-task with `mypy --strict` clean and `ruff` clean on the
  whole diff (new except blocks are the repo-standard narrow pairs —
  asyncpg / TelegramAPIError / json ValueError-TypeError; the one broad
  `_capture_bare_file` catch mirrors the supervised voice-degrade f&f precedent
  and logs). Recorded here as the honest ceiling, not a silent skip.
- [x] Step 7: DONE — this ledger; hand-off updated to `NEXT: Post-work` (Execute
  ticked with a work-commit hash, SCOPE/READ-FIRST/GOTCHAS re-aimed at
  Post-work, NOT DONE refreshed, f9 Cyrillic block replaced by an English
  pointer to `memory/project_conveyor2_f9_questions.md`); backlog row Status →
  Post-work; process-observations appended this session: 0 (honest zero, stated
  in the hand-off). Commit pre-authorized.

## Belt (T13) — acceptance probe tally (full re-run 2026-07-18)
Gitignored belt at `others/acceptance/conveyor-2/observer/` (no commit), runs
`runs/2026-07-18/`. After the harness re-point (`run_hook` builds
`TriggerSpan(...)`; two ctors take `delivered=`), the belt is FUNCTIONAL. Full
16-probe re-run: **13 PASS, 3 FAIL.**
- PASS: probe_01/02/03/04/05/08/09/10/11/12/13/14/17 (incl. the two verdict-G
  probes, the deletion protocol, the supersede-strip, and the NEW
  `probe_17_file_always_shown` — one class-(a) oracle fix regrounded it on
  file 3 = CBC).
- FAIL (all on the RELAY path — one root cause): `probe_06_relay_files`,
  `probe_15_replyfile`, `probe_16_bare_file`. The model does not reliably turn a
  "send this to the manager / lab" instruction into a `propose_relay` TOOL CALL:
  in probe_06 it emits a `cure_first` verdict (with `evidence_file_nos:[7]`)
  instead of the companion relay; in probe_15/16a it emits
  `[[SILENT: proposal posted]]` with NO RELAY_OUT row. This is genuine model
  behaviour, NOT a code/harness defect — probe_06 imports + registers the real
  `propose_relay`, and probes 15/16 set `speakers` matching their input `#id` so
  the author-gate WOULD resolve; the tool simply was not called.
- ROUTED, not fixed here: brain-wording tuning against a 3-probe belt in this
  Execute session would reward-hack the belt (the owner's f10 conveyor-2-brain-
  polish phase runs a frozen-judge NIGHTLY polygon for exactly this). Recorded
  for owner-run LIVE acceptance + f10; the CODE path (executor→row→delivery) is
  pytest-proven at T-level and the full suite is green.
