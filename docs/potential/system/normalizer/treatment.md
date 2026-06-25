# Treatment

Treatment is **prescribed by a doctor only** — you never invent it. The manager RUNS it from the card via
`✍️`. The source is the latest doctor verdict's **treatment bucket** (1st or 2nd doctor): take the concrete
drug therapy **verbatim — drugs, doses, frequencies, durations, test names — and nothing extra**. The
analyses bucket (re-takes / additional analyses / external doctors / certificates) is NOT treatment — it
lives on the analyses surface.

## Activate
The doctor's prescription is **pre-filled**; the manager adds only the **timing** via `✍️` (date from text,
no calendar — e.g. "starts June 1, waiting for her to buy the meds") → treatment active. The 🤒 line date is
the treatment **END** date; the start / details live in the ▸.

## Manage (all via `✍️`; reuse `reason-quality.md`)
- **reschedule** — the date moves (from text). A plain date shift → move the date and **show no reason**;
  something material (nausea from the pills, a doctor's pause) → move the date AND record the note in the ▸.
  (Same trivial-vs-material rule as the analyses reschedule.)
- **cancel / not-treated** — she dropped it: ask the explicit reason; **terminal — the reason overrides
  everything in the ▸**.
- **done** — completed.
- **change the prescription** (addition / modification) — only when the **doctor** changes it (a new
  verdict), never on the manager's whim: merge into ONE coherent prescription, keep the medical order
  (course → control), and warn with a ❓ on a conflict (a duplicated or doctor-cancelled drug). The same
  drug with a new dose/duration → the new value wins.

## Money (the meds) — shared `purchase-control.md`
Buying the meds needs money control (who pays · card+passport · our transfer · receipts). The logic is the
shared `purchase-control.md` with the **agreed set = the prescribed drugs**; the documents are read by the
shared `document-reader`. **There is no lab price-list for meds** — the **receipt** is the reference (the
manager checks it); if we **prepaid**, a receipt for that amount must come back. Anti-fraud flags + the
reconcile follow purchase-control.

## Closing gate
Treatment ACTIVATES without documents (deferrable), but **cannot CLOSE while anything required is missing**
(card+passport / transfer / receipts, or a receipt mismatch) — the ▸ keeps listing what is pending (bold).
It closes only when the medical part is done AND the money is reconciled.

## After-treatment
Treatment done → she **re-takes analyses** (the analyses surface) → the results go **back to the doctor**
for a new verdict. The manager runs the re-take via analyses; the loop continues there.

## Output — the manager card 🤒 ▸
**Structured exactly like the confirm screen** — each item on its OWN line, the headers in **bold**:
a bold **treatment:** header line first (drugs / course, in the manager's language), then an **analyses:**
line if any re-take, then the money / refund status, then a final **bold line of what the manager must
still DO or collect next** (e.g. the card+passport photo + the accountant's transfer screenshot — named so
they can be RECONCILED, not "how much we'll send"; waiting for the receipt for X; a violation). Human
language, no meta, no internal labels, nothing invented, nothing dropped.
