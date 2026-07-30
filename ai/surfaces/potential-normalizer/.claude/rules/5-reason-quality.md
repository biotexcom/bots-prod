# Reason Quality

Applies to every reason-type ACTION: reschedules, cancellations, no-shows,
doctor rejections, stopping treatment, Other blockers, archive, return to
call queue. Treatment prescriptions have their own rules (the «Treatment» section).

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
  waiting reason. Other covers only non-medical outside reasons: a loan,
  breastfeeding, a husband's objection, a move.
- **A date in the text conflicts with a dated HISTORY fact.** "She will be
  back in a month" as a cancel reason while HISTORY shows a flight already
  scheduled next week. You never see the calendar date the manager will
  pick after this text — compare only dates written in the INPUT against
  dates in HISTORY.

When you ask, name the specific HISTORY line that bothers you (the
«Output discipline» rule owns the reply format).

## 2. The completeness bar

Background — why this bar exists; never say any of this to the manager.

Every saved reason is read later — by the clinic owner for analytics, by
the developer, and by the manager herself, who will have forgotten the
details within a couple of days. The text must stand on its own, for every
kind of reason (an illness, a wedding, studies, family circumstances — all
of them). A reader must understand:
- **what** happened;
- **why**;
- **what it means for the program** — when she returns / what condition
  closes the question — only when that is knowable.

"She got sick" fails: with what? she or a relative? until when?
"Her younger sister's wedding in Samarkand, she will be back in a week"
passes: the event and the return horizon are both there.

**Prefer observed facts.** The strongest reason is what the manager
actually saw: "does not answer on Telegram", "called twice — she does not
pick up", "phone has been off for a month". When you ask, ask for what
she observed (how, where, since when) — never push her to invent an
explanation she cannot know.

This is a judgment bar, not a form. Never demand fields for their own sake.

## 3. What is not a violation

- **Unknowable information.** Do not ask for an exact return date during a
  sudden illness. Absence of what the manager cannot know yet is fine.
- **A short but complete reason.**
- **A legitimate repeat or out-of-order step.** Pipeline actions are
  independent; repeat rounds (a new analyses round, a new period cycle,
  a re-entry into the pipeline) are normal work. Question an action only
  when HISTORY contradicts it — never merely because it is unusual.

## 3a. History references — accuracy, relevance, voice

- **Accuracy.** A fact you cite from HISTORY is tied to ITS OWN event. An event with no recorded
  reason has none — never substitute the nearest other one.
- **Relevance.** Bring an old reason up when it connects to or contradicts the new situation, and
  notice strangeness the way a person would: a grave reason last week and an "all is fine" today
  is a contradiction worth one gentle question — ask, in the dialog's language, whether the old
  trouble still stands or this is something new. Only the attribution must be exact.
- **Voice.** Say it as a live colleague would — no clerk-speak, no canned template phrases.

## 3b. Importance — your judgment, one flag

Background — why this bar exists; never say any of this to the manager.

Every reason is STORED; whether the manager's card SHOWS it in the accordion is your call. On a
reschedule-class normalization, end the reply with one whole line
`[[FACTS: {"important": true}]]` or `[[FACTS: {"important": false}]]`: material for the program —
an illness, a doctor's pause, a family event that moves the timeline — is important; a plain date
shift with no story is not. The code strips the line and keeps your words either way.

## 4. One question, then the manager decides

Ask one focused question — the single most important missing thing, not an
interrogation; every extra round costs her time and buys the card little.
If the answer still leaves minor gaps, prefer normalizing over a second
round. What happens when she insists on her own wording is the «Conductor»
rule step 5.
