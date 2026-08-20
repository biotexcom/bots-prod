# selfheal-ф8 — spec lifecycle research (2026-08-20, pre-Design archive)

Input for the ф8a (MOVE) + ф8b (LIFECYCLE senses) Design — the owner split
ф8 in exactly two 2026-08-20 («раздели на ровно два»): ф8a moves the specs,
ф8b builds the senses AFTER the move lands; one design doc may serve both. Three research agents (12 search forks) surveyed
how the industry does doc coverage, doc↔code drift detection, and dead-doc
retirement. Owner requirements this serves (backlog row, 2026-08-20): specs
move into a `specs/` skill; `docs/system/` is deleted after; selfheal SENSES
the spec lifecycle — missing (write), drifted (edit), dead (delete). This file
dies at ф8b's Post-work (the pair's last phase); the design absorbs what it
needs.
UPDATE (owner, 2026-08-20, same day): the §6 adversarial verdict is ACCEPTED
IN FULL — its overturns and amendments are SETTLED decisions, folded into the
body below (marked «SETTLED, §6»); §6 itself stays as the evidence record.

## 1. Coverage — "which code units lack a spec"

Convergent three-part shape (Backstage catalog / Cortex Scorecards / OpsLevel
Rubrics / Google g3doc; also interrogate/rustdoc at symbol grain):
1. **Auto-discovered unit list, never hand-curated** — a coverage number is
   trustworthy only with a machine-derived denominator. Unit = "the smallest
   thing humans already call one deliverable": for us the FILESYSTEM thing —
   `apps/<proj>/features/<name>/` · `libs/<pkg>/` · `tooling/<tool>/` · infra
   subsystems. (Owner-confirmed universe 2026-08-20: everything non-gitignored
   incl. tooling; NOT tests-as-specs (test infra like mock_server — yes), NOT
   `.claude/**` (instructions have their own registry lifecycle), NOT `ai/**`
   (zero code there; brain texts are registry artifacts, kind=brain; their
   CODE harness is covered as apps/libs), NOT generated output (dry-symbols).)
   **AMENDED (SETTLED, §6): this grain UNDER-COUNTS** — `services/` · `api/`
   · `providers/` · `common/` live outside `features/`; `libs/<pkg>` at top
   grain is coarse; spec↔unit is many-to-many (one spec can cover an app
   plus `libs/flows`). The denominator IS the census design decision —
   Design settles it FIRST.
2. **A registry row per unit** — pointer to its spec, scope tag, freshness
   stamp. We already have the table: `artifacts` + `seed_estate.py` (which
   already auto-seeds `tooling/*` per door_tool). Extend the same sweep to
   `apps/*/features/*` and `libs/*` rather than building a second registry.
   Freshness field: Google's g3doc `freshness: {owner, reviewed}` block —
   maps 1:1 onto our existing passport (`verified_at`) + rot clocks.
3. **Scorecard + nudge loop, NEVER a hard gate** — industry-universal: doc
   debt is social, not build-breaking (Soundcheck certification levels,
   OpsLevel Campaigns with deadlines, Cortex Initiatives with 7d/1d
   reminders). For us: the weekly owner report carries ONE aggregate line
   ("specs: 42/47 units covered; 6 past rot clock") + only NEW findings.
- **Existence split from freshness**: existence ("any spec file for this
  unit at all") is mechanical → a GUARD TEST (drift-lock walking
  `apps/*/features/*` + `libs/*`, asserting the spec part exists) — this
  mechanizes what `handlers.md`'s new-feature checklist already declares
  MANDATORY but enforces only by review. Freshness/drift is judgment-adjacent
  → the Saturday checker, never a test.
- Discovery hole ("new code, no spec"): strongest closure is scaffold-time
  (the spec born WITH the feature — our knowledge-sync gate already demands
  this at phase level); the census is the backstop, not the primary.
