# Hand-off — medtrack/LAB2d (УЗИ slotting brain — video routing)

> Cross-session hand-off for the `LAB2d` phase. A fresh `/clear`'d session reads
> THIS file first, then acts. Updated + committed at the end of every cycle step;
> deleted at Post-work completion. Backlog row: `.claude/rules/development-plan.md` →
> ### medtrack. This file is freely editable + auto-committed (no asking). Execute is
> DONE — Post-work is next.

## Progress
- [x] Design     → 1739f65f (`docs/plans/2026-06-27-lab2d-uzi-slotting-brain-design.md`; re-scoped to verified code)
- [x] Plan       → 6d5c2ece (`docs/plans/2026-06-27-lab2d-uzi-slotting-brain.md`; TDD steps + skill audit trail)
- [x] Execute    → 2886fc2b · 95bfafba · 149ae89e · beffff4f · 1aba500e (5 TDD tasks, all green; full suite 4986 passed / 1 xfailed)
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → ### medtrack (READ the whole file per its mandate)
- Design (LOCKED, 3 fixes, file map, pre-mortem): `docs/plans/2026-06-27-lab2d-uzi-slotting-brain-design.md`
- Plan (5 TDD tasks, exact edits/commands, spec re-review): `docs/plans/2026-06-27-lab2d-uzi-slotting-brain.md`
- Parent design: `docs/plans/2026-06-18-lab-system-unified-design.md`; build spine: `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md`

## NEXT — Post-work
Clean session. `.claude/rules/development-plan.md` § Cycle step 4 — READ the WHOLE
`development-plan.md` + `CLAUDE.md` first. Then run the post-work **STRICTLY
SEQUENTIAL, no skip / no reorder / no parallel** (development-plan.md § Post-work):
1. `/lint` — ruff + mypy + PyCharm diagnostics. Fix all. Main context.
2. `/test-quality` — hypothesis + manual mutation analysis. Main context.
3. `/audit` — complexity, dead code, security, typing, error handling. Main context.
4. `/pr-review-toolkit:review-pr` — **subagents REQUIRED (the ONLY step where allowed)**;
   one pass each (code-review / simplifier / silent-failure / type-design / comment /
   test-coverage) over the full `master..HEAD` diff. If subagents are UNAVAILABLE, SKIP
   this step and REPORT — do NOT fall back to a single-context review. Fix every finding.
5. `/commit` — main context.
Then: tick Post-work in this hand-off, DELETE this hand-off file AND the LAB2d backlog
row from `.claude/rules/development-plan.md` (PHASE COMPLETION mandate), and SEED the
next medtrack phase's hand-off (see "After Post-work" below) → commit → `/clear`.

### Review the Execute diff before post-work
`git log --oneline master..HEAD` → the 5 Execute commits above (2886fc2b…1aba500e).
The shipped change set (all green, no regression):
- `lab/services/slotting.py` — `apply_slotting(..., file_kind=None)`; gate is now
  `if inp.is_ultrasound is False or (is_video and inp.is_ultrasound is None): NOT_AN_ULTRASOUND`
  then `if not is_video and not inp.is_form: NOT_A_FORM` (video skips is_form).
- `lab/mcp_tools.py` — `is_ultrasound` REQUIRED in `_RECORD_SCHEMA` + description no longer
  video-only; `_run_record` forwards `ctx.file_kind` to `record()`.
- `libs/mcp/registry.py` — `ToolContext.file_kind: str | None = None` (additive; other surfaces None).
- `lab/services/lab_intake_service.py` — `record(..., file_kind=None)` forwards into the gate;
  `_run_operator` stamps `file_kind` onto the `ToolContext` it builds.
- `docs/libs/vision/document-reader.md` — video line now reports the УЗИ region(s) or
  "region unclear". Bundle `document-reader/` is GITIGNORED → only the source `.md` is
  committed; rebuild on deploy via `scripts/setup_surface.sh document_reader`.
- `docs/lab/intake.md` + `docs/lab/system/intake.md` — spec pair refreshed (specific-region
  routing + region-unclear re-ask + is_ultrasound-required + file_kind gate + is_form-skip-for-video).
