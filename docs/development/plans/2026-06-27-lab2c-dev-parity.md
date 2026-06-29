# LAB2c — Dev Parity + Disk Hygiene Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make dev handle files exactly like prod (run a real local Telegram Bot API server, drop the throwaway dev video stub) and stop the local server from silently filling its disk in BOTH dev and prod (delete every downloaded file regardless of type).

**Architecture:** Pure infrastructure / file-lifecycle phase — NO change to the slotting brain. Three themes over one subsystem (the local-server file lifecycle): (1) remove the `video_enabled` dev gate so the video path always runs; (2) add `deployment/compose.dev.yaml` running one `telegram-bot-api --local` container beside the host uvicorn, with an identical-path folder-to-folder bind-mount; (3) generalize per-file cleanup + the periodic orphan sweep to ALL file types under a configurable work-dir root. Safe because the durable handle is `file_id` in the DB — `getFile` re-downloads any deleted on-disk copy on demand.

**Tech Stack:** Python 3.13, aiogram 3.x (`Bot` with `TelegramAPIServer(is_local=True)`), Dishka DI, asyncpg + Postgres, fakeredis, pytest-asyncio (auto mode, xdist `loadgroup`), Docker Compose, `aiogram/telegram-bot-api` image, structlog, APScheduler.

## Global Constraints

- **No deploy `master`→`main` this phase** — treatment/analyses brains are still unwired (design §Cycle).
- **INFRA only** — NO manager-facing behaviour change, NO new RU/UZ strings, NO new manager skill spec. The only manager-spec touch is REMOVING the now-dead «Video needs the local server» string.
- **FORBIDDEN to edit** `CLAUDE.md`, `.claude/rules/*`, `.claude/settings.json`, `.claude/hooks/*`, `.claude/commands/*`. Dev runbook goes in `scripts/`, never `.claude/rules/dev-setup.md`.
- **Business time from `libs/common/timezone.py`** (`now_tashkent()` / `business_today()`) — never a naive clock or inline `ZoneInfo` (`.claude/rules/timezone.md`). The sweep already sources `now_tashkent()`; keep it.
- **Test scope:** `pytest tests/lab/` for this phase's iteration; `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/lab/` for the green gate. DB test modules carry `pytestmark = pytest.mark.xdist_group("call_bot_db")`.
- **Test-infra trap:** in modules with `pytestmark = asyncio(loop_scope="session")`, do NOT add a per-test `@pytest.mark.asyncio` — it overrides the session loop → "Future attached to a different loop" at the session-scoped `db_pool`.
- **Stable event names** are analytics keys (`.claude/rules/logging.md` §8). Lab is NOT yet deployed to prod (no live dashboards), so the `lab_video_sweep_*` → `lab_orphan_sweep_*` rename is safe — but it MUST update the `docs/lab/system/logging-events.md` registry + the drift-lock test in the same change.
- **Mock parity:** `logOut` is a one-time ops action (a direct cloud-API `curl`), NOT in the bot's handler path → no `tests/mock_server/` route needed. Confirm + state so; no production `bot.<method>` is newly called (the `is_local` wiring + `get_file`/`download` already existed in LAB2b).

---

## Read before executing (skill audit trail — MANDATORY)

Read IN MAIN CONTEXT (subagents forbidden — they summarize). Per `.claude/rules/development-plan.md` § "Skill checklist".

### Skills READ — why
- **`docker-patterns`** — this phase creates `deployment/compose.dev.yaml` (a new compose service). Applied: §3 healthcheck + readiness, §4 named volumes vs bind mounts (we need a bind mount for the identical-path crux), §6 log rotation (`json-file` `max-size`/`max-file`), §9 restart `unless-stopped`, §11 `init: true`, §13/§14 security hardening + resource limits, §20 the existing prod `compose.yaml` is the reference template.
- **`docker-networking-images`** — the dev local Bot API service: §2 bind the published port to `127.0.0.1:8081` (only the host uvicorn consumes it), §3 every service needs a healthcheck, §7 the container still needs OUTBOUND egress to Telegram DCs (default bridge egress suffices — no `internal` network).
- **`async-python-patterns`** — the orphan sweep is sync filesystem I/O (`rglob`/`stat`/`unlink`) invoked from an async ScheduledJob. Applied: "Never block the event loop" → wrap the directory scan in `asyncio.to_thread` so a periodic 30-min sweep over a (possibly grown) tree never stalls the loop. No new TaskGroup/cancellation surface.