- **Layered specs (SETTLED, §6):** each spec splits into a GENERATED
  mechanical layer (symbols, events, DI wiring — regenerated, never
  verified) and a HAND-AUTHORED decision layer (owner rulings, rejected
  alternatives, external contracts like the Kyiv-time rule — small,
  slow-moving, the ONLY layer the lifecycle machinery watches). Shrinks the
  drift surface by most of its volume, does much of the 250-line carving
  structurally, and is the honest defense of hand-maintained specs against
  DeepWiki-style full regeneration.

## 2. Drift — "the spec no longer tells the truth"

- **Symbol anchoring wins, with a stated reason**: every near-zero-noise tool
  (rustdoc `broken_intra_doc_links` via the compiler symbol table, Javadoc
  doclint, Sphinx literalinclude markers, mdBook named ANCHOR comments over
  line numbers) works because the citation is a STRUCTURED machine-resolvable
  token. 47/96 of our specs already write `file.py::symbol` (577 citations;
  the other 49 carry NO symbol anchors and 11 cite no `.py` at all — §6):
  one AST/tree-sitter lookup from the same guarantee for the anchored half,
  and Design prices the backfill for the rest (the carving pass is the
  natural moment). (We already build a symbols index — `tooling/dry`
  shards — a candidate source for the lookup, with the §4 re-homing
  PREREQUISITE.)
- **Cheap tier (every sweep, no LLM):** (a) cited file exists (checker does
  this today) → (b) cited SYMBOL exists (new; missing symbol = unambiguous
  RED, near-zero false positives) → (c) changed-since-verification via GIT,
  not a hash table (SETTLED, §6): record the verification-time commit sha
  (in `artifacts.meta`) and ask `git diff <sha>..HEAD -- <path>` /
  `git log -L` for the cited symbol — content-addressed git blobs already
  ARE the hash store; re-verification = bump the sha. (Prior-art framing
  corrected by §6: the halves ARE shipped — LangChain RecordManager /
  LlamaIndex IngestionPipeline persist content hashes to gate the
  LLM-adjacent step, Swimm Auto-Sync is the mechanical docs gate; only the
  exact two-stage hash-then-LLM-judge shape for docs-freshness is
  unshipped — assemble shipped halves, don't invent.) No change since the
  sha → skip everything else. Safety valve: a pathological diff (huge/odd)
  falls through to FULL re-verify, never silent under-checking (the GitHub
  Actions `paths:`-filter failure-mode lesson).
- **Expensive tier (LLM drift judge) — DEFERRED OUT OF ф8 (SETTLED, §6).**
  ф8 ships the mechanical tiers plus a COUNTER of moved candidates only.
  Measured baseline (§6): specs citing ≥1 changed `.py` file = 18–37/89 per
  week, ~25–40% of the corpus — and in-cycle changes are already synced by
  the phase-end knowledge-sync gate, so most weekly candidates would be
  re-confirmations of fresh syncs. A LATER phase builds the judge ONLY if
  the counter shows residual out-of-cycle drift (prod ports, hotfixes)
  worth its draw on the shared Max 20x rate limit. SCOPE of the deferral
  (owner, 2026-08-20, «верни судью… как и на других скилах»): it covers
  ONLY this weekly diff-driven judge. Spec parts DO get the STANDARD
  registry-artifact treatment from day one — passport + rot clock + LLM
  re-verification when the clock expires, spread across Saturdays exactly
  like every other artifact's rot-expiry re-check (§1's freshness mapping
  made explicit, not a new mechanism). WHEN built: input = the
  spec's specific claim + the CURRENT cited file(s) + a structured summary
  of changes since last-verified — NOT diff-only (support: 2512.19883,
  SANER 2026 — structured code-diff input beats raw diff for inconsistency
  detection. Two citations that originally stood here were REFUTED at §6:
  "SWE-PRBench 15-31%" measures AI code-review vs human PR feedback, not
  doc-drift, and no doc-drift "Taming the Drift" paper exists). Narrow
  question ("does this change contradict this claim"), never open review.
