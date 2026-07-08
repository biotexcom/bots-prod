# conveyor-1-fix-3 — design

> Source: the owner's final acceptance разбор (2026-07-07/08) — 7 decisions
> (TODO #8 «/start button strip» was WITHDRAWN by the owner 2026-07-08, this
> session — it is not part of any phase), consolidated in
> `others/acceptance/conveyor-1/TODO-owner-review.md` (LAB,
> gitignored) with live evidence in
> `others/acceptance/conveyor-1/runs/2026-07-06_Z-gaps/captures.md`
> (Z1.2, Z1.4, Z1.5, Z8.2, Z9.6, F-Z8a, F-Z4a, Z4.5) and the fix-1 RERUN table.
> Foundation: `docs/development/plans/2026-07-02-conduit-0-foundation-design.md`.
> Prior phases: fix-1/fix-2 (`2026-07-06-conveyor-1-fix-design.md`), fix-2 seed
> (`2026-07-07-conveyor-1-fix-2-design.md`), fix-2b
> (`2026-07-08-conveyor-1-fix-2b-design.md`).

## 1. Problem

**Context.** The Z-gaps acceptance session (2026-07-06) plus the owner's final
разбор (07-07/08) left 7 approved decisions that are in NEITHER fix-1/2/2a/2b
design. They close the remaining correctness gaps of the producer/identity flow
(memory of identity answers, phone search arm, passport reuse), harden the
age/program policy into ONE code rule, and fix one operational path (dead
lab topic) plus two brain rules (glossary, unread enumeration).

**Decision drivers (priority order):**
1. **Deterministic writes are CODE's job** — the acceptance proved the brain
   forgets to persist decisions (Z1.4: refuted identity never written; F-Z8a:
   guessed `passport_id`). Anything that must be true in the DB moves behind a
   code path or a deterministic tool gate.
2. **One rule, many consumers** — the age/program policy must live in ONE
   function; today it is scattered (card mode, submenu style, three MCP
   helpers) and the DIF-by-program check does not exist at all.
3. **A manager question must never crash** — the dead-topic deliver path
   (F-Z4a) is a DAILY state since the fix-2 12h sweep.
4. Standing rules: bilingual `_t` templates, structured logging, brain rules
   per `dev-ai-brain` (boundaries not examples), no cross-project imports.

**Success criteria.**
- Re-run Z1.2 (phone-only match found), Z1.4 (repeat confrontation suppressed
  after «нет, другая»), Z1.5 (pending remembered), F-Z8a (reuse-send succeeds
  without a brain-supplied passport id), F-Z4a (question delivered into a
  rebuilt topic), Z4.5 (both unread messages enumerated), Z9.6 (glossary per
  policy) — all clean.
- A 34-year-old donor request is refused by the brain BEFORE the confirm
  screen (Z8.2 inconsistency closed).
- A donor-program girl's card shows 💉 ДИФ red; the click explains why.
- Suite green; every new/changed path emits structured events.

**Out of scope.** The WAITING_* stranded-callback (pre-big-bang backlog block);
lab-access-mcp; Конвейер-2 doctor surfaces (the extensible `set_switch_program`
schema is built HERE, its doctor consumer is NOT); vision/reader changes;
prod deploy.

## 2. Decision — approach

Every item's target behaviour was decided by the OWNER in the разбор; this
design chooses the implementation shape. No weighted matrix — each fork had
≤2 real options with one dominant criterion (skill §7 short path):

- **D1 — one `program_age_block` function, render + MCP as consumers** (owner
  architecture verdict 07-08 verbatim: one rule — two consumers; one switch
  tool — two owners). Placement `apps/potential/services/program_age_block.py`
  (single-project → NOT `libs/`; the Конвейер-2 doctor reuses the MCP TOOL,
  not the module — if a second project ever imports the rule, it moves to
  `libs/` then).
- **D2 — tool-side age gates keep their CURRENT severity** (passport DOB
  first, anketa fallback, >40 refuses). The two-tier softening applies ONLY to
  the card (mode + paint + warning line). Rationale: the 🧪 dialog reads the
  passport anyway, so the tool gate always ends up passport-sourced at ✅;
  softening the tools would open a real dispatch hole for nothing.
