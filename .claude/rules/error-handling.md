# Error Handling
Before writing or fixing error handling, read these skills:
- `~/.claude/skills/error-handling-patterns/SKILL.md` — patterns (retry, circuit breaker, degradation)
- `~/.claude/skills/try-except/SKILL.md` — auditing try/except blocks
## Rules
### 1. Custom exception hierarchy
Never raise bare `Exception`. Use project-specific hierarchy:
`CallBotError` → `NotFoundError` → `ContactNotFoundError`, `BatchExhaustedError`, `ImportError`.
`CallBotError` → `UnitalkError` → `SipNotFoundError`, `SipNotReadyError`, `WrongPhoneError`.
Each with `message` (human-readable). Add `details` dict for context when needed. Exception type itself serves as the error code for `except` blocks
### 2. Retry with backoff for external calls
All external API calls (telephony, webhooks, third-party services) must have retry with exponential backoff via `@stamina.retry(on=SpecificError)`. Specify exact exception types to retry — never retry on all exceptions.
### 3. Graceful degradation
When a primary data source or service is unavailable, fall back to an alternative (cache, default value, secondary provider). Don't crash on a single dependency failure.
### 4. Best practices
- **Fail fast** — validate inputs at the top of the function, before any logic
- **`raise X from e`** — always chain exceptions to preserve the original traceback
- **Log OR raise, not both** — logging and re-raising causes duplicate log entries up the call stack. Log at the level where you handle the error; raise everywhere else
- **`logger.exception()` for unexpected errors** — includes full traceback automatically
### 5. Async error safety
Never fire-and-forget `asyncio.create_task()`. Unhandled exceptions in tasks are silently lost. Always `await` the task or attach `add_done_callback` to handle errors.
