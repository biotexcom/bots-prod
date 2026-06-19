# Design — Lab system (unified): medical conduit + Потенциальные wiring

> **PROVENANCE.** This document MERGES and SUPERSEDES the two prior lab designs:
> - `docs/plans/2026-06-15-lab-conduit-design.md` — the **lab side** (`lab/` project: board,
>   topics, validation, Q&A mechanics, language, infra).
> - `docs/plans/2026-06-17-potential-lab-wiring-design.md` — the **Потенциальные side** (D1–D8:
>   producer flow, passport vision, receive states, Q&A, edge cases).
>
> Both are folded in here without losing detail; the shared cross-project contract (`libs/lab_link`
> + shared `libs/` components + the no-pings/passive principle) — stated in both originals — is
> consolidated ONCE in §2. **Both original files have been DELETED (2026-06-18) now that this is the
> single source** for the whole lab system; their history remains in `git log`.
>
> **STATUS: living design.** The manager-facing analyses flow (Потенциальные D1–D8) and the lab-side
> mechanics (LAB1/LAB2) are DESIGNED. The medical-track extension — **🥼 doctor-1 conduit, «Другое»
> tied to the doctor-1 verdict, and 🥼🥼 doctor-2 / donor routing** — is **NOT yet designed** (§12);
> it will be brainstormed screen-by-screen in a follow-up session, reusing the same engine.

## 0. TL;DR / orientation

The **lab system** is a Telegram **forum-topic conduit** that connects a Потенциальные manager to a
partner lab without either side leaving its own surface:

- **Manager side (Потенциальные):** from a candidate's card the manager sends the girl to analyses
  (🧪 stage = the producer). He drops a **passport photo** (read by Opus vision), confirms, optionally
  writes a message to the lab, picks a date → a **lab board card** is born. He never enters the lab
  group; he sees results **passively** on his card whenever HE opens it.
- **Lab side (`lab/` project):** a card appears on the lab's dedicated **board topic** (`🧪 Анализы`).
  The lab confirms `Пришла`/`Не пришла`, opens a **per-send forum topic**, drops result files (PDF /
  photo / video). Files never transit our server — they move by Telegram `file_id`. **Opus 4.8
  vision** reads each file directly (NO Textract, NO conversion), extracts which analysis · ФИО ·
  date · values + deviation flags → JSONB. A checklist fills; full panel → 🟢 «collected».
- **The wire:** lab milestones are written into the Потенциальные event store (`candidate_events`) as
  normal events via a **ports contract in `libs/lab_link`** — never a Telegram ping. The 🧪 fold
  recomputes; the manager's card + list update silently.
- **Topics are ephemeral** (deleted 24 h after collected / on no-show) and rebuilt 1:1 from the DB on
  demand by `file_id`. **DB is the single source of truth.**

**Already designed:** the manager analyses flow (D1–D8) + the lab board/topics/validation/Q&A. **Not
yet designed:** extending the same conduit to the **1st doctor**, the **«Другое»** path, and the
**2nd doctor / donor** routing (§12).

## 1. Locked givens (cross-project — carried as facts, not re-decided)

- **No cross-project imports.** `potential/` MUST NOT import `lab/` and vice-versa (monorepo rule +
  drift-lock grep). The connection lives in `libs/` or the shared DB/event-store ONLY.
- **The 🧪 stage on the card is the producer.** Sending a girl to analyses from the card replaces
  LAB1's temporary `/lab_test`: the manager drops a passport photo → we keep its `file_id` → a lab
  board card is born.
- **Lab milestones drive the 🧪 stage** (came / collected / no-show) through the cross-project
  contract — a DB state change, never a ping.
- **No pings / fully passive.** Nothing is ever pushed to the manager as a Telegram notification.
  Every lab→manager signal is a silent state change the manager sees only when HE opens the card.
  Managers sit in the lab group as **read-only observers** (`TopicGroupGuard`). Owner re-confirmed
  2026-06-17: **no notifications to anyone, at all.**
- **Lab surface is UZBEK** (incl. analysis names); every lab string is an `_t(ru, uz)` pair with the
  RU side canonical (Opus match key + analytics) and the UZ side shown to the lab — **no UZ→RU
  runtime translation ever needed** in reports.
- **Files not persisted by the bot**, except a transient local download to feed Opus. Storage =
  Telegram `file_id` only (NOT Google Cloud Storage). The 179 MB ultrasound video moves ONLY by
  `file_id`.
- **Smart validation is a SEPARATE module**, not the Потенциальные text normalizer. Opus 4.8 is the
  PRIMARY (and only) recogniser+extractor — **no manual slot picker**; AI-down → file accepted +
  queued + auto-retried.
- **Button invariant (every confirmation screen on the manager side).** EXACTLY the three normalizer
  buttons, never custom labels: `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`
  (`✅ Tasdiqlayman` / `✏️ Tuzatish` / `◀ Bekor qilish`). Only the BEHAVIOUR behind each button
  changes per screen; the labels are constant. `✏️ Исправить` always behaves like the normalizer's
  edit (buttons disappear, card text stays, the manager acts).
- **Deviations are shown to the MANAGER only** (from the lab JSONB); the lab never sees them.
- **Q&A — text normalized, media passthrough (FINAL, §5).** Manager question → UZ for the lab;
  lab answer → the manager's language; media (photo/video/file) passes through verbatim by `file_id`.
- **Depends on LAB1 + LAB2 (not built yet).** This design fixes the *contract* the lab must fulfil;
  LAB1/LAB2 build the lab side that produces those events.

## 2. Cross-project architecture & shared contract (the engineer's call; consolidated)

The owner delegated the technical contract to the engineer. Working approach (revisable): **ports in
`libs/`, wired by Dishka; lab→potential is a DB state change, never a ping.**

### 2.1. `libs/lab_link/` ports (the only thing both projects share)

A new `libs/lab_link/` package holds the **ports (Protocols)**. Each project implements/consumes via
its own Dishka provider; neither imports the other.

- **Potential → Lab (producer):** a `LabDispatcher` port (defined in libs, implemented by `lab/`,
  injected into the potential 🧪 handler) — "open a lab send for this candidate + passport `file_id`
  + program panel + date".
- **Lab → Potential (milestones):** a `CandidateLabSink` port (defined in libs, implemented by
  `potential/`, injected into `lab/`). On a milestone the lab calls it; potential's adapter writes a
  normal `candidate_events` row, so the 🧪 fold/list/render stay 100% event-sourced and unchanged.
- **Rejected alternative — pull at render** (potential reads live lab status when building the card):
  breaks the event-sourced 🧪 fold and N+1s the list (every hot/warm row would need a per-contact lab
  read). Push keeps the list cheap.
- The candidate↔send linkage store, exact event mapping, and exact port signatures are finalized at
  Plan/Execute (most built lab-side, reused by Потенциальные).

### 2.2. Shared `libs/` components (built at the lab phase, reused by both sides)

Code used by two projects MUST live in `libs/` (the only DRY-correct home). These are built once,
lab-side, and reused by Потенциальные verbatim:

- **Vision service (passport + forms)** — a NEW shared service that reads an image/PDF with Opus and
  returns structured fields. The passport variant returns ФИО / DOB / passport number / doc type; the
  lab-form variant returns analysis · ФИО · date · values + deviation flags. Defensive JSON parse
  (strip ```json fences + `json.loads` + one retry). The passport recognition uses its OWN vision
  brain (prompt), NOT the medical-note text normalizer.
- **Q&A composer** — compose text+media → normalize/translate the text → confirm/edit/cancel → send
  by `file_id`. Used by BOTH the manager's `✍️ Написать` and the lab's `Ответить` (§5).
- **Passport + status-caption renderer** — the "passport photo + 5-state status caption + N/M counter"
  block, so the lab topic AND the manager-side card mirror render it identically (one source).
- **Topic rebuild-by-`file_id`** — rebuild a whole topic from stored events + `file_id`s, never from
  kept static messages.
- **`TopicGroupGuard`** (§3.12) — generic forum-topic access+content guard in `libs/`.

### 2.3. The no-pings / passive principle (why the wire is a DB write)

Every lab→manager signal is a silent `candidate_events` write. The manager is NEVER notified; he sees
the new state only when he opens the card/list himself. The lab group is muted/background for the
read-only observer managers. This is a hard invariant, not a default — it shapes the whole contract
(push-as-event, not push-as-message).

### 2.4. Current state (code map — what already exists vs what's new)

- Potential pipeline is event-sourced: `candidate_events` (append-only) → `fold` → per-track states →
  card. Track B already models 🧪 Analyses / 🥼 Doctor1 / 🤒 Treatment / 🥼🥼 Doctor2 as **dates +
  verdicts only** — it does NOT collect or route files. The lab system adds the physical file pipeline
  that today happens outside the bot (the manual lab group).
- Potential does NOT receive photos/documents yet, and the bot does NOT create forum topics yet
  (`message_thread_id` is only read, never created). Both are new.
- `program_type` (surrogate / surrogate_donor / donor) is already persisted on the contact.
- Monorepo rule: no cross-project imports — `lab/` must not import `potential/` and vice-versa; coupling
  goes through `libs/` or the shared DB/event-store.

---

# LAB SIDE (`lab/` project) — from 2026-06-15

New top-level monorepo project `lab/`. A standalone mechanism that pushes a candidate's analyses
request into a partner lab's Telegram forum group, collects the result files there, validates the
panel is complete, and stores everything (event log + JSONB snapshot) for later analytics.

## 3.1. Actor split & access

- The **manager** operates the Потенциальные card (§4). Inside the lab group, only a **whitelisted lab
  employee** acts — modeled as a NEW manager role **`laboratory`** in the existing managers table
  (enrolled manually: owner gives the telegram id → a `laboratory` row scoped to a lab; deactivated
  via `is_active` like any manager).
- Access is enforced by a NEW generic `libs` middleware **`TopicGroupGuard`** (§3.12): a button press
  by a non-`laboratory` user → disappearing toast «🔴 У вас нет доступа»; any text in the board topic
  → deleted + a self-deleting hint — EXCEPT a `laboratory` answering a general question (allowed, §5).
- **ALL active managers are added to the lab group as read-only observers** (обзвон managers just
  watch). They never type or press lab buttons — the guard deletes their text and denies their button
  presses; all their interaction is bot-mediated via Потенциальные.
- **Roles:** add `LABORATORY = "laboratory"` to `ManagerRole` (`OWNER`/`MANAGER`/`TRAINEE`/`ACCOUNTANT`
  exist). **Enrollment is a hard prerequisite:** the owner must enrol ≥1 `laboratory` user BEFORE
  anyone can press anything — otherwise all buttons deny and cards just sit.

## 3.2. Board (one card per send)

The board is a **dedicated permanent topic** named `🧪 Анализы`, General hidden (§3.4). Its
`message_thread_id` is stored as a config constant; the bot NEVER deletes it (only per-send personal
topics are ephemeral). General is hidden once via `hideGeneralForumTopic`.

**Pinned header** (posted once at setup, then `pinChatMessage`; lab surface = Uzbek, RU kept in the
`_t` pair for analytics). Bold = the title + «Как работать:» (+ the «❓ Вопросы…» line added in the
Q&A phase); italic = the sub-notes; program icons verbatim from Potential (`render/list_view.py`):
🤰 surrogate · 🤰🥚 surrogate+donor · 🥚 donor. `parse_mode=HTML`. The **❓ Вопросы block is added by
the bot in the Q&A phase** (it `editMessageText`-s the pinned header) — in LAB1 the header ships
WITHOUT it (the `Ответить` button doesn't exist yet).

```
**🧪 Анализы — доска заявок**

На каждую девушку, направленную на анализы, здесь появляется
карточка с фото паспорта. Работайте кнопками под карточкой.

**Как работать:**
1️⃣ Девушка пришла? → ✅ Пришла или ❌ Не пришла (спросим подтверждение).
2️⃣ 📋 Список — какие анализы нужны именно ей (с галочками: что уже сдано).
3️⃣ 📂 Топик — откроется её личная тема. В теме:
    • 📎 Загрузить — включить приём, и скидывайте файлы (фото, PDF, видео УЗИ).
      ⏹ Остановить — выключить приём.
    • бот сам прочитает каждый файл, поймёт что за анализ (даже если в одном
      файле несколько; имя файла не важно), поставит ✅ в списке и ответит под файлом.
    • что не так — подскажет (старый бланк / чужое имя / не результат).
4️⃣ Когда собрано всё → 🟢 Собрано.

⏳ Если бот занят — файл всё равно примется и распознается чуть позже, ничего не теряется.

[Q&A phase →] **❓ Вопросы от менеджера: жмите Ответить и пришлите ответ —**
[Q&A phase →] _текст, фото, видео, что угодно._

Программы: 🤰 суррогат · 🤰🥚 суррогат+донор · 🥚 донор
_набор анализов у каждой свой, смотрите 📋 Список в карточке._
```
_(The fence is an RU dev-reference; the lab is shown the UZ rendering — the `uz` side of the header
`_t(ru, uz)` pair. Verbatim UZ authored at the spec-sync FINAL task.)_

**Card** = a **passport photo** message (identity is read off the passport — no name/age text in the
caption) + a short status caption + inline buttons. The bot edits the caption in place as status
changes. A re-send produces a brand-new card. Every caption opens with the **program icon** (🤰 /
🤰🥚 / 🥚 — icon only, no word). **Buttons are blue by default** (`styled_button(style="primary")`);
**no red anywhere**, the confirm yes/no is blue. The **ONLY two green exceptions** (both mean
"active/done"): `📋 Список` turns green when everything is collected, and `⏹ Остановить` is green
while receiving is ON. Captions are plain text. On-screen analysis names may be shortened; full names
live in §3.5.

The `N/M` counter (M = panel size, e.g. 28 for surrogate) and the 🟡/🟢 status come from collection
progress → **LAB2**; in LAB1 the board reaches "Пришла" + an open topic.

```
1. Ждём
   [passport]  🤰 · 📅 12 июня · ⏳ Ждём
   [📋 Список]
   [✅ Пришла]   [❌ Не пришла]

2. Пришла · ждём результаты
   [passport]  🤰 · ✅ Пришла · 12 июня · ждём результаты
   [📋 Список]   [📂 Топик]

3. Собираем
   [passport]  🤰 · 🟡 Собираем · 16/28
   [📋 Список]   [📂 Топик]

4. Собрано
   [passport]  🤰 · 🟢 Собрано · 28/28
   [📋 Список]   [📂 Топик]

   Не пришла
   [passport]  🤰 · ❌ Не пришла · 12 июня
   [📂 Топик]   ← ONLY if a topic already existed (rebuild history); else NO buttons
```

**Button behaviour:**
- **`[📋 Список]`** — toggle (`📋 Список` ↔ `📋 Скрыть`), identical on board card AND inside the topic:
  edits the caption to reveal/hide the program's panel as a **progress checklist** — an uploaded item
  gets a leading `✅`/🟢, a not-yet item is **plain text** (no `⬜` boxes). Blue while collecting, GREEN
  only when everything is collected. Surrogate = the 28 items (§3.5); ~880 chars fits the 1024 caption
  limit — if a panel grows past it, switch `📋 Список` to a separate message.
- **`[✅ Пришла]` / `[❌ Не пришла]`** — ALWAYS confirm. On press only the button row swaps (same card,
  no new message) to a distinct yes/no — all blue; the caption is untouched:
  - `[✅ Пришла]` → `[✅ Да, пришла]` `[◀ Нет]`
  - `[❌ Не пришла]` → `[❌ Да, не пришла]` `[◀ Нет]`
  - during confirm there is no `📋` button; `[◀ Нет]` restores the action buttons.
- **`[✅ Да, пришла]`** → state 2 "Пришла · ждём результаты". **`[❌ Да, не пришла]`** → terminal "Не
  пришла" card: `🤰 · ❌ Не пришла · <appointment date>`; records a no-show event; the per-send topic is
  deleted. Buttons: `[📂 Топик]` ONLY if a topic was already created; otherwise no buttons. A later
  visit is a brand-new card — the no-show card is never revived.
- **`[📂 Топик]`** — the single board entry button across "Пришла"/"Собираем"/"Собрано" (and no-show
  with a prior topic). Topic alive → jump in; topic deleted (24 h sweep / no-show) → rebuild it from
  the DB 1:1 (passport, Q&A, files by `file_id`, checklist) as if never deleted, then jump. Idempotent:
  one user's double-click absorbed by `ThrottleMiddleware`; two users racing to first-create serialized
  by a **Redis lock**. The upload button `📎 Загрузить` lives INSIDE the topic (§3.3).

## 3.3. Personal topic — PER SEND (not per girl)

Each analyses dispatch = its OWN topic. The same girl directed again gets a NEW topic. Created on the
first `📂 Топик` press OR the first candidate-specific question (§5) — whichever comes first.

**Topic title** = `<status circle> 🤰 <full ФИО> <round marker>`:
- status circle (LAB2): 🟠 not arrived → 🟡 collecting → 🟢 collected. In LAB1 no circle.
- program icon + Фамилия Имя Отчество (full ФИО; Фамилия Имя if no patronymic).
- **round marker** to tell apart two concurrent rounds — a short date, space-separated, no dot:
  `🤰 Рахмонова Озода 12 июн`.
- Title is plain text (topic titles can't be formatted); the icon bubble is a colour (or the 🤰 custom
  emoji if present in `getForumTopicIconStickers`).

**On creation** the bot posts the passport photo and **pins it** (`pinChatMessage`) as the topic
anchor; its caption mirrors the board card 1:1 + buttons `📋 Список` and a single `📎 Загрузить файлы`:
- before arrival (topic created via a question): `🤰 · 📅 12 июня · ⏳ Ждём`, `📎` is red → tapping shows
  toast «🔴 Девушка ещё не пришла» (upload blocked).
- after arrival: `🤰 · ✅ Пришла · 12 июня · ждём результаты`, `📎 Загрузить` is the blue/green
  receiving toggle (§3.6).
The topic header and board card stay status-synced.

**LAB1 builds only:** create topic, post+pin passport with the board-mirrored caption + `📋 Список` +
the red/blue·green `📎` toggle, navigate. The actual intake / validation / checklist = LAB2 (§3.6).

## 3.4. Topic lifecycle (ephemeral; DB is source of truth)

- **Source of truth = DB** (JSONB snapshot: every slot + `file_id` + who + when + Q&A). The Telegram
  topic is a disposable rendering; `📂 Топик` rebuilds it 1:1 at any time.
- **Created** on first `📂 Топик` press OR first candidate-specific question.
- **Lives** until the round is **collected**, then **deleted 24 h after "collected"**. An abandoned
  incomplete collection stays open indefinitely (auto-delete fires only after "collected").
- **`❌ Не пришла` deletes the topic immediately.** If a topic existed (a question built one), the
  no-show card keeps `📂 Топик` so history can be rebuilt.
- **Only the bot deletes topics.** The 24 h timer lives in **Redis** (survives restart) + a periodic
  sweep deletes due topics and cleans Redis.
- **`📂 Топик` rebuild** re-posts each file by `file_id` (valid even after deletion). A stale `file_id`
  → "файл недоступен" placeholder + log; never crashes the rebuild.
- **"Collected" (🟢) is sticky.** A lab member can delete only THEIR OWN message, but the bot captured
  the `file_id` on arrival, so the slot stays filled. No 🟢→🟡 rollback. "Replacing" a file = uploading
  a NEW file into that slot.
- **Board lives in a dedicated PERMANENT topic; General is hidden** (§3.2). Primary protection =
  permissions: `can_manage_topics` granted ONLY to the bot; lab employees are regular members. Safety
  net: if the board topic is deleted (only the group owner can), the next post catches "thread not
  found", auto-recreates the board + updates the stored id AND alerts the error topic.
- **Per-card cleanup = delete-only, deferred.** Telegram has no per-message hide/collapse — only delete
  (the admin bot can delete its own messages anytime, no 48 h limit). Hiding COMPLETED cards on the
  board is **deferred to the wiring phase**, when the candidate card becomes the entry point instead of
  the board message.
- **Post-collected upload re-arms the timer** (adding/replacing a file after 🟢 resets the "collected"
  timestamp → the 24 h delete restarts).

## 3.5. The three panels (owner-given 2026-06-16; seed data, editable)

**Language (decided 2026-06-17):** each panel item is stored as an `_t(ru, uz)` pair — the **`ru` side
is canonical** (matches Opus's RU extraction + analytics), the **`uz` side is the lab's display label**.
NO UZ→RU runtime translation ever needed. UZ column authored at spec-sync (medical terms, UZ-speaker
reviewed).

**🤰 Surrogate — 28 items:**
```
1.  Общий анализ крови (ОАК+СОЭ)
2.  Общий анализ мочи
3.  Цитология ПАП тест
4.  Toxoplasma Gondii IgG
5.  Toxoplasma Gondii IgM
6.  Rubella IgG
7.  Cytomegalovirus IgG
8.  Cytomegalovirus IgM
9.  Пролактин
10. Т4 Свободный
11. ТТГ
12. Коагулограмма
13. Группа крови
14. Глюкоза натощак
15. Индекс инсулинорезистентности (HOMA-IR) (глюкоза, инсулин и расчётный индекс)
16. Экспресс тесты (рв.вич.геп б.с)
17. Тесты методом ИФА (вич.геп б.с)
18. Антитела к возбудителю сифилиса (anti-Treponema Pallidum) IgG
19. УЗИ малого таза
20. УЗД Брюшная полость (ПЧН, ЖП, ПЖЖ, СЛЗНК)
21. УЗД почек и мочевого пузыря
22. УЗД Щитовидной железы
23. УЗИ молочных желез
24. Гонококк (Neisseria gonorrhoeae) ПЦР
25. Уреаплазма (Ureaplasma spp.) (качественный ПЦР)
26. Трихомониаз (Trichomonas vaginalis) (ПЦР качеств.)
27. Микоплазма (Mycoplasma genitalium) (качественный ПЦР)
28. Хламидия (Chlamydia trachomatis) (ПЦР качеств.)
```

**🤰🥚 Surrogate + donor — the 28 above + 1:** `29. АМГ (антимюллеров гормон)`.

**🥚 Donor only — 10 items** (owner removed karyotype + fluorography; source was Ukrainian, kept RU,
editable):
```
1.  АМГ (оценка запаса яйцеклеток)
2.  УЗИ малого таза (подсчёт антральных фолликулов)
3.  Общий анализ крови
4.  Группа крови и резус-фактор
5.  ВИЧ
6.  Гепатит B
7.  Гепатит C
8.  Сифилис
9.  Мазки на инфекции
10. УЗИ молочных желез
```
(Donor eligibility — age 18–30, BMI, no chronic/genetic disease, own healthy child — are requirements,
NOT uploadable slots.) The УЗИ items may arrive as a video (one slot, by `file_id`). All names are
editable config.

## 3.6. File validation & intake (LAB2 — the core of the topic)

**ONE upload button** inside the topic — `📎 Загрузить` — accepting EVERYTHING (PDF, photo, video;
code routes video → УЗИ slot, papers → Opus vision). It is a **toggle = a per-round Redis flag (NOT an
FSM)**:
- `📎 Загрузить` (blue, OFF) → tap → receiving ON; button becomes `⏹ Остановить` (green) → tap → OFF.
- **Auto-off** when everything is collected (🟢).
- A file dropped while receiving is OFF → the standard content-filter default (delete + self-deleting
  hint «👆 Используйте кнопки меню»). The per-mode «только файлы анализов» hint applies ONLY while ON
  and a non-file arrives.
- The flag is per **round** (any lab member can drop files once one turns it on), in Redis → crash-safe.
  Intake is **passive** (no FSM), so a manager question can arrive in parallel; the only FSM is
  "answering" (`Ответить`, §5).

**Extraction stack (verified live 2026-06-17 on the real Рахмонова forms): NO Textract, NO PDF→image
conversion.** Opus 4.8 (`claude-opus-4-8`) via the repo's existing `claude_agent_sdk` (Claude CLI,
model `opus`) reads the file directly — PDF or phone photo — and in one pass extracts: which analysis ·
ФИО · form date · is-it-a-result · values + reference → deviation flags (off the form's own norm column,
no hardcoded table). Confirmed: Cyrillic, multi-page PDFs, photos with no text layer, one-file-many-
analyses, correct deviation flags. The CLI does NOT guarantee JSON shape → **defensive parse** (strip
```json fences + `json.loads` + one retry).

