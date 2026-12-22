import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0008_cmsmediaasset_public_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="cmspage",
            name="featured_media",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="featured_pages",
                to="cms.cmsmediaasset",
            ),
        ),
        migrations.AddField(
            model_name="cmspost",
            name="featured_media",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="featured_posts",
                to="cms.cmsmediaasset",
            ),
        ),
    ]
