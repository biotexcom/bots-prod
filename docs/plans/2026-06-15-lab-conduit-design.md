# Design — Lab conduit (medical analyses intake via Telegram forum topics)

New top-level monorepo project `lab/`. A standalone mechanism that pushes a candidate's
analyses request into a partner lab's Telegram forum group, collects the result files there,
validates the panel is complete, and stores everything (event log + JSONB snapshot) for later
analytics. NOT yet wired to the Potential card — that is a later phase.

## 0. TL;DR for a fresh session

We are designing the **Lab conduit** as its own project. A manager (later: the Potential 🧪
stage) hands the mechanism a candidate (identity + program → required panel + passport photo).
The mechanism posts a **card in the lab group's General topic**, the lab confirms `Пришла`/`Не
пришла`, then on `Загрузить` the bot **creates a per-send forum topic** where the lab drops the
result files. Files never transit our server — they move by `file_id`. A **separate smart
validation** module (Textract → Claude → JSONB) recognises each file and reports what's missing;
a **manual slot picker** is the fallback when Claude is down. Topics are **ephemeral** (deleted
24 h after "collected", re-created on demand from stored `file_id`s). Source of truth = DB.

**This phase (LAB1) builds:** project skeleton, lab config, General board (cards + buttons +
confirmations + list), per-send topic create + navigate. **Deferred:** topic internals (upload /
Textract / Claude / slots / validation / JSONB level-2), Potential-card wiring, doctor forwarding,
`Другое`, video analysis, General auto-cleanup.

## 1. Owner-locked decisions (verified across the design conversation)

1. **Actor split.** The **manager** operates the Potential card (later phase). Inside the lab
   group, the **external lab employee** presses the buttons. Lab access is gated **by the lab's
   group id** (config), NOT by manager role — an external person must act without any "no access".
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
4. **Files never downloaded into the bot, except small PDFs fed to Textract/Claude.**
   The 179 MB ultrasound video (and any large media) moves ONLY by `file_id` (`copyMessage` /
   re-send by id — no size limit, no server transit). Small lab PDFs (≤250 KB, sample verified to
   have a real text layer) MAY be downloaded (≤20 MB `getFile` limit) solely to feed extraction;
   we still keep their `file_id` for the conduit.
5. **Smart validation is a SEPARATE module**, not the Potential text normalizer. Deterministic
   for fixed panels (slot filled / empty). Claude is the PRIMARY recogniser+extractor; the manual
   slot picker is the **degradation fallback** (Claude/Textract down or $200/mo Agent-SDK pool
   exhausted). Both modes share the same slot mechanism.
6. **Extraction stack:** **AWS Textract** (TABLES) does OCR/structure → cheap, handles digital AND
   scanned PDFs; **Claude** only maps Textract's structured rows into the canonical JSONB schema
   (cheap text tokens). Behind an adapter interface — any backend swappable.
7. **Analytics = Level 2** (medical values inside the forms — "exactly as the lab gives"), stored
   as a verbatim transcription into JSONB (`extracted` sub-object), no interpretation. Level 1
   (process: attendance, completeness, timings, per-lab throughput) comes free from the snapshot.
8. **Topic per SEND.** Every dispatch/round = a NEW board card AND a NEW dedicated personal topic.
   Rounds never share a topic; files never mix. (This supersedes the earlier "reuse one topic per
   candidate" idea.)
9. **Topic lifecycle is ephemeral:** topic created on `Загрузить`; deleted 24 h after "collected"
   (`deleteForumTopic`); the single `[🔗 Топик]` button re-creates it on demand and re-posts files
   by `file_id`. The 24 h timer is **persistent** (DB-driven sweep, survives bot restart).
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
    "thread not found", **recreates the board + updates the stored id** (or alerts) — never silently
    fails.
11. **Per-card cleanup = delete-only, deferred.** Telegram has no per-message hide/collapse — only
    delete (admin bot can delete its own messages anytime, no 48 h limit). Hiding COMPLETED cards
    on the board is **deferred to the Potential-wiring phase (LAB3)**, when the candidate card
    becomes the entry point instead of the board message.
12. **Bot creates topics natively** via Bot API 6.3+ (`createForumTopic` / `deleteForumTopic`,
    send with `message_thread_id`) + General management 6.4+ (`hideGeneralForumTopic` /
    `editGeneralForumTopic`). No MTProto/Telethon, same bot token. Requires a **forum** supergroup
    + bot admin with **`can_manage_topics`**.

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

### 3.2. Board (one card per send)
The board is a **dedicated permanent topic** named `🧪 Анализы`, General hidden (see §1.10).

**Pinned header** (posted once at setup, then `pinChatMessage`; audience = lab staff, RU; UZ only
if the lab asks). Bold = title + «Как работать:»; italic = the files sub-line + the programs note;
program icons are verbatim from Potential (`render/list_view.py`): 🤰 surrogate · 🤰🥚 surrogate+donor
· 🥚 donor. `parse_mode=HTML`.
```
**🧪 Анализы — доска заявок**

