# Phase 84 — Unitalk directCall error detection (HTTP 200 + body status)

**Type:** bugfix (small, surgical) + one UI text change + spec sync
**Date:** 2026-06-01
**Status:** scoped (design done → next step: Plan)

> Этот документ написан так, чтобы НОВАЯ сессия с ЧИСТЫМ контекстом могла всё понять и выполнить.
> Читай его целиком. Все пути к файлам и номера строк указаны на момент 2026-06-01 (проверь актуальность перед правкой).

> **ДОКУМЕНТ ПОКРЫВАЕТ ДВА НЕЗАВИСИМЫХ БАГА:**
> - **ЧАСТЬ A (§1–§13)** — Unitalk directCall error detection (детект ошибки по телу 200, навигация, текст SIP). Дизайн закрыт.
> - **ЧАСТЬ B (§B0–§B12, в КОНЦЕ файла)** — краш кнопок «в корзину» (PK-коллизия `contacts_trash`). Добавлено 2026-06-01, реальный прод-инцидент по Sabina.
>
> Части A и B независимы (разные файлы, разные причины). Единственная точка пересечения: путь «Wrong phone → `move_to_trash`» из Части A (§10) использует ту самую функцию, которую чинит Часть B — после B он становится надёжным, конфликта нет. Plan-сессия решает: одна фаза с двумя частями ИЛИ разбить на две. Если разбивать — Часть B самодостаточна и выносится в отдельный дизайн без потери смысла.

---

## 1. Что случилось (история бага, реальный прод-инцидент)

Оператор **Nigora** (telegram_id `8600100901`, SIP-линия в БД `call_bot.managers` = `11365`) жаловалась: жмёт «📞 Позвонить», но обратного вызова от Unitalk не приходит, карточка крутит «звоним…», потом «звонок потерян».

Диагностика на проде (`ssh bots-prod`, всё только чтение):
- В логах на каждый её звонок: `unitalk_request` → `unitalk_response status=200` → `call_initiated`, через ~13 сек `unitalk_history_response` → `call_lost` (warning). **Ни одного webhook `CALL_NEW`** по линии 11365.
- Для рабочих операторов (Sabina `3895`, Zaynab `1893`) на каждый `call_initiated` мгновенно приходит `CALL_NEW from:"<их линия>"`.
- История Unitalk за день (`POST https://api.unitalk.cloud/api/history/get`): по линии 11365 — **0 звонков**, при 128 у 3895 и 96 у 1893.

**Прямой запрос к Unitalk** (`POST {api_url}/phones/directCall?sip=11365&number=...`) вернул:

```
HTTP=200
BODY={"status":"Error","message":"Sip not ready","rus":null,"data":null}
```

**Бизнес-причина инцидента (уже устранена оператором):** в софтфоне Нигоры была прописана **чужая SIP-линия (Оноры, 1299)** вместо её 11365 → линия 11365 у Unitalk висела «Не в сети» → `Sip not ready`. После выбора правильной линии звонки сразу пошли (`CALL_NEW from:"11365"` появились в логах, история показала реальные звонки). Это НЕ часть фикса — это уже исправлено вручную.

**Что осталось как баг в КОДЕ (предмет этой фазы):** бот не показал Нигоре понятную причину. Вместо «линия не в сети» он молча показал «звоним…» → «звонок потерян». Пришлось лезть в логи прода. Так быть не должно.

---

## 2. Корневая причина в коде (одна точка)

Unitalk на ошибки `directCall` отвечает **HTTP 200** и кладёт ошибку в **тело** ответа:
- Успех: `{"status":"Success","message":"Called"}`
- Ошибка: `{"status":"Error","message":"Sip not ready" | "Sip not found" | "Wrong phone"}`

А клиент бота проверяет **только HTTP-код**. Файл `call_bot/services/unitalk_service.py`, метод `direct_call` (≈ строки 92-117):

```python
logger.info("unitalk_request", sip=sip, meta=meta)

response = await self._client.post(
    f"{self._api_url}/phones/directCall",
    params={"sip": sip, "number": number, "meta": meta},
    headers={"Authorization": self._api_token},
)

if response.status_code >= 500:
    logger.warning("unitalk_server_error", status=response.status_code, body=response.text, sip=sip)
    response.raise_for_status()

if response.status_code >= 400:           # ← Unitalk вернул 200 → ветка НЕ срабатывает
    _handle_api_error(response, sip=sip, number=number)

logger.info("unitalk_response", status=response.status_code, sip=sip, meta=meta)
```

`_handle_api_error` (строки 24-48) уже умеет маппить `message` на доменные исключения:

```python
if message == "Sip not found":  raise SipNotFoundError(sip=sip)
if message == "Sip not ready":  raise SipNotReadyError(sip=sip)
if message == "Wrong phone":    raise WrongPhoneError(phone=number)
raise UnitalkError(message or f"Unitalk API error: {response.status_code}")
```

Но раз `response.status_code` для бизнес-ошибок = **200**, ветка `>= 400` не вызывается, `_handle_api_error` **никогда не дёргается**, исключение не поднимается. Метод досрочно «успешно» возвращается → `CallService.call` уходит в ветку `else: error = None` → `set_calling` → карточка «звоним…».

**Вся остальная цепочка обработки УЖЕ ПОСТРОЕНА ПРАВИЛЬНО** — ломается только этот детект.

---

## 3. Цепочка «как должно быть» (всё уже есть в коде)

1. `direct_call` поднимает `SipNotReadyError` / `SipNotFoundError` / `WrongPhoneError` / `UnitalkError`.
2. `call_bot/services/call_service.py`, метод `call` (строки 77-114) ловит каждое:
   - `SipNotFoundError` → `CallError.SIP_NOT_FOUND` (logger.error)
   - `SipNotReadyError` → `CallError.SIP_BUSY` (logger.warning)
   - `WrongPhoneError` → `CallError.WRONG_PHONE` (logger.error) + `move_to_trash(reason="dead_number")`
   - `UnitalkError` → `CallError.API_DOWN` (logger.error)
   - затем `set_error(...)` + `return ContactState(before_call_error=error)`
3. `call_bot/features/trainee/render_card.py` (строки 126-134): если `before_call_error is not None` → рисует карточку-ошибку с текстом `ContactCardTemplates.call_error_text(...)`, кнопка 📞 остаётся (кроме WRONG_PHONE).
4. Тексты: `call_bot/features/trainee/templates/contact_card.py`, словарь `_CALL_ERROR_MAP` (строки 242-246):
   - `sip_not_found` → `call_error_no_sip` → «🛑 Ваш SIP номер не работает»
   - `sip_busy` → `call_error_sip_busy` → «⚠️ Линия занята, попробуйте через пару минут»
   - `wrong_phone` → `call_error_wrong_phone` → «⚠️ Номер неверный, обзванивайте следующих»
   - `api_down` (fallback) → `call_error_generic` → «⚠️ Проблемы с телефонией, попробуйте через полчаса»

Enum `CallError` (`call_bot/models/enums.py:45-50`): `SIP_NOT_FOUND`, `SIP_BUSY`, `WRONG_PHONE`, `API_DOWN`. **Новые значения НЕ нужны.**

**Вывод:** один фикс детекта → все 4 ошибки «до звонка» начинают показываться.

---

## 4. Исправление №1 — детект по телу (ГЛАВНОЕ)

В `direct_call` детектить ошибку по **телу** ответа, а не только по HTTP-коду. Существующие ветки 5xx и ≥400 СОХРАНИТЬ (на случай, если Unitalk когда-нибудь начнёт отдавать корректные коды).

