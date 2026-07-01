# System — Gemini cross-vendor reviewer (dev tool)

Technical twin of the `libs/llm/gemini/` package. Source of truth: the code under
`libs/llm/gemini/` + `ai/surfaces/gemini-reviewer/CLAUDE.md`. This is a **dev-cycle
tool only** — it is NOT wired into the bot runtime (no Dishka provider, no `main.py`
edit, no bot handler). It is invoked by Claude-Code during `dev-design §10` /
`dev-plan §6` via a stdio MCP tool. There is NO manager skill (a dev tool has no
manager-facing bot surface); the reviewer brain is the `dev-ai-brain` deliverable.

Cross-links: `llm/engine/surfaces.md` (the Claude-driven surfaces + `_read_brain`),
`llm/mcp/surface-gate.md` (the bot's IN-PROCESS SDK MCP server — a different, unrelated
server).

## Purpose
A Gemini (different-vendor) reviewer of our OWN design/plan documents. Claude-Code
orchestrates: it calls one MCP tool with {doc + diff + rules + its own self-review},
gets back typed findings, VERIFIES each finding by re-reading the cited source
(evidence, not eloquence), and surfaces only confirmed findings to the owner. It NEVER
auto-applies and NEVER blocks the phase (skip-on-failure). Depth is "Level-2-lite": one
call that must challenge the author, including the author's self-review.

## Module map
| Module | Symbol(s) | Role |
|---|---|---|
| `schema.py` | `Finding`, `ReviewResult`, `ReviewInput`, `GeminiReviewError`, `GeminiSchemaError`, type aliases `Severity`/`Confidence`/`Verdict` | Pydantic response models + frozen input dataclass + error hierarchy |
| `config.py` | `GeminiConfig` (frozen), `PRICING`, `PriceRow` | Review-tuned generation knobs (primitives only — no `google.genai` import) + USD-per-1M pricing table |
| `client.py` | `build_gemini_client`, `REVIEW_SEMAPHORE`, `_RETRY_OPTIONS` | Fail-fast Vertex client builder + a bare `Semaphore(2)` concurrency cap |
| `cost.py` | `usage_to_cost`, `append_ledger_row`, `CostBreakdown`, `LedgerRow` | `usage_metadata` → USD + append-only CSV ledger writer |
| `review.py` | `gemini_review`, `build_contents`, `build_generate_config`, `_error_signal` | The single Gemini call: retry, error routing, cost, ledger, verbose logging |
| `mcp_server.py` | `run_review`, `gemini_review` (tool), `_attach_error_topic`, `_client_singleton`, `_brain_singleton`, `mcp` | Stdio `FastMCP` server exposing ONE tool to Claude-Code |
| `ai/surfaces/gemini-reviewer/CLAUDE.md` | — | The reviewer's `system_instruction` (brain), loaded via `_read_brain` |

## Data flow
1. Claude-Code (running `dev-design §10` / `dev-plan §6`) calls the `gemini_review` MCP
   tool over stdio (`.mcp.json` at repo root → `uv run python -m libs.llm.gemini.mcp_server`).
2. `mcp_server.gemini_review` → `mcp_server.run_review` assembles a `ReviewInput` from the
   4 string args (`document`, `diff`, `rules`, `self_review`), injects the cached client +
   brain + model + ledger path, logs `gemini_tool_called`, and delegates to
   `review.gemini_review` (imported UNDER the alias `_run_gemini_review` — see Invariants).
3. `review.gemini_review` builds `types.GenerateContentConfig` (inline `system_instruction`
   = the brain), calls `client.aio.models.generate_content`, reads `resp.parsed` (a typed
   `ReviewResult`), computes cost from `resp.usage_metadata`, appends one ledger row, and
   returns the `ReviewResult`.
4. Claude-Code verifies each `Finding` by re-reading its `evidence_quote`, keeps only
   confirmed ones, and reports to the owner. Confirmed/refuted counts are recorded in the
   phase hand-off, NOT the ledger.

