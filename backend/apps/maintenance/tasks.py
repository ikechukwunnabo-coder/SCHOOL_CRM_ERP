from celery import shared_task

from .services import send_sla_reminders as send_sla_reminders_service


@shared_task(name="maintenance.send_sla_reminders")
def send_sla_reminders():
    reminders = send_sla_reminders_service()
    return {"count": len(reminders)}
