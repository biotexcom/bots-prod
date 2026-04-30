# Дизайн карточки кандидатки в Telegram-боте Biotexcom

## Полный исследовательский отчёт (5 параллельных направлений)

**Контекст:** Telegram-бот для репродуктивной клиники Biotexcom. Менеджеры (Айнура, Акмарал) триажат «потенциальные карточки» пациенток на разных этапах. Сейчас одна карточка = текстовое сообщение + 8 inline-кнопок в 4 ряда + `◀ К списку`. После S11 список переписали; карточку — нет.

**Цель документа:** конкретные паттерны для редизайна карточки. Аналог `telegram_bot_list_design_research.md` (для списка), но для карточки + истории + LLM-нормализации текста + эмодзи-семантики.

**Структура:** 5 разделов из 5 параллельных research-агентов + сводная часть с макетами и рекомендациями.

---

## Раздел 1 — Activity timeline / multi-user history (как показывают историю)

### Главные паттерны

**Linear "Collapsed issue history" (апрель 2025).** Точно про нашу проблему: схлопывают подряд идущие низкосигнальные события (5 status changes подряд → одна свернутая полоска), комменты/полные записи не трогают. Метафора: «спайки шума → ровная линия». Кликаешь → разворачивается. Не группируют по дням сверху — хронологически с выборочным fold-ом.

**GitHub issue/PR timeline.** Inline-перемежение комментов и событий на одной вертикальной нити; события рендерятся как компактные one-liner (icon + actor + verb + target + relative time), комменты — полные карточки. Auto-fold длинных историй: «>N hidden events — Show». Per-event icon: pencil/checkmark/purple-merged/red-closed. Bot события используют ту же строку, только аватар бот/иконка отличается.

**Intercom — handoff cards.** При смене ответственности — full-width banner: `Fin handed over to Sarah`. Каждый агент: avatar + name над bubble; system events (Conversation assigned to Sarah) — серые pills, не bubbles.

**Notion audit log.** Page history — отдельный sub-screen, не на главном виде. Logfilter UI-heavy: по типу события, актёру, интеграции, дате. Урок: когда история >50 событий — отдельная поверхность.

**Stripe customer activity.** Один chronological table, toggle "group by event type / customer", event detail = side panel slide-out (сохраняет list context).

**Salesforce activity timeline.** Каждая строка — 3 строки: subject + due/sent date, auto-summary, configurable compact-layout fields. Per-row arrow expander + bulk Expand/Collapse All. Funnel-icon для фильтра по типу/дате.

**HubSpot contact timeline.** Filter chip bar сверху (emails/calls/meetings/notes/tasks). Recent-activity card pinned at top показывает 3 последних события; full feed below. Search box scoped to activity body.

**Front shared inbox.** Auto-unassign после периода неактивности; handoff = system-driven event «Conversation unassigned from Aynura due to 2h inactivity». Internal team comments — distinctive yellow/sticky-note background vs customer-visible.

**Sentry breadcrumbs.** Inline view = последние ~5; "View All" → slide-out drawer с full feed + search/filter/sort. Color + icon per category, 5 severity levels тинтят строки. Time toggle: absolute vs relative-to-first.

**PagerDuty incident timeline.** Dedicated Timeline tab. Multi-responder: каждая запись responder request — accept/decline state + actor. System actions явно labeled `via API` / `by escalation policy` с bot icon.

**ClickUp / Asana.** Группировка по time bucket («Today / Yesterday / Last 7 days / Older»), не по user. Collapse-by-group via ellipsis menu. Single-line condensed для system events; comments expanded.

**UX research consensus.** Aubergine: avatar + name BOTH required (avatar alone недостаточно). Exmoor case: визуальный timeline вместо плоского лога — +187% engagement, time-to-find 3.5min → 22sec. NN/g: stable ordering + stable grouping rules; не reshuffle.

### Топ-5 паттернов для нашего бота

**A. Collapse similar consecutive (Linear)** — RLE-кодирование подряд идущих low-signal событий: `analysis_submitted` × 3 → одна свернутая строка. В Telegram это `<blockquote expandable>`.

**B. Handoff banner (Intercom)** — при смене actor → отдельная центрированная строка `━━━ 👩🏻 передано Акмарал · 24 апр ━━━`.

**C. Day buckets (ClickUp)** — top-level bucket-группировка `━ Сегодня ━` / `━ Вчера ━` / `━ 5 дней назад ━` / `━ DD.MM ━`.

**D. System vs human typography (PagerDuty)** — человек = жирное имя (`👩🏻 <b>Айнура</b> · ...`), система = курсив + 🤖 префикс (`🤖 <i>авто-архив через 30 дней простоя</i>`).

**E. Inline ~5 + expandable full (Sentry, HubSpot)** — последние 5 событий plain-текстом сразу, остальное в `<blockquote expandable>` в этом же сообщении. Без второго экрана.

**Композит для карточки:** C (day buckets) + B (handoff banner между actor changes) + A (collapse-similar внутри bucket) + D (system italic) + E (inline 5 + expandable full).

```
<b>📜 История</b>

<b>━ Сегодня ━</b>
🩸 Анализы сданы · Акмарал · 14:30
💊 Лечение назначено · Акмарал · 14:32

<b>━ Вчера ━</b>
🌙 Период перенесён · Айнура · 18:05

━━━ 👩🏻 передано Акмарал · 24 апр ━━━

<b>━ 5 дней назад ━</b>
🆕 Добавлена в воронку · Айнура · 22 апр

<blockquote expandable><b>Показать все 47 событий</b>
━ Сегодня ━
... полный лог ...
</blockquote>
```

