"""Webapp API routes — Mini App endpoints."""

from fastapi import APIRouter

from apps.call_bot.api.routes.webapp.contact import router as contact_router
from apps.call_bot.api.routes.webapp.error import router as error_router
from apps.call_bot.api.routes.webapp.form import router as form_router

router = APIRouter(prefix="/api/webapp", tags=["webapp"])
router.include_router(form_router)
router.include_router(error_router)
router.include_router(contact_router)
