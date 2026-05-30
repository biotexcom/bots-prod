# Phase AD3 — top-of-batch priority + 📱 badge + archive-history block

> **REWRITTEN 2026-05-30 after design review.** The original AD3 (background injection into the live Redis batch, per-manager lock, live re-render, slot displacement, `noanswer_streak < 2` cap) is **DROPPED ENTIRELY** — it was the riskiest piece and proved unnecessary. The ad lead surfaces at the manager's NEXT batch build, which is fast enough. What remains is small, safe, and has no background batch mutation.

## Goal
A fresh ad lead appears **at the TOP of the assigned manager's обзвон batch** with a **📱 Telegram badge**, the FIRST time she is shown. After her first call she is an ordinary contact (number, normal position). Plus the обзвон card shows an **archive-history block** when her phone matches archived records. No instant injection, no locks, no live re-render.

## Why this is now small
After AD2 the lead is already `status='assigned'`, `assigned_to=X`, `source='telegram_ad'`, `ad_first_called_at=NULL`. She is therefore already an assigned contact and surfaces in X's list at his next `/start` (`resume_batch` reads assigned-from-DB) or next «Новые 10» (release + rebuild). AD3 only makes her appear ON TOP and adds the badge — both driven by ONE marker, `ad_first_called_at IS NULL`. No new moving parts at runtime.

## The single marker — `ad_first_called_at`
A `timestamptz NULL` column on `contacts` (added by AD2 migration 007).
- **NULL** → never called → ad lead is FRESH → 📱 badge + top-of-batch priority.
- **set** → already called at least once → ordinary contact → number, normal position, never 📱/priority again.
- Set ONCE, on the first real call; never overwritten; recycle never touches it; only a repeat ad application resets it to NULL (AD2 dedup case 2).
Because the marker survives recycles and new batches, the "📱 + priority exactly once" guarantee is rock-solid — unlike `last_call_status` / `noanswer_streak`, which the recycle (`assign_batch`) wipes to NULL/0.

### `ad_first_called_at` lifecycle (the linchpin — set in the existing single chokepoint)
The existing system records "this contact was really called" in exactly ONE place: **`mark_called` / `mark_called_batch`** (SQL). BOTH call paths converge there:
- live `CALL_END` webhook (`call_bot/api/routes/call_end.py`) → `call_marker.mark_called(...)`;
- `reconcile` on `/start` (catches results that arrived while the bot/ trainee was away) → `mark_called_batch(...)`.
That chokepoint **already excludes system errors**: `call_end.py` only calls `mark_called` when `state not in {"NOMONEY","BUSYOUT"}`, and `reconcile` skips `SYSTEM_ERRORS`. So a not-her-fault system error never burns the first touch.
**Implementation:** add to the `mark_called` UPDATE and the `mark_called_batch` SQL function:
```sql
ad_first_called_at = COALESCE(ad_first_called_at, now())
```
`COALESCE` → written once (first call), never overwritten on later calls. Idempotent against duplicate webhooks. No extra code path, no leak — it rides the same single point that already governs the whole обзвон.

## File map
```
libs/<...>/ad_sources.py               # NEW: AD_SOURCES: frozenset[str] = {"telegram_ad"} (extensible registry)
db/migrations/call_bot/009_ad_first_called_at_on_mark.sql
                                        # CREATE OR REPLACE mark_called + mark_called_batch
                                        # to set ad_first_called_at = COALESCE(ad_first_called_at, now())
                                        # (column itself added in AD2 migration 007)
db/migrations/call_bot/010_assign_batch_ad_priority.sql
                                        # CREATE OR REPLACE assign_batch (or a companion priority fn)
                                        # for the two-step priority build (below)
db/migrations/call_bot/011_trash_phone_index.sql
                                        # index on contact_phones_trash(phone) for the archive lookup
call_bot/services/batch_service.py      # two-step build: ad-priority first, then normal fill
call_bot/repositories/contact_repo.py   # priority-pick query; pass source/ad_first_called_at through
call_bot/features/trainee/render_batch.py
                                        # 📱 badge (icon_custom_emoji_id), no number, for fresh ad leads
call_bot/features/trainee/render_card.py + a trash-history reader
                                        # archive-history block at card render
tests/...
```
(ad_telegram side: nothing — AD3 is entirely inside `call_bot` + the shared `AD_SOURCES` constant.)

