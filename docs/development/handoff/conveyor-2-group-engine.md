# Hand-off — conveyor-2-group-engine (ф5а)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф5а conveyor-2-group-engine".
**Design:** `docs/development/plans/2026-07-14-conveyor-2-group-engine-design.md` (the phase spec;
parent `2026-07-09-conveyor-2-doctor-design.md` §4.18 + map §4.23-A ф5а).
**Plan:** `docs/development/plans/2026-07-14-conveyor-2-group-engine-plan.md` (16 tasks + 5 Execute
amendments appended as `> **Execute amendment**` blocks — read them; they are the reality deltas).

## Checklist
- [x] Design · commit `316f4dac`
- [x] Plan · commit `fa9e4fa0`
- [x] Execute · commit `d4f52694` (T16, the last of 18 work commits — full list in the ledger of
  this session, `git show d4f52694^..d4f52694 -- docs/development/ledger.md` or the ledger at HEAD)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Any partner topic must survive many writers. Shipped onto the doctor AND lab dialogs: debounce
batching + per-topic FIFO on a Redis queue (`libs/flows/topic_turns.py` + APP provider), global
`CHAT_TOPIC` re-key, rebuild-before-send, message-id-verified verdict recording (D5 double lock:
rights-gated ✅ press + code-verified cited author), the per-(contact,send) dispatch lock, session
keying by dialog (doctor gains Redis memory, sweep clears it), the migration wave
(`doctor_cases.group_db_id` + thread indexes), the main.py lifespan refactor + startup queue flush,
dead-citation inlining, E2E timeout markers + drift-lock, conductor-driven E2Es, and knowledge sync.

## LOCKED decisions (never re-litigate)
- All of D1–D6 as designed (design §2); D3+D5 owner-closed 2026-07-14.
- **OWNER-DIRECTED at Execute (2026-07-15):** brain INSTRUCTION text is English-only (Russian
  survives ONLY in human-read strings: fixed spoken phrases, document labels, `<example>` dialogs);
  code↔brain vocabularies are imported enums — `SpeakerRole` (`apps/doctor/models/enums.py`,
  English values `doctor`/`chief_doctor`/`nurse`/`manager`/`owner`); the OWNER has his OWN speaker
  role (was falling through to `manager`). Commit `ac531983`; vocabulary pinned brain↔enum in
  `test_brain_contract.py`.
- **Rebuild probe semantics (E2E-proven):** `_newer_lines_pending` = `queue.size > len(batch)` —
  a `> 0` probe rebuilds every batched turn under peek-then-commit (plan amendment `3b6ab283`).
- The plan's clarify log 1–30 stands as executed; the 5 Execute amendments in the plan are part of
  the record.

## SCOPE of next step
**Post-work** (`dev-post-work`) → the phase's quality chain over the Execute diff
(`754be87e..d4f52694`, 18 work commits): `/lint` → `/test-quality` → `/audit` → reviewer fan-out
(`/pr-review-toolkit:review-pr` allowed here) → fix findings → then DELETE plan + hand-off +
backlog row, seed ф6 (`conveyor-2-plans-gates`, design map §4.23-A ф6), commit.

## READ-FIRST
1. The plan's 5 `> **Execute amendment**` blocks (inline in the task bodies) — the deltas vs the
   original contract.
2. `docs/development/ledger.md` at HEAD — the full commit map + self-audit evidence.
3. `docs/system/libs/flows/topic-turns.md` — the shipped conductor contract (new spec).
4. `docs/system/apps/doctor/verdict.md` — rewritten for ф5а (session truth, conductor, D5/B1).

## GOTCHAS (inherited + new this session)
- **Reviewer worktrees must be removed BEFORE the final verify** — repo-wide rglob drift-locks see
  a second checkout (ф4 lesson; Post-work runs the fan-out, so this bites THIS coming session).
- **The dry gate auto-stages its artifacts** — pathspec must ride in the COMMIT command too;
  `tooling/dry/probe/kpi.json` + `docs/development/plans/2026-07-10-dry-4-research-brief.md` are a
  PARALLEL session's files — never name them (they are still dirty at HEAD).
- **`run_once` signature changed** (`SessionRoute` bundles thread+session key; `message_thread_id`/
  `tid` kwargs are gone) — any NEW caller found in review must use `route=`.
- **`speaker_prefix` emits English roles** (`(doctor)`, `(nurse)` …) — prompt data, humans never
  see it; RU examples in tests/probes were updated; anything still asserting `(врач)` is stale.
- **The repo is NOT globally ruff-clean** — 16 pre-existing test-file violations (PLR0913/E501)
  outside this phase's diff; `/lint` should scope to the phase diff or expect them.