**Было:**
```python
if response.status_code >= 500:
    logger.warning("unitalk_server_error", status=response.status_code, body=response.text, sip=sip)
    response.raise_for_status()

if response.status_code >= 400:
    _handle_api_error(response, sip=sip, number=number)

logger.info("unitalk_response", status=response.status_code, sip=sip, meta=meta)
```

**Стало:**
```python
if response.status_code >= 500:
    logger.warning("unitalk_server_error", status=response.status_code, body=response.text, sip=sip)
    response.raise_for_status()

try:
    data = response.json()
except ValueError as exc:                          # защита: успешное тело внезапно не-JSON
    raise UnitalkError(f"Unitalk non-JSON response: {response.status_code}") from exc

if response.status_code >= 400 or data.get("status") == "Error":
    _handle_api_error(response, sip=sip, number=number)

logger.info(
    "unitalk_response",
    status=response.status_code,
    body_status=data.get("status"),
    sip=sip,
    meta=meta,
)
```

Тонкости (обязательно соблюсти):
- Признак ошибки — строго `data.get("status") == "Error"`. **НЕ** `!= "Success"` — так неожиданный формат успешного ответа не превратится ложно в ошибку (fail-safe к успеху).
- `response.json()` вызывать ТОЛЬКО после guard'а `>= 500` (на 5xx тело может быть не-JSON; `raise_for_status` уже выйдет раньше) и обернуть в `try/except ValueError` → `UnitalkError` (см. §10 — иначе `JSONDecodeError` улетит необработанным мимо `CallService.call`).
- `UnitalkError` уже импортирован в модуле (используется в `_handle_api_error`).
- `_handle_api_error` внутри сам делает `response.json()` и читает `message` — менять его не нужно. Он также логирует `unitalk_error_response` (warning) с телом — это и есть запись в error-topic.
- Retry-декоратор `@stamina.retry(on=(httpx.HTTPStatusError, httpx.ConnectError))` не трогаем: доменные исключения не входят в `on`, значит ретраев на бизнес-ошибках не будет (правильно).

---

## 5. Исправление №2 — тест-гэп (КРИТИЧНО, это и есть причина «незамеченности»)

Файл `tests/call_bot/services/test_unitalk_service.py`, класс `TestDirectCall`. Существующие тесты `test_sip_not_found`, `test_sip_not_ready`, `test_wrong_phone` мокают ответ с **HTTP 400**:

```python
response = httpx.Response(400, json={"status": "Error", "message": "Sip not ready"}, request=...)
```

Прод отдаёт **200**. Поэтому тесты зелёные, а прод сломан — тесты написаны под несуществующий в реальности код 400.

**Что сделать (TDD red→green):**
1. Поменять в этих трёх тестах `400` → `200`. На текущем (несфиксенном) коде они станут **КРАСНЫМИ** (исключение не поднимется) — это доказывает баг.
2. Применить фикс из §4 → тесты станут **ЗЕЛЁНЫМИ**.
3. Добавить НОВЫЙ тест `test_success_body_is_success_no_raise`: HTTP 200 + `{"status":"Success","message":"Called"}` → исключения нет, `client.post` вызван. (`test_success` уже близок — убедиться, что он остаётся валидным.)
4. (Желательно) Параметризовать три ошибки одним тестом `@pytest.mark.parametrize` по `(message, expected_exception)` с HTTP 200, чтобы зафиксировать контракт «200 + status:Error → доменное исключение».
5. Новый тест `test_non_json_success_body_raises_unitalk_error`: HTTP 200 с не-JSON телом (например `httpx.Response(200, text="<html>")`) → ожидаем `UnitalkError` (защита из §4).
6. Новый тест `test_success_no_status_field`: HTTP 200 + `{"message":"Called"}` (без `status`) → исключения нет (fail-safe к успеху).

Так же проверить `tests/call_bot/services/test_call_service.py`:
- Моки `direct_call` поднимают исключения напрямую (мокается `CallInitiator`), поэтому HTTP-код там ни при чём — этих правок, скорее всего, не требует, но **прочитать и подтвердить**.
- Убедиться (или добавить) тест: `SipNotReadyError` → `ContactState(before_call_error=SIP_BUSY)`, НЕ `mark_called`.
- Убедиться (или добавить) тест на новое прод-поведение: `WrongPhoneError` → вызывается `move_to_trash(contact_id, trash_reason="dead_number", trashed_by=0)` + `before_call_error=WRONG_PHONE` (это поведение теперь реально достижимо).

Тесты на навигацию (§6b) — в `tests/call_bot/features/trainee/test_render.py` (там уже тесты `format_card_text`/`build_card_keyboard`):
- `before_call_error == WRONG_PHONE` → клавиатура содержит ТОЛЬКО «◀️ К списку» (`action="back"`), нет «Позвонить».
- `before_call_error in {SIP_NOT_FOUND, SIP_BUSY, API_DOWN}` → клавиатура содержит И «📞 Позвонить» И «◀️ К списку».

---

## 6. Исправление №3 — текст для «линия не в сети» (по решению владельца)

Сейчас `SipNotReadyError` → `SIP_BUSY` → «⚠️ Линия занята, попробуйте через пару минут». В инциденте Нигоры причина была не «занята», а «линия не в сети / выбран чужой SIP», и текст «попробуйте через пару минут» уводит не туда (оператор будет ждать вместо проверки софтфона).

`SIP_BUSY` порождается ТОЛЬКО из `SipNotReadyError` (проверено: `call_service.py:86-92` — единственный источник; результат «BUSY» после звонка — это отдельный `call_result_busy`). Значит можно просто переписать текст метода `call_error_sip_busy` без новых enum-значений.

**Выбранный текст (RU/UZ)** — обновить `call_bot/features/trainee/templates/contact_card.py::call_error_sip_busy`:

```python
@staticmethod
def call_error_sip_busy() -> str:
    return _t(
        ru="🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети»",
        uz="🛑 Liniya tarmoqda yo'q — softfonda o'z liniyangiz tanlangani va «Tarmoqda» holati turganini tekshiring",
    )
```

**РЕШЕНИЕ ВЛАДЕЛЬЦА (2026-06-01): выбран ПОДРОБНЫЙ текст выше — финал.** Короткий вариант не используем.

Обязательно: каждый templates-файл несёт UZ-тест через `_lang_var.set("uz")` (правило templates.md §11). Проверить/обновить соответствующий тест UZ-ветки для `call_error_sip_busy`.

---

## 6b. Исправление №3.5 — кнопка «◀️ К списку» на карточках ошибок ДО звонка (НАВИГАЦИЯ)

**Почему в этой фазе:** список и карточка трейни — это ОДНО «главное сообщение», редактируемое туда-сюда (`batch.py::handle_on_back` перерисовывает список в тот же `main_msg_id`). Сейчас в ветке `before_call_error` (`render_card.py:127-134`) `show_back` НЕ выставляется ни для одной ошибки → у карточки WRONG_PHONE кнопок НЕТ ВООБЩЕ (`show_call=False` + нет back) → трейни в ТУПИКЕ (выход только через переключение вкладки или /start). До нашего фикса эта ветка была недостижима (200 глотался); фикс делает её живой, поэтому экран-ловушку чиним здесь же.

**Правка** — `call_bot/features/trainee/render_card.py`, ветка `before_call_error` (≈ строки 127-134): добавить `show_back=True`.

```python
# ERROR state (before_call_error set, no result yet)
if call_state.before_call_error is not None:
    return card_text, CardFlags(
        has_result=True,
        result_text=ContactCardTemplates.call_error_text(
            call_state.before_call_error.value,
        ),
        show_call=call_state.before_call_error != CallError.WRONG_PHONE,
        show_back=True,                       # ← НОВОЕ: всегда даём выход в список
    )
```

