# Velldot ERP (Django + PostgreSQL)

Python/Django port of the legacy PHP SORA ERP in `C:\xampp1\htdocs\SORA`. The port keeps the legacy data model (155 models, original table names) and rebuilds the UI, access control and workflows in Django.

## Stack

| Layer | Choice |
| --- | --- |
| Framework | Django 6.1 |
| Runtime | Python 3.14 |
| Database | PostgreSQL 18 (dedicated cluster on port **5433**) |
| DB driver | psycopg 3 |
| Frontend | Django templates, vanilla JS, Font Awesome |

## Run the app

Double-click `start-sora.cmd` in this folder. It starts PostgreSQL (if needed) and the Django server, then opens the login page.

Manual start:

```bat
cd sora-erp-python
..\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Open <http://127.0.0.1:8000/login>.

### Initial administrator

Migrations seed the catalogue and platform defaults only. They do not create a
workspace, user, membership, module licence or platform administrator.

For a fresh database, run migrations and then create the first workspace owner
explicitly. Supply the password through an environment variable managed outside
source control; the command never prints it.

```bat
..\.venv\Scripts\python.exe manage.py migrate
set VELLDOT_BOOTSTRAP_PASSWORD=<use-a-secret-manager-or-local-secure-value>
..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Example Ltd" --slug example --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --module SORA_SALES_CRM
..\.venv\Scripts\python.exe manage.py seed_data --tenant example
```

Repeat `--module` for each licensed module. No modules are granted when the
option is omitted. Workspace owners are not platform administrators unless
`--platform-admin` is explicitly supplied. Use `createsuperuser` when a separate
cross-workspace operator account is required.

For an upgrade that still has unscoped legacy business rows, create the owner
workspace before the ownership backfill, then select it explicitly:

```bat
..\.venv\Scripts\python.exe manage.py migrate saas 0001
..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Example Ltd" --slug example --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD
set VELLDOT_LEGACY_TENANT_SLUG=example
..\.venv\Scripts\python.exe manage.py migrate
```

The backfill refuses to guess a workspace. Existing installations that already
ran the older migration should review their current workspace ownership rather
than rerunning or deleting data automatically.

### Isolated demo data

Demo seeding is opt-in and requires an explicitly selected workspace marked as
a demo. It is allowed in `DEBUG`; outside `DEBUG`, set
`VELLDOT_ALLOW_DEMO_DATA=1` only for an isolated staging database.

```bat
..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Demo" --slug local-demo --email demo-owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --demo-workspace
..\.venv\Scripts\python.exe manage.py seed_data --tenant local-demo --demo
```

New demo users receive random one-time passwords printed by the seeder. Existing
account passwords are never reset. Do not use demo seeders on production data.

## Modules

| Module | URL prefix | Highlights |
| --- | --- | --- |
| Core | `/` | Login, dashboard, presence/attendance API, RBAC |
| Sales | `/sales/` | Quotes, pipeline, reports |
| CRM | `/crm/` | Clients, vendors |
| Invoices | `/invoices/` | Invoice list, view, payments |
| Accounts | `/accounts/` | Chart of accounts, journals, ledger, trial balance |
| Inventory | `/inventory/` | Products, categories, stock movements |
| Purchasing | `/purchasing/` | Purchase orders, goods receipts, supplier bills |
| Helpdesk | `/helpdesk/` | ITSM team queues, impact/urgency triage, priority SLAs, routing, client updates and surveys |
| HR | `/hr/` | Employees, leave, attendance, payroll, performance, recruitment |
| Settings | `/settings/` | Company, users, roles, multi-role manager, email, integrations, system info |
| Admin console | `/admin/` | System-wide overview, audit trail, module counts |

Helpdesk calculates a ticket's default priority from its impact and urgency:

| Impact \ Urgency | High | Medium | Low |
| --- | --- | --- | --- |
| High | Critical | High | Medium |
| Medium | High | Medium | Low |
| Low | Medium | Low | Low |

Agents can explicitly override the calculated priority. Changing triage
recalculates the priority and SLA deadlines unless an override is supplied.
Helpdesk administrators can configure support teams and membership; team
assignment limits automatic round-robin assignment to active team members,
including mailbox routing rules.

## Common commands

Run from `sora-erp-python` with the virtualenv Python:

```bat
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py seed_data --tenant <workspace-slug>
..\.venv\Scripts\python.exe manage.py seed_settings
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py createsuperuser
..\.venv\Scripts\python.exe manage.py purge_security_logs --dry-run
```

`seed_settings` manages global defaults. Workspace settings and RBAC are
provisioned by `seed_data --tenant <workspace-slug>`. Demo-only seeders such as
`seed_hr`, `seed_pm`, `seed_pos`, `seed_assets` and `seed_helpdesk` also require
an explicit `--tenant` and the demo safety checks described above.

`purge_security_logs` removes login attempts and request audits older than the
`security_audit_retention_days` platform setting. Pass `--days N` to override the
retention window for a one-off run. Schedule it daily from cron or Task Scheduler.

Smoke tests mutate data and run only against an explicitly selected demo
workspace. Set the safety gate and credentials in the environment first; the
scripts do not contain default logins.

```bat
set PYTHONPATH=%CD%
set VELLDOT_ALLOW_SMOKE=1
set VELLDOT_SMOKE_TENANT=<demo-workspace-slug>
set VELLDOT_SMOKE_EMAIL=<demo-admin-email>
set VELLDOT_SMOKE_PASSWORD=<demo-admin-password>
..\.venv\Scripts\python.exe scripts\smoke_pages.py
..\.venv\Scripts\python.exe scripts\smoke_settings.py
..\.venv\Scripts\python.exe scripts\smoke_hr_actions.py
```

Scripts that need another existing role also require
`VELLDOT_SMOKE_<ROLE>_EMAIL` and `VELLDOT_SMOKE_<ROLE>_PASSWORD`, for example
`VELLDOT_SMOKE_SALES_EMAIL` and `VELLDOT_SMOKE_SALES_PASSWORD`.

## Project layout

```
sora-erp-python/
├─ config/                 # settings, root URLs, WSGI/ASGI
├─ apps/
│  ├─ core/                # models (155), auth, RBAC, dashboard, services
│  ├─ sales/ crm/ invoices/
│  ├─ accounts/ inventory/ purchasing/
│  ├─ hr/ settings_center/ admin_console/
├─ templates/              # base layout + per-module templates
├─ static/                 # CSS, JS, logos
├─ uploads/                # user uploads (served at /uploads/)
├─ scripts/                # smoke tests and codegen helpers
├─ docs/
├─ start-sora.cmd
└─ manage.py
```

## Documentation

- [docs/SYSTEM_AUDIT_REPORT.md](docs/SYSTEM_AUDIT_REPORT.md) — current audit,
  mail-server fixes, test results and production limitations
- [docs/SYSTEM_OVERVIEW.md](docs/SYSTEM_OVERVIEW.md) — detailed system behavior,
  module inventory, tenant isolation, licensing, security and limitations
- [docs/SETUP.md](docs/SETUP.md) — environment, database, seeding, troubleshooting
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — request flow, RBAC, module conventions
- [docs/DATABASE.md](docs/DATABASE.md) — schema strategy, integrity, indexing and migration advice
- [docs/CPANEL_DEPLOYMENT.md](docs/CPANEL_DEPLOYMENT.md) — clean release packaging and cPanel/Passenger staging runbook

## Known limitations

- Legacy schema is one-to-one: integer IDs, **no database foreign keys**, no DB-level referential integrity.
- Document numbers (`QUO-…`, `INV-…`) are generated with a `MAX()` scan. Concurrent requests can collide; see `docs/DATABASE.md` for the PostgreSQL sequence fix.
- eTIMS, OpenAI, Zoho and SSO pages store and validate configuration but do not make live external API calls in this build.
- Email supports SMTP save + test; transactional sending depends on configured templates and SMTP.
- The development server is for local use only. For production, use a WSGI
  server, `DEBUG=False`, unique secrets, HTTPS, and collected static files;
  see the cPanel/Passenger runbook for staging setup.

## Production checklist

- Set `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, `SORA_SECRET_ENCRYPTION_KEY`,
  and explicit `DJANGO_ALLOWED_HOSTS` in `.env`. Startup refuses to boot in
  production without the first two.
- Run `manage.py collectstatic` and serve `STATIC_ROOT` directly from a public
  static-files directory. Keep the application root and private uploads outside
  the public document root.
- Use a supported WSGI server such as cPanel Passenger. Set
  `TRUST_PROXY_HEADERS=1` only when the proxy overwrites `X-Forwarded-For` and
  `X-Forwarded-Proto`.
- Keep custom tenant domains disabled unless they are deliberately enabled and
  verified; never use a wildcard host allowlist for ordinary staging.
- Use a dedicated PostgreSQL role with least privilege; enable TLS and scheduled backups.
- Schedule `manage.py purge_security_logs` to enforce the audit retention policy.
- Require MFA for platform administrators under Cloud → Security, and review the
  request audit trail regularly.
- Create the initial workspace owner explicitly, grant only required modules,
  and keep demo workspaces/data out of production.
- For legacy data, set `VELLDOT_LEGACY_TENANT_SLUG` deliberately during the
  ownership backfill and verify the resulting workspace assignment.
