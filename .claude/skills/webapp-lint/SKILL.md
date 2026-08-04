---
name: webapp-lint
description: Run Biome linter + formatter on webapp JS/CSS files. Fix all issues.
---
Run Biome on webapp/ files. Fix all issues found.

## Steps
1. Run `~/.local/bin/biome check --write webapp/` (requires the global `biome` binary at that
   path — installed via `npm install -g @biomejs/biome`). If that binary is missing, fall back
   to `npx @biomejs/biome check --write webapp/`, which needs no global install (only network
   access to fetch the package on first run).
2. If BOTH the global binary and the `npx` fallback fail to run (command not found, no network,
   etc.) — STOP and report loudly: state plainly that the lint could not run and why, and that
   the changed files are UNLINTED. Never skip the step silently and claim the work is done.
3. If errors remain that Biome can't auto-fix — fix them manually
4. Show summary: files checked, issues fixed, remaining issues
