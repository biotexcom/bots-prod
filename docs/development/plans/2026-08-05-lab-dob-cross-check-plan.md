# lab-dob-cross-check — plan

Executes `docs/development/plans/2026-08-05-lab-dob-cross-check-design.md` (READ IT IN FULL
FIRST — this plan implements it and never re-decides it).

## Context briefing

**What ships.** The shipped lab slot matcher forgives one character per name token. Two
DIFFERENT girls one letter apart would be conflated, and another girl's analysis would
silently fill this girl's panel — the one unacceptable error. This phase adds two belts:

1. **DOB gate** — when the form prints a full birthdate and it differs from her
   `contacts.date_of_birth`, the file is REFUSED with its own verdict
   (`FileVerdict.REJECTED_WRONG_DOB`), and the refusal SENTENCE is Claude's, not a template.
2. **Sibling belt** — when the form prints NO usable date and the printed name would also
   pass the name gate for another girl of the SAME lab whose send is `arrived`, the file
   escalates as `DISPUTED_MATCH`; the brain asks ONE mix-up question per pack and the worker
   answers in their own words. «No mix-up» re-runs the stashed tail with the belt disarmed;
   «mixed up» counts nothing.

**Stack.** Python 3.13 · aiogram 3 · asyncpg (no ORM) · Dishka DI · structlog · pytest-asyncio
`auto` mode + xdist. Modular monolith; `apps/lab` is one app, `libs/` is shared.

**Read FIRST, in this order:**
1. The design doc (full) — every §4 subsection maps to 1–2 tasks below.
2. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §8 (the schema decision + the
   sequencing gate), §9 (the anchor rule), §11 (4) (the wording boundary).
3. `.claude/rules/` — `logging.md`, `error-handling.md`, `database.md` (§20 additive jsonb),
   `testing.md`, `templates.md` (§11), `architecture.md`, `timezone.md`.
4. `apps/lab/services/slot_matcher.py` + `apps/lab/services/slotting.py` — the two pure
   authorities. Their split is card-locked (`.claude/skills/dry/cards-lab.md`).
5. `apps/lab/services/lab_intake_service.py` — `record` · `intake_file` ·
   `_match_and_record` · `_fork_exception` · `_stash_pending_file` · `_try_shortcut` ·
   `_find_reusable_trail` · `_reuse_known_file` · `_post_trail_outcome` ·
   `_finalize_recorded` · `repaint_from_trail`.
6. `apps/lab/features/board/templates.py` + `tests/apps/lab/features/board/test_templates.py`.
7. `libs/flows/observer_proposals.py::FateHookSeams` / `build_reply_fate_hook` +
   `apps/lab/features/dialog/runner.py::_lab_observer_seam`.
8. `ai/surfaces/lab-operator/CLAUDE.md`.

**Global constraints (exact values).**
- `MAX_TOKEN_EDITS = 1`, `MIN_MATCHED_TOKENS = 2` — the name band. NOT touched by this phase
  (the card says «tighten, never loosen»; the DOB gate is a SECOND signature, not a re-tune).
- Comparison is **exact full-date equality**. No tolerance, no partial credit.
- `MAX_FILE_LINES = 1000` (`tooling/dry/size_ratchet.py`). `libs/flows/observer_proposals.py`
  is at **954** lines — the T8/T11 edits must land in ≤ 45 added lines there, or the file must
  be split. `apps/lab/services/lab_intake_service.py` (1890) is on the allowlist.
- ruff `max-args = 8`, **excluding `self`** (probed live at Plan: `self` + 8 params passes,
  `self` + 9 fails). Line length ≤ 88.
- No new user-facing RU/UZ string anywhere. No migration. No `libs/lab_link` port change.

**Skill audit trail (§2).**

| Skill | Read / Skip | Why |
|---|---|---|
| `python-idioms` | READ in full | every line-level choice below (guard clauses, `x is not None` vs truthiness for the `printed`/`passport_dob` pair, `dict.get` defaults, f-strings) |
| `error-handling-patterns` | READ in full | the fork's no-conductor branch, the seam's own-errors contract, narrow catches, log-OR-raise |
| `structured-logging` | READ in full | `lab_dob_mismatch` / `lab_mixup_answer_*` event naming, kwargs-not-f-strings, no double-logging |
| `python-testing-strategies` | READ in full | every task is TDD; fixture layering, `AsyncMock(spec=…)` at the boundary, no-sleep law, `auto` mode (no `@pytest.mark.asyncio`) |
| `postgres-patterns` | READ in full (File Map: SQL) | the two new `$1`-parameterised reads; index coverage; `fetchval`/`fetch` selection; no N+1 |
| `async-python-patterns` | READ in full (File Map: background tasks) | the disarmed re-submit rides a supervised task (strong-ref set + done-callback) under the per-send `asyncio.Lock` |
| `test-quality` | READ in full (File Map: complex business logic) | `slotting.py` is the property/mutation-tested rulebook — the new gate needs a property test, not only examples |
| `python-design-patterns` | READ lines 1–200 (Overview + Patterns 1–5) | the phase adds ONE new type, a frozen value dataclass, and one optional seam field on an existing bundle — no Strategy/State/Observer/Factory/Decorator work, so Patterns 6–11 are not touched. The binding line is the Overview's «dataclass for internal models, Pydantic at API boundaries» |
| `redis-patterns` | SKIP | no redis-py call is added or changed. The stash rides aiogram's `FSMContext`/`BaseStorage`; the only direct `self._redis` use in the service (`_throttled_error_topic`) is untouched |
| `telegram-features` | SKIP | no new `bot.<method>()`, no new handler, keyboard, FSM state or update type. The fork rides the shipped `TopicTurnConductor.submit` + `GroupSender`. Mock parity (`testing.md` «Mock parity») is therefore unaffected — `test_api_parity_drift.py` greps production `bot.<method>()` calls and this phase adds none |
| `fastapi-patterns` | SKIP | no `api/` route touched |
| `docker-patterns` / `docker-networking-images` | SKIP | no deployment, compose or image change |
| `python-performance` | SKIP | two INDEXED point queries per non-video file on a path that handles a pack of ≤30 files per girl per day — not a hot path, and the design already priced it (§4.7) |
| `dry` (cards + registry) | READ in full — all 12 `cards-*.md` shards + `docs/system/dry-registry.md` | see the catalog ledger below |
| `context7` | NOT TRIGGERED | no task names a library, SDK or external API. Every dependency touched (asyncpg, aiogram FSM storage, structlog, pytest) is already wired and its surface is read from the installed code in this repo, not from memory |

**Catalog check (dry ledger, MANDATORY).** Cards read: `cards-doctor.md` · `cards-lab.md` ·
`cards-libs.md` · `cards-libs-flows.md` · `cards-libs-flows-confirm.md` · `cards-libs-llm.md` ·
`cards-libs-models.md` · `cards-libs-repositories.md` · `cards-libs-telegram.md` ·
`cards-libs-vision.md` · `cards-potential.md` · `SKILL.md`; registry `docs/system/dry-registry.md`
read in full. Symbol shards grepped for the phase's concepts (`dob`, `sibling`, `mixup`,
`mime_for_kind`, `date of birth`) — no hits outside the design's own probe.
**Re-run probe (Plan, 2026-08-05)** for the three concepts the design's probe did not cover:
`uv run python -m tooling.dry.probe.reuse_probe "mixup answer fate hook seam, disarmed
re-submit of stashed files, mime by file kind map, sibling ambiguity stash entry" --area
apps/lab --area libs/flows` → «families in your area: 0», nearest symbols are unrelated enums
(`Disposition`, `FileCategory`, `FileSource`). **Reused, not rebuilt:**
`apps.lab.services.slot_matcher` (its card names the name-band constants as THE extension
point — the DOB gate joins them) · `apps.lab.services.slotting` (new gate + new
`FileVerdict`) · `libs.flows.observer_proposals::FateHookSeams` (its card names
`build_reply_fate_hook` + `FateHookSeams` as the runners' shared extension point — the
`mixup_answer` seam joins `strip_keyboard`/`pending_files`) ·
`apps.lab.features.board.intake_batch` (the per-send file-pack collector with its own
`asyncio.Lock`, `_spawn` strong-ref set and `drain_pending_batch_intake` — the disarmed
re-submit is a second entry into the SAME collector, never a second task set; its card in
`cards-libs-flows.md` records the wrong-abstraction verdict against merging it with
`topic_turns`, which this plan honours) · `intake_queue_poller::_MIME_BY_KIND` (promoted to
`MIME_BY_KIND` and imported instead of copied — the 2nd consumer, PLACE rule 1) ·
`libs.files.markers::file_marker_line` (the wrong-dob marker reuses it — its card says «New
captured-file surfaces reuse the SAME marker»). **NOT reused, and why:**
`libs.files.bare_capture` (bare-file glance seam — its card explicitly excludes the girl-topic
analysis intake) · `libs.flows.topic_turns` (per-TOPIC line queue, not a per-SEND file pack).
**New component:** none. Every change extends a carded component through its documented
extension point; `DobMismatch` is a frozen value type inside `slotting.py`, not a module.

**Out of scope** (design §7, restated so the executor does not drift): a matching DOB never
rescues a failed name gate · partial-date credit · the identity layer · the doctor conveyor ·
the two-rooms concept · retiring the producer-less `REJECTED_FOREIGN` path.
**NO LONGER out of scope:** the vision prompt/schema and its prompt-vs-schema guard. The design
left them to queue №8; the owner folded №8 into this phase on 2026-08-05, so
`LAB_PERCEPTION_PROMPT` and `perception_schema_for` ARE this phase's to change — see T0a–T0c
and the section above them.

---

## Norms & Safeguards

- **Naming.** `DOB_FIELD` · `DobMismatch(printed, passport)` · `SlottingInput.dob_mismatch` ·
  `FileVerdict.REJECTED_WRONG_DOB = "rejected_wrong_dob"` · `FileTrail.printed_dob` ·
  `BRAIN_WORDED_VERDICTS` · `LabRepository.contact_dob` / `arrived_sibling_names` ·
  `PendingGlanceFile.sibling_names` · `LabSnapshot.mixup_cleared_names` ·
  `FateHookSeams.mixup_answer` · `MIME_BY_KIND` · `disarm_sibling_belt` ·
  `resubmit_disarmed`. All checked against the dry glossary — `<x>_for_<y>` and `ensure_*`
  shapes do not apply; these are nouns for facts and a verb for one action.
- **Types.** Every new value is STRICT: `DobMismatch` is `@dataclass(frozen=True,
  slots=True)`; `BRAIN_WORDED_VERDICTS` is `Final[frozenset[FileVerdict]]`;
  `PendingGlanceFile.sibling_names` and `LabSnapshot.mixup_cleared_names` are
  `tuple[str, ...]`; absence is `| None`, never a sentinel string. No `Any`, no bare
  generics. `uv run mypy apps libs main.py` must stay at ZERO.
- **Persisted values never renamed.** `"rejected_wrong_dob"` is an analytics key
  (`database.md` §4 / `enums.py` docstring). Every new snapshot field is ADDITIVE with a
  default so old jsonb parses (`database.md` §20).
- **The silence rule has ONE home.** `SILENT_VERDICTS` stays exactly the two accepted
  verdicts; the new verdict joins the SEPARATE `BRAIN_WORDED_VERDICTS`; the branch lives
  INSIDE `_post_trail_outcome` and no call site re-tests a verdict
  (`test_the_silence_rule_lives_in_exactly_one_production_file` enforces this and MUST stay
  green).
- **Errors.** No new exception type. The wrong-dob fork with no conductor wired →
  `logger.warning` + carry on (the file is already RECORDED — do NOT copy `_fork_exception`'s
  park-and-page branch, which protects an UNDECIDED file). The `mixup_answer` seam owns its
  own errors (the `build_strip_keyboard_cb` contract) — a failure logs
  `lab_mixup_answer_failed` at ERROR (→ error topic) and never un-posts the brain's reply.
  Narrow catches only; no bare `except Exception` outside the two existing last-resort guards.
- **Logging (`logging.md`).** New events, all INFO unless stated: `lab_dob_mismatch`
  (send_id, file_id, printed, passport) · `lab_sibling_belt_armed` (send_id, file_id,
  sibling) · `lab_sibling_question_deduplicated` (send_id, file_id) ·
  `lab_mixup_answer_received` (send_id, mixed_up, files) · `lab_mixup_answer_unmatched`
  (WARNING) · `lab_mixup_answer_failed` (ERROR) · `lab_wrong_dob_forked` (send_id, file_id) ·
  `lab_wrong_dob_no_conductor` (WARNING). **None of these is a `*_started`/`*_completed`
  name** — they are point events, so the park-wide pairing guard
  (`test_flow_log_events_are_paired_started_completed`) is untouched. Every one gets a row in
  `docs/system/apps/lab/logging-events.md` (T14).
- **No silent bot failure.** Every branch either records the file, posts an outcome, forks a
  sentence to the room, or pages the error topic. The one deliberate silence is an ACCEPTED
  file (the card is the confirmation) — unchanged.
- **Purity.** `slot_matcher.py` and `slotting.py` take no clock, no repo, no logger. The
  passport DOB and the sibling names arrive as PARAMETERS. This is card-locked; a task that
  puts I/O in either module is rejected.
- **Test command.** Every task ends on `uv run pytest tests/` (the ONE canonical command,
  `testing.md` §1). A narrower path is fine mid-loop; the DONE claim runs the full suite.

---

## Queue №8 is INSIDE this phase (owner 2026-08-05) — T0a · T0b · T0c

The design put the vision prompt/schema work out of scope, «queue item №8 owns those, and
double-shipping would collide». That reason was a COORDINATION concern, not a technical one —
and nobody else is doing №8. Meanwhile the phase it blocks cannot reach a green suite without
it: proven live at Plan, `perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR)`
declares exactly `['doc_type']`, so the field this phase reads is a field the eye never
returns. A plan that ships machinery which cannot switch on is not finished work.

