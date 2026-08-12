# Owner report — session-end findings channel (D31)

The owner reads ONLY the chat — never hand-off / design / proposals files (his words: "I
never open or read those files" — RU verbatim kept in memory `feedback_owner_reads_only_chat`).
Those files stay machine-to-machine copies. Anything
that needs the owner appears in the FINAL chat message of EVERY session — every cycle stage
and any ad-hoc work session where something was noticed.

## Format
The findings table closes the final report, printed only when findings exist; none → the
single line "⚪ no findings". Columns: category · finding · when. Sort: 🔴 🟡 on top (the only
rows the owner has to read), then 🔵 🟢 ⚪.

## The 5 categories
Each maps to a real queue that remembers itself — nothing relies on the owner's memory:

| emoji | name | who | when / how it is remembered |
|---|---|---|---|
| 🔴 | click-now | owner | in this chat — work is blocked without the click |
| 🟡 | decision-by-word | owner | yes/veto whenever convenient; recorded, the next session applies the answer |
| 🔵 | saturday | Saturday run | a selfheal DB row; Saturday sorts it and batches any needed owner clicks |
| 🟢 | in-cycle | the cycle | already planned; the slot is NAMED (task @ stage/phase); next stage reads the hand-off itself |
| ⚪ | fyi | nobody | fact only; no action, nothing stored |

## Row style (one standard)
Plain English, 1–3 sentences per finding: WHAT happened/was decided → WHERE — name every
affected file/skill/rule/hook in **bold**, stating created / changed / deleted → WHY the
change → what the owner should do and by when. Only real names (selfheal, harden-skill, exact
paths) — invented metaphors are a bad fit here; keep jargon to words the owner uses himself.
A selfheal DB row id (e.g. "repair 62") may NEVER appear in a findings table without its
one-sentence content inline — the owner reads only the chat and cannot open the DB, so a bare
id is meaningless to him. Format: content sentence first, id in parentheses last, e.g. "Fixed
the stale webhook retry check (repair 62)."

## Cutting findings into phases — the owner's call, never the session's
HOW findings become work — one phase or several — is HIS decision, filed as a 🟡
decision-by-word row: a session may NEVER split findings into more than one backlog phase
without his word. Until he answers, the session does exactly two things: it puts ONE findings
row naming BOTH shapes — the candidate split (each proposed phase named) AND the single-phase
alternative, in that same row — and it creates AT MOST ONE backlog row for the whole batch. He
merges or splits from there; the parked findings wait in that row, so nothing is lost.
Evidence: the 2026-08-01 acceptance session cut his findings into FOUR backlog phases
(primary-and-transition, lab-topic-dialog, lab-intake-speed, identity-findings) without asking,
and two days later he merged three back into one row (lab-one) — his words 2026-08-03: "I did
not order 4 phases, nobody asked me · I think they should be merged into one · this could have
been done as one phase" (RU verbatim kept in memory `project_lab_one_postwork_closed`).

## Honest ceiling
Chat-output behaviour has no mechanical guard — this is guidance enforced by owner feedback,
not a hook. A session that skips the table is not blocked by anything but the next correction.
