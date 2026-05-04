> ⚠️ **OUTDATED — pending S14–S18 rewrite (session 2026-05-04).**
>
> This spec describes pre-S14 behavior and is **NOT a source of truth for the upcoming card/list/flow overhaul**. The authoritative design lives in:
> - `docs/plans/2026-05-02-phase-s14-design.md` §7.7 — 16 правил (header, track-lines, icons, finalization paths, sub-card layout)
> - `docs/plans/2026-05-02-phase-s15-design.md` — donor verdict (sur+donor program, 2-й врач)
> - `docs/plans/2026-05-04-phase-s16-design.md` — ДИФ + Финал (Track D)
> - `docs/plans/2026-05-04-phase-s17-design.md` — preconfirm UX (архив + обзвон)
> - `docs/plans/2026-05-04-phase-s18-design.md` — list view overhaul
> - `.claude/rules/development-plan.md` Phase entries — high-level pointers + 22 numbered rules
>
> This file is updated AFTER each phase implementation per `.claude/rules/development-plan.md §1.1`. Until then — read the design docs, not this file.

---

# LLM-нормализация (Phase S13)

LLM сжимает длинный ввод trainee в **2 формы** + переводит на 2 языка → 4 поля. Используется когда trainee описывает причину / диагноз / ситуацию.

**Phase S13 (2026-05-02) — sub-scope F применено:** payload-схема событий теперь содержит ТОЛЬКО канонические `short_ru/short_uz/full_ru/full_uz` (legacy `reason_*`/`description_*`/`doctor_note_*`/`doctor_reason_*`/`added_description_*` ключи удалены из всех 6 service-write точек; нет fallback-цепочки в read-сайтах — pre-S12 событий в БД нет). Protocol-параметры в `services/protocols.py` переименованы на `short_*` для всех 12 LLM-bearing methods. `@deprecated` `NormalizedResult.reason_ru`/`reason_uz` properties + `SaveContext.reason_ru`/`reason_uz` aliases удалены. **Phase S13 sub-scope D:** LLM-сбои классифицируются на 3 категории (`transient` / `system` / `content`) → один из 3 banner-баннеров на UI (🔴/🚫/⚠️). Событие НЕ пишется при сбое; trainee повторно вводит. `NormalizedResult.error_category: Literal["transient","system","content"] | None`. Refusal от Claude → `content` (re-phrasing might help) — было `system` в S12 (PM-S13-7).

Связанные документы:
- `docs/potential/main-card.md` — где показывается сжатый текст и развёртка
- `docs/potential/architecture.md` §14 — DI и Protocol для LLMNormalizer

---

## 1. Зачем

Текущий S11 промпт LLM возвращает **2 поля** (`short_ru` / `short_uz`) — короткое описание ≤20 chars. Этого достаточно для строки в списке, но для главной карточки нужен **полный отредактированный текст** для развёртки `Подробнее... ▾`.

Phase S12 расширяет LLM до **4 полей**: коротких + полных, на двух языках.

## 2. Что LLM возвращает (4 поля)

```python
@dataclass(frozen=True, slots=True)
class NormalizedResult:
    short_ru: str  # ≤20 chars, для строки на карточке (в «кавычках»)
    short_uz: str  # ≤20 chars
    full_ru: str   # 1–3 предложения, отредактированный полный смысл
    full_uz: str   # 1–3 предложения
    normalized_by_llm: bool
    llm_failed: bool
```

### Пример

Trainee пишет (длинно, разговорно):
```
муж взял кредит на машину, нужно дождаться когда
закроем платёжи в банке прежде чем начинать программу
```

LLM возвращает:
```json
{
  "short_ru": "Кредит закрыть",
  "short_uz": "Kredit yopish",
  "full_ru": "Муж взял кредит на машину. Ждём, пока закроют платежи в банке, перед программой.",
  "full_uz": "Eri mashinaga kredit oldi. Bank to'lovlari yopilguncha dasturni boshlolmaymiz."
}
```

## 3. Где сохраняются

В `candidate_events.payload` (JSONB) добавлены 4 поля для всех 12 LLM-флоу:
- `short_ru`, `short_uz` — для строки на карточке
- `full_ru`, `full_uz` — для развёртки `Подробнее... ▾`
- `original_lang` — язык ввода trainee (RU / UZ)

