# Testing Log Output

## Contents

- [capture_logs() — Primary Testing Tool](#capture-logs-primary-testing-tool)
- [LogCapture Fixture (pytest)](#logcapture-fixture-pytest)
- [CapturingLoggerFactory (Lower-Level)](#capturingloggerfactory-lower-level)
- [Critical Gotcha: cache_logger_on_first_use](#critical-gotcha-cache-logger-on-first-use)
- [pytest-structlog Plugin](#pytest-structlog-plugin)
- [Testing Async Log Calls](#testing-async-log-calls)

## capture_logs() — Primary Testing Tool

The `capture_logs()` context manager intercepts all log events and collects them as plain dicts:

```python
from structlog.testing import capture_logs

def test_order_created():
    with capture_logs() as cap_logs:
        service.create_order(user_id=42, amount=100)

    assert cap_logs == [
        {"event": "order_created", "user_id": 42, "amount": 100, "log_level": "info"}
    ]
```

Inside the context manager, **all configured processors are disabled** — you get raw event dicts. This is intentional: tests shouldn't depend on rendering.

### Testing with specific processors

Pass processors to `capture_logs()` when you need them active (e.g., contextvars):

```python
from structlog.contextvars import merge_contextvars, bind_contextvars

def test_context_propagates():
    bind_contextvars(request_id="abc-123")
    with capture_logs(processors=[merge_contextvars]) as cap_logs:
        log.info("request_started")

    assert cap_logs[0]["request_id"] == "abc-123"
```

### Asserting on partial matches

When you don't care about all fields, use subset checks:

```python
def test_error_logged():
    with capture_logs() as cap_logs:
        service.process(bad_input)

    assert len(cap_logs) == 1
    assert cap_logs[0]["event"] == "processing_failed"
    assert cap_logs[0]["log_level"] == "error"
    # Don't assert on timestamp or other volatile fields
```

## LogCapture Fixture (pytest)

Build a reusable pytest fixture for capturing logs across tests:

```python
import pytest
import structlog
from structlog.testing import LogCapture

@pytest.fixture(name="log_output")
def fixture_log_output():
    return LogCapture()

@pytest.fixture(autouse=True)
def fixture_configure_structlog(log_output):
    structlog.configure(processors=[log_output])
    yield
    structlog.reset_defaults()

def test_contact_deleted(log_output):
    service.delete_contact(contact_id=5)
    assert log_output.entries == [
        {"event": "contact_deleted", "contact_id": 5, "log_level": "info"}
    ]
```

## CapturingLoggerFactory (Lower-Level)

For testing the full processor chain including rendering:

```python
import structlog
from structlog.testing import CapturingLoggerFactory

def test_json_output():
    cf = CapturingLoggerFactory()
    structlog.configure(
        logger_factory=cf,
        processors=[structlog.processors.JSONRenderer()],
    )
    log = structlog.get_logger()
    log.info("test_event", key="value")

    assert cf.logger.calls[0].method_name == "info"
    # The call args contain the rendered JSON string
```

## Critical Gotcha: cache_logger_on_first_use

If `cache_logger_on_first_use=True` (recommended for production), any logger created **before** `capture_logs()` is entered will keep using the old configuration. The cached logger won't see the test's capture processor.

**Fix:** Set `cache_logger_on_first_use=False` in test configuration:

```python
# conftest.py
@pytest.fixture(autouse=True)
def configure_structlog_for_tests():
    structlog.configure(cache_logger_on_first_use=False)
    yield
    structlog.reset_defaults()
```

Or create loggers inside the test function, not at module level.

## pytest-structlog Plugin

Third-party plugin providing a `log` fixture:

```python
# pip install pytest-structlog

def test_with_plugin(log):
    service.do_something()

    assert log.has("something_done", key="value")
    assert log.events == [{"event": "something_done", "key": "value", "level": "info"}]
```

The plugin auto-configures structlog for testing and provides `log.has()` for partial matching.

## Testing Async Log Calls

Async log methods (`ainfo`, `awarning`) work the same way with `capture_logs()`:

```python
async def test_async_logging():
    with capture_logs() as cap_logs:
        await log.ainfo("async_event", status="ok")

    assert cap_logs == [{"event": "async_event", "status": "ok", "log_level": "info"}]
```
