# Ledger — lab-acceptance-queue POST-WORK (2026-08-07, the phase's LAST session)

Range owned: `a80677832..71eaa965d` (E3 + five post-merge fixes); review fan-out ran the
whole-plan range `1b7d9d92e..HEAD`. Post-work's own commits: `db2fde1c7` (steps 1–5),
`660494010` (step 6 fix wave), `4b6f0bcc2` (step 7 shards+cards), this docs commit (step 9).
Session model Fable (matches `agent-models.md`'s Post-work row; ultracode flag not observed —
said to the owner in the session's first line). Subagents used ONLY at step 6 (the sanctioned
review fan-out) plus the direct context7 MCP tool calls at step 2 (tools, not agents).

## Step ledger
- [x] Step 0: DONE — two consecutive full runs green: 9722 passed / 7 skipped / 1 xfailed
  ×2 (43.22s, 36.49s); no flakes recorded anywhere this phase. Anti-reward-hacking read of
  the range's test diff (67 files, +3990/−2047): every deleted/changed assertion maps to a
  documented retirement (T33 reschedule, T41 confirm, T42 relay, T43 sweep) with
  replacement coverage; the one changed shape (`reply_markup is None` → empty keyboard)
  still asserts "no pressable buttons". look-back: I checked the three deleted test FILES
  and the guard-file one-liner first, then the modified files the hand-off flagged — what
  I could have missed is a weakened assertion in an untouched file, which a range diff
  cannot show by definition; accepted.
- [x] Step 1: DONE — ruff clean on all 41 changed prod files + changed tests; ONE file
  unformatted (`libs/rooms/mirror.py`, post-merge) → `ruff format` (2 joined lines, no
  logic); mypy `Success: no issues found in 681 source files`. look-back: I ran format
  `--check` beside `check` — the plain lint alone would have missed the unformatted file.