- **D3 — identity answers become their own event types written by a
  not-confirm-gated tool** (`mark_messages_seen` precedent): the answer moment
  IS the fact; waiting for a later ✅ is exactly what lost it live (Z1.4).
  `IDENTITY_CHECK_PENDING` is KEPT for «подожди» (fold/card line/renderer
  already exist); new `IDENTITY_REFUTED` for «нет, другая». Suppression stays
  IN CODE (SQL), re-keyed to the reliable event — the fragile
  `contact_link_suspected{confirmed:false}` key dies.
- **D4 — `send_to_lab` resolves the latest passport row itself** (owner picked
  fork (б) of TODO #4): `passport_id` leaves the schema exactly like
  `contact_id` did in fix #1 (`c84958bf`) — the model never carries internal
  ids. A staleness belt mirrors the existing brain rule.
- **D5 — one Execute phase.** The 7 items are independent (no ordering
  dependencies beyond shared files); item 5 is the only large one (~3–4 plan
  tasks). Owner-confirmed scope 2026-07-08 (this session; TODO #8 withdrawn
  by the owner in the same review — «старые кнопки после /start» stays the
  2026-06-11 by-design behaviour).

## 3. Changes — overview

Presented to the owner 2026-07-08 (this session); adjustments: 5a approved
(«это верное решение»); glossary policy = **option (в)** — per-term
«expand?» column (recommended; owner review of THIS doc confirms it).

| № | Change (one line) | Where |
|---|---|---|
| 1 | Glossary expansion policy: per-term «Expand?» column — familiar abbreviations (КОК/ТТГ/ИМТ/ХГЧ/ЭКО) stay, ДИФ expands | brain `2-glossary.md` |
| 2 | `search_identity`: CODE supplies ALL the girl's phones; `phone` leaves the tool schema; SQL phone arms take an array + return WHICH phone hit | `mcp_producer_tools.py` · `identity_search.py` · brain `8-producer.md` |
| 3 | Identity-answer memory: tool `record_identity_answer(answer=refuted\|pending)` (NOT confirm-gated) → events `identity_refuted` / `identity_check_pending`; search suppression re-keyed to `identity_refuted`; pending matches returned FLAGGED (reminder, not re-confrontation); `record_identity_pending` retires | tools · `identity_search.py` · `advisor_context.py` · `fold.py` · brain |
| 4 | `send_to_lab` resolves the girl's LATEST passport itself (`passport_id` leaves the schema); refuses «none on file» and «stale > 60 days»; `8-producer.md` §On ✅ updated | `mcp_producer_tools.py` · `passport_repo` · brain |
| 5 | `program_age_block(...)` — ONE function; card two-tier (passport DOB>40 = hard AGE_STOP w/ owner button/popup spec; anketa-only>40 = soft ⚠️ line, card alive); 💉 ДИФ red BY PROGRAM (+⚠️ popup — check is NEW); 🥼🥼>31 rewired onto the function; MCP gates become consumers; advisor STATE carries the block line; brain refuses blocked asks BEFORE confirm; `set_switch_program` + `decided_by`/`reason` + NEW `program_switched` event (5a — the event does NOT exist today) | `services/program_age_block.py` (new) · `card_mode.py` · `fold.py` · `card_service.py` · `main_card.py` · `sub_track_b_menu.py` · handlers `card.py`/`submenu_handler.py` · `mcp_producer_tools.py` · `analysis_service.py` · `advisor_context.py` · `enums.py` · brain |
| 6 | `deliver_message` catches thread-gone → `mark_topic_swept` + `forget_thread` → `open_topic` (existing `prior` 1:1 rebuild) → redeliver once | `board_service.py` · `topic_service.py` (export) |
| 7 | Producer rule: enumerate EVERY unread lab message separately — only then `mark_messages_seen` | brain `8-producer.md` §Unread |

## 4. Detail

### 4.1 Glossary — per-term expansion policy (brain; owner fork → option (в))

**Live evidence.** Z9.6: the brain expanded «ДИФ → Диферелин» but kept «КОК»
and «ТТГ» while `2-glossary.md` demands «always use the correct expansion» —
the rule and the (sensible) behaviour disagree.

**Change.** `2-glossary.md` table gains an **Expand?** column; the preamble
becomes: the English-meaning column is for YOUR understanding; in output,
expand a term ONLY when its row says so — familiar abbreviations stay exactly
as the manager wrote them; never guess a different meaning.

| Term | Expand? |
|---|---|
| ДИФ / диф / DIF | yes → «Диферелин» / «Diferelin» |
| КОК / коки / kok | no — keep the abbreviation |
| ТТГ · ИМТ · ХГЧ · ЭКО | no — keep |
| сурмама · донор · реципиентка | naming lives in `dialog-output.md` Voice (fix-2 §4.1) — glossary row kept for meaning only |

**Acceptance:** re-run the Z9.6 phrase — «ДИФ» expands, «КОК»/«ТТГ» stay.
No code change; no tests (brain-only).

### 4.2 Identity search — code supplies the phones (#2; Z1.2/F-Z1b)

**Live evidence.** In ALL 4 passport reads the brain called `search_identity`
with `phone=None` — the rule says «(passport №, DOB, phone)» but the model
never threads it. The phone arm of the ladder (same girl, new passport after
marriage, same number) is dead in practice.

**Changes.**
- `_SEARCH_SCHEMA` (`mcp_producer_tools.py`): DROP the `phone` property — the
  girl's numbers are card data, code-supplied like `contact_id` (fix #1
  pattern). `passport_no` + `dob` stay model-supplied (they come from the
  read, not the card).