### Skills SKIPPED — proof
- **`python-design-patterns`** — no new abstraction/class hierarchy; this deletes a flag, broadens a loop, renames a function. No God-class/Strategy/Factory decision.
- **`python-performance`** — no hot path; the sweep is a 30-min background job over a near-empty dir (we delete eagerly on the fast path).
- **`postgres-patterns`** — File Map has NO migration and touches no SQL/repository query; DB schema untouched (`file_id` already persisted).
- **`python-layered-architecture`** — edits land in existing modules at their existing layer (service / sweep / provider / composition-root `scheduled_jobs.py`); no module relocation or new layer.
- **`python-idioms`** — edits follow the surrounding idioms already in `lab_intake_service.py` / `lab_video_sweep.py`; no new syntax surface introduced.
- **`error-handling-patterns`** — the per-file delete reuses the existing `_best_effort_unlink` helper (OSError-isolated, WARNING-logged) added in LAB2b post-work; no new error path or `except` block design.
- **`fastapi-patterns`** — no API route, endpoint, or `DishkaRoute` touched.
- **`redis-patterns`** — no Redis data-structure/connection/key change (the error-throttle key is untouched).
- **`telegram-features`** — the `is_local` `TelegramAPIServer` wiring + `get_file`/`download` on-disk-path semantics already shipped in LAB2b (`libs/providers/infra.py::bot`); LAB2c only configures DEV to match prod. `logOut` is an ops `curl`, not aiogram code. No callback/FSM/Bot-API-method change.
- **`python-testing-strategies`** — test infra is governed by `.claude/rules/testing.md` (in context) and the existing lab fixtures already read (`make_intake_service`, `_harness`, fakeredis, `AsyncMock(spec=Bot)`, real test DB); the plan reuses them — no new test architecture.
- **`structured-logging`** — logging is governed by `.claude/rules/logging.md` (in context) + the `docs/lab/system/logging-events.md` registry; the only change is keeping event names stable on the sweep rename (handled in Task 2 + Task 6), no new logging architecture.
- **`test-quality`** — mutation/property analysis is the post-work `/test-quality` step, not plan-time.

---

## File Structure

| Path | Responsibility | Change |
|---|---|---|
| `lab/services/lab_video_sweep.py` → `lab/services/lab_orphan_sweep.py` | Periodic disk-hygiene safety net | RENAME + generalize: prune ALL file types under `root`, not just `_VIDEO_SUFFIXES`; rename symbols + events; offload scan to `to_thread` |
| `lab/services/lab_intake_service.py` | Intake orchestrator | Remove the `video_enabled` dev gate; delete the SERVER on-disk copy on the photo/PDF path too (unify `local_video`→`local_file`) |
| `lab/features/board/templates.py` | Board UI strings | Remove `video_needs_local_server()` |
| `lab/providers/intake.py` | LabIntakeService DI | Drop `video_enabled=...` constructor arg |
| `libs/config.py` | Settings (`LabBindingConfig`) | Add `bot_api_work_dir` (prod default `/var/lib/telegram-bot-api`) |
| `scheduled_jobs.py` | Timed-job composition root | Rename the sweep job; read the configurable work-dir root from settings |
| `deployment/compose.dev.yaml` | DEV local Bot API server (Variant A) | NEW — one `telegram-bot-api --local` container, identical-path bind mount, host uid |
| `scripts/dev_local_bot_api.md` | DEV runbook | NEW — API_ID/HASH, one-time dev-bot `logOut`, bring-up, path verification, fallback |
| `.env.example` | Tracked config template | Document new keys (commented, no secrets) |
| `.env.test` | Local dev config (gitignored) | `TELEGRAM_API_ID/HASH`, `LAB__BOT_API_BASE_URL`, `LAB__BOT_API_WORK_DIR`, `TG_BOT_API_DIR`, `HOST_UID/GID` |
| `tests/lab/services/test_lab_video_sweep.py` → `test_lab_orphan_sweep.py` | Sweep tests | RENAME + add all-types test |
| `tests/lab/services/test_lab_intake_video.py` | Video-branch tests | Drop the dev-gate test + `video_enabled=` kwargs |
| `tests/lab/services/conftest.py` | `make_intake_service` fixture | Drop `video_enabled`; add `bot.get_file` default |
| `tests/lab/e2e/test_intake_flow.py` | E2E intake harness | Drop `video_enabled`; add `bot.get_file` default; add photo-server-copy-deleted test |
| `tests/test_scheduled_jobs.py` | Job-registration test | Update sweep job id/import for the rename |
| `tests/lab/test_logging_events.py` | Logging-events drift-lock | Update sweep event names |
| `docs/lab/system/intake.md` | System spec | Dev local-server parity; universal cleanup; configurable sweep root |
| `docs/lab/system/logging-events.md` | Event registry | Rename sweep events; drop `video_disabled` outcome |
| `docs/lab/intake.md` | Manager spec | Remove the «Video needs the local server» string row |

---

## Task 1: Generalize the orphan sweep to ALL file types (rename `lab_video_sweep` → `lab_orphan_sweep`)

**Files:**
- Rename: `lab/services/lab_video_sweep.py` → `lab/services/lab_orphan_sweep.py`
- Rename: `tests/lab/services/test_lab_video_sweep.py` → `tests/lab/services/test_lab_orphan_sweep.py`

**Interfaces:**
- Produces: `prune_orphan_files(root: Path, *, now_ts: float, max_age_s: int = ORPHAN_AGE_S) -> int` and `async run_orphan_sweep_once(*, root: Path) -> None`; constant `ORPHAN_AGE_S = 3600`. Consumed by `scheduled_jobs.py` (Task 2).

- [ ] **Step 1: Rename the module + test with git (preserve history)**

```bash
cd /root/clinic-bot
git mv lab/services/lab_video_sweep.py lab/services/lab_orphan_sweep.py
git mv tests/lab/services/test_lab_video_sweep.py tests/lab/services/test_lab_orphan_sweep.py
```

- [ ] **Step 2: Write the failing test — all file types are pruned, fresh files kept**

