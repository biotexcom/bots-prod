"""Tests for structlog configuration."""

import logging
import sys

import structlog

from libs.logging_config import setup_logging


class TestSetupLogging:
    """Tests for the setup_logging function."""

    def test_json_mode_configures_json_renderer(self) -> None:
        setup_logging(json_logs=True)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.processors.JSONRenderer in processor_types

    def test_dev_mode_configures_console_renderer(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.dev.ConsoleRenderer in processor_types

    def test_json_mode_excludes_console_renderer(self) -> None:
        setup_logging(json_logs=True)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.dev.ConsoleRenderer not in processor_types

    def test_dev_mode_excludes_json_renderer(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        processor_types = [type(p) for p in config["processors"]]
        assert structlog.processors.JSONRenderer not in processor_types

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

    def test_noisy_loggers_suppressed(self) -> None:
        setup_logging(json_logs=False)
        assert logging.getLogger("httpx").level == logging.WARNING
        assert logging.getLogger("aiogram.event").level == logging.WARNING
        assert logging.getLogger("hpack").level == logging.WARNING

    def test_cache_logger_on_first_use_enabled(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        assert config["cache_logger_on_first_use"] is True

    def test_logger_factory_is_print_logger_to_stderr(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        factory = config["logger_factory"]
        assert isinstance(factory, structlog.PrintLoggerFactory)
        logger = factory()
        assert logger._file is sys.stderr

    def test_wrapper_class_filters_below_info(self) -> None:
        setup_logging(json_logs=False)
        config = structlog.get_config()
        wrapper_class = config["wrapper_class"]
        # make_filtering_bound_logger(INFO) creates a class that filters DEBUG
        expected = structlog.make_filtering_bound_logger(logging.INFO)
        assert wrapper_class is expected

    def test_renderer_is_last_processor(self) -> None:
        setup_logging(json_logs=True)
        config = structlog.get_config()
        last = config["processors"][-1]
        assert isinstance(last, structlog.processors.JSONRenderer)

        setup_logging(json_logs=False)
        config = structlog.get_config()
        last = config["processors"][-1]
        assert isinstance(last, structlog.dev.ConsoleRenderer)

    def test_custom_noisy_loggers_suppressed(self) -> None:
        setup_logging(json_logs=False, noisy_loggers=("my.noisy.lib",))
        assert logging.getLogger("my.noisy.lib").level == logging.WARNING
