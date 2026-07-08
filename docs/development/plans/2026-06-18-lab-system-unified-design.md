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
> **STATUS: living design.** The manager analyses flow (D1–D8), the lab side (LAB1/LAB2), the **🥼 doctor
> conduit (1st + 2nd, §13)** and **«Другое» (§13.10)** are now **DESIGNED on paper** (this doc + the brain
> files). **NOTHING is built in code yet.** The only design gaps left (§13.10.3): the Б/А money scenarios,
> the outside consult, the after-treatment loop, and the exact 2nd-doctor screens. See the **DECISIONS LOG
> (§0a, 2026-06-25)** — it overrides anything below that conflicts.

## 0a. ЖУРНАЛ РЕШЕНИЙ (2026-06-25) — ПЕРЕОПРЕДЕЛЯЕТ всё ниже, что противоречит

Эти решения приняты с владельцем 2026-06-25 при разборе противоречий. Где текст ниже спорит с этим
журналом — **верен журнал**. (Полная инженерная раскладка удалена из дерева 2026-07-08, архив в git: `git show 0ccdf97d:docs/development/plans/2026-06-25-medtrack-conduit-reuse-plan-archive.md`.)

1. **Приход = явные кнопки лаборатории** `✅ Пришла` / `❌ Не пришла` (НЕ авто из первого бланка).
   Бланк-результат, брошенный ДО «Пришла» → ИИ отвечает «сначала отметьте Пришла» (не слотит, файл не
   теряется). Не-результат (чек/селфи/документ) → ИИ спрашивает «Для менеджера? Что передать?».
2. **Личный топик создаёт ЛЮБАЯ сторона**; `📂 Топик` на карточке доски = кнопка создания (создаёт, если
   нет; открывает, если есть). Лаборант может открыть топик девушки и написать личный вопрос по ней → её
   менеджеру. Нет карточки (не отправляли) → «❓ Общие вопросы».
3. **`send_to_doctor` = MCP-инструмент.** Лаборатория его НЕ видит (внешний партнёр, только своя часть).
   Внутри — детерминированный КОД: какой врач (суррогат→1й · донор→2й · оба→1й, потом на «подходит»→2й) +
   собрать все анализы + перевести узбекские бланки на RU + создать карточку у врача. КТО его запускает —
   см. #5.
4. **«Собрано» одобряет ИИ** (не голый счётчик): счётчик N/M считает код живьём, но финальное 🟢 «Собрано»
   ставит ИИ лаборатории, проверив, что набор реально полный и корректный (отметка одобрения → в аудит).
5. **Когда отправлять врачу:**
   - **Лаборатория собрала ВСЁ, ничего внешнего не нужно (чистый суррогат)** → отправка **АВТО** (триггер
     — одобренное лабораторией «собрано»), менеджера НЕ беспокоим. Делает НАША сторона (код + под-вызов
     перевода узбекских бланков), не сама лаборатория.
   - **Нужен ВНЕШНИЙ кусок** (нет флюорографии донора / менеджер догружает доп. анализы / заключения
     других врачей) → **менеджер ПОДТВЕРЖДАЕТ отправку** в нормализаторе (он и так в контуре — сам
     добавляет этот кусок); для донора ИИ просит флюорографию → сводка-подтверждение → отправка.
   - Авто-путь обязан иметь страховку от сбоя (очередь + ретрай + error-topic), иначе при падении
     Claude/Telegram девушка зависнет в «собрано» — детали в reuse-плане.
6. **Перевод узбекских бланков/заключений → русский** делается под капотом ВНУТРИ отправки врачу (§13.9d).
7. **Подписи анализов конкретные**; **УЗИ — по 5 типам** (малого таза / брюшной / почек+мочевой /
   щитовидки / молочных), НЕ общий «УЗИ». Видео матчится к конкретному(ым) слот(ам).
8. **Историю менеджер узнаёт у нормализатора** (`✍️ Написать`: «что было по анализам / у врача?») — у него
   полный HISTORY текущего цикла, он расскажет. Под-карточка Потенциальных = **только `[✍️ Написать]
   [◀ Назад]`, обе СИНИЕ**. (Открытый край: сброс бейджа 💬 привязан к открытию секции / ответу
   нормализатора — уточнить при дизайне бейджа.)
9. **Вердикт врача на КАРТОЧКЕ МЕНЕДЖЕРА (Потенциальные) = свободный ТЕКСТ в ▸**, БЕЗ типизированных
   кружков. Врач мог сказать что угодно и всё сразу (одобрение + лечение + пересдача анализов + внешний
   врач) — один кружок это не вмещает, поэтому это просто текст в ▸. Тип исхода (одобрил / лечить / отказ
   / ждём ещё) машина знает ПОД КАПОТОМ → ДИФ/вылет-гейт + глобальный СТОП при отказе показываются
   **СОСТОЯНИЕМ КНОПОК** (красные), НЕ кружком на 🥼. Стадия «у врача, ждём заключение» = 🔵 СИНИЙ (как у
   анализов). В списке (компактном) — 🥼 + дата (красный глобальный-стоп при отказе виден и там).
   **🟣 ФИОЛЕТОВЫЙ и ярлыки 🟢/🤒/🔴 на карточке менеджера УБРАНЫ.** (Подпись паспорта в ГРУППЕ ВРАЧА —
   отдельная партнёрская поверхность; короткое слово вердикта там остаётся, §13.7c/§13.9b.)
10. **Менеджеры в партнёрских группах = только наблюдатели** (`TopicGroupGuard`): кнопка → пропадающий
    тост «нет доступа»; текст → мидлвара удаляет + пропадающая подсказка.
11. **Тумблер `📎 Загрузить` УБРАН** — файлы кидаются напрямую, агент сам разбирает (§3.6).
12. **ЕДИНЫЙ принцип удаления топиков во ВСЕХ группах** (лаборатория + врач + будущие; один `libs/`
    движок топиков): личный топик удаляется **через 24 ч после последней активности**, но **НЕ пока раунд
    открыт** (лаборатория собирает / врач ждёт вердикт) и **НЕ пока есть неотвеченный вопрос менеджера**;
    восстанавливается 1:1 из БД по `file_id` (`📂 Топик` или новое сообщение). Лаборатория — топик на
    ОТПРАВКУ; врач — топик на ДЕВУШКУ (один на цикл, полная история, новейший раунд закреплён, имена только
    на переписке менеджеров, НЕ на файлах анализов). Цель — топики не накапливаются.
13. **Новый раунд = свежая карточка на доске, отправленная РЕПЛАЕМ на предыдущую карточку девушки**
    (единообразно обе доски — `🧪 Анализы` и `🥼 Заключения`) → на доске видна цепочка раундов
    (хронология). `📂 Топик` открывает тот же топик девушки/отправки. (Вариант A — новая карточка =
    сигнал «заметь новые анализы».)
14. **ЕДИНЫЙ формат карточки ▸ + меньше цвета (2026-06-25).** Текст в ▸ форматируется ОДИНАКОВО на всех
    поверхностях (врач / анализы / лечение / деньги) — структура как у экрана подтверждения: жирные
    заголовки (вердикт / «Лечение» / «Анализы»), каждое со своей строки, в конце жирная строка «что
    сделать/собрать» (для денег — куски для СВЕРКИ: фото карта+паспорт + скрин перевода бухгалтера, не
    «сколько переведём»); простыми словами, БЕЗ внутренних ярлыков (сценарии оплаты, имена флагов, «ночной
    аудит»). Канон — `formatting.md §8`. **Линия лечения 🤒 — БЕЗ красного:** 🟡 ЖЁЛТЫЙ пока активно
    (деньги в процессе — норма), 🟢 ЗЕЛЁНЫЙ когда завершено; что не хватает — в жирном тексте ▸, не цветом
    (владелец дальтоник). Красный остаётся только для терминального (отказ врача = глобальный стоп, не
    пришла). На менеджера ничего не вешается, пока реальный перевод не уйдёт сверх назначенного.

**Статус (правда):** лаборатория (LAB1/LAB2) + проводка менеджера (D1–D8) + врачебный конвейер (§13) +
«Другое» (§13.10) — **СПРОЕКТИРОВАНЫ на бумаге** (этот док + мозг-файлы). **В КОДЕ НЕ ПОСТРОЕНО.** Осталось
доспроектировать только §13.10.3 (денежные сценарии Б/А, внешний консультант, after-treatment, точные
экраны 2-го врача).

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

**Designed (on paper):** the manager analyses flow (D1–D8) + the lab board/topics/validation/Q&A + the
**1st & 2nd doctor conduit** (§13) + **«Другое»** (§13.10). **Not built in code yet.** Remaining design
gaps: §13.10.3 (Б/А money scenarios, outside consult, after-treatment, exact 2nd-doctor screens). The
**DECISIONS LOG (§0a)** is authoritative where the older body text conflicts.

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

- **Vision service (one universal document reader)** — a NEW shared service that reads an image/PDF with
  Opus and returns structured fields. A SINGLE universal reader brain (`docs/libs/vision/document-reader.md`)
  identifies the document **type** and extracts its fields — passport, analysis form, receipt, price list,
  card+passport, medical conclusion/certificate, transfer screenshot, ultrasound video — so there is one
  read-file tool for every document on both surfaces (per-type rule files can be added later, base + rules
  like the manager normalizer). The reader only EXTRACTS facts; judging (slot / match / fraud) is the
  operator's. Defensive JSON parse (strip ```json fences + `json.loads` + one retry). The operator brain
  (§3.16) calls it as a
  READ-FILE tool that opens a FRESH isolated session per file (parallel for many, lab pool §3.10) and
  returns structured TEXT — the operator never holds raw images in its own context (cheap: each image
  read once; accurate: no cross-file value mix-ups). Shared across surfaces: manager passport/receipts,
  lab бланки, doctor documents.
- **Q&A composer** — compose text+media → normalize/translate the text → confirm/edit/cancel → send
  by `file_id`. Used by BOTH the manager's `✍️ Написать` and the lab's native-reply answer (§5). Its
  brain rule is the SHARED `docs/libs/normalizer/messaging.md` — copied into EVERY surface's normalizer
  bundle by its setup script (manager analyses / lab / doctor-1 / doctor-2); each operator keeps only its
  own "is this a message?" decision + its routing, the mechanics live once in `messaging.md`.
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
`_t` pair for analytics). Bold = the title + «Как работать:»; italic = the sub-notes; program icons
verbatim from Potential (`render/list_view.py`): 🤰 surrogate · 🤰🥚 surrogate+donor · 🥚 donor.
`parse_mode=HTML`. **No upload toggle, no `Ответить` button** in the new model — the header reflects the
agent-driven flow: just drop files / just reply to a question.

```
**🧪 Анализы — доска заявок**

На каждую девушку, направленную на анализы, здесь появляется
карточка с фото паспорта. Работайте кнопками под карточкой.

**Как работать:**
1️⃣ Девушка пришла? → ✅ Пришла или ❌ Не пришла (спросим подтверждение).
2️⃣ 📋 Список — какие анализы нужны именно ей (с галочками: что уже сдано).
3️⃣ 📂 Топик — её личная тема. Просто скидывайте туда файлы (фото, PDF, видео УЗИ):
    • бот сам прочитает каждый файл, поймёт что за анализ (даже если в одном
      файле несколько; имя файла не важно), поставит ✅ в списке и ответит под файлом.
    • что не так — подскажет (старый бланк / чужое имя / не результат).
4️⃣ Когда собрано всё — отметится 🟢 Собрано автоматически.

❓ Вопрос от менеджера приходит сообщением — **ответьте на него реплаем**
(текст, фото, видео — что угодно), бот передаст менеджеру.

⏳ Если бот занят — файл всё равно примется и распознается чуть позже, ничего не теряется.

Программы: 🤰 суррогат · 🤰🥚 суррогат+донор · 🥚 донор
_набор анализов у каждой свой, смотрите 📋 Список в карточке._
```
_(The fence is an RU dev-reference; the lab is shown the UZ rendering — the `uz` side of the header
`_t(ru, uz)` pair. Verbatim UZ authored at the spec-sync FINAL task.)_

**Three topics per group (NEW — both partner groups identical):** `🧪 Анализы` (the board — cards only,
no typing), the per-send **personal topic** (files + Q&A), and `❓ Общие вопросы` (questions NOT about a
specific girl). The board is a dedicated permanent topic; «Общие вопросы» is likewise permanent.

**Card** = a **passport photo** message (identity is read off the passport — no name/age text in the
caption) + a short status caption + inline buttons. The bot edits the caption in place as status
changes. A re-send produces a brand-new card. Every caption opens with the **program icon** (🤰 /
🤰🥚 / 🥚 — icon only, no word). **Buttons are blue by default** (`styled_button(style="primary")`);
**no red anywhere**, the confirm yes/no is blue. The **ONLY green exception**: `📋 Список` turns green
when everything is collected (`active/done`). (The `📎 Загрузить`/`⏹ Остановить` toggle is REMOVED —
files are dropped directly, §3.6.) Captions are plain text. On-screen analysis names may be shortened;
full names live in §3.5.