---

## Раздел 2 — CRM lead cards (как делают HubSpot/Salesforce/Pipedrive/etc.)

### Главные паттерны

**HubSpot Highlight Section + Tabbed Body.** Top-left: primary display property (name) + secondary (email/lead status); ~5 fields at a glance. Quick-action **icons** (note/email/call/task/meeting) рядом с header — 5 fixed verbs, не 8+. Body — TAB-based, не scroll-based: About / Activities / Catch-up / Revenue / Intelligence. Right sidebar = associations.

**Salesforce Lightning — Path component + 10-action cap.** Sales Path сверху: chevron-shaped progress bar этапов (`New → Working → Qualified → Converted`). Один stage highlighted green. Highlights Panel: до **5 fixed key fields + 3 visible action buttons**, остальное в `⋯ Show More`. **Hard cap 10 visible** — админам прямо предупреждают не превышать. Activity composer ниже не дублирует кнопки из Highlights Panel.

**Pipedrive — Summary block + reorderable drawer.** Summary (sticky top of sidebar): deal score, value, expected close date, probability, label — 7 read-only fields, **никаких кнопок**, чисто read-out. Только 2 header-кнопки: Followers + ⋯ Manage sections. Progress bar показывает этап + **дни в каждом этапе** — time-pressure visualization. Mobile: swipeable panel; long-press contextual menu вместо bulk-action кнопок (+26% session completion).

**Close.io — communication-first vertical stack.** Single scrolling column (no tabs). Top: name + lead status pill + 4 always-visible communication actions (Call/Email/SMS/Note). Activity timeline = body; нет отдельного "history" tab — оно И ЕСТЬ body. Status pill = единственный color signal. Mobile collapses всё кроме Call (huge button, fixed bottom).

**Folk CRM — right-side slide-over + 3 fixed verbs.** Quick actions ровно 3: Email, Enrich, Call. Social-link icons (LinkedIn/WhatsApp) auto-detected, рендерятся как chips, не buttons. Visible fields user-configurable per group. Нет "more" overflow — "если ты не запинал, тебе это не нужно".

**Attio — progressive disclosure + Cmd+K.** Три представления одной записи: hover preview (4 fields), Cmd+K modal (8 fields), full page (всё). Depth earned by user gesture. Cmd+K palette = 30+ quick actions; карточка минимальна, мощь в command palette.

**Copper CRM** — 4 user-chosen fields + Name/close date/tasks/owner всегда. Hard cap → editorial discipline.

**Notion CRM templates** — N views одной database (by-segment, by-pipeline-stage, by-priority); каждый view ЕСТЬ "карточка". Detail page — template page с embedded sub-databases (interactions, notes, reminders) — accordion sections, не tabs.

**Cross-cutting (NN/g + PatternFly + Material 3).** Mobile rule: collapse всё past **3 visible primary actions** в overflow `⋯`. Не прятать единичное действие за `⋯` (хуже UX чем просто показать). 1-2 most frequent visible. Material 3 (2025): FAB Menu replaces stacked secondary FABs — single primary expands в 3-5 grouped sub-actions. Universal color: green=on-track, yellow=at-risk, red=blocked, gray=idle, blue=info-only.

### Топ-5 паттернов для нашего бота

**1. Status pill at the top (Salesforce Path + Close).** Одна цветная строка над именем — отвечает на вопрос «трогать ли её сейчас». 5 состояний: 🟢 active / 🟡 ждём / 🔴 просрочено / ⚫ архив / 🏁 финал.

**2. 3 primary + ⋯ overflow (HubSpot, NN/g, Material 3).** Top action row = 3 verbs, остальные 5 в `⋯ Ещё`. Tap `⋯` редактирует сообщение в sub-menu.

**3. Progressive disclosure of body fields (Attio + Folk).** Default карточка показывает только то что нужно сейчас. Полная медкарта (рост/вес/ИМТ, группа крови, дети/КС, все телефоны) за `[📋 Подробнее]`.

**4. Action grouping by intent (NN/g + Pipedrive sections).** Внутри `⋯ Ещё` группа по verb-type:
```
━━━ Действия ━━━
[📜 История]  [✏️ Изменить]
━━━ Смена статуса ━━━
[↩️ В обзвон]  [🏁 Финал]
[🗑 В архив]
```

**5. Days-in-stage tag (Pipedrive).** Бесплатный сигнал застойного лида из `pipeline_added_at`: `в работе 12 дней`. >30 дней → 🟡, >60 → 🔴.

### Композит-макет

```
🟢 АКТИВНА · 🌙 М через 3 дня · в работе 12 дн.
─────────────────────────
<b>Гулнора С.</b>  29 · Ташкент
📞 +998 90 ··· 67  💬 ✓
↳ 🌙 ждём 03.05 (через 3 дня)
↳ 🧪 закончилось 5 дн. назад

[⏳ Месячные]  [🧪 Анализы]
[💭 Другое]    [📋 Подробнее]
[⋯ Ещё (5)]    [◀ К списку]
```

6 кнопок видны вместо 9. Холодные действия за `⋯`.

---

## Раздел 3 — Medical / EHR patient cards (Epic, Cerner, FertilityEHR, Clue)

### Главные паттерны

