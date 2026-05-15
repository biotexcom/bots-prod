-- Phase S31 Bug 3: allow repeated DIF_INJECTED / FLOWN events per contact.
DROP INDEX IF EXISTS call_bot.idx_unique_dif_injected;
DROP INDEX IF EXISTS call_bot.idx_unique_flown;
