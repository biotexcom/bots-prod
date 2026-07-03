# Конвейер-1а · Фундамент «зрение + захват + хранилище» — design

> Дата: 2026-07-03 · Статус: DESIGN (в работе) · Фаза: Конвейер-1 (Анализы), подфаза **1а**.
> Опирается на фундамент `2026-07-02-conduit-0-foundation-design.md` (§7 зрение, §9 данные,
> §10 захват/хранилище, §13 DRY, §17 build-map) — он источник правды для сквозных решений;
> здесь — только детализация 1а. Поведение экранов менеджера НЕ трогаем (это 1в/1г).

## 0. Декомпозиция Конвейера-1 (согласовано с владельцем 2026-07-03)
Build-map Конвейера-1 (фундамент §17) — ~9 потоков, монолитный дизайн запрещён (`dev-design` §9).
Режем на 4 подфазы, каждая — полный цикл Design→Plan→Execute→Post-work:
- **1а · Фундамент «зрение+захват+хранилище»** — ЭТА подфаза. Невидима менеджеру: `files`+тотальный
  захват, GCS-адаптер, `llm_usage`, Gemini-адаптер за `read_file` (+ вынос video/dedup в
  `libs/`). Валидируется спайком + тестами + на LAB против существующего lab-интейка и harvest-корпуса.
- **1б · Мозг менеджера** — разнос `call_bot.managers` → `staff`/`lab_partners`/`doctor_partners`/
  `nurses`(+M2M) + реестр партнёров; унификация 2 нормализаторов на `SurfaceConfig`; `conductor.md`;
  surface `MANAGER_ANALYSES`; тонкий `manager-operator`. (`managers`-разнос вынесен СЮДА, а не в 1а: он
  нужен ровно там, где читаются имена/маршрутизация; в 1а зависимости на него нет — держим блэст-радиус.)
- **1в · Продюсер (отправка в лабу)** — переписать 🧪-продюсер (D1–D4): паспорт-зрение, идентификация
  A/B, dispatch; порты `libs/lab_link` (первый реальный кросс-проектный вызов); инструменты
  `send_to_lab`/`link_by_passport`/`set_switch_program`. (`lab_link` вынесен СЮДА: в 1а/1б ни один app не
  зовёт другой — пустой порт-пакет раньше = YAGNI.)
- **1г · Приём + Q&A + анализ-данные** — lab-события→фолд, отклонения/цвета/💬-бейдж, композер §5,
  `deliver_to_topic`; схема анализ-данных §9А(в) (`Slot.parameters` + FHIR-поля).
- golden-set / `reason_code` — вшиваем в Post-work каждой подфазы, отдельной подфазой НЕ делаем.

Остальные большие фазы конвейера (2 Врач · 3 Лечение · 4 Другое) дробим, когда дойдём (≈2–3/2–3/1–2
подфаз). Порядок величины по конвейеру: 4 большие / ≈10 подфаз + 2 отдельных ROADMAP-проекта после.

---

## 1. Проблема
**Контекст.** Фундамент решил: зрение переносим Opus→Gemini (дешевле, нативное видео, разгрузка
$200-пула), а весь входящий контент сохраняем ТОТАЛЬНО и безусловно (для аналитики и будущего
«ИИ-вердикта»). Сейчас зрение — Opus-vision через `read_file`→`DocumentReaderService` (читает файл
С ДИСКА по пути в промпте: lab-интейк качает файл в scratch и пишет операторy «файл прибыл в {scratch},
прочитай read_file»). Никакого слоя захвата / реестра файлов / хранилища / учёта LLM-расхода НЕТ (grep
подтвердил: 0 строк `files`/`llm_usage`/`drive`/`content_hash`). 1а строит этот невидимый фундамент.

**Спайк (2026-07-03, реальные harvest-файлы, dev-проект `biotexcom-ai`) — де-рискнул ставку §7:**
- `models.list()` подтвердил оба ID: `gemini-3.1-pro-preview` (документы) и `gemini-3.5-flash` (видео).
- 3 PDF-анализа (pro+flash): оба верно читают тип/лабу/ФИО/значение; **мед-контент ПРОШЁЛ**
  (`finish=STOP`, никакого SAFETY-блока — ключевой открытый риск §18 снят). flash в ~5× быстрее
  (1.5с vs 8.7с), но болтливее (markdown/преамбулы); pro строже к формату.
