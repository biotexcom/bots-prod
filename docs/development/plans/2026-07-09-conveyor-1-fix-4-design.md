# conveyor-1-fix-4 — design

Round-4 of the Конвейер-1 fixes: the open findings of TWO live acceptances —
fix-2a (2026-07-08/09) and fix-2b+fix-3 (2026-07-09), both on LAB. Evidence:
`others/acceptance/conveyor-1/solution-packet.md` + `runs/2026-07-08_fix-2a/` +
`runs/2026-07-09_fix-2b-3/` (gitignored). Foundation:
`2026-07-02-conduit-0-foundation-design.md`. Prod is pre-big-bang — NO deploy
from this phase. Owner decisions per item were stamped 2026-07-09 (in the seed);
this design closes the remaining HOW-forks.

## 1. Problem

**Context.** The conveyor-1 stack (producer dialog, lab board, vision, advisor
context) works end-to-end, but the two acceptances left 10 findings: one broken
disaster-recovery path (the Claude vision fallback), one false-failure banner on
a working feature, one guard hole on a "blocked" button, and a tail of
brain-text, rendering and template defects.

**Decision drivers.** (a) The fallback eye must actually read during a Gemini
outage — that is its whole purpose. (b) The system must never tell a manager
"failed" after a successful action (trust). (c) A red button must behave red
(guard == paint). (d) The brain's HISTORY must be reconstructable and in
business time. (e) Fix classes, not instances — each fix carries a test or
drift-lock where one is possible.

**Success criteria.** Broken-Gemini live run: a clean form is READ by the Claude
eye (not "unreadable"). Girl-bound AND general lab questions: no banner, no
`brain_dialog_outcome_missing`. AGE_STOP card: every danger button pops, none
opens a flow. HISTORY renders reschedules/period events with kind + date, dated
in Tashkent. A dob-less passport save is refused everywhere. Popup texts match
the owner's wording.

**Out of scope.** §7.

## 2. Decision

All items are two-option calls (no weighted matrix — reasons inline in §4):

- **#1** deliver-outcome truth = DB arm for girl-bound + code-set ToolSignal for
  general (rejected: seatbelt exemption keyed off the model's reply — model-
  controlled, exactly what C7 distrusts).
- **#5** two steps as owner decided: turn-cap raise NOW + direct content blocks
  NEXT, with agentic-Read kept as size-guard degradation (spike-proven direct
  input; see §4.5).
- **#7** renderer-side chain-chase + `_DATE_KEYS` additions (rejected:
  writers-add-kind — heals only future rows; prod already holds historical
  payloads in these shapes).
- **#9** refusal enforced in `PassportApplyService` (single choke point for all
  current and future callers), translated to a brain refusal at the tool.

## 3. Changes — overview

