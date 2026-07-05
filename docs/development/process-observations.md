# Process observations — accumulator

Append-only log of dev-PROCESS friction and improvement ideas (rules, skills, commands, docs, cycle
mechanics — NOT product bugs). Written AT THE MOMENT a trigger fires — never from memory at session
end. Consumed by `/process-retro` (weekly or on accumulation). The pointer rule lives in `CLAUDE.md`
«Propose improvements»; entries are PROPOSAL fuel only — the noticing session never acts on them.

**How to write:** the moment a trigger fires, append ONE line under `## Log` and continue working:
`- YYYY-MM-DD · <phase/context> · <trigger> · <what happened> · <fix idea (optional)>`

**Triggers (write when ANY of these happens):**
- **rule-unclear** — re-read a rule/skill twice because its wording is ambiguous
- **rule-gap** — did something no rule covers (had to invent an approach)
- **rule-conflict** — two rules contradict each other, or a rule contradicts the code
- **gate-friction** — a hook/gate blocked legitimate work or needed a workaround
- **third-repeat** — writing the same boilerplate a 3rd time (extraction / component-catalog candidate)
- **plan-blindspot** — a test/check failed where the plan predicted nothing
- **owner-correction** — the owner corrected the session (ALWAYS an entry, no exceptions)
- **doc-miss** — searched the codebase >2 min for something a doc/spec should have stated
- **out-of-scope-idea** — saw a better approach outside the current scope (record INSTEAD of doing)

An honest zero is allowed — a substantial session with zero entries states that in its hand-off
(silence is not allowed). Singles survive retros with a `seen:N` counter until a pattern forms.

## Log
- 2026-07-04 · retro (parked) · rule-conflict · hand-offs `cost-tracking.md` + `infra-ch-migration-vpn.md` are Russian while `dev-hand-off` mandates English-only artifacts (both seeded 2026-07-03 in one session, likely around the rule landing) · translate on each phase's next touch · seen:1
- 2026-07-04 · retro-apply session · gate-friction · new `require-selfverify.sh` bypass guard pattern-matches «git add … git commit» INSIDE string literals of a Bash command (fired on an echo-payload test while a plan was dirty) — false-positive class; rare in real work but noisy for hook testing · if it recurs: match only command-initial positions or strip quoted segments · seen:1
- 2026-07-04 · owner-correction · owner reported Execute-end `/code-review` (dev-execute §6) fanned out ~30 agents and burned 3M+ tokens mid-1c-Execute — the "cheap early filter" premise was FALSE without a pinned effort level · FIXED same day (owner yes): §6 now mandates `/code-review low` (single-context, high-confidence-only) · retros: TRACK per phase (a) actionable findings from the `low` pass, (b) bugs Post-work review catches that it missed, (c) its token cost; after 3–4 phases propose keep or cut by the numbers · seen:1