**Per-file flow:**
```
File arrives → bot captures file_id immediately (nothing deleted, all kept for history)
  → Opus 4.8 vision reads the file DIRECTLY (PDF or photo — no Textract, no conversion)
  → in one pass extracts: (b) which analysis · (a) ФИО · (c) form date · (d) is it a real result? ·
    the values (+ the reference column printed on the form)
Decision:
  🟢 hers + ≤1 week + real result + in panel  → fill the slot + store values
  📝 hers + >1 week, ≤2 months                 → fill WITH a caveat flag (recorded — accepted-but-stale)
  ⛔ >2 months / foreign ФИО / not in panel    → NOT slotted, flagged — file STAYS for history
  ⚠️ not a result / can't recognize (d)        → flag «не распознан / не результат» → lab re-sends clearer
  🔁 duplicate                                 → flagged «дубль», freshest kept
  → every file's full trail → JSONB (audit)
  → completeness: recompute «не хватает: …»; all slots filled → 🟢
```

- **No manual picker.** Either Opus recognizes it (accept) or it isn't a valid result (`⚠️` flag,
  re-send). **AI unavailable / budget exhausted is NOT a manual fallback:** the file is accepted +
  **queued** (`⏳ ждёт распознавания`) and auto-recognized when the service returns.
- **Classify by CONTENT, ignore the filename** (a file named `сахар` was actually a Коагулограмма).
- **One file → MANY slots; store EVERYTHING.** `гормон.pdf` = Пролактин + Т4 + ТТГ (+ Т3); `торч.pdf`
  = 5 items; `пцр.pdf` = 5 infections — so ~15 files cover the 28-item panel. Opus returns structured
  JSON per file: `{analysis_types[], patient, date, parameters:[{name, value, unit, reference, flag}]}`.
  The bot fills every covered slot and stores ALL parameters (even off-panel, e.g. Т3) — an extra
  parameter NEVER rejects the file. Accepted reply is always just `🟢 Принят` (which slots closed is
  shown by the green circles in `📋 Список` + the counter).
- **Deviations → shown to the MANAGER** (not the lab). Stored in JSONB now (LAB2); surfaced on the
  card in the wiring phase. Lab forms carry a reference column → Opus computes in-range/above/below →
  deviation flags into JSONB (e.g. `гемоглобин: 180, норма ≤150 → ↑`). No hardcoded norms table.
- **Freshness — two thresholds (editable):** ≤1 week = fine; >1 week & ≤2 months = accepted with a
  recorded caveat; >2 months = not accepted (still kept for history).
- **Reject = keep + flag, never delete.** A file is rejected only when the WHOLE file is irrelevant
  (foreign ФИО / >2 months / nothing from her panel). Rejected files stay visible + recorded in JSONB.
- **Replace / duplicate decided by CODE, not Claude.** The analysis already has a file → the newest
  replaces it (by form date; same-or-older = silent dup). Per-slot atomic upsert keyed by (round,
  analysis). Reply stays `🟢 Принят`.
- **Name-match is TOLERANT (fuzzy)** — transliteration/typo (Рахмонова vs Рахманова) = still hers.
- **One stateless Opus call PER FILE, run in parallel** (`asyncio.gather` with a concurrency cap) —
  NOT one big call. A multi-analysis file is still ONE call. Each call is a fresh isolated context.

**Video (same `📎 Загрузить` button — code routes video to the УЗИ slot):** needs a **local Bot API
server** (`telegram-bot-api` container in `--local` mode: 20 MB → 2 GB download limit AND `getFile`
returns a disk path — bot + server share the filesystem, so `ffmpeg` reads directly, NO download step;
free `API_ID`/`API_HASH` from my.telegram.org) + **`ffmpeg`**. Stored as the УЗИ slot by `file_id`.

**Frame-extraction pipeline (web-verified 2026-06-17):**
- **Sampling = UNIFORM (`fps`), NOT scene-detection** (ultrasound is a continuous sweep) + `mpdecimate`.
  E.g. `ffmpeg -i f.mp4 -vf "fps=${N/dur},mpdecimate" -fps_mode vfr -pix_fmt rgb24 f_%04d.png`.
- **Lossless intermediate (PNG), encode ONCE.** Extract at source resolution; resize as ONE Lanczos step.
- **Resize to Opus 4.8 native vision: long edge ≤ 2576 px, ≤ 4784 visual tokens** (the old 1568 px
  figure is STALE). Deliver via Files API (`file_id`), images-before-text.
- **Tier A — verification «is this an ultrasound?» (the LAB2 goal):** 4–6 uniform frames, ~1024 px, no
  denoise/CLAHE (speckle + probe UI HELP recognition), 1× JPEG q2. Cheap.
- **Tier B — reading/measuring findings (FUTURE, NOT LAB2):** 12–24 deduped frames, crop to the active
  sector, keep RGB (Doppler is colour), mild A/B-gated despeckle + CLAHE + light unsharp; NO
  super-resolution (can hallucinate anatomy); ≤2576 px; always human-verified. ~20 frames ≈ 96k tokens
  ≈ $0.48/video → counts against the $200 pool, so cap frame count.

## 3.7. Signalling — header progress + per-file replies (synced board↔topic)

Validation runs in the background (`fire_and_forget`); the UI answers instantly.

