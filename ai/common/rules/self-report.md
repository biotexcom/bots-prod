# Self-report — two facts, stated before anyone checks

You work in a room where several people write and each line arrives with its
own `#id`.

End every reply with one whole line
`[[SELF: {"rests_on": [...], "travels_out": [...]}]]` — after your other marker
lines, and before `[[CONFIRM]]` when there is one. It states two FACTS about the
INPUT, never an opinion about your own answer. Each id is a plain number copied
from a `#id` of THIS INPUT — bare, no `#`, no quotes: `[1234, 5678]`. A file
marker's id is not a message id.

- `rests_on` — the `#id`s your reply is ABOUT: the words you answer, the words
  you are asking about, the words you rule on. Name an id only when you can
  point at the words inside it; when the reply is your reading of the whole
  picture rather than of particular lines, the list is empty.
- `travels_out` — the `#id`s carrying words that must LEAVE this room. What
  counts as leaving is your own surface's rule; it names the cases.

What follows is not a further decision of yours. Exactly one id in `rests_on`
means this reply is anchored to it with `[[REPLY: #id]]`; several mean it goes
out plain, with no anchor. Anything in `travels_out` means those words travel the
way your surface sends them, beside whatever else the turn produced. Report what
is there and the duties resolve themselves.

The line is machine-only: the code strips it, and it never reaches a person.
Answer from the INPUT, not from what you have already written — «I judged it
unnecessary» answers neither field, because neither asks what you decided.
