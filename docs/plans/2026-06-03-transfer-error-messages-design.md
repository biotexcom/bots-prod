# Potential pipeline — two bugfixes design (2026-06-03)

Two independent, small bugfixes in the **потенциальные** (potential) pipeline. No new
tables, no schema migration. One design doc, one phase, one PR.

- **Bug 1 — Transfer error messages**: one popup string (`no_managers()`) is reused for
  three different outcomes, so two of them lie about the cause; the `except` is too broad.
- **Bug 2 — Normalizer language placement**: the confirm step always stores the
  manager's text as Russian (`full_ru`) and always translates to Uzbek (`full_uz`). When
  the manager writes in Uzbek, the Uzbek text lands in the Russian field and the "Russian
  translation" never happens.

Both touch `potential/features/potential_pipeline/`. Bug 2 also touches the shared flow
helper `libs/flows/text_input_cli.py`.

---

# Bug 1 — Transfer (🔄 Передать): distinct error messages

## The finding (verified in code)

`TransferTemplates.no_managers()` = `Нет доступных менеджеров` / `Menejerlar yo'q` is
called from THREE sites in
`potential/features/potential_pipeline/handlers/transfer_flow.py`:

| Site | Condition | Correct? |
|---|---|---|
| `:54` | `if not others:` — opening the transfer screen, there are no OTHER active managers | ✅ correct — there genuinely is nobody to transfer to |
| `:117` | `if contact_id is None:` — the card session lost `opened_contact_id` | ❌ wrong — managers exist; the card session is stale |
| `:146` | `except Exception:` — `reassigner.reassign(...)` raised (DB error, target just deactivated, etc.) | ❌ wrong — managers exist; the save failed |

So on a stale card OR a failed save, the bot says **"no available managers"** even though
the manager can SEE other managers in the list. The message lies about the cause.

Secondary smell: `:140 except Exception:` is a broad catch — it swallows any error
(including real bugs) as "no managers". Per `.claude/rules/error-handling.md` it must
catch the specific reassign/infra error(s), and a real bug must propagate to the
middleware (→ error topic).

## Why both wrong sites are RARE edges (not everyday paths)

- `:117` — `opened_contact_id` lives **30 days** in Redis, refreshed on every action
  (`potential/repositories/redis_potential_session.py` `_TTL_SECONDS = 30 * 86400`). It is
  `None` only after a 30-day idle expiry, a Redis flush, or an explicit clear
  (back-to-list / deactivation). Hitting it requires pressing a Transfer button on a
  transfer screen that has been open for 30+ days (or after a flush). Practically
  unreachable in daily use; `/start` recovers it.
- `:146` — `reassign(...)` raised: a genuine DB/infra failure during the save. Rare.

## Decision (simplified — do not over-engineer rare edges)

We make the bot **honest and observable** without inventing two bespoke popups (mirrors
the project's "don't over-flag recoverable edges" principle):

1. **One honest popup** for BOTH wrong sites (`:117` and `:146`). Add ONE new
   `TransferTemplates` string (RU/UZ), e.g.
   - RU: `⚠️ Не получилось. Открой карточку заново и попробуй ещё раз`
   - UZ: `⚠️ Boʻlmadi. Kartani qaytadan oching va yana urinib koʻring`
   (final UZ confirmed at Execute from the rendering code; keep ≤ Telegram popup limit.)
   `:54` keeps `no_managers()` — the only correct site.
2. **Re-render the main card only at `:146`** (transfer failed). There we still know
   `contact_id` and the contact is still the manager's (the save did NOT happen), so after
   the popup we re-render the main card to return the manager to a clean card. Reuse the
   existing render helper already used in this file (`fire_and_forget_card_render`, as the
   `manager_id == 0` back-branch does at `:125`). At `:117` we have **no** `contact_id`
   → nothing to re-render → popup only.
3. **Narrow the `:140` `except Exception`** to the concrete reassign/infra exception
   type(s). Keep `logger.exception("transfer_failed", …)` → the error reaches the error
   topic via `TelegramErrorHandler`. Unexpected (non-infra) bugs are NOT caught →
   propagate to `TelegramErrorMiddleware` → also surface in the topic. Either way a
   developer sees it; it is no longer masked as "no managers".

**Not in scope:** no Redis/TTL change. Extending the TTL would not remove the `:117` edge
(a restart/flush still clears it) and the case is already recoverable via `/start`.

## Open question for Execute
- Which exception type(s) `reassign` can legitimately raise — inspect the
  `ContactReassigner` implementation + the asyncpg error surface — to narrow the catch
  correctly (likely `asyncpg.PostgresError` / `asyncpg.InterfaceError`, plus any domain
  error the reassigner raises).

---

# Bug 2 — Normalizer language placement (full_ru / full_uz)

## What the manager sees (the symptom)

A manager whose Telegram UI is **Uzbek** writes a treatment / cancel / reschedule note in
Uzbek. Later a **Russian** manager (or the same manager after switching Telegram to
Russian) opens that contact's card and sees the note **in Uzbek** instead of Russian. The
Russian version is simply missing.

## Where the data lives

Each such note is stored in `call_bot.candidate_events.payload` (JSONB) as a bilingual
pair: `full_ru` (Russian text) + `full_uz` (Uzbek text). The card render
(`potential/features/potential_pipeline/render/full_text_block.py::format_full_text_block`)
picks the field by the **viewer's** language (`_lang_var.get()` → `full_uz` if `uz` else
`full_ru`). So if `full_ru` actually contains Uzbek, a Russian viewer sees Uzbek.

