# Ledger — conveyor-2-plans-gates (ф6) · Design session 2026-07-15

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (9 parent slices, render+gates+rounds+brains) → full chain run.
- [x] Step 2 (Appetite): DONE — one session; Discover capped to hand-read local code + reuse probe (no web).
- [x] Step 3 (Discover): DONE — local code read IN FULL by hand: parent design (2449 lines, every ф6 slice),
  `doctor/verdict.md` + `doctor/core.md` + `flows/topic-turns.md`, `compute_doctor_1st/2nd.py`,
  `program_age_block.py`, `dif.py`, `effective_program.py`, `pending_verdict.py`, `main_card.py`,
  `card.py`, `formatting.py`, `track_line.py`, `track_b_stage_view.py`, `track_b_doctor_1st_line.py`,
  `templates/main_card.py`, `advisor_context.py` (STATE part), `verdict_context.py`, `snapshot.py`,
  `doctor_dispatch.py`, `doctor_link.py` (round_no), `mcp_tools.py` inventory, `1-verdict.md` +
  doctor `CLAUDE.md`, `producer_dialog.py::_first_turn_prompt`, `text_input_cli.py::_build_normalizer_prompt`
  + `_facts_match`, `verdict_treatment_flow.py` (entry + SAVE), `submenu_handler.py` (🤒 branch),
  `analysis_service.py::record_verdict_treatment`, `delivery.py::compose_delivery` (supplement hook),
  probe 7 (`others/acceptance/conveyor-2/sweep/probes.py:505`).
  **External-dependency checks: none needed** — every external fact ф6 leans on was verified or
  spiked during the parent design and is only re-cited here (Bot API no-age-limit replies §4.8-3;
  PDF+mp4 album probe §4.6-5; topic-icon sticker set §4.6-4); ф6 adds NO new external dependency
  (all internal fold/render/prompt work). Owner confirmed the zero-web-agents research plan in chat
  2026-07-15. **Spike: none run** — no load-bearing external bet; the probe-7 stand (ф1 belt)
  already exists and is the phase's regression harness.
  **Key facts re-verified at source (fact · citation opened):** producer prompt carries bare `TODAY:`
  (`producer_dialog.py:200`) · normalizer prompt carries no date (`text_input_cli.py:65–87`) ·
  treatment SAVE aborts when `scheduled_event_id is None` + writes the legacy pair
  (`verdict_treatment_flow.py:270–289`, `analysis_service.py:121–165`) · 🤒 submenu pops «не активно»
  for non-active treatment (`submenu_handler.py:279–290`) · dispatch idempotency is send_id-only
  (`doctor_dispatch.py:252–260`) · `round_no = len(rounds)+1` (`doctor_link.py:112`) ·
  `compose_delivery(supplement=None)` hook exists (`delivery.py:175–180`) · both stale-✅ exits fire
  after the toast (`apps/doctor/features/dialog/handlers.py:252,309–330`, `apps/lab/.../handlers.py:176`).
  **`Reuse verdict:` extend existing components** (probe report pasted in the design's
  «New components/concepts»; `dry` skill cards + `docs/system/dry-registry.md` read first).
- [x] Step 4 (Define): DONE — design §1 (drivers + success criteria a–f + out-of-scope).
- [x] Step 5 (Clarify): DONE — the one owner fork (ф5а stale-✅ residual) resolved: variant А
  (owner in chat 2026-07-15); no other owner-level ambiguity found.
- [x] Step 6 (Brainstorm): DONE — `superpowers:brainstorming` invoked (solution work only, per
  `dev-design` §6); 7 option calls generated → design §2.
- [skip] Step 7 (Decide/matrix): SKIPPED — every call is 2-option or one-dominant-criterion;
  reasons stated per call in design §2 (the `dev-design` §7 skip rule).
- [x] Step 8 (Grill): DONE — `pre-mortem` invoked in design-grill mode (I/O ritual skipped per
  `dev-design` §8); 8 pre-mortem causes + red-team + inversion + prerequisite feasibility → design
  §5; three design-level catches fixed in-doc (GRILL-2 duty-scoped dispatch marks · GRILL-3
  creation-time retake flag · GRILL-9 conveyor treatment entry).
- [x] Step 9 (Write): DONE — `docs/development/plans/2026-07-15-conveyor-2-plans-gates-design.md`
  (7 sections + «New components/concepts» probe report; §3 overview approved by the owner BEFORE
  §4 detail, «proceed» 2026-07-15).
- [x] Step 10 (Self-review): DONE — design §6; two draft errors caught by source-verification and
  fixed before presentation (the `[[FACTS]]` plan_step channel claim; the missing conveyor
  treatment entry).
- [x] Step 11 (Finish): DONE — owner approval in chat 2026-07-15 («I approve the design»); this
  ledger + hand-off update (NEXT: Plan) + backlog row sync + commits (pre-authorized).
