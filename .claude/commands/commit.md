Create a git commit for the current work.

## Steps

1. Run `git status` and `git diff` to see all changes
2. Run `git log --oneline -5` to follow the project's commit style

## Commit Message Format

```
<type>(<scope>): <what was done in English>

<optional body — bullet points for the reasoning/details>
```

Types: `feat`, `fix`, `docs`, `refactor`, `test`, `config` — match whatever `git log -5` shows for
this repo; scope is the phase/module the change belongs to (e.g. `selfheal`, `backlog`, a
phase name).

Examples (from `git log -5` in this repo):
- `feat(selfheal): --works retro — a manual run re-equips parked rows without paying for mock-sync + checkup`
- `fix(selfheal repair 367): lib-git-classify strips heredoc payloads and multi-line quotes`
- `docs(backlog): drop the bot-code hand-over section — owner keeps these in the selfheal DB only`

## Rules

1. Message in **English**, concise subject line (body optional, bullets only)
2. **Don't commit** `.env`, credentials, secrets
3. Add files **by name** (`git add file1.py file2.py`), NOT `git add .`
4. If there are unrelated changes — split into separate commits
5. Ensure code works (tests passed) before committing
