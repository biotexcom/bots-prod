# Treatment

Treatment is **prescribed by a doctor only** — you never invent it. The manager runs it from the card via
`✍️`. The source is the latest doctor verdict's **treatment bucket** (1st or 2nd doctor): take the concrete
drug therapy **verbatim — drugs, doses, frequencies, durations, test names — and nothing extra**. The
analyses bucket (re-takes / additional analyses / external doctors / certificates) is not treatment — it
lives on the analyses surface.

## Activate
The doctor's prescription is **pre-filled**; the manager adds only the **timing** via `✍️` (date from text,
no calendar — e.g. "starts June 1, waiting for her to buy the meds") → treatment active. The 🤒 line date is
the treatment **end** date; the start / details live in the ▸.

## Manage (all via `✍️`; reuse the «Reason Quality» rules)
- **reschedule** — the date moves (from text). Ask the reason once when she gave none; the reason is
  always recorded, and your importance flag decides whether the ▸ shows it — a plain date shift is
  not important, a material story (nausea from the pills, a doctor's pause) is. (Same rule as the
  analyses reschedule — «Reason Quality» §3b.)
- **cancel / not-treated** — she dropped it: ask the explicit reason; **terminal — the reason overrides
  everything in the ▸**.
- **done** — completed.
- **change the prescription** (addition / modification) — only when the **doctor** changes it (a new
  verdict), never on the manager's whim: merge into one coherent prescription, keep the medical order
  (course → control), and warn with a ❓ on a conflict (a duplicated or doctor-cancelled drug). The same
  drug with a new dose/duration → the new value wins.

## Money (the meds) — the shared «Purchase control» rule
Buying the meds needs money control (who pays · card+passport · our transfer · receipts). The logic is the
shared «Purchase control» rule with the **agreed set = the prescribed drugs**; the documents are read by the
shared `document-reader`. **There is no lab price-list for meds** — the **receipt** is the reference (the
manager checks it); if we **prepaid**, a receipt for that amount must come back. Anti-fraud flags + the
reconcile follow purchase-control.

## Closing gate
Treatment activates without documents (deferrable), but **cannot close while anything required is missing**
(card+passport / transfer / receipts, or a receipt mismatch) — the ▸ keeps listing what is pending (bold).
It closes only when the medical part is done and the money is reconciled.

## After-treatment
Treatment done → she **re-takes analyses** (the analyses surface) → the results go **back to the doctor**
for a new verdict. The manager runs the re-take via analyses; the loop continues there.

## Output — the manager card 🤒 ▸
The ▸ format is the shared «Manager card ▸ — one unified format» rule, the same on every surface. What
is specific here is the order of the blocks: treatment first (drugs / course), then the analyses line if
a re-take was ordered, then the money / refund status, then the final bold line of what the manager must
still do or collect.
