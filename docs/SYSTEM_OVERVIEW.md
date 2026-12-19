# Velldot ERP — System Overview

This document describes the current Velldot ERP application as implemented in
this repository. It distinguishes application behavior from deployment-owned
configuration and identifies current limitations.

## 1. Product summary

Velldot ERP is a multi-tenant, modular Django application for organizations that
need sales, CRM, finance, purchasing, inventory, HR, project management,
helpdesk, asset management, POS and electronic signature operations.

The system is not a collection of independent databases per organization.
It uses one PostgreSQL database with tenant-scoped application rows. A tenant
represents one organization/workspace. A global login can belong to more than
one tenant through `TenantMembership`.

The application is designed for:

- A platform administrator who manages tenants, plans, modules and settings.
- A tenant owner/admin who manages organization users and workspace settings.
- Tenant users who perform business workflows according to role and licence.
- Public trial signup and organization registration.
- Signed, database-backed licence activation.
- Windows Server deployment behind a reverse proxy or Cloudflare Tunnel.

## 2. Main architecture

### Runtime

| Layer | Current implementation |
| --- | --- |
| Web framework | Django 6.1 |
| Runtime | Python 3.14 |
| Database | PostgreSQL 19 in the current server deployment |
| Database driver | psycopg 3 |
| Application server | Waitress for Windows |
| Static files | WhiteNoise plus `collectstatic` |
| Frontend | Django templates, vanilla JavaScript, CSS, Font Awesome |
| Authentication | Django custom `User` model, email login |
| Session storage | Database-backed Django sessions |
| Production proxy | Cloudflare Tunnel or reverse proxy |

The current application source is in:

- `config/` — settings, root URL routing, WSGI/ASGI
- `apps/` — Django applications and business logic
- `templates/` — Django HTML templates
- `static/` — source CSS, JavaScript and brand assets
- `staticfiles/` — collected production static assets
- `scripts/` — setup, migration, validation and packaging
- `installer/` — Windows installer/service metadata
- `docs/` — deployment and operational documentation

### Request flow

```text
Browser
  -> HTTPS reverse proxy/Tunnel
  -> Waitress/WSGI
  -> Django middleware
  -> host validation
  -> session/authentication
  -> tenant/membership resolution
  -> licence/trial gate
  -> module route gate
  -> RBAC/submodule permission check
  -> tenant-scoped ORM query
  -> template/render response
```

The root URL configuration mounts the SaaS portal and every business module:

- `/` and public pages
- `/login`, `/logout`, `/signup`
- `/license/activate`
- `/dashboard`
- `/sales/`, `/crm/`
- `/invoices/`, `/accounts/`
- `/inventory/`, `/purchasing/`
- `/hr/`
- `/settings/`
- `/admin/`
- `/projects/`
- `/helpdesk/`
- `/assets/`
- `/pos/`
- `/signatures/`
- `/cloud/`
- `/api/assets/agent/`
- `/uploads/<path>`

## 3. Tenant model

### Tenant/workspace

A `Tenant` represents one organization/workspace. Its database fields include:

- Company and brand name
- Admin email and phone
- Currency and timezone
- Primary brand color and logo
- Trial and subscription dates
- Status and lock reason
- Maximum users
- Plan and billing cycle
- Demo flag and notes

Tenant records are stored in `saas_tenants`.

### Membership

`TenantMembership` joins a global `User` to a `Tenant`.

Membership roles are:

- `owner`
- `admin`
- `manager`
- `member`

Membership status is `active`, `invited` or `disabled`.

The request middleware resolves the tenant from:

1. The session-selected tenant.
2. A verified custom tenant domain.
3. The user's default active membership.

The selected tenant is placed in request context and in a tenant context variable.

### Shared-schema isolation

Business records use `TenantScopedModel`. It adds a `tenant` foreign key and a
tenant-aware manager.

The manager:

- Filters reads by the active tenant.
- Assigns the active tenant to new rows.
- Rejects writes for another tenant.
- Requires a tenant context for tenant-owned writes.
- Offers explicit all-tenants context for platform maintenance.

