# selfheal — Design step ledger (2026-07-20 → 2026-07-21)

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (new autonomous machine over the whole instruction
  estate); full chain run across a two-day owner discussion.
- [x] Step 2 (Appetite): DONE — set by the owner live: a dedicated two-session discussion
  (2026-07-20/21), point-by-point confirmation of every block; research capped per-question
  (six targeted sweeps, not an open-ended fan-out).
- [x] Step 3 (Discover): DONE — evidence:
  - Local reads IN FULL: memory `project_autonomous_self_repair_design.md` (owner A–K) ·
    `2026-06-26-selfopt-design.md` (all of it, not just §15) · `others/audit/2026-07-18-estate.md`
    · `others/audit/rule-guards-report.md` · `optimizer/scripts/process_retro_weekly.sh` +
    systemd units · harden-skill SKILL.md · `others/hooks-proposal/*` (all three files) ·
    `.claude/hooks/require-harden-marker.sh` (verified the worktree exemption at line 19 myself)
    · `ai/` brain layout + qa-assistant skills enumerated live · plugin caches
    (`installed_plugins.json`, claude-mem hooks.json — via the adversarial reviewer, spot-checked).
  - Six web sweeps (reports in `others/research/`): prior-art estates (`selfopt-prior-art-…`) ·
    SkillOpt deep read to the code (`skillopt-sleep-deep-read-…`) · mid-task interruption
    (`mid-task-repair-interruption-…`) · plugin update/cleanup (`plugin-update-cleanup-…`) ·
    compaction hooks (sources in D28) · advisor mechanics (`advisor-mechanics-…`).
  - External facts verified at the primary source: bug #52218 (GitHub issue, "closed not
    planned") · SkillOpt gate-off collapse 0.554→0.026 (RESULTS.md) · advisor "at least as
    capable" constraint + server-tool mechanics (official advisor doc; Fable-advisor currently
    unavailable) · PreCompact cannot shape the summary (hooks doc) · native scheduling local
    vs cloud (scheduled-tasks doc, corrected once by the adversarial review) ·
    `CLAUDE_CODE_UNATTENDED_RETRY` nonexistent (headless doc).
  - Spikes RUN: `/advisor` slash probe (dead, $0) · `--advisor` flag probe (alive; the CLI
    printed the pairing constraint live; valid-pair headless probe deferred to ф3, recorded in
    D26) · `tooling.dry.probe.reuse_probe` (report `others/research/reuse-probe-2026-07-21.txt`).
  - Reuse verdict: design §5 — compose existing mechanisms (retro script, miner,
    checkout-claim, PG_TEST_NS, harden, skill-creator) + build new (no catalog neighbour).
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success criteria · out of scope).
- [x] Step 5 (Clarify): DONE — the entire discussion ran one-question-at-a-time with the owner;
  every ambiguity resolved before recording (30 owner-confirmed blocks).
- [skip] Step 6 (Brainstorm skill): SKIPPED — options were generated and chosen point-by-point
  WITH the owner per block (each D-block records alternatives and rejections); a separate
  `superpowers:brainstorming` pass would have re-run the same forks.
- [x] Step 7 (Decide): DONE — no weighted matrix (owner-driven per-block decisions; §1
  "Decision shape"); rejected alternatives recorded inline (D9, D25, D28, D29 owner-rejected).
- [x] Step 8 (Grill): DONE — stronger substitute for the self-run pre-mortem, recorded in §6:
  author self-review (9 fixes) + zero-context Fable adversarial session with 8 independent
  Sonnet web streams (`others/research/fable-adversarial-review.md`) → 3 CRITICAL + 9 MAJOR +
  7 minor, all owner-triaged → D29.
- [x] Step 9 (Write the doc): DONE — `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md`
  (§§1–8, D1–D30, build inventory, probe report, reuse verdict).
- [x] Step 10 (Self-review): DONE — two full passes, §7: first pass 9 reconciliations; the
  second full re-read (owner's reputation challenge) caught 9 more (D21/D22 verifier-dispatch
  contradiction, D25 stale Telegram line, D19 stale threshold, D15 count, D30 table columns) —
  all fixed, classes re-verified by grep sweeps (§7 lists them).
- [x] Step 11 (Finish): DONE — owner approved 2026-07-21 («закрывай и коммит»); backlog
  «### selfheal» section written (9 phase rows) + old SELFOPT-bootstrap row superseded;
  hand-off `docs/development/handoff/selfheal.md` created with NEXT: Plan (ф1); committed.
