---
name: potential-terminal
description: Use when the manager asks how a candidate leaves the pipeline — Archive (🗑 Archive), Return to calling (↩️ Return to calling), and the flight finale (🟢 Flew / ❌ Did not fly) — the preconfirm grids, reasons, confirmation cards, and what happens after.
---

# Terminal flows — 🗑 Archive + ↩️ Callback + 🏁 Final

Three flows that end the candidate's time in the pipeline. Each has its own button on the main card.

---

## 1. 🗑 Archive

Moves contact from active pipeline to archive (archive). Permanent — no undo from the bot.

### 1.1. Button on main card

`[🗑 Archive]` — always visible.
- Blue when all actions are closed/empty — archive available.
- Red when any action is active → popup (RU / UZ): `⚠️ Завершите активные действия` / `⚠️ Avval faol harakatlarni yakunlang`.
- **After a 1st-doctor rejection** (when every other button is red): this button is **blue** — archive is the expected next move.

### 1.2. Preconfirm — 6-button grid

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

❌ 💊 14 May 7/21
▶ expandable block: <reason>

🗑 Archive

[📋 Ready reason]    [✏️ Custom]
[👴 Age]             [✂️ Caesarean]
[◀ Back]             [👶 No children]
```
Text buttons (RU / UZ): `📋 Готовая` / `📋 Tayyor` · `✏️ Своя` / `✏️ O'zimning` · `👴 Возраст` / `👴 Yosh` · `✂️ Кесарево` / `✂️ Kesarcha` · `◀ Назад` / `◀ Orqaga` · `👶 Без детей` / `👶 Bolalar yo'q`.

Last negative event shown as track line (if exists). No "pick a reason" prompt text.

**Button colors:**

Popup RU/UZ pairs are in the §6 strings table.

| Button (RU / UZ) | Blue (actionable) | Red (popup, RU) |
|---|---|---|
| `📋 Готовая` / `📋 Tayyor` | A negative outcome exists in her history | `⚠️ Нет готовой причины в истории` |
| `✏️ Своя` / `✏️ O'zimning` | Always blue | — |
| `👴 Возраст` / `👴 Yosh` | Age under 18 or over 38 | `⚠️ Возраст в норме` |
| `✂️ Кесарево` / `✂️ Kesarcha` | 2 or more caesareans | `⚠️ Меньше 2 кесаревых` |
| `👶 Без детей` / `👶 Bolalar yo'q` | No children | `⚠️ Есть дети` |
| `◀ Назад` / `◀ Orqaga` | Always blue | — |

**Why three fixed-criteria buttons:** age, caesareans and "no children" are the hard medical no-go reasons that come up again and again, so they are pre-made one-tap buttons with a ready bilingual reason — the trainee does not have to type the same rejection wording each time. A button is blue only when the candidate actually meets that criterion; otherwise it is red and a popup explains why it does not apply.

### 1.3. Archive reasons

**`[📋 Ready reason]`** — uses the **last negative outcome** on her card as the reason text. A negative outcome is any of: a skipped injection, a "did not fly", a doctor rejection, a donor rejection, or a cancelled action (not treated, stopped coke, period cancelled, analyses no-show, Other cancelled). If a doctor rejection exists it always wins as the reason, because everything else that closed was a consequence of it.