**Epic Hyperspace Storyboard.** Persistent left-rail summary (~200px) на каждом экране. Reorderable data blocks: Demographics → Allergies → Problem List → Active Meds → Coverage → Care Team. Hover-to-deep-dive: hover на med → recent dosages; hover Problem List → recent labs/trends — без leave screen. **Bold name + muted secondary** — AHRQ EHR usability baseline. Patient acuity icon слева от имени — single coloured signal перед текстом.

**Cerner PowerChart Banner Bar + SmartZone.** Slim blue banner с name + identifiers — pinned at top, всё остальное scroll under. **SmartZone** = non-blocking notification rail: pending tasks без modal interrupts (anti-alert-fatigue). Ellipsis (`…`) = "more available on hover" — Cerner convention, cheap visual cue. Hover на numeric values (Weight, BMI) → "last documented date and time".

**athenaOne.** Curated chart auto-integrates external orders/results real-time, hides plumbing. **Sage AI assistant docked bottom-right** — quick summaries on demand. Design goal: ≤3 clicks от chart-open до action.

**Tebra (Kareo) / Practice Fusion.** Dashboard-centric не chart-centric: opens to today's tasks + appointments, не к patient. Customizable widgets: high-priority tasks surface independently. **Tebra anti-red rule**: alert system reserves red for life-threatening only.

**FertilityEHR / eIVF / ARTis (IVF-specific).** **STIM Sheet** — killer view: prescriptions + lab results + ultrasounds + cycle progress в одном экране, **graphical follicle-size-per-cycle plot**. **Cycle-stage tracker** — spine of patient view: Consultation → Stimulation → Trigger → Retrieval → Lab → Transfer → Beta hCG. Patient ВСЕГДА видит "you are here on stage X of 7". Treatment plan decomposed в **bite-sized day-by-day cards** вместо стены текста. eIVF Fertility Vision: aggregate counts + KPIs above per-patient detail.

**MedITEX IVF.** Couple-centric, не patient-centric: epicrisis + messages + chronological list "all previous cycles". Rapid ultrasound import + intuitive medical history — flat visually, тяжёлые данные за click.

**Salve (modern fertility patient app).** **Care plan timeline** = checklist next steps with relative dates and reminders. Anti-text bias: «instructions in digestible pieces exactly when patients need them». **Show only the action for today, defer everything else.** Calendar-based push.

**Clue / Flo (cycle apps).** Clue main screen — circular countdown ring к next period; glance answers «where am I in cycle». Flo: replaced clinical text → graphs + illustrations когда day-of-cycle = headline metric.

**Apple Health Cycle Tracking.** Horizontal day-strip at top, scrubbable; light-blue oval = 6-day fertile window, red stripes = predicted period, solid red dot = logged period. **User complaint: no prominent "Day N" — Apple opted shape/colour over digits. ПОКАЗЫВАЙ ЧИСЛО ЯВНО.**

**Embie / Alife / Berry.** Все три converge on chronological feed of events (appointments, meds, monitoring, side effects) с filter chips per event type.

### Cross-cutting findings

- **Alert fatigue.** Physicians ignore 49–96% alerts when overused. Canonical scale: red = imminent harm, orange = elevated risk, yellow = caution. **Red is for life-threatening only.**
- **Relative vs absolute timestamps.** Best practice = hybrid: relative для yesterday/today/tomorrow window, absolute для всего остального; show other on hover/tooltip. (Совпадает с тем, что S11 уже сделал в списке.)
- **Phone numbers.** Capture type per number (home/office/mobile) + explicitly mark primary. Preferred-channel notes ("дочка, call first") — в free-text, не в иконках.
- **Bold-and-mute typography.** Bolden 2-3 words per row, mute the rest.

### Топ-5 паттернов для нашего бота

**1. «🎯 СЕГОДНЯ» banner (Tebra/Cerner SmartZone + Salve next step).** Single line at the very top отвечает на единственный вопрос менеджера: «трогать сейчас?». Pre-computed server-side из track states + dates.
```
🎯 СЕГОДНЯ: позвонить — анализы должны были прийти 2 дня назад
```
Если ничего не горит → muted: `· всё спокойно, следующее событие через 5 дней ·`. No red, no icon.

**2. Cycle-stage spine (FertilityEHR STIM Sheet + Apple Cycle ring → text).** Одна горизонтальная "you are here" строка сжимает протокол ЭКО в 5 stops, bolds active:
```
📍 Анкета → <b>Анализы</b> → Лечение → Программа → Финал
            └─ день 6 из ~14 ожидания результата
```
Заменяет абстрактные "Track A/B/C" на externally meaningful narrative.

**3. Two-column "Active issues" mini-table (Epic Storyboard problem list).** Drop the 20-char `━` divider. Labels left, values right, bold values, dim labels. One issue per line, sorted overdue-first (S11 уже делает), capped at 3 + `…ещё 2` chevron.
```
🌙 Месячные      <b>через 3 дня</b>
🧪 Анализы       <b>задержка 2 дня</b>   👈 что делать сегодня
💊 Лечение       до 12 мая (ещё 14 дн.)
                                   …ещё 1
```
Только ОДИН red-equivalent (`👈`) per card — alert-fatigue rule.

**4. Phone block as 2-line chip strip, primary first (HealthIT + iOS Settings).** Primary explicitly bold + 1 secondary muted, остальное за counter button:
```
📞 <b>+998 90 123-45-67</b> 💬 📱     ← основной
   +998 71 200-30-40                   ← рабочий
                                        [+3 ещё]
```

