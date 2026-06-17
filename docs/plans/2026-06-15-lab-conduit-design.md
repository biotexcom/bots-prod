# Design — Lab conduit (medical analyses intake via Telegram forum topics)

New top-level monorepo project `lab/`. A standalone mechanism that pushes a candidate's
analyses request into a partner lab's Telegram forum group, collects the result files there,
validates the panel is complete, and stores everything (event log + JSONB snapshot) for later
analytics. NOT yet wired to the Potential card — that is a later phase.

## 0. TL;DR for a fresh session

We are designing the **Lab conduit** as its own project. A manager (later: the Potential 🧪
stage) hands the mechanism a candidate (identity + program → required panel + passport photo).
The mechanism posts a **card on the lab's dedicated board topic** (`🧪 Анализы`; General is hidden,
§1.10), the lab confirms `Пришла`/`Не
пришла`, then via `📂 Топик` the bot **creates a per-send forum topic** where the lab drops the
result files. Files never transit our server — they move by `file_id`. A **separate smart
validation** module (Opus vision → JSONB) recognises each file and reports what's missing;
if Claude is down, the file is accepted and **queued** for auto-recognition when the
service returns — no manual step. Topics are **ephemeral** (deleted
24 h after "collected", re-created on demand from stored `file_id`s). Source of truth = DB.

**This phase (LAB1) builds:** project skeleton, lab config, General board (cards + buttons +
confirmations + list), per-send topic create + navigate. **Deferred:** topic internals (upload /
Opus vision / slots / validation / JSONB level-2), Potential-card wiring, doctor forwarding,
`Другое`, video analysis, General auto-cleanup.

## 1. Owner-locked decisions (verified across the design conversation)

1. **Actor split & access.** The **manager** operates the Potential card (later phase). Inside the
   lab group, only a **whitelisted lab employee** acts — modeled as a NEW manager role
   **`laboratory`** in the existing managers table (enrolled manually: owner gives the telegram id
   → a `laboratory` row scoped to a lab; deactivated via `is_active` like any manager). Access is
   enforced by a NEW generic `libs` middleware **`TopicGroupGuard`** (§4a): a button press by a
   non-`laboratory` user → disappearing toast «🔴 У вас нет доступа»; any text written in the board
   topic → deleted + a self-deleting hint («Пользуйтесь кнопками 👇» for the lab manager, «🔴 У вас
   нет доступа» for anyone else) — EXCEPT a `laboratory` answering a general question (allowed, LAB3,
   §4a). Our managers are NOT added to the lab group (until LAB3, where they join as read-only
   observers, §3.6).
2. **Scope of this project = LAB only.** Doctor is a separate later phase. `Другое` (custom panel
   + analyses split across multiple labs) is a separate later phase.
3. **Programs → fixed panels** (editable config data, not hardcoded; exact items in §3.5):
   - **Surrogate** — 28 items (§3.5).
   - **Surrogate + donor** — the 28 + **AMH** (anti-Müllerian hormone).
   - **Donor only** — 10 items (AMH, pelvic ultrasound for antral follicle count, CBC, blood
     type+Rh, HIV, Hep B, Hep C, syphilis, infection smears, breast ultrasound). Owner removed
     karyotype + fluorography. (Eligibility criteria — age 18–30, BMI, no chronic/genetic disease,
     own healthy child — are requirements, NOT uploadable slots.)
   - Exact slot composition is editable later by the owner; we seed from the sample folder.
4. **Files not persisted by the bot, except a TRANSIENT local download to feed Opus.**
   The 179 MB ultrasound video (and any large media) moves ONLY by `file_id` (`copyMessage` /
   re-send by id — no size limit, no server transit). Lab PDFs AND photos (small, ≤250 KB in the
   sample) are **downloaded to local disk transiently** (≤20 MB `getFile` limit) because the
   `claude_agent_sdk` CLI Read tool needs a local file path — then discarded; we keep only the
   `file_id`. Video (>20 MB) needs the local Bot API server (LAB2). **Storage = Telegram `file_id` only, NOT Google
   Cloud Storage** — GCS would require downloading every file (impossible for the 179 MB video) +
   account/creds/cost; `file_id` is zero-infra and size-unlimited. (Optional much later: archive only
   the small PDFs to GCS; the video always stays `file_id`.)
5. **Smart validation is a SEPARATE module**, not the Potential text normalizer. Deterministic
   for fixed panels (slot filled / empty). Claude is the PRIMARY (and only) recogniser+extractor — there is **no manual slot picker**.
   Degradation = the file is accepted and **queued + auto-retried** (Claude down or
   $200/mo Agent-SDK pool exhausted); the lab never sorts files into slots by hand.
