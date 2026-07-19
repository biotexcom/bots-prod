# Hand-off — conveyor-2-lab-parity (f8c)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "f8c conveyor-2-lab-parity".
**Design:** `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md` (READ
FIRST — the owner-APPROVED spec for ALL THREE f8 phases; f8c = §3 rows 24–31, detail
§4.11–§4.13; §3.1 records the owner resolutions R1–R4). The design is normative.
**Plan:** `docs/development/plans/2026-07-19-conveyor-2-lab-parity-plan.md` (self-verified,
16 tasks — the Execute session follows it task-by-task).

## Checklist
- [x] Design · commit `575ddf4c` (shared f8 design; f8c slice = rows 24–31)
- [x] Plan · commit `5b99b2d5`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Third and last of the three f8 phases (owner slice R1) — LAB PARITY: silent intake (the
⏳ anchor ladder dies, ONE outcome reply POSTED per drop, row 24) · ONE 3 s quiet window
(row 25) · known-file reuse — hash lookup against the girl's own trail, zero paid vision
(row 26) · non-analysis glance fork at capture-time classify (row 27) · material-quality
complaint + panel-gap invariant in the DOCTOR brain (row 28) · the lab-General observer
with R4 origin-routing + operator files in General (rows 29–30) · ONE CARD CORE extracted
to `libs/telegram/board_card.py` (row 31). The Dusbaeva probe anchor is the acceptance
reference.

## LOCKED decisions
- Design §4.11–§4.13 + §3.1 are the LOCKED content; brain-touching tasks follow §4.16
  (English-only zero Cyrillic, `dev-ai-brain` BEFORE editing, interface tokens
  byte-identical — `test_brain_contract.py` / `test_lab_operator_brain_drift.py`).
- Single-tier Sonnet 5 observer; big-bang — never merge to `main`
  (`feedback_conveyor_no_interim_stubs`); NO interim stubs.
- NO nightly cleanup of abandoned drafts; typing indicator DECLINED — do not re-propose.
- f8b substrate this phase builds ON (all shipped, `735ba7ab..eb0c5bff`): the
  `call_bot.delivered_refs` deliveries map + `recent_manager_senders` · reply→file
  resolution (`resolve_delivered_refs` + `reply_line_suffix`) · typed proposal payloads
  (`parse_payload`, `TriggerSpan`) · evidence albums (`libs/telegram/media_albums.py`) ·
  `FileKind` Literal 3-way (the `lab_link` port spells it LOCALLY — stdlib-only port).
- Delete-at-press (owner revision 2026-07-18, `8576fadc`): screens deleted AT the press,
  background record, failure pages the error topic + manual owner replay,
  `write_confirmed_fate` = the one fate writer.
- Plan-stage interpretations now LOCKED for Execute (plan Clarify log, 20 items) — the
  load-bearing ones: outcome reply is a POST replying to the file (mig `lab/009`
  `source_message_id`, fresh-DB pin 46→47); glance-fork UNCLASSIFIED defaults to the
  paid analysis arm (fail-safe); the design's "raise-side refusal" for unresolvable
  General recipients runs at the ✅ PRESS GATE, BEFORE delete-at-press (tool-less
  surface — clarify 10); R4 doctor-bound routing rides an additive `origin` object in
  the delivered `manager_msg` ref (pid/contact_id/case_id/duty/doctor_group_id);
  `TopicGroupGuard` gains `board_files_pass` — lab-only True, doctor byte-identical;
  extractions per PLACE rule 2: `libs/files/bare_capture.py`,
  `libs/telegram/dm_files.py`, `libs/telegram/board_card.py` (no file moves — old
  public names stay).

## SCOPE of next step (Execute)
Invoke `dev-execute`: implement the plan's 16 tasks in order (Task 13 card core is the
only `[P]`), TDD per task, one pathspec commit per green task, brain tasks (14) invoke
`dev-ai-brain` first, probes (15) run on the gitignored belt, knowledge-sync (16) closes
the phase before hand-off.

## READ-FIRST
1. The PLAN (path above) — context briefing, clarify log, per-task steps. Then the
   design §4.11–§4.13 + §3 rows 24–31 + §3.1.
2. `apps/lab/services/lab_intake_service.py` + `apps/lab/features/board/intake_batch.py`
   + `apps/lab/features/dialog/{runner,handlers}.py` — the main rewire surfaces.
3. `libs/flows/{observer_proposals,delivered_refs}.py` + `apps/doctor/services/relay_executor.py`
   — the relay/origin substrate Tasks 8–12 extend.
4. `.claude/skills/dry/cards-*.md` — cards restamp duty rides Tasks 6/9/10/13/16.
5. `memory/project_conveyor2_f7_observer_verbatims.md` — display-string home; the new
   `ObserverTemplates.relay_no_recipient()` pair is proposed at Execute (mirror the
   `relay_no_manager` precedent) and recorded there + flagged below.

## GOTCHAS (standing traps + Plan-session findings)
- **Reviewer-worktree CWD trap (f8b Post-work incident):** when dispatching mutating
  agents, pin every git/pytest command to the worktree path in the prompt AND commit
  your own uncommitted work BEFORE dispatch.
- **PARALLEL-SESSION COMMIT SWEEP:** stage with explicit pathspecs; stage and commit in
  SEPARATE Bash calls; never `git add` a directory. (A foreign dirty file
  `docs/development/plans/2026-07-10-dry-4-research-brief.md` sat unstaged in the
  checkout during Plan — left untouched; do not sweep it into a phase commit.)
- **The belt is gitignored** (`others/acceptance/conveyor-2/observer/` — PLAYBOOK.md
  holds probe oracles + traps: fresh epoch-tid per run, scratch DB `observer_probe_f7`
  on :5433; harness builds `TriggerSpan(...)` and passes `delivered=`).