This is application-level isolation. PostgreSQL Row-Level Security is not
currently enabled. Direct SQL, migrations or maintenance scripts can bypass
application isolation unless they deliberately use the tenant context.

The system is therefore a shared database/shared schema design, not a
database-per-tenant design.

## 4. Authentication

The custom `User` model uses email as the login field.

Authentication provides:

- Email/password login.
- Django password hashing.
- Database-backed sessions.
- Login attempt rate limiting and lockout.
- Optional MFA enrollment and verification.
- Generic SMTP outbound sender identities.
- Generic IMAP or POP3 inbound mailbox verification.
- POP3 mailbox polling for helpdesk tickets.
- Idle-session timeout.
- Password reset.
- Platform administrator status.
- Tenant membership and role resolution.

The superadmin is a platform administrator, not merely a tenant owner.
Platform administrators can reach `/cloud/` and provision tenants.

The system does not store the superadmin password in plaintext. Django stores
the password as a password hash. Operational secrets such as database passwords
are kept in `.env`/external configuration and should not be committed.

## 5. Authorization and RBAC

Authorization is resolved in `apps.core.permissions`.

Permission sources include:

- Platform administrator status.
- Tenant membership role.
- Legacy primary user role.
- Workspace role assignments.
- Per-user permissions.
- Module-specific role assignments.
- Fine-grained permission records.

The access resolver caches an `Access` object for the request.

Typical module actions are:

- `view`
- `create`
- `edit`
- `delete`
- `approve`
- `export`
- `manage`

The middleware and decorators enforce:

- Login.
- Module licensing.
- Tenant membership.
- Module route access.
- Submodule actions.
- Platform administrator access.

The settings module also restricts role/permission management to licensed
modules. A tenant cannot assign permissions to modules it has not licensed.

## 6. Modules and functionality

### Core

- Login, logout and password reset.
- Dashboard.
- Presence/attendance API.
- Security/MFA settings.
- Request audit.
- User and tenant context.
- Shared services, document sequence helpers and UI helpers.

### Sales & CRM

- Quotes and quote items.
- Sales pipeline.
- Follow-up records and messages.
- Clients and vendors.
- Sales reports.

### Invoices

- Invoice register and detail.
- Invoice items and payments.
- Invoice status and overdue information.
- Printable invoice view.

### Accounts/Finance

- Chart of accounts.
- Journal entries and lines.
- Ledger and trial balance.
- Bank accounts and statements.
- Expenses and recurring journals.
- Tax, budgets and cash-flow records.

### Inventory

- Products and product categories.
- Warehouses.
- Stock layers and movements.
- Stock adjustments and transfers.

### Purchasing

- Purchase orders.
- Purchase order items.
- Goods receipts.
- Supplier bills and payments.
- Requests for quotation.

### HR

- Employees and departments.
- Positions.
- Leave requests/balances/transactions.
- Attendance.
- Payroll periods and items.
- Performance reviews/tasks/KPIs.
- Recruitment, interviews and onboarding.
- Training, recognition and succession.
- Wellness.

### Project Management

- Project portfolio.
- Tasks and project teams.
- Budget, expense and time entries.
- Project comments and audit trail.
- MOM/approvals.
- Gantt/tender views.
- Handover and SLA.
- Project dashboards and reports.

### Helpdesk

- Ticket triage by impact/urgency.
- Priority/SLA calculation.
- Support teams and team membership.
- Round-robin assignment.
- Routing rules.
- Client status and survey pages.
- Ticket events and audit trail.

### Asset Management

- Asset lifecycle.
- Categories and depreciation.
- Agent enrollment.
- Asset discovery agent packages.
- QR check-in/check-out.
- Repair history.

### POS

- Sales terminal.
- Payment methods.
- Cashier/operator sessions.
- Cash shifts and reports.
- Refunds and idempotency keys.
- Inventory/ledger synchronization.

### Signatures

- Email signature templates.
- Public employee signature cards.
- QR codes.
- Google/Apple Wallet pass support.
- Signature integrations and deployment.

### SaaS Control Plane

- Tenant creation and status.
- Plan and module catalogue.
- Trial and subscription dates.
- Tenant domains.
- Billing/payments.
- Platform settings.
- Public pricing/signup/contact.
- Tenant audit logs.
- Impersonation for support.
- Tenant licence issuance/download.