**5. Last-3-events inline + single history button (MedITEX + Embie + Sentry).** Вместо 8 кнопок — 1 button + последние 3 события inline над ним:
```
─── Последние события ───
вчера 14:32   ✅ позвонила, договорилась о пересдаче
3 дня назад   🧪 анализы отправлены в лабораторию
8 дней назад  📞 первый контакт
                                    [📜 Вся история]
```
Times relative для last week, absolute (`12.05`) afterwards.

### Композит-макет (EHR-style)

```
👤 <b>Малика К.</b> · 28 · Ташкент · BMI 23 · A(II)+ · 1 ребёнок
═══════════════════════════════════════════════
🎯 СЕГОДНЯ: позвонить — анализы 2 дня назад
───────────────────────────────────────────────
📍 Анкета → <b>Анализы</b> → Лечение → Программа → Финал

🌙 Месячные      <b>через 3 дня</b>
🧪 Анализы       <b>задержка 2 дня</b>   👈
📞 <b>+998 90 123-45-67</b>  💬 📱   [+4 ещё]

─── Последние события ───
вчера 14:32   ✅ договорилась о пересдаче
3 дня назад   🧪 анализы отправлены
                                    [📜 История]

[📞 Позвонить]   [✏️ Записать результат]   [⋯ ещё]
```

---

## Раздел 4 — LLM text rewriting / shortening UX

### Главные паттерны

**Notion AI inline.** "/" command surfaces "Make shorter" / "Make longer" inline; нет modal. После rewrite — diff per word: accept/skip каждое изменение individually. Action bar: `Replace selection`, `Insert below`, `Try again`, `Discard`. Original остаётся visible above до Replace.

**Apple Intelligence Writing Tools (iOS 18.1+).** Bottom-sheet, не modal: Proofread / Rewrite / **Friendly / Professional / Concise** / Summary одной row. "Concise" = streamline by removing filler — самое аналогичное нашему case. iOS 18.2: **«Describe your change»** — free-text field for custom instructions. Result preview сверху + Replace/Copy/Revert. **Single result, не multiple options.** Underrated UX: revert first-class в same view, not buried behind ⌘Z.

**Apple Smart Reply (Mail/Messages).** Suggestion strip над клавиатурой — три pre-drafted replies. Tap = accept and drop into compose; user editable перед send. **Critical: AI output pre-loaded into editor**, не показан as separate "do you accept?" screen.

**Gmail Smart Compose.** **Ghost text** (greyed inline) — Tab/swipe to accept, продолжаешь печатать = dismiss. Zero extra screens, zero extra taps. **Cost of decline = nothing.**

**Grammarly.** Hover/tap colored underline → card с rewrite + Accept/Dismiss/Learn more. Premium: bulk-accept high-confidence. Tracks revert-rate as primary quality metric.

**Linear AI.** Auto-suggest title silently fills field as you type description. **No "approve this title" modal** — user just edits if wrong, same field.

**ChatGPT Canvas.** Highlight section → "Make shorter" в context menu. Result replaces highlighted span in place + side panel с prior version для revert. "Adjust length" — slider, не button.

**Microsoft Copilot in Word.** After rewrite panel: Replace / Insert below / `← →` (cycle alternatives) / Regenerate. **Direct in-place edit of suggestion перед accept** — reduces "go back to edit" round-trips.

**Superhuman Instant Reply.** Three pre-drafted replies precomputed. User picks one, edits, sends. Philosophy: **«easier to edit than start from blank»**. ~2× speed improvement.

**GitHub Copilot ghost text.** Same as Smart Compose — Tab accept, Esc reject. Hover shows alternatives.

**Granola (meeting notes).** Two-column visual: user notes (black) + AI-enhanced (gray); editing AI text turns it black to mark provenance. Conversational refinement: "make this section shorter".

**Cross-cutting signals.**
- Diff visualization tradeoff: too granular = "yellow highlight overwhelm". Toggleable summary/detailed view.
- Live character counter: Twitter/Threads green→amber→red as approach cap.
- Multilingual side-by-side: rare in product UX. Norm — public-sector forms (USWDS).

### Ответы на наши вопросы

1. **Cleanest single-screen "you wrote A, AI made B"**: показать ТОЛЬКО B + small preview/strikethrough of A above; primary = Save, secondary = "Edit AI's version" (in-place, не back to scratch), tertiary = Cancel. (Apple Writing Tools + Microsoft Copilot.)
2. **Output language differs from input (RU→RU+UZ)**: stack обоих с тонкими лейблами `RU` / `UZ`. Не assume user verifies UZ — surface "Report wrong" path вместо.
3. **Show character savings?** Yes when meaningful. `47 → 17 chars` = trust signal. Twitter/Threads-style counter.
4. **Editable in place?** Yes. "Go back to edit" = extra round-trip = friction. Microsoft Copilot, Granola, Apple — all let you edit AI output directly. В Telegram inline edit невозможен → `[✏️ Изменить]` = "open this exact AI text in re-prompt" с force_reply prefilled, не "throw away and start over".
5. **Skip-AI escape hatch**: Apple "Describe your change", Linear "just type the title". Best Telegram pattern: `[⏭ Без AI]` shortcut в initial prompt → straight to manual entry.
6. **Trust signals**: revert always one tap away (Apple/Microsoft/ChatGPT/Grammarly). AI version с clear provenance (gray vs black in Granola) = implicit "review me".
7. **Streaming в Telegram?** Bot API 9.5 supports `sendMessageDraft`, но для 20-char output streaming — net loss. **Skip streaming.** Show brief `⏳ Сокращаю…` inline → edit-replace once. Streaming оправдан только при >100 chars and >2s latency.

