# Hand-off — conveyor-2-group-engine (ф5а)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф5а conveyor-2-group-engine".
**Design:** `docs/development/plans/2026-07-14-conveyor-2-group-engine-design.md` (READ FIRST — the
full phase spec; its parent is `2026-07-09-conveyor-2-doctor-design.md` §4.18 + map §4.23-A ф5а).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `316f4dac`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Any partner topic must survive many writers. Retrofit onto the doctor AND lab dialogs: debounce
batching (§4.18-A2), per-topic FIFO + dialog-state re-key (§4.18-A3), rebuild-before-send +
stale-confirm retirement (§4.18-A4), message-id-verified decision recording (§4.18-B1/B2), the
double-dispatch concurrency lock, plus the owner riders (main.py lifespan refactor · dead ф4
citation inlining) and the ф5 carried findings (marker-split leak · thread indexes · two-group
routing · E2E timeout markers). 13 numbered changes — design §3.

## LOCKED decisions (never re-litigate; D-numbers = design §2, owner may veto by number)
- **ф5's G1 was ACCEPTED, not fixed** — re-keying is ф5а's scope, not a bug report.
- **ф5 shipped only §4.18-A1+A5.** §4.18-B3/B4 + §4.18-C stay in ф9. Do not pull them forward.
- **No interim stubs anywhere in conveyor-2** for gaps a later mapped phase closes (owner
  2026-07-14; the doctor-photo silence closes at ф7 by design).
- **D1** — global `FSMStrategy.CHAT_TOPIC` (DM keys byte-identical, verified at aiogram source;
  groups become topic-shared — the point).
- **D2** — Redis LIST queue (parent Grill 4 hard constraint) + process-local conductor
  (timers/locks die with the process ON PURPOSE — a Redis run-flag would add the stuck-topic
  failure mode). **Peek-then-commit**: lines trimmed only after the turn posted; crash → re-run,
  never a lost line.
- **D3** — dispatch lock = per-`(contact_id, send_id)` `asyncio.Lock` (single process is
  architecture-LOCKED; deviation from the seeded pg-advisory/claim-row pair — flagged below for
  owner veto). The at-least-once residue (crash between Telegram sends and the SENT_TO_DOCTOR
  insert → sweep re-sends) REMAINS by design.
- **D4** — one migration wave: `doctor_cases.group_db_id` (+backfill) + `topic_thread_id` indexes
  on `doctor_cases` AND `lab_sends`.