6. **Extraction stack (verified live 2026-06-17 on the real Рахмонова forms — see §3.7):** **NO
   Textract, NO PDF→image conversion.** **Opus 4.8** via the repo's existing `claude_agent_sdk`
   (Claude CLI, model `opus`) reads the file **directly** — PDF or phone photo — and in one pass
   extracts: which analysis · ФИО · form date · is-it-a-result · values + reference → **deviation
   flags** (read off the form's own norm column, no hardcoded table). Confirmed working: Cyrillic,
   multi-page PDFs (both pages read), photos with no text layer, one-file-many-analyses, and correct
   deviation flags. The CLI does NOT guarantee JSON shape → **defensive parse** (strip ```json fences
   + `json.loads` + one retry). **No manual picker** — on AI-down the file queues + auto-retries.
   **Video** → local Bot API server (2 GB) + `ffmpeg` → frames → Opus "is this an ultrasound?".
   Nothing deleted; full validation trail + values + deviations → JSONB (lab audit). Details §3.7.
7. **Analytics = Level 2** (medical values inside the forms — "exactly as the lab gives"), stored
   as a verbatim transcription into JSONB (`extracted` sub-object), no interpretation. Level 1
   (process: attendance, completeness, timings, per-lab throughput) comes free from the snapshot.
8. **Topic per SEND.** Every dispatch/round = a NEW board card AND a NEW dedicated personal topic.
   Rounds never share a topic; files never mix. (This supersedes the earlier "reuse one topic per
   candidate" idea.)
9. **Topic lifecycle is ephemeral (DB is the source of truth):** topic created on first `📂 Топик`
   press OR first candidate-specific question; **deleted on `❌ Не пришла` OR 24 h after "collected"**
   (`deleteForumTopic`). The single board entry button **`📂 Топик`** (its own icon, not 🔗) rebuilds
   the topic 1:1 from the DB on demand (passport, Q&A, files by `file_id`, checklist) and re-posts
   files by `file_id`. The 24 h timer lives in **Redis** (survives restart) + a periodic sweep
   deletes due topics and cleans Redis. Topic creation is **idempotent** (per-user `ThrottleMiddleware`
   + Redis lock for two-user races). "Collected" (🟢) is **sticky** — the bot owns the `file_id`, so a
   member deleting their own message doesn't un-fill the slot. The board entry is `📂 Топик`; the
   upload button `📎 Загрузить` lives INSIDE the topic; `📋 Список` behaves identically on board + in
   topic (progress checklist, green only when fully collected).
10. **Board lives in a dedicated PERMANENT topic; General is hidden.** The cards board is a single
    dedicated topic per lab named `🧪 Анализы` (icon = analyses 🧪 like Potential Track B: use
    `icon_custom_emoji_id` for 🧪 if present in `getForumTopicIconStickers`, else a color + 🧪 in
    the title), created ONCE; its `message_thread_id` is stored as
    a **config constant** alongside the group id, and the bot **NEVER deletes it** (only the
    per-send personal topics are ephemeral). General is hidden once via `hideGeneralForumTopic`.
    **Primary protection = permissions:** topic create/delete is the `can_manage_topics` admin
    right — grant it ONLY to the bot. Lab employees stay **regular members** (can send files into
    topics, but physically cannot delete the board or any topic). The only unavoidable exception is
    the group **owner** (always has all rights) — trusted (our side). **Safety net** for that case:
    if the board topic is deleted, the stored id goes stale → on the next post the bot catches
    "thread not found", **auto-recreates the board + updates the stored id AND alerts the error
    topic** (recreate + alert, not either/or — consistent with §4) — never silently fails.
11. **Per-card cleanup = delete-only, deferred.** Telegram has no per-message hide/collapse — only
    delete (admin bot can delete its own messages anytime, no 48 h limit). Hiding COMPLETED cards
    on the board is **deferred to the Potential-wiring phase (LAB3)**, when the candidate card
    becomes the entry point instead of the board message.
12. **Bot creates topics natively** via Bot API 6.3+ (`createForumTopic` / `deleteForumTopic`,
    send with `message_thread_id`) + General management 6.4+ (`hideGeneralForumTopic`). General is
    only HIDDEN, never renamed — `editGeneralForumTopic` is NOT used. No MTProto/Telethon, same bot
    token. Requires a **forum** supergroup + bot admin with **`can_manage_topics`**.

## 2. Current state (code map)

- Potential pipeline is event-sourced: `candidate_events` (append-only) → `fold` → per-track
  states → card. Track B already models 🧪 Analyses / 🥼 Doctor1 / 🤒 Treatment / 🥼🥼 Doctor2 as
  **dates + verdicts only** — it does NOT collect or route files. The lab conduit adds the physical
  file pipeline that today happens outside the bot (the manual lab group).
- Potential does NOT receive photos/documents yet, and the bot does NOT create forum topics yet
  (`message_thread_id` is only read, never created). Both are new.
- `program_type` (surrogate / surrogate_donor / donor) already persisted on the contact.
- Monorepo rule: no cross-project imports — `lab/` must not import `potential/` and vice-versa.
  Phase-2 coupling goes through `libs/` or the shared DB/event-store.

## 3. Target behaviour

### 3.1. Input to the mechanism (the "send")
A send carries: candidate identity (name, age, city, dob), program → required panel, **passport
photo** (manager drops it; we keep its `file_id` and reuse), appointment date, chosen lab.

**LAB1 entry point (the producer).** The real producer is the Потенциальные 🧪 stage — but that is
**LAB3**, so LAB1 has no source of cards on its own. To make LAB1 buildable & testable end-to-end,
LAB1 ships a **TEMPORARY owner-only command `/lab_test`** that creates a test send (seed identity +
a dropped passport photo) and posts its card on the board. It is replaced by the Потенциальные entry
in LAB3 (and removed). Without it the board would sit empty — nothing to exercise.

### 3.2. Board (one card per send)
The board is a **dedicated permanent topic** named `🧪 Анализы`, General hidden (see §1.10).

**Pinned header** (posted once at setup, then `pinChatMessage`; lab surface = **Uzbek**, §3.7.4 —
RU kept in the `_t` pair for analytics). Bold = the title + «Как работать:» (+ the LAB3 «❓ Вопросы…»
line); italic = the sub-notes (the «Скидывайте файлы…» step detail + the programs note); program
icons are verbatim from Potential (`render/list_view.py`): 🤰 surrogate · 🤰🥚 surrogate+donor · 🥚 donor. `parse_mode=HTML`.
The **❓ Вопросы block is added by the bot in LAB3** (it `editMessageText`-s the pinned header) — in
LAB1 the header ships WITHOUT it (the `Ответить` button does not exist yet).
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

[LAB3 →] **❓ Вопросы от менеджера: жмите Ответить и пришлите ответ —**
[LAB3 →] _текст, фото, видео, что угодно._

Программы: 🤰 суррогат · 🤰🥚 суррогат+донор · 🥚 донор
_набор анализов у каждой свой, смотрите 📋 Список в карточке._
```
_(The fence above is a RU **dev-reference** only. The lab is shown the **Uzbek** rendering — the `uz`
side of the header's `_t(ru, uz)` pair; RU is kept for analytics/owner. The verbatim UZ header text
is authored at the spec-sync FINAL task, like every other UZ string.)_

Card =
**passport photo** message (identity is read off the passport — no name/age text in the caption) +
a short status caption + inline buttons. The bot edits the caption in place as status changes. A
re-send produces a brand-new card.

Every caption opens with the **program icon** (verbatim from Potential `render/list_view.py`):
🤰 surrogate · 🤰🥚 surrogate+donor · 🥚 donor — icon only, no word (matches the header style).
**Buttons are blue by default** (`styled_button(style="primary")` from
`libs/telegram/colored_button.py`, Bot API 9.4+) — **no red anywhere**, the confirm yes/no is blue.
The **ONLY two green exceptions** (both mean "active/done"): `📋 Список` turns green when everything
is collected, and `⏹ Остановить` is green while receiving is ON (§3.7). Captions are plain text (no bold/italic) unless noted. On-screen analysis
names may be **shortened** for readability/caption-fit; full names live in §3.5 (config data).

Card states (caption only; passport photo on top throughout). The `N/M` counter (M = panel size,
e.g. **28** for surrogate) and the 🟡/🟢 status come from collection progress → **LAB2**; in LAB1 the
board reaches "Пришла" + an open topic. (Mock-up numbers below are illustrative.)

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

Button behaviour:
- **`[📋 Список]`** — toggle (`📋 Список` ↔ `📋 Скрыть`), **identical on the board card AND inside the
  topic**: edits the caption in place to reveal/hide the program's panel as a **progress checklist** —
  an uploaded item gets a leading `✅`, a not-yet item is **plain text** (no `⬜` boxes). The button is
  **blue while collecting, and GREEN only when everything is collected** — a deliberate exception to
  the "all buttons blue" rule, signalling "done". Item names are editable seed data (§3.5). Surrogate
  = the 28 items of §3.5; ~880 chars fits the 1024 caption limit (~140 headroom) — if a panel grows
  past it, switch `📋 Список` to a separate message. 🤰🥚 = +АМГ; 🥚 = its own list.
- **`[✅ Пришла]` / `[❌ Не пришла]`** — ALWAYS confirm. On press **only the button row swaps** (same
  card, no new message) to a distinct yes/no — all blue. The **caption is untouched** (list stays
  expanded if it was):
  - `[✅ Пришла]` → `[✅ Да, пришла]` `[◀ Нет]`
  - `[❌ Не пришла]` → `[❌ Да, не пришла]` `[◀ Нет]`
  - during confirm there is no `📋` button; `[◀ Нет]` restores the action buttons matching the
    current caption state.
- **`[✅ Да, пришла]`** → state 2 "Пришла · ждём результаты". **`[❌ Да, не пришла]`** → **terminal
  "Не пришла"** card: `🤰 · ❌ Не пришла · <appointment date>`; records a no-show event; the per-send
  topic is **deleted**. Buttons: **`[📂 Топик]` ONLY if a topic was already created** (a question had
  built one → keep the rebuild entry for history); otherwise **no buttons**. A later visit is a
  brand-new card — the no-show card is never revived.
- **`[📂 Топик]`** — the single board entry button across "Пришла"/"Собираем"/"Собрано" (and no-show
  with a prior topic). Topic alive → jump in; topic deleted (24 h sweep / no-show) → **rebuild it
  from the DB 1:1** (passport, Q&A, files by `file_id`, checklist) **as if never deleted**, then jump.
  Idempotent: one user's double-click is absorbed by `ThrottleMiddleware`; two different users racing
  to first-create are serialized by a **Redis lock** so only ONE topic is born. The upload button
  `📎 Загрузить` lives **inside** the topic (§3.3), not on the board.

### 3.3. Personal topic — PER SEND (not per girl)
Each analyses dispatch = its OWN topic. The same girl directed again gets a NEW topic — it never
attaches to her previous round. Created on the first **`📂 Топик`** press **OR** the first
candidate-specific question (§3.6) — whichever comes first.

**Topic title** = `<status circle> 🤰 <full ФИО> <round marker>`:
- status circle (**LAB2** — needs progress): 🟠 not arrived → 🟡 collecting → 🟢 collected. In LAB1
  the title has no circle (nothing to count yet).
- program icon + Фамилия Имя Отчество (full ФИО from the anketa; Фамилия Имя if no patronymic).
- **round marker** to tell apart two concurrent rounds of the same girl — a short date, space-
  separated, no dot: `🤰 Рахмонова Озода 12 июн`. (The bot also tracks by `message_thread_id`.)
- Title is **plain text** — topic titles can't be bold/formatted; the icon bubble is a colour (or
  the 🤰 custom emoji if present in `getForumTopicIconStickers`).
- Same-girl concurrent rounds = two topics, distinguished by the round marker; a question routes to
  the topic of the **specific send/card** it was asked from (§3.6).

**On creation** the bot posts the **passport photo** and **pins it** (`pinChatMessage`) as the
topic anchor. Its caption **mirrors the board card 1:1** (§3.2 states) + buttons `📋 Список` and a
single `📎 Загрузить файлы`:
- before arrival (topic created via a question): `🤰 · 📅 12 июня · ⏳ Ждём`, `📎` is **red** →
  tapping shows toast «🔴 Девушка ещё не пришла» (upload blocked).
- after arrival: `🤰 · ✅ Пришла · 12 июня · ждём результаты`, `📎 Загрузить` is the blue/green
  receiving toggle (§3.7).
The topic header and the board card stay status-synced. Below the header flow the Q&A messages
(§3.6) and the file intake.

**Upload — full detail in §3.7/§3.7.1.** ONE `📎 Загрузить` toggle accepts everything (PDF/photo/
video; code routes video → УЗИ slot, papers → Opus vision). Files dropped while receiving is ON are
parsed passively; the 🟢 checklist fills; full panel → "collected".
**LAB1 builds only:** create topic, post+pin passport with the board-mirrored caption + `📋 Список`
+ the red/blue·green `📎` toggle, navigate. The actual intake / validation / checklist = LAB2 (§3.7).

### 3.4. Topic lifecycle (ephemeral)
- **Source of truth = DB** (JSONB snapshot: every slot + `file_id` + who + when + Q&A). The Telegram
  topic is a disposable rendering; `📂 Топик` rebuilds it 1:1 from the DB at any time.
- **Created** on first `📂 Топик` press OR first candidate-specific question.
- **Lives** until the round is **collected** (all slots filled). Then **deleted 24 h after
  "collected"**. An **abandoned incomplete** collection stays open indefinitely (auto-delete fires
  only after "collected").
- **`❌ Не пришла` deletes the topic immediately.** If a topic had been created (a question built
  one), the no-show card keeps `📂 Топик` so the history can be rebuilt; otherwise no topic existed.
- **Only the bot deletes topics** (lab managers aren't admins; the owner doesn't). The 24 h timer
  lives in **Redis** (survives restart) + a periodic sweep deletes due topics and cleans the Redis
  entry.
- **`📂 Топик` rebuild** re-posts each file by `file_id` (valid even after the message/topic were
  deleted — `file_id` outlives deletion). A re-posted file whose `file_id` has gone stale (rare) is
  shown as a "файл недоступен" placeholder + logged — never crashes the rebuild.
- **"Collected" (🟢) is sticky.** A lab member can delete only THEIR OWN Telegram message (Telegram
  has no permission to forbid that), but the bot already captured the `file_id` on arrival, so the
  slot stays filled and the status does not regress. "Replacing" a file = uploading a NEW file into
  that slot (the `file_id` updates; the slot stays filled). No 🟢→🟡 rollback.
- A **restored** topic re-applies the same lifecycle (re-collapses 24 h after collected).
- **Post-collected upload re-arms the timer.** Adding/replacing a file after 🟢 (§3.7.4) **resets the
  "collected" timestamp** → the 24 h delete timer restarts, so the topic is never deleted mid-replace.

### 3.5. The three panels (owner-given 2026-06-16; seed data, editable)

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

**🤰🥚 Surrogate + donor — the 28 above + 1:**
```
29. АМГ (антимюллеров гормон)
```

**🥚 Donor only — 10 items** (owner removed karyotype + fluorography from the source list; donor
source was Ukrainian, kept in RU for the lab surface, editable):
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

These are the validation slots per program. The УЗИ items may arrive as a video (one slot, by
`file_id`). All names are editable config — the owner renames/adds/removes without code changes.

**Language of panel names (decided 2026-06-17):** the lab surface is FULLY Uzbek, **including the
analysis names** in `📋 Список`. Each panel item is stored as an `_t(ru, uz)` **pair**: the **`ru`
side is canonical** — used to match Opus's extraction (the forms are Russian, Opus returns RU names)
AND for analytics/owner; the **`uz` side is the lab's display label**. So both languages live
side-by-side in the seed config: lab sees `uz`, stats use `ru` — **NO UZ→RU runtime translation is
ever needed** (no drift/translation risk in reports). The RU list above stays as the canonical
column; the UZ column is authored as the FINAL spec-sync task (medical terms, reviewed by a UZ
speaker).

### 3.6. Q&A manager ↔ lab (DEFERRED — couples to Potential, lands LAB3)

A two-way Q&A between a Потенциальные manager and the lab, mediated by the bot. The asking side
lives in Потенциальные, so the whole feature ships in **LAB3**; recorded here so the topic model
accounts for it.

- **Membership change (supersedes "managers not added"):** ALL active managers are added to the lab
  group as **read-only observers** (обзвон managers just watch). They never type or press lab
  buttons — the `TopicGroupGuard` deletes their text and denies their button presses; all their
  interaction is bot-mediated.
- **Asking (from Потенциальные):** the manager poses a question from a card. Routing:
  - **About a specific candidate** → the personal topic **of that specific send/round** (the
    candidate AND the round are known from the card the question is asked from — no manual pick, no
    AI). If that topic does not exist yet, **the bot creates it on this message** and the round's
    whole history (Q&A now, files later) lives there.
  - **General question** (from a separate "ask the lab" entry) → the board `🧪 Анализы`.
- **Question message** posted by the bot: starts with the manager's **name only** (e.g. «Айнура» —
  no «❓ Вопрос от» label; the bot is the Telegram sender, so the name goes in the text/caption) +
  the question, which can be **ANY content** (text/photo/video/file/sticker) + a blue `Ответить`
  button (only the `laboratory` user can press it — `TopicGroupGuard`).
