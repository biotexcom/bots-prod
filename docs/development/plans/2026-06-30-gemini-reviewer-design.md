# gemini-reviewer — design

**Phase 1 of a multi-phase capability** (cross-vendor independent review). This design specs Phase 1
(text design/plan reviewer for the dev cycle); later phases listed in §7.

## 1. Problem

**Context.** Our design/plan docs are authored AND self-reviewed by Claude (`dev-design §10`,
`dev-plan §6`). Claude subagents are FORBIDDEN as reviewers (they summarize + share the author's
vendor bias). We want a genuine *independent second opinion from a different vendor* (Gemini) that
catches blind spots and intent-drift, runs headless on the LAB server, is cheap, returns TYPED
findings that Claude verifies and NEVER auto-applies, tracks its own spend, and lays a reusable
seam for future multimodal work (lab/УЗИ reading by the bot).

**Decision drivers** (= scoring criteria): independence (different vendor) · headless/server-native ·
typed structured findings · per-call cost tracking · low integration friction · reuse of existing
patterns · extensibility to multimodal · advisory-only (owner-gated, never auto-apply) · lean deps
(no speculative framework).

**Success criteria.**
- On a non-trivial design/plan, Claude can run a Gemini pass and surface VERIFIED findings +
  genuine disagreements, with no hallucinated noise reaching the owner.
- Every call logs tokens + computed USD + raised/confirmed/refuted counts.
- A clean degradation path: Gemini down / budget exhausted → cycle continues, banner "review skipped".
- The client core (`libs/llm/gemini/`) is vendor-isolated and reusable by a future bot-vision surface
  with zero rework of consumers.

**Out of scope (Phase 1).** Code-diff review · bot-runtime multimodal (lab/УЗИ) vision · multi-round
debate (Level 3) · per-perspective parallel critic fan-out · sending any real patient PHI · the §3
grounded-research helper (deferred to a fast-follow — §7) · **ANY bot-runtime wiring** — Phase 1 ships
NO Dishka provider and touches NO `main.py`; the client core lives in `libs/` but is invoked ONLY by
the Claude-Code dev tool (MCP), never by the deployed bot. (Bot wiring arrives with Phase 3 vision.)

## 2. Decision

Two real forks; the rest follows from the research (`§5` records the sources).

**Fork A — how to RUN Gemini. → Thin own client on `google-genai`/Vertex (chosen).**
Rejected: Gemini CLI with its own `GEMINI.md`/slash-commands. Reason: for a reviewer we need typed
output + full knob control (thinking_level, response_schema, safety) + reuse of our Pydantic/JSON
patterns; the CLI gives prose output, an extra server-side binary, and Google's agent loop we don't
need. Gemini's "own brain" is supplied as `system_instruction` (persona + rubric + our rules) — the
CLI's persona machinery is unnecessary.

**Fork B — orchestration topology. → Claude-orchestrated single reviewer call + Claude-side
verification (chosen).** Rejected: a Python reflection-graph framework (`langgraph-reflection`).
Reason: our orchestrator IS Claude Code during `§10`/`§6` — there is no Python runtime loop. The
Python surface is just a thin MCP tool doing ONE Gemini call. `langgraph-reflection` is archived
(read-only 2026-04-01) and pulls langgraph/openevals for a 40-line control-flow we lift as a pattern,
not a dependency. We DO adopt one pure-Python dep — `DeepEval` (Apache-2.0) — only as the OFFLINE
quality grader (§4.7), not in the hot path.

