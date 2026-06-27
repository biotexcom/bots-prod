# LAB2c — dev parity + disk hygiene (Design)

**Status:** scoped (Design) · **Date:** 2026-06-27 · **Parent:** `docs/plans/2026-06-18-lab-system-unified-design.md` (cited `design §X`) · **Follows:** LAB2b (video УЗИ intake, shipped to master, post-work done).

> Consolidated from the LAB2b post-work review + the brainstorm captured in memory (`project_lab2c_dev_parity_design`, `reference_local_bot_api_server_files`, `reference_uzi_delivery_forms`). This doc is the durable record of WHAT LAB2c does and WHY.

## Goal

Make the dev environment behave exactly like prod for file handling, remove the throwaway dev-only video stub, and stop the local Bot API server from silently filling its disk — in BOTH dev and prod. Pure infrastructure / file-lifecycle phase. **No change to the slotting brain** (that is a separate phase — see §Out of scope).

## Why (background)

LAB2b put the WHOLE bot on a self-hosted `telegram-bot-api --local` server (the price for downloading >20 MB УЗИ videos). Two consequences:
1. In dev (no local server) video intake is impossible, so LAB2b added a dev-only gate that refuses video with a banner. That gate is throwaway scaffolding the owner wants gone («заглушку удалить нафиг»), and dev should instead run a real local server like prod.
2. The local server downloads EVERY file (photo / PDF / video) to its disk on the shared volume and **never auto-deletes** (see `reference_local_bot_api_server_files`). LAB2b only cleans up videos (per-file `finally` + a video-suffix-only sweep), so photo/PDF copies accumulate forever → the capped volume fills → the bot degrades. This is invisible until prod migration, so it MUST be fixed as part of going-like-prod.

Key safety fact that makes aggressive deletion correct: **the disk copy is a cache, not the source of truth.** The durable handle is the `file_id` in our DB; a deleted file is re-fetched on demand via `getFile` (the exact mechanism the poller already uses on a parked-file retry; the board is rebuilt 1:1 from `file_id`). So we can delete any processed file freely.

## Scope — three parts, one theme (local-server file lifecycle)

### Part 1 — remove the dev video gate entirely

Delete ALL of:
- `BoardTemplates.video_needs_local_server()`.
- the `if file_kind == "video" and not self._video_enabled:` branch in `LabIntakeService.intake_file`.
- the whole `video_enabled` flag: constructor param + `__slots__` in `LabIntakeService`; `video_enabled=bool(settings.lab.bot_api_base_url)` in `lab/providers/intake.py`; the `video_enabled` param in `tests/lab/services/conftest.py::make_intake_service` + the E2E `_IntakeProvider`/`_harness`.
- the test `test_video_disabled_replies_without_queue`.
- the dev-flag mentions in the specs: the «Video needs the local server» row in `docs/lab/intake.md` "All strings" + the dev feature-flag note in `docs/lab/system/intake.md`.

After: the video branch ALWAYS runs `get_file → montage → operator`. Accepted trade-off: with no local server a video drop parks/errors instead of a clean refusal — acceptable because dev now always has the server (Part 2).

### Part 2 — dev runs a local Bot API server like prod (Variant A)

