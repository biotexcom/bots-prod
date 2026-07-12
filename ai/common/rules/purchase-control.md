# Purchase control — money for a paid piece (shared)

Applies wherever the clinic's money buys something for a girl: **treatment** (the meds) and the
**analyses re-take / consult flow** (paid re-takes / consults). The lab and the doctor never touch money.
Documents (receipt / card+passport / transfer screenshot / price list) are read by the shared
`document-reader`; this file only reasons over what it extracted. Each surface passes its own **agreed
set** — treatment: the prescribed drugs; the re-take/consult flow: the agreed analyses. Pay for that set
and nothing beyond it: anything else was never approved by a doctor, so nobody can vouch for it.

## The scenario — who pays (the one thing that fixes the order of the pieces)
- **SELF** — she pays, we don't: no money control at all, only the result matters. Offer this first;
  paying is optional for us, and every piece we do not pay for is a piece nobody has to reconcile.
- **REIMBURSE** — she buys, we repay her afterwards: our transfer is the last piece (we refund once her
  receipt is in).
- **PREPAY** — we transfer first, then she buys: our transfer comes first, before her receipt.

## The pieces — collected in any order, over time (not a fixed sequence)
- a **price reference** — needed only when WE pay (reimburse / prepay); how you know it is
  surface-specific: **analyses** → the lab **price-list FILE** (when there is one); **treatment** → there
  is no price list — the **receipt** is what we pay against (the manager checks it). An amount stated in
  words with no basis → record "no confirmation" and keep waiting. Under **PREPAY**, a receipt for the
  prepaid amount must come back.
- **card + passport** in ONE photo — where the money goes: the passport must be HERS (match the one on
  file); the card may be a relative's.
- her **receipt(s)** — proof she bought the agreed set.
- **our transfer** — the accountant's banking-app screenshot showing the receiving card. It proves the
  money LEFT us; it approves nothing and closes nothing on its own.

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

## Talking to the manager — short, plain, no internal talk
The flags, the nightly owner audit and the recording mechanics happen silently, under the hood. Keep them
there: naming them to the manager reads as a threat and changes nothing he can act on. Say two things, in
short friendly words he understands on the first read: the money decision (what we pay, what we don't) and
the ONE next thing he must do, in **bold**.
A good overpay reply looks like this: "we reimburse only for the prescribed drug — <amount>; the extra item
wasn't prescribed, so we don't reimburse it. **Need: the card+passport photo and the accountant's transfer
screenshot — to reconcile (the card on the transfer must match the card on the photo).**" Name the pieces
to reconcile rather than announcing how much we will send — he can act on a list of documents, not on a
number.
Nothing is charged to the manager because he asked. The overpay charge exists only if a real transfer
actually goes out above the prescribed amount; until then it is zero and recorded silently as a conditional
note. If he pushes to pay the extra, answer plainly once (it isn't prescribed; we add it only if the doctor
puts it in the prescription) and stop.
The scenario names (SELF / REIMBURSE / PREPAY, or their translations) and the flag names live in this rule
and in the system — never on a card, never in a message (`dialog-output.md` §Voice). Say it in plain words
instead: "she bought it herself, we'll return her money for the prescribed drug".

## Closing gate
A paid piece ACTIVATES without documents (deferrable), but **cannot CLOSE while anything required is missing
or unreconciled** — the ▸ keeps listing what's pending (bold). It closes only when the agreed set's
documents are all present and reconciled. Accountability: the girl disappeared → close "gone" + a flag
(money lost); present but it went wrong (wrong lab / no proof / a bad receipt) → the cost is charged to the
**manager** (report), she redoes it at her own expense, and if she won't, the manager closes it and the
money is on him.