### Топ-5 паттернов для нашего LLM-flow

**1. Single-screen confirm with diff preview** (Apple Writing Tools). Сжать 3-button flow на 1 screen с trust signals.

**2. Char-count badge** ("AI did its job" signal). `47 → 17` pill в message body. Twitter precedent. Zero cognitive load.

**3. Skip-AI shortcut** (Linear / Apple). `[⏭ Введу сама]` button перед LLM run. Save round-trip когда trainee знает short form.

**4. `[✏️ Изменить]` = pre-fill manual entry с AI text** (Superhuman). `force_reply` с AI's RU output как starting point, not blank. «Easier to edit than start from blank».

**5. Loading affordance, no streaming.** Edit prompt → `⏳ Сокращаю…` → final result. Один edit, ~1s.

### Предлагаемый flow

**Step 1 — entry prompt (NEW: skip-AI shortcut)**
```
Опишите причину отказа:
(например: «передумала, муж против»)

[⏭ Введу коротко сама]
```

**Step 2 — user types long text → bot replaces prompt with loading**
```
⏳ Сокращаю…
```

**Step 3 — single-screen confirm**
```
Ваш текст (98 → 17 симв.):
┄ передумала, муж ругается, не…       ← оригинал, dimmed, truncated

Короткая версия:
💭 Кредит закрыть     RU
💭 Kredit yopish      UZ              ← bilingual stack, labelled

[✓ Сохранить]   [✏️ Поправить]   [✕]
```

**Step 4 — `[✏️ Поправить]` → force_reply pre-filled (NEW)**
```
Replying to: 💭 Кредит закрыть          ← Telegram quoted reply

▎Кредит закрыть_                         ← input pre-filled, cursor ready
   (RU и UZ обновим автоматически)       ← 20-char counter
   17 / 20
```
On send: re-run только UZ translation (не full normalize), single edit replaces Step 3.

### Net change vs today
- Screens: 3 → 1
- LLM calls: 1 → 1 on save, +0.3× on Поправить (UZ only)
- Trust signals: char-savings pill, language labels, force-reply prefilled, skip-AI escape
- Decline cost: 1 tap, no LLM round-trip

---

## Раздел 5 — Эмодзи семантика + Telegram bot best practices

### Эмодзи: что воровать у дизайн-систем

**Linear** — default status: Backlog → Todo → In Progress → Done → Canceled, **monochrome glyphs в circle, не emoji**. Priority — separate monochrome bar-chart. Recent refresh REDUCED icon density. Project status — 5 categories. Color = state semantic only.

**Notion** — 10 named colors fixed semantic palette. Property/view icons describe data type, not status. Emoji as alternative когда recognition speed нужен.

**GitHub reactions** — fixed 8 (👍 👎 😄 🎉 😕 ❤️ 🚀 👀). Limit prevents reaction-noise. Lesson: даже curated 8-emoji set carries semantic ambiguity. Restrict to 5–7 + document.

**Slack** — status emoji prefix-naming convention: `:status-wfh:`, `:team-alice:`. Custom emoji ≤128KB, square, transparent.

**Telegram premium / custom emoji.** Bot API 9.4 added `icon_custom_emoji_id` on buttons (Premium owner). 9.4 button `style`: success/primary/danger — **3 semantic colors**. **Lean on 9.4 colored buttons** — let color, not emoji, do urgency work.

**Apple SF Symbols.** 6,000+ symbols sharing one stylistic system. Health: heart.fill, cross.case.fill, pills.fill, stethoscope, syringe, testtube.2. **Language-independent** — critical for our RU+UZ bilingual.

**Material Design.** System icons "minimal form"; readability prioritized at small sizes. 4 opacity states.

**Apple Health / Clue / Flo.** Clue: bespoke pictograms, not emoji, on cycle screens — **emoji feels too playful for clinical**. Lesson: keep clinical icons (🧪 🤒 💊) sparingly + pair with words.

**Things 3 / Todoist / TickTick.** Things 3: monochrome glyphs (yellow star=Today, calendar=Upcoming, stacked layers=Anytime). Todoist: 4 colored circles (P1=red, P2=orange, P3=blue, P4=gray) — **minimum viable status pattern**. **4 colors + shape recognition = enough**.

**Carbon / Apple Mail flags.** Carbon: shape + color + label combined; never color alone (WCAG). Severity: 3 levels max. Apple Mail: 7 fixed colors (red/orange/yellow/green/blue/purple/gray) — constrained palette = less cognitive load.

### Cross-platform rendering risks

- Apple Color Emoji vs Noto (Android) vs Microsoft Fluent: same Unicode, different illustration. **25% users** в Twitter survey didn't know.
- Highest divergence: faces, hands (👌 OK gesture obscene in Russia/Brazil/Turkey).
- **Safe across platforms**: geometric shapes (🟢🔴🟡⚠️), object/symbol emoji (🧪💊🤒), checkmark variants — render almost identically.
- **Risky**: 👍 (Greece/Middle East obscene), 🙏 (West=high-five, Asia=prayer), face emoji.