- 1 УЗИ-клип 6 МБ (flash, нативно): `is_ultrasound=true`, регион=почки, таймкоды, оверлей-замеры,
  дата, даже русский UI-текст; верно «письменного заключения в видео нет».
- Оговорки (добить в 1а Execute-валидации): три PDF оказались «группа крови» (одно значение) — глубокую
  многострочную панель (CBC/гормоны+нормы) ещё не гоняли; клип был короткий одно-регионный — длинное
  8–14-мин мульти-органное видео (ДОМИНИРУЮЩИЙ кейс, нужен `gs://`) не покрыто. Скрипт: `others/gemini_spike.py`.

**Decision drivers (критерии):**
1. **Соответствие фундаменту** — §7 (Gemini+фолбэк на Opus), §10 (захват=код, не MCP; `files`-таблица не
   JSONB; GCS-хранилище; dedup по `content_hash`), §9 (`llm_usage` 100%), hexagonal-порты (шов = Protocol).
2. **Блэст-радиус / обратная совместимость** — 1а меняет БЭКЕНД зрения существующего lab-интейка;
   контракт `read_file` и все вызыватели НЕ должны меняться; миграции аддитивны (database.md #19).
3. **Тестируемость без реального Gemini/GCS** — адаптеры за портом → в тестах подменяются (`AsyncMock`),
   реальный внешний вызов не спавнится (testing.md #25).
4. **Бюджет** — read-once + dedup по хэшу; Gemini на отдельном GCP-счёте; учёт 100% в `llm_usage`.
5. **dev/prod-разделение** — Gemini-проект, GCS-бакет — по `.env`/`.env.test`; dev-parity (те же
   кодовые пути, различаются только внешние ресурсы; фундамент §10).
6. **DRY / раскладка на рост** — общее зрение/захват/хранилище в `libs/` (≥2 проекта: lab+potential+
   doctor); добавить партнёра/провайдера = новый адаптер за портом, ядро не трогаем.

**Success criteria.**
- Каждый входящий файл (в lab-интейке сегодня; в manager/doctor — по мере фаз) БЕЗУСЛОВНО оседает строкой
  `files` (telegram_file_id + gs_uri + content_hash + mime + size + категория), даже при сбое модели.
- `read_file` возвращает те же `DocumentFacts`, но читает через Gemini; пустой/SAFETY/ошибка → ретрай →
  фолбэк на Opus-vision → dead-letter+топик+`unreadable` (никогда молчаливого пустого успеха).
- Каждый Gemini- и Claude-вызов зрения пишет строку `llm_usage` (провайдер, surface, contact_id, токены,
  стоимость).
- Все внешние вызовы за портами → suite зелёный без реального Gemini/GCS; на LAB — реальный прогон по
  harvest-корпусу (verbose-трейс §16).

**Out of scope (в 1а):** любой экран/кнопка менеджера; разнос `managers` (→1б); `lab_link` порты (→1в);
слоттинг/`record_analysis`/FHIR-поля анализов (→1г); паспорт-зрение как отдельный поток (→1в — использует
готовый `read_file`); «обезличить контакт» шов (позже); векторный поиск/эмбеддинги (будущий «ИИ-вердикт»).

## 2. Решение

**2.1. Архитектура зрения — порт `VisionReader` + 2 адаптера (hexagonal, фундамент «порты»).**
`DocumentReaderService.read()` сохраняет контракт (in: файл-хэндл+промпт, out: `DocumentFacts`), но
внутри зовёт порт `VisionReader`. Два адаптера: `GeminiVisionReader` (первичный) и `ClaudeVisionReader`
(фолбэк = сегодняшний Opus-путь). Порт нужен В ЛЮБОМ случае — иначе §7-фолбэк «пусто/SAFETY→Opus» некуда
повесить.

| Критерий (вес) | (a) порт+2 адаптера | (b) if/else внутри сервиса | (c) Gemini как Surface |
|---|---|---|---|
| §7-фолбэк на Opus (30) | 5 — естественно | 3 — руками | 2 — Surface≠Gemini-процесс |
| Тестируемость (25) | 5 | 3 | 2 |
| Соответствие фундаменту-портам (20) | 5 | 2 | 3 |
| Блэст-радиус (15) | 5 — вызыватели не трогаем | 4 | 2 — ломает SurfaceConfig-модель |
| DRY/рост (10) | 5 | 3 | 3 |
| **Σ** | **500** | **295** | **235** |
(c) вообще не подходит: Gemini — HTTP-SDK, не Claude-subprocess, в `SurfaceConfig`/`ClaudeProcessManager`
не ложится. **Выбран (a).**

**2.2. Файл-хэндл (§7↔§10 шов) — читаем из GCS-архива по `gs://`.** Сегодня файл доходит до зрения
путём-на-диске в тексте промпта (Claude-CLI читает с диска). Gemini путь читать не может — нужны БАЙТЫ /
`gs://`. Т.к. хранилище = GCS (§2.3, ПЕРЕСМОТР Drive→GCS 2026-07-03), захват уже кладёт файл в GCS → у нас
СРАЗУ есть `gs://`-URI. `read()` получает `FileRef(gs_uri, local_path, mime, size, file_id)`.
`GeminiVisionReader` читает **`types.Part.from_uri(file_uri="gs://…", mime_type=...)`** — **единообразно для
ВСЕХ файлов** (PDF/фото/видео, любой размер). **context7-verified: на Vertex Files API (`client.files.
upload`) НЕТ — это путь Gemini Developer API; Vertex берёт `gs://`** (доки: ветка `if client.vertexai:
['gs://…']`). Это ЕЩЁ И УПРОЩАЕТ: файл уже в архиве → отдельной «пересадки»/inline-vs-gs://-развилки НЕТ,
крупное 1-ГБ УЗИ решается тем же путём. Приёмочное чтение — пока объект в Standard (§2.3) → бесплатно.
`ClaudeVisionReader`-фолбэк: качает объект из GCS в scratch → путь в промпт (Claude-CLI с диска); видео →
montage через вынесенный `frames.py`.

**2.3. Хранилище — порт `BlobStore` + `GcsStore` (GCS = архив И вход для Gemini) (§10; ПЕРЕСМОТР §18).**
**Drive ОТКЛОНЁН 2026-07-03:** политика Workspace-домена Biotexcom запрещает добавлять внешний сервис-аккаунт
участником Общего диска → SA туда не пускают. GCS такого барьера не имеет (это IAM проекта `biotexcom-ai`,
SA родной). Плюс Vertex читает `gs://` ПРЯМО из архива → один склад = и хранилище, и вход для ИИ (Drive
требовал бы отдельного stage). Стоимость с lifecycle ≈ $1–4/мес за ТБ (владелец подтвердил, ~$14/год/ТБ на
Archive) — приемлемо.
- Порт `BlobStore.put(data, *, key, mime) -> gs_uri` / `.open(gs_uri) -> bytes`. `GcsStore` —
  `google-cloud-storage`; клиент СИНХРОННЫЙ → все вызовы в `asyncio.to_thread` (async-python-patterns).
  Бакет — по env (`GCS_FILES_BUCKET`, prod/dev разные).
- **«Папка на девушку» = ПРЕФИКС ключа**, без таблиц и создания папок: `{env}/contact_{id}/{created_at}_
  {file_id}.ext`. contact_id=NULL (до привязки) → префикс `unassigned/`; «перенос» на привязке (1г) =
  copy+delete объекта. В Cloud Console префиксы видны как папки (для человека). Бот файл НЕ ищет по
  префиксу — берёт `gs_uri`/`file_id` из строки `files` (§4.4). Имя в 1а нейтральное; «умное» (орган/тип) —
  с Gemini-Flash-классификацией позже (в 1а `category='unclassified'`).
- **Lifecycle на бакете (владелец настраивает):** Standard → **Coldline** ≥90 дней → **Archive** ≥365 дней
  (файл читается ~раз на приёмке, дальше почти не трогается; ранних удалений нет → штраф min-duration
  неактуален). Приёмочное чтение — в Standard, бесплатно; редкие будущие чтения — копейки.
- Второй источник — Telegram `file_id` (в `files`), быстрый ре-фетч свежего без обращения к GCS.
- dev/prod РАЗДЕЛЕНЫ (свой бакет; dev-parity — те же кодовые пути).

**2.7. Конвенции проекта (владелец подтвердил как требование).** `provider`/`source`/`category` →
`StrEnum` в `libs/models/enums.py` (не свободный текст); `FileRef`/`FileRecord` → `@dataclass(frozen=True,
slots=True)`; safety-категории + mime-allowlist → `frozenset`/`tuple`; закрытые наборы → `Literal`/`type`;
структурный лог (`*_started`/`*_completed` + `flow_run_id`+`contact_id`+`provider`+токены, INFO —
logging.md); **каждая** ошибка зрения/GCS/credit → единый чокпоинт `log_claude_error` /
`logger.exception` → error-топик (error-handling.md §3 — чтобы владелец реагировал вовремя).

**2.4. Захват — код, безусловный, ДО и НЕЗАВИСИМО от модели (§10).** Сервис `FileCaptureService`: на
каждый входящий файл → скачать → `content_hash` → **строка `files` НА КАЖДОЕ вхождение** (тотальный
захват: одна девушка ≠ другая, даже с одинаковыми байтами — обе записи есть). Dedup — это НЕ «не
записывать», а: (а) блоб — content-addressed по хэшу (тот же хэш → тот же GCS-объект, не заливаем
повторно); (б) зрение — read-once (тот же хэш уже прочитан → переиспользуем факты, опция; можно отложить).
НЕ MCP-инструмент (модель могла бы забыть).
Интерпретация (подпись категории Gemini-Flash) — отдельный шаг, поверх; в 1а достаточно записать
`category='unclassified'` там, где ещё нет классификатора (полная авто-подпись — по мере фаз).

**2.5. Учёт LLM — таблица `llm_usage` + рекордер (§9).** Тонкий `LlmUsageRecorder.record(provider,
surface, contact_id, tokens_in, tokens_out, cost_usd, purpose)`; зовётся из `GeminiVisionReader` (usage
из `resp.usage_metadata`, стоимость по `PRICING` из `libs/llm/gemini/config.py`) и из Claude-пути (по
токенам движка). 100%.

**2.6. Раскладка пакетов (ПРЕДЛАГАЮ владельцу — подтвердить перед Execute):**
- `libs/vision/` — `reader.py` (порт `VisionReader` + `FileRef`), `gemini_reader.py`, `claude_reader.py`,
  `frames.py` (перенос `apps/lab/services/video_frames.py`). `DocumentReaderService` остаётся в
  `libs/llm/engine/document_reader.py`, но зависит от порта.
- `libs/storage/` — `blob.py` (порт `BlobStore`), `gcs.py` (`GcsStore`).
- `libs/files/` — `model.py` (`FileRecord`), `repo.py` (`FilesRepository`), `capture.py`
  (`FileCaptureService`).
- `libs/llm/usage.py` — `LlmUsageRecorder` + модель/репо строки `llm_usage` (рядом с gemini-клиентом).
- Миграции — НОВЫЙ namespace `db/migrations/conduit/` (общие конвейер-таблицы: `files`, `llm_usage`;
  позже партнёрские). `db/migrate.py` — зарегистрировать namespace (сверить в Plan, что раннер это берёт).
- Провайдеры Dishka — свои файлы в `libs/providers/` (порт+адаптер: `BlobStore`→`GcsStore`,
  `VisionReader`→`GeminiVisionReader` c фолбэком, `FilesRepository`, `LlmUsageRecorder`); APP-scope с
  `yield`; fail-loud на пустом конфиге (как gemini-клиент). Ноль правок в composition root
  (auto-discover) — DI-rule §6.
- Зависимости pyproject: `google-cloud-storage` (GCS). `google-genai` уже есть. Drive-библиотеки НЕ нужны.

## 3. Изменения — обзор (§3 completeness-gate — владелец согласовал 2026-07-03)
| № | Что меняется | Файлы (создать/тронуть) |
|---|---|---|
| 1 | Порт `VisionReader`+`FileRef` + рефактор `DocumentReaderService` на порт (контракт `read_file` не меняется) | `libs/vision/reader.py` (new); `libs/llm/engine/document_reader.py` |
| 2 | `GeminiVisionReader` — Gemini за портом (safety OFF×4, нейтральный промпт, `Part.from_uri(gs://…)` единообразно) | `libs/vision/gemini_reader.py` (new); переиспользует `libs/llm/gemini/client.py` |
| 3 | `ClaudeVisionReader` — сегодняшний Opus-путь как ФОЛБЭК + §7-логика «пусто/SAFETY→фолбэк→dead-letter» | `libs/vision/claude_reader.py` (new); `document_reader.py` |
| 4 | Вынос `video_frames.py`→`libs/vision/frames.py` (фолбэк-only) + ревайр video-ветки `lab_intake` через `read_file` (Gemini нативно; montage демотирован в `ClaudeVisionReader`) + репойнт 4 импортов | `libs/vision/frames.py`; `apps/lab/services/lab_intake_service.py` + 3 теста |
| 5 | Таблица `files` + `FileRecord`(frozen) + `FilesRepository`; `gs_uri`+`telegram_file_id`; `content_hash` НЕ unique (строка на вхождение) | `db/migrations/conduit/001_files.sql` (new); `libs/files/model.py`,`repo.py` (new) |
| 6 | Слой захвата `FileCaptureService` (скачать→хэш→строка `files`→`GcsStore.put`→`gs_uri`), код, безусловный | `libs/files/capture.py` (new) |
| 7 | Порт `BlobStore` + `GcsStore` (`google-cloud-storage`, `to_thread`, префикс-на-девушку); lifecycle на бакете (owner) | `libs/storage/blob.py`,`gcs.py` (new) |
| 8 | Таблица `llm_usage` + `LlmUsageRecorder` + вызовы из обоих путей зрения | `db/migrations/conduit/002_llm_usage.sql` (new); `libs/llm/usage.py` (new) |
| 9 | Enum'ы `LlmProvider`/`FileSource`/`FileCategory` (StrEnum) | `libs/models/enums.py` |
| 10 | Настройки+секреты: Gemini prod/dev (есть) + `GCS_FILES_BUCKET` (prod/dev) + namespace миграций; deps | `libs/core/config.py`; `db/migrate.py`; `pyproject.toml`; `.env`/`.env.test` |
| 11 | Провайдеры Dishka (порт→адаптер, APP-scope, yield, fail-loud) | `libs/providers/vision.py`,`storage.py`,`files.py`,`llm_usage.py` (new) |
| 12 | Знание-синк: system-spec `docs/system/libs/vision-capture.md` (draft@Design); Gemini нейтральный промпт (draft здесь) | `docs/system/libs/…` |

## 4. Детализация

### 4.1. Порт зрения + рефактор сервиса (изм. 1)
```python
# libs/vision/reader.py
@dataclass(frozen=True, slots=True)
class FileRef:
    gs_uri: str                 # gs://… — Gemini читает отсюда (файл уже в GCS-архиве)
    mime: str
    size: int
    local_path: Path | None = None  # scratch для Claude-фолбэка (качается из GCS)
    file_id: str | None = None      # telegram, для логов/echo/второй источник

class VisionReader(Protocol):
    async def read(self, *, ref: FileRef | None, prompt: str,
                   telegram_id: int, contact_id: int | None) -> DocumentFacts: ...
```
`DocumentReaderService` (в `libs/llm/engine/document_reader.py`) больше не держит `ClaudeProcessManager`
напрямую — принимает `primary: VisionReader` + `fallback: VisionReader`. `read()`:
1) `facts = await primary.read(...)`; 2) если `facts.doc_type=="unreadable"` ИЛИ пустой/SAFETY-сигнал →
`logger.warning("vision_fallback")` → `facts = await fallback.read(...)`; 3) если и фолбэк пуст →
`log_claude_error` (→ топик) + вернуть `unreadable` (dead-letter). `parse_document_reply` и защитный
JSON-парс — переиспользуются как есть. **ВНЕШНЯЯ схема `read_file` (мозг зовёт с `prompt`) не меняется**,
но внутри `_run`/`read()` теперь РЕЗОЛВИТ `FileRef` из захвата (по `file_id`, эхнутому мозгом, или по
последнему захваченному файлу этого `telegram_id`/`send`) — раньше файл читался с диска по пути в промпте.
Инвариант: захват (§4.4) отрабатывает НА ИНТЕЙКЕ, до чтения → `FileRef` резолвится. Вызыватели (`apps/lab/*`)
получают тот же `DocumentFacts`.

