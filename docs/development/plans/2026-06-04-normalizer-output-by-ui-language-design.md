# Design — Normalizer outputs in the manager's UI language

Date: 2026-06-04
Project: potential
Status: scoped (Design DONE — this document, with the mock-ups, IS the design)

---

## TL;DR (read this first)

ONE behavioural change: the medical-note normalizer must produce its normalized
text **in the manager's UI language** (`current_lang()`), NOT in the language the
manager happened to type.

Everything downstream — field placement (`full_ru` / `full_uz`), the translation
that fills the second field, and card/calendar rendering — **already keys on the
UI language** and becomes correct the moment this one rule holds. So the code
change is tiny. The risk is NOT the code size — it is creating a CONTRADICTION
with the parts that already work. The section "⚠️ READ THESE FIRST" exists to
prevent exactly that.

---

## The bug (observed in prod, 2026-06-04)

A manager on the **Uzbek** UI typed a note **in Russian**. The bot stored the
Russian text in BOTH `full_ru` and `full_uz`, and the girl's card (Uzbek UI)
showed Russian. Mirror case: Russian UI + Uzbek input → both fields Uzbek, card
shows Uzbek.

### What the manager sees — NOW (bug) vs AFTER (fix)

Scenario: Uzbek UI, manager types in Russian.

```
STEP 3 — bot shows the result and asks to confirm
   NOW (bug):                            AFTER (fix):
┌─────────────────────────────┐   ┌─────────────────────────────────┐
│ По УЗИ и анализам у пациентки│   │ UZI va tahlillarga ko'ra bemorda│
│ выявлены проблемы с печенью… │   │ jigar va oshqozon osti bezi     │
│ Tasdiqlaysizmi?   [✅] [✏️] │   │ muammolari… Tasdiqlaysizmi? ✅✏️│
└─────────────────────────────┘   └─────────────────────────────────┘
   ↑ shown in the TYPED language        ↑ shown in the UI language

STEP 4 — girl's card (Uzbek UI)
   NOW (bug):  💊 «По УЗИ…» (Russian)   AFTER:  💊 «UZI va tahlillarga…» (Uzbek)
```

The database ALWAYS stores both (this part of the schema is already correct):
```
full_ru = «По УЗИ и анализам…»          ← Russian
full_uz = «UZI va tahlillarga…»          ← Uzbek
```
The card simply picks the field by UI language. The same record renders Russian
if the manager switches the UI to Russian — nothing is re-saved.

The rule is symmetric: at the confirm step AND in the card, text is shown in the
**UI language**; the other language is filled silently. The language the manager
typed in is irrelevant to what gets shown.

---

## Root cause (precise)

Two halves of one pipeline disagreed about which language "wins":

1. **Normalizer (`docs/potential/system/normalizer/potential-normalizer-claude.md`,
   section `## Language`)** says: *"Detect the language of the manager's message
   and answer in the SAME language."* → a Russian note → a Russian normalized
   result (`last_normalized_text`).

2. **Field placement (`libs/flows/text_input_cli.py::handle_confirm_callback`)**
   — shipped 2026-06-03 in commit `600514d8` — keys placement on
   `current_lang()` (the UI language): on Uzbek UI it puts `last_normalized_text`
   into `full_uz` and translates "to Russian".

When the typed language ≠ the UI language, half (1) produced text in the typed
language while half (2) filed it under the UI language → the wrong-language text
landed in the UI field, and the "translation" was a no-op (Russian→Russian).

**The placement (half 2) is NOT wrong. It is the normalizer (half 1) that must
change to agree with it.** Once the normalizer emits UI-language text,
`last_normalized_text` is guaranteed to be in the UI language, and the existing
placement is exactly right.

---

## The fix — variant "A" (the ONLY behavioural change)

Make the normalizer produce its normalized text in the UI language given by the
caller, instead of in the input language.

Two concrete edits:

1. **Normalizer system prompt — SOURCE file**
   `docs/potential/system/normalizer/potential-normalizer-claude.md`, section
   `## Language`. Replace "answer in the SAME language as the manager's message"
   with: *"If the request begins with an `OUTPUT-LANGUAGE: <ru|uz>` directive,
   produce the normalized note in THAT language (translate if the manager wrote
   in another language). If no directive is present, default to the manager's
   input language."* Keep the existing rule "Uzbek output MUST be 100% Latin
   script". Keep output-discipline rules 1–3 untouched (still: normalized text
   only / clarification / pure translation).
   ⚠️ Do NOT edit `potential-normalizer/CLAUDE.md` directly — it is gitignored and
   **regenerated** from this source by `scripts/setup_potential_normalizer.sh`.
   After editing the source, RE-RUN that script (the deploy already runs it).

