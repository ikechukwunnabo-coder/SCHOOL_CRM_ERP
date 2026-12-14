from django.db import migrations


def seed_hostel_permissions(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for verb, role_names in MODULE_GRANTS["hostel"].items():
        Permission.objects.update_or_create(
            module="hostel",
            verb=verb,
            resource="*",
            defaults={
                "code": f"hostel.{verb}.*",
                "allowed_role_names": list(role_names),
                "scope_rules": {"institution": True, "campus": True},
            },
        )


def remove_hostel_permissions(apps, schema_editor):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module="hostel").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0022_seed_transport_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_hostel_permissions, remove_hostel_permissions),
    ]
