# Hand-off — conveyor-2-group-engine (ф5а)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф5а conveyor-2-group-engine".
**Design:** `docs/development/plans/2026-07-14-conveyor-2-group-engine-design.md` (the phase spec;
parent `2026-07-09-conveyor-2-doctor-design.md` §4.18 + map §4.23-A ф5а).
**Plan:** `docs/development/plans/2026-07-14-conveyor-2-group-engine-plan.md` (READ FIRST — the
complete 16-task TDD contract; its Clarify log 1–30 resolves every ambiguity, its Global
constraints carry the literals).

## Checklist
- [x] Design · commit `316f4dac`
- [x] Plan · commit `fa9e4fa0`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Any partner topic must survive many writers. Retrofit onto the doctor AND lab dialogs: debounce
batching (§4.18-A2), per-topic FIFO + dialog-state re-key (§4.18-A3), rebuild-before-send +
stale-confirm retirement (§4.18-A4), message-id-verified decision recording (§4.18-B1/B2), the
double-dispatch concurrency lock, plus the owner riders (main.py lifespan refactor · dead ф4
citation inlining) and the ф5 carried findings (marker-split leak · thread indexes · two-group
routing · E2E timeout markers). 13 numbered changes — design §3 → 16 plan tasks.

## LOCKED decisions (never re-litigate; D-numbers = design §2, owner may veto by number)
- **ф5's G1 was ACCEPTED, not fixed** — re-keying is ф5а's scope, not a bug report.
- **ф5 shipped only §4.18-A1+A5.** §4.18-B3/B4 + §4.18-C stay in ф9. Do not pull them forward.
- **No interim stubs anywhere in conveyor-2** for gaps a later mapped phase closes (owner
  2026-07-14; the doctor-photo silence closes at ф7 by design).
- **D1** — global `FSMStrategy.CHAT_TOPIC` (DM keys byte-identical, verified at aiogram 3.29.1
  source; groups become topic-shared — the point).
- **D2** — Redis LIST queue (parent Grill 4 hard constraint) + process-local conductor
  (timers/locks die with the process ON PURPOSE). **Peek-then-commit**: lines trimmed only after
  the turn posted; crash → re-run, never a lost line.
- **D3 (OWNER-APPROVED 2026-07-14)** — dispatch lock = per-`(contact_id, send_id)` `asyncio.Lock`
  (single process is architecture-LOCKED). The owner approved the deviation from the seeded
  pg-advisory/claim-row pair the same day («тот что ты выбрал») — the veto point is CLOSED; plan
  Task 11 ships as written. The at-least-once residue (crash between Telegram sends and the
  SENT_TO_DOCTOR insert → sweep re-sends) REMAINS by design.
- **D4** — one migration wave: `doctor_cases.group_db_id` (+backfill) + `topic_thread_id` indexes
  on `doctor_cases` AND `lab_sends` (fresh-DB count pin moves 39 → 41).
- **D5 (OWNER-DECIDED 2026-07-14)** — the ✅ press itself is rights-gated in code («кнопку может
  нажать только врач»): `on_doctor_confirm` runs `resolve_verdict_actor` on the PRESSER, no right
  → no-access toast, stop. PLUS `record_response` requires `authorized_by_message_id` and verifies
  the CITED author's right (code map `ToolContext.speakers`, never the model's word). Double lock —
  finger AND words; the presser is recorded as `created_by`. Plan: press gate = Task 9, citation =
  Task 8.
- **D6** — doctor gets `RedisSessionStore(surface="doctor")`; `run_once` gains `tid`
  (session key = `dialog_key` for every group dialog; DM callers untouched via the default).
- **Plan-level (clarify log, binding for Execute):** `TopicBatchRunner` returns `TurnOutcome`
  (`POSTED|SILENT|REBUILD|DROPPED` — resolves the design §4.2 signature/prose contradiction);
  error-banner turns COMMIT the batch; group turns never enter `normalizing`; keyboard retirement
  moves to ENQUEUE time; FSM data gains `initiator_id` (capture identity + every
  `leave_claude_surface(operator_id=…)` on group paths); the doctor 12 h sweep clears doctor
  memory (grill №6), the LAB 24 h sweep deliberately does NOT; the confirm handler stays ≤5 DI
  deps via `DoctorDialogService.verdict_actor_for`.

