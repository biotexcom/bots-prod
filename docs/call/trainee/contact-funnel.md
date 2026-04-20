# Воронка контактов (contact funnel)

> Реализовано в Phase 62. Зависит от batch-distribution.

## Зачем
После звонка девушка выбирает что делать с контактом. Результат определяет: вернуть в пул, закрепить за девушкой, или выкинуть в мусор навсегда.

## Связь с batch-distribution

batch-distribution: механика `new → assigned → called`.
contact-funnel: бизнес-правила **после** `called` — disposition кнопки, таймеры, streak, trash.

## Правило: ◀️ К списку НЕ показывается пока девушка не выбрала disposition

После **любого** результата (ANSWER, NOANSWER, BUSY, FAIL, UNKNOWN) девушка **обязана** выбрать disposition. Только после выбора появляется ◀️.

---

## Голосовые сообщения операторов — справочник

| # | Что слышит девушка | Что это значит |
|---|-------------------|---------------|
| 1 | Длинные гудки → тишина | Никто не берёт трубку |
| 2 | Короткие гудки / "Абонент занят" | Линия занята |
| 3 | "Аппарат абонента выключен или вне зоны" | Телефон выключен ИЛИ нет связи |
| 4 | "Абонент временно недоступен" | Плохой приём, роуминг |
| 5 | "Набранный номер не существует" | Номера нет в сети |
| 6 | "Неправильно набран номер" | Ошибка формата. Иногда — роуминг! |
| 7 | "Абонент в сети не зарегистрирован" | SIM не используется |
| 8 | "Обслуживание приостановлено" | Нет денег / заблокирован |
| 9 | "Абонент временно заблокирован" | Большой минус на счету |

---

## ✏️ Изменить — кнопка редактирования (Mini App)
Появляется когда `call_state.answered=True`. Скрыта пока disposition кнопки показаны, снова видна после выбора. Во всех ANSWER disposition состояниях: рядом с 📞 (retryable) или одна (non-retryable).
**Скрыта для trash-диспозиций** (`rejected`, `wrong_gender`, `not_exists`, `wrong_number`) — контакт уже в `contacts_trash`, форма вернёт 404.

## Кнопки после дозвона (ANSWER, seconds_talk > 0) — 6 штук

| Кнопка | Иконка | Disposition | Действие |
|--------|--------|-----------|----------|
| Хочет в программу | 🟢 | `wants_program` | status → `hot`, закрепить за девушкой |
| Интересно, думает | 💬 | `thinking` | status → `warm`, закрепить навсегда |
| Не интересно | 👎 | `rejected` | → contacts_trash |
| Мужчина | 👨 | `wrong_gender` | → contacts_trash |
| Не поговорили | 🔁 | `not_talked` | status = `called`, вернуть через 1 день |
| Ничего не слышно | 🔇 | `no_audio` | status = `called`, вернуть через 1 день |

## Кнопки после недозвона (NOANSWER, BUSY, FAIL, UNKNOWN) — 7 штук

**Перезвоним (контакт живой):**

| Кнопка | Иконка | Disposition | Справочник | Возврат | streak++ |
|--------|--------|-----------|------------|---------|----------|
| Гудки, не берёт | 🔔 | `no_answer` | #1 | 3 дня | Да |
| Занято | ☎️ | `busy` | #2 | 3 дня | Да |
| Выключен / вне зоны | 📴 | `phone_off` | #3 | 3 дня | Да |
| Временно недоступен | ⏳ | `unavailable` | #4 | 3 дня | Да |
| Заблокирован | 🔒 | `blocked` | #8, #9 | 30 дней | Нет |

**Мусор (номер мёртвый):**

| Кнопка | Иконка | Disposition | Справочник | Действие |
|--------|--------|-----------|------------|----------|
| Номер не существует | 🚫 | `not_exists` | #5, #7 | → contacts_trash |
| Неправильный номер | ❌ | `wrong_number` | #6 | → contacts_trash |

---

## Системные ошибки — БЕЗ кнопок disposition

| Ситуация | Статус | Кнопки | processed? |
|----------|--------|--------|------------|
| NOMONEY | не меняется | 📞 + ◀️ | Нет |
| BUSYOUT | не меняется | 📞 + ◀️ | Нет |
| WRONG_PHONE | → contacts_trash (dead_number) | ◀️ | Да |
| SIP_NOT_FOUND | не меняется | 📞 + ◀️ | Нет |
| SIP_BUSY | не меняется | 📞 + ◀️ | Нет |
| API_DOWN | не меняется | 📞 + ◀️ | Нет |

---

## Логирование

**Каждый disposition:** `logger.info("disposition_selected", contact_id, telegram_id, disposition, unitalk_state, unitalk_cause, seconds_talk)`

**Несовпадение:** если девушка выбрала disposition из другой категории (ANSWER↔not-ANSWER) — `logger.error("disposition_mismatch", ...)` → уходит в error topic. Цель: калибровать Unitalk через месяц.

---

## Счётчик недозвонов (noanswer_streak)

- `no_answer` / `busy` / `phone_off` / `unavailable` → streak += 1
- Любой ANSWER disposition → streak = 0 (сброс)
- streak >= 5 → status `archived` (автоматически, в apply_disposition RPC)
- `archived` → возврат через 60 дней (ленивый через assign_batch)

## Закрепление за девушкой

`wants_program` и `thinking` — контакт закреплён за девушкой (`assigned_to` сохраняется). Другие девушки не получат.

## Возврат в пул (ленивый, без cron)