- Tests added: `tests/lab/services/test_slotting.py` (4), `tests/lab/test_mcp_tools.py` (2),
  `tests/libs/mcp/test_registry.py` (1), `tests/lab/services/test_lab_intake_service.py` (1).

## WHAT this phase shipped (Tier-A, VIDEO routing ONLY)
A raw УЗИ **video** clip now routes to the correct SPECIFIC ultrasound slot as reliably as
a УЗИ document. The 3 LOCKED fixes (design §"The fixes") all landed:
1. **Brain:** `read_file` (`document-reader.md`) reports the УЗИ region(s) for a video
   (pelvis/abdomen/kidneys+bladder/thyroid/breast) or "region unclear" — the input the
   operator (denied `Read`) needs to pick a `us_*` slot. Operator brain NOT re-taught.
2. **Deterministic УЗИ gate (CODE):** `is_ultrasound` REQUIRED in `record_analysis` (belt) +
   CODE-supplied `file_kind` threaded intake→ToolContext→record()→apply_slotting (suspenders);
   reject when `is_ultrasound is not True` for a video (covers explicit `False` AND omitted `None`).
3. **`is_form` not gating the raw VIDEO (CODE):** skipped for `file_kind == "video"`; DOCUMENTS keep it.
Routing ONLY — NO values/deviations (Tier-B). Region-unclear → operator re-asks, never mis-slots.

## GOTCHAS for Post-work
- **No new event / no new verdict** — not-an-ultrasound / region-rejected reuses the existing
  `analysis_rejected`; region-unclear reuses the operator's clarifying-question (no on-screen
  string). `logging-events.md` is UNCHANGED — do NOT expect a new event in /audit.
- **`document-reader/` bundle is gitignored** — `git status` after the rebuild showed only the
  source `.md` dirty; that is correct (regenerated on deploy). Not a missed file.
- **Acceptance (real-Opus region accuracy) is opt-in + owner-gated** — the `@pytest.mark.vision`
  bank SKIPS without `tests/lab/fixtures/video/ultrasound_montage.jpg` + `DOCUMENT_READER_PROJECT_PATH`
  (both absent here). The shipped path is SAFE regardless: region-unclear → re-ask, never a silent
  mis-slot. Recorded acceptance decision = the reject-if-unclear path (no generic-slot fallback added).
- **Pre-existing full-suite state:** `4986 passed, 1 xfailed` — the 1 xfail is pre-existing (testing.md
  §22 hybrid bug policy), NOT introduced here. Warnings ("marked asyncio but not async") are pre-existing
  in unrelated `tests/call_bot/repositories/` files.
- **NO deploy `master`→`main` this phase** (design + plan global constraint: treatment/analyses brains
  changed-but-unwired; prod `logOut` transport migration is a separate owner-gated step). Work stays on `master`.
- `/pr-review-toolkit:review-pr` is the ONLY post-work step where subagents are allowed; if unavailable, SKIP + report.

## After Post-work — seed the next medtrack phase
Per `CLAUDE.md` §"Hand-off file": after ticking Post-work + deleting this file and the LAB2d
backlog row, IF a next phase exists, CREATE its hand-off seeded from its design doc + backlog row
(`NEXT:` = its first undone stage = Design). The medtrack backlog order is owner's choice; the
listed continuation candidates are **TIER-B-POT**, **LAB3**, **MED-DOC**, **MED-TREAT**, **MED-OTHER**
(see `.claude/rules/development-plan.md` ### medtrack). Seed whichever the owner picks next (pointers +
`NEXT:` only, tick NO stage). If the owner has not picked, leave the seeding note and ask.

## NOT in this phase
- Reading values / узист conclusion / **deviations** → Tier-B (`docs/plans/2026-06-27-tier-b-analysis-reader-design.md`).
- УЗИ **documents** (already work).
- Infra (dev parity / disk hygiene) → LAB2c (shipped + post-worked).
- No deploy master→main. Context: branch master; LAB2b + LAB2c shipped + post-worked, NOT deployed.

`NEXT:` Post-work — clean session, `development-plan.md` § Post-work, STRICTLY SEQUENTIAL
(`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`), then delete
this file + the backlog row, seed the next phase's hand-off, `/clear`.
