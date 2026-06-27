# Hand-off — ngrok-removal

> Cross-session hand-off for the `ngrok-removal` phase. A fresh `/clear`'d session
> reads THIS file first, then acts. Updated + committed at the end of every cycle
> step; deleted at Post-work. Backlog row: `.claude/rules/development-plan.md`
> → call_bot. This file is freely editable + auto-committed (no asking).

## Progress
- [x] Design     → 9c0a0b0b   (design doc + de-ngrok of `.claude/rules/main.md` & `dev-setup.md`)
- [x] Plan       → c4716d97   (TDD plan + «Read before executing» skill audit trail)
- [x] Execute    → a888eaba (6 tasks done; code accumulated in working tree — NOT committed; single cleanup commit lands at Post-work `/commit`)
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → call_bot
- Design (all nuances, LOCKED decisions): `docs/plans/2026-06-27-ngrok-removal-design.md`
- Plan (TDD steps, exact edits): `docs/plans/2026-06-27-ngrok-removal.md`

## NEXT — Post-work
Clean session (`/clear` first). Run the post-work chain in STRICT order, no skip / no reorder / no parallel (`.claude/rules/development-plan.md` §Post-work):
`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` (subagents allowed ONLY here) → `/commit`.
The **single cleanup commit** for ALL the code changes lands at the final `/commit` step (design §6 — ONE commit). Fix every finding from each step before proceeding. At the very end, per §"Phase completion": DELETE this hand-off file AND the phase's backlog row in `.claude/rules/development-plan.md` (no next phase to seed — see below).

## WHAT IT IS (LOCKED — do not re-litigate)
ngrok was already functionally inert: dev/LAB serves the Telegram webhook via `46-62-224-67.sslip.io` + Caddy (auto Let's Encrypt), and the ngrok env vars were blank in `.env.test`. This phase DELETED the leftover code/config/dependency. **ZERO runtime behaviour change on dev or prod** — confirmed by the unchanged resilience/IP tests staying green. Dev domain stays `sslip.io` (no DuckDNS — separate 10-min task only if the server IP ever changes).

## DONE in Execute — working-tree changes awaiting the Post-work commit
All 6 plan tasks executed; full suite green (`4824 passed, 1 xfailed` — the xfail is pre-existing/unrelated), `import main` OK. `git status` (NOT committed):
- `tests/test_main_webhook.py` — dropped `use_ngrok=` from the 3 `_resolve_webhook_ip` tests, deleted `test_resolve_webhook_ip_ngrok_forces_none` (T1, RED→GREEN).
- `main.py` — `_resolve_webhook_ip(settings)` (no `use_ngrok`, body `getattr(settings,"telegram_webhook_ip","") or None`); deleted the `start_tunnel` startup block; collapsed the webhook URL to `f"https://{settings.domain}/webhook/telegram"`; deleted the `stop_tunnel` shutdown block (T2). `grep ngrok main.py` → CLEAN.
- `call_bot/ngrok_tunnel.py` — deleted via `git rm` (staged) (T3).
- `libs/config.py` — removed the `# ngrok dev tunnel` comment + `ngrok_auth_token`/`ngrok_domain` fields (T4).
- `pyproject.toml` — dropped `pyngrok>=6.2.0`; `uv lock` regenerated (`uv.lock`, removed pyngrok v7.5.0; lock count 0) (T5).
- Source-wide `grep -rniE "pyngrok|ngrok"` (excl. `.venv/` + `docs/plans/`) → no references.

## READ FIRST (Post-work, main context)
- `.claude/rules/development-plan.md` §Post-work (the strict 5-step order + rules) — READ END TO END first.
- `docs/plans/2026-06-27-ngrok-removal.md` (the plan — what was built, Self-Review at the bottom).
- `docs/plans/2026-06-27-ngrok-removal-design.md` (the design — LOCKED decisions + full scope).

## GOTCHAS (for the audit/review steps)
- Prod `.env` keeps the IP pin `3.66.137.254` → the simplified `_resolve_webhook_ip` STILL returns it for prod; dev (`.env.test`) has no `TELEGRAM_WEBHOOK_IP` → `None` (DNS path). The unchanged resilience/IP tests lock this — do NOT "fix" them.
- `settings.call.webhook_port` (libs/config.py) is now ORPHANED (its only user was the deleted `start_tunnel` call; a default-value assertion remains at `tests/libs/test_config.py:134`). LOCKED design KEPT it on purpose (generic harmless default, not ngrok-specific). If `/audit` flags it as dead code, THIS Post-work session decides whether to remove it — it was deliberately out of scope for Execute.
- The `1 xfailed` in the suite is a pre-existing tracked bug (testing.md §22), NOT introduced here.
- No `logging-events.md` edit (grep confirmed the deleted log events `ngrok_tunnel_started`/`ngrok_tunnel_stopped`/`unitalk_webhook_url` were never registered).
- No `docs/<project>/` spec pair (infra/dev-tooling, no manager feature — design §"Specs"). The `.claude/rules/main.md` + `dev-setup.md` de-ngrok wording was ALREADY done in design commit 9c0a0b0b. So Execute did NO spec work — correct.

## OUT OF SCOPE / manual (NOT in the code commit)
- `.env.test` ngrok lines (`CALL__NGROK_AUTH_TOKEN` / `CALL__NGROK_DOMAIN` / comment) are gitignored → hand-edit on laptop AND LAB server. Prod `.env` already has no ngrok vars.
- Unitalk `CALL_END_TEST` webhook → `https://46-62-224-67.sslip.io/webhook/unitalk` = owner dashboard action (prod `CALL_END` untouched).

## NOT in this phase / after Post-work
No DuckDNS move. No deploy master→main. NO next/continuation phase for ngrok-removal → at Post-work, after `/commit`, create NO new hand-off; just delete this file + the backlog row. Context: branch master; design 9c0a0b0b, plan c4716d97/d9756127.
