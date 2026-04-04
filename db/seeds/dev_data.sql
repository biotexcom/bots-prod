-- Dev seed data: manager + fake contacts for manual testing
-- Runs on every debug startup via main.py. ON CONFLICT = idempotent.

INSERT INTO public.managers (telegram_id, name, role, email, sip_line, is_active)
VALUES (7172139170, 'Ruslan', 'trainee', 'scrubbed@biotexcom.com', '10884', true)
ON CONFLICT (telegram_id) DO NOTHING;

INSERT INTO call_bot.contacts (phone, name, city, age, height, weight, children_count, status)
VALUES
    -- Dead numbers (wrong_number/not_exists from prod trash — won't answer)
    ('+998998861815', 'Зулайхо', 'Сырдарьинская', 37, 165, 55, 6, 'new'),
    ('+998998503457', 'Наргиза', 'Ташкент', 27, 165, 55, 0, 'new'),
    ('+998994261158', 'Каримова Дилноза', 'Сурхандарьинская', 31, 165, 55, 0, 'new'),
    ('+998935660912', 'Шахсанам Нематова', 'Ферганская', 29, 165, 55, 2, 'new'),
    ('+998990265655', 'Эргешова Гулбахар', 'Ташкент', 30, 165, 55, 3, 'new'),
    -- Rejected from prod (real numbers, answered before but refused)
    ('+998909504426', 'Нилюфар', 'Ташкент', 39, 165, 55, 20, 'new'),
    ('+998932208200', 'Артикова Халима', 'Ташкент', 39, 165, 55, 0, 'new'),
    ('+998995517642', 'Санобар Хайитова', 'Бухарская', 67, 165, 55, 2, 'new'),
    ('+998770113090', 'Дилшода Давранова', 'Сырдарьинская', 27, 165, 55, 1, 'new'),
    ('+998990790503', 'Дониёва Рано', 'Сурхандарьинская', 33, 165, 55, 5, 'new')
ON CONFLICT (phone) DO NOTHING;
