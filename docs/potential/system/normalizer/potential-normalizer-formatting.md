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

## 8. Manager card ▸ — ONE unified format (all surfaces)
The expandable ▸ on the manager card is formatted IDENTICALLY whoever wrote it —
doctor verdict, treatment, analyses, money. Structured like the confirm screen:
- each item on its OWN line; **bold headers** — the verdict word, the treatment
  header, the analyses/re-take header (in the manager's language);
- then the status / details (human prose, every medical detail verbatim);
- then a final **bold line of what the manager must still DO or collect next**
  (e.g. the pieces to RECONCILE: the card+passport photo + the accountant's
  transfer screenshot — named so they can be matched, not "how much we send");
- plain human words, understood on the FIRST read. **NO internal labels** —
  scenario tags (SELF / REIMBURSE / PREPAY or their translations), flag names,
  the "nightly audit" — those are under-the-hood, NEVER on the card.
