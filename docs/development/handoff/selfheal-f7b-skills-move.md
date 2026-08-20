# Hand-off — selfheal-f7b — skills move

**Backlog row:** `docs/development/backlog.md` → section «selfheal (autonomous
self-repair machine…)» → "selfheal-f7b — skills move".
**Design:** `docs/development/plans/2026-08-18-selfheal-f7b-skills-move-design.md`
(READ FIRST — the full spec; §2 owner decisions are settled, do not reopen).
**Plan:** `docs/development/plans/2026-08-18-selfheal-f7b-skills-move-plan.md`
(1,195 lines — carries four Execute-time amendments, each marked in place).

## Checklist
- [x] Design · commits `cf33fe736` + `1311d2ea0`
- [x] Plan · commit `61dbe24e8`
- [x] Execute · commits `f0e40993e` (B1) · `137759ba5` (B2) · `8b1d1d0ff` (B3) ·
  `f70d924d8` (B4) · `2c9d9e145` (B5) · `83b7dadd9` (B6), plus `abfb8c83c`
  (owner-found frontmatter fix) and four plan amendments (`a6f5802a3`,
  `0110d6722`, `83aa1e6dc`, `0fec01080`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Phase 2 of 2 of the skills restructure — the CONTENT move. DONE: 27 home skills
left `~/.claude/skills`, which is now EMPTY. 23 knowledge skills became **251
flat parts** across four gerund-named groups under `.claude/skills/`
(`writing-python` 61 · `building-telegram-bots` 51 · `building-webapps` 56 ·
`running-infra` 83), each with an index `SKILL.md`; three doing-tools became
`.claude/commands/`; `test-quality` split. Every part is ≤250 lines and carries
a Contents list when over 100.

## LOCKED decisions
Design §2 (owner, settled): 250-line cap · everything moves into this repo ·
gerund names · the `dev/` group is CUT · doing-skills become commands,
telling-skills become parts · verbatim moves + pointer conversion only.
- **The post-move comparison re-run is CUT — owner 2026-08-19.** Its forward
  substitute (per-group description evals) RAN; results below.
- **The emoji ZWJ carve-out is owner-approved (2026-08-19, in chat: «разрешаю
  делай»)** — the invisible-Unicode guard ignores U+200D only between two
  emoji. The DB-write sanitizer `strip_invisible` was NOT touched.
- Restore point: `~/.claude` commit `2101ccd` — re-verified reachable this
  session (`git -C /root/.claude log --oneline -1 2101ccd`). It is a SNAPSHOT
  older than the state that moved: the home skills were edited after it, so a
  diff against it shows those edits plus this phase's own enumerated rewrites.
- **The command/knowledge split STAYS — owner 2026-08-20 («конечно
  оставляем»), decided WITH the contrary evidence in hand.** The vendor has
  merged commands and skills: code.claude.com/docs/en/skills, fetched
  2026-08-20, says a file at `.claude/commands/deploy.md` and a skill at
  `.claude/skills/deploy/SKILL.md` "both create `/deploy` and work the same
  way", and a skill FOLDER may hold its own supporting files and control who
  invokes it (`disable-model-invocation` / `user-invocable`). So design §2.5's
  "doing-skills become commands, telling-skills become parts" now rests on a
  distinction the vendor removed, and the native shape for `try-except` would
  have been its own skill folder rather than a command pointing across the
  estate. The owner was shown both trees and chose to keep what is built.
  Journalled as repair 1232 — do NOT re-open it as an Execute-level fix; it
  reaches the doors table, `harden-skill`'s routing and
  `test_no_model_invocation_flags`, so it is design-level work if ever taken up.
- **Four plan amendments, each committed BEFORE the code it governs** — N2
  (carve by line-range, never retype) · N3.3 (a tail part gains an authored H1;
  a stale TOC is replaced in place) · Q8 (the eval runs on `sonnet`, and an
  all-zero sweep is an INSTRUMENT verdict, never a description verdict) · N11
  (the Contents headroom binds 1:1 rows too).

## SCOPE of next step
**The owner's mandatory skill-creator order is ALREADY DONE — `5e12936cb`.** He
ordered it for Post-work 2026-08-20, then asked this session to do it instead
(«ты сам проверишь вместо пост ворк?»), so it ran here. Post-work VERIFIES, it
does not redo. What landed: skill-creator invoked as a skill, its authoring
guidance applied — its own diagnosis is our exact symptom ("Claude has a
tendency to UNDERTRIGGER skills… make the descriptions a little bit 'pushy'") —
and each of the four descriptions gained one clause telling the reader to open
it even when the request looks too small or names none of its topics. Measured
on the same eval sets, before -> after: writing-python 7/8 -> 8/8 ·
building-telegram-bots 8/8 -> 8/8 · building-webapps 6/8 -> 7/8 ·
running-infra 6/8 -> 6/8; total 27/32 -> 29/32.
**Read that as weak evidence, not a win.** The first pass put telegram at 7/8
and the drop did not reproduce (the failing query re-ran 3/3), so ±1 per group
is inside this instrument's noise at two runs per query. The solid part is the
risk that mattered: all 12 negatives stayed silent in both passes and each
landed in the correct sibling group, so pushiness did not become "I belong
everywhere". If Post-work wants a firmer number, re-run at
`--runs-per-query 3` or better; the eval sets and the harness are in
`others/f7b/`.
**What is left undone and why:** `running-infra` did not move. Its two misses
are concrete code tasks ("write a repository class that stores sessions in
Redis"), which is the shape skill-creator's own §"How skill triggering works"
says will not trigger a skill however good the description — Claude handles it
directly. Do NOT rewrite that description to chase them; that trades a working
description for a measurement artifact.

Should Post-work want to go further than this pass, the original instructions
follow — including the trap that makes the vendor's automated loop unusable:
1. **The trap — `skill-creator`'s OWN optimisation loop is unusable here, and
   running it anyway is WORSE than doing nothing.** `run_eval.py` cannot see an
   existing skill: it installs the description as a temp command named
   `<skill>-skill-<uuid8>` and counts a trigger only when the model invokes THAT
   name (`run_eval.py:52,147,164`). Our skills exist, so the model invokes the
   real name and every query scores 0.00 whatever the description says —
   measured on both haiku and sonnet, and it cost this session about an hour
   (repair 1225). **`run_loop.py` inherits it**: it imports `run_eval` at
   line 20 and calls it at line 89, so all 5 iterations would score 0.00, and
   the loop would then pick `best_description` by a meaningless test score —
   replacing hand-written descriptions that MEASURABLY work with ones chosen by
   noise. Do not run `python -m scripts.run_loop` against a live group.
   **Use skill-creator's BRAIN, not its broken measurement:**
   - Take its §"Description Optimization" Step 1 guidance verbatim — it is the
     genuinely valuable part. 20 queries per group, 8-10 positive and 8-10
     negative, and the negatives must be NEAR-MISSES ("queries that share
     keywords or concepts with the skill but actually need something
     different"), not obvious non-matches. Realistic phrasing: file paths, real
     column names, typos, casual speech. This is strictly better than the eval
     sets this phase used, which were harvested from banks written for the OLD
     skills and are therefore friendly to the very text they measure.
   - Measure with `others/f7b/trigger_eval.py` (below), which reads whether the
     session invoked the group Skill or opened one of its parts.
   - Feed the measured results to `scripts/improve_description.py`, which is
     independent of the broken detector — it takes eval RESULTS plus the current
     description and calls Claude for a better one. Its input shape is
     `run_eval`'s output (`{skill_name, description, results:[{query,
     should_trigger, trigger_rate, triggers, runs, pass}], summary}`);
     `trigger_eval.py` emits the same fields except `hits` instead of
     `triggers`, so a few-line adapter is all that stands between them.
   - Iterate by hand 2-3 times and keep the description whose HELD-OUT score is
     best, not the one that scores best on the queries it was tuned on.
   **Also read its §"How skill triggering works" before judging any score:**
   "Claude only consults skills for tasks it can't easily handle on its own —
   simple, one-step queries may not trigger a skill even if the description
   matches perfectly." That is the documented explanation for this phase's two
   6/8 groups: their misses were questions phrased as concrete code tasks, where
   the session went to the project's own code. Those are measurement artifacts,
   NOT description defects — do not "fix" a description to chase them.
   **Step 2 of that section does not work on this box:** it wants the eval set
   reviewed in a browser (`open /tmp/…html`, export to `~/Downloads`). This is a
   headless server — review the queries with the owner in chat instead.
2. **Measure BEFORE** with `others/f7b/trigger_eval.py`, which works:
   `uv run python others/f7b/trigger_eval.py <group> others/f7b/evals/<group>.json 3`.
   Current scores to beat: writing-python 7/8 · building-telegram-bots 8/8 ·
   building-webapps 6/8 · running-infra 6/8. The two weak ones are the target.
3. Run `skill-creator` on each group's `SKILL.md` description. Keep the hard
   constraints: ONE physical line (C9 — a folded scalar `>` breaks the
   description-union guard), ≤1,024 chars (C5), and every name + trigger in
   `retired.json` must stay a case-insensitive substring of it (C4, guarded).
   Quote the value — an unquoted YAML scalar containing `: ` does not parse
   (`abfb8c83c`).
4. **Measure AFTER** with the same command and the same eval sets, and record
   both numbers in the Post-work report. If a description gets worse, revert it:
   the point is a measured improvement, not a rewrite.
5. Back up `~/.claude/english-vocab.md` before any eval run and restore after —
   eval subprocesses inherit the global `CLAUDE.md` and edit it.

Then invoke `dev-post-work` and run its gate over commits
`a6f5802a3..HEAD`. Note what this phase is NOT: there is no application code in
the diff (`git diff --name-only a6f5802a3 HEAD -- 'apps/*' 'libs/*'` is EMPTY),
so the code-shaped audits have almost no surface. The real review surface is
(a) the four Python files under `tests/`, (b) the four index `SKILL.md` files
and their descriptions, (c) the wording edits in `harden-skill`,
`docs/system/tooling/selfheal.md` and the two `webapp/.claude/rules/` files.
Post-work must also decide the two owner-facing 🟡 items in NOT DONE below.

## READ-FIRST
1. `docs/development/ledger.md` — this session's step ledger, written against
   the `dev-execute` step list; it records what was verified and how.
2. The plan's §2 Norms — the four amendments are inline and explain why the
   mechanics differ from the plan's original letter.
3. `others/f7b/` (gitignored scratch, still on disk): `verify.py` (the verbatim
   proof), `carve.py` (the Contents generator), `trigger_eval.py` (the working
   description eval), the four `spec-*.json` move maps, the eval sets and
   results. Post-work should read `trigger_eval.py`'s docstring before trusting
   any future description measurement.
4. `.claude/rules/selfheal.md` §Doors — `door_skill` OPEN; `settings.json`
   untouched (its two `~/.claude/skills` entries are now vacuous, by design).

## GOTCHAS
- **skill-creator's `run_eval.py` CANNOT measure a skill that already exists.**
  It installs the description as a temp command named `<skill>-skill-<uuid8>`
  and counts a trigger only when the model invokes THAT name (`run_eval.py:52`,
  `:147`, `:164`). Once the real skill exists the model invokes the real name and
  every query scores 0.00 — measured on both haiku and sonnet. It is a
  PRE-creation tool. Use `others/f7b/trigger_eval.py`, which asks the real
  question: did the session invoke the group Skill or read one of its parts.
- **`--model haiku` makes ZERO tool calls** in a one-shot `claude -p` here, so
  it can never observe a trigger at all. The Plan-time probe's "1/2 passed" was
  already this failure (a positive failing, a negative passing vacuously).
- **An eval session ACTS on the query.** These prompts are real tasks ("create
  the CSS file…"), so sessions were writing files and opening git worktrees;
  five strays accumulated under `.claude/worktrees/` and one eval ran over an
  hour. `trigger_eval.py` now stops the session (killing the process GROUP —
  killing only the direct child leaves grandchildren holding the pipe) as soon
  as the group is reached. Five worktrees were removed this session; check
  `git worktree list` after any future eval.
- **An eval subprocess edits the owner's memory files.** It inherits the global
  `CLAUDE.md`, and a probe modified `~/.claude/english-vocab.md`. Memory is
  `door_memory` = CLOSED: back the file up before an eval run and restore after.
- **`~/.claude` is left with 27 uncommitted deletions** — deliberately. I did
  not commit in the owner's own repo. The restore point `2101ccd` is what makes
  that safe; if the owner wants the deletion recorded, that is his commit to
  make. (Its `english-practice.md` also shows as modified — that predates this
  session; the added sections are dated 2026-08-17.)
- **The house cap bites 1:1 moves too** (N11, amended). Five files crossed 250
  only AFTER their Contents list went in — `mock-telegram-server/SKILL.md`,
  `commands-bot-info.md`, and postgres `docker.md` / `jsonb-fts.md` /
  `testing.md`. A source with an EXISTING TOC does not grow (the block is
  replaced in place); one without grows by 3+N lines.
- **A part with ZERO or ONE H2** needs its Contents built from H3s — four
  container-image parts had no H2 at all and the C7 guard caught the skip.
- **`retired.json` is split across the B4 and B5 commits by hand** so each
  group commit stays independently revertable. If a group is ever reverted, its
  rows must go with it or the description-union guard reds.
- **Free migration number is a CHECK, not a number:**
  `ls tooling/selfheal/db/migrations/`. This phase added none — verified, not
  assumed.
- **`tests/` mypy ceiling is a CHECK:**
  `uv run mypy tests/ | grep -c '^tests/.*: error:'` against `_TESTS_MYPY_CEILING`
  in `tests/test_rule_guards_drift.py`. It read 24 at the baseline and 24 at
  every checkpoint — this phase moved it nowhere.
- **DB tests need the test-PG container** (`docker compose -f
  deployment/dev/compose.test.yaml up -d`) or every selfheal DB test SKIPS.

## NOT DONE / residual (mandatory)
- **The zero-context wording reader RAN** (owner authorized the subagent,
  2026-08-20: «конечно надо»). It covers the TWO rule files this phase edited —
  `webapp/.claude/rules/webapp.md` and `webapp-dev-plan.md`, six edits between
  them. The B3 and B4 commit messages say "three rule files"; that count is
  wrong and this line is the correction — three EDITS in B3, two files overall.
  Before the reader, the ambiguity read had been done inline by the author of
  the edits, which is exactly what the door exists to prevent: the inline read
  found ONE thing, the fresh reader found TEN. Two were this phase's and are
  fixed in `0dab9cfc4` — unanchored paths (the lists read as repo-root-relative
  but the rule file is nested under `webapp/`, so naive resolution lands in a
  directory that does not exist), and a §1.2 instruction to run `/webapp-audit`
  on a PLAN when that command only reads `.js`/`.css`/`.html`. The other eight
  are pre-existing defects of those two files and are journalled (repairs
  1228-1231), not folded into a skills-move diff.
- The three GAP resolutions the Plan flagged for possible veto were EXECUTED and
  are now **ACCEPTED by the owner** (2026-08-20, in chat: «конечно оставляем»),
  after he was shown the built shape file-by-file and the vendor finding below.
  Nothing here is open any more.
- **DoD 3 evals are 27/32 across the four groups, not 32/32** — writing-python
  **7/8** (re-run on the final estate, 2026-08-20; it scored 5/8 mid-phase, when
  `fastapi-patterns` still existed to beat it on one query and the metric was
  stricter), building-telegram-bots 8/8, building-webapps 6/8, running-infra
  6/8. Every failure was read and none is a description gap: the misses are
  questions phrased as code tasks, where the session opens the code before any
  knowledge. Every negative in all four runs stayed silent AND landed in the
  correct sibling group — the discrimination the four descriptions were written
  for. Raw results: `others/f7b/evals/*-result.json` and `*-run.txt`.
- **`/prove-pure-move` was run for B1+B2 only**, not per group. For a
  cross-repo move it reports every moved line as an addition by construction,
  so its informative half is the `<` side; the stronger per-group proof is
  `others/f7b/verify.py` (61/61, 51/51, 56/56, 83/83, zero violations), run at
  carve time against the live sources.
- Selfheal observations journaled this session: **11** (repairs 1221-1231).
  Four came from the wording reader and are pre-existing defects of the two
  webapp rule files: an `API → State → UI` CRITICAL rule against a `src/state/`
  the project's own PROGRESS.md records as removed · a webapp development cycle
  and post-work sequence that never state their relationship to the
  always-loaded `process.md` route · `docs/webapp/` and `docs/plans/` cited six
  times between them though neither exists (real homes:
  `docs/system/apps/webapp/`, `docs/development/plans/`) · a cluster of stale
  facts (Biome 2.4.10 vs an installed 2.5.6, a project tree missing three real
  entries, a sibling project that does not exist, and a component contract that
  read literally forbids what every component does). The other seven — the
  home lane as a DEAD candidate after two empty Saturdays · `seed_estate.py`'s
  dead home-skill name lists · `artifacts.has_probe_bank` still writer-less ·
  the pre-existing part-shape violations in `harden-skill`/`dry`/`dev-plan`
  (inherited RED — proven pre-existing at Plan, which is why the new guards are
  scoped to the four groups) · `run_eval.py`'s blindness to an existing skill ·
  eval subprocesses opening worktrees and editing memory files · the
  "During development" guard false-positive (fixed in B6).
- Repairs 1219 and 1220, filed by the Design session, are unchanged and open.

## Self-review (mandatory)
- **What I missed:** the group descriptions were unquoted YAML containing `: `,
  so the frontmatter did not parse. Claude Code's reader is lenient enough that
  the skill listed perfectly; the owner caught it in his editor. Every guard
  here read the description with the same lenient regex, so nothing could see
  it. Now guarded
  (`test_skill_descriptions.py::test_every_skill_frontmatter_is_valid_yaml`).
  The lesson is bigger than YAML: this estate had no STRICT reader of its own
  artifacts, only its own tolerant ones.
- **What I did twice:** carved two groups twice. `building-telegram-bots`
  because N11's headroom rule had not yet been extended to 1:1 rows, and
  `writing-python` because my own Contents generator ate an intro paragraph
  when replacing an existing TOC. Both re-carves were cheap only because the
  carve is mechanical and idempotent — had I hand-written parts, either would
  have been unrecoverable.
- **What could be simpler:** the eval. Three separate harness rewrites (metric,
  early stop, process-group kill) before it measured anything in reasonable
  time. Reading `run_eval.py`'s detection logic FIRST — instead of trusting the
  Plan's probe summary — would have saved roughly two hours of wall clock.
- **Where time leaked:** waiting on evals that were doing the task instead of
  answering it. Over an hour of the session was one eval run that should have
  taken six minutes.

## NEXT
Post-work — invoke `dev-post-work` (fresh `/clear`'d session; session model per
`.claude/rules/agent-models.md` = Fable + ultracode, writer ≠ reviewer).

## OUT of scope
- Engine code (`tooling/selfheal/**`) — f7a built it; f7b only fed it data.
- The COMMAND freshness CHECK and the usage-counter fix — `selfheal-f10`'s.
- `.claude/settings.json` — owner's button, untouched.
- Prod brains (`ai/**`) — `door_brain` closed.
- Fixing the pre-existing part-shape violations in `harden-skill` / `dry` /
  `dev-plan` — inherited RED, journalled, not this phase's.
- Deleting the home-lane engine — it needs two empty Saturdays first.
