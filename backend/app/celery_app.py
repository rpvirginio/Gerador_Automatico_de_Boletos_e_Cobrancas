from celery import Celery

from app.core.config import settings


celery_app = Celery("billing_automation", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.timezone = "America/Sao_Paulo"
celery_app.conf.update(include=["app.tasks"])
celery_app.conf.beat_schedule = {
    "reminder_due_soon_every_morning": {
        "task": "app.tasks.send_due_soon_reminders",
        "schedule": 60.0 * 60.0 * 6.0,
    },
    "notify_overdue_every_2h": {
        "task": "app.tasks.send_overdue_notices",
        "schedule": 60.0 * 60.0 * 2.0,
    },
    "monitor_payments_every_hour": {
        "task": "app.tasks.monitor_payments",
        "schedule": 60.0 * 60.0,
    },
}
