# optimizer/ — LAB-only self-optimization tooling

Home of clinic-bot's unattended self-optimization machinery (SELFOPT design:
`docs/development/plans/2026-06-26-selfopt-design.md`, §12/§15). LAB-box only —
the folder is in `.dockerignore` and NEVER ships in the prod image.

## Today (interim, shipped 2026-07-04 — design §15.8)
- `scripts/process_retro_weekly.sh` — unattended Saturday retro: headless `claude -p` runs the
  repo's `/process-retro` command with scoped tools; report → `docs/development/retro-reports/`,
  bookkeeping → `docs/development/process-observations.md`. Applying proposals stays with the owner.
- `systemd/process-retro.{service,timer}` — SOURCE OF TRUTH for the units installed at
  `/etc/systemd/system/` (Sat 05:00 UTC = 08:00 Tashkent, `Persistent=true`).
  After editing: `cp systemd/* /etc/systemd/system/ && systemctl daemon-reload`.

## Convention
Every future unattended job's files live HERE (`scripts/` + `systemd/`), never scattered around
the repo. A SECOND job is the signal to build SELFOPT-bootstrap properly (conductor, worktree
workers, gates, run journal, guard hooks — design §15) instead of adding standalone timers;
at bootstrap the Saturday retro becomes the conductor's first workload and its timer is retired.

## What does NOT live here
The `/process-retro` command (`.claude/commands/`), the observations accumulator and retro
reports (`docs/development/`) — they are the dev process of the repo itself.
