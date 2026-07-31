# dry cards — libs/repositories zone

Shared data-access mechanisms both projects reach for. Split out by PACKAGE
(SKILL §4) because `cards-libs.md` sits at the house line cap.

## Contents
- `libs.repositories.phone_guard` — per-number advisory locks + the global lock order

### libs.repositories.phone_guard
`libs/repositories/phone_guard.py`
- **Use when:** a write must be the ONLY one touching a given phone number for
  the length of its transaction — the manual-add save, the form edit, the ad
  intake. `lock_phone_digits(conn, digits)` takes
  `pg_advisory_xact_lock(PHONE_GUARD_LOCK_NS, hashtext(key))` for each digit
  key, SORTED and de-duplicated. Two savers of the same number serialize; two
  savers of different numbers never wait on each other. The lock is xact-scoped,
  so it releases with the transaction and there is nothing to unlock by hand.
- **The rule that matters (read before adding a lock anywhere):** the GLOBAL
  ORDER is the ad-assignment lock FIRST (`AD_ASSIGN_ADVISORY_LOCK_KEY`), then
  the digit locks in sorted order. Sorted acquisition inside one site is what
  makes two savers with OVERLAPPING number sets deadlock-free; taking them in
  arrival order would deadlock the first time two managers typed the same two
  numbers in opposite order.
- **Extension points:** a new lock namespace is a new `Final[int]` beside the
  two in `libs/core/constants.py`, and it takes its place in the order above —
  the order lives in this card and in the module docstring, nowhere else.
- **NOT for:** row-level exclusion inside one card, which `SELECT … FOR UPDATE`
  already does; nor for anything held across an external call. `hashtext`
  collisions are accepted: the cost is a false serialization of two unrelated
  numbers, never a wrong answer.
