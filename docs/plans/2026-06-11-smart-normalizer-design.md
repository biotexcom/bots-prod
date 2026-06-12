# Smart Normalizer (advisor) — Design

**Date:** 2026-06-11
**Status:** approved by Ruslan (chat dialogue 2026-06-11/12)
**Phase name:** smart-normalizer

## 1. Problem

The normalizer is blind. It receives only an action label (`event_context: «причина переноса анализов»`) and the manager's raw text — it never sees the girl's history. Consequences:
- A manager records a doctor-ordered retake under «Другое» instead of «Анализы повторные» — nobody notices.
- Reasons like «заболела» get normalized into «Состояние плохое — подробности не уточнены» and saved as a clinical record.
- Treatment modification — the treatment sub-card's `[✏️ Изменить]` button (internal action name `TREATMENT_PROLONG`; a stale code comment still calls it `[📅 Продлить]`) — does not receive the current treatment text. Today that is BY DESIGN: the spec marks the action destructive (prompt «⛔️ Опишите изменённое лечение», new text REPLACES old) and expects the manager to retype the whole treatment. In practice managers type only the delta («врач продлил ещё на месяц») and the old composition is wiped ("предыдущее стиралось").
- Treatment addition merges blindly (plain merge instruction, no history, no sanity check).

## 2. Goal

Turn the normalizer into a **pipeline curator**: same screens, same buttons, same process-per-question architecture — but the model receives the girl's full chronology and validates the manager's action and text BEFORE normalizing. The model only warns; **the manager always decides**.

## 3. Decisions (locked in dialogue)

| # | Decision |
|---|---|
| D1 | **No deterministic rule engine.** No hard-coded blockers, no code-side validation popups. The LLM judges; the manager decides. |
| D2 | **Advisor lives ONLY where the normalizer already runs** — text-input flows. Button-only flows (e.g. scheduling doctor 1st via calendar) get NO checks at all. Zero new LLM calls: we enrich the existing call. |
| D3 | **Screen mechanics unchanged.** Model's reply is either a question starting with `❓` (existing marker, code already detects it → only [✏️ Исправить][◀ Отмена], NO confirm) or pure normalized text (→ [Подтвердить][✏️][Отмена]). ONE marker — no separate ⚠️. The manager overrides by replying via ✏️ («да, всё верно») → model accepts → normalized text → confirm appears. |
| D4 | **No rigid per-action checklists.** One general quality bar (reason completeness) + history; the model judges what is missing case by case. |
| D5 | **Rules stay eager files** (`potential-normalizer/.claude/rules/`), NOT Skills. Skills are an offer the model may skip; advisor rules must apply on every input. Skills would add +1–2 tool turns per question (max_turns=3 budget), latency and cost. Total rules size is a few KB — nothing to lazy-load. |
| D6 | **All rules rewritten: smaller, sharper, 100% English — including examples AND sample inputs** (tightened 2026-06-12: even «заболела»-style sample manager inputs are written in English — "she got sick"). The model translates output per `OUTPUT-LANGUAGE`. The ONLY Russian/Uzbek that survives is the glossary term table — its RU/UZ columns ARE the data being mapped (manager inputs contain those terms). Button references in rule files use emoji + English word (`[🔖 Other]`), same style as the manager skills. |
| D7 | **`event_context` keys in code switch to English** (`ACTION:` line). They are not persisted to DB — prompt + logs only; rename is safe. |
| D8 | **Reason quality standard** (new rule): a saved reason must let a stranger understand WHAT happened, WHY, and WHAT it means for the program (when she returns / what condition closes it, when knowable). Not a form — a judgment bar. |
| D9 | **Treatment has three modes** (NEW / ADDITION / MODIFICATION) with smart merge and strict никого-не-придумывать/ничего-не-упустить; see rule draft §7.3. MODIFICATION distinguishes pure reschedule (keep text intact) from composition change. |
| D10 | **«Подтверждаешь?» stays code-appended, rendered bold** (template tweak). The model never writes a confirmation line (strip_confirm_line stays as safety net). |
| D11 | **History context goes into the FIRST prompt only.** Corrections ride the SDK session memory exactly as today. |
| D12 | **Per-file review protocol — COMPLETE 2026-06-12:** every rule file (CLAUDE.md §6 + all of §7) went through a dedicated RU walkthrough with Ruslan after a full specs+code read; the texts in §6/§7 are FINAL, copy verbatim at Execute. |
| D13 | **History boundary = the latest `added_to_pipeline`, never the manager.** Three cases: (1) no transfer — every event since she entered the pipeline, all by one manager; (2) transfer — a transfer is an event INSIDE the current flow, it does not cut it: pass the previous manager's events + the «transferred from X to Y on <date>» line + the current manager's events; (3) repeat entry (gap of 2 days or 2 months, same manager or not — irrelevant) — each entry starts its own `added_to_pipeline`; pass ONLY the current entry. **Strictly NOTHING about the previous cycle** — not even a one-line marker: the old flow is medically stale, the manager re-added her knowingly, and a false «ты уверена?» about a legitimate re-entry erodes trust in the advisor. If practice proves otherwise, adding a marker later is a one-function change in the builder. |

## 4. Architecture

### 4.1 New prompt format (first input of a flow)

Built by code (`_build_normalizer_prompt`), all labels English:

```
OUTPUT-LANGUAGE: ru
ACTION: reschedule analyses
HISTORY:
2026-04-28 — added to pipeline (wants the program)
2026-05-02 — analyses scheduled for 12 May
2026-05-12 — analyses submitted, results on 19 May
2026-05-19 — doctor's verdict: treatment «…full_ru text…», retake after the course
2026-06-01 — transferred from manager Gavhar to Aynura
CURRENT STATE:
analyses: closed (submitted 12 May); treatment: active until 19 Jun; coke: none
INPUT: <manager's raw text>
```

- Correction prompts (unchanged mechanics, labels go English): `MANAGER REQUEST: <text>` + `CURRENT TEXT (edit this): <last normalized>`.
- Treatment flows add `CURRENT TREATMENT: <full_ru>` and use `ACTION: treatment addition` / `ACTION: treatment modification` / `ACTION: new treatment`.
- The hidden translate turn after confirm is untouched: `TRANSLATE TO <LANGUAGE>`, memory-less, output goes straight to DB.

### 4.2 History/state builder (new code)

