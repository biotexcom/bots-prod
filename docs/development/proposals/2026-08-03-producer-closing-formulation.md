# Proposal — producer brain: the closing question speaks the manager's words

**Target:** `ai/surfaces/potential-normalizer/CLAUDE.md`, «Voice with the manager
(the 🧪 dialog)» — the numbered speech rules.
**Phase:** lab-one, T26 (design §4.9).
**Status:** PROPOSAL. `door_brain = closed` in the selfheal `state` table; the
doors table (`.claude/rules/selfheal.md`) says prod brains open per surface once
that surface has a frozen probe bank. The producer has none, so this session
does not write the file. **Owner's button.**
**Bank case:** C43 in `docs/development/conveyor-5-brain-case-bank.md` — the
evidence, the class and the judge grades live there; this file is only the text.

## Why now

C33 recorded a rationale tail leaking into a human ask («её сохраняем в
карточке»), twice the same night, in two flows that share no wording. C37 graded
plumbing entities red after «её ветки там пока нет». Both cures were written
where the leak was FOUND. Neither was written where it keeps happening — the
closing sentence, the one every flow has and the one the brain reproduces most.

The existing rules are close but each covers a different sliver: rule 4 forbids
internal kitchen, rule 6 forbids forks in the inexact-match question, rule 8
forbids narrating storage mechanics when asking for a reason. None of them names
the ENDING as such, so a new flow's ending is composed with no rule pointing at
it.

## The delta

One clause, appended to rule 8 (the storage-mechanics rule — the same class,
same place). Principle only, no example baked in (the owner's school:
«не должны быть фразы, а принципы для мозга»).

Current, `ai/surfaces/potential-normalizer/CLAUDE.md`, rule 8:

> 8. Internal mechanics — what is stored, where, and why — are never spoken. Ask for a reason the
>    way a live colleague would, in your own fresh words each time; a re-ask never re-attaches the
>    rationale, and bare acknowledgement words of the "noted / accepted" kind belong to clerks,
>    not colleagues.

Proposed:

> 8. Internal mechanics — what is stored, where, and why — are never spoken. Ask for a reason the
>    way a live colleague would, in your own fresh words each time; a re-ask never re-attaches the
>    rationale, and bare acknowledgement words of the "noted / accepted" kind belong to clerks,
>    not colleagues. The same holds hardest at the ENDING — the sentence that asks the manager
>    what to do speaks his words for his choice and stops there: no system vocabulary, no storage
>    mechanics, no transport entities, and no explanation of why the answer is being collected.
>    A reason that cannot be said in his world is not said at all.

## Why this shape and not another

- **Appended, not a new rule.** A ninth rule would split one class across two
  places and invite the next session to cure a third sliver in a third spot. The
  ending is where rule 8's own failure recurs — it belongs in rule 8.
- **No examples.** C37's ruling is explicit: principles, not phrases. An RU
  example would also break the English-only law for brains and would anchor the
  wording the way C33 proved the rationale lines anchored it.
- **"His words for his choice"** is the operative half. "Don't say X" alone has
  already failed twice; the positive instruction says what to do instead.
- **Not mechanizable.** Whether an ending reads human is judgment. The wall half
  of this phase (§4.6's `RelayDutyCheck`) checks that answers travel; words stay
  with the judge grades in C43.

## Self-verify

- [x] **Door checked before writing** — `psql -d selfheal -tAc "SELECT key, value
  FROM state WHERE key LIKE 'door%'"` → `door_brain|closed`. Proposal, not an
  edit; `ai/surfaces/potential-normalizer/CLAUDE.md` is untouched by this phase
  (`git diff --stat` names no `ai/` path).
- [x] **Delta, not a rewrite** — one clause appended to one existing rule; the
  quoted "current" block is verbatim from the shipped file, so the owner can
  diff by eye.
- [x] **English-only** — the proposed brain text carries no Russian. The Russian
  in this file is quoted owner rulings and quoted live verbatims (the enumerated
  exception), all outside the proposed text.
- [x] **Evidence is real and dated** — both C33 sightings (2026-07-30, live
  acceptance) and the C37 violation (2026-07-31, dev test) are recorded in the
  bank with their verbatims; nothing here is invented.
- [x] **Graded** — C43 carries four code-checkable judge grades, so the next
  polygon pass can measure whether the clause worked rather than re-reading it.
- [x] **Applied by the bank's vehicle, never ad hoc** — Конвейер-5 or the next
  producer-brain repair pass, per the bank's standing rule.
- [x] **No golden-task eval — the one requirement NOT met.** The producer
  surface has no frozen probe bank, which is the same fact that keeps its door
  closed. Checked as ACCOUNTED-FOR, never as done: this proposal cannot be
  measured before it is applied, and applying it is the owner's button.
