-- Dev seed data: manager + fake contacts for manual testing
-- Runs on every debug startup via main.py. ON CONFLICT = idempotent.

INSERT INTO public.managers (telegram_id, name, role, email, sip_line, is_active)
VALUES (7172139170, 'Ruslan', 'trainee', 'scrubbed@biotexcom.com', '10884', true)
ON CONFLICT (telegram_id) DO NOTHING;

INSERT INTO call_bot.contacts (phone, name, city, age, height, weight, children_count, status)
VALUES
    ('+998900000001', 'Test Fake 1', 'Toshkent', 25, 165, 55, 0, 'new'),
    ('+998900000002', 'Test Fake 2', 'Samarqand', 30, 170, 60, 1, 'new'),
    ('+998900000003', 'Test Fake 3', 'Buxoro', 28, 168, 58, 0, 'new'),
    ('+998111111111', 'Test Dead Number', 'Navoiy', 22, 160, 50, 0, 'new'),
    ('+998222222222', 'Test Wrong Format', 'Andijon', 35, 175, 65, 2, 'new')
ON CONFLICT (phone) DO NOTHING;
