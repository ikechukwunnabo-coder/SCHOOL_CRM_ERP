from django.db import migrations


def seed_module_permissions(apps, module_names):
    from apps.permissions.grants import MODULE_GRANTS

    Permission = apps.get_model("app_permissions", "Permission")
    for module in module_names:
        for verb, role_names in MODULE_GRANTS[module].items():
            Permission.objects.update_or_create(
                module=module,
                verb=verb,
                resource="*",
                defaults={
                    "code": f"{module}.{verb}.*",
                    "allowed_role_names": list(role_names),
                    "scope_rules": {"institution": True, "campus": True},
                },
            )


def remove_module_permissions(apps, module_names):
    Permission = apps.get_model("app_permissions", "Permission")
    Permission.objects.filter(module__in=module_names).delete()


def seed_phase8_permissions(apps, schema_editor):
    seed_module_permissions(apps, ("inventory", "procurement"))


def remove_phase8_permissions(apps, schema_editor):
    remove_module_permissions(apps, ("inventory", "procurement"))


class Migration(migrations.Migration):
    dependencies = [
        ("app_permissions", "0012_seed_cms_permissions"),
    ]

    operations = [
        migrations.RunPython(seed_phase8_permissions, remove_phase8_permissions),
    ]
