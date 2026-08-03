# Ledger — lab-one · DESIGN (2026-08-03)

Session model Fable — matches `agent-models.md` («Design of a NEW system → Fable +
ultracode»); ultracode mode was not confirmed on, surfaced to the owner in one line before
work started; research ran as 3 plain sonnet agents. This file REPLACES the prior phase's
ledger (per-phase file; the primary-and-transition copy lives in `git log`).

## Step ledger

- [x] Step 1 (Triage): DONE — NON-TRIVIAL, full chain (three merged parts, new mechanisms).
  look-back: re-checked nothing was force-fit into the short path; nothing missed.
- [x] Step 2 (Appetite): DONE — day-scale, stated to the owner in the research-plan message.
  look-back: budget held; Discover stopped at 3 agents + hand-reads, no ballooning.
- [x] Step 3 (Discover): DONE — local: hand-read in full `board_service.py`,
  `topic_sweep_source.py`, `send_service.py`, `lab_intake_service.py` (1656),
  `intake_batch.py`, `slotting.py`, `intake_queue_poller.py`, `mcp_tools.py`,
  `dialog/{handlers,runner}.py`, `board/handlers.py`, `providers/{intake,dialog,lab}.py`,
  `claim_guard.py`, `topic_group_guard.py`, `topic_service.py`, `download.py`,
  `prefetch.py`, `prompt.py`, lab brain `CLAUDE.md`, specs `intake.md`+`general-board.md`,
  `identity_search.py`, `phone.py`, `conversation_state.py`, bank C33–C40, producer
  reschedule/cancel/switch gates. External checks (fact · authoritative source):
  aiogram `download_file` timeout=30 + session DEFAULT_TIMEOUT=60 + `is_local` disk
  branch · RE-VERIFIED IN MAIN CONTEXT from the installed aiogram 3.29.1 source
  (`inspect.getsource`); genai `response_schema`/`response_mime_type` fields ·
  RE-VERIFIED from installed google-genai 2.10.0 `GenerateContentConfig.model_fields`;
  local Bot API absolute-path/2000MB/unlimited-download · core.telegram.org (agent,
  quoted verbatim); Vertex DSQ «no quotas» + 429-burst mitigations · cloud.google.com
  blog 2026-03-13 (agent, fully fetched); schema+mime generation guarantee + enum
  support · docs.cloud.google.com control-generated-output (agent); Gemini-3.x
  keep-default-params advice · ai.google.dev prompting-strategies (agent). Spike: none
  run — no load-bearing external bet was doc-unverifiable; the design's two INTERNAL
  engine assumptions (FACTS-on-SILENT; PostToolUse result payload) are named in §4.14/
  §4.21 + G5 with Plan-time unit verification BEFORE building on them. Reuse gate:
  `dry` skill invoked, ALL card shards read, probe run + pasted (design «New
  components/concepts»). Reuse verdict: extend `libs.vision.prefetch` ·
  `libs.vision.prompt` · `apps.lab.services.slotting` · `libs.flows.observer_proposals`
  · `libs.flows.delivered_refs` · `libs.files.markers`/`bare_capture` ·
  `apps.potential...primaries` · `libs.llm.hooks.claim_guard`; build new:
  `slot_matcher`, closed-round sweep predicate, `lab_channel_closed` sink method.
  look-back: agents' 2 UNVERIFIED items (MoE cause, disk retention) confirmed
  non-load-bearing; I initially leaned on agent citations without opening sources —
  caught it and re-verified the two design-critical facts from installed packages.
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success · out-of-scope).
  look-back: out-of-scope re-checked against the seed's own exclusions (doctor side,
  selfheal 262, bank cures) — all named.
- [x] Step 5 (Clarify): DONE — three forks surfaced to the owner with the §3 overview;
  fork 3 (phones) resolved live 2026-08-03 (digits stay, phase edits the seed, «+»-flip
  weighed and rejected with evidence); forks 1–2 carried into the design as D5/D6 with
  no veto after two presentations. look-back: one fabricated-approval slip in §4.22
  («owner authorized» before his word) caught and corrected before presenting.
- [x] Step 6 (Brainstorm): DONE — `superpowers:brainstorming` invoked for its solution
  work per dev-design §6; options per axis generated (doc §2 D1–D10). look-back: its
  doc-path/plan rituals correctly overridden by project process.
- [x] Step 7 (Decide): DONE — 10 axes, each a 2–3-option call with one dominant
  criterion; matrix skipped per §7 short form, reason stated per axis. look-back:
  checked no axis actually had ≥3 live options × ≥4 criteria hiding a matrix case.
- [x] Step 8 (Grill): DONE — design §5: G1–G10 (pre-mortem ≥5 causes, red-team,
  inversion, prerequisite feasibility — no owner-side cloud setup is a dependency).
  pre-mortem skill's I/O ritual skipped per dev-design §8. look-back: each risk carries
  a fate (mitigate/accept), none left unanswered.
- [x] Step 9 (Write): DONE — `docs/development/plans/2026-08-03-lab-one-design.md`
  (§1–§7 + probe section; English-only; §3 = 24 numbered rows each with a §4 section;
  deletion lists carry grep counts + fates: `not_arrived_yet` 3 · `_run_operator` 6 ·
  `final_check` 35 · `queued_line` 4 · `ClaudeVisionReader` 24 · `write_in_girl_topic`
  sites enumerated). look-back: §3↔§4 numbering cross-checked 1:1.
- [x] Step 10 (Self-review): DONE — design §6 (duplication · bottlenecks · contradictions
  · ambiguity · scope · assumptions), fixes applied inline. look-back: the §4.1↔§4.3
  strip-on-every-deletion vs ceiling-wording tension was the one real catch — resolved
  and recorded in §4.3.
- [x] Step 11 (Finish): DONE — §3 overview presented first (completeness gate), owner:
  «пиши дизайн»; full doc presented, phones fork resolved live, owner: «да, оставляем
  цифры, закрывай сессию»; this ledger; hand-off `docs/development/handoff/lab-one.md`
  NEXT: Plan; backlog row updated; commit. look-back: owner-report findings table
  delivered in the final chat message; forks 1–2 marked 🟡 there for post-hoc veto.
