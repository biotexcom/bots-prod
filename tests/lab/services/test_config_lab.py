from libs.config import LabBindingConfig


def test_bot_api_work_dir_defaults_to_prod_path() -> None:
    assert LabBindingConfig().bot_api_work_dir == "/var/lib/telegram-bot-api"


def test_bot_api_work_dir_overridable() -> None:
    cfg = LabBindingConfig(bot_api_work_dir="/home/dev/tg-files")
    assert cfg.bot_api_work_dir == "/home/dev/tg-files"
