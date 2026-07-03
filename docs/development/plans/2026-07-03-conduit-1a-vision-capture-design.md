# Конвейер-1а · Фундамент «зрение + захват + хранилище» — design

> Дата: 2026-07-03 · Статус: DESIGN (в работе) · Фаза: Конвейер-1 (Анализы), подфаза **1а**.
> Опирается на фундамент `2026-07-02-conduit-0-foundation-design.md` (§7 зрение, §9 данные,
> §10 захват/хранилище, §13 DRY, §17 build-map) — он источник правды для сквозных решений;
> здесь — только детализация 1а. Поведение экранов менеджера НЕ трогаем (это 1в/1г).

## 0. Декомпозиция Конвейера-1 (согласовано с владельцем 2026-07-03)
Build-map Конвейера-1 (фундамент §17) — ~9 потоков, монолитный дизайн запрещён (`dev-design` §9).
Режем на 4 подфазы, каждая — полный цикл Design→Plan→Execute→Post-work:
- **1а · Фундамент «зрение+захват+хранилище»** — ЭТА подфаза. Невидима менеджеру: `files`+тотальный
  захват, Google-Drive-адаптер, `llm_usage`, Gemini-адаптер за `read_file` (+ вынос video/dedup в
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
   JSONB; Drive; dedup по `content_hash`), §9 (`llm_usage` 100%), hexagonal-порты (шов = Protocol).
