# Ledger — conveyor-2-fix-3 · Execute session (2026-07-25)

Stage: Execute for fix-3 «lab board». Followed
`docs/development/plans/2026-07-24-conveyor-2-fix-3-plan.md` (2140 lines, 15 tasks) task by
task in strict TDD, one commit per task, entirely in main context (subagents forbidden for
Execute per `.claude/rules/process.md`). All work on `master`, no worktree.

## Step ledger

- [x] Step 1: DONE — `superpowers:executing-plans`: loaded the plan, reviewed it critically
  (no blocking concerns — the plan's own self-verify gate (16 named checks) had already
  passed at Plan), built one todo per task (T1-T15 + Step 6 + Step 7), confirmed via
  `git log` that no task was already done (fresh Execute session, plan's Plan-commit
  `4a34e4db` was the tip).
  look-back: re-checked the plan's "verify via `ls`/`grep` first" flags (T1's
  `test_intake_render.py` home, T2's repo-fixture names, T11's `test_doctor_dispatch.py`
  pattern) against the live tree before trusting the plan's illustrative names — confirmed
  `db_pool`/`cleanup_lab` are the real fixtures (not `lab_repo`/`make_lab_send_row` as the
  plan's illustrative snippets implied), used the real names throughout.
- [x] Step 2: DONE — all 14 code tasks (T1-T14) shipped TDD: ONE failing test per task
  written first and run to confirm it failed for the right reason (RED), then the minimal
  code to pass (GREEN — YAGNI, no extra features), then a REFACTOR pass while green. Applied
  the plan's per-task shift-left spec (strict types, narrow except, structured logging)
  as-you-go, per the domain skills the plan named for each touched file (postgres/async/
  structured-logging).
  look-back: unfamiliar-API check — no `context7` lookup was needed this stage; every call
  shape (aiogram exceptions, asyncpg `jsonb_set`, `structlog`) was already proven at an
  existing call site the plan cited, re-verified against the live file before reuse rather
  than trusted from the plan's citation alone.
- [x] Step 3: DONE — completion gate run fresh + full (never piped) at every task boundary:
  the task's own RED/GREEN commands plus a full `uv run pytest tests/` re-run per task (not
  just the task's scoped test file) — this is what caught 5 pre-existing tests encoding
  now-superseded behaviour (T1 degrade test, T4 has_topic test, T5's 4 eager-topic tests +
  E2E helper, T6 cancelled_rescheduled test, T8 apostrophe-escaping test — see Step 5) before
  they could be mistaken for the task's own scope creep. Final post-T15 check: `uv run pytest
  tests/` → 7849 passed, 2 skipped, 1 xfailed; `ruff check` + `mypy` clean (re-confirmed again
  at Step 6, same counts).
  look-back: confirmed every "done" claim in each task's commit message names its actual
  proving command output, never "should pass" — spot-checked 4 of the 14 commit messages
  against `git show --stat` to verify the cited file list matched the actual diff.
- [x] Step 4: DONE — one small, single-purpose checkpoint commit per green task, in task
  order: `642cc9ef` T1 shared card-layout core (F2-60) · `c42314ca` T2 visit/close date
  (F2-34+доп) · `c69610b6` T3 persisted expand state (F2-54) · `24c52545` T4 no topic button
  on closed send (F2-40) · `d4ae1e11` T5 retire eager topic-at-send (F2-32) · `ad0d2dd9` T6
  delete old board card on reschedule (F2-35) · `a4c02aff` T7 Title Case at passport save
  (F2-30) · `a7494f96` T8 bold verdict word (F2-50) · `8fade4a7` T9 CONCLUSION→analysis arm
  (F2-51) · `3adf86b9` T10 mandatory УЗИ-video slot (F2-56) · `9be85a40` T11 background send +
  watchman (F2-29) · `dbb750be` T12 dry artifact update · `fece2f01` T13 case-bank contract
  texts · `6d472746` T14 knowledge-sync (specs + logging registries). T15 (final gate)
  required no code fix, so no commit for it.
  look-back: verified via `git log --oneline b853ba28..HEAD` that all 14 commits are present
  in the right order with no gap and no task skipped.
- [x] Step 5: DONE — zero plan/design divergences requiring a STOP; five in-task
  reconciliations of pre-existing tests encoding NOW-superseded behaviour (all mechanical,
  in-scope consequences of that same task's own deliberate change, fixed within the task's
  own commit, never deferred): T1's `test_card_caption_degrade_is_html` (F2-60 keeps the
  bold header even in degrade — tightened the assertion instead of asserting zero HTML);
  T4's `test_no_show_card_keyboard_topic_only_when_topic_existed` (tested the exact removed
  `has_topic=True` branch — replaced with two tests for "never shows the topic button");
  T5's 4 `test_send_service.py` tests + the `test_lab_board_e2e.py` `_create_send` helper
  (tested/relied on the deleted `_maybe_eager_topic` — replaced/fixed); T6's
  `cancelled_rescheduled` test (method deleted, F2-35 hard-deletes instead of tombstoning —
  replaced); T8's apostrophe-escaping test (`html.escape(quote=True)` turns `'` into
  `&#x27;` — updated the expected string, confirmed against the existing
  `md_to_telegram_html` precedent that Telegram's HTML parser decodes it correctly). No file
  outside the plan's named scope was touched.
  look-back: re-scanned the plan's task list once more after T14 to confirm none of these
  five reconciliations were actually plan gaps in disguise — each traced cleanly to "old test
  encodes behaviour THIS task deliberately changed," not to a plan error.
- [x] Step 6: DONE — pre-hand-off self-audit, commit `e50f4896`.
  Doc-sync (harden templates, read in full + self-review gate run): `spec-template.md` →
  `docs/system/apps/lab/general-board.md` rewritten (card states/transitions, topic
  lifecycle + 3-lazy-trigger model, resumable-surface + background-post section,
  cancel_send description, status enum, Screens↔files row for `lab_send_watchman.py`) +
  `docs/system/apps/lab/intake.md` fixed beyond the hand-off's named scope (Region
  routing/unclear section described the now-retired per-zone video mechanism; ultrasound
  counts 5/2→6/3, 34/36/11→35/37/12; `_ANALYSIS_ARM` category list; status-line HTML quotes)
  — both done at T14. `spec-template.md` also covers `docs/system/apps/lab/logging-events.md`
  (6 new F2-29 events + `lab_board_card_deleted_on_reschedule`, T14).
  Retired-behaviour sweep (F2-32's eager-topic-at-send retirement, T5): grepped `eager`,
  `has_topic`, `cancelled_rescheduled`, "region routing" across the whole diff + `docs/system/`
  + every touched file's comments/docstrings/tests. 9 stale hits fixed this step (all
  present-tense references to the DELETED eager mechanism, none of them plan-scope code
  changes — comment/docstring/test-comment rewording only): `board_service.py`'s
  `post_topic_anchor` docstring + the "bind thread after anchor" comment (both said "shared
  by ... the eager create_send path", now single-path); `render.py`'s ANNOUNCED-card Mavzu
  comment; `topic_sweep_source.py`'s idle-TTL comment + its test; `test_board_service.py`'s
  `test_post_topic_anchor_pins_and_persists` comment; `test_render.py`'s
  `test_announced_card_keyboard_greens_mavzu_with_jump_url` comment; `test_lab_board_e2e.py`'s
  `test_lifecycle_came` comment; renamed+rewrote
  `test_eager_topic_race_file_before_anchor` → `test_intake_tolerates_missing_header_before_background_post`
  (read `_harness`: it seeds the thread-bound-no-header state via direct repo calls,
  independent of any topic-creation mechanism — the test remains VALID, the race it proves
  now happens via F2-29's background surface post + F2-32's lazy `mark_came` open instead of
  the old eager path, comment rewritten accordingly, not deleted). 2 stale living-doc hits
  fixed: `.claude/skills/dry/cards-lab.md`'s `edit_card_caption` example still showed the
  deleted `has_topic` kwarg (now shows `closed_at`); `docs/system/libs/lab-link.md` still
  described the deleted `cancelled_rescheduled` tombstone caption (rewrote to F2-35's
  hard-delete-on-reschedule + the surviving `cancelled_by_manager` tombstone). `has_topic`
  hits remaining in `docs/development/plans/`/`handoff/` left untouched (ephemeral planning
  artifacts, deleted at Post-work, not living docs). "eager" hits remaining in
  `apps/doctor/**` + its docs left untouched (doctor's OWN eager-topic mechanism is real and
  unretired — its retirement is scoped to fix-4 per `cards-libs-telegram.md`).
  `tighten-types`: read every file this phase touched against the skill's checklist (missing
  attr annotations, `Any`/bare `dict`, `Optional[`, redundant in-body annotations) — zero
  findings; the phase's new code (`lab_send_watchman.py` in full, every touched `__init__`)
  was already fully annotated as-you-go; confirmed via
  `git diff b853ba28..HEAD -- apps/lab libs/telegram/board_card.py
  apps/potential/services/passport_service.py scheduled_jobs.py | grep -E '^\+.*(Any\b|: dict\b)'`
  → empty.
  `try-except`: found the phase's 2 new try/except blocks (both in `lab_send_watchman.py`):
  `_attempt_surface`'s `except _TRANSIENT` — correctly scoped to the one external Telegram
  await, correctly narrow (6 named aiogram exception types) — no change. `run_sweep_once`'s
  per-row `except Exception` — the try block wrapped both the two awaits (external
  Telegram/DB) AND the pure bookkeeping after them (counter increment, dict pop, `_page_row`
  call) under one catch, so a bug IN the bookkeeping itself would have been silently
  misreported as "row sweep failed" instead of surfacing as the real bug it is. Narrowed the
  try to the two awaits only; bookkeeping now runs unprotected after a `continue` on failure
  — behaviour-preserving (no existing test exercises the except-Exception branch;
  re-ran `pytest tests/apps/lab/services/test_lab_send_watchman.py tests/apps/lab/` → 520
  passed after the change).
  Regenerated `docs/system/dry-symbols/` (all 7 shards, `uv run python -m
  tooling.dry.symbols.build_symbols`) — the docstring/comment edits above drifted the
  committed symbol shards (`test_committed_shards_match_code` caught it: line-number shifts
  from a shortened comment).
  Final full-suite + lint/type check after all Step 6 edits: `uv run pytest tests/` → 7849
  passed, 2 skipped, 1 xfailed; `uv run ruff check apps libs scheduled_jobs.py main.py` →
  clean; `uv run mypy apps libs scheduled_jobs.py main.py` → Success: no issues found in 633
  source files.
  look-back: the retired-behaviour sweep is the step most likely to be shallow if rushed —
  re-ran the full `eager`/`has_topic`/`cancelled_rescheduled` greps a SECOND time after every
  fix to confirm no new stale hit was introduced by my own rewording, and a final repo-wide
  sweep to confirm the only remaining "eager" hits are doctor's own (unretired, out of
  scope) or unrelated word senses (`claude_process_manager.py`'s "eager-rules normalizer",
  potential's "answering eagerly" — different meaning entirely, not this phase's mechanism).
- [x] Step 7: DONE — this ledger (replacing the Plan-stage ledger this file held before
  Execute), the hand-off update (Execute row ticked with commit `e50f4896`, NEXT: Post-work),
  the backlog row update, all committed together.
  look-back: confirmed the hand-off's `## NOT DONE / residual` and `## Self-review` sections
  are refreshed with THIS stage's own findings (not just carrying forward Plan's, which
  described Plan-time risks that are now resolved) — see the hand-off file itself.
