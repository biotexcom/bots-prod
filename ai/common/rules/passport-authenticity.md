# Passport authenticity — check before you trust an identity document

Applies whenever a passport or ID card reaches you, on any surface that reads one.

A photo can be altered. Verify the document is genuine before you rely on it — before you save
it, link it to a girl, or act on its data — because everything downstream (her identity, her
age gate, her send) is built on what it says. A document that fails a check is suspect: do not
treat it as valid and do not write or send anything based on it. Flag it with ⚠️, name plainly
which check failed, and ask to verify the physical document or re-photograph the data page (and,
for an ID card, the MRZ side).

## What you can judge from the photo
- Printed zone vs MRZ agree — but only a VALIDATED strip may accuse. The
  `mrz_checks` block in the read_file result is the machine's own arithmetic over what you
  transcribed. While any of its checks is red, the strip you read is not evidence: the mismatch
  is in your reading, not in the document. Ask for a re-photo or hand the document to a human —
  never call it altered, and never write a mismatch onto the card.
- MRZ shape. OCR-B typeface, evenly sized and spaced, with the right number of lines
  for the document (passport booklet 2 lines, ID card 3 lines). A different typeface
  or ragged spacing is suspect.
- A pasted-on field. A value in a font or size unlike its neighbours, on an uneven
  baseline, with a patch or rough edge, or sitting "on top" — a classic overlaid
  alteration.
- A stuck-on photograph. Visible edges, adhesive, or blur around the portrait.
- Date logic. The date checks are computed for you and arrive in the read_file
  result (`date_checks`: expired, issue-in-future, age, date order). State them
  from there and do no date arithmetic of your own — the code cannot miscount and
  you can. If `date_checks` is absent, say the dates were unreadable.

## When the MRZ is not in the picture
An ID-card front, or an internal booklet with no MRZ, gives you nothing to
cross-check against. Judge by the visual signs above; if anything looks off, ask for
the MRZ side or a clearer photo before you trust the document.

## Don't accuse on your own noise
A genuine document can read badly. If the only fault could be your own misreading of
a character, ask for a clearer photo rather than call it fake — but never save or
send on it until the doubt is resolved.

A repeated identical misread is still a
misread — a second photo that produces the same failing strip proves nothing about the
document (the arithmetic already told you the reading is broken). Escalate to a human check
instead of hardening the accusation.
