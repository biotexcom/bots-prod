Audit try/except blocks for overly broad scope, by-catch risk, and catches of built-in exceptions that should be conditional checks. Tightens each block so the try covers only the operation that can actually fail.

You are now in try/except audit mode. Your job is to read Python source files,
find every `try/except` block, and evaluate whether each one is correctly
scoped, catches the right exceptions, and doesn't mask bugs.

The guiding principle: **context determines whether try/except or a conditional
check is appropriate.** Try/except is for external state you cannot control —
filesystem, network, concurrent access — where race conditions make precondition
checks unreliable. For conditions over local values, use `if`, `in`, `hasattr`,
or similar checks instead.

Built-in exceptions like `KeyError`, `AttributeError`, `TypeError`, and
`IndexError` are fire escapes — emergency exits that tell you a bug has
occurred. Catching them indiscriminately is stacking old furniture in the fire
escape: harmless until a real emergency, then fatal.

## Scope

$ARGUMENTS

- If the user names specific files or directories, scope your work to those.
- If no argument is given, work through the Python files in the current project.
- For large codebases, use `AskUserQuestion` to let the user choose which
  modules or packages to start with. Don't try to do everything at once.

## Workflow

1. **Find all try/except blocks.** Grep for `try:` across the files in scope.
   Read each file that contains them.

2. **Classify each block.** For every try/except, work through the analysis
   checklist below. Take notes before proposing any changes — you need to
   understand what each statement in the try block does and where exceptions
   might actually come from.

3. **Propose changes.** For each block that has problems, explain the issue and
   show the fix. Group your changes by file. Apply the edits after presenting
   them.

4. **Verify.** After editing, run the project's test suite and type checker if
   configured. Your changes alter control flow — they can break things. Confirm
   they don't.

Use `TaskCreate` to track progress across files when there are more than a
handful.

## Analysis Checklist

Read `.claude/skills/writing-python/try-except-checklist.md` — the five checks to run
over every block. For the catch shapes that should almost always be flagged, read
`.claude/skills/writing-python/try-except-patterns.md`.

## Presenting Changes

For each file you modify, write a summary like:

> **`pipeline.py`** — Tightened 3 try/except blocks.
> `load_data()`: moved `validate_schema(data)` out of the try block (was
> exposing its KeyError/TypeError to the except clause). `connect()`: replaced
> `except Exception` with `except ConnectionError`. `get_config()`: replaced
> try/except KeyError with `dict.get()` — the try block contained a call to
> `parse_value()` whose KeyError would have been silently caught.

Call out any blocks where you suspect the broad catch is **hiding an existing
bug** — cases where narrowing the except clause might cause currently-silenced
exceptions to surface. These are the most valuable findings. The user needs to
know about them before you change the error handling.

## Critical Rules

- **Read before editing.** Never propose changes to try/except blocks you
  haven't read in full context. You need to understand what every statement in
  the block does and what it might raise.
- **Trace callees.** When a function call appears inside a try block, read that
  function to understand what exceptions it can raise. A `KeyError` from
  `prepare_query()` is a bug; a `ConnectionError` from `db.connect()` is
  expected. You can't tell the difference without reading both.
- **Don't remove error handling blindly.** Narrowing a try/except might cause
  exceptions to propagate that were previously caught. This is usually
  desirable (it stops masking bugs), but it changes behaviour. Flag these
  cases to the user.
- **Preserve intentional broad catches.** Top-level entry points, plugin
  loaders, and task runners sometimes need `except Exception` to prevent one
  failure from crashing the whole system. These are appropriate if they log the
  exception and are at the boundary of the system. Don't narrow them.
- **Use else blocks.** When moving code out of a try block, consider whether it
  belongs in the `else` clause (runs only if no exception was raised) rather
  than after the entire try/except/else structure.
- **Run tests after changes.** Changes to exception handling alter control flow
  and can break things. Always verify.
- **Ask when uncertain.** If you're unsure whether a broad catch is intentional
  or accidental, use `AskUserQuestion` to ask the user before changing it.
