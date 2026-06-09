# Timezone — where which time is used
Single source of truth for time zones across the monorepo. Read before touching ANY datetime/date code. The business is in Uzbekistan, so the DEFAULT business time is **Asia/Tashkent (UTC+5, no DST)**. Two deliberate exceptions exist (Unitalk = Kyiv; DB storage = UTC) — they are NOT bugs.

## Reference map — where which time
| Layer | Timezone | How | Why |
|---|---|---|---|
| Business logic (today, day counters, dates shown to managers, locks, sweeps) | **Asia/Tashkent** | `now_tashkent()` / `business_today()` from `libs/common/{timezone,time}.py` | Manager's real local day in UZ; UTC+5 no DST |
| DB storage (all time columns) | **UTC** (via `timestamptz`) | Postgres normalizes `timestamptz` to UTC internally; render in Tashkent | Absolute point in time, no ambiguity; `database.md` #3 |
| Unitalk telephony API (`call_service` refresh window `date_from`/`date_to`) | **Europe/Kyiv** (UTC+2/+3 DST) | `now_kyiv()` / `ZoneInfo("Europe/Kyiv")` in `call_bot/services/call_service.py` | EXTERNAL API contract — Unitalk is Ukrainian, sends/expects Kyiv time WITHOUT a TZ indicator. Confirmed `call_bot/.claude/rules/unitalk-api.md` |
| Generic calendar widget (`libs/telegram/calendar.py`) | **neutral / injectable** | `StyledCalendar(lang, today=None)`; falls back to naive `datetime.now()` only when no `today` passed | Reusable across projects (call, potential, visa); business TZ injected at the use site, not baked in |
| Calendar use site (`libs/flows/date_picker.py::build_calendar`) | **Asia/Tashkent** | `StyledCalendar(lang, today=now_tashkent().date())` | All ~25 date pickers — **only in Потенциальные** (`potential/features/potential_pipeline/handlers/track_a..d/`); обзвон (`call_bot/`) has NO calendar — funnel through this one factory → Tashkent "today" everywhere, DRY |
| Server / Docker process clock | **UTC** | container default | Never rely on it for business decisions — see rules below |

## CRITICAL
1. **Business time = Tashkent.** For any "today", day counter, age/streak, or date shown to a manager, use `now_tashkent()` / `business_today()` from `libs/common/`. NEVER naive `datetime.now()` / `date.today()` / `datetime.utcnow()` in business code (server runs UTC → off by +5h → wrong day near midnight).
2. **DB stays `timestamptz` (UTC).** Do NOT migrate time columns to local/naive time. Store the absolute instant; convert to Tashkent only at the display boundary.
3. **Unitalk window stays Kyiv — DO NOT "fix" to Tashkent.** The `date_from`/`date_to` strings sent to Unitalk `api/history/get` MUST be Kyiv time. Converting them to Tashkent shifts the window 2–3h and the 🔄 refresh button stops finding calls. It is a deliberate external-API constraint, not a desync. Guard it with a comment at the call site.
4. **Generic widgets take time injected, not hardcoded.** A shared/reusable component (e.g. the calendar) must NOT bake in a business TZ. Keep it neutral with an injectable `today` (default = naive now for portability); inject the Tashkent value at the project use site (`build_calendar`). Visa reuse must not require touching the widget.

## Keep this rule in sync — MANDATORY
This file is the registry of every timezone decision. Whenever time handling changes, you **MUST** update this file in the SAME change — no exceptions:
- New layer/component that reads or shows time → add a row to the table.
- New external integration → add a row BEFORE writing code; if its TZ ≠ Tashkent/UTC, isolate the conversion at the API boundary and add a comment at the call site so nobody later "unifies" it to Tashkent and breaks it.
- A timezone moves (e.g. a use site switches from naive to Tashkent) → edit the matching row so the table never describes stale state.
- New `now_xxx()` / business-clock helper in `libs/common/` → record it here and which layer uses it.
A timezone change that does NOT touch this file is an incomplete change. The table must always match the code.

## Tests
Patch the shared clock where it is used (`now_tashkent` / `business_today`) via the `frozen_now` / freezegun pattern (`testing.md` #16). Never the real clock, never naive `datetime.now()`.
