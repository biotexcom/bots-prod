# selfheal-ф8 — spec lifecycle research (2026-08-20, pre-Design archive)

Input for ф8's Design session. Three research agents (12 search forks) surveyed
how the industry does doc coverage, doc↔code drift detection, and dead-doc
retirement. Owner requirements this serves (backlog row, 2026-08-20): specs
move into a `specs/` skill; `docs/system/` is deleted after; selfheal SENSES
the spec lifecycle — missing (write), drifted (edit), dead (delete). This file
dies at ф8's Post-work; the design absorbs what it needs.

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

## 2. Drift — "the spec no longer tells the truth"

- **Symbol anchoring wins, with a stated reason**: every near-zero-noise tool
  (rustdoc `broken_intra_doc_links` via the compiler symbol table, Javadoc
  doclint, Sphinx literalinclude markers, mdBook named ANCHOR comments over
  line numbers) works because the citation is a STRUCTURED machine-resolvable
  token. Our specs already write `file.py::symbol` — one AST/tree-sitter
  lookup from the same guarantee. (We already build a symbols index —
  `tooling/dry` shards — a candidate source for the lookup.)
- **Cheap tier (every sweep, no LLM):** (a) cited file exists (checker does
  this today) → (b) cited SYMBOL exists (new; missing symbol = unambiguous
  RED, near-zero false positives) → (c) content-hash of the symbol's
  body/cited files vs the hash stored at last verification (mypy/Bazel/Nx
  incremental pattern; NOBODY ships this for docs — both agents confirmed
  independently — it is an open design point, not something to copy).
  Unchanged hashes → skip everything else. Safety valve: a pathological diff
  (huge/odd) falls through to FULL re-verify, never silent under-checking
  (the GitHub Actions `paths:`-filter failure-mode lesson).
- **Expensive tier (LLM sub-session, budget-capped): only on hash-moved
  candidates.** Input = the spec's specific claim + the CURRENT cited file(s)
  + a structured summary of changes since last-verified — NOT diff-only
  (SWE-PRBench: diff-only catches 15-31%; "Taming the Drift": diff-only
  degrades further as drift AGES — deadly for a weekly cadence). Narrow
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
**detect mechanically (riding an existing pass) → MARK, never delete → grace
window → human signs off the irreversible step → tombstone over hard-delete
when it USED TO BE TRUE.**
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
- **Tombstone policy — a flagged tension with house rules**: GitLab keeps a
  3-month stub («(removed)», pointer to replacement) because a doc's PATH is
  a lookup key others reference; Stripe/Microsoft keep URL alive, kill search
  visibility. This CAUTIONS our «git log is the archive, no files kept»
  convention — for SPECS (referenced by path from rules/skills/tests) a
  short-lived tombstone part may be safer than instant deletion. GitLab's
  reusable fork: instant hard-delete ONLY for never-was-true content;
  tombstone+grace for used-to-be-true. Design decides.

## 4. Map onto existing machinery (build almost nothing new)

| Need | Existing home |
|---|---|
| Unit registry | `artifacts` table + `seed_estate.py` sweep (extend to apps features + libs pkgs) |
| Freshness stamp | passport `verified_at` + rot clocks (ruler §8) |
| Existence guard | new drift-lock test (style of `test_content_filter_drift.py`) |
| Cited-path check | `checker.py::scan_artifact` (already live; EPHEMERAL_CYCLE_PATHS precedent) |
| Symbol lookup | dry symbols shards / tree-sitter |
| Verified-hash store | `artifacts.meta` (per-citation hashes) |
| Two-strike death | `sweep_vanished` pattern |
| LLM tier plumbing | home-lane style budgeted sub-sessions + `gates_cmd` discipline (1314) |
| Owner loop | owner-report 🔵 rows + weekly aggregate line |

## 5. Open questions for Design
1. Boundary with selfheal-f10 (its senses for skills/commands vs ф8's for
   specs — one census or two?).
2. Tombstone-vs-git-log for deleted specs (house-rule tension above).
3. Grace windows (two-strike only, or +calendar like 60+7?).
4. Hash grain: per cited file vs per cited symbol body (normalized AST?).
5. Where the LLM drift verdict lands: proposal row vs waiting row.
6. Does the existence guard fire per-phase (test) AND per-Saturday (census),
   or census only?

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
