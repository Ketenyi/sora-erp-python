# Velldot Codebase Intelligence Report

- Generated: 2026-12-19T11:46:54.731996+00:00
- Project: `C:\Program Files\VELLDOT\sora-erp-python`
- Method: static source inspection; no code execution, database access or secret-file reading.

## 1. Repository overview

- **Source Files:** 605
- **Python Files:** 291
- **Classes:** 826
- **Functions:** 2531
- **Model Classes:** 351
- **Detected Url Patterns:** 575
- **Management Command Functions:** 76
- **Test Functions:** 155
- **Parse Errors:** 0
- **Skipped Large Files:** 0

## 2. Probable Django applications

- `apps/accounts`
- `apps/admin_console`
- `apps/assets`
- `apps/core`
- `apps/crm`
- `apps/helpdesk`
- `apps/hr`
- `apps/inventory`
- `apps/invoices`
- `apps/pos`
- `apps/project_management`
- `apps/purchasing`
- `apps/saas`
- `apps/sales`
- `apps/settings_center`
- `apps/signatures`

## 3. Product and feature-area evidence

> These are source-code clues, not proof that a feature is complete or operational.

### Ai Capabilities
- Evidence found in 51 file(s).
  - `README.md`
    - L182: `- eTIMS, OpenAI, Zoho and SSO pages store and validate configuration but do not make live external API calls in this build.`
  - `velldot_codebase_intelligence.py`
    - L73: `"ai_capabilities": ["openai", "llm", "embedding", "chatbot", "generative", "ai_"],`
  - `agent/sora_asset_agent.py`
    - L1765: `if not config.get("enrollment_token"):`
    - L1767: `config.pop("enrollment_token", None)`
    - L2049: `config.get("enrollment_token") or ""`
  - `docs/ARCHITECTURE.md`
    - L94: `embedding role strings.`
    - L173: `preserve the stored value (SMTP, eTIMS, OpenAI, Zoho, SSO).`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L237: `eTIMS, OpenAI, Zoho and SSO depending on feature setup.`
  - `docs/SYSTEM_OVERVIEW.md`
    - L162: `- Optional MFA enrollment and verification.`
    - L304: `- Agent enrollment.`
    - L714: `- Some OpenAI/Zoho/SSO pages store/validate configuration rather than`
  - `scripts/generate_models.py`
    - L57: `"document_ai_categories",`
    - L133: `"ai_anomaly_detection",`
    - L134: `"ai_transaction_categories",`
    - L258: `"document_ai_categories": "DocumentAiCategory",`
    - L330: `"ai_anomaly_detection": "AiAnomalyDetection",`
  - `scripts/smoke_asset_agent.py`
    - L27: `from apps.assets.agent_services import AgentAPIError, hash_agent_key, hash_enrollment_token`
    - L31: `AssetAgentEnrollmentToken,`
    - L92: `return agent_services.issue_enrollment_token(`
    - L111: `tokens_before = AssetAgentEnrollmentToken.objects.count()`
    - L117: `"/assets/agents/enrollment",`
  - `scripts/smoke_asset_agent_v2.py`
    - L38: `AssetAgentEnrollmentToken,`
    - L115: `return agent_services.issue_enrollment_token(`
    - L683: `check("windows package embeds token", config.get("enrollment_token") == raw_c)`
  - `scripts/smoke_settings.py`
    - L100: `"/settings/openai",`
  - `templates/assets/agents.html`
    - L17: `{% if can_manage %}<a href="/assets/agents/enrollment" class="btn btn-primary"><i class="fas fa-key"></i> Enrolment Tokens</a>{% endif %}`
    - L138: `{% if can_manage %}<a href="/assets/agents/enrollment">Issue an enrolment token to get started</a>{% endif %}`
  - `templates/assets/agent_detail.html`
    - L28: `{% if can_manage %}<a href="/assets/agents/enrollment" class="btn btn-secondary"><i class="fas fa-key"></i> Tokens</a>{% endif %}`

### Asset Management
- Evidence found in 119 file(s).
  - `README.md`
    - L122: ``seed_hr`, `seed_pm`, `seed_pos`, `seed_assets` and `seed_helpdesk` also require`
  - `velldot_codebase_intelligence.py`
    - L64: `"asset_management": ["asset", "depreciation", "maintenance", "disposal", "allocation"],`
  - `agent/sora_asset_agent.py`
    - L10: `python sora_asset_agent.py --config sora-agent.json --daemon`
    - L1878: `f"{server}/api/assets/agent/register",`
    - L1897: `f"{server}/api/assets/agent/refresh",`
    - L1942: `f"{server}/api/assets/agent/inventory",`
    - L1962: `f"{server}/api/assets/agent/heartbeat",`
  - `config/settings.py`
    - L86: `"apps.assets",`
    - L95: `"apps.core.middleware.StaticAssetVersionMiddleware",`
    - L218: `ASSET_VERSION = os.getenv("DJANGO_ASSET_VERSION", "").strip()`
    - L219: `if not ASSET_VERSION:`
    - L220: `asset_parts = []`
  - `config/urls.py`
    - L3: `from apps.assets import views as asset_views`
    - L8: `path("api/assets/agent/", include("apps.assets.api_urls")),`
    - L9: `path("onboard-device", asset_views.onboard_device, name="onboard_device"),`
    - L23: `path("assets/", include("apps.assets.urls")),`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L87: `Apply migrations once, during a planned maintenance window:`
    - L113: `4. Collect public assets into the configured public-only directory:`
    - L125: `the HTTPS login, static assets, and a private upload using separate`
  - `docs/DATABASE.md`
    - L168: ``invoice_payments` / payment allocations and consider a periodic consistency`
    - L264: `SET maintenance_work_mem to '256MB'`
    - L278: `the new `uploads/` layout and normalise `/assets/uploads/` → `/uploads/`.`
    - L312: `3. Add `paid_at` / payment allocations for correct revenue reporting.`
  - `docs/DATA_MIGRATION_REPORT.md`
    - L63: `application enforced. Platform maintenance must use an explicit`
  - `docs/EXECUTABLE_PACKAGING_PLAN.md`
    - L15: `- PyInstaller/Django paths for templates and static assets require explicit`
    - L25: `- `manage.py`, `config/`, `apps/`, `templates/` and collected static assets.`
    - L79: `Then sign in, open the dashboard, collect static assets, verify private uploads`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L99: `3. Django application files, templates and collected static assets.`
    - L147: `- Collect static assets.`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L15: `helpdesk, assets, POS, signatures and SaaS.`
    - L20: `- Static assets use `/static/`; private uploads use `/uploads/` through Django.`
  - `docs/SETUP.md`
    - L139: `| `seed_pm`, `seed_pos`, `seed_assets`, `seed_helpdesk` | Module-specific demo data for an explicit demo workspace | yes |`

### Audit And Compliance
- Evidence found in 97 file(s).
  - `README.md`
    - L91: `| Admin console | `/admin/` | System-wide overview, audit trail, module counts |`
    - L125: ``purge_security_logs` removes login attempts and request audits older than the`
    - L126: ``security_audit_retention_days` platform setting. Pass `--days N` to override the`
    - L127: `retention window for a one-off run. Schedule it daily from cron or Task Scheduler.`
    - L169: `- [docs/SYSTEM_AUDIT_REPORT.md](docs/SYSTEM_AUDIT_REPORT.md) — current audit,`
  - `velldot_codebase_intelligence.py`
    - L69: `"audit_and_compliance": ["audit", "activity_log", "event_log", "compliance", "retention"],`
    - L384: `md.append("## 11. Recommended next audit")`
  - `agent/sora_asset_agent.py`
    - L1843: `"snapshot_retention",`
  - `config/settings.py`
    - L105: `"apps.core.middleware.RequestAuditMiddleware",`
  - `docs/ARCHITECTURE.md`
    - L38: `| `apps.admin_console` | Administrator dashboard, system-wide counts, audit trail, redirects to management screens |`
    - L56: ``user_activity_log` and attendance clock in/out writes to `attendance`.`
    - L131: `- recent audit entries (`audit_log`) and newest users`
  - `docs/DATABASE.md`
    - L35: `| System | `company_settings`, `email_templates`, `sso_settings`, `audit_log`, `user_activity_log`, `api_keys`, `webhooks` |`
    - L222: `- hard delete master data and rely on FKs/audit.`
    - L225: `hard-deleted; use `cancelled`/`void` statuses and keep the audit trail.`
    - L229: ``audit_log` records `user_id`, `action`, `table_name`, `record_id`, `old_data`,`
    - L239: `- retain rows (e.g. 12–24 months) and partition `audit_log` by month when it grows.`
  - `docs/DATA_MIGRATION_REPORT.md`
    - L35: `| Tenant audit rows | 1 |`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L71: `- Tenant licences and audit logs.`
    - L155: `- Add a license-file upload audit on the public login/activation page.`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L3: `Audit date: 2026-12-17`
    - L7: `The audit covered the Django application, PostgreSQL configuration, tenant`
    - L12: `The audit used:`
  - `docs/SYSTEM_OVERVIEW.md`
    - L224: `- Request audit.`
    - L284: `- Project comments and audit trail.`
    - L298: `- Ticket events and audit trail.`
    - L335: `- Tenant audit logs.`
    - L364: `- Issuer and audit trail.`
  - `docs/TEST_RESULTS.md`
    - L8: `- Repository worktree: no tracked modifications at audit start`
    - L56: `set DATABASE_URL=sqlite:///C:\Users\ainnocent\AppData\Local\Temp\velldot-audit.sqlite3`
  - `scripts/generate_models.py`
    - L44: `"audit_log",`
    - L45: `"audit_details",`
    - L46: `"user_activity_log",`
    - L59: `"document_audit_log",`
    - L81: `"master_activity_log",`

### Authentication
- Evidence found in 122 file(s).
  - `README.md`
    - L17: `Double-click `start-sora.cmd` in this folder. It starts PostgreSQL (if needed) and the Django server, then opens the login page.`
    - L26: `Open <http://127.0.0.1:8000/login>.`
    - L81: `| Core | `/` | Login, dashboard, presence/attendance API, RBAC |`
    - L125: ``purge_security_logs` removes login attempts and request audits older than the`
    - L131: `scripts do not contain default logins.`
  - `velldot_codebase_intelligence.py`
    - L54: `"authentication": ["login", "logout", "authenticate", "authentication", "password_reset"],`
  - `agent/sora_asset_agent.py`
    - L1322: `if user and user not in {"root", "loginwindow", "_mbsetupuser"}:`
  - `config/settings.py`
    - L101: `"django.contrib.auth.middleware.AuthenticationMiddleware",`
    - L241: `LOGIN_URL = "/login"`
    - L242: `LOGIN_REDIRECT_URL = "/dashboard"`
    - L243: `LOGOUT_REDIRECT_URL = "/login"`
  - `docs/ARCHITECTURE.md`
    - L8: `├─ apps.core.urls          /, /login, /logout, /dashboard, /api/*`
    - L17: `Every authenticated page is rendered through `templates/base.html`. The`
    - L29: `| `apps.core` | 155 models (all legacy tables), custom `User`, RBAC, authentication, dashboard, presence/attendance API, shared services and UI helpers |`
    - L49: `- Login uses **email** as the username field (`USERNAME_FIELD = "email"`).`
    - L50: `- `login_view` redirects:`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L122: `document root. `/uploads/` must continue to reach Django's authenticated,`
    - L125: `the HTTPS login, static assets, and a private upload using separate`
  - `docs/DATABASE.md`
    - L276: `verifies `$2y$` hashes and re-hashes on next login.`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L9: `2. Pending licence: upload or first-login activation is required.`
    - L44: `- On the first login of the licensed organization's exact admin email, activate`
    - L52: `- The next authenticated workspace request requires licence activation.`
    - L155: `- Add a license-file upload audit on the public login/activation page.`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L16: `- Authentication uses Django's custom `apps.core.models.User`.`
  - `docs/SETUP.md`
    - L108: `"%PGBIN%\psql.exe" -h 127.0.0.1 -p 5433 -U postgres -c "CREATE ROLE Velldot LOGIN PASSWORD '<password>';"`
    - L130: `6. Start the server and sign in at <http://127.0.0.1:8000/login>.`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L8: `isolation, authentication, authorization, settings, mail configuration,`
    - L27: `Authenticated `GET /settings/` raised:`
    - L87: `- Authenticates with the configured credentials.`
    - L170: `- `https://velldot.overdott.com/login` → `200`.`
    - L171: `- `https://velldot.overdott.com/static/css/login.css` → `200`.`
  - `docs/SYSTEM_OVERVIEW.md`
    - L15: `represents one organization/workspace. A global login can belong to more than`
    - L40: `| Authentication | Django custom `User` model, email login |`
    - L63: `-> session/authentication`
    - L75: `- `/login`, `/logout`, `/signup``
    - L154: `The custom `User` model uses email as the login field.`

### Authorization And Roles
- Evidence found in 272 file(s).
  - `README.md`
    - L81: `| Core | `/` | Login, dashboard, presence/attendance API, RBAC |`
    - L90: `| Settings | `/settings/` | Company, users, roles, multi-role manager, email, integrations, system info |`
    - L120: ``seed_settings` manages global defaults. Workspace settings and RBAC are`
    - L144: `Scripts that need another existing role also require`
    - L145: ``VELLDOT_SMOKE_<ROLE>_EMAIL` and `VELLDOT_SMOKE_<ROLE>_PASSWORD`, for example`
  - `velldot_codebase_intelligence.py`
    - L55: `"authorization_and_roles": ["permission", "role", "group", "access_control", "rbac"],`
    - L87: `except (OSError, PermissionError):`
    - L157: `"route": match.group(1),`
    - L158: `"target": match.group(2).strip(),`
    - L379: `md.append("- The scanner cannot confirm runtime behaviour, permissions, data integrity, UI completeness or successful integrations.")`
  - `agent/sora_asset_agent.py`
    - L235: `process = match.group(1)`
    - L1304: `return safe_machine_id(match.group(1) if match else "")`
    - L1338: `"serial_number": _clean_serial(serial.group(1) if serial else ""),`
    - L1741: `except PermissionError:`
  - `docs/ARCHITECTURE.md`
    - L20: `- `access` — the resolved `Access` object (RBAC)`
    - L23: `- `user_name`, `user_role`, `theme`, `today``
    - L29: `| `apps.core` | 155 models (all legacy tables), custom `User`, RBAC, authentication, dashboard, presence/attendance API, shared services and UI helpers |`
    - L37: `| `apps.settings_center` | Company profile, users, roles/permissions, multi-role assignment, email/SMTP, email templates, integrations, system info |`
    - L60: ``apps.core.permissions.get_access(user)` resolves rights once per request and`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L130: `- Validate tenant isolation, workspace roles, MFA, billing callbacks,`
  - `docs/DATABASE.md`
    - L27: `| Identity & access | `users`, `roles`, `permissions`, `role_permissions`, `user_roles`, `user_module_roles`, `user_permissions` |`
    - L237: `- add PostgreSQL triggers on sensitive tables (`users`, `roles`, `invoices`,`
    - L297: `- Use a dedicated application role (`sora`) without `SUPERUSER`/`CREATEDB`.`
    - L298: `- Keep a separate migration/owner role; the runtime role needs only DML rights.`
  - `docs/DATA_MIGRATION_REPORT.md`
    - L22: `- Application role: `sora``
  - `docs/SETUP.md`
    - L17: `| App DB role | `sora` — password stored in `.env` |`
    - L105: `3. Create the application role and database:`
    - L108: `"%PGBIN%\psql.exe" -h 127.0.0.1 -p 5433 -U postgres -c "CREATE ROLE Velldot LOGIN PASSWORD '<password>';"`
    - L136: `| `seed_data --tenant <slug>` | Workspace settings and tenant RBAC; `--demo` adds sample users and business data only to a demo workspace | yes |`
    - L164: `Secondary-role checks use `VELLDOT_SMOKE_<ROLE>_EMAIL` and`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L18: `- Focused settings, POP3, tenant-isolation and RBAC tests.`
    - L112: `The PostgreSQL database is `sora_erp`, role `sora`, server `127.0.0.1:5432`.`
    - L144: `The suite includes tenant isolation, RBAC, workflow, encryption and migration`
    - L195: `- RBAC roles and permissions.`
    - L200: `- Permission/action names.`
  - `docs/SYSTEM_OVERVIEW.md`
    - L22: `- Tenant users who perform business workflows according to role and licence.`
    - L67: `-> RBAC/submodule permission check`
    - L115: `Membership roles are:`
    - L169: `- Tenant membership and role resolution.`
    - L180: `Authorization is resolved in `apps.core.permissions`.`
  - `docs/TEST_RESULTS.md`
    - L105: `19 focused licence, RBAC and tenant-isolation tests passed, including:`
    - L110: `- Tenant-scoped RBAC.`
    - L111: `- Tenant membership and RBAC migration isolation.`
  - `docs/WINDOWS_SERVER_DEPLOYMENT.md`
    - L7: `- A dedicated application database role and database.`
    - L25: `DATABASE_URL=postgresql://<role>:<url-encoded-password>@127.0.0.1:5432/<database>`
    - L128: `Use `pg_dump` with the application role or a backup role:`
    - L132: `-h 127.0.0.1 -p 5432 -U <backup_role> -Fc -d <database> ^`

### Automation And Workflows
- Evidence found in 129 file(s).
  - `README.md`
    - L3: `Python/Django port of the legacy PHP SORA ERP in `C:\xampp1\htdocs\SORA`. The port keeps the legacy data model (155 models, original table names) and rebuilds the UI, access control and workflows in Django.`
    - L88: `| Helpdesk | `/helpdesk/` | ITSM team queues, impact/urgency triage, priority SLAs, routing, client updates and surveys |`
    - L105: `including mailbox routing rules.`
    - L127: `retention window for a one-off run. Schedule it daily from cron or Task Scheduler.`
    - L201: `- Use a dedicated PostgreSQL role with least privilege; enable TLS and scheduled backups.`
  - `velldot_codebase_intelligence.py`
    - L63: `"project_management": ["project", "milestone", "task", "timesheet", "sprint"],`
    - L65: `"helpdesk_and_itsm": ["helpdesk", "ticket", "sla", "incident", "service_request", "routing_rule"],`
    - L71: `"automation_and_workflows": ["automation", "workflow", "routing", "rule", "scheduled", "celery", "task"],`
    - L268: `"verification_status": "STATIC EVIDENCE ONLY - verify runtime workflow",`
    - L386: `md.append("For each feature area, manually trace: navigation/menu → frontend page → API/view → service/business logic → model/database → permissions → tests. Then run the relevant workflows in a test environment.")`
  - `agent/sora_asset_agent.py`
    - L1177: `rules = run_command(["nft", "list", "ruleset"], timeout=15)`
    - L1178: `if rules.strip():`
    - L1181: `rules = run_command(["iptables", "-S", "INPUT"], timeout=15)`
    - L1182: `if any(line.startswith("-A ") for line in rules.splitlines()):`
  - `docs/ARCHITECTURE.md`
    - L158: `- `scripts/smoke_hr_actions.py` — leave, overtime, performance and recruitment workflows.`
  - `docs/DATABASE.md`
    - L174: `enforce them. Add `CHECK` constraints for critical workflows:`
    - L244: `Avoid that model in Django: it requires dynamic connection routing and makes`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L154: `- Add installer automation and code signing.`
  - `docs/SETUP.md`
    - L158: `..\.venv\Scripts\python.exe scripts\smoke_hr_actions.py :: HR workflows`
    - L198: `taskkill /PID <pid> /F`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L9: `static assets, Cloudflare/Tunnel routing, Windows service operation and`
    - L144: `The suite includes tenant isolation, RBAC, workflow, encryption and migration`
    - L201: `- Workflow state names.`
    - L203: `- Validation rules.`
    - L239: `- Helpdesk polling is a scheduled command; it is not a continuously running`
  - `docs/SYSTEM_OVERVIEW.md`
    - L22: `- Tenant users who perform business workflows according to role and licence.`
    - L46: `- `config/` — settings, root URL routing, WSGI/ASGI`
    - L274: `- Performance reviews/tasks/KPIs.`
    - L282: `- Tasks and project teams.`
    - L296: `- Routing rules.`
  - `scripts/build_velldot_documents.py`
    - L199: `("Operating workflow", [("bullets", manual["workflow"])]),`
    - L246: `"Configuration procedures, operating workflows, controls and acceptance tests",`
    - L282: `("body", "Start with an agreed outcome, configure only the licensed modules, validate real workflows, train role-based users and measure adoption."),`
    - L339: `workplan.append(["Phase", "Task", "Accountable owner", "Contributor", "Depends on", "Target date", "Status", "Evidence / notes"])`
    - L341: `for index, task in enumerate(phase["steps"]):`
  - `scripts/generate_models.py`
    - L52: `"approval_workflows",`
    - L53: `"approval_rules",`
    - L65: `"document_workflows",`
    - L66: `"document_workflow_instances",`
    - L75: `"project_tasks",`
  - `scripts/setup_wizard.py`
    - L213: `self.update_idletasks()`

### Customers And Crm
- Evidence found in 242 file(s).
  - `README.md`
    - L40: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Example Ltd" --slug example --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --module SORA_SALES_CRM`
    - L83: `| CRM | `/crm/` | Clients, vendors |`
    - L88: `| Helpdesk | `/helpdesk/` | ITSM team queues, impact/urgency triage, priority SLAs, routing, client updates and surveys |`
    - L155: `│  ├─ sales/ crm/ invoices/`
  - `velldot_codebase_intelligence.py`
    - L57: `"customers_and_crm": ["customer", "client", "lead", "opportunity", "contact", "crm"],`
  - `agent/sora_asset_agent.py`
    - L2231: `help="Print the collected inventory JSON without contacting the server",`
  - `config/settings.py`
    - L76: `"apps.crm",`
  - `config/urls.py`
    - L13: `path("crm/", include("apps.crm.urls")),`
  - `docs/ARCHITECTURE.md`
    - L9: `├─ apps.<module>.urls      /sales/, /crm/, /invoices/, /accounts/,`
    - L31: `| `apps.crm` | Clients, vendors, contacts, activities |`
    - L41: ``crm.py`, `accounting.py`, `inventory.py`, `purchasing.py`, `hr.py`,`
    - L69: `e.g. `manager → sales:admin, crm:admin, accounts:viewer …`.`
    - L129: `- counts for users, clients, employees, quotes, invoices, products and journals`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L105: `--module SORA_SALES_CRM`
  - `docs/DATABASE.md`
    - L28: `| CRM | `clients`, `vendors`, `contacts`, `client_activities` |`
    - L48: `-- Quotes pointing at missing clients`
    - L50: `LEFT JOIN clients c ON c.id = q.client_id`
    - L51: `WHERE q.client_id IS NOT NULL AND c.id IS NULL;`
    - L58: `-- Invoices pointing at missing clients`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L13: `- Django applications: core, sales, CRM, invoices, accounts, inventory,`
  - `docs/SETUP.md`
    - L120: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Local Workspace" --slug local --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --module SORA_SALES_CRM`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L208: `These values are application behavior, not per-customer configuration.`
    - L227: `with existing database rows and routes. They are not customer-facing branding`
  - `docs/SYSTEM_OVERVIEW.md`
    - L10: `need sales, CRM, finance, purchasing, inventory, HR, project management,`
    - L78: `- `/sales/`, `/crm/``
    - L233: `- Clients and vendors.`
    - L297: `- Client status and survey pages.`
    - L334: `- Public pricing/signup/contact.`

### Document Signing
- Evidence found in 126 file(s).
  - `velldot_codebase_intelligence.py`
    - L66: `"document_signing": ["signature", "signing", "esign", "envelope", "signatory"],`
  - `agent/sora_asset_agent.py`
    - L368: `AV_SIGNATURES = (`
    - L379: `EDR_SIGNATURES = (`
    - L404: `for token, display, provider in AV_SIGNATURES:`
    - L421: `for token, display in EDR_SIGNATURES:`
  - `config/settings.py`
    - L88: `"apps.signatures",`
  - `config/urls.py`
    - L25: `path("signatures/", include("apps.signatures.urls")),`
    - L26: `path("", include("apps.signatures.public_urls")),`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L33: `"signature": "HMAC-SHA256..."`
    - L37: `The licence record and HMAC signing secret are stored in PostgreSQL.`
    - L154: `- Add installer automation and code signing.`
    - L157: `- Rotate license signing secrets and add machine fingerprint binding.`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L15: `helpdesk, assets, POS, signatures and SaaS.`
  - `docs/SETUP.md`
    - L143: ``seed_signatures --tenant <slug>` can prepare starter content for a real`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L254: `6. Use a code-signing certificate for installer/runtime executables.`
  - `docs/SYSTEM_OVERVIEW.md`
    - L11: `helpdesk, asset management, POS and electronic signature operations.`
    - L18: `The application is designed for:`
    - L88: `- `/signatures/``
    - L149: `The system is therefore a shared database/shared schema design, not a`
    - L150: `database-per-tenant design.`
  - `docs/TEST_RESULTS.md`
    - L108: `- Tampered licence signature rejection.`
  - `docs/THEME_DEPLOYMENT_DIAGNOSIS.md`
    - L67: `- Added no new colour palette or redesigned component.`
  - `scripts/setup_wizard.py`
    - L172: `("SORA_SIGNATURES", "Signatures"),`

