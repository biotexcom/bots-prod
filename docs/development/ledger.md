# Dev-cycle ledger — conveyor-2-capture (ф2) · Design stage · 2026-07-13

Artifact: `docs/development/plans/2026-07-13-conveyor-2-capture-design.md` (this commit).

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (new append-only store + engine-wide seam + async
      write path + cross-flow `dialog_id` linkage) → full chain ran.
- [x] Step 2 (Appetite): DONE — half a day; Discover capped at hand-read local code + ONE
      external web agent (owner-confirmed cap).
- [x] Step 3 (Discover): DONE —
      **Local (read in full, main context):** `claude_process_manager.py` (517 ln),
      `claude_runner.py`, `normalizer_surface.py`, `brain_dialog.py` (563 ln),
      `qa_assistant/handlers/handler.py`, `lab_intake_service.py::_run_operator`,
      `mcp/{registry,server}.py`, `llm/usage.py`, `conduit/002_llm_usage.sql`, `Surface` enum,
      corpus-integrity locks (skim), `candidate_events` write sites (grep). Confirmed: all four
      surfaces funnel through `send()`; tool calls have ONE choke point (`server._handler`);
      `flow_run_id` exists at 3 of 4 surfaces.
      **External-dependency checks (fact · authoritative source · opened by author):**
      (1) TOAST ~2 KB threshold + UPDATE-of-TOASTed-value full-copy amplification ·
      pganalyze "How Postgres stores large values" · WebFetch-confirmed 2026-07-13;
      (2) LangSmith `run_type` {llm,chain,tool,retriever,embedding,prompt,parser} + `status`
      {success,error,pending} + S3-externalized large payloads ·
      docs.langchain.com/langsmith/run-data-format · WebFetch-confirmed 2026-07-13.
      Research agent (Sonnet 5, 25 tool uses) supplied directional-only findings — marked
      unverified in design §2 and nothing load-bearing rests on them.
      **Spike:** none run — the design bets on NO external capability (local Postgres +
      existing SDK stream, both already in production use); nothing to reproduce.
      **Reuse verdict (design §2):** compose — extend `libs.llm.engine.claude_process_manager`
      + `libs.llm.mcp` + `libs.flows.brain_dialog`; build new `libs/llm/capture/` (no catalog
      neighbour — probe report pasted in design «New components/concepts»; nearest hits are
      pattern precedents `libs.files.repo` / `libs.llm.usage`, not homes).
- [x] Step 4 (Define): DONE — design §1 (drivers D1–D7, success S1–S5, out-of-scope §7).
- [x] Step 5 (Clarify): DONE — two owner forks resolved in chat 2026-07-13: O1 raw+`shown`
      («вариант 2»), O2 QA dialog = one question→answer («вариант 1»); O3 delegated to author
      («offer the best option») → handle+automint+UNIQUE, recorded in design §1.
- [x] Step 6 (Brainstorm): DONE — `superpowers:brainstorming` invoked for solution work; 3
      approaches presented to owner (handle+automint / ContextVar / ToolContext extension).
- [x] Step 7 (Decide): DONE — no matrix (dominant criterion: automatic floor + nested-send
      correctness disqualifies ContextVar; altitude mixing disqualifies ToolContext) — design §2.
- [x] Step 8 (Grill): DONE — `pre-mortem` in design-grill mode (I/O ritual skipped per
      dev-design §8): 11 findings with mitigations in design §5, incl. red-team (nested send,
      latency), inversion, prerequisite feasibility (none external).
- [x] Step 9 (Write doc): DONE — English-only; §3 numbered overview presented to owner BEFORE
      detail (completeness check ran; found + added the shutdown-drain hole); package layout
      (`libs/llm/capture/` mirroring `libs/files/`) owner-approved with the overview;
      `python-layered-architecture` + `python-design-patterns` read before boundaries.
- [x] Step 10 (Self-review): DONE — 2 defects found + fixed inline (handle-registry key vs
      `dialog_key`; `registry.py` import drift-lock vs typed capture field) — design §6.
- [x] Step 11 (Finish): DONE — owner approved in chat («If you're confident, you can apply
      it», 2026-07-13, after the calibrated-confidence answer); this ledger; hand-off ticked
      Design + `NEXT: Plan`; backlog row updated; committed (pre-authorized).