| № | Sev | What changes | Where |
|---|---|---|---|
| 1 | HIGH | Deliver counts as a confirm outcome: `outcome()` gains a post-snapshot `LAB_MESSAGE(direction="manager")` arm; `_run_deliver_to_topic` sets a new code-set `ToolSignals.deliver_committed`; `outcome_ok` consults it for the event-less general deliver | `apps/potential/services/producer_outcome.py` · `apps/potential/mcp_producer_tools.py` · `libs/llm/mcp/registry.py` · `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py` · `libs/flows/brain_dialog.py` (comment) |
| 2 | LOW | Producer brain: named-weekday resolution rule + weekday printed on the confirm date (belt) | `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` |
| 3 | LOW | Lab-operator brain: "video that is not an ultrasound" → `is_ultrasound=false`, never `unreadable=true` | `ai/surfaces/lab-operator/CLAUDE.md` |
| 4 | LOW | Lab-operator brain: `seen_description` 100% Latin — transliterate Cyrillic abbreviations, as-printed names, units | `ai/surfaces/lab-operator/CLAUDE.md` |
| 5 | HIGH | Vision fallback repair: (а) `max_turns=10` for the document-reader manager; (б) direct image/PDF content blocks via streaming input (`send(..., media=…)`), agentic-Read kept as oversized-file degradation; (в) broken-Gemini live verification | `libs/providers/vision.py` · `libs/llm/engine/claude_process_manager.py` · `libs/vision/claude_reader.py` |
| 6 | MED | AGE_STOP: `RETURN_TO_QUEUE` joins the popup guard; ONE shared frozenset for paint+guard; behavioural drift-lock "danger == popup" | `apps/potential/features/potential_pipeline/handlers/card.py` · `render/main_card.py` · callbacks module (constant home) + new test |
| 7 | MED | Advisor HISTORY: add `new_scheduled_date`/`period_date` to `_DATE_KEYS`; resolve missing `kind` by chasing `previous_event_id` over the FULL event list; writer-payload render drift-lock | `apps/potential/services/advisor_context.py` + new test |
| 8 | MED | HISTORY line dates in Tashkent: `ev.created_at.astimezone(TASHKENT).date()` + night-event test + `timezone.md` registry row (applied-sync) | `apps/potential/services/advisor_context.py:215` · `.claude/rules/timezone.md` |
| 9 | LOW | Belt: refuse saving a passport with `dob=None` — new domain error raised in `PassportApplyService.apply`, tool translates to a refusal ("re-shoot") | `apps/potential/services/passport_service.py` · `apps/potential/errors.py` (or local) · `apps/potential/mcp_producer_tools.py` |
| 10 | LOW | Popup texts: `popup_age_stop` drops the 2nd sentence; `popup_dif_blocked_donor` → RU «⚠️ Донорам ДИФ не колется» / UZ «⚠️ Donorlarga DIF qilinmaydi» | `apps/potential/features/potential_pipeline/templates/main_card.py:154,:169` + UZ-branch tests |

Single phase — all items are small and independent; Execute orders them
HIGH → MED → LOW (5, 1, 6, 7, 8, 9, 2, 3, 4, 10).

## 4. Detail

### 4.1 (#1, F-2A-2) A delivered lab question must count as a confirm outcome

**Verified root cause.** `ProducerOutcomeService.outcome()` recognizes only
SENT_TO_LAB / CONTACT_LINK_SUSPECTED / ACTION_CANCELLED / program change / new
passport row. `_run_deliver_to_topic`:
- girl-bound (`general` absent/false): writes `EventType.LAB_MESSAGE` with
  `payload["direction"]=="manager"` — not an arm → `ok=False`;
- general (`general: true`): writes **no event at all** (girl-less messages have
  no event home — C26, `contact_id NOT NULL`) → nothing for ANY DB arm to see.

So the C7 seatbelt fires `brain_dialog_outcome_missing` + the red banner after a
successful delivery — for both shapes.

**Fix — two truth anchors, both code-set (the model can fake neither):**
1. **DB arm (girl-bound).** In `outcome()`: a post-snapshot event with
   `event_type == LAB_MESSAGE` **and** `payload.get("direction") == "manager"`
   → `ConfirmOutcome(ok=True, sent=False)`. The direction filter is mandatory:
   lab-direction LAB_MESSAGE rows are written by the receive loop, are NOT
   confirm-gated, and could land concurrently — they must not fake an outcome
   (same reasoning that excluded PARTNER_MESSAGES_SEEN).
2. **ToolSignal (general).** New field on `ToolSignals`
   (`libs/llm/mcp/registry.py`): `deliver_committed: bool = False`. A NEW field,
   not `delivered_message_id` — that field has an existing consumer semantic
   (duplicate-reply suppression) and must not be overloaded.
   `_run_deliver_to_topic` sets `ctx.signals.deliver_committed = True`
   immediately after `dispatcher.deliver()` returns (BEFORE the event append:
   if the girl-bound event write crashes after a real Telegram delivery, the
   truthful answer is still "delivered" — no false banner after a real
   dispatch, same principle as `brain_dialog_success_render_failed`).
   In `on_confirm` (`producer_dialog.py`), `outcome_ok()` becomes: DB outcome
   first; if `not out.ok and tool_context.signals.deliver_committed` → treat as
   `ok=True, sent=False`.

