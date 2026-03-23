"""Topic templates — re-exports for backwards-compatible imports."""

from call_bot.features.topic.templates.clear import ClearTemplates
from call_bot.features.topic.templates.get_email import GetEmailTemplates
from call_bot.features.topic.templates.get_id import GetIdTemplates
from call_bot.features.topic.templates.get_passport import GetPassportTemplates
from call_bot.features.topic.templates.get_password import GetPasswordTemplates
from call_bot.features.topic.templates.get_pseudonym import GetPseudonymTemplates
from call_bot.features.topic.templates.get_sip import GetSipTemplates
from call_bot.features.topic.templates.menu import MenuTemplates
from call_bot.features.topic.templates.monitor import MonitorTemplates
from call_bot.features.topic.templates.trainee_list import TraineeListTemplates
from call_bot.features.topic.templates.upload import UploadTemplates

__all__ = [
    "ClearTemplates",
    "GetEmailTemplates",
    "GetIdTemplates",
    "GetPassportTemplates",
    "GetPasswordTemplates",
    "GetPseudonymTemplates",
    "GetSipTemplates",
    "MenuTemplates",
    "MonitorTemplates",
    "TraineeListTemplates",
    "UploadTemplates",
]
