# Hand-off — conveyor-2-plans-gates (ф6)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф6 conveyor-2-plans-gates".
**Design:** `docs/development/plans/2026-07-15-conveyor-2-plans-gates-design.md` (READ FIRST — the
phase spec, carved 2026-07-15 and owner-approved; the parent
`2026-07-09-conveyor-2-doctor-design.md` §4.23-A row ф6 + its §4.x slices stay the deeper source).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `d5f9b1b6`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The manager finally SEES the doctor conduit: verdict plans render live on card + list, the
ДИФ/Вылет gates arm computed from verdict kind + program (with the owner-approved toasts),
doctor-1 rejects branch (donor try / full stop), rounds 2+ loop with SECONDARY cards, plan-step
linkage marks launched flows, ОЖИДАЕТСЯ joins the doctor + lab STATE, and the CALENDAR strip +
FACTS-weekday seatbelt turn ф1's probe 7 green. Budget ~15–17 tasks — FIRST hatch candidate
(Plan >16 tasks → back to the owner for a re-slice, before Execute).

## LOCKED decisions (never re-litigate)
- Big-bang: not on prod until fully ready; later-phase gaps are «closes at фN by design», never
  stubbed (`feedback_conveyor_no_interim_stubs`).
- Brain INSTRUCTION text English-only; code↔brain vocabularies are imported enums.
- The ф5а conductor is the substrate (CHAT_TOPIC keying, `libs/flows/topic_turns.py`, D5 double
  lock) — build ON it. Specs: `topic-turns.md`, `doctor/verdict.md`.
- **Stale-✅ = variant А** (owner 2026-07-15): pre-check before the toast (honest toast), stale
  press becomes a batch context line, runner drops it when the round is already committed
  (design §4.13).
- **Design §2 option calls** (gate shape as `ConduitGates` beside `ProgramAgeBlock` · SECONDARY =
  creation-time retake flag · plan_step channels (tool arg for 🧪, code-stamped for the ф6 🤒 UI
  flow) · donor-try «нет» writes no new event · per-app ОЖИДАЕТСЯ composers · strip in
  `apps/potential/common/` · zero new candidate_events types) — settled with the grill's forcing
  facts; a Plan that wants to reverse one must show a NEW code fact.

## SCOPE of next step (Plan)
Turn the design's §3 (16 changes) + §4 detail into ≤16 ordered tasks with verify steps. Hard Plan
constraints inherited from the parent §5 grill: ordinal file numbers stay frozen · any new buffer
is Redis-backed · deliveries-map single seam (ф7 matter — do not pre-build). Design §4.7's
duty-scoped `_already_sent` + forward sweep and §4.10's conveyor treatment entry are load-bearing
— task them explicitly. Re-run the reuse probe on the Plan's own slices (standing `dev-plan`
rule); context7 full API sweep at Plan (`feedback_context7_full_api_sweep_at_plan`).

## READ-FIRST
1. `docs/development/plans/2026-07-15-conveyor-2-plans-gates-design.md` — the phase spec (all 16
   changes; §5 grill = the traps already found).
2. Parent design §4.3, §4.4, §4.8, §4.12, §4.16, §4.22-1/1a — the verbatim owner renders/texts
   the design cites but does not restate (UI strings are quoted THERE).
3. `docs/system/apps/doctor/verdict.md` + `core.md` + `docs/system/libs/flows/topic-turns.md` —
   the shipped substrate contracts (commit chain, conductor API, dispatch flow).
4. ф1's probe 7: `others/acceptance/conveyor-2/sweep/probes.py:505` + `checks_selftest.py` — the
   regression harness; RED today, ф6 Execute must show it GREEN (re-run before and after, live
   stand).

## GOTCHAS (inherited ф5а + new from Design)
- **CHAT_TOPIC re-key is global** (`main.py::create_dp`) — any new group FSM read mirrors it via
  `topic_storage_key`.
