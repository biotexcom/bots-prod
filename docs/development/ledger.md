# Ledger — selfheal-f7a DESIGN (2026-08-18)

Design doc: `docs/development/plans/2026-08-18-selfheal-f7a-custody-tooling-design.md`.
The doc was authored and owner-settled across earlier sessions today (second edition
`053b44a36` after three independent reviews; executor-lens pair review `b39a46c18`);
this session ran the formal Design stage on it: fact re-verification at source, the
grill, minimal-delta corrections, and the stage finish.

## Step ledger

- [x] Step 1: DONE — triage NON-TRIVIAL (custody tooling restructure, two-phase
  dependency); full chain run, scaled: authoring work already existed, so this session's
  chain is verify + grill + finish. look-back: re-checked that no step was skipped merely
  because the doc pre-existed — steps 6–7 are skipped for recorded reasons, not silence.
- [x] Step 2: DONE — appetite: one session (finalize an already-reviewed design), set
  before touching the doc; held. look-back: no research balloon — only spot-checks that
  fit the appetite.
- [x] Step 3: DONE — no new web research (the doc carries its dated Sources table:
  Kubernetes GC, SLSA provenance, MkDocs validation, Anthropic skill authoring — all
  fetched 2026-08-18 by the authoring sessions). Local re-verification at source THIS
  session: `checker.py:270` (passport queued only `if is_home_skill`) and `:278` (TTL
  only with `verified_at`) re-read; `seed_estate.py::_project_skill_category` → `utility`
  fallback confirmed; registry counts re-measured live (`skill` 70/25 passports,
  `command` 10/0, `rot_ttl_days` unset everywhere); 191 part files recounted;
  `_ttl_days` (checker.py:157–163) confirmed to already support clockless parts; probe
  banks re-enumerated — FOUR found (80 questions), not three (60): the miss is fixed in
  §A2. Spike: none needed — no external capability bet; everything is local code + the
  selfheal DB. `Reuse verdict: extend` (doc line 17, ladder rung 1; reuse-probe report in
  §New components). look-back: re-measuring instead of re-reading is what surfaced the
  fourth bank; counts in the doc now match today's tree.
- [x] Step 4: DONE — problem statement lives in the doc header + §A1 (context, why the
  split, success = Definition of done 1–7, out of scope = f7b content moves and f10
  checks, stated in place). look-back: DoD items each map to a numbered section.
- [x] Step 5: DONE — no open ambiguity left: the two decision forks this design carried
  (command-freshness split; audit cadence) were settled by the owner 2026-08-18 and are
  recorded verbatim in §A5 and §A1 («Settled by the owner», «owner's number»). Nothing
  new asked this session. look-back: searched the doc for unresolved «build or bend»
  style forks — one remains (A2.3 runner) and is EXPLICITLY assigned to Plan, not left
  dangling.
- [skip] Step 6: SKIPPED — options were generated and judged by the authoring sessions
  (three-reviewer panel, independent-designer alternative with the plan hidden) and the
  owner settled the forks; re-brainstorming a settled design churns content. look-back:
  confirmed the second edition records what the alternatives changed (commit
  `053b44a36` message carries the changelog).
- [skip] Step 7: SKIPPED — no ≥3-option ≥4-criteria decision left open for a matrix; the
  standing choices (two-phase split, record-here/check-in-f10) carry their stated
  reasons in the doc. look-back: checked §A5 states WHY copying the skill regime to
  commands is wrong (outside-rot vs inside-rot), not just the verdict.
- [x] Step 8: DONE — grill run this session (pre-mortem design-grill framing + red-team
  + inversion + prerequisite feasibility); 8 findings recorded in §A7 with dispositions:
  1 fixed now (fourth probe bank), 2 mitigated now by doc edits (A1.4 mapping-as-input;
  A3.2 cascade = `invalid_at` propagation), 2 verified safe with live-data evidence
  (A1.1 transition window; A3.4 clockless mechanism), 2 deferred to Plan as named guard
  requirements, 1 accepted (baseline cost on the shared rate limit). look-back: each
  finding names its evidence or its Plan-side landing spot; none is a vague worry.
- [x] Step 9: DONE — doc updated by minimal deltas only (§A2 eighty probes / four banks;
  §A1.4 mapping is f7b-time input; §A3.2 cascade semantics; §A7 grill record; §A8
  self-review record; §New components sixty→eighty sweep). Structure keeps the doc's
  A-numbering; no full-file rewrite. look-back: decision-reversal sweep run — grep for
  `sixty|three banks|60 quest|three trigger` across f7a/f7b/f10 designs + backlog shows
  only the corrected f7a lines.
- [x] Step 10: DONE — self-review recorded in §A8: three-reviewer + executor-lens
  history cited by sha; this session's at-source re-verification listed;
  signature-vs-prose walked (every column the prose consumes exists in `artifacts`
  today; the one new column `parent_id` is declared in §New components). look-back:
  checked §A7/§A8 do not contradict A1–A6 — the corrections they record are already
  applied in place.
- [x] Step 11: DONE — this ledger; hand-off
  `docs/development/handoff/selfheal-f7a-custody-tooling.md` created with `NEXT: Plan`;
  backlog row Status synced; work commit + hand-off commit landed (hashes in the
  hand-off checklist); session-end mechanical check run (design doc clean in
  `git status --porcelain docs/development/plans/`, hand-off present on disk).
  look-back: hash rule respected — work committed first, hash read, then the hand-off
  committed.
