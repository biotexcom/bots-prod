# Ledger — conveyor-2-fix · Execute session for fix-1 (2026-07-24)

Stage: Execute for fix-1 «rails & belts» → 21 of 21 plan tasks shipped. 21 commits,
`fbb4d0f2`..`88eb2a2c` (T13 landed last, after the owner reopened the breaker in-session). Suite green at every commit; final
`pytest tests/` → 7713 passed, 2 skipped, 1 xfailed, 0 failed.

## Step ledger
- [x] Step 1: DONE — `superpowers:executing-plans` invoked; the 3252-line plan read IN
  FULL (7 reads, no summarizing), 21 todos created, `git log` checked for already-done
  tasks (none — HEAD was the Plan commit `7f37d45b`, clean tree, on `master`). READ-FIRST
  items done: design §4.1/§4.6/§4.7 via the plan's briefing, the ledger delta sweep
  (`tail -60 others/acceptance/conveyor-2/conveyor-2-fix.md` → newest F2-68/F2-69, both
  already dispositioned, nothing to intake), testing.md §1 canonical command.
  look-back: what did I re-check — that no task was silently already implemented, and
  that the plan's task graph order (T1 rails first, T5 after T2/T3, T8 after T7, T11
  after T10, T19 after T15/T16) was actually followed; I did reorder the [P] tasks
  T17/T18 ahead of T16 (all independent, no file overlap) and said so. What I missed at
  first: nothing task-level, but I did not anticipate that three separate REPO GATES (dry
  card, file-size cap, DI/container ratchets) would fire on plan-blessed changes — Step 5.
