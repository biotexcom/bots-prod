# selfheal ф1 — batch for ONE owner click

Everything here is INERT until `install.sh` runs. Nothing under `.claude/` has been
touched. Install with:

```bash
bash docs/development/selfheal-f1-batch/install.sh
```

Roll back with one `git revert` of the install commit (it also restores the old
`.claude/approved-config.sha256`, so the stamp stays coherent).

## What lands — 5 hook items

| # | Item | What it does | Battery |
|---|---|---|---|
| 1 | `session-start.sh` (replaced) | Adds ONE line at session start: `selfheal: doors=<closed/open> open=<N> unreviewed-fixed=<N>` — numbers and enum values only, never DB free text (D27.3). Silent when psql or the DB is absent. | B-1, B-2 |
| 2 | Compaction pair (`pre_compact_snapshot.sh` + `session_start_compact_restore.sh`) | Before a compaction, snapshots the full transcript into `docs/compact-snapshots/` (gitignored); after it, injects a POINTER to that file so the fresh context can recover lost nuance on demand. Keeps the 3 newest snapshots PER SESSION, so parallel sessions never evict each other. | compaction 1–5 |
| 3 | `config-change-watchman.sh` (new, ConfigChange) | On any change to `settings.json` / `settings.local.json`, recomputes the sha of settings+hooks and compares it with `.claude/approved-config.sha256`. Mismatch → `exit 2`, which BLOCKS the change. The machine cannot quietly rewrite its own restraints (D29-C1). Shipped with `lib-config-sha.sh`, whose output the pytest lock independently re-derives in Python. | B-3, B-3b |
| 4 | `require-harden-marker.sh` (patched) | REMOVES the `.claude/worktrees/` exemption. A worktree session was mechanically indistinguishable from any other, so the carve-out let every gated path be edited with no marker. Proof: the same worktree edit exits 0 today and 2 after the patch. | B-4 |
| 5 | `dev-ledger-gate.sh` (patched) | A hand-off commit is BLOCKED unless the file carries a non-empty `## Self-review` section (D3 fresh-eyes pass). Empty heading counts as missing. | B-5 |

## What lands — 3 texts

| Text | Where | Content |
|---|---|---|
| `selfheal.rule.md` | `.claude/rules/selfheal.md` | The machine's own ruler: the order, the 10 principles, the doors map, the circuit breaker, the in-the-moment tiers and budgets, the goal function, the numbers-only session line. |
| `agent-models.rule.md` | `.claude/rules/agent-models.md` | Today's tier policy verbatim + the repair-machine ladder (Sonnet fixer → Opus advisor → Fable on retry; the verifier never gets an advisor). |
| `claude-md-order-block.md` | spliced into `CLAUDE.md` | 3 lines: tripping over a broken instruction is an estate defect — repair it through an open door or journal it; self-review after significant work; never grade your own repair. |

## Companion skill edit

`dev-hand-off/SKILL.md` gains the `## Self-review` section in its template plus one
paragraph defining it — otherwise item 5's gate would demand a section no skill
describes.

## Verdicts recorded before the click

- `battery-compaction.sh` → **5/5 PASS**
- `battery-b.sh` → **ALL PASS** (incl. the live numbers line
  `selfheal: doors=closed open=22 unreviewed-fixed=0` and the worktree-exemption flip)
- `pytest tests/test_selfheal_guards.py` → **3 passed**
- all four `.diff` files → `git apply --check` OK

## After the click

- Every hand-off commit — including this phase's own close — needs `## Self-review`.
- An unauthorized settings/hooks edit is blocked; after an APPROVED one, regenerate:
  `bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`.
- Scope note: the watchman covers `project_settings` + `local_settings` only.
  `user_settings` / `policy_settings` / `skills` are out of ф1 scope.
