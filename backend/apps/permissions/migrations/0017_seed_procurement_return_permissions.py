from django.db import migrations


def seed_procurement_return_permissions(apps, schema_editor):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for verb, role_names in MODULE_GRANTS["procurement"].items():
        Permission.objects.update_or_create(
            module="procurement",
            verb=verb,
            resource="*",
            defaults={
                "code": f"procurement.{verb}.*",
                "allowed_role_names": list(role_names),
                "scope_rules": {"institution": True, "campus": True},
            },
        )


def noop_reverse(apps, schema_editor):
    return None


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0016_seed_procurement_transition_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_procurement_return_permissions, noop_reverse),
    ]