| Disposition | Через сколько | Механизм |
|-------------|--------------|----------|
| `no_answer`, `busy`, `phone_off`, `unavailable` | 3 дня | assign_batch проверяет disposition_at |
| `not_talked`, `no_audio` | 1 день | assign_batch проверяет disposition_at |
| `blocked` (status) | 30 дней | assign_batch проверяет disposition_at |
| `archived` (status) | 60 дней | assign_batch проверяет disposition_at |

Контакт "возвращается" в момент когда кто-то запрашивает batch — assign_batch находит "созревшие" контакты и выдаёт.

## Две таблицы

| Таблица | Что хранит |
|---------|-----------|
| `contacts` | Рабочие контакты: `new`, `assigned`, `called`, `warm`, `hot`, `blocked`, `archived`, `in_program` |
| `contacts_trash` | Мусор навсегда: `rejected`, `wrong_gender`, `dead_number`, `not_exists`, `wrong_number` |

**Попадание в мусор:** атомарно DELETE из contacts + INSERT в contacts_trash (RPC move_to_trash).

**CSV импорт:** проверяем дубли только в `contacts`. Trash не проверяем — рекламные лиды не должны блокироваться мусором.

## Категории (вид менеджера, будущее)

| Категория | Статусы |
|-----------|---------|
| 🔵 Холодные | `new` + ожидающие таймер |
| 🟡 Тёплые | `thinking` |
| 🟢 Горячие | `wants_program` |
| ✅ В программе | `in_program` |
| 📦 Архив | `archived`, `blocked` (автовозврат) |
| 🗑 Мусор | contacts_trash (навсегда) |

---

## Сводная таблица disposition

| Disposition | Текст RU | Текст UZ | Возврат | Куда | streak | 📞 после |
|-------------|----------|----------|---------|------|--------|----------|
| `wants_program` | 🟢 Хочет в программу | 🟢 Dasturga xohlaydi | никогда | `hot`, закреплён | сброс | Нет |
| `thinking` | 💬 Интересно, думает | 💬 Qiziqarli, o'ylayapti | никогда | `warm`, закреплён | сброс | Нет |
| `rejected` | 👎 Не интересно | 👎 Qiziq emas | никогда | `contacts_trash` | — | Нет |
| `wrong_gender` | 👨 Мужчина | 👨 Erkak | никогда | `contacts_trash` | — | Нет |
| `not_talked` | 🔁 Не поговорили | 🔁 Gaplashmadik | 1 день | пул | — | Да |
| `no_audio` | 🔇 Ничего не слышно | 🔇 Hech narsa eshitilmaydi | 1 день | пул | — | Да |
| `no_answer` | 🔔 Гудки, не берёт | 🔔 Javob bermayapti | 3 дня | пул | +1 | Да |
| `busy` | ☎️ Занято | ☎️ Band | 3 дня | пул | +1 | Да |
| `phone_off` | 📴 Абонент выключен | 📴 Abonent o'chirilgan | 3 дня | пул | +1 | Нет |
| `unavailable` | ⏳ Абонент недоступен | ⏳ Abonent mavjud emas | 3 дня | пул | +1 | Нет |
| `blocked` | 🔒 Номер заблокирован | 🔒 Raqam bloklangan | 30 дней | пул | нет | Нет |
| `not_exists` | 🚫 Номер не существует | 🚫 Raqam mavjud emas | никогда | `contacts_trash` | — | Нет |
| `wrong_number` | ❌ Неправильно набранный номер | ❌ Noto'g'ri raqam | никогда | `contacts_trash` | — | Нет |
| `manually_added` | ➕ Добавлена вручную | ➕ Qo'lda qo'shildi | — | `assigned`, закреплён | — | Нет |
| — (WRONG_PHONE) | ⚠️ Номер неверный | ⚠️ Raqam noto'g'ri | никогда | `contacts_trash` | — | — |
| — (NOMONEY) | 🛑 Пополните баланс | 🛑 Balansni to'ldiring | — | без изменений | — | — |
| — (BUSYOUT) | ⚠️ Все линии заняты | ⚠️ Barcha liniyalar band | — | без изменений | — | — |

streak >= 5 → автоархив (`archived`), возврат через 60 дней.

---

## Redis call state — жизненный цикл
`trainee:call:{telegram_id}` — hash, где каждый `contact_id` → JSON с результатом звонка (result, disposition, seconds_talk, cause, lang).
**Сброс при новом батче:** `call_state.reset(telegram_id)` вызывается в `on_new_batch` **перед** загрузкой нового батча. Удаляет ВСЕ записи — новый батч начинает с чистого состояния. Без сброса — старые диспозиции от предыдущих батчей показываются на повторно назначенных контактах.
**Trash-контакты в текущем батче:** после trash-диспозиции контакт удаляется из `contacts`, но ID остаётся в батч-листе Redis (`trainee:session:batch`) до конца батча. Нажатие на такой контакт → попап "Контакт не найден" (автоисчезающий). При загрузке нового батча — trash-контакты не попадают (`assign_batch` читает только из `contacts`).

---

## TODO — будущие этапы

1. **Selection pipeline** — замена Sheets: отдельный топик "⭐ Потенциальные" с карточками и треками (см. `docs/selection/`)
2. **Рекламные лиды** — таблица `contacts_ads`, своя логика дубликатов
3. **Возврат тёплых/горячих** — при каких условиях возвращаются в пул
4. **AI-ассистент** — Claude проверяет застрявших, пишет менеджеру
5. **AI-транскрипция ANSWER** — Whisper → Claude → автоклассификация disposition
