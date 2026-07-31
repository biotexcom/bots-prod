# Ledger — obzvon-add-dedup · POST-WORK (2026-07-31)

Session model Fable (matches `agent-models.md` Post-work row). Phase diff under review:
`35b660b8c..HEAD` (Execute's 27 commits + this session's three). This file REPLACES the
Execute ledger of the same phase (that copy lives in `git log`, `bd7dad18f`).

## Step ledger
- [x] Step 0: DONE — verify-gate: `uv run pytest tests/` → 8553 passed / 7 skipped / 1 xfailed
  (matched Execute's claim exactly); anti-reward-hacking sweep of the test diff: the deleted
  `test_unique_finalization_index.py` is LOCKED §15's replaced guard (successors
  `test_migration_006_locks_dropped.py` + `test_finalization_guard.py`), the
  `test_contact_form_service.py` shrink is the T15 split with the create tests living on
  stronger in `test_manual_add_service.py`; no weakened assertion found. look-back: I checked
  every deletion, not only the big two — the 5-cap tests became 10-cap tests refusing the 11th.
- [x] Step 1: DONE — /lint over the 84 changed py files: 7 ruff errors + 9 unformatted files +
  4 mypy errors, ALL in tests (Execute's gate covered `apps libs` only — a scope hole worth a
  future rule tweak); fixed, re-run clean. Committed in `20628ba47`. look-back: one of my E501
  fixes initially made the line longer — caught by the immediate re-check.
- [x] Step 2: DONE — all five conditional gates triggered and ran. /db-audit: 1 finding fixed
  (three guard sites read events via a SECOND pool connection inside a transaction → new
  `get_for_contact_on_conn`, three call sites switched; 2 mock tests went red proving they
  track the real call) + 1 advisory recorded (Redis `_is_on_a_call` read inside the save txn —
  deliberate per design §4.7, local single-key read). /mock-sync: no new Telegram API surface
  (the 2 `bot.delete_messages` "adds" are pre-existing calls re-indented; `deleteMessages`
  routed at `server.py:167`); pass, note: batch delete has only indirect test coverage
  (pre-existing). /e2e: coverage map verified, 97 tests green across scenarios/screen/guard/
  take-replace/return-flow/endpoint. /perf: ruff PERF clean, bounded data sets, no findings.
  Doc templates: both specs 100%-match verified (every cited symbol re-grepped, retired
  `find_owner_by_phone` grep-empty, 3 load-bearing claims checked against code); both
  qa-assistant skills' UZ strings byte-matched (composed criterion labels verified by
  components). look-back: I stated each gate's trigger before running — none skipped silently.
- [x] Step 3: DONE — dry gate red twice then EXIT 0: the phase's 1 NEW jscpd clone
  (request-schemas field block) extracted into `_AnketaFields`; W4 docstring ratchet red on my
  own new protocol method → docstring added. delta read: 2 new symbols
  (`get_for_contact_on_conn` in the repo + the protocol), 0 card candidates (a method on an
  already-carded repo). Probe cross-check recorded: `kpi record miss` (61 runs · 17 hits ·
  2 misses) + journaled as repair 236 (plan-blindspot). hatches: 0 (+0) — no owner-proposal
  line needed. do-or-drop sweep: all three `### dry` backlog rows younger than a month —
  nothing due. 20 STALE card stamps are all conveyor-territory modules untouched by this
  phase — left for their phases / Saturday. look-back: the gate later caught my OWN step-6
  reorder as a new clone — re-running the full gate after every fix batch made that visible.
- [x] Step 4: DONE — /test-quality: 2 property-test files added
  (`test_adopt_properties.py` — merge invariants + the ⭐ ladder for ANY phone set;
  `test_finalization_guard_properties.py` — refusal rule for ANY event shuffle + the `>=`
  boundary pinned as a decision). 1 REAL code fix: `_star_index` implemented former-primary
  BEFORE first-Uzbek, contradicting its own docstring, `merge_phones`' contract and the spec
  (unreachable via `create_contact`, wrong for any future caller) — reordered to the
  documented ladder. Both mutants killed live with the failing runs shown (ladder swap;
  `>=`→`>`), originals restored, suite green. look-back: I checked the property oracles for
  tautology — the boundary decision is pinned by an EXAMPLE, not by the mirrored expression.
- [x] Step 5: DONE — /audit: radon 3 C-ranks all inside the green ratchet baseline; vulture
  only false positives; `get_existing_phones` confirmed removed; bandit 4×B608 all sanctioned
  whitelist/literal patterns; `uv run pip-audit` → no known vulnerabilities; `gitleaks` over
  all 27 phase commits → no leaks. Pre-mortem risks recorded: newest-card screen vs TWO_CARDS
  save on a shared number (state measured 0 in prod, guard now prevents new ones); background
  session writes vs the holder's taps (self-heals by design). No blockers. look-back: I read
  the two orchestration modules I had not yet opened (take_replace, the handler) instead of
  trusting the reviewers to cover try/except shape alone.
