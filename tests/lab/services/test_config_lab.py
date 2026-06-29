from pathlib import Path

from libs.core.config import LabBindingConfig


def test_bot_api_work_dir_defaults_to_prod_path() -> None:
    assert LabBindingConfig().bot_api_work_dir == Path("/var/lib/telegram-bot-api")


def test_bot_api_work_dir_overridable() -> None:
    # Pydantic coerces the env string to Path (the field is typed Path).
    cfg = LabBindingConfig(bot_api_work_dir="/home/dev/tg-files")
    assert cfg.bot_api_work_dir == Path("/home/dev/tg-files")