## SCOPE of next step
**Execute** (`dev-execute`) → implement the plan task-by-task (16 tasks, TDD, one commit per task,
pathspec commits). Task order/deps + [P] marks are in the plan's task graph; every task carries
its failing test, run command, expected FAIL/PASS, and commit command. Task 13 invokes
`dev-ai-brain` (brain rules + probes); Task 16 invokes `dev-system-spec` (enumerated file list).

## READ-FIRST
1. The PLAN — in full, including the Clarify log (the design's ambiguities are resolved THERE) and
   Global constraints (constants, commit discipline).
2. The phase design §4 (implementation contract) — the plan cites it, does not restate everything.
3. `libs/flows/brain_dialog.py` + the two dialog handlers — the code being re-plumbed.

## GOTCHAS (inherited + new this session)
- **`libs/flows/brain_dialog.py` is SHARED by three surfaces** — the DM producer must stay
  byte-for-byte (`feed_input`/`_turn_task` unchanged; `_turn_task_body` gains only an optional
  kwarg + a return value DM callers ignore); every engine change needs lab + producer tests green.
- **Task 6→7 bridge:** Task 6 ships a temporary per-line runner (so its commit is green);
  Task 7 replaces it with the real batched runner — do not "optimize" by merging the commits.
- **Task 7 passes NO `speakers=` into ToolContext** — the field is born in Task 8 (ordering
  matters; the plan's code blocks are already consistent).
- **A new provider dep is a graph-wide event** — verified: all 6 hand-assembled test containers
  with doctor providers already provide fakeredis `Redis`; `test_libs_providers.py` pins
  `len == 10` + the exact type list → Task 2 MUST update it (11 + `TopicTurnsProvider`).
- **`tests/test_scheduled_jobs.py` pins only cron TRIGGERS** — the sweep-body test home is the NEW
  `tests/apps/doctor/scenarios/test_doctor_sweep_job.py` (Task 4), mirroring
  `test_lab_sweep_job.py`'s harness.
- **MCP tools resolve from the APP parent container** — `ToolContext.speakers` is handler/runner-
  supplied (never request-scope resolution inside the tool).
- **`ContentFilterMiddleware` skips non-private chats** (`content_filter.py:88-89`) — the widened
  `StateFilter(None, BrainDialogSG)` on BOTH group text handlers is what kills the silent drop;
  content rules stay as-is (they guard the DM producer).
- **`events_isolation` serializes handlers per TOPIC after D1** (Redis lock timeout 60 s) —
  handlers stay enqueue-fast; the confirm model-turn runs OFF-handler via `submit_exclusive`;
  never await a brain turn inside any group handler.
- **Test harness keys:** group tests seed FSM through `topic_storage_key(chat, thread)` (Task 1
  helper — `user_id == chat_id`); a `(chat, user)` key reads a context the dispatcher no longer
  writes.
- **Stage/commit hook:** `git add` and `git commit` MUST be separate Bash calls AND the pathspec
  rides in the COMMIT command too (the dry gate auto-stages its artifacts). Never `git add -A`.
- **Parallel-session dirty files at HEAD:** `tooling/dry/probe/kpi.json` +
  `docs/development/plans/2026-07-10-dry-4-research-brief.md` are NOT ours — never name them.
- **Reviewer worktrees must be removed BEFORE the final verify** — a leftover
  `.claude/worktrees/agent-*` makes repo-wide rglob drift-locks see a second checkout → phantom RED
  (Task 14's timeout drift-lock uses `Path.glob` on `tests/` only, but the ф4 lesson stands for
  the suite's other tree-walking locks).
- **`by_thread` is group-scoped** — always pass `registry.doctor_ids(chat_id)`; thread ids are
  unique per group only.
- **The brain must exist on disk before its provider resolves** (`claude_process_manager.py:292`
  reads eagerly) — Task 13 only EDITS existing brain files, so no ordering trap this phase; do not
  reorder Task 13 before Task 2's provider lands in containers that resolve managers anyway.
- **scan_pending parses queue keys with `rsplit(":", 2)`** — group chat ids are negative;
  a naive `split(":")` corrupts them (pinned by a Task 2 test).
- **redis-py LTRIM keeps the inclusive [start, end] range** — trim N consumed lines =
  `ltrim(key, n, -1)` (verified at installed signature; a off-by-one here silently drops a line).

## Carried findings — disposition after Plan
1. `[[SILENT:]]` split-line leak → Task 3 (`scrub_marker_fragments`; RED-proven live at Plan).
2. Doctor photo silence → owner-CLOSED (no stub; ф7 by design).
3. Two-group doctor mis-route → Task 5 (`group_db_id` + case-scoped readers).
4. Missing `topic_thread_id` indexes → Task 5 (both migrations).
5. 4 stale dry cards (ф1а/ф2/ф3/ф4 modules) → their modules are NOT touched by this phase →
   report-only stands (Task 16 restates).
6. E2E timeout markers → Task 14 (7 modules + class-closing drift-lock).

## NOT DONE / residual (mandatory)
- **Owner review of the design is PARTIAL** — D5 decided and D3 APPROVED 2026-07-14 (the two
  flagged deviations are both closed); **D1/D2/D4/D6 remain formally unvetoed** (technical,
  no-alternative decisions — no deviation was flagged on them). Execute may start.
- **Nothing is implemented** — Plan only; no code, no migration, no test written.
- **The verdict flow has still never run against a real Telegram group or doctor** (inherited);
  live acceptance stays owed after Execute — including the re-run of the ф5 9-probe suite over
  the new batched INPUT format (grill №5) + the three NEW probes Task 13 adds
  (`probe_10_batch_citation` / `probe_11_rebuild` / `probe_12_disagreement`).
- **G10 residual stands by design** (crash between candidate event and pin → next rebuild heals).
- **`donor_verdict_at` on `Doctor2ndState`** still unset by the conveyor branch (ф5 flag,
  unchanged; no live consumer).
- **Duplicate `evidence_file_nos` tolerated** (ф5 ruling, unchanged).
- **Lab 24 h sweep does NOT clear lab session memory** — deliberate (plan clarify 14): same-girl
  resume on a re-opened topic is benign and the 7 d TTL bounds it; recorded in Task 16's spec.
- **`run_once` placeholder posts bypass `GroupSender` pacing** — pre-existing on all group turns,
  net-improved by batching; recorded, not fixed (out of scope).
- process-observations: this session appended **1** row (design §4.2 typed the runner
  `Awaitable[None]` while its prose required an outcome report — dev-design self-review candidate).

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-14-conveyor-2-group-engine-plan.md` task-by-task (16 tasks; TDD;
checkpoint commits per task).

## OUT of scope
- ф6+: manager renders · plan hints · gates/toasts · rounds 2+ · reject branching · supplement
  writer · `doctor_message`/badges/inbox/`read_case_file` (ф7) · triage/shelf (ф8) · program
  questions/assembled decisions/repeat machinery + §4.18-B3/B4 + §4.18-C (ф9).
- Media routes in doctor topics (ф7; no interim stub — owner-locked).
- Deployment (owner big-bang). Do not merge to `main`.

## ⚠️ Owner — proposals
- ~~D3 deviation~~ — RESOLVED by the owner 2026-07-14 (same day): the per-key `asyncio.Lock` is
  APPROVED over the seeded pg-advisory/claim-row pair («тот что ты выбрал»); plan Task 11 ships
  as written, the tripwire comment marks the single-process assumption.
- **main.md sync (owner-governed rule, not edited):** the lifespan gains one startup step —
  `conductor.flush_pending_on_startup()` (restart recovery of buffered topic lines; plan Task 12).
  Proposed row for main.md's «Lifespan startup» list when convenient.
- **applied-sync: none** — no rule/skill file was edited this session except the dry-mandated
  card, which ships WITH Execute's Task 2 commit per the standing dry exception (not this session).
