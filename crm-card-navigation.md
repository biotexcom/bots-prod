# CRM Карточка контакта — Навигация и флоу

## Навигация — итоговая схема

```
Компактная карточка
  ├── [📋 Подробнее]
  │     ├── [✏️ Имя]      → ввод имени → назад
  │     ├── [✏️ Телефоны]
  │     │     ├── [➕ Добавить]  → номер → TG? → ник? → WA? → готово
  │     │     ├── [1️⃣ Изменить]
  │     │     │     ├── [📞 Номер]         → новый номер → готово
  │     │     │     ├── [📱 Telegram]      → да/нет → ник → готово
  │     │     │     ├── [💬 WhatsApp]      → да/нет → готово
  │     │     │     ├── [⭐ Основной]      → переключено
  │     │     │     └── [🗑 Удалить]       → подтверждение → готово
  │     │     └── [◀️ Назад]
  │     ├── [✏️ Медицина]  → группа → дети → КС → готово
  │     └── [◀️ Назад]
  ├── [📞 Звонить]    → звонок по основному номеру
  └── [💬 Написать]   → выбор шаблона → выбор канала → открывается
```

---

## Компактная карточка

### Новый контакт (только номер)

```
👩 Новый контакт
📞 +998901234567

[✏️ Заполнить] [📞 Звонить] [💬 Написать]
```

### Частично заполнено

```
👩 Мухаббатхон
📞 +998901234567

[✏️ Заполнить] [📞 Звонить] [💬 Написать]
```

### Полная карточка

```
👩 Мухаббатхон А., 27
📍 Ташкент | 165 см | 58 кг
📞 +998901234567 ⭐📱💬
🏥 II+ | Дети: 2 (КС: 1)

[📋 Подробнее] [📞 Звонить] [💬 Написать]
```

**Правило:** `[✏️ Заполнить]` превращается в `[📋 Подробнее]` когда основные поля заполнены.

### Правила отображения

- Нет данных = нет строки
- Строка максимум 35 символов (мобильный экран)
- Длинное имя: имя полностью, фамилия сокращённо (`Мухаббатхон А., 27`)
- Один номер на строку
- Иконки: ⭐ основной, 📱 Telegram, 💬 WhatsApp

---

## Подробная карточка

Открывается по кнопке `[📋 Подробнее]` или `[✏️ Заполнить]`

```
👩 Мухаббатхон Абдурахманова, 27 лет

📞 Телефоны:
  1. +998901234567 ⭐📱💬
     TG: @dilnoza_k
  2. +998907654321 💬
  3. +998903334455

🏥 Медицина:
  II+ | Дети: 2 (КС: 1)

[✏️ Имя] [✏️ Телефоны] [✏️ Медицина]
[◀️ Назад]
```

---

## Флоу: Телефоны

### Просмотр телефонов

```
Менеджер нажал [✏️ Телефоны]
    ↓
📞 Телефоны Мухаббатхон:

  1. +998901234567 ⭐📱💬
     TG: @dilnoza_k
  2. +998907654321 💬
  3. +998903334455

[➕ Добавить]
[1️⃣ Изменить] [2️⃣ Изменить] [3️⃣ Изменить]
[◀️ Назад]
```

### Добавление первого номера

```
Менеджер нажал [➕ Добавить]
    ↓
"Отправьте номер телефона:"
    ↓
Менеджер: +998901234567
    ↓
"Есть ли Telegram на этом номере?"
[✅ Да] [❌ Нет]
    ↓
Менеджер: ✅ Да
    ↓
"Введите Telegram ник (или пропустите):"
[⏭ Пропустить]
    ↓
Менеджер: @dilnoza_k
    ↓
"Есть ли WhatsApp на этом номере?"
[✅ Да] [❌ Нет]
    ↓
Менеджер: ✅ Да
    ↓
✅ Номер добавлен как основной:
  1. +998901234567 ⭐📱💬 (@dilnoza_k)

[➕ Ещё номер] [◀️ Назад к карточке]
```

**Первый номер всегда автоматически ⭐ основной.**

### Добавление второго номера

```
Менеджер нажал [➕ Ещё номер]
    ↓
"Отправьте номер телефона:"
    ↓
Менеджер: +998907654321
    ↓
"Есть ли Telegram?" [✅ Да] [❌ Нет]
    ↓
❌ Нет
    ↓
"Есть ли WhatsApp?" [✅ Да] [❌ Нет]
    ↓
✅ Да
    ↓
✅ Номер добавлен:
  1. +998901234567 ⭐📱💬 (@dilnoza_k)
  2. +998907654321 💬

[➕ Ещё номер] [◀️ Назад к карточке]
```

### Изменение конкретного номера

```
Менеджер нажал [2️⃣ Изменить]
    ↓
📞 Номер 2: +998907654321 💬

Что изменить?
[📞 Номер] [📱 Telegram] [💬 WhatsApp]
[⭐ Сделать основным]
[🗑 Удалить]
[◀️ Назад]
```

### Сделать основным

