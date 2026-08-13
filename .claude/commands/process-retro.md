Dev-process retrospective: cluster accumulated process observations into patterns and produce evidence-backed improvements to rules/skills/commands — tighten, SHORTEN, sharpen, speed up. Invoked by the Saturday automation (`tooling/selfheal/engine/conductor.py`), by Claude itself when journaled observation rows pile up (≥10 proposal rows in the selfheal DB), AND whenever the owner asks to see / review / apply a retro report («дай отчёт», «что нашёл ретро», «применяй») — ALWAYS invoke this command for that, never wing it from memory. Applying stays owner-gated.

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

1. Observation proposal rows in the selfheal DB — primary (`SELECT id, repair_class, red_evidence FROM repairs WHERE status='proposal' ORDER BY id`; the window is everything not yet consumed).
2. **Last window's APPLIED changes** — read from `metrics` + `repairs.outcome`, NOT from any accumulator file (there is none, and never was): `SELECT id, repair_class, outcome, close_label, close_reason FROM repairs WHERE updated_at > now() - interval '14 days' AND status IN ('fixed','closed','reverted')`. Verify each: did the friction disappear from this week's data? An `outcome='recurred'` stamp, or the same (artifact, class) journaled again, means it did not. Improvement not confirmed after 2 windows → propose revert or rework. This closes the loop the DB can actually answer.
3. «⚠️ Owner — proposals» blocks in current hand-offs (`docs/development/handoff/`).
4. `git log` since the last retro — churn hotspots, repeated fix-up commits.
5. claude-mem observations for the window (skip if MCP unavailable — note it).
6. Transcript samples (`~/.claude/projects/-root-clinic-bot/*.jsonl`) — for sessions flagged confusing AND as the SPEED evidence source. Mine what sessions did not notice about themselves.
7. (when SELFOPT-bootstrap ships) night `runs/` journals.

## Steps

0. **Input sanity (every run).** The observations are DB ROWS. The markdown accumulator this
   step used to validate was retired at ф4 and never existed on disk afterwards, so there is no
   table to repair — do not rebuild one. Validate instead: every row you are about to judge
   carries a `repair_class` and non-empty `red_evidence`; a row with neither is unjudgeable, so
   `reject` it with exactly that as the reason rather than guessing. A row already `closed` is
   the settled decision record — never re-propose it.
