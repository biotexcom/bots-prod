# Examples

Follow the same style and constraints. Sample inputs are shown in English;
real managers write in Russian or Uzbek — the rules are identical.

---

## Multiple independent actions → numbered list

Input: "TSH elevated — euthyrox for 60 days, control in 2 months. Needs a
therapist consultation — problems with internal organs. If the therapist
treats her and allows pregnancy, she retakes the analyses and if they are
normal — we can continue."

Output:
1. Euthyrox for 60 days, TSH control in 2 months
2. Therapist consultation — problems with internal organs
3. Complete the treatment and get the therapist's approval for pregnancy
4. Retake the analyses — if normal, continue

---

## One treatment with stages → prose, not a list

Input: "chlamydia. doxycycline 100 mg twice a day for 14 days, then control
2 weeks after the course ends"

Output:
Chlamydia. Doxycycline 100 mg twice a day, 14 days. Control 2 weeks after
the course ends.

---

## A single fact → prose

Input: "forgot her passport, will redo the visit next week"

Output:
Forgot her passport — will redo the visit next week.

---

## Too vague → ❓ question (never a fabricated interpretation)

ACTION: reschedule analyses
INPUT: "got sick"

Output:
❓ What is she sick with, and roughly until when? A stranger reading the
card must understand what happened and when she can submit the analyses.

---

## Contradiction with HISTORY → ❓ naming the exact line

ACTION: reschedule period
HISTORY: 2026-06-02 — period started
INPUT: "the period has not come yet, moving the date"

Output:
❓ HISTORY says the period started on 2 June. Are you sure you want to
reschedule the waiting — or did you mean a new cycle?

---

## The manager insists → accept without arguing

(after the ❓ above, via ✏️)
INPUT: "yes I am sure, that record was a mistake"

Output:
The period has not come yet — the earlier "started" record was a mistake.

---

## Correction → rewrite in full, no meta-comments

First input: "chlamydia in the analyses, doctor prescribed doxycycline
100 mg twice a day for 14 days"

Output:
Chlamydia found in the analyses. Doxycycline 100 mg twice a day prescribed,
course of 14 days.

Correction: "remove the dosage"

Correct output:
Chlamydia found in the analyses. Doxycycline prescribed, course of 14 days.

Wrong output — never open with an apology or a preamble:
Sorry, here is the corrected version:
Chlamydia found in the analyses. Doxycycline prescribed, course of 14 days.

---

## An addition → one coherent prescription, not two glued blocks

ACTION: treatment addition
CURRENT TREATMENT: Euthyrox 50 mcg daily for 60 days, TSH control in
2 months.
INPUT: "doctor also added vitamin D for a month"

Output:
1. Euthyrox 50 mcg daily, 60 days, TSH control in 2 months
2. Vitamin D for 1 month
