# Hand-off — selfheal-f7b — skills move

**Backlog row:** `docs/development/backlog.md` → section «selfheal (autonomous
self-repair machine…)» → "selfheal-f7b — skills move".
**Design:** `docs/development/plans/2026-08-18-selfheal-f7b-skills-move-design.md`
(READ FIRST — the full spec; §2 owner decisions are settled, do not reopen).
**Plan:** `docs/development/plans/2026-08-18-selfheal-f7b-skills-move-plan.md`
(1,118 lines — READ IN FULL; it carries the move map, not a description of it).

## Checklist
- [x] Design · commits `cf33fe736` (authored in the ф7 split session) +
  `1311d2ea0` (2026-08-19: the owner ordered a dedicated Design session over
  it — every measurement re-derived, membership table §3, relocation map §5a,
  grill §6a/§6b; owner approved in chat)
- [x] Plan · commit `61dbe24e8`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Phase 2 of 2 of the skills restructure — the CONTENT move, no engine code. 27
home skills at `~/.claude/skills` → 4 gerund-named group folders of ≤250-line
flat parts under `.claude/skills/` (`writing-python` ·
`building-telegram-bots` · `building-webapps` · `running-infra`); 3
doing-tools (`pre-mortem`, `tighten-types`, `try-except`) → `.claude/commands/`;
the `test-quality` name collision resolved by the split in design §4. Six
independently revertable commits (design §5). Verbatim moves apart from three
enumerated permitted changes (plan N3) plus pointer conversion (N4). Verified
by the next two Saturday runs, not by a clean diff (design §9 DoD 6).

## LOCKED decisions
Design §2 (owner, settled): 250-line cap · everything moves into this repo ·
gerund names · the `dev/` group is CUT · doing-skills become commands,
telling-skills become parts · verbatim moves + pointer conversion only.
From f7a's close (each verified at seed time, 2026-08-19):
- **The post-move comparison re-run is CUT — owner 2026-08-19** («давай
  удалим чтобы 7b не делал это тоже … это бесполезная работа»), after he had
  already closed the pre-move top-up the same day. The baseline stands as
  HISTORY (haiku 80/80, 48 correct · sonnet a fixed 37-query subset · opus
  absent — `tooling/skills/trigger_bank/baseline/README.md`), and design
  DoD 3 prescribes the FORWARD substitute: evaluate each NEW group
  description at authoring time with skill-creator's own eval, fed from the
  harvested bank questions. Banks + runner stay UNTIL those evals ran, then
  B6 DELETES the whole trigger-bank material — owner 2026-08-19; ONLY
  `retired.json` stays in place, because the description-union guard
  (`tests/test_skill_descriptions.py`) reads it there.
- **`migrate_passports.py` validates the mapping loudly** (f7a Post-work):
  empty `new_paths` and a shared target without EXACTLY ONE dominant claimant
  raise (`ConflictingClaim`); a path repeated inside one move's list is
  deduped. Re-verified at Plan by reading the module: the f7b mapping needs
  NO `dominant` flag anywhere, because plan §6 gives every target exactly one
  source.
- **The old-row → part mapping is f7b-time INPUT DATA** — authored in the
  plan's §6, fed as `moves.json`; dry-run is the default, `--apply` writes.
- Restore point: `~/.claude` commit `2101ccd` («snapshot(skills): restore
  point for all 27 global skills before the phase-7 merge») — re-verified
  reachable 2026-08-19 at Plan (`git -C ~/.claude log --oneline -1 2101ccd`).

New at Plan (each closed in the plan's §3 Clarify log; the owner may veto any
of the three GAP resolutions before Execute starts):
- **`pre-mortem` and `try-except` do NOT fit `.claude/commands/`** — the house
  cap guard covers `.claude/commands/**` as well as `.claude/skills/**`
  (`tests/test_skill_size_drift.py:36-45`, read this session), and they are
  293 and 349 lines. Both split procedure/knowledge and ride **B2**, exactly
  as design §4 does for `test-quality`. B1 therefore moves `tighten-types`
  (245 lines) alone.
- **`retired.json` is an f7b deliverable the design never tasked** — each
  group task fills its own rows so the guard goes green inside the same
  commit that retires the names.
- **B1 needs its own registry migration too**, or the three tools' passports
  die silently.
- **The binding description limit is 1,024 chars**, not the 1,536 listing cap
  (design §6 has the comparison backwards; harmless, the plan uses 1,024).
  Source: platform.claude.com/…/agent-skills/best-practices, fetched
  2026-08-19.