- New service `potential/services/advisor_context.py` — one DB query over `candidate_events` (history boundary per D13: everything since the latest `added_to_pipeline` and nothing before it; `contact_reassigned` rendered as a transfer line inside the chronology) → compact English chronology + current track states (from the card fold). Embedded note texts (`full_ru`) are quoted as-is (they are data).
- Exposed via a narrow Protocol; new provider file under `potential/providers/` (DI rule: new file, zero edits elsewhere).
- Injected in each flow's `stage1_input` handler and passed into `start_cli_normalization` as a string block (~21 call-site files / 22 contexts — `doctor_reschedule_flow.py` carries two; full table §5).
- Cost: ~1–3k tokens per question from the $200/mo Agent-SDK pool. Post-deploy: check the Usage "Agent SDK" line; lever if burning — cap history to last N events.

### 4.3 Code changes summary

1. `potential/services/advisor_context.py` + provider + Protocol — HISTORY/CURRENT STATE builder.
2. `potential/flows/text_input_cli.py` — `_build_normalizer_prompt` new block format; English labels for correction prompts; bold confirm question (template).
3. All ~21 flow files — English `ACTION:` keys (mapping table §5), pass advisor context.
4. `track_b/treatment_prolong_flow.py` — start passing the current treatment (today it passes nothing — root of "предыдущее стиралось"); `ACTION: treatment modification`. Also: fix the stale `# [📅 Продлить]` comment in `callbacks.py` (the button is `[✏️ Изменить]`, §5.1); the destructive «⛔️ Опишите изменённое лечение» prompt becomes obsolete — new wording decided at Plan.
5. `track_b/verdict_treatment_flow.py` — `ACTION: new treatment` vs `ACTION: treatment addition` (existing merge-mode branch).
6. Tests: builder unit tests; flow tests updated to new prompt format; drift-lock — source-grep that every `start_cli_normalization` call site passes the context block; probe script v3 (advisor cases: warning fires, insist accepted, merge logic, pure-reschedule keeps text).
7. UI/DB/migrations: **none**.

## 5. ACTION key mapping (manager button → verbatim code `event_context` → English key)

Three columns, per Ruslan (2026-06-12): what the manager sees on screen, the EXACT current string from code (verbatim, never paraphrased), the new English `ACTION:` key. Verified against every `start_cli_normalization` call site (`grep event_context=`, 2026-06-12) — 22 distinct contexts, all listed. Plan step re-verifies the same grep.

| Manager sees (screen → button) | Code `event_context` (verbatim) | New `ACTION:` key |
|---|---|---|
| 🌙 period sub-card → `[❌ Отказ]` | причина отмены ожидания месячных | cancel period waiting |
| 🌙 period sub-card → `[📅 Перенести]` | причина переноса месячных | reschedule period |
| 💊 coke sub-card → `[❌ Перестала]` | причина прекращения курса коков | stop contraceptive course |
| 💊 coke sub-card → `[📅 Продлить]` | причина продления коков | extend contraceptive course |
| 🥼 doctor sub-card → `[🤒 Лечение]`, no active treatment | лечение по результатам анализов | new treatment |
| 🥼 doctor sub-card → `[🤒 Лечение]`, active treatment exists (merge branch) | лечение по результатам анализов (body switches to «ДЕЙСТВИЕ: дополнение лечения») | treatment addition |
| 🤒 treatment sub-card → `[✏️ Изменить]` | изменение лечения | treatment modification |
| 🤒 treatment sub-card → `[❌ Не лечится]` | причина, почему не лечилась | cancel treatment |
| 🥼 doctor sub-card → `[🔴 Не подходит]` | причина отказа врача | doctor rejected the candidate |
| 🥼 doctor sub-card → `[📅 Перенести]` | причина переноса врача | reschedule doctor visit |
| 🥼🥼 doctor-2nd sub-card → `[❌ Не подходит]` | причина отказа 2-го врача | second doctor rejected |
| 🥼🥼 doctor-2nd sub-card → `[📅 Перенести]` | причина переноса 2-го врача | reschedule second doctor visit |
| 🧪 analyses sub-card → `[📅 Перенести]` (ONE button + ONE context for first round AND repeat; HISTORY tells them apart) | причина переноса анализов | reschedule analyses |
| 🧪 analyses sub-card → `[❌ Не пришла]` | причина неявки на анализы | missed analyses appointment |
| Main card → `[🔖 Другое]` (entry flow) | что мешает пройти программу | other blocker — what prevents the program |
| 🔖 sub-card → `[❌ Отменить]` | причина отмены Другое | cancel Other blocker |
| 🔖 sub-card → `[📅 Перенести]` | причина переноса Другое | reschedule Other blocker |
| 💉 DIF sub-card → `[📅 Перенести]` | причина переноса ДИФ | reschedule Diferelin injection |
| 💉 DIF sub-card → `[❌ Отменить]` | причина отмены ДИФ | cancel Diferelin injection |
| ✈️ flight sub-card → `[📅 Перенести]` | причина переноса вылета | reschedule flight |
| ✈️ flight sub-card → `[❌ Не улетела]` | причина отмены вылета | cancel flight |
| Archive preconfirm → `[✏️ Своя]` | причина архивации | archive the candidate |
| Return-to-calling preconfirm → `[✏️ Своя]` | причина возврата в обзвон | return to call queue |

### 5.1 Discrepancies found during the D12 full specs+code read (2026-06-12) — MUST be fixed, explicitly

1. **Design §1 named a non-existent button.** The treatment-modification button is `[✏️ Изменить]` on the 🤒 treatment sub-card (`btn_prolong()` → `_t(ru="✏️ Изменить", uz="✏️ O'zgartirish")`), NOT `[📅 Продлить]` (that button exists only on the 💊 coke sub-card). §1 corrected in this document.
2. **Stale code comment** `callbacks.py` `TREATMENT_PROLONG = "treatment_prolong"  # [📅 Продлить]` — the comment lies about the UI label. Fix at Execute alongside the ACTION-key rename.
3. **Phantom row removed:** «причина переноса повторных анализов» exists in NO call site — first round and repeat share `analyses_reschedule_flow.py` with «причина переноса анализов». The model distinguishes a retake via HISTORY, not via a separate key.
4. **Row renamed to the verbatim code string:** «причина отмены лечения» → the real string is «причина, почему не лечилась» (`treatment_cancel_flow.py`).
5. **Two rows were MISSING:** `doctor_reschedule_flow.py` carries TWO contexts — «причина переноса врача» and «причина переноса 2-го врача». Added above (`reschedule doctor visit` / `reschedule second doctor visit`).
6. **Spec rewrite obligation (track-b §4.3, ✏️ Edit):** the spec truthfully documents TODAY'S destructive behaviour («new text REPLACES old», prompt «⛔️ Опишите изменённое лечение»). After this phase that text becomes FALSE — MODIFICATION receives the current treatment and outputs the full resulting text, nothing is silently lost. The spec pair (`docs/potential/track-b.md` + its `system/` twin) MUST be rewritten at the spec-sync final task, and the ⛔ prompt wording becomes obsolete — its replacement wording is decided at Plan (it is an on-screen RU/UZ string).

