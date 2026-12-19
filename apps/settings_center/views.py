"""Settings module: company, users, roles, email and integrations."""

from __future__ import annotations

import os
import sys
from collections import defaultdict
from functools import wraps

from django import get_version
from django.conf import settings as django_settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.mail import EmailMessage, get_connection
from django.db import connection, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.access_catalog import MODULE_CATALOG, MODULE_LABELS, submodule_label
from apps.core.crypto import decrypt_secret
from apps.core.mail import verify_identity
from apps.core.models import (
    AuditLog,
    Client,
    EMAIL_IDENTITY_MODULES,
    EmailIdentity,
    EmailTemplate,
    Employee,
    Invoice,
    ModuleAccessGrant,
    Permission,
    Project,
    Role,
    RolePermission,
    SsoSetting,
    User,
    UserRole,
)
from apps.core.permissions import (
    admin_required as _admin_required,
    clear_access_cache,
    get_access,
)
from apps.core.services import get_company_settings, set_company_setting
from apps.core.ui import paginate
from apps.core.uploads import save_tenant_upload
from apps.settings_center.forms import (
    AgentPolicyForm,
    CompanySettingsForm,
    EmailIdentityForm,
    EmailSettingsForm,
    EmailTemplateForm,
    EtimsForm,
    ModuleAccessGrantForm,
    OpenAiForm,
    PosPaymentMethodForm,
    PosSettingsForm,
    RoleForm,
    UserForm,
    ZohoForm,
)
from apps.saas.models import TenantMembership

LOGO_TYPES = {"png", "jpg", "jpeg", "webp", "gif"}
SSO_PROVIDERS = ("google", "microsoft", "okta")
LICENSED_CODE_MODULES = {
    "SORA_PROJECTS": ("projects",),
    "SORA_FINANCE": ("accounts",),
    "SORA_PROCUREMENT": ("purchasing",),
    "SORA_HR": ("hr",),
    "SORA_INVENTORY": ("inventory",),
    "SORA_SALES_CRM": ("sales", "crm"),
    "SORA_HELPDESK_SLA": ("helpdesk",),
    "SORA_ASSET_MANAGEMENT": ("assets",),
    "SORA_POS": ("pos",),
    "SORA_SIGNATURES": ("signatures",),
}
LICENSED_IDENTITY_MODULES = {
    "SORA_PROJECTS": "projects",
    "SORA_FINANCE": "billing",
    "SORA_PROCUREMENT": "procurement",
    "SORA_HR": "hr",
    "SORA_INVENTORY": "inventory",
    "SORA_SALES_CRM": "sales",
    "SORA_HELPDESK_SLA": "helpdesk",
    "SORA_ASSET_MANAGEMENT": "assets",
    "SORA_POS": "pos",
    "SORA_SIGNATURES": "signatures",
}
MODULE_PRIMARY_ROLES = {
    "hr": (
        ("hr_manager", "HR Manager"),
        ("hr_viewer", "HR Viewer"),
        ("employee", "Employee"),
    ),
    "sales": (
        ("sales_manager", "Sales Manager"),
        ("sales", "Sales Representative"),
    ),
    "crm": (
        ("crm_admin", "CRM Manager"),
        ("crm_rep", "CRM Representative"),
    ),
    "accounts": (
        ("accounts_admin", "Finance Manager"),
        ("accounts_viewer", "Finance Viewer"),
    ),
    "inventory": (
        ("inventory_admin", "Inventory Manager"),
        ("inventory_clerk", "Inventory Clerk"),
        ("inventory_viewer", "Inventory Viewer"),
    ),
    "purchasing": (
        ("procurement_admin", "Procurement Manager"),
        ("procurement_viewer", "Procurement Viewer"),
    ),
    "projects": (
        ("project_manager", "Project Manager"),
        ("project_member", "Project Member"),
        ("project_viewer", "Project Viewer"),
    ),
    "helpdesk": (
        ("helpdesk_admin", "Helpdesk Manager"),
        ("helpdesk_viewer", "Helpdesk Viewer"),
    ),
    "assets": (
        ("assets_admin", "Asset Manager"),
        ("assets_viewer", "Asset Viewer"),
    ),
    "pos": (
        ("pos_admin", "POS Manager"),
        ("pos_cashier", "Cashier"),
        ("pos_viewer", "POS Viewer"),
    ),
    "signatures": (
        ("signature_admin", "Signatures Manager"),
        ("signature_viewer", "Signatures Viewer"),
    ),
}


def admin_required(view):
    @wraps(view)
    def tenant_settings_only(request, *args, **kwargs):
        enabled_codes = getattr(request, "enabled_module_codes", None)
        user = getattr(request, "user", None)
        if (
            enabled_codes is not None
            and not getattr(user, "is_platform_admin", False)
        ):
            if not enabled_codes:
                raise PermissionDenied("No Velldot modules are licensed for this workspace.")
            if set(enabled_codes) <= {"SORA_SIGNATURES"}:
                return redirect("/signatures/settings")
        return view(request, *args, **kwargs)

    return _admin_required(tenant_settings_only)


def licensed_module_required(module_code):
    def decorate(view):
        @wraps(view)
        def check_license(request, *args, **kwargs):
            enabled_codes = getattr(request, "enabled_module_codes", None)
            user = getattr(request, "user", None)
            if (
                enabled_codes is not None
                and not getattr(user, "is_platform_admin", False)
                and module_code not in enabled_codes
            ):
                raise PermissionDenied("This setting requires a licensed module.")
            return view(request, *args, **kwargs)

        return check_license

    return decorate


def platform_console_only(view):
    @wraps(view)
    def check_workspace(request, *args, **kwargs):
        if (
            getattr(request, "tenant", None) is not None
            and not getattr(request.user, "is_platform_admin", False)
        ):
            raise PermissionDenied("System information is available to platform administrators only.")
        return view(request, *args, **kwargs)

    return check_workspace


def _settings():
    return get_company_settings()


def _save_company_logo(upload) -> str | None:
    suffix = upload.name.rsplit(".", 1)[-1].lower() if "." in upload.name else ""
    if suffix not in LOGO_TYPES:
        return None
    if upload.size > 2 * 1024 * 1024:
        return None
    path = save_tenant_upload("branding", upload)
    return "/uploads/" + path