2. **Caller passes the UI language**
   `libs/flows/text_input_cli.py::start_cli_normalization`. Prepend
   `OUTPUT-LANGUAGE: {current_lang()}` to the normalize prompt on **EVERY**
   normalize turn. NOTE: this function builds the prompt in **FOUR** places — do
   not miss any:
   (a) correction on a DEAD process (`КОНТЕКСТ … / Предыдущий текст … / Менеджер
   просит …`),
   (b) correction on a WARM process (`prompt = raw_text` — the easy one to
   forget; without the directive a ✏️ correction re-introduces the bug),
   (c) first input WITH `existing_text` (treatment supplement),
   (d) first input plain (`КОНТЕКСТ … / ВВОД …`).
   Cleanest implementation: build the bare prompt as today, then wrap once at the
   end — `prompt = f"OUTPUT-LANGUAGE: {current_lang()}\n{prompt}"` — so all four
   paths are covered by a single line and no branch can be missed.
   `current_lang()` is `libs.i18n.current_lang()` (already imported in this
   module). Do NOT add the directive to the `TRANSLATE TO {other}` turn in
   `handle_confirm_callback` — that turn already states its target.

That is the whole behavioural change. Specifically:

- `handle_confirm_callback` — **UNCHANGED**. Its placement (`final_ru`/`final_uz`
  by `current_lang()`) and its "TRANSLATE TO {other}" step are already correct
  once `last_normalized_text` is in the UI language.
- The 20 track flows that call `handle_confirm_callback` — **UNCHANGED**.
- Card / calendar rendering — **UNCHANGED** (already by `current_lang()`).
- `original_lang` / `description_lang` (≈12 sites) — **UNCHANGED**. They become
  pure metadata ("which UI language the manager was working in"); display no
  longer depends on them.

---

## ⚠️ READ THESE FIRST — so new edits do NOT contradict what already works

Before touching anything, read these and understand WHY each must stay as-is or
change exactly as stated. Most bugs here come from "fixing" something that is
already correct.

1. `docs/potential/system/normalizer/potential-normalizer-claude.md`
   — THE file to edit (the `## Language` section). The runtime
   `potential-normalizer/CLAUDE.md` is a generated copy; editing it is lost on
   the next `setup_potential_normalizer.sh` run / deploy.

2. `docs/potential/system/normalizer/potential-normalizer-formatting.md` (§8
   "Uzbek translation rules") + `...-glossary.md` — the new `OUTPUT-LANGUAGE`
   rule must NOT contradict these. Uzbek stays 100% Latin; glossary terms keep
   their RU/UZ mapping. Re-read to confirm no clash.

3. `libs/flows/text_input_cli.py::handle_confirm_callback` (the placement block
   `lang = current_lang(); final_ru = ...; final_uz = ...` and the
   `TRANSLATE TO {other}` prompt). **DO NOT CHANGE IT. DO NOT re-introduce
   input-language detection (no Cyrillic/Latin regex).** It is correct once the
   normalizer emits UI-language text. The whole point of this phase is to make
   the normalizer agree with this code — not to touch this code.

4. Commits `600514d8` (placement by `current_lang()`) and `c0cfb722`
   (`description_lang=current_lang()`) from 2026-06-03. This phase **completes**
   those — it does not revert them. Yesterday's fix made the placement correct
   but was only half the pipeline (the normalizer still emitted input-language).
   "A" supplies the missing half. They are consistent; keep both.

5. `tests/libs/flows/test_text_input_cli.py::TestConfirmLanguagePlacement`
   (the two tests added 2026-06-04). They drive `handle_confirm_callback` with a
   pre-set `last_normalized_text` and assert placement by `current_lang()`. They
   still pass (that function is unchanged), but their NAMES say "..._input_..."
   which now misleads (placement is by UI language, and `last_normalized_text` is
   now always UI-language). Rename to reflect "UI language", keep the asserts.

6. The normalizer is ONE shared process used for BOTH "normalize" turns and
   "TRANSLATE TO X" turns (the translate turn is fired from
   `handle_confirm_callback`). The new `OUTPUT-LANGUAGE` directive applies ONLY to
   normalize turns; the translate turn keeps using "TRANSLATE TO X". Make the
   `## Language` wording cover both without conflict: an explicit directive
   (`OUTPUT-LANGUAGE` for normalize, `TRANSLATE TO` for translate) always wins;
   "same as input" is only the no-directive fallback.

