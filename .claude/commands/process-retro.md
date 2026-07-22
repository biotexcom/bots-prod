Dev-process retrospective: cluster accumulated process observations into patterns and produce evidence-backed improvements to rules/skills/commands — tighten, SHORTEN, sharpen, speed up. Invoked by the Saturday automation (`tooling/selfheal/scripts/process_retro_weekly.sh`), by Claude itself when `docs/development/process-observations.md` piles up (≥10 entries), AND whenever the owner asks to see / review / apply a retro report («дай отчёт», «что нашёл ретро», «применяй») — ALWAYS invoke this command for that, never wing it from memory. Applying stays owner-gated.

## Improvement dimensions — every proposal aims at one (or several)

- **FIX** — broken, stale, contradictory, factually wrong (paths, commands, versions).
- **TIGHTEN** — a step that gets skipped or hand-waved → make it enforceable and unambiguous (evidence-link ledger wording, exact command to run, `/harden-skill` candidate).
- **SHORTEN** — cut bloat: dead words, duplicated content (same rule stated in two files → one source + pointer), steps nobody needs. Every line a session loads costs time and attention — **cutting IS an improvement even when nothing is broken**. Target: skills ≤500 lines, rules lean.
- **SHARPEN** — better wording: concrete over abstract («run X, expect Y» over «make sure quality is good»), and more accurate `description:`/first-line triggers so the right skill fires at the right moment.
- **SPEED** — sessions must finish tasks in LESS time: reorder steps (front-load the read list), kill redundant re-reads, replace «investigate» with the known answer, pre-computed checklists over open-ended exploration. Source of truth = time-burn evidence from transcripts/journals (repeated greps, re-reading one file, long thinking before trivial steps).

Also hunt: rules never invoked by any session (dead weight → propose delete), missing drift-locks for rules that rot, same concept defined twice with drift.

## Anti-overfit law (the golden-set lesson, A/B-proven in this repo)

NEVER propose from a single incident — one-example tuning drops real catches. A proposal needs
**≥2–3 INDEPENDENT cases**. Sole exception: a hard breakage (broken hook, gate hole, factually
wrong command/path) — propose even if seen once. SHORTEN/SHARPEN proposals may instead cite the
text itself as evidence (quote the bloat/duplication — it is objectively verifiable), but must
show the exact before/after.

## Inputs (read in order)