## Retro history
(each `/process-retro` run appends: date · entries consumed · patterns found · proposals accepted/rejected)
- 2026-07-04 · UNATTENDED weekly run · consumed 0 accumulator entries (file created same day — first retro; window = week via hand-off ⚠️-blocks + git log since 2026-06-27 + claude-mem) · 6 patterns kept (each adversarially refuted first) → report `2026-07-04.md` · 1 parked (seen:1) · **DECIDED same day: 6/6 accepted (100%)** — P1 stale xdist_group purged (testing.md §19 + test.md + e2e.md + 1c plan); P2 PATH-PIN + BLAST-GREP added to dev-plan §6 + REQUIRED_GATES (8 gates now; 1c plan got honest retroactive PASS lines); P3a combined `add&&commit` / `commit -a` bypass BLOCKED in require-selfverify.sh (all paths simulated: block=2, pass=0); P3b archive plan RENAMED `-archive.md` + hook-exempt + 4 refs repointed (NOT deleted — still consulted by backlog/conduit hand-off; P5's own sweep caught my delete recommendation as wrong); P4 no action — already fixed by parallel owner-authorized `4b2065cb` (65536 cap + raw-warning log + Gemini re-run 4/0 on 1c plan); P5 citation-sweep step added to dev-post-work §8 AND hook-enforced in dev-ledger-gate.sh (commit deleting plan/hand-off docs without `citation-sweep` ledger evidence → exit 2; simulated); P6 narrow «applied-sync» standing exception added to CLAUDE.md. Report deleted per lifecycle. Verification for next retro: P2/P3a/P5 = hooks fire correctly on real Plan/Post-work commits; P1 = grep xdist_group stays empty; P6 = registry rules ship rows same-change with hand-off lines
- 2026-07-04 · 1c Execute · rule-conflict · dev-execute §6 mandates `tighten-types` + `try-except` skills but neither exists in the environment's skill list (had to substitute inline discipline + mypy) · either ship the two skills or reword §6 to name the real ones
- 2026-07-04 · 1c Execute · plan-blindspot · plan's `call_bot/018` DDL FKs `call_bot.files` which is created by the LATER `conduit` namespace — fresh-DB apply fails; found only at Task 7 RED (→ C-Exec-1) · dev-plan gate idea: any new migration whose DDL references a table from ANOTHER namespace must state the apply-order proof
- 2026-07-04 · 1c Execute · rule-conflict · plan told Execute to add `producer_dialog.py` to `test_card_no_fsm_read._SCOPE` while the same plan mandates FSM scratch in that file — the drift-lock bans every `state.get_data()` (→ C-Exec-2) · dev-plan self-verify could cross-check "file added to a ban-list" vs "file's own spec uses the banned pattern"
- 2026-07-04 · 1c Execute · gate-friction · plan's `git add -A && git commit` is unsafe when the owner works in a parallel session (a foreign staged rename rode into commit e742448c) · dev-plan/dev-execute should mandate pathspec-scoped staging+commits
- 2026-07-04 · 1c Execute · plan-blindspot · plan asserted (as "verified this session") ManagerAccessMiddleware `data_key="manager"` for the potential router — it is `data_key="trainee"`; found only when the E2E dispatched for real · fresh-executor facts marked "verified" should carry the file:line they were read from
- 2026-07-04 · 1c Execute · owner-correction · CORRECTION to the tighten-types/try-except entry above: the skills EXIST (`~/.claude/skills/tighten-types|try-except`) but both set `disable-model-invocation: true`, so dev-execute §6 orders the model to run skills the model is blocked from invoking · fix = flip the flag on both (or reword §6); NOT "create the skills"
- 2026-07-04 · 1c post-Execute · rule-gap · owner Q&A surfaced two seatbelt gaps the 34-agent review missed: write-tools callable BEFORE ✅ (confirm gate is brain-rules-only) + the ✅ outcome check verifies presence, not content · both recorded into the 1г scope (owner-directed); review-lens idea: for every brain-rule invariant ask "where is the SAME rule enforced in code?"
- 2026-07-04 · 1c Post-work · gate-gap · Execute's final claim "ruff clean" did not hold at Post-work entry: 27 ruff errors + 24 unformatted files across phase-touched files (the review-fix pass 79724058 landed without a lint run; per-task /lint was removed from dev-execute by owner, so NO lint point remains inside Execute) · idea: dev-execute's END-of-stage verify (not per-task) should require one `ruff check` + `ruff format --check` over the phase diff before the hand-off commit · DECLINED by owner 2026-07-04 — Post-work lints anyway, no double gate
- 2026-07-04 · 1c Post-work · test-blindspot · both donor-age tests and the tools' age gate ran on the REAL clock (`business_today()` unfrozen) — boundary rots as fixture DOBs age (testing.md #16 violated silently); added frozen-clock boundary tests at Post-work · idea: a drift-lock/grep that flags `business_today`-dependent prod code whose tests never patch it · APPLIED owner-authorized 2026-07-04: `tests/libs/core/test_clock_freeze_drift.py` (ratchet, 13 legacy allowlisted shrink-only)
- 2026-07-05 · 1d Plan · spec-stale · `docs/system/apps/lab/general-board.md` still documents the lab registry as `.env` `LAB__` config («Config + registry (.env)» section) although 1c moved lab identity to `call_bot.lab_partners` (mig 019) — 1c's knowledge-sync updated lab-partners.md but missed this section · fix folded into 1d Plan Task 25; idea: knowledge-sync should grep the OLD mechanism's name across docs/system, not only touch the specs it remembers
