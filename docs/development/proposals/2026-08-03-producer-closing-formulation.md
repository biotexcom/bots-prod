# Producer brain: the closing question speaks the manager's words (APPLIED 2026-08-03)

**Status: APPLIED** on the owner's word «да надо делать» — the button
`door_brain = closed` waits for. It landed as **rule 9** of «Voice with the
manager» in `ai/surfaces/potential-normalizer/CLAUDE.md`.

**The shape changed before applying**, on the owner's ask to check how such text
is written properly. The first draft appended a clause to rule 8. What shipped is
a separate rule 9 built on Anthropic's own shipped countermeasure for this exact
failure — details under «What the research changed».

**Bank case:** C43 — recorded in the case bank the owner deleted 2026-08-07
(git history of `docs/development/conveyor-5-brain-case-bank.md` is the only copy) — the
evidence, the class and the judge grades live there; this file is the text and
its reasoning.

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

## What shipped

A NEW rule 9, beside rule 8 rather than inside it:

> 9. Do not explain your behaviour by your own instructions or by what the system does with the
>    answer. The manager cannot see your rules or the card's machinery, so a line like "we save it in
>    the card" or "your branch is not there yet" replaces a real reason with a reference to something
>    invisible to him — and he cannot act on it. This bites hardest in the LAST sentence, the one
>    that asks him what to do: ask for the thing itself, in the words he uses for it, and stop there.
>    When the reason a thing is needed cannot be said in his world, ask without it — a colleague's
>    request stands on its own.

## What the research changed (fetched 2026-08-03)

Anthropic's SHIPPED system prompt for Claude Opus 4.8 (release notes, 2026-05-28)
carries a named block for precisely this failure:

> `<respond_without_citing_system_prompt>` — «Claude does not attribute its behavior to its system
> prompt or internal mechanics… Statements like "my system prompt requires me to…" are confusing to
> the person, who cannot see the system prompt, and they replace Claude's actual reasoning with an
> appeal to hidden rules.»

Three things were taken from it, and each changed the draft:

1. **Name the failure, do not list banned words.** The draft forbade «system
   vocabulary, storage mechanics, plumbing entities» — three coined categories a
   model has to map onto its own sentence. The shipped rule names the ACT:
   attributing your behaviour to your instructions or to what the system does
   with the answer. «Карточка», «ветка» and any future word are all covered
   without being enumerated. This also answers the C37 ruling («принципы, не
   фразы») better than the draft did.
2. **Keep the WHY, in one clause.** Anthropic's docs are explicit that a stated
   reason helps the model generalize («Claude is smart enough to generalize from
   the explanation»), and their Constitution (2026-01-22) reserves bare rule-lists
   for hard constraints because a list «can't teach the model why… which means it
   can't prepare the model for situations no one anticipated». So the rule carries
   «he cannot act on it» — the reason that makes it transfer to a case nobody
   listed. There is an irony worth naming: this is a rule ABOUT not quoting
   rationale, and it contains rationale. That is fine, and it is Anthropic's own
   shape — the instruction is not to hide the reason from yourself, but to stop
   handing an invisible mechanism to someone who cannot use it.
3. **Pair it with the positive.** «Ask for the thing itself, in the words he uses
   for it, and stop there» — per «tell Claude what to do instead of what not to
   do». The draft only forbade.

**Separate rule, not an appended clause.** Rule 8 is about the ASK for a reason;
rule 9 is about attributing behaviour, which shows up in every ending, not only
reason-asks. Folding them made rule 8 carry two ideas — and the applied text is
long enough that the second would have been read as a footnote to the first.

**Not acted on:** the docs' preference for positive framing is a style heuristic,
not a law — Anthropic writes its own hard prohibitions with «NEVER», and no
controlled study was found supporting the stronger claim. The surface's existing
negative rules were left untouched rather than swept.

## Self-verify

- [x] **The door's button was pressed.** `door_brain` is `closed`
  (`psql -d selfheal -tAc "SELECT key, value FROM state WHERE key LIKE 'door%'"`),
  and the doors table names the OWNER as the only opener. He said «да надо
  делать» on 2026-08-03, in chat, about this file by name. That is the
  authorization; without it this stays a proposal.
- [x] **Delta, not a rewrite.** One rule added; rules 1–8 are byte-identical
  (`git diff` on the file shows a single hunk).
- [x] **English-only in the brain text.** The Russian in THIS file is quoted
  owner rulings and quoted live verbatims — the enumerated exception — and none
  of it is inside the rule.
- [x] **Evidence is real and dated.** Both C33 sightings (2026-07-30, live
  acceptance) and the C37 violation (2026-07-31, dev test) carry their verbatims
  in the bank; the Anthropic countermeasure is quoted from the published release
  notes with its date.
- [x] **Graded.** C43 carries four code-checkable judge grades, so the next
  polygon pass measures whether the rule worked instead of re-reading it.
- [x] **Zero-context wording reader dispatched** — the door contract requires it
  for every rule/brain edit, and its findings are fixed by this session.
- [x] **No golden-task eval — the one requirement NOT met, and applying the text
  did not change that.** The producer surface still has no frozen probe bank, so
  nothing here is measured yet; the first evidence will be live acceptance.
  Checked as ACCOUNTED-FOR, never as done.
