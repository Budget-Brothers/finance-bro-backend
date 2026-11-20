from fastapi import APIRouter

from app.api.v1 import gmail, nudges, purchases, users
from app.core.config import get_settings

api_router = APIRouter()
api_router.include_router(users.router, prefix="/v1")
api_router.include_router(purchases.router, prefix="/v1")
api_router.include_router(nudges.router, prefix="/v1")
api_router.include_router(gmail.router, prefix="/v1")


@api_router.get("/healthz")
def health():
    return {"ok": True, "llm_provider": get_settings().llm_provider}
