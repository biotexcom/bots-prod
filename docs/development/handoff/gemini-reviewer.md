# Hand-off — gemini-reviewer (cross-vendor independent reviewer, Phase 1)

**Backlog row:** `docs/development/backlog.md` → §infra → "GEMINI-REVIEWER".
**Design:** `docs/development/plans/2026-06-30-gemini-reviewer-design.md` (READ FIRST — the full spec;
§3 change-table is the completeness gate, §4 detail, §4.2 brain verbatim, §4.6d wiring verbatim,
§4.10 reuse map, §5 Grill, §6 the three review passes).
**Plan:** `docs/development/plans/2026-06-30-gemini-reviewer.md` (READ FIRST — 13 zero-context
TDD tasks, spec-coverage map, `## Self-verify (gate — Plan)` block at the end).

## Checklist
- [x] Design · commit `ecabd3f8`
- [x] Plan · commit `53a86c86`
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

## SCOPE of next step (Execute)
Implement the 13 plan tasks IN ORDER, TDD, one green+committed task at a time (`dev-execute`).
Build order (plan-confirmed): T1 schema → T2 settings/env/marker/gitignore → T3 config → T4
google-genai dep + client → T5 cost → T6 brain → T7 review call → T8 MCP server + `.mcp.json` →
T9 context-cache (SEPARATE, after inline works) → T10 skill wiring (owner-signed) → T11 opt-in
`-m gemini_eval` + deepeval → T12 system spec → T13 GCP runbook. Fast suite:
`pytest tests/libs/llm/gemini/ -q`. Run `/lint` (ruff + mypy --strict) on changed files.

## READ-FIRST (Execute session)
1. `docs/development/plans/2026-06-30-gemini-reviewer.md` — the PLAN (full code per task,
   run/expected, DoD). Its **Clarify log** carries 8 resolved design gaps and its **§2 skill audit
   trail** the read/skip list — do not re-derive.
2. `docs/development/plans/2026-06-30-gemini-reviewer-design.md` — the spec behind each task
   (§4.2 brain verbatim, §4.6d wiring verbatim).
3. `.claude/rules/process.md` + the `dev-execute` skill — read in full before acting.
4. Reuse targets already located (do NOT rebuild): `_read_brain()`
   `libs/llm/engine/claude_process_manager.py:75`; `classify_error`/`log_claude_error`
   `libs/templates/claude_banners.py:97,49`; `Settings` `libs/core/config.py:62`; `InfraError`
   `libs/core/errors.py`; test idiom in `tests/libs/llm/engine/test_document_reader.py`.

