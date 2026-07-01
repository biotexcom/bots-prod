# Gemini reviewer — GCP / Vertex setup runbook (owner-manual)

**Temporary.** This is a one-time, owner-run setup — NOT code and NOT automated (no
secrets in git, no PHI in Phase 1 → no BAA). Delete this file once the LAB box is
configured (like the local-Bot-API migration runbook). Everything here is done by the
owner in the Google Cloud console + on the LAB server; Claude-Code never runs it.

The reviewer is a **dev tool** run by Claude-Code during `dev-design §10` / `dev-plan §6`.
It needs a Vertex AI project + a service-account key on the LAB disk. Until this runbook
is done, the `gemini_review` MCP tool fail-fasts with a readable `ValueError` (empty
`GEMINI_PROJECT` / `GOOGLE_APPLICATION_CREDENTIALS`) and the review is simply skipped.

## 1. Create the GCP project
1. https://console.cloud.google.com → project picker → **New Project**.
2. Name it e.g. `clinic-gemini-reviewer`; note the **Project ID** (not the display name)
   — it becomes `GEMINI_PROJECT`.

## 2. Enable the Vertex AI API
1. In the new project: **APIs & Services → Enable APIs and Services**.
2. Enable **Vertex AI API** (`aiplatform.googleapis.com`). (Generative Language API /
   AI-Studio is a DIFFERENT product — we do NOT use it here.)

## 3. Billing + the free trial
1. **Billing → Link a billing account**; attach a card. Vertex generative models are NOT
   free — every review call bills (~$0.001–0.05 per phase at current
   `gemini-3.1-pro-preview` pricing).
2. If this is a fresh GCP account, activate the **$300 / 90-day free trial** — Vertex draws
   from it first. The AI-Studio `GEMINI_API_KEY` path is EXCLUDED (unrelated product).

## 4. Least-privilege service account + JSON key
1. **IAM & Admin → Service Accounts → Create Service Account**; name e.g.
   `gemini-reviewer-sa`.
2. Grant it the **minimum** to call Vertex predict. Two acceptable options:
   - a **custom role** containing `aiplatform.endpoints.predict` (tightest), OR
   - the predefined **Vertex AI User** (`roles/aiplatform.user`) if a custom role is
     inconvenient (broader, still reasonable for a dev tool).
   Do NOT grant Owner/Editor.
3. **Keys → Add Key → Create new key → JSON**; download it.
4. Name the file `gemini-reviewer-sa.json` (that glob is gitignored — belt-and-suspenders)
   and put it on the LAB box OUTSIDE the repo (e.g. `/root/secrets/gemini-reviewer-sa.json`).
   NEVER commit it; it is never logged.

## 5. Budget alert + optional kill-switch
1. **Billing → Budgets & alerts → Create budget**; scope to this project; set a
   **$20–50/month** cap with a threshold alert (e.g. 50% / 90% / 100%) to your email.
2. (Optional) Wire the budget's **Pub/Sub** topic to a function that disables billing as a
   hard kill-switch if the cap is hit — a dev tool should never surprise-bill.

## 6. Put the config on LAB (`.env`)
In the LAB repo's `.env` (gitignored), set:
```
GEMINI_PROJECT=<the Project ID from step 1>
GEMINI_LOCATION=global
GEMINI_MODEL=gemini-3.1-pro-preview
GOOGLE_APPLICATION_CREDENTIALS=/root/secrets/gemini-reviewer-sa.json
GEMINI_LEDGER_PATH=docs/development/gemini-costs.csv
```
(`GEMINI_LOCATION`, `GEMINI_MODEL`, `GEMINI_LEDGER_PATH` already default correctly in
`Settings`; setting them here just makes the box explicit.)

## 7. Smoke test the client build
```bash
uv run python -c "from libs.core.config import get_settings; \
from libs.llm.gemini.client import build_gemini_client; \
build_gemini_client(get_settings()); print('vertex ok')"
```
Expect `vertex ok`. A `ValueError` about `GEMINI_PROJECT` / `GOOGLE_APPLICATION_CREDENTIALS`
means step 6 is incomplete; an auth error means the key/role (step 4) is wrong.

## 8. Smoke test a real review (confirms the nested-schema path)
Run one real `gemini_review` call (via the MCP tool from a Claude-Code session, or a short
inline `asyncio.run` of `libs.llm.gemini.review.gemini_review`) on a tiny doc. Confirm:
- `resp.parsed` returns a typed `ReviewResult` for the NESTED schema (`list[Finding]` +
  `Literal`s). If Vertex 400s INVALID_ARGUMENT on the schema, switch
  `build_generate_config` to `response_json_schema=ReviewResult.model_json_schema()` (the
  documented fallback comment is already in the code).
- A row appears in `docs/development/gemini-costs.csv`.

## 9. (Optional) run the quality eval
With creds set, the opt-in golden-set eval runs:
```bash
uv run pytest tests/libs/llm/gemini/test_reviewer_quality.py -m gemini_eval -q
```
It hits real Gemini + a Gemini-Flash G-Eval judge (bills the Flash tier). NOT a CI gate.

## 10. Approve the MCP server once
Claude Code auto-discovers the repo-root `.mcp.json` and shows `gemini-reviewer` as
`⏸ Pending approval` in `claude mcp list`. Approve it once so the `gemini_review` tool
becomes callable in dev sessions.

---
When all of the above is done and the smoke tests pass, **delete this file** — the standing
config lives in `.env` + the SA key on disk, and the technical reference is
`docs/system/libs/llm/gemini.md`.
