# Hand-off — medtrack conduit (foundation-first redesign)

> Cross-session hand-off for the medical conduit. A fresh `/clear`'d session reads
> THIS file first, then acts. Updated + committed at the end of every cycle step.
> Backlog row: `docs/development/backlog.md` → ### medtrack. Freely editable + auto-committed.
> SEEDED 2026-07-02 when the conduit was RE-DESIGNED foundation-first (owner brainstorm).
> This REPLACES the old `lab3-manager-wiring.md` hand-off (deleted).

## State
- **Конвейер-0 · Фундамент — DESIGN DONE** → `docs/development/plans/2026-07-02-conduit-0-foundation-design.md`.
  SOLE source of truth. Теперь включает **§9А** (doctor-verdict + анализ-данные, первая стадия;
  collision-checked против §3/§6/§7/§8/§9/§10/§15). НЕТ своего Plan/Execute — строится внутри фаз.
- **Будущий проект «ИИ-вердикт (врач-копия)»** — DESIGN (ROADMAP) → `2026-07-02-ai-verdict-design.md`
  (precond = §9А-корпус набрался; backlog-строка есть). НЕ строим сейчас.
- **harvest — DONE 2026-07-02:** 2000 сообщений · 1328 файлов · 29 ГБ в `others/harvest/data/` на LAB
  (gitignored, НЕ git). roles.json размечен (вкл. 2 бывших менеджера = manager). Находки: ~65 прямых
  пар медиа→вердикт (seed golden-set; больше без reply-связи), донорские нити есть, АМГ — внутри
  PDF-панелей крови (не в тексте), 74 УЗИ-видео (29.5 ГБ). Скрипт `others/harvest/harvest.py`
  (возобновляемый — re-run добирает). Заливка на Google Drive — отложена (буфер на LAB).
- Phases queued: ~~harvest~~ DONE → **Конвейер-1 Анализы** (РАЗБИТ 1а/1б/1в/1г; 1а Design DONE →
  **1а Plan NEXT**) → 2 Врач → 3 Лечение → 4 Другое.

## Конвейер-1 РАЗБИТ на 4 подфазы (2026-07-03, согласовано владельцем)
Build-map Конвейера-1 монолитом запрещён (`dev-design` §9) → 4 подфазы, каждая = свой цикл:
- **1а · Фундамент «зрение+захват+хранилище»** — **DESIGN DONE 2026-07-03** →
  `docs/development/plans/2026-07-03-conduit-1a-vision-capture-design.md`. NEXT = **Plan 1а**.
- **1б · Мозг менеджера** — разнос `call_bot.managers`→`staff`/`lab_partners`/`doctor_partners`/`nurses`(+M2M)
  + реестр партнёров; унификация 2 нормализаторов на `SurfaceConfig`; `conductor.md`; surface
  `MANAGER_ANALYSES`; тонкий `manager-operator`. (`managers`-разнос ПЕРЕНЕСЁН сюда из 1а — нужен там, где
  читаются имена/маршрутизация; в 1а зависимости нет.)
- **1в · Продюсер (D1–D4)** — паспорт-зрение, идентификация A/B, dispatch; порты `libs/lab_link` (первый
  кросс-проектный вызов — ПЕРЕНЕСЁН сюда из общего build-map, раньше = YAGNI); `send_to_lab`/`link_by_passport`/
  `set_switch_program`; переписать 🧪-продюсер.
- **1г · Приём + Q&A + анализ-данные** — lab-события→фолд, отклонения/цвета/💬-бейдж, композер §5,
  `deliver_to_topic`; §9А(в) анализ-данные (`record_analysis`/`Slot.parameters` + `unit`/`reference_range`-
  как-в-бланке/`lab_source`/`ref_version`/`extraction_confidence`, FHIR-форма из `fhir.resources`).
- golden-set/`reason_code` — в Post-work каждой подфазы, не отдельной подфазой.