Результат по кнопкам:
- **WRONG_PHONE** → только «◀️ К списку» (звонок не предлагаем — номер битый).
- **SIP_NOT_FOUND / SIP_BUSY / API_DOWN** → «📞 Позвонить» + «◀️ К списку».

Проверки безопасности (подтверждено по коду):
- `on_back` (`TraineeAction(action="back")`) уже зарегистрирован в `batch.py` — новых хендлеров не нужно.
- После `move_to_trash` контакт читается из `contacts_trash` через fallback в `contact_repo.get` (строки 58-90), поэтому повторное открытие карточки из списка не падает.
- В списке такой контакт уже помечается обработанным/красным: `render_batch.py::_is_processed` возвращает `True` при `before_call_error == WRONG_PHONE`, `contact_button_style` → `danger`. Согласовано.

---

## 7. Исправление №4 — спек-синк (ФИНАЛЬНАЯ задача фазы, MANDATORY)

Файл `docs/call/trainee/call.md`. Там уже есть раздел «Ошибки ДО звонка (CallError)» (строки 119-126) с таблицей. Обновить:
- Строку `SIP_BUSY` — новый текст «Линия не в сети — …» вместо «Линия занята».
- Добавить пояснение для НЕ-технического читателя: эти ошибки появляются на карточке **мгновенно** при нажатии «Позвонить», когда звонок даже не начался (в отличие от результатов после звонка). Без кода/HTTP/JSON — простыми словами (правило spec-sync: «100% поведения, для менеджера, без технических терминов»).
- **Кнопки на карточке ошибки:** у всех ошибок «до звонка» теперь есть «◀️ К списку»; у WRONG_PHONE это единственная кнопка (звонок не предлагается), у SIP/телефонии — «Позвонить» + «К списку». Обновить колонку 📞/кнопок в таблице строки 90 и 119-126.
- Если где-то в спеке утверждается, что ошибки «не показываются» / иной старый текст — привести в соответствие.

НЕ трогать: разделы про результаты ПОСЛЕ звонка (нет денег, занято, не берёт трубку и т.д.) — они не меняются.

---

## 8. Файлы, затрагиваемые фазой

| Файл | Что меняем |
|---|---|
| `call_bot/services/unitalk_service.py` | детект ошибки по телу (`data["status"] == "Error"`) в `direct_call` + `body_status` в лог |
| `call_bot/features/trainee/render_card.py` | `show_back=True` в ветке `before_call_error` (навигация, §6b) |
| `call_bot/features/trainee/templates/contact_card.py` | текст `call_error_sip_busy` (RU/UZ) |
| `tests/call_bot/services/test_unitalk_service.py` | 400→200 в 3 тестах + success-body + non-json + no-status тесты + параметризация |
| `tests/call_bot/features/trainee/test_render.py` | клавиатура карточек ошибок (WRONG_PHONE = только back; SIP/API = call+back) |
| `tests/call_bot/features/trainee/test_templates.py` | UZ-ветка нового текста `call_error_sip_busy` |
| `docs/call/trainee/call.md` | спек-синк (финальная задача) |

Возможные дополнительные тесты (на усмотрение Plan): тест на `CallService.call`, что при `SipNotReadyError` возвращается `ContactState(before_call_error=SIP_BUSY)` — вероятно уже есть в `test_call_service.py`, проверить.

---

## 9. Что НЕ входит в фазу (out of scope)

- Результаты ПОСЛЕ звонка (история/webhook) — работают, не трогаем.
- Любые изменения SIP-конфигурации операторов / админка Unitalk — это операторская часть, не код.
- Phase 83 (SIP cause codes FAIL/18/31/65) — отдельная фаза.
- Изменение enum `CallError` — не нужно.
- **`get_call_history` (`unitalk_service.py:124-177`) НЕ трогаем в этой фазе.** У него та же конструкция «детект только по HTTP-коду» (`>= 400`), НО: (а) история в проде отвечает корректно (видели реальные `count/calls`); (б) контракт у history ДРУГОЙ — успех/пустота описывается `{"count":N,"calls":[...],"warning":...}`, а не `{"status":"Success"|"Error"}`. Признака `status:Error` в history-ответах мы не наблюдали. Если когда-нибудь history начнёт отдавать ошибки с HTTP 200 + телом — это будет отдельный баг (тогда `data.get("calls", [])` вернёт `[]` → ложный `call_lost`). **Зафиксировано как возможный follow-up, не делаем сейчас.**

---

## 10. Pre-mortem / краевые случаи

- **(ВАЖНО) `response.json()` теперь выполняется и на успешном 200.** Раньше на успехе тело не парсилось вовсе; теперь парсится ВСЕГДА (чтобы прочитать `status`). Новый риск: если успешное тело окажется не-JSON/пустым → `json.JSONDecodeError` (подкласс `ValueError`). Этот тип НЕ входит в `@stamina.retry(on=(httpx.HTTPStatusError, httpx.ConnectError))` и НЕ ловится в `CallService.call` (там только `SipNot*/WrongPhone/UnitalkError`) → улетит как необработанное исключение наверх (middleware → error-topic, юзер получит generic). **Рекомендуемое усиление (включить в фикс §4):** обернуть парсинг —
  ```python
  try:
      data = response.json()
  except ValueError as exc:
      raise UnitalkError(f"Unitalk non-JSON response: {response.status_code}") from exc
  ```
  Это даёт `CallError.API_DOWN` → «Проблемы с телефонией» вместо необработанного падения (правило «no silent failure», error-handling.md §3). На directCall тело всегда JSON (подтверждено живым запросом ошибки), так что путь редкий, но дешёвый в защите.