**Trust-contract note (update the C7 comments).** "The DB outcome is the truth —
ToolSignals and the brain's reply text never are" becomes: *a committed DB trace
OR a code-set post-success delivery signal is the truth; the brain's reply text
never is.* The signal is set by our tool code strictly after a successful
Telegram API call — it is as model-proof as a DB row; it exists because a
girl-less deliver has no DB home. `ToolSignals` is per-confirm (a fresh
`ToolContext` is constructed in `on_confirm`), so no stale flag can leak across
turns — a test asserts the context is fresh per confirm.

**Tests.** Unit: outcome() girl-bound deliver arm (incl. the direction filter —
a post-snapshot lab-direction message alone stays `ok=False`); adapter-level:
general deliver → signal → no banner; E2E: girl question and general question →
message delivered, no `brain_dialog_outcome_missing`, no banner.

### 4.2 (#2, F-2A-3) "This Friday" resolved to Saturday

Brain-only. `8-producer.md` already says "Resolve relative dates against TODAY"
— insufficient for named weekdays (live: Thursday + «эта пятница» → +2 days).
Add to §Appointment date:
- a named-weekday rule: *derive TODAY's weekday from the TODAY date; «эта/в
  эту пятницу» = the NEAREST upcoming Friday strictly after TODAY (TODAY
  Thursday 2026-07-09 → Friday 2026-07-10, NOT the 11th); same for every named
  weekday; «следующая пятница» = the Friday of the FOLLOWING week*;
- a worked example (the exact live failure as the counter-example);
- a belt on the confirm: *always print the weekday next to the resolved date
  («пятница, 10 июля»)* — the manager instantly catches a wrong resolution.
Verification: live acceptance re-run of the R2-scenario (no unit test can pin a
model behaviour; the belt makes the residual visible).

### 4.3 (#3, F-2A-4) Non-ultrasound video must say "not an ultrasound"

Code already deterministic (`slotting.py:161` rejects
`FileVerdict.NOT_AN_ULTRASOUND` when `is_video and is_ultrasound is not True`),
BUT `unreadable` is checked first (`:148`) — and the brain maps "video, but not
an ultrasound" to `unreadable=true`, so the УЗИ gate never fires. Brain-only
fix in `ai/surfaces/lab-operator/CLAUDE.md` (the file bullets): a video that
read-file reports as NOT an ultrasound → `record-analysis` with
`is_ultrasound=false` (and `unreadable` NOT set); `unreadable=true` is reserved
for a file (form OR video) that genuinely could not be read. The existing
template `_STATUS_LINES[FileVerdict.NOT_AN_ULTRASOUND]` («Bu UZI videosi emas»)
then renders. Verification: O3 re-run (not_uzi.mp4 asset) at acceptance.

### 4.4 (#4, F-2A-5) Cyrillic leaks in the Uzbek per-file line

Brain-only, `ai/surfaces/lab-operator/CLAUDE.md` §Language: extend the 100%
Latin rule to explicitly cover `seen_description` content copied FROM the
document: transliterate Cyrillic abbreviations («УЗИ» → «UZI»), as-printed
patient names («Рахмонова Озода» → «Rahmonova Ozoda»), and units («мМЕ/л» →
«mME/l», «п/зр» → «p/zr») — the rule is absolute: zero Cyrillic characters even
when the source document prints Cyrillic. Verification: DB retro-scan of
`lab_sends.snapshot->trail` after the next acceptance run.

### 4.5 (#5, F-fix2b-live-1) The Claude vision fallback must actually read

**Verified root cause.** `providers/vision.py` builds the document-reader
`ClaudeProcessManager` without `max_turns` → default **3**
(`claude_process_manager.py:123`); `claude_reader.py::_run` sends only a disk
path, forcing the brain through the agentic `Read` tool; the loop hits
`error_max_turns` → structured `unreadable` → false «пришлите чётче» on a good
form. The path never ran in normal operation (Claude is the fallback), so it
was never caught.

**External facts (verified 2026-07-09, not recalled).**
- Spike `others/spike_fix4_direct_image.py` against the real document-reader
  brain, SDK 0.2.95 + bundled CLI: streaming-input content blocks are accepted
  for BOTH `{"type":"image","source":{"type":"base64",…}}` (PNG passport →
  full extraction, `num_turns=1`, $0.09) and
  `{"type":"document","source":{"type":"base64","media_type":"application/pdf",…}}`
  (PDF form → full parameter table, `num_turns=1`, $0.06). Zero tool
  round-trips.