## NEXT — Конвейер-1а · Plan (fresh `/clear`'d сессия: `process.md` → `dev-plan`)
**Design 1а:** `docs/development/plans/2026-07-03-conduit-1a-vision-capture-design.md` (READ FIRST, весь).
1а = невидимый фундамент (UI менеджера НЕ трогаем): порт `VisionReader`+Gemini/Claude-адаптеры за
неизменным `read_file`; `files`+тотальный захват; **GCS-архив** (папка = префикс ключа `contact_{id}/`;
Gemini читает `gs://` ПРЯМО из архива — единый склад, без отдельного stage/inline); `llm_usage`; вынос
`video_frames.py`→`libs/vision/`.
**ПЕРЕСМОТР Drive→GCS 2026-07-03:** Workspace-домен Biotexcom блокирует внешний SA в Общем диске → Drive
ВЫКИНУТ. GCS без барьера (IAM проекта) + Vertex читает `gs://` прямо + lifecycle **Standard→Coldline(≥90д)→
Archive(≥365д)** (~$1–4/мес·ТБ, приёмочное чтение в Standard бесплатно). Убраны: Drive-адаптер,
`drive_folders`, inline-порог, транзитный staging.

**Спайк ВЫПОЛНЕН (де-риск §7 закрыт, `others/gemini_spike.py`):** `models.list()` → `gemini-3.1-pro-preview`
+ `gemini-3.5-flash` подтверждены; мед-PDF читаются, SAFETY НЕ блокирует (`OFF`); УЗИ-видео flash — регион+
таймкоды+оверлей нативно. НЕ покрыто (must-test в 1а Execute на LAB): глубокая многострочная панель
(CBC/гормоны+нормы) + длинный 8–14-мин 1-ГБ клип через `gs://`.

**context7-verified (не по памяти):** Vertex — крупные файлы ТОЛЬКО `gs://` (Files API там нет); Google-
клиенты (`google-cloud-storage`) СИНХРОННЫЕ → `asyncio.to_thread`.

**Открытые пункты для Plan (не для владельца):**
1. `db/migrate.py` берёт ли НОВЫЙ namespace `conduit` (или мелкая правка раннера) — PK `(namespace,filename)`.
2. Точная сегодняшняя video-ветка `lab_intake_service.py` (montage-then-read vs pass-through) — от неё
   объём ревайра (frames→фолбэк-only).
3. Как `read_file`/`_run` резолвит `FileRef` из захвата (по эхнутому `file_id` / последнему файлу `send`).
4. context7 FULL API sweep (feedback): genai `generate_content` (errors/finish_reason/usage_metadata) +
   `google-cloud-storage` (put/get/lifecycle) — не только happy-path.

**Предусловия владельца — ✅ ГОТОВО 2026-07-03:** 2 GCS-бакета созданы — prod **`clinic-bot-files-prod`** +
dev **`clinic-bot-files-dev`** (регион `europe-central2`, Standard, Uniform, public access prevented, Soft
Delete 7д, lifecycle Coldline≥90д→Archive≥365д, SA `gemini-reviewer-sa@biotexcom-ai.iam.gserviceaccount.com`
= Storage Object Admin). **К Execute:** вписать имена в `.env` (`GCS_FILES_BUCKET=clinic-bot-files-prod`) /
`.env.test` (`=clinic-bot-files-dev`). Drive НЕ нужен (домен блокирует SA). Опц. Budget-alert $20/мес.

## LOCKED (from the foundation — do NOT re-litigate; read the doc for the why)
Read `2026-07-02-conduit-0-foundation-design.md` in full. Headlines:
- **Мозг-дирижёр** (§3): the brain sees role+history, self-classifies, self-calls MCP. Manager
  is NO LONGER code-driven. One brain = дирижёр + переводчик + нормализатор.
- **MCP-vs-code split** (§3): brain does judgment+MCP; CODE holds only 2 seatbelts (money
  arithmetic, irreversible ДИФ/flight gate) + the fold. Gate is LIGHT first (Claude may pass
  with a recorded justification event + flag), hardened later from data.
- **Brains = Вариант B** (§4): per-surface thin brain (`lab-operator`, `doctor-operator`,
  `manager-operator`; 1st/2nd doctor = one brain, role in STATE) + shared `conductor.md`
  (method, NOT a brain). `document-reader` = one-shot vision eye.
- **Vision → Gemini** (§7): docs → `gemini-3.1-pro`, УЗИ video → `gemini-3.5-flash` (native,
  no frame-slicing; frames = dynamic libs fallback). `safety_settings=OFF×4` (NOT BLOCK_NONE).
  Neutral extraction prompt (never "diagnose"). Empty/SAFETY reply → fallback to Opus vision.
  Confirm models + that medical content passes via a SPIKE on real files. Separate GCP bill.
