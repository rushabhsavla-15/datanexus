from datetime import date, datetime, time, timedelta

from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.curation.tasks.celery_app import celery_app
from app.db.session import SessionLocal
from app.reporting.service import reporting_zone, save_daily_report


@celery_app.task(
    name="app.reporting.generate",
    autoretry_for=(OperationalError,),
    retry_backoff=True,
)
def generate(day: str, regenerate: bool = False):
    with SessionLocal() as db:
        save_daily_report(db, date.fromisoformat(day), regenerate=regenerate)


@celery_app.task(
    name="app.reporting.schedule",
    autoretry_for=(OperationalError,),
    retry_backoff=True,
)
def schedule():
    now = datetime.now(reporting_zone())
    if now.time() >= time.fromisoformat(get_settings().reporting_time):
        day = now.date()
    else:
        day = now.date() - timedelta(days=1)
    with SessionLocal() as db:
        save_daily_report(db, day, scheduled=True)
