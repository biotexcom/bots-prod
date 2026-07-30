# Step ledger — conveyor-2-fix-3 EXECUTE (2026-07-30, sessions B+C, tasks T10–T21)

Deliverable: the twelve task commits `75683f503..` on `master`. This file REPLACES the fix-3
Plan ledger (that copy lives in `git log`).

## Step ledger

- [x] Step 1: DONE — `superpowers:executing-plans` invoked; plan (all five amendment blocks),
  design §4.9–§4.20 and the hand-off read in full; one todo per task T10–T21; resume point taken
  from `git log` (session A's T1–T9 at `c112da801` plus the three owner-driven post-checkpoint
  commits `f1c69d112`/`e25ac8913`/`46906b0d6`) — no finished task was re-run. look-back:
  I re-checked that those three commits were NOT plan tasks before starting, so T10 really was
  next; what I missed was that the hand-off's «session B = T10–T21» scope had to split again at
  T19's owner gate — this ledger therefore covers two sessions.
- [x] Step 2: DONE — every task ran RED first and each RED is named in its own commit: T10 (the
  tool committed the switch after came), T11 (the header printed the press day), T12 (no bar,
  date in the header), T13 (the lab-no-show accordion was empty), T14 (the switch reason was
  read by nobody), T15 (mutation-proven — splitting `render_main_card` reds both cases), T16
  (the press awaited the anchor inline), T17 (the bootstrap posted + pinned), T18 (an operator's
  General text passed through; a girl-less deliver reached the lab), T19 (three brain drift-locks
  red). `context7` was not needed — no unfamiliar library entered this phase. look-back: I
  re-read each DoD against what shipped; the one task without a real red is T15, a guard by
  design — I compensated with the mutation proof instead of claiming one.
- [x] Step 3: DONE — every completion gate was a FRESH unpiped full `pytest tests/` (never a
  subset as the done-claim); last run **8386 passed, 7 skipped, 1 xfailed**.
  `superpowers:systematic-debugging` drove every surprise to root cause rather than a
  guess-patch (the three mock-shape chases, the `if True:` dedent, the E2E snapshot validation
  error). look-back: I re-checked that no commit's evidence line came from a filtered run —
  the `-p no:randomly` runs were iteration loops only.
- [x] Step 4: DONE — twelve single-purpose commits: `75683f503` T10 · `89794ef53` T11 ·
  `1179cabdd` T12 · `d5995a8ec` T13 · `29e2daa07` T14 · `88eccda72` T15 · `398b56e7f` T16 ·
  `3d0cab3d7` T17 · `ec386dc7c` T18 · `b8e68c7e5` T19 · `df4a95aa4` T20 · this one T21, plus
  `ba5a05c22` (plan amendment) and `b02a42f9a` (the session-B hand-off). look-back: I re-read
  the log for single-purpose-ness; the only multi-subject commit is T18, deliberately — its
  three deletions all exist because ONE input existed.
- [x] Step 5: DONE — five divergences STOPPED the code and amended the PLAN first: T11 B1/B2,
  T12 C1–C4, T13 D1–D3, T19 E1/E2. No file outside the plan's set was touched except the ones
  those amendments name, and the design was never silently overridden: where its verbatim
  collided with a green guard (E1, Cyrillic in an English-only brain) the MEANING shipped and
  the amendment records the alphabet change. look-back: I re-checked D3 hardest — it deletes a
  manager-facing line, so I confirmed the design's data premise really is absent from the code
  (a retake send carries the whole panel) before removing anything, and carried the question to
  the owner as a 🟡 instead of inventing a field.
- [~] Step 6: PARTIAL — the doc half done, the two audit skills NOT run. DONE: the
  knowledge-sync gate with `spec-template.md` and `brain-template.md` READ IN FULL before
  writing — T19 ran the brain-template self-review gate (interface tokens re-grepped, English
  skeleton, harness scope untouched, correctness-critical halves in code), T20 ran the
  spec-template 100%-match gate over `docs/system/libs/lab-link.md` ·
  `apps/potential/producer-dialog.md` · `apps/lab/general-board.md` · `apps/lab/intake.md` ·
  `apps/potential/lab-receive.md` + both `logging-events.md` registries, and the user-template
  RULE (zero technical tokens in a manager skill) was applied to
  `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md` — that template was NOT read
  in full, only its cross-referenced rule. The retired-behaviour sweep ran with its phrase list
  (`note_uz` · `outcome_mismatch_banner` · `board_files_pass` · `unfinished_confirms` ·
  `intake_general_file` · `_run_general_relay` · «general: true» · «lab note» · the old board
  caption words) across the diff, `docs/system/`, `ai/` and every touched module: 0 live hits,
  4 legitimate `note_uz` residues + 3 `unfinished_confirms` residues (both listed under Gate
  evidence). NOT DONE: `tighten-types` and `try-except` were not invoked — mypy strict over all
  75 changed files is the only type evidence, and the except-narrowness of the new code rests on
  review, not on that skill's pass. Post-work inherits both. look-back: I re-checked what «read
  in full» I could honestly claim and downgraded user-template from a claim to a residue rather
  than let the ledger overstate.
- [x] Step 7: DONE — this ledger; the hand-off flipped to `NEXT: Post-work` carrying the T17
  prod deploy note; the backlog row synced to the same NEXT. selfheal journal: 0 observations
  across both sessions (honest zero — no estate defect tripped; the nine plan corrections went
  into the PLAN, the cycle's own artifact, not the estate's). look-back: I re-read the
  hand-off's integrity list before committing — every tick carries a real hash, the residual
  section names the three pre-existing `libs/vision` mypy errors as NOT this phase's, and the
  self-review reports findings without grading its own repair.

## Gate evidence (T21)

- `pytest tests/` → **8386 passed, 7 skipped, 1 xfailed** (full suite, unpiped).
- `ruff check` + `ruff format --check` over the 75 changed `.py` files → clean.
- `mypy` over the same set → 3 errors, ALL in
  `libs/vision/{transcribe,gemini_reader,classifier}.py` and ALL reproducible at the session-A
  checkpoint (`git checkout 8567e8d42 -- libs/vision/` reproduces them) — pre-existing
  google-genai stub drift, untouched by this phase. Carried to the hand-off as a residual.
- Mock parity: the phase introduced NO new `bot.<method>` — every Telegram method it uses
  (sendPhoto/sendDocument/sendVideo/editMessageText/editMessageCaption/editMessageReplyMarkup/
  createForumTopic/editForumTopic/pinChatMessage/unpinChatMessage/deleteMessage/getChat) is
  already routed in `tests/mock_server`, so `/mock-sync` was not required.
- Grep gates: `outcome_mismatch_banner` 0 · `board_files_pass` 0 · `intake_general_file` 0 ·
  `_run_general_relay` 0 · `note_uz` 4 (the create + drop migrations, a count comment, an
  unrelated `doctor_note_uz`) · `unfinished_confirms` 3 (both migrations + the count comment).
- Cyrillic: the brain English-only guard is green; the two RU/UZ template families added this
  phase (`BoardTemplates` state lines, `TopicGroupTemplates.write_in_girl_topic`) carry both
  halves with UZ-branch tests.
