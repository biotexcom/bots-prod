# Process observations — accumulator

Append-only log of dev-PROCESS friction and improvement ideas (rules, skills, commands, docs, cycle
mechanics — NOT product bugs). Written AT THE MOMENT a trigger fires — never from memory at session
end. Consumed by `/process-retro` (weekly or on accumulation). The pointer rule lives in `CLAUDE.md`
«Propose improvements»; entries are PROPOSAL fuel only — the noticing session never acts on them.

**How to write:** the moment a trigger fires, append ONE table row at the END of this file —
`## Log` is deliberately the LAST section, so a blind append always lands in the right place.
Keep cells TERSE (≤2 short sentences; details live in git/the commit). Row shape:
`| <status> | YYYY-MM-DD | <phase/context> | <trigger> | <what happened → fix idea> | <resolution or —> |`

**Status (first column — grep `'^| ⏳'` shows everything open):**
- ⏳ open — waits for the next retro
- 📌 parked — single occurrence, survives retros with a `seen:N` counter until a pattern forms
- ✅ applied — fixed with the owner's go (name who/when + commit in Resolution)
- 🚫 declined — owner decided not to act (record it so retros never re-propose)
- ➡️ folded — moved into a phase's scope/plan (name which)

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
(silence is not allowed).

## Retro history
(each `/process-retro` run appends: date · entries consumed · patterns found · proposals
accepted/rejected · applied-changes-verification results. Keep each entry ≤4 lines — details are
in the applied commits; reports are deleted per lifecycle.)
- 2026-07-04 · UNATTENDED weekly run #1 · consumed 0 accumulator entries (file created same day;
  window = hand-off ⚠️-blocks + git log since 2026-06-27 + claude-mem) · 6 patterns → owner
  accepted 6/6, applied same day (commit `09fee681`): P1 stale xdist_group purged · P2 PATH-PIN +
  BLAST-GREP plan gates (hook, 8 gates) · P3a add&&commit bypass blocked · P3b archive plan
  renamed `-archive.md` + hook-exempt · P4 already fixed by `4b2065cb` · P5 citation-sweep
  enforced in dev-ledger-gate · P6 «applied-sync» exception in CLAUDE.md · verify next run:
  P1 grep xdist_group empty; P2/P3a/P5 hooks fire on real commits; P6 registry rows ship same-change.
- 2026-07-11 · UNATTENDED weekly run #2 · consumed 35 rows (27 → 13 ranked proposals in
  `retro-reports/2026-07-11.md`, PENDING owner; 8 settled outcomes recorded: ✅ toast-align `171ecc63` ·
  clock-freeze drift-lock · pre-mortem/tighten-types flag removals · citation repoints; 🚫 end-of-Execute lint; ➡️ 1г + 1d folds) ·
  5 parked seen:1 · last-retro verify: P1/P2/P3a/P3b/P5/P6 ALL CONFIRMED live (P2 + P3a refined by new proposals 4 + 1) · 0 applied (unattended, no commits).
- 2026-07-12 · owner applied 2026-07-11 P1 RESHAPED (commit `d0845212`): worktree-per-session rule
  (dev-setup.md) supersedes the proposed pathspec-intersection + staging-discipline (declined as
  unnecessary under one-worktree) · hook now catches `git -C` commits AND resolves ROOT from the -C
  target (bypass RED→GREEN proven) · `.worktreeinclude` ships `.env.test` · P2–P13 still pending.
- 2026-07-12 · owner applied 2026-07-11 P2 + row-65 fold (commit `52670b00`): dev-design gains
  agent-facts-are-hypotheses + reproduce-the-disease spike rule + ledger re-verify slot; dev-plan
  gains consumer-shape probe checkbox (NEW surfaces only) + internal-fact file:line in GROUND-TRUTH.
  Sketch reshaped (external-fact citation line already existed — not duplicated) · P3–P13 pending.