### 4.2. GeminiVisionReader (изм. 2)
- Клиент — `build_gemini_client(settings)` из `libs/llm/gemini/client.py` (переиспользуем; APP-scope).
- `contents=[types.Part.from_uri(file_uri=ref.gs_uri, mime_type=ref.mime), prompt]` — **единообразно для
  всех размеров** (файл уже в GCS-архиве; inline/порог-развилки НЕТ — упрощение против Drive-варианта).
- `safety_settings` = 4 категории **OFF** (спайк подтвердил, что OFF работает и мед-контент проходит).
- Нейтральный промпт (draft, §7 «извлечение, не диагноз») — единый для документов; для видео — ветка
  «это УЗИ? регион(ы)+таймкоды? оверлей?» (как в спайке). Финальный текст — dev-ai-brain в Execute.
- Ответ → `parse_document_reply` (тот же JSON-контракт). Пустой ответ / `finish_reason=SAFETY`/`RECITATION`
  → сигнал фолбэка (не `unreadable` сразу). Ошибка SDK (`errors.APIError`) → ретрайит SDK-клиент;
  исчерпание → `log_claude_error(classify_error(...))` (credit_limit/rate_limit/…) → сигнал фолбэка.
- После успеха → `LlmUsageRecorder.record(provider="gemini", surface, contact_id, usage…)`.