- **Data** (§9): partner registry = split `call_bot.managers` → `staff` / `lab_partners` /
  `doctor_partners` (+ `nurses` + `doctor_nurse` M2M). Doctor: `medical_role`
  {главврач/гинеколог/медсестра} + `handles_surrogate`/`handles_donor`; surrogate/donor & 1st/2nd
  are STATE, not columns. Routing = MODEL via MCP on the girl's data (city/program/prior sends),
  NO code auto-default. Identity: anchor `contact_id`; passport = verify + list; background
  discover-and-link (contact↔contact "same person") by passport №/DOB/phone/wa_id, no merge yet.
  Append-only + compensating events (never delete); idempotent key; order-robust fold; row-lock.
- **Capture** (§10): CODE saves EVERY inbound file/message unconditionally (even screenshots);
  model only labels each (Gemini Flash, dedup by content_hash). `files` table (not JSONB),
  two sources (telegram file_id + `gs_uri`). **Storage = GCS** (⚠️ ПЕРЕСМОТР 2026-07-03: Drive
  отклонён — Workspace-домен блокирует внешний SA в Общем диске; GCS без барьера + Vertex читает
  `gs://` прямо; lifecycle Standard→Coldline→Archive). `llm_usage` table (provider=gemini/claude, 100%).
- **UX** (§11–12): templates on the Потенциальные base; formatting vocab (bold=key, italic=
  secondary, expandable=detail, link only if tappable). No pings; pull "требует внимания" list;
  manager reminds partner via `deliver_to_topic`. Errors: per-type banner + Cancel on card;
  EVERY LLM error → owner topic; serious (credit/auth) immediately. Kill-switch per surface.
- **Rollout** (§17): big-bang — build all on `master`, validate per-phase on LAB, ONE deploy
  master→main at the end (audit + acceptance). DB additive-only; refactors as pure-move commits.
- **Validation** (§16): trace-logs (every step), AI-driven then human acceptance in each phase's
  Post-work on LAB; corpus = real + TG-harvest golden-set + synthetic/mutated fixtures.

## build-map (§17) — who builds the shared foundation
- **Конвейер-1 (Анализы) builds:** `libs/lab_link` ports · Gemini vision adapter behind
  `read_file` · `MANAGER_ANALYSES` surface config · unify the 2 normalizer subclasses onto
  `SurfaceConfig` · `conductor.md` · manager+lab tools (`send_to_lab`, `link_by_passport`,
  `send_to_doctor`, `set_switch_program`, `deliver_to_topic`) · extract dedup+video to `libs/` ·
  split `call_bot.managers` · rewrite the 🧪 surface (`apps/potential/.../track_b`).
- **Конвейер-2 (Врач) builds:** `apps/doctor/` + `doctor-operator` brain + `DOCTOR_OPERATOR`
  surface config + doctor tools (`record_response`, `set_program_gate`).
- Later phases only EXTEND (new surface row + brain + own tools), never rewrite the common core.

## OPEN for the owner (foundation §18)
- Storage — ⚠️ RE-DECIDED 2026-07-03: **GCS** (было Drive). Workspace-домен Biotexcom блокирует
  внешний SA как участника Общего диска → Drive выкинут. GCS: SA родной в проекте, Vertex читает
  `gs://` прямо, lifecycle Standard→Coldline→Archive (~$1–4/мес·ТБ). Setup (owner): 2 бакета prod/dev
  (`europe-central2`) + SA Storage Object Admin + lifecycle. См. 1а-дизайн §2.3.
- Gemini spike results: final model IDs (`models.list()`) + medical-content passes + pro-vs-flash A/B.
- Final event-name list (fixed at the first phase that writes them).
- главврач authority (label now; resolved in Конвейер-2).
- Money gate strictness per type (Конвейер-3/4).

## Captured design inputs (harvest session 2026-07-02, owner — do NOT lose)
- **Врач decision capture MUST record the REASON, not just the outcome** (Конвейер-2): отказ→почему,
  берёт/подходит→почему/условия, лечение→что назначено+зачем. Phase-2 ONLY saves it (reason = a
  first-class field on the decision event). Rationale: cases REPEAT → later Claude pre-issues the
  verdict and the doctor only CONFIRMS ("Claude = копия врача"; may catch what the doctor missed).
  Auto-verdict engine trained LATER on this corpus + ~1yr группы. See [[project_doctor_verdict_copy_vision]].
- **УЗИ = сырое ВИДЕО** in «Первичка Узбекистан» (30 MB–1 GB clips), manager sends «посмотрите,
  подходит?», gynecologist reviews the video directly; doctor pings «Где видео УЗИ?» when missing.
  Confirms foundation §7 (УЗИ video → Gemini native). Some girls have no УЗИ video → screening gate.