Append to `tests/lab/services/test_lab_orphan_sweep.py` (adjust the import to the new module path; keep the file's existing `pytestmark`/imports):

```python
import os
from pathlib import Path

from lab.services.lab_orphan_sweep import ORPHAN_AGE_S, prune_orphan_files


def test_prune_orphan_files_deletes_every_type(tmp_path: Path) -> None:
    sub = tmp_path / "tok" / "photos"
    sub.mkdir(parents=True)
    for name in ("a.jpg", "b.pdf", "c.mp4", "d.bin", "e.noext"):
        f = sub / name
        f.write_bytes(b"x")
        os.utime(f, (0, 0))  # epoch mtime → far older than max_age
    deleted = prune_orphan_files(tmp_path, now_ts=10_000.0, max_age_s=ORPHAN_AGE_S)
    assert deleted == 5
    assert not list(sub.iterdir())


def test_prune_orphan_files_keeps_fresh(tmp_path: Path) -> None:
    f = tmp_path / "fresh.pdf"
    f.write_bytes(b"x")  # mtime ~ now
    deleted = prune_orphan_files(tmp_path, now_ts=f.stat().st_mtime + 10, max_age_s=ORPHAN_AGE_S)
    assert deleted == 0
    assert f.exists()
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `pytest tests/lab/services/test_lab_orphan_sweep.py::test_prune_orphan_files_deletes_every_type -v`
Expected: FAIL — `ImportError: cannot import name 'prune_orphan_files'` (the module still defines `prune_orphan_videos` + `_VIDEO_SUFFIXES`).

- [ ] **Step 4: Generalize the implementation**

Replace the body of `lab/services/lab_orphan_sweep.py` with:

```python
"""Disk-hygiene safety net for the local Bot API server's downloads. The local
server downloads EVERY file (photo / PDF / video) to its work dir and NEVER
auto-deletes; the per-file `finally` in LabIntakeService removes each processed
copy, and this periodic sweep prunes orphans a crash mid-flight or a dead-lettered
queue row leaves behind, so a capped volume never fills. Filesystem only — no
Telegram/DB. Safe to delete anything: the durable handle is `file_id` in the DB,
re-fetched on demand via getFile."""

from __future__ import annotations

import asyncio
from pathlib import Path

import structlog

logger = structlog.get_logger(__name__)

ORPHAN_AGE_S = 3600


def prune_orphan_files(
    root: Path, *, now_ts: float, max_age_s: int = ORPHAN_AGE_S
) -> int:
    """Delete EVERY file under `root` older than `max_age_s` (all types — the local
    server stores photo/PDF/video alike). Per-file OSError is isolated (one failure
    never aborts the sweep). The age threshold protects in-flight files the server
    just wrote but we have not processed yet. Returns the count deleted."""
    if not root.exists():
        return 0
    deleted = 0
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        try:
            stale = now_ts - path.stat().st_mtime > max_age_s
        except OSError:
            continue  # vanished between rglob and stat — genuinely ignorable
        if not stale:
            continue
        try:
            path.unlink(missing_ok=True)
            deleted += 1
        except OSError as exc:
            # Not FileNotFound (missing_ok absorbs that): a real problem such as a
            # bot-api-uid ≠ app-uid permission error would otherwise leave the
            # capped volume filling with no trace. Surface it.
            logger.warning(
                "lab_orphan_sweep_unlink_failed", path=str(path), error=str(exc)
            )
    return deleted


async def run_orphan_sweep_once(*, root: Path) -> None:
    from libs.common.timezone import now_tashkent

    logger.info("lab_orphan_sweep_started")
    now_ts = now_tashkent().timestamp()
    # Offload the (potentially large) directory walk off the event loop — this runs
    # from a periodic ScheduledJob; a sync rglob/unlink must not stall other tasks.
    deleted = await asyncio.to_thread(prune_orphan_files, root, now_ts=now_ts)
    logger.info("lab_orphan_sweep_completed", deleted=deleted)
```

- [ ] **Step 5: Update the pre-existing tests in the renamed test file**

In `tests/lab/services/test_lab_orphan_sweep.py`, replace any remaining `prune_orphan_videos` / `run_video_sweep_once` / `VIDEO_ORPHAN_AGE_S` / `_VIDEO_SUFFIXES` references with `prune_orphan_files` / `run_orphan_sweep_once` / `ORPHAN_AGE_S`. The old video-suffix-only assertions become redundant with Step 2's all-types test — delete any that assert non-video files are *skipped* (that behaviour is now gone), keep the orphan-age + OSError-isolation tests.

- [ ] **Step 6: Run the sweep test module to verify green**

Run: `pytest tests/lab/services/test_lab_orphan_sweep.py -v`
Expected: PASS (all tests).

- [ ] **Step 7: Commit**

```bash
git add lab/services/lab_orphan_sweep.py tests/lab/services/test_lab_orphan_sweep.py
git commit -m "refactor(lab): generalize video sweep to prune all orphan file types

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 2: Wire the renamed sweep with a configurable work-dir root

**Files:**
- Modify: `libs/config.py` (`LabBindingConfig`)
- Modify: `scheduled_jobs.py:130-178` (the sweep job + `all_jobs`)
- Modify: `tests/test_scheduled_jobs.py` (job-id / import drift)
- Test: `tests/lab/services/test_config_lab.py` (new, tiny)

**Interfaces:**
- Consumes: `prune_orphan_files` / `run_orphan_sweep_once` from Task 1.
- Produces: `Settings.lab.bot_api_work_dir: str` (default `/var/lib/telegram-bot-api`); ScheduledJob id `"lab-orphan-sweep"` via `_run_lab_orphan_sweep_once`.

- [ ] **Step 1: Write the failing config test**

Create `tests/lab/services/test_config_lab.py`:

```python
from libs.config import LabBindingConfig


def test_bot_api_work_dir_defaults_to_prod_path() -> None:
    assert LabBindingConfig().bot_api_work_dir == "/var/lib/telegram-bot-api"


def test_bot_api_work_dir_overridable() -> None:
    cfg = LabBindingConfig(bot_api_work_dir="/home/dev/tg-files")
    assert cfg.bot_api_work_dir == "/home/dev/tg-files"
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/lab/services/test_config_lab.py -v`
Expected: FAIL — `ValidationError` / `AttributeError` (`bot_api_work_dir` does not exist).

- [ ] **Step 3: Add the setting**

In `libs/config.py`, in `LabBindingConfig` (after `bot_api_base_url`, around line 46):

```python
    bot_api_base_url: str = ""
    # LAB2c: the local Bot API server's work dir (where it stores downloaded
    # files). Prod = the shared-volume path; dev overrides via LAB__BOT_API_WORK_DIR
    # to the identical home-dir bind-mount path (see deployment/compose.dev.yaml).
    # The orphan sweep prunes stale files under this root.
    bot_api_work_dir: str = "/var/lib/telegram-bot-api"
```

- [ ] **Step 4: Run the config test to verify it passes**

Run: `pytest tests/lab/services/test_config_lab.py -v`
Expected: PASS.

- [ ] **Step 5: Rewire the sweep ScheduledJob**

In `scheduled_jobs.py`, replace `_run_lab_video_sweep_once` (lines 130-144) with:

```python
async def _run_lab_orphan_sweep_once(app: FastAPI) -> None:
    """One pass of the local-server orphan-file sweep (disk hygiene, all file
    types). The per-file `finally` already deletes each processed copy; this prunes
    orphans a crash or a dead-lettered row leaves behind so the capped work dir
    never fills."""
    from pathlib import Path

    from lab.services.lab_orphan_sweep import run_orphan_sweep_once
    from libs.config import Settings

    container = app.state.dishka_container
    async with container() as request:
        settings = await request.get(Settings)
    if not settings.lab.bot_api_base_url:
        return  # no local server → no work dir to sweep
    await run_orphan_sweep_once(root=Path(settings.lab.bot_api_work_dir))
```

And in `all_jobs` (lines 173-178) replace the `lab-video-sweep` entry with:

```python
        ScheduledJob(
            id="lab-orphan-sweep",
            func=_run_lab_orphan_sweep_once,
            trigger=CronTrigger(minute="*/30", timezone=TASHKENT),
            args=(app,),
        ),
```

- [ ] **Step 6: Update the job-registration test**

In `tests/test_scheduled_jobs.py`, grep for `lab-video-sweep` / `_run_lab_video_sweep_once` / `lab_video_sweep` and replace with `lab-orphan-sweep` / `_run_lab_orphan_sweep_once` / `lab_orphan_sweep`.

Run: `grep -n "video_sweep\|lab-video-sweep" tests/test_scheduled_jobs.py` → expect no matches after the edit.

- [ ] **Step 7: Run the affected tests**

Run: `pytest tests/test_scheduled_jobs.py tests/lab/services/test_config_lab.py -v`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add libs/config.py scheduled_jobs.py tests/test_scheduled_jobs.py tests/lab/services/test_config_lab.py
git commit -m "feat(lab): configurable orphan-sweep work-dir root; rename sweep job

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 3: Remove the dev video gate (`video_enabled`) entirely

**Files:**
- Modify: `lab/features/board/templates.py:114-121` (delete `video_needs_local_server`)
- Modify: `lab/services/lab_intake_service.py` (`__slots__`, `__init__`, `intake_file` branch + docstring)
- Modify: `lab/providers/intake.py:64-74` (drop `video_enabled=`)
- Modify: `tests/lab/services/conftest.py` (drop `video_enabled`)
- Modify: `tests/lab/services/test_lab_intake_video.py` (drop the dev-gate test + `video_enabled=` kwargs)
- Modify: `tests/lab/e2e/test_intake_flow.py` (drop `video_enabled` plumbing)

**Interfaces:**
- Produces: `LabIntakeService.__init__(*, repo, operator, bot, redis, container)` — NO `video_enabled` param. After this task the video branch ALWAYS runs `get_file → montage → operator`.

- [ ] **Step 1: Delete the obsolete dev-gate behaviour test**

In `tests/lab/services/test_lab_intake_video.py`, delete the whole `test_video_disabled_replies_without_queue` function (lines 27-41). Update the module docstring's "dev-disabled refusal" clause.

- [ ] **Step 2: Drop the `video_enabled=` kwargs from the remaining video tests**

In `tests/lab/services/test_lab_intake_video.py`, the surviving tests call `make_intake_service(LabProgram.DONOR, video_enabled=True)` (lines ~49, 100, 124) — change each to `make_intake_service(LabProgram.DONOR)`.

- [ ] **Step 3: Remove the gate from the service**

In `lab/services/lab_intake_service.py`:

(a) `__slots__` (lines 60-68) — delete the `"_video_enabled",` line.

(b) `__init__` — delete the `video_enabled: bool = False,` parameter (line 78) and the `self._video_enabled = video_enabled` assignment (line 85).

(c) In `intake_file`, delete the dev-gate block (lines 208-218):

```python
                if file_kind == "video" and not self._video_enabled:
                    # Dev (no local Bot API server): ...
                    reply_id = await self._ensure_reply(...)
                    logger.info("lab_intake_completed", outcome="video_disabled")
                    return True
```

so the body goes straight from `try:` into `if file_kind == "video":`.

(d) Update the `intake_file` docstring (lines 189-198): remove the "or video refused in dev (no local Bot API server)" clause — the only `True` reasons now are "slotted" or "a terminal rejection (a `FileTrail` entry exists)".

- [ ] **Step 4: Remove the template method**

In `lab/features/board/templates.py`, delete `video_needs_local_server()` (lines 114-121) and its `---- intake: video stage placeholders` comment only if it leaves no remaining method (it does not — keep the comment; `video_uploading`/`video_checking` stay).

- [ ] **Step 5: Drop the provider wiring**

In `lab/providers/intake.py`, in the `return LabIntakeService(...)` (lines 64-74), delete the `video_enabled=bool(settings.lab.bot_api_base_url),` argument and its three-line LAB2b comment above it.

- [ ] **Step 6: Drop `video_enabled` from the test fixtures**

In `tests/lab/services/conftest.py::make_intake_service` (the inner `_make`, lines 25-43): delete the `video_enabled: bool = False` parameter and the `video_enabled=video_enabled,` line; update the module docstring's "`video_enabled` toggles…" sentence.

In `tests/lab/e2e/test_intake_flow.py`: delete `video_enabled` from `_IntakeProvider.__init__` (line 109), `self._video_enabled` (line 116), the `video_enabled=self._video_enabled,` in `intake()` (line 126), the `_harness` param (line 131) + its `video_enabled=video_enabled` pass-through (line 153), and the `, video_enabled=True` at each `_harness(...)` call site (lines ~234, 264, 294 → `_harness(db_pool, "video_accept")` etc.).

- [ ] **Step 7: Run the lab intake + e2e suites**

Run: `pytest tests/lab/services/test_lab_intake_video.py tests/lab/e2e/test_intake_flow.py -v`
Expected: PASS. (Video tests still mock `bot.get_file` and `extract_montage`, so the always-on video path runs unchanged.)

- [ ] **Step 8: Verify no stragglers**

Run: `grep -rn "video_enabled\|video_needs_local_server\|video_disabled" --include=*.py lab/ tests/lab/`
Expected: no matches.

- [ ] **Step 9: Commit**

```bash
git add lab/ tests/lab/
git commit -m "refactor(lab): remove the dev video_enabled gate — video path always runs

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 4: Delete the SERVER on-disk copy on the photo/PDF path too

**Files:**
- Modify: `tests/lab/services/conftest.py` (`bot.get_file` default)
- Modify: `tests/lab/e2e/test_intake_flow.py` (`bot.get_file` default + new test)
- Modify: `lab/services/lab_intake_service.py` (`intake_file` photo branch + `finally`)

**Interfaces:**
- Consumes: `LabIntakeService.__init__` without `video_enabled` (Task 3).
- Produces: on the photo/PDF path, `intake_file` resolves the server's on-disk `file_path` via `get_file` and unlinks it in `finally` (variable unified to `local_file`, covering both video and photo/PDF).

- [ ] **Step 1: Give the test harnesses a default `bot.get_file` (cloud-shaped, ignored)**

In `tests/lab/services/conftest.py::_make`, after `bot.send_message.return_value = MagicMock(message_id=555)` add:

```python
        from types import SimpleNamespace

        # Default: a RELATIVE file_path (cloud-shaped) → not an absolute on-disk
        # copy → the photo/PDF path captures no server copy. Video tests + the
        # server-copy test override this with an absolute path.
        bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="photos/rel.jpg"))