1. `docs/development/process-observations.md` — primary (`## Log` + last `## Retro history` marker = this run's window).
2. **Last retro's APPLIED changes** (from `## Retro history`) — verify each: did the friction disappear from this week's data? Improvement not confirmed after 2 windows → propose revert or rework. This closes the loop.
3. «⚠️ Owner — proposals» blocks in current hand-offs (`docs/development/handoff/`).
4. `git log` since the last retro — churn hotspots, repeated fix-up commits.
5. claude-mem observations for the window (skip if MCP unavailable — note it).
6. Transcript samples (`~/.claude/projects/-root-clinic-bot/*.jsonl`) — for sessions flagged confusing AND as the SPEED evidence source. Mine what sessions did not notice about themselves.
7. (when SELFOPT-bootstrap ships) night `runs/` journals.

## Steps

0. **Format guard (self-healing, every run).** The accumulator's `## Log` is a TABLE and the
   LAST section of the file (so blind appends land correctly). Validate: every Log row starts
   with a status emoji (⏳/📌/✅/🚫/➡️) + date; no entries stranded outside the Log table; cells
   terse. Stray/malformed entries → move/repair them NOW and note the repair in the report.
   Statuses are the owner's decision record: ✅/🚫/➡️ rows are settled — never re-propose them.
1. Establish the window; harvest inputs into one working list.
2. Verify last retro's applied changes (input 2) — confirmed / not confirmed / revert-propose.
3. Cluster into PATTERNS — same root cause, not same wording.
3b. **Standing SHORTEN sweep (every run, no trigger needed):** inspect the heaviest always-loaded files (largest `.claude/rules/*`, `CLAUDE.md`, the `dev-*` skills) for compression candidates — duplicated statements, dead examples, prose that can become a table, steps no session uses. Goal: the SAME behavior enforced in FEWER loaded tokens → faster, more reliable sessions. A cut must survive step 6 («does it lose a load-bearing nuance?») and is verified by the next retro (friction returned after a cut → revert-propose).
4. Keep: ≥2–3 independent cases · hard breakages (single OK) · text-evidenced SHORTEN/SHARPEN. Park the rest: status 📌 + `seen:N` bump in the `## Log` row.
5. Draft ONE proposal per pattern: dimension tag · exact file · **before/after diff sketch** · evidence cases · expected effect · how the NEXT retro will verify it helped.
6. **Self-refute pass (fresh eyes):** for each proposal, try to kill it — evidence weak? would conflict with another rule? shortening loses a load-bearing nuance? Killed → park, don't report.
6b. **Acceptance-pattern learning:** scan ALL past `Retro history` lines — a finding CLASS the owner rejected ≥2 times → demote to a «watch» note (not a proposal) unless new evidence changes the picture; classes he consistently accepts → rank higher. The owner's past decisions are training signal, not noise.
7. Rank by impact (time saved × frequency). Output:
   - **Unattended run** — write the report (owner summary on top, full proposals below — the report and EVERY artifact are STRICTLY English) to the path given in the launch prompt; NO edits to rules/skills/commands, NO commits.
   - **Interactive run (owner present)** — the report is a SNAPSHOT and the world moves on
     (parallel sessions, commits, other fixes). **STALENESS RE-CHECK first, for EVERY proposal,
     against CURRENT state:** the quoted file/lines still say what the report quotes? the defect
     not already fixed meanwhile (`git log` since the report's date)? the evidence still valid?
     Classify: still-valid → present · already-done → report as such with the fixing commit, do
     NOT re-apply · invalidated → drop with the reason. Only then present the ranked list, one
     decision per item; each «yes» → apply against the CURRENT file content (never paste the
     report's diff sketch blindly). **Hardening is MANDATORY, not an offer (standing owner directive 2026-07-04):** every applied change that would otherwise rely on session discipline MUST get enforcement in the SAME run — extend the relevant hook, or run `/harden-skill` on the changed skill; the owner's «yes» to a proposal INCLUDES its hardening. Presenting «want me to harden?» instead of doing it is a defect. MUST finish with steps 8–9 — a processed report left undeleted, or decisions unrecorded in `Retro history`, is a DEFECT of this run.
8. Bookkeeping in `process-observations.md`: delete consumed rows (incl. settled ✅/🚫/➡️ rows whose outcome is now recorded in history — git is the archive); append a `## Retro history` line ≤4 lines (date · N consumed · patterns · accepted/rejected per proposal (= acceptance rate) · already-done/invalidated-at-recheck counts · applied-changes-verification results · **token medians per stage this window — output AND fresh-input** (fresh-input = context weight; rules-diet effects show THERE, output barely moves). Source: interactive → `others/retro_speed_mine.py --stats` over the window's transcripts (stage = the session's `dev-*` Skill invocation); headless → read the pre-mined `others/retro/<date>.stats.txt` the Saturday script generates OUTSIDE the sandbox; `tokens: n/a` only when neither exists · the applying commit sha).
8b. **Skill scoreboard (retro-only writes).** Update `docs/development/skill-scoreboard.md`: one row per dev-* skill / project command — runs this window (Skill-tool counts from the same stats source as step 8) · last change (`git log -1` on the skill file) · did-it-help (this run's step-2 verification outcome). The file is NON-loaded by design — no always-loaded file may reference it; run-notes never live in always-loaded skills (owner directive, accumulator rows 63+65).
9. **Report lifecycle — a report is TRANSPORT, not an archive.** Once the owner has decided every item and `Retro history` records the outcome, DELETE the report file — `git log` (applied diffs) + `Retro history` (decisions) are the archive, same ephemerality rule as designs/plans/hand-offs. A report in `retro-reports/` with all decisions taken is an orphan — delete on sight. Undecided reports stay untouched.
10. **The retro grades ITSELF by outcomes, not by another checker.** Its quality metrics live in `Retro history`: acceptance rate + applied-changes-verification results. If 2 consecutive runs land <1/3 accepted, or its applied changes keep failing verification, the retro command's OWN text (`.claude/commands/process-retro.md`) becomes the next improvement target — propose its rework to the owner (this file is improvable by the same five dimensions). The recursion terminates at the owner's decisions + outcome data — no checker-of-the-checker is built.
11. Two consecutive runs with zero proposals → recommend switching weekly → on-accumulation.

## Not this command

- Hard breakages discovered mid-week are bugs — fixed immediately on the owner's ask, never held for retro.
- Product code/features → the normal dev cycle + backlog.
- Applying proposals without the owner's explicit yes — never, in any mode.
