# Manager pipeline report — table format (draft)

Per-manager analytics over the Potential pipeline: for each girl, the full chain of
assigned actions with dates and outcomes, rebuilt from `candidate_events`. This file is
written in **English**; the report is rendered for the owner in Russian via the token map
in «Display tokens (owner-facing Russian)» at the end. We keep extending it.

## Hard rule
The note text is **100% from the database** — taken verbatim from `payload.full_ru`,
never invented, never paraphrased, never summarized, and **never translated** (the real
report shows the stored text as-is, which may be Russian or Uzbek). Always shown in full —
no `…`, no truncation. Empty DB field → cell is `—`.

**Examples in this file are invented and use the ENGLISH labels for readability. The real `.xlsx`
renders EVERYTHING in Russian** — every label and header via «Display tokens», and every `Full text`
verbatim from `full_ru` (Russian/Uzbek). Icons are the same in both.

**Which steps even carry text** (everything else is always `—`):
- HAS text: 🔖 Other, 🤒 Treatment, the doctor verdict, any **↳ reschedule / ↳ extension**
  note, and closes that carry a reason (COC stopped, period/other cancelled, not treated…).
  💉 DIF and ✈️ Flight carry text only if the manager wrote a note.
- NO text: a plain 🌙 Period, 💊 COC, 🧪 Analyses (incl. repeat), 🥼 Doctor 1 / Doctor 2
  scheduling, and "came / submitted / finished" closes → always `—`.

## Data source
- A girl is "in pipeline" = `contacts.pipeline_added_at IS NOT NULL` AND
  `assigned_to = manager.telegram_id` AND active status (`hot`/`warm`).
- Actions = that contact's `candidate_events`, ordered `(created_at, id)`.
- Entry = the `added_to_pipeline` event (`payload.disposition`).
- Text = `payload.full_ru` (donor reject: `donor_full_ru`).
- Report shows **only the current cycle** (see «Re-entry»).

**Exact payload keys (REQUIRED reading before writing the query):** this file defines the report
*shape*; the raw JSON keys that hold each date/field per event (`expected_date`, `start_date`,
`appointment_date`, `scheduled_date`, `end_date`, `new_*_date`, `submitted_at`, `cancel_date`,
`stop_date`, `completion_date`, `verdict`, `is_retake`, `criteria_matched`, `to_manager_name`, …)
live in **`docs/potential/system/events-catalog.md`** (every event + payload) and
**`docs/potential/system/db-schema.md`** (tables/columns). Read both, then map each Action's
Created/Start/Day/Due/Closed to its payload key. Running the report also needs read-only DB access
(wired via the qa-assistant), which is environment, not part of this spec.

## Columns (each = exactly one meaning)

| Header | Meaning | Applies to |
|---|---|---|
| Name | full name; `↳` on a sub-row; `🛠` / `💤` flag prepended (see below) | all |
| Source | where the contact came from (📞 Calling / 📣 Telegram ad / 💬 WhatsApp ad / `—`) | first row of the girl |
| Entry | how she entered the pipeline | first row of the girl |
| Added | date she entered the pipeline (`pipeline_added_at`) | first row of the girl |
| Program | 🤰 Surrogate / 🤰🥚 Surrogate+donor / `—` not chosen | first row of the girl |
| Action | step type only (icon + word) — no dates, no notes | all |
| Created | date the manager created the step | all |
| Start | course start date | 💊 COC only |
| Day | course progress `current/total` | 💊 COC only |
| Due | date the step targets (expected / appointment / new date on move) | open waits & moves |
| Moved | how many times moved/extended (`1×`, `2×`) | move / extension rows |
| Closed | close date | closed steps |
| Status | circle, exactly like the card (see below) | all |
| Full text | `full_ru` in full | steps that carry text |

**Column order:** `Name · Source · Entry · Added · Program · Action · Created · Start · Day ·
Due · Moved · Closed · Status · Full text`. The per-girl fields (`Name / Source / Entry /
Added / Program`) show only on her first row; `↳` rows leave them blank. The examples below
show only the columns relevant to the case.