- **(НОВОЕ ПРОД-ПОВЕДЕНИЕ — ПОДТВЕРЖДЕНО ВЛАДЕЛЬЦЕМ 2026-06-01) Авто-корзина по «Wrong phone» остаётся.** Сейчас `WrongPhoneError` фактически никогда не срабатывал (200 глотался). После фикса ответ `{"status":"Error","message":"Wrong phone"}` → `CallService.call` → `move_to_trash(contact_id, trash_reason="dead_number", trashed_by=0)` + `CallError.WRONG_PHONE` (карточка красная, без 📞, только «◀️ К списку», контакт `called`). **Решение владельца: ОСТАВИТЬ как есть (Вариант 1 — бот сам убирает кривой номер в корзину).** Кода менять НЕ нужно — текущее поведение `call_service.py:106-114` сохраняется. Этот фикс лишь делает его реально достижимым.
- **(КОНТЕКСТ) Архивная плашка «мёртвый номер» практически не появляется.** Блок «🗑 Ранее была в архиве» (`render_card_trash.py` + `contact_phone_repo.get_archive_history_by_contact`) матчится ПО НОМЕРУ телефона (`contact_phones_trash.phone = contact_phones.phone`). Авто-возврата из корзины в коде НЕТ (проверено — restore/untrash отсутствует). Значит причина «мёртвый номер» (`trash_reason="dead_number"`) в плашке покажется только если ТОТ ЖЕ битый номер снова станет активным контактом — что для битого номера практически не случается. Это защитный fallback (`render_card_trash._disposition_label`), не нормальный поток. НЕ документировать в спеке как обычный сценарий; сам блок «Ранее была в архиве» реален, но срабатывает по другим причинам (re-import ранее отклонённого кандидата). НИЧЕГО не меняем — просто фиксируем понимание.
- **(ПОБОЧНЫЙ ПЛЮС) Меньше ложных `call_lost`.** Ошибочные кейсы больше НЕ входят в состояние «звоним» → история через ~13 сек не опрашивается → warning `call_lost` для этих случаев исчезает. Ожидаемое уменьшение шума в логах, не регрессия.
- **(ЧЕСТНОСТЬ ПО ФАКТУ) Форма успешного тела не наблюдалась живьём в этой сессии.** Живьём подтверждено только тело ОШИБКИ: `HTTP 200 + {"status":"Error","message":"Sip not ready","rus":null,"data":null}`. Успех `{"status":"Success","message":"Called"}` — из теста `test_success` и заметки `reference_unitalk_call_not_delivered`. Детект `== "Error"` безопасен независимо от формы успеха. После деплоя executor пусть подтвердит форму успеха по новому лог-полю `body_status` на проде.
- **Неизвестный `message` при `status:Error`.** `_handle_api_error` уже падает в `raise UnitalkError(message)` → `CallError.API_DOWN` → «Проблемы с телефонией». Корректно.
- **Двойной `response.json()`** (в `direct_call` и внутри `_handle_api_error`). httpx кэширует прочитанное тело — повторный `.json()` безопасен. Не рефакторить ради микро-оптимизации.
- **Успешный ответ без поля `status`.** Тогда `data.get("status") != "Error"` → считаем успехом (как сейчас). Fail-safe к успеху — безопасно.
- **Ретраи не множат звонок.** На «200 + status:Error» httpx-исключения нет → `@stamina.retry` не срабатывает; `_handle_api_error` поднимает доменное исключение с первой попытки (не в наборе `on`) → повторного `directCall` не будет. Двойного реального звонка не возникнет.
- **Регрессия по логам.** Поведенческие логи (logging.md §4) сохраняются: `unitalk_request` всегда, далее либо `unitalk_error_response`(warning)+исключение, либо `unitalk_response`. `call_initiated` теперь НЕ логируется при ошибке (правильно — звонка не было). Уровни логов в `call_service` не меняем (SipNotReady=warning — операторская, юзер видит карточку; SipNotFound/WrongPhone/API_DOWN=error — идут в error-topic).
- **Mock parity / E2E.** Новых вызовов Telegram API / новых типов апдейтов фаза НЕ добавляет → `tests/mock_server/` и `/mock-sync` не трогаем. E2E-проверка: замокать `CallInitiator.direct_call`, чтобы поднимало `SipNotReadyError`, и проверить, что карточка рендерит текст ошибки (а не «звоним…»).

---

## 11. Проверка на проде после деплоя (read-only, безопасно)

`directCall` на НЕзарегистрированную линию возвращает `Sip not ready` ДО набора — реальный звонок НЕ размещается, телефон никому не звонит. Поэтому повторить безопасно:

```
curl -s -o /tmp/u.json -w 'HTTP=%{http_code}\n' \
  -X POST 'https://api.unitalk.cloud/api/phones/directCall?sip=<заведомо_офлайн_линия>&number=<любой>&meta=diag' \
  -H 'Authorization: <CALL__UNITALK_API_TOKEN из api-контейнера>'
cat /tmp/u.json    # ожидаем {"status":"Error","message":"Sip not ready"}
```

Главная функциональная проверка — ручная: на офлайн-линии нажать «Позвонить» в боте и увидеть на карточке текст «Линия не в сети — …» вместо «звоним…». (E2E через mock_server: замокать `CallInitiator.direct_call` так, чтобы поднималось `SipNotReadyError`, и проверить рендер карточки.)

---

## 12. Цикл разработки (из CLAUDE.md / development-plan.md)

1. **Design** — этот файл. ✅
2. **Plan** — прочитать в ГЛАВНОМ контексте: `CLAUDE.md`, `.claude/rules/development-plan.md`, этот дизайн и релевантные скиллы (как минимум `python-testing-strategies`, `error-handling-patterns`, `test-quality`, `telegram-features`, `structured-logging`; решить по остальным). Написать `docs/plans/2026-06-01-unitalk-error-detection.md` с TDD-шагами + audit trail (какие скиллы прочитаны/пропущены и почему).
3. **Execute** — `superpowers:executing-plans`, по шагам, TDD (red→green).
4. **Post-work** (чистая сессия, строгий порядок): `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.

**Скоуп тестов:** `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s).

**По завершении фазы:** удалить её строку из таблицы backlog в `.claude/rules/development-plan.md` (правило Phase completion).

---

## 13. Резюме для занятого читателя

- **1 строка детекта** в `direct_call`: ошибка = `data["status"] == "Error"`, а не только HTTP ≥ 400 (+ защита `json()`). → оживают все 4 ошибки «до звонка».
- **1 строка навигации** в `render_card.py`: `show_back=True` в ветке `before_call_error` → у карточек ошибок появляется «◀️ К списку» (WRONG_PHONE иначе = тупик).
- **Тесты:** 3 теста `direct_call` меняют `400`→`200` (red→green) + success/non-json тесты + тесты клавиатуры карточек ошибок.
- **1 текст** `call_error_sip_busy` → ПОДРОБНЫЙ «🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети»» (RU/UZ) — ФИНАЛ, выбран владельцем.
- **Спек-синк** `docs/call/trainee/call.md` (текст + кнопки на карточках ошибок).
- Новых ошибок/enum НЕ заводим. Результаты после звонка НЕ трогаем.
- **Решение владельца (ЗАКРЫТО 2026-06-01):** авто-корзина по «Wrong phone» (битый номер) — ОСТАВИТЬ как есть (бот сам в корзину). Кода не меняем.
- **Все решения приняты — дизайн (Часть A) закрыт, готов к шагу Plan.**

---
---

# ЧАСТЬ B — Баг: краш кнопок «в корзину» (PK-коллизия `contacts_trash`)

> Самодостаточный раздел. Реальный прод-инцидент 2026-06-01 (Sabina). Диагностирован полностью по логам прода + состоянию БД. Все номера строк — на 2026-06-01, ПЕРЕПРОВЕРИТЬ перед правкой.

## B0. TL;DR (для занятого читателя)

- **Симптом:** трейни жмёт диспозицию-в-корзину («Мужчина» / «Не интересно» / «Не существует» / «Неправильный номер») — карточка не меняется, контакт не уходит в корзину. Кнопка «молчит».
- **Причина:** `contacts_trash.id` — это PRIMARY KEY, и с миграции 005 туда кладётся ИСХОДНЫЙ id контакта. У 1359 живых контактов id уже занят в корзине (две независимые последовательности id пересеклись). Повторная вставка того же id → `UniqueViolationError` → необработанное исключение → кнопка не срабатывает.
- **Бизнес-смысл (решение владельца 2026-06-01):** архив (корзина) — это **журнал для аналитики**. Один контакт может попадать в архив СКОЛЬКО УГОДНО раз, с одинаковыми или разными причинами. Аналитика строится по номеру + дате/причине.
- **Фикс:** дать `contacts_trash` собственный суррогатный ключ `trash_id`; колонку `id` оставить как (теперь НЕ уникальный) номер контакта; телефоны архива привязать к `trash_id`. → дубли разрешены, краш исчезает, все три пути в корзину чинятся одной правкой функции `move_to_trash`.
- **Объём:** 1 миграция (`012`, только БД + перепривязка) + новая версия `move_to_trash` (в той же миграции) + 2 правки SQL-чтения в репозиториях + тесты + спек-синк. Python-хендлеры НЕ меняются.

## B1. Симптом (реальный прод-инцидент)

Sabina (`telegram_id 8542208463`) после успешного звонка жмёт диспозиции «Мужчина» (`wrong_gender`) / «Не интересно» (`rejected`). В логах прода (`ssh bots-prod`, только чтение):

```
{"event":"disposition_selected","contact_id":1249,"telegram_id":8542208463,"disposition":"wrong_gender",...}
{"event":"Answer to callback query id=...","user_id":8542208463}        ← спиннер гаснет
{"event":"unhandled_error","level":"error",...
  asyncpg.exceptions.UniqueViolationError:
    duplicate key value violates unique constraint "contacts_trash_pkey"
    DETAIL:  Key (id)=(1249) already exists.}
```

