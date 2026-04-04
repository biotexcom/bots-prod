-- Phase 74: Migrate enums to Russian, cesarean to int, names to Title Case

-- 1. City: Uzbek → Russian (contacts)
UPDATE call_bot.contacts SET city = 'Ташкент' WHERE city = 'Toshkent';
UPDATE call_bot.contacts SET city = 'Андижанская' WHERE city = 'Andijon';
UPDATE call_bot.contacts SET city = 'Бухарская' WHERE city = 'Buxoro';
UPDATE call_bot.contacts SET city = 'Джизакская' WHERE city = 'Jizzax';
UPDATE call_bot.contacts SET city = 'Кашкадарьинская' WHERE city = 'Qashqadaryo';
UPDATE call_bot.contacts SET city = 'Навоийская' WHERE city = 'Navoiy';
UPDATE call_bot.contacts SET city = 'Наманганская' WHERE city = 'Namangan';
UPDATE call_bot.contacts SET city = 'Самаркандская' WHERE city = 'Samarqand';
UPDATE call_bot.contacts SET city = 'Сурхандарьинская' WHERE city = 'Surxondaryo';
UPDATE call_bot.contacts SET city = 'Сырдарьинская' WHERE city = 'Sirdaryo';
UPDATE call_bot.contacts SET city = 'Ташкентская' WHERE city = 'Toshkent v.';
UPDATE call_bot.contacts SET city = 'Ферганская' WHERE city = 'Farg''ona';
UPDATE call_bot.contacts SET city = 'Хорезмская' WHERE city = 'Xorazm';
UPDATE call_bot.contacts SET city = 'Каракалпакстан' WHERE city = 'Qoraqalpog''iston';

-- 1b. City: Uzbek → Russian (contacts_trash)
UPDATE call_bot.contacts_trash SET city = 'Ташкент' WHERE city = 'Toshkent';
UPDATE call_bot.contacts_trash SET city = 'Андижанская' WHERE city = 'Andijon';
UPDATE call_bot.contacts_trash SET city = 'Бухарская' WHERE city = 'Buxoro';
UPDATE call_bot.contacts_trash SET city = 'Джизакская' WHERE city = 'Jizzax';
UPDATE call_bot.contacts_trash SET city = 'Кашкадарьинская' WHERE city = 'Qashqadaryo';
UPDATE call_bot.contacts_trash SET city = 'Навоийская' WHERE city = 'Navoiy';
UPDATE call_bot.contacts_trash SET city = 'Наманганская' WHERE city = 'Namangan';
UPDATE call_bot.contacts_trash SET city = 'Самаркандская' WHERE city = 'Samarqand';
UPDATE call_bot.contacts_trash SET city = 'Сурхандарьинская' WHERE city = 'Surxondaryo';
UPDATE call_bot.contacts_trash SET city = 'Сырдарьинская' WHERE city = 'Sirdaryo';
UPDATE call_bot.contacts_trash SET city = 'Ташкентская' WHERE city = 'Toshkent v.';
UPDATE call_bot.contacts_trash SET city = 'Ферганская' WHERE city = 'Farg''ona';
UPDATE call_bot.contacts_trash SET city = 'Хорезмская' WHERE city = 'Xorazm';
UPDATE call_bot.contacts_trash SET city = 'Каракалпакстан' WHERE city = 'Qoraqalpog''iston';

-- 2. BloodType: bilmayman → Не знаю
UPDATE call_bot.contacts SET blood_type = 'Не знаю' WHERE blood_type = 'bilmayman';
UPDATE call_bot.contacts_trash SET blood_type = 'Не знаю' WHERE blood_type = 'bilmayman';

-- 3. CesareanCount: text → integer
-- Drop old text constraint
ALTER TABLE call_bot.contacts DROP CONSTRAINT IF EXISTS contacts_cesarean_count_check;

-- Convert text to integer (contacts)
ALTER TABLE call_bot.contacts
    ALTER COLUMN cesarean_count TYPE integer
    USING CASE
        WHEN cesarean_count IS NULL THEN NULL
        WHEN cesarean_count = 'ko''proq' THEN 3
        ELSE cesarean_count::integer
    END;

-- Add integer range constraint
ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_cesarean_count_check
    CHECK (cesarean_count IS NULL OR cesarean_count BETWEEN 0 AND 5);

-- Convert text to integer (contacts_trash)
ALTER TABLE call_bot.contacts_trash
    ALTER COLUMN cesarean_count TYPE integer
    USING CASE
        WHEN cesarean_count IS NULL THEN NULL
        WHEN cesarean_count = 'ko''proq' THEN 3
        ELSE cesarean_count::integer
    END;

-- 4. Names to Title Case
UPDATE call_bot.contacts SET name = initcap(name) WHERE name IS NOT NULL;
UPDATE call_bot.contacts_trash SET name = initcap(name) WHERE name IS NOT NULL;
