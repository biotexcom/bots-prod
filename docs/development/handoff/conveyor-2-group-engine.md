# Hand-off — conveyor-2-group-engine (ф5а)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф5а conveyor-2-group-engine".
**Design:** none yet — this phase writes its own. Its SPEC is the parent
`docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`: §4.18-A2/A3/A4 + §4.18-B1/B2,
map row §4.23-A ф5а. (That parent survives until ф9's Post-work.)
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
**Any partner topic must survive many writers.** ф5 shipped a 1:1 doctor interrogation and
deliberately left the group mechanics alone; ф5а is that subsystem — inserted by the owner
2026-07-14 precisely because it is too heavy for ф5 and too foreign for ф9. It retrofits onto the
doctor AND lab dialogs:
- **§4.18-A2 debounce batching** — a burst of lines from one person is one turn, not five.
- **§4.18-A3 per-topic FIFO + dialog-state re-key** — today the FSM key is `USER_IN_TOPIC`
  (`(chat, user, thread)`), so two people writing in one topic hold two dialog states over ONE
  Claude session, and only the FSM owner can press ✅ on the screen his own turn produced. Re-key
  the dialog state to the TOPIC and serialize turns per topic.
- **§4.18-A4 rebuild-before-send + stale-confirm retirement.**
- **§4.18-B1/B2 message-id-verified decision recording.**
- **The double-dispatch concurrency window** (owner routed it here at ф5's close — see LOCKED).

## LOCKED decisions (never re-litigate)
- **ф5's G1 was ACCEPTED, not fixed.** `USER_IN_TOPIC` keying is documented at the top of
  `apps/doctor/features/dialog/handlers.py` with a "do not re-key here" note pointing at THIS
  phase. Re-keying is ф5а's first work item — it is not a bug report, it is your scope.
- **The double-dispatch window is ф5а's** (owner 2026-07-14, at ф5's close). It belongs here by
  nature: ф5а IS the races phase, and a double dispatch is the same family — two concurrent
  events corrupting one girl's surface. Today `apps/potential/services/doctor_dispatch.py`'s
  `_already_sent` is an UNLOCKED pre-side-effect SELECT: two concurrent triggers (poller retry +
  manual retry) can both pass the check and both send the girl, producing a duplicate card + a
  duplicate file set in the doctor's group. The LOCKED at-least-once trade-off (parent §4.5)
  stands until this phase closes it, and **no ф5 write assumes single delivery**. THIS phase's
  Design picks the mechanism: `pg_advisory_xact_lock(contact_id)` (small, no migration) or a
  unique `DISPATCH_STARTED` row (more durable, needs a migration).
- **ф5 shipped only §4.18-A1 (speaker attribution) + A5 (silent pass).** §4.18-B3/B4 + §4.18-C
  stay in ф9. Do not pull them forward.

## SCOPE of next step
**Design** (`dev-design`) → `docs/development/plans/<date>-conveyor-2-group-engine-design.md`.
Read the parent's §4.18 in full, then design the engine for BOTH surfaces (doctor + lab share
`libs/flows/brain_dialog.py` — a change there hits the producer surface too; see GOTCHAS).

**IN SCOPE for ф5а (owner 2026-07-14 — routed OUT of «⚠️ Owner — proposals»; APPLY them during
this phase — Execute or Post-work — or write down why not; they may NOT be re-deferred into the
next hand-off silently):**
- **`main.py::lifespan` complexity refactor** — 3 LATENT violations at HEAD (measured:
  C901 16>10 · PLR0912 15>12 · PLR0915 90>50 at `main.py:238`), enforced by no test (the noqa
  ratchet counts literals, not violations; `/lint` is diff-scoped). It fits HERE naturally: ф5а's
  FSM re-key touches the Dispatcher wiring in `main.py` anyway, and any 1-line touch of the file
  otherwise forces a choice between a ratchet-breaking `# noqa` and an out-of-scope refactor
  (raised at ф3, carried since). Extract the boot/shutdown steps until all three clear — NO noqa.