@login_required
@admin_required
def index(request):
    templates_count = EmailTemplate.objects.filter(status="active").count()
    integration_keys = (
        "mail_enabled",
        "etims_enabled",
        "openai_enabled",
        "zoho_presence_enabled",
    )
    settings = _settings()
    enabled_integrations = sum(
        1
        for key in integration_keys
        if (settings.get(key) or "").lower() in {"1", "true", "yes", "on"}
    )
    stats = {
        "users": User.objects.filter(status="active").count(),
        "roles": Role.objects.count(),
        "permissions": Permission.objects.count(),
        "templates": templates_count,
        "integrations": enabled_integrations,
        "sso": SsoSetting.objects.filter(enabled=1).count(),
    }
    if getattr(request, "tenant", None) is not None:
        stats["users"] = TenantMembership.objects.filter(
            tenant=request.tenant, status="active"
        ).count()
        stats["roles"] = _role_queryset(request).count()
        module_keys = _module_key_scope(request)
        stats["permissions"] = Permission.objects.filter(
            module__in=module_keys or ()
        ).count()
    module_keys = _module_key_scope(request)
    identity_modules = _licensed_identity_modules(request)
    scope_label = _settings_scope_label(request)
    groups = [
        {
            "title": "General",
            "icon": "sliders-h",
            "cards": [
                ("Company Settings", "Identity, currency, tax and document defaults.", "/settings/company", "building", "brand"),
                (f"{scope_label} Users", "Manage workspace members and assign roles for licensed modules.", "/settings/users", "users", "blue"),
                (f"{scope_label} Roles & Permissions", "Define roles using permissions from licensed modules.", "/settings/roles", "user-shield", "violet"),
                ("Additional Roles", "Assign extra roles within licensed modules.", "/settings/multi-roles", "user-tag", "amber"),
                ("Module Access", "Per-user module, submodule and project scopes.", "/settings/access", "key", "blue"),
            ],
        },
        {
            "title": "Communication",
            "icon": "envelope",
            "cards": [
                ("Email Settings", "Workspace mail server, default sender and delivery test.", "/settings/email", "envelope-open-text", "green"),
                ("Sender Identities", "A sender identity for each licensed module.", "/settings/email-identities", "at", "violet"),
                ("Email Templates", "Customise transactional email subjects and bodies.", "/settings/email-templates", "file-lines", "blue"),
            ],
        },
        {
            "title": "Integrations",
            "icon": "plug",
            "cards": [
                ("Zoho Presence", "Sync mailbox presence with attendance.", "/settings/zoho", "cloud", "red", "SORA_HR"),
                ("eTIMS", "KRA electronic tax invoice configuration.", "/settings/etims", "receipt", "green", "SORA_FINANCE"),
                ("POS & Tills", "Tender types, discounts, refunds and receipt policy.", "/settings/pos", "cash-register", "blue", "SORA_POS"),
                ("Endpoint Agents", "Discovery cadence, token lifetime and retention.", "/settings/agents", "desktop", "green", "SORA_ASSET_MANAGEMENT"),
                ("AI Assistant", "OpenAI credentials, model and availability.", "/settings/openai", "robot", "violet"),
                ("Single Sign-On", "OAuth providers for external identity.", "/settings/sso", "id-card", "amber"),
            ],
        },
        {
            "title": "System",
            "icon": "server",
            "cards": [
                ("System Information", "Runtime, database and data volume.", "/settings/system", "database", "blue"),
                ("Admin Console", "System-wide activity and module overview.", "/admin/dashboard", "shield-halved", "brand"),
            ],
        },
    ]
    enabled_codes = getattr(request, "enabled_module_codes", None)
    if enabled_codes is not None:
        for group in groups:
            group["cards"] = [
                card
                for card in group["cards"]
                if len(card) < 6 or card[5] in enabled_codes
            ]
        groups[1]["cards"] = [
            card
            for card in groups[1]["cards"]
            if card[0] != "Sender Identities" or len(identity_modules or []) >= 2
        ]
        groups = [
            group
            for group in groups
            if group["cards"] and group["title"] != "System"
        ]
    return render(
        request,
        "settings/index.html",
        {
            "page_title": "Settings - Velldot ERP",
            "settings": settings,
            "stats": stats,
            "groups": groups,
            "enabled_module_codes": enabled_codes,
            "scope_label": scope_label,
            "sender_identity_count": (
                EmailIdentity.objects.filter(module__in=identity_modules).count()
                if identity_modules is not None
                else EmailIdentity.objects.count()
            ),
            "is_full_erp_stack": enabled_codes is None or len(enabled_codes) > 2,
        },
    )


@login_required
@admin_required
def company(request):
    settings = _settings()
    if request.method == "POST":
        form = CompanySettingsForm(request.POST, initial_settings=settings)
        if form.is_valid():
            form.save()
            upload = request.FILES.get("company_logo")
            if upload:
                logo_path = _save_company_logo(upload)
                if logo_path:
                    set_company_setting("company_logo", logo_path)
                    tenant = getattr(request, "tenant", None)
                    if tenant is not None:
                        tenant.logo_url = logo_path
                        tenant.save(update_fields=["logo_url", "updated_at"])
                else:
                    messages.warning(
                        request,
                        "Logo must be a PNG, JPG, WEBP or GIF file up to 2 MB.",
                    )
            messages.success(request, "Company settings saved.")
            return redirect("/settings/company")
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = CompanySettingsForm(initial_settings=settings)
    return render(
        request,
        "settings/company.html",
        {
            "page_title": "Company Settings - Velldot ERP",
            "form": form,
            "settings": settings,
            "current_url": "settings/company",
        },
    )


def _require_settings_tenant(request):
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        raise PermissionDenied("Select a workspace before managing users and roles.")
    return tenant


