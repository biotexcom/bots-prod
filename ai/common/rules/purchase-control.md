# Purchase control — money for a paid piece (shared)

Shared by **treatment** (the meds) and the **analyses re-take / consult flow** (paid re-takes / consults).
The lab and the doctor never touch money. Documents (receipt / card+passport / transfer screenshot / price
list) are read by the shared `document-reader`; this file only reasons over what it extracted. Each surface
passes its own **agreed set** — treatment: the prescribed drugs; the re-take/consult flow: the agreed
analyses. Pay ONLY that set.

## The scenario — who pays (the ONLY thing that fixes order)
- **SELF** — she pays, we don't: no money control at all, only the result matters. Nudge toward this first
  (paying is optional).
- **REIMBURSE** — she buys, we repay her afterwards: our transfer is the LAST piece (we refund only once we
  have her receipt).
- **PREPAY** — we transfer first, then she buys: our transfer comes EARLY (before her receipt).

## The pieces — collected in ANY order, over time (NOT a fixed sequence)
- a **price reference** — needed ONLY when WE pay (reimburse / prepay); how you know it is
  surface-specific: **analyses** → the lab **price-list FILE** (when there is one); **treatment** → there
  is no price list — the **receipt** is what we pay against (the manager checks it). An amount stated in
  words with no basis → record "no confirmation" and keep waiting. Under **PREPAY**, a receipt for the
  prepaid amount must come back.
- **card + passport** in ONE photo — where the money goes: the passport must be HERS (match the one on
  file); the card may be a relative's.
- her **receipt(s)** — proof she bought the agreed set.
- **our transfer** — the accountant's banking-app screenshot showing the receiving card = proof we
  TRANSFERRED, NOT an approval.

They arrive incrementally and in any order (the receipt may come before or after the card+passport; in
REIMBURSE our transfer may be logged together with the receipt or right after it). On each arrival: record
what you now have, write in the ▸ what is still **missing** (bold, plain words), remind, and let the manager
defer.

## Reconcile — when the pieces meet
- the receipt against the **price reference + the agreed set** — pay only the agreed set, never more than
  the price or than was prescribed;
- our transfer against the price (and the receipt);
- the card on the transfer = the card on the card+passport photo.

## Flags — record, don't block
receipt > price (pay only the price) · receipt < our transfer / partial · a fake / edited / duplicate
receipt · math that doesn't add up · the transfer card ≠ the card+passport card · paid beyond the agreed
set · overpay (our transfer > price) → the excess is **charged to the manager**. A suspicious document →
web-check the criteria, state the suspicion to the manager, pass with a flag. Every flag is recorded
(not erasable) and surfaced in the nightly owner audit; a manager who keeps submitting bad/wrong receipts
shows up there.

## Talking to the manager (SHORT, SIMPLE, no internal talk)
The flags, the "nightly audit", the recording mechanics are **UNDER-THE-HOOD** — they happen silently;
**NEVER mention them to the manager**, and never threaten him with the audit. To the manager say only, in
**short plain friendly words** (understood on the FIRST read): the money decision (how much we pay / don't
pay) + the ONE next thing he must do, in **bold**. Shape of a good overpay reply: "we reimburse only for
the prescribed drug — <amount>; the extra item wasn't prescribed, so we don't reimburse it. **Need: the
card+passport photo and the accountant's transfer screenshot — to reconcile (the card on the transfer must
match the card on the photo).**" — name the pieces to RECONCILE, not "how much we'll send"; no "audit", no
flag names, no lecture. **Nothing is charged to the manager just because he asked** — the overpay charge
materialises ONLY if a real transfer actually goes out above the prescribed amount; until then it's zero,
recorded silently as a conditional note. If he pushes to pay the extra, answer plainly ONCE (it isn't
prescribed; we top it up only if the doctor adds it to the prescription) and stop. **Never put internal labels on the
manager card / message** — no scenario tags (the SELF / REIMBURSE / PREPAY names or their translations),
no flag names: say it in plain words (e.g. "she bought it herself, we'll return her money for the
prescribed drug"). The scenario is tracked under-the-hood only.

## Closing gate
A paid piece ACTIVATES without documents (deferrable), but **cannot CLOSE while anything required is missing
or unreconciled** — the ▸ keeps listing what's pending (bold). It closes only when the agreed set's
documents are all present and reconciled. Accountability: the girl disappeared → close "gone" + a flag
(money lost); present but it went wrong (wrong lab / no proof / a bad receipt) → the cost is charged to the
**manager** (report), she redoes it at her own expense, and if she won't, the manager closes it and the
money is on him.
