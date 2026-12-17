import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0004_scheduled_publishing"),
    ]

    operations = [
        migrations.AddField(
            model_name="cmspage",
            name="seo_title",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="cmspage",
            name="meta_description",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="cmspage",
            name="og_title",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="cmspage",
            name="og_description",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="cmspage",
            name="og_image_url",
            field=models.URLField(blank=True),
        ),
        migrations.AddField(
            model_name="cmspost",
            name="seo_title",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="cmspost",
            name="meta_description",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="cmspost",
            name="og_title",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="cmspost",
            name="og_description",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="cmspost",
            name="og_image_url",
            field=models.URLField(blank=True),
        ),
        migrations.CreateModel(
            name="CmsRedirect",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("from_path", models.CharField(max_length=500)),
                ("to_path", models.CharField(max_length=500)),
                ("is_permanent", models.BooleanField(default=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="cms_cmsredirect_created", to=settings.AUTH_USER_MODEL)),
                ("institution", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="cms_cmsredirect_set", to="institutions.institution")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="cms_cmsredirect_updated", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["from_path"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("institution", "from_path"),
                        name="uq_cms_redirect_from_path",
                    )
                ],
            },
        ),
    ]
