# Hand-off — conveyor-1-fix-2b (engine & anti-fraud, round 2)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-2b".
**Design:** `docs/development/plans/2026-07-08-conveyor-1-fix-2b-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet.
**Seed (context only, partially superseded):** `2026-07-07-conveyor-1-fix-2-design.md` §4.7–4.9+§4.9а.

## Checklist
- [x] Design · commit `957d214b`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The engine half of the fix-2 seed: (1) Claude reasoning surfaces → Sonnet 5; (2) per-read
vision routing (passport-quality reads on Claude, bulk analyses/video on Gemini) with
dynamic-order escalation; (3) cross-contact duplicate-file anti-fraud guard
(`REJECTED_DUPLICATE_FOREIGN` + `lab_events` authority + index mig `lab/007`); (4) sanitation
migration `call_bot/022` dropping `lab_partners.board_topic_id`/`general_topic_id`.
Each item carries its OWN acceptance (design §4.1–§4.4 "Acceptance (own)").

## LOCKED decisions
- Owner lifted the "after fix-2a deploy" precondition (2026-07-08, session brief) — never re-ask.
- Routing key = mime → known-label → surface precedence (design §4.2), NOT label-only, NOT a
  model-supplied hint — owner approved («согласен») after the classifier-race +
  wrong-but-parseable-MRZ rationale.
- "Foreign" authority = `lab_events(analysis_slotted)` → `lab_sends.contact_id`; the seed's
  `libs/files/repo.py::contact_by_hash` (files.contact_id) is SUPERSEDED (false-accusation
  risk) — owner approved. Guard = FIRST gate in `apply_slotting`, before `unreadable`.
- QA assistant stays Opus (owner 2026-06-16; `test_qa_provider_model.py` pin) — out of scope.
- `llm_usage` stays Gemini-only accounted (owner 2026-07-03) even with Claude-primary passports.
- Constants over literals for models (`MODEL_SONNET`), incl. the `SurfaceConfig.model` default.

## SCOPE of next step (Plan)
Task the 4 design items into TDD steps. Files per design §3 table + §4 detail:
`libs/llm/engine/{normalizer_surface,document_reader}.py` · `libs/providers/vision.py` ·
new pure route fn in `libs/vision/` · `apps/lab/services/{slotting,lab_intake_service}.py` ·
`apps/lab/repositories/lab_repo.py` · `apps/lab/models/{enums,snapshot}.py` ·
`apps/lab/features/board/{templates,intake_render}.py` · `db/migrations/call_bot/022_*.sql` ·
`db/migrations/lab/007_*.sql` · test updates (4 red pins + `test_normalizer_surface.py:45,62`
+ new routing/guard/repo/render tests) · 6 seed sites for the DROP (design §4.4 list).

## READ-FIRST
1. Design §4.2 + `libs/llm/engine/document_reader.py:198-260` — the escalation/degradation
   branches being generalized; their double-page invariant is test-pinned for ONE order today.
2. Design §4.3 + `apps/lab/services/lab_intake_service.py::record` (lines 149-216) — where the
   lookup injects `duplicate_of`; and `slotting.py::apply_slotting` gate order.
3. `apps/lab/features/board/templates.py` `_STATUS_LINES` (line ~210) — total dispatch; the
   coverage test will force the new verdict's `_t` line.
4. `.claude/rules/database.md` §15–20 (migrations) + `timezone.md` (no new clocks needed).
5. Memory `reference_dev_plan_gates_and_hook_timing` — Plan-stage permanent gates (context7
   full API sweep · ledger · TYPING checklist · stage/commit separate Bash calls).

## GOTCHAS
- **The working tree carries the owner's uncommitted TEMP edit** (`normalizer_surface.py:131`
  `MODEL_SONNET`) making exactly 4 tests red (list in design §1; pytest evidence
  `4 failed, 15 passed` 2026-07-08). Do NOT commit, revert, or "fix" it before Execute;
  Execute rewrites the comment (same value) and commits it WITH the flipped tests in ONE
  commit so no intermediate state is red.
- The classifier label is fire-and-forget AFTER capture (`capture.py:202`) — never assume a
  fresh file has a category; that race is WHY the routing has the surface fallback.
- The vision fallback fires ONLY on `unreadable` (`document_reader.py:206`) — a
  wrong-but-parseable read does NOT fall back; do not "simplify" routing back to label-only.
- Lab capture runs with `contact_id=None` today (`lab_intake_service.py:455`) — the guard's
  lookup must NOT key on `files.contact_id` (see LOCKED); the attribution fix
  (`contact_id=send.contact_id`) ships in this phase but historical dev rows stay None.
- `board_topic_id` grep hits in `topic_group_guard.py` + `apps/lab/features/*/__init__.py`
  are a CONSTRUCTOR PARAM (General thread id, `GENERAL_THREAD_ID` passed) — NOT column reads;
  do not "clean" them with the migration.
- Migration numbering: `call_bot/022` (021 taken by undeployed `021_drop_lab_partners_panel`);
  the index migration goes in the LAB namespace (`lab/007`) — `lab_events` was created there.
- `SlottingInput`/`FileTrail` are frozen (dataclass / Pydantic) — new fields must be additive
  with defaults (old JSONB snapshots parse via defaults, database.md §20).
- `file_reply` serves BOTH the live edit and the poller repaint (`repaint_from_trail`) — the
  foreign-name line must come from the TRAIL fields, not from a transient variable.
- `pre-mortem` skill is NOT Skill-tool-invocable (`disable-model-invocation`) — read its
  SKILL.md by path if needed (process-observation logged 2026-07-08).

## NOT DONE / residual (mandatory)
- Sonnet quality on LAB-OPERATOR and TREATMENT surfaces is NOT yet live-verified (only the
  producer dialog is, via the owner's TEMP edit) — that is exactly what §4.1's per-item
  acceptance is for at Execute; escape hatch = one-line per-builder revert.
- No code, tests, or migrations written this session (Design only — by definition).
- The 4 red tests remain red on purpose until Execute (see GOTCHAS).
- Spec sync (vision-capture.md · lab intake spec/intake.md · lab-partners.md) is DRAFTED as a
  list in design §6, re-review @Plan, finalize @Execute (knowledge-sync gate).
- process-observations: 1 line appended this session (pre-mortem invocation conflict).

## ⚠️ Owner — proposals
- **dev-design §8 vs `pre-mortem` skill conflict** — what: the skill ships
  `disable-model-invocation: true`, so the mandated Skill-tool invoke is refused every Design
  session (hit + worked around this session by reading its SKILL.md and applying the method
  manually); re-run: any Design session reproduces it; harden: either reword dev-design §8 to
  "apply the pre-mortem method (read its SKILL.md by path)" or drop the flag from the skill.
  Logged in `process-observations.md` (1 line this session).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-08-conveyor-1-fix-2b-plan.md`.

## OUT of scope
Fix-3's 8 items (separate phase, runs AFTER fix-2b per owner 2026-07-08) · QA model ·
manager-card fraud surfacing · passport cross-girl reuse (fix-3 #4) · perceptual hashing ·
any deploy (conduit pre-big-bang hold) · `.claude/rules/*`, `CLAUDE.md`, skills (read-only).