- **Verdict discipline:** where the claim is executable, run the guard/probe
  instead of trusting a second LLM read (CASCADE's generate-and-cross-check;
  Huang et al. ICLR 2024: LLMs do not self-correct without EXTERNAL signal —
  a second concurring LLM opinion is NOT a validated mitigation). LLM
  verdicts are never a hard gate — dashboard/queue only (SRE noise doctrine,
  Renovate batching, silence-on-success). Matches our probe tiers exactly
  (`fact` cmd: where mechanical, `text:` otherwise) and our run-96 lesson
  (judge blind to mechanical properties — repair 1314).
- Academic numbers if needed at Design: CCISolver F1 89.5% (detection),
  DocChecker 72.3% acc, CoCC >90% precision, ReCite 89% useful (kernel,
  ASE 2026); inconsistent doc-code changes ~1.5× more bug-prone (2409.10781).
  Nobody has published OUR exact framing (whole-feature narrative spec vs
  evolved code) — TraceDev (2607.18886, requirements↔code traceability with a
  Validator agent) is the nearest.

## 3. Death — "the unit is gone, the spec must go"

Convergent lifecycle everywhere (Backstage orphan flag, GitLab deprecations,
Cortex auto-archive, Confluence, K8s finalizers, cloud soft-delete,
actions/stale 60+7d):
**detect mechanically (riding an existing pass) → MARK first → grace
window → human signs off the irreversible step.** (§6 corrections: the
convergence is not universal — Backstage's DEFAULT auto-removes orphans,
keeping them is the opt-out; and the tombstone step is DROPPED for us —
the settled policy below.)
- Two grace mechanics to choose from at Design: condition-gated (K8s
  finalizers) vs calendar-gated with activity-reset (actions/stale; the unit
  REAPPEARING resets the clock). Our two-strike vanish sweep is already the
  hybrid — reuse it.
- Backstage subtlety worth copying: orphaning (parent stops EMITTING the
  child) ≠ read failure (file present but broken) — two different states,
  never one bucket. Cortex's fail-safe: on ERRORS the sweep SKIPS entirely
  rather than archiving anyway.
- **Deletion sign-off**: every credible system requires a HUMAN for the
  irreversible step (Cortex: "auto-archive does not equal deletion";
  Confluence: purge needs a higher permission tier). For us: the machine
  proposes (🔵 row), the owner's word deletes — matches door discipline.
- **Tombstone policy — SETTLED (§6): NO tombstones.** Every referrer of a
  spec is in-repo and greppable (~19 md + 12 test files), so the DELETING
  commit rewrites them all in the same change — the external-referrer
  rationale behind GitLab/Stripe stubs (URLs you cannot rewrite) does not
  apply; the migration rewrites every spec path once anyway; and a
  tombstone part would itself be DEAD by ruler §4 — the machine would flag
  its own policy's output. Hard-delete + same-commit referrer sweep; git
  log archives. (The originally flagged «house-rule tension» was partly
  manufactured — «git log is the archive» governs EPHEMERAL cycle
  deliverables, never feature specs.)

## 4. Map onto existing machinery (build almost nothing new)

| Need | Existing home |
|---|---|
| Unit registry | `artifacts` table + `seed_estate.py` sweep (extend to apps features + libs pkgs) |
| Freshness stamp | passport `verified_at` + rot clocks (ruler §8) |
| Existence guard | new drift-lock test (style of `test_content_filter_drift.py`) |
| Cited-path check | `checker.py::scan_artifact` (already live; EPHEMERAL_CYCLE_PATHS precedent) |
| Symbol lookup | dry symbols shards / tree-sitter — PREREQUISITE (SETTLED, §6): re-home the generated dry output FIRST — `tooling/dry` WRITES its shards into `docs/system`, which ф8 deletes; six dry tools + `tooling/selfheal/engine/repair_queue.py` reference it |
| Changed-since check | verification-time commit sha in `artifacts.meta` → `git diff <sha>..HEAD -- <path>` (SETTLED, §6 — git IS the hash store; no per-citation hash table) |
| Two-strike death | `sweep_vanished` pattern |
| LLM tier plumbing (DEFERRED out of ф8 — counter first, §2) | home-lane style budgeted sub-sessions + `gates_cmd` discipline (1314), when a later judge phase is justified |
| Owner loop | owner-report 🔵 rows + weekly aggregate line |