## Response schema (`ReviewResult`)
- `findings: list[Finding]` — each `Finding` = `severity` (`critical`/`warning`/`suggestion`),
  `perspective`, `location`, `claim`, `evidence_quote` (mandatory — a finding with no
  verbatim quote is unverifiable), `proposed_fix`, `confidence`
  (`high`/`medium`/`low`/`unknown`).
- `strengths: list[str]`, `disagreements_with_author: list[str]`.
- `verdict`: `approved` / `approved_with_comments` / `significant_concerns`.
Unknown severity/verdict values are rejected at validation (`schema.py`). The
mandatory-evidence discipline is enforced in Python AFTER parsing (not via a schema
`min_length`, which risks a Vertex 400 on the nested schema): `review.py` drops any finding
whose `evidence_quote` is blank and logs `gemini_findings_without_evidence_dropped`.

## Generation config (`build_generate_config`, `review.py`)
- `system_instruction` = the brain (inline path — the permanent baseline).
- `response_mime_type="application/json"` + `response_schema=ReviewResult` (typed output).
- `temperature=0.1`, `seed=20260630` (near-deterministic critique), `candidate_count=1`,
  `max_output_tokens=16384`, `thinking_config=ThinkingConfig(thinking_level=HIGH)`.
- `safety_settings`: BLOCK_NONE on the 4 harm categories (internal medical text, no PHI).
- **Invariant:** exactly ONE of `brain` / `cached_content` must be set — passing BOTH is a
  Vertex API error, passing NEITHER leaves no persona. Both are guarded with `ValueError`.
  In Phase 1 the inline `brain` path is always used (see "Context cache — not built").

## Retry (two layers, `review.py` + `client.py`)
- **Transient HTTP (408/429/5xx):** retried NATIVELY by the SDK via the client's
  `HttpOptions(retry_options=HttpRetryOptions(attempts=3, http_status_codes=[408,429,
  500,502,503,504]))` (exp backoff + jitter). `review.py` does NOT stamina-retry HTTP.
- **Schema parse (a 200 whose JSON did not validate):** `review.py` wraps ONLY this in
  `stamina.retry(on=(GeminiSchemaError, ValidationError), attempts=2)`. A `None`
  `resp.parsed` raises `GeminiSchemaError` and is retried once; on exhaustion it routes to
  the failure path.

## Error routing (`review.py`, `gemini_review`)
On `GeminiSchemaError` / `ValidationError` / `errors.APIError`: call
`log_claude_error(ClaudeBannerTemplates.classify_error(_error_signal(exc)),
"gemini_review_failed", ...)` ONCE (one log, then raise — `error-handling.md §6`), then
`raise GeminiReviewError(str(exc)) from exc`. `_error_signal` feeds the classifier the
APIError `.code` + `.status` (so `429`/`503`/`401` route precisely) or the message for
non-API errors. `GeminiReviewError ⊂ InfraError`; `GeminiSchemaError ⊂ GeminiReviewError`.
A failed review writes NO ledger row (no billable result). The caller (Claude-Code / the
skill wiring) surfaces it as "Gemini review skipped — <reason>" and continues.

**Pre-call failures (`run_review`, `mcp_server.py`).** The client build (empty project/creds
→ `ValueError`) and brain read (missing `CLAUDE.md` → `FileNotFoundError ⊂ OSError`) are
resolved BEFORE `review.gemini_review`'s `try/except`, so `run_review` wraps them in its own
`except (ValueError, OSError)` → same `log_claude_error` choke point → `raise GeminiReviewError`.
Without this, the most-reachable path (the default unconfigured box) would crash raw and bypass
the error topic.

**Error channel (owner-MANDATORY).** The MCP server runs OUTSIDE the bot process, so
`TelegramErrorHandler` is absent by default. `mcp_server._attach_error_topic()` (called
before `mcp.run()`) reuses `setup_telegram_error_handler(Bot(bot_token),
error_topic_group_id, error_topic_id)` — it hooks the ROOT logger, so every `logger.error`
(incl. `gemini_review_failed`) is forwarded to the Telegram error topic. No-op when the
topic ids are 0 (test/unconfigured). Result: a failed review is visible in TWO channels —
the Claude-Code session log AND the durable error topic.