## Status — circles, exactly like the card
The `Status` circle is the same vocabulary the manager sees on the card
(`render/track_line.py::status_circle`):

| Status | Meaning |
|---|---|
| 🟡 | open, on time — target date is today or in the future |
| 🟠 `N d` | open, overdue — target date passed `N` days ago |
| 🟢 | closed successfully (period came, coke finished, analyses submitted, treatment done, Other done, DIF done, doctor approved) **and** every pipeline exit |
| ❌ | closed negatively (Other/period cancelled, no-show, coke stopped, not treated, DIF skipped, not flown) |
| 🔴 | doctor (1st or 2nd) rejected — distinct from ❌ |
| 🛠 | broken data — a stored field the bot can no longer read (see «Broken data»); the row is shown, not hidden |

Rules:
- `Due` stays a plain date — overdue is shown by the **🟠** status, not by a mark on the date.
- 💊 COC overdue = `day > total` → status **🟠**, `Day` reads e.g. `24/21`.
- A **closed** step fills `Closed` (date) + `Status` (🟢/❌/🔴).
- On a reschedule/extension the **live status sits on the last `↳` row**; the earlier
  (superseded) row keeps its date with `Status = —`.
- **Pipeline-exit rows** (🗑 Archive / ↩️ To calling / 🔄 Reassigned / ✈️ Flight closing) carry
  **🟢** — the exit completed. ❌/🔴 are never used for an exit.

## «Action» — full catalog of values

**Main actions**
| Value | Meaning | DB |
|---|---|---|
| 🔖 Other | waiting reason / task | `action_scheduled` / `other` |
| 🌙 Period | waiting for the period | `action_scheduled` / `period_waiting` |
| 💊 COC | birth-control course | `action_scheduled` / `coke_course` |
| 🧪 Analyses | analyses submission | `action_scheduled` / `analysis` |
| 🧪 Analyses (repeat) | re-submission | `analysis` with `is_retake = true` |
| 🥼 Doctor 1 | first doctor appointment | `action_scheduled` / `doctor_1st` |
| 🥼 Doctor 1 (repeat) | repeat first-doctor appointment | 2nd+ `doctor_1st` by date |
| 🤒 Treatment | treatment course | `action_scheduled` / `treatment` |
| 🤒 Treatment (supplement) | new treatment over an active one — text merged | `treatment` scheduled while one is ACTIVE |
| 🥼🥼 Doctor 2 (donor) | second doctor (donor check) | `action_scheduled` / `doctor_2nd` |
| 💉 DIF injection | DIF injection | `dif_rescheduled` |
| ✈️ Flight | flight | `flight_rescheduled` |

**Sub-rows (`↳`)**
| Value | Meaning | DB |
|---|---|---|
| ↳ reschedule | date shifted | `action_extended` / `dif_rescheduled` / `flight_rescheduled` |
| ↳ extension | same course extended — COC or treatment | `coke_extended` / `action_extended` |

**Exit from the pipeline**
| Value | Meaning | DB |
|---|---|---|
| ↩️ To calling | returned to the calling queue | `contact_returned_to_queue` |
| 🗑 Archive | sent to archive | `contact_archived` |
| 🔄 Reassigned | reassigned to another manager | `contact_reassigned` |

**«In program» is not a separate action or row** — a contact is "in program" when the
✈️ Flight action closes **positively (🟢, `flown`)**. The positive close of the flight *is* the join.

**Not in this column:** Entry (🟢 Wants the program / 💬 Thinking / ➕ Added manually; 🆕 No
actions) → the `Entry` column. Closures (came / submitted / done / not treated / reject) →
the `Closed` + `Status` columns, never their own row.

## Entry (`added_to_pipeline.disposition`)
| Value | DB |
|---|---|
| 🟢 Wants the program | `disposition = wants_program` |
| 💬 Thinking | `disposition = thinking` |
| ➕ Added manually | `disposition = manually_added` |
| 🆕 No actions | only the entry event, no action yet (fresh) |

A re-entered girl's Entry carries a `(re-entry)` tag — see «Re-entry».

