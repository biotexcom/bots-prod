# dry-3 seed — independent adversarial review (2026-07-11)

**Artifact under review:** `docs/development/plans/2026-07-09-dry-3-design.md` (seed + owner
decisions), with its research base `docs/development/plans/2026-07-10-dry-3-research-session1.md`
and raw findings `others/research/dry3-session1-raw.md` (grepped selectively).
**Reviewer stance:** independent, adversarial; no prior-session memory about dry-3 was used
(contamination guard honored) — every verdict below traces to a file:line in this repo or to a
primary source fetched during this review.
**Method:** claim inventory (external / internal / design decisions) → direct repo verification
in main context → 9 batched Sonnet verifier agents (7 evidence checkers fetching primary sources,
2 fresh-angle scouts hunting uncited counter-evidence and prior art) → adversarial judgement of
every candidate finding in both directions → internal-consistency + completeness pass → pre-mortem.

**Verdict in one paragraph.** The seed is unusually well-grounded: its internal repo claims are
overwhelmingly accurate, its core decisions (hybrid W1, generated index, grep-first probe,
new-code ratchet, cards freshness loop) match verified industry precedent, and the decision
blocks are mutually consistent. Three real problems: (1) the seed never runs its own reuse gate
on the two biggest tools it plans to build — the already-adopted Ruff (D100–D107 + RUF100 +
`--add-noqa`) and griffe cover much of inventory rows 1 and 3, and the seed applies its
"no off-the-shelf tool exists" standard to rows 5 and 10 but not to rows 1/3; (2) the R3
"jscpd v5 spike" evaluates a migration that already happened — `tooling/dry/check.sh:9` has
pinned `jscpd@5.0.12` (the Rust v5) since dry-1; (3) several load-bearing citations in the
research base are misattributed or overclaimed (SWE-book naming causality, Sadowski "1/3
reuse", Kythe-under-Code-Search, the 71→89% provenance) — the DECISIONS survive on other
verified legs, but the evidence hygiene of an evidence-driven process took real hits.

---

## 1. Findings, ranked by severity

No blockers were found — nothing below invalidates the mechanism. Four majors, then minors.

### MAJOR

**M1 — The seed skips its own reuse gate for its two flagship tools; substantial off-the-shelf
coverage exists and is never evaluated.**
- What: inventory rows 1 (`build_symbols.py`) and 3 (`check_new_symbols.py` + baseline +
  hatch auto-prune) are planned as custom code with NO recorded "no off-the-shelf tool"
  verification — while row 5 (`clusters.py`) and row 10 (feature index) DO carry exactly such
  verdicts. The seed applies its own R4 standard inconsistently, to its own build inventory.
- Evidence (scout, primary sources):
  - Ruff pydocstyle rules **D100–D107** already enforce "missing docstring in public
    module/class/function/method" — the exact W4 check
    (https://docs.astral.sh/ruff/rules/ — pydocstyle group); the repo already runs ruff
    (`/lint`).
  - **RUF100** already auto-prunes dead suppressions with `--fix`
    (https://docs.astral.sh/ruff/rules/unused-noqa/) — the seed cites RUF100 as a PATTERN to
    reimplement while the rule itself is available in-toolchain.
  - Scoping to new code: Ruff has no native baseline (open issue
    https://github.com/astral-sh/ruff/issues/1149), but `ruff check --add-noqa` (one-time
    sweep) + reason-carrying `# noqa: D102 -- <why>` + RUF100 IS a shrinking per-symbol
    baseline with reasoned hatches; `reviewdog -filter-mode=added` is another shipped
    new-code scoper.
  - **griffe** (`griffe dump`, the mkdocstrings engine,
    https://mkdocstrings.github.io/griffe/) walks a package and emits every symbol +
    signature + docstring as JSON with visibility resolution — the hard part of
    `build_symbols.py`; only a JSON→per-package-markdown formatter is genuinely new.
  - Adjacent: docstr-coverage / interrogate (`--fail-under`, CI ratchet recipes),
    imbue-ai/ratchets (per-rule shrink-only budgets, https://github.com/imbue-ai/ratchets).
- Honest counterweight (judged, not just relayed): Ruff D1xx cannot express W3's
  "reuse-candidate scope" (symbol-kind filtering like "value types + registries only"), the
  `--add-noqa` sweep sprays legacy noqa comments the owner may reject, and the index still
  needs a formatter — so the likely landing is "partially replaces", not "delete rows 1/3".
  The finding is the MISSING EVALUATION, not a guaranteed replacement.
- Severity: **major** (the design's own governing rule — dev-design §3 reuse gate — demands
  this check; skipping it inside the DRY mechanism itself is the exact failure dry-3 exists
  to prevent).
- Fix + cost: add a mandatory Design-phase evaluation spike "Ruff D1xx+RUF100+--add-noqa vs
  custom checker; griffe dump vs custom AST walker" with the same judged-sample method as the
  R1 scope spike. ~0.5 day; potential saving of several Execute days + permanent maintenance
  of two custom tools.

**M2 — The R3 "jscpd v5 spike" plans an evaluation of a migration that already happened.**
- What: R3 mandates a spike "run v5 next to the current one on the live repo → reports
  compatible and faster → swap, else stay" and notes "with jscpd v5 (seconds) a live re-run
  inside the step is possible". But `tooling/dry/check.sh:9` pins `JSCPD_VERSION="5.0.12"`
  — and has since the file was born (commit `4948b18c`, dry-1).
- Evidence: npm registry — 4.2.5 published 2026-06-07, 5.0.4..5.0.12 June–July 2026, 5.0.12
  (2026-07-08) is LATEST; jscpd README benchmark table confirms v5 IS the Rust rewrite
  (24–37×, e.g. "CopilotKit | 17K | 159 MB | 82.89s | 3.44s | 24.1x"). So "the current one"
  in the spike IS v5; there is nothing to swap, and the "live re-run becomes possible"
  future is the repo's present.
- Also inaccurate as stated: "v5 bonuses: … MCP mode" — the MCP server ships as a SEPARATE
  package `jscpd-server` still pinned to the old `@jscpd/core@4.2.5` engine (verified via
  `npm view jscpd-server`); it is not a mode of the v5 binary. Adopting it would run a
  4.2.5-engine MCP beside a 5.0.12 radar — a version-skew trap worth a line in Design.
- Severity: **major** (a fresh Design session would carry a dead task into the plan and
  Execute would burn a slot "evaluating" the status quo; the AI-reporter/live-re-run
  decisions hang off a false premise).
- Fix + cost: 15 min doc surgery — replace the spike with (a) an `ai`-reporter adoption
  check for the R2/R3 report step, (b) a live jscpd re-run inside the Design step (already
  affordable), (c) a note on the jscpd-server engine skew.

**M3 — Three refuted/overclaimed citations in the research chain under W2/R1.**
- What (all verified against the actual sources):
  1. *SWE-book ch17* — the chapter contains NO "1–2 word query" figure and does NOT frame
     naming discipline as a precondition for Code Search's effectiveness; its causality runs
     the OTHER way ("a ubiquitous code browser ENCOURAGES writing code that is easy to
     browse" — a virtuous cycle). The research's headline W2 grounding ("греп-поиск работает
     В МЕРУ дисциплины имён — Google") is an invented causality.
  2. *Sadowski et al., FSE 2015* — the 33.5% bucket is "Example Code Needed (How)" (API
     usage examples); the explicitly reuse-labeled sub-categories sum to ~8.5%. "~a third of
     searches are reuse-motivated" is an overclaim.
  3. *"Code Search became a reuse tool ONLY when the Kythe index was put under it"* —
     refuted: the book states the SEARCH index evolved separately (trigram → suffix array →
     sparse n-gram); Kythe/Grok added cross-references, it is not the search substrate.
- Judged impact: the W2/R1 DECISIONS survive — Furnas 1987 is CONFIRMED (same-term
  probability < 0.20), InnerSource "Improve Findability" content is confirmed, SCIP/ctags
  generation is confirmed — but the two flagship citations in the research report §1 table
  are wrong, and dry-3's whole premise is "gates fire on facts". An evidence-driven process
  that ships misattributed evidence into a BINDING decision record normalizes exactly the
  plausible-but-wrong-citation failure mode the seed itself flags as the AI-operator risk
  (W4 risk 3).
- Severity: **major** (evidence integrity), zero design change required.
- Fix + cost: 15–30 min — annotate the three lines in the research report (or carry a
  corrections block into the Design doc's ground-truth section); the honest replacement
  grounding for W2 is Furnas + Improve Findability + the probe's own future hit-rate
  telemetry.

**M4 — The 71→89% Clean-as-You-Code case is misattributed and its cited URL is dead.**
- What: the research report presents 71%→89% as "задокументирован" with the SonarSource docs
  URL as the inline source. Verified: the numbers are real but come from a THIRD-PARTY
  adopter blog — Romain Louvet (leboncoin), Medium, 2023-06-16: "The coverage rate increased
  from 71% in July 2022 to 89% in March 2023"
  (https://medium.com/leboncoin-tech-blog/clean-as-you-code-improving-code-quality-with-sonarqube-3f25e9eed903).
  No SonarSource-authored version exists. The cited
  `docs.sonarsource.com/sonarqube-server/latest/core-concepts/clean-as-you-code/` returns
  404 (the concept lives under `.../clean-as-you-code/introduction/` and version-specific
  paths).
- Judged impact: W4 stands — CaYC new-code scoping is genuine Sonar doctrine and ArchUnit
  FreezingArchRule auto-shrink is CONFIRMED as default behaviour ("will automatically reduce
  the known stored violations to prevent any regression"). One-adopter case ≠ "documented
  pattern outcome", though; the number should be cited as anecdote-grade.
- Severity: **major-borderline** (same evidence-hygiene class as M3; graded major because
  the 71→89 number is the research table's headline W4 justification).
- Fix + cost: 5 min re-cite.

### MINOR

**m5 — FEATURES.md's dead-feature story rests on a sweep that does not exist for specs.**
- Seed: "deleted/merged features drop out of the next print automatically (spec deleted by
  orphan sweep → row gone)". The orphan sweep in `.claude/rules/process.md` covers
  `docs/development/plans/` + `docs/development/handoff/` ONLY; no rule or skill deletes a
  retired feature's `docs/system/` spec (checked `process.md`, `dev-system-spec`,
  `dev-post-work`). Dead features will linger in FEATURES.md until someone manually deletes
  the spec.
- Fix + cost: one Design paragraph — either extend a Post-work step ("feature retired →
  delete/mark its spec") or add a staleness flag to the index. Trivial.

**m6 — "24 features = one screen" is unsupported by the seed's own sources.**
- Sources are `docs/system/apps/*/*.md` + `docs/system/libs/` — 68 + 10 = ~78 spec files
  (counted 2026-07-11), i.e. one row per spec ≈ 78 rows, not 24. Either the number is stale
  or "feature" ≠ "spec file" and the grouping rule is undefined — which is precisely what
  `build_feature_index.py` must implement.
- Fix + cost: recount at Design; define the row unit. Trivial.

**m7 — Stale internal counts: cards are 4 of 119, not "3 of ~118".**
- `.claude/skills/dry/SKILL.md` carries FOUR cards (`card_ops`, `board_service`,
  `group_sender`, `libs.vision.prompt` — the last added in fix-4, commit `21952a01`);
  `docs/system/dry-registry.md` has exactly 119 component rows. The seed's §1.3 "3 of ~118"
  predates its own origin-phase's card.
- Fix + cost: trivial number fix (the argument "thin curated half" survives unchanged).

**m8 — "12 rule-of-three clusters in potential_pipeline" is not reproducible from the data.**
- Grouping `tooling/dry/baseline.json` (86 entries — that half of the claim is EXACT) by
  identical fragment hash yields 9 families with ≥3 files, all in `potential_pipeline`. No
  clustering definition accompanies the "12" — and family semantics (hash-identity vs
  transitive file overlap vs folder grouping) is exactly the undefined core of
  `clusters.py`.
- Fix + cost: define family semantics in Design (already in row-5 scope); caveat the number.
  Trivial.

**m9 — LANGUAGE POLICY's violation inventory is incomplete.**
- The generator emits THREE Russian strings, not the two the seed lists:
  `tooling/dry/registry/build_registry.py:157` («DRY-реестр»), `:161` («описание»), and
  `:171` («## Кандидаты лестницы») — so "a one-line generator fix" is a three-line fix and
  the Execute task should say so.
- Fix + cost: trivial.

**m10 — Backlog row contradicts the seed on the threshold micro-research status.**
- `docs/development/backlog.md:45` still says the threshold micro-research
  (`wf_e10dff52-92c`) "висит" (pending); the seed says DONE 2026-07-11 and folded in. This
  contradicts the seed's own CROSS-REFS self-verify claim ("backlog row ↔ this seed …
  mutually consistent").
- Fix + cost: one backlog line. Trivial.

**m11 — The owner-signed hook diff is under-scoped in the inventory; skill-edit governance is
inconsistent between W2 and R2.**
- R2's document-form enforcement ("the hook-gate greps 'section exists and is non-empty'")
  is a SECOND `require-selfverify.sh` change, but inventory row 7 names only R4's verdict
  floor. The owner-signed diff must enumerate both, or a fresh session may ship the R2 grep
  outside the sign-off.
- W2's `dev-execute` checklist line carries an explicit "enters ONLY on the owner's yes at
  Design approval" gate; R2's `dev-design`/`dev-plan` step edits and R1's `dev-post-work`
  line carry no such wording — yet CLAUDE.md makes ALL skill edits owner-gated. A fresh
  session cannot tell whether the 2026-07-11 walkthrough already constitutes permission for
  those three or whether each needs the same Design-approval "yes".
- Fix + cost: two clarifying lines in the seed/Design doc. Trivial, but it is the one place
  a fresh session would otherwise have to ping the owner outside the two designed sign-off
  points.

**m12 — W4 trigger wording drift: "commit time" vs the decided triggers.**
- §4 fork 4 says docstring PRESENCE "is checked at commit time by the W4 ratchet"; the W4
  decision block defines the triggers as (a) a pytest drift-lock and (b) `check.sh` at
  Post-work — neither is commit-time (no pre-commit trigger was decided). Execute could wire
  a third trigger from the fork text.
- Fix + cost: one line ("at test time" or decide a commit hook explicitly). Trivial.

**m13 — Name collision: row 3's `baseline.json` vs the existing jscpd `tooling/dry/baseline.json`.**
- The symbols ratchet baseline must live at a distinct path (e.g.
  `tooling/dry/symbols/baseline.json`) or carry a distinct name; the seed's bare
  "`check_new_symbols.py` + `baseline.json`" invites a clash with the file check.sh already
  stages at step 8.
- Fix + cost: one word. Trivial.

**m14 — "#10: industry-converged minimal core is name + description" — refuted on specifics.**
- Verified: Backstage requires `metadata.name` + `spec.type` + `spec.lifecycle` +
  `spec.owner` (description explicitly optional); Cortex requires `info.title` +
  `x-cortex-tag` + `x-cortex-type`; OpsLevel requires `name` + `type` + `owner`. The
  converged REQUIRED core is name + type + owner; description is optional everywhere. The
  rot-mode half is PARTLY right (Cortex documents manual-ownership staleness; Backstage's
  documented rot is structural orphans). The seed's DECISION (derive everything, zero
  hand-typed fields, no owner field for a solo owner) is unaffected and remains sound.
- Fix + cost: reword the justification. Trivial.

**m15 — The Docusaurus caveat is wrong (and can simply be deleted — good news).**
- Modern Docusaurus RECOMMENDS file-path links WITH the `.md` extension: "Docusaurus'
  Markdown loader will convert the file path to the target file's URL path (and hence remove
  the `.md` extension)" (https://docusaurus.io/docs/markdown-features/links). The adopted
  keep-`.md` convention is compatible with MkDocs, TechDocs AND Docusaurus; no "mechanical
  suffix fix" would ever be needed.
- Fix + cost: delete one sentence. Trivial.

**m16 — InnerSource provenance is weaker than the citations imply.**
- "Portal Hygiene" (badge-expiry, grounds the card-freshness loop) and "Improve Findability"
  exist ONLY in the GitHub source repo at maturity "Initial" — the cited
  patterns.innersourcecommons.org URLs 404 on the live site, and Portal Hygiene is a
  community-preserved orphan ("upstream had disappeared"). Content matches what's claimed;
  the pattern-pedigree is early-stage, not established practice. The Portal (~100 entries)
  and Repository Activity Score patterns ARE live and confirmed.
- Fix + cost: re-cite to the GitHub paths; keep the design (change-based re-attestation
  stands on its own logic). Trivial.

**m17 — Known counter-evidence to mandatory docstrings is absent from the R1 scope-spike
inputs.**
- ESLint REMOVED its own `require-jsdoc` rule from core (v9) rather than harden it; Google's
  Python style guide explicitly exempts functions that are "not externally visible, very
  short, obvious" — the noise-docstring failure mode ("Returns the foo") is the documented
  reason such mandates get rolled back. The seed's data spike will judge samples
  "candidate / noise" but does not instruct the judge to ask "would the MANDATED docstring
  be non-noise here?" — the wide-scope variant risks recreating the pattern the ecosystem
  walked back.
- Fix + cost: one sentence in the spike's judging criteria. Trivial; materially improves the
  scope decision.

**m18 — Two vendor-claim qualifiers.**
- CodeRabbit's embedding layer is advisory BY DEFAULT — a blocking mode exists
  (`enforcement_level: error`, required status check), so "advisory layer" needs the
  qualifier. And SonarQube's "AI Code Assurance" gate DOES include classic duplication
  ("Duplication in the new code ≤ 3.0%") — the seed's "gates security/coverage, NOT
  semantic duplication" is right on "not semantic" but wrong on the gate's contents; the
  correction actually REINFORCES the seed's own 3% anchor.
- Fix + cost: two qualifiers. Trivial.

**m19 — The semantic-upgrade trigger may be slower than the field it's defending against.**
- 2025-26 agent-tooling consensus (verified: Codex semantic-indexing feature request; the
  "why coding agents still use grep" analysis) is LAYERED retrieval — grep first, a semantic
  layer for renamed concepts — precisely because grep systematically misses
  `normalize_msisdn` when the probe greps "phone". The seed's miss-loop is genuinely well
  designed (miss row → Saturday retro → owner → additive sixth source), but it counts misses
  via manually-written observation rows and signals at "5+". Since the probe hit-rate KPI is
  already planned, making the hit/miss counter CUMULATIVE in the Post-work report from day
  one costs nothing and shortens the detection loop.
- Fix + cost: one line in the R2 KPI spec. Trivial.

**m20 — The JetBrains 95th-percentile claim has its causality reversed.**
- Seed: "JetBrains deliberately set PyCharm's clone-underline threshold at the 95th
  percentile of real clone sizes 'to filter out trivial, universal code'". Verified against
  the actual paper (Grotov et al., JetBrains Research, MSR 2023,
  https://arxiv.org/pdf/2303.13247): PyCharm's threshold (45 CST elements) "was established
  empirically back when the system was developed"; the 95th-percentile figure is a POST-HOC
  2023 measurement made to port an equivalent threshold to Datalore/DataSpell — not a
  deliberate design-time percentile choice. (The paper also uses a Python-specific CST
  metric, distinct from the IntelliJ-platform "units" inspection — two mechanisms
  conflated.) The threshold GUIDANCE the seed draws (floors filter trivial clones) is
  unaffected; the "engineered industry norm" narrative slightly overstates this leg.
- Fix + cost: reword one sentence. Trivial. All FOUR other threshold claims verified exact
  (see §2).

---

## 2. Checked and CONFIRMED correct

Internal (verified directly against the repo):
- `tooling/dry/check.sh` matches seed §3 exactly: ast-grep scan + canary-in-output, ast-grep
  rule-tests, jscpd harness self-test, radar vs baseline via `gate.py` (new-debt-only red),
  registry regen, size ratchet `--shrink`+`--check`, staging of generated artifacts.
- `require-selfverify.sh`: R4's premise is accurate — the reuse-verdict gate checks only
  LINE PRESENCE on newly added design docs (lines 44–58); 8 required Self-verify gates for
  plans; the combined stage+commit bypass guard; and the 2026-07-04 string-literal rake is
  a real recorded observation (`docs/development/process-observations.md:54`).
- The four dry-2 gates exist where claimed: dev-design §3 reuse gate + `Reuse verdict:` hook
  block (SKILL.md:40–44), dev-plan REUSE-CATALOG (:77, :178), dev-execute no-3rd-duplicate +
  card-in-same-commit (:30–32), dev-post-work step-3 dry gate running check.sh (:38–44).
- jscpd baseline: exactly 86 pairs (`tooling/dry/baseline.json` entries) — the seed's "86
  pairs" is precise.
- Knowledge-sync gate, ephemeral design/plan/hand-off lifecycle, and git-history
  retention (`git show <sha>:path`) are all as the seed describes (`.claude/rules/process.md`).
- `docs/system/` specs sampled are English (FEATURES.md description extraction is feasible).
- The Saturday auto-retro is real infrastructure: systemd `process-retro.timer`, next run
  Sat 05:02 UTC; `docs/development/retro-reports/2026-07-11.md` exists.
- The `comment-analyzer` review agent exists (pr-review-toolkit) — the W1 docstring-truth
  reviewer is not vaporware.
- Commits check out: `972c91da` (fix-4 reuse-verdict pass — dry-3's origin), `33ba5837`
  (dry-2 gates merge), `f947a2b8` (gate-locks mutation-proof precedent).
- The dry-4 research brief's block D9 (AI-operator research) exists as claimed (:131).
- The registry IS generated with a "DO NOT EDIT" header, module-level rows + consumer
  counts, exactly as §1.1 describes; `docs/system/dry-symbols/` does not exist yet and the
  seed correctly marks all future paths as new artifacts (PATH-PIN honest).

External (verified by primary-source fetch):
- Sphinx autodoc + Doxygen: the hybrid "docstring at the symbol → generated index" pattern
  is exactly what they document. SCIP + Universal ctags: generated from source (the "never
  hand-edited" phrasing is an inference, not a documented quote — noted, harmless).
- Meta's Glean is at glean.software (Meta Platforms footer, facebookincubator/glean, Angle
  query language) — not the enterprise-search company.
- Backstage `orphanStrategy: delete` is CONFIRMED as the shipped default.
- Microsoft ACL pattern page says what's attributed.
- ArchUnit FreezingArchRule: "will automatically reduce the known stored violations to
  prevent any regression"; `allowStoreUpdate` default true — auto-shrink is default.
- Ruff RUF100 (fixable unused-noqa) and typescript-eslint `ban-ts-comment`
  `minimumDescriptionLength` (default 3; strict preset 10) — both as cited.
- Sonar's "don't add overall-code conditions to a new-code gate" guidance exists and is
  STRONGER than the research's "предостерегает" (a documented recommendation with
  rationale).
- Rust RFC 2383 (lint reasons / `#[expect]`), the RFC template's Prior-art section, and RFC
  2333's self-prediction ("in a majority of cases, the prior art section will simply be
  left empty with 'N/A'") — all exact.
- FSE 2025 suppression study: DOI 10.1145/3715729 resolves; 7,357 suppressions / 46 Python
  projects / 50.8% useless — every number exact (verified against the authors' PDF).
- jscpd: v5 = Rust rewrite with README benchmarks 24–37×; `ai` reporter ("~79% fewer tokens
  than the default console reporter"); pairs-only limitation (issue #221) with PMD CPD
  grouping N-way as the contrast; defaults min-tokens=50 / min-lines=5; modular
  @jscpd/core|finder|tokenizer + 13 reporters. (See M2 for the "already shipped" problem and
  the jscpd-server engine-skew nuance.)
- Furnas 1987: "two people favored the same term with probability less than 0.20" — the
  ~80% framing is the correct complement.
- InnerSource: Portal pattern's ~100-entries scaling limit and Repository Activity Score —
  both live and as cited.
- Slopo: exists, 224 stars (seed said 223 — within drift), and the author's own framing IS
  candidate-generation: "Each pair is a potential duplicate to confirm"; "Not every code
  duplication is unwanted". The seed's O(n²)/130s/4.8GB numbers come from the
  micro-research's own live test (not externally checkable; consistent with the author's
  positioning).
- Metz ("duplication is far cheaper than the wrong abstraction") and Dodds (AHA) — correctly
  attributed; the seed's tiny-clones floor rests on genuinely contested but real ground, and
  a published steelman against Metz exists (codewithjason.com) — worth a one-line
  acknowledgement, not a change.
- Clone thresholds (all exact, m20 aside): SonarQube duplication = ≥100 successive
  duplicated tokens across ≥10 lines, Java ≥10 statements (metric-definitions docs); the
  built-in "Sonar way" gate condition is "Duplication in the new code is less than or equal
  to 3.0%" AND the meta-claim holds — no rationale for 3% is documented anywhere Sonar-side
  (docs list it bare; the community thread on the metric contains no staff explanation);
  Svajlenko & Roy survey verbatim: "very small clones are often spurious … Typical minimum
  clone sizes are 6-15 original source lines, and 30-100 tokens"; Mondal/Roy/Schneider
  SANER 2018 verbatim: "around 80% of all consistent updates during system evolution occur
  in micro clones" (<5 lines, genealogy over commit history). The seed's honest caveat
  ("nobody documents WHY 3% — convention anchor, not science") is itself CONFIRMED accurate.

---

## 3. Internal consistency + completeness

Consistency: good overall — §2's orientation map matches OWNER DECISIONS (the "AUTHORITY
NOTE" pattern works); §4 fork closures match the decision blocks 1:1; inventory rows trace
to decisions; the 5-skill count (row 8) reconciles with W2 (2) + R1 (1) + R2 (2). The
inconsistencies found are m8, m10, m11, m12, m13 above, plus M2 (a decision block
contradicting the live repo).

Completeness (could a fresh Design session execute without owner pings beyond the two
designed sign-off points — the hook diff and the checklist lines?): **yes, with the four
pre-answers from m5 / m11 / m12 / m13 folded in.** m11 is the one genuine "would have to
ask" — the governance status of the dev-design/dev-plan/dev-post-work edits and the scope of
the owner-signed hook diff. Everything else in the seed is specified to an executable level
(the spikes carry methods and acceptance criteria; the canary/mutation-proof pattern is
uniform; the probe's sources, ranking, output format and failure semantics are all pinned).
M1 adds one evaluation the seed does not currently mandate; it fits inside the existing R1
spike session.

---

## 4. Pre-mortem — dry-3 ran for a year; what broke first?

Ranked by estimated probability:

1. **Ritual probe reports (the Goodhart hole in R2's gate).** The hook greps "section exists
   and is non-empty" — a pasted "0 candidates found" report satisfies it forever. The
   REAL check (Post-work jscpd-vs-probe cross-check, by hand, 2 min) depends on a session
   remembering an unforced step; those decay. First observable symptom: probe reports get
   shorter and the miss rows stop appearing — which reads exactly like SUCCESS. Mitigation
   already half-designed: make the hit/miss counter cumulative and machine-printed (m19),
   so silence becomes visible as a flat-zero line.
2. **Hatch-reason boilerplate passes the minimum-length bar.** The AI operator writes
   plausible 40-char reasons; the counter stays visible but the OWNER is the only reader,
   and owner attention is the scarcest resource in this system (solo owner, weekly retro,
   Telegram report). M≈N detection assumes the Post-work report is actually read. The
   refuter agent spot-check is the real defense — it must stay adversarial, not become a
   rubber stamp (same self-attestation dynamic one level up).
3. **Docstring truth drift.** The seed's honest boundary — "the ratchet checks PRESENCE, not
   TRUTH" — is where the first trust-loss event happens: a refactor edits behaviour, keeps
   the one-liner, the index confidently lies, a design builds on the lie. Cards got a
   freshness loop; docstrings deliberately did not (review-only). After the first incident,
   expect pressure to extend `verified:`-style re-attestation to hot symbols.
4. **FEATURES.md dead rows (m5).** No spec-retirement mechanism exists; a year of pivots
   (this repo retires features fast — see the memory of dissolved/retired designs) leaves
   ghost features the owner stops trusting, and the debt counter normalizes as background
   noise.
5. **Glossary staleness.** RU→EN aliases and the concept-verb vocabulary grow only when a
   session notices a miss AND writes the row; the vocabulary problem the glossary exists to
   solve migrates INTO the glossary. Symptom: probe misses for concepts the owner discussed
   in Russian six months ago.
6. **Index-scope creep vs token budget.** The per-package sharding is right, but if the R1
   spike lands on "wide" (all public), two years of growth makes the biggest shard
   (potential) exceed comfortable selective-read size; the probe stays fine (grep), but the
   "LLM reads it whole at Design" habit quietly stops, and with it the serendipitous
   neighbour-spotting the index was partly for.
7. **Tool skew.** If the jscpd-server MCP is adopted while its engine stays 4.2.5 (M2 note),
   radar and MCP report different clone sets; the first time the R3 step and check.sh
   disagree, a session burns an hour reconciling and files the mechanism as flaky.

The common thread of 1–4: every mechanism whose tooth is an EXIT CODE will likely still be
alive in a year (the canary/mutation-proof pattern is genuinely strong); every mechanism
whose tooth is a READER (owner or refuter) is where decay concentrates. The design already
knows this — its "standard tooth set" says so — the pre-mortem's message is: apply tooth (a)
(exit code) to the two reader-dependent loops wherever a machine-checkable proxy exists
(cumulative counters printed by scripts, not sessions).

---

*Review artifacts: 9 verifier agents (Sonnet) + direct repo checks; all external verdicts
carry primary URLs above. Not committed — review deliverable only.*

## Self-verify (commit gate — appendix added by the AUTHOR when committing; everything
above this heading is the independent reviewer's text, untouched)

- **GROUND-TRUTH** — reviewer verdicts carry primary URLs / file:line inline; the author
  independently re-verified the checkable internal claims before accepting (check.sh:9
  jscpd 5.0.12; 4 cards / 119 registry rows; 78 spec files; 3 Russian generator strings at
  build_registry.py:157/161/171; the stale backlog line; the existing
  tooling/dry/baseline.json) — all matched.
- **CROSS-REFS** — all 20 findings are folded into the seed
  (`2026-07-09-dry-3-design.md`, same commit): M1 → R1 point 5 spike; M2 → R3 mechanics
  (2); M3/M4/m16 → "Evidence corrections" block; m5/m6/m14/m15 → the #10 block;
  m7/m8/m9/m12/m13/m17/m18/m19/m20 → in-place fixes marked "(review mx)"; m10 → backlog
  row; m11 → R4 sign-off scope + OWNER EDICT authorization note.
- **PATH-PIN** — the artifact under review and its two base files exist at the paths in
  the header; all repo paths cited in findings were verified during the review itself.
- **BLAST-GREP** — this file changes no code; it is referenced from the seed's Status
  block and the backlog row (both intentional).
- **REUSE-CATALOG** — the review's own M1 finding IS the reuse check applied to the seed's
  inventory; no new mechanism is proposed by this report.
- **OBSERVABILITY** — provenance: independent agent run (9 verifiers), primary URLs inline;
  author's re-verification commands recorded in the session transcript.
- **ERROR-SURFACING** — the report itself is the error-surfacing artifact; the author
  accepted all 20 findings with zero refutations (recorded in the seed's Status block).
- **RED-FIXTURES** — genre substitute: the review's method was adversarial verification of
  live claims (the "red" attempt against each); no code ships in this document.