## Logging (verbose by design — «много логинга не бывает»)
A per-call `flow_run_id` (`bind_contextvars`) correlates all events. INFO on prod; full
payloads at DEBUG only (prod-disk bound). Events: `gemini_client_built` (project/location/
model — NEVER the creds path/key), `gemini_tool_called`, `gemini_review_started`
(knobs + the 4 input char counts), `gemini_review_retry`,
`gemini_findings_without_evidence_dropped`, `gemini_review_completed`
(`findings_count`, `verdict`, severity breakdown, all token counts, `cost_usd`, `ledger_path`),
`gemini_review_failed` (category + error + code + status + kind). DEBUG-only:
`gemini_review_payload` (full assembled contents), `gemini_review_raw` (full `resp.text`).
Never logs the SA key / bot token. These are NOT under the bot-flow drift-lock (dev tool,
not a registered bot flow).

## Cost ledger (`cost.py`)
`docs/development/gemini-costs.csv` (gitignored — runtime data; the owner may reverse this
to track cost history in git). One row per BILLED response: the success row (`status="ok"`)
AND every billed-but-unparseable 200 (`status="unparseable"`, one row per attempt) — a 200
produces tokens even when its JSON fails validation, so its spend is recorded whether the
review ultimately failed or a later retry won (`review.py::_record_billed_failures`). Columns:
`timestamp` (from `now_tashkent()`), `phase`, `stage`, `model`, `prompt_tok`, `candidates_tok`,
`thoughts_tok`, `cached_tok`, `cost_usd`, `findings_count` (0 on a failed row), `status`.
Formula (`usage_to_cost`): `(prompt-cached)*in + cached*cache + (candidates+thoughts)*out`, per
1M tokens — `prompt_token_count` INCLUDES the cached slice, so cached is subtracted from
billable input to avoid double-charging; rates come from `PRICING`, a `dict[str, PriceRow]`
where `PriceRow` is a `NamedTuple(input, output, cached)` (named fields prevent transposition).
All values are internal/controlled → the CSV-injection rule (`security.md §1`) is N/A.
**Robustness:** an unknown/renamed `model` (absent from `PRICING`) degrades to `cost_usd=0.0`
with a `gemini_pricing_missing` warning (real token counts still recorded) rather than a
`KeyError` that would discard a paid review; a ledger-write `OSError` is logged
(`gemini_ledger_write_failed`, → error topic) without discarding the successful result.

## Settings / env (`libs/core/config.py`)
`gemini_project` (`GEMINI_PROJECT`, empty default → builder fail-fasts), `gemini_location`
(`global`), `gemini_model` (`gemini-3.1-pro-preview`), `google_application_credentials`
(`GOOGLE_APPLICATION_CREDENTIALS` — the service-account JSON path; empty default),
`gemini_ledger_path` (`docs/development/gemini-costs.csv`), `gemini_reviewer_project_path`
(defaults to `REPO_ROOT / ai/surfaces/gemini-reviewer`, no env). Vertex uses service-account
ADC (`GOOGLE_APPLICATION_CREDENTIALS`), NOT the AI-Studio `GEMINI_API_KEY`. The `.env` /
`.env.test` keys are set on disk (both gitignored). The SA key is gitignored + never logged.

## MCP wiring (`.mcp.json`)
Repo-root `.mcp.json`: `mcpServers."gemini-reviewer"` = `{type:"stdio", command:"uv",
args:["run","python","-m","libs.llm.gemini.mcp_server"]}`. Claude Code auto-discovers it at
session start; it is `⏸ Pending approval` in `claude mcp list` until the owner approves once.
The `gemini_review` tool returns a Pydantic `ReviewResult` → FastMCP emits a typed
`output_schema`.