- **Relay-reliability (OPEN, routed to f10):** the observer brain does not reliably turn
  an imperative "send this to ..." into a `propose_relay` CALL (probes 06/15/16a red
  after the one-shot recipe `eb0c5bff`; probe_16b passes). Do NOT iterate wording —
  owner live acceptance + f10 nightly polygon own it. Task 15 records results verbatim.
- **Shared fate write:** `write_confirmed_fate` is the ONE CONFIRMED/EDITED_CONFIRMED
  writer — the new General commit rides it (plan Task 12), never a copy.
- **Fail-closed press gate:** a decision row with no resolvable presser refuses + pages
  (`observer_press_refused_no_designated_presser`) — doctor-side, untouched.
- **FileKind:** the media 3-way is `libs.models.enums.FileKind`; `libs/lab_link` spells
  the SAME Literal locally (stdlib-only port, drift-locked `test_port_boundary`) — the
  Task 9 `RelayOrigin` addition MUST stay stdlib-only.
- **delivered_refs error levels:** write/read failures page at ERROR;
  `recent_manager_senders` spells `thread_id = $4` / `IS NULL` as two WHERE variants
  (`IS NOT DISTINCT FROM` cannot probe the index — EXPLAIN-proven); the Task 9
  `latest_with_origin` query follows the SAME two-variant pattern.
- **Coverage-twin discipline:** sibling pairs (confirm↔cancel, girl-topic↔General,
  doctor↔lab guard) get both tests in the SAME task — plan tasks name the twins.
- **mypy per-file scope trap:** run the full changed-set check before claiming clean
  (plan Task 16), not only per-task files.
- **Plan-session code facts worth trusting (verified at source):** the engine already
  posts observer questions buttonless (`brain_dialog.py:350-358` — Task 11 needs no
  engine change); `_TOPIC_WHERE` is NULL-topic-safe (`observer_proposals.py:304`);
  `LabProgram` is a `StrEnum` so its members hash-match the shared str-keyed icon map
  (Task 13); `deliver_message` already writes General refs with `thread_id=NULL`
  (`board_service.py:99-154`).

## NOT DONE / residual (mandatory)
- **LIVE acceptance of f7+f8a+f8b on the real Telegram dev bot still OWED, owner-run** —
  carried; restart the dev bot AFTER any merge (METHOD trap 1); includes judging the
  relay-reliability fix on fresh phrasings.
- **Voice transcription never exercised against a real Telegram voice file** — carried.
- **Relay path 3-probe smoke still red** — routed to f10 (GOTCHAS), deliberately not
  iterated.
- Plan wrote NO code — every RED claim beyond probes P1–P3 (quoted in the plan) is a
  prediction the Execute session must verify per task.
- `ObserverTemplates.relay_no_recipient()` wording is NOT owner-fixed — Execute proposes
  the RU/UZ pair (verbatims memory) and this hand-off flags it for the owner.
- process-observations appended by the f8c Plan session: **0** (honest zero — no
  rule/skill defect surfaced this session).

## ⚠️ Owner — proposals (carried from f8b Post-work; owner decides)
- **RESOLVED, drop:** the f8a `pip-audit` mcp CVE proposal — `mcp 1.28.1` installed,
  `pip-audit` clean (f8b evidence).
- **Type-design deferrals (reviewer, verified, deliberately not applied):**
  (a) `DeliveredRef.ref` typed per-kind models — NATURAL f8c WORK (the plan adds the
  `lab_answer` writer + `origin`; Execute may fold (a) into Task 9 ONLY if it stays
  additive and cheap, else re-defer); (b) `GateCause` split into Dif/Flight Literals;
  (c) `ProposalPressSide` split when a 3rd consumer appears; (d) `capture_and_classify`
  unlabeled 3-tuple → NamedTuple.
- **Worktree-reviewer incident hardening** (process-observations row filed at f8b):
  dev-post-work §6 per-command worktree CWD pinning and/or a hook blocking
  `git restore/checkout --` in the main checkout from agent shells.
- **NEW (f8c Plan):** `ObserverTemplates.relay_no_recipient()` RU/UZ wording — proposed
  at Execute, not owner-fixed (mirror of the `relay_no_manager` precedent).
- Carried from f8a (still pending): `_validate_relay`/`_run_propose_relay`/`toggle_list`
  cosmetic splits · watchman heartbeat blast radius · `WORKING_DAY` NamedTuple · the
  untracked `docs/development/retro-reports/2026-07-18.md` cites the deleted f8a
  hand-off · pr-test-analyzer f7 coverage gaps · pre-existing debt
  (`action_blocked_popup` unregistered; repo-wide ~41 E501/B008/F401) · applied-sync
  rows (f6 `timezone.md` CALENDAR-strip + `main.md` lifespan; f8a `timezone.md`
  watchman row).
- Pre-existing `observer_proposals` topic queries use `IS NOT DISTINCT FROM` → accepted
  at f7 db-audit; fine at current volumes — same two-variant treatment as
  `delivered_refs` if it ever shows in EXPLAIN.

## f9 QUESTIONS PROTOCOL — pointer (record-keeping home)
The owner-decided f9 questions protocol lives in project memory:
`memory/project_conveyor2_f9_questions.md` (single source of truth for f9 verbatims;
discussion ONGOING). RECORD-KEEPING ONLY for f8c; the f8c Post-work moves this pointer
into the f9 seed.

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-19-conveyor-2-lab-parity-plan.md` task-by-task.

## OUT of scope
- f9 (the QUESTIONS pointer above is record-keeping only) · f10 brain-polish (owns the
  relay-reliability nightly polygon).
- Conveyor-3 treatment execution; the manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.
