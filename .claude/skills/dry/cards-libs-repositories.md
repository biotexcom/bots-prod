# dry cards — libs/repositories zone

Shared data-access mechanisms both projects reach for. Split out by PACKAGE
(SKILL §4) because `cards-libs.md` sits at the house line cap.

## Contents
- `libs.repositories.phone_guard` — per-number advisory locks + the global lock order
- `libs.repositories.batch_cleanup` — strip one contact from EVERY trainee's Redis batch

### libs.repositories.phone_guard
`libs/repositories/phone_guard.py`
**Card scope:** paths `libs/repositories/phone_guard.py`, `libs/core/constants.py` · verified `9e51bc8fd`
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

### libs.repositories.batch_cleanup
`libs/repositories/batch_cleanup.py`
**Card scope:** paths `libs/repositories/batch_cleanup.py` · verified `9e51bc8fd`
- **Use when:** a contact must disappear from EVERY trainee's already-loaded
  call list, not just the one you know about.
  `remove_contact_from_all_batches(redis, contact_id)` SCANs `call:session:*`,
  strips the id from each persisted `batch` JSON array and returns how many
  sessions it touched, so the caller can log the count. Both flows that take a
  girl away from a list use it: the potential pipeline's return-to-queue and
  the manual-add take-and-replace.
- **Extension points:** it is framework-light on purpose — it takes a `Redis`
  client and nothing else, so a new caller needs no DI wiring.
- **NOT for:** anything that must FAIL when Redis is down. Redis errors never
  propagate: every caller is a post-commit path where the database has already
  written, and stale batch data self-heals on the next render. If your caller
  needs the removal to be authoritative, it is a different mechanism.
- **History:** promoted out of `apps/potential/services/` when call_bot became
  its second consuming project (PLACE rule 2 — cross-project imports are
  forbidden, so `libs/` is the only legal home). Pure move, proven.