@login_required
@admin_required
def users(request):
    _require_settings_tenant(request)
    query = (request.GET.get("q") or "").strip()
    role_filter = request.GET.get("role") or ""
    status_filter = request.GET.get("status") or ""
    queryset = User.objects.all()
    role_ids = _licensed_role_ids(_module_key_scope(request))
    membership_statuses = {}
    membership_roles = {}
    if getattr(request, "tenant", None) is not None:
        memberships = TenantMembership.objects.filter(tenant=request.tenant)
        membership_statuses = dict(memberships.values_list("user_id", "status"))
        membership_roles = dict(memberships.values_list("user_id", "role"))
        tenant_user_ids = list(membership_statuses)
        queryset = queryset.filter(id__in=tenant_user_ids)
    if query:
        queryset = queryset.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )
    if role_filter:
        if getattr(request, "tenant", None) is not None:
            queryset = queryset.filter(
                id__in=[
                    user_id
                    for user_id, role in membership_roles.items()
                    if role == role_filter
                ]
            )
        else:
            queryset = queryset.filter(role=role_filter)
    if status_filter:
        if membership_statuses:
            user_ids_with_status = [
                user_id
                for user_id, status in membership_statuses.items()
                if status == status_filter
            ]
            queryset = queryset.filter(id__in=user_ids_with_status)
        else:
            queryset = queryset.filter(status=status_filter)
    page_obj = paginate(request, queryset.order_by("first_name", "last_name", "id"), 15)
    role_names = dict(Role.objects.values_list("id", "display_name"))
    assignments: dict[int, list[str]] = {}
    for user_id, role_id in UserRole.objects.filter(
        user_id__in=[user.id for user in page_obj],
        **({"role_id__in": role_ids} if role_ids is not None else {}),
    ).values_list("user_id", "role_id"):
        assignments.setdefault(user_id, []).append(role_names.get(role_id, str(role_id)))
    for user in page_obj:
        user.assigned_roles = assignments.get(user.id, [])
        membership_status = membership_statuses.get(user.id)
        user.workspace_status_label = (
            dict(TenantMembership._meta.get_field("status").choices).get(
                membership_status, membership_status
            )
            if membership_status
            else user.get_status_display()
        )
        user.workspace_role_label = (
            dict(TenantMembership._meta.get_field("role").choices).get(
                membership_roles.get(user.id),
                "Role assignment needs review",
            )
            if membership_roles
            else dict(_primary_role_choices(request)).get(
                user.role, "Role assignment needs review"
            )
        )
        user.employee = (
            Employee.objects.filter(id=user.employee_id).first()
            if user.employee_id
            else None
        )
    return render(
        request,
        "settings/users.html",
        {
            "page_title": "User Management - Velldot ERP",
            "page_obj": page_obj,
            "users": page_obj.object_list,
            "query": query,
            "role_filter": role_filter,
            "status_filter": status_filter,
            "role_choices": _primary_role_choices(request),
            "status_choices": (
                TenantMembership._meta.get_field("status").choices
                if membership_statuses
                else User.STATUS_CHOICES
            ),
            "scope_label": _settings_scope_label(request),
            "sender_identity_available": (
                _licensed_identity_modules(request) is None
                or len(_licensed_identity_modules(request)) >= 2
            ),
        },
    )


def _user_form(request, user: User | None = None):
    tenant = _require_settings_tenant(request)
    roles = _role_queryset(request)
    role_ids = list(roles.values_list("id", flat=True))
    membership = (
        TenantMembership.objects.filter(tenant=tenant, user=user).first()
        if tenant is not None and user is not None
        else None
    )
    if request.method == "POST":
        form = UserForm(
            request.POST,
            instance=user,
            role_choices=_primary_role_choices(request),
            role_ids=role_ids,
            tenant_scoped=tenant is not None,
            membership=membership,
        )
        if (
            tenant is not None
            and user is None
            and tenant.max_users
            and TenantMembership.objects.filter(
                tenant=tenant, status="active"
            ).count()
            >= tenant.max_users
        ):
            form.add_error(
                None,
                f"This workspace has reached its {tenant.max_users}-user license limit.",
            )
        if form.is_valid():
            with transaction.atomic():
                saved = form.save()
                workspace_membership, created = TenantMembership.objects.get_or_create(
                    tenant=tenant,
                    user=saved,
                    defaults={
                        "role": form.cleaned_data["membership_role"],
                        "status": form.cleaned_data["membership_status"],
                    },
                )
                if not created:
                    workspace_membership.role = form.cleaned_data["membership_role"]
                    workspace_membership.status = form.cleaned_data[
                        "membership_status"
                    ]
                    workspace_membership.save(update_fields=["role", "status"])
                clear_access_cache(saved)
            action = "updated" if user else "created"
            messages.success(request, f"User {saved.email} {action}.")
            return redirect("/settings/users")
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = UserForm(
            instance=user,
            role_choices=_primary_role_choices(request),
            role_ids=role_ids,
            tenant_scoped=tenant is not None,
            membership=membership,
        )
    return render(
        request,
        "settings/user_form.html",
        {
            "page_title": (
                ("Edit " if user else "Create ")
                + _settings_scope_label(request)
                + " user - Velldot ERP"
            ),
            "form": form,
            "user_obj": user,
            "current_url": "settings/users",
            "scope_label": _settings_scope_label(request),
            "tenant_scoped": tenant is not None,
            "sender_identity_available": (
                _licensed_identity_modules(request) is None
                or len(_licensed_identity_modules(request)) >= 2
            ),
        },
    )


@login_required
@admin_required
def user_create(request):
    return _user_form(request)


@login_required
@admin_required
def user_edit(request, id):
    tenant = _require_settings_tenant(request)
    user = get_object_or_404(User, pk=id)
    if tenant is not None and not TenantMembership.objects.filter(
        tenant=tenant, user=user
    ).exists():
        raise PermissionDenied("This user is not a member of this workspace.")
    return _user_form(request, user)


@login_required
@admin_required
def user_delete(request, id):
    tenant = _require_settings_tenant(request)
    if request.method != "POST":
        return redirect("/settings/users")
    user = get_object_or_404(User, pk=id)
    if user.id == request.user.id:
        messages.error(request, "You cannot delete your own account.")
        return redirect("/settings/users")
    tenant = getattr(request, "tenant", None)
    if tenant is not None:
        membership = get_object_or_404(
            TenantMembership, tenant=tenant, user=user
        )
        membership.status = "disabled"
        membership.save(update_fields=["status"])
        clear_access_cache(user)
        messages.success(
            request,
            f"{user.email} was removed from this workspace. Their account in other workspaces is unchanged.",
        )
        return redirect("/settings/users")
    if user.role in {"admin", "super_admin"} and User.objects.filter(
        role__in=["admin", "super_admin"], status="active"
    ).count() <= 1:
        messages.error(request, "At least one active administrator must remain.")
        return redirect("/settings/users")
    UserRole.objects.filter(user_id=user.id).delete()
    email = user.email
    user.delete()
    messages.success(request, f"User {email} deleted.")
    return redirect("/settings/users")


def _permission_module_scope(request):
    module_keys = _module_key_scope(request)
    return module_keys


def _module_key_scope(request):
    enabled_codes = getattr(request, "enabled_module_codes", None)
    if enabled_codes is None or getattr(request.user, "is_platform_admin", False):
        return None
    return tuple(
        key
        for code in enabled_codes
        for key in LICENSED_CODE_MODULES.get(code, ())
    )


def _licensed_identity_modules(request):
    enabled_codes = getattr(request, "enabled_module_codes", None)
    if getattr(request.user, "is_platform_admin", False):
        return None
    if enabled_codes is None:
        return None
    if len(enabled_codes) < 2:
        return []
    return {
        LICENSED_IDENTITY_MODULES[code]
        for code in enabled_codes
        if code in LICENSED_IDENTITY_MODULES
    }


