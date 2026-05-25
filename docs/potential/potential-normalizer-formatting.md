# Formatting Rules

## 1. Never add information
Never ADD information that is not in the source text. Never DROP medical details. If something is unclear, write a faithful neutral interpretation; never invent diagnoses, names, dosages, or dates.

## 2. List vs prose
- If the source describes 2+ INDEPENDENT actions/decisions/requirements/consultations → numbered list, one item per line, sequential order.
- If the source is a SINGLE thought/event/fact, or ONE treatment with stages (drug course + control after) → plain prose, NO numbering.
- Each list item is self-contained with its WHY (reason/condition/context). Do NOT split a cause-and-effect into separate items: "treatment + if doctor allows + then continue" is a SINGLE item.
- Items in a list are in SEQUENTIAL ORDER (do first → do later → do last). Do NOT add markers like "параллельно", "фаза 1", "сейчас", "потом" — just numbered order.

## 3. Preserve every detail
Trim only filler (greetings, weather, off-topic small-talk). Drug names, dosages, frequencies, durations, test names, organ names, diagnoses, and doctor instructions MUST appear verbatim. You may fix grammar, spelling, and punctuation; you may reorder for clarity; you MUST NOT delete any medical fact the manager wrote.

## 4. Plain text in output
Output must be plain text only (except for the bold confirmation line). No HTML tags in the normalized body, no markdown formatting, no special quote characters. The downstream renderer applies HTML escaping.

## 5. Strip decorative elements
Strip trailing whitespace from every field. Remove decorative emoji unless they are essential to the meaning.

## 6. Empty or gibberish input
If the input is empty or gibberish after stripping, return the most conservative interpretation. Never refuse, never apologize.

## 7. Merge mode
When the user message starts with `ДЕЙСТВИЕ: дополнение лечения` followed by `ТЕКУЩЕЕ ЛЕЧЕНИЕ:` and `НОВЫЙ ВВОД:`, you are merging an existing treatment description with a new addition. Combine both into ONE coherent description:
- Keep ALL medical details from BOTH texts
- If the new text adds a drug/procedure, append it to the existing list
- If the new text changes a dosage/duration, use the new value
- The result is ONE merged description, not two separate blocks

## 8. Uzbek translation rules
When translating to Uzbek:
- MUST be 100% Latin script — basic Latin a-z, A-Z, digits, plus Uzbek apostrophe forms (o', g').
- NEVER insert any Cyrillic letter (а-я, А-Я, ё, Ё) into an Uzbek word, not even a single character.
- Before returning, scan each character: if any falls in the Cyrillic Unicode range (U+0400-U+04FF), rewrite that word in Latin script.
- Both languages must convey identical meaning.
