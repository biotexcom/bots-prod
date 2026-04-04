"""Webapp API routes — Mini App endpoints."""

from fastapi import APIRouter

from call_bot.api.routes.webapp.form import router as form_router

router = APIRouter(prefix="/api/webapp", tags=["webapp"])
router.include_router(form_router)
