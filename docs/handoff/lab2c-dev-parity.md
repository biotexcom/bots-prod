# Hand-off — medtrack/LAB2c (dev parity + disk hygiene)

> Cross-session hand-off for the `LAB2c` phase. A fresh `/clear`'d session reads
> THIS file first, then acts. Updated + committed at the end of every cycle step;
> deleted at Post-work. Backlog row: `.claude/rules/development-plan.md` → ###
> medtrack. This file is freely editable + auto-committed (no asking).

## Progress
- [x] Design     → 68e0b986
- [ ] Plan
- [ ] Execute
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → ### medtrack (READ the whole file per its mandate)
- Details (LOCKED decisions, 3 parts, gotchas): `docs/plans/2026-06-27-lab2c-dev-parity-design.md`

## NEXT — Plan
`superpowers:writing-plans` (FRESH session, main context, subagents FORBIDDEN) → `docs/plans/2026-06-27-lab2c-dev-parity.md`: TDD step plan + the «Read before executing» skill audit trail (skills READ + one-line why; skills SKIPPED + one-line proof); FINAL task refreshes `docs/lab/system/intake.md`. INFRA only → NO manager skill spec, NO new RU/UZ strings.

## READ FIRST (main context, no subagents — they summarize)
- `CLAUDE.md`
- `.claude/rules/development-plan.md` (LAB2c row under ### medtrack; read whole file)
- `docs/plans/2026-06-27-lab2c-dev-parity-design.md` (the design — 3 parts)
- `.claude/rules/dev-setup.md` (context only — FORBIDDEN to edit, it's a rules file)
- `.claude/rules/timezone.md` (the sweep uses business time)
- Skill checklist (decide relevant/skip, write the audit trail): `docker-patterns` (new `compose.dev.yaml` + telegram-bot-api container), `docker-networking-images` (local Bot API service + healthcheck + volume), `async-python-patterns` (the generalized file sweep / unlink); skim the rest, SKIP each with a one-line proof.

## WHAT IT IS — 3 LOCKED parts (do not re-litigate)
1. **Remove the LAB2b dev video gate entirely («нафиг»):** the `video_enabled` flag + its branch + template line + its test. In dev, video intake then behaves exactly like prod.
2. **Run a local `telegram-bot-api` container in dev like prod — Variant A:** ONE telegram-bot-api container beside the host uvicorn+ngrok. Add `compose.dev.yaml`. Env `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` + `LAB__BOT_API_BASE_URL=http://localhost:8081`. The dev bot must be `logOut`-ed from the cloud Bot API once before it can use the local server. Use a FOLDER-TO-FOLDER bind mount with an IDENTICAL path inside the container and on the host, so the `is_local` getFile on-disk paths resolve from the bot process.
3. **Disk hygiene — delete EVERY downloaded file regardless of type, dev AND prod:** the local Bot API server downloads every file to the shared volume and NEVER auto-deletes (today only video is cleaned). Generalize: (a) the per-file path deletes the SERVER copy for photo/PDF too (not just /tmp scratch + video); (b) the orphan SWEEP prunes ALL suffixes under the server work dir, not just `_VIDEO_SUFFIXES`. Safe — the DB stores file_id → getFile re-fetches if ever needed.

## KEY FILES (verify in code, don't trust this list blindly)
- `lab/services/lab_video_sweep.py` — generalize `_VIDEO_SUFFIXES` → all types; keep now_ts/max_age_s orphan logic + the OSError-logging unlink from LAB2b post-work.
- `lab/services/lab_intake_service.py` — drop the `video_enabled` dev branch; unlink the server copy on the photo/PDF path too.
- `libs/config.py` — `lab.bot_api_base_url`; add `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` if missing.
- `libs/providers/infra.py` — `bot()` already does `TelegramAPIServer.from_base(base_url, is_local=True)`; verify dev wiring.
- `compose.yaml` (prod, reference) → new `compose.dev.yaml` (dev local Bot API service).
- the `video_enabled` template line + its test (grep `video_enabled`).
- `docs/lab/system/intake.md` — update the file-lifecycle section (system spec).

## SPEC SYNC
INFRA only — NO manager-facing behaviour, NO new RU/UZ strings → NO manager skill spec. Update the SYSTEM doc only (`docs/lab/system/intake.md`: file-lifecycle + a dev local-server parity note). Do NOT touch `CLAUDE.md` / `.claude/rules/*`.

## GOTCHAS
- Local Bot API requires the bot logged OUT of the cloud API first (`logOut`); one-time ops step, dev bot is separate from prod. Note it in the plan — it is NOT a handler.
- `is_local` getFile returns an on-disk PATH — the telegram-bot-api container path and the bot-process path MUST be identical (folder-to-folder mount). A path mismatch = file-not-found.
- The server NEVER auto-deletes; cleanup is entirely ours (part 3).
- The sweep uses business time — source now/today from `libs/common/timezone.py` (`now_tashkent`/`business_today`), never a naive clock or inline `ZoneInfo` (`timezone.md`).
- Test-infra: in modules with `pytestmark = asyncio(loop_scope="session")`, do NOT add a per-test `@pytest.mark.asyncio` — it overrides the session loop → "Future attached to a different loop" at the session-scoped db_pool.
- Mock parity: `logOut` is an ops action, not in the bot's handler path → no mock-server route needed; confirm and state so.

## NOT in this phase
LAB2d (video→slot brain), Tier-B, Level-A presentation. No deploy master→main. Context: branch master; LAB2b shipped + post-worked, NOT deployed; the whole bot already routes through the local Bot API server in PROD — LAB2c brings DEV to parity.