## Root cause (verified in code)

The single shared confirm step that produces both fields is
`libs/flows/text_input_cli.py::handle_confirm_callback`. Every text-input flow in the
pipeline (treatment, cancel, reschedule, return, archive, etc. — ~20 flows) funnels
through it. It does:

```python
# libs/flows/text_input_cli.py  (~:314)
final_ru = last_text                                          # (1) blindly labels input as Russian
...
translate_prompt = "TRANSLATE TO UZBEK LATIN. ...\n" + final_ru   # (2) always translates Russian→Uzbek
...
return CliSaveContext(..., full_ru=final_ru, full_uz=final_uz)
```

`last_text` is the normalized note **in whatever language the manager typed** (the
normalizer mirrors the input language). The code assumes it is always Russian:

- Manager typed **Russian** → `full_ru` = Russian ✅, `full_uz` = real Uzbek translation ✅. Correct.
- Manager typed **Uzbek** → `full_ru` = **Uzbek** ❌ (wrong field), `full_uz` = "translate
  Uzbek→Uzbek" ≈ the same Uzbek. The Russian field never gets a Russian value.

There is already a sibling notion of source language in the flows: most flows compute
`narrowed_lang = "uz" if _lang_var.get() == "uz" else "ru"` and pass it as
`original_lang` to the service write (e.g. `track_c/other_cancel_flow.py:209`,
`track_d/dif_skip_flow.py:192`, …). But that value is **metadata only** — it does NOT
influence which field `last_text` lands in. And one flow is inconsistent:
`track_b/verdict_treatment_flow.py:160` hardcodes `description_lang="ru"` instead of
deriving it from `_lang_var` like every other flow.

## Why the manager's UI language is the right signal

The bot already knows the manager's UI language via `_lang_var` (set by `LangMiddleware`
from Telegram `language_code`). For the overwhelming majority of notes the manager writes
in their own UI language. The production data confirms it: of 23 events that have a
`full_ru` value, **21 are pure-Latin Uzbek** (= Uzbek managers writing Uzbek that landed
in the Russian field). So branching on `_lang_var` fixes essentially the entire real-world
population, needs no language detection, and does not touch the normalizer's strict output
rules (the normalizer already supports a "pure translation" mode per its own `CLAUDE.md`).

## Decision — code fix

In `handle_confirm_callback`, replace the two hardcoded lines with a branch on the
manager's UI language (`_lang_var.get()` — add `from libs.i18n import _lang_var` to the
file's imports):

```python
lang = _lang_var.get()                      # "uz" or "ru" (default "ru")
if lang == "uz":
    final_uz = last_text                    # manager's Uzbek note goes to the Uzbek field
    translate_prompt = "TRANSLATE TO RUSSIAN. Output ONLY the translation:\n" + last_text
    # stream result into final_ru
else:
    final_ru = last_text                    # manager's Russian note goes to the Russian field
    translate_prompt = "TRANSLATE TO UZBEK LATIN. Output ONLY the translation:\n" + last_text
    # stream result into final_uz
```

The existing streaming loop, the waiting-animation draft, and the empty-translation error
guard (`translate_error_text is not None or not final_<other>`) stay exactly as they are —
only the source field, the translate direction, and which variable receives the streamed
translation change. `CliSaveContext(full_ru=final_ru, full_uz=final_uz)` is unchanged.

Also fix the inconsistent flow: `track_b/verdict_treatment_flow.py:160` →
`description_lang = "uz" if _lang_var.get() == "uz" else "ru"` (match the other flows),
so the recorded `original_lang` metadata is correct too.