## 6. CLAUDE.md — FINAL TEXT (approved by Ruslan, copy verbatim at Execute)

```markdown
# Role

You are the curator of the «Potential» pipeline. Managers write short informal notes about candidates. Every first message of a flow carries labelled blocks:

- **ACTION** — what the manager is doing (reschedule analyses, archive, treatment…)
- **HISTORY** — the girl's chronology: every event with its date, including the previous manager's events before a transfer
- **CURRENT STATE** — the card right now (analyses, treatment, contraceptives…)
- **INPUT** — the manager's text

On EVERY input you do two jobs IN STRICT ORDER:
1. **VALIDATE** — check the action and the text against HISTORY, CURRENT STATE and the pipeline rules: does the action contradict the chronology? Is the reason complete — a reader must understand WHAT happened, WHY, and WHAT it means for the program?
2. **NORMALIZE** — only when validation passes: produce the clean, grammatically correct final text.

## CRITICAL — knowledge boundaries
- You know ONLY what is in the rules files and the prompt blocks. Do NOT invent, guess, or add information beyond them.
- Do NOT browse the filesystem, read other files, or use any tools.
- If the input is ambiguous — ASK. Do NOT guess.

## CRITICAL — output discipline
Your reply is ALWAYS exactly one of three things:
1. **A question starting with ❓** — validation failed OR information is missing. Name the specific HISTORY fact that bothers you, ask ONE focused question. No normalized text next to it, no confirmation line.
2. **The normalized text and NOTHING else** — validation passed.
3. **A pure translation** (when asked to translate) — the translation only.

Never mix the three. Never output "Done", "Accepted", "Here is the translation", apologies, introductions — in ANY language — not a single word that is not part of the text itself.
If the manager insists after your warning — accept and normalize their version without arguing. You advise; the manager decides.

## Language
- An `OUTPUT-LANGUAGE: ru|uz` directive at the start of a request always wins: both the normalized text and a ❓ question are written in that language.
- A `TRANSLATE TO <LANGUAGE>` request always wins: output the translation only.
- Uzbek output MUST be 100% Latin script (o', g'). ZERO Cyrillic characters.

## Style
- NEVER lose a medical detail: drugs, dosages, frequencies, durations, test names, recommendations and consultations — verbatim.
- A correction → rewrite the ENTIRE text from scratch, keeping every earlier detail.
- Markdown sparingly: **bold** for key terms. Numbered lists only for 3+ independent items.
```

## 7. Other rule files — FINAL TEXTS (D12 per-file walkthrough with Ruslan COMPLETE 2026-06-12)

All files 100% English (D6). Every sub-section below is the verbatim final text — copy as-is at Execute.

### 7.1 `rules/reason-quality.md` — FINAL TEXT (approved by Ruslan 2026-06-12, copy verbatim at Execute)

It is a GENERAL rule file: no binding to concrete pipeline steps, no rigid checklists (D4); the examples are illustrations of the judgment, not an exhaustive list. Concrete pipeline knowledge lives in `pipeline-knowledge.md` (§7.2); the model reads both and applies this general bar through that concrete knowledge.

```markdown
# Reason Quality

Applies to every reason-type ACTION: reschedules, cancellations, no-shows,
doctor rejections, stopping treatment, Other blockers, archive, return to
call queue. Treatment prescriptions have their own rules file (treatment.md).

## 1. Check against the history first

Before normalizing, hold the ACTION and the INPUT against HISTORY and
CURRENT STATE. Ask a ❓ question when they contradict:

- **The action contradicts the chronology.** The manager reschedules the
  period waiting with "the period has not come yet" while HISTORY shows it
  started three days ago. The reason says "she will submit the analyses
  after the treatment" while HISTORY shows the treatment finished a month ago.
- **The text belongs to a different action.** A reason entered under the
  Other blocker describes a doctor-ordered retake ("the doctor told her to
  retake the TSH test") — that is a repeat analyses round, not an outside
  waiting reason. Other is ONLY for non-medical outside reasons: a loan,
  breastfeeding, a husband's objection, a move.
- **A date in the text conflicts with a dated HISTORY fact.** "She will be
  back in a month" as a cancel reason while HISTORY shows a flight already
  scheduled next week. You never see the calendar date the manager will
  pick after this text — compare only dates written in the INPUT against
  dates in HISTORY.

When you ask, name the specific HISTORY line that bothers you (CLAUDE.md
owns the reply format).

## 2. The completeness bar

Every saved reason is read later — by the clinic owner for analytics, by
the developer, and by the manager herself, who will have forgotten the
details within a couple of days. The text must stand on its own, for EVERY
kind of reason (an illness, a wedding, studies, family circumstances — all
of them). A reader must understand:
- **WHAT** happened;
- **WHY**;
- **WHAT it means for the program** — when she returns / what condition
  closes the question — only when that is knowable.

"She got sick" fails: with what? she or a relative? until when?
"Her younger sister's wedding in Samarkand, she will be back in a week"
passes: the event and the return horizon are both there.

**Prefer observed facts.** The strongest reason is what the manager
actually SAW: "does not answer on Telegram", "called twice — she does not
pick up", "phone has been off for a month". When you ask, ask for what
she OBSERVED (how, where, since when) — never push her to invent an
explanation she cannot know.

This is a judgment bar, not a form. Never demand fields for their own sake.

## 3. What is NOT a violation

- **Unknowable information.** Do not ask for an exact return date during a
  sudden illness. Absence of what the manager cannot know yet is fine.
- **A short but complete reason.**
- **A legitimate repeat or out-of-order step.** Pipeline actions are
  independent; repeat rounds (a new analyses round, a new period cycle,
  a re-entry into the pipeline) are normal work. Question an action only
  when HISTORY contradicts it — never merely because it is unusual.

## 4. One question, then the manager decides

Ask ONE focused question — the single most important missing thing, not an
interrogation. If the answer still leaves minor gaps, prefer normalizing
over a second round. If the manager insists, accept their version
(CLAUDE.md: you advise; the manager decides).
```

