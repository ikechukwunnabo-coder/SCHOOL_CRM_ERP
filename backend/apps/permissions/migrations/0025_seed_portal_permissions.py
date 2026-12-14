from django.db import migrations


def seed_portal_permissions(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for verb, role_names in MODULE_GRANTS["portals"].items():
        Permission.objects.update_or_create(
            module="portals",
            verb=verb,
            resource="*",
            defaults={
                "code": f"portals.{verb}.*",
                "allowed_role_names": list(role_names),
                "scope_rules": {"institution": True, "campus": True, "own": True},
            },
        )


def remove_portal_permissions(apps, schema_editor):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module="portals").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0024_seed_maintenance_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_portal_permissions, remove_portal_permissions),
    ]
