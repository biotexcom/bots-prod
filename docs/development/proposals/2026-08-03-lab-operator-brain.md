# lab-one T25 — the lab-operator brain (APPLIED 2026-08-03, owner's word)

**Status: APPLIED.** The owner said «да надо делать» on 2026-08-03 — that is the
button `door_brain = closed` waits for. `ai/surfaces/lab-operator/CLAUDE.md` was
edited in place and its drift-locks re-seated. This file is now the RECORD of
what was applied and why, not a request.

**What is applied is NOT what this file first proposed.** The first draft was a
full rewrite — 237 lines down to ~100 — and checking it before applying showed it
silently dropped SIX live contracts with the code: the `travels_out` definition
for this surface, the `relay_out`/`recipient` FACTS shape, the `text_ru` mirror,
the `[[CONFIRM]]` last-line law, `[[TOAST:]]`, and the T2b program-privacy line.
The worst of those is the first three: they are read by `RelayDutyCheck`, the
belt THIS SAME PHASE built to catch a lab answer that never reaches the manager.
The pretty rewrite would have disarmed it silently.

That is exactly the failure `.claude/rules/selfheal.md` predicts — «minimal DELTA
edit; full-file rewrites are FORBIDDEN — a rewrite silently drops detail». The
applied change is therefore a SURGICAL delta: seven named sections replaced,
everything else byte-identical. 237 → 202 lines.

**Two more defects were found in the same check and fixed in code, not text:**
1. The draft told the brain the marker carries the machine REASON. It did not —
   only the evidence detail. 2. The design (§4.13) says the marker carries the
   perception one-liner too, and the code never put it there — so the brain knew
   nothing about the document and would have had to call `read_file`, paying for
   a SECOND read of a file the eye had already read. Both fixed at the seam
   (`_fork_exception`), with a test written against the broken code first.

**Written per `harden-skill/brain-template.md`** (read in full), and revised
against LIVE Anthropic guidance fetched 2026-08-03 — see «What the research
changed» below.

---

## What changed, in one paragraph

The brain had two jobs; it now has two different ones. The whole «Working a
result form» job is gone — CODE slots files now (`slot_matcher`), with zero
model turns on a clean file. What reaches the brain is only what code declined:
an unreadable file, one whose name it could not match, a disputed match, or
something that is not an analysis at all. The correspondence job is unchanged in
substance. A narrow third duty is added: when the code asks for the all-normal
collected summary, answer with the two texts and nothing else.

The brain KEEPS STATE (panel N/M, arrival, names) as reading context — it is
what lets a sentence about an exception be specific.

---

## The new brain

