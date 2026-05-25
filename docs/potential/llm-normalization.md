# LLM-нормализация — Phase S50 (CLI)

Менеджер пишет текст → Claude CLI нормализует интерактивно → менеджер проверяет и подтверждает → перевод → сохранение. 21 flow используют этот механизм.

## 1. Архитектура

**До S50:** одноразовый API вызов `ClaudeSonnet46LLMNormalizer` → JSON ответ сразу в БД. Менеджер не видел и не проверял результат.

**После S50:** интерактивная Claude CLI сессия. Менеджер видит результат в чате, может попросить исправить, подтверждает словом. Перевод на узбекский — тихий запрос без стриминга.

### Ключевые компоненты
- `libs/flows/text_input_cli.py` — `start_cli_normalization()` + `handle_llm_review()` + `CliSaveContext`
- `libs/services/claude_process_manager.py` — subprocess lifecycle (shared with QA assistant)
- `potential/providers/normalizer.py` — `NormalizerProcessManager` (Dishka APP scope)
- `potential-normalizer/` — Claude CLI project с CLAUDE.md + rules (создаётся `scripts/setup_potential_normalizer.sh`)

### Удалено в S50
- `potential/services/llm_normalizer.py` — API нормализатор
- `potential/providers/llm_normalizer.py` — DI для API
- `potential/models/llm.py` — `NormalizedResult` (заменён на `CliSaveContext`)
- `libs/config.py: anthropic_api_key` — API ключ больше не нужен
- Finale sub-card (handlers/finale/) — мёртвый код, кнопка не рендерилась

## 2. UX — полный флоу

### 2.1 Основной (18 flows с календарём)
```
Менеджер нажимает действие → ВЕРХНЕЕ: промпт "Введите текст"
Менеджер пишет → анимация ожидания (фразы с точками, каждые 0.5с)
→ Claude стримит текст через sendMessageDraft + "**Подтверждаешь?**"
Менеджер: "да" → анимация ожидания → тихий перевод → НИЖНЕЕ: календарь
Менеджер выбирает дату → переписка удаляется → карточка
```

### 2.2 Да/Нет (archive, return)
```
Менеджер нажимает [✏️ Своя] → промпт → Claude → подтверждение
→ НИЖНЕЕ: [✅ Да] [❌ Нет]
```

### 2.3 Прямое сохранение (coke_extend)
```
Менеджер пишет → Claude → подтверждение
→ переписка удаляется → карточка обновляется
```

### 2.4 Правки
Менеджер пишет правку вместо подтверждения → Claude переписывает → снова "**Подтверждаешь?**" Цикл до подтверждения.
Claude НИКОГДА не добавляет метакомментарии ("Прошу прощения", "Готово", "Принято") — только нормализованный текст.

### 2.5 Перевод
Claude пишет на языке менеджера (определяет автоматически). Перевод — тихий запрос к тому же CLI.
Промпт перевода: `TRANSLATE TO UZBEK LATIN. Output ONLY the translation:`.
Во время перевода — FSM state `NormalizerLockSG.waiting_translation`, сообщения блокируются с `⏳ Подождите, идёт обработка`.

### 2.6 Анимация ожидания
Пока Claude думает, бот показывает через `sendMessageDraft` вращающиеся фразы с точками (`.` `..` `...`), каждые 0.5 секунды. Фразы берутся из `libs/templates/waiting_phrases.py`. При начале стриминга анимация отменяется.

## 3. Подтверждение

### 3.1 Допустимые слова
`да`, `подтверждаю`, `подходит`, `ок`, `ok`, `ha`, `yes` (case-insensitive).

### 3.2 Многословные комбинации
`да подходит`, `ок да`, `yes ok` — все слова должны быть из списка. `да переделай` — NOT confirmation (переделай не в списке).

### 3.3 Всё остальное
Любое сообщение, не состоящее целиком из слов-подтверждений — отправляется в Claude как правка.

## 4. FSM