**So №8 is folded in as the phase's FIRST three tasks.** They are numbered `T0a`/`T0b`/`T0c`
and sit BEFORE T1 on purpose: nothing else is renumbered, so every `T<n>` pointer in this
document stays valid. With them done, T1's guard goes green inside this phase and the DOB
insurance is LIVE on delivery instead of inert.

**One correction to queue §8's own field list, found at Plan and load-bearing.** §8 names the
strict core as `doc_type` · `patient_name` · `patient_date_of_birth` · `form_date` ·
`analyses[]`. That list is INCOMPLETE against what the code actually reads, and shipping it
would repeat the 2026-08-04 break verbatim — a Gemini response schema is EXHAUSTIVE, so any
field missing from it is a field the eye stops returning. The complete set `slot_matcher.py`
consumes today, read off the code:
`doc_type` · `patient_name` · `form_date` · `analyses[]` (each entry: `name` + `rows[]`, each
row: `name` · `value` · `unit` · `reference` · `flag` · `ref_version` ·
`extraction_confidence`) · `conclusion_text` · `recommendation_text` · `names_pathology` ·
`blood_group` · `afc_counts_present` — **plus** `patient_date_of_birth`, which this phase adds.
Drop any one of them and a shipped behaviour dies silently: `conclusion_text` /
`recommendation_text` are the ultrasound storage (ф3 §4.2), `names_pathology` is the finding
flag, `blood_group` feeds the ф3 blood hook, `afc_counts_present` is the donor AFC seatbelt.

---

## Clarify log — every ambiguity, resolved

| # | Ambiguity | Resolution | Proof |
|---|---|---|---|
| C1 | Design §4.3 says `DobMismatch` is «spelled where `Escalation` is» (= `slot_matcher.py`), but §4.3 also puts `dob_mismatch` on `SlottingInput` (= `slotting.py`). | `DobMismatch` lives in **`apps/lab/services/slotting.py`**, beside `SlotDecision`/`SlottingInput`; `slot_matcher.py` imports it. The design's intent (a frozen fact carried on `SlottingInput`) is unchanged — only the file is. | The other placement is a CIRCULAR IMPORT: `slot_matcher.py:29` already does `from apps.lab.services.slotting import SlotDecision, SlottingInput`, and `slotting.py` imports nothing from `slot_matcher` (its imports are lines 12–20). `apps/lab/models/duplicate.py` is NOT the precedent to copy: `ForeignDuplicate` lives in models because the REPOSITORY produces it and a repo must not import services; `DobMismatch` is produced by a service and consumed by a service. |
| C2 | Which exact hook parses the `mixup_answer` FACTS line (design §4.6a: «Plan wires the exact hook»). | A new optional seam `FateHookSeams.mixup_answer: Callable[[dict[str, Any]], Awaitable[None]] \| None = None`, dispatched from inside `build_reply_fate_hook`'s `hook` right after `facts` is parsed. The lab runner wires it in `_lab_observer_seam`; the doctor leaves it `None`, so the doctor surface stays byte-identical. | `build_reply_fate_hook` already parses `posted.facts_raw` into `facts` for EVERY posted reply, confirm or not (`observer_proposals.py:748-753`), and `_notify_reply_posted` fires on every posted reply when an `ObserverSeam` is wired (`brain_dialog.py:733`). `cards-libs-flows.md` names `build_reply_fate_hook` + `FateHookSeams` as this component's extension point. |
| C3 | Dispatch BEFORE or AFTER the fate-row write? | BEFORE (immediately after `facts` is parsed). The human's answer must be acted on even if the analytics insert later fails. | The hook's blanket `except Exception` logs `observer_fate_write_failed` and swallows — a dispatch placed after `insert_raise` would be skipped by an analytics fault. |
| C4 | The `mixup_answer` reply is NOT a confirm — does it still reach the hook, and what proposal row does it create? | Yes. `_classify_reply` short-circuits on `is_confirm=False` → `(CLARIFY, UNSURE)`, so a plain CLARIFY row is inserted exactly as for any other lab question. Harmless and correct; no new `ObserverProposalKind` member is added. | `observer_proposals.py:678-679`. Adding a member would also have to join `KEYBOARD_KINDS` decisions — unnecessary here. |
| C5 | How does code tell a sibling-ambiguity stash entry from any other escalation stash entry (all four reasons stash, and `DISPUTED_MATCH` also fires for a two-slot analysis name)? | `PendingGlanceFile` gains an additive `sibling_names: tuple[str, ...] = ()`. NON-EMPTY marks the belt's own entry. It serves two jobs at once: the discriminator, and the source of `mixup_cleared_names`. No marker-string parsing anywhere. | `PendingGlanceFile.parse` already returns None for a malformed entry, so a legacy 4-key entry parses with the default `()`. Constructed keyword-only at its 1 production site and 2 test sites — a defaulted 5th field breaks nothing. |
| C6 | `_post_trail_outcome` needs `send_id`/`operator_id`/`file_kind` for the fork, but has only `group_id`/`thread_id`/`source_message_id`. | Change its signature to `(self, trail: FileTrail, *, ctx: _FileCtx)`. `_FileCtx` already exists for exactly this reason. `repaint_from_trail` builds one internally and gains ONE new parameter, `file_kind: FileKind` (the poller has it on `QueueRow`). | `_FileCtx`'s own docstring: «bundled so the reuse / glance-fork helpers stay below the argument cap». `repaint_from_trail` goes 6 → 7 non-self params, under the 8 cap (probed live). |
| C7 | `repaint_from_trail` passes `source_message_id=None` today, so a repainted wrong-dob fork would be unanchored. | Keep `source_message_id=None` on that path — the phase changes NO existing behaviour there. The fork's `TopicLine` then carries `message_id=0`, the shipped degrade `_fork_exception` already uses (`ctx.source_message_id or 0`). This path only fires after a crash between record and queue-done (design §5.4, accepted). | Anchoring the poller's repaint properly is a pre-existing gap, NOT this phase's scope — it is journaled to the selfheal DB instead (see «Findings journaled at Plan»). |
| C8 | Does the disarmed re-run pay a SECOND Gemini read? | Usually NO. `VisionPrefetchService.claim` does not consume its entry (no `pop`); it `await asyncio.shield(entry.task)` and the entry survives until the 15-minute TTL or the 256-entry cap. A re-run inside that window claims the cached facts. Past the TTL it falls back to a live read — «only slower, never wrong», the component's own contract. | `libs/vision/prefetch.py::claim` (no removal) + `_evict` (`_PREFETCH_TTL_S = 900.0`, `_MAX_ENTRIES = 256`, a RUNNING task is never evicted) + `_on_done` (removes only on CANCEL). |
| C9 | The disarmed re-run re-enters `intake_file` at `attempt=0` with no `queue_row_id`, so it INSERTS a second queue-journal row for a file whose first row is already `done`. | Accepted and deliberate. The «one row per file» invariant guards against a second row inside ONE processing attempt (`_on_failure` never re-INSERTs); a fresh, human-triggered processing round legitimately journals its own row, which is what makes the re-run crash-safe for free (design §4.6a «journal-first, idempotent, crash-safe»). The second row is marked `done` by the same `_finalize_recorded` path. | `_ensure_journaled` (attempt 0, `queue_row_id=None` → `enqueue`); `_on_failure`'s comment «never a second INSERT — one row per file, Change D» is scoped to the failure path. |
| C10 | Where does the disarmed re-run run, so the fate hook does not hold the conductor's turn while files download? | In `apps/lab/features/board/intake_batch.py`, through a new `resubmit_disarmed(...)` that reuses the module's existing `_spawn` (strong-ref set + done-callback) and the per-send `asyncio.Lock`. The seam returns immediately; a pack arriving concurrently on the same send queues behind the same lock. E2E teardown already drains it via `drain_pending_batch_intake`. | `intake_batch.py:103-117` (`_spawn`/`_log_task`), `:83-101` (`_lock`), `:203-211` (drain). `async-python-patterns` «No fire-and-forget tasks» — the set + `add_done_callback` pattern is exactly what this module already implements. |
| C11 | What mime does the re-run pass to `intake_file`? | `MIME_BY_KIND[file_kind]` — `_MIME_BY_KIND` in `intake_queue_poller.py` promoted to public and imported (2nd consumer). Not copied. | `intake_queue_poller.py:58-62` already reasons the mapping («`document` → `application/pdf`, NOT octet-stream»). `lab_intake_service.py:54` already imports constants from that module — the precedent for treating it as the intake-constants home. |
| C12 | Both branches of the answer must clear the belt's stash entries — the design states it only for «mixed up». | BOTH clear. Leaving them would (a) keep the once-per-pack check permanently true, so a genuinely new sibling could never be asked about, and (b) let a later `RELAY_OUT` confirm carry them as «the glance files it answers». | `observer_proposals.py:764-776` reads the whole stash into `RelayOutPayload.file_ids`; nothing else in the repo clears `pending_files` except `state.clear()` at `apps/lab/features/dialog/handlers.py:414,427` (the relay commit). |
| C13 | The `[[FACTS: …]]` `file` token (`"f<record_id>"`) vs `PendingGlanceFile.file_id` (a TELEGRAM file id) — they are different ids. | The token is used ONLY to VALIDATE that the answer belongs to a hanging question (design §5.11's hallucination bound), never to SELECT which files re-run (the question is per-PACK, so the whole belt tail re-runs). Validation is `f"[file {token}]" in entry.marker` against the CODE-generated prefix, pinned by a test. | `file_marker_line(42, cat)` → `"[file f42] analysis_form"` (`libs/files/markers.py`), and that exact string is what `_fork_exception` stores in `PendingGlanceFile.marker`. |
| C14 | Adding `FileVerdict.REJECTED_WRONG_DOB` breaks four existing parametrized tests that enumerate `FileVerdict − SILENT_VERDICTS` and call `status_line`, which will `KeyError`. | All four are updated in the SAME task as the enum member (T2). Enumerated: `tests/apps/lab/features/board/test_templates.py:102`, `tests/apps/lab/features/board/test_intake_render.py:71,81,87`, `tests/apps/lab/services/test_lab_intake_service.py:1974`. | `grep -rn "in FileVerdict if v not in SILENT_VERDICTS"` — the four sites above are the complete set. |
| C15 | Does the brain-wording work fall to Execute, and on which model? | The `wrong_dob` case is ALREADY drafted verbatim in design §4.6 — Execute copies it. The `disputed_match` SIBLING flavour and the `mixup_answer` FACTS grammar are NOT drafted verbatim; Execute authors them. Per `.claude/rules/agent-models.md`, a stage that authors brain wording landing in the file verbatim runs on **Fable + ultracode**, and that row WINS over the Plan/Execute row. | The Execute session must compare its model against that table at session start (the `process.md` start sequence) and say so in ONE line before working. Recorded in the hand-off and in the findings table. |
| C16 | `libs/flows/observer_proposals.py` is at 954 of a 1000-line cap; T8 + T11 both edit it. | Budget: T8 ≤ 18 added lines (the `sibling_names` field + `dump`/`parse` arms), T11 ≤ 20 added lines (the seam field + the dispatch). Each task's DoD asserts `wc -l libs/flows/observer_proposals.py` ≤ 1000. If the budget is exceeded, the fix is to move `PendingGlanceFile` + `TriggerSpan` into `libs/flows/observer_protocols.py` (whose docstring already records «split out only to keep that file under the size cap»), NOT a `# noqa`. | `tooling/dry/size_ratchet.py:29` (`MAX_FILE_LINES = 1000`); `tests/tooling/dry/test_size_ratchets.py::test_no_file_exceeds_cap_outside_allowlist`; the allowlist holds `apps/lab/services/lab_intake_service.py` but NOT this file. |

**Nothing is left open.**

---

## Blast radius — every guard, ratchet and call site this phase collides with

Verified by grep at Plan. Each row has a task that handles it.

| Collision | Sites | Task |
|---|---|---|
| `FileVerdict − SILENT_VERDICTS` enumerations (`status_line` KeyError) | `test_templates.py:102` · `test_intake_render.py:71,81,87` · `test_lab_intake_service.py:1974` | T2 |
| `test_the_silent_set_is_exactly_the_two_accepted_verdicts` | pins `SILENT_VERDICTS` — must stay UNCHANGED | T2 |
| `test_the_silence_rule_lives_in_exactly_one_production_file` | asserts exactly ONE `SILENT_VERDICTS` line in the service body and one `_ACCEPT_VERDICTS = ` — the new `BRAIN_WORDED_VERDICTS` read is a SECOND name, so the test's assertions must be re-read and, if it greps `SILENT_VERDICTS` alone, it stays green as written | T2, T9 |
| `_post_trail_outcome` call sites | prod `lab_intake_service.py:1014,1092,1179`; tests `test_lab_intake_service.py:1989,2012,2038` | T9 |
| `repaint_from_trail` call sites | prod `intake_queue_poller.py:135`; tests `test_lab_intake_service.py:535,554,1078,1663` (mocked-only sites in `test_intake_poller.py` assert no call args → unaffected) | T9 |
| `match_perception` call sites | prod `lab_intake_service.py:1221`; ~30 test sites, ALL 3-positional → keyword-only defaulted params keep every one valid | T5, T6 |
| `intake_file` call sites | prod `intake_batch.py:190`, `intake_queue_poller.py:236`; ~50 test sites — `disarm_sibling_belt: bool = False` keeps all valid | T7 |
| `carried_forward_snapshot` reset list | `apps/lab/models/snapshot.py:135-156` — `mixup_cleared_names` MUST join it (round-scoped bookkeeping) | T6 |
| `PendingGlanceFile` construction sites | prod `lab_intake_service.py:1333`; tests `tests/libs/flows/test_observer_proposals.py:751` — defaulted 5th field keeps both valid | T8 |
| `_MIME_BY_KIND` | one definition + one use in `intake_queue_poller.py`; no test references | T12 |
| `test_the_four_escalation_reasons_are_byte_identical_to_the_enum` | iterates `EscalationReason` and asserts each value appears in the brain. This phase adds NO enum member (`wrong_dob` is a plain literal in the marker grammar), so the test is unaffected — but the brain must still NAME `wrong_dob`, which T13 does | T13 |
| `tests/apps/lab/test_logging_events.py` | lab has a FULL per-project enumeration; new events need doc rows in `docs/system/apps/lab/logging-events.md` | T14 |
| `test_noqa_counts_do_not_grow` | baseline `PLR0913: 55`, `C901: 34`, `PLR0912: 8`, `PLR0915: 22`. NO new `# noqa` of any ratcheted family. `intake_file` already carries `# noqa: PLR0913` (adding a param does not add a suppression); every other signature stays ≤ 8 non-self params | T7, T9 |
| `test_no_container_get_in_business_code` | the runner uses `request.get(...)`, not `container.get(` — the guard counts the literal `"container.get("`, so no pin is needed | T12 |
| `test_no_direct_group_io.py` | every lab group send/edit must ride `GroupSender`. This phase adds NO send; the fork rides `TopicTurnConductor.submit` | — |
| `test_tests_dir_mypy_errors_do_not_grow` | ceiling **27**. New test files must not push `mypy tests/` past it | T15 |
| `tests/tooling/dry/test_size_ratchets.py` | `libs/flows/observer_proposals.py` at 954/1000 | T8, T11, T15 |
| `tests/test_skill_size_drift.py` | `cards-lab.md` is 111 lines, cap 250 — the T14 card edit has headroom | T14 |
| Migrations | NONE. `contacts.date_of_birth` exists (`db/migrations/conduit/003_passports_dob.sql`), `idx_contacts_date_of_birth` exists (`004_passports_indexes.sql`), `idx_lab_sends_lab` exists (`db/migrations/lab/001_init.sql:17`). The fresh-DB migration-count test is therefore untouched | — |

---

## Task graph

Order is dependency order. `[P]` marks a task with no dependency on an unfinished sibling.

```
T0a ─► T0b ─► T0c ─► T1 ──────────────────────► (queue №8, folded in; T1 green after it)
T2 [P] ─┬─► T3 ─┬─► T5 ─┬─► T6 ─► T7 ─► T8 ─► T9 ─► T10
T4 [P] ─┘       │       │                    └─► T11 ─► T12
                └───────┘
T13 [P]   T14 (after T0–T12)   T15 (last)
```

`T0a`→`T0b`→`T0c`→`T1` is a strict chain: the schema must declare the field before the prompt
guard can judge it, both must be right before the wiring goes live, and the wiring must be live
before T1's tri-sync means anything. `T2` and `T4` stay `[P]` — they touch neither vision nor
the schema and can run alongside the T0 chain.

Every task: **failing test first → run → see it FAIL → minimal implementation → run → see it
PASS → commit.** Commit message shape: `feat(lab-dob): <what> (T<N>)` or `test(lab-dob): …`.
Commits are pre-authorized (`process.md` Git workflow); never ask.

---

### T0a — the vision response schema: strict core + free pocket

**Files:** `libs/vision/prompt.py` · `tests/libs/vision/test_perception_contract.py`.

**Consumes:** nothing. **Produces:** a `perception_schema_for(..., Surface.LAB_OPERATOR)` that
declares every field the lab code reads, plus a pocket for what it does not.

**Steps**
1. Write the tests FIRST, in `test_perception_contract.py`:
   - `test_the_lab_schema_declares_every_field_slot_matcher_reads` — build the expected name
     set from the module's own constants where they exist (`DOB_FIELD` after T1; the rest as a
     literal frozenset in the test, WITH the one-line reason each is load-bearing) and assert
     it is a subset of the schema's declared properties.
   - `test_the_analysis_row_shape_is_declared` — `analyses` is an ARRAY of objects, each with
     `name` and `rows`, and a row declares `name` · `value` · `unit` · `reference` · `flag` ·
     `ref_version` · `extraction_confidence`.
   - `test_the_schema_carries_a_free_pocket` — a declared free-form field (a text blob plus a
     label/value list) exists, so a letterhead, a stamp or a future lab's extra section is
     kept rather than dropped. This is what makes a NEW laboratory need no schema change
     (queue §8: «хочу гибко, потому что будут другие лаборатории»).
   - `test_doc_type_stays_enum_constrained` — the one field a consumer ROUTES on keeps its
     enum, as today.
   - `test_the_manager_surface_schema_is_unchanged` — `perception_schema_for` without
     `surface=LAB_OPERATOR` returns what it returns today; this task must not touch the
     manager contract.