## 7. Licence model

The licence system is database-backed and signed.

### Licence states

- `pending` — issued but not activated.
- `active` — valid and currently usable.
- `expired` — validity date passed.
- `suspended` — deliberately blocked.
- `revoked` — deliberately invalidated.

### Licence fields

A licence contains:

- A UUID licence identifier.
- Organization name and exact organization email.
- Tenant slug.
- Exact module codes.
- Maximum users.
- Valid-from and valid-until dates.
- HMAC-SHA256 signature.
- Encrypted signing secret.
- Activation timestamp.
- Issuer and audit trail.

### Activation paths

1. An administrator uploads a signed JSON licence on `/license/activate`.
2. A pending database licence activates on the organization's first matching
   login.
3. Cloud Control issues a licence and downloads it for deployment.

Activation verifies:

- JSON format.
- HMAC signature.
- Organisation email.
- Licence identifier.
- Validity dates.
- Tenant binding.

An active licence is not enough by itself. The tenant must also have module
entitlements matching the licence manifest.

### Trial behavior

Public signup creates a tenant and owner account.

- The tenant is initially `trial`.
- The organization selects modules.
- Selected modules are granted with `source="trial"`.
- The tenant can access selected modules during the trial.
- No commercial licence file is required during the trial.
- The licence page appears only after trial expiry or when a non-trial tenant
  lacks an active licence.

After a trial expires, the tenant is locked and redirected to
`/license/activate`. Billing and licence activation routes remain accessible.

## 8. Database-owned configuration

The following should be authoritative in PostgreSQL:

| Configuration | Database location |
| --- | --- |
| Tenant/company profile | `saas_tenants` |
| Tenant membership | `saas_tenant_memberships` |
| Module catalogue | `saas_modules` |
| Plan catalogue/prices | `saas_plans` |
| Tenant module entitlements | `saas_tenant_modules` |
| Tenant licence | `saas_tenant_licenses` |
| Platform settings | `saas_platform_settings` |
| Tenant branding/color/logo | `saas_tenants` |
| Billing and payments | `saas_tenant_payments` |
| Domains | `saas_tenant_domains` |
| Company settings | `company_settings` |
| RBAC roles/permissions | `roles`, `permissions`, role/user assignment tables |

The database migration seed data creates the initial module catalogue, plan
catalogue and platform settings. Those seed rows are bootstrap values, not
deployment-specific source code.

### Environment-owned deployment configuration

Environment/configuration files should contain only infrastructure:

- `DATABASE_URL`
- Django secret key
- Encryption key
- Allowed hosts
- CSRF trusted origins
- Public HTTPS origin
- Static root
- SMTP and gateway credentials
- Proxy trust flag

Organization names, module lists, prices, tenant colors, seat counts and
licence entitlements should not be hardcoded into deployment scripts.

## 9. Hardcoded values and fallback behavior

Code may contain behavior constants, but deployment-specific values should not.

Current code still contains fallback values:

- Default currency `KES`.
- Trial length `30` days.
- Default brand `#126EF5`.
- Default timezone `Africa/Nairobi`.
- Default email sender `noreply@localhost`.
- Default SMTP host `smtp.gmail.com`.
- Default public page copy and platform settings.
- Module catalogue and plan seed definitions.

These fallbacks are useful for a clean first installation. They are not
per-deployment organization data. The database must override them after
bootstrap.

The current source still contains internal compatibility identifiers such as
`SORA_*` module codes and `SORA_*` environment names. These are code identifiers
and route compatibility names, not customer-facing branding.

### What should remain in code

- Route prefixes.
- Permission/action names.
- Module codes.
- Validation rules.
- Workflow state machines.
- Security policies.
- Database schema/migration behavior.
- Fallback values used only when the database is empty.

### What should be in database/configuration

- Organization name and email.
- Tenant-specific module list.
- Licence validity and seat count.
- Plan prices and included modules.
- Brand logo/color.
- Public hostname.
- SMTP/gateway credentials.
- Billing instructions.
- Trial length and grace period.
- Support/sales email addresses.
- Tenant status and subscription dates.