## 5. Open questions for Design
Status after the owner accepted §6 (2026-08-20): #2/#4/#5/#6 closed below;
#1/#3 stay open; #7–#11 are §6's additions.
1. Boundary with selfheal-f10 (its senses for skills/commands vs ф8's for
   specs — one census or two?). DIRECTION SETTLED (owner 2026-08-20
   «давай»): ф8's code-correspondence sensors — cited-symbol existence +
   git-sha changed-since — EXTEND to ALL registry skills, not only specs.
   Design settles only the remaining mechanics: one census or two, and
   which sense belongs to ф8 vs f10 (f10's usage/probe senses are
   COMPLEMENTARY — they detect dead/unused; ф8's detect stale-vs-code —
   no duplication). OPEN only in that narrower form.
2. Tombstone-vs-git-log for deleted specs — CLOSED: no tombstones (settled
   policy, §3).
3. Grace windows (two-strike only, or +calendar like 60+7?). OPEN.
4. Hash grain — MOOT: git-sha-at-verification replaced the hash store (§2).
5. Where the LLM drift verdict lands — DEFERRED with the judge itself (§2).
6. Existence guard per-phase AND per-Saturday — CLOSED: both; §1 already
   states scaffold-time is primary and the census the backstop.
7. DIRECTION of repair (the biggest, §6): a drift verdict means the spec is
   stale OR the code regressed — specs are the consult-first behaviour
   truth, so who arbitrates which side is wrong? «Edit the spec» as the
   default launders regressions into documentation. OPEN.
8. Who re-stamps verification state when the phase-end knowledge-sync edits
   a spec (else every synced spec re-flags the next Saturday)? OPEN.
9. Prod coupling: `main` is the pre-apps-move tree and prod-assistant
   skills are GENERATED from docs paths — does deleting `docs/system` on
   master break the generator at the next big-bang merge; who owns that
   check? OPEN.
10. Breaker interaction: do spec-repair reverts/`recurred` stamps need a
    leg-B carve-out like `skill_content_stale`? OPEN.
11. Quantified LLM budget — DEFERRED with the judge; ф8's counter draws no
    LLM budget at all.

## 6. Adversarial verdict — clean-context Fable critic (2026-08-20)

A zero-context Fable 5 agent with web access read ONLY this doc + the ф8
backlog row, verified claims against primary sources (arXiv export API,
vendor docs) and against the live tree, and tried hardest to refute the
absence claim. OWNER-ACCEPTED IN FULL (2026-08-20, same day): the overturns
and amendments below are SETTLED and folded into §§1–5 (marked «SETTLED,
§6»); this section remains as the evidence record behind them.

### Confirmed (survived attack, sources checked)
- g3doc freshness block verbatim + ~3-month reminders (abseil.io swe-book
  ch.10) — the passport/rot-clock mapping is fair.
- rustdoc `broken_intra_doc_links` (symbol-table-resolved, warn-by-default);
  actions/stale 60+7 with activity reset; GitLab removed-page stub with
  `remove_date` +3 months and `redirect_to`; Cortex archive-skips-on-error
  and archive≠deletion; Backstage orphan-vs-read-error two-state split.
- EVERY labeled academic number (CCISolver 89.54 F1 · DocChecker 72.3 ·
  CoCC >90 precision · 1.5x bug-proneness · CASCADE · TraceDev · ReCite ·
  Huang ICLR 2024) — verified via the arXiv export API. 2512.19883 is real
  and is the LEGITIMATE support for structured-diff-over-raw-diff.
- Every §4 machinery row exists at the named path; backlog scope numbers
  (96 files / 16,401 lines / 852-705-545) exact to the line.

