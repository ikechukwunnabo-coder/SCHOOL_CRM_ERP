from django.db import migrations


def seed_lms_permissions(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for verb, role_names in MODULE_GRANTS["lms"].items():
        Permission.objects.update_or_create(
            module="lms",
            verb=verb,
            resource="*",
            defaults={
                "code": f"lms.{verb}.*",
                "allowed_role_names": list(role_names),
                "scope_rules": {"institution": True, "campus": True, "own": True},
            },
        )


def remove_lms_permissions(apps, schema_editor):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module="lms").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0026_add_student_portal_access"),
    ]

    operations = [
        migrations.RunPython(seed_lms_permissions, remove_lms_permissions),
    ]