- **Inline the dead ф4 plan-citation codes** — comments citing `T8`/`C1`/`Grill-N` became
  unresolvable when the ф4 plan was deleted at its Post-work (e.g. `Grill-3`/`Grill-5` in
  `apps/doctor/services/board_service.py`, `models/snapshot.py`, `features/board/render.py`).
  Replace each code with the REASON in words at the comment site (design-§ citations to the
  SURVIVING parent design stay as-is — they still resolve). Pure comment edits, zero behaviour.

## READ-FIRST
1. Parent design `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` — §4.18 (the
   whole group-mechanics section) + map row §4.23-A ф5а. This is your spec.
2. `docs/system/apps/doctor/verdict.md` — what ф5 actually built (screens↔files, the invariants,
   the heal). The fastest true map of the surface you are about to re-key.
3. `apps/doctor/features/dialog/handlers.py` (the G1 note at the top) and
   `libs/flows/brain_dialog.py` (the shared engine: FSM states, the marker family, `feed_input` /
   `confirm_turn`).
4. `apps/lab/features/dialog/handlers.py` — the other surface this retrofit must not break.

## GOTCHAS (inherited from ф5 — these cost real time)
- **`libs/flows/brain_dialog.py` is SHARED by three surfaces** (doctor, lab, producer). ф5 added
  the `[[SILENT:]]` marker there; a re-key or a batching change in that file lands on all three.
  Every engine change needs the lab + producer tests green, not just the doctor's.
- **DI scope is the sharpest trap in this conduit.** An MCP tool resolves from the APP PARENT
  container (it never sees a request container), so anything a tool needs must be APP-scoped —
  in ф5 `DoctorRegistryRepository` was REQUEST-scoped and every live verdict would have died with
  `NoFactoryError`. Caught ONLY by the E2E, never by unit tests.
- **A new provider is a graph-wide event.** Dishka validates the WHOLE graph at build, so a new
  provider's deps ripple into every hand-assembled TEST container that includes the doctor or lab
  providers. `dependency-injection.md` §6's «zero edits elsewhere» is true for PROD
  auto-discovery and FALSE for every test container. If a container reds with
  `GraphMissingFactoryError`, this is why.
- **The brain must exist on disk before its provider resolves** — `ClaudeProcessManager.__init__`
  reads the brain bundle EAGERLY (`claude_process_manager.py:292`), so a task that resolves a
  container depends on the task that writes the brain files.
- **Stage/commit hook:** `git add` and `git commit` MUST be separate Bash calls
  (`require-selfverify.sh` blocks a combined call).
- **Reviewer worktrees must be removed BEFORE the final verify** — a leftover
  `.claude/worktrees/agent-*` is a second full checkout, and every repo-wide `rglob` drift-lock
  scans it → a phantom RED with nothing wrong in the diff.
- **`by_thread` is group-scoped** — always pass `registry.doctor_ids(chat_id)`; thread ids are
  unique per group only. There is now a real-PG test pinning exactly this.

## Carried findings (ф5's Post-work found these and did NOT fix them — they are ф5а's or the owner's)
1. **`[[SILENT:]]` split across two lines leaks raw to the human.** `_split_marker_line`
   (`libs/flows/brain_dialog.py`) matches a WHOLE line only, so a brain that emits `[[SILENT:` and
   `]]` on separate lines has its raw marker posted verbatim into the topic — the one branch that
   neither strips nor logs. Found by a hypothesis property (the test documents it honestly and
   filters it out). Engine-wide (all three surfaces share the parser) → it is ф5а's call.
2. **A doctor who sends a PHOTO mid-dialog gets total silence — RESOLVED by owner decision
   (2026-07-14): NO interim stub, closes at ф7 by design.** The conveyor deploys big-bang and is
   NOT on prod until every phase is done, so no live doctor ever sees this silence; ф7
   (conveyor-2-messaging) gives media a real route and the gap disappears in substance. Do NOT
   propose a temporary reply here or in any later phase — the «no silent bot failure» rule is
   checked against the conveyor at DEPLOY time, not per intermediate phase. (Standing rule saved
   to memory: no interim stubs anywhere in conveyor-2 for gaps a later mapped phase closes.)