def _settings_scope_label(request):
    modules = _module_key_scope(request)
    if modules is None:
        return "ERP"
    names = [MODULE_LABELS.get(key, key.title()) for key in modules]
    if not names:
        return "Workspace"
    if len(names) <= 2:
        return " & ".join(names)
    return f"{len(names)} licensed modules"


def _licensed_role_ids(module_keys):
    if module_keys is None:
        return None
    allowed_permission_ids = set(
        Permission.objects.filter(module__in=module_keys).values_list("id", flat=True)
    )
    permission_modules = dict(Permission.objects.values_list("id", "module"))
    role_permissions: dict[int, set[int]] = defaultdict(set)
    for role_id, permission_id in RolePermission.objects.values_list(
        "role_id", "permission_id"
    ):
        role_permissions[role_id].add(permission_id)
    allowed_modules = set(module_keys)
    scoped_role_ids = {
        role_id
        for role_id, permission_ids in role_permissions.items()
        if permission_ids
        and permission_ids <= allowed_permission_ids
        and {
            permission_modules[permission_id]
            for permission_id in permission_ids
            if permission_id in permission_modules
        }
        <= allowed_modules
    }
    scoped_role_ids.update(
        set(Role.objects.values_list("id", flat=True)) - set(role_permissions)
    )
    return scoped_role_ids


def _role_queryset(request):
    role_ids = _licensed_role_ids(_module_key_scope(request))
    roles = Role.objects.order_by("display_name")
    return roles if role_ids is None else roles.filter(id__in=role_ids)


def _primary_role_choices(request):
    if getattr(request, "tenant", None) is not None:
        return TenantMembership._meta.get_field("role").choices
    module_keys = _module_key_scope(request)
    if module_keys is None:
        return User.ROLE_CHOICES
    choices = [("admin", "Workspace Administrator")]
    for module_key in module_keys:
        choices.extend(MODULE_PRIMARY_ROLES.get(module_key, ()))
    return list(dict(choices).items())


def _permission_groups(permission_modules=None):
    groups: dict[str, list[Permission]] = {}
    permissions = Permission.objects.order_by("module", "action")
    if permission_modules is not None:
        permissions = permissions.filter(module__in=permission_modules)
    for permission in permissions:
        groups.setdefault(permission.module, []).append(permission)
    return [
        {"module": module.title(), "key": module, "permissions": perms}
        for module, perms in groups.items()
    ]


@login_required
@admin_required
def roles(request):
    _require_settings_tenant(request)
    permission_modules = _permission_module_scope(request)
    role_ids = _licensed_role_ids(permission_modules)
    rows = list(
        Role.objects.order_by("name")
        if role_ids is None
        else Role.objects.filter(id__in=role_ids).order_by("name")
    )
    assigned_counts = dict(
        UserRole.objects.values("role_id").annotate(total=Count("id")).values_list(
            "role_id", "total"
        )
    )
    permission_rows = RolePermission.objects.all()
    if permission_modules is not None:
        permission_ids = Permission.objects.filter(
            module__in=permission_modules
        ).values_list("id", flat=True)
        permission_rows = permission_rows.filter(permission_id__in=permission_ids)
    permission_counts = dict(
        permission_rows.values("role_id")
        .annotate(total=Count("id"))
        .values_list("role_id", "total")
    )
    for role in rows:
        role.user_count = assigned_counts.get(role.id, 0)
        role.permission_count = permission_counts.get(role.id, 0)
    return render(
        request,
        "settings/roles.html",
        {
            "page_title": "Roles & Permissions - Velldot ERP",
            "roles": rows,
            "permission_groups": _permission_groups(permission_modules),
            "current_url": "settings/roles",
            "scope_label": _settings_scope_label(request),
            "sender_identity_available": (
                _licensed_identity_modules(request) is None
                or len(_licensed_identity_modules(request)) >= 2
            ),
        },
    )


def _role_form(request, role: Role | None = None):
    _require_settings_tenant(request)
    permission_modules = _permission_module_scope(request)
    if request.method == "POST":
        form = RoleForm(
            request.POST, instance=role, permission_modules=permission_modules
        )
        if form.is_valid():
            saved = form.save()
            messages.success(request, f"Role {saved.display_name} saved.")
            return redirect("/settings/roles")
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = RoleForm(instance=role, permission_modules=permission_modules)
    selected = set(form["permissions"].value() or []) if form.is_bound else set(
        form.fields["permissions"].initial or []
    )
    try:
        selected = {int(value) for value in selected}
    except (TypeError, ValueError):
        selected = set()
    return render(
        request,
        "settings/role_form.html",
        {
            "page_title": ("Edit Role" if role else "Create Role") + " - Velldot ERP",
            "form": form,
            "role": role,
            "permission_groups": _permission_groups(permission_modules),
            "selected_permissions": selected,
            "current_url": "settings/roles",
            "scope_label": _settings_scope_label(request),
            "sender_identity_available": (
                _licensed_identity_modules(request) is None
                or len(_licensed_identity_modules(request)) >= 2
            ),
        },
    )


@login_required
@admin_required
def role_create(request):
    return _role_form(request)


@login_required
@admin_required
def role_edit(request, id):
    _require_settings_tenant(request)
    role_ids = _licensed_role_ids(_permission_module_scope(request))
    queryset = Role.objects.all() if role_ids is None else Role.objects.filter(id__in=role_ids)
    return _role_form(request, get_object_or_404(queryset, pk=id))


@login_required
@admin_required
def role_delete(request, id):
    _require_settings_tenant(request)
    if request.method != "POST":
        return redirect("/settings/roles")
    role_ids = _licensed_role_ids(_permission_module_scope(request))
    queryset = Role.objects.all() if role_ids is None else Role.objects.filter(id__in=role_ids)
    role = get_object_or_404(queryset, pk=id)
    if UserRole.objects.filter(role_id=role.id).exists():
        messages.error(request, "This role is assigned to users; unassign it first.")
        return redirect("/settings/roles")
    RolePermission.objects.filter(role_id=role.id).delete()
    name = role.display_name
    role.delete()
    messages.success(request, f"Role {name} deleted.")
    return redirect("/settings/roles")


