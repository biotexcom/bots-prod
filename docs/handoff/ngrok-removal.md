# Hand-off — ngrok-removal

> Cross-session hand-off for the `ngrok-removal` phase. A fresh `/clear`'d session
> reads THIS file first, then acts. Updated + committed at the end of every cycle
> step; deleted at Post-work. Backlog row: `.claude/rules/development-plan.md`
> → call_bot. This file is freely editable + auto-committed (no asking).

## Progress
- [x] Design     → 9c0a0b0b   (design doc + de-ngrok of `.claude/rules/main.md` & `dev-setup.md`)
- [x] Plan       → c4716d97   (TDD plan + «Read before executing» skill audit trail)
- [ ] Execute
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → call_bot
- Design (all nuances, LOCKED decisions): `docs/plans/2026-06-27-ngrok-removal-design.md`
- Plan (TDD steps, exact edits): `docs/plans/2026-06-27-ngrok-removal.md`

## NEXT — Execute
`superpowers:executing-plans` (main context, subagents FORBIDDEN) → execute
`docs/plans/2026-06-27-ngrok-removal.md` task by task (6 tasks, each with exact edits + expected command output). **Do NOT `git commit` the code between tasks** — the design mandates ONE cleanup commit, which lands at Post-work `/commit`. Accumulate working-tree changes only. At the end, tick Execute in this file + commit the hand-off (pre-authorized), set `NEXT:` to Post-work.

## WHAT IT IS (LOCKED — do not re-litigate)
ngrok is already functionally inert: dev/LAB serves the Telegram webhook via `46-62-224-67.sslip.io` + Caddy (auto Let's Encrypt), and the ngrok env vars are blank in `.env.test`. This phase deletes the leftover code/config/dependency. **ZERO runtime behaviour change on dev or prod.** Dev domain stays `sslip.io` (no DuckDNS — separate 10-min task only if the server IP ever changes).

## READ FIRST (main context)
- `docs/plans/2026-06-27-ngrok-removal.md` (the plan — exact task-by-task edits + verification commands)
- `docs/plans/2026-06-27-ngrok-removal-design.md` (the design — full scope + LOCKED decisions)
- `.claude/rules/development-plan.md` (Execute step rules + Post-work order)

## SCOPE of the code change (all line numbers VERIFIED in code during Plan)
Six tasks in the plan; summary:
- T1 — trim `tests/test_main_webhook.py`: drop `use_ngrok=` from 3 `_resolve_webhook_ip` tests, delete `test_resolve_webhook_ip_ngrok_forces_none` (RED).
- T2 — `main.py`: simplify `_resolve_webhook_ip` (drop `use_ngrok` param → body `getattr(settings, "telegram_webhook_ip", "") or None`); delete startup `start_tunnel` block (306–314); collapse webhook URL to `f"https://{settings.domain}/webhook/telegram"` (316–321); delete shutdown `stop_tunnel` block (382–388) (GREEN).
- T3 — delete `call_bot/ngrok_tunnel.py`.
- T4 — `libs/config.py`: remove `# ngrok dev tunnel` comment + `ngrok_auth_token`/`ngrok_domain` (25–27).
- T5 — `pyproject.toml`: drop `pyngrok>=6.2.0` (46) + `uv lock`.
- T6 — full suite (`tests/call_bot/ tests/libs/ tests/potential/ tests/test_main_webhook.py`) + smoke import + hand-off.

## GOTCHAS
- Prod `.env` keeps the IP pin `3.66.137.254` → the simplified `_resolve_webhook_ip` MUST still return it for prod. Dev (`.env.test`) has no `TELEGRAM_WEBHOOK_IP` → `None` (DNS path). The unchanged resilience/IP tests lock this.
- `main.py` ngrok imports are LAZY (inside the deleted blocks) → deleting `ngrok_tunnel.py` never breaks `import main`; still remove all `main.py` refs (T2) before deleting the module (T3) and config fields (T4).
- `settings.call.webhook_port` becomes orphaned (only the deleted `start_tunnel` call used it, plus a default-value assertion `test_config.py:134`). LOCKED design lists only the two ngrok fields → `webhook_port` is KEPT here on purpose; if Post-work `/audit` flags it, that session decides.
- No `docs/<project>/` spec pair (infra/dev-tooling, no manager feature) — design §"Specs". No `logging-events.md` edit (grep confirmed the deleted log events were never registered).

## OUT OF SCOPE / manual (NOT in the code commit)
- `.env.test` ngrok lines (`CALL__NGROK_AUTH_TOKEN` / `CALL__NGROK_DOMAIN` / comment) are gitignored → hand-edit on laptop AND LAB server. Prod `.env` already has no ngrok vars.
- Unitalk `CALL_END_TEST` webhook → `https://46-62-224-67.sslip.io/webhook/unitalk` = owner dashboard action (prod `CALL_END` untouched).
- The stale ngrok wording in `.claude/rules/main.md` + `dev-setup.md` was ALREADY removed in 9c0a0b0b.

## NOT in this phase
No DuckDNS move. No deploy master→main. Context: branch master; design 9c0a0b0b, plan c4716d97.
