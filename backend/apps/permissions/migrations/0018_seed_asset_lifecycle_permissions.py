from django.db import migrations


def seed_asset_lifecycle_permissions(apps, schema_editor):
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


def noop_reverse(apps, schema_editor):
    return None


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0017_seed_procurement_return_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_asset_lifecycle_permissions, noop_reverse),
    ]
