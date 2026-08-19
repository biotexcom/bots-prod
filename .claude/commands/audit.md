Run a code quality audit: complexity, dead code, security, typing, error handling, fragile spots.

## Scope

$ARGUMENTS — file, directory, or description of what to check.

If no argument given — check files changed in the current session (`git diff --name-only`).

## Steps

For each Python file in scope, run sequentially:

### 1. Complexity (CLI)

Run and analyze output:

```bash
# Cyclomatic complexity
radon cc <file> -s -a

# Cognitive complexity
lizard <file>
```

Radon scale: A(1-5) simple, B(6-10) normal, C(11-15) needs simplification, D(16-20) too complex, E(21+) must split.

### 2. Dead Code (CLI)

```bash
vulture <file> --min-confidence 80
```

Unused functions, variables, imports — candidates for removal.

### 3. Security (CLI)

```bash
bandit <file> -ll
```

Checks for:
- Hardcoded passwords/tokens
- SQL injection via string interpolation
- Insecure deserialization (`pickle.load()`, `yaml.load()` without SafeLoader)
- Command injection (`os.system()`, `subprocess.call(shell=True)`)
- Insecure HTTP instead of HTTPS
- Weak crypto (MD5, SHA1 for passwords)

### 4. Tighten Types

Read `.claude/commands/tighten-types.md` and apply its checklist to the file:
- Missing class attribute annotations
- `Any`, bare `dict`/`list` → concrete types
- `Optional[X]` → `X | None`
- Structured dicts → Pydantic models
- Redundant in-body annotations
- Missing return types

### 5. Try/Except Audit

Read `.claude/skills/writing-python/try-except-checklist.md` and apply its checklist to the file:
- try block too wide → narrow to single operation
- Broad except (`Exception`, bare `except`) → specific exceptions
- `KeyError`/`AttributeError`/`TypeError` as flow control → `if`/`in`/`hasattr`
- Swallowed exceptions without logging → `logger.exception()`
- By-catch risk

### 6. Pre-Mortem

Read `.claude/skills/writing-python/pre-mortem-fragility-catalogue.md` and apply to the file:
- Fragile spots: what breaks on future changes?
- Implicit assumptions (call order, state, types)
- Likely failure scenarios

The next two steps are REPO-LEVEL — run them ONCE for the whole audit (not per file).

### 7. Dependency CVEs (pip-audit) — ADVISORY

```bash
uv run pip-audit
```

Advisory: record findings, fix the real ones; don't hard-block on transitive low-severity CVEs.

### 8. Secret scan (gitleaks) — BLOCKING

Requires `gitleaks` on `PATH` (a Go binary, NOT a pip dep — `brew install gitleaks` or grab a release binary). If it is missing, install it — do NOT skip this gate.

```bash
# secrets introduced by THIS change: scan the phase's own commit range (the sha
# list from the hand-off / dev-post-work preamble; oldest phase commit FIRST).
# NEVER main..HEAD — main is PROD (CLAUDE.md §Git workflow), it moves only on
# deploy, so that range spans every undeployed phase, not this change.
# Interleaved parallel-session commits ride along — for secrets, extra coverage is safe.
gitleaks git --no-banner --redact --log-opts="<oldest-phase-sha>^..HEAD"
```

BLOCKING: any leaked secret in the change always stops the gate. The deeper periodic sweep is the full-history scan `gitleaks git --no-banner --redact`; any known pre-existing history finding it reports is an owner-remediation item (rotate the key + decide on history rewrite), not a per-change blocker.

## Report Format

For each file:

```
### `path/to/file.py`

**Complexity:** radon average X (rank), lizard avg Y
- function_1: complexity Z → recommendation

**Dead Code:** N findings
- line X: description

**Security:** N findings
- line X: [severity] description

**Types:** N issues
- line X: description → fix

**Try/Except:** N issues
- line X: description → fix

**Pre-Mortem:** N risks
- fragile spot description
```

## Rules

1. Run CLI tools first (radon, lizard, vulture, bandit), then read file for AI analysis
2. Check only Python files (`.py`)
3. Don't touch tests (`tests/`) — production code only
4. Show report, DON'T apply fixes automatically
5. After report, ask: "Apply fixes?"
