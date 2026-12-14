from django.db import migrations


def seed_transport_permissions(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for verb, role_names in MODULE_GRANTS["transport"].items():
        Permission.objects.update_or_create(
            module="transport",
            verb=verb,
            resource="*",
            defaults={
                "code": f"transport.{verb}.*",
                "allowed_role_names": list(role_names),
                "scope_rules": {"institution": True, "campus": True},
            },
        )


def remove_transport_permissions(apps, schema_editor):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module="transport").delete()


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0021_seed_asset_policy_permission"),
    ]

    operations = [
        migrations.RunPython(seed_transport_permissions, remove_transport_permissions),
    ]