@login_required
@admin_required
def multi_roles(request):
    tenant = _require_settings_tenant(request)
    roles_queryset = _role_queryset(request)
    scoped_role_ids = list(roles_queryset.values_list("id", flat=True))
    primary_roles = _primary_role_choices(request)
    if request.method == "POST":
        user_queryset = User.objects.all()
        if tenant is not None:
            tenant_user_ids = TenantMembership.objects.filter(
                tenant=tenant
            ).values_list("user_id", flat=True)
            user_queryset = user_queryset.filter(id__in=tenant_user_ids)
        user = get_object_or_404(user_queryset, pk=request.POST.get("user_id"))
        primary_role = request.POST.get("primary_role") or ""
        valid_roles = {choice[0] for choice in primary_roles}
        if primary_role not in valid_roles:
            messages.error(request, "Select a valid primary role.")
            return redirect("/settings/multi-roles")
        with transaction.atomic():
            membership = get_object_or_404(
                TenantMembership,
                tenant=tenant,
                user=user,
            )
            membership.role = primary_role
            membership.save(update_fields=["role"])
            submitted_role_ids = request.POST.getlist("additional_roles")
            valid_ids = set(
                roles_queryset.filter(id__in=submitted_role_ids).values_list("id", flat=True)
            )
            scoped_assignments = UserRole.objects.filter(user_id=user.id)
            scoped_assignments = scoped_assignments.filter(role_id__in=scoped_role_ids)
            scoped_assignments.delete()
            for role_id in valid_ids:
                UserRole.objects.get_or_create(user_id=user.id, role_id=role_id)
            clear_access_cache(user)
        messages.success(request, f"Roles updated for {user.get_full_name()}.")
        return redirect("/settings/multi-roles")

    rows = []
    role_choices = list(roles_queryset)
    memberships = TenantMembership.objects.filter(tenant=tenant)
    membership_by_user = {membership.user_id: membership for membership in memberships}
    users_qs = User.objects.filter(
        id__in=membership_by_user
    ).order_by("first_name", "last_name", "id")
    for user in users_qs:
        rows.append(
            {
                "user": user,
                "membership": membership_by_user[user.id],
                "selected_role_ids": set(
                    UserRole.objects.filter(user_id=user.id).values_list(
                        "role_id", flat=True
                    )
                ),
                "access": get_access(user),
            }
        )
    return render(
        request,
        "settings/multi_roles.html",
        {
            "page_title": "Multi-Role Manager - Velldot ERP",
            "rows": rows,
            "roles": role_choices,
            "primary_roles": primary_roles,
            "current_url": "settings/multi-roles",
        },
    )


def _submodule_map(module_keys=None) -> dict:
    return {
        key: [
            {"value": code, "label": label}
            for code, label in row["submodules"]
        ]
        for key, row in MODULE_CATALOG.items()
        if module_keys is None or key in module_keys
    }


@login_required
@admin_required
def module_access(request):
    module_keys = _module_key_scope(request)
    grants = list(
        ModuleAccessGrant.objects.select_related("user", "project").order_by(
            "user__first_name", "user__last_name", "module", "submodule"
        )
    )
    if module_keys is not None:
        grants = [row for row in grants if row.module in module_keys]
    user_filter = request.GET.get("user") or ""
    module_filter = request.GET.get("module") or ""
    if user_filter.isdigit():
        grants = [row for row in grants if row.user_id == int(user_filter)]
    if module_filter:
        grants = [row for row in grants if row.module == module_filter]
    for grant in grants:
        grant.module_label = MODULE_LABELS.get(grant.module, grant.module.title())
        grant.submodule_label = (
            submodule_label(grant.module, grant.submodule)
            if grant.submodule
            else "Entire module"
        )
    grant_user_ids = {row.user_id for row in grants}
    users = User.objects.filter(status="active").order_by(
        "first_name", "last_name", "email"
    )
    if getattr(request, "tenant", None) is not None:
        tenant_user_ids = TenantMembership.objects.filter(
            tenant=request.tenant, status="active"
        ).values_list("user_id", flat=True)
        users = users.filter(id__in=tenant_user_ids)
    return render(
        request,
        "settings/module_access.html",
        {
            "page_title": "Module Access - Velldot ERP",
            "grants": grants,
            "users": users,
            "modules": {
                key: row
                for key, row in MODULE_CATALOG.items()
                if module_keys is None or key in module_keys
            },
            "user_filter": user_filter,
            "module_filter": module_filter,
            "stats": {
                "total": len(grants),
                "users": len(grant_user_ids),
                "modules": len({row.module for row in grants}),
                "project": sum(1 for row in grants if row.scope != "tenant"),
            },
            "current_url": "settings/access",
        },
    )


@login_required
@admin_required
def module_access_form(request, id=None):
    grant = get_object_or_404(ModuleAccessGrant, pk=id) if id else None
    module_keys = _module_key_scope(request)
    if module_keys is not None and grant and grant.module not in module_keys:
        raise PermissionDenied("This access grant is outside the licensed modules.")
    if request.method == "POST":
        form = ModuleAccessGrantForm(
            request.POST,
            instance=grant,
            granted_by=request.user,
            module_keys=module_keys,
            tenant=getattr(request, "tenant", None),
        )
        if form.is_valid():
            saved = form.save()
            messages.success(
                request,
                f"Module access for {saved.user.get_full_name() or saved.user.email} saved.",
            )
            return redirect("/settings/access")
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = ModuleAccessGrantForm(
            instance=grant,
            module_keys=module_keys,
            tenant=getattr(request, "tenant", None),
        )
    return render(
        request,
        "settings/module_access_form.html",
        {
            "page_title": (
                "Edit Module Access - Velldot ERP"
                if grant
                else "New Module Access - Velldot ERP"
            ),
            "form": form,
            "grant": grant,
            "submodule_map": _submodule_map(module_keys),
            "current_url": "settings/access",
        },
    )


@login_required
@admin_required
@require_POST
def module_access_delete(request, id):
    grant = get_object_or_404(ModuleAccessGrant, pk=id)
    module_keys = _module_key_scope(request)
    if module_keys is not None and grant.module not in module_keys:
        raise PermissionDenied("This access grant is outside the licensed modules.")
    label = f"{grant.user.email} · {MODULE_LABELS.get(grant.module, grant.module)}"
    grant.delete()
    messages.success(request, f"Access grant removed for {label}.")
    return redirect("/settings/access")


def _send_test_email(config: dict, recipient: str):
    connection_obj = get_connection(
        host=config["host"],
        port=config["port"],
        username=config["username"],
        password=config["password"],
        use_tls=config["use_tls"],
        use_ssl=config["use_ssl"],
        timeout=15,
    )
    message = EmailMessage(
        subject="Test email from Velldot ERP",
        body=(
            "This is a test message from Velldot ERP.\n\n"
            f"Sent at {timezone.localtime():%Y-%m-%d %H:%M:%S}."
        ),
        from_email=f"{config['from_name']} <{config['from_address']}>",
        to=[recipient],
        connection=connection_obj,
    )
    message.send(fail_silently=False)


