# lab-dob-cross-check — design

Phase of the medtrack conveyor (foundation: `2026-07-02-conduit-0-foundation-design.md`).
Hardens the shipped lab slot matcher (`apps/lab/services/slot_matcher.py`) with the
owner-chosen cheap insurance of 2026-08-03: compare the patient's DATE OF BIRTH when the
form prints one. Decisions of 2026-08-05 (this Design session, owner live): the second
belt is IN, scoped to ARRIVED siblings; the rejection wording is Claude's (queue §8).

## 1. Problem

**Context.** The matcher forgives one character per word when comparing a printed
`patient_name` with `snapshot.passport_name` — and it must: the same girl was typed
«Ендирбаева» and «Ендербаева» 34 seconds apart by the same manager (measured at lab-one
Execute). The same forgiveness means two DIFFERENT girls one letter apart would be
CONFLATED: a lab worker dropping girl B's бланк into girl A's topic goes unnoticed, and
another girl's analysis silently fills her panel — the one unacceptable error (invisible,
irreversible; the matcher's own design constraint). Measured band (lab-one T15): 0 false
accepts over 3532 real-name pairings, but 8 pairs (0.23%) sit inside the indistinguishable
band. The owner (2026-08-03) chose the cheap second signature over dropping the edit
threshold to zero: two girls one letter apart practically never share a birthdate.

**Decision drivers.**
- A false ACCEPT is the one unacceptable error; a false REJECT is visible and cheap — «a
  misread date costs a VISIBLE false rejection, never a silent wrong fill» (backlog row).
- The verdict is a CODE value (logs, DB, drift-locks); its wording and emoji are CLAUDE's —
  the fixed strings «⛔ Boshqa tug'ilgan sana» / «⛔ Другая дата рождения» are WITHDRAWN
  (owner 2026-08-05, queue §8 applying §11 (4)). The distinction from «другое имя» stays
  code-owned: its own verdict value, never folded into the foreign-name one.
- Determinism: the two pure authorities (`slot_matcher` supplies facts,
  `apply_slotting` allows or refuses) keep their split; no I/O enters either.
