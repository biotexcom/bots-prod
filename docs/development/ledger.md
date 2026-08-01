# Ledger — primary-and-transition · DESIGN (2026-08-01)

Session model Fable (matches `agent-models.md`: new-system Design row; ultracode not enabled —
noted to the owner in line 1 of the session; no orchestration was lost: zero research agents
were dispatched). This file REPLACES the vision-speed Post-work ledger (that copy lives in
`git log`, phase closed at `8fd03fd38`). No subagents were used at any step (dev-design: the
local codebase angle is read by hand; the web research angle was proposed as ZERO agents in
chat and the owner did not object).

## Step ledger
- [x] Step 1: DONE — triage NON-TRIVIAL (new domain boundary + state-machinery extension +
  brain wording), full chain run. look-back: re-checked against the TRIVIAL shortcut — a
  one-way authority transfer with 4 forks is not mechanical; nothing missed.
- [x] Step 2: DONE — appetite set at one working day BEFORE research; the session fit inside
  it. look-back: the timebox held because web research was skipped; local reading was the cost.
- [x] Step 3: DONE — local deep read in main context: `mcp_producer_tools.py` (all 2284
  lines), `program_age_block.py`, `effective_program.py`, `verdict_plan.py`,
  `pending_verdict.py`, `compute_doctor_1st.py`, `doctor_dispatch.py` (all 650),
  `lab_sink.py` (all 283), `doctor_sink.py::program_switched_by_doctor`, `snapshot.py`,
  `panels.py`, `send_service.py::rebuild_send_program`, `lab_intake_service.py::record`,
  `libs/lab_link` port signatures, `libs/vision/prompt.py`, `fresh_cycle.py`, `card_mode.py`,
  the foundation design (all 519 lines), backlog rows 61–62. External-dependency checks: NONE
  REQUIRED — the design adds no external API/service/model/storage (the §3 change list touches
  only repo modules). Spike: none — no load-bearing external bet exists to probe. KEY facts
  re-verified at source (citation opened): came-gate `mcp_producer_tools.py:936-946` ·
  doctor-side switch writes column+event `doctor_sink.py:371-407` · merge keeps surviving
  fills `snapshot.py:114-126` · d1→d2 forward fires on ANY verdict kind
  `doctor_dispatch.py:80-99` · accept hook + `_ACCEPT_VERDICTS` `lab_intake_service.py:264-320`
  · `create_send` port shape `libs/lab_link/__init__.py:81-91`. Reuse verdict (design §2):
  extend `apps.potential.adapters.lab_sink` · `libs.lab_link` ·
  `apps.potential.services.track_state.effective_program` · `apps.potential.mcp_producer_tools`
  · `apps.lab.models.snapshot` · `apps.lab.services.send_service` ·
  `apps.potential.services.doctor_dispatch`; build new (no catalog neighbour — probe report
  pasted in design §New components/concepts): `track_state/primaries.py`. dry skill invoked;
  all 11 card shards read. look-back: `compute_doctor_2nd.py` was not read line-by-line
  (symmetry verified via its duty-split greps + imports) — no design claim rests on its
  internals.
- [x] Step 4: DONE — design §1 (context · drivers · success · out-of-scope). look-back: the
  drivers include the one-boundary-two-consumers constraint the seed itself flagged.
- [x] Step 5: DONE — ONE owner question (the boundary unification); answered «от первого
  принятого» (recorded in design §1). Process cost: two AskUserQuestion attempts rejected;
  the third — plain-RU chat prose with a concrete example — worked; lesson persisted to
  memory `feedback_no_option_buttons_plain_ru`. look-back: no other clarify point needed the
  owner (the stuck-round hole was surfaced; he deferred it in his own words).
- [x] Step 6: DONE — `superpowers:brainstorming` invoked for its solution work; options per
  fork in design §2. look-back: the doctor-side switch path was VERIFIED at source before
  choosing D3(ii), not assumed.
- [x] Step 7: DONE — weighted matrix skipped: every fork has one dominant criterion, stated
  per-fork in design §2 (dev-design §7 exemption). look-back: D3 had 3 options but a single
  criterion (brain-proof wall) dominated — a matrix would have been ritual.
- [x] Step 8: DONE — `pre-mortem` invoked in design-grill mode (no PRE-MORTEM.md, no
  AskUserQuestion ritual, per dev-design §8); causes G1–G10 + inversion + prerequisite
  feasibility in design §5. look-back: G6 (top-up routed to the doctor who already ruled) was
  found ONLY by the grill — it produced change 7; the grill paid for itself.
- [x] Step 9: DONE — doc `docs/development/plans/2026-08-01-primary-and-transition-design.md`;
  the §3 numbered overview was presented to the OWNER FIRST in plain RU («чего не хватает?»)
  → approved «закрывай дизайн»; folder/package layout: NO new packages, stated to the owner
  in the same message; conventions applied (frozen dataclass fold, additive JSONB keys per
  database.md §20, refusal choke-point logging). Spec drafting: deltas ENUMERATED in design
  §4.10 (track-b.md · lab send-lifecycle · brain docs) — the full harden-skill template pass
  is Execute's finalize step per the knowledge-sync gate (draft @Design = the enumerated
  deltas + the §4.9 brain principles, authored in this Fable session per agent-models.md).
  look-back: change 8 initially had no §4 section — caught at step 10, fixed.
- [x] Step 10: DONE — author self-review in main context (design §6): duplication /
  contradictions / ambiguity / scope / edges / assumptions; one fix applied (§4.8 vocabulary
  section inserted, §4.10 renumbered). look-back: the round-vs-cycle scoping ambiguity was
  the sharpest catch — now explicit in §4.2.
- [x] Step 11: DONE — owner approval: the §3 overview approved in chat («закрывай дизайн»);
  the final doc follows that approved list 1:1 — no deviation occurred, so no re-ask was
  owed. Ledger written + staged; hand-off `docs/development/handoff/primary-and-transition.md`
  created with NEXT: Plan; backlog row synced; commits per the hand-off hash rule. Selfheal
  observations journaled this session: 0 (honest zero — the one process finding was
  owner-communication feedback, persisted to private memory, not an estate artifact defect).
  look-back: the pending selfheal run-4 report was rendered + `mark_report_shown(4)` called
  at session start (stamped=0 rows, flag cleared) — nothing else was pending.
