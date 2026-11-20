import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.db.session import create_tables
from app.jobs.scheduler import start_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(app):
    create_tables()
    scheduler = start_scheduler() if settings.run_daily_gmail_sync else None
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(title="Finance Bro API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=settings.allowed_origins_pattern,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)
