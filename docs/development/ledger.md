# Ledger — conveyor-1-fix-4 · Execute session · 2026-07-09

## Step ledger
- [x] Step 1 (Start — executing-plans): DONE — plan read top-to-bottom (1707 ln, both pages); `git log` checked (Plan commit `1b52329a` was the resume point, no Execute tasks done); 18 todos created (TaskCreate #1–#18). Skipped worktree/subagent/merge sub-steps (house rules).
- [x] Step 2 (TDD per task): DONE — 17 code/brain tasks each RED→GREEN→commit. RED proven for every code task (TypeError/ImportError/AttributeError for new symbols; behavioural asserts for #1/#6/#7/#8/#10; Task 10 general-E2E RED confirmed by stashing the handler). Domain skills read at their trigger points: `dev-ai-brain` (Tasks 15–16), `dev-system-spec` (Task 18). Strict types + narrow excepts + structured logs written as-you-go.
- [x] Step 3 (Verify before done): DONE — each task's proving command run FRESH; claimed green only on the printed pass count. Systematic-debugging not needed (no failure survived a task's own gate). Two plan divergences caught by reality and handled per §5 (below), never guess-patched.
- [x] Step 4 (Checkpoint commits): DONE — one small commit per green task (17 feature/docs commits + 3 plan-amendment commits + 1 lint commit + 1 knowledge-sync commit); `git log` is the durable ledger. Stage + commit in SEPARATE Bash calls (require-selfverify hook).
- [x] Step 5 (Divergence/scope): DONE — 3 plan-vs-reality divergences STOPPED-and-amended-the-plan-first, each its own commit: (a) Task 10 E2E `json.loads(row["payload"])` would crash — `test_pool` has the JSONB codec (`_init_connection`) so payload is already a dict → amended to `row["payload"][...]`; (b) Task 14 — a THIRD `dob=None` test (`test_insert_runs_on_the_transaction_connection`) the plan/GOTCHA missed also had to get a real dob; (c) Task 17 — `test_dif_program_guard.py::test_donor_program_pops` also pinned the OLD donor-popup string. No design change needed; no unnamed config/deploy/security file touched (the only rule/registry edit — `timezone.md` — is the plan's own applied-sync).
- [x] Step 6 (Pre-hand-off self-audit): DONE — `tighten-types`/`try-except` pass over the whole diff: all 3 new excepts narrow (`PassportDobMissingError` · `(TypeError, ValueError)` · `OSError`), zero `except Exception` added; typing tight (`MediaAttachment.kind`/`_media_for` local = `Literal["image","document"]`, `deliver_committed: bool`, `AGE_STOP_BLOCKED_ACTIONS: frozenset[CardAction]`, `add_dirs: tuple[str,...]`, `PassportDobMissingError` typed). `/lint` (ruff+mypy) clean on all 33 changed files (one mypy fix: Literal-narrow in `_media_for`; ruff removed a stale `PLR0915` noqa + import order). Docs finalized to shipped code (`dev-system-spec` gate): vision-capture · producer-dialog · lab-receive · card-modes · main-card; manager skill synced in Task 17; brains authored per `dev-ai-brain`. NOT a mechanical-move phase → `/prove-pure-move` N/A.
- [x] Step 7 (Finish): DONE — full suite green (`pytest tests/` → 6128 passed · 1 pre-existing xfail); this ledger; hand-off `NEXT: Post-work` + backlog row updated next; commit pre-authorized.

## Verification evidence
- Fast subset: `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/ tests/apps/lab/` → 5717 passed, 1 xfailed.
- Full cross-cutting: `pytest tests/` → 6128 passed, 1 xfailed.
- `/lint`: ruff «All checks passed», mypy clean on the 33 phase files.

## NOT DONE (honest)
- **Task 18 Step 4 — LIVE broken-Gemini acceptance: NOT DONE.** The run is the owner's
  interactive Telegram-client procedure (drive a raster form + passport + PDF + УЗИ video
  through the lab/producer intake against the LAB dev bot with the Gemini eye broken) and
  needs the local Bot API container for the >20 MB УЗИ video — the container is DOWN in this
  environment (`docker ps` shows no bot-api), and an autonomous session cannot act as the
  Telegram user sending the files. Not attempted (breaking the running dev bot's Gemini eye
  for a run that cannot be completed would only disrupt the shared LAB env). The fix mechanism
  is spike-proven (design §4.5 · `others/spike_fix4_direct_image.py`) and covered by the full
  unit/E2E suite; the live end-to-end acceptance + the brain-behaviour re-runs (#2 R2 · #3 O3 ·
  #4 trail-scan, which have no unit test by design) remain for the next live-acceptance session.