- context7 (claude-agent-sdk docs, `agent-sdk/streaming-vs-single-mode` +
  `agent-loop`): image blocks in streaming input are the documented direct-
  attachment path; single-message mode does NOT support attachments; one turn =
  one assistant round-trip incl. its tool calls; cap hit →
  `ResultMessage.subtype == "error_max_turns"`. The `document` block is NOT
  shown in CLI docs (spike-proven only) — hence the degradation path below.
- Size limits (Messages API): ~3.75MB raw / 5MB base64 per image; 32MB request
  cap. Not enforced by the CLI docs — treat as the guard threshold.

**Fix (owner-decided two steps + a degradation belt):**
- **(а) NOW:** pass `max_turns=10` when constructing the document-reader
  manager in `providers/vision.py` (headroom over the worst honest agentic
  read; still a loop bound). One line + a provider test.
- **(б) NEXT:** hand the file directly. `ClaudeProcessManager.send()` gains an
  optional keyword `media: MediaAttachment | None = None`
  (`MediaAttachment` = frozen dataclass: `data: bytes`, `media_type: str`,
  `kind: Literal["image","document"]`). When set, `send` wraps
  `query(prompt=<async gen>)` yielding ONE streaming-input user message whose
  `content` is `[{"type":"text",…}, {image|document block, base64}]`; when
  None, behaviour is byte-identical to today (plain string prompt) — zero
  change for every other surface. `ClaudeVisionReader._run` maps:
  `image/*` → image block; montage JPEG → image block; `application/pdf` →
  document block.
- **Degradation belt (grill §5.2/§5.3):** if the file exceeds the guard
  (image > 3.5MB raw, pdf > 30MB) — or `media` is a mime we cannot block-type —
  fall back to today's disk-path prompt (now viable with `max_turns=10`).
  Deterministic, unit-testable. The agentic path is therefore kept as code,
  not deleted.
- **(в) Verification (mandatory, owner):** live broken-Gemini run
  (`run_dev_brokengem.sh` + the raster form from
  `runs/2026-07-09_fix-2b-3/artifacts/`) → the Claude eye READS the good form;
  plus the not-file-specific reads (photo, PDF, video montage) in the same run.

**Tests.** Unit: `send(media=…)` builds the exact block shape (transport-level
assert via a fake transport/spy); size-guard branch; `_run` mime→block mapping;
`max_turns=10` asserted on the built options. Suite never spawns a real CLI
(testing.md §25) — the real proof is (в).

### 4.6 (#6, F-fix3-live-1) Red «В обзвон» must pop, not act

**Verified root cause.** The AGE_STOP keyboard paints RETURN_TO_QUEUE danger
(`render/main_card.py:332-336`), but the guard set in `_blocking_popup`
(`card.py:69-71`) is `_TRACK_ACTIONS | {TRANSFER}`, and the RETURN_TO_QUEUE arm
(`card.py:384-423`) checks doctor-rejected / active-tracks / REJECTED — never
AGE_STOP.

**Fix.**
- One shared constant next to `CardAction` (the callbacks module — both the
  render and the handler already import it; no new import cycle):
  `AGE_STOP_BLOCKED_ACTIONS: frozenset[CardAction]` = {PERIOD, PERIOD_MENU,
  ANALYSES, ANALYSES_MENU, OTHER, FLIGHT, DIF, TRANSFER, RETURN_TO_QUEUE}.
- `_blocking_popup` AGE_STOP branch and the AGE_STOP keyboard's danger styling
  both derive from it; the RETURN_TO_QUEUE arm gets an AGE_STOP check FIRST
  (`callback_answer.text = popup_age_stop(…)`, log `action_blocked_popup`,
  return — flow not entered). TRANSFER keeps its own handler check (already
  guards AGE_STOP).
