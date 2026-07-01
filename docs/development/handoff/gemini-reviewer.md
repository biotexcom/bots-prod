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
- [x] Execute · commit `978b941d` (T1–T13 across `0d47f4b2..978b941d`; Task 9 SKIPPED)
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

## SCOPE of next step (Post-work)
Execute is DONE — all code shipped on `master` (T1–T13, Task 9 SKIPPED). Post-work is the
strict sequential quality gate (`dev-post-work`): run `/lint` → `/test-quality` → `/audit` (+
the other pre-deploy audits the skill sequences) over the phase diff, fix every finding, then
`/pr-review-toolkit:review-pr` (the ONE allowed subagent use), then close the phase (delete this
hand-off + plan + backlog row; the design SURVIVES — restructure-finalize is a later phase, but
this gemini design has no further phase, so it too can go at THIS Post-work — confirm against the
backlog). Fast suite: `pytest tests/libs/llm/gemini/ -q` (40, ~9s); regression: `pytest tests/libs/ -q`
(1005). **Do NOT deploy** (feedback: hand-off ≠ deploy authorization). The real MCP call + eval
need the owner's GCP runbook (`scripts/gemini-reviewer-setup.md`) first — Post-work does NOT run them.

## READ-FIRST (Post-work session)
1. `.claude/rules/process.md` + the `dev-post-work` skill — the exact audit sequence + phase-close.
2. `docs/system/libs/llm/gemini.md` — the shipped technical spec (module map, flows, invariants);
   the single source of truth for what landed.
3. `docs/development/plans/2026-06-30-gemini-reviewer.md` — the PLAN, now carrying 4 Execute
   divergence notes (Task 2 env-leak, Task 7 classify_error, Task 9 SKIP, Task 11 deepeval plugin)
   + the Task-9 SKIP block. The design doc is the decision record behind it.
4. The shipped code: `libs/llm/gemini/{schema,config,client,cost,review,mcp_server}.py` +
   `ai/surfaces/gemini-reviewer/CLAUDE.md` + `.mcp.json` + `tests/libs/llm/gemini/`.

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

## GOTCHAS — discovered during Execute (Post-work must know)
- **google-genai 2.10.0 installed** (plan verified 1.33 — a MAJOR bump). Full surface this code uses
  was re-verified LIVE on 2.10.0 and is intact: `errors.APIError/.code/.status/.message`,
  `HttpOptions.retry_options`/`HttpRetryOptions`, `Client(vertexai/project/location/http_options)`,
  `GenerateContentConfig` incl. `response_json_schema`, `ThinkingLevel.HIGH`, `SafetySetting`,
  `CreateCachedContentConfig`. No code change needed.
- **Divergence #1 (Task 2):** `tests/conftest.py:17` `load_dotenv(.env.test, override=True)` leaks
  `.env.test` into `os.environ`; pydantic reads it even with `_env_file=None`. The defaults test
  `monkeypatch.delenv`s `GEMINI_PROJECT`/`GOOGLE_APPLICATION_CREDENTIALS`. Committed `c3f28fa5`.
- **Divergence #2 (Task 7):** `classify_error` is NOT module-level — it is
  `ClaudeBannerTemplates.classify_error` (staticmethod, `claude_banners.py:97`). review.py calls it
  that way (matches `document_reader.py:107`); `log_claude_error` IS module-level (patchable).
  Committed `01f599fe`.
- **Divergence #3 (Task 9 SKIPPED):** the reviewer brain is ~470 tokens (1881 chars) — far under
  every Gemini explicit-cache floor (≥1,024). `caches.create` would 400 «content too small»; caching
  saves ~$0.0006/call. Inline `system_instruction` (Task 7/8) is the permanent baseline.
  `ensure_brain_cache` + cached-path do NOT exist in code. Committed `c88490f0`.
- **Divergence #4 (Task 11 — REGRESSION caught + fixed):** `deepeval` registers a `pytest11` plugin
  (`deepeval.plugins.plugin`) that pytest auto-loads at startup; importing deepeval calls
  `load_dotenv()` on the repo-root **prod `.env`** → leaks `TELEGRAM_WEBHOOK_IP` into `os.environ` →
  broke `test_infra_provider` webhook-default test. FIX: `-p no:deepeval` in `pyproject.toml`
  `addopts`. The opt-in eval imports deepeval LAZILY, so it still collects/runs. Committed `978b941d`.
  ⚠️ **Watch:** any NEW test that imports deepeval at MODULE top would re-import the lib and re-pollute
  — keep deepeval imports inside the eval fn.
- **deepeval 4.0.7 API:** use `SingleTurnParams` (it DEPRECATES `LLMTestCaseParams`). Judge =
  `tests/libs/llm/gemini/judge.py::GeminiFlashJudge(DeepEvalBaseLLM)`, 4 methods, 2 unavoidable
  `type: ignore`s (partially-typed base: `no-untyped-call` on subclassing, `override` on `load_model`).
- **PyCharm IDE MCP is NOT connected** on this LAB/SSH box → `/lint`'s getDiagnostics step is a no-op;
  ruff + mypy are the authoritative gates (both clean across the whole diff).
- **Remaining Execute-smoke (post-GCP, owner):** whether Vertex populates `resp.parsed` for the NESTED
  `ReviewResult` — mitigated by the `response_json_schema` fallback comment in `build_generate_config`
  + None-parse retry + safe-400 skip. Confirm on the first real LAB call.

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
- **(Execute) `_PRICING` values are DATED placeholders** — `gemini-3.1-pro-preview` = (1.25, 10.00,
  0.13), `gemini-3.5-flash` = (0.30, 2.50, 0.03) per 1M tok, from the design. Verify against the REAL
  Vertex pricing page when you run the GCP runbook (`scripts/gemini-reviewer-setup.md`); the cost
  MATH is tested, the RATES are a one-line `PRICING` edit in `libs/llm/gemini/config.py`.
- **(Execute) heavy test-only deps can auto-load pytest plugins that pollute env** — `deepeval`'s
  plugin `load_dotenv`-ed the prod `.env` into `os.environ` at pytest startup (fixed via
  `-p no:deepeval`). If more such deps are added, watch for the same footgun; a project-level
  `-p no:<plugin>` habit or a PYTEST autoload guard could be worth a rule. Propose only.

## NEXT
**Post-work** — invoke `dev-post-work`: run the sequential audit chain (`/lint` → `/test-quality`
→ `/audit` + the rest the skill sequences) over the phase diff, fix every finding, then
`/pr-review-toolkit:review-pr` (the one allowed subagent). Then close the phase (delete hand-off +
plan + backlog row; the design too if no later phase references it — check the backlog). Commit
(pre-authorized), `/clear`. **Do NOT deploy** and **do NOT run real Vertex calls/eval** (needs the
owner's GCP runbook first).

## OUT of scope (Post-work must not do)
Deploy (`git merge master → main` / push) · run the real `gemini_review` MCP call or `-m gemini_eval`
(needs owner GCP setup) · re-open any Execute divergence · build the deferred fast-follows (research
helper · code-diff · bot vision · Level-3 debate · context cache) · any Dishka provider / `main.py`
wiring (Phase-3 scope) · edit the deepeval-plugin fix without re-checking `test_infra_provider`.
