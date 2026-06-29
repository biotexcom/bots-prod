# Phase 11 — Import Service Rework: Design
## Overview
Полная переработка `ImportService`: phonenumbers-валидация, 21 проверка (fail fast), enum'ы, csv.Sniffer, кодировка, батч-дедупликация.
## Подход: Pipeline
`import_csv()` — оркестратор из 4 шагов. Чистые функции — module-level. Async — только метод класса.
```python
async def import_csv(self, content: bytes) -> ImportResult:
    text = _decode(content)
    headers, rows = _parse_csv(text)
    parsed = _validate_rows(headers, rows)
    return await self._dedup_and_insert(parsed)
```
## Enum'ы (`models/enums.py`)
Три новых `StrEnum`:
- `BloodType` — `I+`, `I-`, `II+`, `II-`, `III+`, `III-`, `IV+`, `IV-`, `не знаю`
- `City` — 14 областей Узбекистана (Ташкент, Андижанская, ... Каракалпакстан)
- `CesareanCount` — `0`, `1`, `2`, `больше`
Валидация через предвычисленные `frozenset` значений. Модель `Contact` остаётся `str` (БД хранит текст).
## `_decode(content: bytes) -> str`
Проверки 1–3 из спеки.
- Пустой `content` → `ImportValidationError("Пустой файл")`
- Пробуем `utf-8-sig` → если `UnicodeDecodeError` → `windows-1251` → ошибка
- `str.strip()`, проверка на пустоту после strip
## `_parse_csv(text: str) -> tuple[list[str], list[list[str]]]`
Проверки 4–10. Используем `csv.reader` (не DictReader) — полный контроль над количеством колонок.
- `csv.Sniffer().sniff(text, delimiters=",;")` → разделитель. `csv.Error` → ошибка (4, 5)
- Первая строка — заголовки: `strip().lower()` каждый (6)
- Дубли в заголовках → ошибка (7)
- `phone` не найден → ошибка (8)
- Неизвестная колонка → ошибка (9)
- Нет строк после заголовков → ошибка (10)
- Возвращаем `(headers, data_rows)`
## `_validate_rows(headers, rows) -> list[dict[str, object]]`
Проверки 11–21. Fail fast — первая ошибка останавливает.
Для каждой строки (row_num начиная с 2):
- `len(row) != len(headers)` → ошибка (11)
- Создаём `dict(zip(headers, row))`, применяем `_sanitize()` к каждому значению
- phone пустой → ошибка (12)
- phone невалидный через `phonenumbers.parse(phone, "UZ")` + `is_valid_number()` → ошибка (13)
- Нормализация: `phonenumbers.format_number(parsed, E164)`
- phone дубль внутри файла (проверяем `seen_phones: set[str]`) → ошибка (14)
- int поля: не число / дробное (`"." in value`) → ошибка (15)
- Диапазоны: age 0–100, height 0–250, weight 0–300, children_count 0–20 → ошибка (16)
- blood_type не в `_BLOOD_TYPE_VALUES` → ошибка (17)
- city не в `_CITY_VALUES` → ошибка (18)
- cesarean_count не в `_CESAREAN_COUNT_VALUES` → ошибка (19)
- name > 100 символов → ошибка (20)
- source > 20 символов → ошибка (21)
Возвращаем `list[dict[str, object]]` — валидированные строки.
### Константы диапазонов
```python
_INT_RANGES: dict[str, tuple[int, int]] = {
    "age": (0, 100),
    "height": (0, 250),
    "weight": (0, 300),
    "children_count": (0, 20),
}
```
### Формат ошибки
```
❌ Строка 5: height "999" — допустимо 0–250

Формат CSV:
- Обязательно: phone
- Опционально: name, city, age, height, weight, children_count, cesarean_count, blood_type, source
```
`ImportValidationError(message, row=row_num)` — row опциональный (None для ошибок уровня файла/заголовков).
Шаблон ошибки: `_error_with_hint(msg: str) -> str` — добавляет блок "Формат CSV" к сообщению.
## `_dedup_and_insert(self, rows) -> ImportResult`
Шаги 22–23.
1. Собираем все телефоны: `phones = [row["phone"] for row in rows]`
2. Один запрос: `existing = await self._reader.get_existing_phones(phones)`
3. Фильтруем: `new_rows = [r for r in rows if r["phone"] not in existing]`
4. `imported = await self._writer.bulk_insert(new_rows)` если есть что вставлять
5. `skipped = len(rows) - len(new_rows)`
6. Возвращаем `ImportResult(total=len(rows), imported=imported, skipped=skipped)`
## Изменения в протоколе и репозитории
### `ContactReader` — новый метод
```python
async def get_existing_phones(self, phones: list[str]) -> set[str]: ...
```
### `ContactRepository` — реализация
```python
async def get_existing_phones(self, phones: list[str]) -> set[str]:
    if not phones:
        return set()
    response = await self._table().select("phone").in_("phone", phones).execute()
    return {row["phone"] for row in response.data}
```
## Изменения в `ImportResult`
Убираем `errors: list[str]` — при fail fast ошибок нет (одна ошибка = исключение). Остаётся:
```python
@dataclass(frozen=True, slots=True)
class ImportResult:
    total: int
    imported: int
    skipped: int
```
## Изменения в шаблонах (`AdminTemplates`)
- `import_result()` — убрать параметр `errors`, обновить текст
- `import_error()` — принимает `message: str`, добавляет подсказку формата CSV
## Изменения в обработчике (`admin_upload`)
- Убрать `errors` из вызова `AdminTemplates.import_result()`
- Ошибка ловится в `admin_error_handler` через `ImportValidationError` — уже работает
## Новая зависимость
`phonenumbers` — добавить в `pyproject.toml`
## CSV injection защита
Без изменений — `_sanitize()` уже strip'ит `=`, `+`, `-`, `@`, `\t`, `\r`. Переносим как есть.
## Что НЕ меняется
- `Contact` модель — `city`, `blood_type`, `cesarean_count` остаются `str` в БД
- `ContactWriter.bulk_insert()` — интерфейс тот же
- `BatchService`, `CallResultService` — не затронуты
- `ImportProvider` — инжектирует тот же `ImportService`
