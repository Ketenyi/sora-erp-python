# Legacy SQLite to PostgreSQL Migration Report

Date: 2026-12-15

## Source

- Recovered SQLite database:
  `C:\Users\ainnocent\AppData\Local\Temp\velldot-recovered.sqlite3`
- Legacy tenant: `sora-demo`
- Legacy company: `SORA ERP Demo`
- Legacy active users: 6
- Source business tenant-scoped models with rows: none were found in the
  inventory. The legacy rows were SaaS tenant metadata, users, memberships and
  module licences.

## PostgreSQL destination

- Server: PostgreSQL 19
- Host: `127.0.0.1`
- Port: `5432`
- Database: `sora_erp`
- Application role: `sora`
- All Django migrations applied successfully.
- Pre-migration custom backup:
  `C:\Users\ainnocent\AppData\Local\Temp\SORA_ERP_pre_license_and_data.dump`

## Migrated rows

| Object | PostgreSQL count |
| --- | ---: |
| Tenants | 2 |
| Users | 6 |
| Tenant memberships | 7 |
| Tenant module rows | 9 |
| Tenant audit rows | 1 |

The existing `velldot` workspace and `admin@sora.com` superadmin account remain
in PostgreSQL. The recovered `sora-demo` workspace and legacy users were
mapped to separate tenant memberships.

## Password and account handling

- The recovered superadmin account was promoted to `super_admin` and
  `is_platform_admin=True`.
- The superadmin password was preserved from the PostgreSQL reset step.
- Recovered legacy password hashes are used for non-superadmin users.
- Legacy password hashes should be reviewed against Django/PHP compatibility
  before the user population is declared production-ready.

## Tenant isolation

PostgreSQL is shared-schema with tenant IDs; it is not database-per-company.
Application isolation uses:

- `TenantScopedModel.tenant`
- `TenantContext`
- tenant-aware managers
- request tenant middleware
- tenant membership checks
- route licence manifests

PostgreSQL Row-Level Security is not enabled. Tenant isolation is therefore
application enforced. Platform maintenance must use an explicit
`all_tenants_context()` or reviewed SQL.

## Safe rerun

The importer uses source tenant slug `sora-demo`, creates or updates that one
tenant, remaps source users by email and does not overwrite the PostgreSQL
superadmin password.

Re-running it is intended to be idempotent for users, memberships and modules,
but it should not be run repeatedly until the SQL count report is reviewed.
