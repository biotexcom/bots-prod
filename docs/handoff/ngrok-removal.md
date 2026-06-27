# Hand-off — ngrok-removal

> Cross-session hand-off for the `ngrok-removal` phase. A fresh `/clear`'d session
> reads THIS file first, then acts. Updated + committed at the end of every cycle
> step; deleted at Post-work. Backlog row: `.claude/rules/development-plan.md`
> → call_bot. This file is freely editable + auto-committed (no asking).

## Progress
- [x] Design     → 9c0a0b0b   (design doc + de-ngrok of `.claude/rules/main.md` & `dev-setup.md`)
- [ ] Plan
- [ ] Execute
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → call_bot
- Details (all nuances, LOCKED decisions): `docs/plans/2026-06-27-ngrok-removal-design.md`

## NEXT — Plan
`superpowers:writing-plans` (main context, subagents FORBIDDEN) → `docs/plans/2026-06-27-ngrok-removal.md` (TDD steps + the «Read before executing» skill audit trail). This is deletion-only — the skill checklist is mostly SKIP (no migration, no handlers, no i18n, no telegram-features beyond removing a tunnel); state the one-line proof per skill.

## WHAT IT IS (LOCKED — do not re-litigate)
ngrok is already functionally inert: the dev/LAB server serves the Telegram webhook via `46-62-224-67.sslip.io` + Caddy (auto Let's Encrypt), and the ngrok env vars are blank in `.env.test`. This phase deletes the leftover code/config/dependency. **ZERO runtime behaviour change on dev or prod.** Dev domain stays `sslip.io` (no DuckDNS — separate 10-min task only if the server IP ever changes).

## READ FIRST (main context)
- `CLAUDE.md`
- `.claude/rules/development-plan.md`
- `docs/plans/2026-06-27-ngrok-removal-design.md` (the design — full scope)
- `.claude/rules/main.md` (boot/shutdown order — the blocks being removed)
- `tests/test_main_webhook.py` (the tests being trimmed)

## SCOPE of the code commit (verify line numbers in code, do not trust blindly)
- Delete `call_bot/ngrok_tunnel.py`.
- `main.py`: remove the `start_tunnel` block (~306-314) + the `stop_tunnel` block (~382-388); collapse the webhook URL to `settings.domain` (~316-321); drop the `use_ngrok` param from `_resolve_webhook_ip` (~148-158) → body becomes `return getattr(settings, "telegram_webhook_ip", "") or None`.
- `libs/config.py`: remove `ngrok_auth_token` / `ngrok_domain` (25-27) + the `# ngrok dev tunnel` comment.
- `pyproject.toml`: drop `pyngrok>=6.2.0` (46) + run `uv lock`.
- `tests/test_main_webhook.py`: drop `use_ngrok=` from the 3 `_resolve_webhook_ip` tests; delete `test_resolve_webhook_ip_ngrok_forces_none`.
- Run `pytest tests/call_bot/ tests/libs/ tests/potential/` + `tests/test_main_webhook.py`.

## OUT OF SCOPE / manual (NOT in the code commit)
- `.env.test` ngrok lines (`CALL__NGROK_AUTH_TOKEN` / `CALL__NGROK_DOMAIN` / the comment) are gitignored → hand-edit on laptop AND the LAB server. Prod `.env` already has no ngrok vars.
- Unitalk `CALL_END_TEST` webhook → `https://46-62-224-67.sslip.io/webhook/unitalk` = owner dashboard action (prod `CALL_END` untouched).
- The stale ngrok wording in `.claude/rules/main.md` + `dev-setup.md` was ALREADY removed in 9c0a0b0b.

## GOTCHAS
- Dev already works without ngrok — there is no behaviour to preserve, only dead code to drop.
- `.env.test` has no `TELEGRAM_WEBHOOK_IP` → dev keeps `webhook_ip=None` (DNS path). Prod `.env` keeps the IP pin `3.66.137.254` → the simplified `_resolve_webhook_ip` MUST still return it for prod.

## NOT in this phase
No DuckDNS move. No deploy master→main. Context: branch master; design committed 9c0a0b0b.
