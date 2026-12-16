from django.utils import timezone

from .api import transition_cms
from .models import CmsPage, CmsPost


def publish_due_cms():
    now = timezone.now()
    published = []
    for model, label in ((CmsPage, "page"), (CmsPost, "post")):
        due = model.objects.filter(
            status=model.Status.SCHEDULED, scheduled_publish_at__lte=now
        )
        for obj in due:
            published.append(
                transition_cms(
                    obj,
                    model.Status.PUBLISHED,
                    None,
                    None,
                    f"cms.{label}.scheduled_published",
                    publish=True,
                )
            )
    return published
