"""Workspace routes for Velldot Signatures."""

from django.urls import path

from apps.signatures import views

urlpatterns = [
    path("", views.dashboard, name="signatures_dashboard"),
    # Templates
    path("templates", views.template_list, name="signatures_templates"),
    path("templates/new", views.template_form, name="signatures_template_new"),
    path("templates/<int:pk>", views.template_form, name="signatures_template_edit"),
    path("templates/<int:pk>/status", views.template_toggle, name="signatures_template_status"),
    # Campaign banners
    path("banners", views.banner_list, name="signatures_banners"),
    path("banners/new", views.banner_form, name="signatures_banner_new"),
    path("banners/<int:pk>", views.banner_form, name="signatures_banner_edit"),
    path("banners/<int:pk>/status", views.banner_toggle, name="signatures_banner_status"),
    # People and cards
    path("employees", views.employee_list, name="signatures_employees"),
    path("employees/bulk", views.bulk_assign, name="signatures_bulk_assign"),
    path("employees/new", views.employee_form, name="signatures_employee_new"),
    path(
        "employees/new/<int:employee_id>",
        views.employee_form,
        name="signatures_employee_new_for",
    ),
    path("employees/<int:pk>", views.employee_detail, name="signatures_employee"),
    path("employees/<int:pk>/edit", views.employee_form, name="signatures_employee_edit"),
    path("employees/<int:pk>/deploy", views.employee_deploy, name="signatures_employee_deploy"),
    path(
        "employees/<int:pk>/manual",
        views.employee_mark_manual,
        name="signatures_employee_manual",
    ),
    path("employees/<int:pk>/toggle", views.employee_toggle, name="signatures_employee_toggle"),
    path("employees/<int:pk>/rotate", views.employee_rotate, name="signatures_employee_rotate"),
    path("employees/<int:pk>/queue", views.employee_queue, name="signatures_employee_queue"),
    path("employees/<int:pk>/vcard", views.employee_vcard, name="signatures_employee_vcard"),
    path("employees/<int:pk>/qr.svg", views.employee_qr, name="signatures_employee_qr"),
    # Delivery history and queue
    path("deployments", views.deployment_list, name="signatures_deployments"),
    path("deployments.csv", views.deployment_export, name="signatures_deployments_csv"),
    path("queue", views.sync_queue, name="signatures_queue"),
    path("queue/process", views.sync_queue_process, name="signatures_queue_process"),
    path("queue/<int:pk>/retry", views.sync_task_retry, name="signatures_queue_retry"),
    path("queue/<int:pk>/skip", views.sync_task_skip, name="signatures_queue_skip"),
    # Mailbox integrations
    path("integrations", views.integration_list, name="signatures_integrations"),
    path(
        "integrations/<str:provider>",
        views.integration_form,
        name="signatures_integration_edit",
    ),
    path(
        "integrations/<str:provider>/connect",
        views.integration_connect,
        name="signatures_integration_connect",
    ),
    path(
        "integrations/<str:provider>/callback",
        views.integration_callback,
        name="signatures_oauth_callback",
    ),
    path(
        "integrations/<str:provider>/test",
        views.integration_test,
        name="signatures_integration_test",
    ),
    path(
        "integrations/<str:provider>/disconnect",
        views.integration_disconnect,
        name="signatures_integration_disconnect",
    ),
    # Settings and wallet designs
    path("settings", views.settings_page, name="signatures_settings"),
    path("wallet", views.wallet_design_list, name="signatures_wallet_designs"),
    path("wallet/new", views.wallet_design_form, name="signatures_wallet_new"),
    path("wallet/<int:pk>", views.wallet_design_form, name="signatures_wallet_edit"),
]
