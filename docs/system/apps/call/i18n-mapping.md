# i18n Mapping — Enum Display Values
DB stores Russian canonical values. Uzbek display via `_city_display()` / `_blood_type_display()` in `libs/i18n.py`.
## City (14 regions)
| Russian (DB) | Uzbek (display) |
|---|---|
| Ташкент | Toshkent |
| Андижанская | Andijon |
| Бухарская | Buxoro |
| Джизакская | Jizzax |
| Кашкадарьинская | Qashqadaryo |
| Навоийская | Navoiy |
| Наманганская | Namangan |
| Самаркандская | Samarqand |
| Сурхандарьинская | Surxondaryo |
| Сырдарьинская | Sirdaryo |
| Ташкентская | Toshkent v. |
| Ферганская | Farg'ona |
| Хорезмская | Xorazm |
| Каракалпакстан | Qoraqalpog'iston |
## BloodType
| Russian (DB) | Uzbek (display) |
|---|---|
| I+ | I+ |
| I- | I- |
| II+ | II+ |
| II- | II- |
| III+ | III+ |
| III- | III- |
| IV+ | IV+ |
| IV- | IV- |
| Не знаю | Bilmayman |
## CesareanCount
Stored as integer 0–5 in DB. No i18n needed — display is the number itself.
## Name
Auto Title Case on save: each word capitalized. Applied in:
- DB migration (Phase 74): `initcap(name)` on all existing records
- Import service: `str.title()` after parsing CSV
- API (Phase 75): `str.title()` on PUT request
