# Project Audit Report

## Audit scope

Repository: `sora-erp-python`
Product: VELLDOT ERP
Runtime observed: Python 3.14.10, Django 6.1.4
Database configured by `.env`: PostgreSQL URL on `127.0.0.1:5433`

## Architecture

- Django project rooted at `config/`; WSGI entry point is `config.wsgi`.
- Django applications: core, sales, CRM, invoices, accounts, inventory,
  purchasing, HR, settings center, admin console, project management,
  helpdesk, assets, POS, signatures and SaaS.
- Authentication uses Django's custom `apps.core.models.User`.
- Tenant resolution and licence gating use SaaS middleware and tenant context.
- PostgreSQL is the intended production database. SQLite remains only for
  explicit local/test isolation.
- Static assets use `/static/`; private uploads use `/uploads/` through Django.

## Confirmed findings

### Critical: Windows database startup mismatch

The repository startup script and setup documentation assume PostgreSQL 18 and
a separate cluster on port 5433 under `%LOCALAPPDATA%\SoraERP\pgdata`.
The VM currently exposes PostgreSQL 19 as a Windows service on port 5432.
The dedicated port-5433 directory does not exist, and port 5433 is not
listening. This prevents Django and tests from reaching the database.

### High: stale server records and stale branding hook

Historical server logs confirm `DisallowedHost` failures for tenant hostnames
and an earlier middleware `request.user` ordering failure. The old failure
occurred in a previous process and is not reproducible from the current source;
the current middleware uses `getattr(request, "user", None)` for order safety.
A frontend search script referenced the obsolete `/SORA/search` route. It now
targets the dashboard route.

### High: production credentials must be replaced

The development `.env` contains a short Sora-era secret and is configured for
DEBUG mode. It must not be copied to production. The production settings already
fail closed for missing/weak secrets, missing allowed hosts and missing CSRF
origins.

### Medium: branding references remain as internal identifiers

Occurrences of `SORA` in Python module names and environment variables are
internal compatibility identifiers, not arbitrary branding. User-facing stale
references should be reviewed individually. The global search script no longer
uses the obsolete `/SORA/search` route.

## Fixes implemented

- Updated `start-sora.cmd` to validate through the virtual environment and
  PostgreSQL `DATABASE_URL` instead of assuming PostgreSQL 18/5433.
- Added `scripts/validate_deployment.py` for Django and database validation.
- Added `scripts/validate_deployment.ps1` for migration and static-file checks.
- Replaced the obsolete `/SORA/search` browser navigation with `/dashboard?q=`.
- Ran all 93 Django tests successfully against an isolated SQLite test database.
- Confirmed Python 3.14.10 and Django 6.1.4 compatibility.
- Confirmed migration state reports no model changes.

## Remaining work

Database credentials and a validated PostgreSQL database name for the actual
cluster must be supplied through secure VM configuration. The existing SQLite
database must not be used as production data until a reviewed PostgreSQL
export/import plan is completed.