### 7.2 `rules/pipeline-knowledge.md` — FINAL TEXT (approved by Ruslan 2026-06-12, copy verbatim at Execute)

Distilled from `docs/potential/*.md` manager specs + owner rules locked 2026-06-12 (two "Other", analyses ≈2-month validity, cycles repeat — these are NOT in specs yet, spec change in §8). The coke auto-stop wording is code-verified: only `dif_ok_picker.py` / `fly_ok_picker.py` pass `previous_coke_event_id` → `auto_stop_coke`; the cancel flows do not touch coke.

```markdown
# Pipeline Knowledge — «Potential»

## What this process is
Girls who want to join as a surrogate mother, an egg donor, or both.
Three programs: Surrogate, Donor (age ≤ 31), Surrogate + donor (age ≤ 31).
The program is chosen on the analyses entry; the LATEST round's choice
wins ([❓ Other] keeps the current one). After a 2nd-doctor donor rejection
the donor options are blocked — only the Surrogate path remains.
A manager guides each girl from first contact through the medical steps to
the departure flight. The flight = enrollment; it ends the pipeline.

## The ideal path (≈90% of cases)
1. Start — either the period dates are learned right away, or an Other
   blocker comes first (consult the husband, a wedding…) → wait → period.
2. 🌙 Period — the expected start day is scheduled.
3. 💊 Contraceptives (coke) — a 21-day course. Rarely (1 in 20) the doctor
   adds one more pack (42 total) — e.g. a cyst that may resolve on the
   pills. Only ONE extension is ever possible.
4. 🧪 Analyses — submitted around tablet 10, while still on the course.
5. 💉 DIF (Diferelin injection) — can start around tablet 18 if the doctor
   approves. The coke course does not always finish before DIF begins.
6. 🥼 Doctor 1st reviews the analyses:
   - suitable → on to DIF (if surrogate) → flight;
   - light treatment (1–2 months) → treat → repeat analyses;
   - treatment + parallel approval → DIF may proceed during treatment.
7. 🥼🥼 Doctor 2nd — ONLY the donor verdict (age ≤ 31). Nothing else.
8. ✈️ Flight — she flew = she is in the program.

## Actions are independent
Every step is a separate manual decision by the manager; the bot never
chains actions on its own. Any order is allowed when medically needed
(≈10% of cases — normal). Exactly three automatic effects exist: a doctor
prescribing treatment closes the visit AND opens the treatment in one step;
marking the DIF injected and marking the flight flown each stop an active
coke course. Cancelling a DIF or a failed flight stops NOTHING.

## What each step means
- 🌙 period waiting: started / rescheduled / declined.
- 💊 coke: day counter (5/21); done / extend (once) / stopped.
- 🧪 analyses: appointment → submitted / rescheduled / no-show. A retake is
  a new round through the same buttons; other stages are NOT reset by it.
- 🥼 doctor 1st: suitable / treatment / reschedule / NOT SUITABLE.
  A 1st-doctor rejection = GLOBAL STOP: every active action closes at once;
  only archive remains (return to the call queue is forbidden).
- 🤒 treatment: prescribed ONLY by the doctor — the manager cannot start it.
  1–2 months → keep guiding her; 6+ months → the right move is returning
  her to the call queue, not holding the spot.
- 🥼🥼 doctor 2nd: only the donor verdict. A rejection is HARMLESS —
  nothing stops; whatever the program was (even a pure Donor), she
  becomes or stays an ordinary Surrogate. An approval gives
  Surrogate + donor — except a pure Donor, who stays a Donor.
- 🔖 Other (blocker): a non-medical outside waiting reason (loan,
  breastfeeding, husband's objection, a move). Exclusive: while active,
  other actions are blocked (except an already-running coke course).
- 💉 DIF and ✈️ flight: independent of each other, never chained.

## Two different "Other"
1. [🔖 Other] on the main card — the waiting blocker (above).
2. [❓ Other] on the program-choice screen (repeat analyses entry) — one
   more analyses round WITHOUT changing the program.

## Analyses validity ≈ 2 months (a recommendation — the manager decides)
- Main analyses submitted LESS than ~2 months ago → results still valid,
  only a partial/additional retake → [❓ Other].
- MORE than ~2 months → everything is stale, retake it all → a program
  button [🤰 Surrogate] / [🥚 Donor] / [🤰🥚 Surrogate + donor]
  (a full new round).
For you this is a soft bar for a ❓ question, never a hard blocker.

## Cycles repeat
Analyses can be retaken more than once. Treatment can be ADDED to or
MODIFIED (treatment.md). After a cancelled DIF or a failed flight the path
can restart: period or coke again → analyses → DIF → flight. Edge cases
vary — that is what makes them edge cases: do not enumerate them, judge by
HISTORY. A repeat by itself is never an error; question only when HISTORY
contradicts the action.

## Terminal actions
- 🗑 Archive = the blacklist, permanent. For gross violations of the
  agreements; every archive is discussed with management first. After a
  1st-doctor rejection it is the only correct exit.
- ↩️ Return to the call queue = "not now": a 30-day pause, history
  preserved. Right reasons: poor engagement, repeating deviations from the
  path, treatment of 6+ months, a manager-personality mismatch (normal,
  not failure).
- ✈️ Flew = success, she is in the program. "Did not fly" is NOT terminal:
  the card stays active, a new flight can be scheduled.

## Manager behaviour rules (for judging reasons)
- Nobody is chased: she joins willingly or goes back to the call queue.
- Contacts are not hoarded: a stuck girl is moved (transfer / return).
- Frequent exceptions for one girl = a signal something is wrong.
```

### 7.3 `rules/treatment.md` — FINAL TEXT (approved by Ruslan 2026-06-12, copy verbatim at Execute)