- **Two E2E harness subtleties:** the doctor E2E registers the runner manually (`_wire_conductor`)
  because it drives handlers directly, and the mock bot needs `bot.id = 1` to match
  `topic_storage_key`'s default; the lab board E2E sets `manager.recorder = None` (a MagicMock
  recorder is not awaitable now that the real engine runs).
- **`tests/tooling/dry` only fires on full runs** — after any task adding a public symbol /
  provider / noqa, run it explicitly (this session paid a 4-failure reconciliation at T12,
  `ec0c729f`; observation filed).

## Carried findings — disposition after Execute
1. `[[SILENT:]]` split-line leak → CLOSED (T3 `scrub_marker_fragments`, hypothesis-pinned).
2. Doctor photo silence → owner-CLOSED (no stub; ф7 by design).
3. Two-group doctor mis-route → CLOSED (T5 `group_db_id` + case-scoped readers + real-PG test).
4. Missing `topic_thread_id` indexes → CLOSED (doctor/002 + lab/008; fresh-DB count 41 green).
5. 4 stale dry cards (ф1а/ф2/ф3/ф4 modules) → report-only stands (their modules untouched; T16).
6. E2E timeout markers → CLOSED (T14, 7 modules + class-closing drift-lock).

## NOT DONE / residual (mandatory)
- **The verdict flow has still never run against a real Telegram group or doctor** — live
  acceptance stays owed: the ф5 9-probe suite re-run over the BATCHED INPUT format (grill №5) +
  the three new probes (`probe_10_batch_citation` / `probe_11_rebuild` / `probe_12_disagreement`,
  `others/acceptance/conveyor-2/verdict/probes/`, updated to English roles). The Execute-shipped
  brain English-pass (`ac531983`) also rides this acceptance — its behaviour is probe-guarded, not
  yet live-proven.
- **Post-work's quality chain has NOT run** — no `/lint`, `/test-quality`, `/audit`, no reviewer
  fan-out; the Execute self-audit (mypy --strict 32 files clean; try-except audit; suite
  `6727 passed, 1 xfailed`, exit 0, pipefail-read) is the shift-left floor, not the review.
- **G10 residual stands by design** (crash between candidate event and pin → next rebuild heals).
- **`donor_verdict_at` on `Doctor2ndState`** still unset by the conveyor branch (ф5 flag,
  unchanged; no live consumer).
- **Duplicate `evidence_file_nos` tolerated** (ф5 ruling, unchanged).
- **Lab 24 h sweep does NOT clear lab session memory** — deliberate (clarify 14; recorded in the
  new spec).
- **`run_once` placeholder posts bypass `GroupSender` pacing** — pre-existing, net-improved by
  batching; recorded in `verdict.md`, not fixed.
- **16 pre-existing ruff violations in test files outside this diff** — not this phase's debt;
  left untouched (list: `uv run ruff check . --output-format=concise`).
- process-observations: this session appended **4** rows (rebuild-probe plan defect · T1 anchor
  mis-verification · dry-gate debt accumulation under subdir loops · RU-in-brains owner
  correction).

## NEXT
Post-work — invoke `dev-post-work` → quality chain over `754be87e..d4f52694`, fix findings, then
delete plan+hand-off+backlog row and seed ф6 (`conveyor-2-plans-gates`).

## OUT of scope
- ф6+: manager renders · plan hints · gates/toasts · rounds 2+ · reject branching · supplement
  writer · `doctor_message`/badges/inbox/`read_case_file` (ф7) · triage/shelf (ф8) · program
  questions/assembled decisions/repeat machinery + §4.18-B3/B4 + §4.18-C (ф9).
- Media routes in doctor topics (ф7; no interim stub — owner-locked).
- Deployment (owner big-bang). Do not merge to `main`.

## ⚠️ Owner — proposals
- **main.md sync (owner-governed rule, not edited):** the lifespan gained TWO changes — the flat
  boot helpers (`_boot_infra` → `_boot_dispatcher` → `_discover_and_include_features` →
  `_post_startup_catchup` → `_shutdown`) and the new startup step
  `conductor.flush_pending_on_startup()`. Proposed rows for main.md's «Lifespan startup /
  shutdown» lists when convenient.
- **applied-sync: none this session** except the dry-mandated card edits (`cards-libs.md` — the
  `topic_turns` + `topic_turns` provider cards, shipped WITH T2/`ec0c729f` per the standing dry
  exception) and the timezone.md-class registry files were NOT touched (no time-handling change —
  `TopicLine.ts` uses the existing `now_tashkent()`).
