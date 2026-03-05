# Phase 27 — Автоматизация результатов звонков (Design)
**Date:** 2026-03-05
**Goal:** Убрать ручные кнопки "Дозвонилась/Не дозвонилась". Webhook CALL_END автоматически определяет результат. Добавить кнопку "Перезвонить" для BUSY/NO_ANSWER/CANCEL. Polling fallback для потерянных webhook.
## Решения (согласованы с пользователем)
### 1. Единый статус `unitalk_state`
Убираем `call_state` (reached/not_reached). Храним только `unitalk_state` (ANSWER/BUSY/NO_ANSWER/CANCEL/...) в `BatchEntry` и `CallResult`. Бизнес-статус (reached/not_reached) вычисляем из `unitalk_state` где нужно (иконка в batch list).
### 2. Polling fallback — фоновый asyncio.Task
- **Webhook** — основной путь (99% случаев)
- **Polling task** — страховка от потери webhook. Запускается в `on_call()` вместо `_delayed_redraw`. Каждые 30с:
  1. Проверяет Redis — webhook мог прийти
  2. Если Redis пуст → проверяет pull API (`POST /api/history/get`)
  3. Если звонок завершён → записывает результат в Redis → `bg.update()`
- **Без таймаута** — Unitalk всегда завершает звонок, polling найдёт результат
- При рестарте бота: webhook-сервер поднимается вместе с ботом, dialog_data в Redis (RedisStorage) — карточка и кнопки работают. Polling task теряется, но webhook покрывает.
### 3. Убран MANUAL state
Ручные кнопки reached/not_reached убраны. Результат всегда приходит автоматически (webhook или polling).
### 4. Перезвон
- BUSY/NO_ANSWER/CANCEL → кнопка "Перезвонить" (макс 2 раза, `retry_count < 2`)
- Неизвестный статус → без перезвона
- ANSWER → без перезвона
### 5. time.monotonic() → time.time()
`call_initiated_at` использует `time.time()` — переживает рестарт.
## Маппинг статусов
| Unitalk state | Карточка | Кнопки | Иконка batch |
|---|---|---|---|
| ANSWER | Дозвонилась (N сек) | К списку | ✅ |
| BUSY | Абонент занят, перезвоните | Перезвонить + К списку | ✅ |
| NO_ANSWER | Абонент не ответил | Перезвонить + К списку | 📵 |
| CANCEL | Звонок прервался | Перезвонить + К списку | 📵 |
| Неизвестный | Не дозвонилась | К списку | 📵 |
## Состояния карточки
- **INITIAL** — "Позвонить" + "К списку"
- **CALLING** — "Звонок идёт...", кнопок нет
- **DONE_REACHED** — "Дозвонилась (N сек)" + "К списку"
- **DONE_RETRY** — текст по unitalk_state + "Перезвонить" (если retry_count < 2) + "К списку"
- **DONE_UNKNOWN** — "Не дозвонилась" + "К списку"
## Данные
### BatchEntry (TypedDict)
- `contact_id: int`
- `unitalk_state: str | None` (заменяет `call_state`)
- `seconds_talk: NotRequired[int]`
- `call_initiated_at: NotRequired[float]` — `time.time()`
- `retry_count: NotRequired[int]` — default 0
### CallResult (frozen dataclass)
- `unitalk_state: str` (заменяет `call_state`)
- `seconds_talk: int`
## Redis flow
1. Webhook → `store_result(unitalk_state=...)` → Redis hash
2. Getter → `consume_results()` → читает и удаляет из Redis → сохраняет в BatchEntry (dialog_data)
3. BatchEntry живёт в dialog_data всю сессию