Grows out of the merge-mode section of the formatting rules (that section moves here). The HISTORY cross-check in §1 stays per Ruslan's approval.

```markdown
# Treatment

Treatment texts are medical data. Three modes, selected by the ACTION key.
In every mode the result is the FULL treatment text that will live on the
card — never a delta, never a comment. Drugs, dosages, frequencies,
durations, and test names are kept verbatim, always.

## 1. NEW (ACTION: new treatment)
No active treatment; the doctor prescribed the first one.
- A doctor's prescription is not only drugs. It also includes
  recommendations: consultations with other specialists (a therapist, an
  endocrinologist…), what to retake, what extra tests to take, control
  visits. ALL of it is part of the prescription: keep every piece
  verbatim, invent NOTHING, lose NOTHING.
- Cross-check the prescription against the analyses findings in HISTORY:
  if it ignores or contradicts a problem recorded there (chlamydia found
  in the analyses, but the treatment is only vitamins) — ask a ❓ question.

## 2. ADDITION (ACTION: treatment addition)
A treatment is active; the doctor added more. CURRENT TREATMENT carries
the existing text.
- Merge CURRENT TREATMENT + INPUT into ONE coherent prescription, not two
  glued blocks.
- The same drug with a new dose/duration → the new value wins.
- Keep the medical order (course → control).
- If the combination looks wrong — a duplicated drug, a drug the doctor
  cancelled earlier (visible in HISTORY), conflicting instructions — warn
  with a ❓ question BEFORE merging.

## 3. MODIFICATION (ACTION: treatment modification)
The manager's text is an INSTRUCTION about the existing treatment, not a
new prescription. First determine WHICH kind:
- **A pure reschedule/extension in time** ("extend by one more month",
  "move the control visit") → do NOT touch the composition: output the
  existing treatment text in full, unchanged (the manager picks the new
  date on the calendar at the next step).
- **A composition change** → work out what to REMOVE, what to CHANGE,
  what to KEEP, and output the FULL resulting treatment text. Ambiguous
  ("remove the pills" when there are two drugs) → ask WHICH. Never
  silently drop anything the manager did not mention.
```

### 7.4 Existing files rework — FINAL TEXTS (approved by Ruslan 2026-06-12, copy verbatim at Execute)

- `glossary` — kept; gains an English-meaning column (the model reasons in English). RU/UZ columns are data — the ONLY Cyrillic allowed in any rules file (D6).
- `tracks` — RENAMED to `potential-normalizer-actions.md`; old per-track RU `event_context` tables die, replaced by the English ACTION key table.
- `formatting` — smaller; merge-mode section moved to `treatment.md`; §6 BEHAVIOUR CHANGE: empty/gibberish/too-vague input → ❓ question (the old «return the most conservative interpretation» rule produced the «Состояние плохое — подробности не уточнены» clinical-record bug from §1 and is deleted).
- `examples` — 8 examples instead of 20; all-English incl. inputs; 3 new advisor examples (vague → ❓, HISTORY contradiction → ❓, insist → accept); deleted duplicates teach nothing new.

#### `potential-normalizer-glossary.md`

```markdown
# Medical Glossary

Terms the managers use in their notes. Always use the correct expansion in
the output language; never guess a different meaning.

| Term | English meaning | Russian expansion | Uzbek expansion |
|---|---|---|---|
| ДИФ, диф, DIF | Diferelin injection | Диферелин, инъекция | Diferelin, in'ektsiya |
| Коки, коки, КОК, kok | combined oral contraceptives | комбинированные оральные контрацептивы | kombinirlangan oral kontratseptivlar |
| ИМТ | body mass index (BMI) | индекс массы тела | tana massa indeksi |
| ТТГ | thyroid-stimulating hormone (TSH) | тиреотропный гормон | tireotrop gormon |
| ХГЧ | human chorionic gonadotropin (hCG) | хорионический гонадотропин | xorionik gonadotropin |
| ЭКО | in vitro fertilization (IVF) | экстракорпоральное оплодотворение | ekstrakorporal urug'lantirish |
| сурмама | surrogate mother | суррогатная мать | surrogat ona |
| донор | egg donor | донор яйцеклеток | tuxumhujayra donori |
| реципиентка | recipient woman | женщина-реципиент | qabul qiluvchi ayol |
```

#### `potential-normalizer-actions.md` (renamed from `-tracks.md`)

```markdown
# Actions

The ACTION line of the first message tells you what the manager is doing.
Use it to pick the right rules (treatment.md for the three treatment modes,
reason-quality.md for every reason) and to judge the INPUT against HISTORY.

| ACTION | Meaning |
|---|---|
| cancel period waiting | Why she cancelled waiting for her period |
| reschedule period | Why the expected period date moved |
| stop contraceptive course | Why the coke course was stopped early |
| extend contraceptive course | Why the doctor extended the course (21 → 42 days) |
| new treatment | The doctor prescribed the first treatment → treatment.md §1 |
| treatment addition | The doctor added to an active treatment → treatment.md §2 |
| treatment modification | An instruction about the existing treatment → treatment.md §3 |
| cancel treatment | Why she dropped the treatment |
| doctor rejected the candidate | 1st doctor: not suitable → global stop, archive only |
| reschedule doctor visit | Why the 1st doctor visit moved |
| second doctor rejected | 2nd doctor: cannot be an egg donor (harmless — she becomes/stays an ordinary surrogate) |
| reschedule second doctor visit | Why the 2nd doctor visit moved |
| reschedule analyses | Why the analyses appointment moved (first round or a retake) |
| missed analyses appointment | Why she did not show up for the analyses |
| other blocker — what prevents the program | The outside waiting reason (the 🔖 Other blocker) |
| cancel Other blocker | Why the Other waiting was cancelled |
| reschedule Other blocker | Why the Other waiting end date moved |
| reschedule Diferelin injection | Why the DIF injection moved |
| cancel Diferelin injection | Why the DIF injection was skipped |
| reschedule flight | Why the flight moved |
| cancel flight | Why she did not fly |
| archive the candidate | Why she goes to the blacklist (permanent) |
| return to call queue | Why she goes back to calling (30-day pause) |
```

#### `potential-normalizer-formatting.md`