- [x] Step 2: DONE — ALL FIVE gates triggered, none skipped. /db-audit: no blocking
  (adopt/transfer parameterized, short tx, indexes covered; ONE advisory — the
  two-transaction adopt seam, design-accepted). /mock-sync: green — parity+allowed_updates
  drift-locks 6 passed; the owed aiogram-3.30 sweep discharged by context7-verifying the
  three NEW shapes (`MessageReactionUpdated`, `ChatJoinRequest`, `setMessageReaction`) +
  the structural argument (UpdateBuilder constructs real pydantic types; aiogram validates
  mock responses; suite green). /e2e: coverage inventory produced findings E2E-1/E2E-2,
  both later confirmed by independent reviewers and fixed at step 6. /perf: no findings
  (PERF rules clean, slots everywhere, network-dominated paths). Doc templates: DOC-1
  (stale `cancel_send` spec block contradicting the spec's own §reschedule), DOC-2
  (`BotText.files`/`mirror_bot_post` missing from rooms.md), DOC-3 (closed-round refusal
  undocumented) — all three FIXED inline; brain re-verified (FACTS `text_ru` contract
  present). look-back: I nearly scoped /db-audit to "no migrations in range = pass" —
  reading the repo diff found the `jsonb_set` and seam questions that became the audit's
  substance.
- [x] Step 3: DONE — gate GREEN end-to-end (exit 0; 40 pairs, 0 new; all ratchets OK;
  symbols --check OK). Two REAL new lab clones killed by extraction
  (`apps/lab/features/wiring.py::scope_router_to_lab_rooms` for the ×3 setup block;
  `_offer_confirm_row` for the arrival pair); two source-pin tests updated WITH their
  guarantees strengthened (the helper's own gate now pinned too). The third "new" pair
  was OLD debt whose hash rotated when E1 shifted the clone body — re-keyed in place via
  `gate._write_baseline` (journaled as gate-friction, repair 723). delta read: 1 new
  symbol, 0 card candidates (lab-internal wiring, not a reusable mechanism). Probe
  cross-check: 2 genuinely-new radar pairs vs a probe report that named neither →
  `kpi record miss` (76 runs / 20 hits / 3 misses) + plan-blindspot journaled
  (repair 722). hatches: 0 (+0) — no owner proposal line. do-or-drop: the single `### dry`
  backlog row is 4 days old — kept. look-back: my first jscpd run STAGED a false heal of
  the rotated pair (the auto-shrink ate the baseline entry before I understood the
  mechanism) — `git checkout` recovered it; the lesson (understand a gate's writer before
  letting it write) is inside repair 723's evidence.
- [x] Step 4: DONE — mutation analysis of `_is_silent_pass` found two coverage gaps; both
  killing tests written (marker-only bodyless reply owing words; SILENT-line-beside-words
  contradiction) and PROVEN: each mutant hand-applied → red (3 failures each) → reverted →
  32/32 green. No production defect (the gaps were coverage-only). The `_LAB` test block's
  stale `[[CONFIRM]]`-era comments rewritten to `relay_by_reply`. Property suites for the
  phase's pure logic already exist (brain_markers ×4 files, snapshot-merge, progress-bar).
  look-back: my initial coverage claim for the or→and mutant was WRONG (the existing
  SILENT-only test kills it, because the SILENT line itself sits unstripped in `body`);
  running the mutants corrected me — evidence beat reasoning, which is why the step
  demands execution.
- [x] Step 5: DONE — no blocking findings. Complexity avg A(3.07), worst C-ranks routed to
  the simplifier (all reduced at step 6). Vulture: 2 hits = SDK-required hook params.
  Bandit: B608 ×6 = the sanctioned `_TOPIC_WHERE` constant-fragment pattern. pip-audit: no
  known vulnerabilities. gitleaks over the WHOLE row (`9ae607a35^..HEAD`, 75 commits): no
  leaks. look-back: the range I first scanned (45 commits) missed E1 — widening to the
  design commit closed it; the audit rule's "oldest phase commit FIRST" is exactly why.
- [x] Step 6: DONE — six sonnet reviewers dispatched (mutators worktree-isolated with
  PG_TEST_NS; read-only in the shared tree), all six reports harvested, every accepted
  finding verified in-code before landing, worktrees removed (ZERO agent-* remain). TWO
  production bugs confirmed and fixed RED→GREEN: the `twin_of` edit-row anchor (every
  edited message lost its twin for later edits/reactions/quotes — regression test fails
  on the old SQL) and the mirror handler's missing boundary (one mirror exception ate the
  update for board intake + brain entry — BLOCKER, aiogram dispatch traced to source by
  the hunter). Fix wave beside them: `_post_one` → `int | None` (no phantom feed rows;
  `set_queue_reply` can no longer persist a fake id), per-room repaint boundary +
  transient-injection test, RU-degrade log, `SelfReportCheck` neither-set refusal + test,
  daemon `_reap` (a died task now pages), `registry_from_partners` loud-absent mis-join
  floor + test, `primary_room` docstring truth, `parse_mode` Literal, dead-code chain
  `lab_channel_closed`+`close_thread` deleted with an extinction pin, 14 comment repairs,
  3 handler-wiring pins (all RED-probed as uncovered by the test-analyzer), room
  assertions now carry language, `_reads_then_cancelled` → chain+repeat, a TWO-ROOM E2E
  through the production dispatcher (new fixture + 2 journeys, green first run), 6
  simplifier extractions harvested from its worktree (C16→B8 · C17→B6 · C15→B7 · C12→B8 ·
  C13→B9 · C15→C12), and the `test_general_opens` drift-lock repaired — MY OWN step-3
  breakage, caught only by the simplifier's independent full-suite run. Deferred
  type-consistency cluster journaled (repair 724). Push-backs: no finding was refuted
  after verification; two were downgraded with reasons (the "deploy-day backfill trap" is
  real mechanism but prod has no pre-migration lab sends — surfaced to the owner instead
  of coded around; the `chat_id=0` fallback is unreachable for board cards). look-back:
  I ran only the LAB subset after my step-3 extraction and a drift-lock under
  tests/libs/middleware broke unseen — the full-suite-only-at-verify rhythm has exactly
  this blind spot; the independent full run was the net that caught it.
- [x] Step 7: DONE — fresh evidence after ALL fixes: full suite **9732 passed / 0 failed**
  (44.34s), mypy **Success, 682 files**, ruff clean, dry gate **GREEN** (0 new pairs,
  symbols --check OK on the regenerated shards, header-only shard diffs reverted per the
  volatile-header rule). Seven phase-touched stale cards re-read and restamped to
  `660494010` (mirror/feed/card_sync/claim_guard prose extended with the step-6 facts;
  fate_seams/board_service/observer_proposals verified accurate as written); the
  remaining 25 stale cards belong to components this phase never touched. `mypy tests/`
  ceiling decision: measured 25 vs ceiling 27 — **stays 27** (tree churn, no fixing
  commit to pair a re-baseline with; testing.md §28's sanctioned path needs one).
  look-back: the shard regen ran AFTER the last code edit and the card restamps AFTER the
  fix commit existed — the orderings repair 562 and the sha-stamp mechanism demand.
- [x] Step 8: DONE — fixes committed as `db2fde1c7` + `660494010` + `4b6f0bcc2`
  (steps 1–5 / step 6 / step 7), each message naming its files. look-back: committing the
  fix wave BEFORE step 7's regen was deliberate — the card stamps cite a sha, so the
  commit had to exist first; the 7→8 order is satisfied in substance (done was claimed
  only on step 7's evidence, run against the final tree).
- [x] Step 9: DONE — citation-sweep: 2026-08-06-lab-acceptance-queue-design.md ·
  2026-08-06-lab-acceptance-queue-plan.md · 2026-08-05-lab-acceptance-queue.md ·
  handoff/lab-acceptance-queue.md → 0 external citations each (grep across docs/
  .claude/ ai/ apps/ libs/ tooling/, the deleted set + the backlog row excluded), so
  0 hits repointed; all four DELETED plus the backlog section «lab — acceptance queue».
  The DESIGN went too — this was its last phase. Knowledge-sync one-liners for the
  step-6 behaviour changes landed in rooms.md + general-board.md BEFORE this deletion
  commit. Orphan sweep: every remaining plans/+handoff/ file is backlog-referenced
  (mechanical basename grep — 0 orphans). Worktree-branch sweep: only main + master
  remain (both reviewer branches deleted at harvest; the phase's
  worktree-lab-two-rooms-design was already merged and removed before this session).
  No continuation phase seeded: the residuals (live gate, live-fire probes, prod
  userbot, column drops) are owner-gated or later-phase items, not a seedable cycle
  phase. look-back: I checked whether the 2026-08-05 queue-decisions file counts as part
  of the deletable set before touching it — reachable only through the deleted row,
  cited only by the deleted files; `git log` keeps everything.

## NOT DONE / residual (the phase's open tail, for whoever picks it up)
- The owner's LIVE GATE (message 608 · the client announcement · one look at messages
  2328/2329) — his, untouched by this session.
- Nothing was exercised against real Telegram this session either; the two-room E2E is
  dispatcher-level, not live-fire. T20 probe 5 still blocked (needs a second human
  account), probe 6 unblocked but unrun; the PROD userbot half stays blocked on the owner.
- `lab_sends` backwards-read columns: readers unmoved; the drop is a later phase. DEPLOY
  CHECKLIST NOTE (code-reviewer finding, mechanism verified): a send existing BEFORE mig
  lab/012 has NO `room_send_surfaces` rows and the watchman's `pending_surface_sends`
  filter (`board_message_id IS NULL`) never backfills it — its next file outcome posts
  nowhere and now correctly RETRIES (the step-6 `int | None` fix removed the old
  marked-done-forever half), but the surface rows still need a one-off backfill data job
  wherever live sends predate the migration. Prod has no lab sends today; DEV does.
- `render.OPERATOR_ROOM_LANGUAGE` still pinned at its 6 operator-pipeline sites.
- 25 dry cards stale, all outside this phase's components. 6 tree-wide files unformatted
  + ~30 ruff findings, all outside the phase's diff.
- Deferred review findings live in the selfheal DB: the type-consistency cluster
  (repair 724), the jscpd rotation false-fire (repair 723), the probe-KPI plan-blindspot
  (repair 722).