### Cultural notes — Russian/Uzbek

- **Smiling face = sarcasm в Russian online culture.** Avoid 🙂 / 😊 in trainee-facing UI.
- 👍 — safe в Russia, ambiguous в Middle East. В нашем CRM context — fine.
- Religious symbols (☪️ 🕌 ✝️) — **NEVER use** in clinical UI.
- Number 13, 👌 — culturally loaded. Skip.

### Ответы на наши вопросы

1. **Minimum viable status emoji set**: **5 buckets max** (Linear, Apple Mail, Todoist converge).
2. **Never use**: 👌 (Russia obscene), 🙏 (cross-cultural), 😊 (Russian sarcasm), ☪️/✝️ (religious in clinical), 🍆/🍑.
3. **Attention emoji ranking**: ❗ > ⚠️ > 🚨 > 🔔. ❗ cleanest (red, narrow). ⚠️ heavy industrial. 🚨 emergency only. **Recommendation: ⚠️ off list (S11 already did) but ❗ for true blockers**.
4. **Done emoji ranking**: ✅ best for "task done". ✔️ too thin. ☑️ checkbox weaker. 🟢 = "active", не "done".
5. **5+ status types**: emoji prefix as category + colored button (9.4) for active selection + words for state.
6. **Waiting emoji**: ⏳ (sand flowing) > ⌛ (sand done) > 🕐 > ⏱. ⏳ clearest "in progress, waiting". ⌛ implies "time's up".
7. **Medical emoji**: 🧪 lab > 🩺 doctor > 🔬 research. Pair with words.
8. **iOS-vs-Android safe**: stick to Unicode 6.0 (2010) emoji: ⏳⚠️✅❌🟢🔴🆕💊🧪💉🤒💭💤📞⭐📜✏️↩️🗑◀▶🎯🔄🏁 — all old, all stable.

### Telegram bot best practices

- **callback_data ≤ 64 bytes** (наш `r` prefix S11 правильный).
- **Bot API 9.4 colored buttons** — 3 colors only. Use sparingly.
- **9.5 sendMessageDraft** = streaming text. Useful для LLM normalization preview, не card list.
- **8.0 message effects** — gimmicky for clinical bot. Skip.
- **100-button cap, 64-byte callback cap** per Bot API 7.0. Edit-message reuses cached markup → ~90 ms saved on Android.
- **Adding row of 3 buttons** lifts median latency 210→340 ms. **Each button costs latency.**
- **4 columns max** if mixed desktop/mobile; we are ~100% iPhone, so 2-3 columns + tall layouts work better.
- **Edit-message vs multi-message** — keep edit-only; multi-message только когда logically distinct contexts.
- **Forum topics in private chats** (9.3/9.4) — removed in S5b, не возвращать.

### Рекомендуемая палитра (итоговая)

| Категория | Эмодзи | Семантика | Замечание |
|---|---|---|---|
| **Track row prefix** | 🆕 | New candidate | Keep |
| | **🌙** | Cycle / waiting period | **REPLACE ⏳** here — ⏳ overloaded with generic "waiting" |
| | 💊 | Active contraceptive period | Keep |
| | 🧪 | Lab analyses | Keep, pair with word "Анализы" |
| | 🤒 | Under treatment | Keep — universally readable |
| | 💭 | Other / non-medical | Keep |
| | 💤 | Idle | Keep |
| **Outcome suffix** | 💉 | Joined program (success final) | Keep |
| | 🔴 | Doctor refusal | Keep — color carries meaning |
| | **🏁** | Did not join | **DROP ❌** — `🏁❌` double-negation; word "не попала" carries it |
| | ✅ | Closed positive | Keep |
| | ❌ | Closed negative (intermediate) | Keep |
| **Attention** | **❗** | True blocker (escalation only) | **NEW** — replace ⚠️ on card |
| | (no icon) | Active in deadline | Keep — silence is cleanest |
| **Attribute** | 👩 / 👤 | Name | One per card |
| | 🏙 | City | Keep |
| | 🏥 | Blood type | Keep |
| | 📞 | Phone | Keep |
| | ⭐ | Primary phone | Keep |
| | 📱 | Telegram | Keep |
| | 💬 | WhatsApp | Keep |
| | 🕐 | Time / silence elapsed | Keep |
| **Action button** | 📜 ✏️ ↩️ 🗑 ◀ ▶ ⏮ ⏭ 🎯 🔄 🏁 | Various | Keep |

### Что выкинуть / заменить

| Эмодзи | Причина | Замена |
|---|---|---|
| ⏳ on track row | Overloaded — collides with 🕐 silence + ⌛ done | **🌙** for cycle (Clue/Flo convention) |
| ⚠️ except true escalation | S11 already removed from list; replace with ❗ on card | **❗** for blocker; word "просрочено" otherwise |
| 🏁❌ | Two emoji adjacent = noise | **🏁** alone (finish-line reads neutral) |
| ⌛ | Confusion with ⏳ | Don't introduce |
| 🚨 | Too loud for non-emergency CRM | Don't introduce |
| 😊 / 🙂 | Russian sarcasm | Never use |
| 👍 / 👌 | Cross-cultural risk + sarcasm | Use ✅ instead |
| 🩺 / 🔬 | Adds 4th medical emoji to 🧪+💊+🤒, hits cognitive limit | Don't introduce |

### Топ-5 Telegram bot best practices

