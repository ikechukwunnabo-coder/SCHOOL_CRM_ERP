from django.db import migrations


def seed_portal_submit_permission(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    role_names = MODULE_GRANTS["portals"]["submit"]
    Permission.objects.update_or_create(
        module="portals",
        verb="submit",
        resource="*",
        defaults={
            "code": "portals.submit.*",
            "allowed_role_names": list(role_names),
            "scope_rules": {"institution": True, "campus": True, "own": True},
        },
    )


def remove_portal_submit_permission(apps, schema_editor):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module="portals", verb="submit").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0027_seed_lms_permissions"),
    ]

    operations = [
        migrations.RunPython(
            seed_portal_submit_permission,
            remove_portal_submit_permission,
        ),
    ]