The `N/M` counter (M = panel size, e.g. 28 for surrogate) and the 🟡/🟢 status come from collection
progress → **LAB2**; in LAB1 the board reaches "Пришла" + an open topic. **«Собрано» is reached
AUTOMATICALLY** by the counter (28/28) — there is no manual `🟢 Собрано` button.

```
1. Ждём
   [passport]  🤰 · 📅 12 июня · ⏳ Ждём
   [📋 Список]
   [✅ Пришла]   [❌ Не пришла]

2. Пришла · ждём результаты
   [passport]  🤰 · ✅ Пришла · 12 июня · ⏳ ждём результаты
   [📋 Список]   [📂 Топик]

3. Собираем
   [passport]  🤰 · 🟡 Собираем · 16/28
   [📋 Список]   [📂 Топик]

4. Собрано (AUTO at N/N)
   [passport]  🤰 · 🟢 Собрано · 28/28
   [📋 Список 🟢]   [📂 Топик]

   Не пришла
   [passport]  🤰 · ❌ Не пришла · 12 июня
   [📂 Топик]   ← ONLY if a topic already existed (rebuild history); else NO buttons
```

**Button behaviour:**
- **`[📋 Список]`** — toggle (`📋 Список` ↔ `📋 Скрыть`), identical on board card AND inside the topic:
  edits the caption to reveal/hide the program's panel as a **progress checklist** — an uploaded item
  gets a leading 🟢, a not-yet item is **plain text** (no `⬜` boxes). Blue while collecting, GREEN only
  when everything is collected. Surrogate = the 28 items (§3.5); ~880 chars fits the 1024 caption limit —
  if a panel grows past it, switch `📋 Список` to a separate message.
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
  by a **Redis lock**. Inside the topic there is NO upload button — files are dropped directly (§3.6).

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
anchor; its caption mirrors the board card 1:1 + a single `📋 Список` button (NO `📎` toggle):
- before arrival (topic created via a question): `🤰 · 📅 12 июня · ⏳ Ждём` — a file dropped before
  arrival gets a reply «🔴 Девушка ещё не пришла» (not slotted; arrival must be confirmed first).
- after arrival: `🤰 · ✅ Пришла · 12 июня · ⏳ ждём результаты` — files dropped here are parsed (§3.6).
The topic header and board card are the SAME dynamic render, kept status-synced (one `libs/` component,
reused as the manager-side card mirror too).

**LAB1 builds only:** create topic, post+pin passport with the board-mirrored caption + `📋 Список`,
navigate. The actual intake / validation / checklist = LAB2 (§3.6).

## 3.4. Topic lifecycle (ephemeral; DB is source of truth)

- **Source of truth = DB** (append-only events + JSONB snapshot: every slot + `file_id` + who + when +
  Q&A). The Telegram topic is a disposable rendering; `📂 Топик` rebuilds it 1:1 at any time.
- **Created** on first `📂 Топик` press OR first candidate-specific question.

**Deletion model — only TWO deletable states, plus a single "24 h after last activity" timer:**
- **ACTIVE incomplete collection (пришла → собираем, not yet 28/28)** → **NO auto-delete**, EVER. The
  delete timer does not even start until the round is collected. An abandoned half-collection just lives
  (it stays `🟡 Собираем N/M`; rare, cleaned by hand if it ever piles up — owner decision 2026-06-18,
  no inactivity timer for now).
- **Collected (28/28)** → **deleted 24 h after the LAST activity** (not a fixed 24 h-after-collected).
  Any later activity — a replace/add file, or a Q&A message — **re-arms** the 24 h from that moment.
- **`❌ Не пришла`** → **deleted immediately**. History stays in the DB; if a topic had existed (a
  pre-arrival question built one) the no-show card keeps `📂 Топик` so the exchange can be rebuilt.
- **Recreated topic** (via `📂 Топик`, or a girl-specific question after deletion — incl. for a no-show
  girl) → gets a **fresh 24 h-after-last-activity** timer, then deletes again. Never lingers.

**Question routing (one universal rule, no no-show special case):**
- A question **about a specific girl** → **HER topic** (created/recreated from the DB if it was deleted).
- A **general** question (not about a specific girl) → the **`❓ Общие вопросы`** topic.
- Rescheduling / a new round is NOT a "question" — the manager does it via Потенциальные (a new send =
  a brand-new topic); the dead no-show topic is never reused for that.

**Replace after collected — ALLOWED, append-only (owner decision 2026-06-18).** The lab may drop a
corrected/better form even after 28/28; the newest replaces by form date. "Collected" does NOT freeze
the round. EVERY action (upload, replace, Q&A, milestone) is a SEPARATE append-only event (event +
JSONB) — nothing is overwritten in place — so the full chronology (what was loaded, replaced, by whom,
when) is reconstructable. A replace counts as activity → re-arms the 24 h timer.
- **"Collected" (🟢) is sticky.** A lab member deleting their OWN Telegram message does not un-fill a
  slot (the bot captured the `file_id` on arrival). No 🟢→🟡 rollback; a replace is a NEW event.

**Reliability — the topic ALWAYS gets deleted, never litters the group:**
- **Only the bot deletes topics.** The timer lives in **Redis** (fast path, survives restart).
- **DB-fallback sweep.** A periodic sweep also queries the DB (`last_activity + 24 h < now` for collected
  rounds) — so even if a Redis key is lost (flush/crash), the overdue topic is still cleaned. DB is the
  truth, Redis only accelerates.
- **Startup sweep.** On boot, delete any topics that came due while the bot was down.
- **Delete-fail handling.** `deleteForumTopic` error (bot kicked / lost rights) → catch, log to the error
  topic, KEEP the "to-delete" mark, retry next sweep; "thread not found" = treat as already-deleted +
  clean the mark (no crash).
- **Race guard.** A question arriving exactly as the sweep fires → a per-send **Redis lock** (`SET NX`)
  serializes create vs delete; the sweep re-checks "any fresh activity?" before deleting.
- **`📂 Топик` rebuild** re-posts each file by `file_id` (valid even after deletion). A stale `file_id`
  → "файл недоступен" placeholder + log; never crashes the rebuild.
- **Board lives in a dedicated PERMANENT topic; General is hidden** (§3.2). Primary protection =
  permissions: `can_manage_topics` granted ONLY to the bot; lab employees are regular members. Safety
  net: if the board topic is deleted (only the group owner can), the next post catches "thread not
  found", auto-recreates the board + updates the stored id AND alerts the error topic.
- **Per-card cleanup = delete-only, deferred.** Telegram has no per-message hide/collapse — only delete.
  Hiding COMPLETED cards on the board is **deferred to the wiring phase**, when the candidate card
  becomes the entry point instead of the board message.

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
(Donor eligibility — age 18–31, BMI, no chronic/genetic disease, own healthy child — are requirements,
NOT uploadable slots.) The УЗИ items may arrive as a video (one slot, by `file_id`). All names are
editable config.

## 3.6. File validation & intake (LAB2 — the core of the topic)

**NO upload button, NO toggle, NO mode.** Files are dropped DIRECTLY into the personal topic; an
**agent-orchestrator** routes by Telegram content type — a document/photo/video → the vision parser
(analysis form or УЗИ); a native reply to a question → the Q&A path (§5); free text → routed by meaning.
The receiving toggle (`📎`/`⏹`) and the 3-mode content rule are GONE — the agent classifies instead.
- Before arrival is confirmed, a dropped file gets a reply «🔴 Девушка ещё не пришла» (not slotted).
- Intake is **passive** (no FSM), so a manager question and a file upload never collide; multiple lab
  members can drop files in parallel.
- The agent decision is **content-type first (Telegram says file vs text — no guessing)**, then the
  vision parser decides «is this an analysis form?» — never a blind guess on whether to slot or reply.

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
  🟢 hers + >1 week, ≤2 months (stale note)    → fill WITH a caveat flag (recorded — accepted-but-stale; STILL green)
  ⛔ >2 months / foreign ФИО / not in panel    → NOT slotted, flagged — file STAYS for history
  ⚠️ not a result / can't recognize (d)        → flag «не результат» → lab re-sends clearer
  🔁 duplicate                                 → flagged «дубль», freshest kept
  → every file's full trail → JSONB (audit)
  → completeness: recompute; all slots filled → 🟢 AUTO «Собрано» (no manual button)