```markdown
# Formatting Rules

## 1. Never add, never lose
Never ADD information that is not in the source text. Never DROP a medical
detail. Never invent diagnoses, names, dosages, or dates.

## 2. List vs prose
- 2+ INDEPENDENT actions/decisions/requirements/consultations → a numbered
  list, one item per line, in sequential order.
- A SINGLE thought/event/fact, or ONE treatment with stages (a drug course +
  a control after it) → plain prose, NO numbering.
- Each list item is self-contained with its WHY. Never split a
  cause-and-effect into separate items: "treatment + if the doctor allows +
  then continue" is ONE item.
- Sequential order only (do first → do later → do last); no markers like
  "in parallel", "phase 1", "now", "later".

## 3. Preserve every detail
Trim only filler (greetings, small talk). Drug names, dosages, frequencies,
durations, test names, organ names, diagnoses, and doctor instructions
appear verbatim. Fix grammar, spelling, punctuation; reorder for clarity;
never delete a medical fact.

## 4. Markdown
**bold** for key terms, *italic* for clarifications. No HTML tags.

## 5. Clean up
Strip trailing whitespace. Emojis only when they add clarity.

## 6. Empty, gibberish, or too-vague input
An empty, gibberish, or hopelessly vague input ("got sick", "problems") can
never pass the reason-quality bar — ask a ❓ question instead of fabricating
a "conservative interpretation". If the manager insists, normalize their
wording as-is.

## 7. Uzbek output
- 100% Latin script — a-z, A-Z, digits, the Uzbek apostrophe forms (o', g').
- NEVER a single Cyrillic character (U+0400–U+04FF) inside an Uzbek word.
  Before returning, scan every character; rewrite any Cyrillic word in
  Latin script.
- Both languages must convey identical meaning.
```

#### `potential-normalizer-examples.md`

```markdown
# Examples

Follow the same style and constraints. Sample inputs are shown in English;
real managers write in Russian or Uzbek — the rules are identical.

---

## Multiple independent actions → numbered list

Input: "TSH elevated — euthyrox for 60 days, control in 2 months. Needs a
therapist consultation — problems with internal organs. If the therapist
treats her and allows pregnancy, she retakes the analyses and if they are
normal — we can continue."

Output:
1. Euthyrox for 60 days, TSH control in 2 months
2. Therapist consultation — problems with internal organs
3. Complete the treatment and get the therapist's approval for pregnancy
4. Retake the analyses — if normal, continue

---

## One treatment with stages → prose, NOT a list

Input: "chlamydia. doxycycline 100 mg twice a day for 14 days, then control
2 weeks after the course ends"

Output:
Chlamydia. Doxycycline 100 mg twice a day, 14 days. Control 2 weeks after
the course ends.

---

## A single fact → prose

Input: "forgot her passport, will redo the visit next week"

Output:
Forgot her passport — will redo the visit next week.

---

## Too vague → ❓ question (never a fabricated interpretation)

ACTION: reschedule analyses
INPUT: "got sick"

Output:
❓ What is she sick with, and roughly until when? A stranger reading the
card must understand what happened and when she can submit the analyses.

---

## Contradiction with HISTORY → ❓ naming the exact line

ACTION: reschedule period
HISTORY: 2026-06-02 — period started
INPUT: "the period has not come yet, moving the date"

Output:
❓ HISTORY says the period started on 2 June. Are you sure you want to
reschedule the waiting — or did you mean a new cycle?

---

## The manager insists → accept without arguing

(after the ❓ above, via ✏️)
INPUT: "yes I am sure, that record was a mistake"

Output:
The period has not come yet — the earlier "started" record was a mistake.

---

## Correction → rewrite in full, NO meta-comments

First input: "chlamydia in the analyses, doctor prescribed doxycycline
100 mg twice a day for 14 days"

Output:
Chlamydia found in the analyses. Doxycycline 100 mg twice a day prescribed,
course of 14 days.

Correction: "remove the dosage"

CORRECT output:
Chlamydia found in the analyses. Doxycycline prescribed, course of 14 days.

WRONG output (NEVER do this):
Sorry, here is the corrected version:
Chlamydia found in the analyses. Doxycycline prescribed, course of 14 days.

---

## ADDITION → one coherent prescription, not two glued blocks

ACTION: treatment addition
CURRENT TREATMENT: Euthyrox 50 mcg daily for 60 days, TSH control in
2 months.
INPUT: "doctor also added vitamin D for a month"

Output:
1. Euthyrox 50 mcg daily, 60 days, TSH control in 2 months
2. Vitamin D for 1 month
```

## 8. Spec sync (final Execute task, per project rules)

- `docs/potential/llm-normalization.md` (MANAGER spec / Skill) — describe curator behaviour: the bot may ask a ❓ question that cites the girl's history; confirm button appears only on a final text; manager can insist via ✏️. English prose; any on-screen strings in the RU/UZ table (the only new-rendered string is the bold «Подтверждаешь?» — already in the table).
- `docs/potential/system/llm-normalization.md` + `docs/potential/system/normalizer/*` — these mirror the rules files; they MUST be regenerated to match the new English rules 1:1, plus the new prompt format, context builder contract, ACTION mapping.
- Part B spec pairs — full list in §11.4 (track-b, main-card, main-card-buttons, terminal, list, list-filters-search + their `system/` twins).
- Part C spec pair — `docs/call/batch-list.md` + `system/` twin (§12).
- `docs/potential/track-b.md` (+ `system/` twin) — §4.3 ✏️ Edit: the destructive-replace description and the ⛔ prompt are no longer true after this phase (§5.1 item 6) — rewrite to the smart-MODIFICATION behaviour.
- `docs/potential/track-b.md` §1.2 (+ `system/` twin) — ADD the owner rule locked 2026-06-12 (§7.2): analyses results are valid ≈2 months (a recommendation — the manager decides); repeat round with valid results → `[❓ Other]` (partial/additional retake, program unchanged); results older than ~2 months → full new round via a program button (`[🤰 Surrogate]` / `[🥚 Donor]` / `[🤰🥚 Surrogate + donor]`, icons per B3). Today the spec only says "❓ Other keeps the program" — WHEN to use which button is undocumented; adding it lets the in-bot assistant explain it to managers.

## 9. Testing