- Dependency: queue item №8 declares `patient_date_of_birth` in the vision schema's strict
  core and adds the prompt ask. If the field is asked but not declared, vision returns
  nothing and the insurance silently does not exist (queue §8's exact warning).
- No new user-facing strings anywhere; doctor side untouched.

**Success criteria.**
- A form printing a full birthdate that differs from her `contacts.date_of_birth` NEVER
  fills a slot; the refusal is recorded as its own verdict and told to the room in
  Claude's words as a reply to the file.
- A form printing no (or an unparseable) birthdate behaves EXACTLY as today — unless the
  printed name also matches another ARRIVED girl of the same lab, in which case the file
  escalates instead of silently filling; the worker's own-words answer settles it —
  «mixed up» → not counted, «no mix-up» → accepted by a code re-run with the belt
  disarmed.
- A guard proves prompt / schema / matcher agree on the field name (red until №8 ships).

**Out of scope.** §7.

## 2. Decision

Four calls, each 2-option or one-dominant-criterion — no weighted matrix (skill §7).

1. **Reference-DOB source: fresh `contacts.date_of_birth` read at match time** — not a
   snapshot field. A snapshot copy (the `passport_name` pattern) freezes the dispatch-time
   value: a passport DOB misread at intake, then corrected by the manager mid-send, would
   keep rejecting every dated form with no self-heal until re-dispatch (today the only
   identity event mirrored to the lab is `contact_reassigned` — a passport fix never
   refreshes the snapshot). A fresh read heals the moment the passport row is fixed, needs
   no `libs/lab_link` port change and no producer change; matcher purity is kept by
   passing the value in as a parameter (the service supplies facts — the module's
   contract). Cost: one indexed point query per analysis file.
2. **Mismatch transport: verdict-through-rulebook + brain-worded reply.** The owner's §8
   ruling forces both halves: the FACT is a `FileVerdict` (trail row, `ANALYSIS_REJECTED`
   event, logs, drift-locks), the SENTENCE is Claude's. So the matcher sets a mismatch
   fact on `SlottingInput`, `apply_slotting` rejects with the new verdict, and the intake
   service forks the fact to the shipped conversational operator instead of posting a
   template line. An escalation-lane-only shape (no verdict, no trail row) is rejected —
   it loses the persisted value; a template-reply shape is rejected — the strings are
   withdrawn.
3. **Comparison semantics: exact full-date equality.** Research (verified at source, §5
   evidence): production linkage tools (Splink `DateOfBirthComparison`) grade DOB
   tolerantly (Damerau-Levenshtein ≤ 1, ±1 month/year bands) — but their job is LINKING
   (find the same person despite errors); ours is the inverse (refuse a DIFFERENT person
   whose name is already near-identical). A tolerant compare would re-open exactly the gap
   this phase closes — two girls one letter apart may be one digit apart in DOB too.
   Exact-or-nothing, with the known cost: ~1% of genuinely-hers dated forms carry a DOB
   discrepancy (Lombardy cancer-registry measurement: 1.2% overall; day component 0.81%,
   3–4× the month/year rates; day-month transposition is a named common mode) — each such
   case is a VISIBLE brain-worded refusal naming the printed date, so a human spots a
   transposition instantly. Accepted by the owner's cost rule.
   «No printed date → name-only rule» equals the modern missing-field practice (neutral,
   fall back to other fields — the MAR treatment shown empirically better in clinical
   linkage; Splink treats unparseable dates as NULL, excluded from scoring).
4. **Second belt: IN, as an ambiguity check against ARRIVED siblings (owner 2026-08-05
   this session: «ему надо видеть что она именно в этой лаборатории и тоже анализы
   сдает… нажато пришла»).** When the form prints no usable date AND the printed name
   would ALSO pass the name gate for another girl of the SAME lab whose send is
   `arrived`, the file escalates as the existing `DISPUTED_MATCH` (the brain already owns
   that case: name what is ambiguous, ask the one question that settles it). The marker
   detail carries the sibling's name + her arrived status so the question can show the
   worker that the other girl is here today. One indexed query. Scope ruling:
   `announced` siblings do NOT count — the risk window is a girl physically at the lab;
   a form arriving before her ✅ is the accepted residual (§5.6).
   **The question and its answer (owner 2026-08-05, verbatim: «он должен просто спросить
   вы не перепутали бланки потому что две девушки с похожими именами сдают анализы и все
   и он отвечает да или нет своими словами если перепутала не засчитываем»).** The brain
   asks ONE simple thing — did you mix the бланки up, two girls with similar names are
   collecting today — and the worker answers yes/no in their own words. «Mixed up» → the
   file is NOT counted (nothing written; the worker files it where it belongs). «No
   mix-up» → the file IS counted: the brain reports the human's answer as a typed FACTS
   line and CODE re-runs the standard intake for the stashed file with the sibling belt
   disarmed — the matcher, the rulebook and the slot mapping stay code's; the human's
   word replaces only the missing second signature, exactly as the lab verifies her
   passport in person. No button, no confirm screen — the owner chose words over a press.
   **One question per PACK, asked on the FIRST бланк (owner 2026-08-05: «такой вопрос
   должен быть на первом бланке сразу»).** While the question hangs, further
   sibling-ambiguous undated files of the same send join the SAME pending stash silently —
   no second question (the №9 one-reply-per-file rule governs UNCLEAR files, each needing
   its own answer; this is ONE identity question about the whole pack — the owner's
   ruling today). «No mix-up» → the whole stashed tail re-runs disarmed AND the
   confirmation is remembered on her send (a snapshot mark naming the cleared siblings),
   so later files of the pack pass without asking; only a NEW near-name sibling the
   answer never covered re-arms the belt once. «Mixed up» → the whole stashed tail is
   not counted, nothing written; the next file starts fresh. Gemini still READS every
   file either way — reading is how the name and a possible printed date are known, and
   a DATED form self-resolves even while the question hangs; only the QUESTION is
   deduplicated, never the read (Gemini is the production eye — no Claude turn is spent
   on a clean file, unchanged).

**Reuse verdict:** extend `apps.lab.services.slot_matcher` (the perception→slot authority —
its card names the name-band constants as THE extension point) and
`apps/lab/services/slotting.py` (the pure rulebook: new gate + new `FileVerdict` member),
compose with the existing conductor fork seam (`lab_intake_service._fork_exception`
precedent) and the `lab_repo` plain-SQL contacts-JOIN precedent (`lab_repo.py:373`);
build no new module (probe below: no catalog neighbour implements a birthdate
comparison — nearest hits are the timezone home and enum vocabularies).

## New components/concepts

Probe run (2026-08-05):
`uv run python -m tooling.dry.probe.reuse_probe "date of birth comparison gate, dob
mismatch verdict, contact dob lookup, near-name strict match belt, brain-worded rejection
statement, printed date parse" --area apps/lab --area libs/vision`

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [symbols] `BloodType` — Blood type values stored in contacts. · libs/models/enums.py:95
  [symbols] `City` — Uzbekistan regions stored in contacts. DB stores Russian values. · libs/models/enums.py:109
  [symbols] `ContactStatus` — Contact distribution status. · libs/models/enums.py:128
  [symbols] `Disposition` — Disposition after a call — trainee's assessment of the contact. · libs/models/enums.py:141
  [symbols] `business_today` — Today's date in the business timezone (Asia/Tashkent). · libs/core/timezone.py:26
  [registry] `libs.core.timezone` — Timezone helpers — the single source of truth for clocks in the monorepo. · libs/core/timezone.py
  [symbols] `ContactArchiveWriter` — ArchiveService — atomic event + status='archived' + move-to-trash write. · libs/repositories/protocols.py:83
  showing 7 of 632 raw matches
== similar FEATURES ==
  [features] `Advisor history scoping (MED0 D5)` · docs/system/apps/potential/normalizer/history-scoping.md
  [features] `Contact Phones` · docs/system/apps/call/contact-phones.md
  [features] `General board (system reference)` · docs/system/apps/lab/general-board.md
  [features] `Redis keys (call_bot)` · docs/system/apps/call/redis-keys.md
  [features] `Redis keys (Потенциальные)` · docs/system/apps/potential/redis-keys.md
  [features] `Track A (period + coke)` · docs/system/apps/potential/track-a.md
  [features] `Track B (analyses, doctor 1st, treatment, doctor 2nd)` · docs/system/apps/potential/track-b.md
  showing 7 of 42 raw matches
== duplicate families in your area ==
families in your area: 0 (repo total: 22)
```

No similar symbol or duplicate family — everything below extends shipped components. New
NAMES introduced (glossary-checked, no canonical-term conflict): `FileVerdict.
REJECTED_WRONG_DOB` · `SlottingInput.dob_mismatch` (`DobMismatch` frozen fact) ·
`LabRepository.contact_dob` / `arrived_sibling_names` · `BRAIN_WORDED_VERDICTS` ·
`DOB_FIELD`.

## 3. Changes — overview

Presented to the owner 2026-08-05 (chat), approved with item 7 decided IN + arrived-scoped.

| № | What changes | Files |
|---|---|---|
| 1 | Consume the eye's `patient_date_of_birth` (declared by queue №8) + tri-sync guard test (field name ∈ schema core; RED until №8 ships — the Execute gate) | `apps/lab/services/slot_matcher.py` · new test |
| 2 | Two repo reads: her fresh `contacts.date_of_birth`; names of ARRIVED sibling sends at the same lab | `apps/lab/repositories/lab_repo.py` |
| 3 | Matcher cascade after the name gate: dob equal → hers (skip belt) · dob differs → mismatch fact · no/unparseable dob → sibling-ambiguity check → `DISPUTED_MATCH` escalation naming the arrived sibling | `apps/lab/services/slot_matcher.py` |
| 4 | Rulebook gate right after `name_match` → new `FileVerdict.REJECTED_WRONG_DOB`; trail row + `ANALYSIS_REJECTED` payload carries both dates; `FileTrail.printed_dob` (additive) | `apps/lab/services/slotting.py` · `apps/lab/models/enums.py` · `apps/lab/models/snapshot.py` · `lab_intake_service.record` |
| 5 | Brain-worded reply seam: `BRAIN_WORDED_VERDICTS` beside `SILENT_VERDICTS`; `_post_trail_outcome` forks the fact marker `[wrong_dob: …]` to the conductor instead of a template line; wrong-dob trail rows EXCLUDED from known-file reuse | `apps/lab/features/board/templates.py` · `apps/lab/services/lab_intake_service.py` |
| 6 | Brain delta: fifth marker case `wrong_dob` (a STATEMENT, not a question) in the lab-operator brain | `ai/surfaces/lab-operator/CLAUDE.md` |
| 7 | Second belt (owner: IN): the sibling-ambiguity escalation of row 3, asked ONCE per pack on the FIRST бланк (later ambiguous files join the stash silently); the ANSWER round: «no mix-up» in the worker's own words → a typed `mixup_answer` FACTS line → the whole stashed tail re-runs with the belt disarmed + the snapshot remembers the cleared siblings (`mixup_cleared_names`, reset on carry-forward); «mixed up» → the tail is not counted, nothing written; Gemini reads every file either way | rows 2–3 files · `lab_intake_service.py` · `apps/lab/models/snapshot.py` · dialog fate-hook seam |
| 8 | Tests: matcher cascade · rulebook gate order · pinned template sets · intake integration (fork fired, trail written, queue closed, no template reply) · repo reads · tri-sync guard | `tests/apps/lab/**` |
| 9 | Spec sync: matcher rules + verdict + escalation flow | `docs/system/apps/lab/intake.md` §2 |
| 10 | NOT touched: no DB migrations (indexes exist: `idx_lab_sends_lab`, `idx_contacts_date_of_birth`), no `libs/lab_link` port change, no producer change, no new RU/UZ template strings, no prompt/schema edit (№8 owns those), doctor side untouched | — |

## 4. Detail

### 4.1 Vision field + the tri-sync guard

- `slot_matcher.py` declares `DOB_FIELD: Final[str] = "patient_date_of_birth"` — the ONE
  spelling, imported by the guard test. Read via the existing `_facts_field` (top-level
  `structured`, then `fields`), parsed by the existing `_parse_form_date` (ISO, `[:10]`,
  `ValueError → None`). Empty string / unparseable / absent are ONE case: «no printed
  date».
- **Guard (new test, e.g. `tests/apps/lab/services/test_dob_field_sync.py`):** asserts
  `DOB_FIELD` is among `perception_schema_for(...)`'s declared properties for the lab
  surface. Today's schema declares only `doc_type` → the test is RED, which is the
  MECHANICAL sequencing gate: this phase's Execute cannot go green before №8 lands its
  strict-core schema. (№8's own deliverable — the prompt-vs-schema comparison — covers
  the prompt half; this guard adds the matcher half, closing the triangle.)
- This phase does NOT touch `LAB_PERCEPTION_PROMPT` or `perception_schema_for` — queue №8
  owns both, and double-shipping would collide.

### 4.2 Repo reads (`lab_repo.py`)

- `async def contact_dob(self, send_id: int) -> date | None` — `SELECT c.date_of_birth
  FROM call_bot.lab_sends s JOIN call_bot.contacts c ON c.id = s.contact_id WHERE s.id =
  $1`; `None` for a NULL `contact_id` or an unset column. Plain SQL into
  `call_bot.contacts` — the module's own documented precedent (`lab_repo.py:389`, no
  cross-project import).
- `async def arrived_sibling_names(self, send_id: int) -> list[str]` — passport names of
  OTHER sends of the SAME lab with `status = 'arrived'`:
  `SELECT o.snapshot->>'passport_name' FROM call_bot.lab_sends s JOIN call_bot.lab_sends o
  ON o.lab_id = s.lab_id AND o.id <> s.id AND o.status = 'arrived' WHERE s.id = $1 AND
  o.snapshot->>'passport_name' IS NOT NULL`. Covered by `idx_lab_sends_lab` (a lab has a
  handful of active sends). ARRIVED only — the owner's scope ruling (§2.4).
- Both are point queries called once per intake of a non-video file (§4.7). No migration.

### 4.3 Matcher cascade (`slot_matcher.py`)

Signature grows keyword-only, defaulted — every existing caller and test stays valid:
`match_perception(facts, snapshot, file_kind, *, passport_dob: date | None = None,
arrived_sibling_names: Sequence[str] = ())`.

New frozen fact, spelled where `Escalation` is:
`@dataclass(frozen=True, slots=True) class DobMismatch: printed: date; passport: date`.
`SlottingInput` gains `dob_mismatch: DobMismatch | None = None`.

Cascade, inserted AFTER `_name_escalation` returns None (the name DID match — that
ordering is the verdict's meaning) and BEFORE the panel loop:
1. `printed = _parse_form_date(_str(_facts_field(facts, DOB_FIELD)))`.
2. `printed` and `passport_dob` both present:
   - equal → hers, CONFIRMED — proceed to the panel loop and SKIP the sibling belt (the
     date already separates the twins; escalating here would be a false alarm on a mere
     name-typo).
   - different → build the `SlottingInput` with
     `dob_mismatch=DobMismatch(printed, passport_dob)` and EMPTY `decisions` — the
     rulebook rejects before any slot claim matters (§4.4).
3. Either side missing → today's name-only rule, PLUS the belt: for each sibling name
   NOT already in the snapshot's mix-up-cleared mark (§4.6a), re-run the SAME gate the
   file just passed — `_name_escalation(printed_name, _tokens(name)) is None` — and on
   the first hit return
   `Escalation(DISPUTED_MATCH, f"printed_name={printed_name!r} also matches arrived
   sibling {name!r} (same lab, arrival pressed)")`. Reusing `_name_escalation` (not a
   parallel comparison) means the belt can never disagree with the gate about what
   «matches» means. The cleared mark rides the snapshot the matcher already holds —
   zero extra queries.

The video arm ignores both parameters (a clip prints nothing). A failed name gate is
NEVER rescued by a matching date (out of scope, §7).

### 4.4 Rulebook gate + verdict + trail (`slotting.py`, `enums.py`, `snapshot.py`, `record`)

- `FileVerdict.REJECTED_WRONG_DOB = "rejected_wrong_dob"` — persisted analytics value,
  never renamed (enums rule); the comment states the distinction: the name MATCHED, the
  birthdate did not — never fold into `REJECTED_FOREIGN`.
- `apply_slotting`, directly after the `name_match` gate:
  `if inp.dob_mismatch is not None: return reject(FileVerdict.REJECTED_WRONG_DOB)`.
  Order rationale: after name (name matched — the distinction the owner requires),
  before `in_panel`/freshness (it is another girl's form — whether it is fresh or on her
  list is irrelevant and would mislabel the refusal).
- `FileTrail` gains `printed_dob: date | None = None` (additive, defaults — database.md
  §20). Stamped by the reject path only for THIS verdict (the `duplicate_of` «named iff
  verdict» precedent, same invariant comment style). It is what lets a poller repaint
  re-state the fact (§4.5) without a second vision read.
- `record()`'s rejection branch adds to the `ANALYSIS_REJECTED` payload, when
  `inp.dob_mismatch` is set: `"printed_dob"` / `"passport_dob"` (ISO strings) — the audit
  record of what was compared.
- Service-level log: `lab_dob_mismatch` INFO (send_id, file_id, printed, passport) beside
  the existing `lab_analysis_recorded`. Point event — no started/completed pair applies.

### 4.5 The brain-worded reply seam (`templates.py`, `lab_intake_service.py`)

- `templates.py`, beside `SILENT_VERDICTS`:
  `BRAIN_WORDED_VERDICTS: Final[frozenset[FileVerdict]] =
  frozenset({FileVerdict.REJECTED_WRONG_DOB})` — verdicts whose FACT is code's but whose
  SENTENCE is Claude's (queue §8). `_STATUS_LINES` gets NO entry. The pinned tests
  evolve without weakening: `SILENT_VERDICTS` stays EXACTLY the two accepted verdicts
  (its test unchanged); a new pin test fixes the brain-worded set; the bold-line totality
  test parametrizes over `FileVerdict − SILENT − BRAIN_WORDED`; a KeyError test proves no
  template line exists for a brain-worded verdict.
- `_post_trail_outcome` (the ONE outcome seam — the silence rule's home) gains the third
  branch: `trail.verdict in BRAIN_WORDED_VERDICTS` → fork the fact to the conductor and
  return None (nothing template-posted). The fork mirrors `_fork_exception`'s transport
  minus the pending stash (nothing is pending — the code DECIDED): marker
  `f"{file_marker_line(record_id, FileCategory.ANALYSIS_FORM)} [wrong_dob:
  printed=<iso> passport=<iso>] {trail.seen_description}"` submitted as a `TopicLine`
  carrying the file's `source_message_id` (so the brain can anchor `[[REPLY: #id]]`).
  The passport side is read fresh via `contact_dob` at fork time; the printed side comes
  from `trail.printed_dob`. `record_id` and `operator_id` thread in from the callers
  exactly as the escalation fork receives them (Plan wires the params).
  No conductor configured → `logger.warning` and move on — unlike an escalated file
  (which would be LOST and must park), a wrong-dob file is already recorded; only the
  sentence is missing (§5.8).
- **Known-file reuse exclusion:** `_find_reusable_trail` skips trail entries with a
  brain-worded verdict — a re-send of the same bytes re-runs the full pipeline (one paid
  read). Reason: the stored outcome can be STALE — the girl's passport DOB may have been
  corrected since (the exact self-heal §2.1 buys); copying the old rejection would
  re-reject a now-valid form forever (§5.3).
- Queue bookkeeping: the live path marks the row done in `_finalize_recorded` as today;
  the fork returns no message id, so `set_queue_reply` is skipped — a crash between
  record and done can re-fork once on the poller repaint (a true fact restated; accepted,
  §5.4).

### 4.6 Brain delta (`ai/surfaces/lab-operator/CLAUDE.md`)

The file-marker case list («What arrived → what to do») gains a FIFTH case; drafted here
to land verbatim (Fable session per `agent-models.md`):

> - **wrong_dob** — code REFUSED the file itself: the printed name matched her, but the
>   birthdate printed on the form is not hers — most likely another girl's form, or a
>   misprinted date. This is a STATEMENT, not a question: say in your own words, replying
>   to the file, that it was not accepted and why — name the printed date the marker
>   carries; do not print her own passport date unless the room asks. Ask nothing and
>   show no confirm. If the room answers that the form is really hers, that answer
>   travels to her manager the ordinary relay way (her passport data may need fixing).

And the marker-grammar example section gains the statement flavour (the bracket reason
`wrong_dob` with `printed=`/`passport=` evidence). The `disputed_match` case gains a
SIBLING flavour (the marker detail names the arrived sibling): ask ONE simple question —
did you mix the бланки up, two girls with similar names are collecting today — and when
the answer arrives, emit the `mixup_answer` FACTS line (§4.6a); «mixed up» → the file is
not counted; no button, no confirm. Non-normative sample (owner-approved shape,
2026-08-05): «Blankalarni almashtirib yubormadingizmi? Bugun ismi o'xshash ikki qiz —
Endirbayeva va Enderbayeva — tahlil topshiryapti, ikkalasi ham keldi.» (RU: «Вы не
перепутали бланки? Сегодня сдают две девушки с похожими именами — Ендирбаева и
Ендербаева, обе пришли.»)

### 4.6a The mix-up answer round (dialog fate-hook seam + `lab_intake_service`)

- The worker's answer arrives as ordinary topic INPUT; the brain reads it against the
  stashed `PendingGlanceFile` (the escalation fork already stashes it — shipped
  machinery) and emits a whole-line typed fact, the shipped `[[FACTS: …]]` grammar the
  surface already uses for `collected_summary` and `relay_out`:
  `[[FACTS: {"kind": "mixup_answer", "file": "f<record_id>", "mixed_up": false}]]`.
- **The question fires ONCE per pack.** Before forking the sibling question, the intake
  service checks the pending stash for an already-hanging sibling-ambiguity entry of
  this send: present → the new file joins the stash SILENTLY (no second question, no
  reply). The stash is the shipped per-topic `pending_files` list — no new storage.
- CODE parses the answer at the same fate-hook seam where `relay_out` reads the stash
  (`FateHookSeams` — Plan wires the exact hook). `mixed_up=false` → (a) EVERY stashed
  sibling-ambiguity file of the send re-enters the STANDARD `intake_file` with a new
  keyword `disarm_sibling_belt=True`, threaded to the matcher — the name gate, the DOB
  gate (if a date exists), the rulebook and the slot mapping all run again as code; only
  the sibling check is skipped; (b) the snapshot gains the additive mark
  `mixup_cleared_names: tuple[str, ...]` (the arrived-sibling names the answer covered —
  database.md §20 additive default; ROUND-scoped bookkeeping, so it joins the
  `carried_forward_snapshot` reset list beside `trail`/`collected` — the snapshot
  card's standing instruction), so LATER files of the pack pass the belt without
  asking; a NEW near-name sibling not in the mark re-arms the belt once. Journal-first,
  idempotent, crash-safe for free (the standard entry). Acceptance is SILENT as for any
  clean file — the ticking card is the confirmation. `mixed_up=true` → clear the whole
  stashed tail, write nothing (parity with today's «not hers» escalation outcomes); the
  brain may add one short line in its own words; the next file starts fresh.
- Gemini reads EVERY file regardless of a hanging question — reading is how the printed
  name and a possible date are known; a dated form self-resolves mid-question. Only the
  QUESTION is deduplicated, never the read.
- The `ANALYSIS_SLOTTED` payload of a disarmed run carries `"sibling_belt_disarmed":
  true` — the audit mark that a human's word, not a birthdate, separated the twins.
- A `mixup_answer` FACTS line with NO matching stashed file is refused and logged
  (`lab_mixup_answer_unmatched` WARNING) — the hallucination bound (§5.11).

### 4.7 Intake wiring (`lab_intake_service._match_and_record`)

Before `match_perception`, for non-video files: `passport_dob = await
self._repo.contact_dob(ctx.send_id)`; `siblings = await
self._repo.arrived_sibling_names(ctx.send_id)`; pass both in. Video files skip the pair
(the arm ignores them). Two indexed point queries per file — no caching, no denormalized
copy; simplicity over micro-optimization at this volume.

### 4.8 Tests

- **Matcher** (unit, pure): equal dates → no fact, belt skipped even with a matching
  sibling; differing dates → `dob_mismatch` set, decisions empty; absent / empty /
  unparseable printed value → no fact; `passport_dob=None` → no fact; belt: no-date form
  whose printed name also passes for a sibling → `DISPUTED_MATCH` naming her; belt quiet
  when no sibling matches; old 3-arg call signature still valid; video arm indifferent.
- **Rulebook** (property-tested module): the new gate fires ONLY when `name_match` is
  True and `dob_mismatch` is set; rejects BEFORE `NOT_IN_PANEL` and `REJECTED_OLD`;
  exactly one trail row; `printed_dob` stamped iff this verdict.
- **Templates**: the three pinned-set tests (§4.5).
- **Intake integration** (mock server): a mismatch file → trail row + `ANALYSIS_REJECTED`
  payload with both dates + conductor received a `[wrong_dob: …]` marker + queue row done
  + card synced + NO template reply posted; reuse path: wrong-dob trail is not reused
  (second send of same bytes reaches the matcher); no-conductor → warning, file still
  recorded.
- **Repo**: `contact_dob` (set / NULL contact / NULL column), `arrived_sibling_names`
  (filters status, lab, self; NULL names dropped).
- **Guard**: §4.1 tri-sync (RED until №8).
- **Answer round** (§4.6a): a `mixup_answer` FACTS line with `mixed_up=false` → EVERY
  stashed sibling-ambiguity file re-enters `intake_file` with the belt disarmed →
  accepted, slotted, `sibling_belt_disarmed` in the event payload, stash cleared, the
  snapshot mark written; `mixed_up=true` → the whole tail cleared, nothing written, no
  template reply; a FACTS line with no stashed file → refused +
  `lab_mixup_answer_unmatched` warning; a disarmed re-run still honours the DOB gate
  (belt-only disarm).
- **Pack behaviour**: a second ambiguous file while the question hangs joins the stash
  with NO second question; after «no mix-up», a later ambiguous file passes via the
  snapshot mark without asking; a NEW near-name sibling not in the mark re-asks once; a
  dated form processes normally mid-question; `carried_forward_snapshot` resets the
  mark for a new round.
- No new user-facing strings → no new UZ-branch template test (rule 11 satisfied
  vacuously; stated here so Plan does not invent one).

### 4.9 Spec + docs sync (Execute, knowledge-sync gate)

`docs/system/apps/lab/intake.md` §2: the matcher-rules list gains the DOB cascade (rule
3a) and the sibling belt (rule 3b); the escalation enumeration notes `DISPUTED_MATCH`'s
new sibling source; the verdict list gains `REJECTED_WRONG_DOB` with its brain-worded
reply path. `timezone.md` needs NO row — the comparison is date-vs-date, no clock is read
(`_parse_form_date` and `business_today` usage are unchanged). The dry card
`cards-lab.md::apps.lab.services.slot_matcher` extension-points line gains the DOB gate +
`DOB_FIELD` (same commit as the component change, per the dry skill).

## 5. Grill results

Pre-mortem («3 months later this failed — why»), red-team and inversion:

1. **The insurance silently does not exist** (№8 unshipped / field renamed / schema
   drops it) → the §4.1 tri-sync guard is RED until the schema declares `DOB_FIELD`;
   №8's own prompt-vs-schema check covers the prompt half. Residual: Gemini returns an
   empty value on forms that DO print a date → falls back name-only, invisible.
   Mitigation: acceptance = one live read of a real PRINTED private-lab form (the
   corpus shows the field exists — sample `750285` prints «Дата рождения: 12.11.1989»)
   verifying the extracted value; rides №8's live-read acceptance.
2. **False rejections annoy the lab** → bounded by measured data: ~1% of genuinely-hers
   dated forms (Lombardy 1.2% DOB discrepancy; Splink models m≈0.02 error share among
   true matches; day-month transposition a named mode). Every case is VISIBLE and
   brain-worded with the printed date in hand — a transposition is human-obvious; the
   room answers, the manager can fix the passport, the girl re-sends. Owner-accepted
   trade.
3. **Stale rejection after a passport fix** → the reuse-path exclusion (§4.5) + the
   fresh `contact_dob` read (§2.1). Without both, a corrected DOB would keep rejecting
   re-sent bytes forever.
4. **Duplicate brain statement** on a crash between record and queue-done (poller
   repaint re-forks) → accepted: rare, visible, a true fact restated; no data effect.
5. **Handwritten анкета dates never hit the gate** — анкета pages carry
   `doc_type=document` → `NON_ANALYSIS` escalation before the name gate; the DOB cascade
   touches only `ANALYSIS_FORM`/`CONCLUSION` readings. Stated so nobody «fixes» it.
6. **The belt misses a twin whose ✅ is not pressed yet** (forms can arrive before
   arrival — the brain doc allows it) → owner-scoped to ARRIVED deliberately: the
   question must be answerable («she is here today, arrival pressed»); a dated form is
   still covered by the DOB gate regardless of arrival. Accepted residual.
7. **Privacy** — the brain names the PRINTED date, not her passport date (brain rule
   §4.6 says so explicitly); the room already handles her passport identity at arrival.
8. **No conductor wired** (dev/test topology) → warning + recorded file; only the
   sentence is lost. Distinct from the escalation fork's park-and-page, which protects
   an UNDECIDED file.
9. **Inversion check** — the guaranteed-failure list and its blocks: prompt-ask without
   schema (№8 guard) · folding into `REJECTED_FOREIGN` (owner-forbidden; own enum
   member) · fixed template strings (withdrawn; `BRAIN_WORDED_VERDICTS` has no
   `_STATUS_LINES` entry and a KeyError test proves it) · snapshot-frozen DOB (staleness
   trap; fresh read chosen) · tolerant compare (re-opens the twin gap; exact chosen).
10. **Prerequisite feasibility** — №8 is owner-decided and queued ahead of this phase;
    no owner-side external setup exists. Research facts verified at source in-session
    (Splink comparison-level list; Lombardy 1.2% / day 0.81% / month 0.24% / year 0.20%
    figures) — the agent's full report lives in the session transcript; every
    load-bearing number is IN this doc, not parked in `others/`.
11. **The brain mis-reports the mix-up answer** (emits `mixed_up=false` the human never
    said, or binds it to the wrong file) → bounded by construction: the disarm applies
    to ONE stashed file that is already in HER topic and has already PASSED the name
    gate; the DOB gate still applies; the slot mapping stays code's; the event payload
    records `sibling_belt_disarmed` for audit; a line with no stashed file is refused.
    Worst case equals the pre-belt status quo for one file — the belt can only fail
    OPEN to today's behaviour, never worse than shipping no belt at all. The owner
    chose words over a confirm press explicitly (§2.4 verbatim); the two-rooms concept's
    «second look» later gives every refusal a human-insistence path of the same shape.

## 6. Self-review

Passed 2026-08-05 (author, main context): sections cross-checked against the queue file
(№8 sequencing, §8 wording ruling, §11 (4) boundary), the shipped matcher/rulebook/intake
code (all line references re-opened this session), and the owner's four live rulings
(belt IN · ARRIVED scope · the simple mix-up question · answer in words, no button —
«no mix-up» accepts via a belt-disarmed code re-run). Contradiction sweep: no section
proposes a template string; no section touches №8's deliverables; the gate order is
stated identically in §2.2, §4.3 and §4.4. Scope: one medium phase, a single Execute
session — no split needed.

## 7. Out of scope

- A matching DOB never RESCUES a failed/weak name gate (no «1 token + DOB» acceptance).
- Partial-date credit (year-only, transposition tolerance) — exact-or-nothing (§2.3).
- The vision prompt/schema work and its guard — queue item №8.
- The identity layer (`person`/`person_identifiers`) and any cross-contact DOB search.
- The doctor conveyor; the two-rooms concept (queue §11) — its «second look» flow will
  later apply to this verdict like any other refusal, changing nothing here.
- Retiring the currently-unreachable `REJECTED_FOREIGN` producer path (legacy belt kept).