```

- **No manual picker.** Either Opus recognizes it (accept) or it isn't a valid result (`⚠️` flag,
  re-send). **AI unavailable / budget exhausted is NOT a manual fallback:** the file is accepted +
  **queued** (`⏳ ждёт распознавания`) and auto-recognized when the service returns.
- **Classify by CONTENT, ignore the filename** (a file named `сахар` was actually a Коагулограмма).
- **One file → MANY slots; store EVERYTHING.** `гормон.pdf` = Пролактин + Т4 + ТТГ (+ Т3); `торч.pdf`
  = 5 items; `пцр.pdf` = 5 infections — so ~15 files cover the 28-item panel. Opus returns structured
  JSON per file: `{analysis_types[], patient, date, parameters:[{name, value, unit, reference, flag}]}`.
  The bot fills every covered slot and stores ALL parameters (even off-panel, e.g. Т3) — an extra
  parameter NEVER rejects the file. The accepted reply's status line is `🟢 Принят`; the model's
  "what I saw" line below it names the recognised analyses (hybrid reply, §3.7).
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

**Video (the agent routes video → УЗИ slot by content type):** needs a **local Bot API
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
  question), the bot ALSO edits that live topic header from `⏳ Ждём` to `✅ Пришла · ⏳ ждём результаты`.
- **No-show** (`❌ Да, не пришла`) → board caption → terminal; the topic is DELETED.
- **File finished** → topic header counter ticks AND the board mirror is edited (counter-change only).
- **Queued file (`⏳ ждёт распознавания`)** → counter does NOT move; the topic header may sit on
  `⏳ Проверяю N/M` while the board shows the last `🟡 Собираем N/M` — expected, NOT a desync; both
  reconcile when the file resolves. DB snapshot is the truth; `📂 Топик` rebuild restores both.

**Per-file reply — HYBRID (in the topic, under each file via `reply_to_message`).** ONE reply per file,
edited through stages: `⏳ Загружаю…` → `🔎 Распознаю…` → result. **No running dots per file** (28
parallel animations would hit flood limits). Video stages: `⏳ Загружаю видео…` → `🔎 Проверяю УЗИ…`.
The final reply is **two lines: a FIXED status line (icon + code, set by CODE from the structured
result — reliable for slots/counter) + a MODEL line «what I saw» (Opus, free Uzbek description).** The
status anchor is never free-text; the description is always the model's. Examples (RU dev-reference):

| Status line (code) | Model line «what I saw» (example) |
|---|---|
| `🟢 Принят` | `гормоны: Пролактин, Т4, ТТГ` |
| `🟢 Принят, старше недели` | `кровь, бланк от 15.05` |
| `⚠️ Не результат анализа` | `вижу: чек об оплате` |
| `⛔ Не зачтено — другое имя` | `в бланке: Иванова М.` |
| `⛔ Не зачтено — старше 2 месяцев` | `бланк от 12.01.2026` |
| `⛔ Не зачтено — нет в её списке` | `{что распознал}` |
| `🔁 Дубль` | `{что распознал}` |
| `🟢 Принят` (видео) | `видео УЗИ` |
| `⚠️ Это не видео УЗИ` | `{что увидел}` |
| `⏳ ждёт распознавания` | — (AI down/queued; no model line) |

🟢 = counted (fresh OR stale, both fill a slot); ⚠️ = not a result (re-send); ⛔ = not counted (foreign /
>2 mo / not in panel); the file is NEVER deleted in any case.

## 3.8. Topic content guard (agent-driven, no modes)

The 3-mode receiving toggle is REMOVED. `TopicGroupGuard` now only enforces **access + junk-cleanup**,
not an upload mode:
- **Access** — only the `laboratory` role acts in the group; a non-`laboratory` press/message → toast or
  delete + hint «🔴 У вас нет доступа» (managers are read-only observers).
- **In the BOARD topic** — bot cards only; any text is deleted + hint «Пользуйтесь кнопками 👇».
- **In a PERSONAL topic / «Общие вопросы»** — a `laboratory` member may send ANY content; the
  **agent classifies it** (file → parse; reply-to-a-question → Q&A; free text → route by meaning).
  Nothing is blocked by a mode; nothing collides — intake is passive, there is no FSM.

## 3.9. Access matrix — who presses what

**ALL bot buttons (board + topic) are pressable ONLY by the `laboratory` role.** Non-`laboratory` press
→ toast «🔴 У вас нет доступа». Owner can act for testing.

| Surface · button | Who | When | Result |
|---|---|---|---|
| Board `📋 Список` | laboratory | any | toggle checklist (🟢/plain), green when collected |
| Board `✅ Пришла`/`❌ Не пришла` | laboratory | "Ждём" only | yes/no confirm (in-place, blue) |
| Board `📂 Топик` | laboratory | a topic exists | jump / rebuild-from-DB |
| Topic `📋 Список` | laboratory | any | same as board |
| Drop a file in a topic | laboratory | after Пришла («🔴 ещё не пришла» before) | agent parses → hybrid reply (§3.7) |
| Reply to a question | laboratory | a question exists | agent translates → delivers to the manager (§5) |
| Any bot button | NOT laboratory | any | toast «🔴 У вас нет доступа» |
| Text in the **board** topic | anyone | any | deleted + hint (lab «Пользуйтесь кнопками 👇», other «🔴 нет доступа») |
| Content in a **personal** topic / «Общие вопросы» | laboratory | any | agent classifies (file / reply / text), §3.8 |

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
- **Replace/add after "collected"** — just drop the new file into the topic; the agent re-parses and the
  newest replaces by form date (no toggle, no special button).
- **Concurrency — SEPARATE pools (decided 2026-06-17).** One `claude_agent_sdk` CLI = one file at a
  time; parallelism = more processes (`asyncio.gather`). Today ONE global semaphore (`_QUERY_SEMAPHORE=2`
  in `libs/llm/engine/claude_process_manager.py`) is shared by normalizer + assistant → a lab batch would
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
- Personal-topic content is agent-classified (§3.8). Denied attempts logged (`access_denied`). Bot must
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
- **Agent-orchestrator content routing** — files vs reply vs text classified by the agent (content type +
  Opus), NOT a mode toggle; `TopicGroupGuard` only does access + junk-cleanup (not the FSM-keyed filter).
- **Claude vision + JSON** — verified 2026-06-17; defensive parse; native `anthropic` SDK NOT needed (no `ANTHROPIC_API_KEY`).
- **1/hour error throttle** — `TelegramErrorHandler` dedups identical consecutive only; needs a timestamp throttle.
- **Redis lock** — `SET key NX EX` for first-create race (no true distributed lock today).
- **`laboratory`↔lab scoping** — `managers.role` has no scoping column; needs a binding (migration).

## 3.14. Dependencies & `.env`

- **LAB1 — NO new pip/system deps.** Only Telegram infra (forum supergroup + bot admin
  `can_manage_topics`). `.env`: `LAB__<LABNAME>_GROUP_ID`, `LAB__<LABNAME>_BOARD_TOPIC_ID` (or a `lab`
  config table — decide at Plan).
- **LAB2 — NEW deps:** `ffmpeg` (add to `deployment/prod/Dockerfile`); local `telegram-bot-api` container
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

## 3.16. Lab operator (the lab normalizer) — architecture (2026-06-24)

The AI that runs inside the lab group. Consolidates the pieces scattered in §3.6 (intake), §3.7 (per-file
replies), §3.8 (content guard) and §5 (Q&A) into one operator model — they are cross-referenced, not
re-described.

**One brain, a SEPARATE session per topic.** One rule set (one brain); each girl's personal topic and the
`❓ Общие вопросы` topic is its OWN seat (its own session). The SAME brain pattern is reused by the doctor
group later — only the surface/context + `OUTPUT-LANGUAGE` differ (lab = uz). Reuses the existing Opus
engine (`claude_process_manager` / `claude_agent_sdk`); the brain file is English-only.

**Reading files = a TOOL the operator calls, never inline.** The operator never reads images in its own
growing context. When files arrive it calls a **read-file tool** that opens a **fresh isolated session per
file** (parallel for many, from the lab pool §3.10) and returns the structured result as TEXT. Two wins:
cheap (each image read exactly once, never re-sent in the operator's context) and accurate (no cross-file
value mix-ups — «гемоглобин 180 — на этом бланке или на прошлом?»). This is §3.6's "one stateless Opus
call per file, run in parallel" re-framed as an operator-callable tool — it IS the §2.2 shared vision
service, and the SAME tool serves every surface (manager passport/receipts §4.2, lab бланки, doctor
documents §13.9d).

**Acting = tools too.** `record-analysis` (slot a recognized form into the panel) · `deliver-to-topic`
(post a cleaned message into a topic / as a native reply). Vision = the model's eyes (inside the spawned
read sessions); the tools = its hands.

**Confirmation rule.** A recognized **analysis form is the ONLY thing that commits WITHOUT confirmation** —
it is auto-slotted and the operator posts a per-file reply under it (`🟢 принял: гормоны Пролактин, Т4,
ТТГ`, §3.7); reading is parallel/bulk, so a blocking confirm is impossible AND unwanted — the per-file
reply IS the feedback (misread → re-send). **Everything else is a message → it goes through the normalizer
confirm** (`✅ Подтверждаю / ✏️ Исправить / ◀ Отмена`).

**The dispatcher — one path, no second machine (owner 2026-06-24).** The operator judges each arrival:
- **Files alone** → read-file tool. A **form** → slot (no confirm). **Not a form** (receipt / selfie /
  document) → NEVER a verdict «это не анализ»; instead the operator asks «Для менеджера? Что передать?» or
  waits briefly for an explanation.
- **File then text arriving separately** → **bundle** (склейка) the file + the text into ONE message; the
  confirm screen shows the bundle so the human verifies it joined correctly.
- **swipe-reply = «вот к этому»** — binds the message to whatever it points at, a question OR a document
  (e.g. the doctor swipe-replies a forwarded form with «что это значит?»).
- **Genuinely unsure** → ONE short question, never a wrong "not an analysis" verdict.

**Two seats:**
- **Girl's personal topic** — memory = THIS girl's topic history (uploads, Q&A, statuses), TEXT only (no
  raw images). Reads + slots her бланки; answers HER manager.
- **`❓ Общие вопросы`** — no specific girl → no slotting. Memory = ALL managers' general questions (each
  carrying the asker's name) + their answers, so the operator routes an answer back to the manager who
  asked. A lab-initiated general message (not an answer) → the operator asks «Кому передать — всем
  менеджерам или конкретному?» → all / by name.

**Answer ↔ manager binding:** swipe-reply (strong) → the exact question + its manager; else match against
the topic history; unsure → «Это ответ на вопрос Айнуры “…”?»; the operator may also remind the lab of
still-unanswered questions.

**Cleanup (like Потенциальные §5).** The draft input + the confirm card are transient — deleted after `✅`;
only the clean final message (a native reply in the topic) stays. The DB stores ONLY the final normalized
message (+ `file_id`s), never the drafts.

**Brain files (written 2026-06-24, English, tools-on setup):**
`docs/lab/system/normalizer/lab-operator.md` (the operator). The read-file tool's per-file prompt is the
SHARED universal reader `docs/libs/vision/document-reader.md` — one reader for every document type
(passport / analysis form / receipt / price list / card+passport / conclusion / transfer screenshot /
ultrasound), used by lab + manager analyses (§2.2); it only extracts facts, the operator judges. A
non-form file → the operator asks immediately «For the manager? What to pass on?» (no wait-timer); the
lab's reply bundles into one message.

**Plan requirements the brain DEPENDS on (plumbing — not brain logic, must be built right):**
1. **STATE carries the passport full name + today's date** (girl's topic) — else name-match and freshness
   cannot run.
2. **HISTORY marks each manager question open/answered** — else answer-vs-new-message is guessed for
   free text (a swipe-reply is the reliable anchor; free text is not).
3. **Name→panel-slot matching** — the form may name an analysis differently than the panel; the panel must
   be in the operator's context and matching is fuzzy. The main slotting-accuracy point.
4. **Confirm ownership in a shared group** — several lab members; a message's confirm belongs to the
   member who started it, so another can't press `✅`.
5. **Vision form/not-form is best-effort** — a foreign/odd form may be misjudged → the operator asks «for
   the manager?» instead of slotting. Mitigated by the per-file reply + re-send. An honest limit, not a bug.
6. **Reply-to-document resolution** — when a message is a swipe-reply to a previously-posted document
   (`reply_to_message`), the handler resolves it → the referenced document → feeds its content (read-file
   or from the snapshot) to the operator WITH the text, and carries the reference through delivery so the
   recipient's operator has it too (the «лечит трихомониаз» replying to an analysis photo case).
7. **One history source, role-scoped slices** — ONE source (`candidate_events`, current cycle), but each
   OPERATOR gets the slice for its ROLE: the **manager** — everything; the **doctor** — the medical
   history (analyses values/deviations, verdicts, treatment, his Q&A); the **lab** — ONLY its own part
   (its uploads + its Q&A). The lab is an EXTERNAL partner (not our staff) and **must not see onward
   routing or the doctor's decisions** — it knows only: upload analyses, answer questions, ask questions.
   The per-file READER gets no history (one file, clean session). A piece **closes when its result
   arrives** (the complement of analyses.md CLOSING).
8. **Old manager-entered doctor actions are superseded by the conduit** — `actions.md` («doctor rejected
   the candidate» / «reschedule doctor visit» / «second doctor rejected» / «reschedule second doctor
   visit») and `pipeline-knowledge.md` §6–7 describe the manager ENTERING the verdict. In the conduit the
   manager enters nothing — the doctor GROUP produces the verdict and the partner-group events set the
   statuses (came / no-show / collecting / awaiting-verdict). Reconcile (trim/rewrite those) **at build /
   Execute**, NOT now — the old flow still runs in production until the conduit ships.

---

# ПОТЕНЦИАЛЬНЫЕ SIDE (manager wiring) — from 2026-06-17 (D1–D8)

How a manager works with the lab *from the candidate card*. This is the **producer** for the lab side
above. The whole manager-facing flow (D1–D8) is DONE.

## 4.1. D1 — The 🧪 stage: one «✍️ Написать» entry (unified, no program buttons — decided 2026-06-23)

The program-choice screen's program buttons are REMOVED. Tapping `[🧪 Анализы]` opens a single text
surface: a slim header (`👩 name`, age, city, `🎯 program` if set) + one bold prompt +
`[✍️ Написать] [◀ Назад]` — no other buttons (no program buttons, no `❓ Другое`).

Everything — choosing the program, the passport, the date, re-takes, switches, outside consults,
reschedules, cancels, lab messages, and the money around them — is driven by ONE unified **analyses
normalizer** from the manager's free text + HISTORY + CURRENT STATE. The full brain logic lives in
`docs/potential/system/normalizer/analyses.md`; the per-program analyses lists + transition deltas in
`program-panels.md`. This design doc describes the manager-facing behaviour; the judgment lives in the
brain file (no duplication).

**What moved from buttons into the normalizer (no longer UI mechanics):**
- **Program choice** — no program set → the bot asks for it first and proceeds with nothing else; on a
  valid choice it calls set/switch-program. (The old 🤰 / 🥚 program buttons are gone.)
- **Donor invariant** — enforced in text (no donor if passport age > 31, or a 2nd-doctor donor
  rejection), not a red button. The instant visual donor guard is deliberately given up.
- **Program lock / switch** — a program in flight is not re-picked on a whim; a switch
  (donor ↔ surrogate ↔ both) happens only when the collected analyses complete the target program's set
  (`program-panels.md`), via set/switch-program. (Supersedes `pipeline-knowledge.md` «the LATEST round's
  choice wins» for the active-cycle case — reconcile in that brain file.)
- **«Другое» / re-take / consult** — there is no separate `❓ Другое` button; the same `✍️ Написать` entry
  handles it, the normalizer routes by intent + HISTORY.

**Passport reuse on a repeat round (freshness-tied):** a passport submitted within ~2 months is reused
(the normalizer asks only the date); after ~2 months it asks for a fresh photo. Mirrors the
analyses-validity threshold.

This replaces the former button-based §4.1 + §4.1b. The producer mechanics (passport vision, identity
matching §4.3, dispatch §4.4) stay valid — they are now entered through the `✍️` text flow, not a button
tap.

## 4.2. D2 — Producer flow: the 🧪 stage sends the girl to the lab

**UPDATE 2026-06-23 (unified entry):** there are no program buttons (§4.1). The producer is driven by the
one `✍️ Написать` analyses normalizer (`analyses.md`) — the manager states the program in text, sends the
passport, and gives the date; the same compound flow, just entered by text, not a button tap. The
passport recognition (D2a), confirm (D2c), apply (D2e), matching (§4.3) and dispatch (§4.4) MECHANICS
below stay valid; only the program-button entry is gone. The donor age re-check (D2e+) stays as a
normalizer rule (refuse donor if passport age > 31), not a red button.

Entering the 🧪 producer turns the appointment into a compound flow that also creates the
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

**D2e+ — donor gate RE-CHECK after the passport (two checkpoints, owner 2026-06-18).** The program is
chosen BEFORE the passport, but the passport OVERWRITES the age (from DOB). So the donor age gate runs
TWICE with the SAME logic: (1) at the program choice (anketa age, §4.1); (2) **right after the passport
applies** — if a donor-containing program was chosen AND the PASSPORT age > 31 → the normalizer
**refuses donor** and tells the manager she can go only as surrogate (the manager states surrogate in
text — no buttons, §4.1). No dispatch happens. The passport is the final, authoritative age — donor
can't slip through on a stale anketa age.

**D2f — lab message via the text normalizer (new ACTION).** The optional lab message reuses the
text-normalizer brain with a NEW ACTION key `lab message` — clean/format the free text → RU+UZ; the lab
sees the UZ side, the card/analytics keep RU. Standard normalizer cases inherited; whether
`❓`-clarification applies here is an open item.

## 4.3. D3 — Identity matching (two independent checks; both use the three standard buttons)

**Forward-looking (2026-06-23):** the stored passport keys (number, DOB, name) let a FUTURE phase
unify several records that are really one girl — a changed phone → duplicate call-list records, or a
changed surname — and link her history across pipeline cycles into one medical + treatment history.
Not used now; for now we only make sure the keys are stored correctly so that later merge is possible.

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
"submitted"). The OLD gated `📅 Перенести` / `❌ Не пришла` buttons are **GONE** — every manager reaction
(reschedule / close-no-show / question to the lab) now goes through the single **`✍️ Написать`**
text-normalizer entry (the agent routes by meaning; D5b below). Sub-card grid:
```
[ ✍️ Написать ]   [ ◀ Назад ]
```
(Обе синие. Историю менеджер узнаёт у нормализатора через `✍️`.)

**Colour rule of the 🧪 line after dispatch** (line is `{circle} 🧪 {date} {suffix}`, space-joined, no `·`):

| Situation | Circle | Line |
|---|---|---|
| Dispatched, day not yet here | 🟡 yellow | `🟡 🧪 25 мая через 7 дн.` |
| Day here/passed, lab silent | 🟠 orange | `🟠 🧪 25 мая ⚠️ 3 дн. назад` |
| Lab pressed «пришла» (came), arrived TODAY | 🔵 blue | `🔵 🧪 сегодня сдаёт анализы` |
| Lab pressed «пришла» (came), N days ago | 🔵 blue | `🔵 🧪 25 мая ждём результат 2 дн.` (arrival date + days waiting; NO ⚠️, NO dot — collection over days is normal, not overdue; manager-independent → BLUE) |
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
manager reacts via `✍️ Написать` (D5b). The lab's `lab_no_show` event stays in history/report even after.

**Why no-show is a signal, not an auto-close:** it needs the manager's reason + decision (reschedule
vs close) and a record visible in list + card + report; "collected" is unambiguous so it auto-closes.

**New events the lab→potential sink writes** (catalogued at spec-sync in `system/events-catalog.md`):
`lab_came` (→ 🔵), `lab_no_show` (→ 🔴 signal); the collected milestone reuses the existing
`analysis_submitted` (+ a `deviations` payload key). Exact names finalized at Plan/Execute.

### D5b — manager reactions via `✍️ Написать` (text normalizer, NO buttons, NO calendar)

Every manager reaction on a dispatched 🧪 — reschedule, close-as-no-show, or a question to the lab — goes
through the SINGLE `✍️ Написать` entry. There are NO `📅`/`❌` buttons and NO calendar; the agent routes
by meaning, the date is extracted from the text. Pattern = the EXISTING coke-extend flow
(`coke_extend_flow.py`): text → CLI normalizer confirm → direct save → `repost_main_card_fresh` (the old
card + CLI clutter deleted, a FRESH card re-posted at the bottom = "last message becomes the card").

- **Entry/prompt:** `✍️ Написать` → buttons vanish, bold prompt **«Напишите своими словами — что сделать
  или передать лаборатории»** + `[◀ Отмена]`.
- **Normalizer behaviour is REUSED AS-IS (not redesigned)** — see "Normalizer reuse" note at the end of
  §5: it VALIDATES sufficiency/completeness and **asks a `❓` question** if the input is too sparse
  (a real dialog, not a one-shot), writes the full proper formulation, **bolds what IT deems key**, and
  any translation is FAITHFUL (invents nothing). Same brain as Потенциальные today; we only add the
  OUTPUT-LANGUAGE per surface + domain skills.
- **Confirm = a plain natural sentence** (the normalizer expands the manager's terse input into a full
  reason), key part **bold**, NO `Причина:` labels / NO status icons, + «Подтверждаешь?» +
  `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`. Examples (manager types telegraphically, normalizer
  elaborates):
  - reschedule → «Перенесём анализы на **30 мая**. Девушка заболела, визит перенесён.»
  - close → «Закроем анализы — **не пришла**. Передумала идти.»
  - question → «Передам лаборатории: «**готов результат?**»»
- **On `✅`:** apply + `repost_main_card_fresh`; **`✅ → main card`, `◀ Отмена → 🧪 sub-card`** (the
  established SAVE→main / CANCEL→source convention). Effects:
  - reschedule → line `🟡 🧪 <new date>`, reason in the `▸` expandable; a NEW lab приход opens lab-side
    (fresh board card + topic); the old send stays as history.
  - close → line `❌ 🧪 <close date>` (date from text / today), reason in `▸`.
  - question → status unchanged; delivered to her lab topic (translated to UZ); lab badge on her side.
- **Date — from text, NO calendar** (this surface): the appointment/close date is extracted by the
  normalizer; the confirm shows it ABSOLUTE + weekday; missing date → the `❓` dialog asks for it; «today»
  anchored to Tashkent. (Same as the §4.2 producer date handling.)
- **Gate REMOVED (owner decision 2026-06-18 — option A, "free"):** the manager may write «не пришла» /
  reschedule at ANY time; there is no «лаборатория ещё не отметила неявку» block. The confirm step is the
  safety net; a rare conflict with a lab «собрано» is acceptable (the agent still shows the confirm).

## 4.6. История менеджеру — у нормализатора

Менеджер узнаёт, что было, спросив нормализатора (`✍️ Написать`: «что было по анализам / у врача?») — у
него полный HISTORY текущего цикла, он расскажет. Под-карточка = `[✍️ Написать] [◀ Назад]` (синие).
Восстановление удалённого топика партнёра по `file_id` — отдельный `libs/` механизм (§2.2).

## 4.7. D7 — Q&A entry on the manager side

Covered in the consolidated §5 (Q&A). The manager's entry point: the `✍️ Написать` button on the active
🧪 sub-card (and the 🧪 entry screen, §4.1).

## 4.7a. Unseen-message indicator (💬) — tab + list + card (3-row tab layout)

The bottom tab row (`build_tab_row` in `libs/templates/main_keyboard.py`) changes from **one row of three
emoji** to **three rows** (still emoji-only, no words), and the 💎 (Потенциальные) tab carries a badge
when a partner (the lab now, the doctor later) has written to the manager and he has not yet looked:

```
no unseen messages              3 girls with an unseen message
[📞]                            [📞]
[💎]                            [💎 💬3]
[❓]                            [❓]
```

- **`💬N`** (chat-bubble + count, owner-chosen 2026-06-24) = the number of GIRLS with an unseen message
  from a partner (an answer to the manager's question OR a partner-initiated message) that the manager has
  NOT yet opened. **ONE generic "you have a message" icon** covers every partner group — lab now, doctor
  later — deliberately NOT `🧪` / not per-group (so a second icon is never needed). It is about MESSAGES
  (Q&A) only — analysis / verdict statuses (пришла / собрано / не пришла / подходит …) do NOT touch the
  badge (those are seen passively on the card). **No `❌` / no-show icon** on the tab (owner 2026-06-18).
**Per-girl indicator (the SAME 💬, propagated down every level so the manager always sees where to drill,
owner 2026-06-24):**
- **List row** — right of the name, space-separated: `👩 Камила Каримова 💬2`.
- **Card — main button** — analyses / doctor / treatment sit behind the track-B button `🧪🥼🤒`; if any of
  them has an unseen message, that button carries the bubble: `🧪🥼🤒 💬2`.
- **Card — sub-card** — inside, the specific section's button carries it: `🧪 💬` (analyses) / `🥼 💬`
  (doctor) / `🤒 💬` (treatment) — so he opens the right section, then `✍️ Написать`.
- **Count rule everywhere:** one unseen → `💬` (no number), two+ → `💬N`. (On the tab N = number of
  GIRLS; on a girl's row/buttons N = her own unseen messages.)

- **Reset = on READING, NOT on opening the card** (supersedes the earlier "reset on opening her card").
  "Reading" = **opening that section's sub-card** (where the message is shown) OR the normalizer surfacing
  it in a `✍️` conversation; that clears the section's bubble; when all of a girl's sections are read → her
  list bubble disappears and she drops from the tab count `N`. (Exact read-trigger finalized at badge design.)
- **Pull, not push** — the badge is only visible when the manager himself opens the bot; nothing is
  pushed to him (the no-pings invariant holds — owner re-confirmed 2026-06-24, option (a)).
- **Colours/blocking unchanged** — active tab green, inactive blue, blocked red (`build_tab_row` logic);
  only the layout (1→3 rows) + the `💬N` badge on 💎 are new.
- **Shared surface** — `build_tab_row` is in `libs/` and shared by обзвон + потенциальные + qa; the
  1→3-row change affects all three surfaces (intended).
- **State** — the per-manager "unseen partner messages" set (which girls) lives in Redis/DB so it survives
  a restart; the lab/doctor Q&A sink adds a girl on a new message, the card-open handler removes her.

## 4.8. D8 — Cross-project edge cases (from existing Потенциальные mechanics)

- **#2 — reschedule / no-show via `✍️ Написать` (no buttons, no gate).** Superseded by D5b: the old gated
  `📅`/`❌` buttons are gone. The manager writes free text; the agent routes:
  - reschedule → a NEW приход = a fresh lab send (new board card + new topic; the old send is NOT re-dated).
  - close → `❌ 🧪`, date from text / the day the manager closed it.
  No «лаборатория ещё не отметила неявку» gate (option A, free) — the confirm step is the safety net.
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
  send; a new round comes only via `✍️ Написать` (a new приход / re-take).

## 4.9. Resolved-inline micro-decisions + sending-half file map

**Resolved inline (for the record):** past dates allowed (no new restriction); double-tap `✅` → handled
by `ThrottleMiddleware`; repeat `[🧪]` while active = N/A (§4.8 #6); the «Другое» / re-take path is the
same `✍️ Написать` entry (§4.1, brain in `analyses.md`). The `❓`-clarification turn DOES apply to the
lab-message / Q&A normalizer (resolved 2026-06-18 —
the normalizer's validate→❓ behaviour is reused everywhere, §5). **No calendar anywhere on the manager
analyses surface** — all dates come from text (§4.2 producer, D5b reactions).

**File map — sending half (proposed; refined at Plan):**

Normalizer engine (reused; little/no change):
- `potential/flows/text_input_cli.py` — the normalizer flow; the producer flow calls it for the «lab
  message» step.
- `libs/flows/text_input_llm.py` — library input router (as-is).
- `libs/llm/engine/claude_process_manager.py` + `claude_runner.py` — Opus engine + animation (reused);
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
is normalized (cleaned + translated to the partner's language); the partner's ANSWER text is translated
to the MANAGER's language (both RU+UZ stored); MEDIA (photo / document / video) passes through as-is by
`file_id`. So both directions go through the normalizer; only media is raw. (Lab = UZ; doctor = RU.)

**Entry — `✍️ Написать` button:**
- Program-choice screen: `[✍️ Написать]`.
- Active 🧪 sub-card: `[✍️ Написать] [◀ Назад]` (обе синие).

**Routing (the question's destination):**
- ABOUT this girl, **already dispatched** (active send) → HER per-send topic. If the topic doesn't exist
  yet, the bot creates it on this message.
- ABOUT a girl **NOT yet dispatched** (no send/topic exists) → **`❓ Общие вопросы`** (there is no send to
  attach to; owner 2026-06-18). A topic is born only on dispatch.
- GENERAL (not about a specific girl) → the partner group's permanent **`❓ Общие вопросы`** topic
  (NOT the board — the board is cards only). The agent routes by meaning; `✍️ Написать` from a dispatched
  card → her topic, from the program screen / a not-yet-dispatched girl / general entry → «Общие вопросы».

**Manager → lab composer (the SHARED libs mechanism):**
- `✍️ Написать` → normalizer-style: «Напишите лаборатории» + `[◀ Отмена]`.
- Content rule (`ContentFilterMiddleware`, state allows `{text, photo, document, video}`); anything else
  (sticker / voice / gif / гео) → delete + hint «✍️ Можно текст, фото, документ или видео».
- Manager sends text and/or media → the TEXT is normalized (clean + RU+UZ), MEDIA kept as-is by
  `file_id` → confirm card (media + normalized text + «Подтверждаешь?» + `[✅ Подтверждаю] [✏️ Исправить]
  [◀ Отмена]`). `✏️` → adjust → re-confirm. `✅` → posted to the lab (her topic / «Общие вопросы»),
  prefixed with the **manager's name only**; the lab sees the UZ side. `◀ Отмена` → card.

**SYMMETRIC composer — SAME `✅ Подтверждаю / ✏️ Исправить / ◀ Отмена` on BOTH sides.** The key that
makes a confirm useful for the lab: **the confirm card shows the cleaned text in the SENDER's OWN
language** (manager confirms RU/UZ per his UI; lab confirms the cleaned **Uzbek** — its own language, so
it CAN verify it). Translation to the recipient's language happens AFTER `✅`. One composer for everyone
(manager, lab, later doctor) — only the language differs. (This SUPERSEDES the earlier "no buttons on the
lab side" idea — buttons return, because the confirm is in the lab's own language.)

**Lab → manager answer — native reply (binding) + the symmetric composer:**
- The bot posts the question as a normal message in the topic (manager's name + the question).
- The lab answers by a **native Telegram reply** (swipe-reply) on that question — this is how it binds
  «which question» (Telegram delivers `reply_to_message`, zero guessing, no extra button). A message with
  no reply = a free note/comment to the manager.
- The composer then cleans the answer → **confirm card in Uzbek** (`✅/✏️/◀`) → on `✅` the bot
  **translates to the MANAGER's language** (RU+UZ stored), media as-is → delivers to Потенциальные
  (passively, no ping), posting it as a reply to the original question. The exchange stays in the topic.
- **Smart router (Opus, fed the open-questions list + which analyses arrived):** if the lab packs a
  verdict/comment AND answers to 2 questions in ONE message, the agent **splits it into N parts** and
  delivers each to the manager **as a reply to its own question**; if unsure which question → it asks
  the lab a short «Это ответ на «…»?»; it can also **remind** the lab of still-unanswered questions
  (the lab decides whether to answer). Two deterministic anchors keep this safe: native reply (binding)
  and — on the doctor side — a confirm before any irreversible verdict (§12).

**Lab-INITIATED message (lab → manager, not an answer):**
- **About a specific girl** — the lab writes a free message in HER topic → the composer cleans it
  (confirm in Uzbek) → delivered to the girl's OWNING manager (the addressee is unambiguous — every girl
  has an assigned manager). No routing question.
- **General / to a manager (in `❓ Общие вопросы`)** — after the composer, if the addressee is unclear the
  **agent asks «Кому передать — всем менеджерам или кому-то конкретно?»**: «всем» → all active managers'
  inboxes; a name («Айнуре») → the agent resolves the manager by name → her inbox. (The manager-side
  inbox surface is a DEFERRED sub-phase — same one as the manager's general questions; routing logic =
  the agent's clarification.)

**Dialog = independent Q→A pairs.** A follow-up is a NEW question message; the lab replies to whichever
it wants. Whole exchange delivered passively — no ping.

**Composer cleanup — UNIVERSAL, every surface (manager DM, lab topic, later doctor):**
- The **raw typed input + the confirm card** (`✅/✏️/◀`) are TRANSIENT — deleted once the action ends.
- On `✅` → delete the raw input + confirm card; **leave ONLY the final normalized message** (posted as a
  native reply to the question if it was an answer, or as a standalone message if not).
- On `◀ Отмена` → delete EVERYTHING (raw + confirm); nothing remains (a question, if any, stays
  unanswered).
- Manager side: the whole composer exchange is in his DM → deleted, only the clean card remains.
  Lab/doctor side: drafts + confirm are deleted IN the topic → only the final clean message stays.
- **DB stores ONLY the final normalized message** (with `file_id`s) — never the drafts. So a later
  history rebuild / `📂 Топик` re-posts only the clean final messages.

**Shared libs (DRY):** the composer (compose text+media → normalize/translate → confirm/edit/cancel →
send by `file_id`) + the reply-router are built in `libs/` (§2.2) and reused by BOTH partner groups
(lab + doctor) AND the manager side.

**Conversation discipline — MASTER principle (everywhere: analyses, doctor, treatment, lab Q&A).**
The bot is a smart human-like controller. On every action:
- It asks UPFRONT, in ONE conversation, everything it must know (dates, documents, missing pieces) — it
  does NOT wait for a separate «step 2» (the old compound text→calendar 2-stage is GONE; dates come from
  text).
- If the manager's input is unclear / incomplete → the bot returns a **`❓` question**, buttons are ONLY
  `[✏️ Исправить] [◀ Отмена]` — **NO `✅ Подтверждаю`** (you cannot confirm a hanging question).
- If everything is clear → the bot returns the **final normalized text**, buttons
  `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`.
- **`✅ Подтверждаю` appears ONLY when everything is resolved.** Pressing it is impossible while a `❓`
  is open. The bot records the normalized text ONLY when all questions are answered.
- This is the EXISTING normalizer output discipline (3 outputs: `❓` / final text / translation) — reused,
  not invented. It applies identically to the analyses program-choice + date, the doctor verdict, the
  treatment activation + documents, and lab/doctor Q&A.

**Normalizer reuse — DO NOT redesign the brain; only extend it.** The existing Потенциальные normalizer
(`docs/potential/system/normalizer/potential-normalizer-claude.md`) ALREADY does everything we need —
verified 2026-06-18, не переделываем, только совершенствуем:
- **VALIDATE → NORMALIZE in order:** it checks the input is sufficient/complete (a reader must understand
  WHAT, WHY, what it means) and, if not, replies with a single focused **`❓` question** — a real dialog,
  it never guesses. Then it writes the full clean text.
- **Faithful, invents nothing:** "know ONLY what's in the blocks; do NOT invent/guess"; a `TRANSLATE`
  request → the translation ONLY; "NEVER lose a medical detail — verbatim". Translation between languages
  is exact (no embellishment).
- **Bolds what IT deems key** (`**bold** for key terms`) — not a fixed field.
- **OUTPUT-LANGUAGE directive wins** (ru|uz); Uzbek is 100% Latin.
- **What we ADD per surface (not change):** the `OUTPUT-LANGUAGE` per group (lab→uz, doctor→ru, answer→
  manager's lang), and domain skills (lab analysis names / doctor verdict) as extra rules files. The core
  validate→❓→normalize→bold→faithful-translate behaviour is identical across Потенциальные, lab, doctor.

---

# 6. Phasing (LAB1 → LAB5)

**LAB1 (now):** project skeleton, lab config, General board (cards, list toggle, пришла/не пришла
confirm, топик — NO upload toggle, files dropped directly §3.6), per-send topic create + navigate, event+snapshot storage skeleton, 24 h
sweep + restore, mock-server topic routes (`deleteForumTopic` + `hideGeneralForumTopic`), spec pair.
Includes a TEMPORARY owner-only command `/lab_test` to seed a test send (removed in the wiring phase).

**LAB2 — topic internals (§3.6/§3.7):** NO upload toggle — files dropped directly, agent-orchestrator
classifies by content type; passive intake (Opus 4.8 vision direct — no Textract, no conversion);
validation (which analysis · ФИО · 2 freshness thresholds · is-a-result · completeness; reject =
keep+flag, never delete); NO manual picker — AI-down → queue + auto-retry; values + deviation flags →
JSONB; full validation trail in JSONB; **hybrid per-file reply (fixed status line + model «what I saw»),
native reply on the file**; AUTO «Собрано» at N/N (no button); signalling (animated header N/M synced
board↔topic); video УЗИ via a local Bot API server (2 GB) + ffmpeg → frames → Opus; infra (separate lab
Claude pool=2 + NODE_OPTIONS/zombie-watchdog + 8 GB instance + api `mem_limit` 4 GB).

**LAB3 — wire to Потенциальные 🧪 (the whole manager side §4 + the contract §2 + Q&A §5):** D1 program-
choice change (+ `✍️ Написать`); D2 producer flow (passport vision, combined photo+date request, date
from text NO calendar, confirm, apply-passport, lab message); D3 identity matching; D4 lab-unavailable;
D5 receive (lab events drive the stage, 🔵/🔴 circles, deviations expandable, no-show signal; manager
reschedule/no-show via normalizer text, NO buttons); §5 Q&A (managers as observers, 3 topics incl.
`❓ Общие вопросы`, native-reply + agent router, deliver to Потенциальные, header amendment); board
auto-cleanup once the card is the entry point. **Manager comfort:** no notifications to anyone (no
pings); the manager sees everything passively on his card. (History is obtained by asking the normalizer.)

**LAB4 — doctor forwarding** (the 🥼 1st & 2nd doctor conduit — designed §13).

**LAB5 — `Другое`** (re-take / outside consult — designed §13.10; gaps: Б/А money + consult, §13.10.3).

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
2. Abandoned (came but didn't finish) — card stays in its LAST state `🟡 Собираем N/M`; **never
   auto-deleted** (the delete timer starts only once collected; §3.4). **No `Пришла → Не пришла`
   rollback** (owner 2026-06-17).
3. Wrong slot / Claude error — no manual re-assignment; re-send the file (newest by form date replaces);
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
19. Replace a wrong file — just drop the new file into the topic (works after collected); newest replaces
    by form date; atomic upsert.
20. Lab surface in Uzbek; manager Q&A normalized to UZ for the lab.
21. Answer vs file — distinguished by content type + native reply, no FSM/mode: a file is parsed, a
    reply-to-a-question is an answer. If a message is ambiguous the agent asks «Это ответ на «…»?».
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

# 12. Medical-track extension — DESIGNED in §13 (+ the brain files)

The whole medical track beyond analyses — **🥼 1st & 2nd doctor + «Другое»** — is **DESIGNED** in §13
(screens) and the brain files (`doctor-operator.md`, `treatment.md`, `analyses.md`, `program-panels.md`).
Remaining design gaps: §13.10.3 (Б/А money scenarios, outside consult, after-treatment, exact 2nd-doctor
screens).

**Reuse is the prime directive:** the doctor topic ≈ the analyses topic — one topic engine, one composer,
one passport/caption renderer, one `libs/lab_link` contract (§2.1/§2.2), extended to doctor stages, never
duplicated.

**Hard invariants (do NOT break):** the three-button confirm vocabulary (`[✅ Подтверждаю] [✏️ Исправить]
[◀ Отмена]`, no custom labels); no pings / fully passive; managers read-only in any partner group; partner
surfaces in Uzbek (the doctor group in Russian); no `potential↔lab` / `potential↔doctor` imports
(drift-locked); a spec pair per touched feature.

---

# 13. Doctor conduit (🥼 1st + 2nd) — DESIGNED

The doctor stage is a conduit to a SEPARATE **Russian** doctor group, mirroring the lab system. Both
doctors run the SAME role-aware brain (`doctor-operator.md`). Remaining gaps: §13.10.3.

## 13.1. Auto-transition: analyses collected → doctor-1 active (manager-independent)

When analyses reach 🟢 «собрано», the 🥼 doctor-1 stage **auto-opens** and the girl is auto-dispatched to
the doctor group. **ONLY for Сурмама / Сурмама+донор** (a pure Донор does NOT open doctor-1). The manager
presses nothing.

**Send gating by program (confirmed 2026-06-24).** The forward to the doctor carries the COMBINED full set
(all collected analyses of the current cycle, not just the latest file) and fires only when that set is
COMPLETE for the program:
- **Сурмама** → the **1st doctor only**, sent as soon as the lab list is collected.
- **Сурмама+донор** → the **1st doctor FIRST**; on a **proceed**, the analyses normalizer sends ALL
  analyses (+ the donor's external fluorography) to the **2nd doctor** for the donor verdict — sequential
  (1st, then 2nd), not in parallel.
- **Донор (pure)** → the **2nd doctor only** (no 1st doctor), once the donor set + the external
  fluorography are in.

Both doctors run the SAME role-aware brain (`doctor-operator.md`): same powers (approve / treatment /
additional / awaiting-more / reject). A **2nd-doctor reject** ends only the donor option, by her prior program:
**surrogate+donor** → she stays an ordinary surrogate (the 1st doctor already approved her); **pure donor**
→ NOT automatic — the manager asks the **1st doctor** (with her existing analyses) whether she qualifies as
a surrogate. Only a **1st-doctor reject is a global stop**; program switches are the 1st doctor's alone.
(Simplified
2026-06-24 — the earlier donor УЗИ+АМГ pre-screen is dropped: the 2nd doctor is a full doctor and handles
donor treatment himself.)
**Who decides the send (owner 2026-06-24).** The SEND is the **manager's analyses normalizer calling a
`send-to-doctor` MCP** — it has the full context (program, the collected analyses, the donor's external
fluorography) and the judgment (is the program set complete? which doctor?). It is **invoked on a
completeness event** — the lab's «collected», or the manager adding the fluorography — checks the set, and
sends only when complete (e.g. «no fluorography → don't send yet; fluorography in → send»). The manager
presses no button; the LAB never sends (it is role-restricted, §3.16) — only the analyses normalizer, which
is allowed full context, does. The send/combine = the AI's call (judgment); only the **DIF + flight block**
stays pure code (a mechanical consequence of the verdict type, no judgment).

## 13.2. Doctor-1 line while at the doctor — 🔵 BLUE «ждём заключение» (manager-independent)

The "at the doctor, awaiting the verdict" phase is **🔵 blue** (manager-independent, like the lab's 🔵).
Day 0 = «сегодня» (no counter); from the next day = arrival date + days waiting:
```
🔵 🥼 сегодня ждём заключение           🔵 синий — отправлен врачу сегодня
🔵 🥼 25 мая ждём заключение 2 дн.       🔵 синий — у врача, ждём заключение 2 дн.
```

## 13.3. Doctor group — three topics (mirror of the lab group)

Same 3-topic structure as the lab group:
- board (cards land here) = **`🥼 Заключения`**
- per-girl personal topic = `<circle> 🤰 Фамилия Имя Отчество <дата>` (e.g. `🤰 Каримова Камила 28 мая`)
- general = **`❓ Общие вопросы`**

## 13.4. Doctor board card (`🥼 Заключения`)

When analyses are collected, a card lands on the doctor board:
```
[фото паспорта]
🤰 Каримова Камила · 28 мая

