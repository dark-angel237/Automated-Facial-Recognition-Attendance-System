"""APScheduler instance and job registration.

All scheduled work runs inside the FastAPI process via AsyncIOScheduler —
no broker, no separate worker required.
"""
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()


def register_jobs():
    from backend.scheduler.email_jobs import send_weekly_digest_job
    from backend.scheduler.timetable import register_timetable_jobs

    # Weekly digest — every Monday at 08:00
    scheduler.add_job(
        send_weekly_digest_job,
        CronTrigger(day_of_week="mon", hour=8, minute=0),
        id="weekly_digest",
        replace_existing=True,
    )

    # Automated attendance sessions driven by the timetable
    register_timetable_jobs(scheduler)

    logger.info("Scheduled jobs registered.")