- **Behavioural drift-lock (owner: worth more than the fix).** Set-equality
  alone can go green with a missing guard (grill §5.4): the test is
  parametrized over every action in `AGE_STOP_BLOCKED_ACTIONS` — invoke the
  real handler(s) on an AGE_STOP card and assert a popup is answered AND no
  flow/state change happened; plus one assert that the AGE_STOP keyboard's
  danger-styled callback actions == `AGE_STOP_BLOCKED_ACTIONS` (paint side).
  A future red button either joins the frozenset (and thus the behavioural
  sweep) or the paint assert fails.

### 4.7 (#7, K-1) HISTORY must not render "action rescheduled to ?"

**Verified root cause.** `advisor_context.py`: `_DATE_KEYS` lacks
`new_scheduled_date` (doctor reschedule, `analysis_service.py:429`) and
`period_date` (period completion, `period_service.py:78`); those payloads also
carry no `kind` — deliberately (folds chain by `previous_event_id`), so `_kind`
falls to generic "action".

**Fix (renderer-side — heals historical prod rows too; writers untouched, fold
contract untouched):**
- add `"new_scheduled_date"` and `"period_date"` to `_DATE_KEYS` (ordered with
  the other `new_*` keys first);
- kind chain-chase: before rendering, for a payload with no `kind` but a
  `previous_event_id`, resolve the effective kind by walking the chain through
  an id→event index built from the **FULL `card.events` list, not the
  `_current_cycle` slice** (grill §5.1: a reschedule in cycle N legitimately
  chains into cycle N-1); bounded walk (visited-set + ≤10 hops) against corrupt
  payload loops; unresolvable → today's generic fallback. Implementation shape:
  a pre-resolution helper that injects the resolved kind into a payload copy —
  the `_EVENT_RENDERERS` table stays untouched.
- **Drift-lock:** a parametrized test enumerating EVERY `ACTION_*` writer
  payload shape in the services (period, coke, analysis/doctor, other, DIF,
  flight — the literal dicts they `append`) and asserting each renders with a
  concrete kind and no `?`/bare "action" — new writers must register their
  shape or the enumeration test is extended (mirrors the `_DATE_KEYS` comment
  contract).

### 4.8 (#8, S-1) HISTORY dates in Tashkent

`advisor_context.py:215`: `ev.created_at.date()` →
`ev.created_at.astimezone(TASHKENT).date()` — the exact pattern already used in
`_passport_part` (`:259`). Test: a 21:30 UTC event renders as the NEXT day
(02:30 Tashkent), with an explicitly tz-aware UTC fixture (grill §5.5: naive
fixtures make `astimezone` system-tz-dependent). Registry sync (same change,
applied-sync exception): add the advisor HISTORY line row to
`.claude/rules/timezone.md`'s table.

### 4.9 (#9, K-2) Belt: a passport without a DOB is not saved

**Verified root cause.** `PassportApplyService.apply` accepts `dob=None` (a new
№ inserts a dob-less row; the contact keeps its old `date_of_birth` via
COALESCE) → `contact_passports.dob` (used by the send/reschedule age gates,
`mcp_producer_tools.py:405,761`) and `contacts.date_of_birth` (used by the card,
`card_service.py:65`) can diverge: card shows AGE_STOP while the gate falls back
to the anketa age and may pass.

**Fix (strict, per owner: «нечитаемый паспорт не принимаем»):**
- new domain error `PassportDobMissingError` (potential errors module);
  `PassportApplyService.apply` raises it when `dob is None` — the single choke
  point, covering every future caller (grill §5.6), including the reuse path
  (a dob-less RE-read of a known passport is still an unreadable read: it must
  not refresh passport freshness off a read we could not verify);
- `link_by_passport` tool catches it → refusal (`ProducerMsg` English constant:
  the DOB was not readable — ask the manager for a clearer photo; the brain
  already knows how to ask for a re-shoot);
- tests: service raise; tool refusal text; the divergence scenario (new № with
  dob=None) asserted refused.

Invariant gained: every saved passport carries a DOB → the newest passport row
and `contacts.date_of_birth` cannot disagree through the passport path.

### 4.10 (#10) Popup text edits (owner wording, verbatim)

