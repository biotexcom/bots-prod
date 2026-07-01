# Cleanup-on-deploy runbook (restructure delta) — NOT yet executed

One-time host actions for the FIRST deploy of the restructured image (`apps.<proj>` layout,
`ai/**` shipped as committed files, no build-script phase). This phase WROTE this list; it ran
nothing. Run on the prod host during the next *separately-authorized* deploy.

## On the prod host (`/opt/bots-prod`)
- [ ] Pull the new image; `docker compose up -d` recreates only changed containers.
- [ ] Remove stale build artifacts from the OLD image era, if present in any bind mount:
      `/app/scripts` brain-setup outputs, old `qa-assistant/` / `potential-normalizer/`
      assembled bundles (brains now ship inside the image at `/app/ai/**`).
- [ ] Clear the SDK auto-memory volume per the claude-sdk-memory deploy note:
      `docker compose exec api rm -rf /app/.claude/projects` (then it rebuilds clean;
      `cleanupPeriodDays: 7` keeps it bounded).
- [ ] Confirm no container references a pre-`apps/` import path:
      `docker compose exec api python -Ic "import main"` succeeds.
- [ ] `docker image prune -f` to drop superseded layers.

## Do NOT
- Touch prod secrets, scaling, or DB data — out of this phase's scope.
- Apply the test container's durability-off flags to the prod Postgres.
