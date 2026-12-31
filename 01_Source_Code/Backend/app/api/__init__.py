from app.api.pages import router as pages_router
from app.api.v1_assistant import router as assistant_router
from app.api.v1_citizen import router as citizen_router
from app.api.v1_extensions import router as extensions_router
from app.api.v1_grievances import router as grievances_router
from app.api.v1_intake import router as intake_router
from app.api.v1_officer import router as officer_router
from app.api.v1_public import router as public_router
from app.api.v1_radar import router as radar_router
from app.api.v1_whatsapp import router as whatsapp_router

__all__ = [
    "assistant_router",
    "citizen_router",
    "extensions_router",
    "grievances_router",
    "intake_router",
    "officer_router",
    "pages_router",
    "public_router",
    "radar_router",
    "whatsapp_router",
]