- `_run_search_identity`: fetch the card (`CardFetcher` — already resolved in
  the sub-container) and pass `phones=[p for p in card.phones]`.
- `IdentitySearchService.search(..., phones: Sequence[str])`: normalize each
  (`normalize_phone`, drop Nones/dupes); SQL `$3` becomes `text[]`; both phone
  arms (live + trash) switch to `ph.phone = ANY($3::text[])`. The `matches`
  CTE gains a `matched_phone` column (`ph.phone` on the phone arms, NULL
  elsewhere; `max()` in the agg) so `IdentityCandidate.matched_phone` names
  the ACTUAL number that hit (the confrontation bolds it) instead of the
  single input echo.
- Logging: `identity_search_completed` field `phone` → `phones` (list).
  Registry sync: `docs/system/apps/potential/logging-events.md`.
- Brain (`8-producer.md` §Identity): «Call `search_identity` (passport №,
  DOB — her phone numbers are added by the code, you never pass them).»

**Tests.** Service unit: phone-only hit via the 2nd of the girl's numbers →
candidate with `matched_on=("phone",)` and `matched_phone` = that number;
empty phones → no phone arm; schema drift-lock: `phone` absent from the tool
schema. **Acceptance:** Z1.2 re-run — same-phone/different-passport girl found.

### 4.3 Identity answers are remembered (#3; Z1.4/Z1.5/F-Z1a)

**Live evidence.** «нет, это другая» wrote NOTHING (`search
suppressed_refuted=0`, repeat confrontation on the next read); «подожди»
wrote `identity_check_pending`, but the suppression SQL reads
`contact_link_suspected{confirmed:false}` — an event only
`link_by_passport(confirmed_same_name=false)` writes, which the brain never
calls on a «no». The suppression key is unreachable → dead.

**Changes.**
1. **Tool** `record_identity_answer` (replaces `record_identity_pending` —
   registration, brain mentions, and tests move over): schema
   `{other_contact_id: int (required), answer: enum["refuted","pending"]
   (required), matched_on: string[]}`. **NOT confirm-gated** (like
   `mark_messages_seen`): the manager's answer in the dialog IS the fact; the
   confirm-gate is exactly what lost it live. `_no_contact` seatbelt stays.
   `answer="pending"` → `EventType.IDENTITY_CHECK_PENDING` (existing payload
   shape — fold/card-line/renderer untouched); `answer="refuted"` → NEW
   `EventType.IDENTITY_REFUTED` payload `{other_contact_id, matched_on}`.
   Logging `producer_tool_record_identity_answer_{started,completed}`.
