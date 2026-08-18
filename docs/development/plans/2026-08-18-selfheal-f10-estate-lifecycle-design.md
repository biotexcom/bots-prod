# selfheal-f10 — estate lifecycle

The machine repairs an estate artifact well. What it cannot do is notice, on its
own, that one **broke**, that one is **dead**, or that one is **missing**. Every
such finding today arrives because a human tripped over it.

This phase closes that loop for skills AND commands together, because the gap is
the same gap in both.

**Ordering:** starts after `selfheal-f7b`. Not a hard dependency for every item,
but f7b is what makes the numbers this phase acts on worth acting on — per-part
registration turns "postgres-patterns was read 32 times" into "which of its
parts earned it".

**Not machine-executed.** This phase builds the machine's senses; the machine
cannot build its own.

**Reuse verdict: extend** — no new component. `miner.mine_window` already parses
transcripts and already writes `repeated_lookup` metrics; `checker.py` already
walks every live artifact and already queues findings; `works.py::ingest_checkup`
already counts `checkup_unused`; `artifacts.owner_pinned` and `invocations`
already exist. Every item below connects machinery that is built and idle.
Ladder rung 1 — wire what exists.

## New components/concepts

- **A support probe per command** — the only genuinely new authoring: for each
  of the 13 commands, a cheap mechanical check that what it depends on still
  exists.
- Everything else is a consumer for a signal that is already produced and
  currently discarded.

Reuse-probe report (`tooling/dry/probe/reuse_probe.py "usage counter unused
artifact lifecycle knowledge hole"`), 2026-08-18:

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  `TopicTurnQueue.has_newer_than` — the rebuild-before-send probe
     · libs/flows/topic_turns.py:263
  showing 7 of 126 raw matches
== duplicate families in your area ==
  repo-wide duplicate families: 22 (all in apps/potential render + flows)