`templates/main_card.py`:
- `popup_age_stop` (:154): drop the second sentence. RU «🔴 По паспорту ей
  {age} — программы доступны до 40.» / UZ «🔴 Pasport bo'yicha u {age} yoshda —
  dasturlar 40 yoshgacha.»
- `popup_dif_blocked_donor` (:169): RU «⚠️ Донорам ДИФ не колется» / UZ
  «⚠️ Donorlarga DIF qilinmaydi».
UZ-branch template tests updated; `popup_dif_blocked_surrogate_donor` untouched.
Knowledge-sync: grep the qa-assistant manager skills for the old wordings at
Execute; sync if cited.

## 5. Grill results (pre-mortem + red-team → mitigations)

1. **Chain-chase misses cross-cycle parents** (#7): `_current_cycle` slices away
   the `ACTION_SCHEDULED` a reschedule chains to → kind stays generic. →
   MITIGATED IN DESIGN: index built from the full event list; bounded walk.
2. **Direct content blocks are version-coupled** (#5б): the `document` block is
   spike-proven on 0.2.95 but absent from CLI docs; an SDK upgrade could break
   it. → MITIGATED: agentic-Read path kept as automatic degradation + (в) live
   verification is a standing acceptance item; comment cites the spike.
3. **Oversized file 400s the direct path** (#5б): >3.75MB image / >32MB request
   would reproduce the exact false-«unreadable» class being fixed. →
   MITIGATED: deterministic size guard → disk-path fallback (max_turns=10).
4. **Set-equality drift-lock false-green** (#6): a new danger button wired via a
   new router handler passes a set==set lock with no real guard. → MITIGATED:
   behavioural parametrized lock (click → popup + no flow) + paint assert.
5. **Naive-datetime fixtures make the TZ test machine-dependent** (#8). →
   MITIGATED: explicitly tz-aware UTC fixture in the night-event test.
6. **A future passport writer bypasses a tool-level dob check** (#9). →
   MITIGATED: the raise lives in the service (single choke point), not the tool.
7. **Concurrent lab-direction LAB_MESSAGE fakes a confirm outcome** (#1). →
   MITIGATED: the DB arm filters `direction == "manager"` (+ id > snapshot).
8. **Stale deliver signal across turns** (#1): a reused `ToolContext` would
   carry `deliver_committed=True` into a later confirm. → MITIGATED: context is
   constructed fresh per confirm today; a test pins it; new field documented as
   per-confirm.
9. **Event-write crash after a real deliver** (#1, red-team): signal is set
   BEFORE the event append on purpose — a delivered message must never produce
   a failure banner (the C7 "no false banner after a real dispatch" principle);
   the append crash still surfaces via the tool-crash choke point.
10. **Inversion check** (#5а): does a raised turn cap mask a looping brain? Cap
    10 is still a hard bound; the pool caps concurrency; cost per read is
    bounded. Accepted.

## 6. Self-review

Checked: no duplication between §4 items; no contradiction between §4.1's
trust-contract note and the C7 sources it updates; every seed item (#1–#10) has
a §4 section with a verified root cause, a decided fix and a test/verification;
scope is one phase of 10 small independent items (no split needed); external
bets are spike/context7-verified (§4.5), not recalled; brain rule texts are
specified to wording level (§4.2–4.4, per dev-ai-brain the exact lines land in
the brain files at Execute); relocation sweep n/a (no file moves); Non-English
content: only verbatim UI strings / manager quotes (data, not prose). PASSED.

## 7. Out of scope

- The WAITING_* stranded-button global catch-all (pre-big-bang deploy decision
  — backlog «Pre-big-bang» block).
- General-topic Q&A getting a DB event home (C26 owner-accepted deliver-only;
  a girl-less event store is a Конвейер-2 concern — §13.8a route).
- TRANSFER's modal `show_alert=True` vs the toast rule (middleware.md §5) —
  pre-existing, cosmetic, not a finding of this round.
- Vision `llm_usage` accounting for the Claude eye (owner decision 2026-07-03
  stands: only the Gemini eye is accounted).
- Deploy: prod is pre-big-bang — nothing here ships to `main`.