## Source (`contacts.source` + entry disposition)
| Value | When |
|---|---|
| 📣 Telegram ad | `source = 'telegram_ad'` |
| 💬 WhatsApp ad | `source = 'whatsapp'` |
| 📞 Calling | `source IS NULL` AND disposition ≠ `manually_added` — came through the calling queue |
| `—` | disposition = `manually_added` (hand-added via Mini App) — **no source** |

`Source` = where she came from. A **manually added** contact (`➕` Entry) has **no source** —
entered by the manager, not from an ad and not from the calling queue → leave Source `—`.

## Program (`contacts.program_type`)
| Value | When |
|---|---|
| 🤰 Surrogate | `program_type = 'surrogate'` |
| 🤰🥚 Surrogate + donor | `program_type = 'surrogate_donor'` (age ≤ 31) |
| `—` | not chosen yet (`NULL`) — set at program-choice time (when analyses are scheduled) |

The 🥚 (donor) part is what enables the 🥼🥼 Doctor 2 (donor) action. After a **donor reject**
the *effective* program drops to 🤰 Surrogate (`compute_effective_program`), though the stored
value stays `surrogate_donor`.

Prod note (2026-06-06): 55 not-chosen, 1 surrogate, 0 surrogate+donor, 0 Doctor 2 yet — so this
column is mostly `—` today; it fills as girls reach the analyses/program-choice step.

## Row rules
1. One action = one row.
2. **Move → new `↳ reschedule` row** (Created = move date, Due = new date, Moved = count).
   The original row keeps its first date; live status sits on this last row.
3. **Extension of the SAME course → new `↳ extension` row** (COC via `coke_extended`,
   treatment via the edit button / `action_extended`). Text is overwritten, not appended; counter +1.
4. **Closure → NOT a new row** — fill `Closed` + `Status` on the action's row.

## Status states of a girl (used for sorting + flags)
- **🛠 broken data** — a saved field the bot can no longer read (see «Broken data»).
- **🟠 overdue** — at least one open action past its date.
- **💤 idle** — no open action, not 🆕, no exit row (see «Idle»).
- **🟡 in progress** — has an open action, on time.
- **🆕 fresh** — entry only, no action yet in the current cycle.
- **exited** — has a 🗑 / ↩️ / 🔄 / ✈️🟢 row.

## Sorting (girls within a manager)
Ordered by **urgency**, like the bot list — a girl's rank = her single most urgent **open**
action:
1. **🛠 broken data** — fix first.
2. **🟠 overdue** — an open action past its date; oldest-overdue first.
3. **💤 idle** — finished a step, waiting for the next assignment (needs attention).
4. **🟡 in progress** — open, on time.
5. **🆕 fresh** — entry only, no action yet.
6. **🟢 / ❌ / 🔴 exited** — left the pipeline (archive / returned / flew / reassigned); bottom.

Within a group: active by `Due` (most-overdue / soonest first), fresh by `Added` (newest first).
The most-urgent open action is the list "winner" (priority order in `docs/potential/list-sorting.md`).

## Idle (💤)
A girl is **idle** when **all her actions are closed** (🟢/❌/🔴), **none is open**, she is **not
🆕**, and she has **no exit row** — she finished a step and is waiting for the manager to assign
the next one (`list.md` §1.7–1.8). Still in the pipeline, not gone.
- Mark with **💤 next to the Name**.
- Her chain just ends in closed actions, nothing open after — that *is* the idle signal.
- Idle ≠ exited: an exited girl has a 🗑/↩️/✈️🟢/🔄 row; an idle girl has none.

## Broken data (🛠)
If a girl's saved data is damaged (e.g. a stored date the bot can no longer read), the trainee
list **hides** her (`list.md` §1.8a). The report does the **opposite** — the owner is who fixes
it, so the report **shows her and flags it**, never hides:
- Mark with **🛠 next to the Name** = "damaged data, fix by hand".
- Show what is readable (Name, Source, Entry); the broken field shows `??`, the row's `Status`
  is **🛠**, and `Full text` says what cannot be read.
- Sorts to the very **top** (fix first).