Сюда попадают девушки, направленные на анализы.
На каждую — отдельная карточка с фото паспорта.

**Как работать:**
1️⃣ ✅ Пришла / ❌ Не пришла — пришла ли девушка.
2️⃣ 📋 Список — какие анализы нужны.
3️⃣ 📎 Загрузить — откроется личный топик девушки.
    _Скидывайте туда файлы: документы, фото, видео._
4️⃣ Бот сам отметит собранное и подскажет, чего не хватает.

Программы: 🤰 · 🤰🥚 · 🥚
_набор анализов у каждой свой, смотрите 📋 Список в карточке._
```

Card =
**passport photo** message (identity is read off the passport — no name/age text in the caption) +
a short status caption + inline buttons. The bot edits the caption in place as status changes. A
re-send produces a brand-new card.

Every caption opens with the **program icon** (verbatim from Potential `render/list_view.py`):
🤰 surrogate · 🤰🥚 surrogate+donor · 🥚 donor — icon only, no word (matches the header style).
**EVERY button in the lab feature is ALWAYS blue** (`styled_button(style="primary")` from
`libs/telegram/colored_button.py`, Bot API 9.4+) — no green/red anywhere, including the confirm
yes/no and `📋 Скрыть`. Captions are plain text (no bold/italic) unless noted. On-screen analysis
names may be **shortened** for readability/caption-fit; full names live in §3.5 (config data).

Card states (caption only; passport photo on top throughout):

```
1. Ждём
   [passport]  🤰 · 📅 12 июня · ⏳ Ждём
   [📋 Список]                              ← blue
   [✅ Пришла]   [❌ Не пришла]             ← blue · blue

2. Пришла · ждём результаты
   [passport]  🤰 · ✅ Пришла · 12 июня · ждём результаты
   [📋 Список]   [📎 Загрузить анализы]

3. Собираем  (after «Загрузить» → topic created)
   [passport]  🤰 · 🟡 Собираем · 9/14
   [🔗 Топик]

4. Собрано
   [passport]  🤰 · 🟢 Собрано · 14/14
   [🔗 Топик]

   Не пришла
   [passport]  🤰 · ❌ Не пришла · 12 июня