## 10. Data model and database limitations

The original legacy schema used integer IDs and many non-FK integer references.
The current system retains those legacy tables and many legacy field types.

Current limitations:

- Many older business tables do not have database foreign keys.
- Several relationships are enforced only by Django forms/services.
- A database-level constraint can be bypassed through direct SQL.
- Tenant isolation is application-level, not PostgreSQL Row-Level Security.
- A platform maintenance script must explicitly opt in to all tenants.
- Document numbering uses a maximum scan and can collide under concurrency.
- Some legacy tables have no tenant field and are global.
- Some models have nullable legacy fields and no database check constraints.

The migration system uses tenant-aware backfill migrations for legacy rows.
The migration that assigns legacy rows requires an explicit tenant slug so it
doesn't guess an organization.

## 11. Business workflow behavior

### Sales/CRM

- Create and manage clients/vendors.
- Create quotes and quote items.
- Track pipeline, follow-up and quote messages.
- Produce reports.

### Invoices

- Create invoices and line items.
- Record payments.
- Track paid, partial, overdue and cancelled status.
- Print/export invoice documents.

### Accounting

- Journal entries and account ledgers.
- Trial balance.
- Bank accounts/statements.
- Expenses and recurring journals.
- Fiscal periods and tax rules.

### Inventory and purchasing

- Product/category/warehouse management.
- Stock movements, adjustments and transfers.
- Purchase orders and goods receipts.
- Supplier bills and supplier payments.
- Request-for-quotation workflow.

### HR

- Employee profiles and departments.
- Leave and overtime.
- Attendance and payroll.
- Recruitment and interviews.
- Performance, goals and recognition.
- Training and succession.

### Projects

- Portfolio and task management.
- Project budget, expense and time.
- Approvals and MOM records.
- Gantt/tender, handover and SLA views.
- Project dashboards and reports.

### Helpdesk

- Ticket triage.
- Impact/urgency priority mapping.
- SLA countdown.
- Team routing and round-robin assignment.
- Client status/survey pages.

### POS

- Checkout and payment methods.
- Operator sessions and shifts.
- Refund idempotency.
- Accounting/inventory synchronization.

### Signatures

- Signature templates and employee signatures.
- Public signature cards.
- QR/wallet pass generation.
- Provider integration configuration.

### Mail settings

- Workspace SMTP settings remain available for fallback sending.
- Per-module sender identities support SMTP.
- An identity can use either IMAP or POP3 for inbound verification.
- POP3 uses encrypted credentials and UIDL cursor tracking.
- Helpdesk polling can ingest POP3 or IMAP mailbox messages.
- Provider-specific examples are informational; the server is not limited to
  Google or Microsoft.

## 12. Security

Implemented:

- Django CSRF protection.
- Secure session cookie configuration in production.
- HTTPS redirect and proxy-header support.
- HSTS configuration.
- Host allowlist.
- CSP, referrer, frame and content-type headers.
- Login lockout and audit attempts.
- MFA enforcement for configured administrators.
- Tenant membership checks.
- Route/module licence checks.
- Per-user and per-role authorization.
- Encrypted stored integration credentials.
- Private upload handling.
- Signed licence HMAC verification.
- Audit logging for licence activation.

Current limitations:

- No PostgreSQL Row-Level Security.
- POP3 helpdesk polling uses UIDL cursor state; POP3 servers that do not
  support UIDL cannot be used for incremental polling.
- No database-per-tenant isolation.
- No hardware machine fingerprint binding yet.
- No licence signing-key rotation UI.
- No signed installer/code-signing certificate yet.
- Public signup can be disabled by platform settings, but the operator must
  review public-registration policy before production.
- Django's development server is not the production server.
- A server administrator with database access can read/change tenant data.

## 13. Deployment

Current production-facing server components:

- PostgreSQL 19 on port `5432`.
- Waitress WSGI server on `127.0.0.1:8000`.
- Cloudflare Tunnel for public HTTPS.
- WhiteNoise for static files.
- WinSW/VelldotERP Windows service.

The application service should run as a restricted account, not as an
interactive administrator. PostgreSQL and Cloudflare remain separate services.

