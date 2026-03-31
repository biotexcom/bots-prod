# Автотранскрипция автоответчика

> Будущая фаза. Зависит от Phase 62 (contact-funnel).

## Зачем
Девушки ошибаются при выборе disposition — слышат "гудки" но нажимают "выключен". Unitalk не различает: `(NOANSWER, 16)` может быть и "гудки", и "выключен", и "недоступен". Транскрипция автоответчика решает проблему — Gemini слышит то же что девушка и классифицирует точно.

## Что меняется
- Not-reached disposition (7 кнопок) выбирается **автоматически** по транскрипции
- ANSWER disposition (6 кнопок) девушка по-прежнему выбирает сама (только она знает результат разговора)
- ~70% всех disposition автоматизируются (not-reached = 65-70% звонков по статистике)

## 4 компонента

### 1. Supabase таблица `call_recordings`

| Колонка | Тип | Назначение |
|---------|-----|------------|
| `id` | `uuid PK` | Идентификатор записи |
| `sip_number` | `text` | SIP линия менеджера |
| `phone` | `text` | Номер контакта |
| `status` | `text` | `idle` → `recording` → `stop` → `done` |
| `meta` | `text` | Opaque string из directCall (contact_id:telegram_id) |
| `transcription` | `text` | Текст автоответчика или `ANSWERED` |
| `created_at` | `timestamptz` | Когда создана запись |

### 2. FastAPI webhook handlers (на сервере)

3 новых webhook эндпоинта от Unitalk:

| Endpoint | Событие Unitalk | Действие |
|----------|----------------|----------|
| `POST /webhook/call-redirect` | Звонок перенаправлен | upsert status='recording', сохранить sip_number + meta |
| `POST /webhook/call-answer` | Ответ на звонок | update status='stop', transcription='ANSWERED' (запись не нужна) |
| `POST /webhook/call-end` | Звонок завершён | если status ещё 'recording' → update status='stop' (автоответчик или нет ответа) |

### 3. Agent (на компе каждого менеджера)

Отдельный процесс `agent.py`, запускается через systemd. Один файл ~60-70 строк.

**Конфигурация (.env):** `SIP_NUMBER`, `SUPABASE_URL`, `SUPABASE_KEY`, `GEMINI_API_KEY`, `BOT_TOKEN`, `CHAT_ID`

**Поток:**
1. Подписывается на Supabase Realtime: `call_recordings WHERE sip_number = SIP_NUMBER`
2. На `status = 'recording'` → запускает `parec --monitor` subprocess → пишет в WAV
3. На `status = 'stop'` → убивает parec → ffmpeg конвертация в OGG
4. Если `transcription != 'ANSWERED'`: отправляет аудио в Gemini Flash → транскрипция
5. Результат через httpx `POST sendMessage` Bot API → update Supabase status='done', transcription=текст

### 4. Интеграция с ботом

**Сейчас (Phase 62):** девушка звонит → Unitalk → webhook CALL_END → карточка с 7 disposition кнопками → девушка выбирает вручную.

**После:** девушка звонит → Unitalk → webhook CALL_END → параллельно webhook call-redirect/call-end → agent записывает + транскрибирует → disposition выбирается автоматически → карточка показывает уже выбранный disposition + ◀️.

Если ANSWER (seconds_talk > 0) — transcription='ANSWERED', disposition не автоматизируется, девушка выбирает из 6 кнопок.

## Маппинг транскрипции → disposition

| Фраза автоответчика | Disposition |
|---------------------|------------|
| "Абонент не отвечает" / гудки / тишина | `no_answer` |
| "Абонент занят" / короткие гудки | `busy` |
| "Аппарат выключен или вне зоны" | `phone_off` |
| "Абонент временно недоступен" | `unavailable` |
| "Обслуживание приостановлено" / "Заблокирован" | `blocked` |
| "Набранный номер не существует" / "Не зарегистрирован" | `not_exists` |
| "Неправильно набран номер" | `wrong_number` |

Gemini Flash классифицирует текст в одну из 7 категорий. Промпт с примерами фраз операторов Узбекистана и СНГ.

## Стек
Python 3.12, FastAPI, aiogram 3, supabase-py (Realtime), google-generativeai (Gemini Flash), httpx, parec + ffmpeg на Ubuntu

## Скорость
webhook → realtime → parec stop → Gemini → бот ≈ 3-4 сек

## Побочный эффект: калибровка Unitalk
Логи `disposition_selected` уже записывают `(unitalk_state, unitalk_cause, disposition)`. С автоматическим disposition от транскрипции — данные будут точными (не зависят от человеческих ошибок). Через месяц: точный маппинг `(state, cause)` → реальный disposition.
