# Конвейер-5 — brain case bank

Live-acceptance brain findings PARKED for the Конвейер-5 polygon (owner rule:
a brain finding goes HERE, the brain outside the polygon is not edited). One
case per bullet: surface · what happened · expected behaviour · evidence.

## producer dialog (potential normalizer)
- **File caption is the manager's words — answer it as a turn.** 2026-08-09
  23:50: manager sent Majidova's passport WITH caption «сегодня» (the answer to
  the appointment-day question). Turn input carried it — `[файл получен:
  document] сегодня` — but the brain read the passport and STILL asked «На
  какой день записываем её в лабораторию?», forcing the manager to retype
  «сегодня». Expected: treat a non-empty file caption exactly like a manager
  reply in the same turn (here: passport read + day resolved in one answer).
  Evidence: dev-bot log 2026-08-09T20:50:49Z (flow e1bb8c41), reply asked for
  the day; the retyped «сегодня» at 20:51:21 resolved correctly to Aug 10
  Tashkent.
