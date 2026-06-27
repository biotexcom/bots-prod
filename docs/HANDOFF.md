# HANDOFF — live cursor for the phase(s) in flight

> ONE permanent file. There is one section per phase currently in flight
> (normally exactly one). A section is CREATED when its phase starts and DELETED
> at the phase's Post-work; the FILE itself is never deleted. Git history + the
> design/plan docs are the archive — deleting a section loses nothing.
>
> Editing/deleting THIS file is REQUIRED by the dev cycle, never forbidden.
> Rules: `CLAUDE.md` §"Hand-off file — MANDATORY" and
> `.claude/rules/development-plan.md` §"Hand-off file — MANDATORY".
>
> A fresh `/clear`'d session MUST read this file FIRST: find your section, read
> `NEXT:`, open the linked detail doc, then act. Write a section only for work
> YOU performed — never fabricate a hand-off without context.

## ngrok-removal
- Backlog: `.claude/rules/development-plan.md` → call_bot
- Details (all nuances): `docs/plans/2026-06-27-ngrok-removal-design.md`
- [x] Design   → 9c0a0b0b
- [ ] Plan
- [ ] Execute
- [ ] Post-work
- NEXT: Plan — `superpowers:writing-plans` → `docs/plans/2026-06-27-ngrok-removal.md`

## medtrack/LAB2c — dev parity + disk hygiene
- Backlog: `.claude/rules/development-plan.md` → ### medtrack (read the WHOLE file)
- Details (LOCKED decisions, 3 parts, gotchas): `docs/plans/2026-06-27-lab2c-dev-parity-design.md`
- [x] Design   → 68e0b986
- [ ] Plan
- [ ] Execute
- [ ] Post-work
- NEXT: Plan — `superpowers:writing-plans` (main context, subagents FORBIDDEN) → `docs/plans/2026-06-27-lab2c-dev-parity.md`; include the skill-read audit trail; FINAL task refreshes `docs/lab/system/intake.md`. INFRA only — NO manager skill spec, NO new RU/UZ strings, NO deploy.
- Watch (rest in the design doc): dev bot must be logOut-ed from the cloud Bot API once; telegram-bot-api container path MUST equal the bot-process path (folder-to-folder mount) or getFile on-disk paths break; the file sweep uses libs business time (`now_tashkent`/`business_today`, never naive/inline ZoneInfo); in modules with `pytestmark = asyncio(loop_scope="session")` do NOT add a per-test `@pytest.mark.asyncio`; `logOut` is an ops action, not a handler → no mock-server route.