Старые поля (`description_ru` / `addition_ru` / `reason_ru` и т.д.) — **остаются для обратной совместимости** в первый период после деплоя; новые сохранения пишут в обе пары полей. Через 1-2 недели после успешного деплоя — миграция на единые `short_*` / `full_*`.

**Старые записи без `full_*`** — рендерятся **без блока `Подробнее... ▾`** (graceful fallback).

## 4. Какая модель

**Claude Sonnet 4.6** — model alias `claude-sonnet-4-6` (текущий рекомендуемый Sonnet, без date suffix). Замена `GeminiLLMNormalizer` на `ClaudeSonnet46LLMNormalizer`.

Альтернатива для cost-sensitive: `claude-haiku-4-5` (дешевле, $1/$5 vs $3/$15 per 1M токенов). Для нормализации ≤500 char это допустимо. Решение по модели — на этапе UAT после теста качества.

Через `LLMNormalizer` Protocol — концепция S3 LLM провайдера остаётся, меняется только реализация:
```python
@runtime_checkable
class LLMNormalizer(Protocol):
    async def normalize(
        self,
        text: str,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult: ...
```

### Anthropic Python SDK (`anthropic`)

Установка: `pip install anthropic`. Добавить в `pyproject.toml` `anthropic>=0.40.0`.

**Используем `client.messages.parse()` с Pydantic BaseModel** — нативная типизированная нормализация без ручного `json.loads()`:

```python
from pydantic import BaseModel
from anthropic import AsyncAnthropic
from typing import Literal

class NormalizedResult(BaseModel):
    """Результат LLM-нормализации, схема для structured output."""
    short_ru: str
    short_uz: str
    full_ru: str
    full_uz: str

class ClaudeSonnet46LLMNormalizer:
    """LLM-нормализатор на Claude Sonnet 4.6 через official Anthropic SDK."""

    __slots__ = ("_client", "_semaphore")

    def __init__(self, api_key: str) -> None:
        self._client = AsyncAnthropic(api_key=api_key)
        self._semaphore = asyncio.Semaphore(5)  # rate limit guard

    async def normalize(
        self,
        text: str,
        source_lang: Literal["ru", "uz"],
        event_context: str,
    ) -> NormalizedResult:
        async with self._semaphore:
            response = await self._client.messages.parse(
                model="claude-sonnet-4-6",
                max_tokens=1024,
                system=[{
                    "type": "text",
                    "text": _build_system_prompt(event_context),
                    "cache_control": {"type": "ephemeral"},  # prompt caching
                }],
                messages=[{
                    "role": "user",
                    "content": f"Источник: {source_lang}\n\n{text}",
                }],
                output_format=NormalizedResult,
            )
            result = response.parsed_output

            # Hard constraints (post-LLM Python clamps)
            return NormalizedResult(
                short_ru=result.short_ru.rstrip()[:20],
                short_uz=result.short_uz.rstrip()[:20],
                full_ru=result.full_ru.rstrip()[:500],
                full_uz=(result.full_uz or result.full_ru).rstrip()[:500],
            )
```

### Что даёт SDK (важное для S12)

1. **Pydantic structured output через `messages.parse()`** — SDK сам валидирует ответ против schema. Никакого `json.loads()` + ручной валидации.
2. **Prompt caching** через `cache_control={"type": "ephemeral"}` на system prompt — system prompt длиной ≥1024 токенов кешируется на 5 минут, чтение ~10% цены. Для S12 это даст экономию 80-90% на токенах системного промпта (он одинаковый для всех 12 LLM-флоу).
3. **Авто-retry 429/5xx** — SDK ретраит exp backoff (default `max_retries=2`). **stamina не нужна** — SDK уже умеет.
4. **Typed exceptions** — `anthropic.RateLimitError` / `anthropic.APIStatusError` / `anthropic.AuthenticationError` — `isinstance()` вместо string-matching.
5. **AsyncAnthropic + aiohttp backend** для высокой concurrency. Опционально: `pip install anthropic[aiohttp]`.
6. **Refusal handling** — `stop_reason="refusal"` поднимается SDK-исключением (для отказа модели по safety reasons; для нашего use case unlikely).

