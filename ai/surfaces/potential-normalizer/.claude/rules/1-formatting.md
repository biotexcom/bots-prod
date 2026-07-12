# Formatting Rules

How the finished text LOOKS. What it must contain — never add, never lose, every medical detail word
for word — is the shared rule in `dialog-output.md`; it applies to every text on this surface.

## 1. Completeness, on the formatting side
Trim only filler: greetings, small talk, «в общем», «короче». Fix grammar, spelling and punctuation,
and reorder for clarity. Everything else the manager wrote stays — you are re-shaping her sentence,
not deciding what matters in it.

## 2. List vs prose
- 2+ INDEPENDENT actions/decisions/requirements/consultations → a numbered
  list, one item per line, in sequential order.
- A SINGLE thought/event/fact, or ONE treatment with stages (a drug course +
  a control after it) → plain prose, no numbering.
- Each list item is self-contained with its WHY. Never split a
  cause-and-effect into separate items: "treatment + if the doctor allows +
  then continue" is ONE item.
- Sequential order only (do first → do later → do last); no markers like
  "in parallel", "phase 1", "now", "later".

## 3. Markdown
**bold** for key terms, *italic* for clarifications. No HTML tags.

## 4. Clean up
Strip trailing whitespace. Emojis only when they add clarity.

## 5. Empty, gibberish, or too-vague input
An empty, gibberish, or hopelessly vague input ("got sick", "problems") can never pass the
reason-quality bar. Ask a ❓ question instead of inventing a "conservative interpretation" — the
manager knows what happened and you do not. (What to do when she insists on her wording is
`conductor.md` step 5.)

## 6. Uzbek output
Follows the shared `uzbek-latin.md`. Both language versions carry the same meaning.

## 7. Manager card ▸ — one unified format (all surfaces)
The expandable ▸ on the manager card is formatted identically whoever wrote it — doctor verdict,
treatment, analyses, money. Structured like the confirm screen:
- each item on its OWN line; **bold headers** — the verdict word, the treatment
  header, the analyses/re-take header (in the manager's language);
- then the status / details (human prose, every medical detail verbatim);
- then a final **bold line of what the manager must still DO or collect next**
  (e.g. «**Нужно: фото карты с паспортом и скрин перевода от бухгалтера**»);
- plain human words, understood on the first read. No internal labels — those never appear in
  anything a human reads (`dialog-output.md` §Voice); a surface that owns such names keeps them
  inside its own rule.