**Aggregate (one evolving line, board card ↔ topic header):** `🤰 · ⏳ Проверяю N/M ···` →
`🤰 · 🟡 Собираем N/M` → `🤰 · 🟢 Собрано M/M`. The counter rises live as each file finishes. The
walking dots `··· → ·· → ·` **REUSE the existing fail-safe animator** `claude_runner.py::_animate`
(walking dots ~1.5 s, stops silently on any edit error): **ONE animator per actively-collecting TOPIC
only.** The board mirror updates ONLY when the counter changes (no own timer → no double animation, no
flood).

**Board↔topic sync rule (single contract).** Every state-changing event updates BOTH surfaces:
- **Arrival confirmed on the board** (`✅ Да, пришла`) → if a topic already exists (pre-arrival
  question), the bot ALSO edits that live topic header from `⏳ Ждём`/red-`📎` to `Пришла`/blue-`📎`.
- **No-show** (`❌ Да, не пришла`) → board caption → terminal; the topic is DELETED.
- **File finished** → topic header counter ticks AND the board mirror is edited (counter-change only).
- **Queued file (`⏳ ждёт распознавания`)** → counter does NOT move; the topic header may sit on
  `⏳ Проверяю N/M` while the board shows the last `🟡 Собираем N/M` — expected, NOT a desync; both
  reconcile when the file resolves. DB snapshot is the truth; `📂 Топик` rebuild restores both.

**Per-file reply (in the topic, under each uploaded file via `reply_to_message`):** ONE reply per file,
edited through stages: `⏳ Загружаю…` → `🔎 Распознаю…` → result. **No running dots per file** (28
parallel animations would hit flood limits). Video stages: `⏳ Загружаю видео…` → `🔎 Проверяю УЗИ…` →
result.

**Result templates (RU; the reply quotes the file so no analysis name in "accepted"):**

| Case | Reply |
|---|---|
| Accepted (even if it closed several slots) | `🟢 Принят` |
| Accepted, stale >1 wk ≤2 mo | `📝 Принят, анализ старше недели` |
| Not a result / unrecognized | `⚠️ Это не результат анализа: {причина}` / `⚠️ Не распознан — пришлите фото чётче` |
| Foreign form | `⛔ Бланк на другое имя ({ФИО с бланка}) — не зачтено` |
| Older than 2 months | `⛔ Бланк от {дата} — старше 2 месяцев, не зачтено` |
| Not in her panel | `⛔ {Анализ} нет в её списке — не зачтено` |
| Duplicate | `🔁 Дубль` |
| Video — ultrasound | `🟢 Принят` |
| Video — not an ultrasound | `⚠️ Это не видео УЗИ` |
| Waiting (AI down/queued) | `⏳ ждёт распознавания` |

## 3.8. Topic content rule — 3 modes

The personal topic's content rule lives in `TopicGroupGuard`, which reads the **per-round Redis
receiving flag** (NOT the FSM-keyed `ContentFilterMiddleware`); it deletes the message + a self-deleting
hint after ~3 s. What is accepted depends on the mode, and the hint differs by mode:

| Mode | Accepted | Anything else → delete + hint |
|---|---|---|
| **Загрузка ВКЛ** (`📎` pressed) | files: PDF / photo / video → parsed | text/gif/sticker/emoji → «Здесь принимаются только файлы анализов» |
| **Загрузка ВЫКЛ** (default) | nothing | any input (even a file) → «👆 Используйте кнопки меню» |
| **Ответ** (lab pressed `Ответить`) | ANY content = the answer → kept, delivered to the manager | — (nothing deleted) |

**Why upload and `Ответить` never collide:** intake is passive (Redis flag, no FSM); the only FSM is
`answering`, per-user-per-topic (`USER_IN_TOPIC` key). Another lab member keeps uploading in parallel.
Edge (rare, accepted): the SAME employee who pressed `Ответить` then drops a file before answering →
that file is taken as the answer, not a parsed upload.

## 3.9. Access matrix — who presses what

**ALL bot buttons (board + topic) are pressable ONLY by the `laboratory` role.** Non-`laboratory` press
→ toast «🔴 У вас нет доступа». Owner can act for testing.

| Surface · button | Who | When | Result |
|---|---|---|---|
| Board `📋 Список` | laboratory | any | toggle checklist (🟢/plain), green when collected |
| Board `✅ Пришла`/`❌ Не пришла` | laboratory | "Ждём" only | yes/no confirm (in-place, blue) |
| Board `📂 Топик` | laboratory | a topic exists | jump / rebuild-from-DB |
| Topic `📋 Список` | laboratory | any | same as board |
| Topic `📎 Загрузить`/`⏹ Остановить` | laboratory | after Пришла (red toast before) | receiving toggle (§3.8) |
| Topic `Ответить` (on a question) | laboratory | a question exists | enter answer FSM (§5) |
| Any bot button | NOT laboratory | any | toast «🔴 У вас нет доступа» |
| Text in the **board** topic | anyone | any | deleted + hint (lab «Пользуйтесь кнопками 👇», other «🔴 нет доступа») |
| Content in a **personal** topic | laboratory | any | per §3.8 (mode-dependent) |

## 3.10. Language, resilience & remaining edge details

- **Language — lab surface is UZBEK (incl. analysis names).** Every lab string renders Uzbek; RU kept
  for analytics + as the canonical Opus match key. A manager's Q&A question text is normalized to UZ
  for the lab (§5).
