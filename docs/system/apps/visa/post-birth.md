# После родов — сбор данных

## Зачем
После родов собираем контакты девушки, медицинские данные, и планируем повторное участие.

## Таблицы

### `post_birth_records`
```
post_birth_records
├ id: uuid PK
├ girl_id: uuid FK → girls
├ program_id: uuid FK → programs
├ birth_date: date
├ cesarean: boolean
├ can_return: boolean
├ available_from: date (nullable — если can_return = true)
├ no_return_reason: text (nullable — если can_return = false)
├ created_at: timestamptz
```

### `post_birth_phones`
```
post_birth_phones
├ id: uuid PK
├ post_birth_id: uuid FK → post_birth_records
├ phone: text NOT NULL
├ created_at: timestamptz
```

Телефоны в отдельной таблице — может быть 1–5 номеров.

## Связи
- `girl_id` → `girls.id`
- `program_id` → `programs.id` (после какой программы родила)
- `post_birth_id` → `post_birth_records.id` (номера привязаны к записи)

## Валидация телефона
- Библиотека `phonenumbers` (Google)
- Парсинг + валидация: `phonenumbers.parse(number, "UZ")` → `is_valid_number()`
- Минимум 1 номер обязателен

## Заполняется
В флоу "✅ Родила" в `archive.md` — сразу после подтверждения родов, пошагово.

## При возврате девушки
- `can_return = true` + `available_from` → при добавлении через ➕ проверяем дату
- `can_return = false` → "⚠️ Не может вернуться: {причина}"
