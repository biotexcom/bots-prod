# f9 conveyor-2-questions — Design step ledger (2026-07-20)

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (multi-slice phase, ~13–15 tasks per §4.23-A);
  full chain run.
- [x] Step 2 (Appetite): DONE — ~1 day, owner-confirmed in chat before research.
- [x] Step 3 (Discover): DONE — research plan (zero web agents; rationale: prior art
  already in parent design §4.18 research basis 2026-07-11; f9 adds NO external
  dependency — no new API/SDK/pricing/platform, so no external-dependency checks or
  spikes were needed and none were run) owner-approved BEFORE work. Local deep-read in
  main context, in full: hand-off + 16-item protocol memory + parent design §4.14 /
  §4.18-B3/B4+C / §4.15-6/8/9 / §4.23-A + `observer_proposals.py` (978 ln) +
  `delivered_refs.py` + `board_service.py` (1082 ln) + `doctor_link.py` + `render.py` +
  `snapshot.py` + `mcp_tools_decision.py` + `mcp_tools_observer.py` + `dialog_service.py`
  + `decision_rights.py` + `config.py` + `board_card.py` + `program_age_block.py` +
  `mcp_producer_tools.py` (1550 ln) + `doctor_sink.py` + `doctor_history.py` +
  `advisor_context.py` + `card_mode.py` + `main_card.py` + `templates/main_card.py` +
  `track_b_doctor_1st_line.py` + `track_line.py` + `idle_line.py` + `topic_sweep_source.py`
  + `libs/templates/observer.py` + both brains (doctor `1-observer.md`, manager
  `8-producer.md`) + specs `doctor/observer.md`, `lab/general-board.md`. KEY facts
  re-verified at source: `pending_question` column + sweep partial index exist since ф4
  (`db/migrations/doctor/001_init.sql:11,20`; `case_repo.py:215`); `_open_questions`
  `[m…]` machinery (`doctor_history.py:77`); `_classify_reply` unknown-kind→VERDICT
  fallback (`observer_proposals.py:670`); `deliver_manager_message` raises without a case
  (`doctor_link.py:189`); manual add exists (`handlers.md` §26). One online check
  (owner-directed): cancel-glyph icon conventions — Emojipedia prohibited / no-entry /
  cross-mark pages via WebSearch, cited in chat. Reuse gate: `dry` skill + ALL 4 card
  shards read; `reuse_probe` run + report pasted in the design «New components/concepts»
  section; full `tooling/dry/check.sh` run (0 new duplicates from f9 concepts; 1 unrelated
  NEW lab clone recorded for the owner). Reuse verdict: extend
  `libs.flows.observer_proposals` + `apps.doctor.services.board_service`; compose
  `libs.telegram.board_card` + `libs.topics` + `libs.flows.delivered_refs` + the potential
  `TrackLine`/`format_full_text_block` families; build new only the feature-local
  builder/fold/tool (no catalog neighbour).
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success · out of scope).
- [x] Step 5 (Clarify): DONE — 5 owner questions asked ONE at a time, all answered:
  no button question-card (observer only) · no girl-less General ask (§4.18-C path dead) ·
  duty doctor presses (B4 press half superseded) · first-stage card photo-when-available ·
  protocol complete at 16 items. Recorded as design §0 LOCKED.
- [x] Step 6 (Brainstorm): DONE — `superpowers:brainstorming` invoked for its solution
  work; 4 forks proposed with alternatives + recommendations; owner approved via the §3
  overview review (and extended it live: list+idle rows, line shapes, reuse question).
- [skip] Step 7 (Matrix): SKIPPED — every fork was 2-option with one dominant winner
  (reasons stated in design §2); dev-design skips the matrix for such calls.
- [x] Step 8 (Grill): DONE — `pre-mortem` invoked in design-grill mode (its own I/O
  ritual skipped per dev-design §8); 7 failure causes + inversion + prerequisite check →
  design §5 with per-risk mitigations.
- [x] Step 9 (Write): DONE — `docs/development/plans/2026-07-20-conveyor-2-questions-design.md`
  (§0–§7, all numbered; §3 overview presented to the owner FIRST; placement proposed in
  §2 — no new package). English-only body; RU/UZ verbatims are UI-string data.
- [x] Step 10 (Self-review): DONE — design §6 (no contradictions; all three review
  wordings owner-approved in-session: DIF popup · full-stop popup · 🚫 cancel glyph).
- [x] Step 11 (Finish): DONE — owner approved the design («утверждаю», chat 2026-07-20)
  after three wording rounds; this ledger + hand-off update (`NEXT: Plan`) + the Design
  commit close the session.
