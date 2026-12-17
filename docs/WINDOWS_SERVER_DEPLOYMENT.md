# Windows Server 2022 Deployment

## Prerequisites

- Python 3.14 virtual environment.
- PostgreSQL 19 Windows service or a compatible PostgreSQL host.
- A dedicated application database role and database.
- HTTPS reverse proxy or IIS/Windows service with TLS termination.
- A Windows service runner for the WSGI server.

Do not use SQLite in production and do not put PostgreSQL credentials in source
control.

## Configure environment

Create or update `.env` outside public web roots with:

```env
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<unique-random-value-at-least-50-characters>
SORA_SECRET_ENCRYPTION_KEY=<stable-Fernet-key>
DJANGO_ALLOWED_HOSTS=erp.example.com
CSRF_TRUSTED_ORIGINS=https://erp.example.com
SORA_PUBLIC_BASE_URL=https://erp.example.com
DATABASE_URL=postgresql://<role>:<url-encoded-password>@127.0.0.1:5432/<database>
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_HSTS_SECONDS=31536000
TRUST_PROXY_HEADERS=1
SORA_CUSTOM_DOMAINS=0
```

Only enable `TRUST_PROXY_HEADERS=1` when a trusted reverse proxy overwrites
`X-Forwarded-*`. Keep custom tenant domains disabled until domain records and
host validation are configured.

## Database validation

Before applying migrations:

```bat
cd /d "C:\Program Files\VELLDOT\sora-erp-python"
"C:\Program Files\VELLDOT\.venv\Scripts\python.exe" scripts\validate_deployment.py
```

The validator checks Django configuration, migration state, PostgreSQL readiness,
and a live `SELECT 1`.

Review migrations before production:

```bat
"C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py showmigrations
"C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py migrate --plan
```

Apply and provision:

```bat
"C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py migrate
set VELLDOT_BOOTSTRAP_PASSWORD=<secure-password>
"C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py bootstrap_admin ^
  --company-name "Production Workspace" ^
  --slug production ^
  --email owner@example.com ^
  --password-env VELLDOT_BOOTSTRAP_PASSWORD ^
  --module SORA_SALES_CRM
set VELLDOT_BOOTSTRAP_PASSWORD=
```

Repeat `--module` for each granted module. Take a database backup before migrating.

## Static and private files

```bat
"C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py collectstatic --noinput
```

Serve `staticfiles/` directly with IIS or the reverse proxy. Do not expose
`uploads/` as a public directory; `/uploads/` must remain authenticated through
Django.

## Windows service

Use Waitress only as a temporary validation server. For a supported Windows
service architecture, package or install a service wrapper using the project
virtual environment and run a production WSGI server. The service must start
after PostgreSQL and recover automatically.

Example local validation:

```bat
"C:\Program Files\VELLDOT\.venv\Scripts\python.exe" -m waitress --listen=127.0.0.1:8000 --threads=8 config.wsgi:application
```

Local development can use `start-sora.cmd`; it now validates configuration and
does not assume a PostgreSQL 18 cluster on 5433.

## Cloudflare Tunnel public hostname

In Cloudflare Zero Trust, open the Tunnel used by this server and configure a
public hostname:

```text
Subdomain: velldot
Domain: overdott.com
Path: (leave blank)
Service type: HTTP
URL: http://127.0.0.1:8000
```

The Cloudflare DNS record must be managed as a proxied DNS route for the
Tunnel, normally a CNAME target supplied by Cloudflare. Do not replace it with
the unrelated LiteSpeed public IP.

Set these application variables:

```env
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,[::1],velldot.overdott.com
CSRF_TRUSTED_ORIGINS=https://velldot.overdott.com
SORA_PUBLIC_BASE_URL=https://velldot.overdott.com
TRUST_PROXY_HEADERS=1
DJANGO_SECURE_SSL_REDIRECT=True
```

Restart the Cloudflare Tunnel service and the Django service after changes.

## Backup and recovery

Use `pg_dump` with the application role or a backup role:

```bat
"C:\Program Files\PostgreSQL\19\bin\pg_dump.exe" ^
  -h 127.0.0.1 -p 5432 -U <backup_role> -Fc -d <database> ^
  -f C:\VelldotBackups\sora_erp.dump
```

Back up `.env`, upload content, static branding and the database separately.
Restore to a new database first and verify migrations and tenant ownership before
cutover.
