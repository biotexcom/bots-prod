# Skill scoreboard — retro-only writes (NON-loaded by design)

Maintained EXCLUSIVELY by `/process-retro` step 8b. No always-loaded file (rules, CLAUDE.md,
skills) may reference this file — run-notes never live in always-loaded context (owner directive,
accumulator rows 63+65, applied as retro-P12).

Columns: runs this window = Skill-tool invocations mined from transcripts
(`others/retro_speed_mine.py --stats`; `n/a` on headless runs — the sandbox blocks transcript
reads) · last change = `git log -1` on the skill/command file · did-it-help = the NEXT retro's
step-2 verification of changes applied in this window.

## Window 2026-06-27 → 2026-07-13 (seed row set, mined interactively at P12 apply)

Stage medians per session, output / fresh-input (fresh-input = `input_tokens` +
`cache_creation` — the context-weight axis where rules-diet effects show):
Design 426,405 / 2,830,640 (n=25) · Plan 318,191 / 2,537,047 (n=24) ·
Execute 485,597 / 4,260,098 (n=24) · Post-work 470,268 / 2,834,147 (n=24) ·
other 9,004 / 89,362 (n=428). Window totals: output 67.98M · fresh-input 523.18M.

| Skill / command | Runs | Last change | Did it help (next retro fills) |
|---|---|---|---|
| dev-hand-off | 66 | `f5f9a57e` 2026-07-12 (P9 English seeds + reversed-decision purge) | — |
| dev-design | 25 | `9519e6b9` 2026-07-12 (P5 pre-mortem design-grill note) | — |
| dev-execute | 24 | `19034634` 2026-07-12 (P6 pipe half) | — |
| dev-plan | 24 | `0143b4d7` 2026-07-12 (P10 dedup + §7 test scope) | — |
| superpowers:executing-plans | 24 | external | — |
| superpowers:writing-plans | 23 | external | — |
| dev-post-work | 23 | `222bb14b` 2026-07-11 | — |
| lint | 20 | `3e86e0b8` 2026-07-04 | — |
| test-quality | 15 | `d84a9881` 2026-03-06 | — |
| audit | 13 | `d9bf204e` 2026-06-29 | — |
| superpowers:brainstorming | 13 | external | — |
| dev-system-spec | 11 | `222bb14b` 2026-07-11 | — |
| code-review | 9 | built-in | — |
| superpowers:test-driven-development | 9 | external | — |
| dev-ai-brain | 8 | `649f0384` 2026-07-12 | — |
| tighten-types | 8 | external | — |
| harden-skill | 8 | `a2b73d27` 2026-07-03 | — |
| pre-mortem | 7 | external | — |
| e2e | 6 | `09fee681` 2026-07-04 | — |
| db-audit | 6 | `ae5fe628` 2026-06-30 | — |
| superpowers:systematic-debugging | 5 | external | — |
| claude-api | 5 | external | — |
| skill-creator | 4 | external | — |
| mock-sync | 4 | `6c83474c` 2026-06-30 | — |
| pr-review-toolkit:review-pr | 4 | external | — |
| try-except | 3 | external | — |
| prove-pure-move | 3 | (project skill) | — |
| dry | 3 | `48ce8055` 2026-07-12 | — |
| superpowers:receiving-code-review | 3 | external | — |
| dev-manager-skill | 2 | `62d9578e` 2026-06-30 | — |
| deep-research | 2 | external | — |
| process-retro | 2 | `5e799b2c` 2026-07-05 (P12 adds step 8b same day as this seed) | — |
| commit | 1 | `7410d8ed` 2026-02-26 | — |
| (singles: artifact-design, superpowers:writing-skills, python-layered-architecture, telegram-features) | 1 each | external | — |

## Window 2026-07-13 → 2026-07-18 (retro run #3; runs from `others/retro/2026-07-18.stats.txt`)

Stage medians per session, output / fresh-input:
Design 306,301 / 2,546,200 (n=13) · Plan 322,622 / 1,506,805 (n=13) ·
Execute 1,071,080 / 6,640,343 (n=12) · Post-work 509,020 / 2,557,319 (n=14) ·
other 11,264 / 116,159 (n=239). Window totals: output 37.99M · fresh-input 264.98M.
(Execute output +121% vs the seed — workload, not diet regression: one long conveyor-2 f8a
16-task march, 289 commits. Design output −28%, consistent with P10/P11 leaner rules.)

Did-it-help = verification of changes applied in the PRIOR window (P1–P13, 07-12/13); full table in
`retro-reports/2026-07-18.md`. Summary: 10/13 holding · **P1 recurred** (aux index sweep) ·
**P13 side-effect** (leftover-worktree phantom-RED). This window applied 0 changes (unattended).

| Skill / command | Runs | Last change | Did it help (prior-window change verified) |
|---|---|---|---|
| dev-hand-off | 38 | `f5f9a57e` 2026-07-12 (P9) | ✅ English seeds held — no Russian hand-off row |
| dev-post-work | 14 | `f2c43291` 2026-07-13 (P13 + §6 main..HEAD) | ⚠️ isolation works; leftover-worktree phantom-RED surfaced → report proposal 1 |
| dev-plan | 13 | `050c8b6e` 2026-07-14 | ⚠️ holding; finer doc-miss/self-consistency gaps → proposals 4/5 |
| dry | 13 | `48ce8055` 2026-07-12 | ⚠️ held; card-freshness report-only gap → proposal 6 |
| dev-ai-brain | 13 | `f2c43291` 2026-07-13 | ⚠️ held; Russian-in-brain recurred → proposal 9 |
| dev-system-spec | 13 | `222bb14b` 2026-07-11 | ⚠️ held; keying-claim-at-source gap → proposal 2 |
| dev-design | 13 | `79c13f1a` 2026-07-14 | ✅ pre-mortem grill ran 10×, no genre-adapt friction |
| superpowers:writing-plans | 12 | external | — |
| dev-execute | 12 | `19034634` 2026-07-12 (P6) | ✅ no masked-exit row; new per-task-gate gaps → proposals 3/6 |
| superpowers:executing-plans | 12 | external | — |
| lint | 11 | `3e86e0b8` 2026-07-04 | — |
| test-quality | 11 | `d84a9881` 2026-03-06 | — (proposal 9 targets it) |
| audit | 11 | `d9bf204e` 2026-06-29 (§8 main..HEAD rider 07-13) | ✅ phase-range scan held |
| pre-mortem | 10 | external | — |
| tighten-types | 8 | external | — |
| try-except | 8 | external | ✅ caught ф2 unwrapped-invariant (proposal 5 evidence) |
| superpowers:test-driven-development | 8 | external | — |
| e2e | 7 | `09fee681` 2026-07-04 | — |
| db-audit | 6 | `ae5fe628` 2026-06-30 | — |
| mock-sync | 6 | `6c83474c` 2026-06-30 | ✅ parity drift-lock now shipped (ф5) |
| claude-api | 5 | external | — |
| dev-manager-skill | 5 | `62d9578e` 2026-06-30 | ⚠️ rule-7 drift audit only runs when a phase touches the skill → parked |
| superpowers:brainstorming | 4 | external | — |
| superpowers:writing-skills | 3 | external | — |
| harden-skill | 2 | `a2b73d27` 2026-07-03 | — |
| skill-creator | 2 | external | — |
| perf | 2 | external | — |
| process-retro | (this run) | `d95e9f10` 2026-07-13 (P12 refinement) | ✅ stats.txt consumed + scoreboard written |
| (singles: review-pr, receiving-code-review, deep-research, python-layered-architecture, python-design-patterns) | 1 each | external/built-in | — |