## Treatment — three distinct cases (verified against code + specs)
Treatment is ONE stage; the live card always shows ONE 🤒.

| Case | Trigger | Effect | Label |
|---|---|---|---|
| New, none active | doctor verdict "treatment" → `action_scheduled(treatment)` | fresh treatment, new text | 🤒 Treatment |
| Same one changed | edit button → `action_extended` | same course, date moves, **text overwritten**, counter +1 | ↳ extension |
| New while one ACTIVE | doctor verdict "treatment" while `treatment.kind == ACTIVE` | new `action_scheduled(treatment)`, text = **old + new MERGED by the normalizer** | 🤒 Treatment (supplement) |

Merge refs — specs: `docs/potential/track-b.md:215`, `docs/potential/llm-normalization.md:133`,
`docs/potential/system/llm-normalization.md:47`, `docs/potential/system/normalizer/potential-normalizer-formatting.md:24`.
Code: `verdict_treatment_flow.py:118-140`, `text_input_cli.py:138-143`, `compute_treatment.py:41-54`.

## Label derivation from DB (no guessing)
- **(repeat)** — only when `is_retake = true`. Being the 2nd analyses by order is NOT enough.
  A post-treatment "control" retake is distinguishable (`previous_treatment_event_id`) but we
  DROP that label — all retakes show as **(repeat)** only.
- **↳ reschedule / ↳ extension** — from `action_extended` / `coke_extended` (chain via `previous_event_id`).
- **(supplement)** — new `action_scheduled(treatment)` written while the prior treatment was ACTIVE.
- **🥼🥼 Doctor 2 (donor)** — `kind = doctor_2nd`. **(repeat)** on a doctor/treatment = 2nd+ event of that kind by date.
- **Status circle** — `render/track_line.py::status_circle`: open → 🟡/🟠 by `due` vs today;
  closed → 🟢 if a success reason, else ❌; doctor reject → 🔴.

## COC — «Day»
- Standard course → denominator **21**: `6/21`.
- Extension → `/42`, `/63` (`21 × (1 + extensions)`).
- Finished `21/21` (or `28/42`); stopped `16/21` (or `0/21` if before start); overdue `24/21` (status 🟠).

## Negative closes (❌ / 🔴)
Every negative close carries a **reason text** (the close event brings `full_ru`) — unlike most
success closes, which are `—`. The close folds into the action's row: `Closed` = close date,
`Status` = ❌ (or 🔴 for a doctor reject), `Full text` = the reason.

| Action | Negative close | DB | Status |
|---|---|---|---|
| 🔖 Other | cancelled | `action_cancelled` / `other_cancelled` | ❌ |
| 🌙 Period | cancelled | `action_cancelled` / `period_cancelled` | ❌ |
| 💊 COC | stopped (`Day` = days taken) | `action_cancelled` / `stopped_coke` | ❌ |
| 🧪 Analyses | no-show | `action_cancelled` / `no_show` | ❌ |
| 🤒 Treatment | not treated | `action_cancelled` / `not_treated` | ❌ |
| 💉 DIF | skipped | `dif_skipped` | ❌ |
| ✈️ Flight | not flown | `not_flown` | ❌ |
| 🥼 Doctor 1 | rejected → **GLOBAL STOP** | `analysis_result` verdict=rejected + `contact_rejected` | 🔴 |
| 🥼🥼 Doctor 2 (donor) | donor rejected (**not** global stop) | `analysis_donor_result` verdict=rejected | 🔴 |

A **donor** reject (🥼🥼 🔴) closes only the donor step — she stays as a surrogate. Only a
**Doctor 1** reject is a global stop (closes every active action at once).

## Global stop (Doctor 1 reject 🔴)
When the first doctor rejects, **every active action closes ❌ on the same date** (the reject
date), the doctor row is 🔴, the card enters reject mode, and the only way out is archive
(`global_stop_on_doctor_rejection`, `services/analysis_service.py`).
- Each forced close carries the **text of that action as it was** (🔖 Other / 🤒 Treatment have
  one; 💊 COC / 💉 DIF usually `—`). The reject reason itself is on the 🥼 Doctor 1 row.