3. **A doctor holding duties in BOTH groups mis-routes.** `DoctorRegistry.duty_row_for_doctor` /
   `config_for_doctor` return the doctor's FIRST duty row, and `DoctorCase` stores only
   `doctor_id` — never the group the case was routed under. A doctor seeded for
   `surrogate_verdict` in group A and `donor_verdict` in group B could get a girl's board card
   and topic created in the WRONG group, or have every verdict refused. The DB permits this shape
   (the unique index is per-duty, clinic-wide). Not reachable with today's one-group-per-doctor
   seed, so it is a landmine, not a live incident — but the fix is structural (route by the case's
   own group, which likely means storing it) and belongs with the routing work.
4. **`doctor_cases.topic_thread_id` has NO index**, and `by_thread()` is the doctor dialog's
   per-message entry point (`dialog_service.py:92`) — it can only fall back to the weakly
   selective `idx_doctor_cases_doctor`. **`lab_sends` has the identical gap** (its partial index
   `(status, last_activity_at) WHERE topic_thread_id IS NOT NULL` cannot serve
   `WHERE topic_thread_id=$1`). ф5 was LOCKED "no migration", and ф5а very likely ships one
   anyway (the dispatch lock) — add both indexes there.
5. **4 stale dry cards** (report-only, from ф1а/ф2/ф3/ф4): `libs.core.uzbek_latin`,
   `libs.telegram.group_sender`, `libs.llm.capture.model`, `libs.llm.capture.repo`. ф5 touched
   none of those modules, so restamping them would have been a re-read I never did.
6. **6 E2E modules still lack `pytest.mark.timeout(30)`** (`testing.md` §19) in potential + lab.
   ф5 fixed the two doctor ones. A drift-lock would close the class (see process-observations).

## NOT DONE / residual (mandatory)
- **ф5а has not started.** This file is a SEED: no stage is ticked, nothing is designed.
- **The verdict flow has never run against a real Telegram group or a real doctor.** Everything is
  proven by tests (6661 passed, 1 xfailed) + 9/9 live-brain probes. Live acceptance on the LAB
  stand is still owed, and the conveyor is NOT deployed (owner big-bang).
- **G10 residual stands by design**: a crash between the committed candidate event and the pin
  leaves a decided case with no verdict in the topic until the next rebuild (`_heal_verdict`
  re-posts it; tested). The candidate event remains the commit point.
- **`donor_verdict_at` on `Doctor2ndState` is not set by the conveyor branch** (no live consumer —
  grep-verified). Flagged, not fixed.
- **Duplicate `evidence_file_nos`** (e.g. `[3, 3]`) are tolerated by `record_response` — the
  verdict cites one file twice. Judged harmless (the snapshot-level `file_no` uniqueness is what
  protects identity); recorded rather than silently changed.
- process-observations: this session appended **4** rows (mock-parity lock never built · «clean»
  claimed for prod but false for the phase's own tests · a carried debt list that was 50% stale ·
  §19 timeout marker unenforced).

## NEXT
Design — invoke `dev-design` → `docs/development/plans/<date>-conveyor-2-group-engine-design.md`.

## OUT of scope
- ф6+: manager renders · plan hints · gates/toasts · rounds 2+ · reject branching · supplement
  writer · `doctor_message`/badges/inbox/`read_case_file` (ф7) · triage/shelf (ф8) · program
  questions/assembled decisions/repeat machinery + §4.18-B3/B4 + §4.18-C (ф9).
- Deployment (owner big-bang). Do not merge to `main`.

## ⚠️ Owner — proposals
(empty — the two former items here were routed INTO this phase's scope by the owner 2026-07-14;
see «IN SCOPE for ф5а» under SCOPE.)