```

In `tests/lab/e2e/test_intake_flow.py::_harness`, after `bot.send_message.return_value = MagicMock(message_id=999)` add the same `bot.get_file = AsyncMock(return_value=SimpleNamespace(file_path="photos/rel.jpg"))` (the file already imports `SimpleNamespace` + `AsyncMock`).

Run: `pytest tests/lab/services/test_lab_intake_video.py tests/lab/e2e/test_intake_flow.py -v`
Expected: PASS (setup is inert — the photo path does not call `get_file` yet).

- [ ] **Step 2: Write the failing server-copy-deleted test**

Append to `tests/lab/services/test_lab_intake_video.py` (it already has the `pytestmark`, `_file`, `AsyncMock`, `Path` imports):

```python
async def test_photo_server_copy_deleted(
    make_intake_service: Callable[..., object],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    svc, _repo, sid = await make_intake_service(LabProgram.DONOR)
    item = (await svc._repo.read_snapshot(sid)).slots[0].panel_item
    # The local server's on-disk copy on the shared volume (absolute path).
    server_copy = tmp_path / "tok" / "photos" / "p1.jpg"
    server_copy.parent.mkdir(parents=True)
    server_copy.write_bytes(b"\xff\xd8 photo")
    svc._bot.get_file = AsyncMock(return_value=_file(str(server_copy)))

    async def _op(*_a: object, **_k: object):
        await svc.record(
            send_id=sid,
            inp=SlottingInput(
                file_id="p1", name_match=True, is_form=True, in_panel=True,
                form_date=None, seen_description="blood", is_ultrasound=False,
                decisions=[SlotDecision(panel_item=item, analysis_name="CBC", parameters=[])],
            ),
            operator_id=9,
        )
        yield StreamEvent(kind="end", text="done")

    svc._operator.send = lambda *a, **k: _op()
    ok = await svc.intake_file(
        send_id=sid, file_id="p1", file_kind="photo",
        group_id=-100, thread_id=5, operator_id=9,
    )
    assert ok is True
    assert not server_copy.exists()  # the server copy was unlinked
```

- [ ] **Step 3: Run it to verify it fails**

Run: `pytest tests/lab/services/test_lab_intake_video.py::test_photo_server_copy_deleted -v`
Expected: FAIL — `assert not server_copy.exists()` (today the photo path never captures or deletes the server's on-disk copy).

- [ ] **Step 4: Implement — unify `local_video`→`local_file`, capture + delete the server copy on photo/PDF**

In `lab/services/lab_intake_service.py::intake_file`:

(a) Rename the local var `local_video: Path | None = None` → `local_file: Path | None = None` (the init line near the top of `intake_file`).

(b) In the video branch, `local_video = Path(file.file_path)` → `local_file = Path(file.file_path)`.

(c) Replace the photo/PDF `else` branch's download (currently `await self._bot.download(file_id, destination=str(scratch))`) with a `get_file`-first form that also captures the server copy:

```python
                else:
                    reply_id = await self._ensure_reply(
                        group_id,
                        thread_id,
                        reply_id,
                        uploading_text=BoardTemplates.uploading(),
                    )
                    file = await self._bot.get_file(file_id)
                    if file.file_path and Path(file.file_path).is_absolute():
                        # Local Bot API server: the file already sits on the shared
                        # volume at an absolute path. Capture it so `finally` deletes
                        # the server copy (cloud mode returns a RELATIVE path → no
                        # on-disk copy to clean).
                        local_file = Path(file.file_path)
                    await self._bot.download(file, destination=str(scratch))
                    await self._edit(group_id, reply_id, BoardTemplates.recognizing())
                    input_path = scratch
```

(d) In the `finally`, replace the `if local_video is not None:` block (lines 322-328) with the unified form (covers video + photo/PDF):

```python
                if local_file is not None:
                    # The shared-volume copy the local Bot API server wrote (video,
                    # photo, or PDF), owned by the bot-api uid (matched to the app
                    # uid in compose). Best-effort delete: getFile re-downloads on a
                    # poller retry; lab_orphan_sweep is the safety net for orphans a
                    # crash leaves behind.
                    _best_effort_unlink(local_file)
```

- [ ] **Step 5: Run the new test + the full intake suites**

Run: `pytest tests/lab/services/test_lab_intake_video.py tests/lab/e2e/test_intake_flow.py -v`
Expected: PASS (photo-server-copy test green; the cloud-shaped default keeps the happy/foreign/error photo tests unaffected — relative path → `local_file` stays `None`).

- [ ] **Step 6: Commit**

```bash
git add lab/services/lab_intake_service.py tests/lab/services/conftest.py tests/lab/services/test_lab_intake_video.py tests/lab/e2e/test_intake_flow.py
git commit -m "fix(lab): delete the local-server on-disk copy on the photo/PDF path too

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 5: DEV local Bot API server — `compose.dev.yaml` + env + runbook (Variant A)

> Infra/config: not pytest-testable. The gate is `docker compose ... config` (offline YAML+interpolation validation) plus the manual path-sharing verification in the runbook (executed against the real host at deploy time, NOT in this session). No production `bot.<method>` is newly invoked — `is_local` wiring already exists.

**Files:**
- Create: `deployment/compose.dev.yaml`
- Create: `scripts/dev_local_bot_api.md`
- Modify: `.env.example`
- Modify: `.env.test` (local, gitignored)

- [ ] **Step 1: Create `deployment/compose.dev.yaml`**

```yaml
# ===========================================
# LAB2c — DEV-only local Telegram Bot API server (Variant A)
# Runs ONE telegram-bot-api --local container BESIDE the host-run
# `uvicorn --reload` (+ngrok), so dev handles УЗИ videos exactly like prod
# (>20 MB downloads + on-disk file paths).
#
# Path-sharing crux: in --local mode getFile returns an ABSOLUTE on-disk path
# inside the container; the HOST uvicorn must see the same bytes at the SAME path
# → bind-mount the host dir onto the IDENTICAL container path (${TG_BOT_API_DIR})
# and point the server at it with --dir. Run as the host uid so the host app can
# read AND unlink the files.
#
# Bring up:   docker compose --env-file .env.test -f deployment/compose.dev.yaml up -d
# One-time dev-bot logOut + full runbook + fallback: scripts/dev_local_bot_api.md
# ===========================================
services:
  telegram-bot-api:
    image: aiogram/telegram-bot-api:latest
    restart: unless-stopped
    init: true
    # Host uid:gid so the file the server writes is readable AND unlink-able by the
    # host-run app (avoids the uid-mismatch silent-orphan trap).
    user: "${HOST_UID}:${HOST_GID}"
    environment:
      TELEGRAM_API_ID: ${TELEGRAM_API_ID}
      TELEGRAM_API_HASH: ${TELEGRAM_API_HASH}
      TELEGRAM_LOCAL: "1"
    # Identical-path work dir (home-dir → no sudo). If this image ignores --dir,
    # fall back to the default /var/lib/telegram-bot-api + a one-time chown to
    # ${HOST_UID} and set TG_BOT_API_DIR=/var/lib/telegram-bot-api
    # (see scripts/dev_local_bot_api.md → Fallback).
    command: ["--dir=${TG_BOT_API_DIR}", "--temp-dir=${TG_BOT_API_DIR}/temp"]
    volumes:
      - "${TG_BOT_API_DIR}:${TG_BOT_API_DIR}"
    ports:
      - "127.0.0.1:8081:8081"  # only the host uvicorn consumes it
    healthcheck:
      test: ["CMD-SHELL", "wget -qO- http://localhost:8081/ >/dev/null 2>&1 || exit 1"]
      interval: 15s
      timeout: 5s
      retries: 5
      start_period: 20s
    deploy:
      resources:
        limits:
          memory: 512M
        reservations:
          memory: 64M
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

- [ ] **Step 2: Validate the compose file (offline)**

Run: `docker compose --env-file .env.test -f deployment/compose.dev.yaml config`
Expected: prints the fully-interpolated config with no `variable is not set` warnings (after Step 4 fills `.env.test`). If `docker` is unavailable in this session, state that and defer to the deploy-host verification in the runbook.

- [ ] **Step 3: Document the new keys in `.env.example` (tracked, no secrets)**

Append to `.env.example` a LAB section (commented — `.env.example` documents shape, not values):

```bash
# ═══════════════════════════════════════════════
# Lab (LAB__ prefix → LabBindingConfig) + dev local Bot API server (LAB2c)
# ═══════════════════════════════════════════════
# Local Telegram Bot API server (prod sets these in .env; dev in .env.test):
# LAB__BOT_API_BASE_URL=http://localhost:8081      # dev: container's published port
# LAB__BOT_API_WORK_DIR=/var/lib/telegram-bot-api  # prod default; dev = ${TG_BOT_API_DIR}
#
# Dev-only (deployment/compose.dev.yaml) — see scripts/dev_local_bot_api.md:
# TELEGRAM_API_ID=123456            # my.telegram.org (owner)
# TELEGRAM_API_HASH=your-api-hash   # my.telegram.org (owner)
# TG_BOT_API_DIR=/home/you/tg-bot-api-files  # IDENTICAL host+container path
# HOST_UID=1000
# HOST_GID=1000
```

- [ ] **Step 4: Add the keys to `.env.test` (local, gitignored — owner fills secrets)**

Append to `.env.test` (real `TELEGRAM_API_ID/HASH` provided by the owner; `TG_BOT_API_DIR` an existing host dir; `HOST_UID/GID` from `id -u`/`id -g`):

```bash
# LAB2c — dev local Telegram Bot API server
TELEGRAM_API_ID=
TELEGRAM_API_HASH=
LAB__BOT_API_BASE_URL=http://localhost:8081
LAB__BOT_API_WORK_DIR=/home/CHANGEME/tg-bot-api-files
TG_BOT_API_DIR=/home/CHANGEME/tg-bot-api-files
HOST_UID=1000
HOST_GID=1000
```

Note: `.env.test` is gitignored — it is NOT committed. Real values stay on the dev box only.

- [ ] **Step 5: Create the runbook `scripts/dev_local_bot_api.md`**

Model it on `scripts/migrate_to_local_bot_api.md`. Required sections:
1. **Prereqs** — `TELEGRAM_API_ID`/`HASH` from my.telegram.org; an existing host dir for `TG_BOT_API_DIR`; `HOST_UID`/`HOST_GID` = `id -u`/`id -g`.
2. **One-time dev-bot `logOut`** — the DEV bot (separate token in `.env.test`, NOT prod) must leave the cloud Bot API before the local server accepts it:
   `curl -s "https://api.telegram.org/bot<DEV_BOT_TOKEN>/logOut"` (expect `{"ok":true}`). One-way for that cloud session; the webhook keeps coming via ngrok → host uvicorn.
3. **Bring up** — `docker compose --env-file .env.test -f deployment/compose.dev.yaml up -d`; then run the app as today: `ENV=test uvicorn main:create_app --factory --port 8080 --reload`.
4. **Verify path-sharing END TO END (the crux)** — drop a real УЗИ video in a lab topic; confirm the on-disk file appears under `${TG_BOT_API_DIR}/<token>/...` on the HOST at the SAME absolute path `getFile` returns, that ffmpeg reads it, and that it is deleted after intake (and by the orphan sweep). A path mismatch = file-not-found → every intake parks.
5. **Fallback** (if the image ignores `--dir`) — drop the `command:` override, keep `/var/lib/telegram-bot-api` as `TG_BOT_API_DIR`, `sudo chown -R ${HOST_UID}:${HOST_GID}` the host bind dir once.
6. **Teardown** — `docker compose -f deployment/compose.dev.yaml down`.
7. **Note** — `logOut` is an ops action, not a bot handler; no `tests/mock_server/` route is needed.

- [ ] **Step 6: Commit (tracked files only — `.env.test` is gitignored)**

```bash
git add deployment/compose.dev.yaml scripts/dev_local_bot_api.md .env.example
git commit -m "feat(lab): dev local Telegram Bot API server (compose.dev.yaml + runbook)

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task 6 (FINAL): Sync the spec pair + event registry to the shipped code

> The phase's mandatory spec-finalize. INFRA only → SYSTEM doc carries the detail; the MANAGER doc only loses one dead string.

**Files:**
- Modify: `docs/lab/system/intake.md` (dev parity + universal cleanup + configurable root)
- Modify: `docs/lab/system/logging-events.md` (rename sweep events; drop `video_disabled`)
- Modify: `docs/lab/intake.md` (remove the «Video needs the local server» string row)

- [ ] **Step 1: System spec — `docs/lab/system/intake.md`**

(a) In the `intake_file` step-1 description (lines ~52-60): delete the "**Video (LAB2b):** if `video_enabled` is false …" dev-refusal sentence; the video path now ALWAYS runs `video_uploading()` → `get_file` → `video_checking()` → `extract_montage`. State the photo/PDF path now ALSO resolves the server's absolute `file_path` via `get_file` and deletes that on-disk copy in `finally` (alongside the /tmp scratch).

(b) In the cleanup/sweep section (around lines 221-242): rename `lab/services/lab_video_sweep.py::prune_orphan_videos` → `lab/services/lab_orphan_sweep.py::prune_orphan_files`; the sweep now prunes ALL file types (not just `_VIDEO_SUFFIXES`); the root is configurable via `LAB__BOT_API_WORK_DIR` (prod `/var/lib/telegram-bot-api`, dev the home-dir bind path); the ScheduledJob is `lab-orphan-sweep`.

(c) Add a short "Dev local-server parity (LAB2c)" subsection: dev runs one `telegram-bot-api --local` container via `deployment/compose.dev.yaml` beside the host uvicorn; env `TELEGRAM_API_ID/HASH` + `LAB__BOT_API_BASE_URL=http://localhost:8081` + `LAB__BOT_API_WORK_DIR`; one-time dev-bot `logOut`; the identical-path folder-to-folder bind-mount crux; runbook `scripts/dev_local_bot_api.md`. No `video_enabled` flag exists any more — dev video behaves like prod.

- [ ] **Step 2: Event registry — `docs/lab/system/logging-events.md`**

- Rename the "Video sweep" section (line 88) + its events: `lab_video_sweep_started`/`lab_video_sweep_completed` → `lab_orphan_sweep_started`/`lab_orphan_sweep_completed`; module `lab/services/lab_orphan_sweep.py`; `deleted` = "orphan files of any type pruned"; add `lab_orphan_sweep_unlink_failed` (WARNING, `path` + `error`).
- In the `lab_intake_completed` row (line 40): remove the "(+ `video_disabled` for a dev video drop)" clause — that outcome no longer exists.

- [ ] **Step 3: Manager spec — `docs/lab/intake.md`**

Delete the «Video needs the local server (dev only — never shown in prod)» row from the "All strings" table (line 168). No other manager-facing change (prod video already worked; cleanup is invisible; no new RU/UZ strings).

- [ ] **Step 4: Verify the docs match code — grep for stale references**

Run:
```bash
grep -rn "video_enabled\|video_needs_local_server\|prune_orphan_videos\|lab_video_sweep\|video_disabled" docs/lab/
```
Expected: no matches.

- [ ] **Step 5: Run the doc drift-locks + the full phase test gate**

Run:
```bash
pytest tests/libs/docs/ tests/lab/test_logging_events.py -v
pytest tests/call_bot/ tests/libs/ tests/potential/ tests/lab/ -q
```
Expected: PASS. (If a `docs/lab/**` Cyrillic-pair drift-lock trips on the removed row, it is a real signal the row was mis-removed — re-check, do not suppress.)

- [ ] **Step 6: Commit**

```bash
git add docs/lab/system/intake.md docs/lab/system/logging-events.md docs/lab/intake.md
git commit -m "docs(lab): sync intake spec + event registry to LAB2c dev parity + cleanup

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Self-Review

**Spec coverage (design `2026-06-27-lab2c-dev-parity-design.md`):**
- Part 1 (remove dev video gate): Task 3 (service branch + flag + template + provider + tests) + Task 6 Step 3 (manager string) + Task 6 Step 1a (system note). ✓
- Part 2 (dev local server, Variant A): Task 5 (compose.dev.yaml + env + runbook + logOut). ✓
- Part 3 (disk hygiene, all types, dev+prod): Task 1 (sweep all types) + Task 2 (configurable root) + Task 4 (delete server copy on photo/PDF path). ✓
- Design open question 1 (dev folder): home-dir via `--dir`, fallback documented — Task 5 Step 1 + runbook. ✓
- Design open question 2 (cleanup shape): BOTH — fast-path delete (Task 4) + sweep safety net (Task 1). ✓
- Design open question 3 (sweep root config): new `bot_api_work_dir` setting — Task 2. ✓
- Spec pair finalize (system + manager): Task 6. ✓

**Placeholder scan:** No "TBD"/"handle edge cases"/"similar to Task N" — every code step shows the exact code; the only deferred-to-host items (real API_ID/HASH values, the live path-sharing verification) are inherently runtime/secret and are explicitly flagged as such, not hidden placeholders.

**Type consistency:** `prune_orphan_files` / `run_orphan_sweep_once` / `ORPHAN_AGE_S` used identically in Task 1 (def), Task 2 (call), Task 6 (docs). `local_file` replaces `local_video` consistently across Task 3/4. `bot_api_work_dir` consistent in Task 2 (config) + Task 6 (docs). ScheduledJob id `lab-orphan-sweep` consistent in Task 2 + Task 6. `bot.get_file` default added in Task 4 Step 1 is consumed by the photo path added in Task 4 Step 4.

**Out of scope (do NOT build):** the smart-normalizer УЗИ slotting brain (LAB2d) — operator prompt / `apply_slotting` rules / `record_analysis` MCP `is_ultrasound` gate. No deploy `master`→`main`.