```

Button behaviour:
- **`[📋 Список]`** — toggle: edits the card caption in place to reveal/hide the full panel list for
  this girl's program (a popup alert is too small for ~15 named items; a new message would clutter
  the board). The button label flips `📋 Список` ↔ `📋 Скрыть` (still **blue**). The list is plain
  bullets, no checkmarks (collection progress lives in the personal topic, LAB2). Item names are
  editable seed data — exact panels in §3.5. Surrogate panel = the 28 items of §3.5 shown as
  bullets in the expanded caption (~880 chars, fits the 1024 caption limit with ~140 headroom — if
  the panel grows past the limit, switch `📋 Список` to a separate text message). 🤰🥚 = same + АМГ;
  🥚 = its own shorter list (§3.5).
- **`[✅ Пришла]` / `[❌ Не пришла]`** — ALWAYS confirm. On press **only the button row swaps** (same
  card, no new message) to a distinct yes/no — all blue. The **caption is untouched**: if the list
  was expanded it stays expanded (only the buttons change — no visual jump):
  - `[✅ Пришла]` → `[✅ Да, пришла]` `[◀ Нет]`
  - `[❌ Не пришла]` → `[❌ Да, не пришла]` `[◀ Нет]`
  - during confirm there is no `📋` button (can't toggle the list mid-confirm; the list text, if
    open, stays visible).
  - `[◀ Нет]` restores the action buttons matching the current caption state: list expanded →
    `📋 Скрыть` + `✅ Пришла` + `❌ Не пришла`; collapsed → `📋 Список` + the two actions.
- **`[✅ Да, пришла]`** → card advances to "Пришла · ждём результаты" (state 2). **`[❌ Да, не пришла]`**
  → **terminal "Не пришла"** card: caption `🤰 · ❌ Не пришла · <appointment date>`, **no buttons**,
  no `📋 Список`; stays on the board (cleanup later, LAB3); records a no-show event. A later visit is
  a brand-new card — the no-show card is never revived.
- **State 2 "Пришла · ждём результаты"** (after `Да, пришла`): caption `🤰 · ✅ Пришла · 12 июня ·
  ждём результаты`; buttons `📋 Список` (stays — can review the panel) + `📎 Загрузить анализы`.
- **`[📎 Загрузить анализы]`** — **no confirmation** (harmless): creates the per-send personal topic
  and navigates there; the card moves to "Собираем".
- **`[🔗 Топик]`** — single, same button across "Собираем"/"Собрано". If the topic is alive → jump
  to it; if it was deleted (24 h cleanup) → re-create it, re-post files by `file_id`, then jump.
  Idempotent on double-press.

### 3.3. Personal topic (internals DEFERRED — direction only)
Created on `Загрузить`, titled with name + unique id (a topic title is text, so the name lives
here even though the General card has none). The lab dumps result files; the bot recognises each
(Textract→Claude) or falls back to a per-file picker `«какой анализ?»`; a live checklist shows
✅/⬜; when every required slot is filled → "collected". **This phase does not build these
internals** — only the create + navigate + the lifecycle hooks (§3.4).

### 3.4. Topic lifecycle (ephemeral)
- Source of truth = DB (JSONB snapshot: every slot + `file_id` + who + when).
- Created on `Загрузить`. Deleted **24 h after "collected"** by a persistent DB sweep.
- `[🔗 Топик]` re-creates the topic and re-posts each file by `file_id` into its slot (valid even
  after the original messages/topic were deleted — `file_id` outlives deletion).
- A **restored** topic re-collapses 24 h later (single rule — General always tidy).
- An **abandoned incomplete** collection stays "Собираем" indefinitely (auto-delete fires only on
  "collected").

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
- **Extraction adapter** (deferred build): Textract(TABLES) → structured rows → Claude maps to the
  canonical JSONB → validation. Swappable backend; degrades to manual picker.
- **Persistent 24 h sweep** for topic cleanup (APScheduler / DB-driven, survives restart).
- **Outward interface** (for Phase 2): the project exposes "collected / missing X" + file refs;
  the Potential 🧪 stage will consume it without importing `lab/`.

## 5. Files affected (File Map) — proposed, LAB1 slice

| Path | What |
|---|---|
| `lab/` | new project root |
| `lab/config/labs.py` (or DB table) | lab registry (name, group id, board topic id, panel) |
| `lab/models/` | send record, slot, panel, status enums |
| `lab/features/board/` | board card render + buttons (list toggle, пришла/не пришла confirm, загрузить, топик) |
| `lab/services/topic_service.py` | hide General + create/maintain board topic + post & pin header (`pinChatMessage`); create/delete/restore personal topics; re-post by `file_id` |
| `lab/services/send_service.py` | create a send, drive status transitions |
| `lab/repositories/` | event append + JSONB snapshot read/write |
| `lab/providers/` | Dishka providers (config, services, repos) |
| `db/migrations/lab/001_init.sql` | events + snapshot tables (new namespace) |
| `lab/templates.py` | bilingual `_t(ru, uz)` strings |
| Mock-server | add `createForumTopic` / `deleteForumTopic` / `hideGeneralForumTopic` / `editGeneralForumTopic` + `message_thread_id` routes |
| `tests/lab/...` | unit + handler (MockTelegramBot) + E2E happy/no-show |
| `docs/lab/general-board.md` + `docs/lab/system/general-board.md` | spec pair |

## 6. Edge cases

1. **`Пришла` mis-tap** — covered by the mandatory yes/no confirm.
2. **Abandoned incomplete collection** — stays "Собираем", never auto-deleted (delete only on
   collected). Owner-editable long sweep later if needed.
3. **Wrong slot / Claude error** — manual override always available (re-assign a file's analysis).
4. **Extra files not in the panel** — kept as "➕ extra", do not affect "collected".
5. **Double `[🔗 Топик]`** — idempotent (jump to existing, don't spawn a second).
6. **Namesakes** — topic title + snapshot carry a unique id + dob.
7. **`Не пришла` then she comes** — a fresh send (new card + new topic), per decision 8.
8. **Re-take round** — new send = new card + new topic; files never mix.
9. **Bot lost rights / removed from group** — create/delete/send fail → log to error topic, status
   never lies.
10. **Restore with many files** — re-post sequentially (rate-limit aware), not in one burst.
11. **Passport missing at send time** — bot asks the manager to drop it before posting the card.

## 7. Phasing

**LAB1 (now):** project skeleton, lab config, General board (cards, list toggle, пришла/не пришла
confirm, загрузить, топик), per-send topic create + navigate, event+snapshot storage skeleton,
24 h sweep + restore, mock-server topic routes, spec pair.

**Deferred (later phases, each its own Design):**
- LAB2 — topic internals: file intake, Textract→Claude recognition, slots, hard validation,
  JSONB Level-2 extraction, manual picker fallback.
- LAB3 — wire to Potential 🧪 (lab events drive the stage; General auto-cleanup once the card is
  the entry point).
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
(Textract, Claude) wrapped with `@stamina.retry` + error-topic on failure (deferred-build parts).

## 10. Pre-mortem / risks

- **Forum prerequisites** — the lab group MUST be a forum + bot admin with `can_manage_topics`,
  else nothing works. Make it a hard startup/config check with a clear error.
- **`file_id` longevity** — relied on for restore; same-bot `file_id`s are long-lived, but a very
  old id could theoretically expire. Mitigation: snapshot keeps all ids; if a re-post fails, log +
  surface, don't crash.
- **Agent-SDK budget** — Level-2 extraction draws the $200/mo pool (~15 PDFs/girl). Must degrade
  to manual picker on exhaustion (deferred-build concern, flagged now).
- **AWS dependency** — Textract adds creds/IAM/region + async multipage flow + a new failure mode.
  Behind an adapter so it's swappable / removable.

## 11. Prerequisites (manual, before/with LAB1)

- Create a **test** forum supergroup (topics enabled) + add the bot as admin with
  `can_manage_topics`; put its id in config.
- Create the **prod** lab forum group likewise (the partner lab — e.g. zilolamedical).
- **Permissions lock:** grant `can_manage_topics` ONLY to the bot. Lab employees join as plain
  members (no admin) so they cannot delete the board or any topic. Only the group owner can — kept
  as the recreation safety net.
- **One-time bot setup per lab group:** hide General (`hideGeneralForumTopic`), create the
  permanent board topic `🧪 Анализы` (`createForumTopic`, icon 🧪 per §1.10), store its
  `message_thread_id` in config. Also `setChatPermissions` to lock member rights (manage_topics OFF;
  send messages + documents/photos/videos ON). Managers are NOT added to the lab group.
  Done by a one-time bot command (or manual create + paste id). The bot never deletes the board.
- (Deferred-build) AWS account + Textract creds in `.env`.
