# Hand-off — medtrack/LAB2d (УЗИ slotting brain — video routing)

> Cross-session hand-off for the `LAB2d` phase. A fresh `/clear`'d session reads
> THIS file first, then acts. Updated + committed at the end of every cycle step;
> deleted at Post-work. Backlog row: `.claude/rules/development-plan.md` → ###
> medtrack. This file is freely editable + auto-committed (no asking). Seeded by
> LAB2c Post-work from the LAB2d design doc — Design is done, Plan is next.

## Progress
- [x] Design     → 1739f65f (`docs/plans/2026-06-27-lab2d-uzi-slotting-brain-design.md`; re-scoped to verified code)
- [x] Plan       → 6d5c2ece (`docs/plans/2026-06-27-lab2d-uzi-slotting-brain.md`; TDD steps + skill audit trail)
- [ ] Execute
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → ### medtrack (READ the whole file per its mandate)
- Design (LOCKED, 3 fixes, file map, pre-mortem): `docs/plans/2026-06-27-lab2d-uzi-slotting-brain-design.md`
- Plan (5 TDD tasks, exact edits/commands, spec re-review): `docs/plans/2026-06-27-lab2d-uzi-slotting-brain.md`
- Parent design: `docs/plans/2026-06-18-lab-system-unified-design.md`; build spine: `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md`

## NEXT — Execute
Clean session. `.claude/rules/development-plan.md` § Cycle step 3 — READ the WHOLE
`development-plan.md` + `CLAUDE.md` first. Then `superpowers:executing-plans` → work
`docs/plans/2026-06-27-lab2d-uzi-slotting-brain.md` TASK BY TASK in MAIN CONTEXT
(subagents FORBIDDEN). TDD per task: write the failing test → see it fail → minimal
impl → green → commit. The 5 tasks (in order): (1) deterministic video УЗИ gate +
skip is_form for video in `lab/services/slotting.py`; (2) `is_ultrasound` REQUIRED in
`_RECORD_SCHEMA` (`lab/mcp_tools.py`); (3) thread CODE-supplied `file_kind` end-to-end
(`libs/mcp/registry.py` ToolContext → `_run_operator` → `_run_record` → `record()` →
`apply_slotting`); (4) brain — `docs/libs/vision/document-reader.md` reports the УЗИ
region for a video + rebuild via `scripts/setup_surface.sh document_reader`; (5) FINAL —
refresh the spec pair `docs/lab/intake.md` + `docs/lab/system/intake.md` to shipped code
(the plan's spec re-review lists the missed outcomes: specific-region routing +
region-unclear re-ask). Full green `pytest tests/lab tests/libs tests/call_bot
tests/potential` before finishing. → update this hand-off (tick Execute + hash, set
NEXT: Post-work) + commit → `/clear`.

## WHAT this phase is (Tier-A, VIDEO routing ONLY)
Make a raw УЗИ **video** clip route to the correct specific slot as reliably as a УЗИ
**document** already does. Documents already work (operator reads «УЗД матки» → fills
`us_pelvis`, `is_form=true`, accepted). The LAB2b video path is rougher. This closes the
two slotting-correctness findings deferred from LAB2b post-work. **Routing only — which
УЗИ → which slot. NO values/deviations (that is Tier-B, a separate initiative).**

## LOCKED decisions (3 fixes — see design §"The fixes")
1. **Brain gap (the core fix):** `docs/libs/vision/document-reader.md` today returns for a
   video only «is this an ultrasound? yes/no» (line ~25) — NOT the region. The operator is
   DENIED `Read` (it never sees frames; everything comes via `read_file`), so it physically
   cannot pick a `us_*` slot. Teach `read_file` to report the УЗИ **region(s)** for a video
   (pelvis / abdomen / kidneys+bladder / thyroid / breast) or «ultrasound, region unclear».
   Region unclear → operator does NOT guess (reject / re-ask), never mis-slot. Rebuild the
   bundle via `scripts/setup_surface.sh document_reader`. The operator brain ALREADY mandates
   video→specific slot (`docs/lab/system/normalizer/lab-operator.md` line ~71) — do NOT
   re-teach the operator; fix the input it depends on.
2. **Deterministic УЗИ gate (CODE, belt-and-suspenders):** make `is_ultrasound` a **REQUIRED**
   field of `record_analysis` (`lab/mcp_tools.py` `_RECORD_SCHEMA`) AND thread `file_kind` into
   `record()` / `apply_slotting` so CODE rejects a video when `is_ultrasound is not True`
   (covers explicit `False` AND a still-omitted `None`). CODE stays the authority (honors the
   `apply_slotting` docstring). Today the gate fires only on explicit `is_ultrasound=False` and
   `file_kind` is never passed in.
3. **`is_form` must NOT gate the raw VIDEO (CODE):** a clip is not a paper form. For
   `file_kind == "video"`, skip the `is_form` check (the УЗИ gate already established content).
   DOCUMENTS keep `is_form` (a PDF заключение IS a form).