Стек: `on_disposition` (`call_bot/features/trainee/handlers/disposition.py:98`) → `_on_disposition` (:50) → `DispositionService.apply_disposition` (`call_bot/services/disposition_service.py:76`) → `ContactRepository.move_to_trash` (`call_bot/repositories/contact_repo.py:341`) → RPC `call_bot.move_to_trash` → PK-коллизия.

Проверка БД на проде для id 1249 / 1293 / 1414: каждый существует ОДНОВРЕМЕННО в живой `contacts` (status=called, назначен Sabina) И в `contacts_trash` (trashed_at 2026-04-09, reason wrong_number). Колбэк «отвечается» (поэтому спиннер гаснет), но рендер карточки и перенос в корзину не происходят → для трейни «кнопка не работает».

## B2. Корневая причина

- `contacts_trash.id bigint` исходно (миграция 001) был `GENERATED ALWAYS AS IDENTITY PRIMARY KEY` — корзина выдавала своим записям СОБСТВЕННУЮ последовательность id (1, 2, 3, …), не связанную с id живого контакта. Коллизий быть не могло.
- Миграция **005** (`005_archive_preserve_id.sql`) сделала `ALTER COLUMN id DROP IDENTITY` и заменила `move_to_trash`, чтобы он клал в корзину ИСХОДНЫЙ id контакта (`INSERT ... (id, ...) VALUES (v_contact.id, ...)`). Цель: чтобы `candidate_events.contact_id` продолжал указывать на (теперь архивную) запись и история «Потенциальных» читалась после архивации.
- Следствие: за месяцы старая последовательность корзины успела набить id-ы 1…6646 (на проде сейчас `max(contacts_trash.id)=8362`). Живые контакты лежат в том же диапазоне (`max(contacts.id)=8373`). **1359 живых контактов имеют id, уже занятый в корзине** (это РАЗНЫЕ люди — просто номер id совпал между двумя последовательностями).
- Любая отправка такого контакта в корзину после миграции 005 → `INSERT` его id в `contacts_trash`, где этот id уже есть → нарушение `contacts_trash_pkey`.

Распределение по тренерам (живые контакты, которые крашнутся при отправке в корзину): Sabina 429, Zaynab 240, Nigora 171 (на 2026-06-01).

## B3. Все пути в корзину — одна функция (поэтому фикс один)

Все три места зовут ОДНУ SQL-функцию `call_bot.move_to_trash` → фикс функции лечит сразу всё:

| № | Путь | Файл (на 2026-06-01) | Триггер |
|---|---|---|---|
| 1 | Обзвон — 4 кнопки корзины | `call_bot/services/disposition_service.py:76` (`TRASH_DISPOSITIONS`) | Мужчина / Не интересно / Не существует / Неправильный номер |
| 2 | Обзвон — авто-корзина при звонке | `call_bot/services/call_service.py:108` | Unitalk `Wrong phone` → `trash_reason="dead_number"` (это путь из Части A §10) |
| 3 | Потенциальные — архивация кандидата | `potential/services/archive_service.py:117` → `move_to_trash_on_conn` (`contact_repo.py:421`) | архивация в пайплайне (любая причина) |

`TRASH_DISPOSITIONS` = `{REJECTED, WRONG_GENDER, NOT_EXISTS, WRONG_NUMBER}` (`call_bot/models/enums.py:108-115`).

**ВАЖНО — одна SQL-функция на все 3 пути.** В Python ДВЕ обёртки, но обе зовут ОДНУ и ту же RPC `SELECT call_bot.move_to_trash($1,$2,$3)`:
- `ContactRepository.move_to_trash` (`contact_repo.py:341-342`, через пул) — пути №1 и №2;
- `ContactRepository.move_to_trash_on_conn` (`contact_repo.py:421-442`, на переданном соединении внутри транзакции) — путь №3 (Потенциальные).

Поэтому достаточно заменить SQL-функцию (B6 шаг 7) — **обе обёртки и все 3 пути чинятся автоматически, Python-методы НЕ меняем**. Новая функция с `RETURNING trash_id` корректно работает и внутри открытой транзакции `move_to_trash_on_conn`.

**НЕ путь в корзину (НЕ падает, не трогаем):** авто-архив после 5 недозвонов подряд (`apply_disposition` RPC, `001_init.sql`) делает только `UPDATE ... status='archived'` в живой `contacts` — в `contacts_trash` НЕ пишет. Контакт остаётся в живой таблице, исключается из очереди по событию. Коллизии нет.

## B4. Что читает «номер контакта» из архива (нельзя просто удалить колонку `id`)

Колонка `id` в `contacts_trash` (исходный номер контакта) читается в ДВУХ местах — поэтому её НЕ удаляем, лишь снимаем роль уникального ключа:

1. **`ContactRepository.get_by_id_any`** (`call_bot/repositories/contact_repo.py:57-105`) — открытие карточки по номеру: сначала ищет в `contacts`, при отсутствии — в `contacts_trash WHERE id = $1`. Нужно для повторного открытия карточки уже отправленного в корзину контакта (используется в т.ч. навигацией Части A §6b).
2. **`ContactPhoneRepository.get_archive_history_by_contact`** (`call_bot/repositories/contact_phone_repo.py:34-88`) — плашка «🗑 Ранее была в архиве»: матчит архив ПО ТЕЛЕФОНУ (`cpt.phone = cp.phone`), джойнит запись архива и считает кол-во. Внутри — `LEFT JOIN LATERAL` к `candidate_events` по `e.contact_id = ct.id` (номер контакта), чтобы вытащить текстовую причину архивации «Потенциальных».

**Вывод:** номер нужен обоим чтениям, но УНИКАЛЬНОСТЬ номера НЕ нужна ни одному — оба корректно работают и при повторах. Уникальность была нужна лишь как цель FK для телефонов — её заменяем суррогатным ключом.

## B5. Решение (выбрано владельцем 2026-06-01)

Архив = append-only журнал. Конкретно:
1. Добавить в `contacts_trash` суррогатный ключ **`trash_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY`** — у каждой записи архива свой уникальный номер строки.
2. Колонку **`id` оставить** (исходный номер контакта), снять с неё PRIMARY KEY → **повторы РАЗРЕШЕНЫ**. Добавить обычный (не-уникальный) индекс на `id` (его читают оба места из §B4).
3. Телефоны архива (`contact_phones_trash.contact_trash_id`) привязать к **`trash_id`**, а не к номеру контакта. FK перенацелить.
4. `move_to_trash` теперь вставляет запись (id = номер контакта, без конфликта), берёт сгенерированный `trash_id`, привязывает к нему телефоны.

Имя колонки `id` НЕ меняем (переименование требует двух деплоев по database.md §19 и сломало бы задеплоенный код) — снимаем только ключ.

## B5.1 DRY / переиспользование — анализ проведён, новых абстракций НЕ создаём

Проверено grep'ом по всем проектам (2026-06-01). Переиспользование архива УЖЕ построено правильно — добавлять нечего:
- **Одна корзина на всё:** существует ровно ОДНА пара таблиц `call_bot.contacts_trash` + `call_bot.contact_phones_trash`. У `visa` / `ad_telegram` / `qa` своих trash/archive-таблиц НЕТ.
- **Одна SQL-функция:** `call_bot.move_to_trash` — единственная точка записи в корзину (B3). Чиним её — чинятся все потребители. Это и есть single source of truth.
- **Cross-project boundary уже корректен:** `potential` НЕ импортирует `call_bot` напрямую (это запрещено по «Monorepo boundaries»). Он зависит от Protocol `ContactArchiveWriter` в `libs/repositories/protocols.py:65` (метод `move_to_trash_on_conn`), а конкретную реализацию (`call_bot`-репозиторий) подставляет Dishka. Часть B меняет реализацию за Protocol — сигнатура Protocol НЕ меняется, потребитель не трогается.