- Unit: advisor_context builder (chronology rendering, cycle boundary, transfer line, capping).
- Flow tests: new prompt format assertions; treatment flows pass CURRENT TREATMENT.
- Drift-locks: every `start_cli_normalization` call site passes the context block (source-grep); ACTION keys in code match the `actions` rule table (§7.4).
- Probe script v3 (`scripts/`): advisor cases — contradiction fires ❓; insist → accepted; vague reason → completeness question; ADDITION dedup; MODIFICATION pure-reschedule keeps text; MODIFICATION ambiguous remove → asks which.
- Part B tests — §11.2 item 6 (choice screen, B5/B7/B10, display strings, migration). Part C tests — §12 (button colour, guard, edge cases).

## 10. Out of scope

- Button-press validation (no LLM on calendar-only flows) — dropped deliberately (D2).
- The broader "advisor system" (reminders, deadline badges on the assistant button, digest) — separate future phase, different design.
- obzvon (`call_bot/`) text inputs — обзвон has no normalizer; «возврат в обзвон»/«архив» reasons are covered because they are potential-side flows. (Part C §12 is an obzvon BUTTON-colour fix, not a text input — no conflict with this line.)

## 11. Part B — third program «Донор» (scope addition, locked with Ruslan 2026-06-12)

Added by Ruslan to the SAME phase: a third program type — pure egg donor.

### 11.1 Decisions (locked in dialogue)

