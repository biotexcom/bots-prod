# Ledger — conveyor-2-fix-4 · Execute session (2026-07-25/26, Opus 5)

Stage: Execute for fix-4 «doctor delivery & cards» (`dev-execute`), 15 tasks
from `docs/development/plans/2026-07-24-conveyor-2-fix-4-plan.md`. Main checkout
on `master`, no worktree, no subagents (house rule). The previous session's Plan
ledger lives in commit `3c5c3007`.

## Step ledger

- [x] Step 1: DONE — `superpowers:executing-plans` invoked; the plan read IN FULL
  (1829 lines, three reads), plus the hand-off, the ledger rows the plan cites
  (F2-55-доп-2 L1323-1411, F2-57, F2-59, F2-60, F2-62, F2-08), and the code each
  task names. `git log` checked for already-done tasks: none — the phase started
  at `3c5c3007` with zero source commits. One todo per task (15).
  look-back: I re-derived the plan's own §1.2 file:line claims as I touched each
  file rather than trusting them; every one held. What I did NOT do up front —
  and should have — was check the plan's BLAST-GREPs myself before starting T3;
  re-running its own grep command found three consumers the plan had missed
  (below), so the lesson is that a plan's enumeration is a starting point, not a
  finished list.

- [x] Step 2: DONE — TDD per task, `superpowers:test-driven-development`. Every
  task ran RED → GREEN → regression; the two whose RED could not be produced by
  a new test alone were PROVEN red by stashing the source and re-running
  (`git stash push apps/doctor/services/board_service.py` →
  `doctor_card_copy_lost` absent → pop; same for the lab half). T10's two guards
  were declared expected-GREEN in the plan and were green on the first run, so
  fix-1's idempotency layer did close that gap — recorded, not dressed up.
  Domain skills read for the files touched: `error-handling.md`, `logging.md`,
  `templates.md`, `testing.md`, `architecture.md`, `database.md` (all
  auto-loaded rules, in context in full) + the `dry` cards for every component
  reused (`board_card`, lab `card_ops`, `media_albums`, `dm_files`). `context7`
  NOT invoked: this phase adds no library — the one external fact it leans on
  (`FSInputFile(path, filename=…)`) was proven against the installed aiogram by
  the Plan and re-proven here by a passing test that names a file.
  look-back: the RED-by-stash trick is the honest way to prove a test that was
  written after its implementation. I used it twice; a third case (T13's
  category map) I did NOT stash because the module did not exist at all, so the
  ImportError was the RED.

- [x] Step 3: DONE — every completion gate ran `uv run pytest tests/` FRESH and
  UNPIPED (the full suite, per testing.md §1: enumerated subsets are banned as
  "the" command), reading the exit summary line. Final: **7940 passed, 2
  skipped, 1 xfailed**. `ruff check` + `ruff format` + `mypy` on every changed
  file at every commit; `mypy apps/ libs/` clean over 631 source files. Two
  surprises were root-caused, not patched: the clock-freeze drift-lock fired on
  a COMMENT of mine that named `business_today()` (reworded the comment — the
  guard greps prose it cannot distinguish from code), and the action-icon
  drift-lock fired on emoji in a docstring (same class).
  look-back: I never claimed green from a subset. The one place I nearly did was
  after T11, where `tests/apps/doctor/` was green while the shard drift-lock in
  `tests/tooling/` was red — the full-suite rule caught it.

- [x] Step 4: DONE — 19 commits, one per green task plus the plan amendment, the
  T6 prose sweep, the two Step-6 audits and this close. `git log --oneline
  3c5c3007..HEAD` is the progress ledger: T1 `287fb7db` · plan amendment
  `f49cf369` · T2 `4a4da5fc` · T3 `612263e8` · T4 `d249f6e5` · T5 `4eb87ed4` ·
  T6 `707afa47` + sweep `ec3f2433` · T7 `9155c459` · T8 `308b2ce4` · T9
  `66421fd8` · T10 `fe52a3dc` · T11 `80f77686` · T12 `52751aa4` · T13
  `02ec658a` · T14 `c60434a7` · T15 `38fe1795` · Step 6 `792525c8` + `690ac7b1`.
  look-back: every commit message carries its own evidence line (the command and
  its result), so a reader after a compaction can trust the history without
  re-running anything.