**Вывод: новую «общую фичу архива» в `libs/` НЕ создаём.** Это была бы спекулятивная абстракция (CLAUDE.md «No speculative abstraction» / YAGNI): trash-таблица одна, правило «извлекай на третьей копии» не выполнено. Часть B правит существующие single-source точки (одна SQL-функция + два запроса чтения) и НЕ вводит дублирования. Если в будущем у visa/ad появится СВОЯ корзина с тем же паттерном (суррогат + исходный номер) — тогда и вынести общий хелпер (это явный follow-up, не сейчас).

## B6. Миграция `012_trash_surrogate_key.sql` (точный SQL)

Положить файл в `db/migrations/call_bot/012_trash_surrogate_key.sql`. Раннер (`db/migrate.py`) применяет в транзакции, под advisory-lock, в порядке имени. Идемпотентна (guard по наличию колонки `trash_id`).

```sql
-- 012_trash_surrogate_key.sql
-- Bug fix: contacts_trash.id was the PRIMARY KEY holding the preserved
-- contact id (since 005). Re-archiving a contact whose id already exists in
-- trash -> UniqueViolation -> trash-disposition buttons crash. Archive must be
-- an append-only journal: one contact may be archived many times (same or
-- different reasons; analytics group by contact number + date/reason).
-- Give contacts_trash a surrogate PK (trash_id); keep `id` as the now
-- NON-UNIQUE original contact number; re-point contact_phones_trash FK to
-- trash_id. Idempotent (guard on trash_id column existence).
SET search_path = call_bot, public;

DO $$
DECLARE
    v_fk_name text;
BEGIN
    -- Idempotency guard.
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = 'call_bot'
          AND table_name = 'contacts_trash'
          AND column_name = 'trash_id'
    ) THEN
        RETURN;
    END IF;

    -- 1. Drop FK contact_phones_trash.contact_trash_id -> contacts_trash.id
    --    (auto-named by Postgres; look up dynamically, like migration 005).
    SELECT conname INTO v_fk_name
    FROM pg_constraint
    WHERE conrelid = 'call_bot.contact_phones_trash'::regclass
      AND contype = 'f'
      AND confrelid = 'call_bot.contacts_trash'::regclass;
    IF v_fk_name IS NOT NULL THEN
        EXECUTE format(
            'ALTER TABLE call_bot.contact_phones_trash DROP CONSTRAINT %I',
            v_fk_name
        );
    END IF;

    -- 2. Drop old PK on id (the preserved contact number).
    ALTER TABLE call_bot.contacts_trash DROP CONSTRAINT contacts_trash_pkey;

    -- 3. Add surrogate identity + make it PK (IDENTITY backfills existing rows
    --    with unique sequential values; implies NOT NULL).
    ALTER TABLE call_bot.contacts_trash
        ADD COLUMN trash_id bigint GENERATED ALWAYS AS IDENTITY;
    ALTER TABLE call_bot.contacts_trash
        ADD CONSTRAINT contacts_trash_pkey PRIMARY KEY (trash_id);

    -- 4. Index the now-non-unique contact number (read paths still query it:
    --    get_by_id_any WHERE id=$1; candidate_events join e.contact_id=ct.id).
    CREATE INDEX IF NOT EXISTS idx_contacts_trash_contact_number
        ON call_bot.contacts_trash (id);

    -- 5. Remap phones. contact_trash_id currently holds the contact number
    --    (== old contacts_trash.id, which is UNIQUE today because it was the
    --    PK) -> set it to the matching surrogate. 1:1, unambiguous.
    UPDATE call_bot.contact_phones_trash cpt
    SET contact_trash_id = ct.trash_id
    FROM call_bot.contacts_trash ct
    WHERE cpt.contact_trash_id = ct.id;

    -- 6. Re-add FK to the surrogate.
    ALTER TABLE call_bot.contact_phones_trash
        ADD CONSTRAINT contact_phones_trash_contact_trash_id_fkey
        FOREIGN KEY (contact_trash_id)
        REFERENCES call_bot.contacts_trash (trash_id) ON DELETE CASCADE;
END
$$;

-- 7. Replace move_to_trash: id is no longer a key (gets the contact number,
--    duplicates allowed); link phones to the generated trash_id. Body is
--    otherwise identical to the live 007 version (keeps source +
--    ad_first_called_at). CREATE OR REPLACE is idempotent.
CREATE OR REPLACE FUNCTION call_bot.move_to_trash(
    p_contact_id bigint,
    p_reason text,
    p_by bigint
) RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_contact call_bot.contacts%ROWTYPE;
    v_trash_id bigint;
BEGIN
    SELECT * INTO v_contact FROM call_bot.contacts WHERE id = p_contact_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    INSERT INTO call_bot.contacts_trash (
        id, name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status, last_call_cause,
        source, ad_first_called_at
    ) VALUES (
        v_contact.id, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status, v_contact.last_call_cause,
        v_contact.source, v_contact.ad_first_called_at
    )
    RETURNING trash_id INTO v_trash_id;

    INSERT INTO call_bot.contact_phones_trash (
        contact_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    )
    SELECT
        v_trash_id, phone, country_code, is_primary,
        has_telegram, telegram_username, has_whatsapp, created_at
    FROM call_bot.contact_phones
    WHERE contact_id = p_contact_id;

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;
```

**Существующие 1359 коллизий обезвреживаются автоматически** — после фикса повторная вставка того же номера просто создаёт новую строку с новым `trash_id`. Разовая чистка данных НЕ нужна.

## B7. Правки кода чтения (ровно 2 SQL-запроса; Python-логика не меняется)

### B7.1 `call_bot/repositories/contact_phone_repo.py` — `get_archive_history_by_contact` (строки 50-77)

Джойн записи архива теперь по суррогату; счёт записей — `DISTINCT trash_id` (каждая архивация считается отдельно — это и есть аналитика «сколько раз в архиве»); джойн к `candidate_events` ОСТАЁТСЯ по номеру контакта (`ct.id`, т.к. `candidate_events.contact_id` хранит исходный номер).

**Стало:**
```sql
WITH matched AS (
    SELECT DISTINCT ct.trash_id, ct.id AS contact_number, ct.trash_reason, ct.trashed_at
    FROM call_bot.contact_phones cp
    JOIN call_bot.contact_phones_trash cpt ON cpt.phone = cp.phone
    JOIN call_bot.contacts_trash ct ON ct.trash_id = cpt.contact_trash_id
    WHERE cp.contact_id = $1
)
SELECT m.trash_reason,
       m.trashed_at,
       ce.reason_code,
       ce.full_ru,
       ce.full_uz,
       count(*) OVER () AS total
FROM matched m
LEFT JOIN LATERAL (
    SELECT e.payload->>'reason_code' AS reason_code,
           e.payload->>'full_ru'     AS full_ru,
           e.payload->>'full_uz'     AS full_uz
    FROM call_bot.candidate_events e
    WHERE e.contact_id = m.contact_number
      AND e.event_type = 'contact_archived'
    ORDER BY e.created_at DESC
    LIMIT 1
) ce ON true
ORDER BY m.trashed_at DESC
LIMIT 1
```

