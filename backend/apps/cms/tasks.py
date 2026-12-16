from celery import shared_task

from .services import publish_due_cms


@shared_task(name="cms.publish_due_content")
def publish_due_content():
    return {"count": len(publish_due_cms())}