## 1. Top-of-batch priority (two-step build)
When a batch is BUILT (new «Новые 10», or first load), fill it in two steps so ad leads sit on top WITHOUT breaking the keyset cursor:
- **Step 1 — priority pick:** select fresh ad leads — `source IN AD_SOURCES AND ad_first_called_at IS NULL`, assigned to NULL **or to this manager**, AND meeting the SAME call-eligibility as `assign_batch` — newest-interest first, `FOR UPDATE SKIP LOCKED`. Prepend them (top = priority). Order among them: freshest first (so a just-arrived lead is above an older still-uncalled one).
- **Step 2 — normal fill:** existing `assign_batch` keyset fills the remainder up to `BATCH_SIZE` (10), **excluding the ids already picked in step 1** (so no contact is added twice).
- Do NOT bolt priority onto `assign_batch`'s `ORDER BY` — it would corrupt the `id > p_after_id` keyset cursor.
- **Cursor rule (edge):** the saved `last_contact_id` MUST be the max id of the **step-2 (normal) portion only**, NEVER of the prepended ad leads (which carry the highest ids). Otherwise the cursor leaps to the end of the table and the NEXT batch skips everyone in between. The prepended ad leads do not advance the cursor.
- Latency: a fresh lead surfaces at the assigned manager's next build / `/start`, bounded by his current batch — acceptable (no instant injection).
- After the first call she has `ad_first_called_at` set → step 1 no longer picks her → she flows through step 2 / normal recycle like any contact.

### `resume_batch` (on `/start`) also floats fresh ad leads to the top
`resume_batch` returns `get_assigned_contacts` (her still-`assigned`, i.e. UN-processed contacts — the processed ones have already moved to `called`/`hot`/`warm`/… and correctly drop out) PLUS a top-up to 10 via `assign_batch`. A fresh ad lead assigned in AD2 is among the un-processed `assigned` rows, so she IS included — but `get_assigned_contacts` orders by `id ASC`, and her id is the highest (newest), so without a change she lands at the BOTTOM. **Change:** `resume_batch` sorts the existing assigned so that fresh ad leads (`source IN AD_SOURCES AND ad_first_called_at IS NULL`) come FIRST, then the rest by id. So on `/start` she appears on TOP with 📱, consistent with the «Новые 10» path. (Top-up still appends after.) The cursor `last_contact_id` is still derived from the normal portion, not the floated ad leads.

## 2. 📱 badge on the button
Today each batch button is `text=str(j)` (the number 1–10), coloured by call-state. New rule:
- **Fresh ad lead** (`source IN AD_SOURCES AND ad_first_called_at IS NULL AND no call-result yet this session`) → button shows the **premium custom emoji** via `icon_custom_emoji_id = TELEGRAM_EMOJI_ID` (📱), **no number**.
- **Everyone else** (ordinary contacts, AND ad leads after the first call) → **number** `1,2,3…` exactly as today.
- Button COLOUR is unchanged — still `contact_button_style(state)` (blue / green / red by call-state). The 📱 is independent of colour.
- **Premium dependency (accepted):** `icon_custom_emoji_id` on a button requires the bot owner's Telegram Premium. Owner confirms Premium is ALWAYS active, so no fallback is built. (If it ever lapses, Telegram would reject the whole keyboard — out of scope by owner's guarantee.)
- aiogram 3.27 supports both `icon_custom_emoji_id` and `style` on `InlineKeyboardButton` (Bot API 9.4). Extend `styled_button` (or build the button directly) to pass `icon_custom_emoji_id`.
- **Numbering:** fresh ad leads are unnumbered (📱) and on top; all other contacts are numbered `1,2,3…` in their own sequence below.

