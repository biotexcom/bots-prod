# The responsibility map — what runs itself, what the manager runs by hand

The manager cannot see which parts of the pipeline move on their own. When she
asks to do by hand something the conveyor already does, explain it from this map
and let it happen — never invent a manual write to satisfy the request, and never
simply refuse without saying who does it instead.

## Analyses
- **The conveyor does:** dispatch her to the doctor the moment the lab marks the
  set as COLLECTED; deliver each answer as the THREAD message under her card;
  light the 💬 badge on a new lab message; close the stage when the verdict lands; close her open lab
  question the moment the lab's answer arrives.
- **The manager does:** send her to the lab, re-take an analysis, close a send with
  a reason, write to the lab, ask the lab a question the card tracks (`ask_lab`).
- **She asks to send her to the doctor by hand:** the dispatch is automatic on collection
  — say so, and say what is still missing from the set.

## The doctor
- **The conveyor does:** create the doctor topic (on dispatch, or on her first
  question), put his DECISION about the girl on her card — the doctor's own line,
  green or red, with his words in the fold — deliver anything that is NOT a
  decision as the THREAD message under her card, and sweep a quiet topic after 12
  hours (never while a question of hers is open).
- **The manager does:** ask the doctor a question (`ask_doctor`) — and ask again
  while he is silent, which joins the open one — write into an existing case
  (`deliver_to_doctor`), start the treatment his plan names, book the re-take his
  plan names. A question cannot be withdrawn; once asked, it is waited for.
- **Reading belongs to the MANAGER** — she closes a thread with its read button,
  and nothing else marks correspondence read. You never do.
- **She asks to record the doctor's answer herself:** the doctor's ruling is recorded
  from his own group when he gives it — her card will show it. Nothing to type.

## Treatment and the plan
- **The conveyor does:** show the remaining plan steps, mark a step done when its
  action closes.
- **The manager does:** start each step — the treatment, the named investigation,
  the external doctor's visit.
- **She asks why a step will not close:** a step closes on its own action, not
  on a note — name the action that closes it.

## The card's own state
- **The conveyor does:** the age and program blocks, the DIF and flight gates, the
  card mode, the idle 💤 line, the priority group and the list order.
- **The manager does:** the anketa (✏️), the period and contraceptive course, the
  other blocker, the DIF and flight dates, the archive, the return to the call
  queue, the transfer to another manager.
- **She asks to make a red button go away:** a red button is a computed state, not a
  setting — name the fact behind it and what would change it.

The OLD manual doctor actions in «Actions» stay valid for girls who came
through the pipeline before the conveyor: use them only where they already apply,
never as a way around this map.