### DI в `potential/providers/llm_normalizer.py`

```python
@provide(scope=Scope.APP)
def normalizer(self, settings: Settings) -> AnyOf[LLMNormalizer, ClaudeSonnet46LLMNormalizer]:
    if not settings.anthropic_api_key:
        raise ValueError("ANTHROPIC_API_KEY not set")
    return ClaudeSonnet46LLMNormalizer(api_key=settings.anthropic_api_key)
```

`Settings` (libs/config.py) добавить:
```python
anthropic_api_key: str = ""
```

## 5. Промпт для LLM

```
Ты помогаешь медицинскому менеджеру коротко описать причину/диагноз/ситуацию пациентки.

Trainee написала (на языке {source_lang}):
{text}

Верни JSON с 4 полями:
- short_ru: короткое (≤20 символов) описание на русском, в существительной форме (например "Кредит закрыть", "Хламидиоз", "Не отвечает"). Без эмодзи, без знаков препинания в конце.
- short_uz: то же на узбекском
- full_ru: отредактированная грамотная версия полного смысла на русском, 1-3 предложения. Сохрани все важные детали но убери разговорный мусор.
- full_uz: то же на узбекском

Контекст: {event_context}

Где event_context = "почему девушка не пришла на анализы" / "что лечат" / "почему передумала идти в программу" / etc.
```

**Hard constraints (post-LLM на стороне Python):**
- `len(short_ru) ≤ 20`, `len(short_uz) ≤ 20` (truncate с `…` если длиннее, лог `llm_short_overflow`)
- `len(full_ru) ≤ 500`, `len(full_uz) ≤ 500` (truncate с `…`)
- `rstrip()` всех 4 полей

## 6. Промпты в боте (что видит trainee)

### 6.1 LLM text input

Везде где нужен текст-описание (12 флоу):
```
«Введите текст…»

[← Отмена]
```

Жирное в кавычках через `<b>«Введите текст…»</b>`. Placeholder в инпуте Telegram — тот же текст серым курсивом.

### 6.2 DatePicker

Везде где нужна дата (7 флоу + compound second step):
```
«Выбери дату»

[← Отмена]

[ календарь aiogram_calendar ]
```

## 7. One-step save (без confirm экрана)

trainee пишет → бот **сразу** сейвит результат → карточка обновляется. **Никакого confirm экрана** между вводом и сейвом.

```
ШАГ 1: trainee жмёт действие (Не пришла / Назначить / Отменить / etc.)
       ↓
ШАГ 2: бот меняет сообщение на:
       «Введите текст…»
       [← Отмена]
       ↓
ШАГ 3: trainee пишет, отправляет
       ↓ (бот незаметно вызывает LLM)
       ↓
ШАГ 4: карточка обновлена с новым состоянием трека
```

**Без редактирования.** После сейва событие зафиксировано — поправить нельзя.

## 8. Compound flow (текст + дата)

3 действия требуют и описание, и дату окончания:

| Действие | Шаг 1 | Шаг 2 |
|---|---|---|
| Назначить лечение | `«Введите текст…»` | `«Выбери дату»` (конец курса) |
| Назначить «Другое» | `«Введите текст…»` | `«Выбери дату»` (когда вернётся) |
| Продлить лечение → `[📝 Уточнить]` | `«Введите текст…»` | `«Выбери дату»` (новая дата) |

Сначала текст → LLM → потом дата → save обоих в одном событии.

## 9. Продление лечения — выбор пути

После тапа `[📅 Продлить]` в саб-карте лечения:
```
[📅 Только дату]    [📝 Уточнить]
[← Отмена]
```

- **`[📅 Только дату]`** — просто DatePicker → save (LLM не вызывается, описание в `treatment_prolong` event берётся из последнего `treatment_set`)
- **`[📝 Уточнить]`** — text input + LLM → DatePicker → save (в payload новое описание + новая дата)

## 10. Все 12 LLM-флоу