```

Nothing in the probe is an artifact-lifecycle component. No extraction moment.

---

# 1. Fix the counter FIRST — everything else rests on it

`artifacts.invocations` is the number a retirement decision would use, and it is
wrong twice over. Nothing in this phase may act on it until both are fixed.

**It counts invocations, not reads.** A knowledge skill is never invoked: the
session-start listing tells the model to read `SKILL.md`, and it reads the file.
The miner counts `tool_use name=="Skill"` blocks only. Measured 2026-08-18,
counter vs real `Read` calls in the transcripts:

| skill | counter | real reads |
|---|---|---|
| postgres-patterns | 0 | 32 |
| docker-patterns | 0 | 28 |
| python-idioms | 0 | 22 |
| async-python-patterns | 1 | 16 |
| telegram-features | 0 | 15 |

**A retirement pass on today's numbers deletes the most-read skills first.**

**Plugin names never resolve.** All 12 `package:*` rows read 0 while the
transcripts hold superpowers 75, claude-mem 6, pr-review-toolkit 3 — the miner
maps a name only when it resolves to a registered artifact, and
`superpowers:executing-plans` does not.

Both fixes live in the same function. Do them, backfill, and only then build
anything that reads the number.

# 2. "It broke" — a support probe per command

A command is a procedure: "run `ruff check --fix`, then `ruff format`". It does
not rot with time — it breaks when the world it leans on moves: a renamed flag,
a retired tool, a file it reads that a migration deleted. The file itself looks
untouched.

So the check is **not** "execute the whole command" — `/e2e` runs a suite,
`/commit` commits, `/audit` sweeps the repo; running those weekly costs real
time and has side effects. The check is: **do this command's supports still
exist?**

For `/lint` that is three questions answerable in seconds:

```
`ruff check --fix` — does the tool accept that flag?
`ruff format`      — does the subcommand exist?
the files it names — still on disk?
```

Author one such probe per command — 13 of them, each leaning on different
things (`/e2e` on a suite and a mock server, `/db-audit` on a live database) —
and a written policy for any that cannot be probed cheaply. A red probe files an
ordinary repair row, and from there the existing machinery takes over: it has
already fixed five commands.

The record side (`verified_at`, `rot_speed` on a command row) is built in
`selfheal-f7a`; this phase fills it.

# 3. "It is dead" — the unused signal, reported not acted on

The signal half-exists: `works.py::ingest_checkup` counts `checkup_unused` (nine
in the last run) and the count goes nowhere — no row, no report line, no
decision.

Wire it to the owner report, with two hard rules:

**3.1 The machine reports; the owner deletes.** Not a preference — evidence. The
checkup called `skill-creator` unused one week before the phase that depends on
it entirely. Rarity and importance correlate POSITIVELY here: the everyday tool
is called often because it is cheap; the lifeboat sits idle until the day it is
the only thing that matters.

**3.2 `owner_pinned` must BLOCK, not tip a balance.** The column exists and is
used 0 times of 382 rows. Give it Kubernetes finalizer semantics — a finalizer
"ensures that objects are not deleted until all necessary clean-up tasks are
completed", blocking the path rather than advising against it. A pin that merely
lowers a ranking eventually loses to enough contrary numbers.

The report line carries numbers, never a verdict: "this many descriptions, this
many reads, last read on this date". The owner switches, from `/skills`.

# 4. "It is missing" — the knowledge-hole signal

`miner.py` already computes it: a lookup repeated in three DISTINCT sessions is
a knowledge hole (`REPEATED_LOOKUP_SESSIONS = 3`), written as a
`repeated_lookup` metric.

**It has never recorded a single row.** Diagnose before building on it: either
the threshold is unreachable in practice, or the miner does not see what a
lookup looks like in today's transcripts. That diagnosis is the first task of
this item, not an assumption to design around.

Once it produces rows, route them through the retro's existing `equip` verb,
which already turns an observation into a work order.

**The honest ceiling.** Even with a live signal, the machine cannot birth a
top-level artifact: no registry row means no lease, and the write gate refuses
the edit. Two tiers:

- **A new PART inside an existing group is reachable** — after f7b the four
  group directories are the registered artifacts, so "add a part on topic X
  inside `writing-python`" is in-lease work the machine can do.
- **A new top-level skill or command is not**, and that is the correct ceiling:
  a machine inventing artifacts without a proven need litters the estate with
  wrong abstractions that mislead every later session. Its job is to bring the
  EVIDENCE that something is missing; writing it is the cycle's.

# 5. Order inside the phase

```
1. the counter        ← items 3 and 4 stand on a lie without it
2. support probes     ← independent, can run in parallel with 1
3. the unused signal  → owner report
4. the missing signal → diagnose, then owner report
```

# 6. Definition of done

1. The counter counts file READS as well as invocations, and resolves
   plugin-namespaced names; the five pairs in §1 read within a few of their real
   values, backfilled.
2. Every command has a support probe or a written reason it cannot have one; a
   red probe files a repair row.
3. `checkup_unused` reaches the owner report as numbers with dates, never a
   verdict; `owner_pinned` blocks retirement outright and is proven by a test.
4. `repeated_lookup` either produces rows or carries a written diagnosis of why
   it cannot, in the file where the threshold lives.
5. A repair row can be born for a missing PART inside a registered group —
   proven end to end on one real hole.

# 7. Sources

- Kubernetes garbage collection — finalizers block deletion rather than advising
  against it: https://kubernetes.io/docs/concepts/architecture/garbage-collection/
- Google SRE, Monitoring Distributed Systems — a signal collected but never used
  for its purpose is a candidate for removal:
  https://sre.google/sre-book/monitoring-distributed-systems/

Measured on this estate by command: the counter-vs-reads pairs and the plugin
counts in §1, the nine `checkup_unused` rows and the `skill-creator` flag in §3,
`owner_pinned` at 0 of 382, `repeated_lookup` at zero rows all time, and the
nine command repairs the machine has already completed.