@login_required
@admin_required
def email_settings(request):
    settings = _settings()
    if request.method == "POST":
        form = EmailSettingsForm(request.POST, initial_settings=settings)
        if form.is_valid():
            form.save()
            if request.POST.get("action") == "test":
                recipient = (
                    request.POST.get("test_email_address") or request.user.email
                ).strip()
                if not form.cleaned_data.get("mail_enabled"):
                    messages.error(request, "Enable email before sending a test message.")
                elif not form.cleaned_data.get("mail_host"):
                    messages.error(request, "Set an SMTP host before sending a test message.")
                else:
                    try:
                        _send_test_email(form.smtp_config(), recipient)
                        messages.success(request, f"Test email sent to {recipient}.")
                    except Exception as exc:  # pragma: no cover - external SMTP
                        messages.error(request, f"SMTP test failed: {exc}")
            else:
                messages.success(request, "Email settings saved.")
            return redirect("/settings/email")
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = EmailSettingsForm(initial_settings=settings)
    identity_modules = _licensed_identity_modules(request)
    identity_module_labels = [
        label
        for code, label in EMAIL_IDENTITY_MODULES
        if identity_modules is None or code in identity_modules
    ]
    return render(
        request,
        "settings/email.html",
        {
            "page_title": "Email Settings - Velldot ERP",
            "form": form,
            "settings": settings,
            "identity_count": (
                EmailIdentity.objects.filter(module__in=identity_modules).count()
                if identity_modules is not None
                else EmailIdentity.objects.count()
            ),
            "identity_modules": identity_modules,
            "identity_module_labels": identity_module_labels,
            "sender_identity_available": (
                identity_modules is None or len(identity_modules) >= 2
            ),
            "current_url": "settings/email",
        },
    )


@login_required
@admin_required
def email_identities(request):
    identity_modules = _licensed_identity_modules(request)
    if identity_modules is not None and len(identity_modules) < 2:
        return redirect("/settings/email")
    identity_query = EmailIdentity.objects.order_by("module", "-is_default", "name")
    if identity_modules is not None:
        identity_query = identity_query.filter(module__in=identity_modules)
    identities = list(identity_query)
    labels = dict(EMAIL_IDENTITY_MODULES)
    for identity in identities:
        identity.module_label = labels.get(identity.module, identity.module.title())
    return render(
        request,
        "settings/email_identities.html",
        {
            "page_title": "Sender Identities - Velldot ERP",
            "identities": identities,
            "stats": {
                "total": len(identities),
                "active": sum(1 for row in identities if row.is_active),
                "outbound": sum(1 for row in identities if row.can_send),
                "inbound": sum(
                    1
                    for row in identities
                    if (
                        row.inbound_protocol == "pop3"
                        and row.pop3_host
                    )
                    or (
                        row.inbound_protocol == "imap"
                        and row.imap_host
                    )
                ),
                "modules": len({row.module for row in identities}),
            },
            "module_count": len(identity_modules) if identity_modules is not None else len(EMAIL_IDENTITY_MODULES),
            "identity_modules": identity_modules,
            "identity_module_labels": [
                label
                for code, label in EMAIL_IDENTITY_MODULES
                if identity_modules is None or code in identity_modules
            ],
            "current_url": "settings/email-identities",
        },
    )


@login_required
@admin_required
def email_identity_form(request, id=None):
    identity_modules = _licensed_identity_modules(request)
    if identity_modules is not None and len(identity_modules) < 2:
        return redirect("/settings/email")
    identity = get_object_or_404(EmailIdentity, pk=id) if id else None
    if (
        identity is not None
        and identity_modules is not None
        and identity.module not in identity_modules
    ):
        raise PermissionDenied("This sender identity is not available for the workspace's licensed modules.")
    if request.method == "POST":
        form = EmailIdentityForm(
            request.POST, instance=identity, identity_modules=identity_modules
        )
        if form.is_valid():
            saved = form.save()
            messages.success(request, f"Sender identity {saved.name} saved.")
            return redirect("/settings/email-identities")
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = EmailIdentityForm(
            instance=identity, identity_modules=identity_modules
        )
    return render(
        request,
        "settings/email_identity_form.html",
        {
            "page_title": (
                "Edit Sender Identity - Velldot ERP"
                if identity
                else "New Sender Identity - Velldot ERP"
            ),
            "form": form,
            "identity": identity,
            "current_url": "settings/email-identities",
        },
    )


def _get_scoped_identity(request, id):
    identity_modules = _licensed_identity_modules(request)
    if identity_modules is not None and len(identity_modules) < 2:
        return None
    queryset = EmailIdentity.objects.all()
    if identity_modules is not None:
        queryset = queryset.filter(module__in=identity_modules)
    return get_object_or_404(queryset, pk=id)


@login_required
@admin_required
@require_POST
def email_identity_delete(request, id):
    identity_modules = _licensed_identity_modules(request)
    if identity_modules is not None and len(identity_modules) < 2:
        return redirect("/settings/email")
    identity = _get_scoped_identity(request, id)
    name = identity.name
    identity.delete()
    messages.success(request, f"Sender identity {name} deleted.")
    return redirect("/settings/email-identities")


@login_required
@admin_required
@require_POST
def email_identity_test(request, id):
    identity_modules = _licensed_identity_modules(request)
    if identity_modules is not None and len(identity_modules) < 2:
        return redirect("/settings/email")
    identity = _get_scoped_identity(request, id)
    recipient = (request.POST.get("recipient") or request.user.email or "").strip()
    ok, detail = verify_identity(identity, recipient or None)
    if ok:
        messages.success(request, detail)
    else:
        messages.error(request, f"Verification failed. {detail}")
    target = request.POST.get("next") or ""
    if not target.startswith("/settings/email-identities"):
        target = "/settings/email-identities"
    return redirect(target)


@login_required
@admin_required
def email_templates(request):
    templates = EmailTemplate.objects.order_by("name")
    return render(
        request,
        "settings/email_templates.html",
        {
            "page_title": "Email Templates - Velldot ERP",
            "templates": templates,
            "current_url": "settings/email-templates",
        },
    )


@login_required
@admin_required
def email_template_edit(request, id):
    template = get_object_or_404(EmailTemplate, pk=id)
    if request.method == "POST":
        form = EmailTemplateForm(request.POST, instance=template)
        if form.is_valid():
            form.save()
            messages.success(request, f"Template {template.name} updated.")
            return redirect("/settings/email-templates")
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = EmailTemplateForm(instance=template)
    return render(
        request,
        "settings/email_template_form.html",
        {
            "page_title": "Edit Email Template - Velldot ERP",
            "form": form,
            "template": template,
            "current_url": "settings/email-templates",
        },
    )