Изменения против текущего (строки 51-76): `SELECT DISTINCT ct.id` → `SELECT DISTINCT ct.trash_id, ct.id AS contact_number`; `JOIN ... ct ON ct.id = cpt.contact_trash_id` → `ct.trash_id = cpt.contact_trash_id`; в LATERAL `e.contact_id = m.id` → `e.contact_id = m.contact_number`. Возвращаемые поля (`trash_reason, trashed_at, reason_code, full_ru, full_uz, total`) и `ArchiveHistory(...)` — БЕЗ изменений. Обновить docstring (упоминание «preserved trash id == old contact id» больше не описывает дедуп — теперь дедуп по `trash_id`).

### B7.2 `call_bot/repositories/contact_repo.py` — `get_by_id_any` trash-fallback (строки 75-82)

Номер теперь не уникален в корзине → детерминированно берём САМУЮ СВЕЖУЮ архивную запись.

**Стало:**
```sql
SELECT
    id, name, city, age, height, weight,
    children_count, cesarean_count, blood_type,
    last_call_status, trashed_at
FROM call_bot.contacts_trash
WHERE id = $1
ORDER BY trashed_at DESC
LIMIT 1
```

Единственное изменение — добавить `ORDER BY trashed_at DESC LIMIT 1`. Остальное (заполнение дефолтов, `Contact.model_validate`) — без изменений.

> **ФАКТ (проверено 2026-06-01):** `get_by_id_any` на текущий момент вызывается ТОЛЬКО из тестов (`tests/call_bot/repositories/test_contact_repo_get_by_id_any.py`) — ни один прод-хендлер/сервис его не зовёт (Part A §6b ошибочно называла его «contact_repo.get» в навигации; на деле «◀️ К списку» возвращает к списку, а не переоткрывает архивную карточку). Поэтому эта правка НЕ может сломать прод-поведение — она correctness-защита на случай дублей номера, если метод когда-нибудь подключат. Без `ORDER BY` `fetchrow` вернул бы произвольную из дублей-строк. Дёшево и правильно — оставляем в скоупе.

> Перепроверить grep'ом, что других читателей колонок `contacts_trash` / `contact_phones_trash.contact_trash_id` нет: на 2026-06-01 их ровно два (B7.1, B7.2) + функция `move_to_trash`. Новые места — обработать аналогично.

## B8. Тесты (TDD, red→green)

Repo-тесты на реальном Postgres (`pytestmark = pytest.mark.xdist_group("call_bot_db")`):
1. **`test_move_to_trash_same_contact_id_twice_no_error`** (RED на текущем коде): создать контакт, `move_to_trash`, затем создать НОВЫЙ контакт с тем же id, который уже в корзине (либо напрямую вставить в `contacts_trash` строку с фиксированным номером, затем `move_to_trash` живого контакта с тем же номером) → ДВЕ строки в `contacts_trash` с одинаковым `id`, разными `trash_id`, без исключения. На несфиксенном коде — `UniqueViolationError` (доказывает баг). После 012 — зелёный.
2. **`test_move_to_trash_links_phones_to_correct_record`**: заархивировать один и тот же номер дважды с разными телефонами → телефоны каждой записи привязаны к её `trash_id` (нет перемешивания).
3. **`get_by_id_any` при дублирующемся номере** → возвращает запись с НАИБОЛЕЕ СВЕЖИМ `trashed_at`.
4. **`get_archive_history_by_contact` count**: контакт, чей телефон совпадает с N архивными записями (N архиваций одного номера) → `count == N` (а не 1). Покрывает регрессию старого `DISTINCT ct.id`.
5. **`get_archive_history_by_contact` — текстовая причина «Потенциальных»**: запись архива с событием `contact_archived` в `candidate_events` (по номеру) → `reason_code/full_ru/full_uz` подтягиваются (джойн по `contact_number` жив).
6. **Хендлер/E2E (happy-path бага):** диспозиция-в-корзину на контакте, чей id уже есть в `contacts_trash` → карточка перерисована (красная/обработана), контакт удалён из `contacts`, добавлен в `contacts_trash`, исключения нет. Можно через `disposition_service` integration-тест или E2E `e2e_bot`.
7. **Потенциальные:** `ArchiveService` архивирует кандидата, чей id уже в корзине → успех, без коллизии (путь №3).

Существующие тесты на `move_to_trash` / archive / `get_archive_history` — прогнать, поправить ожидания под суррогатный ключ.

## B9. Спек-синк (ФИНАЛЬНАЯ задача части B, MANDATORY)

Точные файлы найдены grep'ом (2026-06-01) — НЕ искать заново, обновить ИМЕННО эти:

