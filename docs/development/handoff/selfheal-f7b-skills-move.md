# Hand-off — selfheal-f7b — skills move

**Backlog row:** `docs/development/backlog.md` → section «selfheal (autonomous
self-repair machine…)» → "selfheal-f7b — skills move".
**Design:** `docs/development/plans/2026-08-18-selfheal-f7b-skills-move-design.md`
(READ FIRST — the full spec; §2 owner decisions are settled, do not reopen).
**Plan:** — not written yet.

## Checklist
- [x] Design · commits `cf33fe736` (authored in the ф7 split session) +
  `1311d2ea0` (2026-08-19: the owner ordered a dedicated Design session over
  it — every measurement re-derived, membership table §3, relocation map §5a,
  grill §6a/§6b; owner approved in chat)
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Phase 2 of 2 of the skills restructure — the CONTENT move, no engine code. 27
home skills at `~/.claude/skills` → 4 gerund-named group folders of ≤250-line
flat parts under `.claude/skills/` (`writing-python` ·
`building-telegram-bots` · `building-webapps` · `running-infra`); 3
doing-tools (`pre-mortem`, `tighten-types`, `try-except`) → `.claude/commands/`;
the `test-quality` name collision resolved by the split in design §4. Six
independently revertable commits (design §5). Verbatim moves with exactly ONE
permitted change: pointer conversion of volatile facts. Verified by the next
two Saturday runs, not by a clean diff (design §9 DoD).

## LOCKED decisions
Design §2 (owner, settled): 250-line cap · everything moves into this repo ·
gerund names · the `dev/` group is CUT · doing-skills become commands,
telling-skills become parts · verbatim moves + pointer conversion only.
From f7a's close (new — each verified at seed time, 2026-08-19):
- **The post-move comparison re-run is CUT — owner 2026-08-19** («давай
  удалим чтобы 7b не делал это тоже … это бесполезная работа»), after he had
  already closed the pre-move top-up the same day. The baseline stands as
  HISTORY (haiku 80/80, 48 correct · sonnet a fixed 37-query subset · opus
  absent — `tooling/skills/trigger_bank/baseline/README.md`), and design
  DoD 3 now prescribes the FORWARD substitute: evaluate each NEW group
  description at authoring time with skill-creator's own eval, fed from the
  harvested bank questions. Banks + runner stay UNTIL those evals ran, then
  B6 DELETES the whole trigger-bank material (banks · runner · baseline ·
  their three test files) — owner 2026-08-19; ONLY `retired.json` stays in
  place, because the description-union guard
  (`tests/test_skill_descriptions.py`) reads it there.
- **`migrate_passports.py` validates the mapping loudly** (f7a Post-work):
  empty `new_paths` and a shared target without EXACTLY ONE dominant claimant
  raise (`ConflictingClaim`); a path repeated inside one move's list is
  deduped. The f7b mapping must name one dominant per shared target.
- **The old-row → part mapping is f7b-time INPUT DATA** — authored here,
  fed as `moves.json`; dry-run is the default, `--apply` writes.
- **`retired.json` is read by the description-union guard ONLY** (the runner
  never reads it — a stale comment claiming otherwise was fixed at Post-work).
- Restore point: `~/.claude` commit `2101ccd` («snapshot(skills): restore
  point for all 27 global skills before the phase-7 merge») — verified
  present 2026-08-19.