2. **Блэст-радиус / обратная совместимость** — 1а меняет БЭКЕНД зрения существующего lab-интейка;
   контракт `read_file` и все вызыватели НЕ должны меняться; миграции аддитивны (database.md #19).
3. **Тестируемость без реального Gemini/Drive** — адаптеры за портом → в тестах подменяются (`AsyncMock`),
   реальный внешний вызов не спавнится (testing.md #25).
4. **Бюджет** — read-once + dedup по хэшу; Gemini на отдельном GCP-счёте; учёт 100% в `llm_usage`.
5. **dev/prod-разделение** — Gemini-проект, Drive-каталог — по `.env`/`.env.test`; dev-parity (те же
   кодовые пути, различаются только внешние ресурсы; фундамент §10).
6. **DRY / раскладка на рост** — общее зрение/захват/хранилище в `libs/` (≥2 проекта: lab+potential+
   doctor); добавить партнёра/провайдера = новый адаптер за портом, ядро не трогаем.

**Success criteria.**
- Каждый входящий файл (в lab-интейке сегодня; в manager/doctor — по мере фаз) БЕЗУСЛОВНО оседает строкой
  `files` (telegram_file_id + drive_url + content_hash + mime + size + категория), даже при сбое модели.
- `read_file` возвращает те же `DocumentFacts`, но читает через Gemini; пустой/SAFETY/ошибка → ретрай →
  фолбэк на Opus-vision → dead-letter+топик+`unreadable` (никогда молчаливого пустого успеха).
- Каждый Gemini- и Claude-вызов зрения пишет строку `llm_usage` (провайдер, surface, contact_id, токены,
  стоимость).
- Все внешние вызовы за портами → suite зелёный без реального Gemini/Drive; на LAB — реальный прогон по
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

**2.2. Файл-хэндл (§7↔§10 шов) — читаем из захвата, не из промпта.** Сегодня файл доходит до зрения
путём-на-диске в тексте промпта (Claude-CLI читает с диска). Gemini путь читать не может — нужны БАЙТЫ /
`gs://`. Решение: слой захвата (§10) материализует файл (scratch-путь + `drive_url`), а `read()` получает
`FileRef(local_path, mime, drive_url, size)`. `GeminiVisionReader`:
- **<20 МБ → inline** `types.Part.from_bytes(data=..., mime_type=...)` (спайк это и делал; context7-verified).
- **≥20 МБ (длинное УЗИ, ДОМИНИРУЮЩИЙ кейс) → `gs://`** через `types.Part.from_uri(file_uri="gs://…",
  mime_type="video/mp4")`. **context7-verified: на Vertex Files API (`client.files.upload`) НЕ работает —
  это путь Gemini Developer API; Vertex берёт большие файлы ТОЛЬКО как `gs://`** (доки: ветка
  `if client.vertexai: ['gs://…'] else file.uri`). → нужен **транзитный GCS-бакет** (§2.3): залил→`gs://`→
  прочитал→удалил. Точный inline-порог (~20 МБ payload) — пин в Plan.

`ClaudeVisionReader`-фолбэк: как сегодня (путь в промпт; видео → montage через вынесенный `frames.py`).

**2.3. Хранилище — порт `BlobStore`+`GoogleDriveStore` (архив) + транзитный GCS (staging) (§10/§18).**
- **Архив (истина) — Google Drive (Shared Drive), бесплатно (§18).** Порт `put(data, key, mime, folder_id)
  ->url`; адаптер — Drive API v3 (`files.create`, `MediaIoBaseUpload(resumable=True)`, `supportsAllDrives
  =True`, `fields="id,webViewLink"`; context7-verified). **`googleapiclient` СИНХРОННЫЙ → оборачиваем в
  `asyncio.to_thread`** (async-python-patterns; не блокируем loop). Каталог-корень — по env (dev/prod).
- **Папка на девушку.** Shared Drive → подпапка на contact_id, лениво создаётся при первом файле
  (`files.create` mimeType `application/vnd.google-apps.folder` + `parents=[root]`), `folder_id` кэшируется
  в `call_bot.drive_folders(contact_id → folder_id)`. Имя папки = `{contact_id} ФИО`. contact_id=NULL
  (до привязки) → папка `_unassigned`; перенос в папку девушки — на привязке (1г). Имя файла в 1а
  нейтральное (`{created_at}_{file_id}.ext`); «умное» имя (орган/тип, без имени девушки — правило доставки
  врачу) приедет с Gemini-Flash-классификацией (позже; в 1а `category='unclassified'`).
- **GCS — ТОЛЬКО транзитный staging для крупного видео на Vertex** (см. §2.2), НЕ архив (решение §18
  «Drive, не GCS» в силе). Объект удаляется сразу после чтения; ~копейки. *Новое решение владельцу — §18.*
- Локальный фолбэк НЕ вводим (dev пишет в dev-Drive-каталог/dev-GCS — dev-parity).

**2.7. Конвенции проекта (владелец подтвердил как требование).** `provider`/`source`/`category` →
`StrEnum` в `libs/models/enums.py` (не свободный текст); `FileRef`/`FileRecord` → `@dataclass(frozen=True,
slots=True)`; safety-категории + mime-allowlist → `frozenset`/`tuple`; закрытые наборы → `Literal`/`type`;
структурный лог (`*_started`/`*_completed` + `flow_run_id`+`contact_id`+`provider`+токены, INFO —
logging.md); **каждая** ошибка зрения/Drive/GCS/credit → единый чокпоинт `log_claude_error` /
`logger.exception` → error-топик (error-handling.md §3 — чтобы владелец реагировал вовремя).

**2.4. Захват — код, безусловный, ДО и НЕЗАВИСИМО от модели (§10).** Сервис `FileCaptureService`: на
каждый входящий файл → скачать → `content_hash` → **строка `files` НА КАЖДОЕ вхождение** (тотальный
захват: одна девушка ≠ другая, даже с одинаковыми байтами — обе записи есть). Dedup — это НЕ «не
записывать», а: (а) блоб — content-addressed по хэшу (тот же хэш → тот же Drive-объект, не заливаем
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
- `libs/storage/` — `blob.py` (порт `BlobStore`), `drive.py` (`GoogleDriveStore`).
- `libs/files/` — `model.py` (`FileRecord`), `repo.py` (`FilesRepository`), `capture.py`
  (`FileCaptureService`).
- `libs/llm/usage.py` — `LlmUsageRecorder` + модель/репо строки `llm_usage` (рядом с gemini-клиентом).
- Миграции — НОВЫЙ namespace `db/migrations/conduit/` (общие конвейер-таблицы: `files`, `llm_usage`;
  позже партнёрские). `db/migrate.py` — зарегистрировать namespace (сверить в Plan, что раннер это берёт).
- Провайдеры Dishka — свои файлы в `libs/providers/` (порт+адаптер: `BlobStore`→`GoogleDriveStore`,
  `VisionReader`→`GeminiVisionReader` c фолбэком, `FilesRepository`, `LlmUsageRecorder`); APP-scope с
  `yield`; fail-loud на пустом конфиге (как gemini-клиент). Ноль правок в composition root
  (auto-discover) — DI-rule §6.
- Зависимости pyproject: `google-api-python-client` + `google-auth` (Drive API). `google-genai` уже есть.

## 3. Изменения — обзор (§3 completeness-gate — владелец согласовал 2026-07-03)
| № | Что меняется | Файлы (создать/тронуть) |
|---|---|---|
| 1 | Порт `VisionReader`+`FileRef` + рефактор `DocumentReaderService` на порт (контракт `read_file` не меняется) | `libs/vision/reader.py` (new); `libs/llm/engine/document_reader.py` |
| 2 | `GeminiVisionReader` — Gemini за портом (safety OFF×4, нейтральный промпт, inline/`gs://`) | `libs/vision/gemini_reader.py` (new); переиспользует `libs/llm/gemini/client.py` |
| 3 | `ClaudeVisionReader` — сегодняшний Opus-путь как ФОЛБЭК + §7-логика «пусто/SAFETY→фолбэк→dead-letter» | `libs/vision/claude_reader.py` (new); `document_reader.py` |
| 4 | Вынос `video_frames.py`→`libs/vision/frames.py` (фолбэк-only) + ревайр video-ветки `lab_intake` через `read_file` (Gemini нативно; montage демотирован в `ClaudeVisionReader`) + репойнт 4 импортов | `libs/vision/frames.py`; `apps/lab/services/lab_intake_service.py` + 3 теста |
| 5 | Таблица `files` + `FileRecord`(frozen) + `FilesRepository`; `content_hash` НЕ unique (строка на вхождение) | `db/migrations/conduit/001_files.sql` (new); `libs/files/model.py`,`repo.py` (new) |
| 6 | Слой захвата `FileCaptureService` (скачать→хэш→строка `files`→BlobStore→`drive_url`), код, безусловный | `libs/files/capture.py` (new) |
| 7 | Порт `BlobStore` + `GoogleDriveStore` (Drive API, `to_thread`, папка-на-девушку) + `drive_folders` | `libs/storage/blob.py`,`drive.py` (new); `db/migrations/conduit/003_drive_folders.sql` (new) |
| 7b | Транзитный GCS-staging для крупного видео (`gs://` на Vertex): upload→uri→delete | `libs/storage/gcs_staging.py` (new) |
| 8 | Таблица `llm_usage` + `LlmUsageRecorder` + вызовы из обоих путей зрения | `db/migrations/conduit/002_llm_usage.sql` (new); `libs/llm/usage.py` (new) |
| 9 | Enum'ы `LlmProvider`/`FileSource`/`FileCategory` (StrEnum) | `libs/models/enums.py` |
| 10 | Настройки+секреты: Gemini prod/dev (есть) + Drive-каталог + GCS-бакет + namespace миграций; deps | `libs/core/config.py`; `db/migrate.py`; `pyproject.toml`; `.env`/`.env.test` |
| 11 | Провайдеры Dishka (порт→адаптер, APP-scope, yield, fail-loud) | `libs/providers/vision.py`,`storage.py`,`files.py`,`llm_usage.py` (new) |
| 12 | Знание-синк: system-spec `docs/system/libs/vision-capture.md` (draft@Design); Gemini нейтральный промпт (draft здесь) | `docs/system/libs/…` |

## 4. Детализация

### 4.1. Порт зрения + рефактор сервиса (изм. 1)
```python
# libs/vision/reader.py
@dataclass(frozen=True, slots=True)
class FileRef:
    local_path: Path            # материализован захватом; None только для чистого текста
    mime: str
    size: int
    drive_url: str | None = None
    file_id: str | None = None  # telegram, для логов/echo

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
- `contents=[part, prompt]`; part: <20 МБ → `types.Part.from_bytes(ref.local_path.read_bytes(), ref.mime)`;
  ≥20 МБ → залить (GCS/Files API) → `Part.from_uri`. Порог — константа, сверить лимит inline в Plan.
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
  drive_url        text,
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
(всегда) → `BlobStore.put(key=hash)` (идемпотентно: тот же хэш → тот же объект, повторно не заливаем) →
апдейт `drive_url`. Код, безусловный; ошибка Drive → строка `files` всё равно есть (telegram_file_id —
второй источник, §10) + `logger.exception`→топик. Возвращает `FileRef` для зрения. (Опц. read-once:
перед Gemini — lookup фактов по хэшу; можно отложить в 1г, где растёт объём чтения.)

### 4.5. `BlobStore` + Drive (архив) + GCS-staging (изм. 7, 7b)
Порт `BlobStore.put(data: bytes, *, key: str, mime: str, folder_id: str) -> str` (webViewLink).
`GoogleDriveStore` — Drive API v3 (`googleapiclient`), SA-креды из `GOOGLE_APPLICATION_CREDENTIALS`,
корень из env (dev/prod), **все вызовы в `asyncio.to_thread`** (клиент синхронный). Папка-на-девушку:
`_ensure_folder(contact_id)` — lookup в `drive_folders`, нет → `files.create` folder → кэш. Ретрай I/O —
`@stamina.retry` на сетевые ошибки (error-handling.md §4); ошибка → `logger.exception` → топик.
`GcsStaging.stage(local_path)->gs_uri` / `.remove(gs_uri)` (`google-cloud-storage`, `to_thread`) — только
для крупного видео перед Gemini (§2.2), объект удаляется в `finally` после чтения.
*Предусловия владельца (к Execute, не сейчас):* (1) создать Shared Drive (prod + dev-каталог) + добавить
SA участником + `drive_root_folder_id` в `.env`/`.env.test`; (2) **создать GCS-бакет (prod + dev) для
транзита крупного видео** + `gcs_staging_bucket` в env (SA уже имеет доступ — тот же проект `biotexcom-ai`).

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
- `Settings`: Gemini-поля есть; добавить `drive_root_folder_id` (prod) + `gcs_staging_bucket` через `.env`,
  dev — `.env.test` (свой каталог/бакет). Всё через `.env` (security.md §4), ничего в git.
- `db/migrate.py`: зарегистрировать namespace `conduit` (сверить, что раннер применяет по имени + PK
  `(namespace, filename)` в `applied_migrations`).
- `pyproject.toml`: `google-api-python-client`, `google-auth` (Drive); `google-cloud-storage` (GCS-staging
  крупного видео). `google-genai` уже есть.
- Провайдеры (`libs/providers/*.py`, отдельные файлы): APP-scope `yield`; `VisionReader` собран как
  `DocumentReaderService(primary=GeminiVisionReader(...), fallback=ClaudeVisionReader(...))`; fail-loud на
  пустом `gemini_project`/`drive_folder_id` (как `build_gemini_client`).

## 5. Grill (pre-mortem / red-team) — 3 месяца спустя провалилось, почему
1. **Длинное УЗИ 8–14 мин / 1 ГБ не читается inline → тихо падает в фолбэк-montage, теряя мульти-орган.**
   Митигация (context7-verified): ≥20 МБ ветка через `gs://` (транзитный GCS-бакет — на Vertex это ЕДИНСТВЕННЫЙ
   путь для больших файлов, Files API там нет), НЕ inline; montage — только последний фолбэк; на LAB прогнать
   реальный длинный 1-ГБ клип через GCS→`gs://`→Gemini (спайк не покрыл — явный must-test Execute-валидации).
2. **Gemini иногда SAFETY-блочит мед-фото (спайк видел OFF-проход, но выборка мала).** Митигация: §7-путь
   пусто/SAFETY→ретрай→Opus-фолбэк уже это ловит; каждый такой случай — `llm_usage`+warning→видно на LAB.
3. **Одинаковый файл от РАЗНЫХ девушек** (один бланк-шаблон / реформат) при GLOBAL-unique(content_hash) →
   2-я запись `DO NOTHING` = ПОТЕРЯ файла девушки (нарушение §10). **Исправлено в self-review:** `content_hash`
   НЕ unique — строка `files` на КАЖДОЕ вхождение; dedup = не перезаливать блоб (content-addressed) + опц.
   read-once, НЕ «не записывать». В 1а `files.contact_id` — «кто прислал», привязка «чей результат» с
   confidence — 1г.
4. **Захват молчит при падении Drive → «ничего не потеряно» нарушено.** Митигация: строка `files` пишется
   ДО/НЕЗАВИСИМО от Drive (telegram_file_id — второй источник §10); Drive-сбой = `drive_url NULL` +
   топик, не потеря.
5. **Свап ломает существующий lab-интейк (регресс на проде-клоне).** Митигация: контракт `read_file`
   неизменен; `ClaudeVisionReader`-фолбэк = байт-в-байт сегодняшний путь; e2e lab-интейка остаются
   зелёными на моке; на LAB — реальный прогон до любого деплоя (big-bang §17).
6. **`llm_usage`/захват в горячем пути зрения добавляют латентность.** Митигация: запись учёта и Drive-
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
Прочее проверено: слои (hexagonal-порты, зависимость вниз), нет кросс-проект-импортов (всё в `libs/`),
аддитивность миграций (namespace `conduit`, backwards-read), горячий путь (учёт/Drive/GCS — вне ответа),
крайние случаи зрения (пусто/SAFETY/ошибка→фолбэк→dead-letter). Открытые допущения, помеченные на Plan:
точный inline-порог Gemini, поддержка namespace `conduit` в `migrate.py`, точная video-ветка `lab_intake`.
Далее — опциональный Gemini-ревью (`gemini_review`) полного дока (advisory).

## 7. Out of scope (повтор ключевого)
Экраны/кнопки менеджера (1в/1г); разнос `managers` (1б); `lab_link` порты (1в); слоттинг/FHIR-поля
анализов §9А(в) (1г); авто-классификация категории каждого файла Gemini-Flash (по мере фаз — в 1а
`category='unclassified'`); «обезличить контакт»; эмбеддинги/поиск (будущий «ИИ-вердикт»).
