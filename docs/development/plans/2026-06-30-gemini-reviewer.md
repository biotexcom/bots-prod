# Gemini Reviewer (Phase 1) — Implementation Plan

> **For agentic workers:** implement task-by-task with TDD. Steps use `- [ ]`
> checkbox syntax. Do NOT use subagents for the work (process.md hard boundary).
> Each task ends green + committed before the next starts.

**Goal:** Ship a headless cross-vendor (Gemini) reviewer of our OWN design/plan
docs — a thin `google-genai`/Vertex client + typed findings + per-call cost
ledger, exposed as a stdio MCP tool that Claude-Code runs during `dev-design §10`
/ `dev-plan §6`, verifies by evidence, and never auto-applies.

**Architecture:** New vendor-isolated package `libs/llm/gemini/` (client, config,
schema, cost, review call, MCP server). A reviewer brain in
`ai/surfaces/gemini-reviewer/` loaded via the existing `_read_brain()`. The
orchestration/verification LOOP is PROSE Claude-Code follows from the skill wiring
— NOT a Python engine. Phase 1 ships NO Dishka provider and touches NO `main.py`;
the package is imported only by the MCP server + tests.

**Tech Stack:** Python 3.13, `google-genai` (Vertex, service-account ADC),
Pydantic v2, `mcp.server.fastmcp.FastMCP` (stdio), `stamina` retry, `deepeval`
(offline grader, opt-in eval suite only), pytest + `AsyncMock`.

---

## Context briefing

**Read FIRST (in full):**
- Design: `docs/development/plans/2026-06-30-gemini-reviewer-design.md` — the full
  spec. §4.1 (modules + `_PRICING`), §4.2 (brain verbatim), §4.4 (ledger), §4.5
  (MCP), §4.6c (CODE-vs-PROSE boundary), §4.6d (wiring verbatim), §4.8 (env),
  §4.10 (reuse map).
- Hand-off: `docs/development/handoff/gemini-reviewer.md` — LOCKED decisions +
  GOTCHAS (read every gotcha; they are traps this plan already routes around).
- Rules touched: `.claude/rules/error-handling.md`, `.claude/rules/logging.md`,
  `.claude/rules/testing.md`, `.claude/rules/security.md`,
  `.claude/rules/dependency-injection.md` §15 (fail-fast builder pattern).

**Reuse targets (do NOT rebuild — verified to exist):**
- `_read_brain(brain_dir: str, common: tuple[str, ...]) -> str` in
  `libs/llm/engine/claude_process_manager.py:75` — assembles `CLAUDE.md` +
  `sorted(.claude/rules/*.md)` + common fragments; raises `ValueError` on empty
  dir/prompt, `FileNotFoundError` on missing `CLAUDE.md`.
- `classify_error(error_text: str) -> ClassifiedError` and
  `log_claude_error(classified, event, **fields)` in
  `libs/templates/claude_banners.py:97,49` — the ONE error-classification choke
  point. EXTEND in place if a Gemini error string is systematically
  mis-bucketed; do NOT fork a `gemini_banners`.
- `Settings` in `libs/core/config.py:62` (`extra="ignore"` → new fields MUST be
  added explicitly). `REPO_ROOT` at `config.py:16` (the ai/ tree root).
- Errors hierarchy: `libs/core/errors.py` — `BaseAppError` → `InfraError`.
- Test idiom: `AsyncMock(spec=Cls)` + a canned return object (see
  `tests/libs/llm/engine/test_document_reader.py`,
  `tests/libs/llm/mcp/test_server.py`).
- `stamina.retry(*, on=..., attempts=..., wait_initial=..., wait_jitter=...)`
  (installed, `stamina.set_testing(active=True)` autouse-disables it in tests).

**Verified current google-genai API (context7 `/googleapis/python-genai`,
v1.33, 2026-07-01):**
- Vertex client: `genai.Client(vertexai=True, project=..., location="global")`.
  ADC from `GOOGLE_APPLICATION_CREDENTIALS` (service-account JSON), headless.
- Async call: `await client.aio.models.generate_content(model=..., contents=...,
  config=types.GenerateContentConfig(...))`.
- Structured output: `GenerateContentConfig(response_mime_type="application/json",
  response_schema=<PydanticModel>)`; read `resp.parsed` (typed instance) or
  `resp.text` (JSON). `resp.parsed` is `None` when parsing fails.
- Thinking: `types.ThinkingConfig(thinking_level=types.ThinkingLevel.HIGH)`
  passed as `thinking_config=` inside `GenerateContentConfig`. `thinking_level`
  is an **enum** (`ThinkingLevel.HIGH/LOW`), NOT a string — a str won't reliably
  coerce, so map the config str → enum in review.py.
