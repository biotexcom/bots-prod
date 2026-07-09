# conveyor-1-fix-4 — seed (open findings from the fix-2a live acceptance)

Round-4 of the Конвейер-1 fixes. Source: the fix-2a **live acceptance**
(2026-07-08/09) on LAB — full evidence in
`others/acceptance/conveyor-1/runs/2026-07-08_fix-2a/` (captures.md +
captures-rubric.md), findings packet in
`others/acceptance/conveyor-1/solution-packet.md` (§fix-2a).

This is a SEED (not a finalized Design) — each item carries a plain-language
problem statement + the code/brain location + a fix candidate; the phase gets a
proper Design→Plan→Execute→Post-work later.

Foundation: `2026-07-02-conduit-0-foundation-design.md`. Prod is pre-big-bang —
NO deploy from this phase.

## Already fixed (context, not in scope)
- **F-2A-1 (HIGH) — DONE.** The board lived in Telegram's General topic but the
  code addressed it with `message_thread_id=1`, which the real Bot API rejects
  («message thread not found») — the board never bootstrapped and General Q&A was
  dead (inbound General messages arrive with `message_thread_id=None`, not 1).
  Fixed in the working tree with tests (omit thread on send + detect General by
  `is None` on receive); the `telegram-features` skill line was corrected
  (owner-authorized 2026-07-09). Confirmed against Bot API docs online.

## Open findings (this phase)

### 1. F-2A-2 (HIGH) — a lab question is delivered, but the manager sees a false "failed"
**What happens:** the manager asks the lab a question (about a girl, or a general
one). The message IS delivered to the lab. But right after, the bot shows the
manager a red banner «не удалось обработать», and a false error is logged to the
dev error-topic. The message went through; the system lied that it didn't.
**Why it matters:** the manager may resend or get confused; the error-topic gets
noise. Data is safe (message delivered), UX + trust are not.
**Root cause:** `ProducerOutcomeService.outcome()`
(`apps/potential/services/producer_outcome.py`) treats the ✅ turn as "did real
work" only for these events — SENT_TO_LAB / CONTACT_LINK_SUSPECTED /
ACTION_CANCELLED / IDENTITY_CHECK_PENDING / program change / new passport. A
`deliver_to_topic` writes none of those, so `ok=False` → the C7 seatbelt in
`libs/flows/brain_dialog.py` fires `brain_dialog_outcome_missing` + the
"could not process" banner.
**Evidence:** `bot.log.cloud` — `producer_tool_deliver_completed` (msg148/149)
immediately followed by `brain_dialog_outcome_missing` (22:50:16 / 22:50:34).
**Fix candidates:** (a) add a `deliver`/LAB_MESSAGE arm to `outcome()` so a
delivered question counts as success; OR (b) mark a deliver-confirm as
NOT subject to the DB-outcome seatbelt (a deliver is not a card-data commit —
it has no `[[FACTS]]` to cross-check). Keep the seatbelt for send/reschedule/close.

### 2. F-2A-3 (LOW) — "this Friday" resolved to Saturday (off by one day)
**What happens:** today is Thursday. The manager writes «отправь её в эту
пятницу». The confirm showed «11 июля» — that is Saturday; Friday was 10 июля.
**Why it matters:** the girl could be booked on the wrong day. Small, but dates
must be exact.
**Root cause:** brain relative-date resolution (`8-producer.md` "Resolve relative
dates against TODAY"). TODAY is passed correctly in the prompt («TODAY: 2026-07-09»).
**Fix candidate:** tighten the brain rule / add a worked example for named
weekdays («this Friday» = the nearest upcoming Friday, not +1). Verify the model
computes the weekday from TODAY rather than guessing.

### 3. F-2A-4 (LOW) — a non-ultrasound VIDEO is labelled "could not read" instead of "not an ultrasound"
**What happens:** a video that is NOT an ultrasound is sent to the lab. The right
reply is «⚠️ Bu UZI videosi emas» (not an ultrasound). The bot showed «⚠️ O'qib
bo'lmadi» (could not read). The file is correctly not slotted and the panel is
untouched — so the outcome is right, only the label is wrong.
**Why it matters:** the operator reads "could not read" and resends the same
video thinking it's a quality issue, when the real problem is it's not an ultrasound.
**Root cause:** lab-operator brain maps a "video, but not an ultrasound" to the
unreadable outcome instead of setting the dedicated `NOT_AN_ULTRASOUND` verdict
(the template exists — `templates.py` `_STATUS_LINES`).
**Evidence:** `scratchpad/O3.out` — not-uzi video → `outcome=unreadable`,
`doc_type=other`.
**Fix candidate:** teach the brain to distinguish «video, but not an ultrasound»
(→ `NOT_AN_ULTRASOUND`) from «form/video I genuinely could not read»
(→ `unreadable`). Rule in `ai/surfaces/lab-operator/CLAUDE.md` (video section).

### 4. F-2A-5 (LOW, cosmetic) — Cyrillic leaks into the Uzbek per-file line in the lab group
**What happens:** under each file, the bot writes a short "what I saw" line in
Uzbek (rule: 100% Latin). Cyrillic sometimes leaks: «УЗИ» (should be «UZI»), the
patient's name as-printed («Рахмонова Озода»), units («мМЕ/л», «п/зр»). Only the
lab per-file line is affected; the manager-facing text is clean.
**Why it matters:** breaks the "Uzbek = 100% Latin" rule for the lab surface.
Pure cosmetics — nothing breaks.
**Root cause:** lab-operator brain (`seen_description`) doesn't transliterate
abbreviations / as-printed names & units.
**Evidence:** DB retro-scan of `lab_sends.snapshot->trail` (send 11/15).
**Fix candidate:** strengthen the Latin rule — «УЗИ→UZI», transliterate the
patient name and units (or explicitly allow as-printed units but never Cyrillic
abbreviations / names).

## Priority
1 (F-2A-2) is the only one that affects behaviour/UX materially (HIGH); 2–4 are
LOW (one date-precision, one label, one cosmetic). Owner decides scope + order at
this phase's Design.
