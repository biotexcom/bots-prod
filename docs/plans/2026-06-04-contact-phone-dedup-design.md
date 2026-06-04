# Design — Contact phone de-duplication (one number once per card)

- **Date:** 2026-06-04
- **Project:** call_bot (trainee обзвон card + Потенциальные card share the same write path) + webapp form + ad_intake
- **Status:** scoped (design approved, ready for Plan)
- **Type:** data-integrity bugfix (no new manager-facing feature)

---

## 1. Problem

A trainee opens a contact card and sees the **same phone number printed 2–3 times**:

```
📞 +998975092200
   +998975092200
   +998975092200
```

She reads it as "I keep calling the same numbers". Reported by Zaynab (telegram_id
8778530878) on 2026-06-04.

### 1.1 Root cause (verified in code + prod data)

The same `(contact_id, phone)` is stored as **several separate rows** in
`call_bot.contact_phones`. The rows are NOT identical — they carry different flags:
one row `is_primary=true` with no messengers, a second row `is_primary=false,
has_telegram=true` (sometimes `has_whatsapp=true`). All duplicate rows within a
contact share the **same `created_at` to the microsecond** → they were written by a
**single save transaction**, i.e. one `replace_contact_phones` call whose phone array
already contained the same number twice.

How the duplicate array arises: the Mini App edit form (`✏️ Изменить`,
`webapp/src/phone-manager.js` — `addPhone` does a bare `push`, no
same-number check) lets the manager add the same number as a **second entry** (e.g.
to tick 📱 Telegram) instead of editing the existing row. Both entries are submitted
and stored.

Nothing de-duplicates at any layer:
- form save `call_bot/api/routes/webapp/form.py:70` (and `contact.py:45`) builds the
  payload 1:1 from `body.phones`;
- `call_bot/services/contact_form_service.py::normalize_phones` only fixes the ⭐, it
  does **not** merge by number;
- RPC `call_bot.replace_contact_phones` (`db/migrations/call_bot/001_init.sql:354`)
  inserts the whole array as-is;
- the render `libs/templates/phone_block.py::format_phone_block` loops over every row
  with no de-dup → prints each row;
- the table has **no UNIQUE** on `(contact_id, phone)` — only the max-5 trigger.

### 1.2 Scope on prod (verified 2026-06-04)

- 9 contacts had a within-card duplicate. Of Zaynab's, 4 active (hot/warm) cards were
  affected. Zaynab's rows were **already cleaned by hand** (merged: OR the flags, keep
  one row); 4 groups remain on other managers' contacts (1883, 3572, 3647, 3966).
- The recurrence is **active**: duplicate `created_at`s span 2026-04-10 … 2026-06-04
  (several today) — it is an ongoing code bug, not a one-time import artifact.

### 1.3 This is the *within-card* duplicate only

A different duplicate — the **same number on two different contacts** (two cards for
one person) — is a separate concern and is **already guarded** at new-contact entry
(`add_contact.py:169` `find_owner_by_phone` → "номер занят / уже у вас", the app does
not open). Improving that path (open the existing card instead of blocking; the
unassigned-contact gap) is **out of scope** here — see §7.

---

## 2. Decision

Make "one number → one row per contact" a guarantee in the **single write path**,
keyed on the **digits of the number** (not the raw text). Three changes shipped
together in one migration:

1. **De-dup inside `replace_contact_phones`** — merge array entries that share the
   same digit string before insert: OR the booleans (`is_primary`, `has_telegram`,
   `has_whatsapp`), keep the first non-null `telegram_username`, keep the first-seen
   phone text + country, preserve input order.
2. **One-time cleanup** of the remaining existing duplicates across the whole table
   (same merge), so the constraint can be added.
3. **DB guard** — a UNIQUE index on `(contact_id, digits)` so a duplicate is
   physically impossible even on a future bad write.

Why all three in one migration: cleanup must precede the constraint (else
`CREATE UNIQUE INDEX` fails on existing dups); the RPC de-dup must land **with** the
constraint (else a duplicate array would hit the constraint and **abort the whole
card save** — turning today's silent duplicate into a hard "card won't save", a
regression).

### 2.1 Why key on digits, not raw text (the consistency point)

`contact_phones.phone` is stored in **mixed formats**: the form writes `+998…`,
ad_intake writes `998…` (it runs `normalize_phone`, which strips `+`). Verified on
prod: 1499 rows with `+`, 12 without.