**Review depth — Level 2-lite (chosen):** one reviewer pass that sees {doc + diff + rules +
Claude's own self-review} and must also CHALLENGE the author's self-assessment. This already yields
two independent perspectives (Claude self-review + Gemini) for the price of one call. Level-3 debate
deferred (evidence: multi-agent debate does NOT reliably beat single-agent self-consistency — §5).

**Reviewer model:** `gemini-3.1-pro-preview` (global endpoint) for review; Flash tier configurable
for cheap/high-volume passes. Model id lives in `Settings` (preview models get deprecated).

## 3. Changes — overview (completeness gate)

| № | What changes | Files (new = ✚) |
|---|---|---|
| 1 | Gemini client core (Vertex client + `GeminiConfig` all-knobs + typed review call + cost calc + pool) | ✚ `libs/llm/gemini/{__init__,client,config,review,schema,cost}.py` |
| 2 | Reviewer BRAIN (persona + 11-perspective rubric + our rules), loaded via existing `_read_brain()` | ✚ `ai/surfaces/gemini-reviewer/CLAUDE.md` + `.claude/rules/*.md` |
| 3 | Context cache of the constant part (brain + rules) | inside `libs/llm/gemini/client.py` |
| 4 | Cost+quality ledger (per call: tokens, USD, raised/confirmed/refuted) | ✚ `docs/development/gemini-costs.csv` + writer in `cost.py` |
| 5 | Thin MCP server exposing `gemini_review`, registered for Claude Code on LAB | ✚ `libs/llm/gemini/mcp_server.py` + `.mcp.json` entry |
| 6 | Cycle wiring (advisory) — reviewer ONLY, two touchpoints: `dev-design §10` + `dev-plan §6` (verbatim text §4.6d) | `.claude/skills/dev-design/SKILL.md`, `.claude/skills/dev-plan/SKILL.md` (OWNER-GOVERNED — sign-off GRANTED 2026-06-30) |
| 7 | Settings fields + env (project, location, model id, creds path, ledger path) in `.env` AND `.env.test` | `libs/core/config.py`, `.env`, `.env.test` |
| 8 | GCP setup runbook (owner-manual: project, Vertex API, service-account+key, billing/$300, budget alert + kill-switch) | ✚ `scripts/` runbook (temporary, owner deletes after setup) |
| 9 | Tests (default fast suite — MOCK `google-genai`, never real API): schema parse, validate-retry, cost calc, MCP tool, drift-locks | ✚ `tests/libs/llm/gemini/**` |
| 10 | Dependencies: `google-genai`; `deepeval` (dev group, offline grader only) | `pyproject.toml` |
| 11 | Quality-eval (SEPARATE opt-in suite `-m gemini_eval` — REAL APIs, NOT in the fast suite/CI): golden fixtures (§4.7) + DeepEval G-Eval + confirmed-rate | ✚ `tests/libs/llm/gemini/test_reviewer_quality.py` + fixtures |
| 12 | Knowledge-sync (final Execute task): brief technical system spec via `dev-system-spec`. **NO manager skill** (dev tool — no manager-facing bot surface); the reviewer brain (row 2) is the `dev-ai-brain` deliverable | ✚ `docs/system/libs/llm/gemini.md` |

Future phases (listed, not built) → §7.

## 4. Detail

### 4.1 Client core — `libs/llm/gemini/`
- `client.py` — `build_gemini_client(settings) -> genai.Client(vertexai=True, project=…, location="global")`;
  ADC via `GOOGLE_APPLICATION_CREDENTIALS` (service-account JSON, headless). A plain
  `asyncio.Semaphore(2)` concurrency cap in the client — **do NOT copy the `ClaudePool` class**; for a
  single consumer a bare semaphore is enough (mirror the `ClaudePool` value-object pattern only if
  Gemini later grows multiple pool variants like Claude did — rule of three, YAGNI until then).
  First true HTTP-SDK LLM client in the repo (the Claude engine is CLI-subprocess only) — so the client
  layer is genuinely new; everything around it is reused. **Phase-1 scope:** this module is imported ONLY
  by the MCP server (§4.5) + tests — NOT by `main.py` or any Dishka provider. Fail-fast: the builder
  raises a clear `ValueError` if `gemini_project` / creds path is empty (mirrors the DI §15 normalizer),
  so a misconfigured run gives a readable error → caught by the §4.6b skip-with-banner path.
- `config.py` — a single frozen `GeminiConfig` carrying EVERY knob, defaults tuned for review, unused
  ones present-but-commented with a one-line why:
  ```
  thinking_level="high"        # 3.1 Pro defaults to "low" — review needs max reasoning
  temperature=0.1              # near-deterministic critique
  seed=<fixed>                 # reproducible re-runs (honest re-compare)
  top_p / top_k = default      # leave unset for 3.x
  candidate_count=1
  max_output_tokens=16384      # thinking tokens count here too → headroom
  safety_settings=ALL→OFF      # internal medical text; OFF (BLOCK_NONE where a category can't be OFF)
  response_mime_type/response_schema = ReviewResult (Pydantic)
  # tools=[google_search]      # OFF for the reviewer; reserved for the fast-follow research helper (§7)
  # cached_content=<name>      # set when the brain+rules cache exists
  ```
- `review.py` — `async def gemini_review(inp: ReviewInput) -> ReviewResult` (`ReviewInput` = the 4
  fields below; the MCP tool builds it from its 4 str args). **Baseline path:** pass the assembled
  reviewer brain (§4.2) INLINE as `system_instruction` + `response_schema=ReviewResult`; the variable
  {doc+diff+rules+self_review} go in `contents`. **Do NOT also pass `cached_content` here** — caching
  (§4.3) is a LATER optimization that MOVES the brain into the cache and then DROPS the inline
  `system_instruction` (passing both is an API error). Build + test the inline path first. Reads
  `resp.parsed`; on `None`/`ValidationError` → `stamina.retry` (validate-and-retry). Errors routed
  through the existing `classify_error`/`log_claude_error` choke point (add Gemini categories).
- `schema.py` — Pydantic (mirrors our defensive-JSON shape):
  ```
  class Finding: severity: Literal["critical","warning","suggestion"]; perspective: str;
                 location: str; claim: str; evidence_quote: str;
                 proposed_fix: str; confidence: Literal["high","medium","low","unknown"]
  class ReviewResult: findings: list[Finding]; strengths: list[str];
                 disagreements_with_author: list[str]; verdict: Literal[
                 "approved","approved_with_comments","significant_concerns"]
  # input is a frozen dataclass (NOT a response schema):
  #   ReviewInput(document: str, diff: str, rules: str, self_review: str)
  ```
- `cost.py` — read `resp.usage_metadata` (`prompt`, `candidates`, **`thoughts`**, `cached` token
  counts); `cost_usd = prompt*rate_in + (candidates+thoughts)*rate_out + cached*rate_cache` (Vertex
  bills thinking as output, and `candidatesTokenCount` EXCLUDES thoughts — add both). Append a ledger
  row (§4.4). Rates come from a `_PRICING: dict[model, (in, out, cache)]` table in `config.py`, USD
  per 1M tokens, **current as of 2026-06-30 (re-verify at Execute against Vertex pricing)**:
  `gemini-3.1-pro-preview` = (1.25, 10.00, 0.13) for ≤200k input; `gemini-3.5-flash` = (0.30, 2.50, 0.03).
  (>200k-input long-context tier exists but Phase-1 reviews are well under 200k — single-tier is fine.)

### 4.2 Reviewer brain — `ai/surfaces/gemini-reviewer/`
Assembled by the vendor-agnostic `_read_brain()` into the Gemini `system_instruction` string + cached
(§4.3). All English (a dev tool — no RU/UZ). DRY split: **the brain = behaviour + rubric; the schema
(§4.1) = output structure; the appended `CLAUDE.md`+`.claude/rules/*` = the standards** — no concept
restated across the three. Kept TIGHT (verbose prompts raise Gemini's over-correction — arXiv 2603.00539).
This is the VERBATIM source for Execute (authored via the `dev-ai-brain` skill; wording may be tuned
against the golden cases in §4.7 — the structure below is locked):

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

### 4.3 Context cache (OPTIMIZATION — land AFTER the inline path works)
`client.caches.create(...)` over the CONSTANT part = {reviewer brain as the cache's
`system_instruction` + CLAUDE.md + relevant `.claude/rules/*`}; TTL ~1h; recreated when those files
change. The call then references `cached_content=<name>` and passes ONLY the variable
{doc+diff+rules+self_review} as `contents` — and **must NOT also pass an inline `system_instruction`**
(the cache already carries it; passing both errors). Cached input bills ~10%. This is a cost
optimization, NOT on the critical path — the baseline inline call (§4.1) ships first; caching is its
own separate Plan task.

### 4.4 Cost + quality ledger — `docs/development/gemini-costs.csv`
Append-only, written by `cost.py` **once per response that carries `usage_metadata`** (a stamina-retried
failure that never returns usage is neither billed nor logged — so no double-count, no phantom rows):
`timestamp,phase,stage(§10|§6),model,prompt_tok,candidates_tok,thoughts_tok,cached_tok,cost_usd,raised`.
`cost.py` writes this header if the file is absent, then appends. `raised` = `len(findings)` (code-known
at call time). **`confirmed`/`refuted` are NOT in the CSV** — they are known only AFTER Claude's prose
verification (§4.6 step 3, which is NOT code), so Claude records them in the phase hand-off; the
confirmed-rate dial (§4.7) reads from there. All CSV values are internal/controlled (no user input) →
the CSV-injection rule (`security.md` #1) is N/A. Instant per-review cost; BigQuery export + a
`purpose=gemini-review` label is the monthly reconciliation (in the runbook).

### 4.5 MCP server — `libs/llm/gemini/mcp_server.py`
`from mcp.server.fastmcp import FastMCP` (the FastMCP bundled in the official `mcp` package — NOT the
standalone `fastmcp` distribution), **stdio** transport (Claude Code spawns it as a subprocess; no
ports/auth layer). One tool: `gemini_review(document: str, diff: str, rules: str, self_review: str)
-> ReviewResult` — return type annotated as the Pydantic model so FastMCP emits typed
`structuredContent`. Registered at **repo-root `.mcp.json`** with `{"command":"uv","args":["run",
"python","-m","libs.llm.gemini.mcp_server"]}` — safe to commit (no secret; creds come from the env
var). This is SEPARATE from the bot's in-process `libs/llm/mcp/` server (that one serves the runtime
assistant via `create_sdk_mcp_server`; this one serves Claude-Code the dev tool over stdio).

### 4.6 Orchestration loop (the heart) — Claude-driven, advisory
On a NON-trivial phase, at `dev-design §10` / `dev-plan §6`, Claude (triage decides — §4.6a):
1. **Package** {full doc + the phase's changes so far (at design/plan time this is largely the doc
   itself — pass what exists; empty is fine) + the relevant rule `.md` files (NEVER `.env`/secrets) +
   Claude's own self-review}.
2. **Call** `gemini_review` once (Level 2-lite — reviewer must also challenge the self-review).
3. **Verify each finding by EVIDENCE, not eloquence** (the core anti-hallucination step — research
   shows reviewer false-positive/over-correction rates of 88–92% on naive use):
   - Re-read the cited doc section/rule. Does the cited rule/line actually exist and say that?
   - **Fix-guided re-grounding** (text adaptation of arXiv 2603.00539): take the finding's
     `proposed_fix` as a counterfactual — if the doc, read precisely, ALREADY satisfies that intent
     (fix ≈ existing text) → **refuted (drop)**. If genuinely missing → **confirmed**. If still
     unsure → **needs-owner** (never assert).
   - Label each `confirmed | refuted | needs-owner`; drop refuted silently (record the count).
4. **Synthesize verdict** (Claude, the author-orchestrator — standard practice per Cloudflare's
   coordinator judge-pass): "Gemini raised N; M confirmed, K refuted (why), D disagreements for your
   call." + Claude's recommendation. Bias-to-approval. **Never auto-apply.**
5. **Owner decides.** Confirmed findings + disagreements go into the hand-off / are fixed inline per
   the owner's call.

**4.6a Invocation.** Claude decides via the `dev-design §1` triage — non-trivial → run; trivial →
skip. (~10¢/run; quality > friction.) Owner can always say "skip" / "always run".
**4.6b Failure path.** Gemini unreachable / budget exhausted / schema-retry exhausted → log once
(`log_claude_error`), banner "Gemini review skipped — <reason>", cycle continues. Review is OPTIONAL
by contract; it never blocks a phase.
**4.6c CODE vs PROCESS-PROSE boundary (read before planning).** The loop above (package → call →
verify → synthesize) is executed by **Claude-Code following the skill wiring text** — it is NOT a
Python engine to build. The ONLY Phase-1 Python deliverable is: `libs/llm/gemini/` (client, config,
review call, schema, cost, pool, MCP server) + its tests. Steps 1, 3, 4, 5 (package / verify /
synthesize / owner-decide) are PROSE in the skills (§4.6d), not code, and have NO unit tests — do not
plan a "verification engine" / "orchestrator" module. Step 2 (the single `gemini_review` call) is the
code seam.

**4.6d Verbatim skill-wiring text (Execute source — owner sign-off GRANTED).** Add this block at the
END of `dev-design` §10 and (with "design doc"→"plan") at the END of `dev-plan` §6:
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

### 4.7 Quality measurement
- **Golden-case set** — 2–3 HAND-BUILT synthetic fixtures (a tiny design doc + rules + a planted
  defect), each encoding a defect TYPE we have actually hit: (a) a missing-error-handling gap, (b) a
  named-rule violation, (c) a wrong on-screen label / spec↔code mislabel. Authored fresh as fixtures —
  do NOT reconstruct literal historical phases from git. The reviewer MUST flag the planted defect AND
  must NOT flag a clean control fixture (false-positive guard).
- **DeepEval G-Eval grader** — a `GEval(evaluation_steps=[…], threshold=0.7)` metric scoring whether
  each finding matches a gold defect vs is hallucinated. Apache-2.0, pure Python. **This eval CALLS
  REAL LLMs** (real Gemini to produce findings + a judge model for G-Eval) → it MUST be a SEPARATE
  opt-in suite marked `-m gemini_eval`, **EXCLUDED from the default `pytest tests/...` fast suite**
  (which mocks all LLMs per `testing.md`); run manually/periodically, NOT a CI gate. Configure the
  G-Eval judge model explicitly (Gemini Flash or the existing Claude path) — it incurs its own cost.
- **Confirmed-rate** from the hand-off verification notes (§4.4 explains why it is not in the CSV):
  chronically low → noisy (tune brain); always-zero findings → rubber-stamp (tune brain). The honest
  "is it adding signal" dial.

### 4.8 Settings + env
Exact `Settings` fields ↔ env vars (same keys in `.env` AND `.env.test`; tests MOCK the API so
`.env.test` carries placeholder values and the client is never built there):
```
gemini_project              -> GEMINI_PROJECT=<gcp-project-id>
gemini_location             -> GEMINI_LOCATION=global
gemini_model                -> GEMINI_MODEL=gemini-3.1-pro-preview
google_application_credentials -> GOOGLE_APPLICATION_CREDENTIALS=/abs/path/gemini-reviewer-sa.json
gemini_ledger_path          -> GEMINI_LEDGER_PATH=docs/development/gemini-costs.csv
```
The service-account JSON key is a FILE on the LAB disk, gitignored — never committed, never logged.
**Do NOT reuse the existing `GEMINI_API_KEY` in `.env:27`** — that is the AI-Studio key (excluded from
the $300 trial); the reviewer uses the Vertex service-account path only. `Settings` has `extra="ignore"`,
so the new fields must be added explicitly to be read.

### 4.9 GCP setup runbook (owner-manual)
Create GCP project → enable Vertex AI API → create service-account + download JSON key → enable
billing + attach card + activate $300/90-day trial (Vertex draws from it; the AI-Studio key path is
EXCLUDED) → set a $20–50 budget with threshold alert + (optional) Pub/Sub kill-switch → put the key
on LAB, set `GOOGLE_APPLICATION_CREDENTIALS`. Runbook is temporary (deleted after setup, like the
local-Bot-API migration runbook). NO PHI in Phase 1 → no BAA needed yet.

### 4.10 Reuse — DRY (do not rebuild existing primitives)
REUSE (no new copy): `_read_brain()` brain assembler (`claude_process_manager.py`) · the
`classify_error`/`log_claude_error` choke point (`claude_banners.py`) — EXTEND in place with any Gemini
categories, do NOT fork a parallel `gemini_banners` · `stamina.retry` (already a dep) · `Settings`
(extend, don't wrap) · the test idioms (`AsyncMock(spec=...)` returning a canned result — no
`mock_server`; this is not a Telegram surface) · a bare `asyncio.Semaphore` (not a copied pool class).
NEW (genuinely absent — the live engine is CLI-subprocess only, no HTTP-SDK client exists): the
`google-genai` Vertex client, `GeminiConfig`, the Pydantic `Finding`/`ReviewResult`/`ReviewInput`,
`cost.py`, the stdio `mcp_server.py`. The stdio reviewer MCP is NOT a duplicate of the bot's in-process
`libs/llm/mcp/` server — different transport (stdio vs `create_sdk_mcp_server`) and different consumer
(Claude-Code vs the runtime assistant); nothing to merge. The single client core is reused verbatim by
the future research helper (§7) and bot-vision phase — no second client.

## 5. Grill results (pre-mortem / red-team / inversion)

Sourced from the research rounds (named sources; the 3-vote verification step rate-limited, so claims
are "named-source, unverified" — flagged honestly; corroborated by 2 independent runs + 2 targeted agents).

**Pre-mortem — "3 months later it failed, why?"**
1. *Hallucinated findings reach the owner.* Research: naive LLM reviewers flag 88–92% of CORRECT
   items as defects; detailed prompts make it WORSE. → MITIGATE: §4.6 step 3 (evidence/fix-guided
   verification) is MANDATORY, not optional; anti-over-correction guard in the brain (§4.2).
2. *Rubber-stamp ("looks good").* → MITIGATE: brain forbids silent approval, must state per-perspective;
   confirmed-rate=0 alarm (§4.7).
3. *Cost surprise.* → MITIGATE: per-call ledger (§4.4) + GCP budget alert + kill-switch (§4.9);
   ~7–17¢/review, ~$3–7/mo — trivial.
4. *Gemini outage blocks the cycle.* → MITIGATE: §4.6b optional-by-contract, skip-with-banner.
5. *Preview model deprecated.* → MITIGATE: model id in `Settings` (§4.8).
6. *Self-preference / vendor bias.* Research: judges favor own-vendor output. → This is the WHOLE
   point of a different vendor; do NOT "upgrade" the reviewer to Claude.

**Red-team.**
- *Concurrency:* one reviewer call per phase, behind a Semaphore — no contention.
- *Bad input (huge doc):* 1M context + `max_output_tokens` headroom; if exceeded, truncate diff first,
  log it (no silent cap).
- *Partial failure (schema mismatch):* validate-and-retry; exhausted → skip-with-banner, never a crash.
- *Secrets:* only design docs leave the process (Phase 1: no PHI); service-account key least-privilege
  (custom role `aiplatform.endpoints.predict`), never logged.

**Inversion — what guarantees failure?** Trusting a finding by its confidence/eloquence (→ verification
step exists precisely to prevent this); one mega-prompt judge (→ rubric perspectives + "Unknown"
escape); auto-applying findings (→ explicitly forbidden, owner-gated); architecting around the $300
trial cliff (→ pay-as-you-go is pennies, trial is a bonus not a foundation).

## 6. Self-review

Passed (author-only, main context). Checked: no duplication (client core is single-source, reused by
future vision); no bottleneck (one call/phase, Semaphore, optional); wording unambiguous; §2 forks vs
§4 detail consistent; scope phased (Phase 1 only, future in §7); every outcome covered (success /
hallucination / outage / over-correction / cost / deprecation); assumptions flagged (research claims
are named-source-unverified due to rate-limit — explicitly labeled, corroborated across runs).
Relocation completeness: N/A (no file moves — all-new package + additive wiring).

**Plan-readiness pass (2026-06-30)** — re-read end-to-end as a fresh Plan session would; tightened 8
ambiguities so Plan needs ZERO owner questions: (1) exact `Settings`↔env var names + the do-NOT-reuse
`GEMINI_API_KEY` trap (§4.8); (2) FastMCP import pinned to `mcp.server.fastmcp`, `.mcp.json` location +
exact command (§4.5); (3) pricing table with current values lives in `config.py` (§4.1) so `cost.py`
isn't guessing; (4) golden cases = hand-built synthetic fixtures, not git-history reconstruction (§4.7);
(5) CODE-vs-PROSE boundary — the orchestration/verification loop is skill prose, NOT a Python module to
build (§4.6c); (6) Phase-1 is dev-tool ONLY — no Dishka provider, no `main.py` (§1, §4.1); (7) verbatim
wiring text + brain text locked as Execute source (§4.2, §4.6d); (8) research-helper explicitly deferred
to fast-follow (§7). Remaining soft spots (acceptable, flagged for Plan to re-verify, not blocking):
Vertex model id / pricing may shift by Execute (in `config`, dated) · brain wording tunes against the
golden set · the exact Claude-Code `.mcp.json` registration is verified live at Plan.

**Adversarial re-pass (2026-06-30, deeper)** — a harder build-line read found 6 MORE real gaps the
first pass missed, all fixed: (a) `review.py` used an undefined `ReviewInput` → now defined (4 fields),
consistent with the MCP tool's 4 args (§4.1); (b) passing BOTH `system_instruction` AND `cached_content`
is an API error → caching demoted to a separate later optimization; baseline passes the brain inline
(§4.1, §4.3); (c) the quality-eval calls REAL LLMs → split into an opt-in `-m gemini_eval` suite
EXCLUDED from the mocked fast suite — was a latent contradiction with `testing.md` (§3 r9/r11, §4.7);
(d) client builder now fail-fast on empty config (§4.1); (e) ledger header-on-first-write (§4.4); (f)
stale `§3` refs to the deferred helper scrubbed (config comment + ledger columns). Deliberate
NON-dup: severity VALUES live in the schema, severity MEANING in the brain — both on purpose
(structure vs semantics), not a duplication.

**Edge-case + reuse re-pass (2026-06-30, third)** — fixed 4 more: (a) **ledger contradiction** —
`confirmed`/`refuted` can't be code-written at call time (they come from Claude's later prose
verification) → removed from the CSV; CSV carries `raised` only, confirmed-rate read from the hand-off
(§4.4, §4.7); (b) ledger write semantics pinned — one row per response with `usage_metadata`, retried
non-billed failures skipped (no double-count) (§4.4); (c) packaging never ships `.env`/secrets to
Gemini, and the "diff" at design/plan time is largely the doc itself (§4.6 step 1); (d) DRY — no copied
`ClaudePool` class (bare semaphore) + an explicit §4.10 Reuse map so Plan reuses `_read_brain` /
`classify_error` / `stamina` / `Settings` / test idioms instead of rebuilding. CSV-injection rule
checked → N/A (controlled inputs).

## 7. Out of scope / future phases
- **Fast-follow — grounded-research helper** (deferred from Phase 1 to keep it tight): a second tool
  `gemini_research(question)` on the SAME MCP server + its own small research-persona mini-brain,
  `tools=[google_search]`, wired at `dev-design §3 Discover` to surface current real-world approaches
  with citations. Opt-in (grounding billed per query). Reuses the entire Phase-1 client core.
- **Phase 2 — code-diff review** (reuse client core; add a code rubric + the executable Fix-guided
  filter where tests CAN run).
- **Phase 3 — bot-runtime multimodal vision** (lab forms / УЗИ via Gemini vision, DOCTOR-IN-THE-LOOP:
  AI suggests, doctor confirms/corrects; needs Dishka provider, BAA for PHI, de-identified prototype
  first). Frontier models read lab forms/PDF well and УЗИ images increasingly well — but as a shadow
  advisor under human confirmation, never a validated diagnosis.
- **Phase 4 — Level-3 debate** for the rare high-stakes ambiguous call; and per-perspective parallel
  critic fan-out if Phase 1 precision proves insufficient.

**Owner sign-off — GRANTED 2026-06-30:** Change 6 edits owner-governed skills (`dev-design`,
`dev-plan`). The verbatim wiring text is locked in §4.6d; the actual skill edits are an EXECUTE task
(Design only specifies them). No further owner permission needed to apply §4.6d at Execute.
