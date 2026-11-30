"""Move role definitions and assignments into workspace scope.

The legacy RBAC tables were global. Existing roles are cloned for every
workspace and assignments are copied only for active members, preventing a
role granted in one workspace from authorizing another.
"""

from __future__ import annotations

import django.db.models.deletion
from django.db import migrations, models
from django.db.migrations.exceptions import IrreversibleError


def forwards(apps, schema_editor):
    alias = schema_editor.connection.alias
    Tenant = apps.get_model("saas", "Tenant")
    TenantMembership = apps.get_model("saas", "TenantMembership")
    Role = apps.get_model("core", "Role")
    RolePermission = apps.get_model("core", "RolePermission")
    UserRole = apps.get_model("core", "UserRole")
    UserPermission = apps.get_model("core", "UserPermission")
    UserModuleRole = apps.get_model("core", "UserModuleRole")

    global_roles = list(Role.objects.using(alias).filter(tenant__isnull=True))
    global_role_ids = {role.pk for role in global_roles}
    global_role_permissions = list(
        RolePermission.objects.using(alias).filter(
            tenant__isnull=True,
            role_id__in=global_role_ids,
        )
    )
    global_user_roles = list(UserRole.objects.using(alias).filter(tenant__isnull=True))
    global_user_permissions = list(
        UserPermission.objects.using(alias).filter(tenant__isnull=True)
    )
    global_module_roles = list(
        UserModuleRole.objects.using(alias).filter(tenant__isnull=True)
    )

    tenants = list(Tenant.objects.using(alias).order_by("id"))
    if not tenants:
        if global_roles or global_role_permissions or global_user_roles or global_user_permissions or global_module_roles:
            raise RuntimeError(
                "Cannot migrate global RBAC rows without a workspace. "
                "Restore or create the owning workspace before retrying."
            )
        return

    for tenant in tenants:
        role_map = {}
        for role in global_roles:
            cloned = Role.objects.using(alias).create(
                tenant=tenant,
                name=role.name,
                display_name=role.display_name,
                description=role.description,
                created_at=role.created_at,
                updated_at=role.updated_at,
            )
            role_map[role.pk] = cloned.pk

        for row in global_role_permissions:
            if row.role_id not in role_map:
                continue
            RolePermission.objects.using(alias).get_or_create(
                tenant=tenant,
                role_id=role_map[row.role_id],
                permission_id=row.permission_id,
            )

        member_ids = set(
            TenantMembership.objects.using(alias)
            .filter(tenant=tenant, status="active")
            .values_list("user_id", flat=True)
        )
        for row in global_user_roles:
            if row.user_id not in member_ids or row.role_id not in role_map:
                continue
            UserRole.objects.using(alias).get_or_create(
                tenant=tenant,
                user_id=row.user_id,
                role_id=role_map[row.role_id],
            )
        for row in global_user_permissions:
            if row.user_id not in member_ids:
                continue
            UserPermission.objects.using(alias).get_or_create(
                tenant=tenant,
                user_id=row.user_id,
                permission_id=row.permission_id,
                defaults={"granted": row.granted},
            )
        for row in global_module_roles:
            if row.user_id not in member_ids:
                continue
            UserModuleRole.objects.using(alias).get_or_create(
                tenant=tenant,
                user_id=row.user_id,
                module_name=row.module_name,
                role_name=row.role_name,
                defaults={
                    "assigned_by": row.assigned_by,
                    "assigned_at": row.assigned_at,
                },
            )

    RolePermission.objects.using(alias).filter(tenant__isnull=True).delete()
    UserRole.objects.using(alias).filter(tenant__isnull=True).delete()
    UserPermission.objects.using(alias).filter(tenant__isnull=True).delete()
    UserModuleRole.objects.using(alias).filter(tenant__isnull=True).delete()
    Role.objects.using(alias).filter(tenant__isnull=True).delete()


def backwards(apps, schema_editor):
    raise IrreversibleError(
        "Tenant-scoped RBAC cannot be safely collapsed back into global roles."
    )


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0020_slaticket_assigned_group_id"),
    ]

    operations = [
        migrations.AlterField(
            model_name="role",
            name="name",
            field=models.CharField(max_length=50),
        ),
        migrations.AddField(
            model_name="role",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AddField(
            model_name="rolepermission",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AddField(
            model_name="userrole",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AddField(
            model_name="userpermission",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AddField(
            model_name="usermodulerole",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="rolepermission",
            unique_together=set(),
        ),
        migrations.AlterUniqueTogether(
            name="userrole",
            unique_together=set(),
        ),
        migrations.AlterUniqueTogether(
            name="userpermission",
            unique_together=set(),
        ),
        migrations.AlterUniqueTogether(
            name="usermodulerole",
            unique_together=set(),
        ),
        migrations.RunPython(forwards, backwards),
        migrations.AlterField(
            model_name="role",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AlterField(
            model_name="rolepermission",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AlterField(
            model_name="userrole",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AlterField(
            model_name="userpermission",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AlterField(
            model_name="usermodulerole",
            name="tenant",
            field=models.ForeignKey(
                editable=False,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="+",
                to="saas.tenant",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="rolepermission",
            unique_together={("tenant", "role_id", "permission_id")},
        ),
        migrations.AlterUniqueTogether(
            name="userrole",
            unique_together={("tenant", "user_id", "role_id")},
        ),
        migrations.AlterUniqueTogether(
            name="userpermission",
            unique_together={("tenant", "user_id", "permission_id")},
        ),
        migrations.AlterUniqueTogether(
            name="usermodulerole",
            unique_together={("tenant", "user_id", "module_name", "role_name")},
        ),
        migrations.AddConstraint(
            model_name="role",
            constraint=models.UniqueConstraint(
                fields=("tenant", "name"),
                name="uniq_role_tenant_name",
            ),
        ),
    ]
