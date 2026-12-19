# Velldot ERP — System Audit Report

Audit date: 2026-12-17

## Scope

The audit covered the Django application, PostgreSQL configuration, tenant
isolation, authentication, authorization, settings, mail configuration,
static assets, Cloudflare/Tunnel routing, Windows service operation and
closed-distribution packaging.

The audit used:

- Django system checks.
- Django production deployment checks.
- PostgreSQL migration state.
- Full Django test suite.
- Focused settings, POP3, tenant-isolation and RBAC tests.
- Live local and public HTTP probes.
- PostgreSQL database connection checks.
- Source review for request flow, models, middleware and configuration.

## Critical finding fixed: settings page returned HTTP 500

### Reproduction

Authenticated `GET /settings/` raised:

```text
django.template.base.VariableDoesNotExist
Failed lookup for key [tax_rate] in {}
```

The template used a nested fallback:

```django
{{ settings.vat_rate|default:settings.tax_rate|default:"16" }}
```

When `settings.vat_rate` was absent, Django attempted to resolve
`settings.tax_rate` as a nested template variable. The empty settings mapping
caused the lookup to raise instead of returning the final fallback.

### Fix

The template now uses a single, safe fallback:

```django
{{ settings.vat_rate|default:"16" }}
```

The database-backed company settings service still supplies `vat_rate` when
configured. The template uses `16` only when no company value exists.

### Regression test

`test_empty_company_settings_render_with_vat_fallback` creates an empty tenant
settings state and confirms `/settings/` returns `200` and renders `16`.

## Mail server finding: generic IMAP and POP3 support

The system previously exposed only provider examples and an IMAP inbound
configuration. It did not provide POP3 fields or POP3 mailbox polling.

### Implemented

The `EmailIdentity` model now supports:

- `inbound_protocol`: `imap` or `pop3`
- POP3 host
- POP3 port
- POP3 username
- POP3 password
- POP3 security (`SSL/TLS`, `STARTTLS`, `None`)

The POP3 password is encrypted at rest with the existing Fernet-based secret
store. The settings form:

- Requires only the selected inbound protocol's fields.
- Keeps IMAP fields optional when POP3 is selected.
- Keeps POP3 fields optional when IMAP is selected.
- Preserves existing encrypted passwords when the password field is blank.

The mail verifier:

- Connects to POP3 SSL or POP3 STARTTLS.
- Authenticates with the configured credentials.
- Runs `STAT` to verify the mailbox.
- Reports POP3 errors separately from SMTP errors.

Helpdesk polling now:

- Uses IMAP when `inbound_protocol=imap`.
- Uses POP3 UIDL when `inbound_protocol=pop3`.
- Keeps messages on the server; it does not delete them.
- Stores the latest POP3 UIDL cursor.
- Uses existing message-ID deduplication.

The settings UI now labels inbound protocol and displays generic IMAP/POP3
provider examples.

### POP3 limitations

- POP3 servers must support UIDL for incremental polling.
- POP3 cannot use an IMAP folder such as `INBOX`; the server mailbox is used.
- POP3 deletion policy is not implemented. Messages remain on the server.
- A POP3 server that removes messages externally can invalidate the UIDL cursor;
  the poller falls back to the newest limited batch.

## Database and migrations

The PostgreSQL database is `sora_erp`, role `sora`, server `127.0.0.1:5432`.

Applied migrations include:

- `core.0024_emailidentity_inbound_protocol_and_more`
- `helpdesk.0006_helpdesksetting_last_pop_uid`

A pre-POP3 PostgreSQL backup was created at:

```text
C:\ProgramData\VELLDOT\backups\sora_erp_pre_pop3_20261217.dump
```

`makemigrations --check --dry-run` reports no missing migrations.

## Test results

The complete Django suite passed:

```text
Ran 101 tests in 185 seconds
OK
```

Focused POP3/settings tests passed:

- POP3 password encryption.
- POP3 SSL verification.
- POP3 form with no IMAP fields.
- POP3 UIDL polling.
- Settings page empty-state fallback.

