# Test Results

## Actual environment

- Python: 3.14.10
- Django: 6.1.4
- PostgreSQL service: 19, running on port 5432
- Repository worktree: no tracked modifications at audit start

## Executed checks

```text
Python 3.14.10
Django 6.1.4
```

The first shell `python` command used an environment without Django. Verified
commands below use `C:\Program Files\VELLDOT\.venv\Scripts\python.exe`.

### Django system check

Command:

```bat
C:\Program Files\VELLDOT\.venv\Scripts\python.exe manage.py check
```

Result: passed; "System check identified no issues (0 silenced)."

### Migration consistency

Command:

```bat
C:\Program Files\VELLDOT\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

Result: no changes detected. The command also reported that port 5433 refused
connections, so migration consistency was not established against PostgreSQL.

### Python compilation

Command:

```bat
C:\Program Files\VELLDOT\.venv\Scripts\python.exe -m compileall -q apps config scripts manage.py passenger_wsgi.py
```

Result: passed at 2026-12-15.

### Django test suite

Command:

```bat
set DATABASE_URL=sqlite:///C:\Users\ainnocent\AppData\Local\Temp\velldot-audit.sqlite3
C:\Program Files\VELLDOT\.venv\Scripts\python.exe manage.py test --verbosity=1
```

Result: 93 tests ran and passed in 170.850 seconds.

The test database was isolated SQLite and was destroyed after the run. The
application was not modified by this command.

### Django deployment check

Command ran with isolated SQLite and `DJANGO_DEBUG=True`; it emitted six warnings
for intentional development settings: HSTS, SSL redirect, weak debug secret,
secure cookies and DEBUG mode. These warnings are not acceptable for production
and must be resolved in `.env` or the Windows service environment.

## PostgreSQL checks

- Port 5432: accepting connections.
- Port 5433: no response.
- Dedicated PostgreSQL 5433 cluster directory is absent.
- `DATABASE_URL` in `.env` points to the missing 5433 cluster.
- Authentication test for `sora` on port 5432 failed with password authentication.

## Browser validation

No Playwright/browser session was available for this run. Historical logs show
login and dashboard responses at 200 for valid hosts, plus previous
`DisallowedHost` and middleware failures that cannot be repeated until the
database/host is available.

### Live theme asset verification

Command:

```bat
C:\Program Files\VELLDOT\.venv\Scripts\python.exe scripts\verify_theme_assets.py
```

Result: passed on `http://127.0.0.1:8000`:

- `/login`: HTTP 200.
- `login.css`: HTTP 200.
- `layout.css`: HTTP 200.
- Login page rendered versioned `/static/` links.
- Live CSS contained the blue palette and dark-theme selectors.

### Licence and tenant isolation

19 focused licence, RBAC and tenant-isolation tests passed, including:

- Signed licence issuance and activation.
- Tampered licence signature rejection.
- Public signup creates no module entitlements.
- Tenant-scoped RBAC.
- Tenant membership and RBAC migration isolation.