2. **Suppression re-key** (`identity_search.py` SQL): the `refuted` EXISTS
   clause switches to `event_type = 'identity_refuted'` (same both-directions
   pair check). Refuted pairs stay FILTERED OUT in code (§D-4.12: a refuted
   pair is never re-asked); the `suppressed_refuted` log field keeps its name
   (it finally counts something real). The old `contact_link_suspected`-based
   key dies.
3. **Pending flag instead of silence** (closes the Z1.5 half): the search
   returns pending-pair candidates with a new `IdentityCandidate.pending:
   bool` (EXISTS over `identity_check_pending` newer than any resolution for
   the pair — same fold semantics as `pending_identity`). Brain rule: a
   `pending: true` match → ONE short reminder line («вопрос по личности с
   картой №N всё ещё открыт»), never a full re-confrontation.
4. **Fold** (`fold.py::compute_pending_identity`): `IDENTITY_REFUTED` for the
   same `other_contact_id` ALSO clears the pending card line (today only a
   later `contact_link_suspected` clears it).
5. **Advisor renderer** (`advisor_context.py::_EVENT_RENDERERS`):
   `IDENTITY_REFUTED` → `"identity answered: NOT the same person as contact
   {other_contact_id}"`.
6. **Brain** (`8-producer.md` §Identity confrontation): «нет, другая» → call
   `record_identity_answer(answer="refuted")` IMMEDIATELY, then proceed as a
   separate girl; «подожди/уточню» → `record_identity_answer("pending")` —
   the card shows the ⚠️ line until an answer; a later «yes» stays
   `link_by_passport(confirmed_same_name=true)` (unchanged).

**Tests.** Tool unit: refuted/pending write the right event, no confirm
needed; search unit: refuted pair filtered + counted, pending pair returned
flagged; fold unit: refuted clears the pending line; E2E: the Z1.4 sequence
(no → same passport again) → `found` excludes the refuted card.
**Acceptance:** Z1.4 + Z1.5 re-runs.

### 4.4 `send_to_lab` resolves the passport itself (#4; F-Z8a)

**Live evidence.** On a reuse-send the brain GUESSED `passport_id=1` (real:
13) → `refused: passport 1 not found` → the send is impossible in a fresh
dialog with a saved passport. STATE deliberately shows no internal id; the
schema demands one → guessing is designed-in.

**Changes.**
- `_SEND_SCHEMA`: DROP `passport_id` (property + required). The tool resolves
  `passports.latest_for_contact(contact_id)` (the exact pattern
  `set_switch_program` already uses):
  - no row → `refused: no passport on file — ask for a passport photo`;
  - row older than `PASSPORT_FRESH_DAYS` (60) → `refused: passport read on
    {date} is older than 2 months — ask for a fresh photo` (belt mirroring
    the brain rule + STATE verdict; Z3.4 behaviour, now enforced).
    `PASSPORT_FRESH_DAYS` moves to `apps/potential/common/constants.py`
    (one source; `advisor_context.py` imports it — today it lives there).
- The ownership check dies with the arg (`latest_for_contact` is
  contact-scoped by construction). The SENT_TO_LAB payload keeps
  `passport_id` (now the resolved id) — `reschedule_send`'s payload replay is
  untouched. `_run_send_to_lab_completed` logs the resolved `passport_id`.
- `reschedule_send` keeps reading `passport_id` from the previous payload
  (unchanged).
- Brain (`8-producer.md` §On ✅): step 2 becomes «`send_to_lab` SECOND — it
  finds her saved passport itself (no id to pass); it refuses when the
  passport is missing or stale — relay that (ask for a photo)». The fresh-read
  ordering stays: `link_by_passport` FIRST (so the just-read passport IS the
  latest row when the send resolves).

**Tests.** Unit: reuse path (passport saved in an earlier session, no link
call this turn) → send succeeds with the latest row; no passport → refuse;
61-day-old passport → refuse; fresh-read path: link inserts row → send picks
it. Schema drift-lock: `passport_id` absent. **Acceptance:** F-Z8a re-run
(girl 23) + Z3.2 retake.