### 4.3. ClaudeVisionReader-фолбэк + вынос frames (изм. 3,4)
`ClaudeVisionReader` = извлечённый сегодняшний Opus-путь: обёртка над `ClaudeProcessManager`
(DOCUMENT_READER surface, `remember=False`), файл — путём в промпте (Claude-CLI читает с диска,
`ref.local_path`), видео → `frames.extract_montage` → фото-путь. Это ФОЛБЭК: первичное чтение видео —
Gemini НАТИВНО (без montage). Отсюда `lab_intake` video-ветка, сегодня зовущая `video_frames` НАПРЯМУЮ,
ревайрится: она вызывает `read_file` (routes Gemini-native), а montage живёт только внутри
`ClaudeVisionReader`-фолбэка. **Точную сегодняшнюю video-ветку `lab_intake_service.py` (montage-then-read
vs pass-through) сверить в Plan** — от неё зависит объём ревайра; логика самого `frames.py` = 0 изменений
(перенос). Перенос `video_frames.py`→`libs/vision/frames.py`: репойнт `lab_intake_service.py` + 3 тестов
(`test_video_frames.py`, `test_lab_intake_video.py`, `test_intake_flow.py`).

### 4.4. `files` + захват (изм. 5,6)
```sql
-- db/migrations/conduit/001_files.sql   (схема call_bot; namespace conduit)
CREATE TABLE IF NOT EXISTS call_bot.files (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contact_id       bigint REFERENCES call_bot.contacts(id) ON DELETE SET NULL,  -- nullable: файл до привязки
  category         text NOT NULL DEFAULT 'unclassified',
  telegram_file_id text,
  gs_uri           text,                    -- gs://bucket/{env}/contact_{id}/…
  content_hash     text NOT NULL,
  mime             text,
  size_bytes       bigint,
  source           text NOT NULL,           -- lab / manager / doctor / harvest
  created_at       timestamptz NOT NULL DEFAULT now(),
  created_by       bigint
);
CREATE INDEX IF NOT EXISTS idx_files_hash    ON call_bot.files (content_hash);  -- dedup-LOOKUP, НЕ unique
CREATE INDEX IF NOT EXISTS idx_files_contact ON call_bot.files (contact_id, created_at DESC);
```
**content_hash — НЕ unique** (иначе 2-я девушка с теми же байтами не запишется = потеря, §10). Одна строка
на КАЖДОЕ вхождение. `FileCaptureService.capture(file_id|bytes, *, source, contact_id, created_by) ->
FileRecord`: скачать (bot API / уже на диске при local-Bot-API) → `sha256` → `INSERT` строки `files`
(всегда) → `GcsStore.put(key={env}/contact_{id}/{ts}_{file_id}.ext)` → апдейт `gs_uri`. Код, безусловный;
ошибка GCS → строка `files` всё равно есть (telegram_file_id — второй источник, §10) + `logger.exception`→
топик. Возвращает `FileRef(gs_uri=…)` для зрения. (Опц. read-once: перед Gemini — lookup фактов по хэшу;
можно отложить в 1г, где растёт объём чтения.)