A UNIQUE on the **raw** `phone` text would treat `+998…` and `998…` as different — so
the same number in two formats would slip through, and the rule would mean different
things depending on which flow wrote the row. Keying the de-dup **and** the unique
index on `regexp_replace(phone, '\D', '', 'g')` (digits only) makes the rule
identical for every flow. On prod today there are **zero** cross-format dups (all 4
remaining groups are exact-text), so cleanup is unaffected by the choice — but digits
is the correct, future-proof key.

### 2.2 Why the single write path covers every surface (consistency proof)

Every write to `contact_phones` funnels through **one** function,
`call_bot.replace_contact_phones` — it is the **only** production `INSERT` into the
table (all other INSERTs are tests). Verified callers:
- new contact → `contact_form_service.py:153` (`replace_phones`)
- edit form, call card AND Потенциальные card (one shared Mini App form) →
  `contact_form_service.py:196` (`replace_phones_on_conn`)
- ad intake → `libs/ad_intake/repo.py:158` / `service.py:190`

`potential/` writes **nothing** to `contact_phones` (it only renders). So fixing the
RPC fixes call-card edit, Потенциальные-card edit, new-contact, and ad-intake
identically. The behaviour is consistent by construction.

---

## 3. Changes (exact)

### 3.1 New migration `db/migrations/call_bot/014_contact_phones_unique.sql`

Three statements, one transaction (the runner wraps each file in a txn):

**(a) Clean existing duplicates** — collapse each `(contact_id, digits)` group to one
row, merging flags:

```sql
WITH grouped AS (
    SELECT contact_id,
           regexp_replace(phone, '\D', '', 'g') AS digits,
           min(id)              AS keep_id,
           bool_or(is_primary)  AS is_primary,
           bool_or(has_telegram) AS has_telegram,
           bool_or(has_whatsapp) AS has_whatsapp,
           (array_agg(telegram_username) FILTER (WHERE telegram_username IS NOT NULL))[1] AS username
    FROM call_bot.contact_phones
    GROUP BY contact_id, regexp_replace(phone, '\D', '', 'g')
    HAVING count(*) > 1
)
UPDATE call_bot.contact_phones cp
SET is_primary = g.is_primary,
    has_telegram = g.has_telegram,
    has_whatsapp = g.has_whatsapp,
    telegram_username = COALESCE(cp.telegram_username, g.username)
FROM grouped g WHERE cp.id = g.keep_id;

DELETE FROM call_bot.contact_phones cp USING (
    SELECT id, min(id) OVER (
        PARTITION BY contact_id, regexp_replace(phone, '\D', '', 'g')) AS keep_id
    FROM call_bot.contact_phones
) x WHERE cp.id = x.id AND x.id <> x.keep_id;
```

**(b) Digit-keyed unique index:**

```sql
CREATE UNIQUE INDEX IF NOT EXISTS uq_contact_phones_contact_digits
    ON call_bot.contact_phones (contact_id, (regexp_replace(phone, '\D', '', 'g')));
```

**(c) Re-create `replace_contact_phones` with digit de-dup before insert:**

```sql
CREATE OR REPLACE FUNCTION call_bot.replace_contact_phones(
    p_contact_id bigint, p_phones jsonb
) RETURNS SETOF call_bot.contact_phones
LANGUAGE plpgsql SET search_path = call_bot, public AS $$
BEGIN
    DELETE FROM call_bot.contact_phones WHERE contact_id = p_contact_id;

    RETURN QUERY
    WITH input AS (
        SELECT (p->>'phone')::text AS phone,
               regexp_replace((p->>'phone')::text, '\D', '', 'g') AS digits,
               COALESCE(p->>'country_code', 'UZ') AS country_code,
               COALESCE((p->>'is_primary')::boolean, false) AS is_primary,
               COALESCE((p->>'has_telegram')::boolean, false) AS has_telegram,
               p->>'telegram_username' AS telegram_username,
               COALESCE((p->>'has_whatsapp')::boolean, false) AS has_whatsapp,
               ord
        FROM jsonb_array_elements(p_phones) WITH ORDINALITY AS t(p, ord)
    ), merged AS (
        SELECT (array_agg(phone ORDER BY ord))[1] AS phone,
               (array_agg(country_code ORDER BY ord))[1] AS country_code,
               bool_or(is_primary) AS is_primary,
               bool_or(has_telegram) AS has_telegram,
               (array_agg(telegram_username ORDER BY ord)
                    FILTER (WHERE telegram_username IS NOT NULL))[1] AS telegram_username,
               bool_or(has_whatsapp) AS has_whatsapp,
               min(ord) AS ord
        FROM input GROUP BY digits
    )
    INSERT INTO call_bot.contact_phones (contact_id, phone, country_code,
        is_primary, has_telegram, telegram_username, has_whatsapp)
    SELECT p_contact_id, phone, country_code, is_primary, has_telegram,
           telegram_username, has_whatsapp
    FROM merged ORDER BY ord
    RETURNING *;
END; $$;
```