- **Reviewer worktrees must be removed BEFORE any repo-wide rglob drift-lock runs** (bit ф4).
- **`tests/tooling/dry` + wiring drift-locks fire only on FULL runs** — after any task adding a
  public symbol / provider / conductor registration / lifespan step, run `pytest tests/tooling/dry
  tests/test_conductor_wiring_drift.py` explicitly.
- **`SessionRoute` is frozen kw_only** — construct with keywords.
- **DROPPED commits (LTRIM) delete human lines** — any new drop path in a batch runner logs
  `logger.error`; a DROP that should answer the human needs a bilingual note.
- **NEW (Design): the treatment flow is legacy-chained** — `verdict_treatment_flow` SAVE aborts on
  `scheduled_event_id is None` AND writes a legacy `ANALYSIS_RESULT` pair; the conveyor entry must
  NOT reuse that SAVE as-is (design §4.10 / GRILL-9).
- **NEW (Design): `_already_sent` is send_id-only** — the d2 forward is invisible to it AND to the
  `_PENDING_SQL` sweep until both become duty-aware (design §4.7 / GRILL-2); shipping the forward
  without them silently never forwards.
- **NEW (Design): `text_input_cli` has NO `[[FACTS]]` channel** — plan_step for the 🤒 UI flow is
  code-stamped; do not «add FACTS» to that flow.
- **NEW (Design): the gates read FOLDED states only** — `Doctor1stState/2ndState` already merge
  legacy + conveyor branches; a gate that re-reads raw events will diverge on legacy girls
  (§5-G7).
- A parallel session has uncommitted `tooling/dry/*` + `dry-4-research-brief.md` changes in the
  tree — pathspec every commit, never `git add -A`.

## NOT DONE / residual
- **LIVE ACCEPTANCE of the doctor verdict flow still OWED** (owner-run, METHOD.md): the ф5
  9-probe suite over the batched INPUT format + `probe_10/11/12`
  (`others/acceptance/conveyor-2/verdict/probes/`). ф6 adds the manager-facing half that makes
  end-to-end acceptance possible; it does NOT perform it.
- **ф5-era by-design residuals unchanged:** G10 heal-on-rebuild, `donor_verdict_at` legacy field,
  duplicate `evidence_file_nos` tolerated, lab-sweep-keeps-memory, `run_once` placeholder posts
  bypass GroupSender.
- **Design-accepted grill residuals** (watch at acceptance, design §5): unmarked launches leave a
  hint step until the next verdict (G1); weekday-seatbelt false-positive class costs one extra
  confirm turn (G6); ОЖИДАЕТСЯ shares STATE's first-turn staleness (G8, K-6 family); microsecond
  optimistic-toast window (G4).
- Plan not written; no code touched this session (Design produces only docs).
- process-observations appended this session: 0 (honest zero — no rule/skill defect noticed).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-15-conveyor-2-plans-gates-plan.md`
(≤16 tasks or owner re-slice).

## OUT of scope
- ф7+ (messaging/inbox/voice/`read_case_file`/deliveries map), ф8 (triage/shelf), ф9 (program
  questions §4.14 — incl. the §4.1-7 pure-donor surrogacy ask — multi-party decisions, repeat
  entries).
- Конвейер-3 treatment execution (pre-filled prescription UX, purchase control).
- The ф5а conductor / verdict-recording internals (shipped + specced).
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (carried; owner decides — never self-applied)
- **main.md sync (owner-governed rule):** the lifespan gained the flat boot helpers
  (`_boot_infra` → `_boot_dispatcher` → `_discover_and_include_features` →
  `_post_startup_catchup` → `_shutdown`) and the startup step
  `conductor.flush_pending_on_startup()`. Proposed rows for main.md's «Lifespan startup /
  shutdown» lists when convenient.
- ~~Optimistic-toast vs stale-skip~~ — **RESOLVED 2026-07-15 by the owner: variant А** (design
  §4.13); ships as ф6 work, no longer an open question.
- **applied-sync (planned at Execute, listed now for visibility):** `timezone.md` gains a
  registry-table row for the CALENDAR strip composer (the rule's own «keep in sync» clause —
  standing narrow exception 2).