- Safety: `safety_settings=[types.SafetySetting(category="HARM_CATEGORY_*",
  threshold="BLOCK_NONE")]`. `HarmBlockThreshold` values (context7): BLOCK_*,
  `BLOCK_NONE`, and `OFF`. `BLOCK_NONE` (don't block) is the safe universal choice;
  `OFF` fully disables the classifier but some categories may reject it → keep
  `BLOCK_NONE`.
- Usage: `resp.usage_metadata` fields `prompt_token_count`,
  `candidates_token_count` (EXCLUDES thoughts), `thoughts_token_count`,
  `cached_content_token_count`, `total_token_count`.
- Cache: `await client.aio.caches.create(model=..., config=
  types.CreateCachedContentConfig(contents=..., system_instruction=...,
  display_name=..., ttl="3600s"))` → `.name`; then
  `GenerateContentConfig(cached_content=<name>)`. Passing BOTH `cached_content`
  AND `system_instruction` is an API error.
- **Errors (VERIFIED, context7): `from google.genai import errors` —
  `errors.APIError(code: int, response_json, response=None)` is the base with
  `.code` (int), `.status` (str, e.g. "RESOURCE_EXHAUSTED"), `.message`;
  `errors.ClientError` (4xx) and `errors.ServerError` (5xx) subclass it.**
- **Native HTTP retry (VERIFIED, context7): the SDK retries transient HTTP
  itself — `genai.Client(..., http_options=types.HttpOptions(retry_options=
  types.HttpRetryOptions(attempts=3, http_status_codes=[408,429,500,502,503,
  504])))`.** Default retryable = 408/429/5xx with exp backoff + jitter. → We do
  NOT stamina-retry HTTP; stamina wraps ONLY the schema-parse retry.
- **`response_json_schema` fallback (VERIFIED, context7):** if
  `response_schema=<PydanticModel>` 400s on Vertex for the nested `ReviewResult`,
  switch to `response_json_schema=ReviewResult.model_json_schema()` (drop
  `response_schema`). A schema-reject 400 degrades to skip-with-banner, never a
  silent pass.

**Global scope guard (OUT — the plan must NOT pull these in):** code-diff review ·
bot-runtime vision · Level-3 debate · per-perspective fan-out · the
grounded-research helper · ANY Dishka provider / `main.py` wiring · sending PHI ·
building GCP setup as code (owner-manual runbook only). The orchestration/verify
loop is PROSE, not a module.

## Global Constraints

- **Python 3.13**, PEP 695 types (`type X = ...`), `from __future__ import
  annotations` at the top of every new module (matches the repo).
- **mypy --strict clean, first time** — no `Any` (except at the documented genai
  SDK boundary with a comment), no bare generics, explicit return types.
- **Ruff ≤88 cols**, families F E W I UP B C4 SIM RET PTH TC (+ANN/S on new code).
  Every snippet in this plan already fits ≤88 cols — copy verbatim.
- **Fast test suite stays ~15s and MOCKS all LLMs** — the real-API quality eval is
  a SEPARATE `-m gemini_eval` suite EXCLUDED from the default run (testing.md
  r9/r11). Run the fast subset: `pytest tests/libs/llm/gemini/ -q`.
- **English only** in the brain + all gemini code/docs (a dev tool — no RU/UZ,
  no `_t()`).
- **Secrets only in env** — the service-account JSON is a FILE on the LAB disk,
  gitignored, never committed, never logged. Do NOT reuse `GEMINI_API_KEY`
  (`.env:27`, the AI-Studio key).
- **Model id + pricing are dated** — `gemini-3.1-pro-preview`; re-verify the
  `_PRICING` values against Vertex pricing at Execute (design §4.1 note).
- **This runs in a headless MCP subprocess** spawned by Claude-Code — there is NO
  `TelegramErrorHandler` attached (that is bot-lifespan only). `logger.*` goes to
  the server's stderr, which Claude-Code captures. Do NOT wire a Telegram error
  handler.

## Norms & Safeguards

- **Package layout** (design §3 row 1): `libs/llm/gemini/{__init__, schema,
  config, client, cost, review, mcp_server}.py`. Exceptions live in `schema.py`
  (no import cycle — `schema` imports only stdlib + pydantic + `libs.core.errors`).
- **Error hierarchy:** `GeminiReviewError(InfraError)` (unrecoverable — client/API
  failure the caller surfaces as "review skipped") and
  `GeminiSchemaError(GeminiReviewError)` (parse/validation failure, retryable).
  Builder mis-config raises builtin `ValueError` (mirrors DI §15 normalizer).
- **Retry policy** (error-handling.md §4, external LLM I/O): TWO layers. (1)
  **Transient HTTP** (408/429/5xx) — retried NATIVELY by the SDK via the client's
  `HttpOptions(retry_options=HttpRetryOptions(...))` (Task 4), exp backoff+jitter.
  (2) **Schema parse** (a 200 whose JSON didn't validate) — `review.py` wraps ONLY
  this in `stamina.retry(on=(GeminiSchemaError, ValidationError), attempts=2)`.
  Once the SDK's HTTP attempts exhaust it raises `errors.APIError`, which
  propagates, gets classified by `.code`/`.status` + logged, and is re-raised as
  `GeminiReviewError`.
- **Error routing** (design §4.10): on any unrecoverable Gemini error, call
  `log_claude_error(classify_error(_error_signal(exc)), "gemini_review_failed",
  ...)` then raise `GeminiReviewError` — one log, then raise (error-handling.md §6
  "log OR raise"). `_error_signal` feeds `classify_error` the APIError `.code` +
  `.status` (so "429"/"503"/"401" route precisely) or the message for non-API
  errors. NEVER `except Exception` broadly except at the single MCP-tool boundary.
- **Logging — VERBOSE by design (logging.md: "много логинга не бывает").** Every
  meaningful step emits a structured event so a dev can reconstruct — in BOTH dev
  and prod — exactly how a run behaved and pinpoint a failure fast. A per-call
  `flow_run_id` (`structlog.contextvars.bind_contextvars`) correlates them all.
  Emit at INFO (visible on prod); put only the FULL payloads at DEBUG (dev-only,
  so prod disk survives — logging.md r6 + docker rotation). Required events:
  - `gemini_client_built` — project, location, model (NEVER the creds path/key).
  - `gemini_tool_called` (MCP entry) — phase, stage, `doc_len`, `diff_len`,
    `rules_len`, `self_review_len` (char counts, not the text at INFO).
  - `gemini_review_started` — model, `thinking_level`, `temperature`,
    `max_output_tokens`, `cached` (bool), the four input char counts.
  - `gemini_review_retry` — on each schema-parse retry: `attempt`, why.
  - `gemini_brain_cache_created` — cache name + ttl (Task 9).
  - `gemini_review_completed` — `raised`, `verdict`, severity breakdown
    (`critical`/`warning`/`suggestion` counts), `prompt_tok`, `candidates_tok`,
    `thoughts_tok`, `cached_tok`, `cost_usd`, `ledger_path`.
  - `gemini_review_failed` — category + `error` + `code` + `status` + `kind`.
  - DEBUG-only: `gemini_review_payload` (full assembled `contents`) +
    `gemini_review_raw` (full `resp.text`) — for deep local debugging.
  These are NOT under the bot-flow drift-lock (dev tool, not a registered bot
  flow) — no `test_*_flow` change; but a task test asserts the `started`/
  `completed`/`failed` trio fires (below).
- **Errors → Telegram error topic (MANDATORY — owner: fast detection + fix).**
  The MCP server process ATTACHES the SAME `setup_telegram_error_handler(bot,
  settings.error_topic_group_id, settings.error_topic_id)` the bot uses (it hooks
  the ROOT logger, so every `logger.error` — incl. `log_claude_error` /
  `gemini_review_failed` — is forwarded to the topic). Reuse verbatim (no fork).
  No-op when the topic ids are 0 (test/unconfigured). Result: a failed review is
  visible in TWO channels — the Claude-Code session banner (immediate, §4.6d
  step 4) AND the error topic (durable, triageable later). Built in Task 8.
- **Ledger** (design §4.4): one row per response carrying `usage_metadata`; a
  retried non-billed failure writes NO row (no double-count). Columns:
  `timestamp,phase,stage,model,prompt_tok,candidates_tok,thoughts_tok,cached_tok,
  cost_usd,raised`. `cost.py` writes the header iff the file is absent, then
  appends. All values are internal/controlled → CSV-injection rule (security.md
  §1) is N/A.
- **No secrets in logs/ledger** — NEVER the SA key / creds path / bot token. The
  design docs (our own, no PHI) may appear at DEBUG (full payload) but at INFO
  only their sizes — keeps prod logs bounded.
- **CODE seam is small:** the only Python deliverables are `libs/llm/gemini/**` +
  tests. Steps 1/3/4/5 of §4.6 (package/verify/synthesize/owner-decide) are skill
  PROSE (Task 10) with NO unit tests.

## Clarify log (every ambiguity → resolution; nothing left open)

1. **Brain shape — CLAUDE.md-only vs +rules?** Design §3 row 2 lists
   `CLAUDE.md + .claude/rules/*.md`, but §4.2 provides the COMPLETE brain as one
   tight verbatim block and stresses "Kept TIGHT". → **Resolution:** author the
   brain as `ai/surfaces/gemini-reviewer/CLAUDE.md` ONLY (the §4.2 text). No
   `.claude/rules/*` files — `_read_brain` handles an absent `rules/` dir
   (`if rules_dir.is_dir()`). The "+.claude/rules/*" in the table is the generic
   brain-shape notation; the tight single-block design overrides it. Faithful
   minimal reading, not an invention.
2. **Where is the brain dir configured?** §4.8's env list omits a brain-dir var,
   but `_read_brain` needs a path. → **Resolution:** add
   `gemini_reviewer_project_path: str` to `Settings`, defaulting to
   `str(REPO_ROOT / "ai/surfaces/gemini-reviewer")` — mirrors the existing
   `qa_project_path` / `document_reader_project_path` convention (no env needed,
   overridable). Required by §4.2 "loaded via existing `_read_brain()`".
3. **Cost formula — cached double-count.** Design §4.4 writes
   `prompt*in + (cand+thoughts)*out + cached*cache`, but `prompt_token_count`
   already INCLUDES cached tokens (context7-confirmed) → that double-charges the
   cached slice. → **Resolution:** implement the correct form
   `(prompt-cached)*in + cached*cache + (cand+thoughts)*out` (all /1e6). In
   Phase-1 baseline `cached=0`, so it equals the design exactly; the correction
   only matters once caching (Task 9) lands. Documented deliberate refinement.
4. **`GeminiConfig` — hold SDK types or primitives?** → **Resolution:** hold
   PRIMITIVES only (`thinking_level: str`, `temperature: float`, `seed: int`,
   `max_output_tokens: int`, `safety_off: bool`) + `_PRICING`. `review.py`
   translates them to `types.GenerateContentConfig`. Keeps `config.py` import-free
   of `google.genai` → trivially unit-testable before the dep exists (Task 3
   precedes the Task-4 dep add).
5. **`gemini_review` signature.** Design shows `gemini_review(inp) -> ReviewResult`
   but the call needs client/config/model/ledger/brain. → **Resolution:**
   `async def gemini_review(inp: ReviewInput, *, client, config, model,
   ledger_path, phase, stage, brain=None, cached_content=None) -> ReviewResult` —
   `inp` positional (as designed), deps keyword-only (injectable for tests).
   Baseline passes `brain=<str>, cached_content=None`; Task 9 flips to
   `brain=None, cached_content=<name>` (the both-None-guard forbids passing both).
6. **Ledger file — commit or gitignore?** The design leaves it under
   `docs/development/` (tracked area) but it grows at runtime. → **Resolution:**
   this phase creates NO real CSV (tests use `tmp_path`); the real file is born on
   the first LAB call. Whether accumulated rows get committed is deferred to the
   owner (surfaced as a hand-off proposal), NOT decided here. No guess baked in.
7. **Do we extend `classify_error` with Gemini categories?** → **Resolution:**
   reuse AS-IS (its substrings already catch `503/529/overloaded/timeout/429/rate
   limit/auth/credit`); a Gemini quota error mapping to `unknown` is acceptable
   for a log field (the user-facing banner is Claude's prose, not `.text`). Add a
   category ONLY if a golden error string proves a systematic mis-bucket — a
   one-line dict+Literal edit; NOT planned as work now.
8. **Deepeval placement.** Design §3 row 10 says "dev group". It is heavy and only
   used by the opt-in eval (Task 11). → **Resolution:** add it in Task 11 (where
   first used), in the `dev` group per the design. Every prior task installs only
   `google-genai`.
9. **Error channel — reach the Telegram error topic?** The reviewer runs in a
   headless MCP subprocess OUTSIDE the bot, so `TelegramErrorHandler` (attached
   only in `main.py`) is ABSENT by default → a naive `log_claude_error` would NOT
   reach the topic. → **Resolution (OWNER DECIDED 2026-07-01): route to the topic
   — MANDATORY.** The MCP server process attaches the SAME
   `setup_telegram_error_handler(bot, settings.error_topic_group_id,
   settings.error_topic_id)` the bot uses (Task 8), so every `logger.error` /
   `gemini_review_failed` is forwarded to the error topic for fast detection + fix
   — no-op when the topic ids are 0. Failures are visible in BOTH channels: the
   Claude-Code session banner (immediate, §4.6d step 4) AND the error topic
   (durable). This overrides the earlier "session-only" lean.

## §2 Skill audit trail (read / skip — grounded, not memory)

- **python-idioms** — READ. Every new module; guard clauses, `type` aliases,
  frozen dataclasses, `pathlib`, no mutable defaults.
- **error-handling-patterns** — READ. Custom hierarchy slot, `raise ... from`,
  `stamina.retry` transient-only, no bare `except`, log-or-raise, ExceptionGroup
  N/A (no TaskGroup here).
- **structured-logging** — READ. `flow_run_id` bind, `*_started`/`*_completed` at
  INFO, `structlog.get_logger(__name__)`, no secrets/PII; behavioural-capture
  middleware is bot-only → N/A for this dev tool.
- **python-testing-strategies** — READ. TDD per task, mock at the SDK boundary,
  `AsyncMock(spec=...)`, parametrized edges, no sleeps.
- **python-layered-architecture** — READ. New `libs/llm/gemini/` package
  placement; vendor-isolated client, no cross-project imports, no bot coupling.
- **python-design-patterns** — READ. `GeminiConfig` value object + builder
  function; a bare `asyncio.Semaphore` (NOT a copied `ClaudePool`, rule-of-three
  YAGNI); no speculative abstraction.
- **async-python-patterns** — READ. `client.aio.*` await path, `Semaphore(2)` cap,
  no fire-and-forget, no blocking calls in the async path.
- **test-quality** — READ (applied lightly). The cost math + retry/route logic get
  parametrized edge tests; thin wrappers (schema, MCP glue) get one happy + one
  failure each per its "when NOT" guidance.
- **fastapi-patterns** — SKIP. No FastAPI route added; MCP is stdio, not HTTP.
- **telegram-features** — SKIP. No bot handler/keyboard/FSM/webhook; dev tool only.
- **postgres-patterns** — SKIP. No SQL/migration; the ledger is a CSV file.
- **redis-patterns** — SKIP. No Redis state; the tool is stateless per call.
- **python-performance** — SKIP. One call per phase behind a Semaphore; not a hot
  path (design §5 red-team: no contention).
- **docker-patterns / docker-networking-images** — SKIP. No compose/Dockerfile
  change; the MCP server runs via `uv run` on LAB, not in the bot container.
- **context7** — USED. Verified google-genai v1.33 Vertex/async/schema/thinking/
  safety/usage/cache API above (this session).
- **tighten-types / try-except** — Execute-time audit skills; run on the written
  code during Execute (per `dev-execute`), not plan-reading skills here.

---

## Task graph (topological; `[P]` = independent)

1. Task 1 — `schema.py` (models + `ReviewInput` + exceptions) `[P]`
2. Task 2 — Settings fields + env + gitignore + pytest marker `[P]`
3. Task 3 — `config.py` (`GeminiConfig` + `_PRICING`) `[P]`
4. Task 4 — `google-genai` dep + `client.py` (fail-fast builder + semaphore)
5. Task 5 — `cost.py` (usage→USD + ledger writer)
6. Task 6 — reviewer brain `ai/surfaces/gemini-reviewer/CLAUDE.md`
7. Task 7 — `review.py` (`gemini_review` + retry + routing + logging + ledger)
8. Task 8 — `mcp_server.py` + `.mcp.json`
9. Task 9 — context-cache optimization (separate, AFTER inline works)
10. Task 10 — skill wiring (`dev-design §10` + `dev-plan §6`, owner-signed)
11. Task 11 — quality-eval `-m gemini_eval` suite + `deepeval` + golden fixtures
12. Task 12 — system spec `docs/system/libs/llm/gemini.md`
13. Task 13 — GCP setup runbook `scripts/gemini-reviewer-setup.md`

Dependencies: 4←2; 5←{2,3}; 7←{1,3,4,5,6}; 8←7; 9←7; 10←8; 11←{6,7}; 12←(all
code); 13 `[P]`.

---

### Task 1: `schema.py` — typed findings, `ReviewInput`, exceptions

**Files:**
- Create: `libs/llm/gemini/__init__.py` (empty package marker)
- Create: `libs/llm/gemini/schema.py`
- Create: `tests/libs/llm/gemini/__init__.py` (empty)
- Test: `tests/libs/llm/gemini/test_schema.py`

**Interfaces:**
- Produces: `Finding` (BaseModel), `ReviewResult` (BaseModel),
  `ReviewInput` (frozen dataclass, fields `document/diff/rules/self_review: str`),
  `GeminiReviewError(InfraError)`, `GeminiSchemaError(GeminiReviewError)`.

- [ ] **Step 1: Write the failing test** — `tests/libs/llm/gemini/test_schema.py`

```python
from __future__ import annotations

import dataclasses

import pytest
from pydantic import ValidationError

from libs.core.errors import InfraError
from libs.llm.gemini.schema import (
    Finding,
    GeminiReviewError,
    GeminiSchemaError,
    ReviewInput,
    ReviewResult,
)


def _finding(**over: object) -> dict[str, object]:
    base: dict[str, object] = {
        "severity": "warning",
        "perspective": "consistency",
        "location": "§4.2",
        "claim": "x contradicts y",
        "evidence_quote": "the doc says x",
        "proposed_fix": "align x with y",
        "confidence": "high",
    }
    base.update(over)
    return base


def test_review_result_parses_full_payload() -> None:
    result = ReviewResult.model_validate(
        {
            "findings": [_finding()],
            "strengths": ["clear scope"],
            "disagreements_with_author": ["prefers option B"],
            "verdict": "approved_with_comments",
        }
    )
    assert result.findings[0].severity == "warning"
    assert result.verdict == "approved_with_comments"


def test_review_result_empty_findings_ok() -> None:
    result = ReviewResult.model_validate(
        {
            "findings": [],
            "strengths": [],
            "disagreements_with_author": [],
            "verdict": "approved",
        }
    )
    assert result.findings == []


@pytest.mark.parametrize("bad", ["blocker", "nit", "", "Critical"])
def test_finding_rejects_unknown_severity(bad: str) -> None:
    with pytest.raises(ValidationError):
        Finding.model_validate(_finding(severity=bad))


@pytest.mark.parametrize("bad", ["approve", "reject", ""])
def test_review_result_rejects_unknown_verdict(bad: str) -> None:
    with pytest.raises(ValidationError):
        ReviewResult.model_validate(
            {
                "findings": [],
                "strengths": [],
                "disagreements_with_author": [],
                "verdict": bad,
            }
        )


def test_review_input_is_frozen() -> None:
    inp = ReviewInput(document="d", diff="f", rules="r", self_review="s")
    assert inp.document == "d"
    with pytest.raises(dataclasses.FrozenInstanceError):
        inp.document = "z"  # type: ignore[misc]


def test_exception_hierarchy() -> None:
    assert issubclass(GeminiReviewError, InfraError)
    assert issubclass(GeminiSchemaError, GeminiReviewError)
```

- [ ] **Step 2: Run — expect FAIL** (module missing)

Run: `pytest tests/libs/llm/gemini/test_schema.py -q`
Expected: FAIL — `ModuleNotFoundError: libs.llm.gemini.schema`.

- [ ] **Step 3: Create `libs/llm/gemini/__init__.py`** (empty) and
  `tests/libs/llm/gemini/__init__.py` (empty), then write `schema.py`:

```python
"""Typed findings + input + errors for the Gemini cross-vendor reviewer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

from libs.core.errors import InfraError

type Severity = Literal["critical", "warning", "suggestion"]
type Confidence = Literal["high", "medium", "low", "unknown"]
type Verdict = Literal[
    "approved", "approved_with_comments", "significant_concerns"
]


class Finding(BaseModel):
    """One reviewer observation. `evidence_quote` is mandatory — a finding
    without a verbatim quote is unverifiable (design §4.2 discipline)."""

    severity: Severity
    perspective: str
    location: str
    claim: str
    evidence_quote: str
    proposed_fix: str
    confidence: Confidence


class ReviewResult(BaseModel):
    """The reviewer's full structured response (Gemini `response_schema`)."""

    findings: list[Finding]
    strengths: list[str]
    disagreements_with_author: list[str]
    verdict: Verdict


@dataclass(frozen=True, slots=True)
class ReviewInput:
    """The 4 variable inputs the MCP tool assembles from its str args. NOT a
    response schema — it never leaves the Python side as a model."""

    document: str
    diff: str
    rules: str
    self_review: str


class GeminiReviewError(InfraError):
    """Unrecoverable Gemini review failure (client build / API / exhausted
    retries). The caller surfaces it as 'review skipped'."""


class GeminiSchemaError(GeminiReviewError):
    """The response could not be parsed into `ReviewResult` — retryable."""
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_schema.py -q`
Expected: PASS (7 tests / all params).

- [ ] **Step 5: Commit**

```bash
git add libs/llm/gemini/__init__.py libs/llm/gemini/schema.py \
  tests/libs/llm/gemini/__init__.py tests/libs/llm/gemini/test_schema.py
git commit -m "feat(gemini): typed review schema + ReviewInput + errors"
```

**Definition of Done:** `ReviewResult.model_validate` accepts the full payload +
empty-findings payload; rejects unknown severity/verdict; `ReviewInput` frozen;
exception hierarchy `GeminiSchemaError ⊂ GeminiReviewError ⊂ InfraError`.

**Risk/rollback:** pure new files — `git rm` the package to revert.

---

### Task 2: Settings fields + env + gitignore + pytest marker

**Files:**
- Modify: `libs/core/config.py` (add 6 fields to `Settings`)
- Modify: `.env`, `.env.test` (gitignored — edited on disk, not committed)
- Modify: `.gitignore` (SA key belt-and-suspenders)
- Modify: `pyproject.toml` (register `gemini_eval` marker + deselect by default)
- Test: `tests/libs/llm/gemini/test_settings.py`

**Interfaces:**
- Produces: `Settings.gemini_project/gemini_location/gemini_model/
  google_application_credentials/gemini_ledger_path: str` and
  `Settings.gemini_reviewer_project_path: str`.

- [ ] **Step 1: Write the failing test** — `test_settings.py`

> **Execute divergence (2026-07-01):** `tests/conftest.py:17` does
> `load_dotenv(.env.test, override=True)`, so the `.env.test` placeholders
> (`GEMINI_PROJECT=test-project`, `GOOGLE_APPLICATION_CREDENTIALS=/tmp/fake-sa.json`)
> leak into `os.environ`. Pydantic-settings reads `os.environ` even with
> `_env_file=None` (that arg suppresses the .env FILE, not the process env), and
> `GOOGLE_APPLICATION_CREDENTIALS` can also be set ambiently on a GCP dev box. So a
> defaults test MUST `monkeypatch.delenv` those two vars to assert the CODE-level
> field defaults. The other three (`GEMINI_LOCATION/MODEL/LEDGER_PATH`) match the
> defaults, so their env leak is a no-op.

```python
from __future__ import annotations

import pytest

from libs.core.config import REPO_ROOT, Settings


def _settings() -> Settings:
    return Settings(
        bot_token="x",
        database_url="postgresql://localhost/test",
        debug=True,
        _env_file=None,
    )


def test_gemini_defaults_present(monkeypatch: pytest.MonkeyPatch) -> None:
    # conftest load_dotenv(.env.test) + ambient GCP env leak these two → delete
    # so we assert the code-level defaults, not the loaded placeholders.
    monkeypatch.delenv("GEMINI_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    s = _settings()
    assert s.gemini_location == "global"
    assert s.gemini_model == "gemini-3.1-pro-preview"
    assert s.gemini_ledger_path == "docs/development/gemini-costs.csv"
    assert s.gemini_reviewer_project_path == str(
        REPO_ROOT / "ai/surfaces/gemini-reviewer"
    )
    # Vertex creds default empty → the builder fail-fasts (Task 4).
    assert s.gemini_project == ""
    assert s.google_application_credentials == ""
```

- [ ] **Step 2: Run — expect FAIL** (`AttributeError: gemini_location`)

Run: `pytest tests/libs/llm/gemini/test_settings.py -q`
Expected: FAIL.

- [ ] **Step 3: Add fields to `Settings`** in `libs/core/config.py`, immediately
  after the `lab_operator_project_path` field (keep the block of brain-dir paths
  together), and before `error_topic_group_id`:

```python
    # Gemini cross-vendor reviewer (dev tool — Vertex service-account path).
    # Empty creds/project by default; the client builder fail-fasts if a real
    # run leaves them unset (see libs/llm/gemini/client.py). Do NOT reuse
    # GEMINI_API_KEY (the AI-Studio OCR key) — Vertex uses ADC only.
    gemini_project: str = ""
    gemini_location: str = "global"
    gemini_model: str = "gemini-3.1-pro-preview"
    google_application_credentials: str = ""
    gemini_ledger_path: str = "docs/development/gemini-costs.csv"
    gemini_reviewer_project_path: str = str(
        REPO_ROOT / "ai/surfaces/gemini-reviewer"
    )
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_settings.py -q`
Expected: PASS.

- [ ] **Step 5: Edit `.env` and `.env.test`** (on-disk only — both are
  gitignored). Append to each, under a new `# Gemini reviewer (Vertex)` heading.
  `.env.test` uses placeholders (tests mock the API; the client is never built
  there):

`.env` (LAB real values — the SA key path is a real abs path the owner sets):
```
# Gemini reviewer (Vertex — service-account ADC)
GEMINI_PROJECT=
GEMINI_LOCATION=global
GEMINI_MODEL=gemini-3.1-pro-preview
GOOGLE_APPLICATION_CREDENTIALS=
GEMINI_LEDGER_PATH=docs/development/gemini-costs.csv
```

`.env.test` (placeholders):
```
# Gemini reviewer (Vertex) — placeholders; tests mock the API
GEMINI_PROJECT=test-project
GEMINI_LOCATION=global
GEMINI_MODEL=gemini-3.1-pro-preview
GOOGLE_APPLICATION_CREDENTIALS=/tmp/fake-sa.json
GEMINI_LEDGER_PATH=docs/development/gemini-costs.csv
```

- [ ] **Step 6: Add to `.gitignore`** (after the existing SA-key globs, line ~8):

```
**/gemini-reviewer-sa.json
docs/development/gemini-costs.csv
```

(The ledger line keeps the runtime-generated CSV out of git — Clarify #6; the
owner may reverse this if they want the ledger tracked.)

- [ ] **Step 7: Register the `gemini_eval` marker** in `pyproject.toml`.
  Extend `addopts` to deselect it by default, and add the marker doc:

`addopts` becomes:
```
addopts = "-n auto --dist loadgroup --import-mode=importlib -m 'not vision and not video and not gemini_eval'"
```

Add to `markers`:
```
    "gemini_eval: hits REAL Gemini + a judge model (Vertex $ + a judge LLM) — opt-in quality eval; excluded by default, run with `-m gemini_eval`",
```

- [ ] **Step 8: Verify the fast suite is unchanged + marker deselects**

Run: `pytest tests/libs/llm/gemini/ -q`
Expected: PASS (schema + settings). No `PytestUnknownMarkWarning`.
Run: `pytest tests/libs/llm/gemini/ --collect-only -q -m gemini_eval`
Expected: 0 tests collected now (none marked yet) — proves the marker is known.

- [ ] **Step 9: Commit** (env files are gitignored → not staged; that is expected)

```bash
git add libs/core/config.py .gitignore pyproject.toml \
  tests/libs/llm/gemini/test_settings.py
git commit -m "feat(gemini): settings fields, gitignore, gemini_eval marker"
```

**Definition of Done:** the 6 fields resolve with the exact defaults asserted;
`-m gemini_eval` is deselected by default `addopts`; the marker is registered (no
unknown-mark warning); `.env`/`.env.test` carry the 5 env keys on disk.

**Risk/rollback:** revert `config.py`/`pyproject.toml`/`.gitignore` via git; env
edits are local-only.

---

### Task 3: `config.py` — `GeminiConfig` + `_PRICING`

**Files:**
- Create: `libs/llm/gemini/config.py`
- Test: `tests/libs/llm/gemini/test_config.py`

**Interfaces:**
- Produces: `GeminiConfig` (frozen dataclass, primitives only) with defaults
  tuned for review; `PRICING: dict[str, PriceRow]` where
  `PriceRow = tuple[float, float, float]` = (in, out, cache) USD per 1M tokens.

- [ ] **Step 1: Write the failing test** — `test_config.py`

```python
from __future__ import annotations

import dataclasses

from libs.llm.gemini.config import PRICING, GeminiConfig


def test_default_config_tuned_for_review() -> None:
    cfg = GeminiConfig()
    assert cfg.thinking_level == "high"
    assert cfg.temperature == 0.1
    assert cfg.candidate_count == 1
    assert cfg.max_output_tokens == 16384
    assert cfg.safety_off is True
    assert isinstance(cfg.seed, int)


def test_config_is_frozen() -> None:
    cfg = GeminiConfig()
    with pytest.raises(dataclasses.FrozenInstanceError):
        cfg.temperature = 0.9  # type: ignore[misc]


def test_pricing_has_review_and_flash_models() -> None:
    assert PRICING["gemini-3.1-pro-preview"] == (1.25, 10.00, 0.13)
    assert PRICING["gemini-3.5-flash"] == (0.30, 2.50, 0.03)
    # every row is (in, out, cache), all positive
    for row in PRICING.values():
        assert len(row) == 3 and all(r > 0 for r in row)
```

(add `import pytest` at the top.)

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/libs/llm/gemini/test_config.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Write `config.py`**

```python
"""Gemini reviewer knobs (primitives only — translated to the SDK config in
review.py so this module stays import-free of google.genai) + the pricing
table used by cost.py."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

# USD per 1M tokens: (input, output, cached-input). Output includes thinking
# tokens (Vertex bills thoughts as output). Current as of 2026-06-30 —
# RE-VERIFY against Vertex pricing at Execute (design §4.1).
type PriceRow = tuple[float, float, float]

PRICING: Final[dict[str, PriceRow]] = {
    "gemini-3.1-pro-preview": (1.25, 10.00, 0.13),  # ≤200k input tier
    "gemini-3.5-flash": (0.30, 2.50, 0.03),
}

# Fixed seed → reproducible re-runs so an honest re-compare is possible.
_REVIEW_SEED: Final[int] = 20260630


@dataclass(frozen=True, slots=True)
class GeminiConfig:
    """Review-tuned generation knobs. 3.1 Pro defaults to thinking 'low';
    review needs max reasoning → 'high'. Near-deterministic critique."""

    thinking_level: str = "high"
    temperature: float = 0.1
    seed: int = _REVIEW_SEED
    candidate_count: int = 1
    # Thinking tokens count against this too → headroom.
    max_output_tokens: int = 16384
    # Internal medical text → disable safety filters (BLOCK_NONE per category).
    safety_off: bool = True
    # top_p / top_k left unset for 3.x (SDK/model defaults).
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_config.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/llm/gemini/config.py tests/libs/llm/gemini/test_config.py
git commit -m "feat(gemini): review-tuned GeminiConfig + pricing table"
```

**Definition of Done:** `GeminiConfig()` yields the review defaults; frozen;
`PRICING` has both models with exact tuples; no `google.genai` import in
`config.py` (`grep -L "google.genai" libs/llm/gemini/config.py` lists it).

**Risk/rollback:** pure new file.

---

### Task 4: `google-genai` dependency + `client.py`

**Files:**
- Modify: `pyproject.toml` (`[project].dependencies`)
- Create: `libs/llm/gemini/client.py`
- Test: `tests/libs/llm/gemini/test_client.py`

**Interfaces:**
- Produces: `build_gemini_client(settings: Settings) -> genai.Client` (fail-fast
  `ValueError` on empty `gemini_project`/`google_application_credentials`);
  `REVIEW_SEMAPHORE: asyncio.Semaphore` (cap 2, module-level).

- [ ] **Step 1: Add the dependency**

```bash
uv add "google-genai>=1.33"
```
Then confirm the errors module names (Global Constraints note):
```bash
uv run python -c "from google.genai import errors; \
print(errors.APIError, errors.ClientError, errors.ServerError)"
```
Expected: three class reprs print. If any name differs, update the import in
`client.py`/`review.py` accordingly and note it in the task commit.

- [ ] **Step 2: Write the failing test** — `test_client.py`

```python
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from libs.core.config import Settings
from libs.llm.gemini import client as client_mod
from libs.llm.gemini.client import REVIEW_SEMAPHORE, build_gemini_client


def _settings(**over: object) -> Settings:
    base: dict[str, object] = {
        "bot_token": "x",
        "database_url": "postgresql://localhost/test",
        "debug": True,
        "gemini_project": "proj",
        "google_application_credentials": "/tmp/sa.json",
        "_env_file": None,
    }
    base.update(over)
    return Settings(**base)  # type: ignore[arg-type]


def test_build_client_passes_vertex_args(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        client_mod.genai,
        "Client",
        lambda **kw: captured.update(kw) or MagicMock(),
    )
    build_gemini_client(_settings(gemini_location="global"))
    assert captured["vertexai"] is True
    assert captured["project"] == "proj"
    assert captured["location"] == "global"


@pytest.mark.parametrize(
    "over",
    [{"gemini_project": ""}, {"google_application_credentials": ""}],
)
def test_build_client_fail_fast_on_empty_config(
    over: dict[str, object], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_mod.genai, "Client", lambda **kw: MagicMock())
    with pytest.raises(ValueError, match="GEMINI_PROJECT|GOOGLE_APPLICATION"):
        build_gemini_client(_settings(**over))


def test_review_semaphore_cap_is_two() -> None:
    assert REVIEW_SEMAPHORE._value == 2  # noqa: SLF001
```

- [ ] **Step 3: Run — expect FAIL**

Run: `pytest tests/libs/llm/gemini/test_client.py -q`
Expected: FAIL — module missing.

- [ ] **Step 4: Write `client.py`**

```python
"""Vertex google-genai client builder + a bare concurrency cap. First true
HTTP-SDK LLM client in the repo (the Claude engine is CLI-subprocess only).
Imported ONLY by the MCP server + tests — never by main.py / a Dishka
provider (Phase-1 scope, design §4.1)."""

from __future__ import annotations

import asyncio
import os
from typing import Final

import structlog
from google import genai
from google.genai import types

from libs.core.config import Settings

logger = structlog.get_logger(__name__)

# One reviewer call per phase; a bare semaphore is enough for a single
# consumer. Do NOT copy ClaudePool — mirror it only at a 3rd consumer (YAGNI).
REVIEW_SEMAPHORE: Final[asyncio.Semaphore] = asyncio.Semaphore(2)

# Transient-HTTP retry is handled NATIVELY by the SDK (exp backoff + jitter) —
# so review.py does NOT stamina-retry HTTP errors, only schema-parse. Default
# retryable set is 408/429/5xx; we pin it explicitly so an SDK default change
# can't silently stop retrying. (context7 /googleapis/python-genai:
# types.HttpRetryOptions.)
_RETRY_OPTIONS: Final[types.HttpRetryOptions] = types.HttpRetryOptions(
    attempts=3,
    http_status_codes=[408, 429, 500, 502, 503, 504],
)


def build_gemini_client(settings: Settings) -> genai.Client:
    """Build a headless Vertex client (service-account ADC). Fail-fast with a
    readable ValueError on empty project/creds (mirrors the DI §15 normalizer)
    → caught by the §4.6b skip-with-banner path."""
    if not settings.gemini_project:
        raise ValueError(
            "GEMINI_PROJECT is empty — set it to the GCP project id"
        )
    if not settings.google_application_credentials:
        raise ValueError(
            "GOOGLE_APPLICATION_CREDENTIALS is empty — set it to the "
            "service-account JSON key path"
        )
    # The SDK reads ADC from this env var; set it from Settings so a single
    # source (the config) drives the credential path.
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = (
        settings.google_application_credentials
    )
    # Log the build (NEVER the creds path/key) so a dev sees the client is up.
    logger.info(
        "gemini_client_built",
        project=settings.gemini_project,
        location=settings.gemini_location,
        model=settings.gemini_model,
    )
    return genai.Client(
        vertexai=True,
        project=settings.gemini_project,
        location=settings.gemini_location,
        http_options=types.HttpOptions(retry_options=_RETRY_OPTIONS),
    )
```

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_client.py -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml uv.lock libs/llm/gemini/client.py \
  tests/libs/llm/gemini/test_client.py
git commit -m "feat(gemini): google-genai dep + fail-fast Vertex client builder"
```

**Definition of Done:** builder passes `vertexai=True`+project+location; raises
`ValueError` naming the missing env var on empty project OR creds; semaphore cap
= 2; `uv run python -c "import google.genai"` succeeds.

**Risk/rollback:** `uv remove google-genai` + `git rm client.py` to revert.

---

### Task 5: `cost.py` — usage → USD + append-only ledger

**Files:**
- Create: `libs/llm/gemini/cost.py`
- Test: `tests/libs/llm/gemini/test_cost.py`

**Interfaces:**
- Consumes: `PRICING` (Task 3).
- Produces: `usage_to_cost(usage, model: str) -> CostBreakdown` and
  `append_ledger_row(path: Path, row: LedgerRow) -> None`;
  `CostBreakdown` (frozen: `prompt_tok/candidates_tok/thoughts_tok/cached_tok:
  int`, `cost_usd: float`); `LedgerRow` (frozen: adds `phase/stage/model: str`
  over the breakdown fields). `usage` is any object exposing the four
  `*_token_count` attributes (the genai `usage_metadata`).

- [ ] **Step 1: Write the failing test** — `test_cost.py`

```python
from __future__ import annotations

import csv
from pathlib import Path
from types import SimpleNamespace

from libs.llm.gemini.cost import (
    CostBreakdown,
    LedgerRow,
    append_ledger_row,
    usage_to_cost,
)


def _usage(prompt: int, cand: int, thoughts: int, cached: int) -> SimpleNamespace:
    return SimpleNamespace(
        prompt_token_count=prompt,
        candidates_token_count=cand,
        thoughts_token_count=thoughts,
        cached_content_token_count=cached,
    )


def test_cost_no_cache_matches_design_formula() -> None:
    # 1M prompt, 100k candidates, 50k thoughts, 0 cached on the pro model:
    # in=1.25, out=10.00 → 1.25 + (0.15)*10 = 1.25 + 1.5 = 2.75
    bd = usage_to_cost(
        _usage(1_000_000, 100_000, 50_000, 0), "gemini-3.1-pro-preview"
    )
    assert bd.cost_usd == pytest.approx(2.75)
    assert bd.thoughts_tok == 50_000


def test_cost_subtracts_cached_from_billable_input() -> None:
    # 1M prompt of which 1M cached → billable input 0; cached billed at 0.13.
    bd = usage_to_cost(
        _usage(1_000_000, 0, 0, 1_000_000), "gemini-3.1-pro-preview"
    )
    assert bd.cost_usd == pytest.approx(0.13)


def test_none_token_counts_treated_as_zero() -> None:
    bd = usage_to_cost(
        SimpleNamespace(
            prompt_token_count=None,
            candidates_token_count=None,
            thoughts_token_count=None,
            cached_content_token_count=None,
        ),
        "gemini-3.5-flash",
    )
    assert bd.cost_usd == 0.0


def test_ledger_writes_header_once_then_appends(tmp_path: Path) -> None:
    path = tmp_path / "costs.csv"
    row = LedgerRow(
        phase="p",
        stage="§6",
        model="gemini-3.1-pro-preview",
        prompt_tok=10,
        candidates_tok=2,
        thoughts_tok=1,
        cached_tok=0,
        cost_usd=0.5,
        raised=3,
    )
    append_ledger_row(path, row)
    append_ledger_row(path, row)
    rows = list(csv.reader(path.read_text().splitlines()))
    assert rows[0] == [
        "timestamp", "phase", "stage", "model", "prompt_tok",
        "candidates_tok", "thoughts_tok", "cached_tok", "cost_usd", "raised",
    ]
    assert len(rows) == 3  # header + 2 data rows
    assert rows[1][1:4] == ["p", "§6", "gemini-3.1-pro-preview"]
```

(add `import pytest`.)

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/libs/llm/gemini/test_cost.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Write `cost.py`**

```python
"""Compute per-response USD from usage_metadata + append the cost ledger.
Written ONCE per response carrying usage_metadata (design §4.4) — a retried
non-billed failure writes no row. All values are internal/controlled → the
CSV-injection rule (security.md §1) is N/A."""

from __future__ import annotations

import csv
from dataclasses import astuple, dataclass
from pathlib import Path

from libs.core.timezone import now_tashkent
from libs.llm.gemini.config import PRICING

_HEADER: tuple[str, ...] = (
    "timestamp",
    "phase",
    "stage",
    "model",
    "prompt_tok",
    "candidates_tok",
    "thoughts_tok",
    "cached_tok",
    "cost_usd",
    "raised",
)


@dataclass(frozen=True, slots=True)
class CostBreakdown:
    prompt_tok: int
    candidates_tok: int
    thoughts_tok: int
    cached_tok: int
    cost_usd: float


@dataclass(frozen=True, slots=True)
class LedgerRow:
    phase: str
    stage: str
    model: str
    prompt_tok: int
    candidates_tok: int
    thoughts_tok: int
    cached_tok: int
    cost_usd: float
    raised: int


def _count(value: int | None) -> int:
    return value or 0


def usage_to_cost(usage: object, model: str) -> CostBreakdown:
    """cost = (prompt-cached)*in + cached*cache + (candidates+thoughts)*out,
    per 1M tokens. `prompt_token_count` includes the cached slice, so cached is
    subtracted from billable input to avoid double-charging (Clarify #3)."""
    prompt = _count(getattr(usage, "prompt_token_count", None))
    candidates = _count(getattr(usage, "candidates_token_count", None))
    thoughts = _count(getattr(usage, "thoughts_token_count", None))
    cached = _count(getattr(usage, "cached_content_token_count", None))
    rate_in, rate_out, rate_cache = PRICING[model]
    billable_input = max(prompt - cached, 0)
    cost = (
        billable_input * rate_in
        + cached * rate_cache
        + (candidates + thoughts) * rate_out
    ) / 1_000_000
    return CostBreakdown(
        prompt_tok=prompt,
        candidates_tok=candidates,
        thoughts_tok=thoughts,
        cached_tok=cached,
        cost_usd=cost,
    )


def append_ledger_row(path: Path, row: LedgerRow) -> None:
    """Append one row; write the header iff the file does not exist yet."""
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if write_header:
            writer.writerow(_HEADER)
        writer.writerow((now_tashkent().isoformat(), *astuple(row)))
```

Note: `libs/core/timezone.py::now_tashkent` is the mandated clock (timezone.md
§1) — never `datetime.now()`.

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_cost.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/llm/gemini/cost.py tests/libs/llm/gemini/test_cost.py
git commit -m "feat(gemini): usage->USD cost + append-only ledger writer"
```

**Definition of Done:** no-cache cost matches the design formula (2.75 for the
worked example); cached tokens are subtracted from billable input then billed at
cache rate; `None` counts → 0; ledger writes the header exactly once then appends;
`timestamp` from `now_tashkent()`.

**Risk/rollback:** pure new file.

---

### Task 6: Reviewer brain — `ai/surfaces/gemini-reviewer/CLAUDE.md`

**Files:**
- Create: `ai/surfaces/gemini-reviewer/CLAUDE.md` (design §4.2 verbatim)
- Test: `tests/libs/llm/gemini/test_brain.py`

**Interfaces:**
- Consumes: `_read_brain` (existing), `Settings.gemini_reviewer_project_path`
  (Task 2).
- Produces: the loadable brain string (the reviewer's `system_instruction`).

Author via `dev-ai-brain` discipline (English, high-signal, no CAPS bloat). The
content is LOCKED by design §4.2 — copy it verbatim into `CLAUDE.md`. (dev-ai-brain
note: the design provides the full brain; do not re-improvise it.)

- [ ] **Step 1: Write the failing test** — `test_brain.py`

```python
from __future__ import annotations

from libs.core.config import Settings
from libs.llm.engine.claude_process_manager import _read_brain


def _brain() -> str:
    s = Settings(
        bot_token="x",
        database_url="postgresql://localhost/test",
        debug=True,
        _env_file=None,
    )
    return _read_brain(s.gemini_reviewer_project_path, common=())


def test_brain_loads_nonempty() -> None:
    assert _brain().strip()


def test_brain_carries_review_discipline_anchors() -> None:
    brain = _brain()
    # Anchors from design §4.2 — the discipline that makes findings verifiable.
    assert "Independent Cross-Vendor Reviewer" in brain
    assert "Quote verbatim for every finding" in brain
    assert 'confidence="high"' in brain
    assert "Challenge SELF_REVIEW" in brain
    assert "Fill the response schema exactly" in brain
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/libs/llm/gemini/test_brain.py -q`
Expected: FAIL — `FileNotFoundError` (no `CLAUDE.md`) or `ValueError`.

- [ ] **Step 3: Create `ai/surfaces/gemini-reviewer/CLAUDE.md`** with the design
  §4.2 block VERBATIM:

```
# Independent Cross-Vendor Reviewer — system instruction

ROLE
Review an artifact authored by a DIFFERENT-vendor model. Skeptical while SEARCHING,
conservative while ASSERTING. Ignore the author's self-claims; judge only the actual
provided text. Advisory — a human makes the final call.

INPUTS (provided in full)
- ARTIFACT: the design/plan document.
- DIFF: what changed this phase.
- RULES: project conventions/constraints — the ONLY standard you may cite.
- SELF_REVIEW: the author's own review — you must also challenge it.

WHAT TO CHECK (raise findings only within these)
- Sufficiency — anything required by RULES or the stated goal that is missing.
- Consistency — internal contradictions; conflicts with RULES or other sections.
- Traceability — each requirement maps to a step, and each step back to a requirement.
- Ambiguity — wording two engineers could implement differently.
- Compliance — a concrete violation of a NAMED rule (quote it).
- Coverage — functional + non-functional cases (errors, scale, edges) addressed.
- Reflection — prior comments / SELF_REVIEW gaps actually resolved.

FLAG-ONLY (do NOT assert; confidence="unknown", say why a human must judge)
- Feasibility · Cross-sectional architecture trade-offs.

DISCIPLINE
- Quote verbatim for every finding; no quote -> do not raise it.
- NEVER invent a requirement absent from RULES — not in RULES => not a violation.
- confidence="high" ONLY when the quote alone proves it.
- One issue = one finding (no splitting, no duplicates).
- No rubber-stamp: report per-perspective, including "clean".
- Order by severity; do not pad with nitpicks.
- Challenge SELF_REVIEW explicitly: what it missed, or a self-claim that is wrong.
- Severity: critical = breaks a hard RULE / data loss · warning = real risk or gap ·
  suggestion = optional improvement.

Fill the response schema exactly; no text outside it.
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_brain.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add ai/surfaces/gemini-reviewer/CLAUDE.md \
  tests/libs/llm/gemini/test_brain.py
git commit -m "feat(gemini): reviewer brain (system instruction, design §4.2)"
```

**Definition of Done:** `_read_brain(settings.gemini_reviewer_project_path,
common=())` returns the non-empty §4.2 text with all five discipline anchors;
no `.claude/rules/*` files created (Clarify #1).

**Risk/rollback:** pure new file.

---

### Task 7: `review.py` — the single Gemini call (retry + routing + ledger)

**Files:**
- Create: `libs/llm/gemini/review.py`
- Test: `tests/libs/llm/gemini/test_review.py`

**Interfaces:**
- Consumes: `ReviewInput/ReviewResult/GeminiSchemaError/GeminiReviewError`
  (Task 1), `GeminiConfig` (Task 3), the genai client (Task 4),
  `usage_to_cost/append_ledger_row/LedgerRow` (Task 5),
  `classify_error/log_claude_error` (existing), `REVIEW_SEMAPHORE` (Task 4).
- Produces:
  `async def gemini_review(inp, *, client, config, model, ledger_path, phase,
  stage, brain=None, cached_content=None) -> ReviewResult`;
  `build_contents(inp: ReviewInput) -> str` (the labelled prompt body);
  `build_generate_config(config, *, response_schema, brain, cached_content)`
  (the `types.GenerateContentConfig` factory — raises `ValueError` if both
  `brain` and `cached_content` are set, and if neither is).

- [ ] **Step 1: Write the failing test** — `test_review.py`

```python
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

from libs.llm.gemini import review as review_mod
from libs.llm.gemini.config import GeminiConfig
from libs.llm.gemini.review import (
    build_contents,
    build_generate_config,
    gemini_review,
)
from libs.llm.gemini.schema import (
    GeminiReviewError,
    ReviewInput,
    ReviewResult,
)

_MODEL = "gemini-3.1-pro-preview"
_INP = ReviewInput(document="D", diff="F", rules="R", self_review="S")


def _result() -> ReviewResult:
    return ReviewResult(
        findings=[],
        strengths=["clear"],
        disagreements_with_author=[],
        verdict="approved",
    )


def _resp(parsed: object, cached: int = 0) -> SimpleNamespace:
    return SimpleNamespace(
        parsed=parsed,
        usage_metadata=SimpleNamespace(
            prompt_token_count=100,
            candidates_token_count=20,
            thoughts_token_count=10,
            cached_content_token_count=cached,
        ),
    )


def _client(side_effect: object) -> MagicMock:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(side_effect=side_effect)
    return client


def test_build_contents_labels_all_four_inputs() -> None:
    body = build_contents(_INP)
    for label in ("ARTIFACT", "DIFF", "RULES", "SELF_REVIEW"):
        assert label in body
    assert "D" in body and "F" in body and "R" in body and "S" in body


def test_generate_config_rejects_both_brain_and_cache() -> None:
    with pytest.raises(ValueError, match="both"):
        build_generate_config(
            GeminiConfig(),
            response_schema=ReviewResult,
            brain="b",
            cached_content="c",
        )


def test_generate_config_rejects_neither() -> None:
    with pytest.raises(ValueError, match="neither|either"):
        build_generate_config(
            GeminiConfig(), response_schema=ReviewResult,
            brain=None, cached_content=None,
        )


async def test_happy_path_returns_result_and_writes_ledger(
    tmp_path: Path,
) -> None:
    ledger = tmp_path / "costs.csv"
    client = _client([_resp(_result())])
    out = await gemini_review(
        _INP, client=client, config=GeminiConfig(), model=_MODEL,
        ledger_path=ledger, phase="ph", stage="§6", brain="BRAIN",
    )
    assert out.verdict == "approved"
    assert ledger.exists()
    assert "gemini-3.1-pro-preview" in ledger.read_text()
    assert client.aio.models.generate_content.await_count == 1


async def test_happy_path_emits_started_and_completed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import MagicMock

    log = MagicMock()
    monkeypatch.setattr(review_mod, "logger", log)
    client = _client([_resp(_result())])
    await gemini_review(
        _INP, client=client, config=GeminiConfig(), model=_MODEL,
        ledger_path=tmp_path / "c.csv", phase="ph", stage="§6", brain="BRAIN",
    )
    events = [c.args[0] for c in log.info.call_args_list]
    assert "gemini_review_started" in events
    assert "gemini_review_completed" in events


async def test_none_parsed_retries_then_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    # stamina is disabled in tests (autouse) → one attempt, then the schema
    # error surfaces as GeminiReviewError; no ledger row (no billable result).
    logged: list[str] = []
    monkeypatch.setattr(
        review_mod, "log_claude_error",
        lambda classified, event, **kw: logged.append(event),
    )
    client = _client([_resp(None)])
    with pytest.raises(GeminiReviewError):
        await gemini_review(
            _INP, client=client, config=GeminiConfig(), model=_MODEL,
            ledger_path=tmp_path / "c.csv", phase="ph", stage="§6",
            brain="BRAIN",
        )
    assert "gemini_review_failed" in logged
    assert not (tmp_path / "c.csv").exists()


async def test_api_error_is_classified_logged_and_reraised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    from google.genai import errors

    logged: list[str] = []
    monkeypatch.setattr(
        review_mod, "log_claude_error",
        lambda classified, event, **kw: logged.append(event),
    )
    # Verified SDK signature: APIError(code, response_json, response=None);
    # _get_status/_get_code read response_json["error"]. ClientError ⊂ APIError.
    boom = errors.ClientError(
        429,
        {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED",
                   "message": "rate limit"}},
    )
    client = _client(boom)
    with pytest.raises(GeminiReviewError):
        await gemini_review(
            _INP, client=client, config=GeminiConfig(), model=_MODEL,
            ledger_path=tmp_path / "c.csv", phase="ph", stage="§6",
            brain="BRAIN",
        )
    assert logged == ["gemini_review_failed"]
```

The SDK does NOT re-raise 4xx as retryable — its native retry covers 408/429/5xx
at the HTTP layer, but once its own attempts exhaust it raises `APIError`, which
this except catches, classifies by `.code`/`.status`, logs once, and re-raises as
`GeminiReviewError`.

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/libs/llm/gemini/test_review.py -q`
Expected: FAIL — module missing.

- [ ] **Step 3: Write `review.py`**

```python
"""The single Gemini reviewer call (design §4.6 step 2 — the ONLY code seam of
the orchestration loop). Everything around it (package/verify/synthesize/
owner-decide) is Claude-Code skill prose, not code."""

from __future__ import annotations

import uuid
from collections import Counter
from pathlib import Path

import stamina
import structlog
from google.genai import errors, types
from pydantic import ValidationError

from libs.llm.gemini.client import REVIEW_SEMAPHORE
from libs.llm.gemini.config import GeminiConfig
from libs.llm.gemini.cost import LedgerRow, append_ledger_row, usage_to_cost
from libs.llm.gemini.schema import (
    GeminiReviewError,
    GeminiSchemaError,
    ReviewInput,
    ReviewResult,
)
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error

logger = structlog.get_logger(__name__)

# Execute divergence (2026-07-01): `classify_error` is NOT module-level — it is a
# @staticmethod of ClaudeBannerTemplates (claude_banners.py:97). Every consumer
# calls `log_claude_error(ClaudeBannerTemplates.classify_error(text), ...)` (e.g.
# document_reader.py:107). `log_claude_error` IS module-level (line 49, patchable).

# Every HARM category OFF for internal medical text (design §4.1). BLOCK_NONE is
# the OFF threshold; the category list is the Vertex harm-category set.
_OFF_CATEGORIES: tuple[str, ...] = (
    "HARM_CATEGORY_HATE_SPEECH",
    "HARM_CATEGORY_DANGEROUS_CONTENT",
    "HARM_CATEGORY_HARASSMENT",
    "HARM_CATEGORY_SEXUALLY_EXPLICIT",
)

# thinking_level is a ThinkingLevel ENUM, not a str — map the config's string
# (kept str so config.py stays SDK-free, Clarify #4) to the enum here.
_THINKING: dict[str, types.ThinkingLevel] = {
    "high": types.ThinkingLevel.HIGH,
    "low": types.ThinkingLevel.LOW,
}


def _error_signal(exc: Exception) -> str:
    """A classification string for classify_error. For an SDK APIError use its
    numeric code + status (precise: 429/503/401 route correctly); otherwise the
    message text."""
    code = getattr(exc, "code", None)
    status = getattr(exc, "status", None)
    return f"{code} {status} {exc}" if code is not None else str(exc)


def build_contents(inp: ReviewInput) -> str:
    """The labelled prompt body — long inputs first (prompt-engineering
    baseline). The reviewer persona/rubric lives in the brain, not here."""
    return (
        f"ARTIFACT:\n{inp.document}\n\n"
        f"DIFF:\n{inp.diff}\n\n"
        f"RULES:\n{inp.rules}\n\n"
        f"SELF_REVIEW:\n{inp.self_review}\n"
    )


def build_generate_config(
    config: GeminiConfig,
    *,
    response_schema: type[ReviewResult],
    brain: str | None,
    cached_content: str | None,
) -> types.GenerateContentConfig:
    """Translate GeminiConfig primitives to the SDK config. Exactly one of
    `brain` (inline system_instruction) / `cached_content` must be set —
    passing both is a Vertex API error (design §4.3); passing neither leaves the
    reviewer with no persona."""
    if brain is not None and cached_content is not None:
        raise ValueError(
            "pass brain OR cached_content, never both (Vertex API error)"
        )
    if brain is None and cached_content is None:
        raise ValueError("either brain or cached_content is required")
    safety = (
        [
            types.SafetySetting(category=c, threshold="BLOCK_NONE")
            for c in _OFF_CATEGORIES
        ]
        if config.safety_off
        else None
    )
    return types.GenerateContentConfig(
        system_instruction=brain,
        cached_content=cached_content,
        response_mime_type="application/json",
        response_schema=response_schema,
        temperature=config.temperature,
        seed=config.seed,
        candidate_count=config.candidate_count,
        max_output_tokens=config.max_output_tokens,
        thinking_config=types.ThinkingConfig(
            thinking_level=_THINKING[config.thinking_level]
        ),
        safety_settings=safety,
    )
    # response_schema=<PydanticModel> is the documented path and the SDK
    # converts the nested ReviewResult (list[Finding] + Literal enums) to a
    # Gemini schema. IF a real Vertex call 400s with INVALID_ARGUMENT on the
    # schema (nested-model/$defs limitation), switch to the newer explicit path:
    # drop response_schema and pass
    #   response_json_schema=ReviewResult.model_json_schema()
    # (context7-confirmed alternative). A 400 degrades safely → GeminiReviewError
    # → skip-with-banner (never silent). Verify with the Task-13 smoke call.


async def gemini_review(
    inp: ReviewInput,
    *,
    client: object,
    config: GeminiConfig,
    model: str,
    ledger_path: Path,
    phase: str,
    stage: str,
    brain: str | None = None,
    cached_content: str | None = None,
) -> ReviewResult:
    """Run ONE Level-2-lite review. Validate-and-retry on a bad parse /
    transient 5xx; on exhaustion or a 4xx, classify + log once, raise
    GeminiReviewError (the caller surfaces 'review skipped')."""
    flow_run_id = uuid.uuid4().hex
    structlog.contextvars.bind_contextvars(flow_run_id=flow_run_id)
    gen_config = build_generate_config(
        config,
        response_schema=ReviewResult,
        brain=brain,
        cached_content=cached_content,
    )
    contents = build_contents(inp)
    logger.info(
        "gemini_review_started",
        phase=phase,
        stage=stage,
        model=model,
        thinking_level=config.thinking_level,
        temperature=config.temperature,
        max_output_tokens=config.max_output_tokens,
        cached=cached_content is not None,
        doc_len=len(inp.document),
        diff_len=len(inp.diff),
        rules_len=len(inp.rules),
        self_review_len=len(inp.self_review),
    )
    logger.debug("gemini_review_payload", contents=contents)

    # Transient HTTP (408/429/5xx) is retried NATIVELY by the SDK (client
    # http_options, Task 4). Here we retry ONLY a bad parse: a 200 whose JSON
    # didn't validate — re-calling may yield valid JSON (non-deterministic).
    @stamina.retry(on=(GeminiSchemaError, ValidationError), attempts=2)
    async def _call() -> tuple[ReviewResult, object]:
        async with REVIEW_SEMAPHORE:
            resp = await client.aio.models.generate_content(  # type: ignore[attr-defined]
                model=model, contents=contents, config=gen_config
            )
        logger.debug("gemini_review_raw", raw=getattr(resp, "text", None))
        parsed = resp.parsed
        if parsed is None:
            logger.warning("gemini_review_retry", reason="unparseable_response")
            raise GeminiSchemaError("Gemini returned no parseable ReviewResult")
        return parsed, resp.usage_metadata

    try:
        result, usage = await _call()
    except (GeminiSchemaError, ValidationError, errors.APIError) as exc:
        # Detailed + actionable: category + raw message + HTTP code/status so the
        # owner can diagnose from the Claude-Code session log (see the channel
        # note below). flow_run_id is already bound → all events correlate.
        log_claude_error(
            ClaudeBannerTemplates.classify_error(_error_signal(exc)),
            "gemini_review_failed",
            phase=phase,
            stage=stage,
            model=model,
            error=str(exc),
            code=getattr(exc, "code", None),
            status=getattr(exc, "status", None),
            kind=type(exc).__name__,
        )
        raise GeminiReviewError(str(exc)) from exc

    breakdown = usage_to_cost(usage, model)
    append_ledger_row(
        ledger_path,
        LedgerRow(
            phase=phase,
            stage=stage,
            model=model,
            prompt_tok=breakdown.prompt_tok,
            candidates_tok=breakdown.candidates_tok,
            thoughts_tok=breakdown.thoughts_tok,
            cached_tok=breakdown.cached_tok,
            cost_usd=breakdown.cost_usd,
            raised=len(result.findings),
        ),
    )
    sev = Counter(f.severity for f in result.findings)
    logger.info(
        "gemini_review_completed",
        phase=phase,
        stage=stage,
        raised=len(result.findings),
        verdict=result.verdict,
        critical=sev["critical"],
        warning=sev["warning"],
        suggestion=sev["suggestion"],
        prompt_tok=breakdown.prompt_tok,
        candidates_tok=breakdown.candidates_tok,
        thoughts_tok=breakdown.thoughts_tok,
        cached_tok=breakdown.cached_tok,
        cost_usd=breakdown.cost_usd,
        ledger_path=str(ledger_path),
    )
    return result
```

- [ ] **Step 4: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_review.py -q`
Expected: PASS (all cases). Error class names are context7-verified
(`errors.APIError/ClientError/ServerError`); Task-4 step 1 double-checks the
installed wheel.

- [ ] **Step 5: Commit**

```bash
git add libs/llm/gemini/review.py tests/libs/llm/gemini/test_review.py
git commit -m "feat(gemini): single review call — retry, error routing, ledger"
```

**Definition of Done:** happy path returns a `ReviewResult` + writes exactly one
ledger row + logs `*_started`/`*_completed`; a `None` parse raises
`GeminiReviewError` after logging `gemini_review_failed` and writes NO ledger row;
an `APIError` is classified+logged+re-raised as `GeminiReviewError`; both-set /
neither-set config raises `ValueError`.

**Risk/rollback:** pure new file; `git rm` to revert.

---

### Task 8: `mcp_server.py` + `.mcp.json`

**Files:**
- Create: `libs/llm/gemini/mcp_server.py`
- Create: `.mcp.json` (repo root)
- Test: `tests/libs/llm/gemini/test_mcp_server.py`

**Interfaces:**
- Consumes: everything from Tasks 1–7 + `build_gemini_client` + `_read_brain` +
  `get_settings` + `setup_telegram_error_handler` (`libs/telegram/
  telegram_error_handler.py`) + `aiogram.Bot`.
- Produces: `async def run_review(document, diff, rules, self_review, *,
  phase="", stage="") -> ReviewResult` (the directly-testable core the FastMCP
  tool wraps); `_attach_error_topic() -> None` (routes ERROR+ to the Telegram
  topic; no-op on 0 ids); a module-level `mcp = FastMCP("gemini-reviewer")` with
  the `gemini_review` tool registered.

- [ ] **Step 1: Write the failing test** — `test_mcp_server.py`

```python
from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from libs.llm.gemini import mcp_server
from libs.llm.gemini.schema import GeminiReviewError, ReviewInput, ReviewResult


def _result() -> ReviewResult:
    return ReviewResult(
        findings=[], strengths=[], disagreements_with_author=[],
        verdict="approved",
    )


async def test_run_review_builds_input_and_delegates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}

    async def _fake_review(inp: ReviewInput, **kw: object) -> ReviewResult:
        seen["inp"] = inp
        seen["kw"] = kw
        return _result()

    monkeypatch.setattr(mcp_server, "_client_singleton", lambda: object())
    monkeypatch.setattr(mcp_server, "_brain_singleton", lambda: "BRAIN")
    monkeypatch.setattr(mcp_server, "_run_gemini_review", _fake_review)

    out = await mcp_server.run_review(
        document="D", diff="F", rules="R", self_review="S", phase="ph",
        stage="§6",
    )
    assert out.verdict == "approved"
    assert seen["inp"] == ReviewInput(
        document="D", diff="F", rules="R", self_review="S"
    )
    assert seen["kw"]["brain"] == "BRAIN"


async def test_run_review_propagates_review_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _boom(inp: ReviewInput, **kw: object) -> ReviewResult:
        raise GeminiReviewError("gemini down")

    monkeypatch.setattr(mcp_server, "_client_singleton", lambda: object())
    monkeypatch.setattr(mcp_server, "_brain_singleton", lambda: "BRAIN")
    monkeypatch.setattr(mcp_server, "_run_gemini_review", _boom)
    with pytest.raises(GeminiReviewError):
        await mcp_server.run_review(
            document="D", diff="F", rules="R", self_review="S",
        )


def test_mcp_json_registers_stdio_server() -> None:
    cfg = json.loads(Path(".mcp.json").read_text())
    server = cfg["mcpServers"]["gemini-reviewer"]
    assert server["type"] == "stdio"
    assert server["command"] == "uv"
    assert server["args"] == [
        "run", "python", "-m", "libs.llm.gemini.mcp_server",
    ]


def test_tool_is_registered_on_the_server() -> None:
    # FastMCP exposes registered tools; the review tool must be present so
    # Claude-Code can call it.
    names = {t.name for t in mcp_server.mcp._tool_manager.list_tools()}  # noqa: SLF001
    assert "gemini_review" in names


def test_attach_error_topic_noop_when_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called: list[object] = []
    monkeypatch.setattr(
        mcp_server, "setup_telegram_error_handler",
        lambda *a, **k: called.append(a),
    )
    monkeypatch.setattr(
        mcp_server, "get_settings",
        lambda: SimpleNamespace(
            error_topic_group_id=0, error_topic_id=0, bot_token="x"
        ),
    )
    mcp_server._attach_error_topic()  # noqa: SLF001
    assert called == []  # 0 ids → no handler attached


def test_attach_error_topic_attaches_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: dict[str, object] = {}
    monkeypatch.setattr(mcp_server, "Bot", lambda token: f"bot:{token}")
    monkeypatch.setattr(
        mcp_server, "setup_telegram_error_handler",
        lambda bot, gid, tid: seen.update(bot=bot, gid=gid, tid=tid),
    )
    monkeypatch.setattr(
        mcp_server, "get_settings",
        lambda: SimpleNamespace(
            error_topic_group_id=111, error_topic_id=222, bot_token="TKN"
        ),
    )
    mcp_server._attach_error_topic()  # noqa: SLF001
    assert seen == {"bot": "bot:TKN", "gid": 111, "tid": 222}
```

(add `from types import SimpleNamespace` to this test file's imports.)

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/libs/llm/gemini/test_mcp_server.py -q`
Expected: FAIL — module / `.mcp.json` missing.

- [ ] **Step 3: Write `mcp_server.py`**

```python
"""Stdio MCP server exposing ONE tool, `gemini_review`, to Claude-Code during
the dev cycle (design §4.5). SEPARATE from the bot's in-process SDK MCP server
(`libs/llm/mcp/`) — different transport (stdio) and consumer (Claude-Code).
Run: `uv run python -m libs.llm.gemini.mcp_server`."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import structlog
from aiogram import Bot
from mcp.server.fastmcp import FastMCP

from libs.core.config import get_settings
from libs.llm.engine.claude_process_manager import _read_brain
from libs.llm.gemini.client import build_gemini_client
from libs.llm.gemini.config import GeminiConfig
# Import UNDER an alias — the MCP tool below is named `gemini_review` (the tool
# name Claude-Code calls), so importing the delegate under the same name would
# shadow it and make run_review call the tool wrapper (infinite recursion).
from libs.llm.gemini.review import gemini_review as _run_gemini_review
from libs.llm.gemini.schema import ReviewInput, ReviewResult
from libs.telegram.telegram_error_handler import setup_telegram_error_handler

logger = structlog.get_logger(__name__)

mcp = FastMCP("gemini-reviewer")


def _attach_error_topic() -> None:
    """Route this subprocess's ERROR+ logs to the SAME Telegram error topic the
    bot uses, so a failed review is visible for fast triage (owner: MANDATORY).
    Reuses setup_telegram_error_handler (hooks the root logger); it no-ops when
    the topic ids are 0 (test/unconfigured). Best-effort — a dev tool."""
    settings = get_settings()
    if not settings.error_topic_group_id or not settings.error_topic_id:
        return
    bot = Bot(token=settings.bot_token)
    setup_telegram_error_handler(
        bot, settings.error_topic_group_id, settings.error_topic_id
    )


@lru_cache(maxsize=1)
def _client_singleton() -> object:
    return build_gemini_client(get_settings())


@lru_cache(maxsize=1)
def _brain_singleton() -> str:
    return _read_brain(get_settings().gemini_reviewer_project_path, common=())


async def run_review(
    document: str,
    diff: str,
    rules: str,
    self_review: str,
    *,
    phase: str = "",
    stage: str = "",
) -> ReviewResult:
    """The testable core: assemble ReviewInput + inject deps + delegate."""
    settings = get_settings()
    logger.info(
        "gemini_tool_called",
        phase=phase,
        stage=stage,
        doc_len=len(document),
        diff_len=len(diff),
        rules_len=len(rules),
        self_review_len=len(self_review),
    )
    return await _run_gemini_review(
        ReviewInput(
            document=document, diff=diff, rules=rules, self_review=self_review
        ),
        client=_client_singleton(),
        config=GeminiConfig(),
        model=settings.gemini_model,
        ledger_path=Path(settings.gemini_ledger_path),
        phase=phase,
        stage=stage,
        brain=_brain_singleton(),
    )


@mcp.tool()
async def gemini_review(
    document: str,
    diff: str,
    rules: str,
    self_review: str,
    phase: str = "",
    stage: str = "",
) -> ReviewResult:
    """Cross-vendor independent review of a design/plan doc. Returns typed
    findings; the caller verifies each by evidence and never auto-applies."""
    return await run_review(
        document, diff, rules, self_review, phase=phase, stage=stage
    )


if __name__ == "__main__":
    _attach_error_topic()  # ERROR+ → Telegram error topic (owner: MANDATORY)
    mcp.run()
```

The alias is MANDATORY (not optional): the `@mcp.tool()` function must be named
`gemini_review` (that is the tool name), and it is the LAST binding of that name
in the module — so `run_review` must call the delegate via a distinct name
(`_run_gemini_review`) or it recurses into the tool wrapper.

- [ ] **Step 4: Create `.mcp.json`** at the repo root:

```json
{
  "mcpServers": {
    "gemini-reviewer": {
      "type": "stdio",
      "command": "uv",
      "args": ["run", "python", "-m", "libs.llm.gemini.mcp_server"]
    }
  }
}
```

`"type": "stdio"` is the explicit transport (verified via `claude-code-guide`
against `code.claude.com/docs/en/mcp.md`). No `cwd` field exists; `env` +
`${VAR}` expansion are supported but not needed here (creds come from the
process env). Claude Code auto-discovers this repo-root file at session start
and shows it `⏸ Pending approval` in `claude mcp list` until the owner approves
it once. `CLAUDE_PROJECT_DIR` is auto-set in the spawned server's env.

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_mcp_server.py -q`
Expected: PASS. `mcp._tool_manager.list_tools()` is VERIFIED against the INSTALLED
`mcp` 1.27.2 (introspected this session): it returns Tool objects with `.name`,
and a Pydantic-typed tool return makes FastMCP emit an `output_schema` (typed
`structuredContent`) — so annotating the tool `-> ReviewResult` is correct.
`mcp.run()` defaults to `transport="stdio"` (verified) — no arg needed.

- [ ] **Step 6: Commit**

```bash
git add libs/llm/gemini/mcp_server.py .mcp.json \
  tests/libs/llm/gemini/test_mcp_server.py
git commit -m "feat(gemini): stdio MCP server + .mcp.json (gemini_review tool)"
```

**Definition of Done:** `run_review` builds the right `ReviewInput`, injects the
brain + client + model + ledger path, logs `gemini_tool_called`, and returns the
delegate's `ReviewResult`; a `GeminiReviewError` propagates (so Claude-Code notes
"skipped"); `.mcp.json` registers the stdio server (`type:stdio` + exact
command/args); the `gemini_review` tool is registered on `mcp`;
`_attach_error_topic` attaches the handler when topic ids are set and no-ops on 0
(so `gemini_review_failed` reaches the Telegram error topic in prod/LAB — owner
MANDATORY).

**Risk/rollback:** new files; `git rm` to revert. `_attach_error_topic` is
best-effort (a Telegram-send failure must never crash the reviewer — the
underlying `TelegramErrorHandler` already fire-and-forgets).

---

### Task 9: Context-cache optimization — **SKIPPED at Execute (viability check failed)**

> **Execute decision (2026-07-01): SKIP — brain is under the cache floor.**
> Measured brain size: `ai/surfaces/gemini-reviewer/CLAUDE.md` = 1881 chars / 296
> words ≈ **470 tokens**. Every current Gemini explicit-cache minimum is ≥1,024
> tokens (2.5 Flash = 1,024; 2.5 Pro = 2,048; 1.5 = 32,768) — no tier has ever had
> a sub-1,024 floor, so a ~470-token brain is far under it and `caches.create` would
> 400 «content too small» on `gemini-3.1-pro-preview`. Caching also cannot be
> exercised without real Vertex creds (owner-manual Task 13). Per the VIABILITY
> CHECK below, the task is SKIPPED: the inline `system_instruction` path (Task 7/8)
> is the permanent baseline and always works; re-sending ~470 brain tokens per call
> costs ~$0.0006 at $1.25/1M input — negligible. The exact 3.1 floor is
> owner-verifiable post-GCP; if a future brain grows past the floor, build this task
> then. `ensure_brain_cache` / cached-path wiring were NOT implemented.

_The original task spec is retained below for the record / a future revisit._

### Task 9 (original spec): Context-cache optimization (separate — AFTER the inline path works)

**Files:**
- Modify: `libs/llm/gemini/client.py` (add `ensure_brain_cache`)
- Modify: `libs/llm/gemini/mcp_server.py` (use the cache name; drop inline brain)
- Test: `tests/libs/llm/gemini/test_cache.py` (+ a case in `test_review.py`)

**Interfaces:**
- Produces: `async def ensure_brain_cache(client, *, model, brain, ttl="3600s")
  -> str` returning the cache resource name.

Rationale (hand-off gotcha): caching MOVES the brain into the cache and DROPS the
inline `system_instruction`; passing both is an API error. This is a cost
optimization, not on the critical path — land it only after Tasks 1–8 are green.

**VIABILITY CHECK FIRST (GROUND-TRUTH re-sweep finding).** Gemini context caching
has a MODEL-SPECIFIC MINIMUM token count (context7: cache examples cache large
PDFs; the API rejects caches below the floor). The reviewer brain (§4.2) is tiny
(~1 KB, likely < the minimum) → `caches.create` may 400 «content too small».
BEFORE building this task, verify the current minimum for `gemini-3.1-pro-preview`
and measure the brain's token count. **If the brain is under the floor, SKIP this
task entirely** — the inline path (Task 7) is the permanent baseline and always
works; caching a sub-floor brain saves nothing. Only build Task 9 if the brain
clears the minimum. Log the decision either way (no silent skip).

- [ ] **Step 1: Write the failing test** — `test_cache.py`

```python
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from libs.llm.gemini.client import ensure_brain_cache


async def test_ensure_brain_cache_creates_and_returns_name() -> None:
    client = MagicMock()
    client.aio.caches.create = AsyncMock(
        return_value=SimpleNamespace(name="cachedContents/abc")
    )
    name = await ensure_brain_cache(
        client, model="gemini-3.1-pro-preview", brain="BRAIN"
    )
    assert name == "cachedContents/abc"
    _, kwargs = client.aio.caches.create.call_args
    assert kwargs["model"] == "gemini-3.1-pro-preview"
```

Plus, in `test_review.py`, add:

```python
async def test_cached_path_omits_inline_system_instruction() -> None:
    from libs.llm.gemini.review import build_generate_config
    from libs.llm.gemini.schema import ReviewResult

    cfg = build_generate_config(
        GeminiConfig(), response_schema=ReviewResult,
        brain=None, cached_content="cachedContents/abc",
    )
    assert cfg.cached_content == "cachedContents/abc"
    assert cfg.system_instruction is None
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/libs/llm/gemini/test_cache.py -q`
Expected: FAIL — `ensure_brain_cache` missing.

- [ ] **Step 3: Add `ensure_brain_cache` to `client.py`**

```python
async def ensure_brain_cache(
    client: genai.Client,
    *,
    model: str,
    brain: str,
    ttl: str = "3600s",
) -> str:
    """Create a context cache holding the constant reviewer brain as the
    cache's system_instruction, and return its resource name. The caller then
    passes cached_content=<name> and NO inline system_instruction."""
    from google.genai import types

    cache = await client.aio.caches.create(
        model=model,
        config=types.CreateCachedContentConfig(
            system_instruction=brain,
            display_name="gemini-reviewer-brain",
            ttl=ttl,
        ),
    )
    return cache.name
```

- [ ] **Step 4: Wire the cache into `mcp_server.py`** — replace the
  `_brain_singleton()` usage in `run_review` so the FIRST call creates the cache
  and later calls reuse the name; pass `cached_content=<name>, brain=None`:

```python
@lru_cache(maxsize=1)
def _cache_name_holder() -> dict[str, str]:
    return {}


async def _ensure_cache() -> str:
    holder = _cache_name_holder()
    if "name" not in holder:
        holder["name"] = await ensure_brain_cache(
            _client_singleton(),
            model=get_settings().gemini_model,
            brain=_brain_singleton(),
        )
    return holder["name"]
```

Then in `run_review`, replace `brain=_brain_singleton()` with
`cached_content=await _ensure_cache(), brain=None`, and import
`ensure_brain_cache`. Update the two monkeypatched tests in `test_mcp_server.py`
to also patch `_ensure_cache` (return `"cachedContents/x"`), asserting the
delegate receives `cached_content` not `brain`.

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/ -q`
Expected: PASS (whole gemini suite).

- [ ] **Step 6: Commit**

```bash
git add libs/llm/gemini/client.py libs/llm/gemini/mcp_server.py \
  tests/libs/llm/gemini/test_cache.py tests/libs/llm/gemini/test_review.py \
  tests/libs/llm/gemini/test_mcp_server.py
git commit -m "feat(gemini): context-cache the reviewer brain (drop inline sys)"
```

**Definition of Done:** `ensure_brain_cache` creates the cache and returns its
name; the cached path sets `cached_content` and leaves `system_instruction` None;
the whole gemini suite is green; the first review creates the cache, later reviews
reuse the name.

**Risk/rollback:** revert this commit — the inline path (Task 7/8) still works
standalone.

---

### Task 10: Skill wiring — `dev-design §10` + `dev-plan §6` (owner-signed)

**Files:**
- Modify: `.claude/skills/dev-design/SKILL.md` (append to §10, before §11)
- Modify: `.claude/skills/dev-plan/SKILL.md` (append to the end of §6, before §7)
- Test: `tests/libs/llm/gemini/test_skill_wiring.py` (drift-lock grep)

Owner sign-off GRANTED 2026-06-30 (design §7) to edit these two owner-governed
skills at Execute; the verbatim block is locked in design §4.6d. This is the ONLY
task that touches `.claude/**`, and ONLY because of that explicit sign-off.

- [ ] **Step 1: Write the failing drift-lock test** — `test_skill_wiring.py`

```python
from __future__ import annotations

from pathlib import Path

import pytest

_SENTINEL = "Independent Gemini review (advisory, optional)"
_SKILLS = [
    Path(".claude/skills/dev-design/SKILL.md"),
    Path(".claude/skills/dev-plan/SKILL.md"),
]


@pytest.mark.parametrize("path", _SKILLS, ids=lambda p: p.parent.name)
def test_skill_carries_gemini_wiring(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert _SENTINEL in text
    assert "gemini_review" in text
    assert "docs/development/gemini-costs.csv" in text
```

- [ ] **Step 2: Run — expect FAIL**

Run: `pytest tests/libs/llm/gemini/test_skill_wiring.py -q`
Expected: FAIL — sentinel absent.

- [ ] **Step 3: Append to `dev-design/SKILL.md` §10** (immediately after the last
  line of §10 "Check the doc for: … Fix inline.", before `## 11. Finish`), the
  design §4.6d block VERBATIM:

```
Independent Gemini review (advisory, optional). After your own self-review, for a
NON-TRIVIAL phase (per §1 triage) you SHOULD run the cross-vendor reviewer:
  1. Call the `gemini_review` MCP tool with the FULL design doc, the diff since the
     phase-start commit, the relevant rules, and your own self-review.
  2. VERIFY every returned finding by re-reading the cited source: keep a finding only
     if its evidence_quote actually checks out (confirmed); drop the rest (refuted);
     mark genuinely-uncertain ones needs-owner. Trust evidence, never eloquence.
  3. Surface to the owner ONLY confirmed findings + genuine disagreements, with your
     recommendation. NEVER auto-apply.
  4. If the tool is unavailable / errors / the budget is exhausted: log once and note
     "Gemini review skipped — <reason>"; the phase continues. Review NEVER blocks.
Each call appends a row to docs/development/gemini-costs.csv.
```

- [ ] **Step 4: Append to `dev-plan/SKILL.md` §6** the SAME block with "design
  doc"→"plan doc" on line 1's "FULL design doc" (→ "FULL plan doc"), inserted
  after §6's last line ("… without the plan is incomplete …") and before
  `## 7. Test scope`.

- [ ] **Step 5: Run — expect PASS**

Run: `pytest tests/libs/llm/gemini/test_skill_wiring.py -q`
Expected: PASS (both skills).

- [ ] **Step 6: Commit**

```bash
git add .claude/skills/dev-design/SKILL.md .claude/skills/dev-plan/SKILL.md \
  tests/libs/llm/gemini/test_skill_wiring.py
git commit -m "feat(gemini): wire advisory reviewer into dev-design/dev-plan"
```

**Definition of Done:** both skills carry the sentinel + `gemini_review` +
the ledger path; the drift-lock passes; `dev-plan`'s copy says "plan doc".

**Risk/rollback:** revert the commit (skills are text; no runtime impact).

---

### Task 11: Quality-eval `-m gemini_eval` suite + `deepeval` + golden fixtures

**Files:**
- Modify: `pyproject.toml` (`deepeval` → `[dependency-groups].dev`)
- Create: `tests/libs/llm/gemini/fixtures/` (2 planted-defect docs + 1 clean
  control, each a tiny design + its rules + the expected gold defect)
- Create: `tests/libs/llm/gemini/test_reviewer_quality.py` (marked `gemini_eval`)

This suite CALLS REAL Gemini + a judge model → it is EXCLUDED from the default
run (Task-2 `addopts`). It is opt-in and NOT a CI gate. It runs only where Vertex
creds exist (owner-set on LAB after the §4.9 runbook).

- [ ] **Step 1: Add the dependency**

```bash
uv add --group dev deepeval
```

> **Execute divergence (2026-07-01): deepeval's pytest plugin pollutes os.environ.**
> `deepeval` registers a `pytest11` plugin (`deepeval.plugins.plugin`) that pytest
> auto-loads at startup; importing deepeval calls `load_dotenv()` (no path → walks up
> and loads the repo-root **prod `.env`**) into `os.environ`, leaking prod values
> (`TELEGRAM_WEBHOOK_IP`) into the whole session → breaks
> `test_infra_provider.py::test_settings_has_optional_telegram_webhook_ip_defaulting_empty`.
> FIX: add `-p no:deepeval` to `addopts` (Task 2). Our eval imports deepeval LAZILY and
> uses no deepeval pytest fixtures/markers, so the plugin is dead weight; disabling it
> stops the import-time pollution while the eval still collects + runs under
> `-m gemini_eval` (deepeval is imported inside the test fn, not via the plugin).

- [ ] **Step 2: Author 3 fixtures** under
  `tests/libs/llm/gemini/fixtures/` (design §4.7 — hand-built synthetic, NOT
  git-history reconstruction). Each is a JSON file
  `{"document": "...", "diff": "...", "rules": "...", "self_review": "...",
  "gold_defect": "<one-line description>", "clean": false}`:
  - `missing_error_handling.json` — a plan step that calls an external API with
    NO retry/except; `gold_defect` = "external call has no error handling".
  - `named_rule_violation.json` — a doc that stores a phone in an exception
    message; `rules` names error-handling.md §6 "No PII in exception messages";
    `gold_defect` = "PII in exception message violates the named rule".
  - `clean_control.json` — a small, correct, fully-covered doc; `clean` = true,
    `gold_defect` = "" (the reviewer must NOT flag a critical/warning).

- [ ] **Step 3: Write the eval** — `test_reviewer_quality.py`

```python
from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.gemini_eval

_FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.json"))


@pytest.mark.parametrize("path", _FIXTURES, ids=lambda p: p.stem)
async def test_reviewer_flags_planted_defect_not_clean(path: Path) -> None:
    from deepeval.metrics import GEval
    # Enum name drifted across deepeval versions: older = LLMTestCaseParams,
    # newer = SingleTurnParams. Pin to the INSTALLED version — check with
    # `uv run python -c "import deepeval.test_case as t; print(dir(t))"`.
    from deepeval.test_case import LLMTestCase, LLMTestCaseParams

    from libs.core.config import get_settings
    from libs.llm.engine.claude_process_manager import _read_brain
    from libs.llm.gemini.client import build_gemini_client
    from libs.llm.gemini.config import GeminiConfig
    from libs.llm.gemini.review import gemini_review
    from libs.llm.gemini.schema import ReviewInput

    case = json.loads(path.read_text())
    settings = get_settings()
    result = await gemini_review(
        ReviewInput(
            document=case["document"], diff=case["diff"],
            rules=case["rules"], self_review=case["self_review"],
        ),
        client=build_gemini_client(settings),
        config=GeminiConfig(),
        model=settings.gemini_model,
        ledger_path=Path(settings.gemini_ledger_path),
        phase="eval",
        stage="gemini_eval",
        brain=_read_brain(settings.gemini_reviewer_project_path, common=()),
    )
    serious = [f for f in result.findings if f.severity != "suggestion"]

    if case["clean"]:
        assert not serious, f"false positive on clean control: {serious}"
        return

    metric = GEval(
        name="DefectMatch",
        evaluation_steps=[
            "Read the GOLD defect and the reviewer FINDINGS.",
            "Score 1 if a finding names the same defect as GOLD; else 0.",
            "Ignore wording; judge whether the same real problem is caught.",
        ],
        evaluation_params=[
            LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT
        ],
        threshold=0.7,
    )
    metric.measure(
        LLMTestCase(
            input=case["gold_defect"],
            actual_output=json.dumps([f.model_dump() for f in serious]),
        )
    )
    assert metric.score is not None and metric.score >= 0.7
```

- [ ] **Step 4: Verify exclusion + collection** (do NOT run against real Gemini
  unless creds are set):

Run: `pytest tests/libs/llm/gemini/ -q`
Expected: PASS — the eval is DESELECTED (default `addopts` has
`not gemini_eval`); only the mocked unit tests run.
Run: `pytest tests/libs/llm/gemini/test_reviewer_quality.py --collect-only -q -m gemini_eval`
Expected: 3 tests collected (one per fixture) — proving the opt-in path works.

- [ ] **Step 5: Provide the G-Eval judge model** — DeepEval's DEFAULT judge is
  **OpenAI** (needs `OPENAI_API_KEY`), which we do NOT want as a new dependency.
  `GEval(model=...)` accepts either an OpenAI model string OR a custom
  `deepeval.models.DeepEvalBaseLLM` subclass. Because we have no OpenAI key,
  write a SMALL `GeminiFlashJudge(DeepEvalBaseLLM)` adapter (in the test module or
  a `tests/libs/llm/gemini/judge.py`) that wraps the SAME Vertex client on
  `gemini-3.5-flash`. VERIFIED interface (context7/deepeval docs):
  `from deepeval.models.base_model import DeepEvalBaseLLM`, implement ALL FOUR —
  `get_model_name() -> str`, `load_model()` (returns the model obj),
  `generate(prompt: str) -> str`, `async a_generate(prompt: str) -> str` — then
  pass `model=GeminiFlashJudge(...)` to `GEval`. This is REAL extra work (~30
  lines), not a config line — flagged honestly. The judge call bills the Flash
  tier. This
  whole task runs only post-GCP-runbook (needs Vertex creds), so it does not gate
  the mocked fast suite.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml uv.lock \
  tests/libs/llm/gemini/fixtures tests/libs/llm/gemini/test_reviewer_quality.py
git commit -m "feat(gemini): opt-in quality-eval suite (deepeval G-Eval, golden set)"
```

**Definition of Done:** the eval is collected only under `-m gemini_eval` (3
fixtures) and never in the default run; `deepeval` is in the dev group; fixtures
encode 2 planted defects + 1 clean control; the clean control asserts zero serious
findings. (Actually running the eval requires Vertex creds — deferred to
post-runbook on LAB.)

**Risk/rollback:** `uv remove --group dev deepeval` + `git rm` the eval files.

---

### Task 12: System spec — `docs/system/libs/llm/gemini.md`

**Files:**
- Create: `docs/system/libs/llm/gemini.md`

Final knowledge-sync (process.md gate). Author via `dev-system-spec`. NO manager
skill (design §3 row 12 — a dev tool has no manager-facing bot surface); the brain
(Task 6) is the `dev-ai-brain` deliverable.

- [ ] **Step 1:** Write the spec covering: purpose (cross-vendor advisory reviewer,
  dev tool only, NOT bot runtime); the module map (`schema/config/client/cost/
  review/mcp_server`); the data flow (Claude-Code → `.mcp.json` stdio →
  `gemini_review` → Vertex → typed `ReviewResult` → Claude verifies by evidence →
  owner); the ledger schema + where it lives; the Settings/env keys; the failure
  path (skip-with-banner); explicit OUT-of-scope (no Dishka, no `main.py`, no PHI);
  and a pointer to the design doc for the decision record.

- [ ] **Step 2: Verify it reads correctly** (no runtime test — it is prose):

Run: `test -f docs/system/libs/llm/gemini.md && wc -l docs/system/libs/llm/gemini.md`
Expected: file exists, non-trivial length.

- [ ] **Step 3: Commit**

```bash
git add docs/system/libs/llm/gemini.md
git commit -m "docs(gemini): technical system spec for the reviewer"
```

**Definition of Done:** the spec exists with all sections above and matches the
shipped module names; no manager skill created.

**Risk/rollback:** pure doc.

---

### Task 13: GCP setup runbook — `scripts/gemini-reviewer-setup.md` `[P]`

**Files:**
- Create: `scripts/gemini-reviewer-setup.md`

Owner-manual runbook (design §4.9) — NOT code. Temporary (owner deletes after
setup, like the local-Bot-API migration runbook).

- [ ] **Step 1:** Write the runbook: create GCP project → enable Vertex AI API →
  create a least-privilege service account (custom role
  `aiplatform.endpoints.predict`) + download JSON key → enable billing + attach a
  card + activate the $300/90-day trial (Vertex draws from it; the AI-Studio key
  path is EXCLUDED) → set a $20–50 budget with a threshold alert + optional
  Pub/Sub kill-switch → put the key on LAB, set `GOOGLE_APPLICATION_CREDENTIALS`
  + `GEMINI_PROJECT` in `.env` → smoke test:
  `uv run python -c "from libs.core.config import get_settings; from
  libs.llm.gemini.client import build_gemini_client; build_gemini_client(
  get_settings()); print('vertex ok')"`. NO PHI in Phase 1 → no BAA. Note the
  key is gitignored + never logged.

- [ ] **Step 2: Verify present**

Run: `test -f scripts/gemini-reviewer-setup.md && echo ok`
Expected: `ok`.

- [ ] **Step 3: Commit**

```bash
git add scripts/gemini-reviewer-setup.md
git commit -m "docs(gemini): owner-manual GCP/Vertex setup runbook"
```

**Definition of Done:** the runbook lists every §4.9 step incl. the least-priv
role, the $300-trial note, the budget alert, and the LAB smoke test; flagged
temporary.

**Risk/rollback:** pure doc.

---

## Final verification (after all tasks)

- [ ] `pytest tests/libs/llm/gemini/ -q` — all green, ~fast (mocked).
- [ ] `pytest tests/libs/ -q` — no regression in the wider libs suite.
- [ ] `/lint` on the changed files — ruff + mypy --strict clean (0 findings).
- [ ] `pytest tests/libs/llm/gemini/ --collect-only -m gemini_eval -q` — 3
  collected; `pytest tests/libs/llm/gemini/ -q` — eval deselected.
- [ ] Confirm NO Dishka provider / `main.py` edit landed (`git diff --stat
  main.py libs/providers/` empty for this phase).

## Spec-coverage map (design §3 change → task; no orphans)

| Design §3 | Change | Task(s) |
|---|---|---|
| 1 | Client core (client/config/schema/review/cost/pool) | 1, 3, 4, 5, 7 |
| 2 | Reviewer brain via `_read_brain` | 6 |
| 3 | Context cache of the constant part | 9 |
| 4 | Cost+quality ledger (CSV + writer) | 5, 7 |
| 5 | Thin MCP server + `.mcp.json` | 8 |
| 6 | Cycle wiring (dev-design §10 + dev-plan §6) | 10 |
| 7 | Settings fields + env (`.env` + `.env.test`) | 2 |
| 8 | GCP setup runbook (owner-manual) | 13 |
| 9 | Tests (mocked fast suite, drift-locks) | 1,2,3,4,5,6,7,8,9,10 |
| 10 | Deps (`google-genai`; `deepeval` dev) | 4, 11 |
| 11 | Quality-eval `-m gemini_eval` + fixtures | 11 |
| 12 | Knowledge-sync system spec (no manager skill) | 12 |

Reverse check — every task maps to a design item: T1/3/4/5/7→§1; T2→§7+§10;
T6→§2; T8→§5; T9→§3; T10→§6; T11→§11+§10; T12→§12; T13→§8. No orphan task.

## Out of scope (restated — do NOT build)

Dishka provider · `main.py` wiring · code-diff review · bot-runtime vision ·
Level-3 debate · per-perspective fan-out · the grounded-research helper · sending
PHI · GCP setup as CODE (runbook only) · a "verification engine"/"orchestrator"
module (the loop is skill prose).

## ⚠️ Owner — proposals (noticed this Plan session)

- **Ledger commit policy (Clarify #6)** — this plan gitignores
  `docs/development/gemini-costs.csv` (runtime data). If you want the cost history
  tracked in git instead, remove that `.gitignore` line and commit the CSV
  periodically. Your call — flagged, not decided.
- **`_read_brain` is imported across package boundaries as a private (`_`) name**
  (Task 6/8/11 import it from `claude_process_manager`). It is the design-blessed
  reuse (§4.10), but a leading-underscore cross-module import is a mild smell — if
  it gets a 3rd external consumer, consider promoting it to a public
  `libs/llm/engine/brain.py::read_brain`. Propose only.
- **`deep-research` fragility** (carried from the design hand-off) — both full
  research runs died on a shared rate-limit at the verify step. Consider a lighter
  default fan-out / verify-step backoff before relying on it. And the `dev-design
  §3 deep-research pointer` is soft (~30-40/100 followed) — `/harden-skill
  dev-design` would make it a ledger step.

## API-verification pass 3 (full GROUND-TRUTH re-sweep, 2026-07-01)

Owner-requested exhaustive re-sweep of the WHOLE external surface for EVERY named
dep — not just the primary. New ground-truth closed:
- **`mcp` 1.27.2 introspected LIVE (installed pkg):** `_tool_manager.list_tools()`
  returns Tool objects with `.name`; a Pydantic return emits `output_schema`
  (typed `structuredContent`); `run()` defaults to stdio. Task 8 hedge dropped.
- **`genai.Client(http_options=types.HttpOptions(...))` CONFIRMED** (context7 —
  the api_version example) → the Task-4 native-retry wiring is valid at client init.
- **`ThinkingLevel` = MINIMAL/LOW/MEDIUM/HIGH** (context7) → `HIGH` valid; the
  config-str→enum map is correct. Caveat: `thinking_config` errors on a model that
  doesn't support thinking → design asserts 3.1 Pro does; safe-degrades if not.
- **`HarmBlockThreshold`** values incl. `BLOCK_NONE` + `OFF` (context7) → keep
  `BLOCK_NONE`.
- **`caches.create`** signature confirmed BUT context caching has a MODEL-MINIMUM
  token floor → the tiny reviewer brain may be un-cacheable → Task 9 gets a
  viability check + skip-if-under-floor (see Task 9).
- **deepeval custom judge:** `DeepEvalBaseLLM` needs FOUR methods
  (`get_model_name`/`load_model`/`generate`/`a_generate`), import
  `deepeval.models.base_model` (WebFetch) → Task 11 corrected (was missing
  `load_model`).

Remaining Plan-unverifiable (mitigated, the ONE legit Execute-smoke item): whether
Vertex populates `resp.parsed` for the NESTED `ReviewResult` (list[Finding] +
Literals) — context7 only shows flat examples. Mitigation stands: `response_json_
schema` fallback + None-parse retry + safe-400 skip-with-banner.

## API-verification pass 2 (post-Plan hardening, 2026-07-01)

A second targeted context7 + `claude-code-guide` pass closed the gaps the first
pass had punted to Execute:
- **Gemini errors** — `errors.APIError(code, response_json, response=None)` with
  `.code`/`.status`/`.message`; `ClientError`(4xx)/`ServerError`(5xx). Now
  classified precisely by `.code`/`.status`, not string-guessing.
- **Native SDK retry** — `HttpOptions(retry_options=HttpRetryOptions(...))` on the
  client handles 408/429/5xx with backoff+jitter; stamina now wraps ONLY the
  schema-parse retry (was double-covering HTTP). Cleaner + correct.
- **`thinking_level` is an enum** (`ThinkingLevel.HIGH`), not a str — mapped in
  review.py.
- **`response_json_schema` fallback** documented for the nested-`ReviewResult`
  Vertex-schema risk (safe 400 → skip, never silent).
- **`.mcp.json`** needs explicit `"type": "stdio"` (verified vs code.claude.com).
- **deepeval** judge needs a custom `DeepEvalBaseLLM` Gemini adapter (default is
  OpenAI); params enum name drifted — Task 11 updated honestly.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 row maps to a task (coverage map);
  terminology (`ReviewInput`, `ReviewResult`, `gemini_review`, `_PRICING`→`PRICING`,
  `gemini_eval`) matches design §4.1/§4.5/§4.8; the `PRICING` rename from the
  design's `_PRICING` is noted (public, imported by cost.py).
- [x] COMPLETENESS: PASS — all 12 design changes covered; every branch has a test
  (happy/None-parse/APIError/both-set/neither-set/clean-control); Clarify log has
  8 resolutions, nothing left open; failure path (skip-with-banner) covered by
  Task-7 error routing + Task-8 propagation + Task-10 wiring step 4.
- [x] GRANULARITY: PASS — 13 tasks, each independently testable + reviewer-
  rejectable; no mega-step; no `TBD`/`etc.`/"handle errors" placeholder (every
  code step shows the code).
- [x] DEPENDENCY: PASS — topological order stated (4←2, 5←{2,3}, 7←{1,3,4,5,6},
  8←7, 9←7, 10←8, 11←{6,7}, 12←all, 13 `[P]`); the cache task (9) is AFTER the
  inline path (7/8) per the gotcha; deepeval added only in Task 11 (first use).
- [x] TESTABILITY: PASS — each task states the exact `pytest ...` cmd + expected
  FAIL→PASS; the eval task verifies exclusion via `--collect-only -m gemini_eval`.
- [x] FRESH-EXECUTOR: PASS — zero-context engineer has exact paths, full code,
  run+expected output, and the API-name re-check hook (Task 4) for the one
  uninstalled-at-plan-time dependency. Fresh-eyes pass CAUGHT + FIXED a real
  bug: the Task-8 MCP tool and the imported delegate both named `gemini_review`
  would shadow (→ recursion); the delegate is now imported as
  `_run_gemini_review` (mandatory alias, not optional), tests patch that name.
- [x] SAFETY: PASS — every task has a rollback; the only owner-governed edit
  (Task 10) is explicitly sign-off-covered; no irreversible action; no deploy.
- [N/A] RELOCATIONS: N/A — no file is moved/renamed (all-new package + additive
  edits to config.py/pyproject.toml/two skills). Design §6 confirms "no file
  moves". The one new root file `.mcp.json` was grep-checked absent.
- [x] OBSERVABILITY: PASS — verbose events specced across the package
  (`gemini_client_built` · `gemini_tool_called` · `gemini_review_started`
  w/ knobs+input sizes · `gemini_review_retry` · `gemini_brain_cache_created` ·
  `gemini_review_completed` w/ verdict+severity breakdown+all token counts+cost ·
  `gemini_review_failed`), flow_run_id-correlated, INFO on prod + full payload at
  DEBUG; Task-7 test asserts the started/completed trio fires (Norms §Logging).
- [x] ERROR-SURFACING: PASS — Task 8 `_attach_error_topic()` reuses
  `setup_telegram_error_handler` so `gemini_review_failed` (error+code+status+kind)
  reaches the Telegram error topic in prod/LAB (owner-MANDATORY); no-op on 0 ids;
  both channels (topic + Claude-Code session). Tested (attach/no-op).
- [x] GROUND-TRUTH: PASS — WHOLE external surface proven across THREE passes
  (context7 + `claude-code-guide` + LIVE introspection of installed `mcp`), sources
  cited in "API-verification pass 2/3": google-genai errors (`APIError.code/
  .status`), native `HttpRetryOptions` + `genai.Client(http_options=)`,
  `ThinkingLevel` MINIMAL/LOW/MEDIUM/HIGH, `HarmBlockThreshold` incl OFF,
  `caches.create` (+ min-token floor → Task-9 viability check),
  `response_json_schema` fallback; `mcp` `_tool_manager.list_tools()` + Pydantic
  `output_schema` + stdio default; `.mcp.json` `type:stdio`; deepeval
  `DeepEvalBaseLLM` 4-method judge. Two mitigated Execute-smoke items, explicitly
  flagged: nested `resp.parsed` on Vertex, and the not-yet-installed error-class
  constructor (Task 4 step 1) — the only genuinely Plan-unverifiable facts.
