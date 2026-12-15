from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("lms", "0006_quiz_available_from_quiz_available_until"),
    ]

    operations = [
        migrations.AddField(
            model_name="discussionpost",
            name="is_hidden",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="discussionpost",
            name="hidden_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="lms_discussion_posts_hidden",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="discussionpost",
            name="hidden_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
