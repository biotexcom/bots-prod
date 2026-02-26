# Progress

## Phase: Test Quality Skill & Command

**Date:** 2026-02-26

**Goal:** Create a skill and slash command for checking test suite quality via property-based testing (hypothesis) and mutation testing (mutmut).

### Created Files

| File | Purpose |
|------|---------|
| `~/.claude/skills/test-quality/SKILL.md` | Main skill reference (224 lines). Covers: hypothesis strategies (`st.builds`, `@st.composite`), property types (roundtrip, idempotence, invariants, boundary), async+hypothesis pattern, settings profiles (dev/ci), mutmut configuration, CLI usage, interpreting results (killed/survived/timeout), targeting only `services/` for mutations, analyzing survived mutants workflow |
| `~/.claude/skills/test-quality/references/examples.md` | Code examples (154 lines). Contains: central `tests/strategies.py` with Contact/CallResult strategies, hypothesis test for service validation, roundtrip serialize/deserialize test, mutmut `pyproject.toml` config, step-by-step survived mutant analysis with fix (mutant 42: `==`→`!=`, mutant 57: `>`→`>=` boundary) |
| `.claude/commands/test-quality.md` | Slash command `/test-quality` (71 lines). Steps: 1) write hypothesis property-based tests with central strategies file, 2) run mutmut mutation testing targeting services, 3) analyze survived mutants and write missing tests, 4) iterate until score >= 80%. Includes report template |

### Changed Files

| File | What changed |
|------|-------------|
| `pyproject.toml` | Added `"hypothesis>=6.130.0"` and `"mutmut>=3.2.0"` to `[dependency-groups.dev]` |

### How It Works

1. User runs `/test-quality` with optional scope argument (file/directory)
2. Command reads the skill from `~/.claude/skills/test-quality/SKILL.md`
3. For hypothesis: checks/creates `tests/strategies.py`, writes property-based tests for services in scope, runs `pytest -k hypothesis`
4. For mutmut: runs `mutmut run --paths-to-mutate <service>`, analyzes survived mutants via `mutmut show <id>`, writes tests to kill survivors
5. Iterates until mutation score >= 80%, produces summary report
