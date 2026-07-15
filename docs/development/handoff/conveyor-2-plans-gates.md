# Hand-off — conveyor-2-plans-gates (ф6)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф6 conveyor-2-plans-gates".
**Design:** not written yet — the SPEC is the parent `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
(§4.23-A map row ф6 + the cited sections below). Design stage carves the phase-specific design
doc out of it, exactly as ф5а did.
**Plan:** — not written yet.

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The manager finally SEES the doctor conduit: verdicts and treatment plans render on the
manager-facing card, the ДИФ/Вылет gates arm with their toasts, rounds 2+ loop, step-linkage and
reject-branching renders land, and ОЖИДАЕТСЯ composes from whatever inputs exist so far. Per the
§4.23-A map this is the FIRST hatch candidate (budget ~15–17 tasks — may split).

## SCOPE of next step (Design)
Read the parent design's §4.23-A row ф6 and carve a phase design covering: §4.3-C..H · §4.4-1/2/3 ·
§4.16-A/D · §4.12 (+§4.15-3/4) · §4.8-2..7 · §4.1-6..8 (switch + stop renders; the brain-side donor
ask itself already shipped in ф5's verdict rules) · §4.11 gate mapping + legacy reads · §4.22-1
ОЖИДАЕТСЯ (composes from what exists; extends as later phases add inputs) · **§4.22-1a CALENDAR
strip** — code-resolved dates on the producer AND normalizer prompts + the FACTS-weekday seatbelt;
**ф1's probe 7 is its regression test (RED today, must go GREEN here)**.

## LOCKED decisions (inherited, never re-litigate)
- The whole conveyor is BIG-BANG: not on prod until fully ready; a gap a later phase closes by
  design is «closes at фN by design», never a stub (`feedback_conveyor_no_interim_stubs`).
- Brain INSTRUCTION text is English-only; code↔brain vocabularies are imported enums
  (`SpeakerRole`, EN values, +owner role). Never mimic legacy RU brain text.
- The ф5а conductor is the substrate ф6 renders on top of: group topics are CHAT_TOPIC-keyed,
  many-writer batched via `libs/flows/topic_turns.py`, verdict recording is D5 double-locked
  (rights-gated ✅ + B1 code-cited author). Do NOT re-open these — see `docs/system/libs/flows/topic-turns.md`
  and `docs/system/apps/doctor/verdict.md`.

## READ-FIRST
1. `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` — §4.23-A map (ф6 row) + every
   §4.x section listed under SCOPE; this is the full spec.
2. `docs/system/apps/doctor/verdict.md` + `docs/system/apps/doctor/core.md` — the shipped doctor
   behaviour ф6 renders to the manager.
3. `docs/system/libs/flows/topic-turns.md` — the conductor contract ф6 builds on.
4. ф1's **probe 7** (the CALENDAR/weekday regression, RED today) — locate it before Design; §4.22-1a
   must turn it GREEN.

## GOTCHAS (inherited from ф5а — carry into Design)
- **CHAT_TOPIC re-key is global** (`main.py::create_dp`) — every group `StorageKey` uses
  `user_id=chat_id`; any new group FSM read must mirror it (via `topic_storage_key`).
- **Reviewer worktrees must be removed BEFORE any repo-wide rglob drift-lock runs** — a second
  checkout under `.claude/worktrees/` is seen by `tests/test_conductor_wiring_drift.py`-style greps
  and `tests/tooling/dry`. (This bit ф4 and was watched-for in ф5а.)
- **`tests/tooling/dry` + the wiring drift-locks only fire on FULL runs** — after any task adding a
  public symbol / provider / a conductor-registration / a lifespan step, run `pytest tests/tooling/dry
  tests/test_conductor_wiring_drift.py` explicitly, not just the subdir.
- **`SessionRoute` is now a frozen kw_only dataclass** (ф5а post-work) — construct it with keywords
  (`SessionRoute(thread_id=…, session_tid=…)`), never positionally.
- **DROPPED commits (LTRIM-deletes) the human's lines** — any new drop path in a batch runner must
  `logger.error` (error-topic), never `warning`; a DROP that should answer the human needs a
  bilingual note (see the ф5а residual below — an owner-open UX question).

## NOT DONE / residual (inherited — these are ф5а's owed items, NOT ф6 work; surfaced so they are
not lost when the ф5а hand-off is deleted)
- **LIVE ACCEPTANCE of the doctor verdict flow is still OWED** — the flow has never run against a
  real Telegram group or a real doctor. Owed: the ф5 9-probe suite re-run over the BATCHED INPUT
  format (grill №5) + the three new probes (`probe_10_batch_citation` / `probe_11_rebuild` /
  `probe_12_disagreement`, `others/acceptance/conveyor-2/verdict/probes/`). The Execute-shipped
  brain English-pass (`ac531983`) rides this acceptance too — probe-guarded, not yet live-proven.
  This is an OWNER-run activity (METHOD.md); ф6 will naturally add the manager-facing side that
  makes end-to-end acceptance possible.
- **Reviewer findings recorded-not-fixed at ф5а post-work** (deliberate, see the ф5а post-work
  commit `734cc632` + the owner-proposals block below): the optimistic-toast-before-`submit_exclusive`
  race, and four type-design deferrals (conductor `_TopicRuntime` consolidation, `VerdictActor`
  sum-type, `group_db_id` non-Optional tightening, `NewType` phantom ids). None are correctness
  bugs; details in «⚠️ Owner — proposals».
- **G10, `donor_verdict_at`, duplicate `evidence_file_nos`, the lab-sweep-keeps-memory, `run_once`
  placeholder posts bypass GroupSender** — all ф5-era by-design residuals, unchanged.

## NEXT
Design — invoke `dev-design` → carve `docs/development/plans/<date>-conveyor-2-plans-gates-design.md`
from the parent §4.23-A row ф6, then seed Plan.

## OUT of scope
- ф7+ (messaging/inbox/voice/`read_case_file`), ф8 (triage/shelf), ф9 (program questions /
  multi-party decisions / repeat entries + §4.18-B3/B4 + §4.18-C).
- The ф5a conductor / verdict recording internals (shipped + specced — build ON them, don't reopen).
- Deployment (owner big-bang). Do NOT merge to `main`.

## ⚠️ Owner — proposals (carried from ф5а post-work — owner decides; never self-applied)
- **main.md sync (owner-governed rule):** the lifespan gained the flat boot helpers
  (`_boot_infra` → `_boot_dispatcher` → `_discover_and_include_features` → `_post_startup_catchup`
  → `_shutdown`) and the startup step `conductor.flush_pending_on_startup()`. Proposed rows for
  main.md's «Lifespan startup / shutdown» lists when convenient. (`_boot_infra`/`_boot_dispatcher`
  lost their unused `app` param in ф5а post-work.)
- **Optimistic-toast vs stale-skip (silent-failure review #8):** the ✅ handler flashes «Отправляю…»
  BEFORE `submit_exclusive`; if the topic lock is held the confirm is skipped stale
  (`topic_confirm_skipped_stale`, INFO) and the design's mitigation is «the rebuild re-presents a
  fresh confirm». That mitigation is not guaranteed if the in-flight turn's next reply is not
  confirm-shaped — the operator believes they confirmed. RECORDED not fixed: it is a behaviour/UX
  decision tied to ф6's render layer (should a stale skip re-toast? escalate on the 2nd consecutive
  skip?). Decide during ф6 Design.
- **Type-design deferrals (type-design-analyzer):** (a) consolidate the conductor's 6 parallel
  `TopicKey`-keyed dicts into one `dict[TopicKey, _TopicRuntime]` — a contained internal refactor,
  deferred out of post-work because it touches just-verified concurrency code; (b) `VerdictActor`
  as a true sum type; (c) `DoctorCase.group_db_id` → non-Optional once the legacy-NULL fallback is
  retired (a later phase); (d) `NewType` phantom ids (message_id vs telegram_id) — worth only a
  repo-wide `tighten-types` pass, not a one-field change.
- **`pip-audit`:** 1 transitive advisory — `setuptools 82.0.1` → PYSEC-2026-3447 (fix 83.0.0);
  build-time dep, not runtime-reachable. Owner decides whether to bump.