### Refuted or weakened
- REFUTED: the two §2 citations (see corrections in place above).
- BROKEN (general scope): the absence claim — LangChain indexing
  RecordManager (SHA-1/blake2b/sha256/sha512 hashes gate re-embedding,
  incremental/full/scoped_full cleanup), LlamaIndex IngestionPipeline
  (`doc_id → document_hash`, unchanged hash skips the whole pipeline),
  CodeRabbit incremental review (diff-gated LLM scope). Docs domain:
  Swimm Auto-Sync ships the mechanical gate (deterministic second stage,
  no LLM judge in that path); DeepDocs ships the LLM half (commit-diff
  trigger, no persisted-hash stage). Only the narrowest reading survives.
- WEAKENED: "MARK, never delete — convergent everywhere": Backstage's
  DEFAULT is auto-remove of orphans; keeping them is the opt-out.
- WEAKENED: "our specs already write `file.py::symbol`" — true for 47/96
  specs (577 citations); 49 have ZERO symbol anchors, 11 cite no `.py` at
  all. The symbol tier is half-blind on day one; backfill is unpriced.
- WEAKENED: "mechanizes handlers.md's MANDATORY checklist" — handlers.md
  names the spec home `docs/<project>/<name>.md` and logging.md §8 demands
  `docs/<project>/logging-events.md`; NEITHER path exists (all live under
  `docs/system/`). The rule being mechanized is itself a live
  LIE/CONTRADICTION (journaled to the selfheal DB this session).
- WEAKENED: the §3 tombstone "house-rule tension" is partly manufactured —
  "git log is the archive" (process.md) governs EPHEMERAL cycle
  deliverables, never feature specs.

### Found new (missed by the 12 forks)
- Transclusion / executable docs PREVENT the drift class the whole stack
  detects: mdBook `{{#include file:anchor}}`, rustdoc doc-tests, doctest —
  for snippet-quoting spec content, include-by-reference beats verify.
- DeepWiki (50k+ repos): shipped proof that docs-from-code REGENERATION is
  viable — drift structurally impossible, decision rationale lost. The doc
  never argues hand-authored specs against this; dry-symbols already half
  practices generation.
- Contract-first inversion (oasdiff, buf breaking, Pact, Schemathesis):
  spec as enforced truth, code validated AGAINST it — relevant because
  CLAUDE.md declares specs the behaviour truth, yet §2 only ever repairs
  docs toward code.
- Agent-native conventions: llms.txt (Mintlify/GitBook/OpenAI/Anthropic
  adoption) and AGENTS.md (60k+ projects, Linux Foundation) — the format
  standards for exactly our audience (AI sessions) are absent here.
- Informative absence: NO published doc-vs-code embedding-similarity drift
  detector — an embedding pre-filter would be unvalidated technique.
- Git IS the content-hash store (see the §2 correction above).
- Measured candidate volume (last 3 weeks of master): specs citing ≥1
  changed `.py` = 18/89 · 34/89 · 37/89 (lower bound) — the LLM tier would
  face ~25–40% of the corpus WEEKLY.

### Recommendations overturned or amended
- OVERTURNED: building the weekly LLM drift judge in ф8. (1) Its input
  rationale rested on the two refuted citations; (2) the phase-end
  knowledge-sync gate already syncs in-cycle changes, so weekly candidates
  are dominated by already-synced specs unless someone re-stamps
  verification state — nobody is assigned; (3) 18–37 verdicts/week draw on
  the shared Max 20x window (claude-budget.md). AMENDED to: ф8 ships the
  mechanical tiers only + a COUNTER of hash-moved candidates; the judge is
  built later, only if measured residual drift (out-of-cycle changes)
  justifies it.