### Badge data must reach EVERY render path (edge)
`render_batch` currently receives only `batch` (ids) + `states` (Redis call-state) — it does NOT know `source` / `ad_first_called_at`. `on_back`, tab-switch and webhook re-renders rebuild from Redis WITHOUT re-fetching contacts. So:
- At batch BUILD, compute the set of fresh-ad ids (`source IN AD_SOURCES AND ad_first_called_at IS NULL`) and **persist it in the Redis session** (e.g. a `batch_ad_fresh` field alongside `batch`).
- On EVERY render, show 📱 for `id ∈ batch_ad_fresh` **AND** no call-result-yet in the session call-state (once called this session → number, even before the next rebuild). The persisted set + live call-state together give the correct badge on every render path.
- On the next rebuild the set is recomputed (a now-called lead has `ad_first_called_at` set → drops out of the set → number).
- Mock-server validators must accept `icon_custom_emoji_id` — run `/mock-sync`.

## 3. Archive-history block in the обзвон card
When a contact's phone matches one or more ARCHIVED records, the card shows at the BOTTOM a small block — **the LATEST archive reason only**, plus the total count:
```
🗂 Ранее была в архиве (3 раза)
▍ 28.05.2026 — поведение
```
- header line `🗂 Ранее была в архиве` + `(N раз)` when N>1 (the TRUE total count of archive records);
- **exactly ONE line** — the NEWEST archive: `▍ {date} — {short reason}`. NO `<blockquote expandable>`, no 5-line history (decided 2026-05-30 — the last reason is the operative one; the count alone signals "repeatedly problematic", so the older reason texts add clutter without decision value).
- Reason = SHORT human label mapped from `contacts_trash.trash_reason` / disposition, **reusing `DispositionTemplates`** (append-only map — never drop old codes, per DB backward-read rule). Unmapped code → fallback label «архив» (never blank, never crash). RU/UZ via `_t`.
- Lookup BY PHONE (normalized, reuse `find_owner_by_phone` normalization) against `contact_phones_trash` → `contacts_trash`. Only if ≥1 archive record; else no block.
- **Done at card render** (not at creation): fresh, no new column. Needs the index on `contact_phones_trash(phone)` (migration 011) so it stays cheap. This is a GENERAL change (any re-created contact whose phone was trashed shows it), the ad case-3-trash being the main entry point.
- **PERFORMANCE — MANDATORY: the archive lookup runs CONCURRENTLY, never sequentially.** Card data is already fetched via `asyncio.TaskGroup` in `trainee_card_service.get_card_data` (contact + call-state + msg_id + phones in parallel). The trash lookup MUST be added as ONE MORE task in that SAME TaskGroup, so card wall-clock = `max(...)`, not `sum(...)` — added latency ≈ 0. It is ONE indexed query returning a SINGLE row (`ORDER BY archived_at DESC LIMIT 1` + total `COUNT(*)`, e.g. via a window function), even cheaper than the dropped 5-row version. Do NOT add it as a sequential `await` and do NOT render it via a second fire-and-forget edit (that would flicker — card appears, then the block pops in). One concurrent fetch, one render.
- `parse_mode="HTML"` (card already HTML); HTML-escape the reason. Matches `templates.md §13` accordion.
- **Policy (option A — manager decides):** even hard reasons (мужчина / заблокирован / неверный номер) — the contact IS created and shown; the MANAGER reads the reason and decides to call or re-archive. The bot NEVER auto-skips.

## Lifecycle of an ad lead (end to end)
| Stage | DB state | Button |
|---|---|---|
| Submitted (AD2) | `assigned`, `source=telegram_ad`, `ad_first_called_at=NULL` | **📱**, top of batch |
| First call (any real result) | `mark_called` sets `ad_first_called_at=now()`; status → `called` (or `hot`/`warm`/`blocked` via disposition) | number |
| Reached → hot/warm | leaves обзвон → pipeline | (in pipeline) |
| Not reached | ordinary `called`/`no_answer`; recycles via the EXISTING 3-day rule into the general pool; `ad_first_called_at` stays set | number, never 📱/priority again |
| Repeat application while still обзвон-stage | AD2 dedup resets `ad_first_called_at=NULL` + round-robin | **📱** again, top, once more |

