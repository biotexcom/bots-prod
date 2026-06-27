# Phase: ngrok full removal — design (2026-06-27)

## Goal
Delete the now-dead ngrok dev-tunnel code path. The LAB/dev server (2026-06-27)
replaced ngrok with a stable public domain `46-62-224-67.sslip.io`
(sslip.io wildcard DNS → server IP → Caddy reverse-proxy → `localhost:8080`,
auto Let's Encrypt HTTPS). ngrok is already **functionally inert**: both
`CALL__NGROK_AUTH_TOKEN` and `CALL__NGROK_DOMAIN` are blank in `.env.test`, so the
tunnel never starts and dev already serves the webhook from `settings.domain`.
This phase removes the leftover code, config fields, dependency, and env vars.

## Decision: domain stays `46-62-224-67.sslip.io` (LOCKED)
No move to a prettier DuckDNS name. sslip.io is a dev-only address seen by
Telegram and Unitalk only; valid HTTPS works identically to a named domain. The
only thing DuckDNS would buy is survival across a server-IP change — not planned;
if it ever happens, switching to DuckDNS is a separate 10-minute task. YAGNI.

## Behaviour change: NONE
Dev already runs without ngrok. Confirmed:
- `.env.test`: `DEBUG=True`, `DOMAIN=46-62-224-67.sslip.io`, no `TELEGRAM_WEBHOOK_IP`,
  ngrok vars blank → `use_ngrok` evaluates falsy today → webhook URL is already
  `https://46-62-224-67.sslip.io/webhook/telegram`, IP pin already `None`.
- `.env` (prod): `DEBUG=False`, `DOMAIN=bots-prod.duckdns.org`,
  `TELEGRAM_WEBHOOK_IP=3.66.137.254` → prod path unchanged.

This is a pure code/config cleanup. No runtime behaviour shifts on either box.

## Scope — files to change (code, one commit)

### 1. Delete `call_bot/ngrok_tunnel.py`
Entire module (`start_tunnel` / `stop_tunnel`). No other importer after step 2.

### 2. `main.py`
- **Startup (lines 306–314):** delete the `if settings.debug and
  settings.call.ngrok_auth_token:` block that calls `start_tunnel`.
- **Webhook URL (lines 316–321):** collapse to the single prod/dev path:
  ```python
  webhook_url = f"https://{settings.domain}/webhook/telegram"
  webhook_ip = _resolve_webhook_ip(settings)
  ```
  Drop the `use_ngrok` / `domain` locals and the stale comment.
- **`_resolve_webhook_ip` (lines 148–158):** drop the `use_ngrok` keyword param;
  body becomes `return getattr(settings, "telegram_webhook_ip", "") or None`.
  Update the docstring (remove the "Dev/ngrok → always None" sentence — now the
  function is simply "pin the webhook IP in prod, None elsewhere"). The
  empty-string-and-missing-attr fallbacks still cover dev (no `TELEGRAM_WEBHOOK_IP`
  in `.env.test` → `None`).
- **Shutdown (lines 382–388):** delete the `stop_tunnel` block.

### 3. `libs/config.py`
Remove the `# ngrok dev tunnel` comment and both fields (`ngrok_auth_token`,
`ngrok_domain`, lines 25–27) from the call-bot config class.

### 4. `pyproject.toml`
Remove `"pyngrok>=6.2.0"` (line 46). Run `uv lock` to drop it from `uv.lock`.

### 5. `tests/test_main_webhook.py`
- `test_resolve_webhook_ip_prod_returns_pin` / `_empty_returns_none` /
  `_missing_attr_falls_back_to_none`: drop the `use_ngrok=...` argument.
- Delete `test_resolve_webhook_ip_ngrok_forces_none` (the branch no longer exists).
- The `set_webhook` / resilience tests are unaffected.

### 6. Run the suite + one clean commit
`uv run pytest tests/call_bot/ tests/libs/ tests/potential/` (plus
`tests/test_main_webhook.py`). Commit as a single cleanup commit.

## Out of scope / manual (NOT in the code commit)

### A. `.env.test` ngrok lines — manual, per machine (gitignored)
Remove `# ngrok dev tunnel` + `CALL__NGROK_AUTH_TOKEN=` + `CALL__NGROK_DOMAIN=`
from `.env.test` on **both** the laptop and the LAB server. `.env` files are
gitignored, so this is a hand edit on each box, not part of the commit. Prod
`.env` already has no ngrok vars — nothing to do there.

### B. Unitalk dashboard — manual (owner)
Switch ONLY the `CALL_END_TEST` webhook target to
`https://46-62-224-67.sslip.io/webhook/unitalk` (keep the `X-Webhook-Secret`).
Leave `CALL_END` (prod) untouched. Done in `my.unitalk.cloud → api-automation`.
(Tracked separately; not blocked by this code phase.)

### C. Stale `.claude/rules/` docs — DONE 2026-06-27 (owner-authorized)
Editing `.claude/rules/*.md` is normally forbidden by `CLAUDE.md`; the owner gave
explicit one-off permission, so the stale ngrok wording was removed in the design
commit:
- `.claude/rules/main.md` — dropped `start_tunnel` from the dev boot step, removed
  the `stop_tunnel` shutdown step (renumbered), and rewrote "Dev uses ngrok for
  webhook delivery" → public HTTPS domain (sslip.io + Caddy).
- `.claude/rules/dev-setup.md` — replaced the ngrok prerequisite / tunnel
  auto-start / env / webhook-endpoint wording with the `DOMAIN` + Caddy flow.

Old `docs/plans/*.md` ngrok mentions are frozen historical records — leave as-is.

## Risks
- **Low.** Pure deletion of an already-inert path; no behaviour change. The only
  way to break dev is to forget that `settings.domain` must be a real public
  HTTPS host — which it already is on the server (verified: webhook registers and
  Telegram accepts it).

## Specs
No manager-facing feature here (infra/dev-tooling only) → no `docs/<project>/`
spec pair. The doc updates that WOULD apply (`dev-setup.md`) live under
`.claude/rules/` and are owner-only (item C).