- [x] Step 5: DONE — ONE divergence found and handled by amending the PLAN
  FIRST, in its own commit (`f49cf369`), before writing any code: the plan's
  `checklist_blocks(cs, labels)` fallback is the ONLY production path (the 📋
  handler passes `cs=None` unconditionally, `handlers.py:92`), and the doctor may
  not import `apps/lab`'s panel table to map a label back to its kind — so the
  kind is now persisted WITH the label (`ChecklistEntry`). Three smaller,
  in-task divergences are recorded in their own commit bodies rather than the
  plan: `question_caption` stays in `render.py` instead of being inlined into
  the service (same bytes, escaping stays in the render layer); `_post_board_card`
  now reads the `CaseHeader` instead of the `CollectedSet` (the F2-62 recreate
  path holds no collected set); `libs/telegram/group_sender.py` — a file the plan
  did not name — widened three parameter types to `InputFile | str`, which is
  what aiogram already accepts (type-only, no behaviour).
  look-back: the plan-amendment rule earned its keep. Writing the amendment
  forced me to state WHY the fallback mattered, and that sentence is what made
  the `ChecklistEntry` design obvious.

- [x] Step 6: DONE — `tighten-types` (one real tightening: the doctor spelled
  the file-kind Literal inline in four places while `libs.models.enums.FileKind`
  existed; `_FILE_EXT` is now key-typed) then `try-except` (no change needed —
  the phase's two new blocks each wrap ONE call, `blob.download` and the
  `DoctorVerdictKind(value)` constructor whose ValueError IS its validation API;
  the card_ops catches were not widened, they now REPORT instead of swallowing).
  Both in `792525c8`. NOT a mechanical-move phase → `/prove-pure-move` correctly
  skipped. **Doc skills invoked:** `harden-skill/spec-template.md` — READ IN FULL
  via the Read tool, then its self-review gate run over every file synced:
  `docs/system/apps/doctor/core.md` · `verdict.md` · `logging-events.md` ·
  `docs/system/apps/lab/general-board.md` · `logging-events.md` (+ the generated
  `FEATURES.md`). `user-template.md` N/A — this phase changed no manager-facing
  skill (`ai/surfaces/qa-assistant/**` untouched); `brain-template.md` N/A — no
  `ai/**` edit (brains change only at the Conveyor-5 polygon). Retired-behaviour
  sweep (`690ac7b1`): 15 marker phrases greped across code + specs + skills; 11
  came back 0, and 4 real stale PROSE claims survived the symbol-level sync
  («posted + pinned» in verdict.md's description, its Screens row, the generated
  FEATURES.md, and a logging row) — all rewritten.
  look-back: the sweep is what the symbol re-grep cannot do, exactly as the rule
  says. My T15 pass checked that every cited symbol EXISTS and still missed four
  sentences claiming the old world. I also caught two of my own template
  violations on re-read (a bare-RU owner quote, and RU caption fragments without
  their UZ mirrors — now covered by one convention note pointing at the
  templates module).

- [x] Step 7: DONE — this ledger, then the hand-off (`NEXT: Post-work`) + the
  backlog row, committed together (pre-authorized), then `/clear`. No merge, no
  PR, no deploy — the Post-work chain owns those.
  look-back: what I owe the owner in the chat is the findings table, including
  the two decisions only he can make (the donor-forward sweep for the new verdict
  kind, and the ultrasound zone names printing as full panel labels). Neither is
  a blocker; both would otherwise be invisible to him, since he reads only chat.