### 4.5 `program_age_block` — one rule, every surface (#5; Z7/Z8.2 + разбор 07-08)

**Owner architecture (verbatim intent).** Nobody paints buttons by command:
the card re-derives colors from the DB on EVERY render; program changes go
ONLY through `set_switch_program`; the SAME code lock lives inside the tool;
the doctor (Конвейер-2) gets the SAME tool extended, not a new one.

**A. The function** — `apps/potential/services/program_age_block.py` (new):

```python
class AgeSource(StrEnum): PASSPORT = "passport"; ANKETA = "anketa"

@dataclass(frozen=True, slots=True)
class ProgramAgeBlock:
    age: int | None
    source: AgeSource | None          # which age we are looking at
    full_stop: bool                   # PASSPORT age > 40 → hard stop
    soft_age_warning: bool            # ANKETA-only age > 40 (no passport DOB)
    donor_blocked: bool               # donor programs closed
    donor_blocked_by: Literal["age", "doctor"] | None
    dif_blocked_by_program: bool      # effective program ∈ {donor, surrogate_donor}

def compute_program_age_block(
    *, dob: date | None, anketa_age: int | None,
    effective_program: str | None, donor_rejected: bool,
    today: date | None = None,
) -> ProgramAgeBlock: ...
```

Pure function; reuses `age_from_dob`/`business_today` (timezone rule 4),
`DONOR_AGE_MAX_INCLUSIVE`/`SURROGATE_AGE_MAX_INCLUSIVE`. `donor_blocked` =
`donor_rejected` (by="doctor") or age > 31 (by="age"; passport-first age).
`dif_blocked_by_program` uses the EFFECTIVE program
(`compute_effective_program` — a 🥼🥼-rejected pure donor is display-time
surrogate and MAY take DIF, per pipeline knowledge).

**B. Card mode — two tiers by age source (§D-4.13 revised).**
- `card_service.py` computes the block (it holds contact + events) and passes
  it into `fold_card_states(..., block=...)`; `compute_card_mode` flips to
  `block.full_stop` (was: any display-age > 40). The LIST path passes None —
  AGE_STOP stays card-only (unchanged).
- **Behaviour change:** anketa-only >40 (no passport DOB) is NO LONGER
  AGE_STOP — the card renders NORMAL with a warning line under the header:
  `⚠️ По анкете ей {N} — подтвердите возраст паспортом` /
  `⚠️ Anketa bo'yicha u {N} yoshda — yoshini pasport bilan tasdiqlang`
  (new `_t` template + UZ-branch test), 🧪 open — the passport gets read
  there; an anketa typo no longer bricks the girl. The send itself stays
  gated (D2: tool severity unchanged).
- `age_stop` recomputes on every render already (fold per fetch) — the owner
  requirement «пересчитывается на КАЖДОМ рендере» holds by construction.

**C. AGE_STOP keyboard + popup (hard tier; owner spec verbatim).**
- BLUE stay: «◀ К списку», «🗑 В архив», «✏️ Изменить» (already blue).
- RED: both track rows, «🔖 Другое», «💉 ДИФ», «✈️/final», «🔄 Передать»
  (already red) **+ «↩️ В обзвон» (today via `_archive_callback_buttons` —
  the AGE_STOP branch builds its own pair: return=danger ALWAYS,
  archive=primary ALWAYS)**.
- Popup rewritten (`MainCardTemplates.popup_age_stop`), 🔴 first:
  `🔴 По паспорту ей {age} — программы доступны до 40. Проверьте данные
  через ✏️ или отправьте в архив.` / UZ mirror. Stays a toast
  (middleware.md §5: never a modal alert).

**D. 💉 ДИФ red BY PROGRAM (check is NEW — today the dispatcher and render
ignore the program entirely).**
- `main_card.py`: `style_dif` — `block.dif_blocked_by_program` paints
  «danger» EXCEPT when the DIF track is already active (an in-flight DIF
  keeps its «success» so the manager sees she can still manage it — mirrors
  the dispatch-guard exemption below).