2. Run `uv run pytest tests/libs/vision -q`. **Expect FAIL** — proven at Plan, the lab schema
   declares exactly `['doc_type']`.
3. Implement in `perception_schema_for`: the `surface is Surface.LAB_OPERATOR` arm returns the
   full strict core + the pocket; every other caller keeps today's one-field shape. The
   `del mime, surface` line goes — the parameters now decide something. Comment the WHY at the
   top: a Gemini response schema is EXHAUSTIVE, so this list is not documentation, it is the
   set of fields the eye is still allowed to return; adding a consumer field WITHOUT adding it
   here silently blinds that consumer (live 2026-08-04, `fe9a3c383` → `2f5398eae`).
4. Run → PASS. Full suite. Commit.

**DoD.** `sorted(perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR).properties)`
contains all twelve consumer fields plus the pocket; `doc_type` is still enum-constrained; the
manager-surface schema is byte-identical to today's.

**Risk / rollback.** This is the exact shape that broke the lab on 2026-08-04 when it declared
ONE field. The tests above are the guard against repeating it; T0c's live read is the proof.
Rollback = revert (nothing consumes the schema until T0c wires it).

---

### T0b — the prompt asks for the birthdate + the prompt-vs-schema guard

**Files:** `libs/vision/prompt.py` · `tests/libs/vision/test_perception_contract.py`.

**Consumes:** T0a. **Produces:** `patient_date_of_birth` in `LAB_PERCEPTION_PROMPT`, and the
guard queue §8 calls «the real deliverable».

