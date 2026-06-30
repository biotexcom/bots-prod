"""Re-export from libs — backward compat for call_bot.models.contact_phone imports."""

from libs.models.contact_phone import ContactPhone, primary_phone

__all__ = ["ContactPhone", "primary_phone"]