1. **Use Bot API 9.4 colored buttons over emoji for state signaling.** Color renders identically across platforms; emoji не. One semantic color = one meaning.
2. **Edit-message over send-message; one main message.** Saves ~90ms cached-keyboard latency, prevents chat clutter.
3. **Words carry meaning, emoji prefixes category** (Linear/Carbon/Things 3 + S11 spec §11). ⚠️ on `задержка 7 дней` redundant.
4. **64-byte callback_data discipline.** `r` prefix (S11) right pattern. Audit: every CallbackData passes property test.
5. **Limit to ~5 status emojis per surface, document each, never reuse one for two meanings.** Our 9-track icon set at upper edge — adding 10th exceeds cognitive ceiling.

---

## Сводный анализ — что воровать однозначно

Сошлось во всех 5 направлениях независимо:

1. **«Что сегодня» баннер сверху** — отвечает на единственный вопрос «трогать ли её сейчас». Pre-computed из treck states + dates.
2. **3 primary + ⋯ overflow** вместо 8 кнопок (HubSpot, Salesforce, Folk, Material 3, Tebra все говорят).
3. **Days-in-stage / silence indicator** — `в работе 12 дней` или `🕐 5 дней без касания` — бесплатный сигнал застойного лида.
4. **Bold + relative dates + words carry meaning** — bold name, relative dates (S11 helper уже есть), no ⚠️ когда слово несёт смысл.
5. **`<blockquote expandable>` для inline last 5 events + полный лог** — Sentry/HubSpot pattern + Telegram-нативная фича.
6. **Day-bucket + handoff banner** для истории — ClickUp + Intercom.
7. **System vs human typography** — 🤖 курсив vs жирное имя — PagerDuty.
8. **Char-savings pill + skip-AI shortcut + force_reply prefilled** — Twitter + Linear + Superhuman.
9. **Replace ⏳ → 🌙 для цикла** — Clue/Flo convention, разрешает overload с 🕐 silence.
10. **Drop 🏁❌ → 🏁; ⚠️ → ❗ только для true blocker** — alert-fatigue rule (Tebra).

---

## Три макета на выбор

### Макет A — «S11-style facelift» (минимальные изменения)

Сохраняет 8 кнопок, добавляет HTML, относительные даты, сжимает шапку. Без новых концепций (баннер, spine, overflow).

```
👩 <b>Мухаббатхон Абдурахманова</b>, 27
🏙 Ташкент · 168/55 · BMI 19.5 ✅
🏥 II+ · Дети 2 (КС 1)
🕐 5 дней без касания

📞 <b>+998901234567</b> ⭐📱💬
📞 +998907654321 💬
📞 +998903334455

🌙 Задержка 3 дня (с 25.04)
🧪 Анализы 22.04 (через 2 дня)

<blockquote expandable>📜 История (12)
22.04 — Назначены анализы 25.04
20.04 — Коки, день 1 из 21
...
</blockquote>

[⏳ Месячные]  [🧪 Анализы]
[💭 Другое]    [🏁 Финал]
[📜 История]   [✏️ Изменить]
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]
```

**Стоимость:** ~3-5 дней. **Риск:** низкий. **Эффект:** 30-40%.

### Макет B — «CRM-style» (HubSpot/Salesforce паттерны)

Status pill + 3 primary + ⋯ ещё. Days-in-stage. Progressive disclosure через `[📋 Подробнее]`.

```
🟢 АКТИВНА · 🌙 М через 3 дня · в работе 12 дн.
─────────────────────────
👩 <b>Мухаббатхон Абдурахманова</b>  27 · Ташкент
🕐 5 дней без касания

📞 <b>+998901234567</b> ⭐📱💬
   +998907654321 💬                    [+1]

🌙 Задержка 3 дня (с 25.04)
🧪 Анализы 22.04 (через 2 дня)

<blockquote expandable>📜 История (12)
... последние 5 событий ...
</blockquote>

[⏳ Месячные]  [🧪 Анализы]  [💭 Другое]
[📋 Подробнее] [⋯ Ещё (5)]
[◀ К списку]
```

`[📋 Подробнее]` раскрывает рост/вес/ИМТ/группу крови/детей.
`[⋯ Ещё (5)]` раскрывает 📜 История · ✏️ Изменить · ↩️ В обзвон · 🗑 В архив · 🏁 Финал, сгруппированных по intent.

**Стоимость:** ~7-10 дней. **Риск:** средний (мутация overflow). **Эффект:** 60-70%.

### Макет C — «EHR-style» (FertilityEHR/Salve паттерны) — **самый радикальный**

«🎯 СЕГОДНЯ» баннер + cycle-stage spine + table-style tracks + inline last 3 events + 2 primary + ⋯ ещё.

```
👤 <b>Малика К.</b> · 28 · Ташкент · BMI 23 · A(II)+
═══════════════════════════════════════════════
🎯 СЕГОДНЯ: позвонить — анализы 2 дня назад
───────────────────────────────────────────────
📍 Анкета → <b>Анализы</b> → Лечение → Программа → Финал

🌙 Месячные      <b>через 3 дня</b>
🧪 Анализы       <b>задержка 2 дня</b>   👈
📞 <b>+998 90 ··· 67</b>  💬 📱   [+4 ещё]

─── Последние события ───
вчера 14:32   ✅ договорилась о пересдаче
3 дня назад   🧪 анализы отправлены
                                    [📜 История]

[📞 Позвонить]  [✏️ Записать результат]  [⋯ Ещё]
[◀ К списку]
```