- 2026-07-12 · owner applied 2026-07-11 P3 STRENGTHENED (commit `6e15fafd`): dev-execute §6
  INVOKE the three doc skills (never sync from memory) + §7 Step-6 ledger line names each
  invocation (hook-backed slot, beyond the sketch); dev-plan §5 gains the mandatory
  Knowledge-sync task template line · P4–P13 pending. Same day: worktree-baseref fix `46366a9a`.
- 2026-07-12 · owner applied 2026-07-11 P4 (commit `f08fd6cf`): BLAST-GREP gate extended with
  (a) hardcoded counts/inventories (fresh-DB count test named by file:line), (b) cross-namespace
  FK apply-order proof, (c) ban-/scope-list vs plan-spec self-check · P5–P13 pending.
- 2026-07-12 · owner applied 2026-07-11 P5 (commit `9519e6b9`): call-site adaptation notes —
  dev-design §8 pre-mortem design-grill mode (catalogue+framing in, AskUserQuestion+file out);
  dev-plan §5 writing-plans overrides (save path · no executor header · no end-of-plan
  question); external skills untouched; dry-3-Design ⏳ row closed by it · P6–P13 pending.
- 2026-07-12 · owner applied 2026-07-11 P6 PIPE HALF ONLY (commit `19034634`): dev-execute §3 —
  never read a proving command through a pipe (masks the exit code; proven live `false|tail`→0).
  🚫 ruff-format half DECLINED by owner (Post-work /lint self-heals it; adjacent to the already-
  declined end-of-Execute lint gate) — do not re-propose without a recurrence pattern · P7–P13 pending.
- 2026-07-12 · owner applied 2026-07-11 P7 (commit `1e767cb4`): error-handling.md §5 — Telegram
  degradation catches transient-complete (`TelegramNetworkError`+`TelegramServerError`; RetryAfter
  only sans GroupSender). Beyond sketch: carve-out for propagate-by-design class (`_edit_message`,
  handlers.md §18). aiogram semantics verified: 3.29.1 source + docs.aiogram.dev · P8–P13 pending.
- 2026-07-12 · owner applied 2026-07-11 P8 RESHAPED (commit `22b09eb3`): testing.md §1 — the
  enumerated fast subset RETIRED (sketch said widen it): `pytest tests/` is the ONE command.
  Measured live: full−subset = 0.8s (25.7 vs 24.9s); old trio silently skipped 504 lab/qa/
  ad_telegram tests; «~15s» re-measured ~30s wall. ⏳ brain-sweep row closed by it · P9–P13 pending.
- 2026-07-12 · owner applied 2026-07-11 P9 (`f5f9a57e` + rider `51b2957a`): dev-hand-off — seeds
  English INCL. the backlog row (verbatim «…» quotes stay original); sync purges REVERSED decision
  text; self-check 6 extended. Evidence fixed: `12a586a7` touched backlog+design, not a hand-off.
  Rider: both Russian hand-offs translated (cost-tracking 30→0 Cyr lines, infra 40→2) · P10–P13 pending.
- 2026-07-12 · owner applied 2026-07-11 P10 (`0143b4d7` + rider `dad15689`): dev-plan — verify-
  don't-recall stated ONCE (§2 LAW; §3/§6 point to it; §6 keeps the P2 internal-fact half; honest
  −4 lines — sketch's «~15» predated P2). Beyond sketch: §7 → `pytest tests/` (contradicted P8);
  testing.md §19 «~15s»→«~30s». Owner DROPPED the ≤200 pin (official 500 = SKILL.md) · P11–P13 pending.
- 2026-07-12 · owner applied 2026-07-11 P11 RESHAPED (`f1c53bfd`): handlers.md §27–40 → PATH-SCOPED
  rules (handlers-obzvon.md / handlers-potential.md) — beats the sketch's specs-move: auto-load on
  matching files, canary-proven CLI 2.1.207; measurement precondition met (530-transcript mine,
  §29/§37/§39=0). Root 13.3→6.6KB byte-identical; 21 refs repointed (2 stale fixed); 6257✓ · P12–P13 pending.
