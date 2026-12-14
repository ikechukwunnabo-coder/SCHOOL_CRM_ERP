from django.db import migrations


def seed_asset_permissions(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for verb, role_names in MODULE_GRANTS["asset_management"].items():
        Permission.objects.update_or_create(
            module="asset_management",
            verb=verb,
            resource="*",
            defaults={
                "code": f"asset_management.{verb}.*",
                "allowed_role_names": list(role_names),
                "scope_rules": {"institution": True, "campus": True},
            },
        )


def remove_asset_permissions(apps, schema_editor):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module="asset_management").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0013_seed_phase8_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_asset_permissions, remove_asset_permissions),
    ]