Каждый flow имеет 3 состояния:
- `waiting_input` — менеджер вводит текст
- `waiting_llm_review` — Claude ответил, ждём подтверждения/правки
- `waiting_date` / `waiting_end_date` / etc. — календарь

FSM data в Redis переживает рестарт:
- `cli_msg_ids` — id сообщений для удаления
- `last_normalized_text` — последний ответ Claude
- `original_text` — исходный ввод менеджера
- `event_context` — контекст действия
- `correction_count` — количество правок
- `cli_start_time` — начало нормализации

### Рестарт бота
Менеджер в `waiting_llm_review`, Claude CLI мёртв:
- "да" → берём `last_normalized_text` из Redis → перевод → продолжаем
- правка → новый CLI → контекст "Предыдущий текст: {last}. Менеджер просит: {правка}"

## 5. Merge mode (verdict_treatment_flow)

Если лечение ACTIVE и `full_ru` не пустой — Claude получает:
```
ДЕЙСТВИЕ: дополнение лечения
ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_full_ru}
НОВЫЙ ВВОД: {raw_text}
```

## 6. Логирование

| Событие | Когда | Данные |
|---|---|---|
| `normalizer_input_received` | менеджер написал текст | `tid`, `contact_id`, `event_context`, `raw_text` |
| `normalizer_claude_response` | Claude ответил | `tid`, `contact_id`, `response_text`, `is_clarification` |
| `normalizer_correction` | правка (не подтверждение) | `tid`, `contact_id`, `correction_text` |
| `normalizer_confirmed` | подтверждение | `tid`, `contact_id`, `final_ru`, `final_uz`, `correction_count`, `duration_sec` |
| `normalizer_cancelled` | отмена | `tid`, `contact_id`, `correction_count` |

## 7. Все 21 flow

### Календарь (18)
| Трек | Файл | event_context |
|---|---|---|
| A | `period_cancel_flow` | причина отмены ожидания месячных |
| A | `period_reschedule_flow` | причина переноса месячных |
| A | `coke_stop_flow` | причина прекращения курса коков |
| B | `verdict_treatment_flow` | лечение по результатам анализов |
| B | `verdict_rejected_flow` | причина отказа врача |
| B | `treatment_prolong_flow` | изменение лечения |
| B | `treatment_cancel_flow` | причина отмены лечения |
| B | `analyses_reschedule_flow` | причина переноса анализов |
| B | `analyses_cancel_flow` | причина неявки на анализы |
| B | `analyses_result_reschedule_flow` | причина переноса повторных анализов |
| B | `donor_verdict_rejected_flow` | причина отказа 2-го врача |
| C | `other_text_flow` | что мешает пройти программу |
| C | `other_cancel_flow` | причина отмены Другое |
| C | `other_reschedule_picker` | причина переноса Другое |
| D | `dif_reschedule_flow` | причина переноса ДИФ |
| D | `dif_skip_flow` | причина отмены ДИФ |
| D | `flight_reschedule_flow` | причина переноса вылета |
| D | `not_flown_flow` | причина отмены вылета |

### Да/Нет (2)
| Трек | Файл | event_context |
|---|---|---|
| Terminal | `archive_flow` (✏️ Своя) | причина архивации |
| Terminal | `return_flow` (✏️ Своя) | причина возврата в обзвон |

### Прямое сохранение (1)
| Трек | Файл | event_context |
|---|---|---|
| A | `coke_extend_flow` | причина продления коков |

## 8. Normalizer project

`potential-normalizer/` — Claude CLI project. Создаётся `scripts/setup_potential_normalizer.sh`. Источники правил в `docs/potential/potential-normalizer-*.md`.

Claude CLI instance per-manager (keyed by telegram_id). Memory ~100-200MB per process.

## 9. Payload в events

В `candidate_events.payload` (JSONB) сохраняются:
- `full_ru`, `full_uz` — нормализованный текст
- `original_lang` — язык ввода менеджера
- `normalized_by_llm: true`

Поля `short_ru`/`short_uz` по-прежнему используются для строки на карточке.
