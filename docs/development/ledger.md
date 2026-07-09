# Ledger — conveyor-1-fix-4 · Design session · 2026-07-09

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (10 items; #1/#5 touch the C7 trust contract and the vision engine seam) → full chain ran.
- [x] Step 2 (Appetite): DONE — one working day for the design; research capped at one external angle.
- [x] Step 3 (Discover): DONE — local: every seed-cited location read in full (producer_outcome.py · mcp_producer_tools.py:915-1004 · brain_dialog.py:436-529 · producer_dialog.py:330-501 · registry.py ToolSignals · claude_process_manager.py · normalizer_surface.py · providers/vision.py · claude_reader.py · document-reader brain · card.py:40-423 · render/main_card.py:318-369 · advisor_context.py · analysis_service.py:411-442 · period_service.py:64-89 · passport_service.py · templates/main_card.py:130-189 · lab-operator CLAUDE.md · 8-producer.md · slotting.py:141-178). External-dependency checks: (1) claude-agent-sdk 0.2.95 streaming-input image blocks + max_turns semantics — context7 on `/anthropics/claude-agent-sdk-python` + code.claude.com docs (`agent-sdk/streaming-vs-single-mode`, `agent-loop`): image blocks documented; single-message mode has NO attachments; 1 turn = 1 assistant round-trip incl. its tool calls; cap → `error_max_turns`. (2) document (PDF) block — NOT in CLI docs → SPIKE `others/spike_fix4_direct_image.py` run against the real document-reader brain: image PNG read `num_turns=1 is_error=False` ($0.09); PDF document block read `num_turns=1 is_error=False` ($0.06). Both load-bearing facts verified, none recalled.
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success criteria · out-of-scope).
- [x] Step 5 (Clarify): DONE — owner pre-stamped every WHAT-decision in the seed (2026-07-09); remaining HOW-forks enumerated to the owner in-session; owner ordered «Close the design phase entirely» → forks closed in-doc with reasoning (design §2).
- [x] Step 6 (Brainstorm): DONE — scaled: options generated per fork; design §2 lists chosen + rejected with reasons; no re-discovery of the problem (seed framed it).
- [skip] Step 7 (Decision matrix): SKIPPED — every fork is a 2-option call; reasons inline in design §2 (skill: matrix only for ≥3 options AND ≥4 criteria).
- [x] Step 8 (Grill): DONE — `pre-mortem` skill invoked; 10 findings in design §5; three changed the design itself (full-list chain index §4.7 · behavioural drift-lock §4.6 · size-guard degradation §4.5).
- [x] Step 9 (Write doc): DONE — `docs/development/plans/2026-07-09-conveyor-1-fix-4-design.md` rewritten from the seed into the full English-only design (§1–§7, all numbered).
- [x] Step 10 (Self-review): DONE — design §6 (duplication · contradictions · all 10 seed items covered · scope · unproven assumptions — none left).
- [x] Step 11 (Finish): DONE — this ledger; hand-off `docs/development/handoff/conveyor-1-fix-4.md` created, `NEXT: Plan`; backlog row synced; work + hand-off committed (hashes in the hand-off checklist).

## Amendment (same day, post-commit, owner-approved)
- [x] §4.5 REVISED after the owner's «зачем поднимать turns?»: E2E probes through the REAL `ClaudeVisionReader` (in-memory patches, repo untouched) — A prod-as-is reproduced `error_max_turns`; B +`add_dirs` read the file but `parse_ok=False` (JSON preamble exists only in the Gemini eye); C +`add_dirs`+preamble → `doc_type=passport, parse_ok=True`, 11 fields, `num_turns=2`. Web agent confirmed the denied-tool-burns-turns mechanism (official agent-loop doc + 2 field reports) and refuted `@filename` for out-of-cwd files. «Raise max_turns» REMOVED (owner: «не подымаем»); fix = `add_dirs` passthrough + shared preamble. Design §2/§3/§4.5/§5/§6 + hand-off synced; decision-reversal sweep run (grep `max_turns` → no live raise instruction). Probes: `others/spike_fix4_agentic_turns.py` + inline heredocs; owner-correction row appended to process-observations.

## Merge note — tooling-dry-2 integrated into master 2026-07-09
Merged branch `dry-2` (`--no-ff`). Its Post-work is CLOSED at `776ae377` (full Post-work
ledger preserved there). That close already performed the citation-sweep for the files this
merge replays as deletions — doomed docs `docs/development/plans/2026-07-08-tooling-dry-2.md`
(plan) + `docs/development/handoff/tooling-dry-2.md` (hand-off) → 0 hits to repoint (no
owner-governed reference; the only survivors are `process-observations.md` rows that use the
phase NAME as a retro label, not a path citation). citation-sweep: tooling-dry-2 plan+hand-off
→ 0 hits (evidence in `776ae377`). ledger.md kept the active conveyor-1-fix-4 phase's ledger.
