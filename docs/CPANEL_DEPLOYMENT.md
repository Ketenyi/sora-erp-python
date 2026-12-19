# cPanel / Passenger staging deployment

This runbook prepares a private application root for cPanel's Python
Application/Passenger feature. Replace the uppercase placeholders with values
from the hosting provider. It does not prepare a database dump or deploy the
application.

## Release archive

From the project root in a trusted checkout, verify the release contents:

```sh
python scripts/package_cpanel.py --dry-run
```

Create the ZIP outside the project root:

```sh
python scripts/package_cpanel.py "$HOME/releases/velldot-staging.zip"
```

The archive excludes `.git`, local environments, `.env` files (except the
template), logs, SQLite files, SQL dumps, archives, collected static output and
private `uploads/`. It includes the five public branding images in
`static/uploads/`. Review the release archive before transferring it.

## cPanel application setup

1. Confirm with the provider that Django 6.1 and the project's currently tested
   Python **3.14** are supported, and record the offered PostgreSQL major
   version. Prefer a PostgreSQL server matching the source database major
   version. Do not restore a PostgreSQL 18 dump directly to an older major
   version; use a tested logical migration path instead.
2. Provision an isolated staging subdomain, PostgreSQL database/user, and
   Python virtual environment. Keep the application root (for example
   `/home/CPANEL_USER/velldot-staging`) outside the domain's public document
   root.
3. Extract the reviewed archive into the application root. In cPanel's Python
   Application setup, select that root and the staging URL, set the startup
   file to `passenger_wsgi.py`, and set the entry point to `application`.
4. Install dependencies using the Python application's virtual environment:

   ```sh
   pip install -r requirements.txt
   ```

5. Configure the environment variables in cPanel's application settings, not
   in a committed file:

   | Variable | Staging value |
   | --- | --- |
   | `DJANGO_DEBUG` | `0` |
   | `DJANGO_SECRET_KEY` | Unique random value, at least 50 characters |
   | `SORA_SECRET_ENCRYPTION_KEY` | Stable Fernet key; preserve the existing key if restoring encrypted credentials |
   | `DJANGO_ALLOWED_HOSTS` | Exact staging hostname, no wildcard |
   | `SORA_CUSTOM_DOMAINS` | `0` |
   | `DATABASE_URL` | Provider's PostgreSQL connection URL; add `?sslmode=require` if required by the provider |
   | `CSRF_TRUSTED_ORIGINS` | `https://STAGING_HOSTNAME` |
   | `SORA_PUBLIC_BASE_URL` | `https://STAGING_HOSTNAME` |
   | `DJANGO_SECURE_SSL_REDIRECT` | `1` |
   | `DJANGO_HSTS_SECONDS` | `0` during staging |
   | `DJANGO_HSTS_INCLUDE_SUBDOMAINS` | `0` during staging |
   | `DJANGO_HSTS_PRELOAD` | `0` during staging |
   | `TRUST_PROXY_HEADERS` | `0` unless the provider confirms trusted, overwritten proxy headers |
   | `DJANGO_STATIC_ROOT` | Absolute path to `static/` under the staging domain's public document root |

   Enter credentials directly in cPanel. Do not put database credentials,
   secrets, `.env`, or encrypted-key material in the ZIP or public document
   root. If the restored data includes encrypted credentials, keep the exact
   encryption key used to create them; otherwise reconnect those integrations.
   URL-encode special characters in the database username and password.

## Database, administrator and static files

1. Restore only a sanitized staging snapshot after confirming PostgreSQL
   compatibility and taking a backup of the staging database. Preserve tenant
   IDs and upload references. Do not use the production database for first-run
   validation.
2. From the application root, review migration state before applying anything:

   ```sh
   python manage.py check
   python manage.py showmigrations
   python manage.py migrate --plan
   ```

   Apply migrations once, during a planned maintenance window:

   ```sh
   python manage.py migrate
   ```

3. Create the staging workspace owner deliberately with `bootstrap_admin`.
   In cPanel Terminal, prompt for the password without putting it in shell
   history, then remove the variable immediately after use:

   ```sh
   read -s -p "Staging owner password: " VELLDOT_BOOTSTRAP_PASSWORD
   export VELLDOT_BOOTSTRAP_PASSWORD
   python manage.py bootstrap_admin \
     --company-name "STAGING_WORKSPACE" \
     --slug STAGING_SLUG \
     --email STAGING_OWNER_EMAIL \
     --password-env VELLDOT_BOOTSTRAP_PASSWORD \
     --module SORA_SALES_CRM
   unset VELLDOT_BOOTSTRAP_PASSWORD
   python manage.py seed_data --tenant STAGING_SLUG
   ```

   Repeat `--module` for each licensed module. Do not use
   `--platform-admin` unless a cross-workspace operator is explicitly required.
   Do not run `seed_data --demo` or demo seed commands.
4. Collect public assets into the configured public-only directory:

   ```sh
   python manage.py collectstatic --noinput
   ```

   Configure cPanel/Apache to serve `/static/` directly from that directory.
   The application root must remain outside the public document root.
5. Keep `MEDIA_ROOT` (the private `uploads/` directory) outside the public
   document root. `/uploads/` must continue to reach Django's authenticated,
   tenant-aware handler; do not create an Apache alias or symlink for it.
6. Restart the application using cPanel's Passenger restart control and verify
   the HTTPS login, static assets, and a private upload using separate
   authorized and unauthorized tenant sessions.

## Staging acceptance and operations

- Validate tenant isolation, workspace roles, MFA, billing callbacks,
  accounting, stock, private media, and any enabled external integration.
- Use only staging-safe email addresses and external-service credentials.
  Leave recurring workers disabled until each destination is explicitly
  reviewed. Enable only the workers the staging test requires.
- Smoke scripts mutate data and must run only against a disposable staging
  workspace. Never run them against production data.
- `secure_media` is a one-off migration command: review its dry run and take a
  backup before use.
- Before production cutover, back up matched code, PostgreSQL data, private
  uploads and cPanel environment configuration. Test restoration, not only
  backup creation.
- Provider-specific Python versions, PostgreSQL availability, proxy behavior,
  paths and restart controls still need confirmation before this runbook can
  be made host-specific.
