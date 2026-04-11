---
name: webapp-lint
description: Run Biome linter + formatter on webapp JS/CSS files. Fix all issues.
disable-model-invocation: true
---
Run Biome on webapp/ files. Fix all issues found.

## Steps
1. Run `~/.local/bin/biome check --write webapp/`
2. If errors remain that Biome can't auto-fix — fix them manually
3. Show summary: files checked, issues fixed, remaining issues