## SCOPE of next step
Plan stage: turn design §5's six commits (B1 tools move · B2–B5 one commit
per group · B6 cleanup) into a zero-context TDD plan. The plan must decide
per-part clocks (f7a registered 139 parts CLOCKLESS; f7b sets each
deliberately — the design's B2-B5 clock bullet gives the default: inherit the
head's rot class; clockless only for pointer-converted parts), author the
four group index `SKILL.md` files (the only new writing; §3's membership
table is explicit now; §6's 1,536-char listing cap binds each description),
write the `moves.json` passport mapping, task every repoint from the §5a
relocation map (re-grep at Plan), and run skill-creator's eval over each new
group description at authoring time — harvested questions cover only
running-infra + writing-python; telegram-bots + webapps eval questions are
authored NEW (DoD 3). NO post-move trigger-bank re-run (cut, see LOCKED).

## READ-FIRST
1. The design, in full — §4 (`test-quality` split), §5 (six commits), §5a
   (relocation map → the repoint tasks) and §3's membership table drive the
   task graph.
2. `tooling/skills/trigger_bank/baseline/README.md` — the FINAL baseline
   state and exactly what f7b may compare against.
3. `docs/system/tooling/selfheal.md` §«The home lane» + §`artifacts` — the
   shipped custody mechanics this move rides on (parts, `parent_id`, cascade,
   clockless rule).
4. `tooling/selfheal/migrate_passports.py` module docstring — the mapping
   format and its loud-failure contract.
5. `.claude/rules/selfheal.md` §Doors — `door_skill` is OPEN; hooks and
   `settings.json` are NOT touched by this phase.

## GOTCHAS
- **The four bank SOURCES still exist** under `~/.claude/skills/*-workspace/`
  (13 workspace dirs verified 2026-08-19) and `others/dry-skill-workspace/`
  — the harvest stays verifiable against them until B6 deletes them; deleting
  them EARLIER orphans the verification.
- **No trigger-bank re-run at all** — the comparison was cut by the owner
  (LOCKED above); do not resurrect it at Plan out of habit. The banks feed
  skill-creator's per-description eval and are then DELETED in B6 (design's
  B6 list names exactly what goes and the one file that stays) — sequence
  matters: evals FIRST, deletion after.
- **`artifacts.has_probe_bank` has no writer** (repair 1213) — deliberately
  out of f7a's scope; if f7b wants the flag truthful for the four banks it
  must add the writer or journal again.
- **The size guard walks parts repo-wide** (`tests/test_skill_size_drift.py`),
  the link guard checks ANCHORS, and the description-union guard reads
  `retired.json` — all three go red on a careless move; they are the phase's
  own DoD 4, not obstacles.
- **Free migration number is a CHECK, not a number:** `ls
  tooling/selfheal/db/migrations/`; `tests/tooling/selfheal/test_migrate.py::
  _MIGRATION_FILES` must be bumped in the SAME task as any new file.
- **`tests/` mypy sits AT its ceiling** (guard `_TESTS_MYPY_CEILING`, ceiling
  and count both 24 at f7a close — re-derive with `uv run mypy tests/`); any
  new error must be fixed, not absorbed.
- The design's «18 of 27 heads over the cap» and line totals were re-measured
  2026-08-19 (the Design session; §3's membership table is their witness) —
  still re-derive at Plan before cutting parts; the estate moves under you.
- DB tests need the test-PG container (`docker compose -f
  deployment/dev/compose.test.yaml up -d`) or every selfheal DB test SKIPS.

## NOT DONE / residual (mandatory)
- No Execute work has started — the Design stage only verified and amended
  the doc (`1311d2ea0`); the skills estate itself is untouched.
- Design §1's session-list counts (82 bare · ~101 in-repo · ~83 after) were
  NOT re-derived 2026-08-19 — they need a live-session count, too costly for
  a verification pass; they stay design-time measurements (2026-08-18) and
  nothing downstream binds on them.
- The pre-move baseline stays partial forever (haiku full · sonnet 37 · opus
  none) and the comparison it existed for is CUT — both by the owner's word,
  2026-08-19. If anyone proposes restoring the re-run, that is HIS decision
  to reopen, not the Plan session's.
- Selfheal observations journaled this session: 2 — repair 1219 (open,
  launchable, owner-ordered in chat 2026-08-19): dev-design §9 must require
  enumerating members whenever a count is stated; repair 1220 (open,
  launchable, owner-initiated same day): process.md's session-END improvement
  bullet must name the proposal's FORM — a journal row + a saturday chat
  line, not a chat-only owner question. The other candidate findings were
  design-doc defects, fixed IN the doc this stage.

## Self-review (mandatory)
- Design-session pass (2026-08-19): costliest miss found — the ф7 split
  session encoded group membership ONLY in line totals, and this session had
  to reconstruct it by matching subset sums; fixed with §3's explicit table.
  Habit to keep: wherever a design states counts, enumerate the members in
  the same breath. Time leak: none material (zero agents; two vendor fetches
  + greps, minutes each).
- (seed-time pass, kept for the record): every carried claim was re-verified
  at seed time — restore point `2101ccd` via `git -C ~/.claude log`,
  workspace dirs via `ls`, baseline numbers via `jq` over the committed
  JSONL, `ConflictingClaim` via its green tests.

## NEXT
Plan — invoke `dev-plan` (fresh `/clear`'d session; session model per
`.claude/rules/agent-models.md` = Opus 5 + xhigh) →
`docs/development/plans/2026-08-18-selfheal-f7b-skills-move-plan.md`.

## OUT of scope
- Engine code (`tooling/selfheal/**`) — f7a built it; f7b only feeds it data.
- The COMMAND freshness CHECK — `selfheal-f10`'s.
- `.claude/settings.json` — owner's button, forever.
- Prod brains (`ai/**`) — `door_brain` closed; no prod skill gets parts.
- The usage-counter fix and retirement pass — `selfheal-f10`'s.