- **Answering:** lab taps `Ответить` → a **Redis-backed FSM** "answering" (survives bot restart) →
  sends ANY content (text/video/photo/doc/sticker; soft validation = non-empty) → the bot posts it
  as a **native reply** (`reply_to_message`) to the question (the grey quote-block renders like the
  owner's screenshot) → **answer text only, no «Лаборатория» signature** → it **stays in the topic**
  (history) AND is **delivered to Потенциальные**. After the answer the **`Ответить` button
  disappears** (that exchange is closed).
- **Dialog = a sequence of independent one-shot Q→A pairs.** A follow-up is a NEW question message
  with its own `Ответить` button (not a persistent multi-turn thread on one message). In
  Потенциальные the candidate's card shows the running dialog; for the lab the messages sit in her
  topic (candidate-specific) or the board (general).
- **Topic-create trigger (canonical):** the first `📂 Топик` press **OR** the first
  candidate-specific question — whichever comes first. (`📎 Загрузить` lives INSIDE the topic, so it
  can NOT be a create trigger.) Q&A history is stored in DB (events/JSONB) so the ephemeral-topic
  delete/restore (§3.4) re-posts it on restore.
- **Pinned-header amendment** (a line about receiving questions + the `Ответить` button) is added in
  **LAB3**, not LAB1 — writing it before the button exists would confuse the lab.

### 3.7. File validation & intake (LAB2 direction — the core of the topic)

**ONE upload button** inside the topic — `📎 Загрузить` — accepting EVERYTHING (PDF, photo, AND
video; the code routes video → УЗИ slot, papers → Opus vision). It is a **toggle = a per-round Redis
flag (NOT an FSM)**:
- `📎 Загрузить` (**blue**, receiving OFF) → tap → receiving **ON**; button becomes `⏹ Остановить`
  (**green** — a second deliberate green exception to "all blue", meaning "receiving active") → tap
  → OFF.
- **Auto-off** when everything is collected (🟢) so an external person can't forget. (No-show closes
  the topic anyway.)
- A file (or anything) dropped while receiving is **OFF** → the **standard content-filter default**:
  the message is deleted + a self-deleting hint **«👆 Используйте кнопки меню»**
  (`ContentFilterTemplates.use_menu_buttons`, lab sees the UZ side). This is the SAME default rule
  used everywhere a message arrives outside an accepting state — no special "press Загрузить" popup.
  The per-mode «только файлы анализов» hint applies ONLY while receiving is ON and a non-file arrives.
- The flag is per **round** (any lab member can drop files once one turns it on), in Redis →
  crash-safe. File intake is **passive** (no FSM), so a manager question can arrive in parallel
  without collision; the **only FSM is "answering"** (`Ответить`, §3.6).

**Nothing is ever deleted** — every file stays in the topic for history, and the **full validation
trail is written to JSONB** so the owner can audit what the lab does. Model = **Opus 4.8**
(`claude-opus-4-8`).

**Per-file flow (`📎 Загрузить файлы`):**
```
File arrives → bot captures file_id immediately (nothing deleted, all kept for history)
  → Opus 4.8 vision reads the file DIRECTLY (PDF or photo — no Textract, no conversion)
  → Opus 4.8 in one pass extracts: (b) which analysis · (a) ФИО · (c) form date · (d) is it a real
    result? · the values (+ the reference column printed on the form)
Decision:
  🟢 hers + ≤1 week + real result + in panel  → fill the slot + store values
  📝 hers + >1 week, ≤2 months                 → fill WITH a caveat flag (recorded — accepted-but-stale)
  ⛔ >2 months / foreign ФИО / not in panel    → NOT slotted, flagged — file STAYS for history
  ⚠️ not a result / can't recognize (d)        → flag «не распознан / не результат» → lab re-sends clearer
  🔁 duplicate                                 → flagged as «дубль», freshest kept
  → every file's full trail (analysis, ФИО-match, date, flags, accepted?, who, when, values,
    deviations) → JSONB (audit)
  → completeness (1): recompute «не хватает: …»; all slots filled → 🟢
```

