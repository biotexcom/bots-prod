# Clinic Bot
Monorepo of the clinic's Telegram surfaces: обзвон (`apps/call_bot`) · потенциальные (`apps/potential`) · lab (`apps/lab`) · doctor (`apps/doctor`) · qa assistant (`apps/qa`) · ad intake (`apps/ad_telegram`) · Mini App (`webapp/`). A new project must NOT grow this file.

## Development process — MANDATORY
Every feature moves through Design → Plan → Execute → Post-work, each a FRESH `/clear`'d session.
At session START read `.claude/rules/process.md` (the route) and follow it EXACTLY.

## Self-heal order — MANDATORY
Tripping over a broken instruction = an estate defect → repair it through an open door or
journal it to the selfheal DB — never walk past silently (doors + ruler:
`.claude/rules/selfheal.md`). After significant work: self-review with fresh eyes (ruler §9).
Never grade your own repair.

## Principles — MANDATORY, one line each
- STRICT ENGLISH everywhere — code, comments, any file, backlog, commits. The exceptions are enumerated by skills/rules: user-facing strings via `_t(ru, uz)`, RU/UZ verbatim tables, persisted RU enums.
- Evidence or it didn't happen — every "done / clean / green / verified" claim carries its proof: the command + result, a file:line, or a commit sha. A claim you cannot prove is written as NOT DONE.
- Throwaway files ONLY in `others/` (gitignored). Owner-granted exception: `docs/compact-snapshots/` (gitignored, drift-locked).
- Scalability without littering — no new files at the repo root; a new thing = a folder designed for growth; tools live in the tools' home.
- Reuse before new — check the `dry` catalog before authoring any component; rule of three, no speculative abstraction.
- Doors — `settings.json`: owner's button, FOREVER. Prod brains (`ai/**`): owner's button for now, opening per surface once that surface has a frozen probe bank. Hooks: OPEN, battery-gated. Every other estate door: the table in `.claude/rules/selfheal.md`, whose live values are the selfheal DB's `state` rows.
- Git — `master` = dev, `main` = prod. Any push or deploy: owner's explicit ask. Only the dev cycle's own commits are pre-authorized (`.claude/rules/process.md`).
- Claude budget — every Claude surface runs on the shared Max 20x subscription; the scarce resource is the shared RATE LIMIT, not dollars. Detail: `.claude/rules/claude-budget.md`.

## Where to find things
- Feature behaviour truth (consult BEFORE changing a feature): `docs/system/apps/<proj>/` + `docs/system/libs/`; user-behavior skills: `ai/surfaces/qa-assistant/<proj>/skills/`.
- Technical knowledge: skills, found by description. Reuse: the `dry` skill. Estate repair: `harden-skill` + `.claude/rules/selfheal.md`.
- Process route: `.claude/rules/process.md`; stage skills `.claude/skills/dev-*`. Lint/types: `/lint`.
- Code rules (auto-load): `.claude/rules/*.md`. Backlog: `docs/development/backlog.md`; designs+plans: `docs/development/plans/`; hand-offs: `docs/development/handoff/`.

# Compact instructions
When compacting, ALWAYS preserve: the current stage/task and its exact next step · open owner questions and his answers · exact paths of files being edited · exact error texts · uncommitted-work state. A pre-compaction snapshot of this session lives in `docs/compact-snapshots/` (gitignored) — grep it selectively, never read it whole.