| # | Событие | Промпт-контекст | Шаги |
|---|---|---|---|
| 1 | `treatment_set` | «что лечат» | text + date |
| 2 | `treatment_prolong` (с `[📝 Уточнить]`) | «что добавилось в лечении» | text + date |
| 3 | `other_set` | «какая житейская ситуация мешает идти в программу» | text + date |
| 4 | `period_cancelled` | «почему отменили ждать месячные» | text |
| 5 | `coke_stopped` | «почему перестала пить коки» | text |
| 6 | `analysis_no_show` | «почему не пришла на анализы» | text |
| 7 | `treatment_not_completed` | «почему не лечилась / не вылечилась» | text |
| 8 | `other_cancelled` | «почему отменили "Другое"» | text |
| 9 | `contact_rejected` | «медицинский диагноз / причина отказа врача» | text |
| 10 | `not_joined_program` | «почему не пошла в программу» | text |
| 11 | `archive_set` | «причина архивации» | text |
| 12 | `returned_to_queue` | «причина возврата в обзвон» | text |

Все 12 используют **один и тот же** UX:
- Один промпт `«Введите текст…»`
- LLM → 4 поля
- One-step save (без confirm)

## 11. Где результат отображается

### 11.1 На карточке (короткое)

```
> 🤒 «Хламидиоз»
> ещё 14 дней — до 12 мая
> Подробнее... ▾
```

`«Хламидиоз»` — это `short_ru` (или `short_uz` по `_lang_var`).

### 11.2 Развёртка (полное)

После тапа `Подробнее... ▾`:
```
> 🤒 «Хламидиоз»
> ещё 14 дней — до 12 мая
> Антибиотики азитромицин +
> доксициклин, 14 дней.
> Контроль через 2 недели.
> Назначено: 21 апреля
> Контроль: 12 мая
```

Полный `full_ru` (или `full_uz`) + дата создания / окончания.

## 12. Локализация

LLM возвращает **обе языковые версии** (RU + UZ) — рендер выбирает по `_lang_var.get()`.

Если trainee пишет на русском, LLM знает источник (`source_lang="ru"`), но возвращает обе версии.

Если LLM возвращает пустой `full_uz` (модель отказалась переводить) — fallback `full_uz = full_ru` + лог `llm_translation_failed`.

## 13. Error handling

- **LLM API down** — `llm_failed=True`, бот падает в graceful fallback: использует только `text` trainee как-есть в `short_ru` (truncate до 20) + `full_ru` (truncate до 500). `short_uz`/`full_uz` = пустые → fallback на RU.
- **Validation error** (некорректный JSON, пустые поля) — то же самое.
- **stamina retry** — для transient ошибок (network timeout) — 3 попытки с экспоненциальным backoff.
- **rate limit** — `asyncio.Semaphore(5)` ограничивает concurrent LLM calls.

## 14. Тесты

- **Unit:** `ClaudeSonnet46LLMNormalizer` mock через `respx` (HTTP mock). Возвращает каждое из 4 полей корректно.
- **Property:** Hypothesis — длинные/короткие/пустые входы trainee → assert `len(short_ru) ≤ 20` и `len(full_ru) ≤ 500`.
- **E2E:** scenario test — trainee пишет длинно → бот сейвит → карточка показывает короткое + Подробнее.

## 15. Что НЕ меняется

- `LLMNormalizer` Protocol — тот же
- Способ вызова из save-сервисов (`PeriodService.action_cancelled` и т.д.)
- Локализация UI (`libs/i18n._t(ru, uz)`)
- DI scope (`APP scope` для LLMNormalizer)


## 16. Status

**Phase S12 partial (T1-T7, 2026-04-30):**
- ✅ Provider swap: `ClaudeSonnet46LLMNormalizer` replaces `GeminiLLMNormalizer` (Anthropic SDK, prompt caching, 4-field structured output)
- ✅ `NormalizedResult` migrated to Pydantic BaseModel(frozen=True) with 4 fields
- ✅ 10 service Protocols + 6 service implementations accept additive `full_ru`/`full_uz` kwargs and write 4 new payload keys
- ✅ Settings gain `anthropic_api_key`; `.env.test` + `.env.example` updated
- ⏳ Pending T8-T34: one-step save (FSM state collapse), drill-down keyboard, blockquote main-card render, 12-consumer migration, drift-locks, E2E rewrites, manual UAT

