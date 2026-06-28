# Hand-off — medtrack/LAB2c (dev parity + disk hygiene)

> Cross-session hand-off for the `LAB2c` phase. A fresh `/clear`'d session reads
> THIS file first, then acts. Updated + committed at the end of every cycle step;
> deleted at Post-work. Backlog row: `.claude/rules/development-plan.md` → ###
> medtrack. This file is freely editable + auto-committed (no asking).

## Progress
- [x] Design     → 68e0b986
- [x] Plan       → d660976e
- [x] Execute    → 10882090..18322186 (6 commits, one per task; green gate PASSED 4973 passed, 1 xfailed)
- [ ] Post-work
- Backlog: `.claude/rules/development-plan.md` → ### medtrack (READ the whole file per its mandate)
- Design (LOCKED decisions, 3 parts, gotchas): `docs/plans/2026-06-27-lab2c-dev-parity-design.md`
- Plan (TDD steps, 6 tasks, skill audit trail): `docs/plans/2026-06-27-lab2c-dev-parity.md`

## NEXT — Post-work
Clean session. `.claude/rules/development-plan.md` § Post-work — STRICTLY SEQUENTIAL,
no skip / reorder / parallel:
1. `/lint` — ruff + mypy + PyCharm diagnostics. Fix all. Main context.
2. `/test-quality` — hypothesis + manual mutation. Main context.
3. `/audit` — complexity, dead code, security, typing, error handling. Main context.
4. `/pr-review-toolkit:review-pr` — **subagents REQUIRED (the ONLY step that allows them)**; one pass each over `main..HEAD`. If subagents are unavailable, SKIP + report (do NOT self-review in one context). Fix every finding.
5. `/commit`.
Then PHASE COMPLETION (mandatory): DELETE this hand-off file AND the LAB2c backlog
row in `.claude/rules/development-plan.md`; SEED the next phase's hand-off
(`docs/handoff/lab2d-uzi-slotting-brain.md`) from `docs/plans/2026-06-27-lab2d-uzi-slotting-brain-design.md`
+ its backlog row (pointers + `NEXT: Plan` only — its Design is done, Plan is the first undone stage).

## WHAT SHIPPED (Execute — all 6 tasks, green)
1. **Sweep → all types** (10882090) — `lab_video_sweep.py`→`lab_orphan_sweep.py`; `prune_orphan_files` prunes EVERY type; `to_thread` scan; events `lab_orphan_sweep_started/completed/unlink_failed`; drift-lock `tests/lab/test_logging_events.py` updated.
2. **Configurable sweep root** (8f743c54) — `Settings.lab.bot_api_work_dir` (prod `/var/lib/telegram-bot-api`); ScheduledJob `lab-orphan-sweep`; `scheduled_jobs.py` rewired; `tests/lab/services/test_config_lab.py`.
3. **Remove `video_enabled` gate** (e7bbdfa2) — gate branch + `__slots__`/ctor + `video_needs_local_server()` template + provider arg + all test plumbing gone; `test_video_disabled_replies_without_queue` deleted; template test converted to `test_video_needs_local_server_removed`. Video path ALWAYS runs.
4. **Delete server copy on photo/PDF** (72555fa8) — `get_file`-first photo branch captures absolute `file_path`; `local_video`→`local_file`; unified `finally` unlink; `bot.download(file,…)` passes the `File`; cloud-shaped `bot.get_file` default added to conftest + e2e `_harness`; `test_photo_server_copy_deleted`.
5. **Dev local server** (f554bd77) — `deployment/compose.dev.yaml` (Variant A, `--dir` identical-path bind, host uid, `127.0.0.1:8081`, validated `docker compose config` exit 0); `.env.example` keys; `scripts/dev_local_bot_api.md` runbook; `.env.test` keys appended (gitignored, not committed).
6. **Spec sync** (18322186) — `docs/lab/system/intake.md` (dev parity + universal cleanup + configurable root), `docs/lab/system/logging-events.md` (sweep events renamed, `video_disabled` dropped), `docs/lab/intake.md` (dead «Video needs the local server» row removed), drift-lock doc assertions updated.

## READ FIRST (Post-work, main context)
- `CLAUDE.md` § Pre-deploy gate + Phase rules; `.claude/rules/development-plan.md` § Post-work (read whole file per its mandate).
- The plan/design (above) for context on what changed.

## GOTCHAS for Post-work
- Two minor, deliberate plan deviations to mention if review flags them: (a) the sweep-event **drift-lock** `tests/lab/test_logging_events.py` was updated alongside the doc rename (handoff GOTCHA "registry + drift-lock in same commit" — the plan under-specified the step); (b) the **template test** `test_video_needs_local_server_has_both_languages` was converted to a `*_removed` hasattr guard (mirrors the existing `test_send_photo_not_video_removed`) rather than silently deleted.
- **ngrok is gone** (`.claude/rules/dev-setup.md`): the plan's Task 5 text said "+ngrok", but the runbook/compose were written for the REAL webhook path (public sslip.io domain → Caddy → host uvicorn). Do NOT reintroduce ngrok wording.
- Mock parity: `logOut` is an ops `curl`, NOT a handler → no `tests/mock_server/` route; **no new production `bot.<method>` introduced** (the `is_local` + `get_file`/`download` surface shipped in LAB2b). State this in the audit/review.
- `.env.test` is GITIGNORED → its LAB2c keys are NOT committed; owner fills `TELEGRAM_API_ID/HASH` + `TG_BOT_API_DIR` + `HOST_UID/GID` locally. `.env.example` (tracked) documents them, no secrets.
- INFRA-only phase: NO new manager behaviour, NO new RU/UZ strings (only a dead string was removed). Spec pair already finalized in Task 6.
- Green gate already passed: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/lab/ -q` → 4973 passed, 1 xfailed (pre-existing bug-tracking marker, under the cap of 5).

## NOT in this phase
LAB2d (УЗИ slotting brain: operator prompt + `apply_slotting` + `record_analysis is_ultrasound`), Tier-B, Level-A presentation. No deploy master→main. Context: branch master; LAB2b shipped + post-worked, NOT deployed; the whole bot already routes through the local Bot API server in PROD — LAB2c brings DEV to parity.