- **Harvest sample is rich** (recent 400/2000): manager 230 · переводчик 84 · гинеколог 74 · главврач 5;
  media 181 PDF (analyses, machine-readable — verified DiaLab ПАП/ПЦР) · 71 jpg · 13 mp4 (УЗИ).
  Doctor gives reasoned отказ/подходит + treatments (эутирокс, железо, КОК, лечение трихомониаза).
  Donor analyses expected deeper in the 2000. → strong golden-set seed.
- **Owner research ask (when time):** who already does "AI pre-verdict, clinician confirms" for
  medical intake + what's needed to build it (deep-research pass).
- **УЗИ→врач: доставка БЛОКОМ, чтобы врач НЕ открывал файлы (Конвейер-1/2).** ЕСТЬ видео →
  [УЗИ-видео + файл-заключение] + **текст-заключение под ним**, одним блоком-сообщением. НЕТ видео →
  [документ-заключение] + текст-описание под ним. Файл всё равно прикладываем (для сверки), но текст
  заключения уже написан под видео/документом. (Расширяет форму выдачи фундамент §11.)
- **Перевод узб→рус для врача** — подтверждение `messaging.md` конкретно для УЗИ/заключений/анализов
  (врач-группа русскоязычная). **Качество узб — отдельный ROADMAP-дизайн**
  `docs/development/plans/2026-07-03-uz-translation-quality-design.md` (глоссарий+few-shot / внешний
  Uzbek-MT Tilmoch/Yandex / back-translation QA / UzLiB; после фаз). При Конвейер-1 стоит СРАЗУ начать
  расширять глоссарий `ai/surfaces/potential-normalizer/.claude/rules/2-glossary.md` (перевод там центральный).
- **Manager re-verify при неуверенном/чужом источнике:** если менеджер шлёт УЗИ/заключение «с другого»
  (чужая лаба / неуверенно) → система ПЕРЕСПРАШИВАЕТ у менеджера точное заключение, просит
  перепроверить чтение с узбекского. Data-quality гейт ПЕРЕД отправкой врачу.
- **Golden-set sewing — НЕ только reply_to.** Врач часто отвечал не reply, а просто следующим
  сообщением → сшивать пары анализ↔вердикт нельзя по reply_to; читать ПОСЛЕДОВАТЕЛЬНО (сообщение за
  сообщением) + по имени девушки/контексту. Для фазы, что строит golden-set/backfill.
- **УЗИ факты (разбор кадров 2026-07-02):** гинекологическое УЗИ малого таза (экран в режиме **GYN**,
  замеры, дата); **видео = ТЕЛЕФОН СНИМАЕТ МОНИТОР** (не DICOM: комната+ТВ в кадре, оверлей на узб.) →
  Gemini должен вынести значения со «съёмки экрана»; врач **СВЕРЯЕТ видео с письменным заключением**
  («по УЗИ и в заключении разные описания» — реальный кейс). Донор: врач требует «все гормоны + **АМГ**
  → репродуктологу» (АМГ реально для донора — §9А program-criteria).
- **УЗИ форма — VIDEO-dominant (харвест 2026-07-02):** 74 видео; отдельное ПИСЬМЕННОЕ заключение УЗИ
  документом — РЕДКО. Проверка: «doc рядом с УЗИ» ловит в осн. бланки анализов, не УЗИ-заключения
  (прочитал пример — оказался «группа крови» Zilola). Точный сплит — Gemini-классификация в фазе;
  `document-reader` (`ai/mcp/document-reader/CLAUDE.md`) различает по содержимому: `analysis form` vs
  `medical conclusion` (письменное заключение) vs `ultrasound video` (+регион: pelvis/abdomen/kidneys+
  bladder/thyroid/breast). Delivery-ветка «нет видео → документ-заключение» реальна, но реже «видео».
