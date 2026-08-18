# Trigger bank — 80 written questions, and where they came from

Does a session open the right skill when a real question arrives? These banks
are the only written answer this estate has, and they were about to be thrown
away.

## Provenance (harvested 2026-08-18, selfheal-f7a T11)

Copied VERBATIM — the questions are the asset, so nothing was rewritten. Each
copy was proved identical to its source with
`diff <(jq -S . SOURCE) <(jq -S . banks/NAME.json)`.

| Bank | Source | Why it was at risk |
|---|---|---|
| `banks/docker-patterns.json` | `~/.claude/skills/docker-patterns-workspace/trigger-eval.json` | a `*-workspace` dir, slated for deletion by f7b B6 |
| `banks/redis-patterns.json` | `~/.claude/skills/redis-patterns-workspace/trigger-eval.json` | same |
| `banks/python-layered-architecture.json` | `~/.claude/skills/python-layered-architecture-workspace/trigger-eval.json` | same |
| `banks/dry.json` | `others/dry-skill-workspace/trigger-eval.json` | gitignored `others/`, which the Saturday report sweeps as deletion-candidate space |

The originals stay where they are until f7b B6 deletes them, so the harvest is
verifiable against its sources until then. `dry` itself is not moving — its
bank is here for the trigger regime, not because the skill relocates.

## Shape

Each bank is a list of 20 rows:

```json
[{"query": "how do I pin a postgres image?", "should_trigger": true}]
```

`should_trigger` is the ground truth for the bank's OWN skill: true means a
session asked this should open it, false means it must not.

## `retired.json` — one source of truth for retired names

The description-union guard (A4.3) asks: after a skill stops existing as its
own directory, do its trigger phrases still appear in some group's
description? A guard that hardcodes the names goes stale-green the first time
one changes and nobody updates the copy (grill finding 7), so the names live
here and both the guard and the runner read them.

Row shape:

```json
{"name": "postgres-patterns", "group": "writing-python", "triggers": ["asyncpg", "migrations"]}
```

`retired` is EMPTY today — nothing has been retired yet. f7b fills it as it
merges skills into groups.