[📂 Топик]                       ← синяя
```
- passport photo + caption (program icon 🤰 + ФИО + dispatch date);
- ONE button `📂 Топик` (blue);
- the personal topic is **created immediately** when the analyses arrive (not on press) — the button just
  opens it. No «пришла/не пришла» (no arrival step; the analyses are already here).

## 13.5. Doctor per-girl topic (`🤰 Каримова Камила 28 мая`) — forwarded analyses

The personal topic is created immediately on dispatch. Its content (the board card caption and the
pinned passport in the topic are DUPLICATED — same render, synced):
```
[фото паспорта] (pinned)
🤰 Каримова Камила · 28 мая          ← same caption as the board card (program icon + ФИО + dispatch date, NO DOB)

[файлы анализов — медиа-группами ≤10]   ← all analysis files re-posted by file_id; PDFs and photos in
                                          separate groups (Telegram rule); ~15 files → 2+ groups

⚠️ Отклонения от нормы:               ← SEPARATE message at the bottom
• Гемоглобин: 180 (норма ≤150) ↑
• ТТГ: 0.2 (норма 0.4–4.0) ↓
• Пролактин: 850 (норма ≤500) ↑
```
- Deviations are ONE separate message: header `⚠️ Отклонения от нормы:`, one line per deviation
  `название: значение (норма …) ↑/↓` (↑ above, ↓ below). No deviations → `✅ Отклонений нет — все
  показатели в норме`.

## 13.6. Verdict «Подходит» (doctor writes it in his topic → normalizer → confirm)

The doctor writes his decision as free text in the girl's topic; the reused normalizer cleans it and shows
the confirm (Russian). For «подходит» the confirm replaces «Подтверждаешь?» with a SHORT question
inviting an optional extra prescription:

1. Doctor types e.g. `подходит`.
2. Confirm screen:
   ```
   Подходит.

   Назначить что-то дополнительно?

   [✅ Подтверждаю] [✏️ Исправить]
   [◀ Отмена]
   ```
3. `✅` with nothing added → clean approval. Manager card:
   ```
   🟢 🥼 28 мая
   ```
4. `✏️` → buttons vanish, doctor writes the extra (e.g. `пропить железо месяц`) → normalizer elaborates →
   re-confirm with «Подтверждаешь?» → `✅`. Manager card:
   ```
   🟢 🥼 28 мая
     ▸ препараты железа, курс 1 месяц
   ```
   The doctor's prescription/recommendation stays in the 🥼 `▸` expandable PERMANENTLY (the doctor's
   record). Circle: 🟢 green = doctor approved.

## 13.7. Treatment (🤒) — NO auto-open, manager runs it; all via `✍️` normalizer (no buttons)

**No auto-chain (owner 2026-06-18).** The doctor closing «подходит» with a prescription does NOT auto-open
treatment. The manager must contact the girl first (will she buy the meds, when she starts), so opening
treatment is a MANUAL manager action.

- If the manager does nothing → the card goes to **idle** (existing idle behaviour; the card sinks in the
  list as inactive) until he acts.
- The manager opens **🤒 Лечение** (the submenu button) and writes the timing via the normalizer (text, NO
  calendar): e.g. `начнёт 1 июня, жду пока купит препараты`. **Convenience:** the doctor's prescription
  text is PRE-FILLED when treatment opens, so the manager doesn't retype it — he only adds timing.
- Confirm (normalizer elaborates):
  ```
  Лечение: препараты железа, курс 1 месяц. Начнёт 1 июня, ждём пока купит препараты.

  Подтверждаешь?

  [✅ Подтверждаю] [✏️ Исправить]
  [◀ Отмена]
  ```
- `✅` → treatment ACTIVE. Manager card (the doctor's 🥼 `▸` stays; treatment has its OWN `▸`):
  ```
  🟢 🥼 28 мая
    ▸ препараты железа, курс 1 месяц
  🟡 🤒 1 июля через 34 дн.
    ▸ препараты железа, курс 1 месяц. Начнёт 1 июня, ждём пока купит препараты.
  ```
  Circle: 🟡 yellow. The 🤒 line date = the **END date** of treatment (1 июля = «до какой даты лечится»,
  as in the current code), NOT the start; the start/details live in the `▸`.
- **Treatment has NO buttons** (`📅 Перенести` / `🟢 Готова` / `❌ Не лечится` removed) — like analyses
  and the doctor, the manager runs it via `✍️ Написать` → normalizer (reschedule / done / not-treated all
  by text). Sub-card = `[✍️ Написать] [◀ Назад]`.
- The treatment-hides-🥼 rule of the OLD auto-chain does NOT apply here: the doctor verdict is «ok», so the
  🟢 🥼 line stays visible alongside the 🤒 line (both shown).

## 13.7a. Treatment management via `✍️` — reschedule / not-treated (reuse the existing normalizer modes)

The normalizer ALREADY handles treatment fully (`treatment.md`: modes new / addition / modification, set
by `event_context`; pure reschedule keeps the text verbatim and only the date changes; composition change
rewrites the full text; ambiguous removal → `❓ which`; everything verbatim). In the conduit we reuse it
as-is — only the entry is `✍️` and the date comes from text (no calendar).

**Reschedule — ask the reason, then trivial vs serious:**
1. Manager: `перенести на 1 августа`.
2. Normalizer asks the reason (its `❓` behaviour): **`❓ Почему переносим лечение?`** + `[◀ Отмена]`.
3a. **Trivial** (`занята, попросила позже`) → keep the treatment text UNCHANGED, change only the date:
    ```
    🟡 🤒 1 августа через 65 дн.
      ▸ препараты железа, курс 1 месяц
    ```
3b. **Serious** (`началась тошнота от таблеток, врач сказал паузу`) → change the date AND append the
    serious note to the `▸` (composition change / addition):
    ```
    🟡 🤒 1 августа через 65 дн.
      ▸ препараты железа, курс 1 месяц. Тошнота от таблеток — пауза по рекомендации врача.
    ```
    The normalizer itself decides trivial (date only) vs material (record in `▸`) — existing behaviour.

**Not-treated / refuses:**
1. Manager: `не хочет лечиться, передумала`.
2. Normalizer → confirm `Не лечится — **передумала**. Подтверждаешь?` `[✅/✏️/◀]`.
3. `✅` → card:
   ```
   ❌ 🤒 3 июня
     ▸ передумала
   ```
   ❌ = not treated; date = when she dropped it; reason in `▸`.

(«Готова»/completed works the same way via `✍️` text → `🟢 🤒 <date>`.)

## 13.7b. Normalizer reuse — engine, brain, and how the action is selected (no new big skills)

**How the bot knows what to do — CODE, not AI.** The ACTION and the ROUTING are decided by the button +
where it was pressed + whose send exists in the DB, BEFORE the normalizer runs. The normalizer never
guesses «is this treatment or analyses» or «where to send» — it only cleans/translates the text per the
ACTION key it is handed. (The only place AI classifies is a partner writing FREE text in a topic — file
vs reply vs note; on the manager side everything is button-driven.)

**One engine, one brain, one skill set per surface; the ACTION key routes behaviour:**
- Shared ENGINE code (every text flow): `text_input_cli.py` (`start_cli_normalization`,
  `handle_confirm_callback`) + `create_text_input_llm_router`. Reused by analyses / treatment / coke /
  doctor verdicts — same code.
- Within Потенциальные: ONE brain (same rules files), the **ACTION key (`event_context`)** selects the
  rule — NOT different skill files per action. Session/history reset is identical (cleared on entry/exit).
- DI nuance: treatment uses a separate process-manager instance (`TreatmentNormalizerProcessManager`) —
  same Opus, same rules, only a different DI key (pool separation), NOT different behaviour.
- Lab / doctor are different SURFACES (other group + language) → their OWN `CLAUDE.md` brain + the SAME
  shared skills, with `OUTPUT-LANGUAGE` per surface (lab→uz, doctor→ru).

**Skills — REUSE, do NOT plod new big ones (verified `actions.md` 2026-06-18):**
- Already covered, reuse as-is: `new treatment` / `treatment addition` / `treatment modification` /
  `cancel treatment` → `treatment.md`; `doctor rejected the candidate` (1st-doctor «не подходит» → global
  stop); `reschedule doctor visit`; `reschedule analyses`; `missed analyses appointment`;
  `second doctor rejected`; `reschedule second doctor visit`. Plus `reason-quality.md`, glossary,
  formatting, `pipeline-knowledge.md` — all reused.
- **ADD (just rows in `actions.md`, not new files):** `lab message` / `doctor message` (Q&A text to the
  partner — clean + translate, no medical logic); `doctor approval` («подходит» + optional extra
  prescription — the prescription part delegates to `treatment.md` / `new treatment`).
- **NEW tiny per-surface skills only:** lab — analysis names / form recognition; doctor — verdict
  phrasing. Everything else is reused.

## 13.7c. Verdict written into the passport caption — board ↔ topic synced (like the lab)

When the doctor confirms his verdict, it is written into the **passport caption BOTH on the board
`🥼 Заключения` AND on the pinned passport in the girl's topic** — synchronously (same render, one source,
like the lab board↔topic sync). The verdict word is appended to the caption; any prescription / detail
goes into an expandable `▸` under it.

Before the verdict (just dispatched):
```
[фото паспорта]
🤰 Каримова Камила · 28 мая
```
After the verdict (caption tail = the verdict word; same on board + topic):
```
🤰 Каримова Камила · 28 мая · 🟢 Подходит        🟢 ЗЕЛЁНЫЙ — врач одобрил
🤰 Каримова Камила · 28 мая · 🤒 Лечение         врач назначил лечение
🤰 Каримова Камила · 28 мая · 🔴 Не подходит      🔴 КРАСНЫЙ — врач отклонил
```
With an extra prescription (e.g. «подходит + железо»), it rides in an expandable under the caption (board
AND topic):
```
[фото паспорта]
🤰 Каримова Камила · 28 мая · 🟢 Подходит
  ▸ препараты железа, курс 1 месяц