- **УЗИ-видео = ЧАСТО ОДИН клип на НЕСКОЛЬКО органов (разбор монтажей 2026-07-03):** 66/74 клипов
  >3 мин (8–14 мин, 1–1.5 ГБ) — ОДНА непрерывная развёртка через много регионов: линейный датчик
  (щитовидка/молочные) → конвексный (брюшная/почки) → трансвагинальный (малый таз). Т.е. ОДИН клип
  закрывает несколько/все `us_*` слота, НЕ «один клип = один регион» (только 4 коротких клипа 38–73с =
  один регион). Аппарат Mindray. **Заключения-текста на видео НЕТ** — только сырые снимки + оверлей
  (дата, MI/TIS). **Дизайн-импакт (Конвейер-1/2):** Gemini должен СЕГМЕНТИРОВАТЬ длинное видео →
  какие регионы + таймкоды → заполнить НЕСКОЛЬКО `us_*` слотов из одного клипа (правило lab-intake
  «one clip fills several slots» = ДОМИНИРУЮЩИЙ случай, тяжёлая vision-задача 8–14 мин). Для доставки
  врачу: текст-заключение под единым видео должен покрыть ВСЕ показанные регионы.
- **Письменное заключение УЗИ СУЩЕСТВУЕТ — при находке (подтверждено 2026-07-03):** почечный кейс
  (Ибрагимова Хумора) — файл `751737.jpg` = скрин PDF «Ибрагимова Хумора **почка**.pdf» = настоящий
  УЗД-отчёт почек (Zilola/Star Med): «камень 0.6×0.5см… Заключение: МКБ, камень правой почки». Это
  источник врачебного «камень в почке». → **Гипотеза владельца ВЕРНА:** узист пишет заключение,
  КОГДА нашёл отклонение; при норме — вероятно только видео (проверить across cases в фазе).
- **Правило доставки врачу (уточнено владельцем 2026-07-03):** всё **ОДНИМ сообщением** — файл(ы)
  (видео / PDF / скрин УЗИ, где узист увидел + заключение) + **ПОЛНОЕ описание/заключение на РУССКОМ
  снизу, 100% полное** (текст = не резюме, а весь смысл файла), чтобы врач **вообще НЕ открывал файл**.
  **Имя файла — коротко ЧТО это** (орган/тип: «почка», «малый таз», «цитология»), **БЕЗ имени девушки**
  (её топик уже это задаёт). Заключение УЗИ приходит и как СКРИН/фото PDF, не только чистый PDF.
  (Расширяет форму выдачи фундамент §11.)
