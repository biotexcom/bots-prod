# Transfer (🔄 Передать) — distinct error messages — design (2026-06-03)

Small fix for the потенциальные **transfer** flow: one popup string is reused for
three different outcomes, so two of them show a misleading message. No DB, no
migration. Spec already documents the current behaviour; this design is the
code-fix scope to think through in a fresh session.

## The finding (verified in code)

`TransferTemplates.no_managers()` = `Нет доступных менеджеров` / `Menejerlar yo'q`
is called from THREE sites in `potential/features/potential_pipeline/handlers/transfer_flow.py`:

| Site | Condition | Correct? |
|---|---|---|
| `:54` | `if not others:` — opening the transfer screen, there are no OTHER active managers | ✅ correct — there genuinely is nobody to transfer to |
| `:117` | `if contact_id is None:` — the card session lost `opened_contact_id` (card opened long ago / bot restarted) | ❌ wrong — managers exist; the card session expired |
| `:146` | `except Exception:` — `reassigner.reassign(...)` raised (DB error, target manager just deactivated, etc.) | ❌ wrong — managers exist; the save failed |

So on a stale card OR a failed save, the bot tells the manager **"no available
managers"** even though the manager can SEE other managers in the list. The message
lies about the cause.

Secondary smell: `:140 except Exception:` is a broad catch — it swallows any error
(incl. bugs) as "no managers". Per `.claude/rules/error-handling.md` it should catch
the specific reassign/infra errors, and a real bug should propagate to the middleware.

## Proposed fix (one option — reconsider in the fresh session)

1. Add two strings to `TransferTemplates` (RU/UZ):
   - session expired → e.g. `⚠️ Карточка устарела, открой заново` / `⚠️ Karta eskirdi, qaytadan oching`
   - transfer failed → e.g. `⚠️ Не удалось передать, попробуй ещё раз` / `⚠️ Topshirib bo'lmadi, qayta urinib ko'ring`
   (final wording decided at design/plan; keep ≤ Telegram popup limit.)
2. `:117` → use the session-expired string; `:146` → use the transfer-failed string.
   `:54` keeps `no_managers()` (it is the only correct site).
3. Narrow `:140` `except Exception` to the concrete reassign/infra exception type(s);
   let unexpected bugs propagate to `TelegramErrorMiddleware` (so they surface in the
   error topic) instead of being masked as "no managers".

## Scope / files
- `potential/features/potential_pipeline/templates/transfer.py` — 2 new strings (+ UZ-branch test).
- `potential/features/potential_pipeline/handlers/transfer_flow.py` — use them at `:117` / `:146`; narrow the except at `:140`.
- Tests: handler test asserting the right popup per branch (session-lost / reassign-raises / no-others).
- Spec sync: `docs/potential/transfer.md` (+ `system/transfer.md`) — replace the current
  "the same «Нет доступных менеджеров» popup also appears on a failed/expired transfer"
  note with the three distinct messages, each as a RU/UZ pair in the «Все строки» table.

## Open questions for the fresh session
- Exact wording of the two new popups (RU/UZ), within the popup char limit.
- Which exception type(s) `reassign` can legitimately raise (to narrow the catch correctly).
- Is the `contact_id is None` case worth a dedicated message, or should it route to the
  generic "session expired" popup already used elsewhere (`MainCardTemplates.popup_session_expired`)?