```
The caption stays short (the verdict word); the prescription / reason lives in `▸`.

## 13.7d. Treatment purchase control (паспорт+карта / оплата / чеки) — anti-fraud, all via `✍️`

When treatment runs, the girl needs money for the meds. Anti-fraud control is woven into the SAME `✍️`
normalizer conversation (no separate `💳 Оплата` button). Data slots: **назначение** (from the doctor),
**карта+паспорт девушки** (one photo — proves WHERE the money goes, not the manager's card; not always
her own card but clearly visible), **оплата бухгалтера** (payment screenshot), **чеки девушки**
(receipts). Two payment scenarios: (А) we pay first → receipt later; (Б) she buys → receipt → we pay.

**Conversation = the master normalizer discipline (§5).** The bot KNOWS what's needed; the manager just
writes/sends via `✍️`:
- It asks UPFRONT what it must know; while a `❓` is open → buttons `[✏️ Исправить] [◀ Отмена]` ONLY (no
  `✅`); when clear → final treatment text + `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`. `✅` only when
  resolved; the CONFIRM SCREEN IS the final treatment text that lands in the card's `▸`.
- The doctor's prescription is PRE-FILLED (known) — the bot does NOT re-ask the drugs, only what it
  doesn't know.
- Data accumulates INCREMENTALLY in any order over time (карта+паспорт / оплата / чеки); the bot writes
  into the text what is still missing and reminds; the manager may defer («дай 2 дня»).

**Verification (STRICT, code+normalizer, NO doctor query):**
- Receipts compared to the prescription (+ doctor-approved substitutions from the doctor Q&A history).
- **Missing a prescribed item's receipt** (e.g. фолиевая not bought yet, «остальное потом») → NOT a
  violation, just a pending note «ждём чек на …».
- **Extra item in receipts** the doctor did NOT prescribe (e.g. витамин С) → **грубое нарушение**:
  recorded in the DB, **NOT erasable**. The accountant pays ONLY the prescription (extras unpaid). If
  the manager presses `✏️` and gives a justification → the justification is APPENDED but the violation
  STAYS recorded.
- **Overpayment** (more money sent than the prescription costs) → the excess is **charged to the
  manager**, recorded in the DB. If paid later with the extra → «эту сумму с тебя вычтем» + DB flag.
- Price/availability checks are the MANAGER's own job — NOT given to the normalizer (treatment money =
  the receipt is the reference, the manager checks it; `purchase-control.md`).

**Closing gate (general rule):**
- Treatment ACTIVATES without documents (deferrable) — но **ЗАКРЫТЬ (complete) the action is IMPOSSIBLE
  while anything required is missing** (паспорт+карта / оплата / чеки, or a receipt mismatch). The
  normalizer NEVER lets you close with gaps — it keeps it open and lists what's missing (bold). `✅`
  (close) appears only when everything is present. This is the general principle: an action does not
  close until its required data is complete.

**Where it shows — the treatment `▸` on the manager card.** The `▸` carries: the medical essence
(препараты/дозы/что пересдать) + payment/receipt status + warnings, accumulated. **The bot writes plain
human paragraphs (no labels with colons, no emoji), and bolds whatever IT (Claude) deems key** — what's
missing / the violation. Examples (bold shown by «← жирным»):
```
🤒 1 июля через 30 дн.
  ▸ Антибиотик 500 мг 2 раза в день 10 дней и фолиевая, пересдать мазок. Начнёт 1 июня.
    Нет карты с паспортом, оплаты и чеков.            ← жирным
