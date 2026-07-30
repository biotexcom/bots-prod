-- fix-3 §4.6: the ✅ press commits SYNCHRONOUSLY in code now, so there is no
-- «a confirm is in flight» window left to trace. The table, its boot sweep and
-- its repo die together (nothing is deployed — no two-deploy window needed,
-- database.md §19's precondition).
DROP TABLE IF EXISTS call_bot.unfinished_confirms;
