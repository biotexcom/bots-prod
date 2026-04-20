-- 002_remove_sheets.sql
-- Phase S1a: Google Sheets demontage.
-- Drop managers.spreadsheet_id — no longer used after Sheets reporting removal.
-- Idempotent via IF EXISTS. DROP COLUMN is fast on this small table
-- (≤ dozens of rows) — ACCESS EXCLUSIVE lock acquired for milliseconds.

ALTER TABLE call_bot.managers DROP COLUMN IF EXISTS spreadsheet_id;