- Actions already closed **before** the reject keep their own status (e.g. 🧪 Analyses 🟢).
- **Text duplication:** if the archive has no reason of its own (it follows the reject),
  **duplicate the doctor's text**. If the manager wrote a custom reason, show that instead.

| Name | Source | Entry | Added | Action | Created | Start | Day | Due | Closed | Status | Full text |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Sevara Nazarova | 📞 Calling | 🟢 Wants the program | 01.03 | 🔖 Other | 02.03 | — | — | 28.03 | 24.03 | ❌ | Waiting for results from the previous clinic, still silent. |
| ⠀↳ | | | | 💊 COC | 05.03 | 05.03 | 20/21 | — | 24.03 | ❌ | — |
| ⠀↳ | | | | 🧪 Analyses | 10.03 | — | — | 12.03 | 12.03 | 🟢 | — |
| ⠀↳ | | | | 💉 DIF injection | 20.03 | — | — | 26.03 | 24.03 | ❌ | — |
| ⠀↳ | | | | 🥼 Doctor 1 | 22.03 | — | — | 24.03 | 24.03 | 🔴 | Not suitable — elevated liver values. |
| ⠀↳ | | | | 🗑 Archive | 24.03 | — | — | — | 24.03 | 🟢 | Not suitable — elevated liver values. |

## Exit rows (🟢)
A pipeline exit is a completed terminal step → **Status 🟢** (never ❌/🔴). The exit icon is
the outcome; the text source differs per exit:

| Action | DB | `Full text` source |
|---|---|---|
| ✈️ Flight → 🟢 | the ✈️ Flight action closes 🟢 via `flown` (= flew = joined the program) | `—` |
| ↩️ To calling | `contact_returned_to_queue` | manager's reason (`full_ru`) |
| 🗑 Archive — own reason | `contact_archived`, `manager_custom` | manager's reason (`full_ru`) |
| 🗑 Archive — auto-criteria | `contact_archived`, `auto_criteria` | derived from `criteria_matched` (e.g. "three cesareans"), not free text |
| 🗑 Archive — after doctor reject | `contact_archived` | duplicate the doctor's reject text |
| 🔄 Reassigned | `contact_reassigned` | `→ {to_manager_name}` (structured field, not `full_ru`) |

| Name | Source | Entry | Added | Action | Created | Closed | Status | Full text |
|---|---|---|---|---|---|---|---|---|
| Aziza Tosheva | 📞 Calling | 🟢 Wants the program | 01.02 | ✈️ Flight | 20.03 | 20.03 | 🟢 | — |
| Madina Yusupova | 📞 Calling | 🟢 Wants the program | 05.02 | ↩️ To calling | 15.03 | 15.03 | 🟢 | Hard to reach — returned to calling, will retry later. |
| Gulnora Saidova | — | ➕ Added manually | 01.03 | 🗑 Archive | 18.03 | 18.03 | 🟢 | Gross violation of program rules — blacklisted. |
| Nilufar Rashidova | 📞 Calling | 🟢 Wants the program | 02.03 | 🗑 Archive | 19.03 | 19.03 | 🟢 | Fails the criteria: three cesareans. |
| Dilfuza Akhmedova | 📞 Calling | 🟢 Wants the program | 03.03 | 🔄 Reassigned | 21.03 | 21.03 | 🟢 | → Sabina |

## Re-entry / new cycle
The report shows **only the current cycle** — events from the latest real `added_to_pipeline`
onward. On re-entry the girl comes back **fresh (🆕)** and her **old actions are NOT shown** —
even when the previous cycle was the same manager. Each manager sees only the cycle in which
the girl is assigned to her **this time**.

Determination:
- **Ignore** `migrated_from_sheets: true` adds (migration backfill, not a manager action).
- The latest real `added_to_pipeline` defines the current cycle; show events **after it only**.
- **(re-entry)** = a prior exit (↩️ return / 🗑 archive) exists before the latest add (marker
  `previous_queue_return_event_id`, or a return/archive earlier in the timeline). It is **only a
  tag on Entry** — it does NOT bring back the old actions.