Migration rule note: never edit applied `001` — ship the new function body in `014`
(a later `CREATE OR REPLACE` wins). Idempotent (`CREATE OR REPLACE` + `IF NOT
EXISTS`).

### 3.2 (Optional, cheap) render-level de-dup

`libs/templates/phone_block.py::format_phone_block` — collapse rows by digits before
building lines, as belt-and-braces so any legacy/edge dup never displays twice. Low
priority once 3.1 lands; decide in Plan.

### 3.3 (Optional, UX) frontend merge in the form

`webapp/src/phone-manager.js::addPhone` — when the typed number already exists in the
form, merge its flags into the existing entry instead of pushing a new row (stops the
duplicate at the source, best manager UX). Independent of the backend guarantee;
decide in Plan whether to include now.

---

## 4. What does NOT break (verified)

- **trash** (`contact_phones_trash`) — untouched; the index is on the live table only;
  trash stays append-only.
- **max-5 trigger** (`check_phone_limit`) — counts rows; after de-dup the count is
  honest (a merged number is one row).
- **ad_intake** — writes one primary number; never produces a dup; passes through the
  same RPC unchanged.
- **No flow needs the same number twice** — semantically a contact never does.
- **`normalize_phones` ⭐ logic** — unaffected; de-dup is purely additive before the
  INSERT.

---

## 5. Test plan (TDD)

- RPC unit (real Postgres): call `replace_contact_phones` with an array containing the
  same number twice with different flags → exactly **one** row, flags OR-ed, username
  kept, ⭐ preserved.
- RPC unit: same number in two formats (`+998…` and `998…`) in one array → one row
  (digit-keyed merge).
- Constraint: a direct duplicate `INSERT` of `(contact_id, same-digits)` raises
  `UniqueViolation`.
- Migration cleanup: seed duplicate rows → run migration → 0 dup groups, flags merged.
- Render (if 3.2): a contact with two same-number rows renders one line.
- Drift-lock: grep that `replace_contact_phones` is the sole `INSERT INTO
  contact_phones` in non-test code (keeps the "single write path" invariant).

---

## 6. Spec sync

Update `docs/call/system/contact-phones.md`: add a "Uniqueness" rule — one number
(by digits) per contact, enforced by `uq_contact_phones_contact_digits` and de-duped
in `replace_contact_phones`. No new manager-facing spec pair (no visible new
behaviour beyond "the number no longer appears twice"). Note the storage stays
mixed-format and the key is digits.

---

## 7. Out of scope (captured, separate work)

- **"Already in base" on add** — when the typed number already belongs to an existing
  contact: today `find_owner_by_phone` blocks with "номер занят". Idea: if the contact
  is the trainee's own (or unassigned), open the existing card prefilled instead of
  blocking / creating a second card. The **unassigned** case is a real gap today
  (`find_owner_by_phone` INNER-JOINs `managers`, so a contact with `assigned_to IS
  NULL` returns "free" → a duplicate card can be created). This is its own feature with
  its own UX — separate design.
- **Frontend merge UX** (§3.3) may ship here or separately.

---

## 8. File map

| File | Change |
|---|---|
| `db/migrations/call_bot/014_contact_phones_unique.sql` | **new** — cleanup + digit-keyed UNIQUE index + `replace_contact_phones` de-dup |
| `libs/templates/phone_block.py` | optional render de-dup (§3.2) |
| `webapp/src/phone-manager.js` | optional form merge-on-add (§3.3) |
| `docs/call/system/contact-phones.md` | spec: uniqueness rule (digits) |
| tests | RPC de-dup unit, format-merge unit, constraint, migration cleanup, drift-lock |
