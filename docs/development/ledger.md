# Ledger — selfheal-engine-hardening DESIGN (2026-08-11)

Design doc: `docs/development/plans/2026-08-11-selfheal-engine-hardening-design.md`.
Session: interactive, owner present; seed = backlog row (commit `a7fdaaae8`, seed session 293d8b91).

## Step ledger

- [x] Step 1 (Triage): DONE — NON-TRIVIAL (10 seed items across the conductor's scheduling,
  schema, accounting, reporting, prompts) → full chain. look-back: nothing trivial hidden
  inside; item 9 LOOKED like a one-line rule edit and turned out to be a checker regex bug —
  triage as non-trivial was right.
- [x] Step 2 (Appetite): DONE — one working day for the design; external research inherited
  from the seed session so the budget went to code + DB verification. look-back: held; no
  research ballooning.
- [x] Step 3 (Discover): DONE — LOCAL: read IN FULL conductor.py, repair_queue.py,
  launchers.py, claude_proc.py, interlocks.py, works.py, limits.py, store.py, retro.py,
  checker.py, decoys.py, worktrees.py (+ home_estate.py attempt-loop call sites) and
  `docs/system/tooling/selfheal.md`; verified EVERY seed claim against the live DB
  (`psql -d selfheal`): runs 70–75 numbers, run 71 `demoted:12`, run 72 works $6.73, run 74
  OOM meta, 32 zombie `running` rows (seed said 15), 71 unreported fixed rows, 28 recurred
  stamps Aug 6–9 (seed said 8), queue 13 open/5 waiting, row 550 full record. SPIKE (live
  probe): reran row 550's probe (exit 1) and executed the checker `_CITATION` regex against
  the live rule line — proven it extracts phantom `.claude/approved-config.sh` from the
  correct `.sha256` citation; this REPLACED item 9's diagnosis. EXTERNAL facts re-verified at
  source THIS session (owner asked «проверено в интернете?»): arXiv:2303.11366 (Reflexion),
  arXiv:2303.17651 (Self-Refine ~+20%), arXiv:2607.26117 (33–68% same-bug reproduction when
  shown own failed code vs 2–14% blind), arXiv:2605.08563 (context contamination, ~7×) — all
  four fetched from arxiv.org and confirmed saying what the seed claims; industry patterns
  (smoke test, podFailurePolicy, zombie sweep, outbox, ready queue) inherited from seed
  session 293d8b91 with sources cited in the committed backlog row. Research agents launched:
  ZERO (external angle pre-done; local angle is hand-read by rule) — so no research-plan
  confirmation was owed. Reuse gate: `dry` skill invoked, registry opened, probe run
  (`--area tooling/selfheal`, 0 duplicate families; report pasted in the doc §New
  components/concepts). Reuse verdict (in doc §2): extend the selfheal engine modules +
  compose `classify_error` (libs/templates/claude_banners.py) and `libs.core.timezone`;
  build new (no catalog neighbour — tooling/selfheal is outside the dry registry zone) only
  engine/preflight.py + engine/janitor.py. look-back: what I almost missed — the recurrence
  matcher's artifact+class false positive AND the seed-key can't-re-queue inverse; both found
  by reading retro.py/checker.py fully rather than trusting the seed.
- [x] Step 4 (Define): DONE — doc §1 (context · drivers a–g · success criteria ·
  out-of-scope). look-back: success criteria are all mechanically checkable.
- [x] Step 5 (Clarify): DONE — the seed pre-answered the forks (owner words recorded in the
  row); the one open offer (OOM pre-guard as an 11th item) was put to the owner in chat and
  NOT taken (his «все ок» closed it); no other ambiguity left. look-back: decision-critical
  content went in standalone chat messages with no trailing tool call, per the skill.
- [x] Step 6 (Brainstorm): DONE — superpowers:brainstorming invoked for its solution work
  per dev-design §6; six real forks generated and settled (doc §2: scheduler, deferral,
  env-death test, heartbeat, catch-up semantics, leg-B placement). look-back: its spec-file
  ritual correctly skipped — our doc path/structure governs.
- [x] Step 7 (Decide): DONE — matrix SKIPPED with stated reason (each fork ≤3 options, one
  dominant criterion; reasons written per fork in doc §2). look-back: none of the forks had
  ≥4 live criteria; a matrix would have been ritual.
- [x] Step 8 (Grill): DONE — pre-mortem invoked in design-grill mode (I/O ritual skipped per
  dev-design §8); 9 failure causes + inversion + prerequisite feasibility in doc §5, each
  mitigated in-design or accepted with the residual named. look-back: grill finding 3 (manual
  drain pattern) actually CHANGED the design — manual runs never defer.
- [x] Step 9 (Write the doc): DONE — `docs/development/plans/2026-08-11-selfheal-engine-
  hardening-design.md`, numbered §1–§7 + §New components/concepts, 12-change overview table,
  §3 overview presented to the OWNER before §4 detail (chat, RU, «чего не хватает?» →
  «все ок закрывай дизайн»); deletion completeness for `batch_by_nonoverlap` enumerated in
  §4.6; conventions reflected (frozen dataclasses, Literal sets, structured log events,
  migrations discipline). Folder layout: no new packages — two new modules inside the
  existing `tooling/selfheal/engine/` (owner-approved with the overview). look-back:
  spec-drafting is §4.12's enumerated section list (the system spec exists; deltas land at
  Execute per the knowledge-sync gate).
- [x] Step 10 (Self-review): DONE — doc §6; signature-vs-prose pass found and closed two
  seams while drafting (AttemptOutcome.verdict_reason consumed by §4.10;
  ClaudeOutcome.error text consumed by §4.1's classifier). look-back: also re-checked the
  catch-up set definition against retro-closed rows with NULL run_id — excluded by the
  run_id condition, no noise; stated in §4.5's set definition.
- [x] Step 11 (Finish): DONE — owner approved the design in chat («все ок закрывай дизайн»,
  2026-08-11); this ledger; hand-off created via dev-hand-off with NEXT: Plan; backlog row
  updated; finish commit + session-end mechanical check follow in this session. look-back:
  the two owner touchpoints (overview, approval) both happened in chat, his channel.
