from django.db import migrations


def seed_maintenance_permissions(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for verb, role_names in MODULE_GRANTS["maintenance"].items():
        Permission.objects.update_or_create(
            module="maintenance",
            verb=verb,
            resource="*",
            defaults={
                "code": f"maintenance.{verb}.*",
                "allowed_role_names": list(role_names),
                "scope_rules": {"institution": True, "campus": True},
            },
        )


def remove_maintenance_permissions(apps, schema_editor):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module="maintenance").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0023_seed_hostel_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_maintenance_permissions, remove_maintenance_permissions),
    ]