## Invariants
- **MCP name-shadow guard.** The `@mcp.tool()` function is named `gemini_review` (the tool
  name Claude-Code calls). `mcp_server.py` therefore imports the delegate as
  `_run_gemini_review` (`from libs.llm.gemini.review import gemini_review as
  _run_gemini_review`) — importing it under the same name would shadow the tool and make
  `run_review` recurse into the wrapper. Tests patch `_run_gemini_review`.
- **`config.py` stays SDK-free.** It holds only primitives (`thinking_level: str`); the str →
  `types.ThinkingLevel` enum map (`_THINKING`) lives in `review.py`. This keeps `config.py`
  unit-testable before the `google-genai` dep exists.
- **No cross-project imports.** The package lives in `libs/`; it imports only `libs.core`,
  `libs.llm.engine._read_brain`, `libs.templates.claude_banners`, and
  `libs.telegram.telegram_error_handler`.

## Context cache — not built in Phase 1 (viability check failed)
The design proposed moving the constant brain into a Gemini context cache (drop inline
`system_instruction`). At Execute the brain measured ~470 tokens (1881 chars) — far under
every Gemini explicit-cache minimum (≥1,024 tokens; 2,048 for Pro-tier), so `caches.create`
would reject it as «content too small», and re-sending ~470 brain tokens per call costs
~$0.0006 at $1.25/1M input. The task was SKIPPED: the inline `system_instruction` path is the
permanent baseline. `ensure_brain_cache` and the cached-path wiring do NOT exist in code
(grep empty). Revisit only if a future brain grows past the cache floor.

## Quality eval (opt-in, post-GCP)
`tests/libs/llm/gemini/test_reviewer_quality.py` (marked `gemini_eval`, EXCLUDED from the
default suite via `pyproject.toml` `addopts` `... and not gemini_eval`) hits REAL Gemini + a
DeepEval G-Eval judge. The judge (`tests/libs/llm/gemini/judge.py::GeminiFlashJudge`,
subclass of `DeepEvalBaseLLM`) runs on `gemini-3.5-flash` over the SAME Vertex client — no
OpenAI key. 3 golden fixtures under `tests/libs/llm/gemini/fixtures/`: 2 planted defects
(missing error handling · a named-rule PII violation) + 1 clean control (must raise zero
serious findings). `deepeval` is imported LAZILY inside the test so the default collection
never loads it. Runs only where Vertex creds exist (owner-set on LAB after the setup
runbook).

## Nested-schema fallback (Execute-smoke, post-GCP)
The primary path is `response_schema=ReviewResult`. If a real Vertex call 400s with
INVALID_ARGUMENT on the nested `ReviewResult` (`list[Finding]` + `Literal` enums), switch to
`response_json_schema=ReviewResult.model_json_schema()` (drop `response_schema`) — documented
in a comment in `build_generate_config`. A schema-reject 400 degrades to skip-with-banner,
never a silent pass. To be confirmed by the first real LAB call (setup runbook).

## Out of scope (Phase 1)
Dishka provider · `main.py` wiring · code-diff review · bot-runtime vision · Level-3 debate ·
per-perspective fan-out · the grounded-research helper · sending PHI · GCP setup as code
(owner-manual runbook only) · a Python "orchestrator/verification engine" (the loop is skill
prose in `dev-design §10` / `dev-plan §6`).

## Files
- `libs/llm/gemini/{__init__,schema,config,client,cost,review,mcp_server}.py`
- `ai/surfaces/gemini-reviewer/CLAUDE.md` (the brain)
- `.mcp.json` (repo root)
- `docs/development/gemini-costs.csv` (runtime ledger, gitignored)
- `scripts/gemini-reviewer-setup.md` (owner-manual GCP/Vertex runbook)
- Tests: `tests/libs/llm/gemini/` (schema/settings/config/client/cost/brain/review/
  mcp_server/skill_wiring + the opt-in `test_reviewer_quality` + `judge.py` + `fixtures/`)
- Design record: `docs/development/plans/2026-06-30-gemini-reviewer-design.md`
- Cross-links: `docs/system/libs/llm/engine/surfaces.md`,
  `docs/system/libs/llm/mcp/surface-gate.md`