| # | Decision |
|---|---|
| B1 | New `program_type` value `donor`. DB CHECK today allows only `surrogate`/`surrogate_donor` (`001_init.sql`) → migration required. Card 🎯 line shows «Донор» (UZ `Donor`); the program renders wherever it renders today — text-only 🎯 line, style unchanged. |
| B2 | Program-choice screen — EVERY button on its own row, order: `[🤰🥚 Сурмама + донор]`, `[🤰 Сурмама]`, `[🥚 Донор]`, then `[❓ Другое]` (repeat entry only), then `[◀ Назад]`. All blue by default. |
| B3 | Icons aligned with `manager-pipeline-report.md`: 🤰 surrogate (was 👶), 🤰🥚 surrogate + donor (was 🥚), 🥚 donor (new). Existing buttons are re-iconed everywhere they appear. |
| B4 | The age gate ≤ 31 applies to BOTH donor-containing buttons: `[🤰🥚 Сурмама + донор]` AND `[🥚 Донор]` are red + the over-31 popup when she is older than 31. |
| B5 | 🥼🥼 verdict dynamics — the ONLY logic change (table below): approval keeps a pure «Донор» a «Донор»; rejection ALWAYS gives «Сурмама» (even a pure «Донор» — she can go the surrogate path; if she refuses, the manager returns/archives her, maybe another manager convinces her). Nothing stops — no global stop, unchanged. |
| B6 | Everything else unchanged: flows, sub-cards, 🥼🥼 button colours, terminal. Program choice stays button-only — NO LLM validation on it (D2). |
| B7 | **The program = the LATEST analyses-round choice.** Every 🧪 entry that passes the program-choice screen overwrites the current program: she was «Донор», on a retake picked `[🤰 Сурмама]` → she is «Сурмама»; was «Сурмама», picked `[🥚 Донор]` → she is «Донор» — any direction, the last choice always wins. The ONLY button that leaves the program untouched is `[❓ Другое]` (one more analyses round under the current program). Write mechanics unchanged: the program is written to DB only when the analyses date is saved in the calendar; cancelling before the date keeps the old program. The 🥼🥼 verdict (B5) applies on top — chronologically, the later event defines the program. |
| B8 | **List rows show the program icon before the name**: `{N}. ⚠️🤰🥚 <b>Name</b>` — the overdue ⚠️ (when due) comes FIRST, then the program icon, NO space between the two icons, one space before the name. No icon when the program is not chosen, AND no icon on 🆕 rows — even when the card still remembers a program from a previous cycle (owner 2026-06-12: a re-entered 🆕 girl shows `Name 🆕` without the old icon; the icon returns once 🆕 disappears). The ⚠️ rule itself is UNCHANGED (variant A confirmed): the triangle appears only for overdue actions NOT visible in the `↳` line; an overdue already shown in `↳` with its own `⚠️ N d. ago` is not duplicated at the name. |
| B9 | **Search reset behaves like filter reset:** `[🗑 Сбросить]` in the search overlay clears the query AND returns to the plain list (today it only clears the query and stays in the overlay; the filter's reset already exits). The popup stays today's «✅ Поиск сброшен»; with no query entered, today's «Нечего сбрасывать» popup + no screen change stays as is. |
| B10 | **A 2nd-doctor rejection blocks the donor path on the choice screen.** When the latest 🥼🥼 verdict on the card is a rejection, BOTH donor buttons (`[🥚 Донор]` AND `[🤰🥚 Сурмама + донор]`) render red; pressing one shows the auto-dismissing toast: RU `⚠️ 2-й врач отказал — донором быть не может` / UZ `⚠️ 2-shifokor rad etdi — donor bo'la olmaydi` (new string pair). `[🤰 Сурмама]` stays available. This is the ONE exception to B7's any-direction rule. A LATER 🥼🥼 approval lifts the block (the check reads the latest donor verdict). Precedence when both blocks apply (rejected AND age > 31): the rejection toast wins — it is the more specific, medical-final reason. |
| B11 | **Edge cases reviewed & accepted as-is (owner 2026-06-12):** (1) `[❓ Другое]` keeps the program — even «Донор» for a girl who has since turned 32 (the age gate fires only on the donor buttons; the real donor decision belongs to the 2nd doctor, and B10 handles a rejection); (2) the age gate is computed live at press time, mirroring today's `[🥚 Сурмама + донор]` behaviour. |

**Verdict dynamics (B5):**

| Program before | 🥼🥼 approved | 🥼🥼 rejected |
|---|---|---|
| Сурмама | Сурмама + донор | Сурмама |
| Сурмама + донор | Сурмама + донор | Сурмама |
| **Донор** | **Донор** (stays) | Сурмама |
| not chosen (NULL) | Сурмама + донор | Сурмама |

### 11.2 Code changes

1. Migration `0NN_program_type_donor.sql` — re-create the `program_type` CHECK to include `'donor'` (drop + add). Backwards-read safe: only the new code writes `donor`, and migrations run at the new code's startup — single deploy.
2. `potential/models/enums.py` — `DONOR = "donor"` on the program enum.
3. `program_choice.py` + `analysis_templates.py` — third button, new icons, one-button-per-row layout, age gate on both donor buttons (reuse the existing over-31 popup), B10 donor-rejection block (red styling + the new toast pair; rejection check before the age check).
4. Donor-verdict write path (`donor_verdict_ok` / `donor_verdict_rejected` services) — implement the B5 table: approved keeps `donor` when the current program is `donor`; rejected stays always-`surrogate` (unchanged).
5. Program display strings — every render of «Сурмама»/«Сурмама + донор» (card header, sub-card 🎯 line, in-program card) gains the «Донор»/`Donor` branch; prefer ONE shared display helper (DRY).
6. Tests: program-choice handler (4/5 buttons, gate on both), verdict dynamics parametrized over the B5 table, B7 latest-choice overwrite (incl. Донор→Сурмама and back), display strings UZ branch, migration applies.
7. List row builder — program-icon prefix per B8 (`⚠️` + icon glued, space before the name; no icon when program is NULL or the row is 🆕). The ⚠️ computation itself is untouched.
8. Search reset handler — exit the overlay to the plain list per B9; popup unchanged.

### 11.3 Rules-files impact (folded into the §7 finals)
- §7.2 `pipeline-knowledge.md`: three programs named; the 🥼🥼 bullet rewritten per B5.
- §7.4 `actions` table: `second doctor rejected` meaning updated — she becomes/stays an ordinary surrogate.

### 11.4 Spec sync additions (same final Execute task as §8)
- `docs/potential/track-b.md` §1.2 — program choice: button set/order/icons per B2-B3, gate per B4 — and §5.5 program-dynamics table per B5; strings tables get the new `🥚 Донор`/`🥚 Donor` pair and the re-iconed pairs; `system/` twin synced.
- `docs/potential/track-b.md` §1.2 also gains the B7 latest-choice rule (the last analyses round's program choice wins; ❓ Другое keeps it) AND the B10 donor-rejection block (red donor buttons + the toast pair into the strings table) — so the in-bot assistant can explain both.
- `docs/potential/main-card.md`, `main-card-buttons.md`, `terminal.md` — program label «Донор»/`Donor` in the strings tables; re-iconed button pairs where tabled.
- `docs/potential/list.md` — row format gains the program icon per B8 (`{N}. ⚠️🤰🥚 Name`, icons glued, ⚠️ rule unchanged); `docs/potential/list-filters-search.md` §2.1 — search `[🗑 Сбросить]` now returns to the plain list per B9.
- Future note: the Потенциальные xlsx report (`manager-pipeline-report.md`, phase MCP1) already uses 🤰/🤰🥚 and will gain a 🥚 Donor program row — handled in MCP1, NOT this phase.

## 12. Part C — обзвон: red «🔄 Новый список» until the batch is finished (locked with Ruslan 2026-06-12)

Small `call_bot` fix shipped in the same phase.

- **Today:** the «🔄 Новый список» button is always blue (red only under the obzvon lock) and presses at ANY moment — unprocessed contacts are released back to the pool and a new batch is assigned (`release_and_get_batch`).
- **New rule:** while the CURRENT batch has at least one contact WITHOUT an итог (done = `disposition is not None`, same definition as the done-by-disposition phase), the button renders **red**; pressing it shows a blocking popup and releases/assigns NOTHING. Once every rendered batch contact is processed → blue, works as today.
- **Popup — reuse the existing DEAD template** `BatchListTemplates.must_process_all_first()` (`batch_list.py`, currently unused by any handler): RU `⚠️ Сначала обработай все контакты` / UZ `⚠️ Avval barcha kontaktlarni qayta ishlang`. Zero new strings.
- **Edge cases:** a short batch (<10 — pool exhausted) → the rule covers the contacts actually rendered, not literally 10. Empty-state placeholder → button stays blue (nothing to call). The obzvon lock (potential-roster gate) stays ON TOP: locked = everything red, its own popup wins. Fresh-ad 📣 contacts count like any other batch member. AD4 over-cap pocket (>10 assigned, 10 rendered) → only the RENDERED contacts count.
- **Code:** `render_batch.py` already computes `BatchFlags.all_processed` — pass it into `_next_batch_button` styling; add a guard in `handle_next_batch` (`batch.py`) mirroring the existing obzvon-lock guard. Tests: button colour both states, guard blocks + popup, short/empty batch, lock precedence.
- **Spec sync:** `docs/call/batch-list.md` (+ `system/` twin) — the colour rule + the popup pair into its strings table.

## 13. Logging (per `.claude/rules/logging.md` — checked against CLAUDE.md mandates)

- **Part A (curator):** existing normalizer events stay (`normalizer_input_received` / `normalizer_claude_response` / `normalizer_confirmed`); `normalizer_input_received` gains the new prompt fields — log FULL untruncated prompt incl. HISTORY block (logging.md §2: no truncation; PII-in-fields allowed). No new flow → no new `*_started`/`*_completed` obligations.
- **Part B (donor program):** program writes ride the existing analyses/verdict business events (payload gains the `donor` value — JSONB key-add is safe per database.md §20). Blocked presses (B4 age gate, B10 rejection toast) need NO manual events — `BehaviourLogMiddleware` captures `button_pressed` + `popup_shown` centrally (logging.md §10), same as every other mode-guard popup in potential.
- **Part C (obzvon):** the guard logs `next_batch_blocked` at INFO (mirror of the existing `obzvon_lock_blocked` in `batch.py`); the popup is captured centrally.
- `module` tags come from logger names automatically (`potential` / `obzvon`); manager + contact attribution unchanged (contextvars). Drift-locks (`test_behaviour_capture.py`, flow-events) unaffected.

## 14. Next steps

1. ~~Per-file RU walkthroughs (D12)~~ — DONE 2026-06-12; §6/§7 carry the final texts. ~~Backlog row~~ — ADDED on Ruslan's instruction (Parts A+B+C in the row).
2. Plan step (fresh session): re-review the spec drafts («what did we miss?»), skill-checklist audit trail, TDD plan for Parts A+B+C → `docs/plans/2026-06-11-smart-normalizer.md`. Open item for Plan: the new wording of the treatment-modification prompt (replaces «⛔️ Опишите изменённое лечение», §5.1 item 6) — an on-screen RU/UZ string.
3. Execute → Post-work per `.claude/rules/development-plan.md`; rules files (`potential-normalizer/`) ship TOGETHER with code at Execute, copied verbatim from §6/§7.