- [x] Step 6: DONE — six reviewers dispatched on sonnet (four read-only in the shared tree;
  simplifier + test-analyzer in worktrees with per-agent PG_TEST_NS), all six returned; every
  finding verified in-repo before acting. code-reviewer 2/2 fixed: the finale row lock (the
  one finalizer with neither a lock nor a failing loser) and the timezone.md registry row
  (rules door: zero-context wording reader's 5 findings folded in, own commit `9f5fe36db`,
  repair 237). silent-failure-hunter: batch_cleanup caught the BUILTIN
  ConnectionError/TimeoutError while redis-py raises its own RedisError subclasses —
  MRO-verified, fixed, regression tests now use the real types; `_after_commit` wrapped so a
  Redis blip cannot turn a committed save into a false «save failed»; the return/archive
  post-commit tails now delete confirmation screens LAST via ONE shared
  `navigate_to_list_after_commit` (LOCKED §16 — identical by construction; heals a jscpd
  pair); the «send a failure message» half REJECTED — the operation succeeded, a failure
  banner after the truthful success toast would itself lie; design §18 chose topic-paging.
  type-designer: 5 applied (LiveCardByDigits.status → ContactStatus; allow_create derived
  from kind; HistoryEntry `__post_init__` invariants; ManualAddRefused drops dead
  manager_name + carries the id on the race path; PhoneConflictGateway split per DI rule 14),
  predicate unification REJECTED (rule of three — siding with the simplifier's identical
  refusal). comment-analyzer 3/3 fixed (false «migration 019» citation → potential/001; the
  FIFTH cap site enumerated in both twin comments; the three-not-four refusals docstring).
  simplifier harvested as a patch (2 edits: `_to_row` behind a `_PhoneFields` Protocol —
  which also resolves the PhoneRow triple-producer finding — and `_DIGITS` reuse in two SQL
  strings). test-analyzer: 6 mutant-killing tests added (adopt clears the previous call life;
  leftover-hot-without-marker is adopted, not TAKEN; a self-adopt strips synchronously; two
  numbers of one card racing two adopters end with one holder + one TAKEN + one event — FOR
  UPDATE pinned; a full list containing the taken girl still tops up; PUT form maps
  ManualAddRefused → 409 two_cards) + 2 lock pins (finale, callback); the trash-log assert
  SKIPPED with reason (3/10, log-only, no data outcome). Worktrees removed + branches deleted
  at harvest; zero `agent-*` copies before step 7. Committed in `e2d957177`. look-back: the
  callback-mock rename exposed 12 silently-mispointed tests — bare AsyncMocks without spec=
  are a repeat hazard; recorded in the hand-off self-review.
- [x] Step 7: DONE — final verify after ALL fixes on the true final tree:
  `uv run pytest tests/` → 8568 passed / 7 skipped / 1 xfailed; ruff + format + mypy clean on
  all 87 changed files; `node --test "webapp/tests/*.test.js"` → 329 pass / 0 fail;
  `tooling/dry/check.sh` → EXIT 0 (40 pairs, 0 new, 1 healed; symbols ratchet 0 new
  undocumented). look-back: the verify ran AFTER the flow-extraction test re-pointing — not
  on an intermediate tree.
- [x] Step 8: DONE — post-work fixes committed: `20628ba47` (steps 1–5) · `9f5fe36db`
  (timezone.md, own commit per the rules-door contract) · `e2d957177` (step 6). No secrets,
  no `.env`; files added by path. look-back: three commits, each scoped to its gate batch, so
  a revert can peel one layer.
- [x] Step 9: DONE (completed in two stages) — at Post-work the phase files were deliberately
  KEPT (T21/T22 pending, owner-gated). T21 shipped 2026-07-31: port commit `efd834e25` pushed
  `6478d6c4c..efd834e25`, CI/CD deployed, prod healthy, migrations 024+025+006 applied,
  webhook set, health 200. T22 shipped 2026-07-31 on the owner's «make t22»: Job A — 17 events
  re-pointed (9+4+4) onto live twins 24249/3679/24142, all 12 `duplicate` trash rows deleted,
  zero orphan phone rows; Job B — the three girls (2233, 3966, 24045) restored under their
  ORIGINAL ids as `hot`/unassigned/dialable with their numbers, their `contact_archived`
  events replaced by `contact_returned_to_queue` events carrying the archive's own reason
  text (`reason_code=manager_custom`), the older trash generations (2561, 4638) kept as
  history; every write rehearsed in BEGIN…ROLLBACK first, evidence pasted in chat. The phase
  is COMPLETE: design + plan + hand-off + backlog row DELETED in this commit.
  citation-sweep: 2026-07-30-obzvon-add-dedup-design.md · 2026-07-30-obzvon-add-dedup-plan.md ·
  handoff/obzvon-add-dedup.md → 0 hits outside their own homes (grep over docs/ .claude/ ai/
  apps/ libs/ tests/ webapp/), nothing repointed. look-back: the deviation announced at
  Post-work resolved exactly as written — the files died only once their last tasks ran.