### 4.5. `BlobStore` + `GcsStore` (изм. 7)
Порт `BlobStore.put(data: bytes, *, key: str, mime: str) -> str` (`gs_uri`) / `.open(gs_uri) -> bytes`
(для Claude-фолбэка — качнуть в scratch). `GcsStore` — `google-cloud-storage`, SA-креды из
`GOOGLE_APPLICATION_CREDENTIALS`, бакет из env (`GCS_FILES_BUCKET`, prod/dev), **все вызовы в
`asyncio.to_thread`** (клиент синхронный). Ключ = `{env}/contact_{id}/{ts}_{file_id}.ext` («папка девушки»
= префикс, без таблиц/создания). Ретрай I/O — `@stamina.retry` на сетевые ошибки GCS (error-handling.md
§4); ошибка → `logger.exception` → топик. Отдельной stage-логики НЕТ (файл уже в архиве; Gemini читает
`gs_uri` прямо, §2.2).
*Предусловия владельца (к Execute):* создать 2 GCS-бакета (prod `clinic-bot-files-prod` + dev
`clinic-bot-files-dev`, регион `europe-central2` — ближе к Киеву) + SA `gemini-reviewer-sa@…` роль Storage
Object Admin + **lifecycle: Standard → Coldline ≥90д → Archive ≥365д** + имена в `.env`/`.env.test`
(`GCS_FILES_BUCKET`). SA уже в проекте `biotexcom-ai`.