Keep the current dev flow (host `uvicorn` + `--reload` + ngrok); add ONE `telegram-bot-api` container beside it.
- New `deployment/compose.dev.yaml`: single `telegram-bot-api` service (`aiogram/telegram-bot-api` image, `--local`, `TELEGRAM_API_ID/HASH` from env, publish `8081:8081`, run as the host uid so the host app can read + delete the files).
- `.env.test` adds `TELEGRAM_API_ID`, `TELEGRAM_API_HASH` (owner, my.telegram.org) + `LAB__BOT_API_BASE_URL=http://localhost:8081` (the host talks to the container's **published** port → `localhost`, NOT the prod service-name `telegram-bot-api`).
- One-time `logOut` of the DEV bot (separate token, already in `.env.test`) from the cloud; the webhook stays via ngrok (the local server POSTs updates to the ngrok URL → host uvicorn — flow verified for prod, identical here).
- **Path-sharing crux:** in `--local` mode the server returns `file_path` as an absolute path inside ITS filesystem; the host uvicorn must see the file at the SAME path → folder-to-folder bind-mount. PREFER a home-dir path via the server's `--dir` (no sudo); if the image won't override the work dir, fall back to `/var/lib/telegram-bot-api` + a one-time `chown` to the host user.
- Dev run / logOut instructions go in `scripts/` — NOT `.claude/rules/dev-setup.md` (editing `.claude/rules/*` is FORBIDDEN).

### Part 3 — disk hygiene for ALL file types, dev AND prod

Env-agnostic cleanup so nothing accumulates wherever the local server runs:
- **Broaden the sweep** (`lab/services/lab_video_sweep.py` → rename concept to a general orphan sweep) to prune ALL stale files under the server's work dir, not just `_VIDEO_SUFFIXES`. Keep the per-file OSError isolation + the unexpected-error WARNING logging added in LAB2b post-work.
- **Delete the server copy on the photo/PDF path too** in `LabIntakeService` — today only the video's `local_video` + the /tmp scratch are unlinked; the photo path's server-side copy is never removed. Mirror the video cleanup for photo/PDF (the `_best_effort_unlink` helper already exists).
- The sweep root is currently hardcoded `/var/lib/telegram-bot-api` in `scheduled_jobs.py`; in dev the folder may be a home-dir path (Part 2) → make the root configurable / derived, not hardcoded.

Safe because `file_id` lives in the DB → `getFile` re-downloads on demand.

## Open questions for Plan/Execute

1. Dev file folder: home-dir (via `--dir`, no sudo) vs `/var/lib/telegram-bot-api` (+ chown). Default = home-dir.
2. Cleanup shape: broaden the sweep ONLY, delete-on-photo-path ONLY, or BOTH (recommend BOTH — finally = fast path, sweep = safety net, same as video today).
3. Sweep root config: new setting vs derive from `LAB__BOT_API_BASE_URL` context.

## File map (Execute)

| Path | Change |
|---|---|
| `lab/features/board/templates.py` | remove `video_needs_local_server()` |
| `lab/services/lab_intake_service.py` | remove video gate + `video_enabled`; delete server copy on photo/PDF path |
| `lab/providers/intake.py` | drop `video_enabled=...` |
| `lab/services/lab_video_sweep.py` | prune ALL file types (not just video); rename to a general orphan sweep |
| `scheduled_jobs.py` | configurable sweep root (dev home-dir vs prod /var/lib) |
| `deployment/compose.dev.yaml` | NEW — dev `telegram-bot-api` container (Variant A) |
| `.env.test` | `TELEGRAM_API_ID/HASH` + `LAB__BOT_API_BASE_URL=localhost:8081` |
| `scripts/` | dev run + dev-bot `logOut` runbook |
| `tests/lab/services/conftest.py`, E2E `_IntakeProvider`/`_harness` | drop `video_enabled` param |
| `tests/...` | remove `test_video_disabled_replies_without_queue`; add photo-copy-deleted + sweep-all-types tests |
| `docs/lab/intake.md` + `docs/lab/system/intake.md` | remove dev-flag mentions; document the universal cleanup |

## Spec impact (the mandatory pair)

- **Manager spec (`docs/lab/intake.md`)** — barely changes: the manager never saw dev internals; only removal of the «Video needs the local server» dev string. No new manager-visible behaviour (prod video already worked; cleanup is invisible).
- **System spec (`docs/lab/system/intake.md`)** — update: dev now runs the local server (compose.dev.yaml, env, logOut, path bind-mount); the sweep + per-file cleanup now cover ALL file types; sweep root configurable.

## Pre-mortem / risks

- Path-sharing wrong → host can't read the file_path the server returns → every intake parks. Mitigation: verify the bind-mount + `--dir` end-to-end with a real video before closing.
- uid mismatch (server vs host) → unlink PermissionError → silent orphan. Mitigation: run the container as the host uid (Part 2); the WARNING logging from LAB2b post-work surfaces it.
- Over-aggressive sweep deleting an IN-FLIGHT file the server just wrote but we haven't processed. Mitigation: age threshold (already `VIDEO_ORPHAN_AGE_S`) keeps only old orphans; keep a safe margin > max intake time.
- Dev-bot `logOut` from cloud is one-way for that session; ensure the separate dev token is used (not prod).

## Out of scope — separate phase: smart-normalizer УЗИ slotting (the "brain")

Recorded here so it isn't lost, but NOT built in LAB2c (different code: operator prompt + `apply_slotting` rules + `record_analysis` MCP schema; different risks). Owner vision: the normalizer should autonomously decide whether a file is a **raw УЗИ video** vs a **УЗИ заключение (document with the узист's conclusion)**, identify **which УЗИ region** (uterus / thyroid / breast / kidney / abdomen) to hit the right panel slot, and the УЗИ gate should be brain-driven + deterministic. Concretely this phase will:
- make the УЗИ gate deterministic (thread `file_kind` into slotting AND/OR make `is_ultrasound` a REQUIRED `record_analysis` field — owner leans toward required-MCP);
- stop requiring `is_form` for the raw VIDEO path (a clip is not a form) while KEEPING `is_form` for the УЗИ DOCUMENT path (a PDF заключение IS a form — confirmed against real samples, `reference_uzi_delivery_forms`);
- teach the operator prompt to distinguish raw-clip vs document-with-conclusion and to name the УЗИ region.
See `project_lab2b_postwork` + `reference_uzi_delivery_forms`. Sequence after LAB2c.

## Cycle

Design (this doc) → handoff → `/clear` → Plan (`superpowers:writing-plans` → `docs/plans/2026-06-27-lab2c-dev-parity.md`, TDD steps) → Execute → Post-work. No deploy `master`→`main` (treatment/analyses brains still unwired).