- **D5 (OWNER-DECIDED 2026-07-14, supersedes the design's first draft)** — the ✅ press itself is
  rights-gated in code («кнопку может нажать только врач»): `on_doctor_confirm` runs
  `resolve_verdict_actor` on the PRESSER, no right → no-access toast, stop. PLUS
  `record_response` requires `authorized_by_message_id` and verifies the CITED author's right
  (code map `ToolContext.speakers`, never the model's word). Double lock — finger AND words; the
  presser is recorded as `created_by`.
- **D6** — doctor gets `RedisSessionStore(surface="doctor")`; `run_once` gains `tid` (session key
  = `dialog_key` for every group dialog; DM callers untouched via the default).

## SCOPE of next step
**Plan** (`dev-plan`) → a ≤16-task TDD plan from design §3's 13 changes (map hard hatch; §6 names
the likely cut line: merge №11+№12 into one hygiene task, №13 rides the tasks it documents).
Plan-level obligations the design pins: enumerate every `StorageKey(`/`USER_IN_TOPIC` site (§4.1
counted 6+10); enumerate every `leave_claude_surface` terminal path incl. the 12h idle sweep
(grill №6 — the sweep predates doctor memory); repo-grep `config_for_doctor`/`duty_row_for_doctor`
callers for the case-scoped preference (§4.9); the doctor provider gains a `Redis` dep — every
hand-assembled test container with doctor providers ripples (GOTCHA below); brain-rule edits ship
WITH eval probes via `dev-ai-brain` (§4.7 drafts are in the design).

## READ-FIRST
1. The phase design (above) — IN FULL; §4 is the implementation contract (constants, key shapes,
   prompt formats, event names are literal).
2. Parent design §4.18 (the engine spec this implements) + §5 grill items 2–4 (batching evidence ·
   Redis constraint).
3. `docs/system/apps/doctor/verdict.md` — the shipped ф5 truth (screens↔files, commit chain, the
   residuals this phase closes). NOTE: its «ONE Claude session (dialog_key=case_id)» line is
   WRONG at HEAD — see GOTCHAS; the design §1 has the verified keying.
4. `libs/flows/brain_dialog.py` + `apps/{doctor,lab}/features/dialog/handlers.py` — the code being
   re-plumbed; `apps/lab/features/board/intake_batch.py` — the quiet-window precedent (NOT merged,
   see the design's reuse verdict).

## GOTCHAS (inherited + new this session)
- **`libs/flows/brain_dialog.py` is SHARED by three surfaces** — the DM producer must stay
  byte-for-byte (its busy window is a feature); every engine change needs lab + producer tests
  green, not just the doctor's.
- **The session-key claim in ф5's docs is false at HEAD** — `run_once` passes `target.chat_id`
  (the GROUP) into `send()`, which keys the session pointer, `_active` and `stop()`; the doctor
  has NO store at all (`session_store=None`), so its turn 2+ has no context through real wiring.
  Both are live defects the design fixes (§4.4) — do not "discover" them again, and do not trust
  any doc's keying claim without the file:line.
- **A new provider dep is a graph-wide event** — `DoctorOperatorProvider` gaining `Redis` reds
  every hand-assembled test container that includes doctor providers (`GraphMissingFactoryError`);
  DI §6: libs providers (the new `TopicTurnsProvider`) are registered BY HAND in
  `get_libs_providers()`.
- **MCP tools resolve from the APP parent container** — anything `record_response` needs
  (`ToolContext.speakers` is handler-supplied, fine) must not assume request scope.
- **`ContentFilterMiddleware` skips non-private chats** (`content_filter.py:88`) — group busy
  states never content-block; today a group line during `normalizing` is SILENTLY DROPPED
  (StateFilter falls through to the catch-all). The conductor closes this; keep the widened
  StateFilter list in mind when touching handlers.
- **`events_isolation` (Redis lock, timeout=60s) serializes handlers per FSM key** — after D1 that
  means per TOPIC. Handlers must stay enqueue-fast; the confirm model-turn moves OFF-handler
  (design §4.5) — do not await a brain turn inside any group handler.
- **Test harness keys**: `tests/mock_server/helpers.py` builds `StorageKey(chat_id, user_id)` — a
  group test seeding state through it reads a context the CHAT_TOPIC dispatcher no longer writes;
  the new `topic_storage_key` helper + drift-lock are §4.1's answer.
- **Stage/commit hook**: `git add` and `git commit` MUST be separate Bash calls; AND put the
  pathspec in the COMMIT command too — the dry gate auto-stages its artifacts, so the index is not
  a reliable proxy (ф5's observation, applied this session).
- **Parallel-session dirty files at HEAD**: `tooling/dry/probe/kpi.json` +
  `docs/development/plans/2026-07-10-dry-4-research-brief.md` are NOT ours — never name them in a
  pathspec, never `git add -A`.
- **Reviewer worktrees must be removed BEFORE the final verify** — a leftover
  `.claude/worktrees/agent-*` makes every repo-wide `rglob` drift-lock scan a second checkout →
  phantom RED.
- **`by_thread` is group-scoped** — always pass `registry.doctor_ids(chat_id)`; thread ids are
  unique per group only (real-PG test pins it).
- **The brain must exist on disk before its provider resolves** (`claude_process_manager.py:292`
  reads eagerly).

## Carried findings — disposition after Design
1. `[[SILENT:]]` split-line leak → FIXED by design §4.3 (engine-wide marker scrubber; the
   hypothesis property drops its leak filter).
2. Doctor photo silence → owner-CLOSED (no stub; ф7 by design).
3. Two-group doctor mis-route → FIXED by design §4.9 (`doctor_cases.group_db_id`).
4. Missing `topic_thread_id` indexes (doctor + lab) → FIXED by design §4.9.
5. 4 stale dry cards (ф1а/ф2/ф3/ф4 modules) → restamp ONLY if this phase touches them (design
   §4.13); otherwise report-only, as ф5 ruled.
6. E2E timeout markers → FIXED by design §4.12 (7 modules at HEAD — the seed said 6; count
   corrected by grep — plus a class-closing drift-lock).

## NOT DONE / residual (mandatory)
- **Owner review of the design is PARTIAL** — delegated session («you know better»). The owner
  reviewed the summary 2026-07-14 and DECIDED D5 (press rights-gated — applied same day); D1–D4 +
  D6 remain unvetoed (numbered for veto in «⚠️ Owner — proposals»). Plan may start, but a D3 veto
  reshapes §4.8.
- **Nothing is implemented** — Design only; no Plan, no code, no migration.
- **The verdict flow has still never run against a real Telegram group or doctor** (inherited from
  ф5); live acceptance stays owed after ф5а's Execute — and grill №5 adds the re-probe of the ф5
  suite over the new batched INPUT format to it.
- **G10 residual stands by design** (crash between candidate event and pin → next rebuild heals).
- **`donor_verdict_at` on `Doctor2ndState`** still unset by the conveyor branch (no live consumer —
  ф5 flag, unchanged).
- **Duplicate `evidence_file_nos` tolerated** (ф5 ruling, unchanged).
- process-observations: this session appended **3** rows (ф5's memory-less doctor invisible to
  every gate → wiring-level continuity check candidate; a spec keying claim recorded unverified →
  dev-system-spec evidence-bar candidate; owner-correction on D5 — the ✅ press is rights-gated,
  the design's «rights follow the words alone» draft was rejected).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-14-conveyor-2-group-engine-plan.md`
(≤16 tasks; STOP and return to the owner if the slice exceeds the ceiling).

## OUT of scope
- ф6+: manager renders · plan hints · gates/toasts · rounds 2+ · reject branching · supplement
  writer · `doctor_message`/badges/inbox/`read_case_file` (ф7) · triage/shelf (ф8) · program
  questions/assembled decisions/repeat machinery + §4.18-B3/B4 + §4.18-C (ф9).
- Media routes in doctor topics (ф7; no interim stub — owner-locked).
- `run_once` placeholders bypassing `GroupSender` pacing (pre-existing; net-improved by batching;
  recorded, not fixed).
- Deployment (owner big-bang). Do not merge to `main`.

## ⚠️ Owner — proposals
- **D3 deviation (veto point):** the double-dispatch mechanism chosen is a per-key `asyncio.Lock`,
  NOT the two options named at seeding (`pg_advisory_xact_lock` / `DISPATCH_STARTED` row). Matrix
  in design §2: single-process is architecture-locked, the advisory variant pins a connection
  across Telegram I/O (database.md §10), the claim row adds a stuck-girl failure mode needing a
  reaper. A tripwire comment marks the single-process assumption. Say the word and Plan re-slices
  onto pg_try_advisory_lock.
- ~~D5 semantics~~ — RESOLVED by the owner 2026-07-14 (same day): the first draft's «anyone may
  press, rights follow the cited words» was REJECTED — the press is rights-gated too. Design
  §2-D5/§4.5/§4.7 updated; logged as an owner-correction in process-observations.
- **main.md sync (owner-governed rule, not edited):** the lifespan gains one startup step —
  `conductor.flush_pending_on_startup()` (restart recovery of buffered topic lines). Proposed row
  for main.md's «Lifespan startup» list when convenient.
- **applied-sync: none** — no rule/skill file was edited this session (the dry card for the new
  module ships WITH the Execute commit per the dry mandate).