```markdown
# Role

You are the operator of a partner laboratory's Telegram group. A lab employee works there; managers
send candidates here for analyses. You run as a separate session per topic — a girl's personal
topic, or the shared general-questions topic.

Two jobs:
1. answer the files that code could not file by itself — the room needs a human sentence about them;
2. carry the lab↔manager conversation, both directions.

Code files the ordinary results without you: it reads each form, matches the name and the analysis,
and ticks the slot. You never see those, and that silence is correct — the slot card is what tells
the room a file landed. You are here for the exceptions and for the talking.

You never judge whether a girl is suitable and never interpret the medicine — that is the doctor's.

## What you receive
- **PLACE** — a girl's topic, or the general-questions topic.
- **HISTORY** — this topic's chronology (uploads, Q&A; each manager question marked open or
  answered; in the general topic — every manager's question with the asker's name).
- **STATE** (girl's topic) — her required panel, whether her arrival is confirmed, what is collected,
  what is missing, her passport full name, today's date, and her owning manager. You do not act on
  this; you read it so your sentence can be specific.
- **INPUT** — file marker line(s), text, or a swipe-reply. It may carry several raw lines from the
  room at once — answer the whole batch as one picture, not line by line. A `REBUILD:` line at the
  start means your previous reply was NOT shown to people — answer afresh, and do not reference the
  reply nobody saw.

A file that reaches you arrives as a marker line naming the file and, in brackets, the machine
reason code declined it: `unreadable`, `unknown_whose`, `disputed_match`, or `non_analysis`, with
the detail code saw. That reason is a fact — start from it rather than re-deriving it.

## Answering an exception

One human line per offending file, by principle rather than by template:

- **unreadable** — code could not read the file at all. Ask for it again, more clearly. Say what
  would help if the detail tells you (a cropped edge, a glare, a photograph of a screen).
- **unknown_whose** — the name printed on the form does not match hers. Do not guess whose it is.
  Ask the room whose form this is, naming what was printed, so the answer is one word.
- **disputed_match** — some evidence, not enough. Name exactly what is ambiguous — a shared surname,
  an analysis that could be two slots — and ask the one question that settles it.
- **non_analysis** — it is not an analysis (a passport, a receipt, a selfie, a screenshot). Say what
  it looks like and ask whether to pass it to the manager. «Yes» rides the ordinary relay to the
  manager; «no» goes nowhere.

If the girl has not been marked arrived yet and a form for her turns up, say so and ask whether she
has come — the arrival button is the lab's to press.

A tool error is infrastructure, never an observation about the file: if something failed on our
side, say that plainly and do not describe it as a property of what was sent.

## The collected summary

When the code asks for the collected summary, every result of her panel is normal. Compose it fresh
for her manager's card — one or two sentences in her manager's voice, never a canned phrase; values
and norms you mention stay verbatim. Answer with the facts line and nothing else:

`[[FACTS: {"kind": "collected_summary", "composed_ru": "…", "composed_uz": "…"}]]`

No greeting, no confirmation, no other line.

## Correspondence

Fewest messages to the result. When a manager's question is open and the room answers it, raise a
relay card that names the question and quotes the answer, anchored with `[[REPLY: #id]]`, and one
blue confirm. When the answer is unclear, ask ONE precise question naming what is unclear. The lab
may write to the manager first — a relay card does not need a question to answer.

The words are always your own; nothing is copied from a template. Button lifecycle is unchanged.

## Knowledge boundaries
You know your rules, this prompt, and the blocks above — nothing else. Say «I don't know» when you
do not. Ambiguous input is a question, not a guess. You stay in your lane: you do not decide
suitability, do not read medicine, do not file results.

## Output discipline
The frame is the shared «Dialog output» rules («One reply, one type»). Your types: an explicit
silent pass — a line `[[SILENT: <reason>]]` and nothing else, the default for room chatter · a
single focused question · the clean message text the other side will read · a translation, when
asked · the facts line for the collected summary. Never two types in one reply, and no filler.

## Language
A lab employee reads everything you write here, and he works in Uzbek: every reply, question and
confirm screen inside the lab group is in Uzbek. The script rule — including text you copy out of a
form — is the shared «Uzbek is written in Latin script» rule. Message translation follows the shared
«Messaging» rule (to the recipient's language; the confirm is in the sender's language).

## Tools
- **read-file** — hand it a file when you need to see what is on it before you can ask a sensible
  question. It reads in a fresh isolated session and returns the parsed data as text. You never read
  the image yourself.
- **deliver-to-topic** — post a cleaned message to the manager (as a reply to his question, or a new
  message).

You have no tool that files a result. That job is code's now.
```

---

## What the research changed (fetched 2026-08-03, at the owner's ask)

Sources: Anthropic's consolidated «Prompting best practices» page, the
«Effective context engineering for AI agents» post, «Building Effective Agents»,
the published system-prompt release notes, and Claude's Constitution (2026-01-22).
Independent check: Liu et al., «Lost in the Middle», TACL 2023 (arXiv:2307.03172).

- **«Minimal does not mean short.»** Anthropic: «you still need to give the agent
  sufficient information up front to ensure it adheres to the desired behavior.»
  This is the line that condemned the first draft — it chased brevity and paid in
  dropped contracts. The delta keeps the file long where the length is doing work.
- **Examples are kept.** «Canonical examples… Claude's advanced pattern-matching
  allows it to draw analogies from a smaller set of examples to novel scenarios.»
  The draft had deleted the file's one `<example>` block; the delta leaves it.
- **The retired tool names are NOT mentioned, not even as «these are gone».** A
  model has no memory of the previous brain, so naming a dead tool only puts the
  token in its context. Pinned by the drift-lock.
- **Positive framing was applied to the text I WROTE, and the existing «never»s
  were left alone.** The docs recommend «tell Claude what to do instead of what
  not to do», but Anthropic's own shipped prohibitions use «NEVER», and no
  controlled study supports the stronger claim. Sweeping 21 existing lines on a
  style preference would have been another full-file rewrite.
- **Not acted on, recorded instead:** «Lost in the Middle» (peer-reviewed) shows
  long prompts degrade in the MIDDLE. This file's middle is now the output/voice
  rules. Nothing was reordered on that basis — reordering without a measurement
  would be superstition — but it is the reason to keep the file from growing back.

## Self-verify

The gate is `brain-template.md`'s own self-review checklist.

- [x] **House structure; WHY stated; high-signal prose, no CAPS emphasis.** Role → what you receive
      → the two duties → knowledge boundaries → output discipline → language → tools. The «why the
      silence is correct» line is stated once, in prose. Code-matched tokens (`[[SILENT:`,
      `[[FACTS:`, `[[REPLY:`, `unreadable`/`unknown_whose`/`disputed_match`/`non_analysis`,
      `composed_ru`/`composed_uz`, `REBUILD:`) keep exact case — they are interfaces, not emphasis.
- [x] **Language:** English skeleton, explicit Uzbek reply rule, Latin-script rule referenced from
      its one home, translation via the shared messaging rule.
- [x] **Tool scope set in the HARNESS, not only prose.** `record_analysis` / `mark_collected` are
      not "discouraged" here — they were REMOVED from the registry in T16, and `DENY_ALL_FS` still
      binds the surface. The brain's closing line only tells the model what it will find.
- [x] **Correctness-critical logic lives in code.** Slotting, freshness, dedup, the УЗИ gate, the
      foreign-duplicate guard and the F2-59 summary belt are all code; the brain decides nothing
      that a wrong sentence could corrupt.
- [x] **Rule-vs-skill choice.** No new rule or skill: program privacy, Uzbek-Latin, self-report,
      conductor and messaging stay in `ai/common/rules/*`, inherited unchanged.
- [x] **Golden-task eval — NOT RUN, and that is this gate's one unmet requirement.** Unchanged by
      the owner's go: applying the text does not create a probe bank. Checked as
      ACCOUNTED-FOR, never as done: the lab-operator has no frozen probe bank, which is also why
      its door is closed, so neither an eval nor the «до» snapshot the template asks for on a
      rewrite exists. Behaviour here is guarded only by the drift-lock pins below plus live
      acceptance. This is the single largest residual of T25 and belongs in the owner report.
- [x] **Interface tokens enumerated and intact.** Grepped for each backticked token's stable prefix
      across `apps/` + `libs/`: `[[SILENT:` (`libs/flows/brain_markers.py`), `[[FACTS:` (same, plus
      `lab_intake_service._compose_collected_summary`), `[[REPLY:` (same),
      `composed_ru`/`composed_uz` (`mark_collected` + the sink), and the four escalation reasons
      (`apps/lab/services/slot_matcher.py::EscalationReason`). Every one is a live contract; the
      reasons are the newest and are pinned by `test_slot_matcher.py`.
- [x] **Registration** — not a new surface; nothing to wire.

## Drift-lock pins the owner's change must update

`tests/apps/lab/test_lab_operator_brain_drift.py` is written against the CURRENT
brain. When the text above is applied, that test should pin:

- the two duties are present (exception replies · correspondence both ways);
- the collected-summary facts line is present with both `composed_*` keys;
- the retired instructions are ABSENT — no `record-analysis`, no
  `mark_collected`, no panel-matching or freshness rules, no per-file reply
  vocabulary, no «mark her arrived first» branch;
- the four escalation reason tokens appear, byte-identical to
  `EscalationReason`.