```
Менеджер нажал [⭐ Сделать основным]
    ↓
✅ +998907654321 теперь основной номер

  1. +998901234567 📱💬 (@dilnoza_k)
  2. +998907654321 ⭐💬
  3. +998903334455

[1️⃣ Изменить] [2️⃣ Изменить] [3️⃣ Изменить]
[◀️ Назад]
```

Звёздочка ⭐ переместилась. Старый основной стал обычным.

### Добавить Telegram к существующему номеру

```
Менеджер нажал [3️⃣ Изменить]
    ↓
📞 Номер 3: +998903334455
  Нет мессенджеров

[📞 Номер] [📱 Telegram] [💬 WhatsApp]
[⭐ Сделать основным]
[🗑 Удалить]
[◀️ Назад]
    ↓
Менеджер нажал [📱 Telegram]
    ↓
"Есть Telegram на +998903334455?"
[✅ Да] [❌ Убрать]
    ↓
✅ Да
    ↓
"Введите ник (или пропустите):"
[⏭ Пропустить]
    ↓
Менеджер: ⏭ Пропустить
    ↓
✅ Telegram добавлен:
  3. +998903334455 📱

[◀️ Назад к номеру]
```

### Изменить сам номер

```
Менеджер нажал [📞 Номер]
    ↓
"Текущий: +998907654321"
"Отправьте новый номер:"
[❌ Отмена]
    ↓
Менеджер: +998901112233
    ↓
✅ Номер изменён:
  2. +998901112233 ⭐💬

[◀️ Назад к номеру]
```

### Удаление номера

```
Менеджер нажал [🗑 Удалить]
    ↓
"Удалить +998903334455?"
[✅ Да, удалить] [❌ Отмена]
    ↓
✅ Да, удалить
    ↓
✅ Номер удалён

  1. +998901234567 📱💬 (@dilnoza_k)
  2. +998907654321 ⭐💬

[➕ Добавить]
[1️⃣ Изменить] [2️⃣ Изменить]
[◀️ Назад]
```

**Ограничения:**
- Нельзя удалить единственный номер
- Нельзя удалить ⭐ основной (сначала назначь другой основным)
- Максимум 3 номера

---

## Флоу: Кнопка «Написать»

### С выбором шаблона

```
Менеджер нажал [💬 Написать]
    ↓
"Выберите шаблон:"

[👋 Первый контакт]
[📞 Напомнить о звонке]
[📋 Запросить документы]
    ↓
Менеджер нажал [👋 Первый контакт]
    ↓
"Куда отправить?"

[📱 TG @dilnoza_k]
[💬 WA +998901234567]
[💬 WA +998907654321]
    ↓
Нажал → открылся мессенджер → текст шаблона уже вставлен
→ менеджер нажимает "Отправить"
```

### URL-кнопки с предзаполненным текстом

- WhatsApp: `https://wa.me/998901234567?text=Ассалому%20алайкум...`
- Telegram: `https://t.me/dilnoza_k`

---

## Флоу: Медицина

### Заполнение

```
Менеджер нажал [✏️ Медицина]
    ↓
🏥 Медицина Мухаббатхон:
  Не заполнено

[🩸 Группа крови] [👶 Дети] [◀️ Назад]
    ↓
Менеджер нажал [🩸 Группа крови]
    ↓
"Выберите группу крови:"
[I+] [I-] [II+] [II-]
[III+] [III-] [IV+] [IV-]
    ↓
Менеджер: II+
    ↓
✅ Группа крови: II+

[🩸 Группа крови] [👶 Дети] [◀️ Назад]
    ↓
Менеджер нажал [👶 Дети]
    ↓
"Сколько детей?"
[0] [1] [2] [3] [4+]
    ↓
Менеджер: 2
    ↓
"Были ли кесарево сечения?"
[❌ Нет, все ЕР] [1 КС] [2 КС] [3+ КС]
    ↓
Менеджер: 1 КС
    ↓
✅ Медицина обновлена:
  II+ | Дети: 2 (КС: 1)

[🩸 Группа крови] [👶 Дети] [◀️ Назад]
```

---

## Флоу: Имя

### Заполнение

```
Менеджер нажал [✏️ Имя]
    ↓
"Введите ИМЯ девушки:"
    ↓
Менеджер: Мухаббатхон
    ↓
"Введите ФАМИЛИЮ (или пропустите):"
[⏭ Пропустить]
    ↓
Менеджер: Абдурахманова
    ↓
"Возраст (или пропустите):"
[⏭ Пропустить]
    ↓
Менеджер: 27
    ↓
"Город (или пропустите):"
[⏭ Пропустить]
    ↓
Менеджер: Ташкент
    ↓
✅ Данные сохранены:
👩 Мухаббатхон Абдурахманова, 27 лет
📍 Ташкент

[✏️ Рост/Вес] [◀️ Назад к карточке]
```

### Рост и вес

```
Менеджер нажал [✏️ Рост/Вес]
    ↓
"Введите рост (см):"
[⏭ Пропустить]
    ↓
Менеджер: 165
    ↓
"Введите вес (кг):"
[⏭ Пропустить]
    ↓
Менеджер: 58
    ↓
✅ Сохранено: 165 см | 58 кг

[◀️ Назад к карточке]
```

---

## Модели данных