- [x] Step 2: DONE — `superpowers:test-driven-development` invoked once and followed per
  task: RED written first, RUN, and confirmed to fail for the RIGHT reason before any
  implementation. Behaviour reds proven live (not reasoned): T3 (`is_confirm=False` on
  the F2-16 text; `[[REPLY:#5]]` and a mid-text `[[CONFIRM]]` both surviving to the
  human), T4 (group placeholder actually sent), T7 (caption on media[0] in BOTH builders),
  T11 (bind order `['post','post','bind']`), T14 (`['error','error']` over two sweeps),
  T15 (excuse → `{}`), T17 (`'unknown' != 'timeout'`), T18 (KeyError chat_id), T16 (both
  belts accepted the incomplete call). ImportError/AttributeError-class reds for the new
  names (T1, T5, T10, T12). Domain skills read per file touched (telegram-features,
  error-handling, structured-logging, mock-telegram-server, python-testing-strategies —
  the plan's §2 audit trail). look-back: did I call everything — yes for TDD; the one
  place I nearly skipped RED was T19 (the belt map is green-by-construction), and the
  plan explicitly says so, so I ran it and confirmed green-on-first-run rather than
  inventing a fake red.
- [x] Step 3: DONE — completion gate run per task: full `pytest tests/` UNPIPED for the
  verdict (never reading a pipe's exit code), plus `uv run ruff check` and `uv run mypy`
  on every touched file. `superpowers:systematic-debugging` applied at each surprise
  instead of guess-patching: the T5 confirm-path DI dead-end (root-caused to the 5-dep cap
  AND the container.get pin, not patched around), the T12 fixture that misrepresented a
  just-inserted row (root-caused to the factory default `board_message_id=100`), the T14
  re-arm that never fired (root-caused to the test stubbing `dispatch_one`, so the sweep's
  own success branch needed the pop), the T16 C901 cap (fixed by extraction, not a noqa —
  noqa counts are a shrink-only ratchet). NO test was edited to go green in place of a
  real fix; every test edit is an enumerated flip of an expectation this phase
  deliberately changed, named in its commit body. look-back: what did I miss — on T8 I
  predicted (with the plan) that the new mock validator would redden existing false-green
  tests; it reddened ZERO, and I recorded that as a plan amendment rather than glossing it.
- [x] Step 4: DONE — 21 checkpoint commits, one per green task (T17+T18 share one; T19+T21
  share one), each body carrying its evidence line. `fbb4d0f2` T1 · `d4a144ec` T2 ·
  `a14bec63` T3 · `22c1441d` T4 · `d5eb795b` T5 · `74fd04bf` T6 · `01224ed5` T7 ·
  `161d688c` T8 · `b59ddccd` T9 · `9b55120f` T10 · `1cd7773d` T11 · `8da32945` T12 ·
  `e5d2844a` T14 · `b31d6164` T15 · `108d2931` T17+T18 · `ae0a89a2` T16 · `9e9a174b`
  T19+T21 · `423fa1c6` T20 · `fd64a39e` §6 audit · `88eb2a2c` T13 (rules, own commit). look-back: did I re-run done work — no;
  the commit ledger was the resume point throughout and nothing was redone.
- [x] Step 5: DONE — divergences STOPPED on, amended in the PLAN first, then implemented,
  each called out in its commit body (dev-execute §5). Four amendments: (1) T1 — a NEW
  public `libs/` module owes a dry card + symbol-shard regen, which the plan named only
  for T7; adding the card breached the 250-line house cap, so the `libs.telegram.*` cards
  split into `cards-libs-telegram.md` by the dry SKILL's own §4 procedure (verbatim move,
  scripted zero-lines-lost proof). (2) T3 — the additions pushed `brain_dialog.py` past
  the 1000-line cap whose allowlist is shrink-only, so the marker family moved verbatim
  into the new `libs/flows/brain_markers.py` (the honest home for «the ONE marker
  grammar» T3 creates). (3) T5 — a THIRD `BrainTurnDeps` construction site exists (the ✅
  confirm path) that the plan did not name and that neither DI route can reach; recorded
  with its honest residual. (4) T8 — the predicted red state did not occur. look-back:
  what did I miss — I should have run a repo-gate dry-run before T1 rather than
  discovering the dry/size gates one red at a time; noted for the next phase.
- [x] Step 6: DONE — `tighten-types` then `try-except` over the whole diff, then the
  knowledge-sync finalize. tighten-types: 2 real findings fixed (`_progress_banner` now
  takes the real `StreamEvent`; `_page_row` gained a `_PageKey` TypeVar tying key to
  dict). try-except: 0 changes — every broad catch in the diff is the mandated
  degrade-loudly shape with a comment and an error-topic log, and `CancelledError`
  derives from `BaseException` so cancellation still propagates. NOT a mechanical-move
  phase, so `/prove-pure-move` does not apply (the T3 extraction was proven separately by
  a scripted zero-lines-lost check). **Doc skills invoked — `spec-template.md`
  (`.claude/skills/harden-skill/`) READ IN FULL and its 100%-match self-review gate run**,
  syncing: `docs/system/apps/doctor/core.md` · `docs/system/apps/doctor/verdict.md` ·
  `docs/system/apps/lab/intake.md` · `docs/system/apps/lab/general-board.md` ·
  `docs/system/libs/llm/engine/surfaces.md`, plus the three logging registries
  (`apps/doctor`, `apps/lab`, `apps/potential`). Gate evidence: all 32 cited file·symbol
  pairs re-grepped (zero stale), prose English-only except «…»-quoted owner verbatim.
  `user-template.md` / `brain-template.md` do NOT apply — this phase ships no new
  manager-facing surface and touches no `ai/**` brain (polygon-only standing rule; its
  carrier is the T21 case-bank entry). look-back: what did I miss — the plan pointed the
  engine changes at `surfaces.md`, which is really the Surface-registry spec; rather than
  invent a new spec file (which would owe a floor-list row) I appended a clearly-scoped
  «Engine facts every surface inherits» section there and said so.
- [x] Step 7: DONE — this ledger, then the hand-off `NEXT: Post-work` + the backlog row.
  T13 (the `.claude/rules/architecture.md` invariant line) was first DEFERRED — three
  sources contradicted each other (`selfheal.md`'s doors table calls rules OPEN, the
  circuit breaker read `doors=closed` «as if every door were shut», `process.md` calls
  `.claude/rules/*` READ-ONLY without explicit sign-off) and I stopped rather than
  self-resolve. The owner then REOPENED the breaker in-session («открой полностью»,
  `changed_by=owner:Ruslan`), so T13 landed in its own commit `88eb2a2c` with its three
  green guards cited on the promise line and journal row `repair 146`. look-back: the
  stop was right — the breaker, not the door, was the blocker, and the DB row recorded
  neither who closed it nor why, which is exactly what `repair 146` now asks to fix.

## NOT DONE (honest)
- **F2-21 residual** — the ✅ confirm path still raw-sends its one rare «saved but the
  screen is stale» fallback (unchanged from today, not a regression). Slot: fix-4.
- **Doctor fallback string RENDER** — fix-4 by design (plan clarify 5), no interim stub.
- **T13 RESOLVED after the ledger's first write** (`88eb2a2c`): the owner reopened the
  breaker in-session, the line landed in its own commit with three green guards, and the
  three-way governance contradiction is journaled as `repair 146` (rule-conflict).
- selfheal observations journaled this session: 1 (`repair 146`). The one estate
  defect found — dry SKILL §4 promising «≤300 lines» against the binding 250-line house
  cap — was repaired in-line through the OPEN skills door and recorded in `fbb4d0f2`).
