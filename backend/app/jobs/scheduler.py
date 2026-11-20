import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import get_settings
from app.jobs.gmail_sync import run_sync

logger = logging.getLogger(__name__)


def start_scheduler():
    hour = get_settings().gmail_sync_hour_of_day
    scheduler = AsyncIOScheduler()
    # https://apscheduler.readthedocs.io/en/3.x/modules/triggers/cron.html
    # misfire_grace_time so it still runs if the laptop was asleep at that hour (up to 6h late)
    scheduler.add_job(run_sync, "cron", hour=hour, misfire_grace_time=6 * 60 * 60, coalesce=True)
    scheduler.start()
    logger.info("gmail sync scheduled for %s:00 every day", hour)
    return scheduler
