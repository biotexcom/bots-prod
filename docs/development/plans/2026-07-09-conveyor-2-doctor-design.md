# Конвейер-2 · Врач (doctor conduit) — design

> Date: 2026-07-09 · Status: **APPROVED — design CLOSED 2026-07-12** (written item-by-item with
> the owner 2026-07-09..12, owner's «закрывай дизайн»; survives until the LAST implementation
> phase's Post-work — multi-phase design, §4.23-A).
> Foundation: `2026-07-02-conduit-0-foundation-design.md` (§2/§4/§6/§9/§9А/§17). Screen-level
> prior art: archive `2026-06-18-lab-system-unified-design.md` §13 — each agreed item below
> REPLACES its §13 slice. Every UI string is quoted verbatim in Russian (bilingual `_t(ru, uz)`
> at build time as usual).
> Working rule (owner 2026-07-09): an item is discussed in chat → written here ONLY on the
> owner's explicit «записывай» → next item starts only on his go.
> Full discussion transcript (ARCHAEOLOGY ONLY — decisions there may be since REVOKED; THIS
> file is the sole source of truth): grep the session log
> `/root/.claude/projects/-root-clinic-bot/c49fd945-80ca-4455-b3c3-aef316e85ebb.jsonl` by
> keywords — never read it whole (11 MB).

## 0. How to read — glossary for a fresh session

- **Manager surfaces** = the Потенциальные bot: the **СПИСОК** (one row per girl: a `↳` main
  line + expandables) and the **КАРТОЧКА** (one girl: header, track lines, action buttons).
- **Sub-card** = tapping a track button on the card opens that track's small screen. In the
  conveyor world sub-cards have NO «Написать» button (Конвейер-1 removed it) — the manager
  just TYPES and the text enters the brain dialog; the only nav button is `◀ Назад`. When
  this document says «via ✍️» it means exactly that free-typing entry, not a button.
- **Fold** = card/list state is never stored; it is COMPUTED from the girl's append-only event
  history (`candidate_events`) by pure functions (`fold.py`). List and card read the SAME
  computed state, so a new line/hint appears on both automatically.
- **Programs**: `surrogate` (сурмама) · `surrogate_donor` (сурмама+донор) · `donor` (чистый
  донор). **Doctor 1 (🥼)** judges surrogacy; **doctor 2 (🥼🥼)** judges donor eligibility.
  Formally «doctor N» is not a column: doctor 1 = the person holding the active PRIMARY
  `surrogate_verdict` duty, doctor 2 = `donor_verdict` (§4.10).
- **ДИФ (💉)** = an irreversible injection given on the surrogate path; donor programs NEVER
  get it. **Вылет (✈️)** = the flight to the clinic. Both are card buttons behind a CODE gate.
- **«Собрано» / `ANALYSES_COLLECTED`** = the lab-side event «her analysis panel is complete»
  (Конвейер-1); it closes the 🧪 line green.
- **Track line** = one `{circle} {icon} {date} {text}` line on the card/list (existing
  `TrackLine` machinery). **Expandable** = Telegram `<blockquote expandable>` accordion under
  a line.
- **The PLAN / plan hint** = the doctor's verdict normalized into ordered steps (§4.3 C-E):
  what the girl must still do; rendered live under lines, shrinking as steps are done.
- **Circles**: 🔵 waiting on a partner (manager can't speed it) · 🟡 upcoming / 🟠 overdue
  (manager-owned date) · 🟢 closed positive · 🔴 terminal negative · ❌ reasoned close ·
  💤 idle (nothing active). Colour names are always written out (the owner is red-green
  colourblind).

## 1. Problem

Конвейер-1 built the manager↔laboratory half of the medical conduit. This phase builds the
DOCTOR half: `apps/doctor/` (new project) — the 1st + 2nd doctor working in TWO
Russian-language partner Telegram groups through one role-aware brain, verdicts with mandatory
motivation (foundation §9А), the deterministic code gates verdicts arm (ДИФ/Вылет), donor
routing, program-change questions, and the manager-card renders that make it all passively
visible.

**Decision drivers:** (1) every verdict captured WITH the doctor's reason — the corpus for the
future AI-verdict («копия врача»: motivation is perishable, unasked = lost); (2) passivity —
no pings in any direction, pull-only; (3) maximum reuse of the Конвейер-1 machinery — new code
only where the doctor domain genuinely differs; (4) determinism wherever a mistake is
irreversible (dispatch, gates, verdict invariants) — the brain judges, code enforces;
(5) the document itself readable by a context-free session.

**Success criteria:** (a) on «собрано» the girl reaches the RIGHT doctor with zero manager
taps; (b) every verdict lands with kind + real motivation + doctor-confirmed evidence + a plan
whose every step is executable by a non-medical manager; (c) the manager learns everything
passively (lines, hints, badges) — the bot never writes first; (d) ДИФ/Вылет follow the §4.3 G
matrix exactly, computed — never stored; (e) on deploy day every existing girl's card renders
exactly as the day before (zero migration, §4.11; ONE accepted deviation — §4.16-A repaints
the ДИФ/Вылет buttons red for ~6 legacy cure-first girls, colour+toast only); (f) the phase
passes the foundation-§16 live acceptance on LAB against `others/acceptance/anylysis/`.

## 2. Decision (finalized 2026-07-12)

**Implementation split:** NINE phases per the §4.23-A map (sweep → capture → lab-enrich →
core → verdict → plans-gates → messaging → triage-buttons → questions). One design, no
per-phase design docs; each phase's Plan reads only its map slices and holds ≤16 tasks
(exceeds → back to the owner for a re-slice, before Execute).

**Architecture & placement** (details in §4.10/§4.13): `apps/doctor/` mirrors `apps/lab/`
(features/board + dialog · services · repositories · adapters · providers); the brain at
`ai/surfaces/doctor-operator/` (thin CLAUDE.md + ONE verdict-rules file + shared
`ai/common/rules/*`); registry + work tables per §4.10 (migrations: registry in `call_bot`
namespace, cases in new `db/migrations/doctor/`); shared additions in `libs/` (surface-gated):
`read_case_file`, `deliver_to_topic` file_no extension.

**Reuse verdict: EXTEND existing components** (dry-registry consulted 2026-07-09). Reused
as-is: `TopicService`, `GroupSender`, `TopicGroupGuard`, checklist-card ops, the brain engine
(`ClaudeProcessManager`/pools/sessions/confirm markers), fold/advisor/badges/plan machinery,
delivery composition. Built NEW (narrow): doctor tables + case snapshot, verdict-kind button
flow, the program-question flow, `read_case_file`. No new frameworks, no new abstractions
beyond the duty-table split (§4.10).

## 3. Changes — overview (discussion agenda)

Conceptual items agreed with the owner on 2026-07-09. Status: ✅ agreed → §4.x (all 24 are ✅
— the table is now the map from item № to its section).
Numbers stay stable — they are how the owner and the doc refer to items.
**DESIGN CLOSED 2026-07-12** — all 24 items ✅ (№24 folded 2026-07-11 with per-item owner
approval; №21 last → §4.23). Grill = §5 · self-review = §6 · §1/§2 finalized. Implementation
= the §4.23-A NINE-phase map (owner-approved 2026-07-12); the backlog holds the remaining rows;
the CURRENT phase is **ф8 `conveyor-2-triage-buttons`** (hand-off
`docs/development/handoff/conveyor-2-triage-buttons.md`, seeded NEXT=Design; it ALSO carries
the owner's 2026-07-16-evening RIGHTS & PRESS PROTOCOL — supersedes the ф7 morning matrix —
plus the probe-belt brain-tuning findings, both first-class ф8 work items). ф1
`conveyor-2-brain-sweep` CLOSED at its Post-work 2026-07-13, ф1а `conveyor-2-brain-pack` (the ф1
residue, inserted by the owner 2026-07-13) CLOSED at its Post-work the same day, ф2
`conveyor-2-capture` CLOSED at its Post-work 2026-07-13 (`d0c71083`..`9dbe87f7`), ф3
`conveyor-2-lab-enrich` CLOSED at its Post-work 2026-07-14 (`89a7247f`..`5542e6e2`), ф4
`conveyor-2-core` CLOSED at its Post-work 2026-07-14 (`e83d7786`..`5bfc88d2`; Execute
`6074f781`..`62faec33`, Post-work `14f7809b`+`5bfc88d2`), ф5 `conveyor-2-verdict` CLOSED at
its Post-work 2026-07-14 (Execute `89fe5fe8`..`aefb3248`, Post-work `d89e19ca`+`9520cf8c`+
`d8021ed2`) — the shipped ф5 behaviour lives in `docs/system/apps/doctor/verdict.md` — and ф5а
`conveyor-2-group-engine` CLOSED at its Post-work 2026-07-15 (Execute `f50b80fd`..`d4f52694`,
Post-work `177b5216`+`734cc632`) — the shipped conductor lives in
`docs/system/libs/flows/topic-turns.md` + the rewritten `verdict.md` — and ф6
`conveyor-2-plans-gates` CLOSED at its Post-work 2026-07-15 (Execute
`c7491e91`..`6dbb68a3`, Post-work `716cf91d`+`a7db7375`; manager renders + plan
hints + ДИФ/Вылет gates + reject/donor-try branch + secondary rounds + ОЖИДАЕТСЯ
+ CALENDAR strip shipped, ф1 probe 7 GREEN; §4.23-A ф6 map row done) — and ф7
`conveyor-2-messaging` CLOSED at its Post-work 2026-07-16 (Execute `882207d2`..`d86395d0`,
Post-work `c8d412de`+`8b283c1b`+the teardown docs commit; the silent observer + fate table
`observer_proposals` + rights matrix + relays + inbox + voice shipped, 10-probe belt 10/10;
the shipped observer lives in `docs/system/apps/doctor/observer.md`)
— all plans + hand-offs deleted, `git log`
is the archive (ф1а = `7ccca6e0`..`fcbcde3b`; its §4.23-H items 1·2·4·7·8 are dispositioned below).
Each Post-work seeds/repoints the next from the map. This file survives until the LAST phase's
Post-work.
**A fresh session continues via the CYCLE, not via this file:** open
`docs/development/handoff/conveyor-2-triage-buttons.md`, follow its `NEXT:` (per
`.claude/rules/process.md`). This design is the SPEC those phases read — not a to-do list;
nothing in §4.x is executed from here directly.
Pending owner from §4.17 research: the digest board idea + response-deadline forms (neither adopted nor
rejected).

| № | Item | Status |
|---|---|---|
| 1 | Auto-dispatch to the doctor on «собрано» + reject/donor branching + verdict lines on the manager card | ✅ §4.1 |
| 2 | Stuck at the doctor — no attention machinery; manager sees the counter and writes himself | ✅ §4.2 |
| 3 | Verdict model + plan-of-steps + card/list renders + ДИФ/Вылет gate matrix | ✅ §4.3 |
| 4 | 💬 badges with counts + the unread-items inbox under the sub-card ([Ответить]/[Прочитано]) | ✅ §4.9 |
| 5 | Manager writes to the doctor (✍️ → clean → confirm → topic delivery) | ✅ §4.17 A |
| 6 | Two-doctor interplay: flight rule, merged two-doctor plan hint, sub-cards, one-blue invariant | ✅ §4.4 |
| 7 | Doctor groups: TWO groups, composition, verdict rights (nurse/главврач), topics, guard | ✅ §4.5 |
| 8 | Doctor-side look: board card, 📂 lifecycle, topic content + delivery composition, lab-side УЗИ storage, panel fixes, 👑 icon | ✅ §4.6 |
| 9 | Verdict flow: kind buttons on the topic card, interrogation ladder, executability rule, pins + cleanup | ✅ §4.7 |
| 10 | Rounds: per-girl topic, primary/secondary cards, reply chain, pins, closing-🧪 rule | ✅ §4.8 |
| 11 | Manager question inside the doctor topic (named, reply-routed) | ✅ §4.17 D |
| 12 | ❓ Общие вопросы (girl-less) — storage, routing, read status; built once for doctor AND lab | ✅ §4.19 |
| 13 | Intent-router / owner UX input 2026-07-08 (quick look, 📥/💬 button, live reading steps) | ✅ §4.17 B/C/D |
| 14 | Tables: groups + people + DUTIES split, nurses, cases+events+snapshot, no-migration growth | ✅ §4.10 |
| 15 | Events: names+payloads, NO gate event (fold computes), legacy read-as-is (prod-verified), readers checklist | ✅ §4.11 |
| 16 | Rounds mechanics: computed round_no + plan-step linkage (brain passes step NUMBER, code resolves ids) | ✅ §4.12 |
| 17 | Girl-less message storage (outside `candidate_events`) | ✅ §4.19 |
| 18 | Doctor brain passport: 3 jobs, input blocks, tools incl. NEW `read_case_file`, file layout | ✅ §4.13 |
| 19 | Manager brain additions: removals, HISTORY/STATE lines, step marks, seatbelts, inbox, the responsibility map | ✅ §4.15 |
| 20 | Hard code layer: ДИФ+flight gates, verdict invariants, group whitelist, red-button toast texts | ✅ §4.16 |
| 21 | FINAL sweep of ALL brains (manager/lab/doctor + common rules): rewrite, improve, DEDUPE — the very last item | ✅ §4.22 (principles + ОЖИДАЕТСЯ) · §4.23 (decisions; the sweep = its OWN FIRST implementation phase) |
| 22 | Program-change questions — the CORE is SETTLED in §4.14; here remains: GIRL-LESS asks (the girl may not be in the pipeline — the manager asks generally, attaching PHOTOS of her data; the owner will ask partners to photograph) + JOINT answering (nurse / doctor / главврач — one, two, or all three) | ✅ §4.18 |
| 23 | Dialog-capture table: EVERY brain conversation (manager / lab / doctor; successful AND failed) stored in its own table, LINKED to `candidate_events` + the doctor/lab sides, plus metadata («почему был этот разговор») — full history reconstruction like from logs; the future basis for evaluating «поручить всё мозгу» | ✅ §4.20 |
| 24 | Old-group corpus labeling: `others/harvest/` — full-history download + labeling + «reality vs design» report; detailed execution plan for a fresh session | ✅ done 2026-07-11 — plan §4.21 · report `others/harvest/data/analysis/REPORT.md` · findings folded (owner-approved per item): анкета §4.6-5/7+§4.17-A5 · repeat-entry §4.18-C · voice §4.17-A10 · case_info §4.21-5 · №21 brief §4.22 |

## 4. Detail

### 4.1. Auto-dispatch to the doctor + reject/donor branching + verdict lines (agreed 2026-07-09)

**Fluorography is OUT of scope entirely** (owner 2026-07-09: «флюрографию убираем из списка пока
насовсем… забыли про флюру как будто и не было»). No external-document precondition exists; the
donor set ships straight from the lab like every other set.

**1. Trigger — a silent CODE trigger, no brain in the dispatch chain.** The moment
`ANALYSES_COLLECTED` lands in the girl's event history (the exact hook point is a Plan-stage
decision), a deterministic code path composes the FULL analyses set of the current cycle from
the lab side and dispatches it by program:
- `surrogate`, `surrogate_donor` → **doctor 1** (doctor 1 is always first);
- pure `donor` → **doctor 2**.
«Dispatch» physically = a card on the doctor board + her personal topic with all files (form —
§4.5/§4.6). The manager presses nothing; the brain asks the lab nothing; there is NO toast
and NO ping — nobody pressed anything, the card refreshes passively. *Supersedes archive §13.1
(owner 2026-06-24 had the manager-brain judge the send via a completeness-event MCP; owner
2026-07-09: «мозг ничего не спрашивает лабораторию, тихо код отправляет»).*

**2. Manager card at «собрано» — unchanged, plus a bold deviations header.** The analyses stage
closes green exactly as today (`track_b_analyses_line.py`): `🟢 🧪 10 июня` + expandable. The
ONLY change: a bold «Отклонения:» header above the deviation bullets:
```
🟢 🧪 10 июня
<expandable><b>Отклонения:</b>
• Гемоглобин: 180 г/л (норма ≤150) ↑
• ТТГ: 0.2 мкМЕ/мл (норма 0.4–4.0) ↓</expandable>
```
(clean panel: `✅ Отклонений не обнаружено — все показатели в норме` — unchanged, no header).

**3. The blue doctor line appears immediately** — same template family as the 🧪 line (date
formatting via `format_date_with_relative`, waiting counter like «ждём результат N дн.»); the
LIST shows it automatically (fold — §0):
```
🔵 🥼 сегодня ждём заключение
🔵 🥼 25 мая ждём заключение 2 дн.
🔵 🥼🥼 25 мая ждём заключение 2 дн.     ← doctor 2 (ActionIcon.DOCTOR_2ND = "🥼🥼")
```

**4. The manager cannot CLOSE the girl's current action while a verdict is pending.** «Close»
here = any manager attempt, via his ✍️ dialog, to cancel/close the girl's current cycle stage
(she disappeared, refuses, etc.) while she sits «у врача». The brain performs closes (it stamps
today's date — the day the manager reported), but a **CODE seatbelt in the close MCP tool**
refuses while a doctor verdict is pending — the brain also sees the pending verdict in HISTORY
and refuses conversationally. The seatbelt is designed REUSABLE for later stages (treatment,
analyses-other). A girl who disappeared still waits for the doctor's verdict — the manager
closes her only AFTER it lands (owner: «врач вынесет вердикт, и менеджер её закроет — всё
просто на этапе врача»).

**5. The dispatch must ALWAYS leave (owner 2026-07-09).** The code trigger retries on its own
until the dispatch lands. When it genuinely cannot (something is truly broken) → a notification
to the error topic; the owner fixes. The girl is never lost: «собрано» sits in the DB, and after
the fix the dispatch completes.

**6. Surrogate+donor chain and the doctor-1 reject branch.**
- ANY non-reject verdict from doctor 1 («подходит» / «подходит + …» / «лечение» cure-first) →
  code auto-forwards the **DONOR SLICE** of the set (§4.5 item 4) to **doctor 2** for the donor
  verdict, with a supplement: **doctor-1's name + his prescriptions VERBATIM** — treatment-STATUS
  words are forbidden (§4.6 item 9: no «уже лечится»). The two verdicts may run with treatment
  in parallel.
- **Doctor-1 REJECT on surrogacy is NO LONGER an automatic global stop** (*supersedes archive
  §13.8 trigger*): the doctor brain immediately asks doctor 1 in the same topic — «есть смысл
  отправить её на донора, или второй врач тоже откажет?»
  - **Donor age gate first:** when the code age gate (`DONOR_AGE_MAX`) closes donor, the
    question is NOT asked — the brain knows the gate and answers itself («на донора не подходит
    по возрасту»); the card goes straight to the full stop below.
  - **«Да» (donor try)** → the set goes to doctor 2 with doctor-1's EXACT rejection reason /
    prescribed treatment appended at the bottom; **her program switches to `donor`** (the
    existing `set_switch_program` tool, `decided_by="doctor"` — already supported in code).
    The card is NOT globally stopped while the donor path runs; ДИФ is red (donor program
    block). Intermediate render:
    ```
    🔴 🥼 28 мая
    <expandable>🔴 По суррогатному не подходит: два кесарева за последний год.</expandable>
    🔵 🥼🥼 28 мая ждём заключение
    ```
  - **«Нет»** → full stop styled exactly like the 40+ age-stop render (all action buttons red,
    only 🗑 В архив as the exit).
- The full stop also fires when the donor try FAILS later (doctor-2 reject on this branch).

**7. Pure donor rejected by doctor 2 → donor closes; the MANAGER decides about surrogacy** (the
girl may not want it — that is why it is not automatic). He asks via ✍️ («а этой девушке можно
в программу суррогатного материнства?») → the manager brain triggers an MCP that sends doctor 1
the full analyses set + everything known from doctor 2's decision (why not suitable). The
doctor-side look of that delivery — §4.6 (delivery composition) + §4.17 (messaging).

**8. Doctor-2 outcome space:** «подходит» / «подходит + лечение» / «лечение» (cure-first) /
«отказ». A doctor-2 reject closes ONLY the donor option — a girl whose surrogacy doctor-1
already approved stays an approved surrogate.

**9. Treatment records — data laid now, execution is Конвейер-3.** Doctor 1 and doctor 2 may
EACH prescribe: **two separate records, each attributed to its doctor**. Treatment execution
always runs through **doctor 1**; after recovery there is **NO return to doctor 2** — his
«лечение» verdict is a conditional approval («подходит после лечения»); doctor 1 confirms
recovery and the donor program proceeds. The future treatment brain reads BOTH prescriptions
from HISTORY and knows whose is whose.

**10. Verdict lines on the manager card** — each doctor is his OWN line (order = card
chronology, unchanged), closing green with the LIVE plan in ONE expandable under it (format —
§4.3 C/D):
```
🟢 🥼 25 мая
<expandable>Подходит.
🤒 Препараты железа, курс 1 месяц.</expandable>
🟢 🥼🥼 28 мая
<expandable>🤒 Антибиотик 10 дней.
🧪 Пересдать мазок после лечения.</expandable>
```

### 4.2. Stuck at the doctor — NO attention machinery (agreed 2026-07-09)

Nothing new is built for stuck girls. NO ⚠️ markers, NO extra filters, NO tab badges, NO
«требует внимания» pull list — the foundation §12 attention-list intent is consciously NOT
implemented in this phase.

- **The manager's signal = the day counter on the blue line** (`🔵 🥼 25 мая ждём заключение
  8 дн.`), visible on the card AND in the list (§4.1 item 3).
- Doctor girls already float near the top of the list via the existing `PriorityGroup` ladder
  (`DOCTOR_2ND` = 3, `DOCTOR_1ST` = 4 of 10) — works automatically once the blue line exists,
  zero new code.
- Stuck → **the manager sees it and writes to the doctor himself** via ✍️ (the messaging block
  — §4.17). No automated reminders in either direction.

### 4.3. Verdict model, the doctor's plan-of-steps, card/list renders, ДИФ/Вылет gates (agreed 2026-07-09)

**A. Verdict colours — exactly TWO.** Green = any positive close, red = reject. The archive
§13.8a third glyph (a 🤒 line state) and the fourth outcome «ждём ещё» are **CANCELLED**: they
do not exist. A doctor who wants more done expresses it as the PLAN inside his green verdict;
the follow-ups run through the existing потенциальные flows (лечение · «другое»/re-take inside
analyses).

**B. Verdict kinds and what they do to the buttons.** Two GREEN kinds + reject; the kind is a
STRUCTURED field the doctor brain records with the verdict (persisted in the `doctor_verdict`
payload — §4.11), so the gate reads it deterministically, never by re-parsing text:
- **«Подходит»** — incl. «подходит + лечение» and «подходит + анализы» (rare but supported):
  ДИФ/Вылет NOT red; the girl proceeds while finishing the light prescription.
- **«Лечение» (cure-first)** — green too (NOT a reject: «чтобы попасть в программу —
  вылечись»); ДИФ + Вылет stay red until the plan is done and the doctor says «подходит».
- **«Не подходит»** — red; §4.1 item 6 branching (donor try via doctor-1's go, or full stop).

**C. The plan-of-steps (brain normalization contract).** The doctor's free-text verdict is
normalized by the doctor brain into an ORDERED sequence of steps, stored as structured lines in
the `doctor_verdict` payload (§4.11) and rendered everywhere from that one source. Each line
is prefixed by its EXECUTION icon — the icon says WHICH manager flow will execute the step:
- **🧪 = everything «go and bring a result»** — re-take, external doctor visit / consultation,
  ЭКГ, certificate — all executed via the ANALYSES flow («другое»/re-take), the external doctor
  is written into it as text;
- **🤒 = the concrete treatment** — drugs / doses / course — executed via the ЛЕЧЕНИЕ flow
  (Конвейер-3).
Line order = the doctor's intended order; CONSECUTIVE same-type steps merge under one icon:
```
<expandable>🧪 Печёночные пробы, затем консультация гастроэнтеролога.
🤒 Лечение по назначению гастроэнтеролога.
🧪 Пересдать печёночные после лечения.</expandable>
```

**D. Card render — the plan is LIVE.** Card line order is UNCHANGED (chronological as today).
Each doctor is his own line; a green close carries ONE expandable = the REMAINING plan (all
lines inside one `<blockquote expandable>`). Live rules: a step the manager STARTED leaves the
plan hint — it is now represented by its own live track line (🤒 treatment line / 🧪 analyses
line); a DONE step just disappears; a CHANGED treatment updates its line. (How a started flow is
matched to its plan step — §4.12.)
```
🟢 🥼 28 мая
<expandable>🧪 Пересдать мазок после лечения.</expandable>   ← 🤒 gone — treatment was started
🟡 🤒 1 июля через 34 дн.
<expandable>Антибиотик 10 дней. Начнёт 1 июня, ждём пока купит препараты.</expandable>
```

**E. List render — the live plan hint under ANY main line.** The main `↳` line is picked by the
EXISTING ladder (unchanged), incl. the existing rule «treatment yields the main line to every
other active stage» (lives in `formatting.py`). NEW: under the main line rides ONE
expandable = the main line's own detail text first (no icon), then the not-yet-done plan steps
with icons. Today only demoted treatment shows there; it becomes **treatment AND analyses,
always, live** (same source as D — the remaining plan):
```
5. Каримова Камила 🤰
   ↳ 🟡 🤒 1 июля через 30 дн.
   <expandable>Антибиотик 10 дней. Начнёт 1 июня, ждём пока купит препараты.
   🧪 Пересдать мазок после лечения.</expandable>
```
- Partial re-take → **bold what she is submitting now** (formatting dictionary: bold = the key
  thing), the untouched remainder stays plain with icons:
```
   ↳ 🟡 🧪 5 июня через 3 дн.
   <expandable><b>Сдаёт: печёночные пробы.</b>
   🧪 Мазок — ещё не сдавала.
   🤒 Антибиотик 10 дней (идёт).</expandable>
```
- The hint follows the girl through EVERY main-line state — 💤 idle, 🤒, 🧪, 💊/🌙 (re-started
  КОК/period takes the main line over treatment — existing yield rule, no rank change), 🥼🥼,
  💉, ✈️.

**F. Lifecycle walkthrough (agreed picture).** Verdict «сначала вылечись» (plan: 🤒 antibiotic
+ 🧪 re-take мазок): (0) nothing started → the girl idles (existing 💤 rules, untouched):
`💤 🥼 28 мая` + full plan hint; (1) the manager himself opens 🤒 Лечение (prescription
PRE-FILLED, he only adds timing — Конвейер-3 flow) → main `🟡 🤒 …`, hint holds only 🧪; (2)
treatment done, re-take started → main `🟡 🧪 …`, hints empty, card shows `🟢 🥼` + `🟢 🤒` +
`🟡 🧪`; (3) «собрано» → §4.1 code trigger re-dispatches to the doctor → `🔵 🥼 15 июля ждём
заключение` (a new round — §4.12); (4) «подходит» → ДИФ/Вылет open.

**G. ДИФ/Вылет gate matrix (code, deterministic; armed from the recorded verdict kind — B):**

| Program | ДИФ | Вылет |
|---|---|---|
| pure donor | red ALWAYS (ДИФ is surrogate-path-only — donor never gets it) | red until doctor-2 says «подходит» |
| surrogate+donor | red ALWAYS (donor in the program) | red until BOTH doctors resolve positively — §4.4 item 1 |
| pure surrogate | red until doctor-1 says «подходит»; «лечение» (cure-first) keeps it red; reject → stop | same |

Tap on a red button → disappearing toast with the matching reason (toast texts — §4.16 D).

**H. Rejects — red circle everywhere.** Card: `🔴 🥼 28 мая` / `🔴 🥼🥼 28 мая` with the reason
in the expandable, red circle inside:
```
<expandable>🔴 На донора не подходит: низкий АМГ.</expandable>
```
Idle list line: `💤 🔴 🥼 28 мая` + the same expandable — EXISTING code, zero new work
(`idle_line.py`: a negative close whose icon is 🥼/🥼🥼 already forces the 🔴 status icon;
positive closes render ✅). Doctor-2 reject closes ONLY donor — the girl lives on as an approved surrogate
(doctor-1's green line sits above by date). Full stop = the 40+ age-stop render, `🔄 Передать`
red, exit 🗑 В архив.

**I. Reused UNCHANGED:** the list priority ladder; the treatment-yields rule; card line order;
idle/💤 mechanics; date/circle template families; 🌙/💊/🔖 tracks.

**Former open point of §4.3 — SETTLED in §4.12:** plan-step ↔ launched-flow linking (step
«started»/«done» mechanics).

### 4.4. Two-doctor interplay on one card (agreed 2026-07-09)

**1. Flight rule for `surrogate_donor` — the flight waits for BOTH doctors.** Donor and
surrogacy are medically linked (the donor check only adds the follicle assessment), so:
- doctor-1 «подходит» + doctor-2 «подходит» / «подходит + лечение» → ✈️ Вылет opens;
- doctor-2 «лечение» (cure-first) → ✈️ stays red; after the treatment the re-check goes to
  **doctor 1** (§4.1 item 9 — no return to doctor 2), and HIS post-treatment «добро» opens the
  flight. Owner: extremely rare case, but recorded.

**2. Two doctors' plans in ONE hint — merged under one icon, attributed by bold labels.** When
both doctors left plan steps, same-type steps share one icon line-group; each doctor's part
starts with his bold label on a new line:
```
7. Каримова Камила 👑
   💤 ✅ 🥼🥼 28 мая                        ← existing idle format: 💤 {✅/❌/🔴} {icon} {date}
   <expandable>🤒 <b>1-й врач:</b> препараты железа, курс 1 месяц.
   <b>2-й врач:</b> антибиотик 10 дней.
   🧪 <b>2-й врач:</b> пересдать мазок после лечения.</expandable>
```
Same live rules as §4.3 D/E (started → leaves the hint; done → disappears).

**3. Doctor sub-cards = the analyses sub-card 1:1.** Tapping 🥼 / 🥼🥼 in the card submenu
opens the stage view with `[◀ Назад]` only — NO «Написать» button anywhere (verified in
Конвейер-1 code: the manager just types, the text enters the brain dialog). The treatment
(🤒) sub-card follows the same 1:1 pattern.

**4. Invariant — never two blue DISPATCH lines.** Routing is strictly sequential (doctor 1 →
then doctor 2; the donor try — only after doctor-1's answer), so a card can NEVER show two
🔵 «ждём заключение» lines at once. Code may rely on this. Scope: dispatch lines only — the
§4.14-13 blue QUESTION line («вопрос о программе») is a separate family and MAY coexist with
one dispatch line (§4.14-10).

### 4.5. Doctor groups — two groups, composition, rights, topics (agreed 2026-07-10)

**1. TWO Telegram forum groups, one per doctor** — each an exact machinery copy of the
Конвейер-1 lab group (bot is admin; the board topic IS the renamed General — the lab already
works this way: `board_topic_id == 1`, messages arrive with `message_thread_id=None`, see the
F-2A-1 handling in `TopicGroupGuard`):
- **Group of doctor 1** (surrogacy verdicts): doctor 1 + his nurse + **главврач**.
- **Group of doctor 2** (donor verdicts): doctor 2 + his nurse.

**2. Topics — only TWO kinds per group.** The board **«Заключения»** (renamed General; girls'
cards land here, and girl-less general questions are ALSO asked here — a separate «❓ Общие
вопросы» topic is NOT created, *supersedes archive §13.3 three-topic mirror*) + per-girl
personal topics exactly like the lab's. Everything is reused 100% — only topic names change.

**3. Language — Russian everywhere** (the lab group is Uzbek; the doctor groups are the
opposite direction). Uzbek documents are delivered with Russian translation; the exact
translation render standard — §4.17 A9 (full translation under the named message).

**4. What doctor 2 receives (surrogate+donor girl):** NOT the full history — only the **donor
slice of the collected set** + **doctor-1's conclusion** (подходит / подходит+лечение /
лечение / не подходит, with his reasons). The donor slice is code-determined by the existing
donor panel — `apps/lab/features/board/panels.py::_DONOR`, **after the §4.6 item 7 cleanup =
10 analysis slots + the «Анкета» slot (§4.6-7, harvest №24)**: AMH · УЗИ малого таза +
антральные фолликулы · ОАК · группа крови+резус · ВИЧ · гепатит B · гепатит C · сифилис ·
мазки на инфекции · УЗИ молочных желёз · анкета-страницы. (Fluorography is REMOVED from the
panels entirely — §4.6 item 7.) The анкета pack rides with doctor-2's delivery exactly as
with doctor-1's (§4.6-5) — the real doctor cross-checks age/anamnesis against it.

**5. Membership + rights (per group):**
- **Writers** (doctor(s), nurse, главврач in group 1) — the whitelist is DERIVED, never stored
  (§4.10): people with an active `doctor_duties` row in this group + their nurses via
  `doctor_nurse`.
- **Read-only**: **ALL managers** are added to BOTH groups as readers (they watch, never
  write). This is a deliberate difference from the lab group (no managers there).
  **AMENDED (owner 2026-07-14, ф4 Design):** the OWNER is a WRITER in both doctor groups —
  the lab guard's active-OWNER bypass parity («в лаборатории и в группе врача владелец
  может писать»), and his messages are stored with full attribution (id · when · context)
  by the same machinery as everyone's: ф5's §4.18-A1 ROLE must resolve the owner as a
  named speaker (from `managers`, not `doctor_partners`); ф7's `doctor_message` + the ф2
  capture store his messages like a doctor's. Details: ф4 design §4.8.
- Group/topic creation, adding people by telegram id, and assigning these rights are done by
  the **lab-access-mcp** tool — that design (`2026-07-06-conveyor-1-fix-design.md` §4.14,
  backlog row «lab-access-mcp») is EXTENDED with doctor groups; Конвейер-2 does not wait for
  it (LAB acceptance bootstraps groups by hand/script).

**6. Who may pronounce a VERDICT:**
- **Doctor 1 — 99% of cases** (his group, surrogacy).
- **His nurse — ONLY for repeat girls** (девушка повторно идёт в программу — she has the
  previous program's data). Usually as an answer to a manager's question in «Заключения» or in
  the girl's topic. The code/brain precondition: the manager brain in потенциальных marks the
  girl «повторно в программу» when the manager asks about a repeat girl — the nurse's verdict
  right exists only on that flag; otherwise the brain politely asks for the doctor. Verdict
  attribution = the nurse's own id.
- **Главврач — the last word (rarely used):** he can override doctor-1's verdict — e.g. pass a
  girl doctor 1 did not pass (after the manager brings extra evidence, or doctor 1 himself asks
  him «пропускать?»). His override affects ONLY the verdict/gate; **treatment prescriptions
  are doctor-1's alone** — главврач never touches them, and his «пропустить» does NOT cancel
  prescribed treatment. Attribution = главврач's id.
- **Group 2: only doctor 2 decides.** His nurse writes messages but has NO verdict rights for
  now.
- Главврач ↔ doctor 1 ↔ nurse ↔ manager all talk THROUGH the brain; everything stays in the
  topic as recorded history and is fully captured.

**7. Strangers — `TopicGroupGuard` copied 1:1** (verified in code): a non-whitelisted message
is deleted + a self-deleting «нет доступа» hint (3 s); a button tap → a disappearing toast;
other bots' + service messages are silently ignored; everything logged. No kick.

### 4.6. Doctor-side look: board card, topic, delivery composition + lab-side УЗИ data (agreed 2026-07-10)

**Ground truth for Execute/acceptance:** `others/acceptance/anylysis/` — 16 REAL files of one
girl (5 УЗИ заключения: матка/щитовитка/малочка/бр полости/почка · 9 lab PDFs: оак/оам/
биохимя/гормон/вич/пцр/торч/сахар/группа · a 171 MB УЗИ video · a summary Order_results PDF).
The executing session MUST open these and cross-check every render below against them. Real
УЗИ бланк anatomy (verified by reading all five): ONE file = detailed protocol (organ
measurements; эндометрий М-эхо, антральные фолликулы PER OVARY as ranges «8–10 / 7–9», cycle
day, volumes with printed norms) + a short «Заключение:» diagnosis section + usually
«Рекомендовано:». Findings are COMMON (3 of 5 here: аденомиоз матки · диффузное изменение ЩЖ ·
фиброзная мастопатия); «clean» = «эхопатология не выявлена / без эхопатологии».

**1. Board «Заключения» card** (photo + caption + buttons; the pinned topic card carries the
SAME caption, synced — lab `post_card_photo` board/topic mechanism; KEYBOARDS differ by place:
the board card has `📂/📋`, the topic card has `📋` + the §4.7 verdict-kind buttons):
```
[фото паспорта]
🤰 Каримова Камила · 28 мая
[📂 Топик] [📋 Список]
```
- No arrival buttons (documents travel, not the girl). `📋 Список` STAYS — the collected
  checklist with all-✅ marks (lab renderer, «loaded» state) so the doctor sees the set is
  complete.
- Caption verdict tail (board + topic, synced), bare before the verdict:
  `· 🟢 Подходит` / `· 🟢🤒 Подходит, лечение` / `· 🤒🧪 Лечение и анализы` / `· 🔴 Не подходит`.

**2. `📂 Топик` button lifecycle — lab copy (verified in `board_service.py`):** topic created
EAGERLY at dispatch → button GREEN (direct jump url). Sweep deleted it → button repainted BLUE
(callback) BEFORE the thread is nulled → press: instant 1:1 rebuild from the DB (pinned
passport card + full history re-posted by file_id), link inserted, toast, button green again.
A delivery into a dead thread self-heals (mark swept → forget → rebuild → deliver once — the
existing F-Z4a fix). **Doctor TTL:** same 12 h idle sweep as the lab; an UNANSWERED message
(the doctor's or the manager's) keeps the topic alive; after the answer — 12 h, then delete.

**3. Topic title — verdict glyphs IN FRONT, code-composed:** `{glyphs} Фамилия И.О. (Manager)`
(lab format). Glyph rule: `🔵` waiting → then `🟢` if подходит / `🔴` if отказ / no circle for
cure-first; `+🤒` when the verdict has a treatment component; `+🧪` when it has an analyses
component. Full set: 🔵 · 🟢 · 🟢🤒 · 🟢🧪 · 🟢🤒🧪 · 🤒 · 🤒🧪 · 🧪 · 🔴.

**4. Program icon — 👑 for сурмама+донор (owner 2026-07-10).** Topic icon id
`5357107601584693888` (from the fixed `getForumTopicIconStickers` set — fetched live, bots may
use ONLY that set; current: 🤰 `5386609083400856174`, 👶 `5377675010259297233`). The 🤰👶
combined-program emoji is replaced by **👑 EVERYWHERE in code** (list rows `_PROGRAM_ICONS`,
program-choice buttons, the 🎯 card line, lab + doctor topic icons). Group avatar — like the
lab's. Board header text — written in the lab-access-mcp design, not here.

**5. Delivery composition — ONE rule for everything:** *clean files ride in packs; EVERY file
with a finding goes as its OWN message with its ⚠️ text below it; the VIDEO always stays in
the main УЗИ pack (it never travels with a problem file). The doctor sees every deviation
without opening a single file.* Pack = album ≤10 (Bot API limit); «как файлы» mode — all items
sent as documents. **Live probe 2026-07-10** (dev bot, cleaned up): PDF+mp4 both as
`type=document` in one `sendMediaGroup` + caption → OK; a video `file_id` inside a documents
album → `400 MEDIA_INVALID` (file_id type is fixed) → the video is RE-UPLOADED from captured
bytes (GCS / local Bot API disk) — Plan detail. Section headers in captions are BOLD.

Renders (real filenames; «УЗИ:»/«Кровь:»/organ titles bold):
```
── main УЗИ pack: video + CLEAN заключения ──────────────
🎬 video_2026-06-15_14-53-28.mp4
📄 Рахмонова Озода бр полости.pdf
📄 Рахмонова Озода почка.pdf

<b>УЗИ:</b> брюшная полость, почки — без отклонений.

── each finding-бланк SEPARATELY (video stays above) ────
📄 Рахмонова Озода матка.pdf

<b>УЗИ малого таза:</b>
⚠️ Аденомиоз матки.
Эндометрий 11 мм. Фолликулы: 8–10 / 7–9.
Рекомендовано: УЗИ в динамике, консультация гинеколога.

── all-clean case: ONE pack, video + ALL заключения ─────
🎬 video…mp4  📄 матка  📄 щитовитка  📄 малочка  📄 бр полости  📄 почка

<b>УЗИ:</b> малый таз, щитовидка, молочные железы, брюшная полость,
почки — по заключениям без отклонений.
Эндометрий 11 мм. Фолликулы: 8–10 / 7–9.

── lab analyses, clean → packs ≤10 ──────────────────────
📄 оак.pdf  📄 биохимя.pdf  📄 сахар.pdf  📄 группа.pdf

<b>Кровь:</b> общий анализ, биохимия, глюкоза/HbA1c, группа крови +
резус (II положительная) — всё в норме.

── lab analysis with deviations → separately ────────────
📄 Рахмонова Озода пцр.pdf

<b>ПЦР:</b>
⚠️ Трихомониаз: положительно.
⚠️ Уреаплазма: положительно.
Гонококк, микоплазма, хламидия — отрицательно.
```
- **Анкета pack (harvest №24, owner 2026-07-11):** after the УЗИ pack and analyses packs,
  every PRIMARY-round delivery (§4.8-2) carries the анкета pages as their own pack with the
  bold caption `<b>Анкета</b>` — the real doctor judges BY the анкета (age/scar/births
  cross-checks: 756476, 699321, 758639; voice 745109) and today's §4.6 delivery would have
  silently dropped that instrument. A SECONDARY round does NOT re-send it (per §4.8-2 it
  carries only the re-taken items; the анкета already sits above in the topic).
- Video without a заключение-бланк → ⚠️ `Заключение узиста не приложено`.
- Program key numbers (эндометрий, АФК) are ALWAYS visible — in the матка message when it is
  separate, else in the main pack caption. Missing endometrium (rare) → accepted, bold
  ⚠️ `Эндометрий в заключении не указан`.
- Caption text is CODE-composed from stored slot data (below) — nothing is invented; the words
  are the sonographer's/form's verbatim.

**6. Lab-side УЗИ storage — additive `Slot` fields** (filled at reading/slotting time,
Конвейер-1 intake code touched in this phase; old snapshots parse via defaults):
- `conclusion` — the «Заключение:» text verbatim (optional — a bare video has none);
- `recommendation` — the «Рекомендовано:» text when present;
- `has_finding` — the reader's judgment «names a pathology vs не выявлено», recorded once;
  every render decision (pack vs separate message) is then deterministic on it;
- key numbers from the protocol body go into the EXISTING `parameters` (эндометрий; АФК
  справа/слева; день цикла; тиреоидный объём with its printed norm — so numeric УЗИ values
  join the deviation machinery).
**Manager card:** УЗИ findings (`has_finding`) join the existing ⚠️ deviations block —
`⚠️ УЗИ малого таза: аденомиоз матки` (today only numeric deviations show there).

**7. Panel fixes (lab side, this phase):**
- **Fluorography slot REMOVED entirely** from `_DONOR` and `_SURROGATE_DONOR`
  (`apps/lab/features/board/panels.py`) — cleanup, compat with existing snapshots at Plan.
- **«Анкета» slot ADDED to ALL program panels** (harvest №24, owner 2026-07-11): the paper
  анкета is filled by hand at the lab's регистратура (corpus: 721674, 758719) — the lab
  photographs ALL its pages into the girl's topic; the slot closes on captured pages
  (multi-page: several photos = one slot). No vision reading of анкета fields in this phase —
  pages travel as images. Corpus ground truth: ALL 31 vision-read анкета pages carry defects
  (unfilled fields, hand corrections, contradictions — `others/harvest/data/analysis/
  anketa_catalog.md`), so the анкета must reach the doctor AS IS, not as a retyped summary.
  Mid-collection compat (girls already collecting on deploy day) — Plan stage, same treatment
  as the fluorography removal above.
- **`_SURROGATE_DONOR` УЗИ малого таза → the AFC variant** («+ подсчёт антральных
  фолликулов», like `_DONOR.us_pelvis_afc`) — the doctor's words: for donor assessment the
  pelvic УЗИ must count antral follicles, not only endometrium.
- **Donor-program seatbelt:** a pelvic УЗИ бланк WITHOUT the follicle count → the slot does
  NOT close, per-file reply asks the lab «попросите узиста дописать подсчёт антральных
  фолликулов» — «собрано» cannot fire without it (caught at the lab while the girl is near).

**8. Blood-group hook (new):** when the «группа крови + резус» analysis is read with a
confident value → CODE updates the girl's card `blood_type` (shown in the 🏥 header). A
girl's stated blood group is replaced by the lab-verified one.

**9. Doctor-2 topic:** same rules, files = the donor slice (`_DONOR` per §4.5-4, анкета pack included) +
after the files one message: `<b>🥼 Заключение 1-го врача (Иванов):</b> …` — his verdict +
prescriptions VERBATIM; treatment-STATUS words are FORBIDDEN (no «уже лечится» — treatment may
be merely potential). On the donor-try branch the message carries his exact surrogacy-rejection
reason instead.

**10. Scope:** PRIMARY round only («первичный анализ» — name it so in code). Secondary /
additional analyses arriving later (reply-threading, duplicate cards) are specified TOGETHER
with the analyses re-take flow, not here.

### 4.7. Verdict flow in the topic (agreed 2026-07-10)

**1. Verdict-KIND buttons on the pinned card — in the girl's TOPIC only** (the board card keeps
its `📂/📋`). Four labeled buttons (labels stay until doctors are fluent — emoji-only or no
buttons later, flow unchanged) + `📋 Список` on top; the two подходит buttons are GREEN
(coloured-button helper):
```
Состояние 1 — исходное (вердикта нет):
📌 [фото паспорта] · 🤰 Каримова Камила · 28 мая
   [📋 Список]
   [🟢 Подходит]  [🟢🤒 Подходит, лечение]
   [🤒 Лечение]   [🔴 Не подходит]

Состояние 2 — тап по типу → подтверждение тапа; ТЕКСТ карточки не меняется;
кнопка «Да» НАЗЫВАЕТ выбранный тип (владелец 2026-07-10 — против слепого тапа):
   [📋 Список]
   [✅ Да, не подходит]  [◀ Нет]     ← или «Да, лечение» / «Да, подходит» /
                                       «Да, подходит + лечение»; «Нет» возвращает четыре кнопки

Состояние 3 — «Да» → выбор записан, мозг ведёт допрос в топике:
   [📋 Список]

Состояние 4 — вердикт подтверждён (✅ в диалоге) → карточка сразу перерисована:
📌 … · 🤰 Каримова Камила · 28 мая · 🔴 Не подходит
   [📋 Список]                ← кнопки типов не возвращаются
```
The card TEXT never changes between states — only keyboards. **Button taps are subject to the
§4.5 item 6 verdict rights** (a tap IS pronouncing a verdict): the code checks the tapper's id —
a nurse on a non-repeat girl / anyone outside the whitelist gets the refusal toast, the keyboard
stays. **The tap is a DB hook:** the
chosen kind is persisted (per-topic dialog state) and rides into the brain's STATE block — the
brain KNOWS the kind and never guesses it; the kind later deterministically arms
`set_program_gate`. **Free text without a button still works** (fallback): the brain parses,
and ONLY when the kind is ambiguous asks «она уже сейчас подходит, или сначала вылечиться?».
**Doctor 2 — identical buttons and flow** (his domain is donor eligibility).

**2. Gate consequence (confirms §4.3 G):** kind «подходит» / «подходит + лечение» → gate NOT
armed (opens/clears); «лечение» (cure-first) → ДИФ+Вылет stay red; «отказ» → §4.1 item 6
branching. Deterministic code on the recorded kind — never the brain.

**3. Interrogation ladder — three depths** (no question when the doctor's own text already
carries the answer):
- **«Подходит»** — light, ONE ❓: «На чём основано решение — пара слов? Может, что-то и
  смутило, но некритично?» One sentence suffices.
- **Prescription** — clinical rationale (why THESE drugs / what is treated) + the
  EXECUTABILITY drill (below).
- **«Не подходит»** — deepest: an irreversible decision needs the doctor's professional,
  near-scientific reason (which findings close the program and why).

**4. Executability rule (owner 2026-07-10).** Every plan step must be EXECUTABLE by a manager
with zero medical knowledge. Exactly three allowed step forms:
1. **concrete treatment** — drug + dose + duration;
2. **named investigation** — a specific analysis / ЭКГ / МРТ / anything — but NAMED;
3. **external doctor WITH the goal** — which doctor and what he must do («вылечить X» or
   «назначить лечение X»).
A step not fitting any form is NOT recorded — the brain asks for the missing concreteness
ONLY («❓ Чем поднимать — какой препарат, доза, срок?»). **The brain NEVER invents options the
doctor did not say** (offering «пусть решит терапевт» when no external doctor was mentioned is
a defect); the external-doctor form appears only when the doctor himself names it. One
GENERALIZED example of this drill goes into the doctor brain:
```
Врач:  пусть пропьёт что-нибудь для щитовидки, потом покажете
Бот:   ❓ Что именно пропить — препарат, доза, срок?
Врач:  пусть эндокринолог подберёт                ← врач САМ назвал внешнего
План:  🧪 Консультация эндокринолога — назначить лечение щитовидной железы.
```
*Closes a real hole found in the manager-side brain (`7-treatment.md` takes prescriptions
VERBATIM with no specificity check — «поднять гемоглобин» would have passed to a manager who
cannot execute it). The drill at the doctor SOURCE guarantees the manager side receives only
executable plans.*

**5. Evidence files — the DOCTOR designates, the brain points.** The brain proposes the basis
by POINTING at concrete files/deviations («Основание — ПЦР от 29 июня, трихомониаз и
уреаплазма положительные?»); the doctor confirms or corrects; the doctor-confirmed set is
recorded. CODE invariant in `record_response` (foundation §9А): no verdict event without
non-empty motivation AND evidence file ids.

**6. Reject continuation:** right after the reject ✅ the brain ITSELF asks doctor 1 the donor
question (no manager in the loop; the donor age gate first — blocked age → the brain answers
itself «на донора не подходит по возрасту») — full branching in §4.1 item 6.

**7. The §13.6 prompt «Назначить что-то дополнительно?» is REMOVED from the VERDICT flow** —
the doctor writes prescriptions in his own words; the plan normalization handles them. (The
§4.14-6 program-question stub keeps its own «❓ Назначите что-то дополнительно к списку?» —
a different flow, deliberate: there the досдача list is code-known and the doctor may extend
it.)

**8. Pins — TWO:** first the passport card (as everywhere), second the FINAL normalized
verdict message (the treatment plan or the reject) — pinned when the verdict commits.

**9. Draft cleanup:** after ✅ the whole interrogation exchange (brain questions, doctor
answers, the confirm screen) is DELETED — the topic keeps ONE normalized verdict message
(same draft-cleanup discipline as the message composer).

**10. Manager side — nothing new and NO ping:** the verdict shows passively through the §4.3
statuses (🟢/🔴 line + plan expandable on card and list, ДИФ/Вылет buttons).

**Example dialog (kind button + drill), end to end:**
```
Врач жмёт [🤒 Лечение] → [✅ Да, лечение]
Бот:   Что назначаете? (препарат, доза, срок)
Врач:  феррум лек 1 таб 2 раза в день месяц, потом оак повторно
Бот:   Вердикт: сначала лечение.
       Основание: ОАК от 8 июня — гемоглобин 90 г/л, анемия.   ← мозг указал на отклонение
       План:
       🤒 Феррум Лек 1 таб × 2 р/день, 1 месяц.
       🧪 ОАК повторно после курса.
       [✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]
✅ →  тост · карточка+название топика перерисованы (🤒🧪) · план закреплён вторым пином ·
      черновики удалены · событие записано · гейт остался закрытым
```

### 4.8. Rounds — the girl's topic over time (agreed 2026-07-10)

**1. One topic per girl PER DOCTOR GROUP; every round lands in it.** A `surrogate_donor` girl
has TWO topics — one in doctor-1's group, one in doctor-2's group; each follows these rules
independently. The cure-first loop (§4.3 F) makes round 2+ part of THIS phase: plan done →
re-take «собрано» → the §4.1 code trigger dispatches to the doctor again. All of a girl's
rounds live in her ONE topic of that group, chronologically (old above, new below).

**2. Two round kinds — the code knows which from the send content, never guesses:**
- **PRIMARY** — the full program panel (the first submission, or a full re-submission after the
  set expired, e.g. she vanished for two months and everything went stale). Clean flow from
  scratch: the new card is BARE — `🤰 Каримова Камила · 20 сентября`, `📋 Список` = the full
  panel, no trace of old verdicts.
- **SECONDARY** — a re-take / additional items per the doctor's plan. The new card carries the
  **imprint of the previous verdict** so the doctor instantly sees the context:
```
[фото паспорта]                              ← реплаем на предыдущую карточку
🤰 Каримова Камила · 15 июля · 🤒🧪 Лечение   ← хвост ПРОШЛОГО вердикта
[📋 Список]                                   ← список = ТОЛЬКО пересданное /
[🟢 Подходит]  [🟢🤒 Подходит, лечение]          заключения внешнего врача
[🤒 Лечение]   [🔴 Не подходит]               ← кнопки типов возвращаются (§4.7 state 1)
```
The card holds ONLY the list; the actual files + translations arrive as separate topic
messages per the §4.6 delivery rules. Round 3+ — same two kinds, any sequence.

**3. Card reply chain.** Every new round card (topic AND board) is sent as a REPLY to the
previous round's card. Verified in the docs: the Bot API has NO age limit on replies — a
year-old target works; `allow_sending_without_reply=true` is the belt (a deleted target →
the card still sends, just without the reply arrow). Topic cards die with the 12 h sweep —
the rebuild re-posts them with NEW ids, which are STORED (the doctor-side work table keeps
per-round card message ids), and the chain replies to the re-posted instance. Board
(«Заключения» = General) cards are never swept — that chain lives for years untouched.

**4. Pins — every milestone, forever.** Pinned in the girl's topic: every round card · every
final verdict/decision message · every question card (§4.14) · every question-cancel reason
message. Old pins are NEVER removed (a forum group is a supergroup — pins are unlimited; the
pin bar cycles). The TOP pin is always the newest milestone: open a huge topic, tap the pin
bar — you jump straight to the current point of her history. The board has NO pins — it is the
reply CHAIN (item 3). Pin pointers live in the case snapshot (`pinned_message_ids`, §4.10);
a rebuild re-pins everything.

**5. External doctor conclusions → OUR doctor 1 approves.** Whatever an external doctor
concludes or prescribes, the approval always comes from OUR doctor 1 — even when it was
doctor 2 who sent her to the external doctor.

**6. The closing-🧪 rule (verified on the harvest corpus, 43 real doctor treatment messages).**
A cure-first «лечение» verdict MUST end with a closing 🧪 step — a NAMED re-take or an external
doctor's clearance; without one the brain asks: «Что подтвердит выздоровление — пересдача
чего?». Physically necessary: the §4.1 trigger re-dispatches her on that re-take's «собрано» —
no closing step, no way back to the doctor. «Подходит + лечение» is exempt (corpus:
«Рахмонова Озода. Подходит. Только дайте ей препарат железа — пусть пьёт и к нам приезжает,
не отменяя препарат» — no re-take). Corpus evidence for the rule: «хламидиоз… после лечения
пересдаёт анализы на инфекции и цитологию» · «консультация терапевта… если полечит и разрешит
беременность, пересдаст анализы» · «швы должны зажить, ждём 4 месяца, потом повторно УЗИ и
анализы». *Конвейер-3 note (captured, not built here): doctors demand treatment CONTROL in
real practice — «Покажите её лечение», «видео, где она принимает таблетки».*

**7. Recreate flow (precise wording, completes §4.6 item 2):** the swept topic's button is
BLUE with no stale link → tap → topic created → the jump link loads into the button → button
GREEN + toast → then the FULL history up to the deletion (all rounds: cards, files, verdicts)
loads into the group, and everything is re-pinned.

### 4.9. 💬 badges + the unread-items inbox (agreed 2026-07-10)

**1. Badges — always WITH the count, four places:**
- list row: `3. Каримова Камила 👑 💬2` (after the name — existing `_with_unseen_badge`);
- card submenu aggregate button: `[🧪🥼🤒 💬2]`;
- the specific stage button inside the submenu: `[🥼 Врач 💬2]` / `[🧪 Анализы 💬1]` — the
  SOURCE is visible by which button carries the badge (no separate emoji per source needed);
- the «Потенциальные» tab button: the TOTAL across all girls.
Counter mechanics = the existing fold `compute_unseen_lab_msgs(events, section=…)` — already
parameterized; doctor messages write their event with `section="doctor"` (event naming —
§4.11).

**2. The inbox: tap the badge-carrying stage button → sub-card + unread ITEMS below.** The
sub-card nav is `[◀ Назад]` only (no «Написать» button anywhere — §0 glossary). Each unread
item is its own message with BLUE buttons:
```
┌ суб-карточка ───────────────────────────┐
│ 🔵 🥼 25 мая ждём заключение 2 дн.      │
│ [◀ Назад]                               │
└─────────────────────────────────────────┘
┌ пункт 1 ────────────────────────────────┐
│ 🥼 Врач Иванов — ответ на ваш вопрос    │
│ «можно ли ей кофе?»:                    │
│ «Можно, но не в день сдачи анализов.»   │
│ [Ответить] [Прочитано]                  │
└─────────────────────────────────────────┘
┌ пункт 2 ────────────────────────────────┐
│ 🥼 Врач Иванов: пусть приедет натощак.  │
│ (+ фото направления)                    │
│ [Ответить] [Прочитано]                  │
└─────────────────────────────────────────┘
```

**3. Items — «one reaction = one item».** The BRAIN structures the raw unread messages into
items (structural markers, like `[[CONFIRM]]`), the CODE renders the messages + buttons;
restart-safe — items derive from the unread events, buttons carry event ids. Rules:
- several messages about ONE thing (a photo + its follow-up text) → ONE item;
- two DIFFERENT questions — even inside one message → TWO items (each needs its own answer,
  delivered as a reply to ITS message);
- an ANSWER to the manager's question → the item quotes her question + the answer (see пункт 1
  above).

**4. Buttons (blue):**
- **[Прочитано]** — NO confirmation: the item message is DELETED immediately, the message is
  marked seen (a seen-event is written — history stays intact), badge −1.
- **[Ответить]** — the OTHER items are hidden → the normal reply dialog (text → confirm
  `[✅/✏️/◀]` → delivered into the doctor topic as a REPLY to that exact message). After ✅ —
  exit to the MAIN CARD (standard flow navigation); the answered item counts as seen; the
  remaining unread stay behind the badges — she re-enters via the card button when she wants.
- **Just typing** (an ordinary flow action, not an answer) — the items are hidden for the
  dialog the same way; ✅ → main card; **◀ Отмена** → back to the sub-card with the items
  re-rendered.

**5. Seen is PER-ITEM** (answered or «прочитано» — minus one). This changes the lab's current
«relay all → mark all seen» behaviour — the LAB is RETROFITTED to this same per-item inbox
mechanism.

**6. Notification sound (checked 2026-07-10):** the Bot API cannot control notification
sounds (only silent/normal). A manager MAY set a client-side custom sound on the bot's chat
(Telegram: chat profile → Уведомления → Звук, any ≤5 s file). With our no-pings principle the
bot sends her nothing on a doctor message — badges are silent edits — so nothing rings unless
that principle is ever revisited. Informational, nothing to build.

### 4.10. Data model — the doctor-side tables (agreed 2026-07-10)

**Core decision — split «who the person is» from «what he does and where»** (owner 2026-07-10;
*supersedes foundation §9's `handles_surrogate`/`handles_donor` booleans on the person row*).
The flags-on-person shape breaks on four REAL future scenarios: vacation substitution · a
second gynecologist sharing the load · главврач present in both groups · new duty kinds from
Конвейер-3/4 (treatment supervision, external experts). The duties table absorbs all four with
zero migrations.

**Registry (migration in the `call_bot` namespace, like `lab_partners` 019):**

```sql
-- call_bot.doctor_groups — реестр врачебных групп (свип/доска итерируют по нему)
id           bigint PK
tg_group_id  bigint NOT NULL UNIQUE  -- id форум-группы в Telegram
label        text NOT NULL           -- closed set, StrEnum in code, ENGLISH values:
                                     -- 'doctor_1' | 'doctor_2' (new group kind = new member)
is_active    boolean NOT NULL DEFAULT true
created_at   timestamptz NOT NULL DEFAULT now()

-- call_bot.doctor_partners — только ЛИЧНОСТЬ, никаких обязанностей
id            bigint PK
full_name     text NOT NULL           -- «Иванова Наталья Николаевна» — мозг обращается по имени
medical_role  text NOT NULL           -- 'gynecologist' | 'chief_doctor' | … ENGLISH values
                                      -- (informational — behaviour is driven by duties)
telegram_id   bigint NOT NULL UNIQUE  -- guard whitelist + verdict attribution
language      text NOT NULL DEFAULT 'ru'
is_active     boolean NOT NULL DEFAULT true
created_at    timestamptz NOT NULL DEFAULT now()

-- call_bot.doctor_duties — «этот человек делает ЭТО в ЭТОЙ группе»
id          bigint PK
doctor_id   bigint NOT NULL REFERENCES doctor_partners(id) ON DELETE CASCADE
duty        text NOT NULL       -- 'surrogate_verdict' | 'donor_verdict' | 'verdict_override'
                                -- (главврач); future WITHOUT migrations:
                                -- 'treatment_supervision', 'uzi_expert', …
group_id    bigint NOT NULL REFERENCES doctor_groups(id)
is_primary  boolean NOT NULL DEFAULT true  -- кому шлёт авто-триггер §4.1, когда судящих несколько
is_active   boolean NOT NULL DEFAULT true
created_at  timestamptz NOT NULL DEFAULT now()
-- partial UNIQUE (duty) WHERE is_primary AND is_active — ровно один primary на duty

-- call_bot.nurses
id           bigint PK
full_name    text NOT NULL
telegram_id  bigint NOT NULL UNIQUE   -- guard + attribution (repeat-girl verdicts, §4.5)
language     text NOT NULL DEFAULT 'ru'
is_active    boolean NOT NULL DEFAULT true
created_at   timestamptz NOT NULL DEFAULT now()

-- call_bot.doctor_nurse — чья медсестра (M2M)
doctor_id  bigint REFERENCES doctor_partners(id) ON DELETE CASCADE
nurse_id   bigint REFERENCES nurses(id) ON DELETE CASCADE
PRIMARY KEY (doctor_id, nurse_id)
-- future seam (NOT built): a group_id column here, if a two-group doctor's nurse
-- must ever be restricted to one group
```

How the duties model kills the crutches: «1-й врач» = the active PRIMARY
`duty='surrogate_verdict'` row (the §4.1 trigger dispatches to him); vacation substitution =
flip two duty rows, people untouched; a second gynecologist = a non-primary duty row; главврач
in both groups = two `verdict_override` rows; a new partner kind = a new duty word.

**Derived, never stored:** writers of group X = doctor_partners with an active duty in X + their
nurses via `doctor_nurse`; read-only members = `managers` (existing table). The OWNER is a
WRITER (amended, owner 2026-07-14 — see §4.5-5 amendment; the lab-guard bypass parity).

**Work pair (NEW migration namespace `db/migrations/doctor/001_init.sql`, lab mirror):**

```sql
-- call_bot.doctor_cases — кейс девушки у конкретного врача (топик = кейс)
id                bigint PK
contact_id        bigint NOT NULL REFERENCES contacts(id) ON DELETE CASCADE
doctor_id         bigint NOT NULL REFERENCES doctor_partners(id)  -- кто реально судит
topic_thread_id   bigint NULL          -- живой топик; NULL = свипнут (rebuild по 📂/доставке)
pending_question  boolean NOT NULL DEFAULT false  -- неотвеченный вопрос → 12ч-свип НЕ трогает
snapshot          jsonb NOT NULL DEFAULT '{}'
created_at        timestamptz NOT NULL DEFAULT now()
last_activity_at  timestamptz NOT NULL DEFAULT now()  -- питает свип
UNIQUE (contact_id, doctor_id)         -- ОДИН кейс на пару «девушка+врач»
-- индексы: (doctor_id); свип-частичный (last_activity_at)
--          WHERE topic_thread_id IS NOT NULL AND NOT pending_question
-- сурмама+донор ⇒ ДВА кейса (по группе на врача), каждый со своим топиком (§4.8)

-- call_bot.doctor_case_events — append-only журнал кейса (зеркало lab_events)
id          bigint PK
case_id     bigint NOT NULL REFERENCES doctor_cases(id) ON DELETE CASCADE
event_type  text NOT NULL              -- topic_created / card_posted / verdict_committed / …
payload     jsonb NOT NULL DEFAULT '{}'
created_at  timestamptz NOT NULL DEFAULT now()
created_by  bigint                     -- telegram_id действовавшего (врач/медсестра/0=код)
-- индексы: (case_id, created_at), (event_type)
```

**`snapshot` layout** (frozen-Pydantic model like `LabSnapshot`; everything §4.6–4.8 must
remember):
```
rounds: [ { no, kind: "primary"|"secondary",
            board_card_message_id,     -- карточка на доске (реплай-цепочка §4.8)
            topic_card_message_id,     -- закреплённая карточка в топике
            verdict_message_id | null, -- финальное вердикт-сообщение (пин)
            chosen_kind | null,        -- тип с кнопки до подтверждения (§4.7 hook); значения =
                                       -- 4 кнопки: 'approved'|'approved_with_plan'|'cure_first'|
                                       -- 'rejected' (в событии №15 первые два сливаются в 'approved')
            file_refs: [...] } ]       -- для rebuild 1:1
pinned_message_ids: [...]              -- перезакреп при rebuild
```

**Extension principle (owner 2026-07-10) — growth WITHOUT touching the DB:** new needs = new
`event_type` strings (text, no DB enum) + ADDITIVE `payload`/`snapshot` JSONB keys (old readers
ignore unknown keys — database.md §20; removals via a graceful-read period). A COLUMN exists
only where SQL must index/filter (that is why `pending_question` is a column and rounds are
JSONB). The cases pair is final as written — no reshaping expected.

**Relations:**
```
doctor_groups ──1:N── doctor_duties ──N:1── doctor_partners ──N:M── nurses (doctor_nurse)
contacts ──1:N── doctor_cases ──N:1── doctor_partners;  doctor_cases ──1:N── doctor_case_events
candidate_events (по contact_id) — БИЗНЕС-события девушки (№15);  managers — читатели, без новой таблицы
```

### 4.11. Events in `candidate_events` (agreed 2026-07-10)

**Principle — ONE source of truth.** A girl's truth is her single chronological event list
(`candidate_events`, current cycle). The card fold and the brain's HISTORY are two projections
of that one list; the LATEST event wins. Old and new event types live in ONE fold loop — the
proven precedent is `compute_analyses.py`: legacy `ACTION_SCHEDULED(kind=analysis)` /
`ANALYSIS_SUBMITTED` and conveyor `SENT_TO_LAB` / `ANALYSES_COLLECTED` are branches of the SAME
chronological walk. The doctor gets the identical treatment: new branches inside the existing
`compute_doctor_1st/2nd`, no parallel fold, no priority logic, no data conversion.

**New event types:**

| Event | Written by | When | Read by |
|---|---|---|---|
| `sent_to_doctor` | the §4.1 code trigger | dispatch to a doctor | fold → 🔵 «ждём заключение»; brain HISTORY |
| `doctor_verdict` | `record_response` MCP | the doctor's ✅ | fold → 🟢/🔴 line + plan hints + GATES; brain; future AI-verdict corpus |
| `doctor_message` | message delivery (both directions) | doctor↔manager message | 💬 badges (`section="doctor"`), the §4.9 inbox |
| `blood_type_verified` | the §4.6-8 lab hook | blood group read confidently | audit trail (the card reads `contacts.blood_type`) |
`partner_messages_seen` — already exists, works as-is with `section="doctor"`.

**Payloads (all values English; bilingual texts as `full_ru`/`text_ru` + `_uz` per the
canonical-keys convention):**
```
sent_to_doctor:  case_id · doctor_id · round_no · round_kind ('primary'|'secondary') · slots[]

doctor_verdict:
  kind          'approved' | 'cure_first' | 'rejected'   -- «подходит+лечение» = approved + план
  motivation    -- дословное врачебное обоснование; КОД не пишет событие без него (§9А)
  reason_code   -- из словаря; начальный словарь заводится из harvest-корпуса
  evidence_file_ids[]                 -- файлы-основания, подтверждены врачом (§4.7-5)
  plan: [ { order, step: 'treatment'|'analyses',   -- 🤒/🧪 — какой флоу исполняет
            text_ru, text_uz,                       -- текст шага для карточки
            drug, dose, duration,                   -- структурно, когда шаг = лечение
            closing: bool } ]                       -- замыкающий 🧪-шаг (§4.8-6)
  clinician_id · clinician_kind ('doctor'|'nurse'|'chief_doctor') · case_id · round_no · program
  -- поля required_retests из §9А НЕТ: пересдачи = 🧪-шаги плана (одна правда)

doctor_message:  direction ('manager'|'doctor') · section 'doctor' · case_id · doctor_id ·
                 text_ru · text_uz · file_ids · topic_message_id · group_key (склейка §4.9)

blood_type_verified:  value · file_id
```

**Gate — NO event, NO tool (owner 2026-07-10; *supersedes foundation §6 `set_program_gate`*).**
ДИФ/Вылет redness is 100% computable from two already-recorded facts: the verdict `kind` +
the girl's program (§4.3 G matrix). A separate gate event would be a second truth that can
drift. Three layers instead:
1. **CODE** — the fold computes the gate from verdict+program and paints the buttons;
2. **STATE** — the code injects a ready line into the manager brain's STATE
   (`dif: blocked (donor program) · flight: blocked (cure-first)`) — the existing
   `age/program blocks:` pattern, brain must refuse EARLY in words (`8-producer.md`);
3. **BRAIN RULES** — the WHY is written into the brain so it explains «почему ДИФ красный»
   like a human.
**Old-verdict mapping in the gate fold:** legacy `analysis_result` values — `ok` → open ·
`treatment_needed` → blocked until a later approved · `rejected` → global stop (unchanged).

**Legacy events — kept, read as-is, ZERO migration (verified on PROD 2026-07-10, read-only):**
prod has 416 girls with history (94 active); old-world doctor data = 20 manual doctor-1 visits
+ 19 verdicts (10 `ok` / 6 `treatment_needed` / 3 `rejected`) across 14 girls; doctor-2 manual
events: ZERO ever; exactly ONE girl mid-visit today. Why keeping matters: 3 girls' GLOBAL STOP
and 6 girls' treatment lines render FROM those old events — dropping the read branches would
un-stop rejected girls on deploy day. Conversion = code + risk for zero gain (39 events).
The manager brain's manual doctor actions (`doctor rejected…`, `reschedule doctor visit`)
STAY — they close the transitional tails.

**Deploy day — nothing is redistributed:** every card renders from the same list as yesterday;
the NEW tables start EMPTY by design (a `doctor_case` is born the first time the conveyor
dispatches that girl); the only manual step is seeding the registry (groups, doctor_partners,
duties, nurses) — setup, not data.

**Readers checklist (the fix-4 K-1 lesson — an event type unknown to a reader renders «?»).**
Every new EventType MUST be registered in ALL consumers in the same phase:
1. fold branches — `compute_doctor_1st` / `compute_doctor_2nd` (+ the gate fold);
2. `advisor_context.py` — a renderer line per type + the `_DOCTOR_EVENTS` / `_LAB_EVENTS`
   scope sets (`HistoryScope.DOCTOR` already exists and awaits exactly these);
3. reports — `detailed_rows.py` / `summary_tables.py`;
4. the unseen fold — accept `doctor_message` beside `lab_message`.
Plan-stage rule: `grep` EVERY consumer of `candidate_events` and task each one explicitly.

### 4.12. Rounds mechanics + plan-step linkage (agreed 2026-07-10)

**1. `round_no` — computed, never stored.** A round is born by a `sent_to_doctor` event;
`round_no` = the count of previous `sent_to_doctor` events **of the same case** + 1 — the fold
counts it straight off the event list. Rounds are linked by chronology alone (visually — the
§4.8 card reply chain). A `surrogate_donor` girl has two cases → two independent counters.
Legacy manual doctor events produce NO rounds (conveyor events only). This CLOSES the
foundation §9А open question «точный механизм связки раундов».

**2. Plan-step ↔ launched-flow linkage** (closes the §4.3 open point). The problem: the card
must know a plan step is STARTED (leaves the hint, becomes a live line) and later DONE.
Mechanics — the brain judges, the CODE resolves every id (the F-Z8a / fix-3 §4.4 seatbelt:
a model NEVER carries internal ids — a guessed id broke reuse-sends live):
- the plan arrives in the brain's STATE as a CODE-composed NUMBERED list (шаг 1, шаг 2…);
- launching a flow (treatment pre-filled from a 🤒 step; a re-take from a 🧪 step), the brain
  passes ONLY the step number (`plan_step: 1`) — a number it sees in its own STATE;
- the TOOL itself resolves the latest `doctor_verdict` event of the case in code and stamps
  `{verdict_event: <code-resolved>, step: 1}` into the launch event's payload (additive JSONB
  key — §4.10 extension principle, no migration);
- the fold then subtracts: a step with a launch mark leaves the hint; the linked flow closing
  (treatment 🟢 / the re-take's «собрано») makes it DONE. Two same-type pending steps are
  disambiguated by the explicit number.
**Fallback:** a launch the brain did not link (an unrelated flow — no mark) breaks nothing:
the step just stays in the hint; the next verdict REPLACES the whole plan anyway.

**3. The loop:** the closing 🧪 step's «собрано» → the §4.1 trigger re-dispatches → new round
(secondary card with the previous-verdict imprint, §4.8) → the new verdict's plan fully
replaces the old one in every hint.

**Walkthrough:**
```
Раунд 1, вердикт «лечение»: шаг1 🤒 антибиотик · шаг2 🧪 мазок после (closing)
  подсказка: [🤒 антибиотик, 🧪 мазок]
Менеджер запускает лечение (предзаполнено из шага 1; мозг передал plan_step=1)
  подсказка: [🧪 мазок];  живая 🟡 🤒 на карточке
Лечение 🟢; менеджер запускает пересдачу (plan_step=2)
  подсказка пуста;  живая 🟡 🧪
«Собрано» → авто-отправка → раунд 2 (round_no=2, secondary) → вердикт «подходит» → гейт открыт
```

### 4.13. The doctor brain — surface passport (agreed 2026-07-10)

**Who he is.** The operator of a doctor group (`ai/surfaces/doctor-operator/`); house-style =
the lab-operator brain (the template). Language: his own replies in the doctor group are
Russian 100%; doctor→lab deliveries are translated to Uzbek per `messaging.md`; Ukrainian
INPUT is understood and answered in Russian (§4.23-G4). THREE jobs:
1. **record verdicts** — kind (button or text), the §4.7 interrogation ladder, step
   executability, evidence pointing, confirm → `record_response`;
2. **relay doctor ↔ manager** messages per the shared `messaging.md`;
3. **relay doctor ↔ LAB** (owner 2026-07-10) — mechanics defined in the communication block.
He NEVER judges medicine — the doctor judges; the brain structures and interrogates to
completeness. Machinery: session PER TOPIC (lab pattern), own `DoctorPool` semaphore,
kill-switch on `Surface.DOCTOR_OPERATOR`, a `SurfaceConfig` registry row + builder.

**Input blocks:**

| Block | Content |
|---|---|
| PLACE | the girl's topic — or the «Заключения» board (girl-less handling → §4.18/§4.19) |
| ROLE | who wrote/tapped: name + registry role (doctor / nurse / главврач) + the REPEAT-GIRL flag (the nurse's verdict right, §4.5) |
| HISTORY | THIS topic's chronology (rounds, verdicts, Q&A — old and new events in one timeline) — built by the existing `AdvisorContextBuilder` with the ready `HistoryScope.DOCTOR` filter (medical slice only, never manager internals) |
| STATE | program · round no + kind · `chosen_kind` from the button (§4.7 hook) · the current plan as a CODE-NUMBERED list (for §4.12 step marks) · the collected panel · the gates line (`dif: blocked…` §4.11) · **deviation lines with file numbers** («ОАК от 8 июня: гемоглобин 90 ↓ — файл 3») · **the CODE-NUMBERED file list of the set** · **the ОЖИДАЕТСЯ line (§4.22-1)** · today · the owning manager |
| INPUT | the doctor's text / a button tap / a file (incoming-file routing — §4.17 B/D) |

**Tools (the brain's hands):**
- `record_response` — writes the verdict (code invariant: refuses without motivation +
  evidence, §9А);
- `deliver_to_topic` (doctor side) — delivery to the manager; **extended with `file_no`**: the
  brain names a file NUMBER from its STATE list, the code attaches the stored file itself;
- `read_file` — the EXISTING tool, reads ONLY the file attached to the current turn (verified
  in code: `ctx.file_id` is code-supplied, no file selector — deliberate);
- **`read_case_file(file_no, prompt)` — NEW tool (does not exist today, must be built):** reads
  a STORED file of the girl's set. The brain passes the NUMBER from its STATE list (the F-Z8a
  belt — a model never carries internal ids); the CODE resolves it to the stored refs.
  Retrieval: **vision reads (Gemini) go straight from GCS by `gs://` URI — no download at all**
  (Vertex native; the reason GCS was chosen); the Claude fallback downloads GCS bytes; a
  re-POST into a topic tries the `telegram_file_id` first (instant, free) → dead id → GCS bytes
  re-upload. Telegram id = the fast lane, GCS = the eternal truth (capture writes it
  unconditionally, §10). Both new abilities live in `libs/` (surface-gated — the lab and the
  manager brains get them too).
STATE deviations + `read_case_file` together mean: 95% of evidence-pointing is instant and
free from STATE; the deep read is there for the unforeseen (the doctor argues, asks «а что
точно написано в цитологии?») — the brain decides by situation.

**Brain file layout (lab mirror; verbatim texts written at Execute — the LOGIC is fully
specified by §4.5–§4.12):**
```
ai/surfaces/doctor-operator/CLAUDE.md      -- thin role: who you are, three jobs, blocks,
                                              hands, language, output discipline
+ shared rules included as-is: conductor.md · messaging.md · dialog-output.md · refusal-tone.md
+ ONE NEW rules file — the verdict discipline (the heart):
    the 3-depth interrogation ladder (§4.7-3) · the executability rule + the generalized
    drill example (§4.7-4) · NEVER invent options the doctor didn't say (§4.7-4) ·
    the closing-🧪 rule for cure-first (§4.8-6) · evidence pointing (§4.7-5) ·
    the donor question after a reject, age-gated (§4.1-6) · verdict rights: nurse =
    repeat girls only, главврач = the last word (§4.5-6)
```
**Reuse vs new:** engine, sessions, pools, confirm mechanics, the four shared rule files —
reuse 1:1. NEW: the thin `CLAUDE.md`, one verdict-rules file, the surface builder, the
`read_case_file` tool, the `deliver_to_topic` file_no extension.

### 4.14. Program-change questions to the doctor (agreed 2026-07-11; the girl-less asks + joint answering — settled in §4.18)

**1. When a doctor question is needed at all.** Before ANY doctor involvement (no verdict, no
treatment) the manager changes the program freely — himself, with a confirm, age gates in code
(today's behaviour). A doctor QUESTION is required ONLY when the girl has doctor history:
active treatment, a verdict, or a reject.

**2. Program/panel change = manager brain + ONE MCP call + a deterministic CODE cascade.**
The manager writes to his brain → the brain collects the mandatory REASON (stored in history)
→ confirm → the brain calls `set_switch_program` (age gates inside). Then CODE — no brain —
cascades: the lab checklist is redrawn INSIDE the live send (the lab sees new empty slots even
mid-collection) · the topic icon changes (🤰→👑) · the manager card updates · a normal NAMED
manager message drops into the girl's LAB topic (translated, hard-UZ):
```
Aynura:
Qo'shimcha tahlillar topshirish kerak: AMG, follikulalar
hisobi bilan kichik tos UZI, infeksiyalarga surtmalar.
```

**3. Who is asked, who may answer.** A donor-add question for a girl under treatment goes to
DOCTOR 1 (he owns the treatment). The question-card buttons may be tapped by doctor 1 or
главврач ONLY; everyone else (incl. the nurse) gets the refusal toast — same mechanism and
texts as the lab.

**4. The question card — minimal, ZERO body text.** Card = photo + short caption + buttons;
the QUESTION itself is a separate named manager message; «what is missing» is shown by the
existing checklist under `[📋 Список]` (✅ = covered by her files, ⬜ = missing):
```
┌── карточка вопроса (закреплена) ─────────────┐
│ [фото паспорта]                              │
│                                              │
│ 👑 Каримова Камила · 10 июля · ❓ Донорство  │
│                                              │
│ [📋 Список]                                  │
│                                              │
│ [✅ Можно]   [❌ Нельзя]        ← синие      │
└──────────────────────────────────────────────┘

┌── сообщение менеджера (это и есть вопрос) ───┐
│ Айнура:                                      │
│ Девушка хочет участвовать и как донор.       │
│ Можно?                                       │
└──────────────────────────────────────────────┘
```
`[📋 Список]` → the TARGET program's checklist checked against her files:
`✅ Umumiy qon tahlili · ✅ Qon guruhi · ⬜ AMG · ⬜ Kichik tos UZI + follikulalar · ⬜ Surtmalar`.

**5. Placement — two cases.**
- **History at doctor 1 EXISTS** (e.g. she is under his treatment): the card + question message
  land in her LIVE topic; her files are ALREADY there — never re-posted. Board caption gains
  `· ❓`; the topic title gains ❓.
- **NO history at doctor 1** (a pure donor asks about surrogacy): the standard §4.6 dispatch
  creates the case — fresh board card with `· ❓ Суррогатное материнство`, topic, her files per
  §4.6, and the other doctor's conclusion IF IT EXISTS, §4.6-9 style:
  `🥼 Заключение 2-го врача (Петрова): отказ — низкий АМГ.`
Files are ALWAYS present (case Б — shipped with the dispatch; case А — already in the topic).

**6. [✅ Можно] — the full path.** Tap → `[✅ Да, можно] [◀ Нет]` (anti-mistap, §4.7 pattern).
Then the brain posts ONE stub message — the open-❓ discipline applies: buttons
`[✏️ Исправить] [◀ Отмена]` ONLY, no ✅ until everything is answered:
```
Досдать для донора: АМГ, УЗИ малого таза с фолликулами, мазки.

❓ Напишите, пожалуйста, на чём основано ваше решение —
медицинское обоснование.

❓ Назначите что-то дополнительно к списку?
```
The doctor answers → final confirm `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]` → on ✅:
toast (brain-composed) · the stub + drafts are DELETED · the decision message is PINNED ·
❓ removed from board caption and topic title. Then automation: the program switches
(`decided_by="doctor"`) — case А (surrogate adds donor) → `surrogate_donor`; case Б (donor
rejected by doctor 2 asks surrogacy) → pure `surrogate` (donor stays closed by the B10 gate) ·
the досдача lands as 🧪 plan steps in the manager's hints (§4.3) ·
the manager dispatches the delta to the lab IN PARALLEL with the treatment · «собрано» → the
§4.1 trigger auto-dispatches to doctor 2. Doctor 2 receives: the donor slice + doctor-1's
conclusion + the treatment taken from the LIVE 🤒 action (current truth: drug, dates,
reschedules; no live action → from the verdict text; analyses the same way — live 🧪 action
first).

**7. [❌ Нельзя].** Tap → `[❌ Да, нельзя] [◀ Нет]` → the reason interrogation (mandatory) →
confirm → ONLY the donor option closes (the existing B10 gate keeps it closed); the surrogacy
path and the treatment continue. «Нельзя совсем ни в одну программу» does NOT live in this
flow — a total reject is a normal VERDICT the doctor pronounces separately when he means it.

**8. The medical rationale is REAL, never a formality.** If there is no current treatment,
«лечение не помешает» does not pass — the brain re-asks until it gets the actual clinical
reason for THIS girl («показатели в норме, противопоказаний к донорству нет»). Same
completeness bar as manager reasons. The fixed question wording:
**«❓ Напишите, пожалуйста, на чём основано ваше решение — медицинское обоснование.»**

**9. Age crossing the limit mid-path — two layers, the brain never computes dates:**
- HARD: the age gate re-runs inside EVERY tool (existing) — a later dispatch refuses, the brain
  relays in words («ей исполнилось 32 — донорская программа закрыта по возрасту»);
- SMART: at ASK time the CODE computes and injects a ready STATE line
  (`возраст 31 · до донорской границы 2 месяца`) — the brain only VOICES the warning
  («с трёхмесячным лечением может не успеть»). Models never do date arithmetic (fix-1 #2).

**10. Three seatbelts.**
- One open question per girl — a second ask is refused by code («вопрос уже задан»).
- A question is NOT a dispatch: it may coexist with a blue «ждём заключение» at the OTHER
  doctor (the §4.4-4 one-blue invariant governs dispatches only). Example: she waits for
  doctor-2's donor verdict (blue 🥼🥼) — the manager may still ask doctor 1 about surrogacy.
- An open question holds the topic alive (`pending_question`, §4.10) — the 12 h sweep skips it.

**11. Cancelling the question (manager; ONLY while unanswered).** The manager gives the
mandatory reason → confirm → the brain calls the cancel MCP → CODE, all at once: the question
card's caption tail → `· ❓ Донорство — снят` (body untouched, NO reason written into the
card), buttons → `[📋 Список]` only, board caption → `· ❓ снят`, ❓ removed from the topic
title, `pending_question` cleared. The REASON = a normal named manager message, PINNED:
```
Айнура:
Вопрос по донорству больше не актуален — девушка передумала,
муж против.
```
The manager card: the reason line joins the 🥼 expandable
(`Вопрос о донорстве снят: передумала — муж против.`). Doctor already answered → nothing to
cancel: the answer stands, the manager simply does not act on it.

**12. Events (same rules as §4.11 — readers checklist applies to each):**
```
program_question:            case_id · doctor_id · program (target) ·
                             repeat: { claimed: bool, source: 'history'|'manager' } · full_ru/full_uz
program_question_answered:   allowed: bool · motivation · plan[] (досдача, §4.11 shape) ·
                             clinician_id · clinician_kind
program_question_cancelled:  full_ru/full_uz (the reason)
```
The `repeat` flag: `source='history'` — the code itself sees a completed program in her events;
`source='manager'` — nothing in our records (she was in the program before the bot), the
manager STATES it and the brain marks the ask. Either source activates the nurse's repeat-girl
verdict right (§4.5-6) — the nurse verifies against the clinic's own paper records.

**13. The manager card while the question is open:** a blue line of the §4.1 family —
`🔵 🥼 10 июля вопрос о программе` (passive, no pings).

**🧠 BRAIN NOTES — content OBLIGATIONS for the doctor-conduit phase (`conveyor-2-doctor`),
alongside §4.13's verdict-rules list and §4.23-G:** the doctor brain gets the question
discipline (missing-list awareness, the stub's two ❓, real-rationale bar, «нельзя» = donor
only); the manager brain gets the entry «хочет программу X» → gates in words BEFORE asking +
the warn-on-old-reject; the repeat flag with its source.

### 4.15. Manager brain — additions (item №19, agreed 2026-07-11)

**1. REMOVED from the plan:** no `send_to_doctor` tool (dispatch = the §4.1 code trigger; the
brain's rules say «отправка к врачу — работа конвейера, не твоя») · no event-triggered brain
runs («собрано» is handled by code; the manager brain wakes ONLY on manager messages).

**2. HISTORY:** doctor events join the timeline with their own renderer lines (§4.11 readers
checklist): «отправлена 1-му врачу (раунд 1)» · «вердикт: сначала лечение (план: …)» ·
«сообщение врача: …». «Что там у врача?» is answered by READING history — no tools.

**3. STATE — three CODE-composed lines** (the brain reads, never computes):
- gates: `диф: закрыт (донорская программа) · вылет: закрыт (сначала лечение)` — the brain
  refuses IN WORDS before any tool call (the existing `age/program blocks` refuse-EARLY
  pattern);
- the doctor's plan as a NUMBERED list («шаг 1 🤒 антибиотик · шаг 2 🧪 мазок») — the numbers
  feed the §4.12 step marks;
- the set's files as a NUMBERED list («файл 1: ОАК 8 июня · файл 2: УЗИ матки») — the numbers
  feed `read_case_file` / deliver-with-file (§4.13).

**4. Step mark duty (§4.12):** launching a treatment / re-take from the plan, the brain passes
`plan_step: N` (the number from its OWN STATE list — never an internal id, F-Z8a). Without the
mark the card hint lies («шаг не начат» while it runs).

**5. Close seatbelt (§4.1-4):** the close tool refuses in code while a verdict is pending; the
brain sees the pending verdict in HISTORY and refuses in words first («ждём заключение врача —
после него закроешь»).

**6. The repeat flag:** the manager asks about a girl with a completed program in HISTORY →
the brain marks the ask `repeat(source='history')`; nothing in our records but the manager
states she was in the program → `repeat(source='manager')` (§4.14-12).

**7. Inbox assembly — a duty, NOT a tool:** the brain splits unread partner messages into
«one reaction = one item» items (§4.9-3) and emits them as STRUCTURAL MARKERS in its reply
text (like `[[CONFIRM]]`); CODE renders the item messages + blue buttons and handles the taps
itself — the brain does not wake on [Прочитано].

**8. The «кто за что отвечает» map — a NEW rules file INSIDE the manager brain**
(`ai/surfaces/potential-normalizer/.claude/rules/` — manager-only knowledge, NOT `ai/common/`): per
pipeline stage three columns — what happens AUTOMATICALLY (the conveyor: dispatch on
«собрано», result delivery, badges, the program-change cascade) · what the MANAGER does by
hand (start treatment, start a re-take, ask the doctor, cancel a question) · WHAT TO ADVISE
when the manager asks for an automatic thing manually. The brain knows its boundaries at every
stage and explains them instead of guessing.

**9. Transitional behaviour — explain, never forbid:** «запиши её к врачу на 15-е» for a
conveyor girl → the brain writes NOTHING and explains per the map («врачу возит конвейер сам,
как только лаборатория соберёт»). The OLD manual doctor actions in `actions.md` STAY alive —
they close the old-world transitional girls (prod has exactly one mid-visit today).

### 4.16. Hard code layer — gates, verdict invariants, whitelist, toasts (item №20, agreed 2026-07-11)

The deterministic floor under the whole phase (foundation §3 brain/code split). Everything the
brain can NEVER override; most single facts were fixed in earlier sections — this section is the
one consolidated register of the CODE layer plus the four decisions that were still open.

**A. The ДИФ/Вылет gate — computed, code-owned.**
- Computed by the fold from TWO recorded facts — the verdict `kind` + the girl's program — per
  the §4.3 G matrix; NO gate event, NO tool (§4.11). Placement: extends the existing
  `compute_program_age_block` "one rule — many consumers" home
  (`apps/potential/services/program_age_block.py`) — button paint, handler guard, MCP tool
  gates and the brain-STATE line all read the SAME pure function; today's
  `dif_blocked_by_program` is joined by the verdict-derived causes (exact shape — Plan).
- **ДИФ is red ALWAYS for `donor` AND `surrogate_donor`** (owner re-confirmed 2026-07-11) —
  program-based, verdict-independent; already live in code, kept as is.
- **Arming rule (owner 2026-07-11 — variant А):** the VERDICT-derived gate arms ONLY for a girl
  with doctor history in the CURRENT cycle (a conveyor `sent_to_doctor` / `doctor_verdict`, or a
  legacy doctor event). A girl with NO doctor history keeps today's behaviour — the manager may
  press ДИФ/Вылет exactly as in the old manual world (doctor's «добро» was verbal). Deploy day:
  nobody reddens; transitional girls are never blocked.
- Legacy-verdict mapping in the gate fold (§4.11): `ok` → open · `treatment_needed` → blocked
  until a later approved · `rejected` → global stop. **Accepted deviation from §1(e)** (owner
  2026-07-11): the ~6 prod girls whose latest legacy verdict is `treatment_needed` get their
  ДИФ/Вылет buttons REPAINTED red on deploy day — colour + toast only, card lines unchanged.
- Tap on a red button → disappearing toast with the matching cause (texts in D below).

**B. Verdict invariants — `record_response` refuses in CODE:**
1. **No verdict without substance (§9А):** non-empty `motivation` AND non-empty
   `evidence_file_ids` — else the event is not written, whatever the brain says.
2. **`kind` is structural:** one of `approved` / `cure_first` / `rejected`, recorded from the
   §4.7 button (or the brain's disambiguated parse) — the gate never re-parses text.
3. **Rights by ACTOR id** (tap or written verdict, §4.5-6/§4.7-1): an active
   `doctor_duties` holder of THIS group; a nurse ONLY when the girl carries the repeat flag;
   главврач = override. Anyone else → the plain no-access toast (C below), keyboard stays.
4. **Cure-first needs its closing step — HARD (owner 2026-07-11):** `kind=cure_first` is
   REFUSED unless the plan carries ≥1 step with `closing=true` (a named re-take or an external
   doctor's clearance). The §4.8-6 closing-🧪 rule is thereby code-enforced, not brain-only —
   without that step the §4.1 trigger can never re-dispatch her and the loop physically breaks.
   `approved` (incl. approved + plan) is exempt (corpus: a re-take is not always needed).
5. **A later verdict SUPERSEDES (owner 2026-07-11):** a second `record_response` on the same
   round is ALLOWED (rights per item 3) and fully replaces the previous verdict in the fold /
   gates / plan hints (latest-wins, append-only). ONE mechanism covers both «врач передумал»
   and the главврач override — no separate retract tool; the old verdict stays in history with
   its attribution.
6. Structural relies (fixed earlier, code may lean on them): one case per (girl, doctor) —
   UNIQUE (§4.10); never two blue «ждём заключение» lines (§4.4-4); plan steps are structured
   `treatment`/`analyses` lines with the `closing` flag (§4.11 payload).
7. Companion seatbelts (fixed earlier, listed for completeness): age gates re-run inside EVERY
   tool (§4.14-9) · the manager's close tool refuses while a verdict is pending (§4.1-4) · one
   open question per girl (§4.14-10) · the dispatch always leaves — retries + error topic
   (§4.1-5).

**C. Group whitelist — derived, guard copied 1:1.**
- Writers of group X = active `doctor_duties` holders in X + their nurses via `doctor_nurse`;
  readers = the owner + ALL managers (§4.10 «derived, never stored»).
- `TopicGroupGuard` 1:1 (§4.5-7): a non-whitelisted message is deleted + a self-deleting
  «нет доступа» hint (3 s); a button tap → a disappearing toast; other bots' + service messages
  silently ignored; everything logged; no kick.
- **No special texts for known readers (owner 2026-07-11):** a MANAGER writing in a doctor
  group gets the SAME plain «нет доступа» as a stranger; a NURSE (or anyone without the right)
  tapping a verdict / question-card button gets the SAME plain no-access toast — the lab's
  mechanism and texts, no dedicated wording. A nurse writing a verdict as TEXT is the brain's
  matter: it sees ROLE + the repeat flag, knows she does not decide for a first-time girl, and
  politely asks to wait for the doctor (§4.5-6) — conversational, no popup.

**D. Red-button toast texts — manager card (owner-approved verbatim 2026-07-11; bilingual via
`_t(ru, uz)` at build):**

| Cause | Toast (RU) |
|---|---|
| ДИФ, pure donor (kept — fix-4 owner text) | `⚠️ Донорам ДИФ не колется` |
| ДИФ, сурмама+донор (REPLACES the fix-4 wording) | `⚠️ При «сурмама и донор» ДИФ не назначаем — его сделают позже в клинике` |
| Global stop after a doctor reject (REPLACES `⚠️ Врач отказал — действия заблокированы`) | `🔴 Врач отказал — девушку можно только в архив` |
| ДИФ, cure-first verdict | `⚠️ Врач назначил лечение — ДИФ откроется после его «подходит»` |
| Вылет, cure-first verdict | `⚠️ Врач назначил лечение — вылет откроется после его «подходит»` |
| Вылет, pure donor, doctor-2 pending | `⚠️ Вылет откроется после заключения 2-го врача` |
| Вылет, сурмама+донор, not both doctors positive | `⚠️ Вылет откроется, когда решат оба врача` |
| ДИФ, conveyor girl dispatched, first verdict still pending (blue 🔵 line) | `⚠️ Ждём заключение врача — ДИФ пока закрыт` |
| Вылет, same pending-verdict state | `⚠️ Ждём заключение врача — вылет пока закрыт` |
| Age stop (kept, fix-4) | `🔴 По паспорту ей {N} — программы доступны до 40.` |

### 4.17. Cross-party messaging — ONE standard + lab file triage + smart buttons (items №5 + №11 + №13, agreed 2026-07-11)

**Research basis (3 web agents, 2026-07-11).** (1) Helpdesk/shared-inbox/bridge systems
(Chatwoot, Zammad, Intercom, mautrix bridges, Telegram helpdesk bots) ALL converge on one
skeleton: a conversation registry + a flat message log + a per-delivery message-id map; a
question about a document stores TWO pointers — «reply to which message» + «about which
document» (FHIR Communication splits them as `inResponseTo` vs `about`); nobody copies bytes —
the transport re-sends by file_id at delivery. (2) Blue-sky sweep: NO paradigm beats this for
our case (agent-to-agent has zero production B2B evidence; blackboard/annotation models lose
ADDRESSEDNESS, fatal in a no-ping culture). Adopted steals: typed open/answered question status
+ artifact anchoring. Pending owner (NOT adopted): per-party digest board («что тебя ждёт»);
response-schema+deadline on brain asks. (3) Triage research: cheap classify-then-extract is the
industry norm (6–10× cheaper than a full read; AWS case: −50% cost, +20% accuracy); buttons =
«model proposes from a CLOSED action set, code validates and renders» (Vercel/Rasa/Teams).

**A. The ONE standard — every party pair (manager↔lab, manager↔doctor, doctor↔lab):**
1. **Entry is the surface's native one:** the manager types on the card (✍️ dialog); a lab/
   doctor person types in the topic. `messaging.md` governs: clean → confirm `[✅ ✏️ ◀]` in
   the SENDER's language → translate to the recipient → deliver as a NAMED message → drafts
   deleted, the clean final message stays.
2. **Answer detection needs NO swipe.** The brain resolves the typed text against the OPEN
   questions of this topic: confident from context → composes the answer with no re-ask;
   unsure (e.g. two open questions) → ONE re-ask line («Это ответ на какой вопрос — …?»).
   The confirm ALWAYS names the recipient and the question being answered («Ответ Айнуре на
   вопрос „Камила сможет завтра…“») — a wrong resolution is caught by ✏️ before delivery.
   A swipe-reply skips the resolution (explicit target).
3. **The answer lands as a NATIVE reply** to the question message in the partner topic — the
   Q→A pair stays visible in the group history forever.
4. **Manager side is the §4.9 inbox** (unchanged): fresh items as messages with blue
   `[Ответить] [Прочитано]`, item disappears after either; the FULL thread is never paged on
   screen — the manager asks the brain («что там врач ответил про мазок?») and it answers
   from HISTORY. Fresh = buttons, archive = words on demand.
5. **Storage — the researched skeleton on top of `candidate_events`:**
   - message envelope keys (additive JSONB): sender/recipient party · text_ru/text_uz ·
     file_ids · `in_reply_to_event_id` (which message) · `about_event_id` (which document —
     the artifact anchor; may differ from the reply target);
   - a **conversation registry**: party pair + contact_id (NULL = girl-less General thread) —
     any thread is ONE indexed SQL query (the owner's «хук»);
   - a **deliveries map**: (chat_id, message_id) → event, written for EVERY delivered message
     AND file. This is what resolves ANY party's native swipe-reply back to OUR document and
     lets the document RIDE WITH the question to the other party (re-send by file_id + the
     translated question as a reply to it).
   - **Анкета correspondence is anchorable (harvest №24, owner 2026-07-11):** the анкета
     pages are first-class stored artifacts (the §4.6-7 lab slot), so any doctor↔manager
     message ABOUT the анкета carries `about_event_id` → «покажи переписку по анкете этой
     девушки» is ONE indexed query. The corpus shows this thread is heavy and hot (30
     anketa_related messages, doctor's recurring rants: 699321, 716760, 721601–721710).
   - **`topic` theme tag on every stored message (owner 2026-07-11):** when the brain
     records a message envelope it ALSO sets an optional `topic` from a CLOSED code list —
     `anketa | verdict | program | repeat_entry | treatment | money | org` (new theme = new
     registry member, same discipline as the §4.17-C action registry). This covers free-form
     talk that presses no buttons and anchors no file (врач↔медсестра обсуждают анкету
     словами) — «покажи все обсуждения анкет за месяц» stays ONE query even for chatter.
     The tag is the brain's judgment call — unsure → NULL, never a guess forced into a wrong
     theme; typed events/anchors (about_event_id, event types) remain the precise hooks.
   - exact tables/columns — Plan stage; the shape (registry + envelope + deliveries map) is
     FIXED here.
6. **Album replies:** technically a reply lands on ONE file of a media group; the code
   resolves pack membership via the deliveries map; the brain widens by MEANING («эти все
   свежие?» → the whole pack); genuinely unclear → one re-ask line. Both refs recorded (the
   file and its pack).
7. **Open/answered status is typed** (adopted steal): an unanswered question is a computable
   state — it keeps the topic alive under the 12 h sweep (§4.6-2) and makes «какие вопросы
   висят и сколько дней» a SQL query, not a guess. Wiring seam (Plan): the case flag
   `pending_question` (§4.10) is the sweep-facing PROJECTION of this typed status — ONE truth;
   the same code that records open/answered sets/clears the flag, never two independent
   mechanisms.
8. **Manager→doctor routing (item №5, owner «подтверждаю»):** the brain routes by MEANING and
   state — treatment/surrogacy → doctor 1, donor/follicles → doctor 2; one case or one blue
   line → obvious, no ask; genuinely ambiguous → one line («какому врачу — первому или
   второму?»); NO case anywhere → «она ещё не у врача» + offer the §4.14 program question or
   the girl-less general question (№12).
9. **Attached non-Russian document to the doctor:** the file rides as-is (file_id); the brain
   (which already read it via `read_file` — MCP; translation is the BRAIN's own text work, no
   tool) appends «Перевод заключения:» + the FULL translation of the document text (owner:
   полный перевод, not a summary) in the named message. Russian document → no addition.
   Mechanics chain: code captures file (not MCP) → `read_file` (MCP, the eye) → brain cleans/
   translates (itself) → confirm → ✅ → `deliver_to_topic` (MCP).
10. **Voice messages / video notes (harvest №24, owner 2026-07-11):** a голосовое/кружок in
    any partner topic → CODE transcribes it via Gemini (the existing production-vision
    infrastructure; corpus proof: 8 corpus voice files transcribed for $0.037) → the text
    enters the brain as an ordinary message marked «голосовое, расшифровка» — then every
    existing rule applies unchanged (verdict interrogation, delivery with translation).
    Why it matters: the corpus doctor puts her WEIGHTIEST decisions in voice — «отказ
    навсегда, чёрный список» (748944), the precancer policy (736024/25), the herpes→cesarean
    instruction to the manager (745353) — 7 voice/video из ~700 её сообщений, but each one
    policy-grade. Without this the brain is deaf exactly where it matters most.
11. **Girl-less General topics** (lab «Анализы», doctor «Заключения»): same messaging rules;
    routing of answers = the asking manager (from history). A FILE in General can never be an
    analysis (no girl) — it is part of a message: with text → rides along; without → the brain
    asks what to pass and to whom (smart buttons apply). Storage of girl-less threads — §4.19.

**B. Lab file triage — the cheap glance (item №13, lab half; owner-approved through the drawn
scenes 2026-07-11):**
1. **CODE runs a cheap glance on every file** dropped in a girl's lab topic, BEFORE the full
   pipeline: one Gemini call, tiny prompt («вот список анализов этой девушки — этот файл
   похож на анализ из списка? да / нет / не уверен»). Invisible to the operator; classify is
   6–10× cheaper than a full read.
2. **Three outcomes, never a silent guess:** `analysis` → the full pipeline exactly as today
   (the glance is invisible); `not_analysis` / `unsure` → the bot asks the uploader with a
   reply on the file + smart buttons. «Не уверен» wording is honest («Не разберу, что это —
   что делаем?»).
3. **Human override beats the glance:** `[Это анализ]` → full read regardless (which may
   still conclude «not a form» — today's reply); the girl's data can never be lost either
   way (total capture runs before everything).
4. **Cancel branch:** the bot's question message is deleted; the file stays captured.
5. **Every glance verdict + the human's click is LOGGED as an eval pair** — real accuracy is
   measured on live traffic and the threshold tuned (or the glance dropped for uploaders who
   are ~100% analyses).
6. Real lab non-analyses (owner): selfies, passport photos, referrals, external doctors'
   conclusions, screenshots. Receipts are NOT a lab reality — the firm pays the lab directly
   (receipts belong to the treatment/manager money path).
7. **Pack = ONE glance, ONE question (owner 2026-07-11, closes the №13 UX-input).** The
   Конвейер-1 burst-collector already groups an album; the glance runs ONCE per collected
   pack — all images in one call + the girl's panel → a per-file verdict list (cheaper than
   per-file calls, and the pack context catches «file 4 is page 2 of the same form»). Then:
   analyses proceed straight to the full pipeline (each with its own ladder reply, unchanged);
   ALL unclear/non-analysis files of the pack are gathered into ONE bot question — never a
   question per file.
8. **Pointing at files in that question:** the bot replies onto the FIRST unclear file (its
   thumbnail rides in the quote) and names each one inside the text: documents by FILENAME
   («Karimova_napravlenie.pdf»), photos by the glance's short «what I saw» + album position
   («4-й файл — селфи»). The person answers by button or in words per description; code keeps
   the exact message↔file mapping underneath.
9. **Caption beats the file (owner 2026-07-11):** a file arriving WITH a caption is routed by
   the caption's words — «передай менеджеру, это её старые результаты» makes it a MESSAGE
   even if the file looks like an analysis. The glance triages only bare files.
10. **Background deep reading with the live ladder** («👀 читаю → 🧾 сверяю → ✅», topic never
    locked) — reused from Конвейер-1 AS IS, nothing new to build.

**C. Smart buttons — the framework (owner-approved 2026-07-11):**
1. **Actions from a CLOSED code registry only** (forward_to_manager · forward_to_doctor ·
   forward_to_lab · is_analysis · **other** · cancel; new action = new registry member). The
   brain can NEVER invent an action; a button tap dispatches deterministically in code — never
   back through the model. The SHOWN buttons vary by situation (the brain's plausible guesses
   — «не от фонаря», owner 2026-07-11); the action registry behind them is fixed code.
   **`[Другое]` is a standing member of every intent ask** (owner 2026-07-11 — the person must
   SEE the options are not exhaustive): tap → one line «Напишите, что сделать с файлом» → free
   text takes over.
2. **Labels are brain-composed** — short, situational, in the group's language («Заключение —
   врачу», «Bu tahlil»); code validates: hard length cap (~24–28 chars), sanitized, max 3
   smart buttons, `[◀ Отмена]` ALWAYS added by code (never the brain's choice).
3. **Contextual, not mechanical:** the brain offers only the options that genuinely fit the
   girl's state, most-likely FIRST — often ONE smart button + cancel (external conclusion
   expected by the doctor's plan → `[Заключение — врачу]`); `forward_to_doctor` appears only
   when a doctor case exists. Buttons are shortcuts — free text always works instead.
4. **Dynamic keyboard layout by label length** (mobile width): ≤~12–14 chars → two per row;
   longer → the button takes a full row; cancel on the last row. Deterministic code.
5. **Choice buttons disappear forever after the tap** (owner 2026-07-11) — the ask message is
   replaced/deleted; same discipline as the §4.7 verdict-kind and §4.14 `[✅ Можно]/[❌ Нельзя]`
   buttons, which never return after the final choice.
6. **Colours:** every messaging/triage/inbox button is BLUE; the only green buttons anywhere
   are the two positive verdict kinds on the doctor card (§4.7).
7. Transport: a new structural marker (whole-line, like `[[CONFIRM]]`) carrying action ids +
   labels; exact shape — Plan stage.

**D. Doctor-topic application (items №11 + №13-doctor-half, agreed through drawn scenes
2026-07-11):**
1. **Manager question in the doctor topic (№11)** = the A-standard applied 1:1: the ✍️-typed
   question arrives as a NAMED message («Айнура: Можно ли Камиле кофе во время лечения?»), no
   buttons; open question keeps the topic alive; the doctor answers WITHOUT a swipe (the brain
   resolves against the open questions, confirm names the recipient + question); the clean
   answer stays as a native reply; the manager gets the 💬 badge → §4.9 inbox item. After the
   answer the exchange is closed → 12 h of silence → sweep (📂 rebuilds); a counter-question
   from the doctor keeps it alive.
2. **Doctor→lab with a document reference** = the A-standard: swipe-reply on a stored file
   («мазок смазан — пусть пересдаст») → confirm in Russian → delivered into the girl's LAB
   topic in Uzbek: the file itself (resolved via the deliveries map, re-sent by file_id) + the
   named question as a reply to it; the lab's answer returns translated into the doctor topic.
   Album replies resolve per A6.
3. **Doctors/nurses do NOT add case files** (owner 2026-07-11) — documents flow TO them via
   the conveyor; from themselves they only WRITE (ask the manager / ask the lab). A bare file
   from the doctor side is a RARE fallback, not a work scenario.
4. **Bare file fallback:** code captures it into the girl's case SILENTLY (total capture — no
   «attach to case» button exists, and the bot never narrates its own mechanics); the brain
   asks ONE intent question — «Для чего файл — что с ним сделать?» — with its plausible
   guesses as buttons: `[Менеджеру] [Лаборатории] [Другое] [◀ Отмена]`. File WITH text = an
   ordinary message with an attachment; file as a swipe-reply to an open question = the
   answer — neither shows buttons.

### 4.18. Multi-party group dialog + assembled decisions + the repeat-entry ask (item №22, agreed 2026-07-11)

**Research basis (web agent, 2026-07-11):** production group-chat agents (OpenClaw, Discord/
Slack bots, Meta AI in WhatsApp groups, the MUCA paper) converge on: speaker-attributed
messages inside ONE `user` stream (no per-speaker API roles) · a silent-pass output for
lurking · debounce-batching in front of a per-conversation FIFO · direct-address bypass ·
rights enforced in CODE keyed to the verified sender (models are near chance at guessing
«who was addressed» — never trust the brain's free-text attribution).

**A. Group-dialog mechanics (ALL partner topics — doctor groups incl. General; the lab gets
the same engine, usually single-writer):**
1. **Speaker attribution:** every message reaches the brain prefixed
   `[HH:MM] Имя (роль: врач|медсестра|главврач|менеджер): текст` — roles from the registry,
   never guessed. Humans write PLAIN messages; swipe-replies are an optional strong signal,
   never required.
2. **Batching:** the bot waits ~3–5 s of topic quiet and reads the burst as ONE brain turn
   (window capped by time/count so a long discussion still arrives in digestible batches).
   Direct address (reply-to-bot, a button, the bot's name) bypasses the wait — instant.
3. **One FIFO run per topic:** messages arriving mid-run queue; no parallel runs; nothing is
   ever dropped.
4. **Rebuild-before-send:** before posting a prepared reply the bot re-checks the queue; new
   human messages → the draft is discarded and rebuilt on the fuller picture. A pending
   confirm's buttons are RETIRED when new input lands (the existing strip-then-think rule) —
   nobody can ✅ a stale intent.
5. **Silent by default:** the brain reads the batch and may answer with an explicit silent
   pass (reason logged). It speaks ONLY when: (а) directly addressed; (б) an AUTHORIZED
   person pronounced a final decision; (в) a question appeared that it must relay/act on.
   People mostly talk to EACH OTHER — the brain lurks.
6. **Humans are NEVER blocked in a group** — no busy window, no «идёт обработка» (that stays
   a DM-dialog pattern only). The only visible effect of the machinery: bot replies arrive a
   few seconds later; a stale confirm's buttons vanish.
7. **Bot addressing in a multi-person room:** the bot talks to a specific person by REPLYING
   to their message; the final outcome message replies to WHAT IT CLOSES (the question card /
   the manager's question).

**B. Decisions and rights in a group discussion:**
1. A DECISION = a button tap OR an explicit final word from a person with the right («берём»
   from главврач). «Сейчас посмотрю карту» is not a decision. The brain concludes; the
   recording tool takes the id of the authorizing MESSAGE and CODE verifies its author's
   right against the registry (the F-Z8a family — attribution is never the model's word).
2. Disagreement (nurse «можно», doctor «нельзя») → the brain never picks: главврач's word is
   last (§4.5-6); if he is not in the conversation — one line: «Мнения разошлись — финальное
   слово за кем?».
3. **Motivation — variant А (owner 2026-07-11):** the brain ASSEMBLES the basis from the
   discussion's own words («программа 2024 прошла гладко (врач); карта без осложнений
   (медсестра)») and shows it to the DECIDER on the confirm — one ✅, no retyping; each part
   attributed to its author. New facts landing mid-confirm (the резус-конфликт case) →
   rebuild + the brain re-asks the decider «решение в силе?». No discussion happened (silent
   button tap) → the standard «на чём основано?» interrogation as in §4.7.
4. **Assembled verdict in a girl's topic — attribution split (confirms §4.5-6):** the
   ADMISSION may be closed by главврач (his name on the verdict); TREATMENT steps come ONLY
   from doctor-1's words, verbatim, attributed to him — главврач never prescribes. A vague
   prescription → the executability drill goes to DOCTOR-1 (reply to him). The assembled
   confirm is replied to the admission decider, who presses ✅.

**C. The repeat-entry ask in General (the №22 girl-less core):**
1. **Entry:** the manager asks via the ordinary ✍️ (doctor-1 context) from ANY open card —
   the ask is general, not bound to the opened girl; the brain routes it to the doctor
   group's General. Attached PHOTOS of her paper data ride along (the owner will ask partners
   to photograph records). **Mandatory ask data (harvest №24, owner 2026-07-11) — exactly
   TWO facts, nothing more:** the brain does NOT send the ask without (1) когда родила —
   месяц и год; (2) было ли кесарево — да/нет. No other questions (no «осложнения»). The
   chief's answers are timing rules keyed to exactly that (717003 «Рано ей ещё. Не раньше
   марта», 706757 «На январь-февраль»).
2. **In General:** the photo album + the named question message with `[✅ Можно] [❌ Нельзя]`
   buttons ON it (every group message is bot-posted, so buttons sit right on the question).
   Anti-mistap confirm; buttons disappear FOREVER after the decision.
3. **Who answers:** doctor-1, главврач — and the NURSE (a repeat girl activates her right;
   `repeat.source='manager'`, §4.14-12; she verifies the clinic's paper records). Joint
   discussion → the A/B mechanics above. **Corpus emphasis (harvest №24): the PRIMARY
   repeat decider is the ГЛАВВРАЧ** (8+ decisions: 706757/706758, 709307/709311/709313,
   717003, 741777/741805) — the nurse mostly SUPPLIES card-file data (720278, 720281) and
   decided herself only 2–3 times (744969). Rights unchanged; the brain simply expects the
   chief's word first on repeat asks.
3a. **«Можно» answer discipline (harvest №24, owner 2026-07-11).** A «можно» MUST carry
   the MONTH from which she may enter — that is the ONLY mandatory follow-up; NO medical
   motivation is demanded on «можно» (corpus: the chief answers «Можна», «Не раньше марта»
   bare). For the repeat-entry ask this SUPERSEDES the §4.18-B3 silent-tap default («на чём
   основано?» interrogation) — that default keeps applying to verdicts and other decisions. The stub after `[✅ Да, можно]` is ONE line — `❓ С какого месяца ей можно в
   программу?` + `[✏️ Исправить] [◀ Отмена]` (no «Решение:» header). If the month already
   sounded in the tap-author's words or the discussion → no stub, straight to the confirm.
   The confirm text is bare — `Файзуллаевой можно повторно, с марта.` — no «Ответ <кому>»
   prefix and no bracketed author attribution (it is a native reply to the question message;
   the author is recorded in the event, not painted in the text). `[❌ Нельзя]` keeps the
   mandatory reason interrogation (§4.7-3 deepest ladder — a reject is irreversible).
4. **Marked and countable (owner 2026-07-11):** the ask is stored as a TYPED girl-less
   conversation (`kind=repeat_entry` + the girl's name/data + photos + the answer — the month
   for «можно» / the mandatory reason for «нельзя» (§C-3a) — and the decider) — «сколько
   повторных спрашивали и что ответили» is one SQL query.
   If the girl later enters the pipeline, the stored name/data link lets the brain hint «по
   ней уже спрашивали — ответ был „можно“». Physical storage of girl-less records — §4.19.
5. The final answer: replied onto the question message in General + the asking manager's
   §4.9 inbox (💬).

### 4.19. Girl-less conversations — delivery to the manager + storage (items №12 + №17, agreed 2026-07-11)

**1. The manager side (№12).** An answer to a manager's girl-less question (General-topic
asks: «вы в воскресенье работаете?», repeat-entry asks §4.18 C) arrives as an item **in his
DM chat with the bot** — the SAME item mechanics as the card inbox (§4.9): the quoted
question + the answer + blue `[Ответить] [Прочитано]`; the item disappears after either;
seen is per-item. No card, no badge — the DM message IS the notification (his own question —
he expects the answer). **Deliberate exception to the no-pings principle (owner-approved
2026-07-11):** girl-less items are the ONE case where the bot posts into the manager's DM —
an answer continues a conversation HE started; an announcement (item 2) has no other home.
Do not «fix» this back to pull-only.

**2. Partner-initiated girl-less announcements** («с понедельника новые цены») — the
existing lab-brain rule stays: the brain asks «всем менеджерам или кому-то одному?»; ALL →
every manager gets the DM item; one → that manager. Doctor General works identically (built
once for both groups — the №12 mandate).

**3. Storage (№17) — the «common shelf».** Girl-less conversations get their own store
OUTSIDE `candidate_events` (its `contact_id` is NOT NULL by design — never weakened): the
same §4.17 message envelope (sender/recipient party, text_ru/uz, file_ids, reply/about refs)
+ the §4.17 conversation-registry row with `contact_id NULL` + the conversation `kind`
(`general_question` / `repeat_entry` / `announcement`) and open/answered status. This CLOSES
the deliberate Конвейер-1 hole (C26: girl-less General messages were deliver-only, no DB
home). «Покажи все общие вопросы лаборатории за месяц» = one SQL query. Exact table DDL —
Plan stage; the shape is fixed here.

**4. Repeat-entry linkage (confirms §4.18 C-4):** the stored girl name/data on the shelf lets
the brain hint a prior «можно/нельзя» when the girl later enters the pipeline.

### 4.20. Dialog-capture — ONE table for every brain conversation (item №23, agreed 2026-07-11)

**Purpose.** `candidate_events` keeps FACTS; this store keeps HOW they were reached — every
brain conversation of every surface (manager / lab / doctor-1 / doctor-2 / future), incl.
the drafts deleted from Telegram, the ✏️ corrections, cancellations and errors. It is the
raw material for: finding weak brain rules (the «предложил → человек исправил» pairs),
dropping confirmations that are never edited, killing unused buttons, the future
«поручить всё мозгу» readiness evaluation, and SELFOPT's nightly reading. The shape mirrors
what dedicated LLM-tracing products (LangFuse/LangSmith trace+spans) converged on.

**Design principles (same as §4.10):** a COLUMN only where SQL filters/joins; everything
else JSONB (additive keys, no migrations); NO db enums — new surface/party/outcome/kind =
a new text value; append-only (rows are never rewritten). One WRITER seam — the brain
ENGINE — so every surface, incl. future ones, is captured automatically; per-flow work is
zero.

```sql
-- call_bot.brain_dialogs — один разговор человека с мозгом (append-only, живёт вечно)
id               bigint PK
surface          text NOT NULL      -- какой мозг: 'manager_analyses'|'lab_operator'|
                                    -- 'doctor_operator'|… новый мозг = новое значение
party            text NOT NULL      -- чья сторона: 'manager'|'lab_1'|'doctor_1'|'doctor_2'|…
contact_id       bigint NULL        -- девушка; NULL = girl-less. БЕЗ foreign key НАРОЧНО:
                                    -- архив разговоров живёт дольше контакта (корзина
                                    -- не трогает историю)
initiator_id     bigint NOT NULL    -- telegram id начавшего (0 = запустил код/конвейер)
flow_run_id      text NOT NULL      -- сшивка со structlog-логами и llm_usage
conversation_id  bigint NULL        -- нитка §4.17-реестра, если разговор — часть переписки
started_at       timestamptz NOT NULL DEFAULT now()
ended_at         timestamptz NULL
outcome          text NULL          -- 'confirmed'|'cancelled'|'error'|'abandoned'|… (текст)
context          jsonb NOT NULL DEFAULT '{}'
  -- всё остальное ключами без миграций: case_id врача · send_id лабы · полка girl-less ·
  -- вид действия ('verdict'|'repeat_entry'|'reschedule'|…) · round_no ·
  -- brain_version (версия правил мозга + модель — сравнение «до/после» правок) ·
  -- expected (текст ОЖИДАЕТСЯ-шпаргалки этого разговора, §4.22-1 — копится для будущей
  --   оценки «сработала ли»; улучшайку НЕ строим сейчас, owner 2026-07-11) · будущее
-- индексы: (contact_id, started_at DESC) WHERE contact_id IS NOT NULL ·
--          (surface, started_at DESC) · (outcome) · (flow_run_id)

-- call_bot.brain_dialog_turns — реплики разговора (append-only, пишутся ПО ХОДУ —
-- упавший на середине диалог сохраняет всё сказанное)
id         bigint PK
dialog_id  bigint NOT NULL REFERENCES brain_dialogs(id) ON DELETE CASCADE
seq        int NOT NULL              -- порядок; UNIQUE (dialog_id, seq)
at         timestamptz NOT NULL DEFAULT now()
actor      text NOT NULL             -- 'manager'|'doctor'|'nurse'|'chief_doctor'|'brain'|'code'
actor_id   bigint NULL               -- telegram id, когда пишет человек
kind       text NOT NULL             -- 'message'|'button_tap'|'brain_reply'|'confirm_screen'|
                                     -- 'edit'|'tool_call'|'tool_result'|'silent_pass'|'error'|…
payload    jsonb NOT NULL DEFAULT '{}'
  -- текст · file_ids · нажатая кнопка (action id) · инструмент+аргументы+краткий результат ·
  -- для ✏️: пара «предложено/исправлено». БОЛЬШИЕ результаты инструментов — ССЫЛКОЙ
  -- (файл №, размер), никогда копией (восстановимы повторным чтением)
```

**Links (two-way, owner-agreed):** every event a brain writes anywhere (`candidate_events`,
lab/doctor case events, the girl-less shelf) carries `dialog_id` as an additive JSONB key —
a verdict on the card is one hop from its full conversation and back.

**Scale-without-migrations properties:** new sides/kinds = text values; new data = JSONB
keys (database.md §20); append-only (no bloat); ~100–300 dialogs/day → years on plain
indexes; the later escape hatches (time partitioning, trigram search) attach WITHOUT
changing the shape. Retention: forever.

### 4.21. Harvest-corpus labeling — №24 EXECUTION PLAN for a fresh labeling session (owner-agreed 2026-07-11)

> **STATUS: EXECUTED 2026-07-11 — nothing here is pending.** Kept as the archived execution
> plan (the §4.21-5 label schema is still cited by §3 row 24). Deliverables live in
> `others/harvest/data/analysis/` (REPORT.md + banks); findings were folded into
> §4.5-4/§4.6/§4.17/§4.18/§4.22 with per-item owner approval. Do NOT re-run anything below.

**Who runs this.** A FRESH session, dedicated to №24 only. Its job: download the full group
history, label it, extract the deliverables, and bring the OWNER a report. It does NOT edit
this design from its findings — cut/add decisions are the owner's (§8 below).

**0. Read first (entry protocol for the labeling session):**
1. This section, top to bottom — it is self-sufficient for the work.
2. `others/harvest/README.md` — the harvest tool mechanics.
3. For the «reality vs design» comparison (§7): the design sections its findings validate —
   §4.5–§4.8 (groups, delivery, verdict flow, rounds), §4.11 (events + reason_code), §4.14
   (program questions), §4.17–§4.19 (messaging, triage, multi-party, girl-less). Read them
   BEFORE synthesis, not before downloading.
4. Everything else (fold code, brains) — only on demand.

**1. What already exists (verified 2026-07-11):**
- `others/harvest/` (gitignored, PII — NEVER in git): resumable Telethon script `harvest.py`;
  login session saved at `data/harvest.session` — no re-login expected. Group:
  «Первичка Узбекистан».
- Sample: 2000 newest messages (2026-02-23…06-30) in `data/messages.limit2000.backup.jsonl`
  + 1328 media files in `data/files/` + `data/roles.json` (managers · гинеколог=doctor-1 ·
  главврач · медсестра · директор · переводчик · owner; two managers marked «уволен»).
- `data/med_threads.jsonl` — 319 medic-authored messages with reply context (sample-built).
- First raw stat: гинеколог 355 msgs · переводчик 175 · главврач 8 · медсестра 6 → the §4.18
  three-way discussion is RARE live; the translator's job is what the brain replaces.

**2. Step 1 — download the FULL history** (0 tokens, background):
```
cd others/harvest
mv data/messages.jsonl data/messages.old.jsonl 2>/dev/null   # full mode APPENDS — clear first
nohup uv run --with telethon python harvest.py messages \
  --group "Первичка Узбекистан" > data/full_harvest.log 2>&1 &
```
No `--limit` = resumable oldest→newest via `data/cursor.txt`; FloodWait is handled by the
script; watch `full_harvest.log` (progress lines every 100 msgs; a Traceback/EOF = the saved
session died → the OWNER re-logins once via `!`-command, see README). Verify at the end:
line count, date range covers group start → today, media count.

**3. Step 2 — preparation scripts** (0 tokens, write them fresh; sample scripts are throwaway):
- rebuild threads over the FULL set — ALL roles, not only medics (manager questions are
  needed for the lost-questions product);
- stats: messages per role / per month, reply latencies (question→answer), hour-of-day;
- technical junk filter — ONLY technically empty items: no text AND no media, service
  messages, sticker-only. NO meaning-based filtering by script — «спасибо/добрый день» is
  labeled `org_chatter` by the model, never silently dropped;
- slice into batches of ~50 messages, each message with its thread context (what it replies
  to, who answered it) and stable ids;
- media inventory: file list with message ids and captions (feeds §6 анкеты).

**4. Step 3 — the labeling script** (Python, same shape as harvest.py; the session writes it):
1. Loop: take next batch → build the request = FIXED instruction with the §5 label schema +
   the 50 messages with ids → ONE headless call `claude -p --model haiku ...` (same auth
   already on LAB; no new keys) → strict JSON array back.
2. CODE distrusts the model: every response validated — all ids present, labels within the
   enums, JSON parses; invalid → automatic retry. The only free-text field is `unexpected`.
3. Resumable: labels appended line-by-line to `data/analysis/labels.jsonl`, cursor saved —
   crash/stop → rerun continues.
4. Verify mode (flag): random 10% of batches re-labeled by `--model sonnet`; diffs written to
   `data/analysis/disagreements.jsonl`; the SESSION reads the diffs itself and adjudicates.
5. **Calibrate before the conveyor:** run ONE batch → the session READS the labels with its
   own eyes → tune the prompt/schema → only then run all batches in background.
6. Cost expectation: full history on Haiku ≈ $1–3; Sonnet verification — cents. Runs on the
   Claude Code subscription, NOT the bot's $200/mo pool.

**5. Step 4 — the label schema** (per message; tune wording at calibration, keep the fields):
- `category`: verdict | prescription | retest_request | answer_to_manager | own_question |
  staff_discussion (врач↔главврач↔медсестра between themselves) | nurse_permission (repeat
  entries) | anketa_related | case_info (менеджер даёт сведения по девушке без вопроса —
  added at labeling calibration, owner-ratified 2026-07-11; 253 msgs in the corpus) |
  org_chatter | other
- for verdict: `kind` (approve | approve_with_treatment | cure_first | reject |
  repeat_entry_answer) · `reason_theme` (slug: low_amh, cesarean_recent, child_low_weight,
  age, infection, thyroid, hemoglobin, uterus_pathology, …) · `motivation_present` (bool) ·
  `evidence_ref` (bool + WHICH analyses/files the doctor referenced, verbatim) ·
  `decided_by` (doctor | chief_doctor | nurse)
- for prescription: `executable` (named drug+dose+duration / named test / named external
  doctor with a goal — the §4.7-4 rule) · `has_closing_retest` (bool, the §4.8-6 rule)
- for nurse_permission: allowed/denied + what she checked (paper records?)
- for anketa_related: what the doctor re-asked / criticized · lying or under-filled case?
- `unexpected` — MANDATORY field, usually empty: anything that does not fit the schema,
  described in free text. Nothing is silently dropped.
- `needs_review` (bool) — the model is unsure → the session looks itself.

**6. Step 5 — targeted extractions (the owner's search list, 2026-07-11):**
1. Doctor-1 CONCLUSIONS — the full bank, verbatim, with message ids.
2. Every case where ГЛАВВРАЧ took the final word — full thread quotes (validates §4.5-6/§4.18).
3. Staff-to-staff exchanges (врач↔главврач↔медсестра) — how they actually talk to each other.
4. How the NURSE allowed / denied repeat entries (validates §4.18 C).
5. Treatment conclusions + which FILES the doctor referenced (validates §4.7-5 evidence).
6. **Анкеты — full treatment:** find анкета files (via discussions + vision classification
   over the media inventory); READ every анкета with the existing vision eye; record the
   full contents; collect ALL doctor re-asks/criticism of badly-filled анкеты; mark
   lying/under-filled cases. Deliverables: анкета catalog with file links · checklist
   «правильная анкета глазами врача» · plus the KNOWN design-gap check: §4.6 delivery does
   NOT send the анкета to the doctor topic while the real doctor judges by it — gather the
   evidence and propose the §4.6 fix to the owner.
7. Voice/video messages from the doctor side — if ANY exist, the design has a hole (nothing
   handles voice); count and quote them.
8. Anything the owner forgot to name — that is what `unexpected` (§5) and the critic (§7) are for.

**7. Step 6 — the discovery loop (finding what nobody anticipated):**
1. Collect all non-empty `unexpected` notes → derive new categories.
2. Cheap SECOND labeling pass (Haiku) for the new categories where relevant.
3. **Completeness critic:** a fresh look at a random sample with ONE question — «что здесь
   происходит, чего нет в нашей схеме?» — its findings loop back to step 1 until dry.

**8. Step 7 — synthesis and the report (main session, NOT agents):**
- deliverables: `reason_code` dictionary with frequencies + verbatim wordings (→ §4.11) ·
  doctor phrasebank (→ №21 brain sweep) · manager profiles incl. fired-vs-current ·
  translator function analysis · owner/director escalation cases · answer-latency
  distribution (→ 12 h sweep calibration) · lost questions + reminders (→ §4.17 status) ·
  file-arrival patterns (→ §4.17 B validation) · misunderstanding cases · repeat precedents ·
  group rhythm · the анкета products (§6.6);
- the REPORT «reality vs design», per §4.x section, four columns: confirmed / contradicted /
  designed-but-never-occurs (CUT candidates) / occurs-but-not-designed (ADD candidates) —
  every claim with message-id evidence;
- output files live in `others/harvest/data/analysis/` (gitignored, LAB); the report is
  ALSO presented in chat to the owner;
- **the session does NOT edit this design** — the owner decides cuts/adds, then edits happen
  on his «записывай» (the header rule of this file).

**9. Hard rules for the labeling session:** everything in `others/` stays out of git (PII);
no bot code is touched; talk to the owner по-простому, пункты раздельно, один вопрос за раз;
report progress honestly (evidence or it didn't happen).

### 4.22. №21 brain-sweep working principles + the ОЖИДАЕТСЯ line (owner-agreed 2026-07-11)

> **STATUS: the №21 DESIGN pass ran 2026-07-12 → its decisions are §4.23.** The entry protocol
> below is SATISFIED (do not re-run it as a design step). What stays LIVE from this section:
> item 1 (the ОЖИДАЕТСЯ line — built in the doctor phase) and item 2 (the six style
> principles — binding on the `conveyor-2-brain-sweep` phase's Execute and on every future
> brain edit).

**Entry protocol for the №21 session (read IN FULL, in this order, BEFORE touching anything):**
1. This file's header (working rules: discuss an item → write ONLY on the owner's «записывай»)
   + §3 REMAINING ROAD.
2. This section top to bottom — the sweep's brief.
3. The brain passports: §4.13 (doctor) · §4.15 (manager additions) · §4.16–§4.20 (the code
   layer, events, dialog capture — the brain/code boundary).
4. The BRAINS themselves, every file: `ai/surfaces/lab-operator/` ·
   `ai/surfaces/potential-normalizer/` (CLAUDE.md + `.claude/rules/*`) · `ai/common/rules/*` —
   build YOUR OWN list of duplicates and aggressive wording, do not trust prior counts.
5. Corpus material (`others/harvest/data/analysis/`): `REPORT.md` §2–3 (reason dictionary +
   the doctor phrasebank — these get woven into the doctor brain) · `reason_themes.json` ·
   `verdict_bank.md` selectively as needed.
6. The `dev-ai-brain` skill (how brains are written in this repo).
Scope note: design decisions are recorded here per item; the brain FILES are rewritten at
Execute, not in this stage.

Agreed BEFORE the №21 sweep runs; grounded in the harvest report + two web-research passes
(2026-07-11: state-conditioned prompting — StateFlow arXiv 2403.11322, Kakao arXiv 2505.23006,
LangChain dynamic prompts; prompt-length/style — Anthropic context-engineering + Claude-4/5
prompting best practices, IFScale arXiv 2507.11538, Claude Code memory docs). The brains run
on **Sonnet 5** (fix-2b §4.1) — the style rules below are that model's official guidance.

**1. The ОЖИДАЕТСЯ line (шпаргалка) — CODE-composed expectations in STATE.** Today the brain
derives «what should happen now» from STATE each turn (conductor.md step 1). The code will
ALSO hand it a ready expectation line — the conductor keeps judging, but the notes come from
code («код считает — мозг озвучивает», same family as dates/age/gates):
- **Composed by CODE only** — a pure function over already-recorded facts: empty panel slots ·
  open questions (§4.17-A7 typed status, who asked what) · round no/kind + plan steps (§4.12) ·
  `chosen_kind` (§4.7 hook) · time since the last action (owner's example: «последний файл
  1 мин назад, пусто ещё 5 слотов → похоже, идёт пачка, ждём продолжения»). NO model in the
  loop — a wrong prediction would poison the brain; code cannot be wrong about recorded facts.
- **Where:** the doctor brain STATE (§4.13 table) and the LAB brain STATE (lab-operator —
  Конвейер-1 surface, touched in this phase like §4.6-6/7). The manager brain keeps its
  existing hints/blocks lines — no new machinery there.
- Example rendering: `ОЖИДАЕТСЯ: пересдача мазка (шаг 2 плана) · открытый вопрос Айнуры про
  пересдачу · последний файл 1 мин назад — вероятно, пачка продолжается`.
- **Stored for evaluation:** the line is written into `brain_dialogs.context.expected` (§4.20)
  every dialog. Knowledge ACCUMULATES; the offline improvement loop (a smart model reading
  dialogs and proposing shпаргалка-rule changes) is deliberately NOT built now (owner
  2026-07-11) — `brain_version` + `expected` + outcomes make it possible later with SQL only.

**1a. Dates come from CODE — the model's calendar is not a source (owner 2026-07-13; born from
ф1's eval belt). LANDS IN ф6, next to the ОЖИДАЕТСЯ line — same machinery, same principle.**
PROVEN, twice, on the live stand: with `TODAY: 2026-07-13` (a Monday) in STATE, «отправь её в эту
пятницу» resolved to **2026-07-18 — a SATURDAY** — and the brain printed «пятница, 18 июля» on the
confirm's date line. ф1 (T10) rewrote the rule to spell out the counting (read TODAY → derive its
weekday → count forward) AND added a self-check («verify the date falls on the weekday she named»);
the second run reproduced the same wrong Saturday. This is not an instruction-following failure that
better wording can reach: the model's internal 2026 calendar is simply wrong, and it cannot check
its own arithmetic with the same broken calendar. A girl arrives at the lab on the wrong day.
- **The fix — give the knowledge, do not ask for the computation.** The code composes a calendar
  strip into STATE, so a named weekday becomes a LOOKUP, never arithmetic:
  ```
  TODAY: 2026-07-13 (понедельник)
  CALENDAR: эта неделя — пн 13 · вт 14 · ср 15 · чт 16 · пт 17 · сб 18 · вс 19
            следующая — пн 20 · вт 21 · ср 22 · чт 23 · пт 24 · сб 25 · вс 26
  ```
  Two weeks cover «эта/следующая пятница», «завтра», «послезавтра», «на этой неделе» — the phrasings
  the managers actually use. The weekday the brain prints on the confirm («пятница, 17 июля») is then
  correct BY CONSTRUCTION, because it copies the row it read.
- **Every surface that reasons about dates gets one.** The producer STATE
  (`producer_dialog.py::_first_turn_prompt`) carries `TODAY:` today; the NORMALIZER prompt
  (`text_input_cli.py::_build_normalizer_prompt`) carries NO date at all, yet reasons about them
  anyway — in ф1's probe 4 it wrote «а сегодня 12 июля» when Tashkent was already the 13th, and
  counted days to the expected date off that. Both prompts get the strip; the clock is
  `libs/core/timezone.py` (`business_today()` — Tashkent, per `timezone.md`).
- **Seatbelt in code (the choke point already exists).** The code parses `[[FACTS: {"appointment_date":
  …}]]` before it commits. When the manager's INPUT contains a weekday word and the FACTS date falls
  on a DIFFERENT weekday, refuse the commit and make the brain ask — a deterministic guard that holds
  even if the brain ignores the strip. Same shape as the existing FACTS cross-check that already
  refuses a mismatch.
- **Eval:** probe 7 of the ф1 belt (`others/acceptance/conveyor-2/sweep/`) is the regression test —
  it is red today on BOTH the old and the rewritten brains, and ф6 is the phase that must turn it
  green. Re-run it before and after.
- **Why not an MCP tool:** a `resolve_date` tool adds a round-trip the model must remember to take
  and pass the phrase to correctly, and the hard part (parsing «через две недели в четверг») stays in
  code either way — so the parsing belongs in code, and its RESULT belongs in STATE, not behind a
  call the brain may skip.

**2. Style principles for the №21 rewrite (apply to EVERY brain file):**
- **Dedupe into common rules** — the Uzbek-Latin rule, output discipline, «never lose a
  medical detail» live in 2+ files today; on the literal-following Sonnet 5 two drifting
  copies of one rule are a real hazard, not cosmetics. One rule = one home (`ai/common/rules/`).
- **Calm wording** — the corpus of 122 CRITICAL/MUST/NEVER/ALWAYS markers per 994 lines is
  legacy anti-under-triggering pressure; official Claude 4.5+/Sonnet 5 guidance: these now
  OVER-trigger. Rewrite as plain imperatives with the WHY («ответ читает не-медик, поэтому…»).
- **Principles over scripts** — goal + boundaries + why (the conductor.md «right altitude»),
  never step-by-step scripts; Sonnet 5 executes scripts literally and worse.
- **Examples ONLY for output FORMAT** (3–5, as in 3-examples.md) — they illustrate shape,
  they never replace a principle.
- **Explicit scope on every rule** — Sonnet 5 does not generalize from one case to another;
  a rule meant broadly must SAY so («ко всем сообщениям, не только к файлам»).
- **Budget check** — every file stays ≤200 lines (Anthropic's number; adherence drops beyond);
  re-measure real token weight with `count_tokens` (Sonnet 5 tokenizer: same text ≈ +30%).

### 4.23. №21 brain sweep — the decisions (owner-agreed 2026-07-12)

The sweep ran per the §4.22 entry protocol (all 16 brain files read in full — 994 lines; own
audit, prior counts not trusted). Own numbers: **228 all-caps emphasis words** (block names and
acronyms excluded; NOT ×20 · ONE ×16 · ONLY ×14 · NEVER ×8 · EVERY ×7 + tail — the §4.22
brief's «122» counted only the CRITICAL/MUST/NEVER/ALWAYS tokens; both figures describe the
same corpus, this wider one is the working number) and **12 duplicate families**. Everything below is a DECISION; the brain file texts themselves are written at the
sweep phase's Execute (per the §4.22 scope note), and every session that edits a brain invokes
`dev-ai-brain` first.

**A. Phasing — the NINE-phase implementation map (owner 2026-07-12; supersedes the two-phase
split first recorded at closure).** ONE design (this file) + nine phases, each a full
Plan → Execute → Post-work cycle. NO per-phase design docs — §4.x is the single spec; a
phase's Plan reads ONLY the slices named in its row. Operating rules:
- **Task budget — hard hatch:** a phase's Plan holds ≤16 tasks (ф4 EXCEPTION, owner
  2026-07-14: up to 18 — «если будет 18 тоже сойдёт»; ф5+ keep 16). A Plan that exceeds the ceiling →
  STOP before Execute, back to the owner for a re-slice. Mandatory, not advisory.
- **Seeding chain:** each phase's Post-work seeds the NEXT phase's hand-off FROM THIS MAP
  (standard cycle); at any moment only the current phase's hand-off exists.
- **Dependencies point backward only.** Default order = the table. `capture` and `lab-enrich`
  are mutually independent — their order may swap on the owner's word.
- **Placement decisions baked into the map:** `read_case_file` + the `deliver_to_topic`
  `file_no` extension land in ф7 (messaging), NOT with the brain in ф5 — the verdict phase
  works from STATE deviations (§4.13: ~95% of evidence pointing); ф7 adds the tool plus one
  ADDITIVE brain-rules line (eval-guarded per `dev-ai-brain`). §4.18-A group mechanics —
  SPLIT (owner 2026-07-14, ф5 Design; supersedes the original «all of A in ф5»): ф5 carries
  only A1 speaker attribution + A5 silent pass (enough for the 1:1 verdict interrogation);
  A2/A3/A4 batching·FIFO·rebuild + B1/B2 are the inserted ф5а `conveyor-2-group-engine`;
  §4.18-B3/B4 + §4.18-C stay in ф9. The sweep runs FIRST because the
  doctor brain includes the shared rules as-is (§4.13) — born on the cleaned base, never
  rewritten twice.

| № | Phase | Goal (its acceptance story) | Design slices | Deps | Budget |
|---|---|---|---|---|---|
| ф1 | `conveyor-2-brain-sweep` | existing brains deduped + calm, eval-guarded | §4.22 (principles) · §4.23 B–F | — | ~12–14 |
| ф1а | `conveyor-2-brain-pack` (inserted by the owner 2026-07-13 — the ф1 residue) | brains stop lying; the Г-A belt debt closed | §4.23-H items 1·2·4·7 + ONE belt run vs ф1-after (baseline `runs/after/`) | ф1 | ~6–8 |
| ф2 | `conveyor-2-capture` | every brain conversation recorded from day one | §4.20 (brain_dialogs + the engine seam; `context.expected` stays empty until ф6) | ф1 (starts after ф1а — stages never run in parallel) | ~7–9 |
| ф3 | `conveyor-2-lab-enrich` | lab stores УЗИ conclusions/findings; panels fixed | §4.6-6/7/8 · §4.11 `blood_type_verified` · the manager-card ⚠️ УЗИ line | ф1 | ~10–12 |
| ф4 | `conveyor-2-core` | on «собрано» the girl REACHES the right doctor, fully delivered | §4.10 (all tables) · §4.5 · §4.16-C · §4.6-1..5/9/10 (incl. the 👑 replace) · §4.1-1..5 (+§4.15-5 close seatbelt) · §4.2 · §4.4-4 · §4.8-1 + the passport pin · §4.11 `sent_to_doctor` + the readers checklist · the blue 🥼 line | ф2, ф3 | ~15–16 |
| ф5 | `conveyor-2-verdict` | the doctor pronounces; verdicts recorded with motivation + evidence | §4.13 brain (minus `read_case_file`) + §4.23-G · §4.18-A1+A5 only (speaker attribution + silent pass; the rest of A → ф5а) · §4.7 · §4.16-B · §4.11 `doctor_verdict` (+§4.1-9 attributed prescriptions) · §4.3-A/B + the bare 🟢/🔴 line · the verdict pin. **SHIPPED 2026-07-14** — the phase design is deleted (its Post-work); what was built is `docs/system/apps/doctor/verdict.md`, and `git log` is the archive | ф4 | ~14 |
| ф5а | `conveyor-2-group-engine` (inserted by the owner 2026-07-14 — the §4.18-A engine is its own subsystem, too heavy for ф5, too foreign for ф9) | any partner topic handles many writers safely | §4.18-A2/A3/A4 (debounce batching · per-topic FIFO + dialog-state re-key off per-user FSM · rebuild-before-send) + §4.18-B1/B2 (message-id-verified decision recording) — retrofit on doctor AND lab dialogs | ф5 | ~6–7 |
| ф6 | `conveyor-2-plans-gates` | the manager SEES verdicts/plans; gates arm; rounds loop | §4.3-C..H · §4.4-1/2/3 · §4.16-A/D · §4.12 (+§4.15-3/4) · §4.8-2..7 · §4.1-6..8 (switch + stop renders; the brain-side donor ask itself ships in ф5's verdict rules) · §4.11 gate mapping + legacy reads · §4.22-1 ОЖИДАЕТСЯ (composes from what exists; extends as later phases add inputs) · **§4.22-1a CALENDAR strip — code-resolved dates on the producer AND normalizer prompts + the FACTS-weekday seatbelt; ф1's probe 7 is its regression test (red today, must go green here)** | ф5а | ~15–17 — FIRST hatch candidate |
| ф7 | `conveyor-2-messaging` | any party writes any party; unread = inbox items | §4.17-A (all 11; girl-less General messages follow A11 behaviour but stay DELIVER-ONLY — their §4.19 shelf lands in ф8, until then the Конвейер-1 C26 status quo holds) · §4.9 (incl. the lab per-item retrofit) · §4.11 `doctor_message` · §4.15-7 · `read_case_file` + `file_no` (§4.13 tools) | ф6 | ~14–16 |
| ф8 | `conveyor-2-triage-buttons` | bare files triaged; girl-less conversations stored | §4.17-B/C · §4.19 | ф7 | ~11–13 |
| ф9 | `conveyor-2-questions` | program questions + multi-party decisions + repeat entries | §4.14 · §4.18-B3/B4 + C · §4.15-6/8/9 | ф8 (the §4.18-C4 storage rides on the ф8 shelf) | ~13–15 |

> **ф8 re-slice note (owner-approved 2026-07-17, f8 Design).** The ф8 row above is
> executed as THREE phases — ф8а `conveyor-2-press-protocol` → ф8б `conveyor-2-file-triage`
> → ф8в `conveyor-2-lab-parity` — per the owner-approved f8 design
> (`2026-07-17-conveyor-2-triage-buttons-design.md`, §3/§3.1 R1 — ALL THREE ф8 phases
> closed 2026-07-20; the file is deleted per lifecycle, `git log` is the archive:
> design `575ddf4c`, ф8в Execute `f61a5dce..6e680e0e`), which was the ф8 phase
> spec; its §2 supersession record also retires this design's §4.17-C smart-buttons
> framework and §4.17-B's ladder/buttoned-question details (LAB PARITY protocol,
> owner 2026-07-17). ф9's dependency reads «ф8» = ф8в complete.

**B. Dedupe — one rule, one home (12 families; «→» = the decision):**
1. **Uzbek Latin — 4 drifting copies** (lab `CLAUDE.md` §Language: fullest, transliteration of
   copied content «УЗИ → UZI»; `messaging.md` one-liner; normalizer `CLAUDE.md` one-liner;
   `1-formatting.md` §7: scan-before-return procedure) → NEW **`ai/common/rules/uzbek-latin.md`**
   merging ALL details: 100% Latin + transliterate copied fragments (names, units, abbreviations)
   + scan every character before returning + explicit scope «all Uzbek output, including text
   quoted from documents». The narrow filename is deliberate — per-surface reply-language logic
   (who reads which language, `OUTPUT-LANGUAGE` directive) STAYS in each surface's `CLAUDE.md`;
   only the Latin-script mechanics move. All four copies deleted.
2. **Output discipline — 2 near-copies** (lab + normalizer `CLAUDE.md`) → the PRINCIPLE moves to
   `dialog-output.md` («your reply is exactly ONE of the types your surface declares; never
   mixed; not a single word that is not the content itself»); each `CLAUDE.md` keeps a SHORT
   enumeration of ITS OWN set — with the per-type semantics that are genuinely surface-specific
   (normalizer: the ❓ type names the disturbing HISTORY fact; lab: the fixed per-file reply is
   a separate output) — only the shared principle sentence leaves.
3. **Never add / never lose a medical detail — 5 sites**, incl. an internal duplicate
   (`1-formatting.md` §1 AND §3) → home: `dialog-output.md` gains a completeness rule — never
   add, never lose, the verbatim list (drugs, doses, frequencies, durations, test names), scope
   «any text you compose or relay». `conductor.md` step 4 keeps the reasoning-side «never invent
   a fact» — the add(reasoning)/lose(output) split is deliberate. §1+§3 merge; other sites drop.
4. **«You advise; the person decides» + the insist clause — 5 sites** → `conductor.md` step 5
   gains ONE scoped clause: «insists after your warning on HIS OWN wording or decision, within
   his authority → accept and record his version; anything blocked by a hard rule still goes
   through step 6». The scope guard is essential — without it the literalist brain could
   «accept» its way past hard rules (stale form, wrong name). Restatements in normalizer
   `CLAUDE.md` / `1-formatting.md` §6 / `5-reason-quality.md` §4 drop; the `3-examples.md`
   insist example STAYS (it shows the output format after acceptance).
5. **Ask-never-invent — 6+ restatements** → home stays `conductor.md` step 4. The normalizer's
   Knowledge-boundaries block is a DIFFERENT rule (knows only its blocks/rules, no filesystem,
   no tools) and stays; the other restatements drop.
6. **date_checks — 2 verbatim copies** → home `passport-authenticity.md`; `8-producer.md` keeps
   a one-line pointer.
7. **Internal labels — 2 long copies** → the general principle stays in `dialog-output.md`
   §Voice (widened one notch: scenario tags, flag names, internal checks — never for the
   human); the concrete SELF / REIMBURSE / PREPAY names stay ONLY in `purchase-control.md`;
   cut from `1-formatting.md` §8.
8. **Card ▸ format — 2 copies of the spec, 3 sites of the same worked example** (the format
   spec: `1-formatting.md` §8 + `7-treatment.md` §Output; the «card+passport photo + the
   accountant's transfer screenshot — to reconcile» example additionally in `purchase-control.md`
   §Talking) → the FORMAT spec's home is `1-formatting.md` §8 (today only the manager brain
   writes ▸); the worked MONEY example's home is `purchase-control.md` §Talking (its domain);
   `1-formatting.md` §8 keeps only a one-line generic illustration; `7-treatment.md` shrinks to
   «per §8 + the treatment-specific order (treatment → analyses → money)». Promoting the format
   to `common/` waits until a second surface actually writes ▸ (YAGNI).
9. **`refused:`/`error:` tone — 2 paraphrases in `8-producer.md`** → one pointer to
   `refusal-tone.md`; the domain addition (name the unblock path — «ask for a passport photo»)
   stays.
10. **Age gates — three sections in `8-producer.md`** (§Donor programs · §Program & age blocks
    · §The age wall) → ONE section «Age & program blocks»: code computes the age (passport DOB
    → anketa fallback) · donors ≤ 31 · all programs closed over 40 · STATE carries the computed
    blocks · refuse IN WORDS before any confirm · name the unblock path · never re-shop the
    send to another program. BOTH halves stay explicit: the early verbal refusal AND «the tools
    enforce the same rule on ✅ — never rely on that instead».
11. **One-message gap collection — re-taught in 4 places** → method = `conductor.md` step 3;
    marker look = `dialog-output.md`; lab `CLAUDE.md` + `8-producer.md` keep only their DOMAIN
    additions (producer's question order: program → date → the optional note LAST).
12. **«System words never in speech»** → home `dialog-output.md` §Voice; the duplicates in
    `purchase-control.md` / `1-formatting.md` §8 are covered by items 7–8.

> **Numbering note (ф1 Post-work 2026-07-13).** Items 7/8/12 above say `1-formatting.md` **§8**.
> That was its number when the decisions were taken; the sweep then deleted the old §7 (Uzbek
> output → `uzbek-latin.md`), so the ▸-format section shipped as **§7 «Manager card ▸ — one
> unified format»**. The decisions stand as written — only the number moved. Cite it by TITLE
> (which is what the brains now do, and what survives the next renumbering).

**C. Tone & structure rewrite:**
- Calm imperatives with a one-phrase WHY replace the caps («ответ читает не-медик, поэтому…»);
  CAPS remain only in block names (STATE / HISTORY / INPUT / ROLE / PLACE). Worst density
  first: normalizer `CLAUDE.md` (10 markers / 37 lines, two «## CRITICAL» headers) and
  `purchase-control.md` (5 / 69). `conductor.md`, `messaging.md`, `refusal-tone.md` are already
  calm — minimal touch.
- Normalizer `CLAUDE.md` is restructured to the `dev-ai-brain` house structure (Role /
  Knowledge boundaries / Output discipline / Language / Style) with the lab `CLAUDE.md` as the
  template; content unchanged minus the moved duplicates. It is the hottest behavioural file —
  its rewrite rides on the §D eval belt, not on eyeball review.
- Every merged or rewritten rule gets an explicit applicability line (Sonnet 5 does not
  generalize — §4.22 principle 5 applied mechanically to each file).
- Hard sequences are NOT de-scripted (they are correctness invariants, not style): the
  producer's ✅ tool order (`link_by_passport` → `send_to_lab`), the identity ladder A/B, the
  immediate `record_identity_answer` — kept step-by-step, each marked «order fixed, reason: …».
  The lab's «what arrived → what to do» branch tree keeps EVERY branch (fix-phase-calibrated:
  unreadable ≠ not-a-form ≠ non-ultrasound video) — only the wording around the branches is
  trimmed. The Friday off-by-one `<example>` stays (born from a live bug).
- Files not named in §B — `2-glossary.md`, `4-actions.md`, `6-pipeline-knowledge.md` — carry no
  duplicates: they get ONLY this §C pass (tone + explicit-scope lines), no structural change.

**D. Eval belt — the sweep's safety net (owner 2026-07-12, medium width).** No brain-eval
harness exists; the phase builds golden pairs ONLY for incident/corpus-born rules, as scripted
probes in the acceptance-toolkit style (`others/acceptance/` METHOD.md + toolkit), run TWICE:
on the OLD brains BEFORE any rewrite (the «до» snapshot) and on the rewritten ones — answers
compared. The named set (Plan may extend, never shrink): (1) Cyrillic leak into Uzbek output
incl. copied fragments; (2) unreadable ≠ not-a-form; (3) non-ultrasound video ≠ unreadable;
(4) insists → accepted within authority; (5) a hard-rule block still refuses after insisting
(conductor step-6 path); (6) age refuse-early in words before any confirm; (7) named-weekday
date resolution (the Friday case); (8) identity ladder: A auto-links, B confirms; (9) no
internal labels on manager-facing text; (10) output-discipline purity (no «Done» / greeting);
(11) the per-file lab reply stays the fixed short form; (12) medical details verbatim through
clean/translate. Everything else → the phase's normal live acceptance. Probe scripts + both
runs' outputs live under `others/acceptance/` per METHOD.md (the sweep phase opens its own
run dir there).

**E. Mechanical guards (Plan must task each):**
1. **Drift-lock inventory:** `grep -rn "ai/surfaces\|ai/common" tests/` — every test that greps
   brain text is repointed in the SAME task as the text it follows; a green-on-nothing
   drift-lock is the failure mode being prevented.
2. **Prompt-build inclusion:** the shared-rules include list (surface builders + the gitignored
   `potential-normalizer/` setup script) is enumerated manually — `uzbek-latin.md` (and any
   other new home) must be added for EVERY surface; a common rule outside the build list is a
   dead letter.
3. **Budget re-measure:** after the sweep, real token weight per surface via `count_tokens`
   (Sonnet 5 tokenizer ≈ +30% on identical text); every file ≤ 200 lines; numbers recorded in
   the hand-off. ~~Net system weight must go DOWN (duplicates are pure savings).~~
   **SUPERSEDED by the measurement — owner CLOSED it 2026-07-13.** «Duplicates are pure savings»
   was an assumption, and it is false: §4.23-C of this same design mandates a one-phrase WHY and an
   explicit applicability line on EVERY rewritten rule, and that costs more than the 12 duplicate
   families gave back. Measured at ф1's Execute (both runs, live stand): lab-operator first-turn
   prompt 13 719 → 14 596 tokens (+6.4 %), potential-normalizer 21 313 → 22 170 (+4.0 %), corpus
   994 → 1 051 lines. The per-file limit that Anthropic actually publishes is HELD with room to
   spare (max 149 ≤ 200). The three things the budget was a proxy for were checked directly and are
   all fine: money (≈ $0.003 per fresh session at Sonnet cache rates — the brain is cached), latency
   (~900 prefill tokens on a warm cache), and — the only one that could have hurt — ADHERENCE, which
   the §D belt measured: 11/12 probes before, 11/12 after, zero regressions, plus one improvement
   (probe 10: the rewritten brain catches a contradiction the old one normalized away). The weight is
   what the sweep BOUGHT: explicit scope + a WHY on every rule, which is what makes Sonnet 5 follow
   them. Do not re-open as a cost issue; a future trim is a QUALITY decision (e.g. `3-examples.md`
   carries 8 examples where §4.22 principle 4 asks for 3–5 — owner left it at 8, 2026-07-13), and any
   such trim re-runs the belt.

**F. Checked and deliberately NOT touched:**
- `ai/mcp/document-reader/CLAUDE.md` — read in full: already in the target style (calm,
  explicit scopes, observations-not-verdicts) and isolated by design (fresh session, sees one
  file, does NOT load the common dialog rules — its own «invent nothing, lose no line» is not
  a duplicate). Out of the sweep.
- The qa-assistant surface — outside the §4.22 scope.
- The English-language examples in `3-examples.md` — kept (the header declares RU/UZ
  equivalence; translating them is a behavioural change with no proven gain).
- Third-party plan steps (the corpus «treat the husband too», 752868/750742) — a §4.11 plan
  model question, not a brain-wording one; not taken into №21 (backlog candidate if the owner
  wants it).

**G. Doctor-brain weaving from the corpus (decided here; executed in the doctor-brain phase per
§4.13 — the verdict-rules file):**
1. The 26-theme reason dictionary (REPORT.md §2 + `reason_themes.json`; top: infection 24 ·
   thyroid 8 · hemoglobin 5 · uterus_scar 5) seeds the interrogation ladder's targeted
   questions and the reason vocabulary.
2. Verdict FORM knowledge from the phrasebank (§3 + `verdict_bank.md`): verdicts arrive in
   FRAGMENTS (self-reply chains 759305→759310) and as bare «Ок» / «Можна» / «Вот!»; a
   CONDITIONAL formulation («если подтвердится — нельзя», 704287) is NOT a verdict — the
   ladder continues to a final kind; «отказ навсегда» (19 corpus cases) goes into the
   motivation text — the 3-value kind model is unchanged.
3. The executability drill example is the live corpus case: «поднимать железо, возможно
   капельницами» (759305) — no drug, no dose, no term.
4. **Ukrainian INPUT (owner 2026-07-12):** the nurse (701055, 717006) and partly главврач
   (720276) write Ukrainian — the brain understands it and replies in Russian as usual; it
   never asks to switch languages and never treats Ukrainian as noise. Input-only: no
   Ukrainian output, no Ukrainian translations anywhere.

**H. ф1 Post-work — what the quality gate found (2026-07-13; the six-reviewer fan-out over the
sweep's diff). FIXED in `3663b1e4`; the rest is live and belongs to a later phase:**

*Fixed at Post-work (no owner decision needed — code-truth restorations + the guard §4.23-E2
already promised):* the «tone-only» pass had lowercased three literals that are CONTRACTS with the
code (`OUTPUT-LANGUAGE:`, `TRANSLATE TO`, `"YYYY-MM-DD"`) plus a mangled `manager'S` — restored to
what the bot emits. And the E2 guard was opt-in (`any("x.md" in c …)`), so five mutants survived the
full suite: dropping `messaging.md`+`conductor.md` from the lab-dialog tuple · dropping
`passport-authenticity.md` or `refusal-tone.md` from the analyses tuple · ADDING the passport rule to
TREATMENT · gutting any wired fragment to 0 bytes. Now pinned by EQUALITY + a content needle + a
dead-letter lock (`tests/libs/llm/engine/test_brain_corpus_integrity.py`).

*Dispositions (owner 2026-07-13): items 1 · 2 · 4 · 7 = the ф1а `conveyor-2-brain-pack` phase
(hand-off seeded, NEXT: Plan); item 3 = DONE (Г-variant-A, `06d53095`); item 5 = Конвейер-3;
item 6 = right before ф5 (pure Python, no belt).*

> **ф1а SHIPPED 2026-07-13 (Execute).** Item 1 DONE `7ccca6e0` · item 7 DONE `c3dd49d1` · item 4
> DONE `c6cc835d` · item 2 DONE `002304bd` (QA `common=(uzbek-latin.md,)`, equality-pinned; the
> engine docstring + `surfaces.md` now name the QA exception). Item 3's ⚠️ belt debt is CLOSED by the
> same run. **Belt (tag `pack`, vs the ф1-after baseline): 10 PASS · probe 7 red BY DESIGN (ф6) ·
> probe 1 NOT green — and it never was.** Re-taking both sides proved probe 1 is a pre-existing flake:
> the operator's Uzbek line carries a Cyrillic character in ≈1 of 3 runs on the ф1-after baseline just
> as on the new brains (see `runs/SUMMARY-pack-compare.md`). A rule hardening (`c81f5cf7`) removed the
> mode it aimed at (echoing the source's «(ОАК)» — 0/6 after) but the model still types «bланki» —
> the Uzbek word «blanki» in Cyrillic — mid-sentence, and prose that names that exact case verbatim
> does not stop it. **Item 8 — DONE `047611c2` (owner go in chat, 2026-07-13, same day):** a
> deterministic Latin-script guard (`apps/lab/services/uzbek_latin.py::latinize_uzbek`, pure,
> character-level, total) wired into `LabIntakeService.record()` — the one seam every stored operator
> line passes through, same CODE-overwrite pattern as `lab_source`/`duplicate_of`; `uzbek_latin_guard_
> fired` INFO with original/latinized. Live proof: probe 1 re-run ×6 on the restarted bot → **6/6
> PASS**, and the guard genuinely caught one leak mid-run (log 12:10:17 — the model wrote «bланки»,
> the trail stored «blanki»). Pinned by 7 unit tests + a service-level trail pin; suite 6272. Scope =
> `seen_description` (the proven leak site). Prompts came out lighter: lab-operator −4.6%,
> normalizer −10.0%.
>
> **ф1а CLOSED 2026-07-13 (Post-work) — the guard grew where it had to.** Fixes `08adecdf` ·
> `f3524c54` · `fcbcde3b`; suite 6281; six-reviewer fan-out + `/lint` `/test-quality` `/audit` and
> the dry gate all green. Three things the gate changed, each worth carrying into ф2+:
> — **the guard did not keep its own absolute promise.** It scanned U+0400–04FF only: of Unicode's
>   507 Cyrillic codepoints it caught 256 and LEAKED 251 (Supplement, Extended-A/B/C/D + 4 strays).
>   The shipped tests could not see it because their oracle WAS `contains_cyrillic` — a check built
>   from the subject's own notion of «Cyrillic» can only ever confirm its blind spot. A property test
>   with an INDEPENDENT oracle (`unicodedata`) went red on «Ԁ» at once. Now 507/507.
> — **the lossy path is now loud.** An unmapped codepoint is DELETED (mangling a word) yet logged
>   exactly like a clean fix → new `uzbek_latin_guard_dropped_char` WARNING.
> — **the second seam is closed (owner go in chat).** The module moved to `libs/core/uzbek_latin.py`
>   (`libs/` → `apps/` is a forbidden import, so a shared home is the ONLY way to have one guard) and
>   `libs/flows/brain_dialog.py` now guards the dialog's `body` + `[[TOAST:]]` whenever the turn's
>   resolved OUTPUT-LANGUAGE is `uz` — the lab reads that text. `[[FACTS:]]` is deliberately NOT
>   guarded (machine JSON, DB-cross-checked, carries the girl's Russian name), and a `ru` turn is
>   never touched; both pinned by tests. Seam API = `guard_uzbek_latin(text, **log_fields)`, dry card
>   `libs.core.uzbek_latin`. **Still prose-only: the QA assistant** (no `brain_dialog` seam) — named
>   honestly in `surfaces.md` instead of the old «a manager working in Uzbek never gets a Cyrillic
>   character», which was false everywhere except the one guarded field.
1. **The normalizer brain tells the producer surface it has no tools.** `CLAUDE.md` §Knowledge
   boundaries: «do not reach for tools — you have none here». Proven on the assembled prompt: the
   SAME 46k-char system prompt carries `8-producer.md`'s orders to call `read_file` /
   `search_identity` / `link_by_passport` / `send_to_lab`. `tools=""` means «no SDK built-ins»; the
   MCP tools ARE gated to `MANAGER_ANALYSES`. Belt probe 8 + live T14 passed, so nothing is broken
   today — the sentence is simply false, and it is the highest-priority file in the assembly.
   Same family: the surface declares «exactly one of three things» and omits the CONFIRM, which the
   producer flow requires on every dispatch.
2. **QA-assistant writes Uzbek with no script rule** (out of ф1 scope by §4.23-F). It builds its
   manager directly (`apps/qa/providers/qa_provider.py`), bypassing `SurfaceConfig`, so `common=()`
   — the claim «every surface that writes Uzbek includes `uzbek-latin.md`» (repeated in the code
   comment, the spec and a test comment) is false there.
3. ~~**`4-actions.md` routes three ACTIONs to `treatment.md` §1/§2/§3**~~ — **DONE 2026-07-13 as
   part of Г-variant-A** (owner «делай вариант А»): ALL 39 filename citations in 12 brain files
   rewritten to «Title» form (§Activate / §Manage for the three treatment routes); two corpus
   locks shipped in `tests/libs/llm/engine/test_brain_corpus_integrity.py` — no `*.md` name in any
   loadable brain file (supersedes the one-name pin) + every cited «Title» resolves to a real
   heading (mutation-proven; its first live catch was the rewrite's own typo). Prompt weight
   +0.4%. ⚠️ Behaviour NOT re-verified — the belt runs once over THIS WHOLE PACK when launched.
4. **A 13th duplicate family the §4.23-B map missed:** the ❓/⚠️/💬 semantics are defined in FULL in
   both `conductor.md` step 3 and `dialog-output.md` §The question markers (which even points back
   at conductor and then restates it). Smaller residues inside `dialog-output.md`: the label-bold
   rule stated 3×, the never-mid-text law 2×, and the confirm's «write in the sender's language» vs
   TOAST's «in the OUTPUT-LANGUAGE» — the same rule in two vocabularies.
5. **`purchase-control.md` still reaches no model** (0 include sites, deliberate until Конвейер-3) —
   but `7-treatment.md` §Money points AT it in a prompt that ships today, so the model is told to
   follow money logic it was never shown. The two clauses T9 cut from the loaded files live in
   `purchase-control.md` and return when it is wired; the dangling POINTER is what is live now.
6. **Wiring hygiene (rejected as scope creep here, worth a phase's own decision):** the fragment
   list is 4 hand-copied tuples of raw `str` paths; a `CommonRule` StrEnum + a builder that owns
   the mandatory fragment would make the 5th surface (`DOCTOR_OPERATOR`, ф5) free. The
   dead-letter/equality locks now make the current shape SAFE, so this is ergonomics, not risk.
7. **List-threshold contradiction inside the normalizer brain** (2026-07-13, found by 2 of 6
   zero-context reviewers in the gate-wording micro-test): `CLAUDE.md` §Style «Numbered lists only
   for 3+ independent items» vs `1-formatting.md` §2 «2+ independent actions … → a numbered list».
   One threshold, one home (`1-formatting.md` §2 is the fuller rule); `CLAUDE.md` §Style drops its
   number. Same belt run as the rest of this pack.

## 5. Grill results

Run 2026-07-12 (pre-mortem ≥5 causes · red-team · inversion · prerequisite feasibility).

**Pre-mortem («3 months later it failed — why?») — causes + dispositions:**
1. **Doctors don't feed the interrogation ladder** (write «Ок», voice, rants — corpus-proven
   style) → verdicts unrecorded, girls pile at 🥼. Mitigations already designed: one-tap kind
   buttons (§4.7-1), depth-scaled ladder (approve = one light ❓, §4.7-3), repeat-«можно» exempt
   from motivation (§4.18-C3a), voice transcribed to text (§4.17-A10), free-text fallback,
   главврач override (§4.16-B5), the stuck counter visible to the manager (§4.2). Residual
   ACCEPTED + a mandatory live-acceptance scene «неразговорчивый врач» (METHOD.md).
2. **Fragmented multi-message verdicts** (self-reply chains over minutes, 759305→759310) — the
   brain interrogates after the first fragment, irritating the doctor. Mitigations: batching
   (§4.18-A2), rebuild-before-send + stale-confirm retirement (§4.18-A4), a later verdict
   supersedes (§4.16-B5). Residual ACCEPTED + acceptance scene with a real corpus chain.
3. **File-number instability** (red-team catch) — if the STATE file list is a positional index,
   a new file arriving mid-dialog shifts numbers and «файл 3» binds to the WRONG file across
   `read_case_file` / `deliver file_no` / evidence recording. MITIGATED NOW — Plan constraint:
   file numbers are per-case append-only ordinals FROZEN at capture; one numbering shared by the
   STATE list and every tool; never re-sorted.
4. **Restart eats a group burst** (red-team catch) — the §4.18-A2 debounce buffer + per-topic
   FIFO must live in Redis (the repo state rule), never in process memory; an in-memory buffer
   silently drops doctor messages on deploy. MITIGATED NOW — Plan constraint.
5. **A delivery path forgets the deliveries map** (§4.17-A5) — swipe-reply resolution and
   «document rides with the question» silently die; the corpus «не её анализы» error class
   returns. MITIGATED NOW — Plan constraint: the map write lives INSIDE the single topic-post
   seam (one choke point); a drift-lock enumerates every sender.
6. **The 12 h sweep kills a live topic** when an open question was not marked open — bounded by
   the 1:1 rebuild (§4.6-2); the typed open/answered status is written by CODE at ask delivery
   (§4.17-A7), not by brain judgment. Residual ACCEPTED (rebuild heals, nothing is lost).
7. **Calm-tone under-trigger in the brain sweep** — mitigated by the §4.23-D eval belt («до»
   snapshot + 12 named probes) and by the sweep being an isolated FIRST phase (cheap rollback).
8. **Deploy-day repaint of ~6 legacy cure-first girls** (§4.16-A) — ACCEPTED deviation from
   §1(e), owner-approved 2026-07-11; colour+toast only.

**Inversion — the failure-guaranteeing moves are all absent:** no pings to managers (the single
owner-approved girl-less DM exception, §4.19-1); no stored gate/round state (everything
fold-computed, §4.11/§4.12); no brain-attributed rights (actor id verified in code,
§4.16-B3/§4.18-B1); no verdict without motivation+evidence (code invariant §4.16-B1).

**Prerequisite feasibility — every load-bearing external bet was spiked DURING design:** PDF+mp4
document-album live probe (§4.6-5) · topic icon sticker set fetched live (§4.6-4) · Bot API
no-age-limit replies verified (§4.8-3) · voice transcription cost measured $0.037/8 files
(§4.17-A10) · Gemini vision + GCS already in prod (Конвейер-1). Owner-side setup (two groups,
registry rows, doctor onboarding) mirrors the proven lab rollout.

## 6. Self-review

Passed 2026-07-12: **contradictions** — №24-fold consistency pass (`716a34a4`) + §4.22↔§4.23
cross-check (principles vs decisions — consistent); **duplication** — §4.23 references earlier
sections, never restates them; **ambiguity** — §4.23 re-read as a zero-context session: 4 gaps
found and fixed BEFORE its commit (B2 «one line» → short enumeration with per-type semantics;
B8 third example site; blanket fate for `2-glossary`/`4-actions`/`6-pipeline-knowledge`; §D
artefact location); **completeness** — every §3 item ✅ with its §4.x section; **scope** — split
into implementation phases (§4.23-A); **unproven assumptions** — promoted to §5 (three became
Plan constraints). Language: English throughout with verbatim RU UI strings per the header rule.

## 7. Out of scope

- Fluorography — removed entirely: no dispatch precondition (owner 2026-07-09) AND its slots
  are deleted from the lab panels (§4.6 item 7). It exists nowhere in the conveyor.
- Treatment EXECUTION (purchase control, closing gate) — Конвейер-3; this phase only lays the
  attributed prescription records.
- Output-format standardization beyond `dialog-output.md` (a unified render style table / any
  repaint of existing screens) — REJECTED by the owner 2026-07-12 («вообще ничего не делай»);
  do not re-propose. §4.23-B8 (▸-format home stays `1-formatting.md` §8) is the final word.

## New components/concepts

> ✅ **Catalog re-probe done (2026-07-12, owner-ordered dedicated session; recorded on the
> owner's «применяй»):** the SAME query re-run on the matured post-dry-3-fix catalog (1908
> symbols, `@dataclass` methods now visible). Diff vs the report below: raw symbol matches
> 575 → 1011 · features 41 → 40 · duplicate families 34 → 34 (same set, instruction stands);
> the top similar-symbols list is IDENTICAL. **All three «build new» verdicts STAND:**
> `read_case_file` — only name-shape `*Reader` protocol matches (`libs/repositories/
> protocols.py`), no functional twin; `brain_dialogs` — nearest is `LlmUsageRecorder.record`
> (`libs/llm/usage.py:19`) which records usage/cost numbers at the engine seam, not dialog
> content — wrong-abstraction to merge, but that SEAM is the placement precedent ф2's writer
> mirrors; the deliveries map — neighbours are the already-reused `GroupSender` methods +
> `MediaAttachment`, no conversation-registry twin. Each phase's Plan still re-probes its own
> slices per `dev-plan` (standing rule).

Reuse probe run 2026-07-12 — `uv run python -m tooling.dry.probe.reuse_probe "doctor case
tables case snapshot, verdict kind button flow record_response, read_case_file stored file
reader tool, deliver_to_topic file_no attachment, brain_dialogs dialog capture table,
conversation registry deliveries map message envelope, girl-less shelf storage,
doctor-operator brain surface builder, lab file triage glance classifier, smart buttons
closed action registry"`. Report (condensed; 575 raw symbol matches, 41 feature matches,
34 duplicate families):
- **Similar symbols (top):** `styled_button` / `libs.telegram.colored_button` (the §4.7 green
  verdict buttons — REUSED, not rebuilt) · `edit_message` / `edit_keyboard`
  (`libs/telegram/edit_message.py` — the §4.7 keyboard-only state swaps — REUSED) ·
  `LabBindingConfig` (`libs/core/config.py:33` — the env-config shape the §4.10 DB registry
  deliberately REPLACES for doctors) · `FlowStepAction` (`libs/flows/` — manager-side only,
  not a doctor-side neighbour).
- **Similar features:** `docs/system/apps/lab/general-board.md` (the lab board twin — the §4.6
  «Заключения» board is the SAME mechanism extended) · the logging-events registries (doctor
  events extend the same registry pattern).
- **Duplicate families in area:** 34 pre-existing families (potential handler/render bodies —
  track_b/track_d flows, sub-card renders). None is created by this design; the doctor
  handlers/renders at Plan MUST NOT add new instances to these families — re-run the probe at
  Plan and route around the listed extraction moments.
Feed into the verdict: confirms §2 **`Reuse verdict:` EXTEND existing components** — no new
frameworks; genuinely new narrow pieces only where the probe shows no neighbour
(`read_case_file`, `brain_dialogs`, the deliveries map).

**Reuse anchors surfaced by the matured catalog (re-probe 2026-07-12)** — `@dataclass` members
the blind catalog could not see; the named phase's Plan cites them instead of building anew:
- `ToolSignals` (`libs/llm/mcp/registry.py:37`) — the existing code-set delivery-truth
  side-channel from a tool: ф5 verdict tools + ф7 `read_case_file` reuse it, no new channel.
- `MediaAttachment` (`libs/llm/engine/claude_process_manager.py:65`) — the existing
  file→model streaming-input envelope: ф7 `read_case_file` returns file content through it.
- `FlowPrompts.brain_*` (`libs/templates/flows.py:79–110`) — the existing brain-dialog
  banner/prompt set (entry prompt · could-not-process · saved-screen-stale): candidate for the
  ф5/ф7 dialog fallbacks before any new template is written.
