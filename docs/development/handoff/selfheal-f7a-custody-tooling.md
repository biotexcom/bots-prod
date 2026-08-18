# Hand-off — selfheal-f7a — custody tooling

**Backlog row:** `docs/development/backlog.md` → section «selfheal (autonomous
self-repair machine…)» → "selfheal-f7a — custody tooling".
**Design:** `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-design.md`
(READ FIRST — the full spec; §A7 grill + §A8 self-review are part of it).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `e7f0a2fbf` (doc authored/settled earlier same day:
  `053b44a36` second edition after three reviews, `b39a46c18` pair self-review)
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Phase 1 of 2 of the skills restructure: build the CUSTODY TOOLING before any skill
content moves (f7b). Code only, no skill content edits. Deliverables = design's
Definition of done 1–7: repo knowledge skills join the passport/TTL audit regime;
every part file registered with `parent_id` + its own clock; the trigger probe bank
harvested (FOUR banks, 80 questions) with a runner and a per-model baseline; three
guards (size repo-wide, links-with-anchors, description-union); command rows can
carry `verified_at`/`rot_speed` (the CHECK is f10's, not ours); A6 settled; the
passport migration script exists, mapping-as-input, tested against a registry copy.

## LOCKED decisions
- Two phases: f7a code / f7b content; f7b starts only after f7a — design header.
- NOT machine-executed; the machine inherits the MAINTENANCE — design header.
- Audit selection by truth, not address: `kind='skill' AND category='knowledge'`
  replaces `is_home_skill(...)` in the passport-queue branch (A1.1). Verified safe on
  live data — the 24 home knowledge rows already carry `category='knowledge'` (grill
  A7.4, evidence in the doc).
- Audit cap 4 → 8 per run — owner's number 2026-08-18; f7b re-counts the still-volatile
  parts and re-tunes to an eight-week full round (A1, cadence block).
- Command freshness splits: the RECORD here, the CHECK in `selfheal-f10` — owner
  2026-08-18 (A5).
- The old-row → part mapping is f7b-time INPUT DATA; f7a tests the migration script
  with a synthetic mapping only (A1.4, grill A7.2).
- Part precedence: the part row wins; the head row covers only `SKILL.md` (A3.2).
- "Cascade on delete" = `invalid_at` propagation in the retire/sweep path, never an
  `ON DELETE CASCADE` FK (A3.2, grill A7.3).
- Clockless parts ride the EXISTING mechanism — `rot_speed=NULL` → `_ttl_days` None
  (checker.py:157–163); registration merely allows NULL per part (A3.4, grill A7.5).

## SCOPE of next step
Plan stage: turn DoD 1–7 into a zero-context TDD task list over
`tooling/selfheal/{checker.py,seed_estate.py,db/migrations/}` + `tests/tooling/selfheal/`
+ `tests/test_skill_size_drift.py`. The plan MUST also: decide A2.3 build-or-bend for
the probe runner (the design leaves exactly this fork to Plan); task the two grill
deferrals — a guard test that a head with parts yields no content-scope findings
beyond its own `SKILL.md` (A7.6), and the description-union guard reading retired
names from one source of truth, not a hardcoded list (A7.7).

## READ-FIRST
1. The design doc IN FULL — every A-section is load-bearing; §A7/§A8 carry the
   evidence for what was verified vs deferred.
2. `tooling/selfheal/checker.py` (the passport-queue branch ~:270 and `_ttl_days`
   :157–163) + `tooling/selfheal/seed_estate.py` (`_project_skill_category`,
   `enumerate_estate`) — the exact code A1/A3 rewrites.
3. Sibling design `2026-08-18-selfheal-f7b-skills-move-design.md` §4/§5 — the boundary:
   what f7a must NOT do (content moves, pointer conversion) and what it must leave
   ready.
4. `docs/system/tooling/selfheal.md` — the machine's shipped-state spec (C2 split:
   git-lane fixer has no DB rights — why A1.3's conductor-stamps mechanic is
   structural).

## GOTCHAS
- The four `trigger-eval.json` banks live in DELETION-CANDIDATE space (three in home
  `*-workspace` dirs slated by D11, one in gitignored `others/dry-skill-workspace/`).
  Harvest FIRST, before any cleanup touches them — 80 written questions die otherwise.
- The selfheal DB migration number for `parent_id` is a check, not a number:
  `ls tooling/selfheal/db/migrations/` at Plan time.
- `tooling/selfheal/**` is EXCLUDED from the artifact registry (the machine never
  repairs its own engine) — but this is CYCLE work, which the breaker does not gate
  (`selfheal.md` §Circuit breaker SCOPE); ship through the normal contract.
- A6's `skill-eval.sh` edit is `door_hook` — battery green in the same change; its
  `settings.json` registration is the OWNER's button: propose removal in chat, never
  touch the file.
- Open repair rows 1002, 1200, 1202 sit in the machine's queue; 1202
  (`skill_content_stale` on `postgres-patterns`) is the live row A1.4's script must
  re-point at migration time. Owner's parallel-run decision is still pending (see
  NOT DONE).
- Registry counts in the design (70/25, 10/0, 191 parts, 18 over-cap heads) were true
  2026-08-18; re-derive from the tree/DB at Plan time rather than trusting them —
  the fourth-bank miss shows why (grill A7.1).
- The artifacts table already has every column the phase needs EXCEPT `parent_id`
  (`verified_at`, `verified_version`, `rot_speed`, `rot_ttl_days`, `owner_pinned`,
  `invalid_at` all present — verified live 2026-08-18).

## NOT DONE / residual
- No code written, no tests, no migration — Design produces the doc only.
- A2.3 runner build-or-bend NOT decided — explicitly assigned to Plan by the design.
- The per-model baseline (A2.5) NOT run — Execute work; one-time cost on the shared
  Max 20x rate limit, run outside the owner's hours (grill A7.8).
- The owner has NOT re-read the post-grill doc edits (this session's `e7f0a2fbf`);
  his veto channel is post-hoc per the door contract — flagged in the session's chat
  findings table.
- Owner decision still OPEN from 2026-08-18 earlier session: run the machine's repair
  queue (rows 1002/1200/1202) in parallel with f7a, or defer — restated in chat, not
  decided here.
- Selfheal observations journaled this session: 1 (repair 1207 — recovered 10
  double-encoded `repairs.meta` rows to jsonb objects; unrelated to f7a content, done
  as the session's Tier-1 repair while rendering the run-94 report).

## Self-review
- MISS caught in-stage: earlier editions counted probe banks by re-reading the doc,
  not re-measuring the tree — the fourth bank surfaced only on `find`. Actionable
  habit for Plan: re-derive every count named in GOTCHAS before tasking against it.
- TWICE: the render set for the selfheal report was first drafted from a hand query,
  then re-derived from `mark_report_shown`'s own WHERE clause — the second derivation
  is the only correct one; recorded so the next report renderer starts there.
- SIMPLER: nothing — the stage's deltas were already minimal.
- TIME leak: locating the report stamping entrypoint (`open_selfheal_pool` naming)
  cost one failed import; the usage lives in `docs/system/tooling/selfheal.md`
  §Journaling — read it first next time.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-plan.md`
(fresh `/clear`'d session; session model per `.claude/rules/agent-models.md` = Opus 5 + xhigh).

## OUT of scope
- ANY skill content move, split, or pointer conversion — f7b's.
- Command probes / the check that fills command passports — f10's.
- `settings.json` — owner's button, forever.
- `~/.claude` estate content beyond READING the probe banks.