- **Claude down → queue, not noise.** A file waits in a Redis/DB queue; a periodic worker (APScheduler
  pattern) re-attempts. **Two intervals by error category:** transient (`server_overloaded` / `timeout`
  / `rate_limit`) → ~60 s; **`credit_limit`** ($200/mo pool — won't recover for days) → ~1/hour. **No
  banner to the lab** — it sees only `⏳ ждёт распознавания`. The real error goes to our error-topic
  **THROTTLED ~1/hour per category** via a Redis `SET lab:err_throttle:{category} NX EX 3600` before
  `logger.error` (the global `TelegramErrorHandler` is NOT modified).
- **Video infra down** — same pattern: video accepted by `file_id`; the "is this an ultrasound?" check
  is queued.
- **`📎` stays after "collected"** (blue) — to replace/add, the lab turns receiving back ON.
- **Concurrency — SEPARATE pools (decided 2026-06-17).** One `claude_agent_sdk` CLI = one file at a
  time; parallelism = more processes (`asyncio.gather`). Today ONE global semaphore (`_QUERY_SEMAPHORE=2`
  in `libs/services/claude_process_manager.py`) is shared by normalizer + assistant → a lab batch would
  starve managers. Fix: **two configurable semaphores** — interactive (normalizer + assistant) ~2–3 and
  lab = 2. The cap is a RAM budget (each CLI ~300–500 MB, I/O-bound), not CPU. Real ceiling = the $200/mo
  pool, not RPM.
- **Process-stability hardening (GLOBAL, libs — protects all three surfaces).** Add a
  `NODE_OPTIONS=--max-old-space-size` cap per CLI + a watchdog reaping zombie `claude` processes.
- **Infra (LAB2):** interactive(2–3)+lab(2) ≈ 5 CLI procs (~2 GB) + Postgres/Redis/app + local Bot API
  server + ffmpeg spikes → 4 GB too tight → **upgrade the instance to 8 GB** (recommend `m7g.large`
  Graviton, eu-central-1) + raise the `api` container `mem_limit` 2 → 4 GB.

## 3.11. Lab architecture

- **New project `lab/`** (layered: handlers → services → repositories via Dishka). Own provider files
  under `lab/providers/`. Discovered like other feature packages. No cross-project imports.
- **Lab config** = data (name, forum group id, **board topic id** = permanent dedicated topic, panel).
  Adding/swapping a lab = a config row, no schema change. Validation is lab-agnostic.
- **Storage:** append-only event log (announced / came / no-show / upload-started / slot-filled /
  collected / topic-archived / restored) + a denormalized **JSONB snapshot per send** (identity,
  program, lab, per-slot {status, file_id, who, when}, `extracted` sub-object for Level-2 values,
  timings). Files NOT stored — only `file_id` references.
- **Extraction adapter** (LAB2): Opus 4.8 vision via `claude_agent_sdk` → defensive JSON parse →
  canonical JSONB → validation. Degrades to a retry queue (no manual picker).
- **Persistent 24 h sweep** for topic cleanup (APScheduler, survives restart).
- **Analytics = Level 2** (medical values verbatim into JSONB, no interpretation) + Level 1 (process:
  attendance, completeness, timings, per-lab throughput) free from the snapshot.

## 3.12. `TopicGroupGuard` (new, in `libs/`)

A NEW **generic, reusable** middleware in `libs/` for any forum-topic group surface (lab now, doctor
later, others). A fusion of `ManagerAccessMiddleware` (toast on deny, denied-cache, `access_denied`
log) and `ContentFilterMiddleware` (delete junk + self-deleting hint) — but for a group/topic surface,
not DM/FSM.

Constructed by the feature with: `is_allowed(chat_id, user_id) -> bool` (the whitelist resolver; for
lab = "is this a manager with role `laboratory` bound to this lab?"; owner bypasses) + bilingual texts.

| Event | Whitelisted (laboratory) | Anyone else |
|---|---|---|
| Button press | pass to handler | toast `no_access`, stop |
| Text in board topic | delete + self-deleting `use_buttons` hint | delete + self-deleting `no_access` hint |

- The board topic is bot-cards only → all text deleted, EXCEPT a lab employee in `answering` mode
  (their reply to a general question is allowed). The board is deliberately **NOT a Telegram-closed
  topic** (`closeForumTopic`): a closed topic is admins-only and can't exempt the answering employee.
  **Never "improve" this to a closed topic.**
- Personal-topic content is mode-dependent (§3.8). Denied attempts logged (`access_denied`). Bot must
  be admin (sees all messages despite privacy mode; can delete + manage members).
- Lives in `libs/middleware/feature/topic_group_guard.py` + texts in `libs/templates/topic_group.py`.

**Group bootstrap & management:**
- **One-time bootstrap (manual, per lab group):** a human creates the supergroup, enables Topics, adds
  the bot, promotes it to admin with `can_manage_topics` + `can_restrict_members` (+`can_delete_messages`).
  No bot/MTProto can do this. **No MTProto anywhere.** After this the bot auto-runs: `setChatPermissions`
  (members: send media ON, `can_manage_topics` OFF), `hideGeneralForumTopic`, `createForumTopic`(board),
  pin header.
- **Group is PRIVATE** — no public `@username`, invite-link only, not searchable (medical data +
  passports). Set by the human at creation.
- **Ongoing (fully automated by the bot):** enrol/remove lab managers, set member permissions, deactivate
  inactive (`is_active=false` → guard denies + optional `banChatMember`).

## 3.13. Reuse inventory (verified against code 2026-06-17)

Existing building blocks reused as-is:
- **Colored buttons** — `libs/telegram/colored_button.py::styled_button(..., style="primary"|"success"|"danger"|"default")` (Bot API 9.4+).
- **Access/roles** — `libs/middleware/feature/manager_access.py::ManagerAccessMiddleware`; `ManagerRole` in `libs/models/enums.py` → add `LABORATORY`.
- **Junk cleanup** — `libs/common/schedule_delete.py::schedule_delete(bot, chat_id, ids, delay=3.0)`.
- **24 h sweep** — `scheduled_jobs.py` + `libs/scheduler/scheduler.py` (APScheduler, Tashkent cron).
- **Claude error banners** — `libs/templates/claude_banners.py::classify_error()` (incl. `credit_limit`) + `banner_or(fallback)`.
- **Mock-server forum** — `tests/mock_server/methods/forum.py` already has `createForumTopic`/`editForumTopic`/`closeForumTopic`/`reopenForumTopic`/`pinChatMessage` + `message_thread_id`. **Missing only `deleteForumTopic` + `hideGeneralForumTopic`.**
- **Migrations / discovery / providers** — new namespace `db/migrations/lab/`; routers via `auto_discover()`; providers via `get_all_providers()`.

Brand-new (must build):
- **Forum-topic creation in production** — no prod code creates topics today (`message_thread_id` only read).
- **Content rule by Redis flag** — lives in the NEW `TopicGroupGuard`, not the FSM-keyed filter.
- **Claude vision + JSON** — verified 2026-06-17; defensive parse; native `anthropic` SDK NOT needed (no `ANTHROPIC_API_KEY`).
- **1/hour error throttle** — `TelegramErrorHandler` dedups identical consecutive only; needs a timestamp throttle.
- **Redis lock** — `SET key NX EX` for first-create race (no true distributed lock today).
- **`laboratory`↔lab scoping** — `managers.role` has no scoping column; needs a binding (migration).

## 3.14. Dependencies & `.env`

- **LAB1 — NO new pip/system deps.** Only Telegram infra (forum supergroup + bot admin
  `can_manage_topics`). `.env`: `LAB__<LABNAME>_GROUP_ID`, `LAB__<LABNAME>_BOARD_TOPIC_ID` (or a `lab`
  config table — decide at Plan).
- **LAB2 — NEW deps:** `ffmpeg` (add to `deployment/Dockerfile`); local `telegram-bot-api` container
  (`--local`, for >20 MB video); `Pillow` (optional, only if resize/encode isn't done in ffmpeg).
  `.env`: `LAB__TG_API_ID` + `LAB__TG_API_HASH` (my.telegram.org); `LAB__BOT_API_BASE_URL` (e.g.
  `http://telegram-bot-api:8081`). Recognition reuses the EXISTING `claude-agent-sdk` (no new dep, no
  API key).
- **NOT needed:** no `ANTHROPIC_API_KEY`, no AWS/Textract creds (dropped). Future Tier-B УЗИ reading
  would add `imagehash` (+ maybe `opencv-python`) — flagged, not now.

## 3.15. File map — lab side (LAB1 slice, proposed; refined at Plan)

| Path | What |
|---|---|
| `lab/` | new project root |
| `lab/config/labs.py` (or DB table) | lab registry (name, group id, board topic id, panel) |
| `lab/models/` | send record, slot, panel, status enums |
| `lab/features/board/` | board card render + buttons (list toggle, пришла/не пришла confirm, загрузить, топик) |
| `lab/services/topic_service.py` | hide General + create/maintain board topic + post & pin header; create/delete/restore personal topics; re-post by `file_id` |
| `lab/services/send_service.py` | create a send, drive status transitions |
| `lab/features/board/` (temp `/lab_test`) | TEMP owner-only command seeding a test send (LAB1 only; removed in the wiring phase) |
| `lab/repositories/` | event append + JSONB snapshot read/write |
| `lab/providers/` | Dishka providers (config, services, repos) |
| `libs/middleware/feature/topic_group_guard.py` | NEW generic guard (access toast + delete junk + hint) |
| `libs/templates/topic_group.py` | bilingual `🔴 У вас нет доступа` / `Пользуйтесь кнопками 👇` |
| `libs/models/enums.py` (`ManagerRole`) | add `laboratory` role |
| `db/migrations/{lab,call_bot}/...` | new `laboratory` role value + lab↔manager binding for scoping |
| `db/migrations/lab/001_init.sql` | events + snapshot tables (new namespace) |
| `lab/templates.py` | bilingual `_t(ru, uz)` strings |
| Mock-server | add ONLY `deleteForumTopic` + `hideGeneralForumTopic` (the rest already exist) |
| `tests/lab/...` | unit + handler (MockTelegramBot) + E2E happy/no-show |
| `docs/lab/general-board.md` + `docs/lab/system/general-board.md` | spec pair |

---

# ПОТЕНЦИАЛЬНЫЕ SIDE (manager wiring) — from 2026-06-17 (D1–D8)

How a manager works with the lab *from the candidate card*. This is the **producer** for the lab side
above. The whole manager-facing flow (D1–D8) is DONE.

## 4.1. D1 — Program-choice screen: `❓ Другое` always visible, gated until a program is picked

**Where:** the program-choice screen between `[🧪 Анализы]` and the analyses date picker
(`handlers/track_b/program_choice.py::_build_keyboard`).

**Today:** `❓ Другое` appears ONLY on a repeat entry (program already set). First entry = 4 buttons.

**Change:** `❓ Другое` is shown **always**. Label/icon unchanged — `❓ Другое` / `❓ Boshqa`.

**New layout, constant whether or not a program is chosen** (the prompt line is bold):
```
**Выбери программу**

[🤰🥚 Сурмама + донор]
[🤰 Сурмама]   [🥚 Донор]
[❓ Другое]🔴
[◀ Назад]
```

**Colour + gate:**
- **Program not yet chosen** → `❓ Другое` is **🔴 red** (`styled_button` `danger`). Pressing it does
  NOT proceed — disappearing toast (`callback.answer`, no alert): **«⚠️ Сначала выбери программу»**
  (UZ working: `⚠️ Avval dasturni tanlang`). Rationale: `❓ Другое` means "another analyses round,
  program unchanged" — meaningless before any program exists.
- **Program already chosen** → `❓ Другое` is **🔵 blue**, behaves as today (new analyses round keeping
  the program; the button does not pre-classify retake / additional / both — the manager decides).
**Reuse:** restructure the existing `_build_keyboard` rows to 1+2+2, always include `❓ Другое`, pick
its style from a `program_chosen` flag. Gate = a guard at the top of `handle_program_choice_other`
(`program_type is None` → toast + return), mirroring the existing donor-block guards. New string: the
toast (one `_t` pair) on `ProgramChoiceTemplates`. No new files.

**Every outcome (D1):** no program + `❓ Другое` → toast, stay; no program + program button → proceeds
as today; program set + `❓ Другое` → new round, program unchanged.

## 4.2. D2 — Producer flow: the 🧪 stage sends the girl to the lab

Picking a program on the D1 screen turns the 🧪 appointment into a compound flow that also creates the
lab board card. It REUSES the normalizer engine wholesale (`potential/flows/text_input_cli.py` +
`libs/flows/text_input_llm.py` + the Opus `ClaudeProcessManager`): confirm card, `✏️`-removes-buttons
edit, RU+UZ dual output, busy animation (`run_once`: `⏳ Запускаюсь` → thinking phrases), 6 error
categories/banners, session memory, stale-button handling — all inherited. Only the INPUT (a photo)
and the per-screen logic differ. **In the simplest case the manager types nothing** (drops a photo with
the date as caption, taps `✅`); he types only the date (branch B) and/or an optional lab message (D2c).

**Happy path — ONE combined «passport + date» request, two branches that converge:**
1. `[🧪 Анализы]` → program choice (§4.1) → pick a program.
2. **Combined request screen** — slim header (`👩 name` bold, age+city, `🎯 program`) + ONE bold prompt
   **«Пришлите фото паспорта и укажите дату, когда приедет на анализы»** + `[◀ Отмена]`. Accepts a photo,
   and the date as text in the same OR a later message (D2d).
3. Photo arrives → busy animation `⏳ читаю…` (reused normalizer/vision animation).
4. Recognised → converge on the passport-confirm screen (D2c) via:
   - **Branch A — photo + date together** (date in the caption / same message): date already extracted →
     straight to the confirm screen WITH the `🧪 Придёт …` line.
   - **Branch B — photo only** (no date): the bot re-asks in text — bold **«Какого числа придёт на
     анализы?»** + `[◀ Отмена]` → manager types «25 мая» → the SAME confirm screen WITH the date line.
5. Confirm `[✅ Подтверждаю]` → apply passport (D2e) → dispatch; the card shows `🟡 🧪 <date>` + toast
   «✅ Отправлено в лабораторию»; the **whole normalizer conversation (photo, steps, confirms) is
   DELETED**, leaving the clean card.

**Date from text — NO calendar (this flow).** The appointment date is extracted by Opus from the
manager's free text (caption or reply), NOT a calendar widget. The confirm shows the parsed date in
ABSOLUTE form + weekday («25 мая (вт)») so a misparse is caught; «today» is anchored to Tashkent; no
date in the text → branch B asks once; past dates allowed. (Replaces the former compound text→calendar
2-stage for the 🧪 producer; per `.claude/rules/timezone.md`, the LLM is fed `business_today()`.)

**D2a — passport recognition = vision (its OWN brain, NOT the text normalizer).** A NEW shared vision
service in `libs/` (§2.2) reads the passport with Opus and returns ФИО / DOB / passport number. Printed
fields are the primary source (works on all three doc types — ID card, internal book, international);
the MRZ is a bonus cross-check, never a dependency. Validation:
- not a passport (selfie / lab form / random) → «⚠️ Это не похоже на паспорт».
- unreadable / unsure (blur / glare / cropped) → «⚠️ Не разобрал паспорт — пришлите чётче».
- both carry `[✏️ Исправить] [◀ Отмена]` (no `✅` — nothing to confirm); `✏️` → buttons disappear →
  send another photo (loops); `◀` → card.
- Claude infra error → the INHERITED recoverable/fatal banners.
- recognised → the data is ALWAYS shown for confirmation — never silently wrong.

**D2c — passport-confirm screen (BOTH branches converge here).** The `🧪 Придёт …` line carries the
parsed date + weekday; the question line is bold; the three standard buttons.
```
📄 Распознал паспорт:
Фамилия: Каримова
Имя: Камила
Отчество: Бахтиёровна
Дата рождения: 14.03.2001
№ паспорта: AD1234567

🧪 Придёт на анализы: 25 мая (вт)

**Что-то написать лаборатории?**

[✅ Подтверждаю] [✏️ Исправить]
[◀ Отмена]
```
- `[✅ Подтверждаю]` = nothing to add → apply passport (D2e) → dispatch ONLY the analysis (board card,
  no question).
- `[✏️ Исправить]` = buttons disappear, card text stays → the manager acts by content type: a **NEW
  PHOTO** → re-recognise the passport (D2a); a **NEW date** in text → re-parse the date; **text to the
  lab** → the normalizer cleans it (ACTION `lab message`, D2f) → a NEW confirm card (passport + date +
  the cleaned message + the same three buttons, `✏️` loops). Final `[✅ Подтверждаю]` → apply passport →
  dispatch the analysis AND, SEPARATELY, the message as a question into the girl's per-send topic.
- `[◀ Отмена]` → card, nothing saved/sent.

**D2d — content rule (reuses `ContentFilterMiddleware`, no code change).** The combined-request state
registers a `ContentRule` with `allowed={photo, document, text}` (photo = passport, text = the date) +
hint «Пришлите фото паспорта и дату»; the date-only re-ask state (branch B) allows `text`; busy and
confirm states reuse the existing «❗Дождитесь…» / «👆 Используйте кнопки» rules.

**D2e — apply passport to the contact (on `[✅ Подтверждаю]`, reusable action).** Overwrites the
contact's identity from the passport so the card matches it 100%: full ФИО (`Фамилия Имя Отчество`) →
the card name; DOB STORED and the age COMPUTED from it (auto-updates on the birthday). A passport JSONB
keeps ФИО, DOB, passport number, document type, and the Telegram `file_id` of the photo. The contact
record is SHARED → the corrected name+age show everywhere the girl appears (обзвон card/list too). The
action is reusable. NOTE: storing DOB + computing age is a small data-model change (system spec).

**D2f — lab message via the text normalizer (new ACTION).** The optional lab message reuses the
text-normalizer brain with a NEW ACTION key `lab message` — clean/format the free text → RU+UZ; the lab
sees the UZ side, the card/analytics keep RU. Standard normalizer cases inherited; whether
`❓`-clarification applies here is an open item.

## 4.3. D3 — Identity matching (two independent checks; both use the three standard buttons)

After recognition, before the normal confirm, two checks can fire (if both, A then B).

**A — «паспорт на другое имя»** (recognised name COMPLETELY different from THIS card's name — guards
against uploading someone else's passport):
```
⚠️ Паспорт на другое имя

На карточке:  Камила
В паспорте:   Мухиддинова Дилором
Дата рождения: 03.03.1999
№ паспорта:    AE5681245

Это паспорт этой девушки?                 ← bold

[ ✅ Подтверждаю ] [ ✏️ Исправить ]
[ ◀ Отмена ]
```
- `[✅ Подтверждаю]` = yes, her passport → normal passport-confirm (D2c).
- `[✏️ Исправить]` = buttons disappear → send another photo.
- `[◀ Отмена]` → card.
- Fires only on a CLEAR mismatch; «Камила» vs «Камила Юсупова» does NOT trigger.

**B — «та же девушка?»** (the passport matches an EXISTING record — guards against duplicates /
re-entry under a changed surname). Photo on top, text below as the caption:
```
[ фото паспорта ]

Было:    Сартбаева Ульжан
Сейчас:  Юсупова Ульжан
Дата рождения: 27.10.1992
№ паспорта: AC1931575

Это та же девушка?                        ← bold

[ ✅ Подтверждаю ] [ ✏️ Исправить ]
[ ◀ Отмена ]
```
- `[✅ Подтверждаю]` = same girl → link to the existing record; THIS passport becomes the latest and
  her data is updated to the new ФИО+age (D2e).
- `[✏️ Исправить]` = buttons disappear → the manager types in words (e.g. «это другая девушка») →
  treated as a NEW/different girl → flow continues.
- `[◀ Отмена]` → card.

**Matching ladder (descending; DOB is the anchor at every level):** (1) № + ФИО + DOB → auto-link;
(2) № + DOB; (3) different surname but name + patronymic + DOB; (4) no patronymic → name + DOB;
(5) DOB only. Levels 2–5 ask via screen B. Surname alone never decides. For this phase the minimum is
to STORE the keys (№, DOB, ФИО); refining the match can come later.

## 4.4. D4 — Lab unavailable on dispatch

The bot is always a member of the lab group. If a dispatch still fails, the error goes to the error
topic ONLY (no manager ping); the card still shows `🟡 🧪` and the toast still says «✅ Отправлено в
лабораторию».

## 4.5. D5 — Receive: lab events drive the 🧪 stage

Every lab milestone is a button the lab employee presses in the lab group; the lab→potential contract
writes it as a SEPARATE event into `candidate_events`, the 🧪 fold recomputes, and BOTH the card and the
list update from that ONE fold — passively. All milestones are stored for history / the report.

**🧪 sub-card once a send is at the lab** — the manual `🟢 Сдала` button is DROPPED (the lab auto-closes
"submitted"). `📅 Перенести` and `❌ Не пришла` stay but are **BOTH gated** — RED + a disappearing toast
«⚠️ Лаборатория ещё не отметила неявку» UNTIL the lab marks «не пришла»; they are only ever a reaction
to a no-show (D8 #2). Full button grid (§5):
```
[ ✍️ Написать ]
[ ◀ Назад ]
```

**Colour rule of the 🧪 line after dispatch** (line is `{circle} 🧪 {date} {suffix}`, space-joined, no `·`):

| Situation | Circle | Line |
|---|---|---|
| Dispatched, day not yet here | 🟡 yellow | `🟡 🧪 25 мая через 7 дн.` |
| Day here/passed, lab silent | 🟠 orange | `🟠 🧪 25 мая ⚠️ 3 дн. назад` |
| Lab pressed «пришла» (came) | 🔵 blue | `🔵 🧪 25 мая сдаёт анализы` |
| Lab reached «собрано» (collected) | 🟢 green | `🟢 🧪 25 мая` + deviations |
| Lab pressed «не пришла» (no-show) | 🔴 red | `🔴 🧪 сегодня` / `🔴 🧪 25 мая ⚠️ 3 дн. назад` + expandable |

🔵 blue and 🔴 red are NEW circles (code currently uses only 🟡 🟠 🟢 ❌ 🔴). **🔴 red is used ONLY for
«не пришла».** Collision note: 🔴 elsewhere = a doctor rejection, but that sits on the 🥼 line; here it is
on the 🧪 line — reads distinctly (owner-accepted).

**«пришла» (came) → 🔵 `сдаёт анализы`** — an intermediate state: she reached the lab and is giving the
analyses. Lasts until the lab STARTS uploading files. The upload + per-send file topic are the LAB side;
the collection-progress state shown during uploading is lab-driven.

**«собрано» (collected) → 🟢 AUTO-close** as `🟢 🧪 <date>` (the existing submitted close) — no manager
action — PLUS the deviations:
```
🟢 🧪 25 мая
  ▸ ⚠️ Отклонения по анализам
     • Гемоглобин: 180 (норма ≤150) ↑
     • ТТГ: 0.2 (норма 0.4–4.0) ↓
```
**Deviations** = analysis values outside the printed norm (lab's vision extracts value + reference,
flags out-of-range). Shown to the MANAGER ONLY, under the 🟢 line as a collapsed expandable
`⚠️ Отклонения по анализам`; same in card AND list. When NO deviations are found, the expandable instead
reads `✅ Отклонений не обнаружено — все показатели в норме` (green).

**«не пришла» (no-show) → 🔴 SIGNAL, action stays OPEN (option A).** The lab's «не пришла» is a SEPARATE
event (`lab_no_show`) that does NOT close the stage: the 🧪 line turns 🔴 (forced red whether today or
overdue) with an expandable «Лаборатория: девушка не пришла»; shown in card AND list, stored. The
`📅 Перенести` and `❌ Не пришла` buttons stay; the manager decides:
- `❌ Не пришла` → normalizer reason (its existing "почему не пришла" rule) → calendar → closes `❌ 🧪`
  (date = the manager's close day, D8 #2); the expandable now shows HIS reason.
- `📅 Перенести` → normalizer reason → calendar (new date) → the SAME potential 🧪 round is rescheduled
  (line → 🟡, new date, expandable = his reason) AND a NEW lab приход is opened on the lab side (a fresh
  board card + topic, D8 #2); the old send stays as history.
The lab's `lab_no_show` event stays in history/report even after the manager acts.

**Why no-show is a signal, not an auto-close:** it needs the manager's reason + decision (reschedule
vs close) and a record visible in list + card + report; "collected" is unambiguous so it auto-closes.

**New events the lab→potential sink writes** (catalogued at spec-sync in `system/events-catalog.md`):
`lab_came` (→ 🔵), `lab_no_show` (→ 🔴 signal); the collected milestone reuses the existing
`analysis_submitted` (+ a `deviations` payload key). Exact names finalized at Plan/Execute.

## 4.6. (`📜 История` — REMOVED from scope, 2026-06-18)

Owner decision: build the skeleton first, layer the full per-girl history view later. The full timeline
mirror (passport + all files + Q&A under the card) is NOT part of this design. What stays: the **compact
lab-card mirror** on the active 🧪 sub-card (the passport + status-caption renderer, §2.2) — one message
showing the live lab status, deleted on exit. The full `📜 История` button and its timeline are dropped.

## 4.7. D7 — Q&A entry on the manager side

Covered in the consolidated §5 (Q&A). The manager's entry point: the `✍️ Написать` button on the active
🧪 sub-card (and the program-choice screen).

## 4.8. D8 — Cross-project edge cases (from existing Потенциальные mechanics)

- **#2 — no-show buttons gated on the lab.** On a dispatched 🧪, BOTH `📅 Перенести` and `❌ Не пришла`
  are RED + toast «⚠️ Лаборатория ещё не отметила неявку» UNTIL the lab marks «не пришла». After the 🔴
  signal both unlock:
  - `📅 Перенести` → a NEW приход = a fresh lab send (new board card + new topic; the old send is NOT
    re-dated).
  - `❌ Не пришла` → close (reason via normalizer); the closed `❌ 🧪` date = the day the MANAGER closed it.
- **#5 — `✍️ Написать` is free-form, NO girl-name injection.** The message is any text (+ media); the
  bot prepends ONLY the manager's name. The manager may type the girl's name himself OR ask something
  general («у вас есть такой анализ? сколько стоит?»). Routing unchanged: dispatched → her topic; not
  dispatched → the board. A general lab chat as its OWN top-level surface is OUT OF SCOPE (future phase).
- **#3 — transfer keeps continuity.** the card shows everything for the girl in the CURRENT
  cycle (bounded by her latest pipeline entry, like the advisor context). After `🔄 Передать` the new
  manager sees the full current cycle; new questions carry the new manager's name.
- **#4 — stale lab event for a superseded send.** Every lab event carries its `send_id` and applies ONLY
  to that send; combined with the #2 gate, a late «собрано»/«не пришла» can't mis-apply to a round the
  manager already closed/superseded.
- **#1 — terminal/stop while a lab send is active: NOT reachable** (owner) — a Потенциальные close
  (doctor-reject global stop / archive / return / joined) cannot co-occur with an active lab send in the
  current model.
- **#6 — second send while active: N/A.** While 🧪 is ACTIVE, tapping 🧪 opens its sub-card, not a new
  send; a new round comes only from `📅 Перенести` (a new приход) or `❓ Другое` (out of scope).

## 4.9. Resolved-inline micro-decisions + sending-half file map

**Resolved inline (for the record, from the 06-17 session):** calendar past-date = as today (no new
restriction); `◀ Отмена` on the calendar → cancel to the card; double-tap `✅` → handled by
`ThrottleMiddleware`; repeat `[🧪]` while active = N/A (§4.8 #6); `❓ Другое` = out of scope (a separate
phase). **Genuinely open (small):** whether the `❓`-clarification turn applies to the lab-message / Q&A
normalizer (D2f / §5).

**File map — sending half (proposed; refined at Plan):**

Normalizer engine (reused; little/no change):
- `potential/flows/text_input_cli.py` — the normalizer flow; the producer flow calls it for the «lab
  message» step.
- `libs/flows/text_input_llm.py` — library input router (as-is).
- `libs/services/claude_process_manager.py` + `claude_runner.py` — Opus engine + animation (reused);
  POSSIBLE change: feed an image (vision) for the passport.
- `potential/providers/normalizer.py` — providers (maybe add a manager for the lab-message / passport path).

Normalizer brain (prompts/rules):
- `docs/potential/system/normalizer/**` → built into `potential-normalizer/` by
  `scripts/setup_potential_normalizer.sh`.
- `docs/potential/system/normalizer/potential-normalizer-actions.md` — ADD a new ACTION `lab message`.
- Passport recognition = a SEPARATE vision brain (its own prompt) in the NEW shared `libs/` vision
  service (§2.2) — NOT the medical-note brain.

New feature code (sending):
- producer handlers under `potential/features/potential_pipeline/handlers/track_b/` (passport step,
  recognition, confirm, matching A/B, dispatch), `templates`, `callbacks`, `StatesGroup`s (+
  `content_mw.register` for the new photo state).
- passport JSONB store + DOB/age model change + the reusable «apply passport to contact» action.
- `libs/lab_link/` ports (`LabDispatcher` out, `CandidateLabSink` in) + the lab-side adapter wiring (no
  cross-project import).

---

# 5. Q&A — manager ↔ lab (shared composer; both directions normalized)

Consolidates the lab-side mechanics (06-15 §3.6) and the manager-side entry (06-17 D7). The asking side
lives in Потенциальные, so the whole feature ships in the wiring phase; the topic model already accounts
for it.

**FINAL decision (supersedes the early "Q&A passthrough, NOT normalized"):** the manager's QUESTION text
is normalized (cleaned + UZ for the lab, RU for history); the lab's ANSWER text is translated to the
MANAGER's language (both RU+UZ stored); MEDIA (photo / document / video) passes through as-is by
`file_id`. So both directions go through the normalizer; only media is raw. A manager's question is shown
to the lab in UZ.

**Entry — `✍️ Написать` button:**
- Program-choice screen: `[✍️ Написать]`.
- Active 🧪 sub-card: `[✍️ Написать]` / `[◀ Назад]`.

**Routing:**
- girl NOT dispatched yet (no active send / no topic) → the question goes to the board `🧪 Анализы`
  (general; no topic is created for her).
- girl dispatched (active send) → the question goes to HER per-send topic. If that topic doesn't exist
  yet, the bot creates it on this message and the round's whole history lives there.

**Composer (the SHARED libs mechanism, used by BOTH the manager's `✍️ Написать` AND the lab's
`Ответить`):**
- Press `✍️ Написать` → card redraws normalizer-style: «Напишите лаборатории» + `[◀ Отмена]`.
- Content rule (same `ContentFilterMiddleware`, NEW state): `allowed = {text, photo, document, video}`;
  anything else (sticker / voice / gif / гео) → delete + hint «✍️ Можно текст, фото, документ или видео».
  (Today the normalizer state allows `text` ONLY — this EXTENDS it to media; confirm/edit/cancel UI is
  reused, media handling is added.)
- Manager sends text and/or media → the TEXT is normalized (clean + RU+UZ), the MEDIA is kept as-is by
  `file_id` → confirm card shows the media + normalized text + «Подтверждаешь?» +
  `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`:
  - text only → text + «Подтверждаешь?»;
  - photo+text → photo (top) + text (below) + «Подтверждаешь?»;
  - photo only → photo + «Подтверждаешь?».
- `✏️ Исправить` → buttons disappear → manager adds/changes (add text to a photo, swap the photo) → the
  accumulated media+text shows on the next confirm.
- `✅ Подтверждаю` → sent to the lab (board / her topic per routing): media by `file_id` + the cleaned
  text (the lab sees the UZ side).
- `◀ Отмена` → card.

**Question message posted by the bot** (lab side): starts with the manager's **name only** (e.g.
«Айнура» — no «❓ Вопрос от» label; the bot is the Telegram sender, so the name goes in the text/caption)
+ the question (ANY content) + a blue `Ответить` button (only the `laboratory` user can press it).

**Answering:** lab taps `Ответить` → a **Redis-backed FSM** "answering" (survives bot restart) → sends
ANY content (text/video/photo/doc/sticker; soft validation = non-empty) → the bot posts it as a **native
reply** (`reply_to_message`) to the question (the grey quote-block renders) → **answer text only, no
«Лаборатория» signature**; the answer text is translated to the MANAGER's language (RU+UZ stored), media
as-is → it **stays in the topic** (history) AND is **delivered to Потенциальные**. After the answer the
`Ответить` button **disappears** (that exchange is closed).

**Dialog = a sequence of independent one-shot Q→A pairs.** A follow-up is a NEW question message with its
own `Ответить` button (not a persistent multi-turn thread). The whole exchange is delivered to the
manager passively — no ping.

**Shared libs (DRY):** the composer (compose text+media → normalize/translate → confirm/edit/cancel →
send by `file_id`) is built in `libs/` (§2.2) and reused by Потенциальные.

---

# 6. Phasing (LAB1 → LAB5)

**LAB1 (now):** project skeleton, lab config, General board (cards, list toggle, пришла/не пришла
confirm, загрузить, топик), per-send topic create + navigate, event+snapshot storage skeleton, 24 h
sweep + restore, mock-server topic routes (`deleteForumTopic` + `hideGeneralForumTopic`), spec pair.
Includes a TEMPORARY owner-only command `/lab_test` to seed a test send (removed in the wiring phase).

**LAB2 — topic internals (§3.6/§3.7):** ONE upload toggle (📎/⏹, Redis flag, blue/green, auto-off on
collected); passive intake (Opus 4.8 vision direct — no Textract, no conversion); validation (which
analysis · ФИО · 2 freshness thresholds · is-a-result · completeness; reject = keep+flag, never delete);
NO manual picker — AI-down → queue + auto-retry; values + deviation flags → JSONB; full validation trail
in JSONB; signalling (animated header N/M synced board↔topic + per-file reply stages); video УЗИ
validation via a local Bot API server (2 GB) + ffmpeg → frames → Opus; infra (separate lab Claude pool=2
+ NODE_OPTIONS/zombie-watchdog + 8 GB instance + api `mem_limit` 4 GB).

**LAB3 — wire to Потенциальные 🧪 (the whole manager side §4 + the contract §2 + Q&A §5):** D1 program-
choice change; D2 producer flow (passport vision, confirm, apply-passport, lab message); D3 identity
matching; D4 lab-unavailable; D5 receive (lab events drive the stage, 🔵/🔴 circles, deviations
expandable, no-show signal); D7/§5 Q&A (managers as observers, ask-from-card →
candidate topic / general → board, `Ответить` Redis-FSM, native-reply dialog, deliver to Потенциальные,
header amendment); board auto-cleanup once the card is the entry point. **Manager comfort:** no
notifications to anyone (no pings); the manager sees everything passively on his card.

**LAB4 — doctor forwarding** (the 🥼 doctor conduit — see §12; NOT yet designed).

**LAB5 — `Другое`** (custom panels, analyses split across multiple labs — see §12; NOT yet designed).

**Later/maybe — ultrasound video analysis (Tier B reading/measuring).**

> **Re-slice pending.** The owner flagged that the medical-track extension (§12) is real new volume, not
> cosmetics. The phase list above keeps the 06-15 numbering for continuity; the actual re-slice of
> LAB3/LAB4/LAB5 (and any LAB3a/LAB3b split) is a follow-up task once §12 is brainstormed. The backlog in
> `.claude/rules/development-plan.md` is NOT changed in this merge step.

# 7. Specs to draft (pairs; finalized as each phase's FINAL Execute task)

- **Lab side** — `docs/lab/general-board.md` (MANAGER/lab spec: board card states, buttons,
  confirmations, list, every outcome; English prose + RU/UZ strings table) + `docs/lab/system/general-board.md`
  (SYSTEM: screens↔files, events, JSONB snapshot shape, topic lifecycle/sweep, lab config, Bot API
  methods + admin prerequisites, error paths). `SKILL_PROJECTS` gains `lab` in the same phase.
  LAB2 adds a validation/intake spec pair.
- **Потенциальные side** (wiring phase) — update `docs/potential/track-b.md` + `system/track-b.md`
  (the 🧪 stage as producer + lab-driven states + the D1 program-choice change); `docs/potential/main-card.md`
  / `main-card-buttons.md` + system twins (deviations, Q&A entry); `docs/potential/system/events-catalog.md`
  (the new/translated events the lab sink writes). A new pair may be warranted for the manager↔lab Q&A
  surface (one file = one feature).
- The cross-project contract is documented in `system/` (technical), never in the flat manager spec.

# 8. Logging (per `.claude/rules/logging.md`)

`module=lab` for the lab side; `module=potential` for the manager-side events. Behavioural capture is
inherited from `BehaviourLogMiddleware` (new buttons captured centrally). Business events: lab side —
announced / came / no-show / upload-started / collected / topic-archived / restored (with `send_id`);
manager side — producer dispatch `*_started`/`*_completed`, lab-milestone-applied, Q&A asked/answered
(each with `contact_id` + `send_id` correlation). External APIs (Claude) wrapped with `@stamina.retry`
+ error-topic on failure. D1 adds no new business event (a blocked toast is captured centrally as
`popup_shown`).

# 9. Edge cases (consolidated)

**Lab side:**
1. `Пришла` mis-tap — covered by the mandatory yes/no confirm.
2. Abandoned (came but didn't finish) — card stays in its LAST state; never auto-deleted (auto-delete
   only 24 h after collected). **No `Пришла → Не пришла` rollback** (owner 2026-06-17).
3. Wrong slot / Claude error — no manual re-assignment; re-send via `📎` (newest by form date replaces);
   a Claude error queues the file for auto-retry.
4. Extra files not in the panel — a WHOLE foreign file is `⛔ не зачтено` but KEPT; extra PARAMETERS
   inside a valid file are stored. Neither affects "collected".
5. Double `[📂 Топик]` (one user) — absorbed by the global `ThrottleMiddleware`. Two DIFFERENT users
   racing to first-create — closed by a Redis lock `SET lab:topic_create:{send_id} NX EX 10`.
6. Same girl, concurrent rounds — two live topics, distinguished by the round marker; a question routes
   to the specific send's topic.
7. `Не пришла` then she comes — a fresh send (new card + new topic); the no-show card is never revived.
8. Re-take round — new send = new card + new per-send topic; files never mix.
9. Bot lost rights / removed from group — create/delete/send fail → log to error topic; status never lies.
10. Restore with many files — re-post sequentially (rate-limit aware).
11. Passport missing at send time — handled on the manager side (D2): the bot won't dispatch without it.
12. Lab deletes their own file message — moot; the bot captured the `file_id`; 🟢 is sticky.
13. Stale `file_id` on rebuild — placeholder "файл недоступен" for that one file + log; rebuild continues.
14. Question creates a topic before arrival → `Не пришла` — topic deleted, but the no-show card keeps
    `📂 Топик` to rebuild Q&A history.
15. Question after the 24 h delete — `📂 Топик` logic rebuilds the topic for the new question.
16. Claude down — file queued (`⏳ ждёт распознавания`), auto-retry; error throttled ~1/hour.
17. Video server down — video accepted by `file_id`; УЗИ-check queued.
18. Fuzzy name — transliteration/typo ≠ a false `⛔ чужой`.
19. Replace a wrong file — re-send via `📎` (stays after collected); newest replaces by form date; atomic
    upsert.
20. Lab surface in Uzbek; manager Q&A normalized to UZ for the lab.
21. Same employee answering + uploading — the only FSM is per-user `answering`; a file they drop while
    answering becomes the answer (rare, accepted). Other members' uploads run in parallel.
22. Bot restart mid-recognition — the file stays in the Redis/DB queue; the worker resumes on startup;
    atomic upsert keyed by (round, analysis) makes a re-run idempotent.

**Manager side (D8):** see §4.8 (#1–#6).

# 10. Pre-mortem / risks

- **Forum prerequisites** — the lab group MUST be a forum + bot admin with `can_manage_topics`. Hard
  startup/config check with a clear error.
- **`file_id` longevity** — relied on for restore; same-bot `file_id`s are long-lived, but a very old id
  could expire. Mitigation: snapshot keeps all ids; a failed re-post logs + surfaces, never crashes.
- **Agent-SDK budget** — Level-2 extraction draws the $200/mo pool (~15 PDFs/girl). On exhaustion the
  file is accepted + queued, auto-recognized after refresh — no manual picker.
- **AWS dependency — DROPPED.** Live testing (2026-06-17) showed Opus reads Cyrillic PDFs + photos +
  multi-page directly; Textract not used.
- **Claude CLI memory leak / OOM** — mitigation (libs, global): per-process `NODE_OPTIONS` cap + a
  zombie-reaper watchdog + the short-lived process-per-question model.
- **RAM budget / instance** — separate interactive+lab pools need ~8 GB. Upgrade to `m7g.large` + `api`
  `mem_limit` 4 GB BEFORE enabling lab extraction.
- **Point-in-time web figures — RE-VERIFY at LAB2 build.** EC2 prices, Opus vision limits (2576 px /
  4784 tokens), RAM/process, Anthropic rate-limit tiers, the Textract-no-Cyrillic claim are a 2026-06-17
  snapshot — re-check at LAB2.

# 11. Prerequisites (manual, before/with each phase)

- Create a **test** forum supergroup (topics enabled) + add the bot as admin with `can_manage_topics`;
  put its id in config. Create the **prod** lab forum group likewise.
- **Permissions lock:** grant `can_manage_topics` ONLY to the bot; lab employees join as plain members.
  Only the group owner can delete the board — kept as the recreation safety net.
- **Group creation is MANUAL** (no MTProto): the human creates the supergroup, enables Topics, adds the
  bot, promotes it. Everything after — member permissions, hide General, board topic, header pin,
  enrol/deactivate lab managers — the bot does itself.
- **Group is PRIVATE** — no public `@username`, invite-link only, not searchable.
- **Lab managers enrolled manually:** owner gives the telegram id → a `laboratory` manager row.
- **One-time bot setup per lab group:** hide General, create the permanent board topic `🧪 Анализы`,
  store its `message_thread_id`. `setChatPermissions` to lock member rights.
- **(LAB2)** Instance upgrade to 8 GB (`m7g.large`) + `api` `mem_limit` 2 → 4 GB + a local
  `telegram-bot-api` container (`--local`, for 2 GB video downloads) + `ffmpeg` in the Dockerfile.

---

# 12. NEW scope — NOT yet designed (next brainstorm session)

The owner flagged that the lab conduit must extend from analyses to the whole medical track. This is
**real new volume, not cosmetics**, and is **deliberately NOT designed here** — it will be brainstormed
screen-by-screen (like the analyses flow), reusing the same engine (one topic-movement engine, one
composer, one passport/caption renderer, one contract for all medical stages — analyses / doctor-1 /
doctor-2 / «Другое»).

Open areas to brainstorm next (carried verbatim from the owner's flag — none decided):
- **🥼 Doctor-1** — a SEPARATE topic for the 1st doctor, behaving SIMILARLY to analyses (passport /
  send / receive / Q&A / files) → much code reused. How the doctor receives the girl (and
  her analyses?), how he returns a verdict (suitable / treatment / not-suitable), and how that drives
  the existing 🥼 stage — all to be decided. (Was LAB4 "doctor forwarding".)
- **«Другое»** — its logic is tied to the **1st doctor's verdict**. Exact meaning + screens TBD.
  (Overlaps the old LAB5 «Другое» = custom panels / analyses split across multiple labs — reconcile
  which «Другое» this is during the brainstorm.)
- **🥼🥼 Doctor-2 / donor** — the donor is sent ONLY to the 2nd doctor; the 2nd-doctor changes. Screens
  + routing TBD.

**Reuse is the prime directive** for §12: the doctor topic ≈ the analyses topic, so design it with
maximum reuse of the LAB engine, the shared `libs/` composer/renderer/rebuild (§2.2), and the
`libs/lab_link` contract (§2.1) — extended to cover doctor stages, not duplicated.

**Hard invariants that carry into §12** (do NOT break): the three-button confirm vocabulary
(`[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`, no custom labels); no pings / fully passive; managers
read-only in any partner group; partner surfaces in Uzbek; no `potential↔lab`/`potential↔doctor`
imports (drift-lock greps); a spec pair per touched feature.
