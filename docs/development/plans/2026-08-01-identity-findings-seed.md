# Identity-acceptance findings 2026-08-01 — seed for the next Design

Born from the owner's live dev acceptance of the identity confrontation
(2026-08-01): Majidova Muslima re-sent to the lab against two seeded twins —
one with her exact passport № + dob, one with her exact phone + dob. Owner's
word the same day: «запиши их в беклог в отдельный файл … я следующей сессией
дизайн напишу». The next Design session opens THIS file. Six findings; each
names WHERE it is recorded today and WHAT is left for the Design to decide.

## The map — where each finding lives

| # | Finding (one line) | Recorded today | Left for the Design |
|---|---|---|---|
| 1 | Brain silently dropped the SECOND identity candidate on an exact hit | Case bank **C39** (`docs/development/conveyor-5-brain-case-bank.md`; authored on branch `worktree-case-bank-c39`, commit `23926a014` — merge to master pending owner's word) | Whether a MECHANICAL guard joins the brain fix |
| 2 | Attached passport photo has no owner named in the text | Case bank **C40** violation 1 (same file/branch, commit `a7d4e53d0`), owner's ruling verbatim inside | Nothing structural — bank applies it; Design may only re-scope |
| 3 | Matched phone never voiced; «совпадает только по дате рождения» is false | Case bank **C40** violation 2 (same entry) | Same as #2 |
| 4 | Dev reload flushed Redis and killed the live acceptance dialog | Selfheal DB, repair **262** (proposal; doors closed) | Nothing — estate repair, not this design's scope |
| 5 | Acceptance seed stores phones WITH «+» → identity phone-arm would miss silently | **THIS FILE is its only record** (chat-born); DB rows hand-fixed 2026-08-01 | Fix the seed in `others/acceptance/` + decide a format guard |
| 6 | Vision reads the same passport page as `international`, then `booklet` | **THIS FILE is its only record** | Decide whether doc_type instability matters at all |

## 1. Second candidate silently dropped (bank C39)

Run 1 (exact twin: same name + passport № + dob): the brain auto-linked her
card — defensible under C37 principle 1 — but the OTHER returned candidate
(the girl with the manager's phone + same dob) was never mentioned and no
identity event (pending/refuted) was written. The manager never learned she
exists. Run 2 (both twins under foreign names) did NOT reproduce — both were
presented in one turn. The failure mode: the drop happens when one candidate
looks self-evident to the brain.
- Recorded: bank **C39**, full DB evidence + judge grades inside.
- For the Design: the brain-text cure belongs to the bank (Конвейер-5 / next
  brain-repair pass, never ad hoc). The Design's open question is ONLY whether
  a mechanical in-turn guard (claim-guard family, like the lab-topic-dialog
  block-B guard) should enforce «search returned N candidates → the reply
  names N, and every unnamed candidate carries an identity event» — walls
  over willpower, the house pattern.

## 2. Photo without an owner (bank C40, violation 1)

Run 2: the confrontation attached the matched card's passport photo, but the
words never said a photo was attached nor whose it is — with several
candidates the manager cannot tell which photo belongs to whom. Owner (chat,
2026-08-01): «нифига непонятно, паспорт на кого ссылается … надо было
написать типа "я прикрепил её фото", если два фото — "я прикрепил её вторым
фото" … только не вшивать в мозг дословно, а принципы!»
- Recorded: bank **C40** — the principle (every attached photo anchored in
  text to its person; brain composes the wording itself) + judge grades.
- For the Design: nothing structural — the bank's application vehicle covers
  it; the Design may only fold it into whatever screen-B wording rules it
  touches anyway.

## 3. Matched phone swallowed, «только» false (bank C40, violation 2)

Same turn: Karimova matched dob + PHONE (the manager's own number,
`matched_phone` filled in the search result — deterministic on the seeded
data), yet the brain voiced «совпадает только по дате рождения» — the number
never named, and «только» factually wrong. Her number is the human evidence
the manager recognizes (C37 principle 3).
- Recorded: bank **C40** — judge grades include «matched keys contain phone
  → the reply names the number» and «a "только …" claim contradicting the
  matched keys = red». Owner's word on this half still pending (design cite
  today, not his ruling).
- For the Design: same as #2 — bank territory; confirm-or-veto by the owner.

## 4. Dev reload wiped the live dialog (selfheal 262)

uvicorn `--reload` restarted the dev worker mid-acceptance (13:33:52 UTC —
a git worktree checkout under `.claude/worktrees/` put thousands of `.py`
inside the watched tree); the dev-only flush hook
(`libs/dev/redis_hooks.py`) then wiped Redis on the reload cycle. FSM is not
on its preserve list, so the open `BrainDialogSG.in_dialog` state died and
the manager's typed answer hit the global content filter («Используйте
кнопки меню»). Even the preserved keys (menu/sessions) were lost — a
suspected double-flush race. Prod untouched (no `--reload`, no flush hook).
- Recorded: selfheal DB **repair 262** (status `proposal` — doors closed),
  proposed fix inside: reload-exclude `.claude/worktrees/` (+ `.venv`),
  preserve `fsm:*` or drop the flush on reload cycles, fix the race.
