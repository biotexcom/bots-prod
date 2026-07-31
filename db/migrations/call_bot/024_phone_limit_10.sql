-- Phone cap 5 -> 10 (obzvon-add-dedup LOCKED §7). CREATE OR REPLACE wins over the
-- 001 definition; never edit an applied migration. Byte-identical on master and main.
SET search_path = call_bot, public;

CREATE OR REPLACE FUNCTION call_bot.check_phone_limit()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    IF (SELECT count(*) FROM call_bot.contact_phones
        WHERE contact_id = NEW.contact_id) >= 10 THEN
        RAISE EXCEPTION 'Maximum 10 phones per contact';
    END IF;
    RETURN NEW;
END;
$$;
