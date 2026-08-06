# Hand-off — lab-dob-cross-check

**Backlog row:** `docs/development/backlog.md` → medtrack → "lab-dob-cross-check".
**Design:** `docs/development/plans/2026-08-05-lab-dob-cross-check-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-08-05-lab-dob-cross-check-plan.md` (18 TDD tasks; all executed).

## Checklist
- [x] Design · commit `3a6dc7c8f`
- [x] Plan · commit `c6dbfef2b`
- [x] Execute · commit `156785fad` (the last of 20 — the full list is in the ledger's Step 4)
- [ ] Post-work · commit ``

## WHAT this phase is
Harden the shipped lab slot matcher against conflating two DIFFERENT girls whose names sit
within its one-edit-per-token forgiveness band: compare the patient's printed DATE OF BIRTH
when the form prints one (mismatch → its own verdict, worded by Claude), and — when no date is
printed — ask the lab ONE mix-up question per pack when the printed name also fits another
ARRIVED girl of the same lab. Queue №8 (the vision response schema) was folded in and shipped
first, so the insurance is LIVE rather than inert.

## LOCKED decisions
- Exact full-date equality; a mismatch is `FileVerdict.REJECTED_WRONG_DOB` — its OWN value,
  never folded into `rejected_foreign` (the name DID match) — owner via queue §8.
- The verdict's wording and emoji are CLAUDE's — the fixed RU/UZ rejection strings are
  WITHDRAWN; no `_STATUS_LINES` entry; `BRAIN_WORDED_VERDICTS` + the statement fork through
  the conductor.
- Reference DOB is read FRESH from `contacts.date_of_birth` at match time AND again at fork
  time (self-heals after a passport fix); NO snapshot copy, NO `libs/lab_link` port change.
- No printed / unparseable date → today's name-only rule, plus the sibling belt.
- Sibling belt: ARRIVED («нажато пришла») same-lab sends only; ONE question per pack on the
  FIRST form; the worker answers in their OWN WORDS — no button, no confirm; «no mix-up» →
  the stashed tail re-runs with `disarm_sibling_belt=True` + the snapshot mark
  `mixup_cleared_names` (reset on carry-forward); «mixed up» → the tail is not counted.
- Gemini reads EVERY file regardless — only the QUESTION is deduplicated, never the read.
- **NEW at Execute (plan amendment `19b7353c8`)** — the free pocket must be ASKED FOR in the
  prompt, not only declared in the schema, or it is a naked promise.
- **NEW at Execute (plan correction `3915ca06d`)** — the prefetch schema arm is LAB-ONLY.
  `VisionPrefetchService._read` serves the manager's passport prefetch too, and
  `perception_schema_for` returns a doc_type-ONLY shape for every non-lab surface: passing it
  unconditionally would have blanked surname/dob/passport_no on every passport read.
- `wrong_dob` is a plain literal in the marker grammar, NOT an `EscalationReason` member —
  the four reasons mean «the code declined to decide», this one means the opposite.

## SCOPE of next step
Post-work: the strict sequential quality gate. Nothing is left half-built — every plan task
shipped green — so Post-work is a REVIEW stage, not a repair stage. Its reviewer fan-out owns
the bug hunt over this diff (20 commits, `e29b356ad..156785fad`).

## READ-FIRST
1. `docs/development/ledger.md` — this session's Step ledger, including the two plan amendments
   and exactly what is NOT claimed.
2. The plan, for the blast-radius table and the spec-coverage map — Post-work's reviewers can
   check coverage against it instead of re-deriving it.
3. `apps/lab/services/slot_matcher.py::_second_signature` + `_ambiguous_sibling` — the two new
   belts, both pure.
4. `apps/lab/services/lab_intake_service.py` — the four changed seams: `_match_and_record`
   (the two reads), `_fork_exception` (the once-per-pack dedup), `_post_trail_outcome` +
   `_fork_wrong_dob` (the brain-worded branch), `resolve_mixup_answer` (the answer round).
5. `docs/system/apps/lab/intake.md` §2 rules 3a/3b, §3's answer round, §11's verdict-class
   table — the spec is synced to the shipped code and is the fastest way in.

## GOTCHAS
- **A FLAKY GATE, not this phase's doing (`repair 545`).** Four tests in
  `tests/apps/lab/services/test_board_service.py` fail in roughly ONE full-suite run in THREE
  with `ValueError: The future belongs to a different loop`, from `asyncio.gather` inside
  `drain_pending_anchor_tasks` (`apps/lab/services/lab_send_watchman.py:129`). `_ANCHOR_TASKS`
  is a MODULE-LEVEL set, so under xdist a task from one test's event loop survives into a test
  on another loop. It never reproduces in isolation. **Re-run the suite before believing a red
  board_service run** — and do not attribute it to this phase's diff.
- **The dry symbol shards drift on every symbol-adding commit.** Regenerate with
  `uv run python -m tooling.dry.symbols.build_symbols`, then `git checkout --` the shards whose
  ONLY change is the `generated: <sha>` stamp (`check_shards` ignores that line, so committing
  six stamp-only rewrites per task is pure noise). A throwaway helper for this lived at
  `others/_shards.sh`.
- **Never `ruff format` a whole directory here.** One such run reformatted seven files this
  phase never touched; caught by reading `git status` before committing.
- Three ratchets bite the moment a signature or a branch is added, and no new `# noqa` of a
  ratcheted family is allowed: `_with_trail` hit ruff `max-args` (fixed by taking `inp`),
  `record` and `build_reply_fate_hook` hit C901 (fixed by lifting `_record_events` and
  `_dispatch_mixup_answer` out). Expect the same on any further edit to those three.
- `test_the_silence_rule_lives_in_exactly_one_production_file` counts the literal
  `SILENT_VERDICTS` in the service body. `BRAIN_WORDED_VERDICTS` is a different name, so the
  count did not move and the test stayed green UNEDITED. Its second read, in
  `_find_reusable_trail`, answers a DIFFERENT question («may this outcome be COPIED») from
  `_post_trail_outcome`'s («should this file SPEAK») — do not merge them.
- The pool registers a JSONB codec, so binding a Python string to a jsonb parameter
  json-encodes it a SECOND time and `->>` returns a value still wearing its quotes. Use
  `to_jsonb($2::text)`. Cost one red test in T4.
- `LabRepository` carries `__slots__`, so a test cannot stub `contact_dob` as an instance
  attribute — patch the CLASS (`monkeypatch.setattr(LabRepository, …, raising=False)`).
- `REJECTED_FOREIGN` still has NO live producer (both `SlottingInput` sites hardcode
  `name_match=True`) — its gate/template stay as defence in depth. Do not «wire it up», do not
  delete it (design §7).
- The deduplicated sibling fork MUST `mark_done` its queue row; without it the poller reclaims
  the file and asks a SECOND question. Pinned by
  `test_the_deduplicated_file_still_marks_its_queue_row_done`.
- The disarmed re-run journals a SECOND queue row for the file (attempt 0, no `queue_row_id`).
  Deliberate — it is what makes the re-run crash-safe; the «one row per file» comment is scoped
  to the failure path.
- `repaint_from_trail` still passes `source_message_id=None`, so a repainted outcome is
  unanchored. PRE-EXISTING gap, journaled as `repair 524`, deliberately NOT fixed here — the
  live path IS anchored and a test pins it.
- ~1% visible false rejections on genuinely-hers dated forms is the ACCEPTED cost (measured:
  Lombardy 1.2% DOB discrepancy, day component 0.81%) — not a bug report.
- The state 052 form prints a YEAR ONLY, confirmed live below — so the sibling belt, not the
  DOB gate, is what covers those forms.

## T0c LIVE ACCEPTANCE — verbatim (queue §8: one live read of one real form)
Real Vertex `gemini-3.1-pro-preview`, real `LAB_PERCEPTION_PROMPT`, real
`perception_schema_for(..., LAB_OPERATOR)`, real `parse_document_reply`, temperature 0, safety
OFF. ONE deviation from production, stated so nothing is over-claimed: production sends
`Part.from_uri(gs://…)`; a corpus file has no GCS object, so the same bytes went inline.

Read 1 — private printed report, `others/harvest/data/files/750285 (1).jpg`:
```
parse_ok: True · doc_type: analysis_form · field_count: 11   (the 2026-08-04 break was 0)
keys: afc_counts_present, analyses, conclusion_text, doc_type, extra_fields, extra_text,
      form_date, names_pathology, patient_date_of_birth, patient_name, recommendation_text
patient_name : 'Ибрагимова Шоира 77'
patient_dob  : '1989-11-12'      <-- the exact value the design predicted
form_date    : '2026-05-08'
analyses     : 4 entries (ГОРМОНЫ 2 rows · ПРОЛАКТИН 1 · Т4 СВОБОДНЫЙ 1 · ТТГ 1), every row
               carrying name/value/unit/reference/flag
extra_text   : the clinic letterhead, address, phones, licence number — CAPTURED, not dropped
extra_fields : [{'label': 'Адрес', 'value': ''},
                {'label': 'Паспортные данные', 'value': 'Серия и номер паспорта'}]
```

Read 2 — state 052 form in Uzbek, `others/harvest/data/files/712508.jpg`:
```
parse_ok: True · doc_type: analysis_form · field_count: 11
patient_name : 'Jumayeva R'
patient_dob  : '1996'            <-- YEAR ONLY, as predicted
form_date    : '2023-04-22'
analyses     : 1 entry, 'QONNING UMUMIY TAHLILI', 17 rows
```
`_parse_form_date("1996")` is `None`, so this form is the «no printed date» case — today's
name-only rule plus the sibling belt. The schema constrains without truncating.

## NOT DONE / residual (mandatory)
- **MERGED early, on the owner's word (2026-08-06).** The phase is on master as merge commit
  `563ac9178`, and the worktree + branch are gone. This REVERSES the earlier plan of merging at
  Post-work: the owner asked for the merge so that Post-work could run in a fresh session
  against master. It changes WHERE the review happens, not whether — Post-work still owns the
  reviewer fan-out over this diff, and any finding it raises is fixed on master as its own
  commit instead of on a branch. It was NOT a fast-forward (master had moved on); the three
  conflicts and how each was resolved are in the merge commit's message.
- **NOT deployed.** No push, no deploy — the owner's explicit ask is required for either.
- **No live drop into a dev lab topic.** The DOB gate, the sibling belt, the mix-up question
  and the disarmed re-run are proven against the real Postgres, the real FSM storage and the
  real matcher, but the Telegram→topic path was exercised only by the mock server. Owner
  acceptance is still owed on the ROOM behaviour (does the brain's wrong-dob sentence read
  well; does the mix-up question read like a colleague's question).
- **T0c's live read used inline bytes, not a `gs://` URI** (a corpus file has no GCS object).
  Everything else in that call was production. Stated above rather than glossed.
- The four `test_board_service.py` tests are flaky under the full parallel suite (`repair 545`)
  — journaled, not fixed, and NOT this phase's code.
- `repaint_from_trail`'s unanchored outcome reply (`repair 524`, journaled at Plan) is
  untouched — out of scope by the plan's Clarify C7.
- Selfheal observations journaled this session: **1** — `repair 545` (the flaky
  board_service gate, evidence above).
- No rule or skill improvement was found worth proposing this stage. The two process rules that
  bit hardest — «no new `# noqa` of a ratcheted family» and the retired-behaviour sweep — both
  worked exactly as written and caught real defects; neither needed a change.

## Self-review (mandatory)
- **MISSED until the last moment, then caught by the plan review:** T0c's step 3 would have
  passed the one-field schema to the MANAGER's passport prefetch, blanking every passport
  field — the 2026-08-04 lab break moved one surface across. It was invisible from the task
  text and only appeared when I opened `_read` and saw the `surface` parameter. Actionable
  habit: a plan step that NAMES a function is not the same as having READ that function; open
  it before writing the edit.
- **DID TWICE:** regenerated the dry symbol shards by hand after three separate tasks before
  writing a one-line helper. Actionable habit: the second time a mechanical step repeats,
  script it — not the fourth.
- **SIMPLER:** three ratchet trips (`max-args`, two C901s) all had the same shape and the same
  fix — lift the branch or the field-unpacking into a named helper. Reaching for that shape
  first, instead of first trying to fit the change inline, would have saved three edit cycles.
- **TIME LEAK:** one wholesale `ruff format` over whole directories reformatted seven untouched
  files and cost a `git status` read, a diff inspection and a revert. Format only the files the
  task named.

## NEXT
Post-work — invoke `dev-post-work`, **in a fresh session on `master` in `/root/clinic-bot`**
(the owner's choice 2026-08-06; the worktree is gone). Review the phase's 21 commits — the
diff is `git diff 60a196a69..563ac9178 -- apps libs tests ai docs/system`, or per-commit
`git log --oneline e29b356ad..156785fad`. The MERGE step is already done, so Post-work's own
work is: the reviewer fan-out, fixing what it finds directly on master, then deleting this
hand-off + the design + the backlog row and seeding the next phase.

## OUT of scope
- The doctor conveyor; the two-rooms concept (queue §11) and its «second look».
- The identity layer; partial-date credit; DOB rescuing a weak name match.
- Retiring the currently-unreachable `REJECTED_FOREIGN` producer path.
- Anchoring the poller's repaint reply (`repair 524`) — journaled, not this phase's work.
- Fixing the flaky `test_board_service.py` gate (`repair 545`) — journaled, not this phase's
  code.