- 2026-07-12 · owner applied P11 rider (`ba732c98`): unitalk-api.md moved from the UNDOCUMENTED
  `apps/call_bot/.claude/rules/` (auto-loaded into 0 of 530 sessions — effectively switched off)
  to `.claude/rules/` with paths `apps/call_bot/**`+`tests/apps/call_bot/**`; byte-identical;
  timezone.md citation repointed per its keep-in-sync clause; spec links repointed · P12–P13 pending.
- 2026-07-13 · owner applied 2026-07-11 P12 (`fbc77cac`): process-retro step 8 gains median
  output-tokens per stage (miner `--stats` mode; `n/a (headless)` when sandboxed) + step 8b skill
  scoreboard (`docs/development/skill-scoreboard.md`, retro-only writes, NON-loaded — grep-proven).
  Seeded live: 534 transcripts → Design 426k / Plan 318k / Execute 486k / Post-work 507k · P13 pending.
- 2026-07-13 · owner applied 2026-07-11 P13 (`7a822810`): dev-post-work §6 — writing reviewers
  (code-simplifier ADDED to the mutator class beyond the sketch; pr-test-analyzer/mutation probes)
  get worktree isolation + `PG_TEST_NS` test-DB namespace (conftest hole the sketch missed: shared
  `bots_test_gwN` names, DSN-probe GREEN, suite 6260✓); step-1..5 fixes committed pre-dispatch;
  reviewers on `model:"sonnet"` (web-verified benchmarks, revert criterion baked in). **ALL 13
  proposals of retro 2026-07-11 now decided → report DELETED per lifecycle (git log = archive).**
- 2026-07-13 · owner applied P12 refinement (`d95e9f10`): Saturday script pre-mines transcripts
  OUTSIDE the sandbox → `others/retro/<date>.stats.txt` (headless «n/a» gap closed); `--stats`
  gains the fresh-input axis (diets cut INPUT, not output — Execute median 4.26M in vs 486k out)
  + window totals; scoreboard baseline extended · P13 pending.

## Log

