"""Tests for structlog configuration."""

import logging
import sys

import structlog

from libs.core.logging_config import _add_module, setup_logging


class TestSetupLogging:
    """Tests for the setup_logging function."""

    def test_routes_through_stdlib(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        assert config["logger_factory"].__class__ is structlog.stdlib.LoggerFactory
        assert config["wrapper_class"] is structlog.stdlib.BoundLogger

    def test_root_handler_writes_to_stderr(self) -> None:
        setup_logging(json_logs=False)
        root = logging.getLogger()
        stream_handlers = [
            h
            for h in root.handlers
            if isinstance(h, logging.StreamHandler) and h.stream is sys.stderr
        ]
        assert len(stream_handlers) >= 1

    def test_root_handler_has_processor_formatter(self) -> None:
        setup_logging(json_logs=False)
        root = logging.getLogger()
        stream_handlers = [
            h for h in root.handlers if isinstance(h, logging.StreamHandler)
        ]
        assert any(
            isinstance(h.formatter, structlog.stdlib.ProcessorFormatter)
            for h in stream_handlers
        )

    def test_merge_contextvars_is_first_processor(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        assert config["processors"][0] is structlog.contextvars.merge_contextvars

    def test_add_log_level_present(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        assert structlog.stdlib.add_log_level in config["processors"]

    def test_timestamper_present(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.processors.TimeStamper in processor_types

    def test_stack_info_renderer_present(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.processors.StackInfoRenderer in processor_types

    def test_exception_renderer_present(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.processors.ExceptionRenderer in processor_types

    def test_last_processor_wraps_for_formatter(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        last = config["processors"][-1]
        assert last is structlog.stdlib.ProcessorFormatter.wrap_for_formatter

    def test_noisy_loggers_suppressed(self) -> None:
        setup_logging(json_logs=False)
        assert logging.getLogger("httpx").level == logging.WARNING
        assert logging.getLogger("aiogram.event").level == logging.WARNING
        assert logging.getLogger("hpack").level == logging.WARNING

    def test_cache_logger_on_first_use_enabled(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        assert config["cache_logger_on_first_use"] is True

    def test_custom_noisy_loggers_suppressed(self) -> None:
        setup_logging(json_logs=False, noisy_loggers=("my.noisy.lib",))
        assert logging.getLogger("my.noisy.lib").level == logging.WARNING

    def test_root_level_is_info(self) -> None:
        setup_logging(json_logs=False)
        assert logging.getLogger().level == logging.INFO

    def test_add_module_tags_call_bot_as_obzvon(self) -> None:
        record = logging.makeLogRecord({"name": "apps.call_bot.features.trainee"})
        event_dict = _add_module(None, "", {"_record": record})
        assert event_dict["module"] == "obzvon"

    def test_add_module_tags_potential_as_potential(self) -> None:
        record = logging.makeLogRecord({"name": "apps.potential.services.card"})
        event_dict = _add_module(None, "", {"_record": record})
        assert event_dict["module"] == "potential"

    def test_add_module_tags_qa_prefix_as_assistant(self) -> None:
        record = logging.makeLogRecord(
            {"name": "apps.qa.features.qa_assistant.handlers.handler"}
        )
        event_dict = _add_module(None, "", {"_record": record})
        assert event_dict["module"] == "assistant"

    def test_add_module_tags_claude_substring_as_assistant(self) -> None:
        record = logging.makeLogRecord(
            {"name": "libs.llm.engine.claude_process_manager"}
        )
        event_dict = _add_module(None, "", {"_record": record})
        assert event_dict["module"] == "assistant"

    def test_add_module_leaves_plain_libs_untagged(self) -> None:
        record = logging.makeLogRecord({"name": "libs.middleware.dispatcher"})
        event_dict = _add_module(None, "", {"_record": record})
        assert "module" not in event_dict

    def test_add_module_missing_record_leaves_module_absent(self) -> None:
        event_dict = _add_module(None, "", {"_record": None})
        assert "module" not in event_dict

    def test_json_output_includes_module(self) -> None:
        setup_logging(json_logs=True)
        root = logging.getLogger()
        handler = next(h for h in root.handlers if isinstance(h, logging.StreamHandler))
        formatter = handler.formatter
        assert formatter is not None
        record = logging.makeLogRecord(
            {
                "name": "apps.call_bot.features.trainee",
                "msg": "ping",
                "levelno": logging.INFO,
                "levelname": "INFO",
            }
        )
        output = formatter.format(record)
        assert '"module": "obzvon"' in output

    def test_add_module_is_first_formatter_processor(self) -> None:
        setup_logging(json_logs=False)
        root = logging.getLogger()
        formatters = [
            h.formatter
            for h in root.handlers
            if isinstance(h, logging.StreamHandler)
            and isinstance(h.formatter, structlog.stdlib.ProcessorFormatter)
        ]
        assert formatters, "no ProcessorFormatter handler installed"
        assert formatters[0].processors[0] is _add_module