- **`description:` must be ONE physical line** — `test_skill_descriptions.py`
  matches `^description:\s*(.+)$`, so a YAML folded scalar (`description: >`,
  which `python-idioms` uses today) captures `">"` and makes every retired
  trigger report missing.

## SCOPE of next step
Execute stage: work the plan's 12 tasks in order, landing the design's six
commits B1-B6. T1 writes the harden marker and captures the baseline; T2 adds
`tests/test_skill_parts_shape.py`; T3 lands B1; T4-T11 land one group per
commit (parts → index → `retired.json` rows → seeder → `migrate_passports` →
skill-creator eval); T12 lands B6 (empty the home estate, delete the
trigger-bank material, sync `docs/system/tooling/selfheal.md` +
`harden-skill`, journal the four selfheal rows). Every task's DoD names its
command and its expected output; nothing is left to invent.

## READ-FIRST
1. **The plan, in full** — §6 (the move map) and §2 (the norms) are the
   working documents; §3 (Clarify log) explains every decision that is not in
   the design.
2. The design, in full — §4 (`test-quality` split), §5 (six commits), §5a
   (relocation map) and §3's membership table.
3. `tooling/selfheal/migrate_passports.py` module docstring — the mapping
   format and its loud-failure contract.
4. `docs/system/tooling/selfheal.md` §«The home lane» + §`artifacts` — the
   shipped custody mechanics this move rides on.
5. `.claude/rules/selfheal.md` §Doors — `door_skill` is OPEN; hooks and
   `settings.json` are NOT touched by this phase.

## GOTCHAS
- **The harden gate blocks ~230 of this phase's writes.**
  `.claude/hooks/require-harden-marker.sh` blocks every `Edit`/`Write` into
  `.claude/{skills,commands,rules,hooks}/` unless `others/harden/marker.md`
  carries BOTH a `docs-fetch:` and a `form:` line. Write it FIRST (plan T1) —
  otherwise the very first part write is refused.
- **`migrate_passports` needs the parts to EXIST as registry rows first.**
  `_resolve` raises `UnknownArtifact` unless the old path AND every new path
  are live rows, so the order inside every group task is: create parts → run
  `seed_estate` → dry-run the migration → `--apply`. Reversing it fails loud,
  which is the good case; skipping the seeder entirely is what loses passports.
- **A Contents list costs lines.** Cut every part to ≤230 lines BEFORE
  inserting its `## Contents` (plan N11). Six parts were re-cut at Plan for
  exactly this reason; the trap is real, not theoretical.
- **`/prove-pure-move` will NOT print `IDENTICAL`** — frontmatter strips show
  as `<`, Contents lists as `>`, path rewrites as pairs. Eyeball each against
  plan N3/N4; anything else is a real violation.
- **`run_eval.py` writes into the live repo.** It creates
  `.claude/commands/<name>-skill-<uuid8>.md` per query and unlinks it in a
  `finally`. Probed at Plan: no orphan remained. Still `ls .claude/commands/`
  and `git status --short` after every eval, and never run one concurrently
  with `pytest`. A subprocess exception is counted as a NON-trigger, so
  re-run any FAILING POSITIVE alone before believing it.
- **Anchored links exist in two webapp parts.** `webapp-styles`'
  `component-patterns.md` and `webview-gotchas.md` carry explicit `{#anchor}`
  ids; the link guard checks anchors, so re-point every hit after the cut
  (plan §6 carries the grep).
- **The four bank SOURCES still exist** under `~/.claude/skills/*-workspace/`
  (13 workspace dirs, re-counted 2026-08-19) and `others/dry-skill-workspace/`
  — the harvest stays verifiable against them until B6 deletes them; deleting
  them EARLIER orphans the verification.
- **No trigger-bank re-run at all** — the comparison was cut by the owner
  (LOCKED above); do not resurrect it at Execute out of habit. Evals FIRST,
  deletion after.
- **`artifacts.has_probe_bank` has no writer** (repair 1213) — out of scope;
  journal again in B6 rather than fixing.
- **The size guard walks parts repo-wide**, the link guard checks ANCHORS,
  and the description-union guard reads `retired.json` — all three go red on
  a careless move; they are the phase's own DoD 4, not obstacles.
- **Free migration number is a CHECK, not a number:**
  `ls tooling/selfheal/db/migrations/`; `tests/tooling/selfheal/test_migrate.py::_MIGRATION_FILES`
  must be bumped in the SAME task as any new file. This phase expects to add
  none (no schema change) — verify rather than assume.