**No manual picker.** Opus is reliable on any reasonable photo, so the case "it IS an analysis but
unclear which" barely exists — either Opus recognizes it (accept) or it isn't a valid result
(`⚠️` flag, re-send). **AI unavailable / budget exhausted = NOT a manual fallback:** the file is
still accepted and **queued** (`file_id` captured), shown `⏳ ждёт распознавания`, and the bot
**auto-recognizes when the service returns** — the lab never gets stuck, nothing is typed by hand.

**Classify by CONTENT, ignore the filename** (verified on the real folder: a file named `сахар` was
actually a Коагулограмма). Opus reads the form's title, not the file name.

**One file → MANY slots; store EVERYTHING (it's all related data).** Verified on the real folder:
`гормон.pdf` = Пролактин + Т4 + ТТГ (+ Т3), `торч.pdf` = Toxo IgG/IgM + Rubella + CMV IgG/IgM (5
items), `пцр.pdf` = 5 infections. So ~15 files cover the 28-item panel. Opus returns a **structured
JSON per file**: `{analysis_types[], patient, date, parameters:[{name, value, unit, reference, flag}]}`.
The repo's Claude path is the `claude_agent_sdk` CLI (no native `messages.parse`), so the JSON is
**parsed defensively** (strip ```json fences + `json.loads` + one retry on parse failure).
The bot fills **every** panel slot that the file's parameters cover, and **stores ALL parameters**
(including ones not on the panel, e.g. Т3 — related data, kept in JSONB for analytics) — an extra
parameter NEVER rejects the file. Completeness = which of the 28 panel items are covered across all
files. The accepted reply is **always just `🟢 Принят`** (no analysis names — which slots a file
closed is shown by the green circles in `📋 Список` + the counter, not in the reply).

**Deviations → shown to the MANAGER** (not the lab — the lab isn't in Потенциальные). Stored in JSONB
now (LAB2); surfaced on the candidate's card in **LAB3**. The lab never sees deviations.

**Freshness — two thresholds (editable):** ≤1 week = fine; >1 week & ≤2 months = **accepted with a
recorded caveat**; >2 months = **not accepted** (still kept for history).

**Reject = keep + flag, never delete.** A file is rejected only when **the WHOLE file** is irrelevant
(foreign ФИО / >2 months / nothing from her panel) — not because of an extra parameter alongside
valid ones. Rejected files stay visible in the topic and recorded in JSONB.

**Values + deviations:** lab forms carry a reference column (result | norm | units). Opus extracts
value + reference per parameter → computes in-range / above / below → **deviation flags into JSONB**
(e.g. `гемоглобин: 180, норма ≤150 → ↑`). No hardcoded norms table — the norm is read off each form.

**Video (same `📎 Загрузить` button — code routes video to the УЗИ slot):** needs a **local Bot API
server** (`telegram-bot-api` container in **`--local` mode**: raises the download limit 20 MB → 2 GB
AND `getFile` returns a **disk path** — bot + server share the filesystem, so `ffmpeg` reads the file
directly, **NO download step**; free `API_ID`/`API_HASH` from my.telegram.org; webhook via Caddy
unchanged) + **`ffmpeg`**. Stored as the УЗИ slot by `file_id` (video itself never re-uploaded).

**Frame-extraction pipeline (verified vs mid-2026 vision best practices, web-researched 2026-06-17):**
- **Sampling = UNIFORM (`fps`), NOT scene-detection / keyframe.** Ultrasound is a continuous probe
  sweep with no hard cuts → scene-detect misfires; uniform + `mpdecimate` (drop static frames) gives
  even anatomical coverage. E.g. `ffmpeg -i f.mp4 -vf "fps=${N/dur},mpdecimate" -fps_mode vfr -pix_fmt rgb24 f_%04d.png`.
- **Lossless intermediate (PNG), encode ONCE.** Never stack JPEG passes (artifacts destroy small
  burned-in text/calipers). Extract at SOURCE resolution; resize as ONE deliberate Lanczos step.
- **Resize to Opus 4.8 native vision: long edge ≤ 2576 px, ≤ 4784 visual tokens** (Opus 4.7/4.8 are
  high-res — the old 1568 px figure is STALE; don't downscale to 768 px). Preserve aspect ratio;
  keep every edge > 200 px. Deliver via the **Files API** (`file_id`), images-before-text.
- **TWO tiers:**
  - **Tier A — verification «is this an ultrasound?» (the LAB2 goal):** 4–6 uniform frames, ~1024 px,
    **no denoise / no CLAHE** (speckle + on-screen probe UI HELP recognition), 1× JPEG q2. Cheap.
  - **Tier B — reading/measuring findings (FUTURE owner goal — NOT LAB2):** 12–24 deduped frames
    (`mpdecimate` + perceptual-hash), crop to the active sector, **keep RGB** (Doppler is colour),
    **mild & A/B-gated** despeckle (`hqdn3d`/`nlmeans`) + CLAHE + light `unsharp` (apply only if it
    measurably helps reading); **NO super-resolution** (Real-ESRGAN can HALLUCINATE anatomy — source
    is HD already); ≤ 2576 px; **always human-verified** (Anthropic: a VLM is assistive triage, NOT
    diagnosis — the doctor always decides). ~20 full-res Opus frames ≈ 96k tokens ≈ $0.48/video →
    counts against the $200 pool, so cap frame count.

**Degradation:** if Opus is unavailable or the $200/mo Agent-SDK pool is exhausted, the file
is accepted + **queued** (`⏳ ждёт распознавания`) and auto-recognized when the service returns — no
manual step. Budget note: Opus vision over all PDFs + video frames + deviation analysis draws the
pool — a conscious choice (levers later: cheaper model for trivia, fewer frames).

### 3.7.1. Signalling — header progress + per-file replies (synced board↔topic)

Validation runs **in the background** (`fire_and_forget`); the UI answers instantly. Two surfaces:

**Aggregate (one evolving line, board card ↔ topic header):** `🤰 · ⏳ Проверяю N/M ···` →
`🤰 · 🟡 Собираем N/M` → `🤰 · 🟢 Собрано M/M`. The counter rises live as each file finishes. The
walking dots `··· → ·· → ·` **REUSE the existing fail-safe animator**
`libs/services/claude_runner.py::_animate` (walking dots ~1.5 s, stops silently on any edit error —
the `anim-kills-answer` fix): **ONE animator per actively-collecting TOPIC only.** The **board mirror
updates ONLY when the counter changes** (a file finished) — it has NO own timer, so no double
animation and no flood (few topics collect at once + files finish ~every 20 s → well within rate
limits). Board carries the aggregate only (no per-file replies).

**Board↔topic sync rule (the single contract).** Every state-changing event updates BOTH surfaces:
- **Arrival confirmed on the board** (`✅ Да, пришла`) → if a topic already exists (a pre-arrival
  question built one), the bot ALSO edits that live topic header from `⏳ Ждём`/red-`📎` to
  `Пришла`/blue-`📎` in the same action. Board action always propagates into the live topic.
- **No-show** (`❌ Да, не пришла`) → board caption → terminal; the topic is DELETED (no header
  update — deletion IS the topic-side effect).
- **File finished** → topic header counter ticks AND the board mirror is edited (counter-change only).
- **Queued file (`⏳ ждёт распознавания`)** → counter does NOT move, so neither surface ticks; the
  topic header may sit on `⏳ Проверяю N/M` while the board shows the last `🟡 Собираем N/M` — this is
  expected, NOT a desync; both reconcile the instant the file resolves. The DB snapshot is the truth;
  a `📂 Топик` rebuild always restores the surfaces from it.

**Per-file reply (in the topic, under each uploaded file via `reply_to_message`):** ONE reply per
file, edited through stages: `⏳ Загружаю…` → `🔎 Распознаю…` → result. **No running dots per file**
(28 parallel animations would hit Telegram flood limits + the past `anim-kills-answer` race) — just
stage steps. Video stages: `⏳ Загружаю видео…` → `🔎 Проверяю УЗИ…` → result.

**Result templates (RU; `{…}` filled by the model; the reply quotes the file so no analysis name in
"accepted"):**

| Case | Reply |
|---|---|
| Accepted (even if the file closed several slots) | `🟢 Принят` (always just the word — WHICH slots closed is seen in `📋 Список` + the counter, not in the reply) |
| Accepted, stale >1 wk ≤2 mo | `📝 Принят, анализ старше недели` |
| Not a result / unrecognized | `⚠️ Это не результат анализа: {причина}` / `⚠️ Не распознан — пришлите фото чётче` |
| Foreign form | `⛔ Бланк на другое имя ({ФИО с бланка}) — не зачтено` |
| Older than 2 months | `⛔ Бланк от {дата} — старше 2 месяцев, не зачтено` |
| Not in her panel | `⛔ {Анализ} нет в её списке — не зачтено` |
| Duplicate | `🔁 Дубль` |
| Video — ultrasound | `🟢 Принят` |
| Video — not an ultrasound | `⚠️ Это не видео УЗИ` |
| Waiting (AI down/queued) | `⏳ ждёт распознавания` |

**Checklist (`📋 Список`, identical board+topic):** accepted items get a leading **🟢** (green
circle), not-yet items are plain text; the `📋 Список` button turns green only when fully collected.
Strings are `_t(ru, uz)` — **lab sees Uzbek**; RU kept for analytics (§3.7.4).

### 3.7.2. Topic content rule — 3 modes (which input is accepted depends on the mode)

The personal topic's content rule lives in the NEW `TopicGroupGuard`, which reads the **per-round
Redis receiving flag** (NOT the FSM-keyed `ContentFilterMiddleware` — it can't see a Redis flag,
P1/§4b); it deletes the message + a self-deleting hint after ~3 s. **What is accepted depends on the
receiving mode** — and the **hint differs by mode**:

| Mode | Accepted | Anything else → delete + hint |
|---|---|---|
| **Загрузка ВКЛ** (`📎` pressed) | files: PDF / photo / video → parsed | text/gif/sticker/emoji → hint **«Здесь принимаются только файлы анализов»** |
| **Загрузка ВЫКЛ** (default) | nothing | any input (even a file) → standard hint **«👆 Используйте кнопки меню»** |
| **Ответ** (lab pressed `Ответить`) | ANY content = the answer → kept, delivered to the manager | — (nothing deleted) |

Notes: a valid file accepted while ON gets NO hint (just its per-file reply 🟢). `⏹ Остановить`
stops accepting NEW files but the files already dropped while ON **finish processing** (no abrupt
cancel).

**Why upload and `Ответить` never collide.** File intake is **passive — NOT an FSM** (just the
per-round Redis flag), so it occupies no state and can't block or be blocked. The ONLY FSM is
`answering`, and it is **per-user-per-topic** (`USER_IN_TOPIC` key = chat·user·thread): the
`answering` state sits ONLY on the lab employee who pressed `Ответить`, in this one topic. Another
lab member in the same topic has a different key and keeps uploading in parallel. The manager never
types in the topic either — they ask from Потенциальные and the **bot posts** the question (a plain
sendMessage, no FSM). So: question appears → employee A answers (A's next message = the answer) →
employee B's uploads continue → background recognition runs on `fire_and_forget` — all independent.
**Edge (rare, accepted):** if the SAME employee presses `Ответить` and then drops an analysis file
before sending the answer, that file is taken as the **answer** (answer mode = any content), not a
parsed upload — their uploads are effectively paused until they answer; other members' uploads are
unaffected.

### 3.7.3. Access matrix — who presses what, when, what shows

**ALL bot buttons (board + topic) are pressable ONLY by the `laboratory` role.** Managers are
read-only observers in the group (they work via Потенциальные) — a non-`laboratory` button press →
toast «🔴 У вас нет доступа» (`TopicGroupGuard`, §4a). Owner can act for testing.

| Surface · button | Who | When | Result / what shows |
|---|---|---|---|
| Board `📋 Список` | laboratory | any | toggle checklist (🟢/plain), button green when collected |
| Board `✅ Пришла`/`❌ Не пришла` | laboratory | "Ждём" only | yes/no confirm (in-place, all blue) |
| Board `📂 Топик` | laboratory | whenever a topic exists — after Пришла, OR after a pre-arrival question, OR no-show with a prior topic | jump / rebuild-from-DB |
| Topic `📋 Список` | laboratory | any | same as board |
| Topic `📎 Загрузить`/`⏹ Остановить` | laboratory | after Пришла (red toast «Девушка ещё не пришла» before) | receiving toggle (§3.7.2) |
| Topic `Ответить` (on a question) | laboratory | a question exists | enter answer FSM (§3.6) |
| Any bot button | NOT laboratory | any | toast «🔴 У вас нет доступа» |
| Text in the **board** topic | anyone | any | deleted + hint (lab «Пользуйтесь кнопками 👇», other «🔴 нет доступа») |
| Content in a **personal** topic | laboratory | any | per §3.7.2 (mode-dependent) |

**Roles:** add `LABORATORY = "laboratory"` to `ManagerRole` (`OWNER`/`MANAGER`/`TRAINEE`/`ACCOUNTANT`
already exist; `owner` is present). **Enrollment is a hard prerequisite:** the owner must enrol at
least one `laboratory` user (gives me the telegram id → a `laboratory` row) BEFORE anyone can press
anything — otherwise all buttons deny and the cards just sit.

### 3.7.4. Language, resilience & remaining edge details

- **Language — lab surface is UZBEK (incl. analysis names).** Every bot string the lab sees
  (buttons, hints, per-file replies, header, checklist, **and the analysis names in `📋 Список`**)
  renders in **Uzbek**. All strings — panel names included — are authored as `_t(ru, uz)` pairs; the
  **Russian is kept for analytics/owner AND as the canonical match key for Opus extraction**, the lab
  just sees the `uz` side. Because both languages are stored together, **stats need NO UZ→RU
  translation** (§3.5). A manager's
  Q&A question is **passed through in the manager's own language** (RU or UZ, as written in
  Потенциальные) — **never translated**.
- **Claude down → queue, not noise.** A file waits in a Redis/DB **queue**; a periodic background
  worker (reuses the APScheduler pattern) re-attempts each waiting file. **Interval = two modes by
  error category:** transient (`server_overloaded` / `timeout` / `rate_limit`) → **every ~60 s**
  (recovers in minutes); **`credit_limit`** ($200/mo pool — won't recover for days) → backs off to
  **~1/hour** (no point spawning a CLI per minute for nothing). Retries continue until the file
  recognizes. Unlike the normalizer/assistant (interactive → show the `⚠️` banner, user re-submits),
  the lab is fire-and-forget: **no banner to the lab** — it sees only `⏳ ждёт распознавания` (calm,
  honest "in progress" — not a freeze). The real error (rate_limit / **credit_limit** =
  $200/mo pool / timeout / down — classified by `classify_error`) goes to **our error-topic
  THROTTLED ~1/hour per error type** — NOT once per retry, so the topic isn't spammed. **Mechanism
  (lab-side, the global `TelegramErrorHandler` is NOT modified):** before `logger.error`, a Redis
  `SET lab:err_throttle:{category} NX EX 3600` — log → error-topic ONLY when the key was just
  created; otherwise skip the log (the file is still queued + auto-retried). First error per hour
  always surfaces (satisfies "prod errors must reach the topic"); the rest of that hour stay silent.
- **Video infra (local Bot API server) down** — same pattern: video accepted by `file_id` (slot
  closed by presence); the "is this an ultrasound?" check is **queued** and caught up when the
  server returns. Low risk (it's a local container, mostly only the deploy window).
- **Replace / duplicate is decided by CODE, not Claude.** Claude only RECOGNIZES what a file is; the
  slot logic is deterministic: the analysis already has a file → **the newest replaces it** (by the
  form date; same-or-older = silent dup). Per-slot fill is an **atomic upsert keyed by (round,
  analysis)** so two files for one slot in a batch resolve deterministically. The reply stays
  `🟢 Принят`.
- **`📎` stays after "collected".** In the 🟢 state the `📎` toggle is **still rendered** (blue) — to
  replace/add a file the lab turns receiving back ON and sends it; no special "replace" button.
- **Name-match is TOLERANT (fuzzy).** Claude compares the form's name to her ФИО by meaning —
  transliteration / minor typo (Рахмонова vs Рахманова) = still hers, not a false `⛔`.
- **One stateless Opus call PER FILE, run in parallel** (`asyncio.gather` with a concurrency cap) —
  NOT one big call for all files. A multi-analysis file (e.g. гормон = Пролактин+Т4+ТТГ) is still
  ONE call (extracts all its analyses at once). Each call is an **independent fresh context** — Claude
  has no memory of the other files (deliberate isolation; one bad file can't corrupt the others).
  (`cache_control` prompt caching is an **anthropic-SDK feature, NOT available on the current
  `claude_agent_sdk` CLI path** — a future cost optimization only if we ever switch to the native
  SDK.) Why per-file vs one batched call: per-file gives live per-file streaming (⏳→🔎→🟢),
  isolation, and clean vision-fallback for scans. Levers later if budget bites: keyword-classify the
  type with a cheaper model (Sonnet) for trivia, group tiny same-type files, fewer video frames.
- **Concurrency model — SEPARATE pools (decided 2026-06-17, web-verified).** One `claude_agent_sdk`
  CLI process = **one file at a time** (not a multi-session server); parallelism = more processes
  (`asyncio.gather`). Today ONE global semaphore (`_QUERY_SEMAPHORE=2` in
  `libs/services/claude_process_manager.py`) is SHARED by normalizer + assistant → a lab batch would
  starve managers. Fix: **two configurable semaphores** in that libs module — **interactive
  (normalizer + assistant) = ~2–3** and **lab = 2** (lab processes ≤ 2 files in parallel; a 15-file
  batch runs in ~8 waves) — so neither starves the other. The cap is an **ОЗУ budget, NOT CPU cores**
  (each CLI ~300–500 MB, I/O-bound — waits on the API). **Anthropic side:** ≤5 concurrent is trivial
  for RPM; only a low-tier ITPM burst (vision images ~4784 tok each) could 429 → already handled
  (`rate_limit` → queue + back-off). Real ceiling = the $200/mo pool, not RPM.
- **Process-stability hardening (GLOBAL, libs — protects ALL three surfaces).** Claude CLI has a
  documented memory leak in long sessions + zombie/orphan accumulation. Our process-per-question
  model already avoids the long-session growth; residual risk = orphaned processes. Add in
  `libs/services/` a **`NODE_OPTIONS=--max-old-space-size` cap per CLI** + a **watchdog that reaps
  zombie `claude` processes**. Not lab-specific — it hardens normalizer + assistant + lab at once.
- **Infra (LAB2):** to run interactive(2–3) + lab(2) = ~5 CLI procs (~2 GB) + Postgres/Redis/app +
  local Bot API server (video) + ffmpeg spikes, **4 GB is too tight → upgrade the instance to 8 GB**
  (recommend **`m7g.large`** Graviton, non-burstable, ~$47/mo on a 1-yr Savings Plan / ~$71 on-demand,
  eu-central-1; current ≈ t3.medium 4 GB ~$35) and raise the `api` container `mem_limit` 2 GB → 4 GB
  in `deployment/compose.yaml`. Exact pool numbers tuned by an ОЗУ measurement at LAB2.

## 4. Architecture

- **New project `lab/`** (layered: handlers → services → repositories via Dishka). Own provider
  files under `lab/providers/`. Discovered like other feature packages. No cross-project imports.
- **Lab config** = data (name, forum group id, **board topic id** = permanent dedicated topic,
  panel). Adding/swapping a lab = a config row, no schema change. Validation is lab-agnostic ("are
  all panel items present"). The board topic id is created once and treated as a constant; bot
  recreates + rewrites it only if a human deletes the board topic.
- **Storage:** append-only event log (source of truth: announced / came / no-show / upload-started
  / slot-filled / collected / topic-archived / restored) + a denormalized **JSONB snapshot per
  send** (identity, program, lab, per-slot {status, file_id, who, when}, `extracted` sub-object for
  Level-2 values, timings). Files are NOT stored — only `file_id` references.
- **Extraction adapter** (deferred build): Opus 4.8 vision via `claude_agent_sdk` reads the file
  directly → defensive JSON parse → canonical JSONB → validation. No Textract/OCR layer. Degrades to
  a retry queue (no manual picker).
- **Persistent 24 h sweep** for topic cleanup (APScheduler / DB-driven, survives restart).
- **Outward interface** (for Phase 2): the project exposes "collected / missing X" + file refs;
  the Potential 🧪 stage will consume it without importing `lab/`.

## 4a. Access & content guard — `TopicGroupGuard` (new, in `libs/`)

A NEW **generic, reusable** middleware in `libs/` for any forum-topic group surface (lab now,
other topic features later). It is a fusion of the existing `ManagerAccessMiddleware` (toast on
deny, denied-cache, `access_denied` log) and `ContentFilterMiddleware` (delete junk + self-deleting
hint via `schedule_delete`) — but for a **group/topic** surface, not DM/FSM.

Constructed by the feature with:
- `is_allowed(chat_id, user_id) -> bool` — the feature's whitelist resolver. For lab = "is this a
  manager with role `laboratory` bound to this lab?" (owner bypasses for testing).
- texts (bilingual `_t`): `no_access` = «🔴 У вас нет доступа», `use_buttons` = «Пользуйтесь
  кнопками 👇».

Behaviour:

| Event | Whitelisted (laboratory) | Anyone else |
|---|---|---|
| Button press | pass to handler | toast `no_access` (`callback.answer(..., show_alert=False)`), stop |
| Text in board topic | delete + self-deleting `use_buttons` hint | delete + self-deleting `no_access` hint |

- The board topic is bot-cards only → **all** text is deleted (hint differs by who wrote it),
  **EXCEPT** a lab employee in `answering` mode — their reply to a general question is allowed (LAB3).
  The board is deliberately **NOT a Telegram-closed topic** (`closeForumTopic`): a closed topic is
  admins-only and CANNOT exempt the answering employee, so we keep it OPEN and let the guard imitate
  closure. **Never "improve" this to a closed topic** — general-question answers would break.
- Personal-topic content is **mode-dependent** (receiving ON/OFF/answer) — see §3.7.2.
- Telegram toasts have no colour/icon — the 🔴 is an emoji in the text.
- Denied attempts are logged (`access_denied`, security).
- Bot must be **admin** (sees all messages despite privacy mode; can delete + manage members).

**Reuse target:** lives in `libs/middleware/feature/topic_group_guard.py` + texts in
`libs/templates/topic_group.py`. The lab feature just constructs it with its resolver; future
topic-group features reuse it as-is.

**Group bootstrap & ongoing management:**
- **One-time bootstrap (manual, per lab group):** a human creates the supergroup, enables Topics
  (forum), adds the bot, promotes it to admin with `can_manage_topics` + `can_restrict_members`
  (+`can_delete_messages`). No bot/MTProto can do this (Telegram forbids a bot creating a group or
  self-promoting). **No MTProto anywhere in the project.** After this, the bot auto-runs:
  `setChatPermissions` (members: send media ON, `can_manage_topics` OFF), `hideGeneralForumTopic`,
  `createForumTopic`(board), pin header.
- **Ongoing (fully automated by the bot via Bot API + our DB, zero manual):** enrol/remove lab
  managers (`laboratory` role rows; invite link), set member permissions
  (`setChatPermissions`/`restrictChatMember`), deactivate inactive (`is_active=false` → guard
  denies + optional `banChatMember`).

## 4b. Reuse inventory (verified against code 2026-06-17)

Confirmed existing building blocks the lab feature reuses as-is (path → surface):
- **Colored buttons** — `libs/telegram/colored_button.py` → `styled_button(text, cb, style="primary"|"success"|"danger"|"default")` (Bot API 9.4+). Blue = `primary`, green = `success`.
- **Access/roles** — `libs/middleware/feature/manager_access.py::ManagerAccessMiddleware` (TTLCache allowed/denied, binds `manager_id`+`manager` to log contextvars, denied callback → toast). `ManagerRole` in `libs/models/enums.py` (OWNER/MANAGER/TRAINEE/ACCOUNTANT) → **add `LABORATORY`**.
- **Junk cleanup** — `libs/common/schedule_delete.py::schedule_delete(bot, chat_id, ids, delay=3.0)` (suppresses already-deleted).
- **24 h sweep scheduler** — `scheduled_jobs.py` + `libs/scheduler/scheduler.py` (APScheduler `AsyncIOScheduler`, cron in Tashkent, jobs re-registered on startup; per-topic due-time lives in Redis/DB).
- **Claude error banners** — `libs/templates/claude_banners.py::ClaudeBannerTemplates.classify_error()` → category Literal incl. `credit_limit` (the $200/mo pool) + `banner_or(fallback)`.
- **Mock-server forum** — `tests/mock_server/methods/forum.py` ALREADY has `createForumTopic`/`editForumTopic`/`closeForumTopic`/`reopenForumTopic`/`pinChatMessage` + `message_thread_id` routing. **Missing only `deleteForumTopic` + `hideGeneralForumTopic`** (`editGeneralForumTopic` not needed — dropped).
- **Migrations / discovery / providers** — new namespace `db/migrations/lab/` registered in `db/migrate.py`; routers via `auto_discover()`; providers via `get_all_providers()` — all generic, lab adds one entry each in `main.py`.

Brand-new (must build, NOT reusable as-is):
- **Forum-topic creation in production** — no prod code creates topics today (`message_thread_id` is only read). All `create/delete/close/hideGeneral` calls are new.
- **Content rule by Redis flag** — `ContentFilterMiddleware` is **FSM-state-keyed only**; the `📎` receiving mode is a Redis flag → that logic lives in the NEW `TopicGroupGuard`, NOT the existing filter (see P1).
- **Claude vision + JSON** — VERIFIED 2026-06-17 on the real forms: the repo's `claude_agent_sdk` CLI (model `opus`) reads PDFs + phone photos + Cyrillic + multi-page directly and extracts correct values + deviation flags. JSON shape is NOT guaranteed (markdown fences appear) → defensive parse (strip ```json fences + `json.loads` + retry). Native `anthropic` SDK NOT needed (and no `ANTHROPIC_API_KEY` is set). See P2/§3.7.
- **1/hour error throttle** — `TelegramErrorHandler` dedups identical consecutive errors only (no time window); needs a timestamp throttle (P4).
- **Redis lock** — no true distributed lock (`RedisObzvonLock` is a flag); first-create race needs `SET key NX EX` (P5).
- **`laboratory`↔lab scoping** — `managers.role` has no scoping column; needs a binding (migration).

## 4c. Dependencies & `.env` — ONLY what's NOT in the stack today

**LAB1 — NO new pip/system dependencies.** Everything is already present (aiogram 3.27 forum methods,
asyncpg, redis, apscheduler, dishka, stamina, claude-agent-sdk). The only LAB1 requirement is
Telegram infra (forum supergroup + bot admin `can_manage_topics`, §11) — not a package.

**LAB1 `.env` (config data, not secrets):**
- `LAB__<LABNAME>_GROUP_ID` — the lab forum supergroup id.
- `LAB__<LABNAME>_BOARD_TOPIC_ID` — the permanent `🧪 Анализы` board topic id (created once, §1.10).
  (May instead live in a `lab` config table — decide at Plan; either way these two values are needed.)

**LAB2 — NEW dependencies:**
- **`ffmpeg`** — system package, **add to `deployment/Dockerfile`** (host has it; the prod image does
  not). For video frame extraction.
- **local `telegram-bot-api` container** — self-hosted, `--local` mode, for >20 MB video downloads
  (new service in `deployment/compose.yaml`).
- **`Pillow`** (pip) — OPTIONAL, only if frame resize/JPEG-encode isn't done in `ffmpeg` itself.
- (recognition reuses the EXISTING `claude-agent-sdk` — no new dep, no API key.)

**LAB2 `.env` (NEW):**
- `LAB__TG_API_ID` + `LAB__TG_API_HASH` — free from my.telegram.org, required to run the local
  `telegram-bot-api` server.
- `LAB__BOT_API_BASE_URL` — e.g. `http://telegram-bot-api:8081`, the base URL the bot points at for
  video downloads (the local server returns a disk path in `--local` mode).

**NOT needed (explicitly):** no `ANTHROPIC_API_KEY` (CLI/subscription path), no AWS/Textract creds
(dropped). Future Tier-B УЗИ reading (not LAB2) would add `imagehash` (+ maybe `opencv-python` for
CLAHE) — flagged, not now.

## 5. Files affected (File Map) — proposed, LAB1 slice

| Path | What |
|---|---|
| `lab/` | new project root |
| `lab/config/labs.py` (or DB table) | lab registry (name, group id, board topic id, panel) |
| `lab/models/` | send record, slot, panel, status enums |
| `lab/features/board/` | board card render + buttons (list toggle, пришла/не пришла confirm, загрузить, топик) |
| `lab/services/topic_service.py` | hide General + create/maintain board topic + post & pin header (`pinChatMessage`); create/delete/restore personal topics; re-post by `file_id` |
| `lab/services/send_service.py` | create a send, drive status transitions |
| `lab/features/board/` (temp `/lab_test`) | TEMP owner-only command seeding a test send (LAB1 only; removed in LAB3 when Потенциальные becomes the producer) |
| `lab/repositories/` | event append + JSONB snapshot read/write |
| `lab/providers/` | Dishka providers (config, services, repos) |
| `libs/middleware/feature/topic_group_guard.py` | **NEW generic** guard (access toast + delete junk + hint) — reusable |
| `libs/templates/topic_group.py` | bilingual `🔴 У вас нет доступа` / `Пользуйтесь кнопками 👇` |
| `libs/models/enums.py` (`ManagerRole`) | add `laboratory` role |
| `db/migrations/{lab,call_bot}/...` | new `laboratory` role value (where roles are stored) + lab↔manager binding for scoping |
| `db/migrations/lab/001_init.sql` | events + snapshot tables (new namespace) |
| `lab/templates.py` | bilingual `_t(ru, uz)` strings |
| Mock-server | add ONLY `deleteForumTopic` + `hideGeneralForumTopic` — `createForumTopic`/`editForumTopic`/`closeForumTopic`/`reopenForumTopic`/`pinChatMessage` + `message_thread_id` already exist (`tests/mock_server/methods/forum.py`, verified 2026-06-17) |
| `tests/lab/...` | unit + handler (MockTelegramBot) + E2E happy/no-show |
| `docs/lab/general-board.md` + `docs/lab/system/general-board.md` | spec pair |

## 6. Edge cases

1. **`Пришла` mis-tap** — covered by the mandatory yes/no confirm.
2. **Abandoned (came but didn't finish)** — the card stays in its LAST state: `Пришла · ждём
   результаты` if 0 files came, or `Собираем N/M` if some did — never auto-deleted (auto-delete fires
   only 24 h after "collected"). **No `Пришла → Не пришла` rollback** (owner decision 2026-06-17):
   once arrival is confirmed there is no undo; an incomplete collection is honest data. Owner-editable
   long sweep later if needed.
3. **Wrong slot / Claude error** — no manual re-assignment; to fix a file re-send it via `📎`
   (newest by form date replaces, §3.7.4), and a Claude error queues the file for auto-retry
   (edge 16).
4. **Extra files not in the panel** — a WHOLE file foreign to her panel is `⛔ не зачтено` but KEPT
   (history); extra PARAMETERS inside an otherwise-valid file are stored (never reject the file).
   Neither affects "collected" (consistent with §3.7).
5. **Double `[📂 Топик]` (one user)** — absorbed by the GLOBAL `ThrottleMiddleware`
   (`libs/middleware/dispatcher/throttle.py`, on `dp.callback_query.middleware()`, key
   `(user_id, callback_data)`, 1 s + held during the handler). It is dispatcher-level → **lab
   inherits it automatically, no per-feature wiring**. But it keys on `user_id`, so it does NOT
   cover **two DIFFERENT users racing to first-create** (different keys → both pass). That race is
   closed by a NEW **Redis lock** `SET lab:topic_create:{send_id} NX EX 10`: the winner creates the
   topic + writes its `message_thread_id` to DB; the loser (NX fails) briefly waits, reads the
   stored id, and jumps into the SAME topic. One topic, no dupes. (No distributed lock exists yet —
   `RedisObzvonLock` is a flag — this `SET NX` is new, P5/§4b.)
6. **Same girl, concurrent rounds** — two live topics; distinguished by the round marker in the
   title (`🤰 Рахмонова Озода 12 июн` / `… 5 июн`). A question routes to the specific send's topic.
7. **`Не пришла` then she comes** — a fresh send (new card + new topic); the no-show card is never
   revived.
8. **Re-take round** — new send = new card + new per-send topic; files never mix with old rounds.
9. **Bot lost rights / removed from group** — create/delete/send fail → log to error topic, status
   never lies.
10. **Restore with many files** — re-post sequentially (rate-limit aware), not in one burst.
11. **Passport missing at send time** — bot asks the manager to drop it before posting the card.
12. **Lab deletes their own file message** — Telegram can't forbid it; moot — the bot captured the
    `file_id` on arrival, so the slot stays filled and rebuild re-posts it. 🟢 is sticky.
13. **Stale `file_id` on rebuild** — placeholder "файл недоступен" for that one file + log; rebuild
    of the rest continues.
14. **Question creates a topic before arrival → `Не пришла`** — topic deleted, but the no-show card
    keeps `📂 Топик` to rebuild the Q&A history from the DB.
15. **Question after the 24 h delete** — `📂 Топик` logic rebuilds the topic for the new question.
16. **Claude down** — file queued (`⏳ ждёт распознавания`), auto-retry; error to our topic
    **throttled ~1/hour**, never per-retry (§3.7.4).
17. **Video server down** — video accepted by `file_id` (presence); УЗИ-check queued (§3.7.4).
18. **Fuzzy name** — transliteration/typo of ФИО ≠ a false `⛔ чужой` (§3.7.4).
19. **Replace a wrong file** — re-send via `📎` (stays after collected); newest replaces by form
    date; per-slot atomic upsert (§3.7.4).
20. **Lab surface in Uzbek**, manager Q&A passed through in the manager's language (§3.7.4).
21. **Same employee answering + uploading** — the only FSM is per-user `answering`; while in it that
    employee's next message (any content) is taken as the answer, so a file they drop becomes the
    answer, not a parsed upload (rare, accepted). Passive intake + other members' uploads run in
    parallel (per-user `USER_IN_TOPIC`, §3.7.2).
22. **Bot restart mid-recognition** — a file accepted but not yet marked done stays in the Redis/DB
    queue; the background worker resumes it on startup (nothing lost). The per-slot atomic upsert
    keyed by (round, analysis) makes a re-run idempotent — no duplicate slot, no double-count.

## 7. Phasing

**LAB1 (now):** project skeleton, lab config, General board (cards, list toggle, пришла/не пришла
confirm, загрузить, топик), per-send topic create + navigate, event+snapshot storage skeleton,
24 h sweep + restore, mock-server topic routes, spec pair.

**Deferred (later phases, each its own Design):**
- LAB2 — topic internals (§3.7): ONE upload toggle (📎/⏹, Redis flag, blue/green, auto-off on
  collected); passive intake (Opus 4.8 vision direct — no Textract, no conversion); validation (which
  analysis · ФИО · 2 freshness thresholds · is-a-result · completeness; reject = keep+flag, never
  delete); NO manual picker — AI-down → queue + auto-retry; values + **deviation flags** from the
  form's norm column → JSONB; **full validation trail in JSONB (lab audit)**; signalling (animated
  header N/M synced board↔topic + per-file reply stages, §3.7.1); **video УЗИ validation via a local
  Bot API server (2 GB) + ffmpeg → frames → Opus**.
- LAB3 — wire to Potential 🧪 (lab events drive the stage; board auto-cleanup once the card is the
  entry point) + **Q&A manager↔lab (§3.6)**: add active managers as observers, ask-from-card →
  candidate topic / general → board, `Ответить` Redis-FSM, native-reply dialog, deliver to
  Потенциальные, header amendment. **Manager comfort (LAB3 notes):** (a) **NO notifications are sent to
  anyone — no pings at all** (owner 2026-06-17). The lab group is simply muted/background for
  managers. (b) The manager sees everything **passively** on his card in Потенциальные whenever HE
  opens it (status, answer, results) — he never browses the lab group and **the bot never pushes
  anything to him** (the result view is defined in the Потенциальные/LAB3 phase).
- LAB4 — doctor forwarding.
- LAB5 — `Другое` (custom panels, analyses split across multiple labs).
- Later/maybe — ultrasound video analysis.

## 8. Drafted specs (finalized as Execute's FINAL task)

New spec pair under `docs/lab/`:
- `docs/lab/general-board.md` (MANAGER/lab spec): the General board — card states, buttons,
  confirmations, list, what each press does, every outcome. English prose + RU/UZ strings table
  per the project rule. `SKILL_PROJECTS` tuple gains `lab` in the same phase (drift-lock coverage).
- `docs/lab/system/general-board.md` (SYSTEM spec): screens↔files, events, JSONB snapshot shape,
  topic lifecycle/sweep, lab config, Bot API methods + admin prerequisites, error paths.

## 9. Logging

`module=lab`. Behavioural capture for lab-group button presses (пришла/не пришла/загрузить/топик)
+ business events (announced / came / no-show / upload-started / collected / topic-archived /
restored) with a `send_id` correlation id. Attribute to the lab group + candidate. External APIs
(Claude) wrapped with `@stamina.retry` + error-topic on failure (deferred-build parts).

## 10. Pre-mortem / risks

- **Forum prerequisites** — the lab group MUST be a forum + bot admin with `can_manage_topics`,
  else nothing works. Make it a hard startup/config check with a clear error.
- **`file_id` longevity** — relied on for restore; same-bot `file_id`s are long-lived, but a very
  old id could theoretically expire. Mitigation: snapshot keeps all ids; if a re-post fails, log +
  surface, don't crash.
- **Agent-SDK budget** — Level-2 extraction draws the $200/mo pool (~15 PDFs/girl). On exhaustion
  the file is accepted and **queued** (`⏳ ждёт распознавания`), auto-recognized after the monthly
  refresh — no manual picker (deferred-build concern, flagged now).
- **~~AWS dependency~~ — DROPPED.** Live testing (2026-06-17) showed Opus reads Cyrillic PDFs +
  photos + multi-page directly; Textract is not used (it likely can't do Cyrillic anyway). No AWS
  creds/IAM/region/failure-mode at all.
- **Claude CLI memory leak / OOM** — the CLI can leak in long sessions + leave zombie processes; 5
  concurrent processes × leak could OOM the container. Mitigation (libs, global): per-process
  `NODE_OPTIONS=--max-old-space-size` cap + a zombie-reaper watchdog + our short-lived
  process-per-question model. Bound worst case; never let it grow unbounded (§3.7.4).
- **RAM budget / instance** — separate interactive+lab pools need ~8 GB (4 GB OOM-risk). Upgrade to
  `m7g.large` (8 GB) + `api` `mem_limit` 4 GB BEFORE enabling lab extraction (§3.7.4 / §11).
- **Point-in-time web figures — RE-VERIFY at LAB2 build.** The numbers gathered via web research on
  **2026-06-17** change over time: EC2 prices (m7g.large ~$47/71, eu-central-1), Opus vision limits
  (2576 px / 4784 tokens), RAM/process (~300–500 MB), Anthropic rate-limit tiers, and the
  Textract-no-Cyrillic claim. Treat them as a 2026-06-17 snapshot — re-check pricing + model limits
  when LAB2 is actually built, don't trust these verbatim months later.

## 11. Prerequisites (manual, before/with LAB1)

- Create a **test** forum supergroup (topics enabled) + add the bot as admin with
  `can_manage_topics`; put its id in config.
- Create the **prod** lab forum group likewise (the partner lab — e.g. zilolamedical).
- **Permissions lock:** grant `can_manage_topics` ONLY to the bot. Lab employees join as plain
  members (no admin) so they cannot delete the board or any topic. Only the group owner can — kept
  as the recreation safety net.
- **Group creation is MANUAL** (no MTProto anywhere): the human creates the supergroup, enables
  Topics, adds the bot, promotes it to admin (`can_manage_topics` + `can_restrict_members`
  [+`can_delete_messages`]). Everything after that — member permissions, hide General, board topic,
  header pin, enrol/deactivate lab managers — the bot does itself (§4a).
- **Group is PRIVATE — visible only to members.** A private forum supergroup: **no public
  `@username`, join by invite link ONLY, not searchable / not discoverable** by non-members. Set by
  the human at creation (a bot can't change group type/privacy). Mandatory — medical data + passports
  must never be reachable from outside the membership.
- **Lab managers enrolled manually**: owner gives the telegram id → a `laboratory` manager row.
- **One-time bot setup per lab group:** hide General (`hideGeneralForumTopic`), create the
  permanent board topic `🧪 Анализы` (`createForumTopic`, icon 🧪 per §1.10), store its
  `message_thread_id` in config. Also `setChatPermissions` to lock member rights (manage_topics OFF;
  send messages + documents/photos/videos ON). Managers are NOT added to the lab group.
  Done by a one-time bot command (or manual create + paste id). The bot never deletes the board.
- (Deferred-build) None for extraction — Opus reads files directly (no AWS/Textract). Video УЗИ
  needs the local Bot API server + ffmpeg (LAB2).
- (Deferred-build, LAB2) **Instance upgrade to 8 GB** (`m7g.large` recommended, eu-central-1) +
  `api` `mem_limit` 2 → 4 GB in `deployment/compose.yaml` + a **local `telegram-bot-api` container**
  (`--local` mode, for 2 GB video downloads). Needed before enabling lab Claude extraction at the
  interactive(2–3)+lab(2) concurrency (§3.7.4).