**Why reuse the last negative outcome:** when a candidate is archived there is almost always a recent reason already written on her card (a doctor's "not suitable", a cancellation note). `[📋 Ready reason]` lets the trainee archive with that exact text in one tap instead of re-typing it — and keeps the archive reason consistent with what actually happened.

**`[✏️ Custom]`** — the trainee types a free reason → it is auto-corrected → confirmation card.

**Auto-criteria (`[👴] [✂️] [👶]`)** — fixed text, no typing:

| Button (RU / UZ) | RU text | UZ text |
|---|---|---|
| `👴 Возраст` / `👴 Yosh` | `Возраст` | `Yosh` |
| `✂️ Кесарево` / `✂️ Kesarcha` | `Кесарево` | `Kesarcha` |
| `👶 Без детей` / `👶 Bolalar yo'q` | `Без детей` | `Bolalar yo'q` |

### 1.4. Confirmation card

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

❌ 💊 14 May 7/21
▶ expandable block: <reason>

🗑 Archive?

[✅ Yes]    [❌ No]
```
Text buttons (RU / UZ): `✅ Да` / `✅ Ha` · `❌ Нет` / `❌ Yo'q`.

Track line shown only for `[📋 Ready reason]`. Auto-criteria and `[✏️ Custom]` show reason in accordion without track line.

- `[✅ Yes]` → archive → a confirmation alert pops up (RU / UZ) `🗑 Перемещена в архив` / `🗑 Arxivga ko'chirildi`, then the screen switches to the **list**. (The alert fires while the confirmation card still exists — before the list reposts — so it is always seen.) List shows the same filter/search/page that was active before the card was opened. If the list is empty with those settings — full list, page 1.
- `[❌ No]` → back to preconfirm (6-button grid)

### 1.5. What happens after archive

Contact moves to archive. Disappears from the list permanently. Her full history is preserved.

**Why archive is permanent and discussed with management first:** archive is the blacklist — it is meant for a gross violation of the agreement, not a "maybe later". Because it cannot be undone from the bot, the manager rule is to agree every archive with management before pressing it (see potential-pipeline-guide). Her history is kept so the reason and date can be reviewed later.

A contact can be sent to archive **more than once** — each archiving is a separate record, and previous ones are kept (for reason/date analytics). Nothing is overwritten. The "previously archived (N times)" note on the call card shows the true number of separate archivings, not just "once". On-screen note (RU / UZ): `🗂 Ранее была в архиве (N раз)` / `🗂 Avval arxivda bo'lgan (N marta)`.

---

## 2. ↩️ Return to call queue

Contact returns to the call queue for re-contact in 30 days. She is NOT deleted — she stays in the calling system and simply leaves this trainee's pipeline.

### 2.1. Button on main card

`[↩️ Return to calling]` — always visible.
- Blue when all actions are closed/empty.
- Red when any action is active → popup (RU / UZ): `⚠️ Завершите активные действия` / `⚠️ Avval faol harakatlarni yakunlang`.
- **After a 1st-doctor rejection:** this button is **red** (blocked) → popup (RU / UZ): `⚠️ Нельзя вернуть — врач запретил, только в архив` / `⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga`.

### 2.2. Preconfirm — 3-button grid

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

❌ 💊 14 May 7/21
▶ expandable block: <reason>

↩️ Return to calling

[📋 Ready reason]    [✏️ Custom]
[◀ Back]
```
Text buttons (RU / UZ): `📋 Готовая` / `📋 Tayyor` · `✏️ Своя` / `✏️ O'zimning` · `◀ Назад` / `◀ Orqaga`.

Same negative events as archive. Same `[📋 Ready reason]` and `[✏️ Custom]` behavior. No auto-criteria buttons (only archive has those).

### 2.3. Confirmation card

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

↩️ Return to calling?

▶ expandable block: <reason>

[✅ Yes]    [❌ No]
```
Text buttons (RU / UZ): `✅ Да` / `✅ Ha` · `❌ Нет` / `❌ Yo'q`.

- `[✅ Yes]` → return → a confirmation alert pops up (RU / UZ) `↩️ Возвращена в обзвон` / `↩️ Qo'ng'iroqqa qaytarildi`, then the screen switches to the **list**. (The alert fires while the confirmation card still exists — before the list reposts — so it is always seen.) List shows the same filter/search/page that was active before the card was opened. If the list is empty with those settings — full list, page 1.
- `[❌ No]` → back to preconfirm

### 2.4. What happens after return

She is unassigned from this trainee and becomes available for calling again in 30 days. She disappears from the trainee's list. After 30 days she appears in the call queue for any trainee.

If she is re-called and the trainee presses "wants the program" (RU / UZ: `🟢 Хочет в программу` / `🟢 Dasturni xohlaydi`) or "thinking" (RU / UZ: `💬 Думает` / `💬 O'ylayapti`) again → she re-enters the pipeline as 🆕. Her old history is preserved.

**Why return is a 30-day pause, not an immediate hand-back:** sending her back to calling means "not now" — pushing her into the queue the same day would just have someone phone her again straight away. A 30-day wait gives her time before the next contact, and because nothing is deleted she comes back as a fresh 🆕 with all her history intact if she does re-engage.

## 3. 🏁 Final — the flight (✈️ flight) decides enrollment

There is **no separate "🏁 Final" screen**. The flight step on the card IS the
enrollment finale. The full flight flow (the `[✈️ Flight]` button, its sub-card, the
calendar) is described in the DIF/flight spec; this section only covers the two
end-of-pipeline outcomes.

- `[🟢 Flew]` (RU / UZ: `🟢 Улетела` / `🟢 Uchib ketdi`) → the candidate is enrolled in the program.
- `[❌ Did not fly]` (RU / UZ: `❌ Не улетела` / `❌ Uchib ketmadi`) → she did not fly; the card stays active and a new attempt is possible.

### 3.1. Enrolled — `[🟢 Flew]`

On the ✈️ flight sub-card the trainee presses `[🟢 Flew]` → calendar → picks the flight
date → popup (RU / UZ) `✈️ Улетела на программу` / `✈️ Dasturga uchib ketdi`. The screen switches to
the **list** (same filter/search/page that was active before the card was opened; if empty
with those settings — full list, page 1). The candidate disappears from the list — she is
now in the program.

If her card is opened later (for example after being returned to the queue and re-entering
the pipeline), the in-program card shows only three buttons:

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

💉 In the program since 25 October

[✏️ Edit]
[◀ To list]   [🔄 Transfer]
```
Text buttons (RU / UZ): `✏️ Изменить` / `✏️ O'zgartirish` · `◀ К списку` / `◀ Ro'yxatga qaytish` · `🔄 Передать` / `🔄 Topshirish`. The on-screen status line "in the program since {date}" is RU / UZ: `💉 В программе с {date}` / `💉 Dasturda {date} dan`.

All track buttons are gone — only `[✏️ Edit]` (WebApp), `[◀ To list]`, and
`[🔄 Transfer]` remain.

### 3.2. Not enrolled — `[❌ Did not fly]`

On the ✈️ flight sub-card the trainee presses `[❌ Did not fly]` → types the reason → it is
auto-corrected → confirm/edit → calendar → picks the date. The card stays in the list with
all buttons; the trainee can start a new cycle. The card shows a closed `❌ ✈️ {date}` line with an
expandable block holding the reason.

```
👩 Kamila
25 y.o.  📍 Tashkent region

🎯 Surrogate

❌ ✈️ 12 May
▶ expandable block: <reason>

[🌙💊]         [🧪🥼🤒]
[🔖 Other]     [💉 DIF]
[✈️ Flight]    [✏️ Edit]
[↩️ Return]    [🗑 Archive]
[◀ To list]
```
Text buttons (RU / UZ): `🔖 Другое` / `🔖 Boshqa` · `✈️ Вылет` / `✈️ Parvoz` · `✏️ Изменить` / `✏️ O'zgartirish` · `↩️ В обзвон` / `↩️ Qo'ng'iroqlar ro'yxatiga` · `🗑 В архив` / `🗑 Arxivga` · `◀ К списку` / `◀ Ro'yxatga qaytish`.

### 3.3. Final events

**Enrolled (`[🟢 Flew]`):** the candidate's status becomes "in the program" and her card
leaves the list.

**Did not fly (`[❌ Did not fly]`):** the card stays active — this is NOT a terminal state, the
trainee can continue with a new cycle.

---

## 4. Back navigation summary

`[◀ Back]` (RU / UZ: `◀ Назад` / `◀ Orqaga`), `[❌ No]` (RU / UZ: `❌ Нет` / `❌ Yo'q`) and the text-input `[◀ Cancel]` (RU / UZ: `◀ Отмена` / `◀ Bekor qilish`) navigate as below.

| From | `[◀ Back]` / `[❌ No]` goes to |
|---|---|
| Archive preconfirm | Main card |
| Archive confirmation | Archive preconfirm |
| Archive text input `[◀ Cancel]` | Archive preconfirm |
| Callback preconfirm | Main card |
| Callback confirmation | Callback preconfirm |
| Callback text input `[◀ Cancel]` | Callback preconfirm |
| LLM failure (any flow) | Main card + error banner |

---

## 5. Doctor rejected — special rules

When the 1st doctor rejected the candidate, the card enters its rejected state — every action button is red and only Archive is open:

| Button (RU / UZ) | Color | Behaviour |
|---|---|---|
| `[🗑 Archive]` (`🗑 В архив` / `🗑 Arxivga`) | 🔵 blue | Works normally — archive is expected |
| `[↩️ Return to calling]` (`↩️ В обзвон` / `↩️ Qo'ng'iroqlar ro'yxatiga`) | 🔴 red | Blocked. Popup (RU / UZ): `⚠️ Нельзя вернуть — врач запретил, только в архив` / `⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga` |
| All action buttons | 🔴 red | Blocked |

**Why a doctor rejection blocks Return but leaves Archive open:** a medical "not suitable" is final — there is no point sending her back to be phoned again, so Return is blocked. Archive is the correct permanent exit, so it stays the one blue button. The card checks the rejection first, then whether any action is active, then falls back to normal colours.

---

## 6. Все строки (RU / UZ)

Verbatim from the bot's strings. `{...}` marks runtime-filled values (dates, reason text). Sample data (names/cities) and emoji-only buttons carry no pair.

### Buttons — Archive flow

| RU | UZ |
|---|---|
| `📋 Готовая` | `📋 Tayyor` |
| `✏️ Своя` | `✏️ O'zimning` |
| `👴 Возраст` | `👴 Yosh` |
| `✂️ Кесарево` | `✂️ Kesarcha` |
| `👶 Без детей` | `👶 Bolalar yo'q` |
| `◀ Назад` | `◀ Orqaga` |
| `🗑 Архив` | `🗑 Arxiv` |
| `✅ Да` | `✅ Ha` |
| `❌ Нет` | `❌ Yo'q` |
| `✅ Подтверждаю` | `✅ Tasdiqlayman` |
| `✏️ Исправить` | `✏️ Tuzatish` |
| `◀ К списку` | `◀ Ro'yxatga qaytish` |

### Buttons — Callback (return-to-queue) flow

| RU | UZ |
|---|---|
| `📋 Готовая` | `📋 Tayyor` |
| `✏️ Своя` | `✏️ O'zimning` |
| `◀ Назад` | `◀ Orqaga` |
| `↩️ В обзвон` | `↩️ Qo'ng'iroqlarga` |
| `✅ Да` | `✅ Ha` |
| `❌ Нет` | `❌ Yo'q` |
| `✅ Подтверждаю` | `✅ Tasdiqlayman` |
| `✏️ Исправить` | `✏️ Tuzatish` |
| `◀ К списку` | `◀ Ro'yxatga qaytish` |

### Buttons — main card (terminal actions)

| RU | UZ |
|---|---|
| `↩️ В обзвон` | `↩️ Qo'ng'iroqlar ro'yxatiga` |
| `🗑 В архив` | `🗑 Arxivga` |
| `🥼 1-й врач` | `🥼 1-shifokor` |
| `🥼🥼 2-й врач` | `🥼🥼 2-shifokor` |

### Confirm-card text + prompts

| RU | UZ |
|---|---|
| `🗑 Архивировать?` | `🗑 Arxivlanadimi?` |
| `↩️ Вернуть в обзвон?` | `↩️ Qo'ng'iroqlarga qaytarilsinmi?` |
| `«Укажите причину архива»` (custom-reason prompt) | `«Arxivlash sababini yozing»` |
| `«Укажите причину возврата в обзвон»` (custom-reason prompt) | `«Qo'ng'iroqlarga qaytarish sababini yozing»` |
| `🗑 В архиве с {date}\n{reason}` | `🗑 {date} dan arxivda\n{reason}` |
| `↩️ Вернули в обзвон {date}\n📅 {available-date}\n{reason}` | `↩️ {date} sanasida qo'ng'iroqlarga qaytarildi\n📅 {available-date}\n{reason}` |

### Popups — Archive flow

| RU | UZ |
|---|---|
| `⚠️ Нет готовой причины в истории` | `⚠️ Tarixda tayyor sabab yo'q` |
| `⚠️ Возраст в норме` | `⚠️ Yosh me'yorda` |
| `⚠️ Меньше 2 кесаревых` | `⚠️ 2 ta kesarchadan kam` |
| `⚠️ Есть дети` | `⚠️ Bolalari bor` |
| `⚠️ Уже в архиве` | `⚠️ Allaqachon arxivda` |
| `⚠️ Не получилось архивировать — попробуй ещё раз` | `⚠️ Arxivlashning iloji bo'lmadi — qayta urinib ko'ring` |

### Popups — Callback flow

| RU | UZ |
|---|---|
| `⚠️ Нет готовой причины в истории` | `⚠️ Tarixda tayyor sabab yo'q` |
| `⚠️ Нельзя вернуть — врач запретил, только в архив` | `⚠️ Qaytarib bo'lmaydi — shifokor taqiqlagan, faqat arxivga` |
| `⚠️ Сохранение не удалось, повтори` | `⚠️ Saqlash bo'lmadi, qayta urin` |

### Popups — main card (terminal outcomes)

| RU | UZ |
|---|---|
| `🗑 Перемещена в архив` | `🗑 Arxivga ko'chirildi` |
| `↩️ Возвращена в обзвон` | `↩️ Qo'ng'iroqqa qaytarildi` |
| `✈️ Улетела на программу` | `✈️ Dasturga uchib ketdi` |
| `⚠️ Завершите активные действия` | `⚠️ Faol harakatlarni yakunlang` |
| `⚠️ Врач отказал — действия заблокированы` | `⚠️ Shifokor rad etdi — harakatlar bloklangan` |
| `⚠️ Сохранение не удалось, повтори` | `⚠️ Saqlash bo'lmadi, qayta urin` |
| `⚠️ Сессия истекла, начни заново` | `⚠️ Sessiya tugadi, qaytadan boshla` |
