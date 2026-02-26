Create a git commit for the current work.

## Steps

1. Run `git status` and `git diff` to see all changes
2. Run `git log --oneline -5` to follow the project's commit style

## Commit Message Format

```
<type> <what was done in English>
```

Types:
- `add` — new functionality
- `fix` — bug fix
- `change` — change to existing behavior
- `refactor` — refactoring without behavior change
- `test` — tests only
- `config` — configuration, CI/CD, settings

Examples (from project):
- `add sending message after video confirming by manager`
- `change dashboard warnings`
- `fix strike counter for appeal courses`

## Rules

1. Message in **English**, concise (1 line)
2. **Don't commit** `.env`, credentials, secrets
3. Add files **by name** (`git add file1.py file2.py`), NOT `git add .`
4. If there are unrelated changes — split into separate commits
5. Ensure code works (tests passed) before committing