**Steps**
1. Test `test_every_field_the_lab_prompt_asks_for_is_declared_in_its_schema`: extract the
   quoted JSON keys from `LAB_PERCEPTION_PROMPT` (they are spelled `"name":` inside the
   prompt's own JSON template) and assert each is a declared schema property. Its failure
   message must say WHY — a field asked for but not declared comes back empty, and the
   consumer reads the silence as «not printed on this form».
2. Run → **FAIL** (the prompt asks for `conclusion_text` etc.; after T0a the schema has them,
   so the first red will most likely be the extraction itself — write the extraction until it
   reproduces today's true prompt key set, THEN let it judge).
3. Add to `LAB_PERCEPTION_PROMPT`'s «Always include» block:
   `"patient_date_of_birth": "<the patient's birthdate as printed, or omit>"`, ISO like every
   other date in that contract.
3a. **AMENDED at Execute 2026-08-05 —** also add the POCKET ask (`extra_text` /
   `extra_fields`). T0a declares the pocket in the schema, but a schema field the prompt never
   mentions is a field the eye is never told to fill: the pocket would be a NAKED PROMISE
   (`selfheal.md` ruler §3) and queue §8's «a new laboratory needs no schema change» would be
   inert. The guard of step 1 is one-directional (prompt ⊆ schema), so naming the pocket in the
   prompt keeps it green. No other prompt text changes.
4. Run → PASS. Full suite. Commit.

**DoD.** The prompt names `patient_date_of_birth`; the guard is green; deleting any field from
the schema turns it red (verify by hand once, then restore).

**Risk / rollback.** The extraction is a text heuristic over a prompt string — it can drift if
the prompt is reformatted. That is acceptable and is queue §8's own chosen shape; the test
names its own fragility in a comment so a future editor fixes the extraction instead of
deleting the test.

---

### T0c — wire the schema into the lab read path + the live acceptance

**Files:** `libs/vision/prefetch.py` · `apps/lab/services/lab_intake_service.py` ·
`tests/apps/lab/**`.

**Consumes:** T0a, T0b. **Produces:** the lab read actually constrained by the schema.

**Steps**
1. Test that both lab read sites pass the schema: a source-level drift-lock asserting neither
   `libs/vision/prefetch.py::_read` nor `LabIntakeService._perceive` calls `read(...)` for
   `Surface.LAB_OPERATOR` without `response_schema=`. (Both carry a comment today saying the
   opposite — «NO response_schema» — which the task deletes together with the behaviour.)
2. Run → FAIL.
3. Pass `response_schema=perception_schema_for(mime, surface=surface)` at
   `libs/vision/prefetch.py` (the `_read` body, replacing the revert comment) and at
   `apps/lab/services/lab_intake_service.py::_perceive` (replacing the same comment). The
   parameter already exists end to end: `DocumentReaderService.read` →
   `VisionReader.read` → `GeminiVisionReader` uses it, `ClaudeVisionReader` deletes it
   (the fallback eye is unconstrained by design — say so in a comment so nobody «fixes» it).
   **CORRECTED at Execute 2026-08-05 — the prefetch arm must be LAB-ONLY.**
   `VisionPrefetchService._read` serves BOTH surfaces (`Surface.LAB_OPERATOR` and
   `Surface.MANAGER_ANALYSES`), and `perception_schema_for` returns the doc_type-ONLY shape
   for every non-lab surface. Passing it unconditionally would hand the MANAGER's passport
   read a one-field exhaustive schema — the 2026-08-04 lab break moved one surface across,
   killing every passport field the vision-speed pipeline reads. So the prefetch call passes
   the schema only when `surface is Surface.LAB_OPERATOR` and `None` otherwise;
   `_perceive` is lab-only by construction and passes it unconditionally. The drift-lock of
   step 1 therefore keys on `perception_schema_for(` per site, not on a formatting-fragile
   `response_schema=perception_schema_for(` literal, and a second assertion pins the manager
   arm to `None`.
4. Run → PASS. Full suite.
5. **LIVE ACCEPTANCE — the owner's, and it is NOT a test (queue §8: «one live read of one real
   Uzbek lab form, never a stub»).** Drop one REAL printed lab form into a dev lab topic and
   read the `document_read_completed` log line: `field_count` must be non-zero and the reading
   must carry `patient_name` AND `patient_date_of_birth` when the form prints one. The corpus
   sample `750285 (1).jpg` is a form that prints «Дата рождения: 12.11.1989» — the same file
   the design used as evidence. **Until this read is done, T0c is NOT DONE** — the 2026-08-04
   break passed a green test asserting «the schema was PASSED», a claim about our call and not
   about the answer.
6. Commit.

**DoD.** Both lab read sites pass the schema; the suite is green; and one live read of a real
printed form returned a non-empty reading INCLUDING the birthdate. Steps 1–4 are the
executor's; step 5 needs the owner (or whoever can drop a file into a dev lab topic) and its
result is written into the hand-off verbatim.

**Risk / rollback.** HIGHEST-RISK task of the phase — this is the exact wiring that broke the
lab live on 2026-08-04 (every file escalated as «unknown_whose», `field_count=0`). The
difference now is T0a's complete field set and step 5's live proof. If the live read comes
back thin, REVERT this task alone (`git revert`) and the phase falls back to today's
schema-less read; T1's guard then goes red again and the phase waits, exactly as the design
originally assumed.

---

### T1 — the vision field name + the tri-sync guard

**Files:** `apps/lab/services/slot_matcher.py` · `tests/apps/lab/services/test_dob_field_sync.py` (NEW).

**Consumes:** nothing. **Produces:** `DOB_FIELD: Final[str] = "patient_date_of_birth"`.

**Steps**
1. Write `tests/apps/lab/services/test_dob_field_sync.py`:
   ```python
   """Tri-sync guard: the field the matcher reads must be DECLARED in the eye's
   response schema. A field asked for but not declared comes back empty, and the
   DOB insurance silently does not exist (lab-acceptance-queue §8)."""

   from apps.lab.services.slot_matcher import DOB_FIELD
   from libs.models.enums import Surface
   from libs.vision.prompt import LAB_PERCEPTION_PROMPT, perception_schema_for


   def test_the_dob_field_is_declared_in_the_lab_response_schema() -> None:
       schema = perception_schema_for("image/jpeg", surface=Surface.LAB_OPERATOR)
       declared = sorted((schema.properties or {}).keys())
       assert DOB_FIELD in declared, (
           f"{DOB_FIELD} is not in the lab response schema {declared} — a Gemini "
           "response schema is EXHAUSTIVE, so the eye would return nothing for it"
       )


   def test_the_dob_field_is_asked_for_in_the_lab_prompt() -> None:
       assert DOB_FIELD in LAB_PERCEPTION_PROMPT
   ```
2. Run `uv run pytest tests/apps/lab/services/test_dob_field_sync.py -q`.
   **Expect FAIL** — `ImportError: cannot import name 'DOB_FIELD'` (trivially red; the constant
   does not exist yet). The two assertions themselves are already satisfiable, because T0a put
   the field in the schema and T0b put it in the prompt — that is the whole point of folding
   №8 in. If either assertion still fails once the constant lands, T0a/T0b are incomplete and
   the fix belongs THERE, not here.
3. Add to `slot_matcher.py`, beside `MAX_TOKEN_EDITS`:
   ```python
   # The ONE spelling of the printed-birthdate field, imported by the tri-sync
   # guard test. Queue №8 declares it in the eye's strict-core schema; a field
   # asked for but NOT declared comes back empty and the insurance silently does
   # not exist — which is why the guard, not a comment, holds the two together.
   DOB_FIELD: Final[str] = "patient_date_of_birth"
   ```
4. Re-run. **Both tests GREEN** — the tri-sync is closed inside this phase.
5. Commit.

**DoD.** `DOB_FIELD` is importable and equals `"patient_date_of_birth"`; both guard assertions
pass; they reference `perception_schema_for` + `LAB_PERCEPTION_PROMPT` by IMPORT, never by
grepping a path, so a moved constant breaks the test loudly instead of silently passing.

**Risk / rollback.** None — one constant + one new test file. Revert = delete both.

---

### T2 — the verdict, the brain-worded set, the trail field, and every enumeration guard

**Files:** `apps/lab/models/enums.py` · `apps/lab/models/snapshot.py` ·
`apps/lab/features/board/templates.py` · `tests/apps/lab/features/board/test_templates.py` ·
`tests/apps/lab/features/board/test_intake_render.py` ·
`tests/apps/lab/services/test_lab_intake_service.py` · `tests/apps/lab/models/test_enums.py`.

**Consumes:** nothing. **Produces:** `FileVerdict.REJECTED_WRONG_DOB` ·
`BRAIN_WORDED_VERDICTS: Final[frozenset[FileVerdict]]` · `FileTrail.printed_dob: date | None`.

**Steps**
1. Add to `tests/apps/lab/features/board/test_templates.py`:
   ```python
   def test_the_brain_worded_set_is_exactly_the_wrong_dob_verdict() -> None:
       """queue §8 (owner 2026-08-05): the FACT is code's, the SENTENCE is
       Claude's. Widening this set would mute a rejection the code CAN state;
       narrowing it would put a fixed ⛔ string back where the owner removed it."""
       assert BRAIN_WORDED_VERDICTS == frozenset({FileVerdict.REJECTED_WRONG_DOB})


   def test_the_silent_and_brain_worded_sets_never_overlap() -> None:
       assert not (SILENT_VERDICTS & BRAIN_WORDED_VERDICTS)


   @pytest.mark.parametrize("verdict", sorted(BRAIN_WORDED_VERDICTS, key=str))
   def test_a_brain_worded_verdict_has_no_template_line(verdict: FileVerdict) -> None:
       with pytest.raises(KeyError):
           BoardTemplates.status_line(verdict)
   ```
   and add to `tests/apps/lab/models/test_enums.py`:
   ```python
   def test_wrong_dob_verdict_present_and_stable() -> None:
       assert FileVerdict.REJECTED_WRONG_DOB.value == "rejected_wrong_dob"
   ```
2. Run `uv run pytest tests/apps/lab/features/board/test_templates.py
   tests/apps/lab/models/test_enums.py -q`.
   **Expect FAIL:** `ImportError: cannot import name 'BRAIN_WORDED_VERDICTS'` and
   `AttributeError: REJECTED_WRONG_DOB`. Trivially red (new symbols).
3. Implement:
   - `enums.py`, at the END of `FileVerdict` (never reorder shipped members):
     ```python
     # lab-dob-cross-check: the printed name MATCHED her but the birthdate printed
     # on the form is not hers. Its OWN value on purpose — never folded into
     # REJECTED_FOREIGN, which means «another girl's NAME» (owner via queue §8).
     REJECTED_WRONG_DOB = "rejected_wrong_dob"
     ```
   - `snapshot.py`, on `FileTrail` (additive, `database.md` §20):
     ```python
     # lab-dob-cross-check: the birthdate PRINTED on the refused form. Stamped
     # ONLY for REJECTED_WRONG_DOB (the `duplicate_of_*` «named iff verdict»
     # invariant), so a poller repaint can restate the fact with no second read.
     printed_dob: date | None = None
     ```
   - `templates.py`, directly below `SILENT_VERDICTS`:
     ```python
     # queue §8 (owner 2026-08-05): verdicts whose FACT is code's and whose
     # SENTENCE is Claude's. They get NO `_STATUS_LINES` entry — the fixed RU/UZ
     # rejection line the backlog once proposed was WITHDRAWN, emoji included.
     # Read in exactly ONE place, `_post_trail_outcome`, beside the silence rule
     # it sits next to.
     BRAIN_WORDED_VERDICTS: Final[frozenset[FileVerdict]] = frozenset(
         {FileVerdict.REJECTED_WRONG_DOB}
     )
     ```
4. Run `uv run pytest tests/apps/lab -q`. **Expect FAIL in FOUR places** (C14) —
   `test_every_POSTABLE_status_line_is_bold_in_both_languages`,
   `test_file_reply_never_names_a_girl_under_a_non_duplicate_verdict`,
   `test_status_line_has_uz_for_every_POSTABLE_verdict` /
   `..._has_ru_for_every_POSTABLE_verdict`, and
   `test_the_seam_speaks_for_every_postable_verdict`, all with `KeyError:
   <FileVerdict.REJECTED_WRONG_DOB>`.
5. Scope all four to `FileVerdict − SILENT_VERDICTS − BRAIN_WORDED_VERDICTS`, importing
   `BRAIN_WORDED_VERDICTS` alongside `SILENT_VERDICTS` in each file. Keep each one's docstring
   and add one line to it: «a BRAIN-WORDED verdict is spoken by Claude, so it has no template
   line — the KeyError is pinned by `test_a_brain_worded_verdict_has_no_template_line`.»
6. Run `uv run pytest tests/ -q` → PASS. Commit.

**DoD.** `FileVerdict.REJECTED_WRONG_DOB.value == "rejected_wrong_dob"`;
`BRAIN_WORDED_VERDICTS == frozenset({FileVerdict.REJECTED_WRONG_DOB})`;
`SILENT_VERDICTS == frozenset({ACCEPTED, ACCEPTED_STALE})` (unchanged);
`BoardTemplates.status_line(FileVerdict.REJECTED_WRONG_DOB)` raises `KeyError`;
`FileTrail(file_id="f", verdict=…, form_date=None, seen_description="", processed_at=…)
.printed_dob is None`; full suite green.

**Risk / rollback.** A persisted enum value can never be renamed later — the value is fixed
here and pinned by a test. Rollback = revert the commit (no data written yet).

---

### T3 — the mismatch fact + the rulebook gate

**Files:** `apps/lab/services/slotting.py` · `tests/apps/lab/services/test_slotting.py`.

**Consumes:** T2 (`FileVerdict.REJECTED_WRONG_DOB`, `FileTrail.printed_dob`).
**Produces:** `DobMismatch` · `SlottingInput.dob_mismatch` · the gate.

**Steps**
1. Add to `tests/apps/lab/services/test_slotting.py`:
   - `test_a_dob_mismatch_is_rejected_with_its_own_verdict` — build a `SlottingInput` with
     `name_match=True`, `is_form=True`, `in_panel=True`, one decision, and
     `dob_mismatch=DobMismatch(printed=date(1990, 1, 2), passport=date(1989, 11, 12))`;
     assert the verdict is `REJECTED_WRONG_DOB` and NO slot was filled.
   - `test_the_dob_gate_fires_before_not_in_panel` — same input with `in_panel=False` and
     `decisions=[]`; assert `REJECTED_WRONG_DOB`, **not** `NOT_IN_PANEL`.
   - `test_the_dob_gate_fires_before_the_freshness_gate` — same input with a `form_date`
     60 days old; assert `REJECTED_WRONG_DOB`, **not** `REJECTED_OLD`.
   - `test_the_dob_gate_does_not_fire_when_the_name_did_not_match` — `name_match=False` +
     a `dob_mismatch`; assert `REJECTED_FOREIGN` (the name gate stays first — the verdict's
     whole meaning is «the name DID match»).
   - `test_printed_dob_is_stamped_iff_the_verdict_is_wrong_dob` — parametrized over every
     `FileVerdict` the rulebook can return: the trail's `printed_dob` is non-None **iff**
     the verdict is `REJECTED_WRONG_DOB`.
   - a **property** test (`test-quality`, and this module is the property/mutation-tested
     rulebook): `@given(st.dates(), st.dates())` — for any two dates, `apply_slotting` with
     `dob_mismatch` set returns `REJECTED_WRONG_DOB` and appends **exactly one** trail entry.
     This composes with the existing
     `test_apply_slotting_always_appends_exactly_one_trail_entry` invariant.
2. Run → **FAIL** (`ImportError: DobMismatch`; then `TypeError: unexpected keyword
   'dob_mismatch'`). Trivially red (new symbols).
3. Implement in `slotting.py`:
   ```python
   @dataclass(frozen=True, slots=True)
   class DobMismatch:
       """The form printed a full birthdate and it is NOT hers (lab-dob-cross-check
       §4.4). Lives HERE, not in `slot_matcher`, because `SlottingInput` carries it
       and `slot_matcher` already imports THIS module — the other direction is a
       circular import."""

       printed: date
       passport: date
   ```
   on `SlottingInput`, at the END of the field list:
   ```python
   # lab-dob-cross-check §4.4: CODE-derived by the matcher — the printed
   # birthdate differs from her passport one. `apply_slotting` rejects on it
   # right after the name gate: the name MATCHED, which is the whole distinction
   # from REJECTED_FOREIGN.
   dob_mismatch: DobMismatch | None = None
   ```
   `reject()` gains a `printed_dob` keyword threaded into `_with_trail`, stamped ONLY by the
   new gate — mirroring the `duplicate_of` comment's reasoning verbatim in shape:
   ```python
   if inp.dob_mismatch is not None:
       # Order is the verdict's MEANING: after `name_match` (the name matched —
       # the distinction the owner requires) and BEFORE in_panel/freshness (it is
       # another girl's form; whether it is fresh or on her list is irrelevant
       # and would mislabel the refusal).
       return reject(
           FileVerdict.REJECTED_WRONG_DOB,
           printed_dob=inp.dob_mismatch.printed,
       )
   ```
   placed immediately after the `if not inp.name_match:` block.
4. Run `uv run pytest tests/apps/lab/services/test_slotting.py -q` → PASS, then
   `uv run pytest tests/ -q` → PASS. Commit.

**DoD.** With `dob_mismatch=DobMismatch(date(1990,1,2), date(1989,11,12))` and everything else
valid, `apply_slotting` returns `FileVerdict.REJECTED_WRONG_DOB`, the snapshot's slots are
untouched, and the single appended `FileTrail` carries `printed_dob == date(1990, 1, 2)`.
For every other verdict `printed_dob is None`.

**Risk / rollback.** Gate ORDER is the one thing that can be wrong; three ordering tests pin
it. Rollback = revert (the field is defaulted, so old snapshots are unaffected).

---

### T4 [P] — the two repo reads

**Files:** `apps/lab/repositories/lab_repo.py` ·
`tests/apps/lab/repositories/test_lab_repo_dob.py` (NEW).

**Consumes:** nothing. **Produces:**
`async def contact_dob(self, send_id: int) -> date | None` ·
`async def arrived_sibling_names(self, send_id: int) -> list[str]`.

**Steps**
1. Write `tests/apps/lab/repositories/test_lab_repo_dob.py` against the REAL test DB (repo
   tests are integration tests — `testing.md` §11, and this subtree's `conftest.py` already
   provides the pool + cleanup):
   - `contact_dob` returns her date when `contacts.date_of_birth` is set.
   - `contact_dob` returns `None` when the column is NULL.
   - `contact_dob` returns `None` for a send with `contact_id IS NULL` (a pre-1c send).
   - `arrived_sibling_names` returns the passport name of ANOTHER `arrived` send of the SAME
     lab.
   - it EXCLUDES the send itself.
   - it EXCLUDES an `announced` sibling (the owner's ARRIVED-only scope ruling, §2.4).
   - it EXCLUDES a `no_show` / `cancelled` sibling.
   - it EXCLUDES a sibling of a DIFFERENT lab.
   - it DROPS a sibling whose snapshot has no `passport_name`.
2. Run → **FAIL** (`AttributeError`). Trivially red (new methods).
3. Implement, following the module's own plain-SQL-into-`call_bot.contacts` precedent
   (`manager_pseudonym`, `lab_repo.py:365-379`; the no-cross-project-import note at
   `foreign_slotted_contact`, `:389`):
   ```python
   async def contact_dob(self, send_id: int) -> date | None:
       """Her passport birthdate, read FRESH at match time (design §2.1).

       Deliberately NOT copied into the snapshot: a passport DOB corrected by the
       manager mid-send must heal the gate immediately, and the only identity event
       mirrored to the lab today is `contact_reassigned`. NULL contact_id (pre-1c
       send) or an unset column → None, which the matcher reads as «no reference»
       and falls back to today's name-only rule."""
       dob: date | None = await self._pool.fetchval(
           """
           SELECT c.date_of_birth
           FROM call_bot.lab_sends s
           JOIN call_bot.contacts c ON c.id = s.contact_id
           WHERE s.id = $1
           """,
           send_id,
       )
       return dob

   async def arrived_sibling_names(self, send_id: int) -> list[str]:
       """Passport names of OTHER sends of the SAME lab that are `arrived`.

       ARRIVED only — the owner's scope ruling (design §2.4): the mix-up question
       must be answerable («she is here today, arrival pressed»). Covered by
       `idx_lab_sends_lab`; a lab has a handful of live sends."""
       rows = await self._pool.fetch(
           """
           SELECT o.snapshot->>'passport_name' AS passport_name
           FROM call_bot.lab_sends s
           JOIN call_bot.lab_sends o
             ON o.lab_id = s.lab_id AND o.id <> s.id AND o.status = 'arrived'
           WHERE s.id = $1
             AND o.snapshot->>'passport_name' IS NOT NULL
           ORDER BY o.id
           """,
           send_id,
       )
       return [r["passport_name"] for r in rows]
   ```
4. Run → PASS. Full suite. Commit.

**DoD.** Both methods exist with the exact signatures above; all nine cases green against the
real test Postgres. No migration file added. `ORDER BY o.id` makes the belt's «first hit»
deterministic (a matcher test depends on it).

**Risk / rollback.** SQL is read-only. Rollback = revert.

---

### T5 — the matcher's DOB cascade

**Files:** `apps/lab/services/slot_matcher.py` · `tests/apps/lab/services/test_slot_matcher.py`.

**Consumes:** T1 (`DOB_FIELD`), T3 (`DobMismatch`). **Produces:** `match_perception(...,
*, passport_dob: date | None = None)` and the equal / differ / missing cascade.

**Steps**
1. Add to `test_slot_matcher.py` (its `_facts(**extra)` helper already forwards arbitrary keys
   into `structured`, so `_facts(patient_date_of_birth="1989-11-12")` needs no fixture work):
   - `test_a_matching_printed_birthdate_passes_and_sets_no_mismatch`.
   - `test_a_differing_printed_birthdate_sets_the_mismatch_and_empties_the_decisions` —
     assert `verdict.dob_mismatch == DobMismatch(date(1990,1,2), date(1989,11,12))` and
     `verdict.decisions == []`.
   - `test_no_printed_birthdate_behaves_exactly_as_today` — parametrized over `""`,
     an absent key, `"not-a-date"`, `"1989"` (year-only: PROVEN at Plan that
     `_parse_form_date("1989")` is `None`), and `"1989-11-12T00:00:00"` (PROVEN to parse to
     `date(1989,11,12)` — the ISO-with-time form must be treated as a DATE, not as garbage).
   - `test_no_passport_birthdate_falls_back_to_the_name_rule` — `passport_dob=None` with a
     printed date → no mismatch.
   - `test_the_old_three_argument_call_is_still_valid` — `match_perception(facts, snap,
     "document")` with no keywords.
   - `test_the_video_arm_ignores_the_birthdate` — a video with a differing printed date still
     returns the `uzi_video` `SlottingInput`.
   - `test_a_failed_name_gate_is_never_rescued_by_a_matching_birthdate` (design §7).
2. Run → **FAIL** (`TypeError: unexpected keyword argument 'passport_dob'`).
3. Implement. Signature:
   ```python
   def match_perception(
       facts: DocumentFacts,
       snapshot: LabSnapshot,
       file_kind: FileKind,
       *,
       passport_dob: date | None = None,
   ) -> MatchVerdict:
   ```
   After `_name_escalation` returns None and BEFORE the panel loop:
   ```python
   printed_dob = _parse_form_date(_str(_facts_field(facts, DOB_FIELD)))
   dob_mismatch: DobMismatch | None = None
   if printed_dob is not None and passport_dob is not None:
       # EXACT equality (design §2.3). Linkage tools grade DOB tolerantly because
       # their job is to FIND the same person; ours is the inverse — to refuse a
       # DIFFERENT person whose name is already near-identical, and a tolerant
       # compare would re-open exactly the gap this belt closes.
       if printed_dob != passport_dob:
           dob_mismatch = DobMismatch(printed=printed_dob, passport=passport_dob)
   ```
   When `dob_mismatch is not None`, return the `SlottingInput` immediately with
   `decisions=[]`, `in_panel=False`, `dob_mismatch=dob_mismatch` and the same
   `seen_description` / `form_date` the normal path builds — the rulebook rejects before any
   slot claim matters. Otherwise fall through to the panel loop unchanged.
   Extend the module docstring's «Pure» paragraph: the reference birthdate is a PARAMETER;
   this module still reads no repo and no clock.
4. Run → PASS. Full suite. Commit.

**DoD.** `match_perception(_facts(patient_date_of_birth="1990-01-02"), snap, "document",
passport_dob=date(1989, 11, 12))` returns a `SlottingInput` whose `dob_mismatch` is
`DobMismatch(date(1990,1,2), date(1989,11,12))` and whose `decisions` is `[]`. With
`patient_date_of_birth="1989-11-12"` it returns the ordinary filled `SlottingInput` with
`dob_mismatch is None`. Every pre-existing `match_perception` test still passes untouched.

**Risk / rollback.** ~1 % of genuinely-hers dated forms carry a DOB discrepancy (Lombardy
1.2 %; day component 0.81 %) — an OWNER-ACCEPTED visible false rejection, not a bug. Rollback
= revert; the parameter is defaulted so callers are unaffected.

---

### T6 — the sibling belt in the matcher + the snapshot's cleared mark

**Files:** `apps/lab/services/slot_matcher.py` · `apps/lab/models/snapshot.py` ·
`tests/apps/lab/services/test_slot_matcher.py` ·
`tests/apps/lab/models/test_snapshot.py` (+ `test_snapshot_merge.py` for the carry-forward reset).

**Consumes:** T5. **Produces:** `match_perception(..., *, arrived_sibling_names: Sequence[str]
= (), disarm_sibling_belt: bool = False)` · `LabSnapshot.mixup_cleared_names: tuple[str, ...]`.

**Steps**
1. Tests in `test_slot_matcher.py`:
   - `test_an_undated_form_whose_name_also_fits_an_arrived_sibling_escalates` — assert
     `Escalation(DISPUTED_MATCH, …)` whose `detail` names the sibling.
   - `test_the_belt_is_quiet_when_no_sibling_name_fits`.
   - `test_the_belt_is_skipped_when_the_birthdate_already_separated_them` — a MATCHING
     printed date + a matching sibling → the ordinary filled `SlottingInput`, no escalation
     (the date already did the separating; escalating would be a false alarm on a name typo).
   - `test_the_belt_is_skipped_when_the_birthdate_differed` — a DIFFERING date + a matching
     sibling → the `dob_mismatch` `SlottingInput`, not an escalation (the code DECIDED).
   - `test_the_belt_uses_the_same_name_gate_as_the_file_itself` — a sibling one edit away
     arms the belt; a sibling two edits away does not. This is what makes the belt and the
     gate incapable of disagreeing about what «matches».
   - `test_a_sibling_already_cleared_by_the_mixup_answer_does_not_re_arm_the_belt` —
     `snapshot.mixup_cleared_names = ("Enderbayeva Muslima",)`.
   - `test_a_new_sibling_not_covered_by_the_answer_re_arms_the_belt_once`.
   - `test_disarm_sibling_belt_skips_the_belt_but_not_the_dob_gate` — `disarm=True` with a
     DIFFERING printed date still returns the `dob_mismatch` input.
   - `test_the_first_matching_sibling_wins_deterministically` (two matching siblings → the
     first in the given order, matching `arrived_sibling_names`' `ORDER BY o.id`).
2. Tests in `tests/apps/lab/models/test_snapshot.py` /
   `tests/apps/lab/models/test_snapshot_merge.py`:
   - `test_mixup_cleared_names_defaults_to_empty_on_a_legacy_snapshot` —
     `LabSnapshot.model_validate({...without the key...}).mixup_cleared_names == ()`.
   - `test_carried_forward_snapshot_resets_the_mixup_mark` — a previous round with a
     non-empty mark carries forward to `()` (round-scoped bookkeeping, per the reset list's
     own standing comment).
3. Run → **FAIL** (`TypeError: unexpected keyword 'arrived_sibling_names'`;
   `AttributeError: mixup_cleared_names`).
4. Implement:
   - `snapshot.py`, on `LabSnapshot` (additive, `database.md` §20):
     ```python
     # lab-dob-cross-check §4.6a: the ARRIVED sibling names a «no mix-up» answer
     # already covered, so a later file of the same pack passes the belt without
     # asking again. ROUND-scoped bookkeeping — it is reset in
     # `carried_forward_snapshot` below, beside trail/collected.
     mixup_cleared_names: tuple[str, ...] = ()
     ```
     and `"mixup_cleared_names": ()` joins the `carried_forward_snapshot` reset dict.
   - `slot_matcher.py`, in the «either side missing» arm, after the DOB cascade:
     ```python
     if not disarm_sibling_belt:
         cleared = {_normalize(n) for n in snapshot.mixup_cleared_names}
         for name in arrived_sibling_names:
             if _normalize(name) in cleared:
                 continue
             if _name_escalation(printed_name, _tokens(name)) is None:
                 # Re-running the SAME gate the file just passed is what makes the
                 # belt and the gate incapable of disagreeing about «matches».
                 return Escalation(
                     EscalationReason.DISPUTED_MATCH,
                     f"printed_name={printed_name!r} also matches arrived "
                     f"sibling {name!r} (same lab, arrival pressed)",
                 )
     ```
     guarded so it runs ONLY when `printed_dob is None or passport_dob is None`.
5. Run → PASS. Full suite. Commit.

**DoD.** An undated form printing «Endirbayeva Muslima» for a girl whose passport is
«Endirbayeva Muslima», with `arrived_sibling_names=["Enderbayeva Muslima"]`, returns
`Escalation(DISPUTED_MATCH, "printed_name='Endirbayeva Muslima' also matches arrived sibling
'Enderbayeva Muslima' (same lab, arrival pressed)")`. The same call with
`mixup_cleared_names=("Enderbayeva Muslima",)` or `disarm_sibling_belt=True` returns a
`SlottingInput`. `carried_forward_snapshot(...).mixup_cleared_names == ()`.

**Risk / rollback.** The belt only ever ESCALATES — its worst failure is an extra question,
never a wrong fill. Rollback = revert; both parameters are defaulted.

---

### T7 — intake wiring: the two reads, the two parameters, the payload, the log

**Files:** `apps/lab/services/lab_intake_service.py` ·
`tests/apps/lab/services/test_lab_intake_service.py`.

**Consumes:** T4, T5, T6. **Produces:** `intake_file(..., disarm_sibling_belt: bool = False)`
threaded to the matcher; the `ANALYSIS_REJECTED` payload's two dates; `lab_dob_mismatch`.

**Steps**
1. Tests (mock-server harness, `make_intake_service`):
   - `test_the_matcher_receives_her_fresh_passport_dob` — stub
     `repo.contact_dob`/`arrived_sibling_names`, assert `match_perception` was called with
     the values (patch the module's `match_perception` and read the kwargs).
   - `test_a_video_file_skips_both_reads` — assert `contact_dob` was NOT awaited.
   - `test_a_dob_mismatch_writes_the_trail_and_the_rejection_event` — assert one `FileTrail`
     with `verdict=REJECTED_WRONG_DOB` and `printed_dob` set, and one `ANALYSIS_REJECTED`
     `lab_events` row whose payload carries `printed_dob`/`passport_dob` as ISO strings.
   - `test_the_mismatch_is_logged_once_with_both_dates` — `structlog.testing.capture_logs`,
     assert one `lab_dob_mismatch` INFO carrying `send_id`, `file_id`, `printed`, `passport`.
   - `test_disarm_sibling_belt_reaches_the_matcher`.
2. Run → **FAIL** (`contact_dob` never awaited / no `printed_dob` in the payload).
3. Implement:
   - `_match_and_record` gains `disarm_sibling_belt: bool = False`; before
     `match_perception`, for non-video files only:
     ```python
     passport_dob = None
     siblings: Sequence[str] = ()
     if ctx.file_kind != "video":
         # Two indexed point queries. NOT cached and NOT denormalized: the fresh
         # read is the whole self-heal (design §2.1), and a video prints nothing.
         passport_dob = await self._repo.contact_dob(ctx.send_id)
         siblings = await self._repo.arrived_sibling_names(ctx.send_id)
     ```
   - the call becomes `match_perception(facts, snapshot, ctx.file_kind,
     passport_dob=passport_dob, arrived_sibling_names=siblings,
     disarm_sibling_belt=disarm_sibling_belt)`.
   - `intake_file` gains `disarm_sibling_belt: bool = False` (it already carries
     `# noqa: PLR0913`) and threads it into `_match_and_record`.
   - `record()`'s rejection branch, inside the existing `else:` that builds `payload`:
     ```python
     if inp.dob_mismatch is not None:
         payload["printed_dob"] = inp.dob_mismatch.printed.isoformat()
         payload["passport_dob"] = inp.dob_mismatch.passport.isoformat()
     ```
   - after the `lab_analysis_recorded` line in `record()`:
     ```python
     if inp.dob_mismatch is not None:
         logger.info(
             "lab_dob_mismatch",
             send_id=send_id,
             file_id=inp.file_id,
             printed=inp.dob_mismatch.printed.isoformat(),
             passport=inp.dob_mismatch.passport.isoformat(),
         )
     ```
4. Run → PASS. Full suite. Commit.

**DoD.** For a mismatching form: exactly one `ANALYSIS_REJECTED` row with
`payload->>'verdict' = 'rejected_wrong_dob'`, `payload->>'printed_dob' = '1990-01-02'`,
`payload->>'passport_dob' = '1989-11-12'`; one `lab_dob_mismatch` INFO line; the snapshot's
slots untouched. For a video: `contact_dob` and `arrived_sibling_names` are never awaited.

**Risk / rollback.** Two extra queries per non-video file. Bounded and indexed. Rollback =
revert; the matcher's parameters are defaulted, so the matcher keeps working.

---

### T8 — the sibling stash entry + one question per pack

**Files:** `libs/flows/observer_proposals.py` · `apps/lab/services/lab_intake_service.py` ·
`tests/libs/flows/test_observer_proposals.py` ·
`tests/apps/lab/services/test_lab_intake_service.py`.

**Consumes:** T6, T7. **Produces:** `PendingGlanceFile.sibling_names` and the once-per-pack
suppression.

**Steps**
1. Tests in `tests/libs/flows/test_observer_proposals.py`:
   - `test_pending_glance_file_round_trips_its_sibling_names`.
   - `test_a_legacy_four_key_stash_entry_parses_with_no_sibling_names`.
   - `test_a_malformed_sibling_names_value_parses_as_empty` (a string, an int, a list with
     non-strings).
2. Tests in `test_lab_intake_service.py`:
   - `test_the_first_sibling_ambiguous_file_asks_and_stashes_its_sibling_names`.
   - `test_a_second_sibling_ambiguous_file_of_the_same_send_joins_the_stash_silently` —
     assert the conductor received exactly ONE line and the stash holds TWO entries, and that
     `lab_sibling_question_deduplicated` was logged.
   - `test_a_non_sibling_escalation_still_asks_while_a_sibling_question_hangs` — an
     `unknown_whose` file forks normally (the dedup is scoped to the belt's own entries).
   - `test_the_dedup_is_scoped_to_this_send` — a hanging question on send A does not mute
     send B (their topics, and therefore their FSM keys, differ).
3. Run → **FAIL** (`TypeError: unexpected keyword 'sibling_names'`; two conductor lines).
4. Implement:
   - `PendingGlanceFile` gains `sibling_names: tuple[str, ...] = ()`; `dump()` returns
     `dict[str, object]` with `"sibling_names": list(self.sibling_names)`; `parse` keeps the
     four str keys strict and reads the 5th defensively (a non-list, or a list with
     non-strings, yields `()` — never a crash). Comment it as the belt's discriminator.
   - `lab_intake_service`: a private `_read_pending_files(group_id, thread_id) ->
     list[PendingGlanceFile]` mirroring `_stash_pending_file`'s FSM key exactly (extract the
     `FSMContext` construction into one `_topic_state(group_id, thread_id)` helper so the two
     can never drift — the key is `StorageKey(bot_id=self._bot.id, chat_id=group_id,
     user_id=group_id, thread_id=thread_id)`).
   - `_fork_exception` gains `sibling_names: Sequence[str] = ()`. When non-empty and the
     stash already holds an entry with a non-empty `sibling_names`, it stashes the new entry
     and returns True WITHOUT submitting a conductor line, logging
     `lab_sibling_question_deduplicated`. Otherwise it behaves exactly as today and stashes
     with `sibling_names` filled, logging `lab_sibling_belt_armed`.
     **The deduplicated branch MUST still `mark_done(ctx.queue_id)`**, exactly as the normal
     fork does. Without it the second file's journal row stays `processing`, the poller
     reclaims it at its crash deadline, finds no trail, re-runs the whole intake — and asks a
     SECOND question for a pack the worker has already been asked about. A test asserts the
     row is `done` on the deduplicated path.
   - `_match_and_record` passes the matcher's sibling list through when the escalation is the
     belt's (detail contains `also matches arrived sibling`) — no: pass it explicitly by
     having the matcher's belt escalation be recognisable. **Concretely:** `_match_and_record`
     already holds `siblings`; it passes `sibling_names=tuple(siblings)` to `_fork_exception`
     ONLY when `verdict.reason is EscalationReason.DISPUTED_MATCH and
     "arrived sibling" in verdict.detail`. Record in a comment that the detail substring is a
     CODE-to-CODE contract inside one module pair, pinned by
     `test_the_belt_escalation_detail_is_the_one_the_service_keys_on` (T6's detail string and
     this check asserted together in one test, so a reword breaks loudly).
5. Run → PASS. Full suite. Commit.
6. **Size check:** `wc -l libs/flows/observer_proposals.py` ≤ 1000 (was 954).

**DoD.** Two sibling-ambiguous files dropped in one pack produce exactly ONE conductor
submission and TWO stash entries, each carrying the same `sibling_names`. A legacy 4-key stash
dict parses to `sibling_names == ()`. `libs/flows/observer_proposals.py` is under 1000 lines.

**Risk / rollback.** The detail-substring contract is the fragile part — it is pinned by a
test that asserts BOTH sides in one place. Rollback = revert.

---

### T9 — the brain-worded reply seam

**Files:** `apps/lab/services/lab_intake_service.py` ·
`apps/lab/services/intake_queue_poller.py` ·
`tests/apps/lab/services/test_lab_intake_service.py` ·
`tests/apps/lab/services/test_intake_poller.py`.

**Consumes:** T2, T7. **Produces:** `_post_trail_outcome(trail, *, ctx)` with its third
branch, `_fork_wrong_dob`, and `repaint_from_trail(..., file_kind)`.

**Steps**
1. Tests:
   - `test_a_wrong_dob_trail_forks_a_statement_and_posts_no_template_reply` — assert the
     conductor received a line matching
     `r"^\[file f\d+\] analysis_form \[wrong_dob: printed=\d{4}-\d{2}-\d{2} passport=\d{4}-\d{2}-\d{2}\]"`,
     that `_post_trail_outcome` returned `None`, and that `bot.send_message` was NOT awaited.
   - `test_the_wrong_dob_marker_carries_the_files_row_id_and_the_source_message_anchor` —
     the submitted `TopicLine` has `message_id == ctx.source_message_id`.
   - `test_the_wrong_dob_fork_reads_the_passport_date_fresh_at_fork_time` — `contact_dob`
     awaited again at fork time; a DIFFERENT value than at match time appears in the marker
     (this is the self-heal §2.1 buys).
   - `test_no_conductor_wired_logs_a_warning_and_leaves_the_file_recorded` — assert
     `lab_wrong_dob_no_conductor` at WARNING, the trail row still present, the queue row
     marked done, and NO park/re-due (the deliberate difference from `_fork_exception`).
   - `test_the_queue_row_is_marked_done_and_no_reply_id_is_persisted` —
     `set_queue_reply` NOT awaited (the fork returns no message id).
   - `test_the_repaint_restates_a_wrong_dob_fact_from_the_trail` — the poller path re-forks
     using `trail.printed_dob`, with no second vision read
     (`svc._prefetcher.claim.assert_not_awaited()`).
   - all three existing `_post_trail_outcome` test call sites updated to the `ctx=` form.
2. Run → **FAIL** (`TypeError: unexpected keyword 'ctx'`).
3. Implement:
   - `_post_trail_outcome(self, trail: FileTrail, *, ctx: _FileCtx) -> int | None`. Its
     branches, in order: SILENT (unchanged) → **brain-worded** → template reply (unchanged).
     The brain-worded branch calls `await self._fork_wrong_dob(ctx, trail)` and returns None.
     Keep the docstring's «the silence rule lives HERE» paragraph and extend it: «and so does
     the brain-worded rule — for the same reason, and pinned by the same source drift-lock.»
   - `_fork_wrong_dob(self, ctx: _FileCtx, trail: FileTrail) -> None`:
     * `self._conductor is None` → `logger.warning("lab_wrong_dob_no_conductor", …)`; return.
       (Deliberately NOT `_fork_exception`'s park-and-page: that protects an UNDECIDED file,
       and this one is already recorded — only the sentence is missing. State this in a
       comment.)
     * `record_id` from `await self._files.by_telegram_file_id(trail.file_id)` (`None` →
       `file_marker_line(None, …)` degrades to `[file] unclassified`, the shipped behaviour).
     * `passport = await self._repo.contact_dob(ctx.send_id)` — FRESH at fork time.
     * marker: `f"{file_marker_line(record_id, FileCategory.ANALYSIS_FORM)} "
       f"[wrong_dob: printed={printed} passport={passport}] {trail.seen_description}".rstrip()`
       where `printed` is `trail.printed_dob.isoformat()` and `passport` is
       `passport.isoformat()` when known, else `"?"`.
     * submit one `TopicLine` exactly as `_fork_exception` does (`message_id=
       ctx.source_message_id or 0`, `from_id=ctx.operator_id`, `surface=
       Surface.LAB_OPERATOR.value`, `file_id`, `file_kind`), then
       `logger.info("lab_wrong_dob_forked", …)`.
     * **No `_stash_pending_file` call** — nothing is pending; the code DECIDED (design §4.5).
   - `_finalize_recorded` / `_reuse_known_file` pass `ctx=ctx`.
   - `repaint_from_trail` gains `file_kind: FileKind` (7 non-self params, under the cap),
     builds `_FileCtx(send_id=…, file_id=file_id, file_kind=file_kind, group_id=…,
     thread_id=…, operator_id=…, source_message_id=None, queue_id=None, queue_row_id=None)`
     and passes `ctx=`. The `source_message_id=None` is TODAY's behaviour, preserved on
     purpose (C7) — say so in a comment.
   - `intake_queue_poller._poll_one_row` passes `file_kind=row.file_kind`.
4. Run → PASS. Full suite. Commit.

**DoD.** A wrong-dob file: exactly one conductor submission whose text matches the marker
regex above; zero `bot.send_message` calls for that file; the queue row `done`; both cards
synced (the shared `_sync_card` path is unchanged). With no conductor: one
`lab_wrong_dob_no_conductor` WARNING, the file still recorded, `mark_done` still called,
`redue` NOT called.

**Risk / rollback.** Touching the ONE outcome seam is the highest-blast change in the phase —
which is exactly why every one of its six call sites is enumerated above and the existing
source drift-lock stays green. Rollback = revert the commit; nothing is persisted differently.

---

### T10 — the known-file reuse exclusion

**Files:** `apps/lab/services/lab_intake_service.py` ·
`tests/apps/lab/services/test_lab_intake_service.py`.

**Consumes:** T9. **Produces:** `_find_reusable_trail` skips brain-worded entries.

**Steps**
1. Test `test_a_wrong_dob_trail_is_never_reused_for_a_byte_identical_resend` — record a
   wrong-dob trail, then re-send the same `content_hash` under a new telegram id; assert the
   matcher ran (`svc._prefetcher.claim` awaited) rather than the stored verdict being copied.
2. Test `test_an_ordinary_rejection_is_still_reused` — a `NOT_IN_PANEL` trail still short-cuts
   (the exclusion is narrow).
3. Run → **FAIL** (the wrong-dob trail is reused, no second read).
4. Implement — inside `_find_reusable_trail`, in the `for entry in reversed(...)` loop:
   ```python
   if entry.verdict in BRAIN_WORDED_VERDICTS:
       # The stored outcome can be STALE: her passport DOB may have been corrected
       # since (the exact self-heal design §2.1 buys), and copying the old
       # rejection would re-reject a now-valid form forever. One paid read is the
       # price of correctness here.
       continue
   ```
   **Here, not in `_reuse_known_file`** — the copy-the-verdict logic there must never see a
   wrong-dob row (design §5.3).
5. Run → PASS. Full suite. Commit.

**DoD.** A byte-identical re-send of a wrong-dob-refused file re-enters the matcher (one paid
read) instead of copying the verdict; a byte-identical re-send of a `NOT_IN_PANEL` file still
short-cuts.

**Why a SECOND read of `BRAIN_WORDED_VERDICTS` in this file is correct, and not the defect the
silence drift-lock forbids.** `_post_trail_outcome` asks «should this file SPEAK»;
`_find_reusable_trail` asks «may this stored outcome be COPIED». Two different questions over
the same set — exactly the distinction the shipped code already draws between
`SILENT_VERDICTS` and `_ACCEPT_VERDICTS`, and which
`test_the_silence_rule_lives_in_exactly_one_production_file` pins in its own last two
assertions. That test counts occurrences of the literal `SILENT_VERDICTS` in the service body
(the import block is stripped by its `split("\nlogger = ")`), so this task does not move its
count and it must stay green UNEDITED. Verify that, do not relax it.

**Risk / rollback.** Costs one extra paid read on a rare path. Rollback = revert.

---

### T11 — the `mixup_answer` seam in libs

**Files:** `libs/flows/observer_proposals.py` · `tests/libs/flows/test_observer_proposals.py`.

**Consumes:** nothing beyond T8's edit to the same file. **Produces:**
`FateHookSeams.mixup_answer` + the hook dispatch.

**Steps**
1. Tests (modelled on the shipped `test_fate_hook_builds_relay_out_payload_with_stash`):
   - `test_the_hook_dispatches_a_mixup_answer_to_its_seam` — a non-confirm `ReplyPosted`
     carrying `'{"kind": "mixup_answer", "file": "f42", "mixed_up": false}'`; assert the seam
     received the parsed dict.
   - `test_the_hook_ignores_a_facts_line_of_another_kind` — `relay_out` does not reach the
     seam.
   - `test_the_hook_still_writes_its_fate_row_when_a_mixup_answer_is_present` — the CLARIFY
     row is inserted as usual.
   - `test_the_doctor_surface_is_unaffected` — `FateHookSeams()` with no `mixup_answer` and a
     `mixup_answer` facts line → no crash, row still written.
2. Run → **FAIL** (`TypeError: unexpected keyword 'mixup_answer'`).
3. Implement:
   - on `FateHookSeams`, after `pending_files`:
     ```python
     # lab-dob-cross-check §4.6a: the worker's own-words answer to the ONE mix-up
     # question, arriving as a whole-line `[[FACTS: {"kind": "mixup_answer", …}]]`.
     # The CALLBACK owns its errors (the `strip_keyboard` contract). Lab-only;
     # None elsewhere, so the doctor surface is byte-identical.
     mixup_answer: Callable[[dict[str, Any]], Awaitable[None]] | None = None
     ```
   - in `hook`, immediately after `facts` is parsed and BEFORE `is_decision`:
     ```python
     if seams.mixup_answer is not None and facts.get("kind") == "mixup_answer":
         # BEFORE the fate row on purpose: the human's answer must be acted on
         # even if the analytics insert later fails.
         await seams.mixup_answer(facts)
     ```
4. Run → PASS. Full suite. Commit.
5. **Size check:** `wc -l libs/flows/observer_proposals.py` ≤ 1000.

**DoD.** A non-confirm reply carrying a `mixup_answer` FACTS line invokes the seam with the
parsed dict AND still inserts its CLARIFY row. With `mixup_answer=None` the behaviour is
byte-identical to today. File under 1000 lines.

**Risk / rollback.** Shared libs file — the doctor test suite is the regression net, and the
default-None keeps it inert there. Rollback = revert.

---

### T12 — the answer round: resolve, disarm, re-run

**Files:** `apps/lab/services/lab_intake_service.py` ·
`apps/lab/features/board/intake_batch.py` · `apps/lab/services/intake_queue_poller.py` ·
`apps/lab/features/dialog/runner.py` · tests in
`tests/apps/lab/services/test_lab_intake_service.py`,
`tests/apps/lab/features/board/test_intake_batch.py`,
`tests/apps/lab/features/dialog/test_lab_dialog.py`.

**Consumes:** T8, T11. **Produces:** `LabIntakeService.resolve_mixup_answer` ·
`intake_batch.resubmit_disarmed` · `MIME_BY_KIND` · the runner's seam wiring ·
`sibling_belt_disarmed` in the `ANALYSIS_SLOTTED` payload.

**Interfaces**
```python
@dataclass(frozen=True, slots=True)
class MixupOutcome:
    """What the worker's answer settled. `files` is empty on «mixed up» — nothing
    is counted — and on a refused (unmatched) line."""

    mixed_up: bool
    files: tuple[tuple[str, FileKind], ...] = ()


# LabIntakeService
async def resolve_mixup_answer(
    self, *, send_id: int, group_id: int, thread_id: int, facts: dict[str, Any]
) -> MixupOutcome: ...


# intake_batch
def resubmit_disarmed(
    intake: LabIntakeService,
    *,
    send_id: int,
    group_id: int,
    thread_id: int,
    operator_id: int,
    files: Sequence[tuple[str, FileKind]],
) -> None: ...
```

**Steps**
1. Tests:
   - `test_a_no_mixup_answer_returns_every_stashed_belt_file_and_clears_them`.
   - `test_a_no_mixup_answer_writes_the_cleared_sibling_names_to_the_snapshot`.
   - `test_a_mixed_up_answer_clears_the_stash_and_returns_nothing` — assert NO snapshot mark
     is written and no file is re-run.
   - `test_a_facts_line_naming_no_stashed_file_is_refused_and_logged` — assert
     `lab_mixup_answer_unmatched` at WARNING and `MixupOutcome(mixed_up=False, files=())`.
   - `test_only_the_belt_entries_are_taken` — an `unknown_whose` entry with empty
     `sibling_names` survives the clear.
   - `test_a_malformed_mixed_up_value_is_refused` — `"mixed_up": "yes"` (a string) → refused
     + `lab_mixup_answer_unmatched`; only a real `bool` counts. `isinstance(v, bool)`, so an
     `int` 1 is refused too.
   - `test_resubmit_disarmed_runs_each_file_through_intake_file_with_the_belt_off` —
     assert `intake_file` awaited once per file with `disarm_sibling_belt=True` and the
     `MIME_BY_KIND` mime; drain with `drain_pending_batch_intake`.
   - `test_resubmit_disarmed_serializes_against_a_concurrent_pack_on_the_same_send`.
   - `test_a_disarmed_run_still_honours_the_dob_gate` (end to end through `intake_file`).
   - `test_a_disarmed_accepted_file_records_sibling_belt_disarmed_in_its_event_payload`.
   - `test_the_runner_wires_the_mixup_seam` (dialog test): build the runner's observer seam
     and assert `FateHookSeams.mixup_answer is not None`.
2. Run → **FAIL** (`AttributeError: resolve_mixup_answer`).
3. Implement:
   - `intake_queue_poller`: rename `_MIME_BY_KIND` → `MIME_BY_KIND` (public — it now has a
     second consumer) and update its one internal use. No other reference exists (grepped).
   - `LabIntakeService.resolve_mixup_answer`: read the stash via T8's `_read_pending_files`;
     select entries with non-empty `sibling_names`; if none, or if the `file` token does not
     appear as `f"[file {token}]"` in any selected entry's marker, log
     `lab_mixup_answer_unmatched` (WARNING) and return `MixupOutcome(mixed_up=False)`; else
     remove the selected entries from `pending_files` (leaving every other entry untouched),
     and on `mixed_up is False` write `mixup_cleared_names` onto the snapshot via
     `apply_to_snapshot` (union with what is already there, deduped, order-stable) and return
     the files; on `mixed_up is True` return `MixupOutcome(mixed_up=True)`. Log
     `lab_mixup_answer_received` with `send_id`, `mixed_up`, `files`.
   - `intake_batch.resubmit_disarmed`: `_spawn` one coroutine that takes `_lock(send_id)`,
     calls `force_uz()`, and awaits `intake.intake_file(...)` per file **sequentially**, with
     `mime=MIME_BY_KIND.get(kind, "application/octet-stream")`, `source_message_id=None`,
     `disarm_sibling_belt=True`. Docstring: the second entry into this collector — a human's
     word, not a new arrival, but the same per-send serialization and the same supervised
     task set, so it can never race a pack.
   - `record()`: when `verdict in _ACCEPT_VERDICTS` and the run was disarmed, the
     `ANALYSIS_SLOTTED` payload gains `"sibling_belt_disarmed": True`. Thread the flag as a
     `record(..., sibling_belt_disarmed: bool = False)` keyword from `_match_and_record`
     (`record` goes 6 → 7 non-self params, under the cap).
   - `runner._lab_observer_seam`: resolve `LabIntakeService` from `request` (the whole turn
     runs inside the runner's `async with container() as request`, so the closure is safe —
     `run_topic_turn` is AWAITED at `runner.py:479`), and wire
     ```python
     async def _mixup_answer(facts: dict[str, Any]) -> None:
         # The seam owns its errors (the `strip_keyboard` contract): a failure here
         # must never un-post the reply the room can already read.
         try:
             outcome = await intake.resolve_mixup_answer(
                 send_id=int(data["send_id"]),
                 group_id=key.chat_id,
                 thread_id=key.thread_id,
                 facts=facts,
             )
             if outcome.files:
                 resubmit_disarmed(
                     intake,
                     send_id=int(data["send_id"]),
                     group_id=key.chat_id,
                     thread_id=key.thread_id,
                     operator_id=lines[-1].from_id,
                     files=outcome.files,
                 )
         except Exception:
             logger.exception("lab_mixup_answer_failed", send_id=data.get("send_id"))
     ```
     into `FateHookSeams(strip_keyboard=…, pending_files=…, mixup_answer=_mixup_answer)`.
     Guard the whole seam on `data.get("send_id")` being present (General has none).
4. Run → PASS. Full suite. Commit.

**DoD.** A `[[FACTS: {"kind": "mixup_answer", "file": "f42", "mixed_up": false}]]` reply on a
topic with two stashed belt files: both re-enter `intake_file` with
`disarm_sibling_belt=True`, both are accepted and slotted, each `ANALYSIS_SLOTTED` payload
carries `"sibling_belt_disarmed": true`, the stash is empty of belt entries, the snapshot's
`mixup_cleared_names` holds both sibling names, and NO template reply was posted. With
`"mixed_up": true`: the stash is cleared, no slot filled, no event written. With a `file`
token no stash entry carries: one `lab_mixup_answer_unmatched` WARNING and nothing else.

**Risk / rollback.** Worst case the belt fails OPEN to today's behaviour for one file (design
§5.11) — never worse than shipping no belt. Rollback = revert; the seam defaults to None.

---

### T13 [P] — the brain delta

**Files:** `ai/surfaces/lab-operator/CLAUDE.md` ·
`tests/apps/lab/test_lab_operator_brain_drift.py`.

> **MODEL NOTE (C15).** This task authors brain wording that lands in the file VERBATIM. Per
> `.claude/rules/agent-models.md` that row runs on **Fable + ultracode** and WINS over the
> Plan/Execute row. The Execute session compares its model against that table at session start
> and tells the owner in ONE line before working; the owner decides. The `wrong_dob` case
> below is already owner-drafted in design §4.6 and is copied verbatim either way — only the
> `disputed_match` sibling flavour and the `mixup_answer` grammar are newly authored.

**Steps**
1. Add to `tests/apps/lab/test_lab_operator_brain_drift.py`:
   ```python
   def test_the_wrong_dob_case_and_its_marker_grammar_are_taught() -> None:
       """lab-dob-cross-check §4.6: the code writes `wrong_dob` into the file's
       marker and the brain must answer THAT case — a STATEMENT, not a question.
       `wrong_dob` is deliberately NOT an `EscalationReason` member (the code
       decided; nothing is pending), so this pin is what ties the two together."""
       brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
       for token in ("wrong_dob", "printed=", "passport="):
           assert token in brain


   def test_the_mixup_answer_facts_grammar_is_taught() -> None:
       brain = Path("ai/surfaces/lab-operator/CLAUDE.md").read_text()
       for token in ('"kind": "mixup_answer"', '"mixed_up"', '"file"'):
           assert token in brain
   ```
2. Run → **FAIL**.
3. Edit the brain:
   - the «What arrived → what to do» file-marker case list gains the FIFTH case, copied
     VERBATIM from design §4.6 (the `wrong_dob` bullet).
   - the `disputed_match` case gains its SIBLING flavour: when the marker's detail names an
     arrived sibling, ask ONE simple thing — did you mix the forms up, two girls with
     similar names are collecting today — and when the answer arrives emit the
     `mixup_answer` facts line. No button, no confirm; «mixed up» → the file is not counted.
     The owner-approved sample shape (§4.6, non-normative) may be used as the example.
   - the «Files as markers» section gains the statement flavour of the marker grammar
     (`[wrong_dob: printed=… passport=…]`).
   - the `mixup_answer` line is spelled exactly:
     `[[FACTS: {"kind": "mixup_answer", "file": "f<id>", "mixed_up": true|false}]]`.
   - **Privacy (design §5.7):** the brain names the PRINTED date, never her passport date,
     unless the room asks.
4. Run → PASS. Full suite. Commit.

**DoD.** Both new drift-lock tests green; `test_the_four_escalation_reasons_are_byte_identical_
to_the_enum` still green (no enum member added); no `_STATUS_LINES` entry anywhere.

**Risk / rollback.** Brain wording is prose — the drift-locks pin only the interface TOKENS,
which is the correct boundary. Rollback = revert.

---

### T14 — knowledge sync (MANDATORY, `process.md` knowledge-sync gate)

**Files:** `docs/system/apps/lab/intake.md` · `docs/system/apps/lab/logging-events.md` ·
`.claude/skills/dry/cards-lab.md`.

**Template invocations — enumerated, not «sync the docs»:**
- `docs/system/apps/lab/intake.md` → **`harden-skill` → `spec-template.md`**. Read the
  template IN FULL and run its self-review gate. Update §2 «The matcher's rules»: insert rule
  **3a** (the DOB cascade: equal → hers and the belt is skipped; differ → the mismatch fact;
  absent/unparseable → today's name-only rule) and rule **3b** (the ARRIVED-sibling belt, its
  once-per-pack question and the disarmed re-run). Add `REJECTED_WRONG_DOB` to the verdict
  list WITH its brain-worded reply path, and note `DISPUTED_MATCH`'s new sibling source in the
  escalation enumeration. Note in §3 that `intake_file` gained `disarm_sibling_belt`.
- `docs/system/apps/lab/logging-events.md` → same template. One row per new event:
  `lab_dob_mismatch` · `lab_sibling_belt_armed` · `lab_sibling_question_deduplicated` ·
  `lab_mixup_answer_received` · `lab_mixup_answer_unmatched` · `lab_mixup_answer_failed` ·
  `lab_wrong_dob_forked` · `lab_wrong_dob_no_conductor`.
- `ai/surfaces/lab-operator/CLAUDE.md` → **`harden-skill` → `brain-template.md`** — already
  done in T13; re-run only that template's self-review gate here.
- `.claude/skills/dry/cards-lab.md` → the `apps.lab.services.slot_matcher` card's
  **Extension points** line gains the DOB gate + `DOB_FIELD` + the sibling belt; its
  **Example** line gains the new keywords; re-stamp `**Card scope:** … verified <sha>` with
  this phase's commit sha (the dry skill's §1 rule: a card update ships in the SAME commit as
  the component change — here, the last one).
- `.claude/rules/timezone.md` → **NO row** (design §4.9): the comparison is date-vs-date and
  reads no clock. State this explicitly in the commit message so a later reader does not
  re-open it.

**Steps.** Make the edits → `uv run pytest tests/apps/lab/test_logging_events.py
tests/tooling/dry -q` → PASS → full suite → commit.

**DoD.** Every new event name appears in `logging-events.md`; `intake.md` §2 describes the
cascade in the same words the code uses; the dry card names the new extension point and is
re-stamped; `cards-lab.md` is under the 250-line house cap.

---

### T15 — the gate

**Steps**
1. `uv run pytest tests/` → green, with NO exception and no `xfail`: queue №8 is inside this
   phase (T0a–T0c), so T1's tri-sync guard is green like everything else. A red T1 at this
   point means T0a or T0b is incomplete.
2. `uv run mypy apps libs main.py` → **Success, 0 errors** (the ONE canonical scope).
3. `mypy tests/` error count ≤ **27** (`test_tests_dir_mypy_errors_do_not_grow`).
4. `/lint` on every changed file → clean (ruff families F E W I UP B C4 SIM RET PTH TC).
5. `wc -l libs/flows/observer_proposals.py` ≤ 1000; no new `# noqa` of C901 / PLR0912 /
   PLR0913 / PLR0915.
6. `grep -rn "tug'ilgan sana" apps/ libs/` → EMPTY. The withdrawn fixed rejection line must
   not exist in either language; its Uzbek half is Latin and greppable here, and its Russian
   half is caught by step 7.
7. `grep -rniE "[а-яё]"` over every file this phase changed under `apps/`, `libs/`, `tests/`,
   `docs/development/` → only the enumerated exceptions (`_t(ru=…)` strings — of which this
   phase adds NONE). STRICT ENGLISH, `CLAUDE.md`.
8. Commit.

---

## Spec-coverage map

| Design requirement | Task(s) |
|---|---|
| queue §8 — strict-core + free-pocket response schema, every consumer field declared | T0a |
| queue §8 — the prompt asks for the birthdate + the prompt-vs-schema guard | T0b |
| queue §8 — the schema wired into the lab read path + ONE live read of a real form | T0c |
| §4.1 `DOB_FIELD` + tri-sync guard (GREEN in-phase now that T0 landed) | T1 |
| §4.2 `contact_dob` | T4 |
| §4.2 `arrived_sibling_names` (ARRIVED only, same lab, self excluded) | T4 |
| §4.3 matcher cascade — equal → hers, belt skipped | T5, T6 |
| §4.3 matcher cascade — differ → `dob_mismatch`, decisions empty | T5 |
| §4.3 matcher cascade — missing → name-only + the belt | T6 |
| §4.3 video arm indifferent; failed name gate never rescued | T5 |
| §4.4 `FileVerdict.REJECTED_WRONG_DOB` (own value, never folded) | T2 |
| §4.4 rulebook gate order (after name, before in_panel/freshness) | T3 |
| §4.4 `FileTrail.printed_dob`, stamped iff this verdict | T2, T3 |
| §4.4 `ANALYSIS_REJECTED` payload carries both dates | T7 |
| §4.4 `lab_dob_mismatch` INFO | T7 |
| §4.5 `BRAIN_WORDED_VERDICTS` + no `_STATUS_LINES` entry + the three pinned-set tests | T2 |
| §4.5 `_post_trail_outcome`'s third branch + the `[wrong_dob: …]` fork | T9 |
| §4.5 no conductor → warning, file still recorded | T9 |
| §4.5 known-file reuse exclusion at `_find_reusable_trail` | T10 |
| §4.5 queue bookkeeping (no `set_queue_reply`; repaint may re-fork once) | T9 |
| §4.6 brain delta — fifth marker case + statement flavour + sibling flavour | T13 |
| §4.6a `mixup_answer` FACTS line parsed at the fate-hook seam | T11, T12 |
| §4.6a one question per pack, later files join the stash silently | T8 |
| §4.6a «no mix-up» → disarmed re-run of the whole tail | T12 |
| §4.6a `mixup_cleared_names` + its carry-forward reset | T6, T12 |
| §4.6a «mixed up» → tail cleared, nothing written | T12 |
| §4.6a `sibling_belt_disarmed` in the `ANALYSIS_SLOTTED` payload | T12 |
| §4.6a unmatched FACTS line refused + `lab_mixup_answer_unmatched` | T12 |
| §4.6a Gemini reads every file; only the QUESTION is deduplicated | T8 (dedup is at the FORK, after the read) |
| §4.7 intake wiring, non-video only | T7 |
| §4.8 every named test | T1–T13 |
| §4.9 spec + logging-events + dry card sync; no `timezone.md` row | T14 |
| §5.3 stale-rejection block (fresh read + reuse exclusion) | T4, T9, T10 |
| §5.11 hallucination bound | T12 |
| §7 out-of-scope items stay untouched | all — no task edits the prompt, the schema, `libs/lab_link`, or `REJECTED_FOREIGN` |

No orphan requirement; no orphan task.

---

## Findings journaled at Plan (not this phase's work)

- **The poller's repaint posts its outcome unanchored.** `repaint_from_trail` passes
  `source_message_id=None` into `_post_trail_outcome` (`lab_intake_service.py:1096`) although
  `QueueRow.source_message_id` is persisted for exactly this purpose (f8c row 24, and queue
  §9's anchor rule). A file whose outcome is posted by the poller therefore arrives with no
  reply anchor. Out of this phase's scope (C7); journaled to the selfheal DB, reported to the
  owner in the chat findings table. Do NOT fix it inside this phase.

---

## Amendment 2026-08-05 — queue №8 folded in

Made AFTER the self-verify block below first passed, on the owner's instruction. What changed:
three tasks `T0a`/`T0b`/`T0c` added BEFORE T1 (deliberately lettered so nothing is renumbered
and every existing `T<n>` pointer stays valid); the «sequencing gate» section replaced by the
«queue №8 is INSIDE this phase» section; T1's expected FAIL narrowed to the trivially-red
import and its DoD changed to green-in-phase; the task graph, the spec-coverage map and the
out-of-scope list updated; T15's step 1 no longer carries an exception.

Re-checked after the amendment: PATH-PIN — `tests/libs/vision/test_perception_contract.py`
EXISTS (extended, not created), `libs/vision/prefetch.py` and
`apps/lab/services/lab_intake_service.py` exist and both carry the «NO response_schema»
comment T0c deletes; GROUND-TRUTH — the `response_schema` parameter really does run end to end
(`libs/llm/engine/document_reader.py:194,259,275` → `libs/vision/reader.py:56` →
`gemini_reader.py:106,132` uses it, `claude_reader.py:98,103` deletes it), and the complete
consumer-field list in the section above was read off `slot_matcher.py`, not recalled;
CROSS-REFS — no `T<n>` moved, and the two former references to the retired sequencing gate
(T15 step 1, the T1 steps) are both rewritten.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision has a task (see the spec-coverage map, 30
  rows, no orphans); terminology matches the design and the shipped code (`FileVerdict`,
  `SlottingInput`, `Escalation`, `FileTrail`, `_FileCtx`, `FateHookSeams`,
  `PendingGlanceFile` are all read from source, not invented).
- [x] COMPLETENESS: PASS — the coverage map has no orphan requirement and no orphan task;
  every branch (equal / differ / missing / disarmed / cleared / no-conductor / unmatched /
  mixed-up / legacy-stash / video) has a task AND a named test; the Clarify log ends with
  «Nothing is left open».
- [x] GRANULARITY: PASS — 15 tasks, each independently testable and reviewer-rejectable, each
  with its own commit; no placeholder («TBD», «handle errors», «etc.») appears anywhere; the
  one composite task (T2) is composite BECAUSE the enum member and its four enumeration
  guards must land in one commit or the suite is red.
- [x] DEPENDENCY: PASS — the graph is topological (T1/T2/T4/T13 are `[P]`; T3←T2; T5←T1,T3;
  T6←T5; T7←T4,T5,T6; T8←T6,T7; T9←T2,T7; T10←T9; T11 independent of T9; T12←T8,T11; T14←T12;
  T15 last). No task resolves a DI container, so the eager-constructor rule (repair 89) does
  not bind. No migration, so no two-deploy split.
- [x] TESTABILITY: PASS — every task states its exact test names, its run command
  (`uv run pytest <path> -q`, then `uv run pytest tests/`) and the expected FAIL text before
  the implementation.
- [x] CONTINUITY-WIRING: PASS — the phase's two continuity predicates are (a) «is a sibling
  question already hanging for this send» and (b) «which stashed files does this answer
  cover». Both are tested against the REAL substrate: the FSM stash through
  `MemoryStorage`-backed `FSMContext` with the production `_topic_state` key builder (T8, T12),
  and the DB reads against the real test Postgres (T4). Only the outermost transports (the Bot
  and the eye) are stubbed. No mocked-substrate-only test stands in for either predicate.
- [x] FRESH-EXECUTOR: PASS — every file path is absolute-from-repo-root, every new symbol has
  its full signature and its home file, every collision is pre-enumerated in the blast-radius
  table with the task that handles it, and the two owner-facing decisions (the №8 gate, the
  Execute model for the brain wording) are stated at the top rather than left to be discovered.
- [x] SAFETY: PASS — every task's rollback is `git revert` of its own commit; no migration, no
  data job, no deploy, no destructive operation. The one irreversible decision (the persisted
  enum VALUE `"rejected_wrong_dob"`) is fixed in T2 and pinned by a test. Human checkpoint:
  none required inside the phase; the №8 sequencing is the owner's call and is flagged, not
  assumed.
- [x] RELOCATIONS: PASS — no file is moved or renamed. The one rename is a SYMBOL
  (`_MIME_BY_KIND` → `MIME_BY_KIND`), grepped repo-wide: exactly one definition and one use,
  both in `apps/lab/services/intake_queue_poller.py`, zero test references.
- [x] OBSERVABILITY: PASS — eight new structured events named with their exact field sets
  (Norms & Safeguards), covering arm / dedup / decide / fork / answer / refuse / fail; INFO on
  prod so a run is reconstructible there, ERROR/WARNING where a human must be paged. None is a
  `*_started`/`*_completed` name, so the park-wide pairing guard is untouched, and every one
  gets a `logging-events.md` row in T14.
- [x] ERROR-SURFACING: PASS — `lab_mixup_answer_failed` is ERROR (→ `TelegramErrorHandler` →
  error topic); `lab_wrong_dob_no_conductor` and `lab_mixup_answer_unmatched` are WARNING with
  the file already recorded, so nothing is lost silently. No user is left waiting on any new
  path: the wrong-dob file gets Claude's sentence, the sibling-ambiguous file gets the ONE
  question, the disarmed re-run is silent EXACTLY as an ordinary accepted file is (the ticking
  card is the confirmation). No new user-facing string is needed, so no bilingual fallback is
  added — stated so Execute does not invent one.
- [x] GROUND-TRUTH: PASS — the External-API ledger is EMPTY BY CONSTRUCTION and that is
  recorded, not skipped: no task names a library, SDK, external API or CLI, so there is no
  constructor / call / errors / retry / limits surface to prove (§2's audit table row
  «`context7` — NOT TRIGGERED»). Every internal fact a task depends on was read from the code
  at Plan time and carries its file:line — `slot_matcher.py:29` (the import direction behind
  C1), `observer_proposals.py:748-753` + `:678-679` + `brain_dialog.py:733` (C2/C4),
  `prefetch.py::claim`/`_evict` (C8), `intake_batch.py:103-117` (C10),
  `intake_queue_poller.py:58-62` (C11), `handlers.py:414,427` (C12),
  `libs/files/markers.py` (C13), `lab_repo.py:365-379` (the contacts-JOIN precedent),
  `snapshot.py:135-156` (the carry-forward reset list), `size_ratchet.py:29` (the line cap).
  Two facts were proven by RUNNING rather than reading: the ruff `max-args` boundary
  (`self` + 8 passes, `self` + 9 fails) and the schema/parse probes below. No deferral is
  outstanding; nothing is flagged «unverifiable-at-Plan».
- [x] CROSS-REFS: PASS — re-grepped after the final numbering. `C1`–`C16` are all DEFINED
  exactly once in the Clarify log; the eleven that are POINTED AT from elsewhere (C1, C2, C4,
  C7, C8, C10, C11, C12, C13, C14, C15) each resolve to the intended row. The other five (C3,
  C5, C6, C9, C16) are cited nowhere else BY ID — their content is inlined where it is needed
  (C6 in T9's signature change, C9 in T12's re-entry, C16 in T8's and T11's size checks); that
  is a stand-alone clarification, not a dangling pointer. `T1`–`T15` are each defined once as
  a heading, and every `T<n>` mention in the dependency graph, the blast-radius table, the
  coverage map and the task bodies points at the intended task. Every design `§` citation
  (§2.1 · §2.3 · §2.4 · §4.1 · §4.2 · §4.3 · §4.4 · §4.5 · §4.6 · §4.6a · §4.7 · §4.8 · §4.9 ·
  §5.3 · §5.4 · §5.7 · §5.11 · §7) exists in the design doc; every other `§` in this plan
  names its own file inline (queue §8/§9/§11, `database.md` §20, `testing.md` §1/§11/§22,
  `logging.md` §5/§13, `templates.md` §11, dry `SKILL.md` §1/§2/§4).
- [x] RED-FIXTURES: PASS — every fixture claimed red is either trivially red (a new symbol →
  `ImportError` / `AttributeError` / `TypeError`, which the gate exempts) or PROVEN red by a
  live probe at Plan (`uv run python others/_dob_probe.py`, throwaway under gitignored
  `others/`): `perception_schema_for(..., LAB_OPERATOR).properties == ['doc_type']` so T1's
  guard fails · `SlottingInput` has no `dob_mismatch` · `FileVerdict` has no
  `REJECTED_WRONG_DOB` · `templates` has no `BRAIN_WORDED_VERDICTS` · `LabRepository` has
  neither new method · `match_perception`'s live signature is the 3-positional one. The same
  probe pinned the parser's real behaviour that three T5 cases depend on:
  `_parse_form_date("1989")` → `None`, `_parse_form_date("1989-11-12T00:00:00")` →
  `date(1989, 11, 12)`, `_parse_form_date("")` / `"  "` / `"12.11.1989"` → `None`.
- [x] PATH-PIN: PASS — every existing path cited was verified to exist (`ls`/`grep`):
  `apps/lab/{services/slot_matcher.py, services/slotting.py, services/lab_intake_service.py,
  services/intake_queue_poller.py, repositories/lab_repo.py, models/enums.py,
  models/snapshot.py, features/board/templates.py, features/board/intake_batch.py,
  features/dialog/runner.py, features/dialog/handlers.py}`,
  `libs/flows/{observer_proposals.py, brain_dialog.py, topic_turns.py}`,
  `libs/vision/{prompt.py, prefetch.py}`, `libs/files/markers.py`,
  `docs/system/apps/lab/{intake.md, logging-events.md}`, `.claude/skills/dry/cards-lab.md`,
  and every cited test file — including `tests/apps/lab/features/board/test_intake_batch.py`,
  `tests/apps/lab/features/dialog/test_lab_dialog.py`, `tests/apps/lab/models/test_snapshot.py`,
  `tests/apps/lab/models/test_snapshot_merge.py` and
  `tests/libs/flows/test_observer_proposals.py`, all of which already exist and are EXTENDED,
  not created. Exactly TWO paths do not exist yet and both are marked «(NEW)» at their task:
  `tests/apps/lab/services/test_dob_field_sync.py` (created by T1) and
  `tests/apps/lab/repositories/test_lab_repo_dob.py` (created by T4).
- [x] BLAST-GREP: PASS — the blast-radius table above enumerates 17 collisions with their
  sites and owning tasks, produced by repo-wide greps at Plan for every symbol this phase
  changes (`match_perception`, `apply_slotting`, `intake_file`, `_post_trail_outcome`,
  `repaint_from_trail`, `_find_reusable_trail`, `FileTrail(`, `carried_forward_snapshot`,
  `PendingGlanceFile`, `_MIME_BY_KIND`, `FileVerdict` enumerations). (a) Hardcoded counts /
  inventories: NO migration is added, so the fresh-DB `applied == N` count test is untouched;
  the four `FileVerdict − SILENT_VERDICTS` enumerations ARE the inventories this phase
  invalidates and each is named. (b) Cross-namespace migration FK: N/A — no migration.
  (c) Ban-/scope-list additions: none — no `_SCOPE` tuple grows. (d) Shrink-only ratchets:
  no new `# noqa` of any ratcheted family (every new signature is ≤ 8 non-self params,
  probed), no new `container.get(` (the runner uses `request.get(`, which that guard does not
  count). (e) Boundary guards per touched package: `tests/apps/lab/test_no_direct_group_io.py`
  (no new send added), `tests/apps/lab/test_lab_operator_brain_drift.py` (T13 extends it),
  `tests/apps/lab/test_logging_events.py` (T14), the `EscalationReason` iteration pin (no enum
  member added — `wrong_dob` is a literal), and `test_slotting.py`'s property/mutation pins
  (T3 adds to them rather than rewriting one).
- [x] REUSE-CATALOG: PASS — the catalog-check line is in the Context briefing: all 12
  `cards-*.md` shards + `docs/system/dry-registry.md` read in full, the Plan-level reuse probe
  re-run and quoted, six reused components named with the card line that sanctions each
  extension, two near-neighbours named with the reason they are NOT reused, and «New
  component: none» stated explicitly.
