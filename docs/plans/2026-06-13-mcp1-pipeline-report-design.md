# MCP1 — MCP foundation + Потенциальные report + owner role — design

Date: 2026-06-13. Status: design (brainstorming with owner). Deepens the umbrella
concept `docs/plans/2026-06-11-assistant-mcp-platform-design.md` §Phase 1. The report
SHAPE source of truth is `manager-pipeline-report.md` — this design records the changes
to fold into it (and into the new `docs/qa/` spec pair) at the Execute spec-finalize step.

## Problem / goal
The ❓ assistant can only answer questions from Skills. The owner wants it to DO one
concrete thing first: build the Потенциальные analytics report (`.xlsx`) — per manager,
per girl, the full funnel chain + summary tables. Building it by hand (LLM folding events
in-context) is slow and burns the $200/mo Agent SDK pool; a deterministic Python builder
does it in 1–2 s, identically, almost token-free.

This phase also fixes report-shape drift discovered during design (the Donor program and a
class of date bugs) and unblocks the assistant to answer about ALL shipped skills, not just
Обзвон/Потенциальные.

## Scope (one phase, one design — do NOT split)
1. **MCP foundation** — `libs/mcp/` core (registry + role gate + server assembly).
2. **Owner role** — `role='owner'` in `call_bot.managers` (column exists, no migration).
3. **Потенциальные report** — `PipelineReportService` + `report_potential(window)` tool +
   `[📊 Отчёт по Потенциальным]` button + window picker.
4. **❓ main-message edit** — the ❓ tab main message gains the report capability text.
5. **Report-shape fixes** (7 correctness gaps) + **2 new summary tables** + column reorder.
6. **Assistant brain expansion** — answer about Реклама/Анкета too (skills already generated;
   generator script already done — ONLY the brain + index intro need words).
7. **`potential-pipeline-guide` rewrite** — fuller, more correct big-picture skill (English).
8. **Spec pair** `docs/qa/<feature>.md` (manager) + `docs/qa/system/<feature>.md` (system).

## Architecture — the "constructor" (frozen after this phase)
Three decoupled layers; later phases only ADD tools, never edit the core (mirror of umbrella):

```
business services (PipelineReportService, …)        ← all logic; MCP-unaware
        ↑
thin tool wrappers (AssistantTool: name/description/roles/run)  ← 10–20 lines each
        ↑
transport: in-process SDK MCP server (create_sdk_mcp_server)    ← one assembly function
```

- **`libs/mcp/`** — `registry.py` (`AssistantTool` Protocol + collection), `server.py`
  (filter tools by requester role → `create_sdk_mcp_server` → wire into
  `ClaudeProcessManager._build_options` via `mcp_servers` + per-session `allowed_tools`).
- **Tools live in their domain project** (`potential/` for `report_potential`), registered
  via Dishka provider / auto-discover — adding a tool = adding a file, zero edits in `libs/`.
- **Role gate, double-locked**: a tool whose `roles` excludes the requester is NOT registered
  into that session (invisible to Claude) AND re-checks `telegram_id` server-side at run time.
- **Button path never touches Claude**: aiogram handler → `PipelineReportService` directly.
  MCP is the second entry for free-text windows («за два месяца», «с 1 по 15 мая»). Buttons
  keep working when the $200/mo Agent SDK pool is exhausted.
- YAGNI: one Protocol, one registry, one assembly function. No pipeline engines, no inheritance.