### 4.6. `llm_usage` (изм. 8)
```sql
-- db/migrations/conduit/002_llm_usage.sql
CREATE TABLE IF NOT EXISTS call_bot.llm_usage (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  provider     text NOT NULL,          -- gemini / claude
  surface      text NOT NULL,
  contact_id   bigint,
  tokens_in    integer NOT NULL DEFAULT 0,
  tokens_out   integer NOT NULL DEFAULT 0,
  cost_usd     numeric(10,4) NOT NULL DEFAULT 0,
  purpose      text,
  created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_llm_usage_provider ON call_bot.llm_usage (provider, created_at DESC);
```
`LlmUsageRecorder.record(...)` — fire-and-forget-safe (сбой записи учёта НЕ роняет зрение: `except`→
`logger.exception`). Стоимость Gemini — по `PRICING`; Claude — по токенам движка (провайдер их отдаёт).

### 4.7. Конфиг/секреты/deps/провайдеры (изм. 9,10)
- **Enum'ы (`libs/models/enums.py`, StrEnum):** `LlmProvider{gemini,claude}`, `FileSource{lab,manager,
  doctor,harvest}`, `FileCategory{unclassified,passport,analysis_form,conclusion,ultrasound_video,receipt,
  other}` (в 1а пишется только `unclassified`, но enum готов для классификатора). Safety-категории —
  `frozenset`/`tuple` (как в `review.py::_OFF_CATEGORIES`).
- `Settings`: Gemini-поля есть; добавить `gcs_files_bucket` через `.env` (prod) / `.env.test` (dev, свой
  бакет). Всё через `.env` (security.md §4), ничего в git.
- `db/migrate.py`: зарегистрировать namespace `conduit` (сверить, что раннер применяет по имени + PK
  `(namespace, filename)` в `applied_migrations`).
- `pyproject.toml`: `google-cloud-storage` (GCS — архив+вход Gemini). `google-genai` уже есть. Drive-
  библиотеки НЕ нужны (Drive отклонён, §2.3).
- Провайдеры (`libs/providers/*.py`, отдельные файлы): APP-scope `yield`; `VisionReader` собран как
  `DocumentReaderService(primary=GeminiVisionReader(...), fallback=ClaudeVisionReader(...))`; fail-loud на
  пустом `gemini_project`/`gcs_files_bucket` (как `build_gemini_client`).

## 5. Grill (pre-mortem / red-team) — 3 месяца спустя провалилось, почему
1. **Длинное УЗИ 8–14 мин / 1 ГБ.** Решается тривиально: файл уже в GCS-архиве → Gemini читает `gs://`
   прямо (Vertex это и требует для больших, context7-verified; никакого inline-лимита). Montage — только
   Claude-фолбэк. На LAB прогнать реальный длинный 1-ГБ клип (спайк не покрыл — must-test Execute).
2. **Gemini иногда SAFETY-блочит мед-фото (спайк видел OFF-проход, но выборка мала).** Митигация: §7-путь
   пусто/SAFETY→ретрай→Opus-фолбэк уже это ловит; каждый такой случай — `llm_usage`+warning→видно на LAB.
3. **Одинаковый файл от РАЗНЫХ девушек** (один бланк-шаблон / реформат) при GLOBAL-unique(content_hash) →
   2-я запись `DO NOTHING` = ПОТЕРЯ файла девушки (нарушение §10). **Исправлено в self-review:** `content_hash`
   НЕ unique — строка `files` на КАЖДОЕ вхождение; dedup = не перезаливать блоб (content-addressed) + опц.
   read-once, НЕ «не записывать». В 1а `files.contact_id` — «кто прислал», привязка «чей результат» с
   confidence — 1г.
4. **Захват молчит при падении GCS → «ничего не потеряно» нарушено.** Митигация: строка `files` пишется
   ДО/НЕЗАВИСИМО от GCS (telegram_file_id — второй источник §10); GCS-сбой = `gs_uri NULL` + топик +
   ретрай-джоба дозаливки позже, не потеря.
5. **Свап ломает существующий lab-интейк (регресс на проде-клоне).** Митигация: контракт `read_file`
   неизменен; `ClaudeVisionReader`-фолбэк = байт-в-байт сегодняшний путь; e2e lab-интейка остаются
   зелёными на моке; на LAB — реальный прогон до любого деплоя (big-bang §17).
6. **`llm_usage`/захват в горячем пути зрения добавляют латентность.** Митигация: запись учёта и GCS-
   заливка — вне критического ответа (fire-and-forget с strong-ref), зрение отвечает по факту модели.

## 6. Self-review
Проведён (main-context, без субагента). Найдено и исправлено inline:
- **CRIT — GLOBAL unique(content_hash) на `files` терял файл 2-й девушки с теми же байтами** (§10
  нарушение). Убрал unique → строка на каждое вхождение; dedup переопределён как «не перезаливать блоб +
  опц. read-once», §2.4/§4.4/grill-3.
- **Оверстейт «read_file без изменений»** → уточнил: внешняя схема та же, но `_run`/`read()` резолвит
  `FileRef` из захвата (§4.1).
- **`frames.py` не pure-move** → это ревайр video-ветки `lab_intake` (Gemini нативно, montage→фолбэк);
  точную сегодняшнюю ветку сверить в Plan (§4.3, изм. 4).
**Внешние API сверены по context7 (не по памяти, 2026-07-03):** google-genai `/googleapis/python-genai` —
inline `Part.from_bytes` + `Part.from_uri("gs://…")`; **на Vertex Files API нет → крупное видео только
`gs://`** (ветка `if client.vertexai`); Drive `/googleapis/google-api-python-client` — `files.create` +
`MediaIoBaseUpload(resumable)` + `supportsAllDrives`, папка = mimeType folder + parents; клиент СИНХРОННЫЙ
→ `to_thread`. Спайк — реальный вызов (не память): модели, safety-OFF-проход, видео-чтение.
**Правки из этой сверки внесены:** GCS-транзит для крупного видео (§2.2/2.3, grill-1), папка-на-девушку
(§2.3), `to_thread` (§2.3), enum'ы/frozen/Literal + ошибки-в-топик (§2.7/§4.7).
**ПЕРЕСМОТР хранилища Drive→GCS (2026-07-03, после утверждения):** Workspace-домен Biotexcom блокирует
добавление внешнего SA участником Общего диска → Drive недоступен. Владелец выбрал **GCS-архив** (см. §2.3):
снимает блок, объединяет архив+вход-Gemini (`gs://` напрямую, inline/staging-развилка УБРАНА — упрощение),
lifecycle Standard→Coldline→Archive (~$1–4/мес·ТБ). Правки прокатаны по §2.2/2.3/§3/§4.1/4.2/4.4/4.5/4.7/
grill-1,4. Убраны: Drive-адаптер, `drive_folders`-таблица (папка = префикс ключа), inline-порог, deps
`google-api-python-client`/`google-auth`.
Прочее проверено: слои (hexagonal-порты, зависимость вниз), нет кросс-проект-импортов (всё в `libs/`),
аддитивность миграций (namespace `conduit`, backwards-read), горячий путь (учёт/GCS — вне ответа),
крайние случаи зрения (пусто/SAFETY/ошибка→фолбэк→dead-letter). Открытые допущения, помеченные на Plan:
поддержка namespace `conduit` в `migrate.py`, точная video-ветка `lab_intake`, `google-cloud-storage` async-
обёртка (`to_thread`).
Далее — опциональный Gemini-ревью (`gemini_review`) полного дока (advisory).

## 7. Out of scope (повтор ключевого)
Экраны/кнопки менеджера (1в/1г); разнос `managers` (1б); `lab_link` порты (1в); слоттинг/FHIR-поля
анализов §9А(в) (1г); авто-классификация категории каждого файла Gemini-Flash (по мере фаз — в 1а
`category='unclassified'`); «обезличить контакт»; эмбеддинги/поиск (будущий «ИИ-вердикт»).