The suite includes tenant isolation, RBAC, workflow, encryption and migration
tests.

## Deployment checks

`manage.py check` passed with no issues.

`manage.py check --deploy` reported only:

- `security.W005`: HSTS include-subdomains is disabled.
- `security.W021`: HSTS preload is disabled.

These are intentional for this deployment:

- `DJANGO_HSTS_INCLUDE_SUBDOMAINS=False` because not every `overdott.com`
  subdomain is controlled or HTTPS-only.
- `DJANGO_HSTS_PRELOAD=False` because the domain has not been approved for
  browser preload.

HTTPS redirect is enabled. Cloudflare provides HTTPS and forwards
`X-Forwarded-Proto`; the local Waitress origin remains HTTP on loopback.

## Live verification

After restarting Waitress:

- `https://velldot.overdott.com/login` → `200`.
- `https://velldot.overdott.com/static/css/login.css` → `200`.
- Local `http://127.0.0.1:8000/login` → `200`.
- `/settings/` → `200`.
- `/settings/email` → `200`.
- `/settings/system` → `200`.
- `/settings/email-identities/create` → expected `302` to
  `/settings/email` because the current workspace has fewer than two licensed
  identity modules.

## Configuration and hardcoded-data audit

### Correctly database-owned

- Tenant/company profile.
- Tenant memberships.
- Module catalogue and plans.
- Plan prices and included modules.
- Tenant module entitlements.
- Tenant licence, validity and seat count.
- Platform settings.
- Branding color/logo.
- SMTP/IMAP/POP3 credentials.
- Billing instructions and gateway credentials.
- Tenant domains.
- RBAC roles and permissions.

### Application behavior that remains in code

- Route prefixes and URL names.
- Permission/action names.
- Workflow state names.
- Module codes such as `SORA_INVENTORY`.
- Validation rules.
- Database schema/migrations.
- Security policy and middleware.
- Fallback values for a brand-new database.

These values are application behavior, not per-customer configuration.

### Fallback values requiring database override

The following code fallbacks are used only when no database setting exists:

- Currency `KES`.
- Trial length `30` days.
- Brand accent `#126EF5`.
- Timezone `Africa/Nairobi`.
- Default SMTP host `smtp.gmail.com`.
- Default sender `noreply@localhost`.
- Default public copy and platform settings.

The database or platform settings UI must override these for a deployment.

### Internal compatibility identifiers

`SORA_*` module codes and legacy `sora` names remain in source for compatibility
with existing database rows and routes. They are not customer-facing branding
and should not be globally replaced.

## System limitations

- Tenant isolation is application-level. PostgreSQL Row-Level Security is not
  enabled.
- Direct SQL or database administrator access can bypass Django tenant filters.
- Legacy tables may contain non-FK integer relationships.
- Some external integrations store configuration but do not make live calls:
  eTIMS, OpenAI, Zoho and SSO depending on feature setup.
- POP3 polling supports UIDL but does not delete server messages.
- Helpdesk polling is a scheduled command; it is not a continuously running
  worker.
- A signed licence is an entitlement boundary, not protection against a server
  administrator who controls PostgreSQL.
- The current source build is not a closed-distribution executable.
- A single Waitress process is not a high-availability cluster.
- HSTS preload/include-subdomains remain intentionally disabled.

## Recommended next production actions

1. Use a dedicated Windows service account with least privilege.
2. Store `.env` outside the application source directory.
3. Configure the Windows service for automatic recovery.
4. Test a clean PostgreSQL backup restore.
5. Configure scheduled PostgreSQL backups.
6. Use a code-signing certificate for installer/runtime executables.
7. Run a clean Windows Server VM acceptance test.
8. Decide whether to enable HSTS subdomains/preload only after every
   `overdott.com` subdomain is confirmed HTTPS-only.
9. Add PostgreSQL RLS only if direct database access or external SQL integrations
   require defense-in-depth isolation.
