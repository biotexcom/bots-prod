# Development Plan — Status Tracker
## Rule: Phase ↔ Rules sync (MANDATORY)
When adding a new phase, specify which `.claude/rules/*.md` and `CLAUDE.md` sections need updating after implementation. List exact files and what changes. This ensures rules always match the current code.
## Current Phase: 33 ✅
Source: `call-bot-architecture-plan.md`.
Full phase history: `git log --oneline`. Completed phases: 17–33.
## Phase 33 — Startup bug fix + Redis client retry + production hardening (d218e91)
All tasks done (task 1 was done in Phase 31, tasks 2–9 implemented here).
**Rules to update:**
- `main.md`: shutdown pattern (resilient try/except per step)
- `error-handling.md`: Redis retry strategy (ConnectionPool level, not per-call)
- `security.md`: webhook secret must use `hmac.compare_digest()`
## Plan Quality Checklist (MANDATORY)
Before writing any implementation plan (`docs/plans/`), read these global skills FIRST:
- `~/.claude/skills/python-design-patterns/SKILL.md` — patterns, SOLID, no God classes, no unnecessary abstractions
- `~/.claude/skills/python-performance/SKILL.md` — optimal data structures, no O(n²), lazy vs eager, caching
- `~/.claude/skills/supabase-postgres-best-practices/SKILL.md` — indexes on WHERE/JOIN/FK, data types, N+1, keyset pagination
Then write the plan applying this knowledge. Skipping is **not allowed**.
## Workflow
- One phase = one clean session
- Plan checklist BEFORE writing code (see above)
- Full cycle after phase: /lint → /test → /test-quality → /audit → /commit → /progress
- Minimal cycle for small fixes: /lint → /test → /commit
- Do NOT start the next phase without /clear — stale context causes mistakes