- **🆕 No actions** = no track action yet in the current cycle (`compute_is_fresh_cycle`).

Prod note (2026-06-06): genuine re-entries = **0**. The double `added_to_pipeline` rows on prod
are migration backfill + the first real entry — NOT a re-entry. (16 returns to calling exist,
but none of those girls were re-added.)

| Name | Source | Entry | Added | Action | Created | Due | Closed | Status | Full text |
|---|---|---|---|---|---|---|---|---|---|
| Dilnoza Ahmedova | 📞 Calling | 🟢 Wants the program (re-entry) | 15.03 | 🌙 Period | 16.03 | 22.03 | — | 🟡 | — |
| Sabina Karimova | 📞 Calling | 💬 Thinking (re-entry) | 18.03 | 🆕 No actions | 18.03 | — | — | — | — |

## Example 1 — full cycle, period before treatment (invented; today = 30.03)

| Name | Source | Entry | Added | Action | Created | Start | Day | Due | Closed | Status | Full text |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Dilnoza Karimova | 📞 Calling | 🟢 Wants the program | 01.02 | 🌙 Period | 01.02 | — | — | 05.02 | 05.02 | 🟢 | — |
| ⠀↳ | | | | 💊 COC | 05.02 | 05.02 | 21/21 | — | 26.02 | 🟢 | — |
| ⠀↳ | | | | 🧪 Analyses | 15.02 | — | — | 17.02 | 17.02 | 🟢 | — |
| ⠀↳ | | | | 🥼 Doctor 1 | 27.02 | — | — | 28.02 | 28.02 | 🟢 | — |
| ⠀↳ | | | | 🤒 Treatment | 28.02 | — | — | 14.03 | 14.03 | 🟢 | Ureaplasma: Doxycycline 100 mg twice daily, 10-day course. Treated, analyses clean. |
| ⠀↳ | | | | 🌙 Period | 15.03 | — | — | 20.03 | 22.03 | 🟢 | — |
| ⠀↳ | | | | 💊 COC | 22.03 | 22.03 | 9/21 | — | — | 🟡 | — |

## Example 2 — open actions, on time vs overdue (invented; today = 30.03)

| Name | Entry | Action | Created | Day | Due | Status | Full text |
|---|---|---|---|---|---|---|---|
| Aziza Tosheva | 🟢 Wants the program | 🌙 Period | 14.03 | — | 20.03 | 🟠 10 d | — |
| Madina Yusupova | ➕ Added manually | 💊 COC | 02.03 | 24/21 | — | 🟠 | — |
| Gulnora Saidova | 🟢 Wants the program | 🧪 Analyses | 22.03 | — | 02.04 | 🟡 | — |
| Sevara Kamolova | 🟢 Wants the program | 🤒 Treatment | 16.03 | — | 28.03 | 🟠 2 d | Chlamydia: Azithromycin 1 g once, then 250 mg for 4 days. 7-day course. |
| Feruza Nazarova | ➕ Added manually | 💉 DIF injection | 24.03 | — | 26.03 | 🟠 4 d | — |

## Example 3 — treatment loop + reschedule + reject (invented; today = 30.03)

| Name | Entry | Action | Created | Due | Moved | Closed | Status | Full text |
|---|---|---|---|---|---|---|---|---|
| Zukhra Aliyeva | 🟢 Wants the program | 🔖 Other | 01.03 | 03.03 | — | 03.03 | 🟢 | Consulting her family; mother has doubts. Asked to call back in a few days. |
| ⠀↳ | | 🧪 Analyses | 04.03 | 06.03 | — | 06.03 | 🟢 | — |
| ⠀↳ | | ↳ reschedule | 05.03 | 06.03 | 1× | — | — | Lab was closed over the weekend — moved by one day. |
| ⠀↳ | | 🥼 Doctor 1 | 07.03 | 08.03 | — | 08.03 | 🟢 | — |
| ⠀↳ | | 🤒 Treatment | 08.03 | 22.03 | — | — | — | Chlamydia. Azithromycin 1 g, then 250 mg for 4 days. 7-day course. |
| ⠀↳ | | 🧪 Analyses (repeat) | 12.03 | 14.03 | — | 14.03 | 🟢 | — |
| ⠀↳ | | 🥼 Doctor 1 (repeat) | 15.03 | 16.03 | — | 16.03 | 🔴 | Not suitable by the repeat results. |