```
```
🤒 1 июля через 30 дн.
  ▸ По чеку куплен антибиотик. Ждём чек на фолиевую.   ← жирным
    Карта с паспортом и оплата получены.
```
```
🤒 1 июля через 30 дн.
  ▸ Лишний витамин С, письменного назначения нет — нарушение остаётся.   ← жирным
    Антибиотик и фолиевая по назначению. Менеджер пояснил: врач устно разрешил для иммунитета.
```

**Owner/manager review = a daily batched audit by the assistant (its own MCP, separate phase).** All
flags (нарушение / переплата / нет чека при ушедших деньгах) are collected and the assistant surfaces a
daily summary to the owner — batched nightly (Agent-SDK budget guard), fits the existing MCP platform
(«MCP6 — Advisor quality, batched nightly»). Designed later; here we record the flags + the intent.

> All this is conversational `✍️` (§5 master discipline). It will be sliced into its OWN implementation
> phase (financial control + accountant role + receipt vision + nightly audit) — big, much reused code —
> but it is part of the treatment design, not a separate feature.

## 13.8. Verdict «Не подходит» → global stop (reuse existing) + `🔄 Передать` now red too

The doctor writes the rejection; reuses the EXISTING global-stop behaviour (1st-doctor rejection) 1:1 —
only the TRIGGER moves to the doctor group.

1. Doctor types e.g. `не подходит, низкий АМГ`.
2. Normalizer → confirm (mandatory, irreversible): `Не подходит. Низкий АМГ. Подтверждаешь?` `[✅/✏️/◀]`.
3. `✅` → passport caption (board `🥼 Заключения` + topic, synced): `… · 🔴 Не подходит` + `▸ низкий АМГ`.
4. Manager card (passive) — GLOBAL STOP, exactly as today:
   ```
   🔴 🥼 28 мая
     ▸ низкий АМГ

   [🌙💊]🔴            [🧪🥼🤒]🔴
   [🔖 Другое]🔴       [💉 ДИФ]🔴
   [✈️ Вылет]🔴       [✏️ Изменить]
   [↩️ В обзвон]🔴    [🗑 В архив]
   [◀ К списку]       [🔄 Передать]🔴
   ```
   - `🔴 🥼` red, reason in `▸`; all action buttons red (tap → «врач отказал — действия заблокированы»);
     `↩️ В обзвон` blocked. Blue only: `✏️ Изменить`, `◀ К списку`, `🗑 В архив` (the correct exit).
   - **CHANGE to the existing global stop: `🔄 Передать` is now RED too** (today it is always blue). A
     rejected girl is a dead end → there is nobody to transfer her to. Otherwise the card is unchanged
     (reuse the existing global-stop render).

## 13.8a. Verdict «Только лечение» (must cure first, NOT approved) — 🤒

The doctor does NOT approve — she must be cured first. Glyph = **🤒** (no purple; §0a #9). Distinct from
«подходит + лёгкое лечение» (which keeps a 🟢 🥼 line + a 🤒 line and blocks nothing).

1. Doctor types e.g. `лечение, антибиотик 10 дней, пересдать мазок`.
2. Confirm: `Лечение: антибиотик 10 дней, пересдать мазок. Подтверждаешь?` `[✅/✏️/◀]`.
3. `✅` → passport caption (board `🥼 Заключения` + topic, synced):
   ```
   🤰 Каримова Камила · 28 мая · 🤒 Лечение
     ▸ антибиотик 10 дней, пересдать мазок
   ```
4. Manager card: the doctor's prescription shows as a **🤒 requirement**, and **ДИФ + вылет are BLOCKED**
   (red, tap → toast «сначала лечение»). **No 🟢 🥼 line** (she is NOT approved) — that absence + the block
   is exactly what distinguishes «только лечение» from «подходит + лёгкое лечение».
5. Manager activates treatment the SAME way as the подходит case (§13.7): opens 🤒, prescription
   pre-filled, sets timing via `✍️` → treatment running (🟡 YELLOW 🤒, end date on the line, details in ▸).

(Exact pre-activation vs running layout of the 🤒 doctor-requirement = finalized at the doctor screens.)

**Doctor verdict glyphs (colour names in words — the owner is red-green colourblind):**
- 🟢 🥼 — GREEN — подходит (approved; optional minor prescription in ▸).
- 🤒 — лечение — только лечение (cure first; ДИФ + вылет blocked until a later подходит).
- 🔴 🥼 — RED — не подходит (global stop, §13.8).
- 🔵 🥼 — BLUE — ждём заключение (at the doctor, §13.2).

**ДИФ + flight GATE — TWO block sources (owner 2026-06-24).** The ДИФ injection and the flight can be
blocked on the manager's card; a tap on a blocked button shows a disappearing toast with the matching
reason. Both sources are CODE (deterministic — a hard gate is never left to the AI), with two entries.

**(1) Program block on ДИФ — at PROGRAM CHOICE, a code consequence of `set/switch-program`** (NOT a
separate AI call). Any program that includes **donor** (pure **донор** OR **сурмама+донор**) blocks **ДИФ**
— the donor program comes first, ДИФ only after. Toast: «Донорская программа — ДИФ пока недоступен». A pure
**сурмама** has no program block. **Switching донор → сурмама clears it.**

**(2) Verdict block on ДИФ + flight — the doctor calls `set-program-gate`** on the verdict. A
**cure-first** («только лечение») verdict blocks **ДИФ + the flight**. Toast: «Сначала лечение — ДИФ и
вылет недоступны». On a later **proceed** («подходит») it clears: for a **сурмама** both ДИФ + flight; for
a **донор** only the flight (the program block on ДИФ stays). A **proceed + parallel treatment** blocks
nothing by verdict (only the program ДИФ block, if any, remains).

The doctor brain only calls block/clear on its verdict (source 2); the program block (source 1) is the
analyses surface's at program choice. Two distinct toasts (donor-program reason vs cure-first reason).

**Fourth outcome — «ждём ещё» (awaiting-more, owner 2026-06-24).** The doctor often does NOT decide yet —
he asks for more first (re-take ТТГ, an external consult, a certificate). This is neither approve / cure /
reject: the brain records the requested work (the **analyses bucket** → the analyses surface re-opens),
writes **no final verdict**, and leaves the gate untouched; the manager's 🥼 line shows a distinct
«запросил досдать / ждём» state (NOT a verdict colour). When the results return to the doctor he gives the
real verdict. The **after-treatment loop** is the same shape: treatment ends → repeat analyses → back to
the doctor for a new verdict (flow detail in §13.10.3). Every doctor response / verdict text is stored
**RU + UZ** (the manager's card renders his own language), like every normalized note.

## 13.9. RULE — always write the colour name in words

The owner is red-green colourblind. In this design (and the specs), EVERY circle emoji MUST be followed
by its colour name in words (e.g. `🟢 (GREEN)`), so colours are never ambiguous on paper.

## 13.9a. Doctor topic = per-GIRL, full history, NEWEST round pinned; deletion lifecycle

UNLIKE the lab (per-send, ephemeral), the **doctor topic is per-GIRL and keeps the full history** of what
was done **within the current pipeline cycle** (all rounds / verdicts / treatment / Q&A), chronological
**OLD at top, NEW at bottom**. **Pinned (the top anchor) = the LATEST round** — its passport + its
analyses are the bottom-most (newest) messages; the pin jumps straight to them. **Previous rounds =
history above** (scroll up): their analyses / Q&A / verdicts stay in the flow. When a new round arrives the
pin moves to it and the prior round drops into the history above. Scope = current cycle only (a previous
cycle is not shown).

**Doctor-stage history (manager side).** The manager asks the normalizer (`✍️ Написать`: «что было у
врача?») and it recounts the full doctor history from HISTORY.

**Topic deletion (doctor group):**
- After a verdict (подходит / только лечение / не подходит) → topic deleted **24 h after the last
  activity**.
- **An UNANSWERED manager question keeps the topic ALIVE** — the 24 h timer does NOT run while a question
  is pending; once the doctor answers, the 24 h timer (re)starts from that answer.
- So the rule = **24 h after the last activity, provided there is no pending unanswered question**.
- Recreated from the DB (full history) via the `📂 Топик` button OR when the manager writes again.

## 13.9b. Verdict circles in the doctor group — caption on board `🥼 Заключения` + topic, synced

The doctor verdict is written into the passport caption on BOTH the board `🥼 Заключения` AND the pinned
passport in the girl's topic (synced, §13.7c), using a COLOURED circle (colour names written out):
```
🤰 Каримова Камила · 28 мая · 🟢 Подходит        🟢 = GREEN (approved)
🤰 Каримова Камила · 28 мая · 🤒 Лечение          🤒 = только лечение (§0a #9 — 🟣 убран)
🤰 Каримова Камила · 28 мая · 🔴 Не подходит      🔴 = RED (rejected)
  ▸ низкий АМГ
```
Before the verdict the caption is just `🤰 Каримова Камила · 28 мая` (no tail). Detail / reason / extra
prescription rides in the `▸` expandable under the caption.

## 13.9c. Treatment line circle on the manager card — 🟡 YELLOW active, 🟢 GREEN done (NO red)

Owner decision 2026-06-25: **the treatment line has NO red** (the owner is red-green colourblind — an
extra colour only hurts; what is missing is shown in the **bold ▸ text**, which he reads). Just:
- **🟡 YELLOW** — treatment ACTIVE (running; money may still be pending — that's normal, the ▸ lists what
  is still needed in bold);
- **🟢 GREEN** — completed (closed; only possible when nothing is missing and the money is reconciled).
Closing (🟢) is still blocked while anything required is missing (§13.7d closing gate) — but the block is
conveyed by the **bold ▸ «нужно …» line**, NOT by a red circle. (Red stays ONLY for genuinely terminal /
blocking states elsewhere — a doctor reject = global stop, a lab no-show.)

## 13.9d. Translation of partner documents (заключения / analyses) → Russian for our doctor

Anything the partner sends in Uzbek is delivered to OUR doctor in Russian (he is RU; faithful translation,
nothing invented):
- A doctor's заключение in Uzbek → send the **PHOTO of the заключение + the Russian translation right
  BELOW it** (caption/reply under the photo).
- Analyses in Uzbek → the **analyses file + the values and norms in Russian below**.
- Reuses the shared vision + faithful-translation (the normalizer's `TRANSLATE` discipline). OUTPUT-LANGUAGE
  = RU for our doctor.

## 13.9e. Receipt anti-fraud (everywhere there are receipts — treatment AND «Другое»)

Opus is NOT a forensic forgery detector — we do a LIGHT «suspicious?» check, never a hard "proven fake":
- **Vision (Opus):** signs of editing — font/alignment/DPI mismatch, photoshop artifacts, smudged/erased
  spots, malformed form → flag «подозрительно».
- **Deterministic (code, reliable):** **duplicate** (same image / receipt number reused — by hash/number);
  **math** (line items ≠ total); **date** (future / too old); **card match** (card on the payment screenshot
  ≠ card on the «паспорт+карта» photo); **amount** (paid ≠ receipt total).
- Result = a **flag «подозрительно» in the DB + nightly audit** (NOT a block). Like a violation: recorded,
  surfaced to the owner, not stopping the flow. Honest limit: no guarantee — we catch the obvious.

## 13.10. «Другое» — re-take analyses / outside consult (designed; gaps in §13.10.3)

«Другое» = our doctor's заключение needs MORE than treatment (e.g. liver/pancreas issues on УЗИ+analyses
→ re-take some analyses, consult an outside doctor, warn the girl of risks). Entered via the single
`✍️ Написать` entry (§4.1); the normalizer (`analyses.md`) reads the intent (re-take / consult / both)
from the text + HISTORY. The card icon is 🧪 (NOT
🔖 OTHER — that is the separate legacy NON-medical blocker, untouched). In the normalizer this is "a
repeat analyses round" — already normal per `reason-quality.md` §3, NOT the old non-medical Other-blocker.

### 13.10.0. Cross-cutting principles (apply to EVERY «Другое» branch)

- **This is a GUIDE (logic), not a script.** The spec — and the server-side skill generated from it —
  describes the LOGIC the bot must follow; the bot (Opus) formulates its OWN wording every time. The
  mockups below are ILLUSTRATIVE guidance, NEVER strings to reproduce verbatim. What is binding is the
  logic (what to gather, what each entity sees, when a popup fires), not the exact phrasing.
- **THREE entities — each gets only its own slice.**
  1. **MANAGER** (card + `▸`): only what he needs to ACT — which analyses, the date, the circle, and (when
     money is involved) a plain-words «what's still pending» line. Never card numbers / reconciliation.
  2. **BOT** (under the hood = the event payload it reads back + the nightly owner audit): EVERYTHING it
     needs to control — payment scenario, price, lab + web reputation, passport/card/receipts, amount
     reconciliations, anti-fraud flags, reschedule/cancel reasons.
  3. **DOCTOR**: medicine only — the result бланк photo + RU translation (if Uzbek) + deviations; never money.
- **Manager `▸` hierarchy.** Line 1 = which analyses (top priority). Then a blank line. Then, **bold**,
  what is still pending / needed from the manager (e.g. «ждём результат», or in paid scenarios «ждём
  прайс» → «ждём результат и чек» → «ждём возврат бухгалтера» → done). Plain human words.
- **Date → status line; everything else → under the hood.** The normalizer returns the **date as a
  SEPARATE field** → the `{circle} 🧪 {date}` line (`format_date_with_relative`); reason / lab / assessment
  never appear on the line.
- **Gather-missing (master discipline §5).** On EVERY manager arrival the bot collects, in SHORT clear
  SEPARATE questions, everything NEEDED for this action (payment, lab + city, date…), and keeps asking on
  later arrivals until obtained — but only what is actually needed for THIS action (a cancel needs no lab).
  Max-effort: if it can't be obtained, normalize what there is and record it as missing. The lab is NOT a
  blocking condition for creating the card.
- **Normalizer reuse + reason-quality (no new brain).** Reuses the existing engine (`text_input_cli.py` +
  `create_text_input_llm_router`) and the same brain. 3 outputs only (`❓` / normalized text / translation),
  never mixed; a saved reason must stand alone (WHAT / WHY / what it means — «отказалась» fails → ask ONE
  focused `❓` for the explicit reason, then write it in full). Confirm text = concrete facts only, NO
  meta-phrases about the bot's own actions, and never the always-true constant «сдаёт сама».
- **Everything goes through `✅`.** No branch auto-commits — result acceptance included. The bot returns
  the normalized text, then `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`; only `✅` writes the event +
  fires the action. The confirm QUESTION line is **bold** and names the destination of the action
  («**Подтверждаете отправку врачу?**» / «**…перенос?**» / «**…отмену?**»), keeping the medical text clean.
- **Popup ONLY when something leaves to the doctor.** Sending the result to the doctor → a disappearing
  toast «Результат отправлен врачу». Activation / reschedule / cancel → NO popup (the refreshed card IS
  the confirmation).
- **Everything is recorded for analytics — rejections and flags included.** TWO layers: (1) the project's
  100% behavioural log — every message / photo / button / bot reply / rejection (`BehaviourLogMiddleware`,
  `logging.md`); (2) the «Другое» events in `candidate_events` (activation / reschedule / cancel / result
  / money) + EVERY flag (suspicious / overpay / extra-item / rejected-or-invalid receipt). A `❓` BLOCK
  changes no business STATE, but the ATTEMPT + reason is recorded **at the moment of rejection — NOT
  gated on `✅`** (the behavioural log captures every message/photo + the bot's `❓` automatically; the
  rejection flag is written right then). So even an ABANDONED attempt (manager sent a bad/wrong receipt,
  got `❓`, walked away without `✅`) is visible — a manager who repeatedly submits bad / wrong / invalid
  receipts shows up in analytics + the nightly owner audit. Only the business STATE waits for `✅`;
  recording the fact does not. Nothing is silently dropped.
- **Capability + validate-first (precision, 2026-06-22).** This «Другое» surface runs the normalizer WITH
  **vision** (read бланк / прайс / чек / card+passport) and **web** (lab reputation, analysis/receipt
  criteria) — the BASE text normalizer (`potential-normalizer-claude.md`) forbids tools, so «Другое» is a
  normalizer VARIANT with these enabled, not a drop-in rules file. Web spends the Agent-SDK budget →
  knowledge first, web only when unsure. The brain still **VALIDATES against HISTORY/CURRENT STATE before
  normalizing** (validate against the doctor verdict and CURRENT STATE; the result's analyses match the agreed scope;
  dates don't contradict HISTORY), **pre-fills what to re-take from the doctor's verdict** (don't re-ask),
  asks missing slots in ONE `❓` (not a multi-turn interrogation), REUSES existing actions where they fit
  (`reschedule analyses (… retake)`) instead of duplicating, and shares the money skeleton via a new
  `purchase-control.md` (treatment + «Другое» each define only their own «agreed set» — drugs vs analyses).

### 13.10.1. Payment scenarios — the girl ALWAYS submits herself (not written; the VARIABLE is who pays)

- **В — за свой счёт** (we don't pay): only the result comes back; no money control.
- **Б — she pays, we reimburse по факту:** lab receipt → we reimburse PER THE PRICE LIST.
- **А — no money, we pay first:** transfer per the price list → she submits → receipt.

The bot first nudges toward the cheapest path (В) — paying is optional, we are not obliged to pay. Money
control for Б / А reuses the treatment purchase-control pattern (§13.7d) + receipt anti-fraud (§13.9e).

### 13.10.2. Scenario В — за свой счёт (CLOSED 2026-06-22)

**The only anti-fraud lever in В (we pay nothing) is trust in the result.** The girl submits herself and
in UZ often brings a fake «improved» result, so the result is guarded by: a known/trusted lab (the bot
judges it — its own knowledge + an internet look-up, BEST EFFORT, small UZ labs often have no trace,
spends the Agent-SDK budget — and it SHOWS the manager a short verdict known/sketchy/not-found), a VALID
form, ФИО = passport (anti-substitution), and finally our doctor's judgement.

**Valid-form check (grounded, NOT «a stamp» — researched 2026-06-22).** A genuine result is issued ON THE
LAB'S OWN form, so the real markers are: the **lab is identified** on the form (name + contacts/address —
this IS the «officialness»); the **patient ФИО matches the passport** (+ often age/sex, order №); a
**date** (collection/issue), fresh; and PER analysis a **value + units + reference range (norm)**. Bonus
authenticity signal: a **QR / link to verify the result on the lab's site**. A stamp/signature is OPTIONAL
(many labs issue electronic or plain printed forms without one) — its absence is NOT grounds to reject. A
form FAILS only if: no lab identity, ФИО ≠ passport, no values-with-norms, or visible signs of editing.

**Activation (logic).** The `✍️ Написать` entry opens one prompt asking, plainly, what to re-take, who pays, and
the approximate date (no mention of «Другое»). The bot then gathers, in short separate questions, the
three things it needs: **за свой счёт или платим мы**, **лаборатория + город**, **дата**. When the core
is clear (analyses + date; payment = self) it returns the normalized text + `[✅] [✏️] [◀]` (no popup on
`✅`). Illustrative only:
```
Бот:  Опишите, какие анализы пересдать, кто оплачивает и примерную дату.
Мен.: врач велел пересдать печёночные пробы
Бот:  ❓ Сдаёт за свой счёт?
       В какой лаборатории, какой город?
       Какого числа планирует сдать?
Мен.: за свой счёт, Sinolab Самарканд, примерно 10 июня
Бот:  Пересдаёт печёночные пробы за свой счёт. Примерно 10 июня.
       Подтверждаете?  [✅] [✏️] [◀]
```
`✅` → card (lab unknown does NOT block; the `▸` carries the pending line):
```
🔵 🧪 10 июня через 5 дн.
  ▸ Печёночные пробы.

    Ждём результат — официальный бланк.   ← bold
```
The bot stays silent afterwards (no proactive pings). The manager returns to do ONE of three things:

**Arrival — РЕЗУЛЬТАТ (the only branch with a popup).** Bot reads the бланк first: lab name + city ON the
бланк → it extracts them and looks them up ITSELF; absent → it asks. It reads values + norms (vision →
deviations), runs the valid-form check (lab identity / ФИО = passport / date / values-with-norms; stamp
NOT required), looks up the lab, then returns the normalized result +
bold **«Подтверждаете отправку врачу?»** + `[✅] [✏️] [◀]`. `✅` → toast «Результат отправлен врачу» →
card `🔵 → 🟢` with the §4.5 deviations expandable, and the result goes to the doctor group (§13.9d: photo
+ RU translation if the бланк is Uzbek; Russian бланк → photo + verdict only). Illustrative:
```
🟢 🧪 10 июня
  ▸ Печёночные пробы.

    ✅ Отклонений не обнаружено — все показатели в норме.
   (превышение → ⚠️ Отклонения по анализам: • АЛТ 80 (норма ≤40) ↑ ; circle stays 🟢; same popup)
```
*Bad form* (no lab identity, ФИО ≠ passport, no values-with-norms, or signs of editing) → bot asks for a
proper lab form, nothing committed,
no popup, card stays 🔵.

**Arrival — ПЕРЕНОС (no popup).** Bot asks ONE focused `❓` for the reason and, since the lab slot is still
empty and needed, also the lab (gather-missing) → normalized text + bold «**Подтверждаете перенос?**» →
`✅`. The **date** becomes the new line date; the **reason** + lab go under the hood; the `▸` keeps the
analyses + the bold pending line.

**Arrival — ОТМЕНА (no popup).** Bot asks ONE focused `❓` for the EXPLICIT reason (the lab is not needed)
→ normalized full reason + bold «**Подтверждаете отмену?**» → `✅` → card `❌ 🧪 <date>`. **Cancel is
terminal, so the reason IS shown in the `▸`** (e.g. «Отказалась: дорого, нет времени ездить») — UNLIKE a
reschedule, where the reason stays under the hood and only the new date shows.

### 13.10.3. Still to draw (NOT decided yet)

- **Scenario Б** (she pays, we reimburse по факту) and **Scenario А** (we pay first) — the money-control
  document set (price list / receipt / паспорт+карта / our transfer), the reimburse-PER-PRICE rule, the
  closing gate, all reusing §13.7d + §13.9e. Manager card stays minimal exactly as in В.
- **Consult an outside doctor** (therapist…) — approximate prices + паспорт+карта + оплата; the external
  заключение comes back → translated RU → our doctor; that doctor may prescribe NEW analyses.
- **Can combine** (re-analyses + outside doctor); our lab as a re-take venue = EXCEPTION → the bot
  re-asks «точно уверена?» (Tashkent travel costs more than a couple of analyses).
- **Everything routes back to OUR treating doctor** — he learns about and CONFIRMS every new
  prescription/analysis; foreign-language documents → RU (§13.9d); receipts → anti-fraud (§13.9e).
- Plus the after-treatment flow and the 2nd-doctor / donor routing.

### 13.10.4. Normalizer brain — merged into `analyses.md` (2026-06-23)

The «Другое» logic (verdict chain, funnel to our doctor, incoming form / conclusion / certificate,
payment, anti-fraud, closing + manager accountability, reschedule / cancel, three-audience output) is now
part of the ONE unified analyses brain: `docs/potential/system/normalizer/analyses.md` (with
`program-panels.md` for the panels). There is no separate `other.md` file — program-choice and «Другое»
are one normalizer behind the single `✍️ Написать` entry (§4.1). The former inline `other.md` draft is
removed to avoid duplication; the canonical logic lives in the brain file. The manager-facing principles +
Scenario В stay in §13.10.0–§13.10.2 above.