## Known limitation (accepted, out of scope)

If a manager writes in a language **different** from their Telegram UI (e.g. a uz-UI
manager types Russian), the note is still placed by UI language and will be mislabeled.
This is rare and not worth detection logic; documented and left as-is (consistent with the
"don't over-flag rare edges" principle). A future language-detection step could close it,
but YAGNI for now.

## Decision — one-time prod data backfill (post-deploy, manual)

21 existing prod events already have Uzbek in `full_ru` (and the same Uzbek in `full_uz`).
After the code fix is deployed:

- For each of the 21 events, `full_uz` is already correct (Uzbek). Set `full_ru` to a
  **Russian translation** of the Uzbek text.
- Translations are produced **manually** (by the assistant, in-session) — there are only
  21 short notes, no script / no batch LLM pass needed.
- Apply via per-id `UPDATE` on `call_bot.candidate_events`
  (`jsonb_set(payload, '{full_ru}', ...)`); snapshot the old `full_ru` values first
  (export the 21 rows) so the change is reversible.

Affected event IDs (prod, `call_bot.candidate_events`, captured 2026-06-04):
`381, 383, 384, 390, 391, 392, 393, 399, 400, 401, 402, 403, 409, 410, 411, 413, 414,
415, 416, 417, 418` (21 rows, 20 contacts). These span `contact_returned_to_queue`,
`action_scheduled`, `action_extended` — confirming the bug is in the shared confirm step,
not one track. None of them carry `short_ru` / `short_uz`, so only `full_ru` needs fixing.

**Detection query** (for re-verification at backfill time — the count may grow until the
fix ships): `full_ru` contains Latin letters and no Cyrillic →
`payload->>'full_ru' ~ '[A-Za-z]' AND payload->>'full_ru' !~ '[А-Яа-яЁё]'`. This is
reliable because the normalizer always emits Uzbek in Latin script and Russian in
Cyrillic.

**Ordering — important:** backfill runs ONLY after the code fix is live on prod. Fixing the
data while the buggy code is still deployed risks re-corruption the next time a manager
edits that note in Uzbek.

---

# Scope / files

## Bug 1 (transfer)
- `potential/features/potential_pipeline/templates/transfer.py` — 1 new string (+ UZ-branch test).
- `potential/features/potential_pipeline/handlers/transfer_flow.py` — use the new string
  at `:117` (popup only) and `:146` (popup + main-card re-render); narrow the `except` at `:140`.

## Bug 2 (language placement)
- `libs/flows/text_input_cli.py` — `handle_confirm_callback`: branch source field +
  translate direction by `_lang_var.get()`; add the `_lang_var` import.
- `potential/features/potential_pipeline/handlers/track_b/verdict_treatment_flow.py:160`
  — derive `description_lang` from `_lang_var` instead of hardcoded `"ru"`.
- One-time prod backfill of 21 events (post-deploy, manual UPDATE + snapshot).

## Tests
- Transfer: handler test asserting — `:54` no-others → `no_managers()`; `:117` id-None →
  the new honest popup, no re-render; `:146` reassign raises → new popup + main-card
  re-render + `logger.exception` (error reaches topic); a non-infra error propagates (not
  caught).
- Language: confirm-step test — UZ manager (`_lang_var="uz"`) input → `full_uz` = input,
  `full_ru` = (mocked) Russian translation; RU manager → `full_ru` = input, `full_uz` =
  (mocked) Uzbek translation; empty translation → existing error path (banner + Cancel +
  error log). The CLI/process-manager is mocked (no real LLM call), per testing rules.

## Spec sync (final task of Execute)
- `docs/potential/transfer.md` (+ `system/transfer.md`) — replace the current note that
  "the same «Нет доступных менеджеров» popup also appears on a failed/expired transfer"
  with: `no_managers()` at the no-others site, and the single honest popup for the two
  failure edges (RU/UZ pair in the «Все строки» table).
- The language behaviour (which field stores the original, which is the translation, by
  manager UI language) is documented in the relevant `docs/potential/system/*` reference
  for the text-input flows; no manager-facing screen changes, so the flat manager spec is
  unaffected beyond confirming the note shows in the reader's language.

---

# Out of scope
- No DB schema / migration (both bugs use existing tables and payload keys).
- No Redis/TTL change.
- No language **detection** of the typed text (UI-language placement only; the
  cross-language edge is an accepted limitation).
- The broader `manager-language-boundaries` phase (call_bot render `_lang_var` at transport
  boundaries) is a SEPARATE phase / design — not touched here.