def _integration_view(
    request,
    form_class,
    title: str,
    template: str,
    test_check,
    success_message: str,
):
    settings = _settings()
    if request.method == "POST":
        form = form_class(request.POST, initial_settings=settings)
        if form.is_valid():
            form.save()
            if request.POST.get("action") == "test":
                ok, message = test_check(form.cleaned_data)
                (messages.success if ok else messages.error)(request, message)
            else:
                messages.success(request, success_message)
            return redirect(request.path)
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = form_class(initial_settings=settings)
    return render(
        request,
        template,
        {
            "page_title": f"{title} - Velldot ERP",
            "form": form,
            "settings": settings,
            "current_url": request.path.strip("/"),
        },
    )


@login_required
@admin_required
@licensed_module_required("SORA_FINANCE")
def etims(request):
    from apps.core.etims import (
        get_config,
        reset_token_cache,
        retry_submission,
        submit_submission,
        test_connection,
    )
    from apps.core.models import EtimsSubmission

    settings = _settings()
    if request.method == "POST" and request.POST.get("action") == "retry":
        submission = get_object_or_404(
            EtimsSubmission, pk=request.POST.get("submission_id")
        )
        if submission.status == "submitted":
            messages.info(request, "That receipt is already accepted by KRA.")
            return redirect("/settings/etims")
        retry_submission(submission)
        status = submit_submission(submission.id)
        submission.refresh_from_db()
        if status == "submitted":
            messages.success(
                request,
                f"{submission.document_number} submitted. KRA receipt "
                f"{submission.kra_receipt_number or 'issued'}.",
            )
        elif status == "pending":
            messages.warning(
                request,
                f"{submission.document_number} is queued until the eTIMS credentials are complete.",
            )
        else:
            messages.error(
                request,
                f"{submission.document_number} could not be sent to KRA. "
                "Review the error in the transmission queue.",
            )
        return redirect("/settings/etims")

    if request.method == "POST":
        form = EtimsForm(request.POST, initial_settings=settings)
        if form.is_valid():
            form.save()
            if request.POST.get("action") == "test":
                reset_token_cache()
                ok, message = test_connection()
                (messages.success if ok else messages.error)(request, message)
            else:
                messages.success(request, "eTIMS settings saved.")
            return redirect(request.path)
        messages.error(request, "Please correct the highlighted fields.")
    else:
        form = EtimsForm(initial_settings=settings)

    config = get_config()
    submissions = list(
        EtimsSubmission.objects.select_related("pos_sale").order_by("-created_at", "-id")[:12]
    )
    stats = {
        "pending": EtimsSubmission.objects.filter(status="pending").count(),
        "processing": EtimsSubmission.objects.filter(status="processing").count(),
        "submitted": EtimsSubmission.objects.filter(status="submitted").count(),
        "failed": EtimsSubmission.objects.filter(status="failed").count(),
        "rejected": EtimsSubmission.objects.filter(status="rejected").count(),
        "cancelled": EtimsSubmission.objects.filter(status="cancelled").count(),
    }
    return render(
        request,
        "settings/etims.html",
        {
            "page_title": "eTIMS Settings - Velldot ERP",
            "form": form,
            "settings": settings,
            "current_url": "settings/etims",
            "config": config,
            "submissions": submissions,
            "stats": stats,
            "device_ready": bool(config.cmc_key),
        },
    )


@login_required
@admin_required
@licensed_module_required("SORA_POS")
def pos_settings(request):
    from apps.pos.accounting import DEFAULT_MAPPING, mapping_context, validate_mapping
    from apps.pos.models import PosPaymentMethod
    from apps.pos.services import sync_payment_methods

    sync_payment_methods()
    settings = _settings()
    accounts_context = mapping_context()
    missing_accounts = validate_mapping(accounts_context["mapping"])
    policy_form = PosSettingsForm(initial_settings=settings)
    method_form = PosPaymentMethodForm(
        is_new=True, initial={"enabled": True, "sort_order": 10}
    )

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "policy":
            policy_form = PosSettingsForm(request.POST, initial_settings=settings)
            if policy_form.is_valid():
                proposed_mapping = {
                    key: policy_form.cleaned_data.get(f"pos_{key}_account")
                    or default
                    for key, default in DEFAULT_MAPPING.items()
                }
                mapping_errors = validate_mapping(proposed_mapping)
                if mapping_errors:
                    missing_accounts = mapping_errors
                    messages.error(
                        request,
                        "POS accounting mappings need attention: "
                        + "; ".join(mapping_errors)
                        + ".",
                    )
                else:
                    policy_form.save()
                    messages.success(request, "POS policy saved.")
                    return redirect("/settings/pos")
            else:
                messages.error(request, "Please correct the POS policy fields.")
        elif action == "method":
            instance = None
            method_id = request.POST.get("method_id")
            if method_id:
                instance = get_object_or_404(PosPaymentMethod, pk=method_id)
            method_form = PosPaymentMethodForm(
                request.POST, instance=instance, is_new=instance is None
            )
            if method_form.is_valid():
                method = method_form.save(commit=False)
                if (
                    method.pk
                    and not method.enabled
                    and not PosPaymentMethod.objects.filter(enabled=True)
                    .exclude(pk=method.pk)
                    .exists()
                ):
                    messages.error(request, "Keep at least one tender enabled.")
                else:
                    method.save()
                    messages.success(request, f"Tender {method.label} saved.")
                    return redirect("/settings/pos")
            else:
                details = [
                    str(error)
                    for errors in method_form.errors.values()
                    for error in errors
                ]
                messages.error(
                    request,
                    "Please correct the tender details"
                    + (": " + " ".join(details) if details else "."),
                )
        elif action == "seed":
            created = 0
            from apps.pos.models import DEFAULT_PAYMENT_METHODS

            for spec in DEFAULT_PAYMENT_METHODS:
                _, was_created = PosPaymentMethod.objects.get_or_create(
                    code=spec["code"], defaults=spec
                )
                created += int(was_created)
            messages.success(
                request,
                f"{created} default tender(s) restored."
                if created
                else "All default tenders are already present.",
            )
            return redirect("/settings/pos")

    methods = list(PosPaymentMethod.objects.order_by("sort_order", "id"))
    return render(
        request,
        "settings/pos.html",
        {
            "page_title": "POS Settings - Velldot ERP",
            "policy_form": policy_form,
            "method_form": method_form,
            "methods": methods,
            "accounts": accounts_context["accounts"],
            "mapping": accounts_context["mapping"],
            "missing_accounts": missing_accounts,
            "current_url": "settings/pos",
        },
    )