- `handlers/card.py` DIF dispatch: guard BEFORE opening the picker, and ONLY
  on the schedule-a-NEW-DIF path (track-D dif state empty/closed) — an
  ALREADY-active DIF sub-card stays reachable (cancel/complete of a DIF
  scheduled before a program switch must remain possible). Popup (⚠️ per the
  owner's icon ruling: partial block):
  donor: `⚠️ Донорам ДИФ не колют — программа «донор»` / UZ;
  surrogate_donor: `⚠️ ДИФ при «сурмама и донор» колют позже в Киеве — здесь
  не назначаем` / UZ. (TODO #5B said 🔴+текст, the later icon paragraph
  assigns ⚠️ to partial blocks — ⚠️ wins as the newer specific ruling.)
- Marking an ALREADY-injected DIF in history is unaffected (the guard is on
  the dispatch entry, same as the age guard).

**E. 🥼🥼 donor threshold — rewire, don't rebuild.** `sub_track_b_menu.py::
_doctor_2nd_btn_style` + `submenu_handler.py` popup already paint/block >31;
both switch to `block.donor_blocked` (identical threshold; adds the
donor-rejected-by-doctor case the style missed) and the popup text unifies
under ⚠️ (`popup_donor_age_limit` kept, icon checked).

**F. MCP gates become consumers + the extensible switch tool (5a).**
- `_age_blocked` / `_donor_age_blocked` / `_program_gate`
  (`mcp_producer_tools.py`) re-implement as thin wrappers over
  `compute_program_age_block` — same `ProducerMsg` refusal texts, same
  severity (D2), `reschedule_send` stays age-only (its documented exception).
- `_PROGRAM_SCHEMA` gains `decided_by: enum["manager","doctor"]` (optional,
  default "manager"; the producer brain never sends "doctor" — the Конвейер-2
  doctor brain will) and keeps `full_ru`/`full_uz` as the switch REASON —
  required when the program actually CHANGES (prev non-null and different),
  optional on first set.
- **5a — NEW event** (the spec assumed it exists; it does not —
  `set_program_type` only updates the column): on a successful
  `set_switch_program`, append `EventType.PROGRAM_SWITCHED` payload
  `{program, prev_program, decided_by, full_ru, full_uz}`; the implicit
  program persist inside `send_to_lab` (review [10] branch) appends the same
  event with `decided_by="manager"` and the dispatch as reason context.
  `apply_donor_ok_program` (doctor-2nd verdict) is NOT touched — its own
  event already tells the story. Advisor renderer:
  `"program switched: {prev} → {program} (decided by {decided_by})«reason»"`.
  Fold/`compute_effective_program` unchanged (the COLUMN stays authoritative;
  the event is history). Registry sync: logging-events + system spec.
- Refusal voice for the doctor gate (owner): when `donor_blocked_by="doctor"`
  the brain relays «врач запретил — донорство закрыто» (ProducerMsg
  `DONOR_REJECTED_FINAL` already carries this; kept).

**G. The brain refuses EARLY (closes Z8.2 inconsistency).**
- `advisor_context.py` CURRENT STATE gains ONE composed line from the same
  function (MANAGER scope only), e.g.:
  `age/program blocks: donor programs closed (age 34 > 31)` ·
  `all programs closed (passport age 46 > 40)` ·
  `anketa age 43 unconfirmed — needs a passport` ·
  `DIF: blocked by program (donor)`; absent when nothing is blocked.
- `8-producer.md` new §Program & age blocks: «STATE carries the computed
  blocks. When the manager asks for something a block forbids (send as donor,
  switch to donor, a DIF promise), refuse IN WORDS IMMEDIATELY — before any
  confirm screen — and say the unblock path (paint the same fact the card
  paints). The tools enforce the same rule on ✅; never rely on that instead
  of answering early.» This covers BOTH the analyses dialog and the «напиши
  врачу поменять программу» phrasing (layer 2 of the owner's три слоя).

**Tests.** Function unit (parametrized: 40/41 boundary × source, 31/32
boundary, donor_rejected, effective-program DIF matrix incl. rejected-donor
downgrade); mode unit: anketa-only 46 → NORMAL + warning line, passport 46 →
AGE_STOP; keyboard unit: AGE_STOP return=red/archive=blue; DIF red for both
donor programs + popup per program; MCP wrappers: same refusals as today
(regression pins) + switch writes `program_switched` with reason/decided_by;
advisor unit: STATE block line renders per case; UZ-branch template tests.
**Acceptance:** Z7.1/Z7.2 re-runs (unchanged refusals), Z8.2 re-run — the
34-year-old switch request is refused BEFORE the confirm.

### 4.6 Deliver into a dead topic → rebuild + redeliver (#6; F-Z4a)

**Live evidence.** `deliver_to_topic` → `deliver_message` → `send_message`
into thread 16 (DB still holds `topic_thread_id=16`, Telegram topic deleted)
→ `TelegramBadRequest: message thread not found` → `mcp_tool_crashed`, red
trace, question NOT delivered. With the 12h sweep this is a NORMAL daily
state, and a hand-deleted topic or a sweep race leaves the same stale id in
DB/Redis (`open_topic`'s «already live» branch trusts `send.topic_thread_id`;
`ensure_personal_topic` trusts the Redis `topic:thread:*` cache).

**Change** (`board_service.py::deliver_message`, girl-topic path only — the
General thread 1 cannot be deleted): wrap the send loop; on
`TelegramBadRequest` matching thread-gone — reuse `topic_service.py`'s
`_THREAD_GONE` list via a small exported helper `is_thread_gone(exc)` (the
private `_is_thread_gone` already exists; export it) — do ONCE:
1. `logger.warning("lab_deliver_thread_gone", lab_id, send_id, thread_id)`;
2. `await self._repo.mark_topic_swept(send_id)` — NULL the thread + the
   `topic_deleted` event (DB truth aligned);
3. `await self._topics.forget_thread(group_id, key=f"send:{send_id}")` —
   drop the Redis cache (else `ensure_personal_topic` returns the dead id
   right back);
4. `thread_id = await self.open_topic(send_id, operator_id=0)` — the existing
   `prior` branch rebuilds 1:1 (anchor card + pin + `topic_created` restore
   semantics);
5. redeliver files + text into the new thread.
A SECOND thread-gone in the same call propagates as today (error topic) — no
retry loop. All other exceptions unchanged (GroupSender already absorbs 429s;
business BadRequests pass through, fix-1 D1).

**Tests.** Unit: first send raises thread-gone → swept + cache-forgotten +
rebuilt + redelivered, one `lab_deliver_thread_gone`, manager gets the normal
`delivered` result; double thread-gone → raises; General path untouched.
**Acceptance:** F-Z4a re-run — delete the girl's topic by hand, ask a lab
question → answer lands in a rebuilt topic, manager sees success.

### 4.7 Enumerate every unread message (#7; Z4.5 — brain rule only)

`8-producer.md` §Unread lab messages — first duty, revised: «When STATE shows
unread lab messages, START by relaying EVERY unread message to the manager —
each one, translated, on its own line; never a summary, never a selection.
Only after ALL of them are shown call `mark_messages_seen`.» (Live: 2 unread
→ the brain showed one, «натощак к 9:00» died with the badge.)
**Acceptance:** Z4.5 re-run with 2 seeded messages → both lines shown, then
the badge clears. No code change.

## 5. Grill results (pre-mortem / red-team / inversion)

1. **Wrong passport dispatched after a failed link (item 4).** ✅ turn: the
   brain reads a NEW passport, `link_by_passport` refuses (bad arg), the brain
   ignores the refusal and calls `send_to_lab` → the tool silently resolves
   the girl's PREVIOUS (fresh-enough) passport row → send goes out with
   yesterday's passport. Today the same mistake dies loudly (no id). Partly
   inherent to auto-resolve. Mitigations: the brain rule keeps «relay a
   refusal, never continue»; the send result + `producer_tool_send_to_lab_
   completed` log carry the resolved `passport_id` (audit trail); staleness
   belt caps the damage window at 60 days. Accepted residue (owner-visible on
   the confirm: the passport line still shows what was READ).
2. **The brain never calls `record_identity_answer` (item 3).** The whole fix
   rides one brain rule. Mitigated: the rule is imperative + the tool is
   frictionless (no confirm); acceptance re-runs Z1.4/Z1.5 live; a missed
   call is self-evident (repeat confrontation returns). E2E can't pin brain
   behaviour (testing.md #25) — live acceptance is the pin. Accepted.
3. **A wrong «нет» hides a real duplicate forever (item 3).** Refuted pairs
   are never re-shown (§D-4.12 unchanged). The HISTORY line «identity
   answered: NOT the same person as contact N» stays visible to manager
   questions and to the brain; a deliberate re-link remains possible via
   `link_by_passport(linked_contact_id=…)` if the manager insists. Accepted
   (the manager's explicit answer is authoritative by design).
4. **Two-tier softening opens a dispatch hole (item 5).** Red-teamed: tools
   KEEP passport-first-else-anketa >40 refusal (D2), and `send_to_lab`
   requires a passport row — an anketa-46 girl cannot be dispatched without a
   read passport; if the passport shows ≤40 the anketa typo is corrected by
   `link_by_passport`'s DOB update. No hole. The one behaviour change
   (anketa-46 card is alive) is the owner's explicit intent.
5. **`program_age_block` drifts from `ProducerMsg` texts (item 5).** The
   function returns FLAGS, not texts — each consumer keeps its own wording
   (popups `_t`, refusals `ProducerMsg`), so no cross-surface text coupling.
   Regression pins on the existing refusal strings keep the MCP wrappers
   honest.
6. **Rebuild loop / duplicate posts on redeliver (item 6).** Bounded: ONE
   rebuild attempt per deliver call; a second thread-gone raises to the
   existing `mcp_tool_crashed` choke point. Partial resend duplicates are
   impossible in practice — the dead topic (with any half-delivered files) is
   GONE; the rebuilt topic receives the full message again. GroupSender
   ordering keeps anchor-before-question.
7. **Inversion — what would guarantee failure:** letting the brain carry ids
   or persistence duties (items 3/4 remove the last two cases); painting
   buttons imperatively on events instead of deriving from state (item 5
   derives on every render); retry-looping the rebuild (item 6 caps at one).
   None present.
8. **Prerequisite feasibility:** no owner-side setup, no new external
   services, no migrations (`candidate_events.event_type` is free-form text;
   new event types ride the JSONB payload rule — database.md §20 adding
   keys is safe). No load-bearing external bets remain (the Telegram
   thread-gone error shape is pinned by live capture F-Z4a).

## 6. Self-review

Passed 2026-07-08 (author, main context): duplication — the age/program rule
collapses 4 scattered checks into one function; §4.5E reuses the existing
submenu machinery instead of rebuilding; contradictions — TODO #5B's 🔴 vs the
icons paragraph's ⚠️ resolved in favour of the newer specific ruling (§4.5D,
flagged); the «событие в историю (есть)» spec discrepancy verified against
code and resolved as 5a (owner approved this session); scope — 7 independent
items, one Execute phase (D5), item 5 decomposes into function/render/MCP/brain
plan tasks; every item carries live evidence, verified file paths, named tests
AND a named acceptance re-run; conventions — new types are
StrEnum/frozen-dataclass/Literal, new UI strings `_t` with UZ-branch tests,
new log events named per item with registry sync, no cross-project imports
(the potential rule module stays in `apps/potential`). External facts: the
Telegram thread-gone error shape from live capture F-Z4a; no other external
dependencies. Decision-reversal sweep for the withdrawn TODO #8: this doc
carries zero build items for it; «old buttons after /start» remains the
recorded 2026-06-11 by-design behaviour (memory + design untouched elsewhere).

## 7. Out of scope

- WAITING_* stranded callback (pre-big-bang backlog block) — untouched.
- `lab-access-mcp`, Конвейер-2 doctor brain/surfaces (only the tool schema
  seam is laid here), vision/reader routing (fix-2b), deploy.
- The «Другое»-blocker card behaviour, treatment surface, WhatsApp/obzvon
  surfaces — untouched.
- Прогоны 21–31 findings — none (flood covered by fix-1 #14).