## GOTCHAS (Plan-confirmed + newly discovered)
- **CODE vs PROSE (the #1 trap):** §4.6 steps 1/3/4/5 are skill PROSE (Task 10) — NOT a module.
  Only code = client/config/schema/cost/review-call/MCP. No "verification engine".
- **MCP name-shadow (Plan-caught bug):** the `@mcp.tool()` function MUST be named `gemini_review`,
  so `mcp_server.py` imports the delegate as `_run_gemini_review` (mandatory alias) — else
  `run_review` recurses into the tool wrapper. Tests patch `_run_gemini_review`. (Plan Task 8.)
- **cache vs system_instruction:** passing BOTH is an API error. Baseline passes the brain inline;
  Task 9 (SEPARATE) moves it to a cache and sets `brain=None`. `build_generate_config` guards
  both-set AND neither-set with `ValueError`.
- **cost formula corrected:** `prompt_token_count` INCLUDES cached → the plan bills
  `(prompt-cached)*in + cached*cache + (cand+thoughts)*out` (Clarify #3). Phase-1 baseline
  cached=0 → identical to the design number.
- **errors + retry VERIFIED (context7, 2nd pass):** `errors.APIError(code:int, response_json,
  response=None)` base with `.code`/`.status`/`.message`; `ClientError`(4xx)/`ServerError`(5xx)
  subclass it. The SDK RETRIES transient HTTP natively via
  `HttpOptions(retry_options=HttpRetryOptions(attempts=3, http_status_codes=[408,429,5xx]))` on the
  client (Task 4) → review.py stamina-retries ONLY the schema-parse (None), NOT HTTP. Classify by
  `.code`/`.status` (precise), fed to the reused `classify_error`.
- **google-genai API confirmed (context7, v1.33):** `genai.Client(vertexai=True,...)`,
  `client.aio.models.generate_content(config=types.GenerateContentConfig(...))`,
  `response_schema=<Pydantic>` → `resp.parsed`,
  `resp.usage_metadata.{prompt,candidates,thoughts,cached_content}_token_count`,
  `client.aio.caches.create(config=types.CreateCachedContentConfig(...))`.
- **`thinking_level` is an ENUM** (`types.ThinkingLevel.HIGH`), not a str — review.py maps the
  config str → enum via `_THINKING` (config stays SDK-free).
- **response_schema nested-model risk:** `ReviewResult` = `list[Finding]` + 4 `Literal`s. Primary
  path `response_schema=ReviewResult`; if Vertex 400s INVALID_ARGUMENT, fall back to
  `response_json_schema=ReviewResult.model_json_schema()`. A 400 → skip-with-banner (safe, not
  silent). Confirm with the Task-13 smoke call (post-GCP).
- **`.mcp.json` needs `"type": "stdio"`** (verified via `claude-code-guide` @ code.claude.com):
  top-level `mcpServers`, per-server `type`/`command`/`args`(+optional `env`, `${VAR}` expansion);
  NO `cwd`. Claude Code auto-discovers the repo-root file → `⏸ Pending approval` in `claude mcp
  list` until the owner approves once; `CLAUDE_PROJECT_DIR` auto-set in the server env.
- **deepeval judge is NOT free config:** its default judge is OpenAI (needs `OPENAI_API_KEY`, which
  we don't have) → Task 11 needs a small `DeepEvalBaseLLM` Gemini-Flash adapter (~30 lines) passed
  as `GEval(model=...)`. Enum name drifted (`LLMTestCaseParams` vs `SingleTurnParams`) → pin to the
  installed version. Whole eval runs only post-GCP; does not gate the fast suite.
- **quality-eval hits REAL LLMs:** `-m gemini_eval` suite EXCLUDED via `addopts`
  `... and not gemini_eval` (Task 2); deepeval imported LAZILY inside the test fn so default
  collection never imports it. CLI `-m gemini_eval` overrides addopts (last `-m` wins).
- **error CHANNEL — OWNER DECIDED: route to the Telegram topic, MANDATORY** (Clarify #9). The MCP
  subprocess is OUTSIDE the bot (no `TelegramErrorHandler` by default), so Task 8 adds
  `_attach_error_topic()` = reuse `setup_telegram_error_handler(Bot(bot_token), error_topic_group_id,
  error_topic_id)` (hooks root logger; no-op on 0 ids), called before `mcp.run()`. Failures now surface
  in BOTH channels: the Claude-Code session banner (§4.6d step 4) AND the error topic (durable, fast
  triage). `gemini_review_failed` carries category+error+code+status+kind.
- **logging is VERBOSE by design** (owner: «много логинга не бывает»): events `gemini_client_built`,
  `gemini_tool_called`, `gemini_review_started` (knobs+input sizes), `gemini_review_retry`,
  `gemini_brain_cache_created`, `gemini_review_completed` (raised+verdict+severity breakdown+all
  token counts+cost+ledger_path), `gemini_review_failed`; DEBUG-only full payload/raw. INFO on prod,
  full text only at DEBUG (dev) to bound prod disk. Never log the SA key / bot token.
- **ledger columns:** CSV has `raised` only; `confirmed`/`refuted` come from Claude's later prose
  verification → recorded in the hand-off, NOT the CSV. One row per response with `usage_metadata`.
- **FastMCP source:** `from mcp.server.fastmcp import FastMCP` (mcp 1.27.2, installed). stdio.
  `.mcp.json` at repo root. Verify the tool-registry accessor if `mcp._tool_manager.list_tools()`
  drifts (Task 8 step 5 gives the introspection fallback).
- **DON'T reuse `GEMINI_API_KEY` (`.env:27`)** — AI-Studio key. Vertex uses
  `GOOGLE_APPLICATION_CREDENTIALS` (a gitignored SA JSON on LAB disk).
- **`.env` / `.env.test` are gitignored** — Task 2 edits them on disk; they will NOT be in the
  commit (only the `Settings` defaults are). Expected, not a miss.
- **brain is CLAUDE.md-only** (Clarify #1) — the §4.2 tight block IS the whole brain; create NO
  `.claude/rules/*` under `ai/surfaces/gemini-reviewer/`.
- **new settings field `gemini_reviewer_project_path`** (Clarify #2, not in design §4.8) — needed
  by `_read_brain`; defaults to `REPO_ROOT / "ai/surfaces/gemini-reviewer"`, no env.
- **Vertex setup is owner-manual** (Task 13 runbook) — NOT code. The eval + a real MCP call need
  the owner to run the runbook first (GCP project + SA key + `.env`).

## ⚠️ Owner — proposals (noticed this session)
- **`deep-research` is fragile under load** — both full workflow runs (100+ agents, ~2.6M tok each)
  died on a shared API rate-limit at the verify step; only search/extract survived. Consider a lighter
  default fan-out or a verify-step backoff before relying on it. (The §3 pointer added to `dev-design`
  is committed `390ff5e5`.)
- **`dev-design §3 deep-research pointer` is SOFT** — honest estimate it gets followed ~30-40/100 as
  written (I defaulted to a manual fan-out this very session). If you want it reliable, `/harden-skill
  dev-design` to make it a ledger step.
- **(Plan) Cost-ledger commit policy** — the plan gitignores `docs/development/gemini-costs.csv`
  (runtime data). If you'd rather track the cost history in git, drop that `.gitignore` line and
  commit the CSV periodically. Your call — flagged, decided by you not the plan (Clarify #6).
- **(Plan) `_read_brain` reused as a private (`_`) name across package boundaries** (design-blessed,
  §4.10). Mild smell; if it gets a 3rd external consumer consider promoting it to a public
  `libs/llm/engine/brain.py::read_brain`. Propose only.
- **(Plan) design §4.8 omits the reviewer brain-dir setting** — the plan adds
  `gemini_reviewer_project_path` (Clarify #2) to make the brain locatable via `_read_brain`. Minor
  design gap, filled by convention; noted so the design record stays honest.

## NEXT
**Execute** — invoke `dev-execute`, implement the 13 plan tasks in order (TDD, one green+committed
task at a time), run `/lint` on changed files, then update this hand-off (`NEXT: Post-work`) + backlog,
commit, `/clear`. Task 10 edits the two owner-governed skills — sign-off is GRANTED (design §7); no
further ask. Do NOT deploy (feedback: hand-off ≠ deploy authorization).

## OUT of scope (Plan must not pull in)
Code-diff review · bot-runtime vision (lab/УЗИ) · Level-3 debate · per-perspective fan-out · the
grounded-research helper · ANY Dishka provider / `main.py` wiring · sending PHI · building the GCP
setup as code (owner-manual runbook).