- **`tests/` mypy sits AT its ceiling** — re-derive with
  `uv run mypy tests/ | grep -c '^tests/.*: error:'` and compare against
  `_TESTS_MYPY_CEILING` in `tests/test_rule_guards_drift.py`; any new error is
  this phase's and must be fixed, not absorbed. Measured 24 at f7a close.
- **DB tests need the test-PG container** (`docker compose -f
  deployment/dev/compose.test.yaml up -d`) or every selfheal DB test SKIPS.
- **The estate moves under you** — every measurement in the plan was
  re-derived 2026-08-19, but re-derive again before cutting: the plan's own
  §6 line ranges are 1-indexed against the sources AS THEY WERE that day.

## NOT DONE / residual (mandatory)
- No Execute work has started — the skills estate itself is untouched. This
  stage produced documents only (`git status` clean apart from them).
- Design §1's session-list counts (82 bare · ~101 in-repo · ~83 after) were
  NOT re-derived (they need a live-session count, too costly for a planning
  pass). They stay design-time measurements (2026-08-18); nothing downstream
  binds on them.
- The 73 one-to-one part names are given as a RULE plus four worked examples,
  not as 73 enumerated rows. The rule is mechanical (`<slug>-<stem minus any
  word already in the slug>.md`) and the plan tells Execute to regenerate the
  full list and paste it into the commit message — but the list itself was
  not written out at Plan.
- The four group INDEX files are specified by shape, description text and
  routing rule; their 244 individual "open when…" lines are Execute's
  writing, not the plan's.
- The eval question sets are specified by source, size and balance (5 positive
  + 3 negative per group) but were not assembled — the harvest happens in the
  group's own task.
- **Two of the three GAP resolutions above change the shape of B1/B2** versus
  the design's letter. They are reported to the owner as 🟡 findings; if he
  vetoes, Execute must stop and return to Design rather than improvise.
- The pre-move baseline stays partial forever (haiku full · sonnet 37 · opus
  none) and the comparison it existed for is CUT — both by the owner's word,
  2026-08-19. Restoring the re-run is HIS decision, not Execute's.
- Selfheal observations journaled this session: **1** — the pre-existing
  part-shape violations found by running the new guards unscoped
  (`dev-plan/self-verify-items.md` and
  `harden-skill/{brain-template,rules,self-check,skills}.md` over 100 lines
  with no Contents list; ~20 part→part links in `harden-skill` + `dry`). It is
  recorded in the plan as a T12 journal item rather than filed today, because
  the artifact it belongs against (the four group dirs' guard) does not exist
  until B1 lands. The two rows the Design session filed — repair 1219
  (dev-design §9 must require enumerating members whenever a count is stated)
  and repair 1220 (process.md must name the FORM of a session-end improvement
  proposal) — are unchanged and still open.

## Self-review (mandatory)
- **What I missed until late:** I wrote the guard test into the plan and
  nearly shipped it unrun. Extracting and running it turned up three lint
  findings AND the fact that both live assertions are red on pre-existing
  parts — which changed the guards' scope. Habit to keep: any code snippet a
  plan hands an executor is RUN at Plan, not forecast.
- **What I did twice:** the cut arithmetic. I set the section ranges from the
  heading inventory, then had to re-check all 63 rows against the 250 cap once
  I realised the Contents insertion adds lines. Doing the headroom rule (N11)
  first would have made it one pass.
- **What could be simpler:** the 1:1 naming rule is stated with examples
  instead of enumerated. It is mechanical, but it is the one place Execute has
  to compute rather than read — a generated list pasted into the plan would
  have removed the last computation.
- **Where time leaked:** deliberating part NAMES for the cut files. The W3C
  "no ordinals, no status words" constraint made several boundaries a naming
  problem rather than a cutting problem; two rows still ended up with an
  explicit rename instruction because the source sections are literally called
  CRITICAL/HIGH/MEDIUM.

## NEXT
Execute — invoke `dev-execute` (fresh `/clear`'d session; session model per
`.claude/rules/agent-models.md` = Opus 5 + xhigh) → the six commits B1-B6 on
`master`.

## OUT of scope
- Engine code (`tooling/selfheal/**`) — f7a built it; f7b only feeds it data
  and RUNS it.
- The COMMAND freshness CHECK — `selfheal-f10`'s.
- `.claude/settings.json` — owner's button, forever (its two
  `~/.claude/skills` entries stay untouched and go harmlessly vacuous).
- Prod brains (`ai/**`) — `door_brain` closed; no prod skill gets parts.
- The usage-counter fix and retirement pass — `selfheal-f10`'s.
- Fixing the pre-existing part-shape violations in `harden-skill` / `dry` /
  `dev-plan` — inherited RED, journalled, not this phase's.