7. `docs/potential/llm-normalization.md` (manager spec) +
   `docs/potential/system/llm-normalization.md` (system spec). Re-read BOTH.
   They currently describe "answer in the input language" placement. They must be
   updated to "shown in UI language; both languages stored". The manager spec is
   the in-bot assistant's Skill — keep it English with the RU/UZ strings table
   (per the project's English-skills rule). Do not let the spec contradict the
   new behaviour.

---

## Edge cases (must be preserved)

- **Clarification (`❓…`)** — the normalizer may ask a question instead of
  normalizing. It must ask **in the UI language** (the `OUTPUT-LANGUAGE` directive
  covers this too), single block, no confirm line. Handler path unchanged
  (`is_clarification` → back to `waiting_input`).
- **Correction (✏️)** — re-normalize with the same `OUTPUT-LANGUAGE` directive;
  no regression to input-language.
- **Empty / error result** — unchanged (the `#6 crash → serious` guard stays;
  no silent save).
- **Round-trip note (accepted trade-off):** only when typed language ≠ UI
  language, `full_{other}` is produced by translating the UI-language
  normalization (typed→UI→other). Meaning is preserved; only the second,
  manager-invisible field may be phrased slightly differently from the original.
  In the common case (typed language = UI language) there is no round-trip. This
  was chosen over variant "C" (one structured dual-output call) for simplicity —
  see "Rejected alternatives".

---

## Backfill (production data)

This phase fixes NEW notes. Two historical buckets:

1. **Already fixed** (2026-06-04): 21 rows that had Uzbek text in `full_ru`
   (pre-`600514d8` bug). Backed up in
   `call_bot.candidate_events_fullru_backup_20260604`. Done — leave them.
2. **The inverted bug, written AFTER the 2026-06-04 20:03 deploy** — UZ-UI
   managers who typed Russian → Russian text in `full_uz` (and Russian in
   `full_ru`, i.e. both Russian). Detection: `payload->>'full_uz'` contains
   Cyrillic. After the fix is LIVE, re-run a detection query, snapshot, and
   per-row translate the `full_uz` to proper Uzbek (mirror of the 2026-06-04
   backfill, opposite field). POST-DEPLOY MANUAL step, not code.

---

## Tests

- **`start_cli_normalization`** — assert every normalize prompt branch now
  begins with `OUTPUT-LANGUAGE: <current_lang()>` (unit test driving the three
  branches; mock the process manager).
- **Normalizer probe** (mirror of `scripts/probe_full_text_format_v2.py`) — 4
  combinations: input ∈ {Russian, Uzbek-Latin, Uzbek-Cyrillic} × UI ∈ {ru, uz};
  assert the normalized result comes back in the UI language and Uzbek is 100%
  Latin. Run before/after the prompt edit.
- **`TestConfirmLanguagePlacement`** — rename to UI-language semantics; asserts
  unchanged (the function is unchanged).
- Full suite stays green; the docs drift-lock (Cyrillic only inside RU/UZ tables)
  must still pass after the spec edits.

---

## Spec sync (FINAL task of Execute — both specs)

- `docs/potential/system/normalizer/potential-normalizer-claude.md` — the actual
  prompt edit (source of truth).
- `docs/potential/llm-normalization.md` (MANAGER spec, English + RU/UZ table) —
  update the placement story to "shown in UI language; both stored".
- `docs/potential/system/llm-normalization.md` (SYSTEM spec) — update the
  data-flow: normalize emits UI-language → placement by `current_lang()` →
  translate fills the other field; `original_lang` is metadata only.

---

## Rejected alternatives

- **"C" — normalizer returns both RU+UZ in one structured call.** Better data
  fidelity (no round-trip, one LLM call), but needs a sentinel/delimiter in the
  stream, stream-truncation so the manager sees only the UI language, a parser,
  and a rewrite of `handle_confirm_callback`. Rejected as over-engineered for the
  size of the bug.
- **Detect the text language with a Cyrillic/Latin regex.** Rejected: Uzbek can
  be written in Cyrillic (ў, қ, ғ, ҳ — and indistinguishable from Russian when
  those letters are absent). No reliable script heuristic for RU vs UZ-Cyrillic.
  The LLM (already in the loop) owns language, not a regex.

---

## Out of scope (do NOT fold in)

- The `content_filter.py` `'str' object is not callable` prod bug (separate;
  tracked in memory).
- Any change to the 20 track flows beyond what `handle_confirm_callback`
  already gives them.
