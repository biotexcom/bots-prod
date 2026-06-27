# Hand-off — medtrack/LAB2c (dev parity + disk hygiene)

> Cross-session hand-off for the `LAB2c` phase. A fresh `/clear`'d session reads
> THIS file first, then acts. Updated + committed at the end of every cycle step;
> deleted at Post-work. Backlog row: `.claude/rules/development-plan.md` → ###
> medtrack. This file is freely editable + auto-committed (no asking).

## Progress
- [x] Design     → 68e0b986
- [x] Plan       → d660976e
- [ ] Execute
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → ### medtrack (READ the whole file per its mandate)
- Design (LOCKED decisions, 3 parts, gotchas): `docs/plans/2026-06-27-lab2c-dev-parity-design.md`
- Plan (TDD steps, 6 tasks, skill audit trail): `docs/plans/2026-06-27-lab2c-dev-parity.md`

## NEXT — Execute
`superpowers:executing-plans` (or `superpowers:subagent-driven-development`) → work
`docs/plans/2026-06-27-lab2c-dev-parity.md` TASK BY TASK in main context (subagents
allowed ONLY via subagent-driven-development; otherwise FORBIDDEN). The plan is
self-contained: 6 tasks, each TDD with exact files / code / commands / commit. Run
the green gate after Task 6: `pytest tests/call_bot/ tests/libs/ tests/potential/
tests/lab/ -q`. INFRA only → NO new manager behaviour, NO new RU/UZ strings.

## TASK MAP (full detail in the plan)
1. **Sweep → all types** — rename `lab_video_sweep.py`→`lab_orphan_sweep.py`; `prune_orphan_files` prunes EVERY file type (drop `_VIDEO_SUFFIXES`); `to_thread` the scan.
2. **Configurable sweep root** — add `Settings.lab.bot_api_work_dir` (prod `/var/lib/telegram-bot-api`); rename ScheduledJob `lab-orphan-sweep`; rewire `scheduled_jobs.py`.
3. **Remove the `video_enabled` gate** — service branch + `__slots__`/ctor param + `video_needs_local_server()` template + provider wiring + test plumbing; delete `test_video_disabled_replies_without_queue`. Video path then ALWAYS runs.
4. **Delete the server copy on the photo/PDF path** — `get_file`-first photo branch captures the absolute `file_path`; unify `local_video`→`local_file`; `finally` unlinks it. Harness gains a cloud-shaped `bot.get_file` default.
5. **`compose.dev.yaml` + env + runbook** — one `telegram-bot-api --local` container (Variant A), identical-path bind mount, host uid, `127.0.0.1:8081`; `.env.test`/`.env.example` keys; `scripts/dev_local_bot_api.md` (logOut + path verify + fallback).
6. **FINAL spec sync** — `docs/lab/system/intake.md` (dev parity + universal cleanup + configurable root), `docs/lab/system/logging-events.md` (rename sweep events, drop `video_disabled`), `docs/lab/intake.md` (remove the dead «Video needs the local server» string).

## READ FIRST (main context, no subagents — they summarize)
- `CLAUDE.md` + `.claude/rules/development-plan.md` (LAB2c row under ### medtrack; read whole file)
- `docs/plans/2026-06-27-lab2c-dev-parity.md` (the PLAN — execute this) + its design parent
- `.claude/rules/testing.md` (xdist `loadgroup`, session-loop trap, fakeredis, `MockTelegramBot`)
- `.claude/rules/timezone.md` (the sweep uses `now_tashkent()`)
- The plan already embeds the skill audit trail — no re-read needed for Execute.

## GOTCHAS (verified in code during Plan)
- `.env.test` is GITIGNORED → never committed; owner fills `TELEGRAM_API_ID/HASH` + `TG_BOT_API_DIR` + `HOST_UID/GID` locally. `.env.example` (tracked) documents the keys, no secrets.
- Photo E2E tests (`accept`/`foreign`/`error`) do NOT mock `get_file`; Task 4 adds the photo-path `get_file` call → MUST add the cloud-shaped `bot.get_file` default to BOTH `tests/lab/services/conftest.py` AND `tests/lab/e2e/test_intake_flow.py::_harness` (relative `file_path` → `local_file` stays `None` → existing tests unaffected). Video tests already mock `get_file` with an absolute path.
- Sweep rename touches FOUR non-obvious sites beyond the module: `scheduled_jobs.py`, `tests/test_scheduled_jobs.py`, `tests/lab/test_logging_events.py`, `docs/lab/system/logging-events.md`. Lab is NOT in prod → renaming the logged events is safe, but update the registry + drift-lock in the same commit.
- `is_local` getFile returns an ABSOLUTE on-disk PATH — the container path and the host path MUST be identical (`${TG_BOT_API_DIR}:${TG_BOT_API_DIR}` + `--dir`). A mismatch = file-not-found → every intake parks. Verify with a REAL video before closing (runbook §4).
- The server NEVER auto-deletes; cleanup is entirely ours — fast path (`finally` unlink, now incl. photo/PDF) + the orphan sweep safety net.
- Test-infra: in modules with `pytestmark = asyncio(loop_scope="session")`, do NOT add a per-test `@pytest.mark.asyncio` (→ "Future attached to a different loop").
- Mock parity: `logOut` is an ops `curl`, not a handler → no `tests/mock_server/` route; no new production `bot.<method>` is introduced (the `is_local` + `get_file`/`download` surface already shipped in LAB2b). State so in Post-work.
- The `bot.download(file, ...)` change passes the `File` object (not `file_id`) to skip a second `get_file`; works in both local + cloud mode.

## NOT in this phase
LAB2d (УЗИ slotting brain: operator prompt + `apply_slotting` + `record_analysis is_ultrasound`), Tier-B, Level-A presentation. No deploy master→main. Context: branch master; LAB2b shipped + post-worked, NOT deployed; the whole bot already routes through the local Bot API server in PROD — LAB2c brings DEV to parity.