1. Establish the window; harvest inputs into one working list.
2. Verify last retro's applied changes (input 2) — confirmed / not confirmed / revert-propose.
3. Cluster into PATTERNS — same root cause, not same wording.
3b. **Standing SHORTEN sweep (every run, no trigger needed):** inspect the heaviest always-loaded files (largest `.claude/rules/*`, `CLAUDE.md`, the `dev-*` skills) for compression candidates — duplicated statements, dead examples, prose that can become a table, steps no session uses. Goal: the SAME behavior enforced in FEWER loaded tokens → faster, more reliable sessions. A cut must survive step 6 («does it lose a load-bearing nuance?») and is verified by the next retro (friction returned after a cut → revert-propose).
4. Keep: ≥2–3 independent cases · hard breakages (single OK) · text-evidenced SHORTEN/SHARPEN. Park the rest by leaving the row alone — the friction counter (`meta.hits`, one per distinct calendar day) does the `seen:N` bump mechanically now, and 3 hits promote it without you.
5. Draft ONE proposal per pattern: dimension tag · exact file · **before/after diff sketch** · evidence cases · expected effect · how the NEXT retro will verify it helped.
6. **Self-refute pass (fresh eyes):** for each proposal, try to kill it — evidence weak? would conflict with another rule? shortening loses a load-bearing nuance? Killed → park, don't report.
6b. **Acceptance-pattern learning:** read the rejection history from the DB — `SELECT repair_class, count(*) FROM repairs WHERE status='closed' AND close_label='rejected' GROUP BY 1 HAVING count(*) >= 2`. A CLASS rejected ≥2 times → demote to a «watch» note (not a proposal) unless new evidence changes the picture; classes that keep ending `fixed` with `outcome='holding'` → rank higher. Past decisions are training signal, not noise.
7. Rank by impact (time saved × frequency). Output:
   - **Unattended run** — write the report (owner summary on top, full proposals below — the report and EVERY artifact are STRICTLY English) to the path given in the launch prompt; NO edits to rules/skills/commands, NO commits.
   - **Interactive run (owner present)** — the report is a SNAPSHOT and the world moves on
     (parallel sessions, commits, other fixes). **STALENESS RE-CHECK first, for EVERY proposal,
     against CURRENT state:** the quoted file/lines still say what the report quotes? the defect
     not already fixed meanwhile (`git log` since the report's date)? the evidence still valid?
     Classify: still-valid → present · already-done → report as such with the fixing commit, do
     NOT re-apply · invalidated → drop with the reason. Only then present the ranked list, one
     decision per item; each «yes» → apply against the CURRENT file content (never paste the
     report's diff sketch blindly). **Hardening is MANDATORY, not an offer (standing owner directive 2026-07-04):** every applied change that would otherwise rely on session discipline MUST get enforcement in the SAME run — extend the relevant hook, or run `/harden-skill` on the changed skill; the owner's «yes» to a proposal INCLUDES its hardening. Presenting «want me to harden?» instead of doing it is a defect. MUST finish with steps 8–9 — a processed report left undeleted, or decisions left unrecorded on their rows, is a DEFECT of this run.
8. Bookkeeping in the DB: CLOSE each consumed row with a label and a reason — never a status nothing reads. Every observation you judged is emitted as one of the three verbs (`equip` / `cluster` / `reject`, §Output below), and the conductor applies them: `equip` advances the row, `cluster` opens one task and closes its members `became_task` naming the new id, `reject` closes it `rejected` with your reason ON the row. The old `owner_reviewed` stamp is GONE — it was a terminal status no queue read and no code left, which made a consumed finding indistinguishable from an accepted-but-never-built one (65 rows died that way). Record the window's numbers as metrics rows (date · N consumed · patterns · accepted/rejected per proposal (= acceptance rate) · already-done/invalidated-at-recheck counts · applied-changes-verification results · **token medians per stage this window — output AND fresh-input** (fresh-input = context weight; rules-diet effects show THERE, output barely moves). Source: the living miner's `metrics` rows (`scope='session'`, `meta->>'stage'`), written every Saturday by `tooling/selfheal/miner.py`; `tokens: n/a` only when the window mined nothing · the applying commit sha).
9. **Report lifecycle — the report is DB ROWS, never a file.** Unattended, return a JSON array of single-key VERB objects — `{"equip": {"id", "action", "probe"}}` · `{"cluster": {"ids", "action", "probe", "artifact"}}` · `{"reject": {"id", "reason"}}` — and nothing else. Do NOT emit bare proposals: they would land back in the very pile you are draining (the loop that made the retro feed itself). A `probe` starts with `cmd: ` or `text: `; an `action` is a prescription, not a summary. The exact schema the launcher teaches lives in `tooling/selfheal/engine/launchers.py::_RETRO_PROMPT` — keep the two in step, but the machine may NEVER edit that half: `tooling/selfheal/**` is the one tree the estate seeder deliberately never registers as an artifact, so no lease can ever cover it. Mirroring a change of this section into `_RETRO_PROMPT` is the OWNER's to do by hand — say so in the report instead of trying. Interactively, build the report from one SELECT over `repairs`/`runs` (see `docs/system/tooling/selfheal.md`) and print it — write no report file. `git log` (applied diffs) + the rows' own status/outcome are the archive, same ephemerality rule as designs/plans/hand-offs.
9a. **One row, one artifact — the verb's scope law (repair 776).** A fixer's lease is exactly ONE declared artifact plus, where the door contract requires it, that artifact's own guard test or battery (a hook row also gets its shadow bundle `.claude/hooks/shadows/<hook>/` and the battery named in `tooling/selfheal/batteries/manifest.json`; every row also gets `tests/**` + `others/**`). So an `equip` or `cluster` action may prescribe edits ONLY inside that row's declared artifact — an action naming a SECOND artifact is born un-executable, and `selfheal-write-gate.sh` refuses it at the fixer's first write (repair 776: a row leased on `.claude/hooks/checkout-claim-guard.sh` ordered a direct edit to `.claude/hooks/lib-git-classify.sh`, and the gate blocked it, correctly). Work spanning two artifacts is therefore SPLIT into one row per artifact, each with its own decisive probe, and the DEPENDENT row's own `action` names its prerequisite row («after repair N lands X in <path>, do Y here») so the order survives without a shared lease. This is the artifact-scope half of the SIZE rule in `_RETRO_PROMPT`: that one caps a row by part count, this one by home.
10. **The retro grades ITSELF by outcomes, not by another checker.** Its quality metrics live in the `metrics` table and in `repairs.outcome`: acceptance rate (`closed(rejected)` vs `fixed`) + whether its applied changes held. If 2 consecutive runs land <1/3 accepted, or its applied changes keep failing verification, the retro command's OWN text (`.claude/commands/process-retro.md`) becomes the next improvement target — propose its rework to the owner (this file is improvable by the same five dimensions). The recursion terminates at the owner's decisions + outcome data — no checker-of-the-checker is built.
11. Two consecutive runs with zero proposals → recommend switching weekly → on-accumulation.

## Not this command

- Hard breakages discovered mid-week are bugs — fixed immediately on the owner's ask, never held for retro.
- Product code/features → the normal dev cycle + backlog.
- Applying proposals without the owner's explicit yes — never, in any mode.