- **Конвейер-1 Design — перепроверять на реальных образцах `others/harvest/data`:** есть ли у девушки
  за[ключение УЗИ в файлах (доп. к видео), как выглядят бланки/заключения. Полный требуемый каталог
  анализов+УЗИ — в `apps/lab/features/board/panels.py` (per-program); 897 PDF в папке в осн. сканы-
  картинки (нет текст-слоя) → полное чтение = Gemini в фазе, не вручную.
- **Каталог анализов+УЗИ — ЕСТЬ, per-program (ИСПРАВЛЕНИЕ прошлой заметки):** жёсткий чек-лист в
  `apps/lab/features/board/panels.py` → `PANEL_ITEMS[LabProgram]` (англ. ключи — поэтому рус-grep
  раньше не нашёл, я ошибся «списка нет»). УЗИ по программам: **Сурмама** = pelvis/abdomen/
  kidneys+bladder/thyroid/breast (5); **Донор** = `us_pelvis_afc` (малый таз + подсчёт антральных
  фолликулов) + breast + анализ AMH; **Сурмама+Донор** = 5 сурмамы + AMH + мазки + флюорография.
  Анализы сурмамы: CBC, группа крови+Rh, ВИЧ/геп B/C/сифилис, ПЦР gono/urea/trich/myco/chlam, ПАП,
  TORCH (toxo/rubella/CMV), ТТГ/T4/T3/anti-TPO/пролактин, коагулограмма, глюкоза/HbA1c/HOMA-IR,
  билирубин/ALT/AST. `document-reader` читает КОНКРЕТНЫЙ бланк generically (нормы ИЗ бланка, §9А(в));
  слоттинг матчит прочитанное к этим слотам. Проверенные бланки: DiaLab цитология, Zilola группа крови.

## READ-FIRST (next session)
- `.claude/rules/process.md` + `dev-design` skill + `CLAUDE.md`.
- `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` — the foundation (all of it).
- Detailed flow behaviour (until replaced): `docs/development/plans/2026-06-18-lab-system-unified-design.md`
  §4/§5/§4.7a (manager+lab), §13 (doctor). Archive/reference only.
- Code anchors: `libs/llm/mcp/` (MCP framework) · `libs/llm/engine/` (engine, document_reader,
  normalizer_surface, pools) · `ai/surfaces/lab-operator/` + `ai/mcp/document-reader/` (brain
  templates) · `ai/common/rules/messaging.md` + `purchase-control.md` · `apps/lab/` (reference
  impl) · `apps/potential/` (tracks, fold, candidate_events) · `libs/llm/gemini/` (Vertex client,
  today dev-only text reviewer — the multimodal path is net-new) · `call_bot.managers` (mig 001 + 017).

## harvest — ВЫПОЛНЕНО 2026-07-02 (ниже — как делали, справка)
**Результат:** 2000 сообщений · 1328 файлов · 29 ГБ в `others/harvest/data/` (LAB, gitignored, НЕ git).
Скрипт `others/harvest/harvest.py` (Telethon, возобновляемый: `send-code`→`sign-in`→`dialogs`→
`participants`→`messages --limit N`). Группа «Первичка Узбекистан» (id=4871337970). roles.json
размечен владельцем (вкл. 2 бывших менеджера = manager). ~65 прямых пар медиа→вердикт, донорские
нити есть, АМГ — внутри PDF-панелей, 74 УЗИ-видео (29.5 ГБ). Полный golden-set/сшивку — в фазах.
Исходный детальный план (справка):
**Цель ПЕРВОГО захода = ПОНИМАНИЕ, а не полный сбор.** Скачать хороший ОБРАЗЕЦ (десятки
анализов + их вердикты врача + кусок переписки), чтобы Claude увидел, как реально выглядят
анализы/вердикты/диалоги → правильно спроектировать фазы Анализы и Врач + мозги; плюс 2–3
файла прогнать через Gemini (спайк: читает значения? опознаёт УЗИ+регион?). Полный golden-set
(сотни) добираем УЖЕ ВНУТРИ фаз, скрипт возобновляемый. Gemini НЕ диагностирует — только
извлекает/опознаёт; метка golden-set = ВЕРДИКТ ВРАЧА из переписки.
Инструмент: **Telethon (MTProto) на LAB**. Предусловия перед запуском: (1) владелец разово
логинится (телефон + код) → session-файл на LAB, **НЕ в git**; (2) **из какой группы** тянуть
(название/ссылка — спросить); (3) **Общий диск создан + SA добавлен участником** — пишем сразу на Drive; для dev/теста —
ОТДЕЛЬНЫЙ dev-каталог/диск (не прод-хранилище).
**Скрипт** — в репозитории `scripts/harvest/` (только код, коммитится; данные/PII в git НИКОГДА).
- **Скачивание в несколько подходов (лимиты):** возобновляемый скрипт с курсором (id
  последнего обработанного сообщения в файле) → перезапуск продолжает с места. `iter_messages`
  пачками; Telethon сам ждёт `FloodWait`; медиа — с cap параллельности 3–5.
- **Структура:** на каждое сообщение → `id`, дата, `sender_id`, `reply_to` (нить), текст,
  медиа→файл на диск. Манифест `messages.jsonl` + папка `files/`. Затем группировка по
  девушке/нити.
- **Роли людей:** скрипт дампит участников → `participants.json` (id, имя, username, телефон
  если виден). **Владелец один раз подписывает роль каждого по имени** (doctor / главврач /
  медсестра / manager — телефоны не обязательны). Скрипт метит каждое сообщение ролью
  отправителя.
- **Типы анализов (общие / донор / сурмама / доп):** группируем по девушке; программу метим
  на уровне нити; **каждый файл-анализ паруем с вердиктом врача** в той же нити → golden-set
  (must-catch / must-stay-silent). Точный тип подтвердит чтение содержимого (Gemini) позже.
- **Где хранить:** ДОМ — **Google Drive (Общий диск)** (бесплатно, тот же SA участником).
  Скачал из группы → залил на Drive → **удалил локальный буфер на LAB**. LAB — только моментальный
  буфер, диск НЕ засоряем. Дозагружать в тот же каталог можно потом. В git — НИКОГДА (PII).
  Harvest — это dev/тест → пишет в **dev-каталог**, не в прод.
- **Использование:** реальные файлы → Gemini-спайк; переписка → заточка мозгов + слабые
  места; golden-set → оценка.

`NEXT:` **Конвейер-1а · Plan** (fresh session, `dev-plan`). Design 1а готов
(`2026-07-03-conduit-1a-vision-capture-design.md`); спайк выполнен (`others/gemini_spike.py`); открытые
пункты для Plan + предусловия владельца — см. «## NEXT — Конвейер-1а · Plan» выше.
