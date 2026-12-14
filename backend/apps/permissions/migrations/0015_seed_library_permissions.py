from django.db import migrations


def seed_library_permissions(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for verb, role_names in MODULE_GRANTS["library"].items():
        Permission.objects.update_or_create(
            module="library",
            verb=verb,
            resource="*",
            defaults={
                "code": f"library.{verb}.*",
                "allowed_role_names": list(role_names),
                "scope_rules": {"institution": True, "campus": True},
            },
        )


def remove_library_permissions(apps, schema_editor):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module="library").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0014_seed_asset_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_library_permissions, remove_library_permissions),
    ]