- For the Design: OUT of scope — estate repair; listed here only so the
  Design session does not re-derive why the acceptance run died mid-test.

## 5. Acceptance seed phone format defeats the identity search (record: HERE)

The acceptance seed (owner's sandbox `others/acceptance/`, source of the dev
girls) stores phones WITH «+»; canonical `contact_phones` storage is
digit-only (`libs/core/phone.py::normalize_phone` docstring — «contact_phones
stores digits WITHOUT +»). The identity phone arm compares the stored column
against already-normalized digits, so a «+»-seeded twin is silently NEVER
found — the phone test would false-pass. Hand-fix applied to all 4 dev rows
on 2026-08-01; a seed re-run brings the «+» back.
- Recorded: nowhere but this file (chat-born).
- For the Design: the real fix — seed writes canonical digits (the seed is
  the owner's sandbox; his word or his hands) — plus decide whether a guard
  belongs somewhere real: e.g. a CHECK/normalization at the write path or a
  drift-lock asserting canonical form, so no future writer (seed, import,
  migration) can plant unfindable phones again.

## 6. Vision doc_type instability (record: HERE)

The same passport spread read twice: run 1 `international`, run 2 `booklet`
(`contact_passports.doc_type`). No effect on the identity search (it keys on
passport №), nothing user-visible today.
- Recorded: nowhere but this file.
- For the Design: decide if it matters — who consumes `doc_type`, whether an
  unstable value can ever mislead (docs checks, future MRZ/anti-fraud), and
  if yes whether it becomes a bank case (vision prompt) or a code-side
  normalization; if no, close it consciously as accepted noise.

## Self-verify (gate — this is a design SEED, not a Plan)

This file plans nothing — it is the owner-ordered input for the NEXT Design
session (his word 2026-08-01: «я следующей сессией дизайн напишу»). It ships
zero behavior, so the build-facing gates have no object here; each names the
place it WILL run. The fact-facing gates were run in the authoring session.
- **GROUND-TRUTH** — every claim proven live 2026-08-01: #1–#3 carry DB
  evidence inside bank C39/C40 (run-1 event `contact_link_suspected` id 18,
  `matched_on=[passport_no, dob]`, `confidence=exact`, `confirmed=false`;
  search determinism dry-run over the `IdentitySearchService` SQL arms —
  both candidates returned); #4 proven by `ps` (worker restart 13:33:52
  UTC) + `redis-cli` (empty keyspace on 3+ days uptime → flush, not
  restart) + selfheal row 262 present; #5 by the
  `libs/core/phone.py::normalize_phone` docstring («contact_phones stores
  digits WITHOUT +») + re-run of the same SQL dry-run after hand-fixing;
  #6 by the two `contact_passports` rows the runs wrote (`international`
  id 2, `booklet` id 4).
- **CROSS-REFS** — every referenced artifact exists and is spelled exactly:
  bank file `docs/development/conveyor-5-brain-case-bank.md` (C39/C40,
  commits `23926a014`/`a7d4e53d0` on this branch), selfheal repair 262,
  the backlog row added in the same commit points at THIS file's exact
  path.
- **PATH-PIN** — the artifacts a future fixer must touch are pinned:
  `others/acceptance/` seed (owner's sandbox), `libs/core/phone.py`,
  `libs/dev/redis_hooks.py`, `apps/potential/services/identity_search.py`,
  `contact_passports.doc_type`.
- **OBSERVABILITY** — nothing built here; the phase's own Plan owes the
  logging story for whatever guard it ships (house rule: `*_started`/
  `*_completed` pairs).
- **ERROR-SURFACING** — N/A for a seed; the future guard's refusal path is
  exactly what the Design must specify (finding #1's open question).
- **RED-FIXTURES** — N/A here; the seeded-twins DB recipe above IS the
  future red fixture and is reproducible from this file alone.
- **BLAST-GREP** — this commit touches only this file + one backlog row;
  no code, no brains, no rules — nothing to blast-check.
- **REUSE-CATALOG** — no new component is proposed; reuse questions (guard
  → claim-guard family, format guard → drift-lock family) are named per
  finding for the Design to take to the `dry` catalog.