1. **`docs/potential/db-schema.md`** — технический schema-референс (исключение из «без колонок»: в нём уже перечислены таблицы/PK/колонки). Это ГЛАВНЫЙ таргет. Найти описание `contacts_trash` (упоминается на строках ~48 «→ archived (событие contact_archived + move_to_trash)» и ~274 «Девушка уходит в архив (contacts_trash)»). Добавить/обновить: у `contacts_trash` теперь суррогатный PK `trash_id` (`bigint identity`); колонка `id` — это исходный номер контакта, БОЛЬШЕ НЕ уникальна (один контакт может иметь несколько строк-архиваций); `contact_phones_trash.contact_trash_id` ссылается на `trash_id`. Кратко указать rationale: append-only журнал, дубли разрешены, краш PK устранён.
2. **`docs/potential/terminal.md` §1.5 «What happens after archive» + §1.6 «Archive event»** — бизнес-поведение архивации кандидата. Добавить НЕ-технический пункт (RU/UZ, STRICT-RULE стиль файла): кандидата можно отправлять в архив повторно; каждая отправка — отдельная запись, прежние сохраняются (для аналитики причин/дат). Если где-то в файле подразумевается «архив один раз» — привести в соответствие.
3. **Плашка «🗂 Ранее была в архиве (N раз)»** — счётчик `N` теперь честно отражает число ОТДЕЛЬНЫХ архиваций (раньше схлопывал по номеру). Бизнес-описание плашки живёт в плане `docs/plans/2026-05-29-ad3-batch-injection-design.md:82-85` (модель `ArchiveHistory(reason, archived_at, count)`); постоянного бизнес-спека этой плашки в `docs/call/` НЕТ (проверено grep'ом — «Ранее была» встречается только в планах). Если Plan-сессия сочтёт нужным — добавить короткий пункт про плашку в `docs/call/trainee/contact-funnel.md` (раздел про карточку обзвона). НО: создавать новый бизнес-спек плашки — НЕ обязательная часть этого бага (плашка существовала и до него); ограничиться пунктами 1–2 достаточно для spec-sync. Это явно отмеченный опциональный пункт, НЕ повод изобретать новый документ.

НЕ трогать `CLAUDE.md` / `.claude/rules/*`. Spec-sync — только `docs/<project>/`.

## B10. Файлы, затрагиваемые Частью B

| Файл | Что меняем |
|---|---|
| `db/migrations/call_bot/012_trash_surrogate_key.sql` | НОВЫЙ: суррогат `trash_id`, снять PK с `id`, индекс на `id`, перенацелить FK телефонов, новая `move_to_trash` |
| `call_bot/repositories/contact_phone_repo.py` | `get_archive_history_by_contact` — джойн по `trash_id`, count по `DISTINCT trash_id`, LATERAL по `contact_number` |
| `call_bot/repositories/contact_repo.py` | `get_by_id_any` trash-fallback — `ORDER BY trashed_at DESC LIMIT 1` |
| `tests/call_bot/repositories/...` | тесты B8 (#1–#5) |
| `tests/call_bot/services/...` или E2E | тесты B8 (#6, #7) |
| `docs/call/` и/или `docs/potential/` | спек-синк (B9) |

Python-хендлеры, `disposition_service.py`, `call_service.py`, `archive_service.py`, модель `ArchiveHistory`, протоколы — **НЕ меняются** (сигнатура RPC `move_to_trash(contact_id, reason, by)` та же).

## B11. Pre-mortem / краевые случаи

- **Backwards-read compat (database.md §19).** Прод — один `api`-контейнер (`main.md` «single process, single worker»), деплой = stop-old → start-new, БЕЗ rolling-overlap. Миграция 012 применяется на старте НОВОГО контейнера до обслуживания. Колонка `id` сохраняется → задеплоенный (старый) код, читающий `contacts_trash.id` и `get_by_id_any`, НЕ падает. Старый `get_archive_history` (джойн `ct.id = cpt.contact_trash_id`) в окне деплоя вернёт пусто (cpt уже перемаплен на суррогат), но НЕ крашнется — допустимо по §19 (нет краша), окно — секунды.
- **Remap однозначен** именно сейчас: `contacts_trash.id` сегодня уникален (это PK), поэтому `cpt.contact_trash_id = ct.id` — строго 1:1. Дубли появятся только ПОСЛЕ фикса. Если миграцию отложить и накопятся дубли в `id` — remap станет неоднозначным; но дубли невозможны, пока стоит PK, так что порядок безопасен.
- **FK-индекс уже есть** (`idx_contact_phones_trash_contact_id` на `contact_trash_id`) — после перенацеливания FK он продолжает покрывать join/cascade. `idx_contact_phones_trash_phone` тоже на месте (миграция 011). Новый индекс нужен только на `contacts_trash(id)` (теряет PK-индекс).
- **`candidate_events` НЕ имеет FK на contacts** (снят в 005) — наш фикс это не затрагивает; джойн по номеру (`e.contact_id = ct.id`) остаётся валиден, т.к. `id` (номер) сохраняется.
- **Идемпотентность.** Guard по наличию колонки `trash_id` → повторный прогон DO-блока ничего не делает; `CREATE OR REPLACE FUNCTION` безопасен при повторе. Свежая БД: 001 создаёт таблицы → 012 рестуктурирует (на пустых таблицах remap = 0 строк).
- **Транзакция.** `migrate.py` оборачивает файл в транзакцию + advisory lock → весь рестрак атомарен; при ошибке откат целиком.
- **`GENERATED ALWAYS AS IDENTITY` при ADD COLUMN** на непустой таблице — Postgres backfill'ит уникальные значения всем существующим строкам; IDENTITY подразумевает NOT NULL (требование PK выполнено).
- **Часть A × Часть B.** Путь «Wrong phone → move_to_trash(dead_number)» (A §10, B путь №2) после B перестаёт быть потенциальной миной на коллизирующих номерах. Порядок реализации A/B не важен. Заметка A §10 про «архивная плашка dead_number почти не появляется» остаётся в силе.
- **Аналитика.** Цель владельца (много записей на номер, считается по номеру+дате+причине) достигается: `count(*) OVER ()` по `DISTINCT trash_id` теперь честно отражает число архиваций; группировка для отчётов — обычным SQL по `contacts_trash` (номер `id`, `trashed_at`, `trash_reason`).

## B11.1 Полная перепроверка совместимости (grep по всему репо, 2026-06-01)

Прогнан grep по `call_bot/ potential/ qa/ libs/ visa/ ad_telegram/ db/`. Карта ВСЕХ мест, касающихся `contacts_trash` / `contact_phones_trash`:

| Место | Что делает | Влияние фикса |
|---|---|---|
| `contact_phone_repo.py:54-55` `get_archive_history_by_contact` | джойн архива по номеру + count; вызывается из `trainee_card_service.py:54` (плашка «Ранее была в архиве») | **меняем** (B7.1); единственный прод-вызыватель |
| `contact_repo.py:75-82` `get_by_id_any` | fallback-чтение по номеру | **меняем** (B7.2); вызывается **ТОЛЬКО из тестов** — прод-поведение не затрагивается |
| `call_bot/models/contact_trash.py` `ContactTrash` (поле `id:int`, `frozen`) | Pydantic-модель строки корзины | **НЕ трогаем** — модель НИГДЕ не используется (grep: 0 конструкций/`model_validate`); вдобавок Pydantic v2 по умолчанию игнорирует лишние поля → новая колонка `trash_id` её бы не сломала, даже если подключат |
| `potential/services/archive_service.py:117` → `move_to_trash_on_conn` (`contact_repo.py:421`) | путь №3 в корзину | **НЕ трогаем** — сигнатура RPC та же |
| `render_card_trash.py` / `templates/archive.py` `archive_block(description, archived_at, count)` | рисуют плашку архива (берут `archive.count`) | **НЕ трогаем** — питон-логика та же; `count` лишь становится точнее (DISTINCT по `trash_id`) |
| миграции 001/005/007/011 | историческое определение схемы/функции | контекст |

**Чужие FK на `contacts_trash`:** РОВНО ОДИН — `contact_phones_trash.contact_trash_id REFERENCES contacts_trash(id)` (`001_init.sql:86`), его перенацеливаем на `trash_id` (B6 шаги 1/6). Больше ни одна таблица не ссылается. `candidate_events` FK на `contacts` снят в 005 (на `contacts_trash` его и не было).

**Прямых `INSERT INTO contacts_trash` в коде НЕТ** — единственная запись через функцию `move_to_trash`. QA-ассистент (`qa/`) таблицу в коде не запрашивает (grep: 0).

**Итог совместимости:** прод-поведение меняет ровно одна правка чтения (B7.1, плашка архива — лишь точнее count) + миграция (B6). B7.2 — correctness-защита в test-only методе. Всё остальное (хендлеры, сервисы, модели, протоколы, рендер) не затрагивается.

**Узкое горлышко.** Миграция: `ADD COLUMN ... IDENTITY` (rewrite) + `UPDATE` перепривязки на крошечных таблицах (~6672 строки) в одной транзакции под advisory-lock → блокировка миллисекунды-секунды. Рантайм: `RETURNING trash_id` ничтожен; history-запрос той же стоимости; новый индекс `idx_contacts_trash_contact_number(id)` покрывает оба чтения; новых N+1/фуллсканов нет.

**Что executor ОБЯЗАН перепроверить перед правкой:** номера строк (на 2026-06-01) + grep'ом подтвердить, что читателей `contacts_trash` / `contact_trash_id` по-прежнему ровно два (B7.1, B7.2) + функция; если появился третий — обработать аналогично.

## B12. Цикл разработки (Часть B)

Если Часть B идёт ОТДЕЛЬНОЙ фазой — она самодостаточна (§B0–§B11). Если вместе с Частью A — добавить её шаги в общий план. В обоих случаях:
1. **Plan** — прочитать в главном контексте `CLAUDE.md`, `.claude/rules/development-plan.md`, этот дизайн и скиллы (минимум: `postgres-patterns`, `python-testing-strategies`, `error-handling-patterns`, `test-quality`; решить по остальным) + audit trail.
2. **Execute** — TDD: сначала RED-тест B8#1, затем миграция 012 + правки чтения → GREEN.
3. **Post-work** (чистая сессия, строгий порядок): `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`.
4. **Деплой** — `git merge master → main` после чистого аудита; миграция 012 применится на старте.
5. **По завершении** — удалить строку фазы из backlog в `.claude/rules/development-plan.md` (правило Phase completion). Backlog-строку Phase 84 НЕ редактировать в рамках дизайна (запрет на правку `.claude/rules/*`); при разделении на отдельную фазу новую строку добавляет владелец/Plan вручную.

**Решение владельца (ЗАКРЫТО 2026-06-01):** архив — журнал, дубли номера разрешены, суррогатный ключ `trash_id`. Часть B готова к шагу Plan.
