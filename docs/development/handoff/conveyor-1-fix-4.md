# Hand-off — conveyor-1-fix-4

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-4".
**Design:** `docs/development/plans/2026-07-09-conveyor-1-fix-4-design.md` (the WHY/WHAT spec).
**Plan:** `docs/development/plans/2026-07-09-conveyor-1-fix-4-plan.md` (READ FIRST at Execute — the
zero-context task list; it embeds every design decision).

## Checklist
- [x] Design · commit `581d4631` · §4.5 amendment (owner-approved) `9cf06ffa`
- [x] Plan · commit `1b52329a`
- [x] Execute · commits `21952a01`(T1) … `59db057b`(knowledge-sync); last feature `0992cf03`(T17) — 18 tasks, one commit per green task (see `git log 2c116fe3..HEAD`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Round-4 of the Конвейер-1 fixes: the 10 open findings of the fix-2a and
fix-2b+fix-3 live acceptances. Two HIGH (broken Claude vision fallback ·
false "failed" banner after a delivered lab question), three MED (red
«В обзвон» without a popup · HISTORY "rescheduled to ?" · HISTORY dates in
UTC), five LOW (dob-less passport belt · 3 brain-text rules · 2 popup texts).
Prod is pre-big-bang — NO deploy from this phase.

## LOCKED decisions
- Owner decisions per item (seed + amendment, 2026-07-09) — never re-litigate:
  #5 = permissions+preamble NOW, direct image NEXT, broken-Gemini live verify
  MANDATORY, and **turn cap STAYS 3 — owner: «не подымаем» (the seed's raise
  step was probe-refuted as a false fix)**;
  #6 block «В обзвон» on AGE_STOP + drift-lock worth more than the fix;
  #9 strict "unreadable passport is not accepted"; #10 exact popup wordings.
- Design forks (design §2): #1 = DB arm (LAB_MESSAGE `direction=="manager"`) +
  NEW code-set `ToolSignals.deliver_committed` for the event-less general
  deliver; #7 = renderer-side chain-chase over the FULL event list; #9 = raise
  in `PassportApplyService.apply` (single choke point) → tool refusal.
- #5а/#5б mechanisms: `add_dirs` passthrough (settings-derived) + shared
  `libs/vision/prompt.py` preamble; `send(media=…)` streaming-input blocks
  with the size-guard degradation (image 3.5 MB / pdf 30 MB) to the agentic
  disk-path prompt.
- Plan-stage pins (Clarify log — treat as decided): `MediaAttachment` lives in
  `claude_process_manager.py` (no new libs module); Bot API work dir joins
  `add_dirs` ONLY when `settings.lab.bot_api_base_url` is non-empty;
  `on_transfer_screen` closure KEEPS its name (registration-order test) and
  delegates to the extracted `handle_transfer_screen`; media prompt generator
  is built FRESH per `query()` attempt (single-use).
- Claude eye stays OFF `llm_usage` accounting (owner 2026-07-03) — unchanged.

## SCOPE of next step
Post-work — run the strict sequential quality gate (`dev-post-work`): `/lint`
(already clean, expect CONFIRM) → `/test-quality` → `/audit`, then the
`pr-review-toolkit:review-pr` fan-out over the phase diff (`git log
2c116fe3..HEAD`). Fix every finding. Then delete this hand-off + the plan +
the backlog row (orphan sweep) and seed the next phase per the route. NO deploy
(prod pre-big-bang). The one residual acceptance item (live broken-Gemini +
brain re-runs) is owner-interactive — see NOT DONE; it is NOT a Post-work task.

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger + the NOT DONE block
   (the live-acceptance residual is the ONE open item).
2. The phase diff — `git log 2c116fe3..HEAD` (22 commits: 18 tasks + 3 plan
   amendments + 1 lint + 1 knowledge-sync). Post-work's reviewer fan-out runs
   over THIS range.
3. The plan's Self-verify + Spec-coverage sections — every design §4/§5 item
   maps to a shipped task.

## GOTCHAS (Execute-confirmed — carry into Post-work)
- **3 plan-vs-reality divergences were caught + amended in-place** (each its own
  `docs(...)` commit): (a) Task 10 E2E — `test_pool` has the JSONB codec
  (`_init_connection`) so `row["payload"]` is ALREADY a dict; `json.loads` on it
  crashes → use `row["payload"][...]`. (b) Task 14 — a THIRD `dob=None` test,
  `test_insert_runs_on_the_transaction_connection`, also had to get a real dob
  (the plan/GOTCHA named only 2). (c) Task 17 — `test_dif_program_guard.py::
  test_donor_program_pops` ALSO pinned the old «не колют» donor string.
- **#1 deliver outcome:** the DB arm (Task 8) already covers the girl-bound case;
  the `deliver_committed` signal (Tasks 7/9/10) is only needed for the EVENT-LESS
  general deliver. RED for the general E2E was proven by `git stash`-ing the
  handler and watching the banner fire — restored intact after.
- **#6 AGE_STOP:** `RETURN_TO_QUEUE` is NOT in `_TRACK_ACTIONS`, so it got its OWN
  AGE_STOP check FIRST in `handlers/card.py`; `handle_transfer_screen` was
  extracted module-level (closure keeps the name `on_transfer_screen`). No test
  pins the closure name by registration order (the plan/GOTCHA said
  `test_card_handler.py:248` — that file does not exist; `test_transfer.py` tests
  `show_transfer_screen` directly). Paint == guard via `AGE_STOP_BLOCKED_ACTIONS`.
- **#9 dob-less passport:** the refusal is at the SERVICE choke point
  (`PassportApplyService.apply` fail-fast) so it covers the reuse/re-read path
  too; the tool relays `ProducerMsg.PASSPORT_DOB_UNREADABLE` (a NORMAL refusal).
  The old `COALESCE($2, date_of_birth)` in the UPDATE is now dead-but-harmless
  (dob is guaranteed non-None) — left as-is (defensive; no plan step to remove).
- **Brains (#2/#3/#4):** landed verbatim; drift-lock anchors intact
  (`tests/apps/lab/` 368✓, potential drift 92✓). No unit test can pin model
  behaviour — verification is the live re-run (below).
- Parallel-session hazard held: `git add` + `git commit` in SEPARATE Bash calls
  (the require-selfverify hook blocks a combined stage+commit when docs are dirty).

## ⚠️ Owner — proposals
- applied-sync (Execute Task 13): `timezone.md` gained the advisor-HISTORY row in
  the SAME commit (`26748256`) — per the registry's own keep-in-sync clause.
- applied-sync (Plan session, prior): backlog row «поднять лимит СРАЗУ» → the
  owner-approved amendment wording (permissions+preamble, cap stays 3).
- 3 plan amendments this session (Task 10/14/17 test-conflict corrections) — the
  plan is EPHEMERAL and deleted at Post-work; noted here for the record only.
- process-observations this session: 0 appended (the 3 divergences were plan
  imprecisions, not rule/skill defects — no retro fuel).

## NOT DONE / residual
- **LIVE broken-Gemini acceptance (Task 18 Step 4) — NOT DONE.** It is the owner's
  interactive Telegram-client procedure (drive a raster form + passport + PDF +
  УЗИ video through intake with the Gemini eye broken) and needs the local Bot API
  container for the >20 MB УЗИ video — that container is DOWN here (`docker ps`:
  no bot-api) and an autonomous session cannot act as the Telegram user. Not
  attempted (breaking the running dev bot's Gemini eye for an unrunnable run would
  only disrupt the shared LAB env). Mechanism is spike-proven + suite-covered.
- **Brain-behaviour live re-runs (#2 R2 · #3 O3 · #4 `lab_sends.snapshot→trail`
  scan) — NOT DONE**, same reason (no unit test by design; needs the live bot).
  Both belong to the NEXT live-acceptance session, NOT to Post-work.
- The `COALESCE(date_of_birth)` dead branch (see GOTCHAS) — left in place by
  design; a future cleanup could drop it.
- Probe/spike scripts remain in `others/` (gitignored) — by design.

## NEXT
Post-work — invoke `dev-post-work` → run the sequential quality gate over
`git log 2c116fe3..HEAD`, fix findings, then delete plan + hand-off + backlog row
and seed the next phase.

## OUT of scope
WAITING_* stranded-button catch-all (pre-big-bang backlog block) · general-topic
DB event home (Конвейер-2) · TRANSFER modal-vs-toast · Claude-eye llm_usage
accounting · any deploy (prod pre-big-bang).