## Display tokens (owner-facing Russian)
The whole report renders for the owner in **Russian**. Everything the builder writes into the
.xlsx — sheet names, column headers, labels — uses these strings. Icons stay the same.

**Detailed-table column headers**
| English | Russian |
|---|---|
| Name | Девушка |
| Source | Источник |
| Entry | Заявка |
| Added | Добавлена |
| Program | Программа |
| Action | Действие |
| Created | Создано |
| Start | Старт |
| Day | День |
| Due | Срок |
| Moved | Перенос |
| Closed | Закрыто |
| Status | Статус |
| Full text | Полный текст |

**Action / Entry / Source / Program labels** (action names mirror the card/list)
| English | Russian |
|---|---|
| Wants the program | Хочет в программу |
| Thinking | Думает |
| Added manually | Добавлена вручную |
| No actions | нет действий |
| (re-entry) | повторно |
| no activity in period | нет активности за период |
| Calling / Telegram ad / WhatsApp ad | Обзвон / Реклама Telegram / Реклама WhatsApp |
| Surrogate / Surrogate + donor | Сурмама / Сурмама + донор |
| Other | Другое |
| Period | Месячные |
| COC | КОК |
| Analyses (repeat) | Анализы (повтор) |
| Doctor 1 (repeat) | Врач 1 (повтор) |
| Treatment (supplement) | Лечение (дополнение) |
| Doctor 2 (donor) | Врач 2 (донор) |
| DIF injection | ДИФ-инъекция |
| Flight | Вылет |
| reschedule / extension | перенос / продление |
| To calling | В обзвон |
| Archive | Архив |
| Reassigned | Передана |
| broken data | битые данные |

**Excel sheets + summary tables**
| English | Russian |
|---|---|
| Summary (sheet 1) | 📊 Сводка |
| Events (optional sheet) | События |
| Funnel (table 1) | Воронка |
| Step failures (table 2) | Сбои на этапах |
| Exits → reason (table 3) | Выход → причина |
| Manager | Менеджер |
| Entered | Зашло |
| stuck-at-entry / on-pause | застряли / на паузе |
| Left | Ушло |
| archive / to calling (channel) | архив / обзвон |
| Conv. | Конв. |
| Total | Итого |

## Period report — OUTPUT = Excel `.xlsx` (assistant skill)
The assistant generates a real **Excel file** (openpyxl/pandas), NOT a chat/Telegram message.
Filename: `Потенциальные_<window>.xlsx` (e.g. `Потенциальные_2026-05.xlsx`). Window options:
`today · yesterday · last 7 days · last 14 days · this month · last month`.

**Workbook layout:**
- **Sheet 1 «📊 Сводка»** — the three summary tables stacked (Воронка · Сбои · Выход), with a `Итого` row.
- **Sheet per manager «👤 <Name>»** — that manager's **detailed per-girl tables** (the long pipelines:
  every girl + her full chain of actions for the period, all columns).
- *(optional)* **«События»** — raw event log for self-pivoting.

**Excel formatting:**
- **Status keeps the SAME icons** (🟡 🟠 🟢 ❌ 🔴) in the cell — do not replace them with colour fills.
- Freeze the header row; add an autofilter; `Конв.` as a percent; dates as `DD.MM`; the `Full text`
  column = wrap text + wide. On `↳` sub-rows repeat (or merge) the per-girl fields.
- Wide tables are fine in Excel — no narrow-screen funnel-line needed.

**Window rule (dynamics over the period):**
- Show **every girl who was in потенциальные during the window** — already there or entered then,
  worked on or not. A girl with **no event in the window** → one row, action = `нет активности за период`.
