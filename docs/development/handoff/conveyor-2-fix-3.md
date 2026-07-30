# Hand-off — conveyor-2-fix-3

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-3".
**Design:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-plan.md` (the 21-task execution route,
now carrying FIVE **Execute amendments** blocks — T1, T8, T11, T12, T13 — that correct the plan
against reality).

## Checklist
- [x] Design · commit `b9dfdcf0`
- [x] Plan · commit `b9adbad27`
- [x] Execute · session A (T1–T9) `c112da801` · session B (T10–T18) `ec386dc7c` ·
      session C (T19–T21) `df4a95aa4` + the T21 gate commit
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Twenty live-acceptance fixes of 2026-07-30 (items a–t): deterministic MRZ validation at read
time, the staged-code confirm (no model in the ✅ press path), a two-way instant-mirror bus,
list↔card accordion parity + date parity, the type-aware file sender, the lab-board
progress-bar redesign, General-topic lockdown, and six brain-text amendments (C32–C35 family).

## LOCKED decisions
- Item (f) mechanism = STAGED TOOL CALLS (design §2 matrix, A=460). **SHIPPED in T2/T3.**
- Dates (owner in-session 2026-07-30): COLLECTED = collection-finished day · CANCELLED = cancel
  day · NO_SHOW = missed appointment date · ARRIVED = came day. **SHIPPED in T11.**
- No-send lab ask REFUSES until dispatched (owner in-session). **SHIPPED in T18.**
- The lab General-DIALOG arm is DELETED with item (t) — owner approved this scope extension.
  **SHIPPED in T18.**
- `outcome_mismatch_banner` deleted with NOTHING user-facing in its place. **SHIPPED in T4.**
- The press says NOTHING to the manager and pages the error topic (owner 2026-07-30, superseding
  design §4.6's two toasts). **SHIPPED in `f1c69d112`.**
- Doctor surfaces are OUT of the mirror scope (owner: «врачей не трогай вообще»). Held through
  session B: the only `apps/doctor` edits are the T18 relay-executor kept-pending arm (the port
  narrowing forced it) and the T17 instruction-post deletion (item s names the doctor board
  explicitly).
- One phase, no sub-phase split; Execute runs in as many sessions as it needs, with the plan's
  task commits as the resume point.
- Brain deltas were re-shown to the owner in chat and applied VERBATIM from design
  §4.1/4.2/4.6/4.7/4.11/4.14/4.15/4.19 after his go («делай все таски до конца», 2026-07-30).
  **SHIPPED in T19** — three of them ship their MEANING in English because the brains are
  English-only by a green guard (plan amendment E1).
- Plan-stage additions (never re-litigate): `confirm_turn` STAYS in `libs/flows/brain_dialog.py` ·
  the mirror hooks ALL THREE candidate_events write paths · skip_push = ContextVar · sync/background
  press split and the precedence map are CODE-pinned.
- **Execute-stage additions (sessions A+B) — all recorded in the plan's amendment blocks:**
  A1–A6 (T1) · A1–A5 (T8) · B1–B2 (T11: `CardDates`, collected day from the snapshot) ·
  C1–C4 (T12: bar floor, retired layout deleted, tombstone unified, `_has_checklist`) ·
  D1–D3 (T13: the channel switch was a no-op, `retake_labels` cannot be derived).

## SCOPE of next step
Post-work — invoke `dev-post-work`. Execute is COMPLETE: all 21 tasks shipped, the full suite is
green, and the ledger (`docs/development/ledger.md`) carries the gate evidence. Post-work owns
the review fan-out, the `/lint` → `/test-quality` → `/audit` chain, the two audit skills Execute
did NOT run (below), and the phase's close-out.

## READ-FIRST
1. `docs/development/ledger.md` — the Execute gate evidence, including the honest PARTIAL on
   Step 6.
2. `git log --oneline 8567e8d42..HEAD` — twelve task commits, each with its own RED + evidence.
3. The plan's FIVE `**Execute amendments**` blocks (T1, T8, T11, T12, T13) plus the T19 block —
   the corrected truth where the plan and the code disagreed.
4. The design's §4.1–§4.20 — what each item was FOR, when a review finding needs its intent.

## GOTCHAS
- **`_page_row` in `lab_send_watchman.py` takes its re-arm dict as the FIRST argument** (T16):
  the board-card half and the anchor half keep separate page state.
- **`open_topic` returns BEFORE the anchor card exists** (T16). A test asserting the anchor must
  `await drain_pending_anchor_tasks()`, and a mocked `repo.get` must return the BOUND row on the
  second read.
- **`card_caption` takes `dates: CardDates`, not `closed_at`** (T11) — resolved once per render
  by `card_dates_for(repo, send)`.
- **The ⬜ glyph is shared** by the progress bar and the checklist (T12) — assert «expanded?» via
  a line STARTING with «⬜ » / «✅ » (`_has_checklist`).
- **`LabDispatcher.deliver` type-requires `send_id: int`** (T18) — a caller with an optional send
  refuses BEFORE the port.
- **`AsyncMock(spec=LabRepository)` needs its read methods stubbed** (`came_at`, `closed_at`,
  `read_snapshot`, `manager_pseudonym`) — this cost time three times.
- The dry gates run on EVERY commit: regenerate the symbol shards
  (`uv run python -m tooling.dry.symbols.build_symbols`) as the LAST step before `git add`.
- `others/` is GITIGNORED — the T17 sweep script is not in the repo; the prod recipe is below.

## DEPLOY NOTES (carry to the merge)
- **The instruction-post sweep has NO prod half — CORRECTED by the owner 2026-07-30.** The
  earlier note here claimed a pinned instruction message «already sits in every prod lab +
  doctor group». It does not: prod (`main`) is at `6478d6c4c` (2026-06-19, 1961 commits behind
  `master`), so the whole medtrack conveyor — lab groups, doctor groups, their boards — has
  never run there. Nothing was ever posted, so nothing needs deleting. When the big bang lands,
  the shipped code posts no instruction at all, so the message can never appear.
  DEV was swept on 2026-07-30 (lab -1004370414350 msg 568, doctors -1004395148425 msg 2326 /
  -1004349282840 msg 604) — that was the only place it existed.
- Nothing else in this phase needs a deploy-time action; the two drop migrations from session A
  apply automatically at startup.

## NOT DONE / residual (mandatory)
- **`tighten-types` and `try-except` were NOT invoked** (ledger Step 6, PARTIAL). mypy strict over
  all 75 changed files is the only type evidence; except-narrowness rests on review. Post-work
  inherits both passes.
- **`user-template.md` was not read in full** — only its cross-referenced rule was applied to the
  one manager skill this phase touched.
- **Three pre-existing mypy errors in `libs/vision/{transcribe,gemini_reader,classifier}.py`**
  (google-genai stub drift) — reproducible at `8567e8d42`, NOT this phase's, untouched. They will
  surface in Post-work's `/lint`; they are not a fix-3 regression.
- **No E2E proves the lab→manager repaint through the real mock server** — the mirror is covered
  by unit tests + the graph tests. A scenario-level proof belongs to Post-work.
- **«Сдаёт: …» is deleted, not re-sourced (T13/D3) — and the re-source belongs to CONVEYOR-4.**
  Nothing in the data records WHICH analyses a re-take covers, because a re-take send still
  carries the whole program panel. Naming them needs partial re-take itself, which is
  Конвейер-4's scope («Другое — пересдача / внешний консультант»,
  `2026-07-02-conduit-0-foundation-design.md:70`; §305 «Исполнение пересдачи — Конвейер-1/4»).
  NOT an open owner question and NOT a fix-3 residue to chase — owner, 2026-07-30: «это
  конвеер 4 посмотри».
- `format_candidate_state_lines` (`render/formatting.py`) has NO production caller — tests only
  (T13/D2). Whether it should exist is a Post-work question.
- The mirror never repaints `SCREEN_DIALOG` by design; `submenu_a`/`submenu_b` are repainted per
  track since `46906b0d6`.
- selfheal journal: 0 observations this session (honest zero — no estate defect tripped; the five
  plan corrections went into the PLAN, which is the cycle's own artifact, not the estate's).

## Self-review (mandatory)
- **What I did twice:** mock-shape friction cost three separate RED-chases (`repo.came_at` in
  T11, `read_snapshot` + `manager_pseudonym` in T12, `repo.get` returning an unbound row twice in
  T16). Each time the production code was right and a bare `AsyncMock(spec=LabRepository)` was
  the liar; the existing files already hand-stub `closed_at.return_value = None` seven times.
  Repair candidate: a `make_lab_repo()` factory in `tests/apps/lab/conftest.py`.
- **What I missed first time:** T13's plan step described a fix that was already in place — the
  defect was one layer down, in what `build_idle_line` READ. Reading the rendered output before
  the plan's file list would have found it in one pass. Same class in T19: the design's verbatims
  had never been checked against the English-only brain guard, so three of them reached the file
  and were bounced by a test instead of by the design.
- **Where time leaked:** the symbol-shard regeneration reds the suite AFTER a full run, so most
  commits paid a second 30-second cycle. It is now written into the gotchas as a pre-`git add`
  reflex.
- **What could be simpler:** T18 deleted three «General» code paths that existed because ONE
  input existed. The simplification is to grep for the input's SHAPE (`thread_id is None`) rather
  than its NAME — `runner.py`'s arm carried no «general» in its identifier and a name-only sweep
  would have missed it.

## NEXT
Post-work — invoke `dev-post-work`.

## OUT of scope
Doctor-surface mirroring; archive/trash/обзвон gating; conveyor-5 polygon items; the
per-performer question render row; the WAITING_* stranded-button catch-all; the group
(doctor/lab) confirm press mechanics; `confirm_turn`/`_confirm_turn_body` in
`libs/flows/brain_dialog.py` (doctor's engine).