| St | Date | Context | Trigger | Observation → idea | Resolution |
|---|---|---|---|---|---|
| 📌 | 2026-07-04 | retro-apply | gate-friction | `require-selfverify.sh` bypass guard matches «git add … git commit» INSIDE string literals (fired on an echo payload) → match command-initial positions / strip quoted segments | seen:1 (rider on retro 2026-07-11 proposal 1) |
| 📌 | 2026-07-05 | 1g Post-work | gate-scope | Post-work `/lint` "mypy on changed files" red on 10 changed TEST files (82 strict errors), but `tests/` is NOT a maintained mypy surface — 8 UNTOUCHED test files already fail at base; the real gate is prod (`apps/`+`libs/`). Ambiguous scope forced a judgement call → make `/lint`/dev-post-work explicit that mypy gates prod only, OR add a `[[tool.mypy.overrides]]` for `tests.*`, OR a scoped test-mypy gate. | seen:1 |
| 📌 | 2026-07-05 | 1g Post-work | test-blindspot | `/mock-sync` parity rests on per-method tests with NO single grep-based drift-lock (testing.md «Mock parity» prefers one); a new served `bot.*` could silently go unrouted → add a drift-lock greping prod `bot.<method>` calls + registered update-types against the mock router. | seen:1 |
| 📌 | 2026-07-08 | fix-3 Plan | rule-gap | The fix-3 Design session ended WITHOUT its session-end mechanics: design doc left uncommitted (untracked), no hand-off created, backlog row still `NEXT: Design` — the Plan session had to reconstruct the stage from the doc's own self-review stamp and repair the artifacts (catch-up commit + hand-off). Nothing enforces the dev-design session-end block → candidate: a hook/gate that refuses `/clear`-time state where `docs/development/plans/*-design.md` is untracked, or a dev-design ledger line for the end-block | seen:1 |
| 📌 | 2026-07-09 | tooling-dry-2 Plan | rule-conflict | Multi-phase design texts rot between phases: §4.8.5's check.sh sub-step enumeration predates dry-1 Post-work `f441a2af` (jscpd self-test + SIZE ratchet added) — a "verbatim text" written at Design aged before its apply phase. Handled via plan C2 (applied-sync). → candidate: seed hand-offs flag descriptive enumerations inside deferred verbatim texts as "sync at apply time" | seen:1 |
| ✅ | 2026-07-11 | dry-3 Design | rule-conflict | dev-design §8 mandates invoking `pre-mortem`, whose OWN workflow is code-oriented (read production code · AskUserQuestion for output path · write `PRE-MORTEM.md`) — at Design the subject is a DESIGN DOC, so every Design session must genre-adapt on the fly (this one: findings → design §5, no file, no owner question — the owner had scheduled exactly two contact points). Same class as the 2026-07-07 `superpowers:writing-plans` observation → dev-design §8 could state which pre-mortem parts are authoritative (fragility catalogue, post-mortem framing) and which are overridden at Design (output file, AskUserQuestion, code-reading scope) | applied: owner go 2026-07-12, folded into retro-P5 apply — dev-design §8 grill-mode note exactly as this row proposed, commit `9519e6b9` |
| 📌 | 2026-07-10 | dry-3 research (не стадия цикла) | gate-scope | `require-selfverify.sh` гейтит ЛЮБОЙ файл в `docs/development/plans/` как Plan — заблокировал коммит research-отчёта и research-брифа (жанры без TDD-чеклиста §6). Обойдено честно: в оба вписан жанрово-осмысленный `## Self-verify` (проверка путей/источников/полноты). → кандидат: хук различает жанр по имени (`*-plan.md` vs `*-research*.md`/`*-brief*.md`/`*-design.md`) ИЛИ dev-правила закрепляют «research-доки несут свой Self-verify» как норму (тогда всё ок как есть) | seen:1 |
| ✅ | 2026-07-11 | dry-3 Execute | plan-gap | Plan's griffe External-API ledger probed the LIVE repo only, so two fixture-shape traps surfaced at Execute (`griffe.load` `try_relative_path=True` resolves the objspec against CWD before `search_paths`; `relative_filepath` is CWD-relative → absolute for tmp trees), plus the Task 8 live-smoke expectation named engine symbols that are out of index scope (tooling/ not scanned) → candidate: dev-plan External-API ledger asks for one probe in the CONSUMER'S shape (fixture tree / tmp_path), not only the live repo | applied: owner go 2026-07-12, folded into retro-P2 apply — dev-plan §3 gains the consumer-shape probe checkbox (scoped to surfaces NEW to the repo), commit `52670b00` |
| ⏳ | 2026-07-11 | dry-3 Post-work | gate-scope | dev-post-work §3 orders «record the probe cross-check via `kpi record hit\|miss`» unconditionally, but a phase whose diff adds NO `apps/`+`libs/` code (this one — the dry mechanism lives in `tooling/`, out of index scope by design) produces ZERO new jscpd radar pairs → nothing to cross-check, and recording either value would fabricate a data point in a KPI that measures probe accuracy. Left unrecorded + stated in the ledger. → candidate: §3 gains an explicit «no new radar pairs → record nothing, say so in the ledger» branch | — |
| ⏳ | 2026-07-11 | dry-3 Post-work | test-blindspot | Post-work §0 (and Execute's final verify) treat ONE green `pytest tests/` as proof, but this session's step 0 went RED on a ~1-in-8 order-dependent flake that a single run passes 87% of the time — Execute's «6186 passed» was true and still hid it. Root cause was real (process-global MCP tool registry poisoned by `clear_registry()` under xdist worksteal; fixed this session). → candidate: §0 asks for a repeated run (e.g. 3×, or `-p no:randomly` off + N repeats) before «green», OR a flake-detector job — one green run is weak evidence in a 16-worker parallel suite | — |
| ✅ | 2026-07-12 | conveyor-2 Design (№21) | rule-conflict | `dev-ai-brain` §Lifecycle mandates «write the brain FULLY in the design — never improvised later in Execute», but the owner-approved conveyor-2 practice (§4.13 + §4.22 scope note) fixes the LOGIC in the design and writes the file TEXTS at Execute (an eval belt guards the wording). Every future brain phase must re-resolve this contradiction → candidate: dev-ai-brain rewords to «the brain's LOGIC is authored in Design; verbatim file text may land at Execute when the design pins the decisions per file» | applied: owner's explicit chat go 2026-07-12 (same day) — §Lifecycle rewritten to the two-path contract: small brain ≲50 lines → text fully in design; larger/sweep → text at Execute ONLY with per-file design pins + eval belt («до» snapshot for rewrites); logic improvisation at Execute stays forbidden; commit = the one carrying this row edit |
| ⏳ | 2026-07-12 | dry-3-fix Post-work | rule-unclear | Same zero-new-radar-pairs situation as the 2026-07-11 kpi row, resolved OPPOSITE ways by two sessions: dry-3 left kpi unrecorded («fabricated data point»), this session recorded `hit` (rule-as-written + hand-off obligation; 0 new pairs = probe missed nothing). Two honest readings of dev-post-work §3 → the «no new radar pairs» branch needs an explicit rule either way | — |
| ⏳ | 2026-07-12 | dry-3-fix Post-work | rule-conflict | `/audit` step 8 hardcodes `gitleaks --log-opts="main..HEAD"`, but in this repo `main` = prod, ~700 commits behind `master` — as written it would scan the wrong range. Ran the phase range (`2b8427c9..HEAD`) instead. → candidate: the skill says «the phase/branch range» instead of a literal `main..HEAD` | applied: owner chat go 2026-07-13 (rider on the ф1 post-work rows) — audit.md §8 scans `<oldest-phase-sha>^..HEAD` with the WHY; `main..HEAD` survives only inside the NEVER-warning |
| ⏳ | 2026-07-12 | retro-P1 apply (owner session) | rule-conflict | dev-setup.md's NEW «parallel sessions = one worktree each (`claude --worktree`)» rule vs dev-execute preamble «all work on `master` (no feature branches / worktrees)»: `--worktree` puts the session on a `worktree-<name>` branch cut from `origin/HEAD`, so a parallel EXECUTE session would commit off-master and the merge-back collides with the «no feature branches» house rule → candidate: scope the worktree rule to ad-hoc/research sessions, OR define `worktree.baseRef=head` + a merge-back discipline for cycle stages | applied: owner go 2026-07-12 same session — BOTH: `settings.json` pins `worktree.baseRef=head` (RED: worktree agent saw prod-old `6478d6c4` 06-19; GREEN: sees same-day master tip), dev-setup.md scopes worktrees to auxiliary sessions + merge-back line; commit = the one carrying this row edit |
| ✅ | 2026-07-12 | conveyor-2-brain-sweep Plan | rule-stale | testing.md §1 canonical fast subset (`pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/ tests/tooling/`) omits `tests/apps/lab/` (and `tests/apps/qa/`, `tests/mock_server/tests/`) — the lab project landed after the subset was written, so a lab-touching phase running the canonical command gets false-green; this plan routes around it via full `pytest tests/` at its guard task → candidate: add the missing dirs to the §1 subset (still ~15s with per-worker DBs) | applied via retro-P8 RESHAPED `22b09eb3` (owner go 2026-07-12): subset RETIRED, not widened — `pytest tests/` is the one canonical command (full-vs-subset delta measured 0.8s; enumerations ban-listed as the rot class) |
| ⏳ | 2026-07-12 | conveyor-2-brain-sweep Execute | test-blindspot | Brain cross-references are drift-locked ASYMMETRICALLY: `test_normalizer_brain_assembles_from_ai_tree` asserts `"1-formatting" not in assembled` («content, not filenames» — the model sees the concatenated CONTENT, no filenames), yet the brains reference each other by filename everywhere («per the shared `messaging.md`», «`conductor.md` step 5», «`dialog-output.md` §Voice») and the design's own §4.23-B decisions are phrased as «one pointer to refusal-tone». A T9 pointer «`1-formatting.md` §7» went red on that single pinned name; rewritten as a section-title reference («the shared «Manager card ▸ — one unified format» rule»), which is what the model can actually resolve. → candidate: either the guard covers EVERY brain filename (and the house style becomes «cite section titles, never filenames»), or it is dropped as arbitrary — as it stands it pins one name out of seven | seen:1 · scope measured 2026-07-13 (owner-ordered verification): FULL house-style fix = ~40 citation sites / 12 files (assembled-prompt RED: LAB 11 · ANALYSES 27 · TREATMENT 27); MINIMAL broken-only fix = 11 sites / 5 normalizer rule files (`treatment.md`+`reason-quality.md` nonexistent · `purchase-control.md` loaded nowhere · `refusal-tone.md` absent on TREATMENT); LAB clean under minimal (RED 0) | applied VARIANT A: owner chat go 2026-07-13 («делай вариант А») — 39 citation sites in 12 files rewritten to «Title» form; TWO corpus-level locks land in test_brain_corpus_integrity.py: no `*.md` name in any loadable brain file (supersedes the one-name pin, removed) + every cited «Title» must resolve to a real heading (this second lock caught the rewrite's own first bug live: «Fact-sheet accordion» vs the real «The fact-sheet accordion»); both locks RED/GREEN mutation-proven; §4.23-H item 3 subsumed; prompt weight +0.39..0.45%; suite 6263. ⚠️ BELT DEBT: behaviour NOT re-verified — the eval belt runs ONCE over the whole brain pack (this + §4.23-H) when the owner launches it → **BELT DEBT CLOSED 2026-07-13, ф1а Execute** (run tag `pack`, `others/acceptance/conveyor-2/sweep/runs/pack/` + `runs/SUMMARY-pack-compare.md`): 12 probes vs the ф1-after baseline — 10 PASS, probe 7 red by design (ф6), probe 1 exposed as FLAKY (see the 2026-07-13 ф1а row below), and the «Title»-citation rewrite changed NO behaviour on any green probe; the assembled prompts came out LIGHTER (lab-operator −4.6%, normalizer −10.0%) |
| ✅ | 2026-07-12 | conveyor-2-brain-sweep Execute | rule-gap | METHOD.md has no rule about NON-DETERMINISTIC probe oracles. Probe 2 («unreadable ≠ not-a-form») used a borderline-blurry form: on one run Gemini failed to read it (→ `unreadable` ✓), on the next it read the patient name straight off it (→ the brain correctly answered `rejected_foreign`) — the SAME image bytes producing a false «regression» that looks exactly like a brain defect. A probe whose verdict is decided by the vision reader's luck cannot gate a phase. Fixed by rebuilding the input past legibility and re-taking BOTH sides. → candidate: METHOD.md §КАТЕГОРИИ gains «an oracle must be deterministic — an input that sometimes reads and sometimes does not tests the reader, not the brain; pin the input, or the probe is not evidence» | applied: owner chat go 2026-07-13 (same session as the ф1 Post-work rows) — §КАТЕГОРИИ «Метод оценки» gains the deterministic-oracle law with the probe-2 story; METHOD.md is gitignored (others/), so the edit ships file-only, no commit |
| ⏳ | 2026-07-13 | conveyor-2-brain-sweep Post-work | rule-gap | `dev-ai-brain`'s self-review gate has no item «every code literal the brain QUOTES must match what the code actually emits». ф1's T11 «tone-only» pass mechanically lowercased three contracts — `OUTPUT-LANGUAGE:` (`libs/flows/brain_dialog.py:304`), `TRANSLATE TO` (`text_input_cli.py:103`), `"YYYY-MM-DD"` in the `[[FACTS:]]` example — plus produced a mangled `manager'S`. The 12-probe eval belt passed 11/12 BOTH sides and saw none of it; a reviewer reading the diff against the emitting code found all four (fixed `3663b1e4`). A belt grades OUTCOMES, so it cannot see a weakened token-match rule → candidate: dev-ai-brain gains a gate line «grep every backticked literal in the brain against the code that emits it — a rewrite pass must not touch them», and the calm-imperative rule states that block labels + emitted tokens are NOT emphasis | applied: owner chat go 2026-07-13 (same session) — gate gains «interface tokens intact & pinned» + the baseline exception line; REWORKED same day on owner review (phase-jargon anchor = writing-skills «narrative example» anti-pattern; exact-grep wording failed its own executability probe → «stable prefix» procedure, 6/6 on re-probe) + drift-lock `test_brain_pins_code_injected_directives` (RED/GREEN-proven) — the mechanical half now lives in the test, prose keeps the judgment |
| ⏳ | 2026-07-13 | conveyor-2-brain-sweep Post-work | rule-conflict | `dev-post-work` §6 tells the reviewer fan-out to work «the `main..HEAD` diff», but in this repo `main` = PROD and is ~950 commits behind `master` (`6478d6c4`, 2026-06-19) — as written the six agents would review a month of unrelated work. Dispatched them on the phase's own commit list instead. Same defect as the 2026-07-12 `/audit` gitleaks row → candidate: dev-post-work §6 (and §0's test-diff read) say «the PHASE's commit range», with the `main..HEAD` literal removed everywhere it appears in the cycle skills | applied: owner chat go 2026-07-13 (same session) — dev-post-work preamble defines «the phase's diff = its own commit range» with the structural WHY (main = PROD, moves only on deploy; master carries parallel sessions' commits — the dated «~950» measurement was dropped on rework: it rots to ~0 after a big-bang deploy while the rule must survive it); §0/§6 point at the preamble; `/audit` §8 applied as a rider same day |
| ⏳ | 2026-07-13 | conveyor-2-brain-pack (ф1а) Execute | method-gap | **An outcome-graded probe cannot gate a phase on ONE sample.** METHOD.md's oracle law («a probe whose verdict depends on the reader's luck cannot gate») covers a flaky ORACLE — it says nothing about a flaky MODEL. ф1а's belt run turned probe 1 (Cyrillic leak) red; it looked exactly like a regression from the three brain edits. Re-taking BOTH sides with a freshened content hash showed the ф1-after BASELINE fails it at the same rate: ф1а 1 leak/3 · baseline 1 leak/3 · after a targeted rule fix 2/6 — a stable ≈1-in-3 on all three. ф1's single «после» sample simply got lucky, and the phase's LOCKED pass bar («every probe that passed there passes now») was therefore unmeetable by construction. The leak survives prose that names the exact failing case verbatim → candidate: (a) METHOD.md gains «an LLM-outcome probe gates on N samples with a stated pass rate, never on 1 — a 1-sample green is a hypothesis, not a baseline», and the belt records the rate next to each probe; (b) `dev-ai-brain`'s first principle («the brain never guarantees — guarantees come from the constraint layer») gets a gate line: a rule whose promise is ABSOLUTE («zero Cyrillic characters leave you, always») needs a deterministic guard in code, or the promise is documentation, not behaviour | — |
| ⏳ | 2026-07-13 | conveyor-2-brain-sweep Post-work (wording micro-test) | rule-conflict | The normalizer brain contradicts itself on the numbered-list threshold: `CLAUDE.md` §Style says «Numbered lists only for 3+ independent items» while `1-formatting.md` §2 says «2+ independent actions/decisions/requirements/consultations → a numbered list». Found independently by 2 of 6 fresh review subagents during the gate-wording A/B (zero-context readers catch what resident sessions normalize away). Pre-existing, not a ф1 regression → candidate: one threshold, one home (`1-formatting.md` §2 — the fuller rule), `CLAUDE.md` §Style drops its number; brain-text edit → rides the §4.23-H brain-cleanup belt run | — |
