from django.db import migrations


def seed_asset_policy_permission(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    role_names = MODULE_GRANTS["asset_management"]["configure"]
    Permission.objects.update_or_create(
        module="asset_management",
        verb="configure",
        resource="*",
        defaults={
            "code": "asset_management.configure.*",
            "allowed_role_names": list(role_names),
            "scope_rules": {"institution": True, "campus": True},
        },
    )


def noop_reverse(apps, schema_editor):
    return None


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0020_seed_asset_disposal_approval_permission"),
    ]

    operations = [
        migrations.RunPython(seed_asset_policy_permission, noop_reverse),
    ]