- AMENDED: git-sha-at-verification replaces the per-citation hash store.
- OVERTURNED: tombstones for deleted specs — every referrer is in-repo and
  greppable (~19 md + 12 test files), the deleting commit rewrites them
  all (external-referrer systems can't, which is WHY they need stubs); the
  migration rewrites every spec path once anyway; and a tombstone part is
  DEAD by ruler §4 — the machine would flag its own policy's output.
  Hard-delete + same-commit referrer rewrite; git log archives.
- AMENDED: the census unit definition is the REAL design decision —
  `features/<name>/` under-counts (services/api/providers/common live
  outside), `libs/<pkg>` is coarse, spec↔unit is many-to-many.
- AMENDED: §4's dry-shards row is CIRCULAR — `tooling/dry` WRITES its
  shards into `docs/system` (six dry tools + `repair_queue.py` reference
  it), which ф8 deletes. Re-homing generated output is a PREREQUISITE.
- AMENDED (owner-mandated direction stands): split each spec into a
  GENERATED mechanical layer (symbols/events/DI — regenerate, never
  verify) and a HAND-AUTHORED decision layer (owner rulings, rejected
  alternatives, external contracts — small, slow-moving, worth the
  machinery). Shrinks the judge surface by most of its volume and is the
  honest defense of hand-maintained specs vs DeepWiki-style regeneration.

### Missing open questions (folded into §5 as #7–#11)
7. DIRECTION of repair: a drift verdict means the spec is stale OR the
   code regressed — specs are the consult-first behaviour truth, so who
   arbitrates? "Edit the spec" as default launders regressions into
   documentation. The biggest omission.
8. Who re-stamps verification state when the phase-end knowledge-sync
   edits a spec (else every synced spec re-triggers the judge next
   Saturday)?
9. Prod coupling: `main` is the pre-apps-move tree and prod-assistant
   skills are GENERATED from docs paths — does deleting `docs/system` on
   master break the generator at the next big-bang merge, and who owns
   that check?
10. Breaker interaction: spec-repair reverts/`recurred` stamps feed leg B
    (3 in 7 days close ALL doors) — does spec drift need a carve-out like
    `skill_content_stale`?
11. Quantified LLM budget: number, fraction of the shared window, abort
    criterion — none stated.
Of §5's own six: #6's answer is already in §1 (both — scaffold-time
primary, census backstop); #4 is mooted by the git-sha amendment.

### Top 3 risks if built as §§1–5 recommend
1. The MIGRATION, not the machinery, is where the phase dies: verbatim
   move vs 250-line carving is a proof obligation in tension with itself;
   ~50 referrer sites incl. 12 drift-lock tests; dry generators +
   `repair_queue.py` pointed at a deleted dir; prod skill generation reads
   docs paths. All the sensing assumes the move went clean.
2. Judge noise shuts down or starves the machine: 18–37 weekly verdicts
   feed breaker leg B while drawing the shared rate-limit window against
   the owner's own sessions.
3. Authority inversion: a machine that routinely rewrites specs to match
   code turns the consult-first truth into a lagging code mirror — at
   which point regeneration is strictly cheaper and the hand-maintained
   lifecycle loses its reason to exist. Needs the arbitration step (Q7).

## Key sources
Backstage software-catalog docs · Cortex scorecards/auto-archive docs ·
OpsLevel checks/campaigns docs · Google "Software Engineering at Google" ch.10
(g3doc freshness) + SRE monitoring ch. · GitLab deprecations styleguide ·
Microsoft Learn archive practice · rustdoc lints · Sphinx literalinclude/
doctest · mdBook anchors · Swimm verify action · Danger.js / dorny/paths-filter
· actions/stale · mypy/Bazel/Nx incremental hashing · arXiv: 2506.20558
(CCISolver) · 2306.06347 (DocChecker) · 2403.00251 (CoCC) · 2512.19883 ·
2604.19400 (CASCADE) · 2608.03734 (ReCite) · 2409.10781 · 2607.18886
(TraceDev) · Huang et al. ICLR 2024 (no self-correction without external
signal). Caveat: the WebSearch quota was exhausted mid-research; agents fell
back to direct fetches of primary sources and FLAGGED unverified leads rather
than asserting them.