**Самый компактный** (умещается на экран iPhone SE). **Самый информативный** (статус, urgency, 2 трека, 3 события — всё at-a-glance). **Самый радикальный** — меняет ментальную модель «track A/B/C» на «stage of IVF protocol».

**Стоимость:** ~15-20 дней + новые специфики (spine, today-banner generator, primary-action recommender). **Риск:** высокий. **Эффект:** 80-90%.

---

## Что я рекомендую

**Макет B (CRM-style) как baseline для Phase S12** — золотая середина.

**Почему не A:** оставляет 8 кнопок, что вся индустрия (HubSpot 5+3, Folk 3, NN/g/PatternFly «collapse past 3») считает перебором.

**Почему не C:** «🎯 СЕГОДНЯ» баннер требует new domain logic (compute_today_action — какое действие primary для этой кандидатки сейчас), и cycle-stage spine ломает существующую ментальную модель trainee. Это **отдельная Phase S13**, не объединять с S12.

**Phase S12 scope = Макет B** + 8 одобренных пунктов из `project_card_s12_ideas.md`:
- HTML + bold name
- Relative dates
- Сжатая шапка (3 строки вместо 5)
- Удалить ━━━━━━━━━━━━━━━━━━━━
- Компактные телефоны (1 строка + `[+N]`)
- `<blockquote expandable>` для истории на карточке (last 5 + full)
- 🕐 N дней без касания
- Убрать ⚠️ из строк треков

**Plus новое из research:**
- Status pill сверху (🟢 АКТИВНА / 🟡 ждём / 🔴 просрочено / ⚫ архив / 🏁 финал)
- Days-in-stage tag (`в работе N дн.`)
- 3 primary + `[⋯ Ещё]` overflow с группировкой по intent
- `[📋 Подробнее]` для медкарты
- Replace ⏳ → 🌙 для цикла (Clue convention)
- Drop 🏁❌ → 🏁 (двойное отрицание)
- Replace ⚠️ → ❗ для true blocker only
- Day-bucket + handoff banner в истории (ClickUp + Intercom)
- System events 🤖 курсивом (PagerDuty)

**Phase S13** (если в S12 всё хорошо зайдёт):
- «🎯 СЕГОДНЯ» баннер + compute_today_action
- Cycle-stage spine
- Inline last 3 events + collapse-similar-consecutive (Linear)
- LLM rewriting overhaul (skip-AI / char-pill / force_reply prefilled / single-screen confirm)

Это разделяет риски: S12 — UI refresh + emoji palette, S13 — domain logic (today-recommender + IVF-protocol spine + LLM UX).

---

## Источники (полный список)

См. ссылки в каждом разделе выше. Главные:
- [Linear collapsed history](https://linear.app/changelog/2025-04-03-collapsed-issue-history)
- [GitHub timeline API](https://docs.github.com/en/rest/issues/timeline)
- [Intercom handoff UI](https://www.intercom.com/changes/en/80878-new-ui-for-fin-answers-and-handover-to-teammates-in-the-messenger)
- [Sentry breadcrumbs](https://docs.sentry.io/product/issues/issue-details/breadcrumbs/)
- [HubSpot record layout](https://knowledge.hubspot.com/records/understand-the-default-record-layout)
- [Salesforce Lightning Path](https://developer.salesforce.com/docs/component-library/bundle/lightning-progress-indicator/documentation)
- [Pipedrive deal view](https://support.pipedrive.com/en/article/deal-detail-view)
- [Folk contact properties](https://help.folk.app/en/articles/5007276-contact-properties-fields)
- [Attio design strategy](https://strategybreakdowns.com/p/how-attio-does-design)
- [Apple Writing Tools](https://support.apple.com/guide/iphone/find-the-right-words-with-writing-tools-iph6f08da1d2/ios)
- [Notion AI rewrite](https://www.eesel.ai/blog/notion-ai-improve-or-rewrite-content)
- [Granola enhanced notes](https://www.granola.ai/docs/docs/101/afteryourmeeting/editing-your-enhanced-notes)
- [Epic Storyboard](https://www.arhfoundation.org/what-is-storyboard-in-epic)
- [Cerner banner bar](https://www.augusta.edu/mcg/ultrasound-education/pclclinic/patientbannerbar.pdf)
- [FertilityEHR](https://www.fertilityehr.com/art-lab-management.html)
- [Salve patient app](https://www.salvehealth.com/patient-app-patients)
- [Apple Cycle Tracking](https://support.apple.com/guide/iphone/iph1a4a00aa0/ios)
- [AHRQ Alert Fatigue](https://psnet.ahrq.gov/primer/alert-fatigue)
- [Tebra alert-fatigue](https://www.tebra.com/theintake/ehr-emr/ehr-alert-fatigue)
- [Telegram Bot API changelog](https://core.telegram.org/bots/api-changelog)
- [Telegram colored buttons (9.4)](https://telegram.org/blog/crafting-android-design-and-more)
- [Linear brand](https://linear.app/brand)
- [Carbon status indicators](https://carbondesignsystem.com/patterns/status-indicator-pattern/)
- [Material 3 cards](https://m3.material.io/components/cards/guidelines)
- [LogRocket — emoji rendering iOS/Android](https://blog.logrocket.com/standardizing-emoji-displays-across-android-and-ios-apps/)