- **Reconstruct the period:** fold events **up to the end of the window** ("today" = the last day of
  the window). Show actions **alive in the window** (open at period end, or scheduled/closed within it).
  An action open during the window but closed **after** it shows as **open**. Actions closed **before**
  the window are not shown.
- **🟡/🟠 and overdue** computed **as of the end of the window** (so "last month" never shows today's overdue).

**Three summary tables** (one row per manager + a totals row). Column order = funnel hierarchy,
🆕 first. **Each cell = the number of DISTINCT girls** who had that event in the window (not an
event count: one girl who submitted analyses twice counts once in 🧪). Owner-facing Russian header
strings are in «Display tokens».

1. **Funnel — "how far each girl got"**. Columns: Entered · 🆕 stuck-at-entry · 🔖 on-pause · 🌙 ·
   💊 · 🧪 · 🥼 · 🤒 · 💉 · 🥼🥼 · ✈️ · 🛫 · 🟠 · 💤 · Conv. Counts (girls with the event in the window):
   Entered=`added_to_pipeline` · 🌙=`period_waiting` · 💊=`coke_course` · 🧪=`analysis_submitted` ·
   🥼=Doctor-1 verdict given (`ok` or `treatment_needed`; rejects are NOT here — they go to losses) ·
   🤒=`treatment` · 💉=`dif_injected` · 🥼🥼=`doctor_2nd` · ✈️=`flight_rescheduled` · 🛫=`flown`.
   🆕/🔖/🟠/💤 = state at period end. **Conv. = 🛫 / Entered** within the window (a period ratio, NOT a
   strict cohort — a girl who flew this month may have entered earlier).
2. **Step failures — "where they stumble" (she may stay)**. Columns: 🆕 stuck · 🔖 cancelled ·
   🌙 cancelled · 💊 stopped · 🧪 no-show · 🤒 not-treated · 💉 skipped · ✈️ not-flown · 🥼🔴 Doctor-1
   reject · 🥼🥼🔴 Doctor-2 reject. = girls with that negative close in the window. A negative close ≠ an exit.
3. **Exits → reason — "who we lost and why"**. Columns: Left · cause by funnel stage (🆕…✈️ = the last
   event before the exit) · 🗑 archive · ↩️ to calling. Left = girls with `archived` OR
   `returned_to_queue` in the window (left half = cause, right half = channel; both sum to Left).

**Doctor-1 reject (🥼🔴) appears in BOTH table 2 (failure stat) AND table 3 (exit cause)** — by
design, different tables, no double-count concern. **Doctor-2 reject (🥼🥼🔴) is in table 2 only** —
she stays as a surrogate, so it is never an exit.

**No-activity girls:** a girl in потенциальные with no event in the window still gets one row on her
manager's sheet — per-girl fields filled, `Action` = `нет активности за период`, `Status` = her state
at period end (🆕 / 💤), other cells `—`.

**Detailed sheets** are sorted per «Sorting» (🛠 → 🟠 → 💤 → 🟡 → 🆕 → exited).

**Filename `<window>` form:** `today`→`2026-06-06` · `yesterday`→`2026-06-05` · `last 7 days`→
`2026-06-01_07` · `this month`→`2026-06` · `last month`→`2026-05`.

**Data pull:** `candidate_events` JOIN `contacts` JOIN `managers`, folded to the window's end, grouped
per manager. The same query feeds the summary counts AND the per-manager detailed sheets.

**Implementation note:** the trickiest part is the **fold** (deciding per stage what is open/closed,
idle vs active, and the sort "winner"). The rules are in this file, but the source of truth is the
project's fold code (`potential/services/track_state/*` — `compute_period/coke/analyses/doctor_1st/
doctor_2nd/treatment/track_c/track_d`, `fold.py`). **Reuse it** (call it with events filtered to the
window's end) rather than re-deriving the state machine by hand — that avoids subtle drift.

## Open decisions
- A "current step" summary row per girl: **not doing** — the full action chain already shows the dynamics.
- A counts header line inside each manager sheet: **deferred** — the Summary sheet already covers counts.
- To make this spec runnable as a skill: add YAML frontmatter + wire into the qa-assistant (read-only DB).