### Production environment

Environment values are loaded from:

1. `VELLDOT_CONFIG_DIR/.env`
2. Project `.env` as a fallback

The installer writes the external `.env` to `C:\ProgramData\VELLDOT\config`.
The application source directory should not contain deployment credentials.

### Static assets

`collectstatic` writes to `staticfiles`. WhiteNoise serves collected files.
The browser receives cache-busting `?v=<asset-version>` query strings.

### Backups

Back up:

- PostgreSQL database.
- `C:\ProgramData\VELLDOT\uploads`.
- External `.env`.
- Static asset/version manifest.
- Licence files.

Test restore into a new database before relying on backup.

## 14. Installer and closed distribution

The repository contains:

- `scripts/setup_wizard.py` — database/organization/activation wizard.
- `scripts/velldot_server.py` — frozen runtime entry point.
- `scripts/build_application_bundle.ps1` — PyInstaller build script.
- `installer/VelldotERP.xml` — WinSW service definition.
- `installer/VelldotSetup.iss` — Inno Setup installer definition.

The current closed-distribution model is:

1. Build a PyInstaller directory bundle for setup.
2. Build a PyInstaller directory bundle for the application runtime.
3. Use Inno Setup to create `VelldotERP-<version>-Setup.exe`.
4. The installer copies the runtime and setup UI.
5. Setup wizard writes external configuration and initializes database.
6. WinSW installs and starts the application service.

The installer should not contain:

- PostgreSQL data.
- The application `.env`.
- Customer uploads.
- SQLite database files.
- Git history.
- Test accounts or test passwords.
- Source checkout metadata.

PyInstaller does not make Python source impossible to reverse engineer. For
stronger protection:

- Code-sign all executables.
- Use Nuitka or a native launcher for critical modules.
- Encrypt configuration and licence secrets.
- Keep signing and licence issuance outside the customer installation.
- Restrict file ACLs for the application directory.
- Keep all tenant data in PostgreSQL.

## 15. Known limitations

- `SORA_*` module codes are legacy compatibility identifiers.
- Public signup currently requires module selection and trial module grants.
- A signed licence is a software entitlement, not a cryptographic guarantee
  against a server administrator who controls PostgreSQL.
- The application is not a database-per-tenant solution.
- Direct database access can bypass application tenant filters.
- No PostgreSQL RLS policy is installed.
- Some legacy models have no foreign keys or tenant field.
- Some modules are placeholder or integration-only:
  - External eTIMS calls may require credentials and live provider setup.
  - Some OpenAI/Zoho/SSO pages store/validate configuration rather than
    performing full production integrations.
  - Email delivery requires SMTP configuration.
- The current setup wizard is not yet an Inno Setup executable.
- The installer needs final code signing, ACL hardening and an
  upgrade/uninstall test on a clean Windows Server VM.
- The current service wrapper is WinSW, but it must be tested as a
  non-interactive Windows service account.
- Database migrations may require a maintenance window.
- `MAX()`-based legacy document numbering can collide under concurrency.
- No formal data-retention policy is enforced for every audit table.
- A single application process is not a high-availability cluster.

## 16. Operational acceptance checklist

Before production release:

- [ ] Restore a database backup to a clean PostgreSQL instance.
- [ ] Run `manage.py migrate --plan`.
- [ ] Run `manage.py check --deploy`.
- [ ] Run focused tenant/licence/RBAC tests.
- [ ] Test public signup and selected trial modules.
- [ ] Test licence upload, expiry and revocation.
- [ ] Test user isolation for two organizations.
- [ ] Test superadmin cross-tenant access.
- [ ] Test direct module route denial for unlicensed modules.
- [ ] Test static CSS/JS and private uploads.
- [ ] Test PostgreSQL backup and restore.
- [ ] Test Windows service restart and automatic recovery.
- [ ] Test installer on a clean Windows Server VM.
- [ ] Test upgrade from previous version.
- [ ] Test uninstall without deleting customer data.
- [ ] Verify code signature and installer checksum.
- [ ] Verify HTTPS, HSTS and trusted proxy headers.
- [ ] Verify no `.env`, database dump or private uploads are in the installer.