```python
class Phone(BaseModel):
    number: str
    label: Literal["primary", "secondary"] = "secondary"
    has_telegram: bool = False
    has_whatsapp: bool = False
    telegram_username: str | None = None

    @property
    def icons(self) -> str:
        result = ""
        if self.label == "primary":
            result += "⭐"
        if self.has_telegram:
            result += "📱"
        if self.has_whatsapp:
            result += "💬"
        return result

    def short(self, index: int) -> str:
        return f"  {index}. {self.number} {self.icons}".strip()

    def detailed(self, index: int) -> str:
        line = f"  {index}. {self.number} {self.icons}"
        if self.telegram_username:
            line += f"\n     TG: {self.telegram_username}"
        return line


class GirlContacts(BaseModel):
    phones: list[Phone] = []

    @property
    def primary(self) -> Phone | None:
        return next((p for p in self.phones if p.label == "primary"), None)

    def add(self, phone: Phone) -> None:
        if not self.phones:
            phone.label = "primary"
        if len(self.phones) >= 3:
            raise ValueError("Максимум 3 номера")
        self.phones.append(phone)

    def set_primary(self, index: int) -> None:
        for i, p in enumerate(self.phones):
            p.label = "primary" if i == index else "secondary"

    def remove(self, index: int) -> None:
        phone = self.phones[index]
        if phone.label == "primary":
            raise ValueError("Сначала назначьте другой основным")
        if len(self.phones) <= 1:
            raise ValueError("Нельзя удалить единственный номер")
        self.phones.pop(index)


class MedicalInfo(BaseModel):
    blood_type: str | None = None
    children_count: int | None = None
    cesarean_count: int = 0


class Girl(BaseModel):
    id: int
    first_name: str | None = None
    last_name: str | None = None
    age: int | None = None
    city: str | None = None
    height: int | None = None
    weight: int | None = None
    contacts: GirlContacts = GirlContacts()
    medical: MedicalInfo = MedicalInfo()
```

---

## Форматирование карточки

```python
MAX_LINE = 35

def format_name(first: str | None, last: str | None, age: int | None) -> str:
    if not first:
        return "👩 Новый контакт"
    if last:
        full = f"{first} {last}"
        if age:
            full_with_age = f"{full}, {age}"
        else:
            full_with_age = full
        if len(full_with_age) <= 33:
            return f"👩 {full_with_age}"
        else:
            short = f"{first} {last[0]}."
            if age:
                short += f", {age}"
            return f"👩 {short}"
    else:
        if age:
            return f"👩 {first}, {age}"
        return f"👩 {first}"


def format_compact_card(girl: Girl) -> str:
    lines = []

    # Имя
    lines.append(format_name(girl.first_name, girl.last_name, girl.age))

    # Город + физические
    location_parts = []
    if girl.city:
        location_parts.append(girl.city)
    if girl.height:
        location_parts.append(f"{girl.height} см")
    if girl.weight:
        location_parts.append(f"{girl.weight} кг")
    if location_parts:
        loc_line = f"📍 {' | '.join(location_parts)}"
        if len(loc_line) > MAX_LINE:
            # Разбиваем на две строки
            lines.append(f"📍 {girl.city}" if girl.city else "")
            phys = []
            if girl.height:
                phys.append(f"{girl.height} см")
            if girl.weight:
                phys.append(f"{girl.weight} кг")
            if phys:
                lines.append(f"📏 {' | '.join(phys)}")
        else:
            lines.append(loc_line)

    # Телефон основной
    primary = girl.contacts.primary
    if primary:
        lines.append(f"📞 {primary.number} {primary.icons}".strip())

    # Медицина
    med = girl.medical
    med_parts = []
    if med.blood_type:
        med_parts.append(med.blood_type)
    if med.children_count is not None:
        children = f"Дети: {med.children_count}"
        if med.cesarean_count:
            children += f" (КС: {med.cesarean_count})"
        else:
            children += " (ЕР)"
        med_parts.append(children)
    if med_parts:
        lines.append(f"🏥 {' | '.join(med_parts)}")

    return "\n".join(lines)
```

---

## Форматирование телефонов

```python
def format_phone_short(phone: Phone, index: int) -> str:
    """Для компактной карточки"""
    return f"  {index}. {phone.number} {phone.icons}".strip()


def format_phone_detailed(phone: Phone, index: int) -> str:
    """Для подробной карточки"""
    line = f"  {index}. {phone.number} {phone.icons}"
    if phone.telegram_username:
        line += f"\n     TG: {phone.telegram_username}"
    return line
```

---

## Иконки — справочник

| Иконка | Значение |
|--------|----------|
| ⭐ | Основной номер |
| 📱 | Есть Telegram |
| 💬 | Есть WhatsApp |
| 👩 | Имя контакта |
| 📍 | Город |
| 📏 | Рост/Вес (если город на отдельной строке) |
| 📞 | Телефон |
| 🏥 | Медицинская информация |
| ✏️ | Редактировать |
| ➕ | Добавить |
| 🗑 | Удалить |
| ◀️ | Назад |
| ⏭ | Пропустить |
| 📋 | Подробнее |
