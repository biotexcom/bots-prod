# Hand-off — selfheal-f8a (Specs MOVE)

**Backlog row:** `docs/development/backlog.md` → `### selfheal` → "selfheal-ф8a — Specs MOVE".
**Design:** `docs/development/plans/2026-08-20-selfheal-f8-design.md` (READ FIRST — the full spec; Part I = f8a; §7 fences f8b).
**Plan:** — not written yet.
Naming note: the design stem is `selfheal-f8` (one doc serves f8a+f8b per the owner's 2026-08-20 split); this hand-off is per-PHASE, hence the different stem — deliberate, not drift.

## Checklist
- [x] Design · commit `ba25aa53e` (owner approved in chat 2026-08-20, «i approve»)
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Move the 87 hand-authored technical specs out of `docs/system/` into ONE nested skill `.claude/skills/specs/{apps,libs,tooling}/**` (tree preserved), carve the 14 over-250-line specs into ≤250 parts, rewrite every in-repo referrer in the same change, delete `docs/system/`, and register every part in the selfheal artifacts registry (`category="spec"`, SLOW clock, baseline stamp) — so f8b can build lifecycle senses on artifacts the machine can see and lease. NOT autonomous — full human cycle (f7b precedent).

## LOCKED decisions
- One nested `specs` skill, tree preserved (design §2.1 matrix, A=470) — every referrer rewrite is the literal prefix substitution `docs/system/` → `.claude/skills/specs/`; owner approved 2026-08-20.
- dry generated output → `tooling/dry/generated/{dry-registry.md, FEATURES.md, dry-symbols/}`, basenames unchanged, as a PRECEDING own commit (design §2.2). Generated files must NEVER land under `.claude/skills/` — the seeder rglob would register them.
- The move itself is ONE atomic commit (mv + carve + router + all referrer rewrites + deletion + guards) — the owner's verbatim no-tombstone requirement "same change" (design §2.3); the doors-table "own commit" convention bends to it; wording reader still runs before that commit.
- Verbatim mechanics = f7b norms N2/N3 (git history `3b0199e2b` · `263ae7254` · `9453c7711`): `git mv` first, tails carved by line-range extraction, the CLOSED permitted-change list (path rewrite · Contents insertion >100-line parts · tail H1). N4 pointer conversion deliberately NOT adopted (design §4.2).
- Proof = `/prove-pure-move <pre-phase-sha> md`, remainder diffed against an expectation list GENERATED from the split maps — never an eyeball (design §4.2/§5.3).
- Registry: `category="spec"` (keeps ~130 rows out of `wants_passport_audit` — verified knowledge-only, `checker.py`), head+parts `RotSpeed.SLOW`, one-time baseline `verified_at` = move date with meta "migration baseline, not an LLM verification" (design §4.7); upsert COALESCE preserves stamps (`store.py::_UPSERT_ARTIFACT`, read at source).
- Prod coupling is a NON-issue — closed with evidence (design §1): generator only on `main`'s old tree; `.dockerignore` excludes `docs`/`scripts`/`.claude`; big-bang merge replaces the tree.
- skill-creator ONLY for router structure/description; triggering measured by a rebuilt `others/f8a/trigger_eval.py` harness — skill-creator's own run_eval is blind to existing skills (repair 1225).

## SCOPE of next step
Plan writes the zero-context TDD plan for the design's 10 numbered changes (§3), most of it the SPLIT MAPS + the mechanical scripts:
- Per-file split maps for the 14 over-cap specs (names in design §1): cut lines at H2 boundaries, parts ≤250 (aim ≤200 headroom), layered cut preferred, per-file machine-reader fate (design §4.3/§4.4).
- The move script (mv + `sed -n` carve ranges), the referrer rewrite list (47 files by name in design §4.5 + 20 internal), the narration-exemption allowlist for the DoD grep.
- The generated expectation list for the proof; the dry re-home task list (change 1); guard tasks (change 7); seeder + stamp-script tasks (change 9); trigger bank (~10 questions, change 10).
- Plan-time measurements the design defers: pre-move stale-citation inventory (checker's `cited_paths` over the corpus — volume of inherited rot, journalled not absorbed); grep for md links stays a re-check (measured zero at Design).

## READ-FIRST
1. `docs/development/plans/2026-08-20-selfheal-f8-design.md` — the whole Part I; §3/§4 are the task source.
2. `docs/development/plans/2026-08-20-selfheal-f8-spec-lifecycle-research.md` — background + the settled §6 verdict (do not re-litigate).
3. f7b plan norms in git: `git show 3b0199e2b`, `git show 263ae7254`, `git show 9453c7711` (N2/N3.3/N11 texts) — the carve method to copy.
4. `.claude/commands/prove-pure-move.md` — md-mode semantics and blind spots (multiset, trims indentation).
5. `tooling/selfheal/seed_estate.py` (`_part_seeds`, `_project_skill_category`) + `tooling/selfheal/checker.py` (`wants_passport_audit`, `scan_artifact`, `GRACE_DAYS`) — before writing change-9 tasks.

## GOTCHAS
- The size cap bites ON ARRIVAL (`tests/test_skill_size_drift.py`, park-wide, walks nested parts) — carve must land in the SAME commit as the move, never after.
- Parts carry NO frontmatter (park-wide guard); only `specs/SKILL.md` has the YAML header.
- Cross-spec references are ALL backtick prose today (measured: zero markdown links in the corpus) — keep them prose; a markdown part→part link would trip the shape rules once `specs` joins `_GROUPS`.
- Machine readers that PARSE specs: `tests/apps/lab/test_logging_events.py` (`_LOGGING_EVENTS`) + `tests/apps/potential/test_logging_events.py` (`_DOC`) — both parse specs that are themselves over-cap and will be carved; the split map must keep each parsed surface whole in one part OR the test globs the part family. `tooling/dry/features/build_feature_index.py` + `tooling/dry/probe/sources/features.py::_SPEC_BASES` read the corpus as input — repoint in the move commit, regenerate FEATURES.md there.
- `build_feature_index.py` is touched TWICE by design: change 1 moves its OUTPUT path, change 2 (move commit) repoints its INPUT roots — do not fold them into one commit.
- `require-selfverify.sh` (its message cites the dry-registry path) is battery-covered (`batteries/manifest.json:89`) — its edit rides change 1's commit WITH a green battery run + `.claude/approved-config.sha256` re-stamp.
- The repair-lease carve-out "docs/system/** is not estate" lives in COMMENTS/docstrings + test fixture strings (`repair_queue.py:98-104`, `tests/tooling/selfheal/engine/test_repair_queue.py`) — verified no runtime deny-list; rewrite the prose, don't hunt for code.
- Two rules LIE today (repair 1319): `handlers.md` checklist names `docs/<project>/<name>.md`, `logging.md` §8 names `docs/<project>/logging-events.md` — neither path ever existed; the sweep rewrites both to the new true paths and the phase closes repair 1319.
- Combined `git add … && git commit` is BLOCKED by `require-selfverify.sh` for plan/design docs — stage and commit in separate Bash calls (hit live this session).
- The pre-phase baseline sha for `/prove-pure-move` is the commit just before the move's first commit — record it in the plan before Execute starts.
- Free number checks, not numbers: over-cap list and referrer census are re-derived from the tree at Plan (`find docs/system -name '*.md' … | awk '$1>250'`, `grep -rln "docs/system"`) — the design's counts (14 · 47) were true 2026-08-20 and are claims after any tree change.

## NOT DONE / residual (mandatory)
- No Plan exists — split maps, scripts, task list all pending (this is the next stage's whole job).
- Trigger-eval harness NOT built; f7b's was gitignored scratch and is gone — only the method survives (memory + git history). Baseline trigger numbers do not exist yet.
- Pre-move stale-citation volume NOT measured (deferred to Plan by design §4.4).
- The design's §2.1 nesting claim rests on guard/seeder code reads, not on a live nested-skill precedent in this repo — no existing repo skill nests parts today; if Plan finds a consumer that assumes flat parts, surface it before Execute (claim — verify at Plan).
- f8b is NOT designed — Part II pending after f8a closes.

## Self-review (mandatory)
- MISSED at first write, caught in-session: design §4.5 census was miscounted 41 files/11 tests against my own grep (47/12) — fixed before commit; the same fresh-eyes pass is owed again at Plan against the live tree.
- TIME leak: reading all 15 dry card shards (~1,700 lines) for a docs migration with zero catalog relevance — journaled as repair 1320 (dry §4 carve-out wording); the next session should not re-fight this: the probe output is already in the design.
- SIMPLER: the ledger's step-3 line grew near-unreadable — future Design sessions could keep per-fact citations in the doc and let the ledger point at sections.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-08-20-selfheal-f8a-specs-move-plan.md`.

## OUT of scope
- Everything in design §7: f8b senses (census/symbol tier/git-sha tier/counter/death lifecycle), the weekly LLM drift judge (deferred out of f8 entirely), N4 pointer conversion, spec CONTENT fixes, layered-spec generators, `ai/**` manager skills, memory files, any deploy/`main` action.
- Do not touch `docs/system/**` content before Execute — the move must be provable against a clean baseline.