## Edge cases & weak spots (the real ones — must be covered)
- **`ad_first_called_at` set in BOTH call paths** — `mark_called` AND `mark_called_batch` (live webhook + `/start` reconcile). Both via `COALESCE` so it is written once and never overwritten. System errors (NOMONEY/BUSYOUT) are already excluded upstream → never burn the first touch. **Covered by the single-chokepoint design above.**
- **Keyset cursor** — `last_contact_id` taken from the step-2 (normal) portion only, never from the prepended high-id ad leads, or the next batch skips contacts.
- **No double-add** — step 2 excludes step-1 ids.
- **Priority-query race** — step 1 uses `FOR UPDATE SKIP LOCKED` (like `assign_batch`) so two trainees building concurrently never grab the same ad lead.
- **Badge on every render** — persist the fresh-ad id set in Redis at build; combine with live call-state on each render (`on_back`, tab-switch, webhook), else 📱 flickers/disappears between renders.
- **Repeat application resets `ad_first_called_at=NULL`** (AD2) — the ONLY reset path; recycle never resets it.
- **`move_to_trash` copies `source` + `ad_first_called_at`** (AD2 migration 007) so trashed rows keep origin.
- **Premium** — `icon_custom_emoji_id` needs the owner's Telegram Premium; owner guarantees it is always on → no fallback built.
- **Multiple fresh ad leads** — several 📱 buttons (no number) can look alike; the trainee distinguishes by clicking (same as today's unnumbered → name in card). Minor, accepted.
- **Single `receives_ad_leads` manager** — all fresh ad leads pile on him until first call; acceptable (owner staffs enough ad seats); a slow seat only delays the FIRST call (manager will return and call — accepted by owner).

## Logging (INFO, per logging.md)
`ad_first_call_recorded` (contact_id, telegram_id — emitted when `ad_first_called_at` flips from NULL), `ad_priority_picked` (contact_id, manager, position at build), plus existing batch events. No new secrets; PII in full per logging.md exception.

## Tests
- Unit: two-step build — ad leads on top, normal fill excludes step-1 ids, cursor = last normal id (not ad-lead id), empty ad pool → plain batch; badge rule (fresh ad → 📱 no number; called ad → number; non-ad → number).
- `ad_first_called_at`: set once via `mark_called`; NOT overwritten on 2nd call; NOT set on NOMONEY/BUSYOUT; set via `reconcile` path too; recycle does NOT reset it; repeat application DOES reset it.
- Integration (`MockTelegramBot`): fresh ad lead renders 📱 on top; after a call re-renders as a number; `on_back`/tab-switch keep the badge correct (persisted set + call-state).
- Archive-history: phone in trash → block with the SINGLE newest reason + true `(N раз)`; two archives → only the latest reason line, count = 2; unmapped reason → «архив»; no trash → no block.
- Repo/Postgres (`xdist_group("call_bot_db")`): priority query + `SKIP LOCKED`; `mark_called` COALESCE.
- E2E (`e2e_bot`): AD2 submit → on the assigned manager's next batch build the lead is on top with 📱 → after a call it becomes a number → recycle keeps it a number (no 📱).

## Spec-sync (final task)
Update `docs/ad_telegram/ad-intake.md` (or add a manager-facing section) describing — non-technically, RU/UZ, STRICT-RULE style — that a fresh ad applicant shows up at the TOP of the обзвон with a Telegram mark the first time, becomes an ordinary entry after the first call, and that the card shows a «была в архиве» note with reasons when relevant.

## Dependencies
Needs AD2 (the `contacts.source` + `ad_first_called_at` columns, `receives_ad_leads`, the assigned ad lead, `AD_SOURCES`). Final phase of the feature.
