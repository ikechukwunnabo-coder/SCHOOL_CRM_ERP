from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0007_cmshomesection"),
    ]

    operations = [
        migrations.AddField(
            model_name="cmsmediaasset",
            name="alt_text",
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name="cmsmediaasset",
            name="is_public",
            field=models.BooleanField(default=False),
        ),
    ]
