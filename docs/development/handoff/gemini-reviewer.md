# Hand-off — gemini-reviewer (cross-vendor independent reviewer, Phase 1)

**Backlog row:** `docs/development/backlog.md` → §infra → "GEMINI-REVIEWER".
**Design:** `docs/development/plans/2026-06-30-gemini-reviewer-design.md` (READ FIRST — the full spec;
§3 change-table is the completeness gate, §4 detail, §4.2 brain verbatim, §4.6d wiring verbatim,
§4.10 reuse map, §5 Grill, §6 the three review passes).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `ecabd3f8`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Phase 1 of a multi-phase cross-vendor review capability: a Gemini (different-vendor) reviewer of our
OWN design/plan docs, run by Claude-Code during `dev-design §10` / `dev-plan §6`. Thin
`google-genai`/Vertex client in `libs/llm/gemini/`, a reviewer brain in `ai/surfaces/gemini-reviewer/`,
typed findings, a per-call cost ledger, exposed as a stdio MCP tool. Claude orchestrates + verifies
every finding by re-reading (evidence, not eloquence) + synthesises a verdict; NEVER auto-applies;
skip-on-failure. A dev tool only — NOT wired into the bot.

## LOCKED decisions
- **Fork A** — thin own client on `google-genai`/Vertex (NOT Gemini CLI). Brain via `system_instruction`.
- **Fork B** — Claude-Code is the orchestrator; Python side = ONE `gemini_review` MCP call. No
  reflection-graph framework (`langgraph-reflection` archived) — lift the pattern, not the dep.
- **Depth = Level 2-lite** — one call sees {doc + diff + rules + Claude self-review}, must challenge
  the author. Level-3 debate deferred (evidence: debate ≯ self-consistency).
- **Model** `gemini-3.1-pro-preview` (global), id in `Settings`.
- **Invocation** — Claude decides via `dev-design §1` triage (non-trivial → run). Advisory, owner-gated.
- **Run mechanism is owner-decided** — DeepEval (Apache-2.0) adopted ONLY as the offline quality grader.
- **safety OFF by default** (internal medical text). **No PHI in Phase 1** → no BAA.
- **Owner sign-off GRANTED (2026-06-30)** to edit `dev-design`/`dev-plan` at Execute (wiring §4.6d).
- **Phase 1 ships NO Dishka provider, no `main.py` touch** — dev tool only; bot wiring is Phase 3.
- **Research helper deferred** to a fast-follow (§7) — NOT built in Phase 1; Plan does not write it.

## SCOPE of next step (Plan)
Turn design §3's 12 changes into a zero-context TDD plan. Key build order intuition (Plan confirms):
client/config/schema/cost (mock-tested) → `gemini_review` + retry → stdio MCP server → brain authored
via `dev-ai-brain` → context-cache as a SEPARATE later task → wiring text (Execute, owner-signed) →
quality-eval as an opt-in `-m gemini_eval` suite → system spec via `dev-system-spec`. Settings/env in
BOTH `.env` and `.env.test`. GCP setup is an owner-manual runbook (not code).

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-06-30-gemini-reviewer-design.md` — full spec. §4.1 (exact modules +
   `_PRICING` table), §4.2 (brain verbatim), §4.6c (CODE-vs-PROSE boundary), §4.6d (wiring verbatim),
   §4.10 (reuse map), §4.8 (exact env names).
2. `.claude/rules/process.md` + the `dev-plan` skill — read in full before acting.
3. Reuse targets (do NOT rebuild): `_read_brain()` in `libs/llm/engine/claude_process_manager.py`;
   `classify_error`/`log_claude_error` in `libs/templates/claude_banners.py`; the normalizer test
   idiom `AsyncMock(spec=...)` + a canned result; `Settings` in `libs/core/config.py`.

## GOTCHAS
- **CODE vs PROSE (the #1 trap):** the orchestration/verification loop (§4.6 steps 1,3,4,5) is PROSE
  Claude follows from the skill — NOT a Python module. Do NOT plan a "verification engine"/"orchestrator".
  The only code seam is step 2 (the single `gemini_review` call) + client/schema/cost/MCP.
- **cache vs system_instruction:** passing BOTH is an API error. Baseline = brain inline as
  `system_instruction`; context-cache is a SEPARATE later task that moves the brain into the cache and
  drops the inline arg. Don't plan them as one step.
- **quality-eval hits REAL LLMs:** golden-cases + DeepEval call real Gemini + a judge model → MUST be an
  opt-in `-m gemini_eval` suite EXCLUDED from the default mocked `pytest tests/...` (else it breaks the
  ~15s no-real-API rule). Unit tests (schema/cost/MCP) MOCK and stay in the fast suite.
- **ledger columns:** CSV has `raised` only (code-known); `confirmed`/`refuted` are NOT in the CSV
  (known only after Claude's prose verification) — Claude records them in the hand-off. One row per
  response with `usage_metadata`.
- **FastMCP source:** `from mcp.server.fastmcp import FastMCP` (the `mcp` package), NOT the standalone
  `fastmcp` dist. stdio transport. `.mcp.json` at repo root, `uv run python -m libs.llm.gemini.mcp_server`.
- **`ReviewInput`** = frozen dataclass (document, diff, rules, self_review: str) — the MCP tool builds it
  from its 4 str args. It is NOT a response schema.
- **DON'T reuse `GEMINI_API_KEY` in `.env:27`** — that's the AI-Studio key (excluded from the $300
  trial). Use the Vertex service-account path (`GOOGLE_APPLICATION_CREDENTIALS`).
- **`Settings` `extra="ignore"`** — new fields must be added explicitly or they're silently dropped.
- **No copied pool class** — a bare `asyncio.Semaphore(2)`; mirror `ClaudePool` only at the 3rd consumer.
- **Vertex setup is owner-manual** (project, API, service-account key, billing/$300, budget alert).
  Plan should NOT task this as code — it's a runbook + the owner doing it.
- **Research sources are named-source-UNVERIFIED** (deep-research 3-vote step rate-limited twice).
  Corroborated across 2 runs + 2 targeted agents; treat as strong but not formally verified.

## ⚠️ Owner — proposals (noticed this session)
- **`deep-research` is fragile under load** — both full workflow runs (100+ agents, ~2.6M tok each)
  died on a shared API rate-limit at the verify step; only search/extract survived. Consider a lighter
  default fan-out or a verify-step backoff before relying on it. (The §3 pointer added to `dev-design`
  is committed `390ff5e5`.)
- **`dev-design §3 deep-research pointer` is SOFT** — honest estimate it gets followed ~30-40/100 as
  written (I defaulted to a manual fan-out this very session). If you want it reliable, `/harden-skill
  dev-design` to make it a ledger step.

## NEXT
**Plan** — invoke `dev-plan`, read the design in full, write `docs/development/plans/2026-06-30-gemini-reviewer.md`
(zero-context TDD plan), self-verify (§6 gate), set `NEXT: Execute`, update this hand-off + backlog, commit, `/clear`.

## OUT of scope (Plan must not pull in)
Code-diff review · bot-runtime vision (lab/УЗИ) · Level-3 debate · per-perspective fan-out · the
grounded-research helper · ANY Dishka provider / `main.py` wiring · sending PHI · building the GCP
setup as code (owner-manual runbook).