### Email And Notifications
- Evidence found in 222 file(s).
  - `README.md`
    - L40: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Example Ltd" --slug example --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --module SORA_SALES_CRM`
    - L54: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Example Ltd" --slug example --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD`
    - L70: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Demo" --slug local-demo --email demo-owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --demo-workspace`
    - L90: `| Settings | `/settings/` | Company, users, roles, multi-role manager, email, integrations, system info |`
    - L105: `including mailbox routing rules.`
  - `velldot_codebase_intelligence.py`
    - L67: `"email_and_notifications": ["email", "mailbox", "smtp", "notification", "send_mail"],`
  - `config/settings.py`
    - L265: `EMAIL_BACKEND = os.getenv(`
    - L266: `"EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"`
    - L268: `EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")`
    - L269: `EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))`
    - L270: `EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")`
  - `docs/ARCHITECTURE.md`
    - L37: `| `apps.settings_center` | Company profile, users, roles/permissions, multi-role assignment, email/SMTP, email templates, integrations, system info |`
    - L49: `- Login uses **email** as the username field (`USERNAME_FIELD = "email"`).`
    - L173: `preserve the stored value (SMTP, eTIMS, OpenAI, Zoho, SSO).`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L103: `--email STAGING_OWNER_EMAIL \`
    - L132: `- Use only staging-safe email addresses and external-service credentials.`
  - `docs/DATABASE.md`
    - L35: `| System | `company_settings`, `email_templates`, `sso_settings`, `audit_log`, `user_activity_log`, `api_keys`, `webhooks` |`
    - L302: `- Do not store SMTP/API secrets in plain text long-term; encrypt them with a key`
  - `docs/DATA_MIGRATION_REPORT.md`
    - L69: `tenant, remaps source users by email and does not overwrite the PostgreSQL`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L26: `"organization_email": "...",`
    - L44: `- On the first login of the licensed organization's exact admin email, activate`
    - L87: `- SMTP and gateway credentials`
  - `docs/SETUP.md`
    - L76: `- `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,`
    - L77: ``EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` — used as SMTP fallbacks. Values saved from`
    - L78: `Settings > Email take precedence for the test-email action.`
    - L120: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Local Workspace" --slug local --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --module SORA_SALES_CRM`
    - L137: `| `seed_settings` | Global email templates, SSO provider rows and integration defaults; `--force` refreshes template content | yes |`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L63: `configuration. It did not provide POP3 fields or POP3 mailbox polling.`
    - L67: `The `EmailIdentity` model now supports:`
    - L88: `- Runs `STAT` to verify the mailbox.`
    - L89: `- Reports POP3 errors separately from SMTP errors.`
    - L105: `- POP3 cannot use an IMAP folder such as `INBOX`; the server mailbox is used.`
  - `docs/SYSTEM_OVERVIEW.md`
    - L40: `| Authentication | Django custom `User` model, email login |`
    - L100: `- Admin email and phone`
    - L154: `The custom `User` model uses email as the login field.`
    - L158: `- Email/password login.`
    - L163: `- Generic SMTP outbound sender identities.`
  - `docs/THEME_DEPLOYMENT_DIAGNOSIS.md`
    - L111: `--email "<test-user@example.com>" ``

### Finance And Accounting
- Evidence found in 177 file(s).
  - `README.md`
    - L84: `| Invoices | `/invoices/` | Invoice list, view, payments |`
    - L85: `| Accounts | `/accounts/` | Chart of accounts, journals, ledger, trial balance |`
    - L87: `| Purchasing | `/purchasing/` | Purchase orders, goods receipts, supplier bills |`
  - `velldot_codebase_intelligence.py`
    - L59: `"finance_and_accounting": ["accounting", "journal", "ledger", "payment", "receipt", "tax", "bank_reconciliation"],`
    - L61: `"point_of_sale": ["pos", "checkout", "cashier", "receipt", "refund", "return"],`
    - L112: `except SyntaxError as exc:`
  - `docs/ARCHITECTURE.md`
    - L32: `| `apps.invoices` | Invoice register, invoice detail, payments, printing |`
    - L33: `| `apps.accounts` | Chart of accounts, journals, ledger, trial balance, bank accounts, expenses |`
    - L35: `| `apps.purchasing` | Purchase orders, goods receipts, supplier bills |`
    - L41: ``crm.py`, `accounting.py`, `inventory.py`, `purchasing.py`, `hr.py`,`
    - L129: `- counts for users, clients, employees, quotes, invoices, products and journals`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L131: `accounting, stock, private media, and any enabled external integration.`
  - `docs/DATABASE.md`
    - L30: `| Invoicing | `invoices`, `invoice_items`, `invoice_payments`, `credit_notes` |`
    - L31: `| Accounting | `chart_of_accounts`, `journal_entries`, `journal_entry_lines`, `fiscal_years`, `bank_accounts`, `expenses` |`
    - L33: `| Purchasing | `purchase_orders`, `purchase_order_items`, `goods_receipts`, `supplier_bills` |`
    - L73: `-- Journal lines without a journal entry`
    - L74: `SELECT count(*) FROM journal_entry_lines l`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L31: `Failed lookup for key [tax_rate] in {}`
    - L37: `{{ settings.vat_rate|default:settings.tax_rate|default:"16" }}`
    - L41: ``settings.tax_rate` as a nested template variable. The empty settings mapping`
  - `docs/SYSTEM_OVERVIEW.md`
    - L239: `- Invoice items and payments.`
    - L246: `- Journal entries and lines.`
    - L247: `- Ledger and trial balance.`
    - L249: `- Expenses and recurring journals.`
    - L250: `- Tax, budgets and cash-flow records.`
  - `scripts/build_velldot_documents.py`
    - L419: `("Billing", "Edition, active-user count, term, currency, taxes and payment status are confirmed."),`
    - L513: `("Edition-led commercial proposal", ["Compare edition prices on the current Velldot pricing page", "Confirm active-user estimate and billing cycle", "State included modules, taxes, onboarding and exclusions", "Do not quo`
  - `scripts/generate_models.py`
    - L103: `"payments",`
    - L111: `"accounting": [`
    - L113: `"journal_entries",`
    - L114: `"journal_entry_lines",`
    - L115: `"journal_entry_types",`
  - `scripts/package_cpanel.py`
    - L76: `if name.endswith(("-wal", "-shm", "-journal")):`
  - `scripts/smoke_billing_gateways.py`
    - L22: `from apps.saas.models import PlatformSetting, SaasPlan, TenantPayment`
    - L68: `manual = TenantPayment.objects.order_by("-id").first()`
    - L70: `"manual payment pending",`
    - L90: `check("instant payment badge", "Instant payment" in body)`
    - L94: `def fake_mpesa(payment, *, phone, callback_url):`
  - `scripts/smoke_etims.py`
    - L92: `def checkout(session_id, *, items, payments, discount="0.00"):`
    - L99: `"payments": payments,`
    - L179: `payments=[{"method": "cash", "amount": "700.00"}],`
    - L182: `check("checkout queues receipt", sale_a["total"] == "647.28", sale_a)`
    - L190: `check("payload receipt type", payload.get("rcptTyCd") == "S", payload.get("rcptTyCd"))`

### Helpdesk And Itsm
- Evidence found in 116 file(s).
  - `README.md`
    - L88: `| Helpdesk | `/helpdesk/` | ITSM team queues, impact/urgency triage, priority SLAs, routing, client updates and surveys |`
    - L93: `Helpdesk calculates a ticket's default priority from its impact and urgency:`
    - L102: `recalculates the priority and SLA deadlines unless an override is supplied.`
    - L103: `Helpdesk administrators can configure support teams and membership; team`
    - L122: ``seed_hr`, `seed_pm`, `seed_pos`, `seed_assets` and `seed_helpdesk` also require`
  - `velldot_codebase_intelligence.py`
    - L65: `"helpdesk_and_itsm": ["helpdesk", "ticket", "sla", "incident", "service_request", "routing_rule"],`
  - `config/settings.py`
    - L85: `"apps.helpdesk",`
  - `config/urls.py`
    - L22: `path("helpdesk/", include("apps.helpdesk.urls")),`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L15: `helpdesk, assets, POS, signatures and SaaS.`
  - `docs/SETUP.md`
    - L139: `| `seed_pm`, `seed_pos`, `seed_assets`, `seed_helpdesk` | Module-specific demo data for an explicit demo workspace | yes |`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L91: `Helpdesk polling now:`
    - L117: `- `helpdesk.0006_helpdesksetting_last_pop_uid``
    - L239: `- Helpdesk polling is a scheduled command; it is not a continuously running`
  - `docs/SYSTEM_OVERVIEW.md`
    - L11: `helpdesk, asset management, POS and electronic signature operations.`
    - L85: `- `/helpdesk/``
    - L165: `- POP3 mailbox polling for helpdesk tickets.`
    - L287: `- Handover and SLA.`
    - L292: `- Ticket triage by impact/urgency.`
  - `scripts/build_velldot_documents.py`
    - L420: `("Continuity", "Backup, restoration, service support and incident contacts are verified."),`
  - `scripts/setup_wizard.py`
    - L169: `("SORA_HELPDESK_SLA", "Helpdesk"),`
  - `scripts/smoke_asset_agent.py`
    - L631: `{"name": "Slack", "version": "4.41.0", "publisher": "Slack Technologies", "source": "registry"},`
    - L645: `check("software diff adds new apps", "Slack" in names and "7-Zip" in names, names)`
  - `scripts/smoke_grants.py`
    - L89: `"module": "helpdesk",`
    - L90: `"submodule": "tickets",`
    - L97: `grant = ModuleAccessGrant.objects.filter(user=grant_user, module="helpdesk").first()`
    - L100: `check("viewer grant submodule", grant.submodule if grant else None, "tickets")`
    - L106: `"module": "helpdesk",`

### Human Resources
- Evidence found in 178 file(s).
  - `README.md`
    - L81: `| Core | `/` | Login, dashboard, presence/attendance API, RBAC |`
    - L89: `| HR | `/hr/` | Employees, leave, attendance, payroll, performance, recruitment |`
  - `velldot_codebase_intelligence.py`
    - L62: `"human_resources": ["employee", "payroll", "attendance", "leave", "recruitment", "department"],`
  - `docs/ARCHITECTURE.md`
    - L29: `| `apps.core` | 155 models (all legacy tables), custom `User`, RBAC, authentication, dashboard, presence/attendance API, shared services and UI helpers |`
    - L36: `| `apps.hr` | Employees, departments, positions, leave, attendance, payroll, performance, recruitment |`
    - L56: ``user_activity_log` and attendance clock in/out writes to `attendance`.`
    - L81: `| `employee` | view |`
    - L93: ``is_accounts_viewer`, `is_employee`, etc. Use these in templates instead of`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L133: `Leave recurring workers disabled until each destination is explicitly`
  - `docs/DATABASE.md`
    - L34: `| HR | `employees`, `departments`, `positions`, `attendance`, `leave_requests`, `leave_balances`, `payroll_runs`, `payslips` |`
    - L68: `-- Employees pointing at missing departments`
    - L69: `SELECT count(*) FROM employees e`
    - L70: `LEFT JOIN departments d ON d.id = e.department_id`
    - L71: `WHERE e.department_id IS NOT NULL AND d.id IS NULL;`
  - `docs/SETUP.md`
    - L138: `| `seed_hr --tenant <slug>` | Demo departments, positions, leave, attendance, payroll and recruitment data | yes |`
  - `docs/SYSTEM_OVERVIEW.md`
    - L222: `- Presence/attendance API.`
    - L269: `- Employees and departments.`
    - L271: `- Leave requests/balances/transactions.`
    - L272: `- Attendance.`
    - L273: `- Payroll periods and items.`
  - `docs/WINDOWS_SERVER_DEPLOYMENT.md`
    - L105: `Path: (leave blank)`
  - `scripts/build_velldot_documents.py`
    - L394: `["Employees / HR reference data", "", "", "", "", "", "", "", "", ""],`
    - L415: `("Security", "Least-privilege roles, MFA/recovery and leaver process are tested."),`
  - `scripts/generate_models.py`
    - L160: `"departments",`
    - L162: `"employees",`
    - L163: `"employee_documents",`
    - L164: `"employee_feedback",`
    - L165: `"employee_kpi_contract",`
  - `scripts/migrate_legacy_sqlite.py`
    - L67: `"employee_id": source_user.employee_id,`
    - L118: `"employee_id",`
  - `scripts/smoke_branding_media.py`
    - L137: `document = client.get(f"/uploads/tenants/{tenant.id}/hr/employee-contract-sample.pdf")`
    - L140: `legacy = client.get("/uploads/hr/employee-contract-sample.pdf")`

### Integrations And Apis
- Evidence found in 108 file(s).
  - `README.md`
    - L81: `| Core | `/` | Login, dashboard, presence/attendance API, RBAC |`
    - L90: `| Settings | `/settings/` | Company, users, roles, multi-role manager, email, integrations, system info |`
    - L182: `- eTIMS, OpenAI, Zoho and SSO pages store and validate configuration but do not make live external API calls in this build.`
  - `velldot_codebase_intelligence.py`
    - L45: `r"(secret|password|passwd|token|api[_-]?key|private[_-]?key|credential)",`
    - L70: `"integrations_and_apis": ["api", "webhook", "integration", "oauth", "graph", "stripe", "zoho"],`
    - L379: `md.append("- The scanner cannot confirm runtime behaviour, permissions, data integrity, UI completeness or successful integrations.")`
    - L386: `md.append("For each feature area, manually trace: navigation/menu → frontend page → API/view → service/business logic → model/database → permissions → tests. Then run the relevant workflows in a test environment.")`
  - `agent/sora_asset_agent.py`
    - L292: `2: "atapi",`
    - L397: `("rapid7", "Rapid7 Insight Agent"),`
    - L457: `winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography"`
    - L1878: `f"{server}/api/assets/agent/register",`
    - L1897: `f"{server}/api/assets/agent/refresh",`
  - `config/urls.py`
    - L8: `path("api/assets/agent/", include("apps.assets.api_urls")),`
  - `docs/ARCHITECTURE.md`
    - L8: `├─ apps.core.urls          /, /login, /logout, /dashboard, /api/*`
    - L29: `| `apps.core` | 155 models (all legacy tables), custom `User`, RBAC, authentication, dashboard, presence/attendance API, shared services and UI helpers |`
    - L37: `| `apps.settings_center` | Company profile, users, roles/permissions, multi-role assignment, email/SMTP, email templates, integrations, system info |`
    - L173: `preserve the stored value (SMTP, eTIMS, OpenAI, Zoho, SSO).`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L70: `encryption key used to create them; otherwise reconnect those integrations.`
    - L131: `accounting, stock, private media, and any enabled external integration.`
  - `docs/DATABASE.md`
    - L35: `| System | `company_settings`, `email_templates`, `sso_settings`, `audit_log`, `user_activity_log`, `api_keys`, `webhooks` |`
    - L302: `- Do not store SMTP/API secrets in plain text long-term; encrypt them with a key`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L73: `- Billing, domains and integrations.`
    - L123: `9. Block `/dashboard`, module routes and API routes until the tenant has an active`
    - L129: `API.`
    - L160: `database-per-access or direct SQL integration requires it.`
  - `docs/SETUP.md`
    - L137: `| `seed_settings` | Global email templates, SSO provider rows and integration defaults; `--force` refreshes template content | yes |`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L236: `- Some external integrations store configuration but do not make live calls:`
    - L237: `eTIMS, OpenAI, Zoho and SSO depending on feature setup.`
    - L258: `9. Add PostgreSQL RLS only if direct database access or external SQL integrations`
  - `docs/SYSTEM_OVERVIEW.md`
    - L90: `- `/api/assets/agent/``
    - L222: `- Presence/attendance API.`
    - L324: `- Signature integrations and deployment.`
    - L577: `- Provider integration configuration.`
    - L604: `- Encrypted stored integration credentials.`
  - `scripts/build_application_bundle.ps1`
    - L20: `--collect-all cryptography ``
    - L49: `--collect-all cryptography ``

### Inventory And Procurement
- Evidence found in 127 file(s).
  - `README.md`
    - L86: `| Inventory | `/inventory/` | Products, categories, stock movements |`
    - L87: `| Purchasing | `/purchasing/` | Purchase orders, goods receipts, supplier bills |`
    - L156: `│  ├─ accounts/ inventory/ purchasing/`
    - L172: `module inventory, tenant isolation, licensing, security and limitations`
  - `velldot_codebase_intelligence.py`
    - L5: `Static, read-only inventory of a Django / Python / JS application.`
    - L10: `- velldot_codebase_inventory.json : machine-readable inventory`
    - L60: `"inventory_and_procurement": ["inventory", "stock", "warehouse", "supplier", "purchase_order", "procurement"],`
    - L163: `parser = argparse.ArgumentParser(description="Create a static feature and architecture inventory.")`
    - L271: `inventory = {`
  - `agent/sora_asset_agent.py`
    - L14: `expires. Inventory batches are compressed with Zstandard where available and`
    - L42: `DEFAULT_INVENTORY = 1800`
    - L43: `DEFAULT_INTERVAL = DEFAULT_INVENTORY`
    - L47: `USER_AGENT = f"SORA-Inventory-Agent/{AGENT_VERSION}"`
    - L1536: `def collect_inventory(software_limit: int = DEFAULT_SOFTWARE_LIMIT) -> dict:`
  - `config/settings.py`
    - L79: `"apps.inventory",`
  - `config/urls.py`
    - L16: `path("inventory/", include("apps.inventory.urls")),`
  - `docs/ARCHITECTURE.md`
    - L10: `│                          /inventory/, /purchasing/, /hr/`
    - L34: `| `apps.inventory` | Products, categories, stock movements, warehouses |`
    - L35: `| `apps.purchasing` | Purchase orders, goods receipts, supplier bills |`
    - L41: ``crm.py`, `accounting.py`, `inventory.py`, `purchasing.py`, `hr.py`,`
    - L67: `e.g. `hr_admin → hr:admin`, `sales_rep → sales:rep`, `inventory_clerk → inventory:clerk`.`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L131: `accounting, stock, private media, and any enabled external integration.`
  - `docs/DATABASE.md`
    - L32: `| Inventory | `products`, `product_categories`, `stock_movements`, `warehouses` |`
    - L33: `| Purchasing | `purchase_orders`, `purchase_order_items`, `goods_receipts`, `supplier_bills` |`
    - L212: `- `stock_movements (product_id, created_at)``
  - `docs/DATA_MIGRATION_REPORT.md`
    - L13: `inventory. The legacy rows were SaaS tenant metadata, users, memberships and`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L13: `- Django applications: core, sales, CRM, invoices, accounts, inventory,`
  - `docs/SETUP.md`
    - L159: `..\.venv\Scripts\python.exe scripts\smoke_inventory.py`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L202: `- Module codes such as `SORA_INVENTORY`.`

### Multi Tenancy
- Evidence found in 213 file(s).
  - `README.md`
    - L31: `workspace, user, membership, module licence or platform administrator.`
    - L33: `For a fresh database, run migrations and then create the first workspace owner`
    - L41: `..\.venv\Scripts\python.exe manage.py seed_data --tenant example`
    - L45: `option is omitted. Workspace owners are not platform administrators unless`
    - L47: `cross-workspace operator account is required.`
  - `velldot_codebase_intelligence.py`
    - L56: `"multi_tenancy": ["tenant", "tenancy", "organization", "organisation", "workspace"],`
  - `agent/sora_asset_agent.py`
    - L5: `telemetry on Windows, Linux and macOS, then reports it to a SORA ERP workspace`
    - L2073: `"workspace": response.get("workspace") or {},`
    - L2086: `f"{response.get('workspace', {}).get('name') or 'the workspace'}."`
    - L2226: `help="Maximum number of installed applications to report (default: workspace policy)",`
  - `config/settings.py`
    - L62: `"only when custom tenant domains are configured."`
    - L104: `"apps.saas.middleware.TenantMiddleware",`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L76: `compatibility and taking a backup of the staging database. Preserve tenant`
    - L93: `3. Create the staging workspace owner deliberately with `bootstrap_admin`.`
    - L101: `--company-name "STAGING_WORKSPACE" \`
    - L107: `python manage.py seed_data --tenant STAGING_SLUG`
    - L111: ``--platform-admin` unless a cross-workspace operator is explicitly required.`
  - `docs/DATABASE.md`
    - L247: `For this size, prefer **one database with a `tenant_id` / `company_id` column**`
    - L248: `on business tables, plus a default manager that filters by the current tenant.`
    - L249: `For strict isolation (separate schemas), `django-tenants` is the established`
    - L316: `7. Decide the multi-tenancy model before the second company is onboarded.`
  - `docs/DATA_MIGRATION_REPORT.md`
    - L9: `- Legacy tenant: `sora-demo``
    - L12: `- Source business tenant-scoped models with rows: none were found in the`
    - L13: `inventory. The legacy rows were SaaS tenant metadata, users, memberships and`
    - L31: `| Tenants | 2 |`
    - L33: `| Tenant memberships | 7 |`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L5: `A production installation starts with no tenant functionality enabled. The`
    - L8: `1. No licence record: the workspace is redirected to licence activation.`
    - L13: `This application already enforces tenant membership and tenant row isolation.`
    - L25: `"organization_name": "...",`
    - L26: `"organization_email": "...",`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L17: `- Tenant resolution and licence gating use SaaS middleware and tenant context.`
    - L34: `Historical server logs confirm `DisallowedHost` failures for tenant hostnames`
  - `docs/SETUP.md`
    - L114: `5. Apply the schema, then create the workspace owner explicitly:`
    - L120: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Local Workspace" --slug local --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --module SORA_SALES_CRM`
    - L121: `..\.venv\Scripts\python.exe manage.py seed_data --tenant local`
    - L126: `workspace or promote a legacy administrator. For a pre-tenancy database with`
    - L127: `unscoped rows, follow the staged `VELLDOT_LEGACY_TENANT_SLUG` procedure in the`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L7: `The audit covered the Django application, PostgreSQL configuration, tenant`
    - L18: `- Focused settings, POP3, tenant-isolation and RBAC tests.`
    - L57: ``test_empty_company_settings_render_with_vat_fallback` creates an empty tenant`
    - L144: `The suite includes tenant isolation, RBAC, workflow, encryption and migration`
    - L177: ``/settings/email` because the current workspace has fewer than two licensed`
  - `docs/SYSTEM_OVERVIEW.md`
    - L9: `Velldot ERP is a multi-tenant, modular Django application for organizations that`
    - L13: `The system is not a collection of independent databases per organization.`
    - L14: `It uses one PostgreSQL database with tenant-scoped application rows. A tenant`
    - L15: `represents one organization/workspace. A global login can belong to more than`
    - L16: `one tenant through `TenantMembership`.`

### Point Of Sale
- Evidence found in 390 file(s).
  - `README.md`
    - L11: `| Database | PostgreSQL 18 (dedicated cluster on port **5433**) |`
    - L17: `Double-click `start-sora.cmd` in this folder. It starts PostgreSQL (if needed) and the Django server, then opens the login page.`
    - L87: `| Purchasing | `/purchasing/` | Purchase orders, goods receipts, supplier bills |`
    - L122: ``seed_hr`, `seed_pm`, `seed_pos`, `seed_assets` and `seed_helpdesk` also require`
    - L181: `- Document numbers (`QUO-…`, `INV-…`) are generated with a `MAX()` scan. Concurrent requests can collide; see `docs/DATABASE.md` for the PostgreSQL sequence fix.`
  - `velldot_codebase_intelligence.py`
    - L59: `"finance_and_accounting": ["accounting", "journal", "ledger", "payment", "receipt", "tax", "bank_reconciliation"],`
    - L61: `"point_of_sale": ["pos", "checkout", "cashier", "receipt", "refund", "return"],`
    - L64: `"asset_management": ["asset", "depreciation", "maintenance", "disposal", "allocation"],`
    - L78: `return str(path.relative_to(root)).replace("\\", "/")`
    - L80: `return str(path)`
  - `agent/sora_asset_agent.py`
    - L85: `return ""`
    - L86: `if completed.returncode != 0:`
    - L87: `return ""`
    - L88: `return completed.stdout.strip()`
    - L94: `return ""`
  - `config/settings.py`
    - L22: `return default`
    - L23: `return value.strip().lower() in {"1", "true", "yes", "on"}`
    - L28: `return [item.strip() for item in raw.split(",") if item.strip()]`
    - L87: `"apps.pos",`
    - L145: `return {`
  - `config/urls.py`
    - L24: `path("pos/", include("apps.pos.urls")),`
  - `docs/ARCHITECTURE.md`
    - L13: `└─ views.py → forms.py → apps.core.models → PostgreSQL`
    - L35: `| `apps.purchasing` | Purchase orders, goods receipts, supplier bills |`
    - L36: `| `apps.hr` | Employees, departments, positions, leave, attendance, payroll, performance, recruitment |`
    - L92: ``Access` also exposes template-friendly flags: `can_view_hr`, `is_sales_admin`,`
    - L123: `- Destructive actions are `POST` forms with `{% csrf_token %}`.`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L10: `From the project root in a trusted checkout, verify the release contents:`
    - L30: `Python **3.14** are supported, and record the offered PostgreSQL major`
    - L31: `version. Prefer a PostgreSQL server matching the source database major`
    - L32: `version. Do not restore a PostgreSQL 18 dump directly to an older major`
    - L34: `2. Provision an isolated staging subdomain, PostgreSQL database/user, and`
  - `docs/DATABASE.md`
    - L7: `| Engine | PostgreSQL 18.6 (64-bit, Windows) |`
    - L20: `PostgreSQL 18 is backward-compatible with the 16 version originally selected;`
    - L33: `| Purchasing | `purchase_orders`, `purchase_order_items`, `goods_receipts`, `supplier_bills` |`
    - L34: `| HR | `employees`, `departments`, `positions`, `attendance`, `leave_requests`, `leave_balances`, `payroll_runs`, `payslips` |`
    - L146: `RETURNING last_value;`
  - `docs/DATA_MIGRATION_REPORT.md`
    - L18: `- Server: PostgreSQL 19`
    - L29: `| Object | PostgreSQL count |`
    - L38: `in PostgreSQL. The recovered `sora-demo` workspace and legacy users were`
    - L45: `- The superadmin password was preserved from the PostgreSQL reset step.`
    - L52: `PostgreSQL is shared-schema with tenant IDs; it is not database-per-company.`
  - `docs/EXECUTABLE_PACKAGING_PLAN.md`
    - L5: `Package the Django application runtime and dependencies, but keep PostgreSQL`
    - L9: `This is preferable to bundling PostgreSQL or using a single-file executable:`
    - L11: `- PostgreSQL has substantial native and data-directory requirements.`
    - L12: `- A logical PostgreSQL 19 backup is easier to restore outside the application`
    - L30: `- PostgreSQL data.`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L37: `The licence record and HMAC signing secret are stored in PostgreSQL.`
    - L64: `The authoritative data for runtime behavior is PostgreSQL:`
    - L102: `6. External PostgreSQL service on the server.`
    - L106: `PostgreSQL must remain a separate service. It should not be embedded in the`
    - L107: `application executable. The installer should detect and configure PostgreSQL`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L5: `Repository: `sora-erp-python``
    - L8: `Database configured by `.env`: PostgreSQL URL on `127.0.0.1:5433``
    - L15: `helpdesk, assets, POS, signatures and SaaS.`
    - L18: `- PostgreSQL is the intended production database. SQLite remains only for`
    - L26: `The repository startup script and setup documentation assume PostgreSQL 18 and`

### Project Management
- Evidence found in 142 file(s).
  - `README.md`
    - L127: `retention window for a one-off run. Schedule it daily from cron or Task Scheduler.`
  - `velldot_codebase_intelligence.py`
    - L7: `It does NOT execute project code, connect to databases, or read .env/secret files.`
    - L63: `"project_management": ["project", "milestone", "task", "timesheet", "sprint"],`
    - L71: `"automation_and_workflows": ["automation", "workflow", "routing", "rule", "scheduled", "celery", "task"],`
    - L164: `parser.add_argument("root", nargs="?", default=".", help="Project root folder")`
    - L166: `parser.add_argument("--output", default=None, help="Output folder (defaults to project root)")`
  - `config/settings.py`
    - L84: `"apps.project_management",`
  - `config/urls.py`
    - L21: `path("projects/", include("apps.project_management.urls")),`
  - `docs/ARCHITECTURE.md`
    - L42: ``documents.py`, `projects.py`, `licensing.py`, `system.py`, `user.py`).`
    - L170: `- **Auto-generated models** — `documents.py`, `projects.py` and `licensing.py` keep`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L10: `From the project root in a trusted checkout, verify the release contents:`
    - L16: `Create the ZIP outside the project root:`
    - L29: `1. Confirm with the provider that Django 6.1 and the project's currently tested`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L12: `- Django project rooted at `config/`; WSGI entry point is `config.wsgi`.`
    - L14: `purchasing, HR, settings center, admin console, project management,`
  - `docs/SETUP.md`
    - L3: `This project runs on Django 6.1.2 / Python 3.14.7 with PostgreSQL 18 and psycopg 3.3.6.`
    - L11: `| Project | `sora-erp-python` |`
    - L12: `| Virtualenv | `..\.venv` (sibling of the project folder) |`
    - L61: `Settings load `.env` from the project root:`
    - L85: `Only needed if the project is moved to another machine.`
  - `docs/SYSTEM_OVERVIEW.md`
    - L10: `need sales, CRM, finance, purchasing, inventory, HR, project management,`
    - L84: `- `/projects/``
    - L274: `- Performance reviews/tasks/KPIs.`
    - L281: `- Project portfolio.`
    - L282: `- Tasks and project teams.`
  - `docs/THEME_DEPLOYMENT_DIAGNOSIS.md`
    - L83: `Stop the old application process, deploy the reviewed project, and set a stable`
  - `docs/WINDOWS_SERVER_DEPLOYMENT.md`
    - L84: `service architecture, package or install a service wrapper using the project`
  - `scripts/build_application_bundle.ps1`
    - L6: `$Project = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path`
    - L8: `$Dist = Join-Path $Project "dist"`
    - L10: `Set-Location $Project`
    - L18: `--paths $Project ``
    - L47: `--paths $Project ``

### Reporting And Analytics
- Evidence found in 233 file(s).
  - `README.md`
    - L81: `| Core | `/` | Login, dashboard, presence/attendance API, RBAC |`
    - L82: `| Sales | `/sales/` | Quotes, pipeline, reports |`
    - L85: `| Accounts | `/accounts/` | Chart of accounts, journals, ledger, trial balance |`
    - L154: `│  ├─ core/                # models (155), auth, RBAC, dashboard, services`
    - L169: `- [docs/SYSTEM_AUDIT_REPORT.md](docs/SYSTEM_AUDIT_REPORT.md) — current audit,`
  - `velldot_codebase_intelligence.py`
    - L9: `- velldot_codebase_report.md  : human-readable architecture and feature evidence`
    - L68: `"reporting_and_analytics": ["report", "analytics", "dashboard", "metric", "chart", "export"],`
    - L304: `md_path = out / "velldot_codebase_report.md"`
    - L310: `md.append("# Velldot Codebase Intelligence Report")`
    - L421: `print("\nNext: share the Markdown report and JSON inventory for a deeper feature-by-feature assessment.")`
  - `agent/sora_asset_agent.py`
    - L5: `telemetry on Windows, Linux and macOS, then reports it to a SORA ERP workspace`
    - L1687: `parsed.get("message") or "The server rejected the report.",`
    - L1950: `f"Reported inventory: {response.get('software_count', len(payload['software']))} "`
    - L2219: `parser.add_argument("--once", action="store_true", help="Send one report and exit")`
    - L2226: `help="Maximum number of installed applications to report (default: workspace policy)",`
  - `config/settings.py`
    - L242: `LOGIN_REDIRECT_URL = "/dashboard"`
  - `docs/ARCHITECTURE.md`
    - L8: `├─ apps.core.urls          /, /login, /logout, /dashboard, /api/*`
    - L29: `| `apps.core` | 155 models (all legacy tables), custom `User`, RBAC, authentication, dashboard, presence/attendance API, shared services and UI helpers |`
    - L30: `| `apps.sales` | Quotes, quote items, pipeline, reports |`
    - L33: `| `apps.accounts` | Chart of accounts, journals, ledger, trial balance, bank accounts, expenses |`
    - L38: `| `apps.admin_console` | Administrator dashboard, system-wide counts, audit trail, redirects to management screens |`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L99: `export VELLDOT_BOOTSTRAP_PASSWORD`
  - `docs/DATABASE.md`
    - L31: `| Accounting | `chart_of_accounts`, `journal_entries`, `journal_entry_lines`, `fiscal_years`, `bank_accounts`, `expenses` |`
    - L41: `Orphaned rows currently go unnoticed and reporting joins can silently drop data.`
    - L165: ``exchange_rate`, and store both transaction and base amounts; report in base`
    - L187: `payments) before relying on monthly revenue reports.`
    - L213: `3. Use `EXPLAIN (ANALYZE, BUFFERS)` on slow list/report pages and install`
  - `docs/DATA_MIGRATION_REPORT.md`
    - L73: `but it should not be run repeatedly until the SQL count report is reviewed.`
  - `docs/EXECUTABLE_PACKAGING_PLAN.md`
    - L79: `Then sign in, open the dashboard, collect static assets, verify private uploads`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L123: `9. Block `/dashboard`, module routes and API routes until the tenant has an active`
    - L158: `- Export/import licences independently of database dumps.`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L39: `targets the dashboard route.`
    - L61: `- Replaced the obsolete `/SORA/search` browser navigation with `/dashboard?q=`.`
    - L64: `- Confirmed migration state reports no model changes.`
    - L71: `export/import plan is completed.`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L89: `- Reports POP3 errors separately from SMTP errors.`
    - L125: ``makemigrations --check --dry-run` reports no missing migrations.`
    - L151: ``manage.py check --deploy` reported only:`

### Sales And Quotations
- Evidence found in 172 file(s).
  - `README.md`
    - L40: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Example Ltd" --slug example --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --module SORA_SALES_CRM`
    - L82: `| Sales | `/sales/` | Quotes, pipeline, reports |`
    - L84: `| Invoices | `/invoices/` | Invoice list, view, payments |`
    - L146: ``VELLDOT_SMOKE_SALES_EMAIL` and `VELLDOT_SMOKE_SALES_PASSWORD`.`
    - L155: `│  ├─ sales/ crm/ invoices/`
  - `velldot_codebase_intelligence.py`
    - L58: `"sales_and_quotations": ["quotation", "quote", "sales_order", "sales", "invoice"],`
  - `config/settings.py`
    - L6: `from urllib.parse import parse_qs, unquote, urlparse`
    - L75: `"apps.sales",`
    - L77: `"apps.invoices",`
    - L137: `raw_path = unquote(parsed.path)`
    - L167: `"NAME": unquote(parsed.path.lstrip("/")) or "sora_erp",`
  - `config/urls.py`
    - L12: `path("sales/", include("apps.sales.urls")),`
    - L14: `path("invoices/", include("apps.invoices.urls")),`
  - `docs/ARCHITECTURE.md`
    - L9: `├─ apps.<module>.urls      /sales/, /crm/, /invoices/, /accounts/,`
    - L30: `| `apps.sales` | Quotes, quote items, pipeline, reports |`
    - L32: `| `apps.invoices` | Invoice register, invoice detail, payments, printing |`
    - L40: `All business models live in `apps.core.models` (split by domain: `sales.py`,`
    - L52: `- users with sales access → `/sales/dashboard``
  - `docs/CPANEL_DEPLOYMENT.md`
    - L105: `--module SORA_SALES_CRM`
  - `docs/DATABASE.md`
    - L29: `| Sales | `quotes`, `quote_items`, `quote_followups`, `rfqs` |`
    - L30: `| Invoicing | `invoices`, `invoice_items`, `invoice_payments`, `credit_notes` |`
    - L48: `-- Quotes pointing at missing clients`
    - L49: `SELECT count(*) FROM quotes q`
    - L53: `-- Quote items without a quote`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L13: `- Django applications: core, sales, CRM, invoices, accounts, inventory,`
  - `docs/SETUP.md`
    - L120: `..\.venv\Scripts\python.exe manage.py bootstrap_admin --company-name "Local Workspace" --slug local --email owner@example.com --password-env VELLDOT_BOOTSTRAP_PASSWORD --module SORA_SALES_CRM`
  - `docs/SYSTEM_OVERVIEW.md`
    - L10: `need sales, CRM, finance, purchasing, inventory, HR, project management,`
    - L78: `- `/sales/`, `/crm/``
    - L79: `- `/invoices/`, `/accounts/``
    - L230: `- Quotes and quote items.`
    - L231: `- Sales pipeline.`
  - `docs/WINDOWS_SERVER_DEPLOYMENT.md`
    - L65: `--module SORA_SALES_CRM`
  - `scripts/build_velldot_documents.py`
    - L20: `SALES_PLAYBOOK,`
    - L250: `sales_sections = [`
    - L251: `("Sales playbook", [("bullets", SALES_PLAYBOOK)]),`
    - L255: `"Velldot-Sales-and-Marketing-Playbook.pdf",`
    - L256: `"Velldot Sales and Marketing Playbook",`

### Security
- Evidence found in 232 file(s).
  - `README.md`
    - L117: `..\.venv\Scripts\python.exe manage.py purge_security_logs --dry-run`
    - L125: ``purge_security_logs` removes login attempts and request audits older than the`
    - L126: ``security_audit_retention_days` platform setting. Pass `--days N` to override the`
    - L172: `module inventory, tenant isolation, licensing, security and limitations`
    - L182: `- eTIMS, OpenAI, Zoho and SSO pages store and validate configuration but do not make live external API calls in this build.`
  - `velldot_codebase_intelligence.py`
    - L72: `"security": ["mfa", "2fa", "otp", "csrf", "encryption", "security", "sso"],`
  - `agent/sora_asset_agent.py`
    - L4: `Collects hardware, storage, network, port, security and installed-software`
    - L372: `("esets", "ESET Server Security", "ESET"),`
    - L373: `("bdsecd", "Bitdefender Endpoint Security", "Bitdefender"),`
    - L374: `("kavfs", "Kaspersky Endpoint Security", "Kaspersky"),`
    - L375: `("masvc", "McAfee Endpoint Security", "McAfee"),`
  - `config/settings.py`
    - L33: `SORA_SECRET_ENCRYPTION_KEY = os.getenv("SORA_SECRET_ENCRYPTION_KEY", "")`
    - L51: `if not SORA_SECRET_ENCRYPTION_KEY:`
    - L53: `"SORA_SECRET_ENCRYPTION_KEY is required in production; it protects stored credentials."`
    - L93: `"django.middleware.security.SecurityMiddleware",`
    - L96: `"apps.core.middleware.SecurityHeadersMiddleware",`
  - `docs/ARCHITECTURE.md`
    - L18: ``apps.core.context_processors.sora` processor supplies:`
    - L102: `- `apps.core.context_processors` — the sidebar/search map. Add new module entries`
    - L123: `- Destructive actions are `POST` forms with `{% csrf_token %}`.`
    - L145: `6. Add sidebar/search entries in `build_menu` (`apps/core/context_processors.py`).`
    - L173: `preserve the stored value (SMTP, eTIMS, OpenAI, Zoho, SSO).`
  - `docs/CPANEL_DEPLOYMENT.md`
    - L54: `| `SORA_SECRET_ENCRYPTION_KEY` | Stable Fernet key; preserve the existing key if restoring encrypted credentials |`
    - L58: `| `CSRF_TRUSTED_ORIGINS` | `https://STAGING_HOSTNAME` |`
    - L70: `encryption key used to create them; otherwise reconnect those integrations.`
    - L130: `- Validate tenant isolation, workspace roles, MFA, billing callbacks,`
  - `docs/DATABASE.md`
    - L35: `| System | `company_settings`, `email_templates`, `sso_settings`, `audit_log`, `user_activity_log`, `api_keys`, `webhooks` |`
  - `docs/DATA_MIGRATION_REPORT.md`
    - L62: `PostgreSQL Row-Level Security is not enabled. Tenant isolation is therefore`
  - `docs/LICENSING_AND_INSTALLER_PLAN.md`
    - L83: `- `SORA_SECRET_ENCRYPTION_KEY``
    - L85: `- `CSRF_TRUSTED_ORIGINS``
    - L159: `- Add PostgreSQL Row-Level Security for defense in depth if a future`
  - `docs/PROJECT_AUDIT_REPORT.md`
    - L45: `fail closed for missing/weak secrets, missing allowed hosts and missing CSRF`
  - `docs/SETUP.md`
    - L75: `- `CSRF_TRUSTED_ORIGINS``
    - L137: `| `seed_settings` | Global email templates, SSO provider rows and integration defaults; `--force` refreshes template content | yes |`
  - `docs/SYSTEM_AUDIT_REPORT.md`
    - L74: `- POP3 security (`SSL/TLS`, `STARTTLS`, `None`)`
    - L138: `- POP3 password encryption.`
    - L144: `The suite includes tenant isolation, RBAC, workflow, encryption and migration`
    - L153: `- `security.W005`: HSTS include-subdomains is disabled.`
    - L154: `- `security.W021`: HSTS preload is disabled.`

## 4. Django models and fields

### `AccountForm` — `apps/accounts/forms.py`
- Fields not extracted by static scanner.

### `BankAccountForm` — `apps/accounts/forms.py`
- Fields not extracted by static scanner.

### `AssetCategoryForm` — `apps/assets/forms.py`
- Fields not extracted by static scanner.

### `AssetForm` — `apps/assets/forms.py`
- Fields not extracted by static scanner.

### `MaintenanceForm` — `apps/assets/forms.py`
- Fields not extracted by static scanner.

### `AssetCategory` — `apps/assets/models.py`
- `category_code`: `CharField`
- `category_name`: `CharField`
- `description`: `TextField`
- `useful_life_years`: `PositiveIntegerField`
- `depreciation_rate`: `DecimalField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `Asset` — `apps/assets/models.py`
- `asset_code`: `CharField`
- `name`: `CharField`
- `category`: `ForeignKey`
- `serial_number`: `CharField`
- `model_name`: `CharField`
- `manufacturer`: `CharField`
- `location`: `CharField`
- `purchase_date`: `DateField`
- `purchase_cost`: `DecimalField`
- `salvage_value`: `DecimalField`
- `useful_life_years`: `PositiveIntegerField`
- `depreciation_method`: `CharField`
- `depreciation_rate`: `DecimalField`
- `accumulated_depreciation`: `DecimalField`
- `status`: `CharField`
- `condition`: `CharField`
- `assigned_to`: `ForeignKey`
- `assigned_at`: `DateTimeField`
- `notes`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `AssetAssignment` — `apps/assets/models.py`
- `asset`: `ForeignKey`
- `employee`: `ForeignKey`
- `custodian_name`: `CharField`
- `assigned_by`: `IntegerField`
- `assigned_at`: `DateTimeField`
- `expected_return_date`: `DateField`
- `returned_at`: `DateTimeField`
- `condition_out`: `CharField`
- `condition_in`: `CharField`
- `notes`: `TextField`

### `AssetMaintenance` — `apps/assets/models.py`
- `asset`: `ForeignKey`
- `maintenance_type`: `CharField`
- `title`: `CharField`
- `description`: `TextField`
- `scheduled_date`: `DateField`
- `completed_date`: `DateField`
- `vendor`: `CharField`
- `cost`: `DecimalField`
- `status`: `CharField`
- `performed_by`: `ForeignKey`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `AssetDepreciation` — `apps/assets/models.py`
- `asset`: `ForeignKey`
- `period_date`: `DateField`
- `period_label`: `CharField`
- `amount`: `DecimalField`
- `accumulated_total`: `DecimalField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `AssetAgentEnrollmentToken` — `apps/assets/models.py`
- `label`: `CharField`
- `token_prefix`: `CharField`
- `token_hash`: `CharField`
- `expires_at`: `DateTimeField`
- `max_uses`: `PositiveIntegerField`
- `use_count`: `PositiveIntegerField`
- `is_revoked`: `BooleanField`
- `notes`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `last_used_at`: `DateTimeField`

### `AssetAgent` — `apps/assets/models.py`
- `machine_id`: `CharField`
- `hostname`: `CharField`
- `display_name`: `CharField`
- `os_family`: `CharField`
- `os_name`: `CharField`
- `os_version`: `CharField`
- `os_build`: `CharField`
- `architecture`: `CharField`
- `cpu_architecture`: `CharField`
- `agent_version`: `CharField`
- `secret_hash`: `CharField`
- `fingerprint`: `CharField`
- `provisioning_method`: `CharField`
- `token_version`: `PositiveIntegerField`
- `last_token_at`: `DateTimeField`
- `asset`: `OneToOneField`
- `manufacturer`: `CharField`
- `model_name`: `CharField`
- `serial_number`: `CharField`
- `cpu_model`: `CharField`
- `cpu_cores`: `PositiveIntegerField`
- `memory_total_mb`: `PositiveBigIntegerField`
- `disk_total_gb`: `DecimalField`
- `primary_ip`: `CharField`
- `logged_in_user`: `CharField`
- `mac_addresses`: `JSONField`
- `disk_serials`: `JSONField`
- `listening_ports`: `JSONField`
- `security`: `JSONField`
- `hardware`: `JSONField`
- `enrolled_at`: `DateTimeField`
- `last_seen_at`: `DateTimeField`
- `last_inventory_at`: `DateTimeField`
- `last_ip`: `CharField`
- `is_active`: `BooleanField`
- `enrolled_via`: `ForeignKey`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `AssetInventorySnapshot` — `apps/assets/models.py`
- `agent`: `ForeignKey`
- `collected_at`: `DateTimeField`
- `received_at`: `DateTimeField`
- `payload`: `JSONField`
- `software_count`: `PositiveIntegerField`
- `checksum`: `CharField`

### `AssetSoftware` — `apps/assets/models.py`
- `agent`: `ForeignKey`
- `name`: `CharField`
- `version`: `CharField`
- `publisher`: `CharField`
- `source`: `CharField`
- `installed_on`: `DateField`
- `first_seen_at`: `DateTimeField`
- `last_seen_at`: `DateTimeField`

### `AssetAgentEvent` — `apps/assets/models.py`
- `agent`: `ForeignKey`
- `enrollment_token`: `ForeignKey`
- `kind`: `CharField`
- `detail`: `TextField`
- `actor_user_id`: `IntegerField`
- `ip_address`: `CharField`
- `created_at`: `DateTimeField`

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/assets/models.py`
- Fields not extracted by static scanner.

### `TenantScopedModel` — `apps/core/tenancy.py`
- `tenant`: `ForeignKey`

### `ClientForm` — `apps/crm/forms.py`
- Fields not extracted by static scanner.

### `VendorForm` — `apps/crm/forms.py`
- Fields not extracted by static scanner.

### `TicketForm` — `apps/helpdesk/forms.py`
- Fields not extracted by static scanner.

### `HelpdeskTeamForm` — `apps/helpdesk/forms.py`
- Fields not extracted by static scanner.

### `ContractForm` — `apps/helpdesk/forms.py`
- Fields not extracted by static scanner.

### `HealthCheckForm` — `apps/helpdesk/forms.py`
- Fields not extracted by static scanner.

### `HelpdeskMailboxForm` — `apps/helpdesk/forms.py`
- Fields not extracted by static scanner.

### `HelpdeskSurveyForm` — `apps/helpdesk/forms.py`
- Fields not extracted by static scanner.

### `RoutingRuleForm` — `apps/helpdesk/forms.py`
- Fields not extracted by static scanner.

### `TicketReply` — `apps/helpdesk/models.py`
- `ticket`: `ForeignKey`
- `author`: `ForeignKey`
- `body`: `TextField`
- `channel`: `CharField`
- `is_internal`: `BooleanField`
- `created_at`: `DateTimeField`

### `HelpdeskSetting` — `apps/helpdesk/models.py`
- `mailbox_identity`: `ForeignKey`
- `mailbox_active`: `BooleanField`
- `auto_reply`: `BooleanField`
- `auto_assign`: `BooleanField`
- `notify_client`: `BooleanField`
- `default_contract`: `ForeignKey`
- `status_link_days`: `PositiveIntegerField`
- `survey_enabled`: `BooleanField`
- `survey_title`: `CharField`
- `survey_intro`: `TextField`
- `survey_rating_label`: `CharField`
- `survey_comment_label`: `CharField`
- `survey_comment_enabled`: `BooleanField`
- `survey_thanks`: `TextField`
- `last_polled_at`: `DateTimeField`
- `last_poll_error`: `TextField`
- `last_uid`: `BigIntegerField`
- `last_pop_uid`: `CharField`
- `uid_validity`: `BigIntegerField`
- `updated_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `HelpdeskSlaPolicy` — `apps/helpdesk/models.py`
- `priority`: `CharField`
- `response_minutes`: `PositiveIntegerField`
- `resolution_minutes`: `PositiveIntegerField`
- `is_active`: `BooleanField`
- `updated_at`: `DateTimeField`

### `HelpdeskAgent` — `apps/helpdesk/models.py`
- `employee_id`: `IntegerField`
- `is_active`: `BooleanField`
- `last_assigned_at`: `DateTimeField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `HelpdeskTeam` — `apps/helpdesk/models.py`
- `name`: `CharField`
- `description`: `TextField`
- `is_active`: `BooleanField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `HelpdeskTeamMember` — `apps/helpdesk/models.py`
- `team`: `ForeignKey`
- `employee_id`: `IntegerField`
- `created_at`: `DateTimeField`

### `HelpdeskRoutingRule` — `apps/helpdesk/models.py`
- `name`: `CharField`
- `order`: `PositiveIntegerField`
- `is_active`: `BooleanField`
- `match_channel`: `CharField`
- `keywords`: `TextField`
- `from_contains`: `CharField`
- `set_priority`: `CharField`
- `set_category`: `CharField`
- `team_id`: `IntegerField`
- `assignee_id`: `IntegerField`
- `round_robin`: `BooleanField`
- `notify_client`: `BooleanField`
- `stop_processing`: `BooleanField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `HelpdeskInboundMessage` — `apps/helpdesk/models.py`
- `message_id`: `CharField`
- `mailbox`: `ForeignKey`
- `ticket`: `ForeignKey`
- `sender_email`: `EmailField`
- `subject`: `CharField`
- `status`: `CharField`
- `detail`: `TextField`
- `received_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `HelpdeskEvent` — `apps/helpdesk/models.py`
- `ticket`: `ForeignKey`
- `kind`: `CharField`
- `detail`: `TextField`
- `actor_user_id`: `IntegerField`
- `created_at`: `DateTimeField`

### `HelpdeskSurveyResponse` — `apps/helpdesk/models.py`
- `ticket`: `OneToOneField`
- `rating`: `PositiveSmallIntegerField`
- `comment`: `TextField`
- `submitted_at`: `DateTimeField`
- `ip_address`: `CharField`
- `user_agent`: `CharField`

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/helpdesk/models.py`
- Fields not extracted by static scanner.

### `EmployeeForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `DepartmentForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `PositionForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `LeaveTypeForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `LeaveRequestForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `OvertimeRequestForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `ApproverForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `PerformanceReviewForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `GoalForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `JobPostingForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `CandidateForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `InterviewForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `InterviewFeedbackForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `PayrollPeriodForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `TrainingProgramForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `SuccessionPlanForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `WellnessCheckinForm` — `apps/hr/forms.py`
- Fields not extracted by static scanner.

### `ProductForm` — `apps/inventory/forms.py`
- Fields not extracted by static scanner.

### `CategoryForm` — `apps/inventory/forms.py`
- Fields not extracted by static scanner.

### `StockAdjustmentForm` — `apps/inventory/forms.py`
- Fields not extracted by static scanner.

### `StockTransferForm` — `apps/inventory/forms.py`
- Fields not extracted by static scanner.

### `InvoiceForm` — `apps/invoices/forms.py`
- Fields not extracted by static scanner.

### `PosPaymentMethod` — `apps/pos/models.py`
- `code`: `CharField`
- `label`: `CharField`
- `etims_code`: `CharField`
- `is_cash`: `BooleanField`
- `is_credit`: `BooleanField`
- `requires_reference`: `BooleanField`
- `enabled`: `BooleanField`
- `sort_order`: `IntegerField`
- `account_code`: `CharField`

### `PosSession` — `apps/pos/models.py`
- `session_number`: `CharField`
- `terminal_name`: `CharField`
- `opened_by`: `IntegerField`
- `opened_at`: `DateTimeField`
- `opening_float`: `DecimalField`
- `closed_by`: `IntegerField`
- `closed_at`: `DateTimeField`
- `closing_float`: `DecimalField`
- `expected_cash`: `DecimalField`
- `cash_variance`: `DecimalField`
- `status`: `CharField`
- `notes`: `TextField`

### `PosSessionOperator` — `apps/pos/models.py`
- `session`: `ForeignKey`
- `user_id`: `IntegerField`
- `joined_at`: `DateTimeField`
- `last_seen_at`: `DateTimeField`
- `left_at`: `DateTimeField`
- `end_reason`: `CharField`
- `joined_by`: `IntegerField`
- `ended_by`: `IntegerField`

### `PosCashierPin` — `apps/pos/models.py`
- `user_id`: `IntegerField`
- `pin_hash`: `CharField`
- `failed_attempts`: `PositiveIntegerField`
- `locked_until`: `DateTimeField`
- `updated_by`: `IntegerField`
- `updated_at`: `DateTimeField`

### `PosSale` — `apps/pos/models.py`
- `sale_number`: `CharField`
- `session`: `ForeignKey`
- `client`: `ForeignKey`
- `customer_name`: `CharField`
- `customer_phone`: `CharField`
- `subtotal`: `DecimalField`
- `discount_amount`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total_amount`: `DecimalField`
- `amount_paid`: `DecimalField`
- `change_amount`: `DecimalField`
- `status`: `CharField`
- `cashier`: `IntegerField`
- `operator`: `ForeignKey`
- `invoice`: `ForeignKey`
- `client_reference`: `CharField`
- `refunded_amount`: `DecimalField`
- `notes`: `TextField`
- `created_at`: `DateTimeField`

### `PosSaleItem` — `apps/pos/models.py`
- `sale`: `ForeignKey`
- `product`: `ForeignKey`
- `description`: `CharField`
- `quantity`: `DecimalField`
- `unit_price`: `DecimalField`
- `tax_rate`: `DecimalField`
- `line_total`: `DecimalField`

### `PosPayment` — `apps/pos/models.py`
- `sale`: `ForeignKey`
- `method`: `CharField`
- `amount`: `DecimalField`
- `reference`: `CharField`
- `created_at`: `DateTimeField`

### `PosRefund` — `apps/pos/models.py`
- `refund_number`: `CharField`
- `sale`: `ForeignKey`
- `session`: `ForeignKey`
- `operator`: `ForeignKey`
- `method`: `CharField`
- `reference`: `CharField`
- `idempotency_key`: `CharField`
- `reason`: `CharField`
- `subtotal`: `DecimalField`
- `discount_amount`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total_amount`: `DecimalField`
- `refunded_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `PosRefundItem` — `apps/pos/models.py`
- `refund`: `ForeignKey`
- `sale_item`: `ForeignKey`
- `description`: `CharField`
- `quantity`: `DecimalField`
- `unit_price`: `DecimalField`
- `tax_rate`: `DecimalField`
- `line_total`: `DecimalField`
- `restock`: `BooleanField`

### `PosShiftReport` — `apps/pos/models.py`
- `session`: `OneToOneField`
- `opened_at`: `DateTimeField`
- `closed_at`: `DateTimeField`
- `opened_by`: `IntegerField`
- `closed_by`: `IntegerField`
- `opening_float`: `DecimalField`
- `expected_cash`: `DecimalField`
- `counted_cash`: `DecimalField`
- `variance`: `DecimalField`
- `payload`: `JSONField`
- `created_at`: `DateTimeField`

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/pos/models.py`
- Fields not extracted by static scanner.

### `ProjectForm` — `apps/project_management/forms.py`
- Fields not extracted by static scanner.

### `TaskForm` — `apps/project_management/forms.py`
- Fields not extracted by static scanner.

### `MomForm` — `apps/project_management/forms.py`
- Fields not extracted by static scanner.

### `ChangeRequestForm` — `apps/project_management/forms.py`
- Fields not extracted by static scanner.

### `SlaContractForm` — `apps/project_management/forms.py`
- Fields not extracted by static scanner.

### `SlaTicketForm` — `apps/project_management/forms.py`
- Fields not extracted by static scanner.

### `PurchaseOrderForm` — `apps/purchasing/forms.py`
- Fields not extracted by static scanner.

### `SupplierBillForm` — `apps/purchasing/forms.py`
- Fields not extracted by static scanner.

### `SupplierPaymentForm` — `apps/purchasing/forms.py`
- Fields not extracted by static scanner.

### `RequestForQuotationForm` — `apps/purchasing/forms.py`
- Fields not extracted by static scanner.

### `TenantProfileForm` — `apps/saas/forms.py`
- Fields not extracted by static scanner.

### `CloudTenantEditForm` — `apps/saas/forms.py`
- Fields not extracted by static scanner.

### `AnnouncementForm` — `apps/saas/forms.py`
- Fields not extracted by static scanner.

### `SalesLeadForm` — `apps/saas/forms.py`
- Fields not extracted by static scanner.

### `SalesLeadUpdateForm` — `apps/saas/forms.py`
- Fields not extracted by static scanner.

### `SaasModule` — `apps/saas/models.py`
- `code`: `CharField`
- `name`: `CharField`
- `brand_name`: `CharField`
- `description`: `TextField`
- `icon`: `CharField`
- `nav_key`: `CharField`
- `landing_route`: `CharField`
- `route_prefixes`: `JSONField`
- `monthly_price`: `DecimalField`
- `is_core`: `BooleanField`
- `is_available`: `BooleanField`
- `sort_order`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `TenantLicense` — `apps/saas/models.py`
- `license_id`: `UUIDField`
- `tenant`: `ForeignKey`
- `organization_name`: `CharField`
- `organization_email`: `EmailField`
- `module_codes`: `JSONField`
- `max_users`: `IntegerField`
- `valid_from`: `DateTimeField`
- `valid_until`: `DateTimeField`
- `status`: `CharField`
- `payload`: `TextField`
- `signature`: `CharField`
- `signing_secret_encrypted`: `TextField`
- `machine_fingerprint`: `CharField`
- `activated_at`: `DateTimeField`
- `issued_by`: `ForeignKey`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `LicenseAuditLog` — `apps/saas/models.py`
- `license`: `ForeignKey`
- `tenant`: `ForeignKey`
- `actor`: `ForeignKey`
- `action`: `CharField`
- `details`: `TextField`
- `ip_address`: `CharField`
- `user_agent`: `CharField`
- `created_at`: `DateTimeField`

### `SaasPlan` — `apps/saas/models.py`
- `code`: `CharField`
- `name`: `CharField`
- `tagline`: `CharField`
- `description`: `TextField`
- `monthly_price`: `DecimalField`
- `yearly_price`: `DecimalField`
- `max_users`: `IntegerField`
- `included_modules`: `JSONField`
- `features`: `JSONField`
- `is_public`: `BooleanField`
- `is_active`: `BooleanField`
- `sort_order`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `Tenant` — `apps/saas/models.py`
- `company_name`: `CharField`
- `slug`: `SlugField`
- `admin_email`: `EmailField`
- `phone_number`: `CharField`
- `brand_name`: `CharField`
- `logo_url`: `CharField`
- `primary_color`: `CharField`
- `currency`: `CharField`
- `timezone_name`: `CharField`
- `plan`: `ForeignKey`
- `billing_cycle`: `CharField`
- `status`: `CharField`
- `trial_starts_at`: `DateTimeField`
- `trial_ends_at`: `DateTimeField`
- `subscription_starts_at`: `DateTimeField`
- `subscription_ends_at`: `DateTimeField`
- `grace_ends_at`: `DateTimeField`
- `max_users`: `IntegerField`
- `is_demo`: `BooleanField`
- `notes`: `TextField`
- `suspended_reason`: `CharField`
- `activated_at`: `DateTimeField`
- `suspended_at`: `DateTimeField`
- `cancelled_at`: `DateTimeField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `TenantDomain` — `apps/saas/models.py`
- `tenant`: `ForeignKey`
- `hostname`: `CharField`
- `is_primary`: `BooleanField`
- `status`: `CharField`
- `verification_token`: `CharField`
- `last_checked_at`: `DateTimeField`
- `verified_at`: `DateTimeField`
- `last_verified_at`: `DateTimeField`
- `last_error`: `CharField`
- `check_count`: `PositiveIntegerField`
- `consecutive_failures`: `PositiveIntegerField`
- `created_by`: `ForeignKey`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `TenantMembership` — `apps/saas/models.py`
- `tenant`: `ForeignKey`
- `user`: `ForeignKey`
- `role`: `CharField`
- `status`: `CharField`
- `invited_by`: `ForeignKey`
- `joined_at`: `DateTimeField`
- `last_seen_at`: `DateTimeField`

### `TenantModule` — `apps/saas/models.py`
- `tenant`: `ForeignKey`
- `module`: `ForeignKey`
- `is_enabled`: `BooleanField`
- `source`: `CharField`
- `enabled_at`: `DateTimeField`
- `disabled_at`: `DateTimeField`
- `valid_until`: `DateTimeField`
- `granted_by`: `ForeignKey`
- `note`: `CharField`

### `TenantPayment` — `apps/saas/models.py`
- `tenant`: `ForeignKey`
- `plan`: `ForeignKey`
- `amount`: `DecimalField`
- `currency`: `CharField`
- `method`: `CharField`
- `reference`: `CharField`
- `status`: `CharField`
- `billing_cycle`: `CharField`
- `period_start`: `DateField`
- `period_end`: `DateField`
- `notes`: `TextField`
- `gateway_checkout_id`: `CharField`
- `gateway_payload`: `JSONField`
- `recorded_by`: `ForeignKey`
- `paid_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `Announcement` — `apps/saas/models.py`
- `title`: `CharField`
- `body`: `TextField`
- `level`: `CharField`
- `audience`: `CharField`
- `is_active`: `BooleanField`
- `is_dismissible`: `BooleanField`
- `starts_at`: `DateTimeField`
- `ends_at`: `DateTimeField`
- `send_email`: `BooleanField`
- `created_by`: `ForeignKey`
- `created_at`: `DateTimeField`

### `AnnouncementDismissal` — `apps/saas/models.py`
- `announcement`: `ForeignKey`
- `user`: `ForeignKey`
- `dismissed_at`: `DateTimeField`

### `PlatformSetting` — `apps/saas/models.py`
- `key`: `CharField`
- `value`: `TextField`
- `value_type`: `CharField`
- `group`: `CharField`
- `label`: `CharField`
- `help_text`: `CharField`
- `sort_order`: `IntegerField`
- `updated_at`: `DateTimeField`
- `updated_by`: `ForeignKey`

### `ImpersonationLog` — `apps/saas/models.py`
- `platform_admin`: `ForeignKey`
- `tenant`: `ForeignKey`
- `target_user`: `ForeignKey`
- `reason`: `CharField`
- `ip_address`: `CharField`
- `user_agent`: `TextField`
- `started_at`: `DateTimeField`
- `ended_at`: `DateTimeField`

### `TenantAuditLog` — `apps/saas/models.py`
- `tenant`: `ForeignKey`
- `actor`: `ForeignKey`
- `action`: `CharField`
- `details`: `TextField`
- `ip_address`: `CharField`
- `created_at`: `DateTimeField`

### `SalesLead` — `apps/saas/models.py`
- `name`: `CharField`
- `company`: `CharField`
- `email`: `EmailField`
- `phone`: `CharField`
- `country`: `CharField`
- `modules`: `JSONField`
- `message`: `TextField`
- `source`: `CharField`
- `status`: `CharField`
- `owner`: `ForeignKey`
- `notes`: `TextField`
- `next_follow_up`: `DateField`
- `tenant`: `ForeignKey`
- `ip_address`: `CharField`
- `user_agent`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `SalesLeadActivity` — `apps/saas/models.py`
- `lead`: `ForeignKey`
- `actor`: `ForeignKey`
- `kind`: `CharField`
- `note`: `TextField`
- `created_at`: `DateTimeField`

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/saas/models.py`
- Fields not extracted by static scanner.

### `UserForm` — `apps/settings_center/forms.py`
- Fields not extracted by static scanner.

### `RoleForm` — `apps/settings_center/forms.py`
- Fields not extracted by static scanner.

### `EmailTemplateForm` — `apps/settings_center/forms.py`
- Fields not extracted by static scanner.

### `PosPaymentMethodForm` — `apps/settings_center/forms.py`
- Fields not extracted by static scanner.

### `EmailIdentityForm` — `apps/settings_center/forms.py`
- Fields not extracted by static scanner.

### `ModuleAccessGrantForm` — `apps/settings_center/forms.py`
- Fields not extracted by static scanner.

### `SignatureTemplateForm` — `apps/signatures/forms.py`
- Fields not extracted by static scanner.

### `SignatureBannerForm` — `apps/signatures/forms.py`
- Fields not extracted by static scanner.

### `EmployeeSignatureForm` — `apps/signatures/forms.py`
- Fields not extracted by static scanner.

### `IntegrationForm` — `apps/signatures/forms.py`
- Fields not extracted by static scanner.

### `WalletDesignForm` — `apps/signatures/forms.py`
- Fields not extracted by static scanner.

### `SignatureAsset` — `apps/signatures/models.py`
- `kind`: `CharField`
- `file_path`: `CharField`
- `original_name`: `CharField`
- `content_type`: `CharField`
- `byte_size`: `PositiveIntegerField`
- `width`: `PositiveIntegerField`
- `height`: `PositiveIntegerField`
- `public_token`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `SignatureBanner` — `apps/signatures/models.py`
- `name`: `CharField`
- `campaign`: `CharField`
- `image`: `ForeignKey`
- `alt_text`: `CharField`
- `link_url`: `URLField`
- `starts_at`: `DateTimeField`
- `ends_at`: `DateTimeField`
- `weight`: `PositiveSmallIntegerField`
- `status`: `CharField`
- `click_count`: `PositiveIntegerField`
- `impression_count`: `PositiveIntegerField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `SignatureTemplate` — `apps/signatures/models.py`
- `name`: `CharField`
- `description`: `CharField`
- `layout`: `CharField`
- `html_template`: `TextField`
- `text_template`: `TextField`
- `accent_color`: `CharField`
- `ink_color`: `CharField`
- `background_color`: `CharField`
- `font_family`: `CharField`
- `logo`: `ForeignKey`
- `default_banner`: `ForeignKey`
- `version`: `PositiveIntegerField`
- `is_default`: `BooleanField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `SignatureIntegration` — `apps/signatures/models.py`
- `provider`: `CharField`
- `display_name`: `CharField`
- `client_id`: `CharField`
- `directory_id`: `CharField`
- `client_secret`: `TextField`
- `refresh_token`: `TextField`
- `account_email`: `CharField`
- `scope`: `TextField`
- `graph_signature_path`: `CharField`
- `bridge_url`: `URLField`
- `bridge_secret`: `TextField`
- `auto_deploy`: `BooleanField`
- `status`: `CharField`
- `last_error`: `TextField`
- `last_connected_at`: `DateTimeField`
- `last_synced_at`: `DateTimeField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `WalletDesign` — `apps/signatures/models.py`
- `name`: `CharField`
- `platform`: `CharField`
- `style`: `CharField`
- `logo_text`: `CharField`
- `organization_name`: `CharField`
- `description`: `CharField`
- `background_color`: `CharField`
- `foreground_color`: `CharField`
- `label_color`: `CharField`
- `logo`: `ForeignKey`
- `fields`: `JSONField`
- `is_default`: `BooleanField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `EmployeeSignature` — `apps/signatures/models.py`
- `employee`: `ForeignKey`
- `user_id`: `IntegerField`
- `template`: `ForeignKey`
- `banner`: `ForeignKey`
- `display_name`: `CharField`
- `job_title`: `CharField`
- `email`: `EmailField`
- `phone`: `CharField`
- `website`: `URLField`
- `calendar_url`: `URLField`
- `pronouns`: `CharField`
- `tagline`: `CharField`
- `public_token`: `CharField`
- `public_enabled`: `BooleanField`
- `reveal_mode`: `CharField`
- `card_headline`: `CharField`
- `card_bio`: `TextField`
- `card_accent`: `CharField`
- `card_background`: `CharField`
- `card_text`: `CharField`
- `avatar`: `ForeignKey`
- `signature_status`: `CharField`
- `sync_state`: `CharField`
- `sync_revision`: `PositiveIntegerField`
- `deployed_version`: `PositiveIntegerField`
- `content_hash`: `CharField`
- `last_deployed_at`: `DateTimeField`
- `last_error`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `SignatureDeployment` — `apps/signatures/models.py`
- `assignment`: `ForeignKey`
- `provider`: `CharField`
- `action`: `CharField`
- `status`: `CharField`
- `message`: `TextField`
- `response_code`: `IntegerField`
- `duration_ms`: `PositiveIntegerField`
- `actor_id`: `IntegerField`
- `ip_address`: `CharField`
- `user_agent`: `TextField`
- `template_version`: `PositiveIntegerField`
- `content_hash`: `CharField`
- `created_at`: `DateTimeField`

### `SignatureSyncTask` — `apps/signatures/models.py`
- `assignment`: `ForeignKey`
- `trigger`: `CharField`
- `reason`: `CharField`
- `status`: `CharField`
- `attempts`: `PositiveSmallIntegerField`
- `available_at`: `DateTimeField`
- `last_error`: `TextField`
- `actor_id`: `IntegerField`
- `created_at`: `DateTimeField`
- `processed_at`: `DateTimeField`

### `PublicCardEvent` — `apps/signatures/models.py`
- `assignment`: `ForeignKey`
- `event`: `CharField`
- `ip_hash`: `CharField`
- `user_agent`: `CharField`
- `referer`: `CharField`
- `detail`: `CharField`
- `created_at`: `DateTimeField`

### `WalletPass` — `apps/signatures/models.py`
- `assignment`: `ForeignKey`
- `platform`: `CharField`
- `design`: `ForeignKey`
- `serial`: `CharField`
- `auth_token`: `TextField`
- `status`: `CharField`
- `update_tag`: `PositiveIntegerField`
- `google_object_id`: `CharField`
- `download_count`: `PositiveIntegerField`
- `last_built_at`: `DateTimeField`
- `last_error`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `WalletDeviceRegistration` — `apps/signatures/models.py`
- `pass_record`: `ForeignKey`
- `device_library_identifier`: `CharField`
- `push_token`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `Meta` — `apps/signatures/models.py`
- Fields not extracted by static scanner.

### `ChartOfAccount` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `account_code`: `CharField`
- `account_name`: `CharField`
- `account_type`: `CharField`
- `normal_balance`: `CharField`
- `description`: `TextField`
- `parent_account_id`: `IntegerField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `level`: `IntegerField`
- `is_header`: `SmallIntegerField`
- `opening_balance`: `DecimalField`
- `current_balance`: `DecimalField`
- `parent_id`: `IntegerField`
- `hierarchy_level`: `IntegerField`
- `is_active`: `SmallIntegerField`

### `JournalEntry` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `entry_number`: `CharField`
- `entry_date`: `DateField`
- `description`: `TextField`
- `reference`: `CharField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `posted_at`: `DateTimeField`
- `posted_by`: `IntegerField`
- `entry_type_id`: `IntegerField`
- `is_recurring`: `SmallIntegerField`
- `recurring_frequency`: `CharField`
- `recurring_end_date`: `DateField`
- `is_reversing`: `SmallIntegerField`
- `reversal_date`: `DateField`
- `attachment`: `CharField`
- `approved_by`: `IntegerField`
- `approved_at`: `DateTimeField`

### `JournalEntryLine` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `journal_entry_id`: `IntegerField`
- `account_id`: `IntegerField`
- `entry_type`: `CharField`
- `amount`: `DecimalField`
- `description`: `TextField`
- `project_id`: `IntegerField`
- `created_at`: `DateTimeField`

### `JournalEntryType` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `name`: `CharField`
- `code`: `CharField`
- `is_system`: `SmallIntegerField`
- `is_recurring`: `SmallIntegerField`

### `FiscalYear` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `year_name`: `CharField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `status`: `CharField`
- `is_current`: `SmallIntegerField`
- `created_at`: `DateTimeField`

### `FiscalPeriod` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `fiscal_year_id`: `IntegerField`
- `period_number`: `IntegerField`
- `period_name`: `CharField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `Budget` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `budget_name`: `CharField`
- `fiscal_year_id`: `IntegerField`
- `description`: `TextField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `account_id`: `IntegerField`
- `amount`: `DecimalField`
- `fiscal_year`: `IntegerField`
- `updated_at`: `DateTimeField`

### `BudgetLine` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `budget_id`: `IntegerField`
- `account_id`: `IntegerField`
- `period_id`: `IntegerField`
- `budget_amount`: `DecimalField`
- `actual_amount`: `DecimalField`
- `variance`: `DecimalField`
- `created_at`: `DateTimeField`

### `FixedAsset` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `asset_code`: `CharField`
- `asset_name`: `CharField`
- `asset_category`: `CharField`
- `purchase_date`: `DateField`
- `purchase_cost`: `DecimalField`
- `salvage_value`: `DecimalField`
- `useful_life_years`: `IntegerField`
- `depreciation_method`: `CharField`
- `current_value`: `DecimalField`
- `accumulated_depreciation`: `DecimalField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `DepreciationEntry` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `asset_id`: `IntegerField`
- `period_id`: `IntegerField`
- `depreciation_amount`: `DecimalField`
- `journal_entry_id`: `IntegerField`
- `created_at`: `DateTimeField`

### `BankAccount` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `bank_name`: `CharField`
- `branch`: `CharField`
- `account_name`: `CharField`
- `account_number`: `CharField`
- `swift_code`: `CharField`
- `currency`: `CharField`
- `is_default`: `SmallIntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `account_currency`: `CharField`
- `opening_balance`: `DecimalField`

### `BankStatement` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `bank_account_id`: `IntegerField`
- `statement_date`: `DateField`
- `opening_balance`: `DecimalField`
- `closing_balance`: `DecimalField`
- `uploaded_at`: `DateTimeField`
- `reconciled_at`: `DateTimeField`
- `status`: `CharField`

### `BankStatementLine` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `statement_id`: `IntegerField`
- `transaction_date`: `DateField`
- `description`: `TextField`
- `debit`: `DecimalField`
- `credit`: `DecimalField`
- `reference`: `CharField`
- `journal_entry_id`: `IntegerField`
- `is_reconciled`: `SmallIntegerField`

### `BankRule` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `bank_account_id`: `IntegerField`
- `rule_name`: `CharField`
- `description_contains`: `CharField`
- `amount_min`: `DecimalField`
- `amount_max`: `DecimalField`
- `transaction_type`: `CharField`
- `action_type`: `CharField`
- `action_value`: `CharField`
- `priority`: `IntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `TaxJurisdiction` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `country`: `CharField`
- `state`: `CharField`
- `tax_rate`: `DecimalField`

### `TaxRate` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `tax_code`: `CharField`
- `tax_name`: `CharField`
- `tax_rate`: `DecimalField`
- `tax_type`: `CharField`
- `is_default`: `SmallIntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `TaxRule` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `tax_code`: `CharField`
- `tax_name`: `CharField`
- `rate`: `DecimalField`
- `compound_with`: `CharField`
- `applies_to`: `CharField`
- `is_recoverable`: `SmallIntegerField`

### `RecurringJournal` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `name`: `CharField`
- `description`: `TextField`
- `frequency`: `CharField`
- `day_of_month`: `IntegerField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `last_posted`: `DateField`
- `next_post_date`: `DateField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `RecurringJournalLine` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `recurring_journal_id`: `IntegerField`
- `account_id`: `IntegerField`
- `entry_type`: `CharField`
- `amount`: `DecimalField`
- `description`: `TextField`

### `CashFlowForecast` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `forecast_date`: `DateField`
- `opening_balance`: `DecimalField`
- `projected_inflows`: `DecimalField`
- `projected_outflows`: `DecimalField`
- `closing_balance`: `DecimalField`
- `confidence_level`: `DecimalField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `CashFlowScenario` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `name`: `CharField`
- `description`: `TextField`
- `adjustments`: `TextField`
- `created_at`: `DateTimeField`

### `AiAnomalyDetection` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `transaction_type`: `CharField`
- `transaction_id`: `IntegerField`
- `anomaly_score`: `DecimalField`
- `reason`: `TextField`
- `is_reviewed`: `SmallIntegerField`
- `detected_at`: `DateTimeField`

### `AiTransactionCategory` — `apps/core/models/accounting.py`
- `id`: `AutoField`
- `description_pattern`: `CharField`
- `predicted_account_id`: `IntegerField`
- `confidence`: `DecimalField`
- `times_used`: `IntegerField`
- `created_at`: `DateTimeField`

### `Client` — `apps/core/models/crm.py`
- `id`: `AutoField`
- `client_code`: `CharField`
- `company_name`: `CharField`
- `contact_person`: `CharField`
- `email`: `CharField`
- `phone`: `CharField`
- `address`: `TextField`
- `city`: `CharField`
- `country`: `CharField`
- `tax_id`: `CharField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `deleted_at`: `DateTimeField`

### `Vendor` — `apps/core/models/crm.py`
- `id`: `AutoField`
- `vendor_code`: `CharField`
- `company_name`: `CharField`
- `contact_person`: `CharField`
- `email`: `CharField`
- `phone`: `CharField`
- `address`: `TextField`
- `city`: `CharField`
- `country`: `CharField`
- `tax_id`: `CharField`
- `payment_terms`: `IntegerField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `deleted_at`: `DateTimeField`

### `VendorQuotation` — `apps/core/models/crm.py`
- `id`: `AutoField`
- `rfq_id`: `IntegerField`
- `vendor_id`: `IntegerField`
- `quotation_number`: `CharField`
- `quotation_date`: `DateField`
- `valid_until`: `DateField`
- `subtotal`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total_amount`: `DecimalField`
- `notes`: `TextField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `VendorQuotationItem` — `apps/core/models/crm.py`
- `id`: `AutoField`
- `vendor_quotation_id`: `IntegerField`
- `rfq_item_id`: `IntegerField`
- `unit_price`: `DecimalField`
- `total`: `DecimalField`
- `notes`: `TextField`

### `DocumentAiCategory` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `category_name`: `CharField`
- `created_at`: `DateTimeField`

### `DocumentApproval` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `workflow_instance_id`: `IntegerField`
- `step_number`: `IntegerField`
- `approver_id`: `IntegerField`
- `status`: `CharField`
- `comments`: `TextField`
- `created_at`: `DateTimeField`
- `approved_at`: `DateTimeField`
- `rejected_at`: `DateTimeField`

### `DocumentAuditLog` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `document_id`: `IntegerField`
- `action`: `CharField`
- `details`: `TextField`
- `user_id`: `IntegerField`
- `created_at`: `DateTimeField`

### `DocumentCategory` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `name`: `CharField`
- `parent_id`: `IntegerField`
- `color`: `CharField`

### `DocumentShare` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `document_id`: `IntegerField`
- `share_token`: `CharField`
- `shared_with_type`: `CharField`
- `shared_with_id`: `IntegerField`
- `permission`: `CharField`
- `expires_at`: `DateTimeField`
- `revoked`: `BooleanField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `revoked_at`: `DateTimeField`

### `DocumentTag` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `document_id`: `IntegerField`
- `tag_name`: `CharField`
- `confidence`: `DecimalField`
- `created_at`: `DateTimeField`

### `DocumentTemplate` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `name`: `CharField`
- `template_type`: `CharField`
- `content`: `TextField`
- `variables`: `TextField`
- `is_active`: `BooleanField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `DocumentVersion` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `document_id`: `IntegerField`
- `file_name`: `CharField`
- `file_path`: `CharField`
- `file_size`: `IntegerField`
- `mime_type`: `CharField`
- `version_number`: `IntegerField`
- `version_note`: `TextField`
- `uploaded_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `DocumentWorkflow` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `name`: `CharField`
- `description`: `TextField`
- `steps`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `DocumentWorkflowInstance` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `document_id`: `IntegerField`
- `workflow_id`: `IntegerField`
- `current_step`: `IntegerField`
- `status`: `CharField`
- `initiated_by`: `IntegerField`
- `initiated_at`: `DateTimeField`
- `completed_at`: `DateTimeField`

### `GeneratedDocument` — `apps/core/models/documents.py`
- `id`: `AutoField`
- `template_id`: `IntegerField`
- `document_id`: `IntegerField`
- `generated_data`: `TextField`
- `generated_by`: `IntegerField`
- `generated_at`: `DateTimeField`

### `EtimsSubmission` — `apps/core/models/etims.py`
- `document_type`: `CharField`
- `document_number`: `CharField`
- `pos_sale`: `ForeignKey`
- `pos_refund`: `ForeignKey`
- `etims_invoice_no`: `BigIntegerField`
- `invoice`: `ForeignKey`
- `status`: `CharField`
- `attempts`: `IntegerField`
- `last_error`: `TextField`
- `next_attempt_at`: `DateTimeField`
- `submitted_at`: `DateTimeField`
- `kra_receipt_number`: `CharField`
- `kra_internal_data`: `TextField`
- `kra_receipt_signature`: `TextField`
- `kra_qr_url`: `TextField`
- `response_code`: `CharField`
- `payload`: `JSONField`
- `response`: `JSONField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `Department` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `department_code`: `CharField`
- `department_name`: `CharField`
- `description`: `TextField`
- `manager_id`: `IntegerField`
- `parent_department_id`: `IntegerField`
- `budget`: `DecimalField`
- `cost_center`: `CharField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `Position` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `position_code`: `CharField`
- `position_name`: `CharField`
- `job_description`: `TextField`
- `responsibilities`: `TextField`
- `qualifications`: `TextField`
- `required_skills`: `TextField`
- `job_family`: `CharField`
- `job_grade`: `CharField`
- `minimum_salary`: `DecimalField`
- `maximum_salary`: `DecimalField`
- `salary_grade`: `CharField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `Employee` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_code`: `CharField`
- `national_id`: `CharField`
- `first_name`: `CharField`
- `last_name`: `CharField`
- `middle_name`: `CharField`
- `email`: `CharField`
- `personal_email`: `CharField`
- `phone`: `CharField`
- `alternative_phone`: `CharField`
- `date_of_birth`: `DateField`
- `gender`: `CharField`
- `marital_status`: `CharField`
- `nationality`: `CharField`
- `address`: `TextField`
- `city`: `CharField`
- `state`: `CharField`
- `postal_code`: `CharField`
- `country`: `CharField`
- `hire_date`: `DateField`
- `confirmation_date`: `DateField`
- `termination_date`: `DateField`
- `employment_status`: `CharField`
- `employee_type`: `CharField`
- `work_shift`: `CharField`
- `work_location`: `CharField`
- `department_id`: `IntegerField`
- `position_id`: `IntegerField`
- `job_title`: `CharField`
- `reports_to`: `IntegerField`
- `supervisor_id`: `IntegerField`
- `level`: `CharField`
- `grade`: `CharField`
- `bank_name`: `CharField`
- `bank_account`: `CharField`
- `bank_branch`: `CharField`
- `salary`: `DecimalField`
- `salary_currency`: `CharField`
- `payment_method`: `CharField`
- `mobile_money_number`: `CharField`
- `kra_pin`: `CharField`
- `nssf_number`: `CharField`
- `nhif_number`: `CharField`
- `tax_identification`: `CharField`
- `benefits`: `TextField`
- `deductions`: `TextField`
- `emergency_contact_name`: `CharField`
- `emergency_contact_phone`: `CharField`
- `emergency_contact_relationship`: `CharField`
- `profile_picture`: `CharField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `last_login`: `DateTimeField`
- `zoho_user_id`: `CharField`

### `EmployeeDocument` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `document_type`: `CharField`
- `document_name`: `CharField`
- `file_path`: `CharField`
- `file_size`: `IntegerField`
- `mime_type`: `CharField`
- `expiry_date`: `DateField`
- `notes`: `TextField`
- `uploaded_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `EmployeeFeedback` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `from_employee_id`: `IntegerField`
- `to_employee_id`: `IntegerField`
- `feedback_type`: `CharField`
- `message`: `TextField`
- `ai_analysis`: `TextField`
- `is_public`: `SmallIntegerField`
- `created_at`: `DateTimeField`

### `EmployeeKpiContract` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `kpi_item`: `CharField`
- `weight`: `DecimalField`
- `target`: `DecimalField`
- `measurement_type`: `CharField`
- `source_table`: `CharField`
- `created_at`: `DateTimeField`

### `EmployeeMovement` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `movement_type`: `CharField`
- `from_position`: `CharField`
- `to_position`: `CharField`
- `from_department`: `CharField`
- `to_department`: `CharField`
- `from_salary`: `DecimalField`
- `to_salary`: `DecimalField`
- `effective_date`: `DateField`
- `reason`: `TextField`
- `approved_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `EmployeePerformance` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `period_start`: `DateField`
- `period_end`: `DateField`
- `period_type`: `CharField`
- `total_tasks`: `IntegerField`
- `completed_tasks`: `IntegerField`
- `excellent_tasks`: `IntegerField`
- `average_tasks`: `IntegerField`
- `poor_tasks`: `IntegerField`
- `average_score`: `DecimalField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `EmployeeRecognition` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `badge_id`: `IntegerField`
- `given_by`: `IntegerField`
- `reason`: `TextField`
- `message`: `TextField`
- `points_earned`: `IntegerField`
- `created_at`: `DateTimeField`

### `EmployeeSkill` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `skill_id`: `IntegerField`
- `proficiency`: `CharField`
- `years_of_experience`: `DecimalField`
- `certified`: `SmallIntegerField`
- `certification_date`: `DateField`
- `certification_expiry`: `DateField`
- `assessed_by`: `IntegerField`
- `assessment_date`: `DateField`
- `notes`: `TextField`
- `created_at`: `DateTimeField`

### `EmployeeTraining` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `training_id`: `IntegerField`
- `completion_date`: `DateField`
- `certificate_path`: `CharField`
- `score`: `DecimalField`
- `ai_assessment`: `TextField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `Attendance` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `date`: `DateField`
- `clock_in`: `TimeField`
- `clock_out`: `TimeField`
- `break_start`: `TimeField`
- `break_end`: `TimeField`
- `total_break`: `IntegerField`
- `total_hours`: `DecimalField`
- `overtime_hours`: `DecimalField`
- `status`: `CharField`
- `late_minutes`: `IntegerField`
- `early_departure_minutes`: `IntegerField`
- `location_check_in`: `TextField`
- `location_check_out`: `TextField`
- `check_in_method`: `CharField`
- `check_out_method`: `CharField`
- `notes`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `total_seconds`: `IntegerField`
- `source`: `CharField`

### `LeaveBalance` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `leave_type_id`: `IntegerField`
- `year`: `IntegerField`
- `total_days`: `DecimalField`
- `total_earned`: `DecimalField`
- `used_days`: `DecimalField`
- `remaining_days`: `DecimalField`
- `pending_days`: `DecimalField`
- `carried_over`: `DecimalField`
- `adjusted_days`: `DecimalField`
- `notes`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `LeaveRequest` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `leave_type_id`: `IntegerField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `duration_days`: `DecimalField`
- `reason`: `TextField`
- `attachment`: `CharField`
- `status`: `CharField`
- `approved_by`: `IntegerField`
- `approved_at`: `DateTimeField`
- `rejection_reason`: `TextField`
- `adjustment_details`: `TextField`
- `cancelled_by`: `IntegerField`
- `cancelled_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `LeaveTransaction` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `transaction_type`: `CharField`
- `days`: `DecimalField`
- `reference`: `CharField`
- `description`: `TextField`
- `created_at`: `DateTimeField`

### `LeaveType` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `leave_code`: `CharField`
- `leave_name`: `CharField`
- `description`: `TextField`
- `default_days`: `IntegerField`
- `days_allowed`: `IntegerField`
- `is_paid`: `SmallIntegerField`
- `is_carry_over`: `SmallIntegerField`
- `carry_over`: `SmallIntegerField`
- `max_carry_over`: `IntegerField`
- `requires_documentation`: `SmallIntegerField`
- `requires_approval`: `SmallIntegerField`
- `requires_document`: `SmallIntegerField`
- `color`: `CharField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `OvertimeRequest` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `overtime_date`: `DateField`
- `hours`: `DecimalField`
- `reason`: `TextField`
- `status`: `CharField`
- `approved_by`: `IntegerField`
- `approved_at`: `DateTimeField`
- `converted_to_leave`: `SmallIntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `conversion_rate`: `DecimalField`

### `PayrollItem` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `payroll_period_id`: `IntegerField`
- `employee_id`: `IntegerField`
- `basic_salary`: `DecimalField`
- `overtime_hours`: `DecimalField`
- `overtime_amount`: `DecimalField`
- `allowances`: `TextField`
- `bonus`: `DecimalField`
- `commission`: `DecimalField`
- `gross_pay`: `DecimalField`
- `paye_tax`: `DecimalField`
- `nssf`: `DecimalField`
- `nhif`: `DecimalField`
- `other_deductions`: `TextField`
- `total_deductions`: `DecimalField`
- `net_pay`: `DecimalField`
- `bank_account`: `CharField`
- `mobile_money_number`: `CharField`
- `payment_status`: `CharField`
- `payment_reference`: `CharField`
- `paid_at`: `DateTimeField`
- `payslip_generated`: `SmallIntegerField`
- `payslip_path`: `CharField`
- `created_at`: `DateTimeField`

### `PayrollPeriod` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `period_name`: `CharField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `payment_date`: `DateField`
- `status`: `CharField`
- `total_gross`: `DecimalField`
- `total_net`: `DecimalField`
- `total_deductions`: `DecimalField`
- `total_tax`: `DecimalField`
- `processed_by`: `IntegerField`
- `processed_at`: `DateTimeField`
- `approved_by`: `IntegerField`
- `approved_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `PerformanceNotification` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `task_id`: `IntegerField`
- `notification_type`: `CharField`
- `title`: `CharField`
- `message`: `TextField`
- `is_read`: `SmallIntegerField`
- `read_at`: `DateTimeField`
- `sent_at`: `DateTimeField`

### `PerformanceReview` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `reviewer_id`: `IntegerField`
- `review_period_start`: `DateField`
- `review_period_end`: `DateField`
- `review_type`: `CharField`
- `overall_rating`: `DecimalField`
- `strengths`: `TextField`
- `areas_for_improvement`: `TextField`
- `goals_achieved`: `TextField`
- `future_goals`: `TextField`
- `development_plan`: `TextField`
- `ai_insights`: `TextField`
- `status`: `CharField`
- `submitted_at`: `DateTimeField`
- `reviewed_at`: `DateTimeField`
- `approved_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `PerformanceTask` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `task_date`: `DateField`
- `description`: `TextField`
- `time_spent`: `IntegerField`
- `kpi_id`: `IntegerField`
- `ai_quality_score`: `DecimalField`
- `created_at`: `DateTimeField`

### `Goal` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `goal_name`: `CharField`
- `description`: `TextField`
- `category`: `CharField`
- `start_date`: `DateField`
- `target_date`: `DateField`
- `weight`: `DecimalField`
- `progress`: `DecimalField`
- `status`: `CharField`
- `key_results`: `TextField`
- `ai_suggestions`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `completed_at`: `DateTimeField`

### `KpiPerformance` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `kpi_id`: `IntegerField`
- `period_start`: `DateField`
- `period_end`: `DateField`
- `achieved_value`: `DecimalField`
- `achieved_score`: `DecimalField`
- `evidence`: `TextField`
- `task_ids`: `TextField`
- `created_at`: `DateTimeField`

### `JobPosting` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `job_title`: `CharField`
- `department_id`: `IntegerField`
- `position_id`: `IntegerField`
- `description`: `TextField`
- `requirements`: `TextField`
- `responsibilities`: `TextField`
- `location`: `CharField`
- `employment_type`: `CharField`
- `salary_range_min`: `DecimalField`
- `salary_range_max`: `DecimalField`
- `posting_date`: `DateField`
- `closing_date`: `DateField`
- `status`: `CharField`
- `ai_match_threshold`: `IntegerField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `Candidate` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `first_name`: `CharField`
- `last_name`: `CharField`
- `email`: `CharField`
- `phone`: `CharField`
- `resume_path`: `CharField`
- `resume_text`: `TextField`
- `cover_letter`: `TextField`
- `linkedin_url`: `CharField`
- `portfolio_url`: `CharField`
- `source`: `CharField`
- `job_posting_id`: `IntegerField`
- `expected_salary`: `DecimalField`
- `notice_period`: `IntegerField`
- `ai_score`: `DecimalField`
- `ai_insights`: `TextField`
- `skills_match`: `TextField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `Interview` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `candidate_id`: `IntegerField`
- `job_posting_id`: `IntegerField`
- `interviewer_id`: `IntegerField`
- `interview_type`: `CharField`
- `scheduled_date`: `DateTimeField`
- `duration_minutes`: `IntegerField`
- `location`: `CharField`
- `meeting_link`: `CharField`
- `feedback`: `TextField`
- `rating`: `DecimalField`
- `ai_transcript`: `TextField`
- `ai_sentiment`: `TextField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `Onboarding` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `candidate_id`: `IntegerField`
- `employee_id`: `IntegerField`
- `start_date`: `DateField`
- `status`: `CharField`
- `documents_submitted`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `TrainingProgram` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `program_code`: `CharField`
- `program_name`: `CharField`
- `description`: `TextField`
- `duration_hours`: `IntegerField`
- `cost`: `DecimalField`
- `provider`: `CharField`
- `certification`: `CharField`
- `ai_recommended`: `SmallIntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `SuccessionPlan` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `position_id`: `IntegerField`
- `current_holder_id`: `IntegerField`
- `potential_successors`: `TextField`
- `readiness_level`: `CharField`
- `development_plan`: `TextField`
- `risk_level`: `CharField`
- `ai_prediction`: `TextField`
- `updated_at`: `DateTimeField`

### `RecognitionBadge` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `badge_name`: `CharField`
- `badge_icon`: `CharField`
- `description`: `TextField`
- `points`: `IntegerField`
- `level`: `CharField`
- `criteria`: `TextField`
- `created_at`: `DateTimeField`

### `WellnessChallenge` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `challenge_name`: `CharField`
- `description`: `TextField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `target_metric`: `CharField`
- `target_value`: `IntegerField`
- `points_reward`: `IntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `WellnessChallengeProgress` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `challenge_id`: `IntegerField`
- `progress`: `DecimalField`
- `completed_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `WellnessCheckin` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `checkin_date`: `DateField`
- `mood_score`: `SmallIntegerField`
- `stress_level`: `SmallIntegerField`
- `energy_level`: `SmallIntegerField`
- `sleep_hours`: `DecimalField`
- `notes`: `TextField`
- `ai_sentiment`: `TextField`
- `ai_suggestion`: `TextField`
- `created_at`: `DateTimeField`

### `Skill` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `skill_code`: `CharField`
- `skill_name`: `CharField`
- `category`: `CharField`
- `description`: `TextField`
- `is_certification`: `SmallIntegerField`
- `created_at`: `DateTimeField`

### `Approver` — `apps/core/models/hr.py`
- `id`: `AutoField`
- `employee_id`: `IntegerField`
- `approver_type`: `CharField`
- `department_id`: `IntegerField`
- `priority`: `IntegerField`
- `approval_level`: `IntegerField`
- `is_required`: `SmallIntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `Product` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `product_code`: `CharField`
- `barcode`: `CharField`
- `product_name`: `CharField`
- `sku`: `CharField`
- `name`: `CharField`
- `description`: `TextField`
- `category_id`: `IntegerField`
- `unit`: `CharField`
- `type`: `CharField`
- `unit_price`: `DecimalField`
- `cost_price`: `DecimalField`
- `current_stock`: `DecimalField`
- `minimum_stock`: `DecimalField`
- `maximum_stock`: `DecimalField`
- `reorder_level`: `DecimalField`
- `reorder_quantity`: `DecimalField`
- `weight`: `DecimalField`
- `dimensions`: `CharField`
- `tax_rate`: `DecimalField`
- `stock`: `IntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `last_stock_take`: `DateField`
- `created_by`: `IntegerField`
- `updated_by`: `IntegerField`

### `ProductCategory` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `category_code`: `CharField`
- `category_name`: `CharField`
- `parent_id`: `IntegerField`
- `description`: `TextField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `Warehouse` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `warehouse_code`: `CharField`
- `warehouse_name`: `CharField`
- `address`: `TextField`
- `manager`: `CharField`
- `phone`: `CharField`
- `is_default`: `SmallIntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `StockAdjustment` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `adjustment_number`: `CharField`
- `adjustment_date`: `DateField`
- `type`: `CharField`
- `reason`: `CharField`
- `notes`: `TextField`
- `status`: `CharField`
- `approved_by`: `IntegerField`
- `approved_at`: `DateTimeField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `StockAdjustmentItem` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `adjustment_id`: `IntegerField`
- `product_id`: `IntegerField`
- `quantity`: `DecimalField`
- `quantity_before`: `DecimalField`
- `quantity_after`: `DecimalField`
- `unit_cost`: `DecimalField`
- `notes`: `TextField`

### `StockLayer` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `product_id`: `IntegerField`
- `purchase_date`: `DateField`
- `quantity`: `DecimalField`
- `remaining_quantity`: `DecimalField`
- `unit_cost`: `DecimalField`
- `total_cost`: `DecimalField`
- `reference_type`: `CharField`
- `reference_id`: `IntegerField`
- `created_at`: `DateTimeField`

### `StockMovement` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `product_id`: `IntegerField`
- `movement_type`: `CharField`
- `quantity`: `DecimalField`
- `quantity_before`: `DecimalField`
- `quantity_after`: `DecimalField`
- `reference_type`: `CharField`
- `reference_id`: `IntegerField`
- `reference_number`: `CharField`
- `unit_price`: `DecimalField`
- `total_value`: `DecimalField`
- `notes`: `TextField`
- `location`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `StockTransfer` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `transfer_number`: `CharField`
- `from_location`: `CharField`
- `to_location`: `CharField`
- `transfer_date`: `DateField`
- `status`: `CharField`
- `notes`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `completed_by`: `IntegerField`
- `completed_at`: `DateTimeField`

### `StockTransferItem` — `apps/core/models/inventory.py`
- `id`: `AutoField`
- `transfer_id`: `IntegerField`
- `product_id`: `IntegerField`
- `quantity`: `DecimalField`
- `received_quantity`: `DecimalField`
- `unit_price`: `DecimalField`
- `notes`: `TextField`

### `AdminUser` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `username`: `CharField`
- `email`: `CharField`
- `password`: `CharField`
- `full_name`: `CharField`
- `role`: `CharField`
- `is_active`: `BooleanField`
- `created_at`: `DateTimeField`
- `last_login`: `DateTimeField`
- `created_by`: `IntegerField`

### `MasterActivityLog` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `company_id`: `IntegerField`
- `action`: `CharField`
- `details`: `TextField`
- `ip_address`: `CharField`
- `user_agent`: `TextField`
- `created_at`: `DateTimeField`

### `MasterCompany` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `company_name`: `CharField`
- `company_code`: `CharField`
- `company_email`: `CharField`
- `company_phone`: `CharField`
- `company_address`: `TextField`
- `database_name`: `CharField`
- `database_host`: `CharField`
- `database_user`: `CharField`
- `database_password`: `TextField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `subscription_plan_id`: `IntegerField`
- `subscription_status`: `CharField`
- `subscription_start_date`: `DateField`
- `subscription_end_date`: `DateField`
- `trial_ends_at`: `DateField`
- `max_users`: `IntegerField`
- `storage_used_mb`: `IntegerField`
- `stripe_customer_id`: `CharField`
- `stripe_subscription_id`: `CharField`
- `last_payment_date`: `DateField`
- `last_payment_amount`: `DecimalField`
- `mpesa_paybill_no`: `CharField`
- `license_key`: `CharField`
- `license_type`: `CharField`
- `license_valid_from`: `DateField`
- `license_valid_until`: `DateField`
- `license_modules`: `TextField`
- `license_last_checked`: `DateTimeField`
- `license_violations`: `IntegerField`
- `license_status`: `CharField`

### `MasterInvitation` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `email`: `CharField`
- `company_id`: `IntegerField`
- `invited_by`: `IntegerField`
- `role`: `CharField`
- `token`: `CharField`
- `status`: `CharField`
- `expires_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `MasterUser` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `email`: `CharField`
- `password`: `CharField`
- `first_name`: `CharField`
- `last_name`: `CharField`
- `phone`: `CharField`
- `is_super_admin`: `BooleanField`
- `status`: `CharField`
- `last_login`: `DateTimeField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `MasterUserCompany` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `company_id`: `IntegerField`
- `role_in_company`: `CharField`
- `is_default`: `BooleanField`
- `status`: `CharField`
- `joined_at`: `DateTimeField`

### `CustomLicense` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `company_id`: `IntegerField`
- `license_key`: `CharField`
- `license_type`: `CharField`
- `modules_allowed`: `TextField`
- `max_users`: `IntegerField`
- `price`: `DecimalField`
- `discount_percent`: `IntegerField`
- `valid_from`: `DateField`
- `valid_until`: `DateField`
- `is_active`: `BooleanField`
- `created_at`: `DateTimeField`

### `LicenseAuditLog` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `company_id`: `IntegerField`
- `action`: `CharField`
- `details`: `TextField`
- `ip_address`: `CharField`
- `user_agent`: `TextField`
- `created_at`: `DateTimeField`

### `LicenseKey` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `license_key`: `CharField`
- `company_id`: `IntegerField`
- `plan_id`: `IntegerField`
- `max_companies`: `IntegerField`
- `expires_at`: `DateTimeField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `LicenseViolation` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `company_id`: `IntegerField`
- `violation_type`: `CharField`
- `violation_details`: `TextField`
- `severity`: `CharField`
- `resolved`: `BooleanField`
- `created_at`: `DateTimeField`
- `resolved_at`: `DateTimeField`

### `SubscriptionPlan` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `plan_code`: `CharField`
- `plan_name`: `CharField`
- `price_monthly`: `DecimalField`
- `price_yearly`: `DecimalField`
- `max_users`: `IntegerField`
- `max_companies`: `IntegerField`
- `max_storage_mb`: `IntegerField`
- `features`: `TextField`
- `is_active`: `BooleanField`
- `created_at`: `DateTimeField`
- `price_per_user`: `DecimalField`
- `base_price`: `DecimalField`
- `billing_type`: `CharField`
- `allowed_modules`: `TextField`
- `custom_features`: `TextField`

### `SubscriptionTransaction` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `company_id`: `IntegerField`
- `plan_id`: `IntegerField`
- `transaction_id`: `CharField`
- `amount`: `DecimalField`
- `currency`: `CharField`
- `payment_method`: `CharField`
- `status`: `CharField`
- `mpesa_receipt`: `CharField`
- `stripe_payment_id`: `CharField`
- `invoice_url`: `TextField`
- `payment_details`: `TextField`
- `created_at`: `DateTimeField`

### `UsageTracking` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `company_id`: `IntegerField`
- `month_year`: `DateField`
- `quotes_used`: `IntegerField`
- `invoices_used`: `IntegerField`
- `clients_count`: `IntegerField`
- `employees_count`: `IntegerField`
- `projects_count`: `IntegerField`
- `storage_used_mb`: `IntegerField`
- `api_calls`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `MobileSession` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `device_id`: `CharField`
- `device_name`: `CharField`
- `push_token`: `TextField`
- `app_version`: `CharField`
- `last_active`: `DateTimeField`
- `created_at`: `DateTimeField`

### `OfflineSyncQueue` — `apps/core/models/licensing.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `action`: `CharField`
- `table_name`: `CharField`
- `record_data`: `TextField`
- `sync_status`: `CharField`
- `created_at`: `DateTimeField`
- `synced_at`: `DateTimeField`

### `Project` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_code`: `CharField`
- `project_name`: `CharField`
- `description`: `TextField`
- `project_type`: `CharField`
- `client_id`: `IntegerField`
- `client_name`: `CharField`
- `client_email`: `EmailField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `baseline_start_date`: `DateField`
- `baseline_end_date`: `DateField`
- `baseline_locked_at`: `DateTimeField`
- `budget_amount`: `DecimalField`
- `contract_value`: `DecimalField`
- `allocated_expense_budget`: `DecimalField`
- `actual_cost`: `DecimalField`
- `actual_revenue`: `DecimalField`
- `status`: `CharField`
- `priority`: `CharField`
- `manager_id`: `IntegerField`
- `uat_accepted_at`: `DateTimeField`
- `uat_accepted_by`: `EmailField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ProjectBudget` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `category`: `CharField`
- `budgeted_amount`: `DecimalField`
- `actual_amount`: `DecimalField`
- `notes`: `TextField`

### `ProjectComment` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `task_id`: `IntegerField`
- `user_id`: `IntegerField`
- `comment`: `TextField`
- `attachments`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ProjectExpense` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `journal_entry_id`: `IntegerField`
- `expense_date`: `DateField`
- `description`: `TextField`
- `amount`: `DecimalField`
- `category`: `CharField`
- `vendor_id`: `IntegerField`
- `receipt_path`: `CharField`
- `submitted_by`: `IntegerField`
- `approved_by`: `IntegerField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ProjectInvoice` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `invoice_id`: `IntegerField`
- `allocated_amount`: `DecimalField`
- `created_at`: `DateTimeField`

### `ProjectTask` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `parent_task_id`: `IntegerField`
- `task_name`: `CharField`
- `description`: `TextField`
- `assigned_to`: `IntegerField`
- `started_at`: `DateTimeField`
- `assigned_by`: `IntegerField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `deadline_date`: `DateField`
- `estimated_hours`: `DecimalField`
- `actual_hours`: `DecimalField`
- `estimated_cost`: `DecimalField`
- `actual_cost`: `DecimalField`
- `status`: `CharField`
- `priority`: `CharField`
- `is_scope_change`: `BooleanField`
- `completion_percent`: `DecimalField`
- `completion_timestamp`: `DateTimeField`
- `completed_at`: `DateTimeField`
- `performance_score`: `DecimalField`
- `performance_rating`: `CharField`
- `board_order`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ProjectTeam` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `employee_id`: `IntegerField`
- `role`: `CharField`
- `allocation_percentage`: `DecimalField`
- `hourly_rate`: `DecimalField`
- `joined_at`: `DateField`
- `left_at`: `DateField`
- `created_at`: `DateTimeField`

### `ProjectTimeEntry` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `task_id`: `IntegerField`
- `employee_id`: `IntegerField`
- `entry_date`: `DateField`
- `hours`: `DecimalField`
- `description`: `TextField`
- `billable`: `SmallIntegerField`
- `hourly_rate`: `DecimalField`
- `total_amount`: `DecimalField`
- `status`: `CharField`
- `approved_by`: `IntegerField`
- `approved_at`: `DateTimeField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ProjectMom` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `title`: `CharField`
- `meeting_date`: `DateField`
- `attendees`: `TextField`
- `agenda`: `TextField`
- `minutes`: `TextField`
- `decisions`: `TextField`
- `action_items`: `TextField`
- `status`: `CharField`
- `approved_by_name`: `CharField`
- `approved_at`: `DateTimeField`
- `rejection_reason`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ProjectChangeRequest` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `task_id`: `IntegerField`
- `cr_number`: `CharField`
- `title`: `CharField`
- `description`: `TextField`
- `justification`: `TextField`
- `cost_impact`: `DecimalField`
- `schedule_impact_days`: `IntegerField`
- `status`: `CharField`
- `requested_by`: `IntegerField`
- `requested_at`: `DateTimeField`
- `decided_by_name`: `CharField`
- `decided_at`: `DateTimeField`
- `decision_notes`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ProjectMagicLink` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `action_type`: `CharField`
- `target_entity_id`: `IntegerField`
- `token_hash`: `CharField`
- `expires_at`: `DateTimeField`
- `used_at`: `DateTimeField`
- `recipient_email`: `EmailField`
- `sent_at`: `DateTimeField`
- `decision`: `CharField`
- `decision_notes`: `TextField`
- `decided_at`: `DateTimeField`
- `decided_ip`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `ProjectAuditLog` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `task_id`: `IntegerField`
- `user_id`: `IntegerField`
- `action`: `CharField`
- `field_name`: `CharField`
- `old_value`: `TextField`
- `new_value`: `TextField`
- `note`: `TextField`
- `created_at`: `DateTimeField`

### `ProjectHandover` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `departing_employee_id`: `IntegerField`
- `incoming_employee_id`: `IntegerField`
- `status`: `CharField`
- `state_of_play`: `TextField`
- `asset_notes`: `TextField`
- `initiated_by`: `IntegerField`
- `initiated_at`: `DateTimeField`
- `completed_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `ProjectHandoverItem` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `handover_id`: `IntegerField`
- `item_type`: `CharField`
- `reference`: `CharField`
- `notes`: `TextField`
- `to_employee_id`: `IntegerField`
- `created_at`: `DateTimeField`

### `SlaContract` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `project_id`: `IntegerField`
- `contract_number`: `CharField`
- `title`: `CharField`
- `client_name`: `CharField`
- `start_date`: `DateField`
- `end_date`: `DateField`
- `support_tier`: `CharField`
- `monthly_value`: `DecimalField`
- `response_target_hours`: `IntegerField`
- `resolution_target_hours`: `IntegerField`
- `status`: `CharField`
- `auto_created_from_project`: `BooleanField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `SlaTicket` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `contract_id`: `IntegerField`
- `project_id`: `IntegerField`
- `source_task_id`: `IntegerField`
- `ticket_number`: `CharField`
- `title`: `CharField`
- `description`: `TextField`
- `requester_name`: `CharField`
- `requester_email`: `EmailField`
- `requester_phone`: `CharField`
- `channel`: `CharField`
- `category`: `CharField`
- `impact`: `CharField`
- `urgency`: `CharField`
- `priority`: `CharField`
- `status`: `CharField`
- `assigned_to`: `IntegerField`
- `assigned_group_id`: `IntegerField`
- `response_due_at`: `DateTimeField`
- `sla_due_at`: `DateTimeField`
- `first_response_at`: `DateTimeField`
- `response_breached`: `BooleanField`
- `breached`: `BooleanField`
- `survey_sent_at`: `DateTimeField`
- `client_confirmed_at`: `DateTimeField`
- `resolved_at`: `DateTimeField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `SlaHealthCheck` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `contract_id`: `IntegerField`
- `project_id`: `IntegerField`
- `scheduled_date`: `DateField`
- `check_type`: `CharField`
- `status`: `CharField`
- `findings`: `TextField`
- `performed_by`: `IntegerField`
- `completed_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `PmDashboard` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `title`: `CharField`
- `is_default`: `BooleanField`
- `layout_config`: `JSONField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `PmReportDefinition` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `name`: `CharField`
- `description`: `TextField`
- `report_type`: `CharField`
- `filters`: `JSONField`
- `schedule`: `CharField`
- `recipients`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `last_run_at`: `DateTimeField`

### `PmFeatureFlag` — `apps/core/models/projects.py`
- `id`: `AutoField`
- `flag_key`: `CharField`
- `label`: `CharField`
- `tier`: `CharField`
- `enabled`: `BooleanField`
- `updated_at`: `DateTimeField`

### `PurchaseOrder` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `po_number`: `CharField`
- `vendor_id`: `IntegerField`
- `order_date`: `DateField`
- `expected_delivery`: `DateField`
- `status`: `CharField`
- `subtotal`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total_amount`: `DecimalField`
- `currency`: `CharField`
- `notes`: `TextField`
- `terms`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `sent_at`: `DateTimeField`
- `confirmed_at`: `DateTimeField`

### `PurchaseOrderItem` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `purchase_order_id`: `IntegerField`
- `product_id`: `IntegerField`
- `product_name`: `CharField`
- `description`: `TextField`
- `quantity`: `DecimalField`
- `unit_price`: `DecimalField`
- `discount`: `DecimalField`
- `tax_rate`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total`: `DecimalField`
- `received_quantity`: `DecimalField`
- `created_at`: `DateTimeField`

### `GoodsReceipt` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `grn_number`: `CharField`
- `purchase_order_id`: `IntegerField`
- `vendor_id`: `IntegerField`
- `receipt_date`: `DateField`
- `invoice_number`: `CharField`
- `delivery_note`: `CharField`
- `idempotency_key`: `CharField`
- `status`: `CharField`
- `notes`: `TextField`
- `received_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `confirmed_at`: `DateTimeField`

### `GoodsReceiptItem` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `goods_receipt_id`: `IntegerField`
- `purchase_order_item_id`: `IntegerField`
- `product_id`: `IntegerField`
- `quantity_received`: `DecimalField`
- `quantity_accepted`: `DecimalField`
- `quantity_rejected`: `DecimalField`
- `rejection_reason`: `TextField`
- `batch_number`: `CharField`
- `expiry_date`: `DateField`
- `created_at`: `DateTimeField`

### `SupplierBill` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `bill_number`: `CharField`
- `vendor_id`: `IntegerField`
- `purchase_order_id`: `IntegerField`
- `goods_receipt_id`: `IntegerField`
- `bill_date`: `DateField`
- `due_date`: `DateField`
- `reference`: `CharField`
- `subtotal`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total_amount`: `DecimalField`
- `paid_amount`: `DecimalField`
- `status`: `CharField`
- `notes`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `approved_by`: `IntegerField`
- `approved_at`: `DateTimeField`
- `paid_at`: `DateTimeField`

### `SupplierBillItem` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `supplier_bill_id`: `IntegerField`
- `purchase_order_item_id`: `IntegerField`
- `product_id`: `IntegerField`
- `description`: `TextField`
- `quantity`: `DecimalField`
- `unit_price`: `DecimalField`
- `discount`: `DecimalField`
- `tax_rate`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total`: `DecimalField`
- `created_at`: `DateTimeField`

### `SupplierPayment` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `payment_number`: `CharField`
- `vendor_id`: `IntegerField`
- `supplier_bill_id`: `IntegerField`
- `payment_date`: `DateField`
- `amount`: `DecimalField`
- `payment_method`: `CharField`
- `bank_account_id`: `IntegerField`
- `reference`: `CharField`
- `idempotency_key`: `CharField`
- `notes`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`

### `RequestForQuotation` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `rfq_number`: `CharField`
- `title`: `CharField`
- `description`: `TextField`
- `required_date`: `DateField`
- `status`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `closed_at`: `DateTimeField`

### `Rfq` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `rfq_number`: `CharField`
- `client_id`: `IntegerField`
- `issue_date`: `DateField`
- `required_by`: `DateField`
- `status`: `CharField`
- `description`: `TextField`
- `total_amount`: `DecimalField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `RfqItem` — `apps/core/models/purchasing.py`
- `id`: `AutoField`
- `rfq_id`: `IntegerField`
- `product_id`: `IntegerField`
- `description`: `TextField`
- `quantity`: `DecimalField`
- `unit_of_measure`: `CharField`
- `created_at`: `DateTimeField`

### `Quote` — `apps/core/models/sales.py`
- `id`: `AutoField`
- `quote_number`: `CharField`
- `client_id`: `IntegerField`
- `assigned_to`: `IntegerField`
- `rfq_id`: `IntegerField`
- `issue_date`: `DateField`
- `valid_until`: `DateField`
- `status`: `CharField`
- `subtotal`: `DecimalField`
- `discount_amount`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total_amount`: `DecimalField`
- `notes`: `TextField`
- `bank_account_id`: `IntegerField`
- `terms_conditions`: `TextField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`
- `sent_at`: `DateTimeField`
- `approved_at`: `DateTimeField`
- `approved_by`: `IntegerField`
- `converted_to_invoice`: `IntegerField`

### `QuoteItem` — `apps/core/models/sales.py`
- `id`: `AutoField`
- `quote_id`: `IntegerField`
- `product_id`: `IntegerField`
- `description`: `TextField`
- `quantity`: `DecimalField`
- `unit_price`: `DecimalField`
- `discount`: `DecimalField`
- `total`: `DecimalField`
- `created_at`: `DateTimeField`

### `QuoteFollowup` — `apps/core/models/sales.py`
- `id`: `AutoField`
- `quote_id`: `IntegerField`
- `scheduled_date`: `DateTimeField`
- `followup_type`: `CharField`
- `status`: `CharField`
- `notes`: `TextField`
- `created_at`: `DateTimeField`

### `QuoteMessage` — `apps/core/models/sales.py`
- `id`: `AutoField`
- `quote_id`: `IntegerField`
- `user_id`: `IntegerField`
- `message`: `TextField`
- `attachment`: `CharField`
- `created_at`: `DateTimeField`

### `Invoice` — `apps/core/models/sales.py`
- `id`: `AutoField`
- `invoice_number`: `CharField`
- `client_id`: `IntegerField`
- `quote_id`: `IntegerField`
- `invoice_date`: `DateField`
- `due_date`: `DateField`
- `status`: `CharField`
- `subtotal`: `DecimalField`
- `discount_amount`: `DecimalField`
- `tax_amount`: `DecimalField`
- `total_amount`: `DecimalField`
- `paid_amount`: `DecimalField`
- `notes`: `TextField`
- `bank_account_id`: `IntegerField`
- `payment_terms`: `CharField`
- `lpo_number`: `CharField`
- `created_by`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `InvoiceItem` — `apps/core/models/sales.py`
- `id`: `AutoField`
- `invoice_id`: `IntegerField`
- `product_id`: `IntegerField`
- `description`: `TextField`
- `quantity`: `DecimalField`
- `unit_price`: `DecimalField`
- `discount`: `DecimalField`
- `total`: `DecimalField`
- `created_at`: `DateTimeField`

### `Payment` — `apps/core/models/sales.py`
- `id`: `AutoField`
- `payment_number`: `CharField`
- `invoice_id`: `IntegerField`
- `amount`: `DecimalField`
- `payment_date`: `DateField`
- `payment_method`: `CharField`
- `reference_number`: `CharField`
- `idempotency_key`: `CharField`
- `notes`: `TextField`
- `created_at`: `DateTimeField`

### `Setting` — `apps/core/models/system.py`
- `id`: `AutoField`
- `setting_key`: `CharField`
- `value`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `CompanySetting` — `apps/core/models/system.py`
- `id`: `AutoField`
- `tenant`: `ForeignKey`
- `setting_key`: `CharField`
- `setting_value`: `TextField`
- `setting_type`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `Company` — `apps/core/models/system.py`
- `id`: `AutoField`
- `company_code`: `CharField`
- `company_name`: `CharField`
- `company_email`: `CharField`
- `company_phone`: `CharField`
- `company_address`: `TextField`
- `database_name`: `CharField`
- `subscription_plan`: `CharField`
- `max_users`: `IntegerField`
- `max_storage_mb`: `IntegerField`
- `status`: `CharField`
- `subscription_expires`: `DateField`
- `database_created`: `SmallIntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `CompanyModule` — `apps/core/models/system.py`
- `id`: `AutoField`
- `company_id`: `IntegerField`
- `module_id`: `IntegerField`
- `is_active`: `BooleanField`
- `activated_at`: `DateTimeField`
- `expires_at`: `DateField`

### `Module` — `apps/core/models/system.py`
- `id`: `AutoField`
- `module_code`: `CharField`
- `module_name`: `CharField`
- `description`: `TextField`
- `icon`: `CharField`
- `default_price`: `DecimalField`
- `is_active`: `BooleanField`
- `sort_order`: `IntegerField`
- `created_at`: `DateTimeField`

### `ModulePermission` — `apps/core/models/system.py`
- `id`: `AutoField`
- `module_name`: `CharField`
- `role_name`: `CharField`
- `can_view`: `BooleanField`
- `can_create`: `BooleanField`
- `can_edit`: `BooleanField`
- `can_delete`: `BooleanField`
- `can_approve`: `BooleanField`

### `Permission` — `apps/core/models/system.py`
- `id`: `AutoField`
- `module`: `CharField`
- `action`: `CharField`
- `name`: `CharField`
- `description`: `TextField`

### `Role` — `apps/core/models/system.py`
- `id`: `AutoField`
- `name`: `CharField`
- `display_name`: `CharField`
- `description`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `RolePermission` — `apps/core/models/system.py`
- `id`: `AutoField`
- `role_id`: `IntegerField`
- `permission_id`: `IntegerField`

### `UserRole` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `role_id`: `IntegerField`

### `UserPermission` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `permission_id`: `IntegerField`
- `granted`: `SmallIntegerField`

### `UserModuleRole` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `module_name`: `CharField`
- `role_name`: `CharField`
- `assigned_by`: `IntegerField`
- `assigned_at`: `DateTimeField`

### `Notification` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `type`: `CharField`
- `message`: `TextField`
- `is_read`: `SmallIntegerField`
- `created_at`: `DateTimeField`

### `EmailTemplate` — `apps/core/models/system.py`
- `id`: `AutoField`
- `template_key`: `CharField`
- `name`: `CharField`
- `subject`: `CharField`
- `body`: `TextField`
- `variables`: `TextField`
- `status`: `CharField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `EmailReportLog` — `apps/core/models/system.py`
- `id`: `AutoField`
- `report_id`: `IntegerField`
- `sent_at`: `DateTimeField`
- `recipients`: `TextField`
- `status`: `CharField`
- `error_message`: `TextField`
- `created_at`: `DateTimeField`

### `SsoSetting` — `apps/core/models/system.py`
- `id`: `AutoField`
- `provider`: `CharField`
- `enabled`: `SmallIntegerField`
- `client_id`: `CharField`
- `client_secret`: `TextField`
- `redirect_uri`: `CharField`
- `additional_config`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ApiKey` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `name`: `CharField`
- `api_key`: `CharField`
- `api_secret`: `TextField`
- `permissions`: `TextField`
- `last_used`: `DateTimeField`
- `expires_at`: `DateTimeField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `Webhook` — `apps/core/models/system.py`
- `id`: `AutoField`
- `name`: `CharField`
- `event_type`: `CharField`
- `url`: `CharField`
- `secret`: `TextField`
- `status`: `CharField`
- `created_at`: `DateTimeField`

### `WebhookLog` — `apps/core/models/system.py`
- `id`: `AutoField`
- `webhook_id`: `IntegerField`
- `event_type`: `CharField`
- `payload`: `TextField`
- `response_code`: `IntegerField`
- `response_body`: `TextField`
- `created_at`: `DateTimeField`

### `SavedReport` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `name`: `CharField`
- `report_type`: `CharField`
- `filters`: `TextField`
- `columns`: `TextField`
- `schedule_frequency`: `CharField`
- `next_send`: `DateTimeField`
- `last_sent`: `DateTimeField`
- `schedule_recipients`: `TextField`
- `last_generated`: `DateTimeField`
- `created_at`: `DateTimeField`
- `status`: `CharField`

### `ReportSchedule` — `apps/core/models/system.py`
- `id`: `AutoField`
- `report_id`: `IntegerField`
- `recipient_emails`: `TextField`
- `format`: `CharField`
- `last_sent`: `DateTimeField`
- `next_send`: `DateTimeField`

### `DocumentSequence` — `apps/core/models/system.py`
- `id`: `AutoField`
- `scope`: `CharField`
- `sequence_key`: `CharField`
- `value`: `BigIntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `AuditLog` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `action`: `CharField`
- `table_name`: `CharField`
- `record_id`: `IntegerField`
- `old_data`: `TextField`
- `new_data`: `TextField`
- `ip_address`: `CharField`
- `user_agent`: `TextField`
- `created_at`: `DateTimeField`

### `AuditDetail` — `apps/core/models/system.py`
- `id`: `AutoField`
- `audit_id`: `IntegerField`
- `field_name`: `CharField`
- `old_value`: `TextField`
- `new_value`: `TextField`

### `UserActivityLog` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `session_id`: `CharField`
- `activity_type`: `CharField`
- `page_url`: `CharField`
- `ip_address`: `CharField`
- `user_agent`: `TextField`
- `created_at`: `DateTimeField`

### `UserSession` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `session_token`: `TextField`
- `ip_address`: `CharField`
- `user_agent`: `TextField`
- `last_activity`: `DateTimeField`
- `created_at`: `DateTimeField`

### `UserCompany` — `apps/core/models/system.py`
- `id`: `AutoField`
- `user_id`: `IntegerField`
- `company_id`: `IntegerField`
- `role_in_company`: `CharField`
- `is_default`: `BooleanField`
- `created_at`: `DateTimeField`

### `Attachment` — `apps/core/models/system.py`
- `id`: `AutoField`
- `reference_type`: `CharField`
- `reference_id`: `IntegerField`
- `file_name`: `CharField`
- `file_path`: `CharField`
- `file_size`: `IntegerField`
- `mime_type`: `CharField`
- `ocr_text`: `TextField`
- `uploaded_by`: `IntegerField`
- `uploaded_at`: `DateTimeField`
- `expiry_date`: `DateField`
- `reminder_days`: `IntegerField`
- `version_number`: `IntegerField`
- `extracted_text`: `TextField`
- `ai_summary`: `TextField`
- `ai_category_id`: `IntegerField`
- `workflow_id`: `IntegerField`
- `approval_status`: `CharField`

### `Currency` — `apps/core/models/system.py`
- `id`: `AutoField`
- `code`: `CharField`
- `name`: `CharField`
- `symbol`: `CharField`
- `decimal_places`: `IntegerField`
- `is_base`: `SmallIntegerField`

### `ExchangeRate` — `apps/core/models/system.py`
- `id`: `AutoField`
- `from_currency`: `CharField`
- `to_currency`: `CharField`
- `rate`: `DecimalField`
- `effective_date`: `DateField`

### `ApprovalWorkflow` — `apps/core/models/system.py`
- `id`: `AutoField`
- `workflow_type`: `CharField`
- `approver_level`: `IntegerField`
- `approver_role`: `CharField`
- `department_id`: `IntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `ApprovalRule` — `apps/core/models/system.py`
- `id`: `AutoField`
- `rule_name`: `CharField`
- `applies_to`: `CharField`
- `min_amount`: `DecimalField`
- `approval_levels`: `IntegerField`

### `ApprovalTracking` — `apps/core/models/system.py`
- `id`: `AutoField`
- `request_type`: `CharField`
- `request_id`: `IntegerField`
- `approver_id`: `IntegerField`
- `approval_level`: `IntegerField`
- `status`: `CharField`
- `comments`: `TextField`
- `approved_at`: `DateTimeField`
- `created_at`: `DateTimeField`

### `ModuleAccessGrant` — `apps/core/models/system.py`
- `user`: `ForeignKey`
- `module`: `CharField`
- `submodule`: `CharField`
- `role`: `CharField`
- `scope`: `CharField`
- `project`: `ForeignKey`
- `is_active`: `BooleanField`
- `granted_by`: `ForeignKey`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `EmailIdentity` — `apps/core/models/system.py`
- `name`: `CharField`
- `module`: `CharField`
- `from_name`: `CharField`
- `from_email`: `EmailField`
- `reply_to`: `EmailField`
- `smtp_host`: `CharField`
- `smtp_port`: `IntegerField`
- `smtp_username`: `CharField`
- `smtp_password`: `CharField`
- `smtp_encryption`: `CharField`
- `imap_host`: `CharField`
- `imap_port`: `IntegerField`
- `imap_username`: `CharField`
- `imap_password`: `CharField`
- `imap_encryption`: `CharField`
- `imap_folder`: `CharField`
- `inbound_protocol`: `CharField`
- `pop3_host`: `CharField`
- `pop3_port`: `IntegerField`
- `pop3_username`: `CharField`
- `pop3_password`: `CharField`
- `pop3_encryption`: `CharField`
- `signature`: `TextField`
- `is_default`: `BooleanField`
- `is_active`: `BooleanField`
- `last_verified_at`: `DateTimeField`
- `last_error`: `TextField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `UserMFA` — `apps/core/models/system.py`
- `user`: `OneToOneField`
- `secret`: `CharField`
- `enabled`: `BooleanField`
- `backup_codes`: `JSONField`
- `confirmed_at`: `DateTimeField`
- `last_used_at`: `DateTimeField`
- `last_totp_counter`: `BigIntegerField`
- `created_at`: `DateTimeField`
- `updated_at`: `DateTimeField`

### `LoginAttempt` — `apps/core/models/system.py`
- `email`: `EmailField`
- `ip_address`: `CharField`
- `user_agent`: `CharField`
- `successful`: `BooleanField`
- `reason`: `CharField`
- `created_at`: `DateTimeField`

### `RequestAudit` — `apps/core/models/system.py`
- `tenant`: `ForeignKey`
- `actor`: `ForeignKey`
- `actor_email`: `EmailField`
- `method`: `CharField`
- `path`: `CharField`
- `status_code`: `PositiveIntegerField`
- `ip_address`: `CharField`
- `user_agent`: `CharField`
- `duration_ms`: `PositiveIntegerField`
- `request_id`: `CharField`
- `created_at`: `DateTimeField`

## 5. URL patterns

- `uploads/<path:path>` → `core_views.uploaded_file` (`config/urls.py`)
- `api/assets/agent/` → `include("apps.assets.api_urls"` (`config/urls.py`)
- `onboard-device` → `asset_views.onboard_device` (`config/urls.py`)
- `sales/` → `include("apps.sales.urls"` (`config/urls.py`)
- `crm/` → `include("apps.crm.urls"` (`config/urls.py`)
- `invoices/` → `include("apps.invoices.urls"` (`config/urls.py`)
- `accounts/` → `include("apps.accounts.urls"` (`config/urls.py`)
- `inventory/` → `include("apps.inventory.urls"` (`config/urls.py`)
- `purchasing/` → `include("apps.purchasing.urls"` (`config/urls.py`)
- `hr/` → `include("apps.hr.urls"` (`config/urls.py`)
- `settings/` → `include("apps.settings_center.urls"` (`config/urls.py`)
- `admin/` → `include("apps.admin_console.urls"` (`config/urls.py`)
- `projects/` → `include("apps.project_management.urls"` (`config/urls.py`)
- `helpdesk/` → `include("apps.helpdesk.urls"` (`config/urls.py`)
- `assets/` → `include("apps.assets.urls"` (`config/urls.py`)
- `pos/` → `include("apps.pos.urls"` (`config/urls.py`)
- `signatures/` → `include("apps.signatures.urls"` (`config/urls.py`)
- `dashboard` → `views.dashboard` (`apps/accounts/urls.py`)
- `chart-of-accounts` → `views.chart_of_accounts` (`apps/accounts/urls.py`)
- `chart-of-accounts/create` → `views.account_create` (`apps/accounts/urls.py`)
- `chart-of-accounts/edit/<int:pk>` → `views.account_edit` (`apps/accounts/urls.py`)
- `chart-of-accounts/delete/<int:pk>` → `views.account_delete` (`apps/accounts/urls.py`)
- `journal-entries` → `views.journal_entries` (`apps/accounts/urls.py`)
- `journal-entries/create` → `views.journal_entry_create` (`apps/accounts/urls.py`)
- `journal-entries/view/<int:pk>` → `views.journal_entry_view` (`apps/accounts/urls.py`)
- `journal-entries/post/<int:pk>` → `views.journal_entry_post` (`apps/accounts/urls.py`)
- `ledger` → `views.ledger` (`apps/accounts/urls.py`)
- `ledger/account/<int:pk>` → `views.ledger_account` (`apps/accounts/urls.py`)
- `trial-balance` → `views.trial_balance` (`apps/accounts/urls.py`)
- `reports` → `views.reports` (`apps/accounts/urls.py`)
- `reports/general-ledger` → `views.general_ledger_report` (`apps/accounts/urls.py`)
- `reports/income-statement` → `views.income_statement` (`apps/accounts/urls.py`)
- `reports/balance-sheet` → `views.balance_sheet` (`apps/accounts/urls.py`)
- `reports/export` → `views.export_report` (`apps/accounts/urls.py`)
- `bank-accounts` → `views.bank_accounts` (`apps/accounts/urls.py`)
- `bank-accounts/create` → `views.bank_account_create` (`apps/accounts/urls.py`)
- `bank-accounts/edit/<int:pk>` → `views.bank_account_edit` (`apps/accounts/urls.py`)
- `bank-accounts/delete/<int:pk>` → `views.bank_account_delete` (`apps/accounts/urls.py`)
- `dashboard` → `views.dashboard` (`apps/admin_console/urls.py`)
- `users` → `views.users` (`apps/admin_console/urls.py`)
- `roles` → `views.roles` (`apps/admin_console/urls.py`)
- `settings` → `views.settings_redirect` (`apps/admin_console/urls.py`)
- `system` → `views.system_redirect` (`apps/admin_console/urls.py`)
- `reports` → `views.reports` (`apps/admin_console/urls.py`)
- `enroll` → `api.enroll` (`apps/assets/api_urls.py`)
- `register` → `api.register` (`apps/assets/api_urls.py`)
- `refresh` → `api.refresh` (`apps/assets/api_urls.py`)
- `inventory` → `api.inventory` (`apps/assets/api_urls.py`)
- `heartbeat` → `api.heartbeat` (`apps/assets/api_urls.py`)
- `package` → `api.package` (`apps/assets/api_urls.py`)
- `bootstrap` → `api.bootstrap` (`apps/assets/api_urls.py`)
- `dashboard` → `views.dashboard` (`apps/assets/urls.py`)
- `register` → `views.register` (`apps/assets/urls.py`)
- `register/export` → `views.register_export` (`apps/assets/urls.py`)
- `new` → `views.asset_create` (`apps/assets/urls.py`)
- `categories` → `views.categories` (`apps/assets/urls.py`)
- `categories/new` → `views.category_create` (`apps/assets/urls.py`)
- `categories/<int:category_id>/edit` → `views.category_edit` (`apps/assets/urls.py`)
- `maintenance` → `views.maintenance` (`apps/assets/urls.py`)
- `maintenance/new` → `views.maintenance_create` (`apps/assets/urls.py`)
- `maintenance/<int:maintenance_id>/edit` → `views.maintenance_edit` (`apps/assets/urls.py`)
- `maintenance/<int:maintenance_id>/complete` → `views.maintenance_complete` (`apps/assets/urls.py`)
- `maintenance/<int:maintenance_id>/cancel` → `views.maintenance_cancel` (`apps/assets/urls.py`)
- `depreciation` → `views.depreciation` (`apps/assets/urls.py`)
- `depreciation/export` → `views.depreciation_export` (`apps/assets/urls.py`)
- `agents` → `views.agents` (`apps/assets/urls.py`)
- `agents/enrollment` → `views.agent_enrollment` (`apps/assets/urls.py`)
- `agents/enrollment/<int:token_id>/revoke` → `views.agent_token_revoke` (`apps/assets/urls.py`)
- `agents/download` → `views.agent_download` (`apps/assets/urls.py`)
- `agents/<int:agent_id>` → `views.agent_detail` (`apps/assets/urls.py`)
- `agents/<int:agent_id>/software/export` → `views.agent_software_export` (`apps/assets/urls.py`)
- `agents/<int:agent_id>/snapshots/<int:snapshot_id>` → `views.agent_snapshot_payload` (`apps/assets/urls.py`)
- `agents/<int:agent_id>/link` → `views.agent_link` (`apps/assets/urls.py`)
- `agents/<int:agent_id>/unlink` → `views.agent_unlink` (`apps/assets/urls.py`)
- `agents/<int:agent_id>/toggle` → `views.agent_toggle` (`apps/assets/urls.py`)
- `agents/<int:agent_id>/delete` → `views.agent_delete` (`apps/assets/urls.py`)
- `<int:asset_id>` → `views.asset_detail` (`apps/assets/urls.py`)
- `<int:asset_id>/edit` → `views.asset_edit` (`apps/assets/urls.py`)
- `<int:asset_id>/check-out` → `views.asset_check_out` (`apps/assets/urls.py`)
- `<int:asset_id>/check-in` → `views.asset_check_in` (`apps/assets/urls.py`)
- `<int:asset_id>/status` → `views.asset_status` (`apps/assets/urls.py`)
- `<int:asset_id>/label` → `views.asset_label` (`apps/assets/urls.py`)
- `login` → `views.login_view` (`apps/core/urls.py`)
- `login/verify` → `views.login_verify` (`apps/core/urls.py`)
- `logout` → `views.logout_view` (`apps/core/urls.py`)
- `documentation/` → `views.documentation` (`apps/core/urls.py`)
- `password-reset` → `views.password_reset_request` (`apps/core/urls.py`)
- `password-reset/confirm/<uidb64>/<token>` → `views.password_reset_confirm` (`apps/core/urls.py`)
- `security/` → `views.security_center` (`apps/core/urls.py`)
- `security/mfa` → `views.security_mfa` (`apps/core/urls.py`)
- `security/password` → `views.security_password` (`apps/core/urls.py`)
- `robots.txt` → `views.robots_txt` (`apps/core/urls.py`)
- `dashboard` → `views.dashboard` (`apps/core/urls.py`)
- `api/presence/status` → `views.presence_status` (`apps/core/urls.py`)
- `api/presence/update` → `views.presence_update` (`apps/core/urls.py`)
- `api/attendance/clock-in` → `views.attendance_clock_in` (`apps/core/urls.py`)
- `api/attendance/clock-out` → `views.attendance_clock_out` (`apps/core/urls.py`)
- `health` → `views.health` (`apps/core/urls.py`)
- `dashboard` → `views.dashboard` (`apps/crm/urls.py`)
- `clients` → `views.client_list` (`apps/crm/urls.py`)
- `clients/create` → `views.client_create` (`apps/crm/urls.py`)
- `clients/view/<int:pk>` → `views.client_view` (`apps/crm/urls.py`)
- `clients/edit/<int:pk>` → `views.client_edit` (`apps/crm/urls.py`)
- `clients/delete/<int:pk>` → `views.client_delete` (`apps/crm/urls.py`)
- `clients/export` → `views.client_export` (`apps/crm/urls.py`)
- `vendors` → `views.vendor_list` (`apps/crm/urls.py`)
- `vendors/create` → `views.vendor_create` (`apps/crm/urls.py`)
- `vendors/view/<int:pk>` → `views.vendor_view` (`apps/crm/urls.py`)
- `vendors/edit/<int:pk>` → `views.vendor_edit` (`apps/crm/urls.py`)
- `vendors/delete/<int:pk>` → `views.vendor_delete` (`apps/crm/urls.py`)
- `vendors/export` → `views.vendor_export` (`apps/crm/urls.py`)
- `reports` → `views.reports` (`apps/crm/urls.py`)
- `dashboard` → `views.dashboard` (`apps/helpdesk/urls.py`)
- `tickets` → `views.tickets` (`apps/helpdesk/urls.py`)
- `tickets/new` → `views.ticket_create` (`apps/helpdesk/urls.py`)
- `tickets/<int:ticket_id>` → `views.ticket_detail` (`apps/helpdesk/urls.py`)
- `tickets/<int:ticket_id>/reply` → `views.ticket_reply` (`apps/helpdesk/urls.py`)
- `tickets/<int:ticket_id>/update` → `views.ticket_update` (`apps/helpdesk/urls.py`)
- `tickets/<int:ticket_id>/notify` → `views.ticket_notify_client` (`apps/helpdesk/urls.py`)
- `settings` → `views.settings_page` (`apps/helpdesk/urls.py`)
- `settings/teams` → `views.teams` (`apps/helpdesk/urls.py`)
- `settings/teams/new` → `views.team_create` (`apps/helpdesk/urls.py`)
- `settings/teams/<int:team_id>/edit` → `views.team_edit` (`apps/helpdesk/urls.py`)
- `settings/mailbox` → `views.settings_mailbox` (`apps/helpdesk/urls.py`)
- `settings/sla` → `views.settings_sla` (`apps/helpdesk/urls.py`)
- `settings/survey` → `views.settings_survey` (`apps/helpdesk/urls.py`)
- `settings/agents` → `views.settings_agents` (`apps/helpdesk/urls.py`)
- `settings/poll` → `views.settings_poll` (`apps/helpdesk/urls.py`)
- `settings/routing` → `views.routing_rules` (`apps/helpdesk/urls.py`)
- `settings/routing/new` → `views.routing_rule_create` (`apps/helpdesk/urls.py`)
- `settings/routing/<int:rule_id>/edit` → `views.routing_rule_edit` (`apps/helpdesk/urls.py`)
- `settings/routing/<int:rule_id>/delete` → `views.routing_rule_delete` (`apps/helpdesk/urls.py`)
- `status/<int:ticket_id>/<str:token>/` → `views.client_status` (`apps/helpdesk/urls.py`)
- `contracts` → `views.contracts` (`apps/helpdesk/urls.py`)
- `contracts/new` → `views.contract_create` (`apps/helpdesk/urls.py`)
- `contracts/<int:contract_id>` → `views.contract_detail` (`apps/helpdesk/urls.py`)
- `contracts/<int:contract_id>/edit` → `views.contract_edit` (`apps/helpdesk/urls.py`)
- `contracts/<int:contract_id>/schedule-health` → `views.schedule_health_check` (`apps/helpdesk/urls.py`)
- `health-checks` → `views.health_checks` (`apps/helpdesk/urls.py`)
- `health-checks/<int:check_id>/complete` → `views.health_check_complete` (`apps/helpdesk/urls.py`)
- `dashboard` → `views.dashboard` (`apps/hr/urls.py`)
- `employees` → `views.employee_list` (`apps/hr/urls.py`)
- `employees/create` → `views.employee_create` (`apps/hr/urls.py`)
- `employees/store` → `views.employee_create` (`apps/hr/urls.py`)
- `employees/view/<int:id>` → `views.employee_view` (`apps/hr/urls.py`)
- `employees/edit/<int:id>` → `views.employee_edit` (`apps/hr/urls.py`)
- `employees/update/<int:id>` → `views.employee_edit` (`apps/hr/urls.py`)
- `employees/delete/<int:id>` → `views.employee_delete` (`apps/hr/urls.py`)
- `employees/export` → `views.employee_export` (`apps/hr/urls.py`)
- `employee/dashboard` → `views.employee_dashboard` (`apps/hr/urls.py`)
- `departments` → `views.department_list` (`apps/hr/urls.py`)
- `departments/create` → `views.department_create` (`apps/hr/urls.py`)
- `departments/store` → `views.department_create` (`apps/hr/urls.py`)
- `departments/edit/<int:id>` → `views.department_edit` (`apps/hr/urls.py`)
- `departments/update/<int:id>` → `views.department_edit` (`apps/hr/urls.py`)
- `departments/delete/<int:id>` → `views.department_delete` (`apps/hr/urls.py`)
- `positions` → `views.position_list` (`apps/hr/urls.py`)
- `positions/create` → `views.position_create` (`apps/hr/urls.py`)
- `positions/store` → `views.position_create` (`apps/hr/urls.py`)
- `positions/edit/<int:id>` → `views.position_edit` (`apps/hr/urls.py`)
- `positions/update/<int:id>` → `views.position_edit` (`apps/hr/urls.py`)
- `positions/view/<int:id>` → `views.position_view` (`apps/hr/urls.py`)
- `positions/delete/<int:id>` → `views.position_delete` (`apps/hr/urls.py`)
- `attendance` → `views.attendance_index` (`apps/hr/urls.py`)
- `attendance/clock-in` → `views.attendance_clock_in` (`apps/hr/urls.py`)
- `attendance/clock-out` → `views.attendance_clock_out` (`apps/hr/urls.py`)
- `attendance/my-time` → `views.attendance_my_time` (`apps/hr/urls.py`)
- `attendance/summary` → `views.attendance_summary` (`apps/hr/urls.py`)
- `leave` → `views.leave_index` (`apps/hr/urls.py`)
- `leave/request` → `views.leave_request` (`apps/hr/urls.py`)
- `leave/store` → `views.leave_store` (`apps/hr/urls.py`)
- `leave/my-requests` → `views.leave_my_requests` (`apps/hr/urls.py`)
- `leave/pending` → `views.leave_pending` (`apps/hr/urls.py`)
- `leave/view/<int:id>` → `views.leave_view` (`apps/hr/urls.py`)
- `leave/approve/<int:id>` → `views.leave_approve` (`apps/hr/urls.py`)
- `leave/reject/<int:id>` → `views.leave_reject` (`apps/hr/urls.py`)
- `leave/cancel/<int:id>` → `views.leave_cancel` (`apps/hr/urls.py`)
- `leave/calendar` → `views.leave_calendar` (`apps/hr/urls.py`)
- `leave/balance` → `views.leave_balance` (`apps/hr/urls.py`)
- `leave/types` → `views.leave_types` (`apps/hr/urls.py`)
- `leave/types/create` → `views.leave_type_create` (`apps/hr/urls.py`)
- `leave/types/store` → `views.leave_type_create` (`apps/hr/urls.py`)
- `leave/types/edit/<int:id>` → `views.leave_type_edit` (`apps/hr/urls.py`)
- `leave/types/update/<int:id>` → `views.leave_type_edit` (`apps/hr/urls.py`)
- `leave/overtime` → `views.overtime_index` (`apps/hr/urls.py`)
- `leave/overtime/store` → `views.overtime_store` (`apps/hr/urls.py`)
- `leave/pending-overtime` → `views.pending_overtime` (`apps/hr/urls.py`)
- `leave/overtime/approve/<int:id>` → `views.overtime_approve` (`apps/hr/urls.py`)
- `leave/overtime/reject/<int:id>` → `views.overtime_reject` (`apps/hr/urls.py`)
- `leave/approvers` → `views.approvers` (`apps/hr/urls.py`)
- `leave/approvers/store` → `views.approver_create` (`apps/hr/urls.py`)
- `leave/approvers/create` → `views.approver_create` (`apps/hr/urls.py`)
- `leave/approvers/edit/<int:id>` → `views.approver_edit` (`apps/hr/urls.py`)
- `leave/approvers/update/<int:id>` → `views.approver_edit` (`apps/hr/urls.py`)
- `leave/approvers/delete/<int:id>` → `views.approver_delete` (`apps/hr/urls.py`)
- `performance` → `views.performance_index` (`apps/hr/urls.py`)
- `performance/create` → `views.performance_create` (`apps/hr/urls.py`)
- `performance/store` → `views.performance_create` (`apps/hr/urls.py`)
- `performance/view/<int:id>` → `views.performance_view` (`apps/hr/urls.py`)
- `performance/goals` → `views.goals` (`apps/hr/urls.py`)
- `performance/create-goal` → `views.goal_create` (`apps/hr/urls.py`)
- `performance/store-goal` → `views.goal_create` (`apps/hr/urls.py`)
- `performance/feedback` → `views.feedback` (`apps/hr/urls.py`)
- `performance/give-feedback` → `views.feedback` (`apps/hr/urls.py`)
- `performance/store-feedback` → `views.feedback` (`apps/hr/urls.py`)
- `recruitment/jobs` → `views.recruitment_jobs` (`apps/hr/urls.py`)
- `recruitment/create-job` → `views.recruitment_job_create` (`apps/hr/urls.py`)
- `recruitment/store-job` → `views.recruitment_job_create` (`apps/hr/urls.py`)
- `recruitment/job/<int:id>` → `views.recruitment_job_view` (`apps/hr/urls.py`)
- `recruitment/edit-job/<int:id>` → `views.recruitment_job_edit` (`apps/hr/urls.py`)
- `recruitment/update-job/<int:id>` → `views.recruitment_job_edit` (`apps/hr/urls.py`)
- `recruitment/delete-job/<int:id>` → `views.recruitment_job_delete` (`apps/hr/urls.py`)
- `recruitment/candidates` → `views.recruitment_candidates` (`apps/hr/urls.py`)
- `recruitment/create-candidate` → `views.recruitment_candidate_create` (`apps/hr/urls.py`)
- `recruitment/store-candidate` → `views.recruitment_candidate_create` (`apps/hr/urls.py`)
- `recruitment/candidate/<int:id>` → `views.recruitment_candidate_view` (`apps/hr/urls.py`)
- `recruitment/candidate/update-status/<int:id>` → `views.recruitment_candidate_view` (`apps/hr/urls.py`)
- `recruitment/interviews` → `views.recruitment_interviews` (`apps/hr/urls.py`)
- `recruitment/schedule-interview` → `views.recruitment_interview_create` (`apps/hr/urls.py`)
- `recruitment/store-interview` → `views.recruitment_interview_create` (`apps/hr/urls.py`)
- `recruitment/interview/<int:id>` → `views.recruitment_interview_view` (`apps/hr/urls.py`)
- `recruitment/interview/feedback/<int:id>` → `views.recruitment_interview_view` (`apps/hr/urls.py`)
- `payroll` → `views.payroll_index` (`apps/hr/urls.py`)
- `payroll/create-period` → `views.payroll_create_period` (`apps/hr/urls.py`)
- `payroll/store-period` → `views.payroll_create_period` (`apps/hr/urls.py`)
- `payroll/process/<int:id>` → `views.payroll_process` (`apps/hr/urls.py`)
- `payroll/calculate/<int:id>` → `views.payroll_calculate` (`apps/hr/urls.py`)
- `payroll/view/<int:id>` → `views.payroll_view` (`apps/hr/urls.py`)
- `payroll/approve/<int:id>` → `views.payroll_approve` (`apps/hr/urls.py`)
- `payroll/mark-paid/<int:id>` → `views.payroll_mark_paid` (`apps/hr/urls.py`)
- `payroll/payslip/<int:employeeId>/<int:periodId>` → `views.payroll_payslip` (`apps/hr/urls.py`)
- `recognition` → `views.recognition_index` (`apps/hr/urls.py`)
- `recognition/badges` → `views.recognition_badges` (`apps/hr/urls.py`)
- `recognition/give` → `views.recognition_give` (`apps/hr/urls.py`)
- `recognition/store` → `views.recognition_give` (`apps/hr/urls.py`)
- `recognition/leaderboard` → `views.recognition_leaderboard` (`apps/hr/urls.py`)
- `wellness` → `views.wellness_index` (`apps/hr/urls.py`)
- `wellness/checkin` → `views.wellness_checkin` (`apps/hr/urls.py`)
- `wellness/store-checkin` → `views.wellness_checkin` (`apps/hr/urls.py`)
- `wellness/team` → `views.wellness_team` (`apps/hr/urls.py`)
- `training` → `views.training_index` (`apps/hr/urls.py`)
- `training/create` → `views.training_create` (`apps/hr/urls.py`)
- `training/store` → `views.training_create` (`apps/hr/urls.py`)
- `training/my-trainings` → `views.training_my` (`apps/hr/urls.py`)
- `training/enroll` → `views.training_enroll` (`apps/hr/urls.py`)
- `training/complete/<int:id>` → `views.training_complete` (`apps/hr/urls.py`)
- `succession` → `views.succession_index` (`apps/hr/urls.py`)
- `succession/create` → `views.succession_create` (`apps/hr/urls.py`)
- `succession/store` → `views.succession_create` (`apps/hr/urls.py`)
- `succession/edit/<int:id>` → `views.succession_edit` (`apps/hr/urls.py`)
- `succession/update/<int:id>` → `views.succession_edit` (`apps/hr/urls.py`)
- `succession/view/<int:id>` → `views.succession_view` (`apps/hr/urls.py`)
- `analytics` → `views.analytics_index` (`apps/hr/urls.py`)
- `reports` → `views.reports_index` (`apps/hr/urls.py`)
- `reports/employees` → `views.report_employees` (`apps/hr/urls.py`)
- `reports/leave` → `views.report_leave` (`apps/hr/urls.py`)
- `reports/attendance` → `views.report_attendance` (`apps/hr/urls.py`)
- `reports/performance` → `views.report_performance` (`apps/hr/urls.py`)
- `reports/recruitment` → `views.report_recruitment` (`apps/hr/urls.py`)
- `reports/payroll` → `views.report_payroll` (`apps/hr/urls.py`)
- `reports/export-center` → `views.reports_index` (`apps/hr/urls.py`)
- `reports/export` → `views.report_export` (`apps/hr/urls.py`)
- `dashboard` → `views.dashboard` (`apps/inventory/urls.py`)
- `products` → `views.products` (`apps/inventory/urls.py`)
- `products/create` → `views.product_create` (`apps/inventory/urls.py`)
- `products/store` → `views.product_create` (`apps/inventory/urls.py`)
- `products/view/<int:pk>` → `views.product_view` (`apps/inventory/urls.py`)
- `products/edit/<int:pk>` → `views.product_edit` (`apps/inventory/urls.py`)
- `products/update/<int:pk>` → `views.product_edit` (`apps/inventory/urls.py`)
- `products/delete/<int:pk>` → `views.product_delete` (`apps/inventory/urls.py`)
- `categories` → `views.categories` (`apps/inventory/urls.py`)
- `categories/create` → `views.category_create` (`apps/inventory/urls.py`)
- `categories/store` → `views.category_create` (`apps/inventory/urls.py`)
- `categories/edit/<int:pk>` → `views.category_edit` (`apps/inventory/urls.py`)
- `categories/update/<int:pk>` → `views.category_edit` (`apps/inventory/urls.py`)
- `categories/delete/<int:pk>` → `views.category_delete` (`apps/inventory/urls.py`)
- `stock-movements` → `views.stock_movements` (`apps/inventory/urls.py`)
- `stock-movements/product/<int:pk>` → `views.stock_movements_by_product` (`apps/inventory/urls.py`)
- `stock-transfers` → `views.stock_transfers` (`apps/inventory/urls.py`)
- `stock-transfers/create` → `views.stock_transfer_create` (`apps/inventory/urls.py`)
- `stock-transfers/store` → `views.stock_transfer_create` (`apps/inventory/urls.py`)
- `stock-transfers/view/<int:pk>` → `views.stock_transfer_view` (`apps/inventory/urls.py`)
- `stock-transfers/complete/<int:pk>` → `views.stock_transfer_complete` (`apps/inventory/urls.py`)
- `stock-adjustments` → `views.stock_adjustments` (`apps/inventory/urls.py`)
- `stock-adjustments/create` → `views.stock_adjustment_create` (`apps/inventory/urls.py`)
- `stock-adjustments/store` → `views.stock_adjustment_create` (`apps/inventory/urls.py`)
- `stock-adjustments/view/<int:pk>` → `views.stock_adjustment_view` (`apps/inventory/urls.py`)
- `stock-adjustments/approve/<int:pk>` → `views.stock_adjustment_approve` (`apps/inventory/urls.py`)
- `reports` → `views.reports` (`apps/inventory/urls.py`)
- `reports/stock-levels` → `views.report_stock_levels` (`apps/inventory/urls.py`)
- `reports/stock-value` → `views.report_stock_value` (`apps/inventory/urls.py`)
- `reports/low-stock` → `views.report_low_stock` (`apps/inventory/urls.py`)
- `reports/export` → `views.report_export` (`apps/inventory/urls.py`)
- `dashboard` → `views.dashboard` (`apps/invoices/urls.py`)
- `list` → `views.invoice_list` (`apps/invoices/urls.py`)
- `create` → `views.invoice_create` (`apps/invoices/urls.py`)
- `store` → `views.invoice_create` (`apps/invoices/urls.py`)
- `view/<int:pk>` → `views.invoice_view` (`apps/invoices/urls.py`)
- `view/<int:pk>/pdf` → `views.invoice_pdf` (`apps/invoices/urls.py`)
- `send/<int:pk>` → `views.invoice_send` (`apps/invoices/urls.py`)
- `edit/<int:pk>` → `views.invoice_edit` (`apps/invoices/urls.py`)
- `update/<int:pk>` → `views.invoice_edit` (`apps/invoices/urls.py`)
- `pay/<int:pk>` → `views.invoice_pay` (`apps/invoices/urls.py`)
- `receivables` → `views.receivables` (`apps/invoices/urls.py`)
- `reports` → `views.reports` (`apps/invoices/urls.py`)
- `export` → `views.invoice_export` (`apps/invoices/urls.py`)
- `dashboard` → `views.dashboard` (`apps/pos/urls.py`)
- `checkout` → `views.checkout` (`apps/pos/urls.py`)
- `sales` → `views.sales` (`apps/pos/urls.py`)
- `sales/<int:sale_id>` → `views.receipt` (`apps/pos/urls.py`)
- `sales/<int:sale_id>/receipt` → `views.receipt` (`apps/pos/urls.py`)
- `sales/<int:sale_id>/void` → `views.sale_void` (`apps/pos/urls.py`)
- `sales/<int:sale_id>/refund` → `views.sale_refund` (`apps/pos/urls.py`)
- `refunds/<int:refund_id>` → `views.refund_receipt` (`apps/pos/urls.py`)
- `sessions` → `views.session_list` (`apps/pos/urls.py`)
- `sessions/open` → `views.session_open` (`apps/pos/urls.py`)
- `sessions/<int:session_id>` → `views.session_detail` (`apps/pos/urls.py`)
- `sessions/<int:session_id>/close` → `views.session_close` (`apps/pos/urls.py`)
- `sessions/<int:session_id>/report` → `views.session_report` (`apps/pos/urls.py`)
- `sessions/<int:session_id>/report.csv` → `views.session_report_csv` (`apps/pos/urls.py`)
- `operators` → `views.operator_settings` (`apps/pos/urls.py`)
- `api/lookup` → `views.api_lookup` (`apps/pos/urls.py`)
- `api/operator` → `views.api_operator` (`apps/pos/urls.py`)
- `dashboard` → `views.dashboard` (`apps/project_management/urls.py`)
- `portfolio` → `views.portfolio` (`apps/project_management/urls.py`)
- `create` → `views.project_create` (`apps/project_management/urls.py`)
- `edit/<int:pk>` → `views.project_edit` (`apps/project_management/urls.py`)
- `<int:pk>` → `views.project_detail` (`apps/project_management/urls.py`)
- `<int:pk>/lock-baseline` → `views.project_lock_baseline` (`apps/project_management/urls.py`)
- `tender` → `views.tender` (`apps/project_management/urls.py`)
- `gantt/<int:pk>` → `views.gantt` (`apps/project_management/urls.py`)
- `gantt/<int:pk>/download` → `views.gantt_download` (`apps/project_management/urls.py`)
- `gantt/<int:pk>/reschedule/<int:task_id>` → `views.task_reschedule` (`apps/project_management/urls.py`)
- `tasks/my` → `views.my_tasks` (`apps/project_management/urls.py`)
- `my-tasks` → `views.my_tasks` (`apps/project_management/urls.py`)
- `<int:pk>/tasks` → `views.task_list` (`apps/project_management/urls.py`)
- `<int:pk>/tasks/create` → `views.task_create` (`apps/project_management/urls.py`)
- `<int:pk>/tasks/edit/<int:task_id>` → `views.task_edit` (`apps/project_management/urls.py`)
- `<int:pk>/board` → `views.board` (`apps/project_management/urls.py`)
- `<int:pk>/board/move` → `views.board_move` (`apps/project_management/urls.py`)
- `<int:pk>/team` → `views.team` (`apps/project_management/urls.py`)
- `<int:pk>/team/remove/<int:member_id>` → `views.team_member_remove` (`apps/project_management/urls.py`)
- `<int:pk>/timesheets` → `views.timesheets` (`apps/project_management/urls.py`)
- `<int:pk>/timesheets/<int:entry_id>/decision` → `views.time_entry_decision` (`apps/project_management/urls.py`)
- `expenses` → `views.expenses_all` (`apps/project_management/urls.py`)
- `<int:pk>/expenses` → `views.expenses` (`apps/project_management/urls.py`)
- `<int:pk>/expenses/<int:expense_id>/decision` → `views.expense_decision` (`apps/project_management/urls.py`)
- `<int:pk>/moms` → `views.moms` (`apps/project_management/urls.py`)
- `<int:pk>/moms/create` → `views.mom_create` (`apps/project_management/urls.py`)
- `<int:pk>/moms/edit/<int:mom_id>` → `views.mom_edit` (`apps/project_management/urls.py`)
- `<int:pk>/moms/view/<int:mom_id>` → `views.mom_detail` (`apps/project_management/urls.py`)
- `<int:pk>/moms/view/<int:mom_id>/pdf` → `views.mom_pdf_download` (`apps/project_management/urls.py`)
- `<int:pk>/moms/<int:mom_id>/send` → `views.mom_send` (`apps/project_management/urls.py`)
- `<int:pk>/change-requests` → `views.change_requests` (`apps/project_management/urls.py`)
- `<int:pk>/change-requests/create` → `views.change_request_create` (`apps/project_management/urls.py`)
- `<int:pk>/change-requests/view/<int:cr_id>` → `views.change_request_detail` (`apps/project_management/urls.py`)
- `<int:pk>/change-requests/<int:cr_id>/send` → `views.change_request_send` (`apps/project_management/urls.py`)
- `approvals` → `views.approvals_hub` (`apps/project_management/urls.py`)
- `<int:pk>/send-uat` → `views.project_send_uat` (`apps/project_management/urls.py`)
- `approval/<str:token>` → `views.approval` (`apps/project_management/urls.py`)
- `audit` → `views.audit_log` (`apps/project_management/urls.py`)
- `<int:pk>/audit` → `views.audit_log` (`apps/project_management/urls.py`)
- `handovers` → `views.handover_index` (`apps/project_management/urls.py`)
- `handover` → `views.handover_index` (`apps/project_management/urls.py`)
- `handovers/<int:handover_id>` → `views.handover_detail` (`apps/project_management/urls.py`)
- `<int:pk>/handover` → `views.handover_project` (`apps/project_management/urls.py`)
- `scorecards` → `views.scorecards` (`apps/project_management/urls.py`)
- `sla` → `views.sla_hub` (`apps/project_management/urls.py`)
- `sla/contracts/create` → `views.sla_contract_create` (`apps/project_management/urls.py`)
- `sla/contracts/<int:contract_id>` → `views.sla_contract_detail` (`apps/project_management/urls.py`)
- `sla/contracts/<int:contract_id>/edit` → `views.sla_contract_edit` (`apps/project_management/urls.py`)
- `sla/contracts/<int:contract_id>/schedule-health` → `views.health_check_schedule` (`apps/project_management/urls.py`)
- `sla/convert/<int:pk>` → `views.sla_contract_convert` (`apps/project_management/urls.py`)
- `sla/tickets` → `views.sla_tickets` (`apps/project_management/urls.py`)
- `sla/tickets/create` → `views.sla_ticket_create` (`apps/project_management/urls.py`)
- `sla/tickets/<int:ticket_id>` → `views.sla_ticket_detail` (`apps/project_management/urls.py`)
- `sla/tickets/<int:ticket_id>/update` → `views.sla_ticket_update` (`apps/project_management/urls.py`)
- `sla/tickets/from-task/<int:task_id>` → `views.sla_ticket_from_task` (`apps/project_management/urls.py`)
- `sla/health-checks` → `views.health_checks` (`apps/project_management/urls.py`)
- `sla/health-checks/<int:check_id>/complete` → `views.health_check_complete` (`apps/project_management/urls.py`)
- `analytics` → `views.analytics` (`apps/project_management/urls.py`)
- `analytics/query` → `views.analytics_query` (`apps/project_management/urls.py`)
- `analytics/export` → `views.analytics_export` (`apps/project_management/urls.py`)
- `analytics/reports` → `views.reports` (`apps/project_management/urls.py`)
- `analytics/reports/save` → `views.report_save` (`apps/project_management/urls.py`)
- `analytics/reports/<int:report_id>` → `views.report_detail` (`apps/project_management/urls.py`)
- `analytics/reports/<int:report_id>/export` → `views.report_export` (`apps/project_management/urls.py`)
- `analytics/reports/<int:report_id>/pdf` → `views.report_pdf_download` (`apps/project_management/urls.py`)
- `analytics/reports/<int:report_id>/dispatch` → `views.report_dispatch` (`apps/project_management/urls.py`)
- `dashboards` → `views.dashboards` (`apps/project_management/urls.py`)
- `dashboards/create` → `views.dashboard_create` (`apps/project_management/urls.py`)
- `dashboards/<int:dashboard_id>` → `views.dashboard_detail` (`apps/project_management/urls.py`)
- `dashboards/<int:dashboard_id>/edit` → `views.dashboard_edit` (`apps/project_management/urls.py`)
- `dashboards/<int:dashboard_id>/delete` → `views.dashboard_delete` (`apps/project_management/urls.py`)
- `license` → `views.license_features` (`apps/project_management/urls.py`)
- `license/<int:flag_id>/toggle` → `views.flag_toggle` (`apps/project_management/urls.py`)
- `dashboard` → `views.dashboard` (`apps/purchasing/urls.py`)
- `purchase-orders` → `views.purchase_orders` (`apps/purchasing/urls.py`)
- `purchase-orders/create` → `views.purchase_order_create` (`apps/purchasing/urls.py`)
- `purchase-orders/store` → `views.purchase_order_create` (`apps/purchasing/urls.py`)
- `purchase-orders/view/<int:pk>` → `views.purchase_order_view` (`apps/purchasing/urls.py`)
- `purchase-orders/edit/<int:pk>` → `views.purchase_order_edit` (`apps/purchasing/urls.py`)
- `purchase-orders/update/<int:pk>` → `views.purchase_order_edit` (`apps/purchasing/urls.py`)
- `purchase-orders/delete/<int:pk>` → `views.purchase_order_delete` (`apps/purchasing/urls.py`)
- `purchase-orders/send/<int:pk>` → `views.purchase_order_send` (`apps/purchasing/urls.py`)
- `purchase-orders/confirm/<int:pk>` → `views.purchase_order_confirm` (`apps/purchasing/urls.py`)
- `goods-receipts` → `views.goods_receipts` (`apps/purchasing/urls.py`)
- `goods-receipts/create` → `views.goods_receipt_create` (`apps/purchasing/urls.py`)
- `goods-receipts/store` → `views.goods_receipt_create` (`apps/purchasing/urls.py`)
- `goods-receipts/view/<int:pk>` → `views.goods_receipt_view` (`apps/purchasing/urls.py`)
- `supplier-bills` → `views.supplier_bills` (`apps/purchasing/urls.py`)
- `supplier-bills/create` → `views.supplier_bill_create` (`apps/purchasing/urls.py`)
- `supplier-bills/store` → `views.supplier_bill_create` (`apps/purchasing/urls.py`)
- `supplier-bills/view/<int:pk>` → `views.supplier_bill_view` (`apps/purchasing/urls.py`)
- `supplier-bills/approve/<int:pk>` → `views.supplier_bill_approve` (`apps/purchasing/urls.py`)
- `supplier-payments` → `views.supplier_payments` (`apps/purchasing/urls.py`)
- `supplier-payments/create` → `views.supplier_payment_create` (`apps/purchasing/urls.py`)
- `supplier-payments/store` → `views.supplier_payment_create` (`apps/purchasing/urls.py`)
- `supplier-payments/view/<int:pk>` → `views.supplier_payment_view` (`apps/purchasing/urls.py`)
- `rfq` → `views.rfq_list` (`apps/purchasing/urls.py`)
- `rfq/create` → `views.rfq_create` (`apps/purchasing/urls.py`)
- `rfq/store` → `views.rfq_create` (`apps/purchasing/urls.py`)
- `rfq/view/<int:pk>` → `views.rfq_view` (`apps/purchasing/urls.py`)
- `rfq/send/<int:pk>` → `views.rfq_send` (`apps/purchasing/urls.py`)
- `reports` → `views.reports` (`apps/purchasing/urls.py`)
- `reports/ap-aging` → `views.report_ap_aging` (`apps/purchasing/urls.py`)
- `reports/purchase-summary` → `views.report_purchase_summary` (`apps/purchasing/urls.py`)
- `reports/export` → `views.report_export` (`apps/purchasing/urls.py`)
- `license/activate` → `views.licence_activate` (`apps/saas/urls.py`)
- `pricing` → `views.pricing` (`apps/saas/urls.py`)
- `contact` → `views.contact` (`apps/saas/urls.py`)
- `signup` → `views.signup` (`apps/saas/urls.py`)
- `api/licence/manifest` → `views.licence_manifest_view` (`apps/saas/urls.py`)
- `billing/` → `views.billing` (`apps/saas/urls.py`)
- `billing/domains/add/` → `views.billing_domain_add` (`apps/saas/urls.py`)
- `billing/domains/<int:domain_id>/verify/` → `views.billing_domain_verify` (`apps/saas/urls.py`)
- `billing/domains/<int:domain_id>/primary/` → `views.billing_domain_primary` (`apps/saas/urls.py`)
- `billing/domains/<int:domain_id>/remove/` → `views.billing_domain_remove` (`apps/saas/urls.py`)
- `billing/receipts/<int:pk>/` → `views.billing_receipt` (`apps/saas/urls.py`)
- `billing/gateway/stripe/start/<int:pk>/` → `views.billing_stripe_start` (`apps/saas/urls.py`)
- `billing/gateway/stripe/return/` → `views.billing_stripe_return` (`apps/saas/urls.py`)
- `billing/gateway/mpesa/status/<int:pk>/` → `views.billing_mpesa_status` (`apps/saas/urls.py`)
- `billing/gateway/stripe/webhook/` → `views.stripe_webhook` (`apps/saas/urls.py`)
- `billing/gateway/mpesa/callback/` → `views.mpesa_callback` (`apps/saas/urls.py`)
- `announcements/<int:pk>/dismiss/` → `views.dismiss_announcement` (`apps/saas/urls.py`)
- `cloud/` → `views.cloud_dashboard` (`apps/saas/urls.py`)
- `cloud/leads/` → `views.cloud_leads` (`apps/saas/urls.py`)
- `cloud/leads/new/` → `views.cloud_lead_create` (`apps/saas/urls.py`)
- `cloud/leads/<int:lead_id>/` → `views.cloud_lead_detail` (`apps/saas/urls.py`)
- `cloud/leads/<int:lead_id>/update/` → `views.cloud_lead_update` (`apps/saas/urls.py`)
- `cloud/leads/<int:lead_id>/note/` → `views.cloud_lead_note` (`apps/saas/urls.py`)
- `cloud/leads/<int:lead_id>/convert/` → `views.cloud_lead_convert` (`apps/saas/urls.py`)
- `cloud/tenants/` → `views.cloud_tenants` (`apps/saas/urls.py`)
- `cloud/tenants/new/` → `views.cloud_tenant_create` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/` → `views.cloud_tenant_detail` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/licenses/issue/` → `views.cloud_issue_license` (`apps/saas/urls.py`)
- `cloud/licenses/<int:license_id>/download/` → `views.cloud_download_license` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/edit/` → `views.cloud_tenant_edit` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/modules/<int:module_id>/toggle/` → `views.cloud_toggle_module` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/trial/extend/` → `views.cloud_extend_trial` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/status/` → `views.cloud_set_status` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/domains/<int:domain_id>/revoke/` → `views.cloud_tenant_domain_revoke` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/payments/record/` → `views.cloud_record_payment` (`apps/saas/urls.py`)
- `cloud/tenants/<int:tenant_id>/impersonate/` → `views.cloud_impersonate` (`apps/saas/urls.py`)
- `cloud/payments/<int:payment_id>/confirm/` → `views.cloud_confirm_payment` (`apps/saas/urls.py`)
- `cloud/billing/` → `views.cloud_billing` (`apps/saas/urls.py`)
- `cloud/announcements/` → `views.cloud_announcements` (`apps/saas/urls.py`)
- `cloud/announcements/<int:pk>/toggle/` → `views.cloud_announcement_toggle` (`apps/saas/urls.py`)
- `cloud/plans/` → `views.cloud_plans` (`apps/saas/urls.py`)
- `cloud/plans/<int:plan_id>/edit/` → `views.cloud_plan_edit` (`apps/saas/urls.py`)
- `cloud/settings/<str:group>/` → `views.cloud_settings` (`apps/saas/urls.py`)
- `cloud/return/` → `views.cloud_return` (`apps/saas/urls.py`)
- `dashboard` → `views.dashboard` (`apps/sales/urls.py`)
- `quotes` → `views.quote_list` (`apps/sales/urls.py`)
- `quotes/create` → `views.quote_create` (`apps/sales/urls.py`)
- `quotes/view/<int:pk>` → `views.quote_view` (`apps/sales/urls.py`)
- `quotes/pdf/<int:pk>` → `views.quote_pdf` (`apps/sales/urls.py`)
- `quotes/send/<int:pk>` → `views.quote_send` (`apps/sales/urls.py`)
- `quotes/edit/<int:pk>` → `views.quote_edit` (`apps/sales/urls.py`)
- `quotes/approve/<int:pk>` → `views.quote_approve` (`apps/sales/urls.py`)
- `quotes/convert/<int:pk>` → `views.quote_convert` (`apps/sales/urls.py`)
- `quotes/delete/<int:pk>` → `views.quote_delete` (`apps/sales/urls.py`)
- `pipeline` → `views.pipeline` (`apps/sales/urls.py`)
- `reports` → `views.reports` (`apps/sales/urls.py`)
- `reports/sales` → `views.report_sales` (`apps/sales/urls.py`)
- `reports/quotes` → `views.report_quotes` (`apps/sales/urls.py`)
- `reports/export` → `views.report_export` (`apps/sales/urls.py`)
- `company` → `views.company` (`apps/settings_center/urls.py`)
- `users` → `views.users` (`apps/settings_center/urls.py`)
- `users/create` → `views.user_create` (`apps/settings_center/urls.py`)
- `users/store` → `views.user_create` (`apps/settings_center/urls.py`)
- `users/edit/<int:id>` → `views.user_edit` (`apps/settings_center/urls.py`)
- `users/update/<int:id>` → `views.user_edit` (`apps/settings_center/urls.py`)
- `users/delete/<int:id>` → `views.user_delete` (`apps/settings_center/urls.py`)
- `roles` → `views.roles` (`apps/settings_center/urls.py`)
- `roles/create` → `views.role_create` (`apps/settings_center/urls.py`)
- `roles/store` → `views.role_create` (`apps/settings_center/urls.py`)
- `roles/edit/<int:id>` → `views.role_edit` (`apps/settings_center/urls.py`)
- `roles/update/<int:id>` → `views.role_edit` (`apps/settings_center/urls.py`)
- `roles/delete/<int:id>` → `views.role_delete` (`apps/settings_center/urls.py`)
- `roles/assign` → `views.multi_roles` (`apps/settings_center/urls.py`)
- `roles/store-assignment` → `views.multi_roles` (`apps/settings_center/urls.py`)
- `multi-roles` → `views.multi_roles` (`apps/settings_center/urls.py`)
- `multi-roles/update` → `views.multi_roles` (`apps/settings_center/urls.py`)
- `access` → `views.module_access` (`apps/settings_center/urls.py`)
- `access/create` → `views.module_access_form` (`apps/settings_center/urls.py`)
- `access/edit/<int:id>` → `views.module_access_form` (`apps/settings_center/urls.py`)
- `access/delete/<int:id>` → `views.module_access_delete` (`apps/settings_center/urls.py`)
- `email` → `views.email_settings` (`apps/settings_center/urls.py`)
- `email/update` → `views.email_settings` (`apps/settings_center/urls.py`)
- `email/test` → `views.email_settings` (`apps/settings_center/urls.py`)
- `email-identities` → `views.email_identities` (`apps/settings_center/urls.py`)
- `email-identities/create` → `views.email_identity_form` (`apps/settings_center/urls.py`)
- `email-identities/edit/<int:id>` → `views.email_identity_form` (`apps/settings_center/urls.py`)
- `email-identities/delete/<int:id>` → `views.email_identity_delete` (`apps/settings_center/urls.py`)
- `email-identities/test/<int:id>` → `views.email_identity_test` (`apps/settings_center/urls.py`)
- `email-templates` → `views.email_templates` (`apps/settings_center/urls.py`)
- `email-templates/edit/<int:id>` → `views.email_template_edit` (`apps/settings_center/urls.py`)
- `email-templates/update/<int:id>` → `views.email_template_edit` (`apps/settings_center/urls.py`)
- `etims` → `views.etims` (`apps/settings_center/urls.py`)
- `pos` → `views.pos_settings` (`apps/settings_center/urls.py`)
- `agents` → `views.agent_settings` (`apps/settings_center/urls.py`)
- `openai` → `views.openai_settings` (`apps/settings_center/urls.py`)
- `sso` → `views.sso` (`apps/settings_center/urls.py`)
- `zoho` → `views.zoho` (`apps/settings_center/urls.py`)
- `system` → `views.system` (`apps/settings_center/urls.py`)
- `p/<str:token>` → `public_views.public_card` (`apps/signatures/public_urls.py`)
- `p/<str:token>/reveal` → `public_views.public_reveal` (`apps/signatures/public_urls.py`)
- `p/<str:token>/vcard` → `public_views.public_vcard` (`apps/signatures/public_urls.py`)
- `p/<str:token>/qr.svg` → `public_views.public_qr` (`apps/signatures/public_urls.py`)
- `s/b/<int:pk>` → `public_views.banner_click` (`apps/signatures/public_urls.py`)
- `signature-assets/<str:token>` → `public_views.signature_asset` (`apps/signatures/public_urls.py`)
- `wallet/apple/v1/devices/<str:device_id>/registrations/<str:pass_type_id>/<str:serial>` → `public_views.apple_registration` (`apps/signatures/public_urls.py`)
- `wallet/apple/v1/devices/<str:device_id>/registrations/<str:pass_type_id>` → `public_views.apple_serials` (`apps/signatures/public_urls.py`)
- `wallet/apple/v1/passes/<str:pass_type_id>/<str:serial>` → `public_views.apple_latest_pass` (`apps/signatures/public_urls.py`)
- `wallet/apple/<str:serial>` → `public_views.wallet_apple_download` (`apps/signatures/public_urls.py`)
- `wallet/google/<str:serial>` → `public_views.wallet_google_download` (`apps/signatures/public_urls.py`)
- `templates` → `views.template_list` (`apps/signatures/urls.py`)
- `templates/new` → `views.template_form` (`apps/signatures/urls.py`)
- `templates/<int:pk>` → `views.template_form` (`apps/signatures/urls.py`)
- `templates/<int:pk>/status` → `views.template_toggle` (`apps/signatures/urls.py`)
- `banners` → `views.banner_list` (`apps/signatures/urls.py`)
- `banners/new` → `views.banner_form` (`apps/signatures/urls.py`)
- `banners/<int:pk>` → `views.banner_form` (`apps/signatures/urls.py`)
- `banners/<int:pk>/status` → `views.banner_toggle` (`apps/signatures/urls.py`)
- `employees` → `views.employee_list` (`apps/signatures/urls.py`)
- `employees/bulk` → `views.bulk_assign` (`apps/signatures/urls.py`)
- `employees/new` → `views.employee_form` (`apps/signatures/urls.py`)
- `employees/new/<int:employee_id>` → `views.employee_form` (`apps/signatures/urls.py`)
- `employees/<int:pk>` → `views.employee_detail` (`apps/signatures/urls.py`)
- `employees/<int:pk>/edit` → `views.employee_form` (`apps/signatures/urls.py`)
- `employees/<int:pk>/deploy` → `views.employee_deploy` (`apps/signatures/urls.py`)
- `employees/<int:pk>/manual` → `views.employee_mark_manual` (`apps/signatures/urls.py`)
- `employees/<int:pk>/toggle` → `views.employee_toggle` (`apps/signatures/urls.py`)
- `employees/<int:pk>/rotate` → `views.employee_rotate` (`apps/signatures/urls.py`)
- `employees/<int:pk>/queue` → `views.employee_queue` (`apps/signatures/urls.py`)
- `employees/<int:pk>/vcard` → `views.employee_vcard` (`apps/signatures/urls.py`)
- `employees/<int:pk>/qr.svg` → `views.employee_qr` (`apps/signatures/urls.py`)
- `deployments` → `views.deployment_list` (`apps/signatures/urls.py`)
- `deployments.csv` → `views.deployment_export` (`apps/signatures/urls.py`)
- `queue` → `views.sync_queue` (`apps/signatures/urls.py`)
- `queue/process` → `views.sync_queue_process` (`apps/signatures/urls.py`)
- `queue/<int:pk>/retry` → `views.sync_task_retry` (`apps/signatures/urls.py`)
- `queue/<int:pk>/skip` → `views.sync_task_skip` (`apps/signatures/urls.py`)
- `integrations` → `views.integration_list` (`apps/signatures/urls.py`)
- `integrations/<str:provider>` → `views.integration_form` (`apps/signatures/urls.py`)
- `integrations/<str:provider>/connect` → `views.integration_connect` (`apps/signatures/urls.py`)
- `integrations/<str:provider>/callback` → `views.integration_callback` (`apps/signatures/urls.py`)
- `integrations/<str:provider>/test` → `views.integration_test` (`apps/signatures/urls.py`)
- `integrations/<str:provider>/disconnect` → `views.integration_disconnect` (`apps/signatures/urls.py`)
- `settings` → `views.settings_page` (`apps/signatures/urls.py`)
- `wallet` → `views.wallet_design_list` (`apps/signatures/urls.py`)
- `wallet/new` → `views.wallet_design_form` (`apps/signatures/urls.py`)
- `wallet/<int:pk>` → `views.wallet_design_form` (`apps/signatures/urls.py`)
- `/wallet/apple` → `base` (`apps/signatures/wallet.py`)

## 6. Management commands

- `add_arguments` in `apps/signatures/management/commands/seed_signatures.py`
- `handle` in `apps/signatures/management/commands/seed_signatures.py`
- `_demo` in `apps/signatures/management/commands/seed_signatures.py`
- `add_arguments` in `apps/signatures/management/commands/sync_signatures.py`
- `handle` in `apps/signatures/management/commands/sync_signatures.py`
- `handle` in `apps/saas/management/commands/expire_trials.py`
- `add_arguments` in `apps/saas/management/commands/verify_tenant_domains.py`
- `handle` in `apps/saas/management/commands/verify_tenant_domains.py`
- `money` in `apps/project_management/management/commands/seed_pm.py`
- `add_arguments` in `apps/project_management/management/commands/seed_pm.py`
- `handle` in `apps/project_management/management/commands/seed_pm.py`
- `_seed` in `apps/project_management/management/commands/seed_pm.py`
- `task` in `apps/project_management/management/commands/seed_pm.py`
- `_recipients` in `apps/project_management/management/commands/send_pm_scheduled_reports.py`
- `_csv_content` in `apps/project_management/management/commands/send_pm_scheduled_reports.py`
- `_filters_text` in `apps/project_management/management/commands/send_pm_scheduled_reports.py`
- `_is_due` in `apps/project_management/management/commands/send_pm_scheduled_reports.py`
- `add_arguments` in `apps/project_management/management/commands/send_pm_scheduled_reports.py`
- `handle` in `apps/project_management/management/commands/send_pm_scheduled_reports.py`
- `_process_tenant` in `apps/project_management/management/commands/send_pm_scheduled_reports.py`
- `add_arguments` in `apps/pos/management/commands/seed_pos.py`
- `handle` in `apps/pos/management/commands/seed_pos.py`
- `_seed` in `apps/pos/management/commands/seed_pos.py`
- `_create_sale` in `apps/pos/management/commands/seed_pos.py`
- `add_arguments` in `apps/helpdesk/management/commands/poll_helpdesk_mailbox.py`
- `handle` in `apps/helpdesk/management/commands/poll_helpdesk_mailbox.py`
- `_report` in `apps/helpdesk/management/commands/poll_helpdesk_mailbox.py`
- `add_arguments` in `apps/helpdesk/management/commands/seed_helpdesk.py`
- `handle` in `apps/helpdesk/management/commands/seed_helpdesk.py`
- `_seed` in `apps/helpdesk/management/commands/seed_helpdesk.py`
- `add_arguments` in `apps/core/management/commands/bootstrap_admin.py`
- `handle` in `apps/core/management/commands/bootstrap_admin.py`
- `_unique_username` in `apps/core/management/commands/bootstrap_admin.py`
- `add_arguments` in `apps/core/management/commands/etims_worker.py`
- `handle` in `apps/core/management/commands/etims_worker.py`
- `add_arguments` in `apps/core/management/commands/purge_security_logs.py`
- `handle` in `apps/core/management/commands/purge_security_logs.py`
- `add_arguments` in `apps/core/management/commands/secure_media.py`
- `handle` in `apps/core/management/commands/secure_media.py`
- `_relocate` in `apps/core/management/commands/secure_media.py`
- `_company_logos` in `apps/core/management/commands/secure_media.py`
- `_move` in `apps/core/management/commands/secure_media.py`
- `add_arguments` in `apps/core/management/commands/seed_data.py`
- `handle` in `apps/core/management/commands/seed_data.py`
- `_seed_demo_users` in `apps/core/management/commands/seed_data.py`
- `_seed_demo` in `apps/core/management/commands/seed_data.py`
- `_seed_accounts` in `apps/core/management/commands/seed_data.py`
- `add_arguments` in `apps/core/management/commands/seed_hr.py`
- `handle` in `apps/core/management/commands/seed_hr.py`
- `_seed` in `apps/core/management/commands/seed_hr.py`
- `_seed_departments` in `apps/core/management/commands/seed_hr.py`
- `_seed_positions` in `apps/core/management/commands/seed_hr.py`
- `_seed_employees` in `apps/core/management/commands/seed_hr.py`
- `_active_workspace_users` in `apps/core/management/commands/seed_hr.py`
- `_link_users` in `apps/core/management/commands/seed_hr.py`
- `_seed_leave_types` in `apps/core/management/commands/seed_hr.py`
- `_seed_balances` in `apps/core/management/commands/seed_hr.py`
- `_weekdays` in `apps/core/management/commands/seed_hr.py`
- `_seed_leave_requests` in `apps/core/management/commands/seed_hr.py`
- `_seed_approvers` in `apps/core/management/commands/seed_hr.py`
- `_seed_attendance` in `apps/core/management/commands/seed_hr.py`
- `_seed_overtime` in `apps/core/management/commands/seed_hr.py`
- `_seed_reviews_and_goals` in `apps/core/management/commands/seed_hr.py`
- `_seed_recruitment` in `apps/core/management/commands/seed_hr.py`
- `_seed_payroll` in `apps/core/management/commands/seed_hr.py`
- `_seed_recognition` in `apps/core/management/commands/seed_hr.py`
- `_seed_wellness` in `apps/core/management/commands/seed_hr.py`
- `_seed_training` in `apps/core/management/commands/seed_hr.py`
- `_seed_succession` in `apps/core/management/commands/seed_hr.py`
- `_seed_documents_skills_movements` in `apps/core/management/commands/seed_hr.py`
- `_ensure_sample_file` in `apps/core/management/commands/seed_hr.py`
- `add_arguments` in `apps/core/management/commands/seed_settings.py`
- `handle` in `apps/core/management/commands/seed_settings.py`
- `add_arguments` in `apps/assets/management/commands/seed_assets.py`
- `handle` in `apps/assets/management/commands/seed_assets.py`
- `_seed` in `apps/assets/management/commands/seed_assets.py`

## 7. Tests discovered

- `test_bootstrap_creates_owner_without_implicit_platform_or_module_access` in `apps/core/tests/test_bootstrap.py`
- `test_bootstrap_grants_only_explicitly_requested_modules` in `apps/core/tests/test_bootstrap.py`
- `test_invalid_bootstrap_module_rolls_back_workspace_and_user` in `apps/core/tests/test_bootstrap.py`
- `test_explicit_empty_module_selection_grants_nothing` in `apps/core/tests/test_bootstrap.py`
- `test_unknown_module_selection_rolls_back_provisioning` in `apps/core/tests/test_bootstrap.py`
- `test_plan_bundle_is_validated_and_used` in `apps/core/tests/test_bootstrap.py`
- `test_non_demo_workspace_is_rejected_without_explicit_override` in `apps/core/tests/test_bootstrap.py`
- `run_bootstrap_migration_scenario` in `apps/core/tests/test_bootstrap_migration.py`
- `test_fresh_install_and_legacy_backfill_are_explicit` in `apps/core/tests/test_bootstrap_migration.py`
- `test_postgresql_url_preserves_tls_and_connection_options` in `apps/core/tests/test_deployment_config.py`
- `test_secret_round_trip_is_prefixed_and_non_deterministic` in `apps/core/tests/test_encryption.py`
- `test_ciphertext_cannot_be_read_with_another_key` in `apps/core/tests/test_encryption.py`
- `test_session_digest_is_stable_prefixed_and_key_bound` in `apps/core/tests/test_encryption.py`
- `setUpTestData` in `apps/core/tests/test_encryption.py`
- `test_company_secret_keys_are_encrypted_centrally` in `apps/core/tests/test_encryption.py`
- `test_blank_ai_secret_keeps_existing_ciphertext` in `apps/core/tests/test_encryption.py`
- `test_sso_and_legacy_model_secrets_round_trip` in `apps/core/tests/test_encryption.py`
- `test_platform_settings_stay_ciphertext_unless_explicitly_revealed` in `apps/core/tests/test_encryption.py`
- `test_gateway_runtime_reveals_credentials_without_exposing_status` in `apps/core/tests/test_encryption.py`
- `test_stripe_webhook_uses_decrypted_secret` in `apps/core/tests/test_encryption.py`
- `test_platform_smtp_uses_decrypted_password` in `apps/core/tests/test_encryption.py`
- `test_presence_heartbeat_reuses_hashed_session_identifier` in `apps/core/tests/test_encryption.py`
- `test_wallet_registration_encrypts_create_and_update_paths` in `apps/core/tests/test_encryption.py`
- `register` in `apps/core/tests/test_encryption.py`
- `run_encryption_migration_scenario` in `apps/core/tests/test_encryption_migration.py`
- `test_populated_secret_backfills_are_encrypted_and_reversible` in `apps/core/tests/test_encryption_migration.py`
- `setUpClass` in `apps/core/tests/test_invoice_workflows.py`
- `tearDownClass` in `apps/core/tests/test_invoice_workflows.py`
- `setUpTestData` in `apps/core/tests/test_invoice_workflows.py`
- `setUp` in `apps/core/tests/test_invoice_workflows.py`
- `_request` in `apps/core/tests/test_invoice_workflows.py`
- `_call` in `apps/core/tests/test_invoice_workflows.py`
- `_message_text` in `apps/core/tests/test_invoice_workflows.py`
- `_invoice_data` in `apps/core/tests/test_invoice_workflows.py`
- `_payment_data` in `apps/core/tests/test_invoice_workflows.py`
- `_quote_data` in `apps/core/tests/test_invoice_workflows.py`
- `_create_invoice` in `apps/core/tests/test_invoice_workflows.py`
- `_create_quote` in `apps/core/tests/test_invoice_workflows.py`
- `test_new_invoice_rejects_non_draft_or_sent_initial_states` in `apps/core/tests/test_invoice_workflows.py`
- `test_draft_invoice_edit_preserves_paid_amount` in `apps/core/tests/test_invoice_workflows.py`
- `test_issued_invoice_edit_is_rejected_and_view_disables_edit` in `apps/core/tests/test_invoice_workflows.py`
- `test_issued_invoice_create_posts_balanced_general_ledger` in `apps/core/tests/test_invoice_workflows.py`
- `test_draft_invoice_send_posts_once_on_retry` in `apps/core/tests/test_invoice_workflows.py`
- `test_invoice_send_mapping_failure_keeps_draft_and_explains_email` in `apps/core/tests/test_invoice_workflows.py`
- `test_payment_form_get_renders_required_hidden_uuid` in `apps/core/tests/test_invoice_workflows.py`
- `test_payment_retry_returns_one_payment_and_one_receipt_journal` in `apps/core/tests/test_invoice_workflows.py`
- `test_payment_key_reuse_with_different_amount_is_rejected` in `apps/core/tests/test_invoice_workflows.py`
- `test_fresh_balance_overpayment_is_rejected` in `apps/core/tests/test_invoice_workflows.py`
- `test_payment_accounting_failure_rolls_back_document_and_status` in `apps/core/tests/test_invoice_workflows.py`
- `test_quote_conversion_retry_creates_one_invoice_and_one_journal` in `apps/core/tests/test_invoice_workflows.py`
- `test_quote_conversion_mapping_failure_rolls_back_creation` in `apps/core/tests/test_invoice_workflows.py`
- `test_terminal_quote_edit_and_approval_are_rejected` in `apps/core/tests/test_invoice_workflows.py`
- `setUp` in `apps/core/tests/test_license_activation.py`
- `test_issue_and_activate_signed_license` in `apps/core/tests/test_license_activation.py`
- `test_tampered_license_signature_is_rejected` in `apps/core/tests/test_license_activation.py`
- `test_public_signup_does_not_issue_modules` in `apps/core/tests/test_license_activation.py`
- `test_trial_tenant_can_access_selected_trial_module` in `apps/core/tests/test_license_activation.py`
- `setUp` in `apps/core/tests/test_pop3_identity.py`
- `test_pop3_identity_password_is_encrypted_and_verified` in `apps/core/tests/test_pop3_identity.py`
- `test_pop3_form_does_not_require_imap_fields` in `apps/core/tests/test_pop3_identity.py`
- `test_pop3_mailbox_polling_ingests_uidl_messages` in `apps/core/tests/test_pop3_identity.py`
- `money` in `apps/core/tests/test_pos_workflows.py`
- `setUpClass` in `apps/core/tests/test_pos_workflows.py`
- `tearDownClass` in `apps/core/tests/test_pos_workflows.py`
- `setUpTestData` in `apps/core/tests/test_pos_workflows.py`
- `setUp` in `apps/core/tests/test_pos_workflows.py`
- `_session` in `apps/core/tests/test_pos_workflows.py`
- `_sale` in `apps/core/tests/test_pos_workflows.py`
- `_refund` in `apps/core/tests/test_pos_workflows.py`
- `_balances` in `apps/core/tests/test_pos_workflows.py`
- `_assert_entry_balanced` in `apps/core/tests/test_pos_workflows.py`
- `_request` in `apps/core/tests/test_pos_workflows.py`
- `test_checkout_requires_nonblank_client_reference` in `apps/core/tests/test_pos_workflows.py`
- `test_checkout_reference_retry_is_idempotent_for_aggregated_cart` in `apps/core/tests/test_pos_workflows.py`
- `test_checkout_reference_rejects_different_tender_payload` in `apps/core/tests/test_pos_workflows.py`
- `test_checkout_reference_cannot_move_to_another_session` in `apps/core/tests/test_pos_workflows.py`
- `test_stale_closed_session_rejects_new_sale_but_allows_matching_retry` in `apps/core/tests/test_pos_workflows.py`
- `test_refund_duplicate_lines_are_aggregated` in `apps/core/tests/test_pos_workflows.py`
- `test_refund_duplicate_lines_over_remaining_quantity_are_rejected` in `apps/core/tests/test_pos_workflows.py`
- `test_refund_retry_is_idempotent_after_full_refund` in `apps/core/tests/test_pos_workflows.py`
- `test_refund_key_reuse_for_other_sale_or_session_is_rejected` in `apps/core/tests/test_pos_workflows.py`
- `test_refund_rechecks_closed_session_under_lock` in `apps/core/tests/test_pos_workflows.py`
- `test_void_retry_does_not_double_restock_or_repost` in `apps/core/tests/test_pos_workflows.py`
- `test_missing_non_cash_tender_mapping_rolls_back_sale` in `apps/core/tests/test_pos_workflows.py`
- `test_inactive_cash_mapping_rolls_back_refund` in `apps/core/tests/test_pos_workflows.py`
- `test_inactive_cash_mapping_rolls_back_void` in `apps/core/tests/test_pos_workflows.py`
- `test_pos_sale_and_refund_journals_update_balances_atomically` in `apps/core/tests/test_pos_workflows.py`
- `test_open_session_rechecks_duplicate_open_sessions` in `apps/core/tests/test_pos_workflows.py`
- `test_settings_reject_blank_enabled_non_cash_mapping` in `apps/core/tests/test_pos_workflows.py`
- `test_refund_form_renders_required_hidden_uuid` in `apps/core/tests/test_pos_workflows.py`
- `setUpClass` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `tearDownClass` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `setUpTestData` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `setUp` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_request` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_call` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_message_text` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_formset_data` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_grn_data` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_bill_data` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_payment_data` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_product_data` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_create_bill` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_create_product` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_create_adjustment` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `_create_transfer` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_forms_generate_required_hidden_idempotency_keys` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_goods_receipt_retry_is_idempotent_even_after_po_is_fully_received` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_goods_receipt_rechecks_key_after_waiting_for_po_lock` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_goods_receipt_missing_key_and_cross_po_key_reuse_fail_safely` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_duplicate_goods_receipt_lines_are_aggregated_before_validation` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_aggregated_goods_receipt_over_receipt_is_rejected` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_stale_goods_receipt_remaining_quantity_is_rejected` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_missing_bill_account_mapping_rolls_back_bill_and_journal` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_supplier_bill_approval_retry_keeps_first_approval` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_supplier_payment_retry_creates_one_payment_and_one_journal` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_supplier_payment_rechecks_key_after_waiting_for_bill_lock` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_supplier_payment_key_reuse_with_different_amount_is_rejected` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_supplier_payment_rechecks_fresh_balance_after_form_validation` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_payment_accounting_failure_rolls_back_payment_and_bill_update` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_standalone_supplier_payment_remains_supported` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_product_create_writes_opening_stock_movement_atomically` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_product_edit_preserves_concurrent_stock_and_updates_other_fields` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_product_edit_form_disables_stock_and_links_to_adjustments` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_adjustment_creation_is_draft_only` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_adjustment_approval_applies_once_with_actual_quantities` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_insufficient_adjustment_decrease_has_no_partial_effects` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_transfer_repeated_completion_writes_one_movement_pair` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `test_transfer_rechecks_availability_before_writing_movements` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `lock_after_concurrent_receipt` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `lock_after_concurrent_payment` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `clean_then_simulate_concurrent_payment` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `valid_then_simulate_pos_stock_change` in `apps/core/tests/test_procurement_inventory_workflows.py`
- `setUpTestData` in `apps/core/tests/test_rbac.py`
- `setUp` in `apps/core/tests/test_rbac.py`
- `create_role` in `apps/core/tests/test_rbac.py`
- `test_membership_role_changes_between_workspaces` in `apps/core/tests/test_rbac.py`
- `test_legacy_global_admin_role_does_not_grant_workspace_access` in `apps/core/tests/test_rbac.py`
- `test_role_assignments_do_not_leak_between_workspaces` in `apps/core/tests/test_rbac.py`
- `test_same_role_name_is_independent_in_each_workspace` in `apps/core/tests/test_rbac.py`
- `test_disabled_membership_has_no_erp_permissions` in `apps/core/tests/test_rbac.py`
- `test_no_membership_has_no_erp_permissions` in `apps/core/tests/test_rbac.py`
- `test_platform_admin_retains_cross_workspace_access` in `apps/core/tests/test_rbac.py`
- `test_non_platform_admin_is_not_django_staff` in `apps/core/tests/test_rbac.py`
- `test_permission_only_role_grants_module_visibility` in `apps/core/tests/test_rbac.py`
- `test_workspace_role_catalogue_is_idempotent_and_isolated` in `apps/core/tests/test_rbac.py`
- `test_new_workspace_provisioning_bootstraps_roles` in `apps/core/tests/test_rbac.py`
- `test_licensed_role_form_saves_permissions_without_invalid_relation` in `apps/core/tests/test_rbac.py`
- `test_multi_role_update_uses_workspace_membership` in `apps/core/tests/test_rbac.py`
- `test_roles_page_uses_permission_ids_for_licensed_filter` in `apps/core/tests/test_rbac.py`
- `test_seed_command_requires_workspace_and_does_not_create_users` in `apps/core/tests/test_rbac.py`
- `run_migration_scenario` in `apps/core/tests/test_rbac_migration.py`
- `test_populated_legacy_rbac_is_copied_only_to_active_members` in `apps/core/tests/test_rbac_migration.py`
- `test_empty_company_settings_render_with_vat_fallback` in `apps/core/tests/test_settings_index.py`
- `test_platform_admin_can_configure_mail_identity_without_tenant_modules` in `apps/core/tests/test_settings_index.py`

## 8. Configuration and dependency files

- `manage.py`
- `config/asgi.py`
- `config/settings.py`
- `config/urls.py`
- `config/wsgi.py`
- `apps/accounts/urls.py`
- `apps/admin_console/urls.py`
- `apps/assets/urls.py`
- `apps/core/urls.py`
- `apps/crm/urls.py`
- `apps/helpdesk/urls.py`
- `apps/hr/urls.py`
- `apps/inventory/urls.py`
- `apps/invoices/urls.py`
- `apps/pos/urls.py`
- `apps/project_management/urls.py`
- `apps/purchasing/urls.py`
- `apps/saas/urls.py`
- `apps/sales/urls.py`
- `apps/settings_center/urls.py`
- `apps/signatures/urls.py`

## 9. Parse errors and files skipped

- None.

## 10. Important limitations

- A model or URL does not prove a complete user-facing feature.
- The scanner cannot confirm runtime behaviour, permissions, data integrity, UI completeness or successful integrations.
- Dynamic routes, generated code and framework-specific patterns may not be detected.
- Database contents and migrations are not executed or inspected against a live database.
- Secret files such as `.env` are intentionally excluded.

## 11. Recommended next audit

For each feature area, manually trace: navigation/menu → frontend page → API/view → service/business logic → model/database → permissions → tests. Then run the relevant workflows in a test environment.