# Licensing and Windows Installer Architecture

## Installed application license gate

A production installation starts with no tenant functionality enabled. The
following states exist:

1. No licence record: the workspace is redirected to licence activation.
2. Pending licence: upload or first-login activation is required.
3. Active licence: only licensed module routes and licensed seats are available.
4. Expired, suspended or revoked: module access is blocked.

This application already enforces tenant membership and tenant row isolation.
The new licence gate is an additional entitlement boundary.

### Licence file

A licence is a JSON document:

```json
{
  "format": "velldot-license",
  "payload": {
    "license_id": "...",
    "organization_name": "...",
    "organization_email": "...",
    "tenant_slug": "...",
    "module_codes": ["SORA_FINANCE"],
    "max_users": 25,
    "valid_from": "...",
    "valid_until": "..."
  },
  "signature": "HMAC-SHA256..."
}
```

The licence record and HMAC signing secret are stored in PostgreSQL.
The JSON file is portable and signed. It should be downloaded from Velldot Cloud
and uploaded to `/license/activate`.

### Activation paths

- Upload a signed licence file on `/license/activate`.
- On the first login of the licensed organization's exact admin email, activate
  a pending database licence automatically.
- Platform administrators remain allowed to reach `/cloud/` and issue licences.

Public signup:

- Creates a trial workspace.
- Creates no module entitlements.
- The next authenticated workspace request requires licence activation.

Cloud tenant provisioning:

- The platform administrator issues a licence from tenant detail.
- The licence replaces tenant module entitlements with the exact
  `module_codes` manifest.
- Tenant status and subscription dates are updated.
- The administrator downloads the signed JSON licence file.

## Database-owned configuration

The authoritative data for runtime behavior is PostgreSQL:

- Tenant and membership records.
- SaaS module catalogue.
- SaaS plan catalogue.
- Platform settings.
- Tenant branding and locale.
- Tenant licences and audit logs.
- Module entitlements and seat limits.
- Billing, domains and integrations.

Bootstrap seeds in migrations remain only for first installation. They must not
be treated as runtime source-of-truth. Operators can change catalogue, plan,
branding and platform settings from `/cloud/settings/` and `/cloud/plans/`.

Environment variables should contain only deployment infrastructure:

- `DATABASE_URL`
- `DJANGO_SECRET_KEY`
- `SORA_SECRET_ENCRYPTION_KEY`
- `DJANGO_ALLOWED_HOSTS`
- `CSRF_TRUSTED_ORIGINS`
- `DJANGO_STATIC_ROOT`
- SMTP and gateway credentials

No organization module list, plan price, company name, hostname or license key
should be added to source code for each deployment.

## Installer and executable architecture

A `.exe` installer is feasible, but bundling Django into one single-file
`.exe` is not recommended for this ERP. The practical architecture is:

1. Windows MSI or NSIS installer.
2. Bundled Python runtime and virtual environment.
3. Django application files, templates and collected static assets.
4. Waitress or another Windows-compatible production WSGI server.
5. NSSM or a Windows service wrapper.
6. External PostgreSQL service on the server.
7. External data directory under `C:\ProgramData\VELLDOT\`.
8. External `.env` and private uploads/logs/backups.

PostgreSQL must remain a separate service. It should not be embedded in the
application executable. The installer should detect and configure PostgreSQL
19 or a supported major version, but database backup/import must be reviewed
before first production cutover.

## Installer first run

The installer should:

1. Check Windows, disk, PostgreSQL connectivity and ports.
2. Install the Python runtime and application in an isolated directory.
3. Copy templates/static files and private directories.
4. Create or update `.env` outside the application and public web root.
5. Run `manage.py migrate --noinput --plan` review and migration.
6. Run `collectstatic --noinput`.
7. Install the Windows service and configure automatic recovery.
8. Start only the licensing/activation endpoint.
9. Block `/dashboard`, module routes and API routes until the tenant has an active
   licence.

The installer must not accept an organization name, module list or admin
password from hardcoded script values. These values should be entered in a
secure setup screen or supplied through a license file/database provisioning
API.

## Recommended executable formats

- MSI/MSIX for managed server deployment.
- NSIS/Inno Setup for a user-friendly first-time installer.
- PyInstaller is suitable for a controlled Windows runtime but should package
  into a directory, not a single file.
- Do not package PostgreSQL binaries unless a separately tested, supported
  installer is explicitly desired.

## Upgrade model

- Back up PostgreSQL and `C:\ProgramData\VELLDOT`.
- Stop only the application service.
- Install to a new version directory.
- Review `migrate --plan`.
- Apply migrations.
- Collect static assets.
- Restart the service.
- Upload or retain licence files outside the application directory.
- Never delete tenant data or re-run legacy backfills as reset operations.

## Remaining implementation work

- Add installer automation and code signing.
- Add a license-file upload audit on the public login/activation page.
- Add a Cloud licence issue/revoke/suspend UI.
- Rotate license signing secrets and add machine fingerprint binding.
- Export/import licences independently of database dumps.
- Add PostgreSQL Row-Level Security for defense in depth if a future
  database-per-access or direct SQL integration requires it.
