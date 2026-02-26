Update PROGRESS.md based on the work just completed.
## Steps
1. **Gather information:**
   - `git diff --name-only HEAD` — which files changed/created/deleted
   - `git diff HEAD` — what exactly changed in code
   - `git log --oneline -5` — recent commits (if any)
   - Read PROGRESS.md entirely (or last 200 lines if file is large)
2. **Clean up old entries (if sections > 7):**
   - Keep **last 5-7 sections** — they're relevant
   - Delete older sections — that code is already in git and files
   - Exception: sections marked "NOT working" or "TODO" — keep until fixed
3. **Determine change type:**
   - New feature/phase → add NEW section `## Phase: Name`
   - Bugfix/improvement to existing phase → update EXISTING section
   - Small fixes → add to last section as subsection
4. **Write section DETAILED using template:**
```markdown
## Phase: Name
**Date:** YYYY-MM-DD
**Goal:** What was done and why (1-2 sentences)
### Created Files
| File | Purpose |
|------|---------|
| `path/to/file.py` | Detailed description: what it does, which methods, which dependencies |
### Changed Files
| File | What changed |
|------|-------------|
| `path/to/file.py` | Specifically what was added/changed/deleted and why |
### How It Works
Step-by-step flow description:
1. What happens first
2. What gets called
3. What's the result
### Bugs Found and Fixed
(if any)
### What Still Doesn't Work
(if there are limitations)
```
5. **Append new section at the end of PROGRESS.md**
6. **Update development-plan.md:**
   - Read `.claude/rules/development-plan.md`
   - If current work completes an entire phase → mark as **done** with commit hash
   - Update "Current Phase" to the next not-started phase
   - If rules need updating (per "Rules Update Schedule") — note in the progress section
## Quality Requirements
- Each file described with SPECIFIC methods/classes/functions
- Not "file updated" but "added method `get_active_courses()` which returns..."
- If logic changed — describe BEFORE and AFTER
- If migration added — include SQL
- If dependencies changed — specify what was added/removed
- Code examples where they help understand the solution
