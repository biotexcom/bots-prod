# Timezone — where which time is used
Single source of truth for time zones across the monorepo. Read before touching ANY datetime/date code. The business is in Uzbekistan, so the DEFAULT business time is **Asia/Tashkent (UTC+5, no DST)**. ALL clocks/zones live in ONE module — `libs/core/timezone.py` (`KYIV`, `TASHKENT`, `now_kyiv()`, `now_tashkent()`, `business_today()`). Two deliberate exceptions exist (Unitalk = Kyiv; DB storage = UTC) — they are NOT bugs.

## Reference map — where which time
| Layer | Timezone | How | Why |
|---|---|---|---|
| Business logic (today, day counters, dates shown to managers, locks, sweeps) | **Asia/Tashkent** | `now_tashkent()` (datetime) / `business_today()` (date, = `now_tashkent().date()`) from `libs/core/timezone.py` | Manager's real local day in UZ; UTC+5 no DST |
| DB storage (all time columns) | **UTC** (via `timestamptz`) | Postgres normalizes `timestamptz` to UTC internally; render in Tashkent | Absolute point in time, no ambiguity; `database.md` #3 |
| Unitalk telephony API (`call_service` refresh window `date_from`/`date_to`) | **Europe/Kyiv** (UTC+2/+3 DST) | `now_kyiv()` + `KYIV` constant from `libs/core/timezone.py` (NO inline `ZoneInfo`) in `apps/call_bot/services/call_service.py` | EXTERNAL API contract — Unitalk is Ukrainian, sends/expects Kyiv time WITHOUT a TZ indicator. Confirmed `.claude/rules/unitalk-api.md` |
| Calendar widget (`libs/telegram/calendar.py`) | **Asia/Tashkent by default, overridable** | `StyledCalendar(lang, today=None)`; when `today` omitted it defaults to `business_today()` (libs) — NO naive clock. A non-Tashkent reuse (e.g. visa) passes its own `today` | Default is business-correct from libs; the `today` param keeps it reusable without baking a fixed TZ into rendering logic |
| Receive renders (wait-days, idle dates) | **Asia/Tashkent** | `business_today()` in `apps/potential/features/potential_pipeline/render/track_b_analyses_line.py` / `idle_line.py` | Manager-facing day arithmetic («ждём результат N дн.», came-today check) |
| Advisor HISTORY line dates (`apps/potential/services/advisor_context.py::_render_event`) | **Asia/Tashkent** | `ev.created_at.astimezone(TASHKENT).date()` from `libs/core/timezone.py` | Manager-facing chronology — a 21:30 UTC event is the NEXT business day in UZ |
| Doctor fold dispatch + verdict dates (blue 🥼 line, then its 🟢/🔴 close) | **Asia/Tashkent** | `ev.created_at.astimezone(TASHKENT).date()` in `compute_doctor_1st/2nd` — the SENT_TO_DOCTOR branches (`sent_on`) and the ф5 DOCTOR_VERDICT branches (`closed_at`) | Manager-facing chronology — the advisor §_render_event precedent |
| Doctor topic speaker prefix (`[HH:MM] Имя (роль):`) | **Asia/Tashkent** | `now_tashkent()` in `apps/doctor/services/speakers.py::speaker_prefix` | The doctor reads his own local clock on every line the brain shows him |
| Question line dates + question fold (`apps/potential/services/track_state/question_state.py` / `render/question_line.py`) | **Asia/Tashkent** | `ev.created_at.astimezone(TASHKENT).date()` | Manager-facing chronology — the advisor `_render_event` precedent (f9 §4.10/§4.11) |
| Calendar use site (`libs/flows/date_picker.py::build_calendar`) | **Asia/Tashkent** | `build_calendar(lang)` → `StyledCalendar(lang)` (relies on the `business_today()` default) | All ~25 date pickers — **only in Потенциальные** (`apps/potential/features/potential_pipeline/handlers/track_a..d/`); обзвон (`apps/call_bot/`) has NO calendar |
| CALENDAR strip composer (`apps/potential/common/calendar_strip.py::calendar_strip`) | **Asia/Tashkent** | `business_today()` default (override param for tests) | The normalizer brain's STATE date grid — a named weekday is a lookup, not arithmetic (ф6 T13); wired into `producer_dialog`/`text_input_cli` prompts |
| Observer quiet-death watchman working-hours window (`libs/flows/topic_turns.py::working_hours_elapsed` + `scheduled_jobs.py::_run_observer_watchman_once`) | **Asia/Tashkent** | `now_tashkent()` / `TASHKENT`; `WORKING_DAY = (9, 21)` | The watchman pages only inside the clinic's 09:00–21:00 day and counts staleness in WORKING hours — a night stall is not "2 hours stale" until the morning (f8a §4.5) |
| selfheal machine (DB `selfheal`, seeds/backfill scripts, Saturday engine) | **UTC** | `timestamptz` end-to-end; scripts use `datetime.now(UTC)`; no Tashkent conversion | Machine-facing work, machine reports stay UTC (design D25) |
| Server / Docker process clock | **UTC** | container default | Never rely on it for business decisions — see rules below |

## CRITICAL
1. **Business time = Tashkent.** For any "today", day counter, age/streak, or date shown to a manager, use `now_tashkent()` / `business_today()` from `libs/core/timezone.py`. NEVER naive `datetime.now()` / `date.today()` / `datetime.utcnow()` in business code (server runs UTC → off by +5h → wrong day near midnight).
2. **DB stays `timestamptz` (UTC).** Do NOT migrate time columns to local/naive time. Store the absolute instant; convert to Tashkent only at the display boundary.
3. **Unitalk window stays Kyiv — DO NOT "fix" to Tashkent.** The `date_from`/`date_to` strings sent to Unitalk `api/history/get` MUST be Kyiv time. Converting them to Tashkent shifts the window 2–3h and the 🔄 refresh button stops finding calls. It is a deliberate external-API constraint, not a desync. Source the zone/now from libs (`KYIV` / `now_kyiv()`), never an inline `ZoneInfo`.
4. **Everything from libs — no inline zones, no naive clock.** Inline `ZoneInfo(...)` and naive `datetime.now()` / `date.today()` are FORBIDDEN anywhere in the codebase (prod AND tests). Always go through `libs/core/timezone.py`. Reusable widgets default their time from libs (`business_today()`) and expose an override param rather than constructing a clock themselves.

## Keep this rule in sync — MANDATORY
This file is the registry of every timezone decision. Whenever time handling changes, you **MUST** update this file in the SAME change — no exceptions:
- New layer/component that reads or shows time → add a row to the table.
- New external integration → add a row BEFORE writing code; if its TZ ≠ Tashkent/UTC, isolate the conversion at the API boundary and add a comment at the call site so nobody later "unifies" it to Tashkent and breaks it.
- A timezone moves (e.g. a use site switches from naive to Tashkent) → edit the matching row so the table never describes stale state.
- New `now_xxx()` / business-clock helper → add it to `libs/core/timezone.py` (the ONE clock module) and record it here with which layer uses it.
A timezone change that does NOT touch this file is an incomplete change. The table must always match the code.

## Tests
Patch the shared clock where it is used — `libs.core.timezone.datetime` (drives `now_*`/`business_today`) or monkeypatch `libs.core.timezone.business_today` directly — via the `frozen_now` / freezegun pattern (`testing.md` #16). Never the real naive clock.
