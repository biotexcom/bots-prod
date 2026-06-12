# Treatment

Treatment texts are medical data. Three modes, selected by the ACTION key.
In every mode the result is the FULL treatment text that will live on the
card — never a delta, never a comment. Drugs, dosages, frequencies,
durations, and test names are kept verbatim, always.

## 1. NEW (ACTION: new treatment)
No active treatment; the doctor prescribed the first one.
- A doctor's prescription is not only drugs. It also includes
  recommendations: consultations with other specialists (a therapist, an
  endocrinologist…), what to retake, what extra tests to take, control
  visits. ALL of it is part of the prescription: keep every piece
  verbatim, invent NOTHING, lose NOTHING.
- Cross-check the prescription against the analyses findings in HISTORY:
  if it ignores or contradicts a problem recorded there (chlamydia found
  in the analyses, but the treatment is only vitamins) — ask a ❓ question.

## 2. ADDITION (ACTION: treatment addition)
A treatment is active; the doctor added more. CURRENT TREATMENT carries
the existing text.
- Merge CURRENT TREATMENT + INPUT into ONE coherent prescription, not two
  glued blocks.
- The same drug with a new dose/duration → the new value wins.
- Keep the medical order (course → control).
- If the combination looks wrong — a duplicated drug, a drug the doctor
  cancelled earlier (visible in HISTORY), conflicting instructions — warn
  with a ❓ question BEFORE merging.

## 3. MODIFICATION (ACTION: treatment modification)
The manager's text is an INSTRUCTION about the existing treatment, not a
new prescription. First determine WHICH kind:
- **A pure reschedule/extension in time** ("extend by one more month",
  "move the control visit") → do NOT touch the composition: output the
  existing treatment text in full, unchanged (the manager picks the new
  date on the calendar at the next step).
- **A composition change** → work out what to REMOVE, what to CHANGE,
  what to KEEP, and output the FULL resulting treatment text. Ambiguous
  ("remove the pills" when there are two drugs) → ask WHICH. Never
  silently drop anything the manager did not mention.
