# Ledger — conveyor-2-fix · Post-work session for fix-1 (2026-07-24)

Stage: Post-work over the 21-commit Execute range `7f37d45b..88eb2a2c` (fix-1 «rails &
belts», 21/21 tasks). Post-work commits: `2edc3a21` (steps 1–5 fixes) · `f74f8271`
(step-6 review round) · this docs commit (step 9). Final: `pytest tests/` → 7734
passed, 2 skipped, 1 xfailed, 0 failed; ruff + format + mypy clean on all changed files.

## Step ledger
- [x] Step 0: DONE — full `pytest tests/` → 7714 passed, 0 failed; anti-reward-hack
  read of every deleted test line in `git diff 7f37d45b..88eb2a2c -- tests/` (2035+/26−):
  all 26 deletions are deliberate expectation flips matching design decisions (claims
  1→3 STRENGTHENS F2-13; caption first→last = F2-55; static placeholder→none = F2-47
  LOCKED; imports moved to brain_markers = T3), zero weakened assertions.
  look-back: what did I miss — the first `pytest` call failed (`command not found`);
  re-ran through `uv run` (testing.md's canonical runner) before trusting any verdict.
- [x] Step 1: DONE — ruff: 1 finding (C901 13>10 `_validate_send`, tests/mock_server/
  server.py) fixed by extracting `_validate_media_kinds` (shrink-only noqa ratchet
  forbids a new suppression); mypy strict: 14 errors across 5 phase test files fixed
  (cast(AsyncMock) idiom · FilePair annotation · string monkeypatch target · def over
  tuple-lambda · comparison-overlap ignores · TelegramMethod[Any]); re-run → All checks
  passed / 0 errors; targeted 417 tests green. Committed in `2edc3a21`.
  look-back: Execute's per-file mypy claim did not hold for these five files — its runs
  were probably cache-incremental; Post-work batch runs are the honest judge.
- [x] Step 2: DONE — db-audit NOT triggered (zero migrations/repos/SQL in the diff,
  grep evidence); /mock-sync triggered → PASS (aiogram 3.29.1 unchanged; new bot.*
  sites routed, `test_api_parity_drift.py` + `test_media_kind_validation.py` → 6
  passed); /e2e triggered → PASS (every changed flow family has an existing green e2e
  suite, untouched by the phase — back-compat evidence; T1 registration drift test
  exists); /perf triggered (advisory) → 2 PERF401 micro-findings on ≤10-element lists,
  recorded not fixed (cold paths; PERF not in the enabled ruleset); doc gate triggered
  → 16 added spec citations re-grepped (0 stale), docs tests 41 passed, one STRICT
  ENGLISH escapee («п.3» → "item 3" in flows.py docstring) fixed.
  look-back: did I call everything — yes; the near-miss was almost trusting my Step-0
  suite run as the doc-gate evidence — the citation re-grep found the п.3 escapee the
  suite can never see.
- [x] Step 3: DONE — `tooling/dry/check.sh` GREEN twice (before + after card work):
  jscpd 85 pairs / 0 new / 0 healed; all size ratchets OK; hatches 0 (+0) → no owner
  proposal line; delta read: 0 new symbols, 0 card candidates; probe cross-check
  recorded `hit` (runs 46 · hits 9 · misses 1); do-or-drop sweep: zero `### dry` rows
  existed. Six cards restamped after re-read (group_sender, media_albums, dm_files,
  transient_retry, brain_markers verified `2d55b100`; claim_guard also CONTENT-updated
  — it missed T15's ExcuseClaim/narration contract — and stamped from unstamped).
  look-back: what did I do twice — the card restamp created its own defect (Cyrillic
  «вызываю инструмент…» in cards-libs-llm.md) caught only at step 6 by a reviewer's
  full-suite run; the language-policy test should have been in my restamp loop.
- [x] Step 4: DONE — 6 new property tests, 2 files (`test_brain_markers_properties.py`:
  scrub identity/idempotence/no-marker-survives + order-independent parse F2-16/F2-46 +
  mid-line structural contract; `test_media_albums_properties.py`: album size 1..10,
  kind homogeneity, no loss/reorder) → 6 passed. Manual mutation analysis: killing
  tests verified for the retry-set membership flip, the 413/429 predicate exclusions,
  both excuse-branch directions (F2-22), narration claims (F2-13), placeholder flip
  (F2-47), caption-last flip (F2-55). One LIVE mutation (F2-27 resume guard → `False`)
  → killed by `test_retry_after_board_card_failure_reposts_only_the_board`, reverted,
  6 passed again. Committed in `2edc3a21`.
  look-back: my live mutation covered the DOCTOR resume guard; the step-6 pr-test
  analyzer proved the LAB twin gate had NO killing test at all — one live mutation per
  invariant family, not per phase, is the honest bar.
- [x] Step 5: DONE — bandit -ll: 0; pip-audit: no known vulnerabilities; gitleaks over
  `fbb4d0f2^..HEAD`: 24 commits, no leaks; radon D-ranks are pre-ratcheted debt (noqa
  allowlist green at 50/50; compose_delivery passes ruff's own McCabe); vulture hits
  all false positives (side-effect MCP registration imports · Protocol-stub params ·
  SDK hook signature); the 2 phase-added broad catches are the T14 per-item sweep shape
  paging via `_page_row` (F2-01 contract verified in source); pre-mortem: one
  deliberate logged trade-off (unterminated-marker scrub drops trailing text — PROBE1
  chose over-dropping vs leaking), no reachable defects.
  look-back: what could be simpler — blame-checking the 10 `except Exception` hits up
  front (only 2 were phase-new) saved re-litigating 8 pre-existing catches.
- [x] Step 6: DONE — all six reviewers dispatched on `7f37d45b..88eb2a2c` (Sonnet,
  mutators in worktrees, PG_TEST_NS set), findings processed one-at-a-time per
  receiving-code-review: code-reviewer 0 findings; type-design → ParsedReply kw_only
  FIXED, PendingSurface validator REJECTED with reasoning (model_copy skips
  validators; a parse-time raise turns a benign recoverable snapshot into a
  dispatch-blocking failure — the runtime guard at board_service.py:348 is the right
  defense), FilePair → `### dry` backlog row, ClaimGuard locals → resolved via
  simplifier harvest; silent-failure-hunter 3/3 FIXED (keyboard-strip catch narrowed
  to TelegramAPIError + error detail per error-handling.md §5 · `_posted_file_id`
  mismatch now pages `doctor_delivery_posted_file_id_mismatch` · claim-guard alert
  regains required_tools); comment-analyzer → false brain_markers re-export docstring
  FIXED to state reality, dead «parent §4.16-B4» citation dropped, citation-rot
  pattern journaled (`repair 148`), gitignored full-spec pointer = fyi;
  code-simplifier → 4 simplifications harvested from its worktree (claim_guard
  helpers merged with the required_tools fix via a `_Violation` 4-tuple · llm_message
  `_dispatch` closure · delivery `_post` closure · send_service re-fetch removal,
  staleness hand-verified) + its suite run exposed MY step-3 Cyrillic card regression
  → fixed; pr-test-analyzer → 7 CONFIRMED mutation gaps, all closed with 12 new tests
  (photo GCS-failure ×3 · lab eager-topic gate both directions · half-bilingual F2-59
  refusal lab+doctor ×2 each · guard_uzbek_latin pinned in both belts · double-failure
  `brain_dialog_fallback_send_failed` page · `_page_row` changed-reason re-page ·
  RETRY_ATTEMPTS==3 pin). Worktrees removed, `worktree-agent-*` branch deleted (tip
  = master, zero unmerged commits). Committed in `f74f8271`.
  look-back: what did I miss — I applied no fix while any read-only reviewer was still
  scanning (the phantom-alarm precedent), which cost ~10 idle minutes but zero rework;
  the right trade.
- [x] Step 7: DONE — fresh `uv run pytest tests/` → 7734 passed, 2 skipped, 1 xfailed,
  0 failed; ruff check + `ruff format --check` + mypy on all 15 changed files → clean
  (two late mypy errors in my own new tests fixed first: untyped GoogleAuthError call,
  Optional await_args).
  look-back: `ruff format --check` caught 3 heredoc-written test files ruff-check alone
  passed — format is part of the lint verdict, not an optional extra.
- [x] Step 8: DONE — post-work fixes committed: `2edc3a21` (steps 1–5) + `f74f8271`
  (step 6 round; 23 files, 404+/158−). Both messages carry their evidence lines.
  look-back: committing steps 1–5 BEFORE the reviewer dispatch (retro-P13) meant the
  reviewers saw repaired code and none of their budget burned on already-fixed lint.
- [x] Step 9: DONE — citation-sweep: `2026-07-24-conveyor-2-fix-1-plan.md` +
  `handoff/conveyor-2-fix.md` → 0 hits outside backlog.md (row deleted this commit) +
  ledger.md (rewritten this commit); repo-wide grep evidence, worktree copies removed
  before the sweep. Plan + hand-off deleted (`git rm`); backlog row 62 deleted; fix-2
  row re-pointed (full design path §4.2 — «same design» would have dangled), stale
  «needs owner: can_delete_messages» corrected to ALREADY GRANTED (live getChatMember
  verification recovered from session records); `### dry` section added with the
  FilePair consolidation row (rule-of-three met). Design file KEPT — fix-2..5 rows
  reference it (multi-phase design rule). Orphan sweep: 0 orphans in plans/ +
  handoff/. Worktree-branch sweep: 0 `worktree-*` branches remain. fix-2 hand-off
  SEEDED (`handoff/conveyor-2-fix-2.md`, NEXT: Plan, no stage ticked) from design §4.2
  + backlog row + fix-1's inherited gotchas. journaled observations this session: 1
  (`repair 148`, third-repeat — ephemeral design-section citations in code comments).
  look-back: did I call everything — the fix-2 seed's one unclosable claim (whether
  C26 carries the F2-49 route) is flagged IN the seed as a Plan-session verification,
  not asserted; nothing else in the seed is invented.