## Owner role
- `role='owner'` value in `call_bot.managers` (column exists; no migration). Owner = clinic
  owner, added as a manager row. **Owner sees ONLY the ❓ assistant — NO Обзвон/Потенциальные tabs**
  (changed from the umbrella's "sees all tabs" — owner decision 2026-06-13; see «Owner screen»).
- Reports are IDENTICAL for all roles — managers see each other (transparency, owner decision
  2026-06-11). Owner-ONLY capabilities (e.g. `query_logs`) come in phase 4, not here.

## The report — output
A real Excel `.xlsx` (openpyxl), NOT a chat message. Filename `Потенциальные_<window>.xlsx`.
Windows: `today · yesterday · last 7 days · last 14 days · this month · last month`, plus
free-text windows parsed by Claude via the tool. Rendered for the owner in **Russian**
(Display tokens); `Full text` cells verbatim from stored `full_ru` (may be RU or UZ), never
translated, never truncated.

The result message is ALWAYS the same fixed short text + the file. No dynamic summary in chat
(owner decision; Telegram can't render wide tables anyway). Follow-up questions go to Claude,
which calls the same tool in a compact data mode.

### Workbook layout
- **Sheet 1 «📊 Сводка»** — 5 summary tables stacked (see below), one row per manager + Итого.
- **Sheet per manager «👤 <Имя>»** — that manager's detailed per-girl tables, each girl's full
  current-cycle chain. A **per-manager summary line** sits at the top of the sheet (new).
- *(optional)* **«События»** — raw event log for self-pivoting.

### Column order — funnel progression, ✈️ Вылет LAST (owner decision 2026-06-13)
Every stage-keyed table (Воронка, Сбои) orders columns by the funnel hierarchy from earliest
to furthest, exactly the list's stage hierarchy reversed, so **flight is the last stage column**:

`🔖 → 🌙 → 💊 → 🧪 → 🤒 → 🥼 → 🥼🥼 → 💉 → ✈️`

(Source: `manager-pipeline-report.md` «Sorting» stage hierarchy, line 205, reversed.)

## Sheet 1 «📊 Сводка» — the 5 tables
Each cell = number of DISTINCT girls who had that event in the window (not event count).

### Table 1 — Воронка ("докуда дошли")
Columns: `Менеджер · Зашло · 🆕 · 🔖 · 🌙 · 💊 · 🧪 · 🤒 · 🥼 · 🥼🥼 · 💉 · ✈️ · 🛫 улетели · Конв.`
- Counts: Зашло=`added_to_pipeline` · 🌙=`period_waiting` · 💊=`coke_course` · 🧪=`analysis_submitted`
  · 🤒=`treatment` · 🥼=Doctor-1 verdict given (`ok`/`treatment_needed`; rejects → losses, not here)
  · 🥼🥼=`doctor_2nd` · 💉=`dif_injected` · ✈️=`flight_rescheduled` · 🛫=`flown` OR
  `contact_joined_program` (FIX #3) · 🆕/🔖/🟠/💤 = state at window end.
- **Конв. = 🛫 / Зашло** within the window (period ratio, not a strict cohort).

### Table 2 — Сбои на этапах ("где спотыкаются", she may stay)
Real outcome names (verbatim from templates), flight last:
`Менеджер · 🔖 Отменено · 🌙 Отказ · 💊 Перестала · 🧪 Не пришла · 🤒 Не лечилась · 🥼 Не подходит · 🥼🥼 Не подходит (донор) · 💉 Не уколола · ✈️ Не улетела`
- = girls with that negative close in the window. A negative close ≠ an exit.
- **💊 Перестала counts MANUAL/global stops only** — `stopped_coke` with `auto_trigger`
  (`dif_injected`/`flown`) is a 🟢 progress close, never a stumble.
- 🥼 Не подходит (Doctor-1 reject 🔴) also appears in Table 3 as an exit cause (by design,
  different tables). 🥼🥼 Не подходит (донор) is Table 2 ONLY — she stays a surrogate.

### Table 3 — Выход → причина ("кого потеряли")
`Менеджер · Ушло · 🗑 архив · ↩️ в обзвон · 🔄 передано (не потеря)`
- Ушло = girls with `archived` OR `returned_to_queue` in the window. **Reassignment is NOT an
  exit** (she stays in the system under another manager) — shown for transparency, excluded
  from Ушло.

### Table 4 — Источник → конверсия (NEW)
`Источник · Зашло · 🛫 улетели · Конв.` for 📞 Обзвон / 📣 Реклама Telegram / 💬 Реклама WhatsApp.
- Answers which acquisition channel converts. Cheap: `contacts.source` + exit events.

### Table 5 — Программы (NEW)
`Менеджер · 🤰 Сурмама · 🥚 Донор · 🤰🥚 Сурмама + донор · — не выбрана`
- Surfaces donor volume now that a pure Donor program exists. Cheap: `contacts.program_type`.

## Sheet per manager «👤 <Имя>» — detailed per-girl table
Unchanged column set (the window filters GIRLS, never actions; full current-cycle chain each):
`Девушка · Источник · Заявка · Добавлена · Программа · Действие · Создано · Старт · День · Срок ·
Перенос · Закрыто · Статус · Полный текст`.

**New per-manager summary line at the top of the sheet:**
`👤 <Имя> — N девушек · 🛫 K улетели (Конв.) · 🟠 X просрочено · 💤 Y простаивает · средний цикл Z дн.`

**What changed in the detailed table (vs current spec):**
- `Программа` column now renders the pure **🥚 Донор** value (FIX #1).
- 🥼🥼 Врач 2 (донор) row renders correctly: donor reject = 🔴, NOT a global stop — the girl
  continues (e.g. proceeds to 💉 ДИФ). Donor reject text from the donor text field (FIX #6).
- Dates on donor / closed rows no longer render «?» (FIX #2 — scan all date keys).

Status legend (same as card): 🟡 open on time · 🟠 overdue · 🟢 closed OK · ❌ closed negative ·
🔴 doctor reject · 🛠 broken data · 💤 idle (flag by Name).

## Excel formatting requirements (owner 2026-06-13)
- **Icons EXACTLY as in the spec/code** — every icon in the `.xlsx` (statuses 🟡🟠🟢❌🔴🛠, actions
  🌙💊🧪🥼🤒🥼🥼💉✈️🔖, programs 🤰🥚🤰🥚, sources 📞📣💬, entries) is taken VERBATIM from the same
  `_t(...)` / render code as the card & list — never invented, never a look-alike. The report
  reuses the SAME icon source as the screens.
- **Column width ≥ header width** — no column narrower than its own header text; columns auto-size
  to the wider of (header, content).
- **Text columns wide + wrap** — `Полный текст` (and any long-text column) is set WIDE with text
  wrapping ON, so long notes wrap inside the cell instead of being clipped.
- (Already in the report spec: freeze the header row, autofilter, `DD.MM` dates, `Конв.` as %,
  status icons kept in-cell, one sheet per manager + «📊 Сводка».)

## The 7 correctness fixes (fold into `manager-pipeline-report.md`)
| # | Fix | Evidence |
|---|---|---|
| 1 | Pure **🥚 Донор** program: add to `Program` table + Display tokens (`Донор`/`Donor`). Effective-program note: after donor reject the stored value stays `surrogate_donor`/`donor`; the report shows the STORED (chosen) program — the reject is visible on the 🥼🥼 row (owner decision) | `ProgramType` enum has 3 values `enums.py:69-72`; header label `header.py:18-19`; report omits at `manager-pipeline-report.md:57,162-167,490` |
| 2 | **All date keys** enumerated + scanned by priority (same class as the advisor HISTORY «?» bug). Missing today: `donor_expected_at`, `period_date`, `skip_date`, `not_flown_date`, `new_result_date`, `date`, `verdict_date`, `rejection_date`, `joined_date`, `result_date` | full key list `events-catalog.md`; advisor precedent `advisor_context.py::_DATE_KEYS` |
| 3 | **🛫 / Conv. count `flown` OR `contact_joined_program`** — join can happen without a flight row, else conversion under-counts | `events-catalog.md:24` (`contact_joined_program` → IN_PROGRAM); funnel `manager-pipeline-report.md:561` counts `flown` only |
| 4 | **Archive `negative_event`** (📋 Готовая button; text from last negative event) added to exit rows — today only `manager_custom`/`auto_criteria`/after-reject are listed | `archive_flow.py:14-19`; report `manager-pipeline-report.md:332-339` |
| 5 | **Data-source predicate vs window rule** — predicate must include girls who EXITED in the window (archived/returned/joined), not only current `hot/warm`, else exited girls vanish from a past-window report | report `manager-pipeline-report.md:33` (hot/warm) vs window rule `:539-551` |
| 6 | **Donor-reject text key** — confirm exact payload key (`full_*` vs `donor_full_*`) at finalize; render reads `donor_full_ru` | catalog `events-catalog.md:61` says `full_*`/`donor_full_*`; render `track_b_doctor_2nd_line.py:54-56` |
| 7 | **Facts:** COC `/42` only (UI caps at 1 extension, drop `/63`); auto-criteria example «two cesareans or more» not «three» (threshold `≥2`) | `coke_extend_flow.py:103`; `terminal.md:39` |

Plus one structural note (covers ~12 pedantic agent findings): the builder MUST **reuse the
fold + `status_circle`** (already mandated `manager-pipeline-report.md:591-595`) — that auto-covers
COC auto-stop, overdue computation, card-mode visibility, orphaned chains. Do NOT re-derive.

## New analytics — what's IN this phase vs deferred (owner decision 2026-06-13)
- **IN now** (cheap, high value): Table 4 (Источник→конверсия), Table 5 (Программы),
  per-manager summary line (girls / flown / overdue / idle / avg cycle).
- **Deferred to a later analytics phase**: time-in-stage, manager responsiveness (entry→first
  action) + capacity, doctor-reject rate, reschedule churn, re-entry rate, age/BMI distribution,
  treatment-supplement frequency, treatment→analyses turnaround, overdue aging buckets.

## Assistant brain expansion
**The generator is already done — do NOT touch it.** `setup_qa_assistant.sh:12` already has
`SKILL_PROJECTS=(call potential qa webapp ad_telegram)`, so on every deploy it generates
SKILL.md for all five projects (Обзвон, Потенциальные, Помощник, Анкета/webapp,
Реклама/ad_telegram) + the `specs-index`. The Анкета/Реклама skills already exist on disk.

**The ONLY gap is the brain** — `docs/qa/system/assistant-claude.md` still frames itself as
"exactly two features: Обзвон + Потенциальные. Nothing else", so the assistant REFUSES the
already-generated Анкета/Реклама skills. The brain is the assistant's instruction file and is
written ENTIRELY in English; the one exception is the user-facing refusal phrase, which stays
a RU/UZ pair because the manager reads it on screen.

**Edit these THREE spots in `assistant-claude.md` (English prose), consistently:**
1. **Line ~3 (Role)** — replace "exactly two features: Обзвон + Потенциальные. Nothing else"
   with the full topic list: Обзвон, Потенциальные, Реклама (ad_telegram), Анкета (webapp).
2. **Knowledge sections** — today there are two blocks ("Обзвон knowledge = Skills",
   "Потенциальные knowledge = Skills"). Generalise to ONE block: "for ANY question → open
   `specs-index` → find the topic section → open that one skill → answer strictly from it",
   covering every section the index now lists. (The open-specs-index→find→open logic is already
   generic; only the "two topics" framing changes.)
3. **"CRITICAL — knowledge boundaries" block (lines ~25-31)** — the user-facing refusal phrase
   currently reads «Я отвечаю только про Обзвон и Потенциальные.» / «Men faqat Qo'ng'iroqlar va
   Potensial haqida javob beraman.» Rewrite the RU/UZ pair to the new topic list (e.g. "Я отвечаю
   только про Обзвон, Потенциальные, Рекламу и Анкету." + the Uzbek equivalent). It STAYS a RU/UZ
   pair — it is the only non-English string in the file.

Also update the `specs-index` intro text (the part emitted by `setup_qa_assistant.sh` around
lines 40-48) so it announces all topic sections, not just Обзвон/Потенциальные — but do NOT
change the script's loop or `SKILL_PROJECTS`. (Memory: this was the deferred item «assistant
runtime prompt lacks webapp+ad topics».)

## `potential-pipeline-guide` rewrite (IN MCP1 — owner decision 2026-06-13)
The big-picture skill `docs/potential/pipeline-guide.md` predates the donor program and many
rules; it is outdated and thin. Rewrite it to be more correct, fuller, and clearer. It is a
MANAGER skill → written ENTIRELY in English; on-screen labels referenced as emoji + an English
word (`🔖 Other`, `🥼🥼 Doctor 2nd`); keep it pure prose with NO exact RU/UZ on-screen strings
(so it needs no "All strings" table) and KEEP the STRICT-RULE banner. It is parametrized by the
docs drift-lock tests (`tests/libs/docs/`), so the English-only + banner discipline is enforced.

**A. Accuracy fixes:**
- THREE programs, not "donor if ≤31": **Surrogate · Donor · Surrogate + donor**; age ≤ 31 is
  required only for the donor-containing ones. The program is CHOSEN at 🧪 Analyses entry, the
  LATEST choice wins, age > 31 blocks the donor buttons.
- **Doctor 2 (donor)**: a donor reject does NOT stop the pipeline — she stays a surrogate and
  continues. Only a **Doctor 1 reject is a global stop** (everything closes, archive only).
- COC tablet specifics (Regulon, tablet 10 / 18) are MEDICAL GUIDANCE, not bot-enforced rules —
  say so.

**B. New sections to add:**
1. **Funnel map** — all steps with icons: entry → `🔖 Other` (optional wait) → `🌙 Period` →
   `💊 COC` → `🧪 Analyses` (+ program choice) → `🥼 Doctor 1` → `🤒 Treatment` (if needed) →
   `🥼🥼 Doctor 2nd` (donor, ≤31) → `💉 DIF` → `✈️ Flight`.
2. **The three programs** — what each is, when chosen, "latest choice wins", age block.
3. **Actions are independent + the two hard rules** — parallel actions; the only hard blocks are
   Doctor 1 reject (global stop) and `🔖 Other` exclusivity.
4. **Terminal outcomes** — `✈️ Flight` = joined the program; `🗑 Archive` (blacklist, discuss with
   management first); `↩️ Return to calling`; `🔄 Reassign` to another manager.
5. **Idle & "don't chase"** — when a girl sits with no action assigned.
6. **Anketa gate** — the medical track opens only after the full anketa is complete.
7. **Re-entry** — a returned/archived girl can come back and starts fresh.
8. **Button colours (brief)** — 🔵 available / 🟢 active / 🔴 blocked → cross-link
   `potential-main-card-buttons`.

**C. Format & clarity:**
- An English ASCII funnel diagram at the top.
- Cross-links to the deep skills (`potential-track-a/b/c/d`, `potential-terminal`,
  `potential-main-card-buttons`) — the guide ROUTES deeper, never duplicates their detail.

## Manager ❓ assistant + report UX (finalized with owner 2026-06-13)
Two persistent messages on the ❓ surface — never confuse them:
- **ANCHOR message** — the tab row `[📞] [💎] [❓]`. NEVER changes content; only the active-tab
  colour swaps (`update_anchor_tab`). The report flow does NOT touch the anchor.
- **WORKING message** (the qa `enter_prompt` surface) — has exactly TWO states, edited in place:
  1. **Home (intro)** — lists the topics the assistant answers (Обзвон · Потенциальные · Реклама ·
     Анкета) + example questions + `Напишите вопрос 👇`, with one inline button below the text:
     `[📊 Отчёт по Потенциальным]`. This is the resting state.
  2. **Period picker** — after pressing `[📊]`, the SAME message is edited to: bold header
     `📊 Отчёт по Потенциальным`, `За какой период собрать?`, hint «другой период — напишите
     словами», then the inline keyboard: `[Сегодня] [Вчера] · [7 дней] [14 дней] · [Этот месяц]
     [Прошлый месяц] · [◀ Назад]`. (Telegram layout: all text in the bubble, buttons below it.)
- After a period is chosen (or `◀ Назад`), the working message RETURNS to Home — there is no
  dead-end "готово" state to escape from.
- **The `.xlsx` is a SEPARATE new message** (a document with a short caption, e.g. «📊 Отчёт за
  этот месяц готов») — text cannot be edited into a document, so the file always comes as its own
  message below.

**Two entry paths to the report (both end in the same `PipelineReportService`):**
- **Button** — token-free, deterministic, never touches Claude; returns the file. Works when the
  $200/mo Agent SDK pool is exhausted.
- **Free text** — the manager writes words; Claude parses arbitrary windows («за май», «с 1 по 15»)
  and EITHER returns the file OR answers questions about the data in words (drill-down: only
  overdue, only donors, one girl, compare managers). Costs Claude tokens.
- Therefore `report_potential` has TWO modes: **file** (button / «дай файл») and **compact data**
  (conversational answers).

**Context-aware date interpretation:**
- On the **period-picker card** the context is already "report", so bare dates → immediately the
  report window (no clarification).
- On the **Home/general surface** bare dates are ambiguous → the assistant asks one short
  clarification («Собрать отчёт по Потенциальным за май?») unless the manager already wrote a clear
  ask («отчёт … за …»).

## ❓ Home message copy — ONE `enter_prompt` for ALL roles (owner = manager with `role='owner'`)
There is a SINGLE intro for managers AND owner (no per-role text). Category names are **bold**
(`<b>…</b>`). RU draft below; UZ pair verbatim from code at finalize. Topics are listed as 4 bold
categories so a brand-new owner immediately sees what can be asked:
```
❓ <b>Помощник</b>

Помогу разобраться в боте и соберу отчёт. Отвечу по темам:

📞 <b>Звонки</b> — как идёт обзвон, статусы, кнопки
💎 <b>Потенциальные</b> — ведение девушек по этапам
📣 <b>Реклама</b> — заявки из Telegram и WhatsApp
📋 <b>Анкета</b> — форма девушки

Напишите вопрос своими словами — например, «как работает обзвон?» или «что значит этот значок?».
```
FINAL — use this text exactly (owner-locked 2026-06-13). NO closing line about the report. Inline
button below: `[📊 Отчёт по Потенциальным]` — the button is self-explanatory. Examples are GENERIC
(no «красная кнопка»/«список» the owner doesn't know yet).

## Owner screen
Owner = a `managers` row with `role='owner'`. The screen is the SAME assistant working message +
the SAME `enter_prompt`, with ONE difference: **no tab anchor row** — the `[📞] [💎]` (and even the
`[❓]`) tabs are not built for owner, because his Обзвон/Потенциальные lists are empty and there is
nothing to switch to. His main message is ALWAYS the assistant. Defense: tab-switch handlers reject
`obzvon`/`potential` for `role='owner'` (in case a stale button is tapped). The report flow
(button → picker → file) is identical to the manager's.

## Button styling & performance (owner asks 2026-06-13)
- **All inline buttons are BLUE** (`style="primary"`) — the report button and the period buttons.
  (Telegram "colours" = aiogram styled buttons; same mechanism as the existing tab row.)
- **Never block the trainee >500ms.** Pressing a period ACKs instantly (CallbackAnswer pre=True) +
  shows «⏳ Собираю отчёт…», then the file is sent. The working-message edit back to Home is a
  fire-and-forget render.
- **The build is BLOCKING (CPU) — run it in `asyncio.to_thread`.** openpyxl + the fold are synchronous
  and CPU-bound; the GIL means `asyncio.gather` does NOT speed them up. So: one async DB pull, then
  the whole fold+workbook render wrapped in a single `asyncio.to_thread(...)` so the event loop is
  never blocked. Do NOT promise per-manager parallelism — it's one threaded build.
- **One DB pull, no N+1** — a single `candidate_events JOIN contacts JOIN managers` query feeds ALL
  sheets (per «Data pull» in `manager-pipeline-report.md`); never query per manager/girl.
- Button path is token-free (no Claude). Free-text path uses the Agent SDK pool — keep prompts lean.
- `__slots__` on the new service; reuse the existing fold code (no re-derivation).

## Cross-cutting MANDATORY requirements (CLAUDE.md + .claude/rules/* — do all, they are gates)
**Dependencies** — add `openpyxl` via `uv add openpyxl` (NOT currently a dep); pin in `pyproject.toml`.

**Logging (`.claude/rules/logging.md`)** — every new/changed path emits `structlog` events or it is
rejected:
- `module` tag is automatic from the logger name: events in `potential/` → `module=potential`,
  events in `qa/` → `module=assistant`. Use `structlog.get_logger(__name__)`.
- 100% behavioural capture (button press, the period chosen, popups) is INHERITED from
  `BehaviourLogMiddleware` — do NOT hand-log buttons in handlers.
- Emit BUSINESS events with a `flow_run_id` bound at flow entry: `report_requested` (window kind,
  manager_id), `report_built` (window, girls_count, managers_count, duration_ms), `report_empty`
  (window) for the 0-girls case, `report_failed` (window, error) on build error. Both a
  `*_started` AND a `*_completed`/terminal event are MANDATORY (drift-lock enumerates flow modules).
- Free-text path already logs `qa_answer_sent` (question+answer). The tool call logs its window.
- Register every new event name in the registry: the report SERVICE events → `docs/potential/system/
  logging-events.md`; the qa-handler events → `docs/logging-events.md`. (A new event without a
  registry entry fails the drift-lock.)

**Bilingual UI (`.claude/rules/templates.md`)** — every new on-screen string via `_t(ru, uz)`:
period-picker title + 6 button labels + «◀ Назад», «⏳ Собираю отчёт…», the file caption, «За этот
период девушек нет», the free-text clarify line, the enter_prompt. Each new `templates.py` carries a
UZ-branch test (`_lang_var.set("uz")`). The report's INNER strings (Display tokens, headers) stay
Russian-only by design (owner-facing Excel) — that is allowed (not trainee UI), but sourced from
`manager-pipeline-report.md` «Display tokens», not invented.

**Timezone (`.claude/rules/timezone.md`)** — window boundaries (today / yesterday / 7-14 days / this
month / last month) computed in **Asia/Tashkent** via `business_today()` / `now_tashkent()` from
`libs/common/timezone.py`. NEVER naive `date.today()` / inline `ZoneInfo`. Fold "as of window end"
uses the same Tashkent clock. Tests patch the shared clock (`frozen_now`).

**Error handling (`.claude/rules/error-handling.md`)** — a failed build (DB down, openpyxl error)
MUST NOT leave the manager silent: reply with a bilingual fallback («Не получилось собрать отчёт,
попробуйте позже» / UZ) AND `logger.exception` so `TelegramErrorHandler` forwards it to the error
topic. Narrow excepts (no bare `except Exception`). Webhook/DB excepts per the existing convention.

**Mock-server parity (`.claude/rules/testing.md` §Mock parity)** — `sendDocument` is ALREADY routed
in the mock (`tests/mock_server/methods/media.py` + `server.py:165`), so no new handler is needed;
BUT add a mock-feature test that the report sends a document, and run `/mock-sync`. If the build ends
up using any other new Telegram method, add it in the same phase.

**Spec sync + drift-locks (CLAUDE.md SPEC SYNC + ENGLISH SKILLS)** — the qa feature owns a PAIR:
`docs/qa/<feature>.md` (MANAGER skill — English skeleton, screen mock-ups in English, STRICT-RULE
banner, a `## All strings (RU / UZ)` table with the period-picker/enter_prompt strings VERBATIM from
the new `templates.py`, ≤500 lines, YAML frontmatter `description`) + `docs/qa/system/<feature>.md`
(SYSTEM twin — MCP wiring, role gate, tool schema, both tool modes, the build pipeline, all
branches). `qa` is already in `SKILL_PROJECTS`, so the manager spec auto-ships as a skill. The
drift-lock suite (`tests/libs/docs/`) enforces English-only outside RU/UZ tables + STRICT-RULE banner
+ one-string-one-table — applies to the new qa spec, the brain edit, AND the pipeline-guide rewrite.

**Monorepo boundaries (CLAUDE.md)** — `libs/mcp/` MUST NOT import `call_bot`/`potential`/`qa`
(grep drift-lock). The `report_potential` tool lives in `potential/`, registered via a Dishka
provider in `potential/providers/`. Its `roles` = ALL roles (manager + owner) — the report is for
everyone; it is NOT owner-only.

**Compact data mode (define the shape)** — in data mode `report_potential` returns a COMPACT
structured summary (per-manager + per-girl folded state: stage, status, overdue days, key dates,
notes) as JSON for Claude to narrate — NOT the `.xlsx` bytes, NOT raw events. Keep it small to
protect the Agent SDK token pool.

## DRY / reuse — REUSE what exists, EXTRACT the generic bits to `libs/` (CLAUDE.md DRY + boundaries)
The Plan MUST NOT write new code where a helper already exists, and MUST place project-agnostic
pieces in `libs/` so the **MCP2 обзвон report** (committed next phase) reuses them instead of copying.

**REUSE (existing — do NOT reimplement):**
- Blue buttons → `libs/telegram/colored_button.py` (`ButtonStyle`) + the `styled_button` used by
  `libs/templates/main_keyboard.py`. The report/period buttons use the SAME styled-button path.
- Send text (progress / empty / clarify) → `libs/telegram/llm_message.py::send_llm_text`.
- qa surface lifecycle → `qa/services/qa_tab_service.py` (`QATabService`),
  `libs/services/claude_runner.py::leave_claude_surface`, `RedisQASession`.
- Claude/MCP wiring → `libs/services/claude_process_manager.py::_build_options` (add `mcp_servers`
  + per-session `allowed_tools`; do not fork the manager).
- Clock → `libs/common/timezone.py` (`business_today`, `now_tashkent`) — never a new clock.
- Fold → `potential/services/track_state/*` + `fold.py` (call with events filtered to window end).
- Icons / status / program labels (so the `.xlsx` matches the screens 1:1) →
  `potential/.../render/action_icon.py::ActionIcon`, `render/track_line.py::status_circle`,
  `render/header.py` program labels. SAME source as the card/list — never a parallel icon list.
- Owner-facing RU strings → `manager-pipeline-report.md` «Display tokens» (not invented).
- Budget banner («Лимит запросов») → `libs/templates/claude_banners.py` + `classify_error`
  (`credit_limit`). Error topic → existing `TelegramErrorHandler` via `logger.exception`.

**EXTRACT to `libs/` NOW (generic + a known 2nd consumer = MCP2 обзвон report — avoids a rewrite):**
1. **Window math** → `libs/common/` helper `report_window(kind) -> (start, end)` in Tashkent for the
   6 fixed windows (today/yesterday/7d/14d/this month/last month). Both reports share it; tests patch
   the shared clock. (Free-text → Claude returns start/end, validated by the same helper.)
2. **Period-picker keyboard** → a `libs/` builder for the 6-window inline keyboard + «◀ Назад» (blue,
   via `colored_button`). Both report tools render the identical picker.
3. **Excel scaffolding** → `libs/excel/` (new): generic workbook formatting — freeze header row,
   autofilter, column width ≥ header + autosize, wrap-text on long columns, keep emoji icons in-cell,
   "sheet per group" + a summary sheet. Reports differ only in COLUMNS/DATA, not formatting → the
   scaffolding is project-agnostic. `PipelineReportService` (potential) and the future
   `ObzvonReportService` (call_bot) only supply columns + rows.
4. *(optional)* a `libs/telegram/` `send_document` wrapper (progress msg → build in `to_thread` →
   send document with caption) if no equivalent exists — reusable by any report tool.

**Keep project-specific:** the report's columns, the fold call, the icon/label source, and the
Display tokens stay in `potential/` (they are потенциальные-domain). `libs/mcp/` stays import-free of
any project. This split = generic in `libs/`, domain in the project — the same rule the codebase
already follows for providers/routers/skills.

## Spec sync (FINAL task of Execute — drafted here)
- `docs/qa/<feature>.md` — MANAGER spec (clean prose + screen mock-ups + RU/UZ strings table,
  STRICT-RULE banner); becomes a generated SKILL.md. Likely a new feature file (don't bloat
  `assistant.md`).
- `docs/qa/system/<feature>.md` — SYSTEM spec (screens↔files, the MCP wiring, the report fold
  reuse, role gate, tool schema, all branches).
- Report SHAPE changes land in `manager-pipeline-report.md` (its source of truth) — eventually
  it gains YAML frontmatter to ship as a skill too.

## Decisions log (owner, 2026-06-13)
1. One design for the whole MCP1 phase; report shape lives in `manager-pipeline-report.md`.
2. Column order = funnel progression, ✈️ Вылет LAST (like the list, reversed).
3. Table 2 columns use real outcome names verbatim from templates, not generic «отмена».
4. Add Table 4 (Источник→конверсия) + Table 5 (Программы) + per-manager summary line now;
   heavier analytics deferred.
5. Donor reject: `Программа` shows the CHOSEN (stored) program; the reject shows on the 🥼🥼 row.
6. Reports identical for all roles; owner = managers row with `role='owner'`, full access.
7. Assistant generator script is ALREADY done — only the brain (3 spots, English) + index intro
   change. The user-facing refusal phrase stays a RU/UZ pair (only non-English string).
8. `potential-pipeline-guide` rewrite is IN MCP1 (English skill; accuracy A + sections B + format
   C above). All design/spec prose is English; only on-screen answers to managers are RU/UZ.
9. ❓ report button lives INSIDE the assistant working message (Variant A), NOT in the anchor.
   Anchor stays 3 tabs / pure navigation.
10. Working message has 2 states (Home intro ↔ Period picker), edited in place; returns to Home
    after a period or ◀ Назад; the `.xlsx` is always a separate document message with a caption.
11. **Window shows ALL girls in the pipeline for the period — active or not — with NO special
    "no activity" tag.** Whether anything happened is self-evident from the rows/dates. (The window
    filters GIRLS, not actions; each girl renders her full current-cycle chain, folded to window
    end.) This DROPS the former «нет активности за период» token from `manager-pipeline-report.md`.
12. `report_potential` has two modes: file (button path, token-free) + compact data (conversational
    answers). Free-text windows parsed by Claude; bare dates clarified on Home, taken directly on
    the picker card.

## Owner `/start` integration (concrete touch-point in `call_bot`)
The owner surface is built by `call_bot`'s start flow / `main_message_service`. On `/start`, branch
on `role`: a `role='owner'` row installs ONLY the qa working message (the assistant Home) — NO anchor
tab row, NO Обзвон/Потенциальные main/list install. A manager keeps today's anchor + main + tabs.
This is the single place where the "owner sees only ❓" rule is enforced at render time (the
tab-switch handler rejection is the defensive second lock). Verify the qa surface can be the resting
main message for owner without the obzvon/potential plumbing assuming a card/list exists.

## Files affected (for the Plan step — File Map)
- `pyproject.toml` — add `openpyxl` (`uv add openpyxl`).
- `libs/mcp/registry.py`, `libs/mcp/server.py` (new core; no `call_bot`/`potential` imports).
- `libs/services/claude_process_manager.py` (wire `mcp_servers` + `allowed_tools` by role).
- `libs/common/` window helper `report_window(kind) -> (start, end)` in Tashkent (shared w/ MCP2).
- `libs/` period-picker keyboard (6 windows + ◀ Назад, blue) — shared w/ MCP2.
- `libs/excel/` (new) — generic workbook scaffolding (freeze/autofilter/autosize≥header/wrap/icons).
- `potential/services/pipeline_report_service.py` (new; supplies columns+rows, reuses
  `potential/services/track_state/*` + `libs/excel/`; build wrapped in `asyncio.to_thread`).
- `potential/<...>/report_tool.py` (new `report_potential` AssistantTool, roles=all) + Dishka
  provider in `potential/providers/`.
- qa feature: ❓ report button + window-picker handler (edit working message) + send-document +
  `QATemplates.enter_prompt()` edit + new period/progress/empty/caption templates + UZ-branch test.
- `call_bot` start flow / `main_message_service.py` — owner branch (qa-only surface, no anchor).
- `call_bot.managers` — owner role usage (no migration; column exists).
- `docs/qa/<feature>.md` + `docs/qa/system/<feature>.md` (spec pair) + `docs/logging-events.md` +
  `docs/potential/system/logging-events.md` (new event names).
- `manager-pipeline-report.md` (7 fixes + 2 tables + column reorder; DROP «нет активности» token).
- `docs/qa/system/assistant-claude.md` (brain — 3 spots, English) + `setup_qa_assistant.sh`
  specs-index intro text ONLY (do NOT touch the loop / `SKILL_PROJECTS` — already done).
- `docs/potential/pipeline-guide.md` (rewrite — English skill, accuracy + new sections + diagram).
- Tests: unit (report builder + window math in Tashkent), handler via MockTelegramBot (button →
  picker → document), role-gate, mock-feature test + `/mock-sync`, E2E happy + failure path,
  UZ-branch, logging drift-lock (start+complete events), docs drift-locks.

## Edge cases — RESOLVED (owner 2026-06-13)
1. **Manager's report scope = ALL managers' sheets** (same as owner). Already settled in umbrella
   §Phase 1 / decision 3 ("reports identical for all roles, everyone sees everyone").
2. **Empty result** (0 girls in the period) — reply with a SHORT TEXT «За этот период девушек нет»
   and send NO file (don't produce empty `.xlsx`).
3. **Build progress UX** — show «⏳ Собираю отчёт…» on the working message, then replace with Home +
   send the file. Keeps the <500 ms ACK rule.
4. **Unparseable free-text window** — assistant asks one clarifying question / offers the buttons.
5. **Claude budget exhausted** — free-text path shows the existing «Лимит запросов» credit banner +
   advises the button; the BUTTON path always works (token-free).
6. **Owner role granting = MANUAL, no in-bot flow.** The owner is added by a one-off command/SQL the
   owner gives ("add this telegram_id as owner"); MCP1 builds NO role-management UI.
7. **Grouping = by the manager the girl is assigned to, NO labels.** Every active girl is shown
   under her assigned manager's sheet (his name), whether that manager is active or deactivated —
   NO «(уволен)»/inactive mark, NO separate «Без менеджера» sheet. Just group by `assigned_to` and
   show all active girls. The owner sees whose girls they are and can reassign.
8. **Filename for free-text windows** — `Потенциальные_2026-05-01_15.xlsx` (range form); fixed
   buttons keep their existing forms (`today`→date, `this month`→`2026-06`, …).
9. **Concurrent / double-tap** — ThrottleMiddleware covers the period buttons; a second build while
   one runs is ignored.
10. **`◀ Назад` / tab-switch mid-picker** — just returns to Home / switches tab; the half-started
    report is dropped (no DB writes happen until a period is chosen, so nothing to clean).
11. **Absurd / future free-text window** — Claude returns a normalized start/end; the tool validates
    `start ≤ end` and not in the far future. On a nonsensical range it asks to clarify rather than
    building an empty/huge file. (Team is 3 — no real size limit needed now.)
12. **Owner opens the bot** — `/start` shows the assistant Home directly (no tab to enter); the
    report button is right there. The report flow is identical to the manager's from that point.
13. **Report read-only** — the report and `report_potential` ONLY read; they write NO
    `candidate_events` / contact changes. (Reassigning an orphaned girl is a normal existing action,
    not part of this phase.)

## Window button set (final)
`Сегодня · Вчера · 7 дней · 14 дней · Этот месяц · Прошлый месяц` (6 buttons) + hint «другой период —
напишите словами». (Reconciles the umbrella's «Вчера+сегодня/no 14d» with the report spec's
`today/yesterday/7d/14d/this month/last month` — we take the report-spec set, with «Вчера» alone.)

## Out of scope
Обзвон report (MCP2), training/demo (MCP3), owner logs (MCP4), advisor (MCP5/6), heavier analytics
(listed above), in-bot role-management UI (owner added manually). No new migration. No
microservices/broker (stack locked).