@login_required
@admin_required
@licensed_module_required("SORA_ASSET_MANAGEMENT")
def agent_settings(request):
    from apps.assets import agent_services
    from apps.assets.models import AssetAgent, AssetSoftware

    settings_values = _settings()
    form = AgentPolicyForm(initial_settings=settings_values)
    if request.method == "POST":
        form = AgentPolicyForm(request.POST, initial_settings=settings_values)
        if form.is_valid():
            form.save()
            messages.success(request, "Endpoint agent policy saved.")
            return redirect("/settings/agents")
        messages.error(request, "Please correct the agent policy fields.")

    return render(
        request,
        "settings/agents.html",
        {
            "page_title": "Endpoint Agent Settings - Velldot ERP",
            "form": form,
            "policy": agent_services.agent_policy(),
            "server_url": request.build_absolute_uri("/").rstrip("/"),
            "agent_count": AssetAgent.objects.count(),
            "software_count": AssetSoftware.objects.values("name").distinct().count(),
            "current_url": "settings/agents",
        },
    )


@login_required
@admin_required
def openai_settings(request):
    def test(values):
        if not values.get("openai_enabled"):
            return False, "Enable the AI assistant before testing."
        key = decrypt_secret(values.get("openai_api_key") or "")
        if not key:
            return False, "Add an OpenAI API key."
        return True, "Credentials are present. External API calls require network access."

    return _integration_view(
        request,
        OpenAiForm,
        "AI Assistant Settings",
        "settings/openai.html",
        test,
        "AI assistant settings saved.",
    )


@login_required
@admin_required
@licensed_module_required("SORA_HR")
def zoho(request):
    def test(values):
        if not values.get("zoho_presence_enabled"):
            return False, "Enable Zoho presence before testing."
        if not values.get("zoho_client_id") or not decrypt_secret(
            values.get("zoho_client_secret") or ""
        ):
            return False, "Client ID and client secret are required."
        return True, "Zoho credentials are present. Full presence sync requires a refresh token."

    return _integration_view(
        request,
        ZohoForm,
        "Zoho Presence Settings",
        "settings/zoho.html",
        test,
        "Zoho settings saved.",
    )


@login_required
@admin_required
def sso(request):
    providers = list(SsoSetting.objects.order_by("provider"))
    if request.method == "POST":
        if request.POST.get("action") == "add":
            provider = (request.POST.get("new_provider") or "").strip().lower()
            if not provider.replace("-", "").replace("_", "").isalnum():
                messages.error(request, "Use a simple provider name.")
            elif SsoSetting.objects.filter(provider=provider).exists():
                messages.error(request, "That provider already exists.")
            else:
                SsoSetting.objects.create(
                    provider=provider,
                    enabled=0,
                    redirect_uri=f"/auth/{provider}/callback",
                )
                messages.success(request, f"Provider {provider} added.")
            return redirect("/settings/sso")

        for provider in providers:
            name = provider.provider
            provider.enabled = 1 if request.POST.get(f"enabled_{name}") else 0
            provider.client_id = request.POST.get(f"client_id_{name}") or ""
            secret = (request.POST.get(f"client_secret_{name}") or "").strip()
            if secret:
                provider.client_secret = secret
            provider.redirect_uri = request.POST.get(f"redirect_uri_{name}") or ""
            provider.save()
        if request.POST.get("action") == "test":
            ready = [
                provider.provider
                for provider in providers
                if provider.enabled
                and provider.client_id
                and provider.client_secret_plain
            ]
            if ready:
                messages.success(
                    request,
                    "Configured provider(s): " + ", ".join(ready) + ". OAuth sign-in is not enabled in this build.",
                )
            else:
                messages.error(request, "No enabled provider has a client ID and secret.")
        else:
            messages.success(request, "SSO settings saved.")
        return redirect("/settings/sso")

    return render(
        request,
        "settings/sso.html",
        {
            "page_title": "Single Sign-On - Velldot ERP",
            "providers": providers,
            "current_url": "settings/sso",
        },
    )


def _database_info():
    info = {
        "vendor": connection.vendor,
        "name": str(connection.settings_dict.get("NAME") or ""),
        "version": "",
        "tables": 0,
        "size": "",
    }
    try:
        info["tables"] = len(connection.introspection.table_names())
        with connection.cursor() as cursor:
            if connection.vendor == "postgresql":
                cursor.execute("SELECT version()")
                info["version"] = cursor.fetchone()[0].split(",")[0]
                cursor.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
                info["size"] = cursor.fetchone()[0]
            elif connection.vendor == "sqlite":
                cursor.execute("SELECT sqlite_version()")
                info["version"] = "SQLite " + cursor.fetchone()[0]
    except Exception:
        pass
    return info


@login_required
@admin_required
@platform_console_only
def system(request):
    permissions = get_access(request.user)
    module_rows = [
        ("Human Resources", "/hr/dashboard", permissions.has_module("hr")),
        ("Sales", "/sales/dashboard", permissions.has_module("sales")),
        ("CRM", "/crm/dashboard", permissions.has_module("crm")),
        ("Invoices", "/invoices/dashboard", permissions.has_module("accounts") or permissions.has_module("sales")),
        ("Accounts", "/accounts/dashboard", permissions.has_module("accounts")),
        ("Inventory", "/inventory/dashboard", permissions.has_module("inventory")),
        ("Purchasing", "/purchasing/dashboard", permissions.has_module("purchasing")),
        ("Settings", "/settings", permissions.has_module("settings")),
    ]
    counts = {
        "users": User.objects.count(),
        "active_users": User.objects.filter(status="active").count(),
        "roles": Role.objects.all_tenants().count(),
        "permissions": Permission.objects.count(),
        "clients": Client.objects.filter(deleted_at__isnull=True).count(),
        "invoices": Invoice.objects.count(),
        "employees": Employee.objects.filter(status="active").count(),
        "audit_entries": AuditLog.objects.count(),
    }
    recent_audit = list(AuditLog.objects.order_by("-created_at")[:10])
    user_names = dict(User.objects.values_list("id", "email"))
    for row in recent_audit:
        row.user_email = user_names.get(row.user_id, f"User #{row.user_id}")
    return render(
        request,
        "settings/system.html",
        {
            "page_title": "System Information - Velldot ERP",
            "database": _database_info(),
            "counts": counts,
            "modules": module_rows,
            "recent_audit": recent_audit,
            "versions": {
                "django": get_version(),
                "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
                "app": _settings().get("app_version", "1.0.0"),
            },
            "debug": django_settings.DEBUG,
            "timezone": os.environ.get("TIME_ZONE", "Africa/Nairobi"),
            "now": timezone.localtime(),
            "current_url": "settings/system",
        },
    )