## SCOPE — file map (from design §"File map (Execute)")
- `docs/libs/vision/document-reader.md` — video → report УЗИ region(s), not just yes/no; rebuild via `setup_surface.sh document_reader`.
- `lab/mcp_tools.py` — `is_ultrasound` → REQUIRED in `_RECORD_SCHEMA`; thread `file_kind` to `record()`.
- `lab/services/slotting.py` — `apply_slotting` takes `file_kind`; deterministic video gate (`is_ultrasound is not True` → reject); skip `is_form` when video.
- `lab/services/lab_intake_service.py` — pass `file_kind` into the record path.
- tests — gate deterministic (video w/ omitted `is_ultrasound` → reject); `is_form` irrelevant for video; document path UNCHANGED; a property test.
- `docs/lab/intake.md` + `docs/lab/system/intake.md` — finalize the video-slotting behaviour (FINAL Execute task).

## READ FIRST (Plan, main context)
- `CLAUDE.md` § Development cycle + Phase rules + SPEC SYNC; `.claude/rules/development-plan.md` § Cycle + § Skill checklist (read whole file per its mandate).
- The LAB2d design doc (above) — the LOCKED detail.
- Existing surfaces to align with: `lab/features/board/panels.py` (the specific `us_*` sub-slots + donor `us_pelvis_afc`), `lab/services/slotting.py` (current gate), `lab/mcp_tools.py` (`_RECORD_SCHEMA`), `docs/lab/system/normalizer/lab-operator.md` (operator already mandated to slot the specific type), `docs/libs/vision/document-reader.md` (the brain to edit).

## GOTCHAS for Plan
- The brains are FILES assembled by `scripts/setup_surface.sh` (`document_reader` → `…/CLAUDE.md`, `lab_operator` → `lab-operator/CLAUDE.md`). Editing the `docs/.../*.md` source is step 1; rebuilding the bundle is part of the SAME task or the running surface drifts from the doc.
- `is_ultrasound` REQUIRED must NOT break the DOCUMENT path — a УЗИ-PDF answers `true`, a blood test answers `false`; required-for-all is coherent (design §Pre-mortem).
- Region-from-raw-video can be ambiguous (a clip often doesn't show which organ). Plan the reject-if-unclear path + acceptance on REAL clips (opt-in `-m vision` with a real montage fixture, as at LAB2b). Fallback if too unreliable: "video УЗИ accepted as generic, manager assigns the slot" — decide at acceptance, NEVER silently mis-slot.
- Spec pair is `docs/lab/intake.md` (manager) + `docs/lab/system/intake.md` (system) — both already exist (LAB2/LAB2c); LAB2d REFRESHES them, does not create a new pair.

## GOTCHAS for Execute (decided in Plan)
- **One file beyond the design's literal file map:** `libs/mcp/registry.py` — `ToolContext` gains `file_kind: str | None = None`. This is the deterministic carrier the design's fix #2 mandates ("so CODE knows it is a video"): the seam knows the real Telegram file kind; ToolContext is the only path to the MCP tool. Additive + default-None → other surfaces (qa) unaffected; libs boundary holds (str, no feature import — `tests/libs/mcp/test_no_project_import` still passes). Do NOT make `file_kind` a model arg in `_RECORD_SCHEMA`.
- **Gate logic (Task 1):** `if inp.is_ultrasound is False or (file_kind == "video" and inp.is_ultrasound is None): reject(NOT_AN_ULTRASOUND)` then `if file_kind != "video" and not inp.is_form: reject(NOT_A_FORM)`. This is backward-compatible — every existing slotting test (incl. `is_ultrasound=False` with no file_kind, and the photo `is_ultrasound is None` path) still passes.
- **No new log event / no new FileVerdict:** the not-an-ultrasound / region-rejected outcome reuses `analysis_rejected` (already in `logging-events.md`). Region-unclear needs NO code verdict — the EXISTING operator brain (`lab-operator.md`, NOT re-taught) re-asks. Document it in the FINAL spec refresh.
- **`document-reader/` bundle:** rebuild via `scripts/setup_surface.sh document_reader` in the SAME task as the `.md` edit (or the running surface drifts). Check `git status` — if the bundle dir is gitignored, commit only the source `.md`.

## NOT in this phase
- Reading values / узист conclusion / **deviations** → Tier-B (`docs/plans/2026-06-27-tier-b-analysis-reader-design.md`).
- УЗИ **documents** (already work).
- Infra (dev parity / disk hygiene) → LAB2c (shipped + post-worked).
- No deploy master→main. Context: branch master; LAB2b + LAB2c shipped + post-worked, NOT deployed.

`NEXT:` Execute — `superpowers:executing-plans` → work `docs/plans/2026-06-27-lab2d-uzi-slotting-brain.md` task-by-task in main context.
