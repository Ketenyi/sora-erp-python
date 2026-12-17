# Executable Packaging Plan

## Recommended architecture

Package the Django application runtime and dependencies, but keep PostgreSQL
as a separate Windows service and keep uploads, `.env`, logs and backups outside
the executable directory.

This is preferable to bundling PostgreSQL or using a single-file executable:

- PostgreSQL has substantial native and data-directory requirements.
- A logical PostgreSQL 19 backup is easier to restore outside the application
  executable.
- Application upgrades must not overwrite the database or private uploads.
- PyInstaller/Django paths for templates and static assets require explicit
  collection and testing.

## Packaging contents

The package should contain:

- The Python 3.14 runtime or a launcher that uses an application-owned virtual
  environment.
- Django and `requirements.txt` dependencies.
- `manage.py`, `config/`, `apps/`, `templates/` and collected static assets.
- A signed MSI/MSIX or ZIP with a documented Windows service identity.

It should not contain:

- PostgreSQL data.
- `.env` or other secrets.
- SQLite databases.
- Private `uploads/`.
- Dumps or logs.

## Persistence

Use a per-machine application directory under `C:\ProgramData\VELLDOT\`:

- `C:\ProgramData\VELLDOT\config\.env`
- `C:\ProgramData\VELLDOT\uploads\`
- `C:\ProgramData\VELLDOT\logs\`
- `C:\ProgramData\VELLDOT\backups\`

The service account needs read access to configuration and write access to
uploads and logs, but no broader administrator rights.

## Service integration

1. Install PostgreSQL 19 as a separate Windows service.
2. Install the application package in `C:\Program Files\VELLDOT\ERP`.
3. Configure the application-owned virtual environment and `.env`.
4. Create a Windows service for a production WSGI server.
5. Configure HTTPS and static media through IIS or another reverse proxy.
6. Set database and application services to automatic and dependency-start
   order so Django starts after PostgreSQL.

## Upgrade strategy

- Stop the application service.
- Back up PostgreSQL and `C:\ProgramData\VELLDOT\`.
- Review `migrate --plan`.
- Install the new application version to a separate directory.
- Apply migrations.
- Switch the service launcher and restart.
- Roll back code without rolling back an already-applied migration unless a
  reviewed reverse migration exists.

## Validation gate

Before release, run:

```bat
scripts\validate_deployment.ps1
scripts\validate_deployment.ps1 -CollectStatic
manage.py test
```

Then sign in, open the dashboard, collect static assets, verify private uploads
and stop/restart the Windows service.
