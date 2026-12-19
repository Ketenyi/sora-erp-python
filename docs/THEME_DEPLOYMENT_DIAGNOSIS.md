# Theme Deployment Diagnosis

## Result

The latest repository theme is the blue/white Velldot theme:

- Primary: `#126EF5`
- Primary dark: `#0759D1`
- Primary light: `#63A0FF`
- Light surfaces: white and `#f8fafc`
- Dark surfaces: `#0f172a`, `#1e293b` and `#334155`
- Login accent variables: `--auth-blue: #126EF5`

The primary visual definitions are in:

- `static/css/layout.css`
- `static/css/login.css`
- `static/css/dashboard.css`
- `static/css/module.css`
- `static/css/saas.css`
- `templates/base.html`
- `templates/auth/base_auth.html`
- `templates/core/dashboard.html`

The `SORA` names in `static/js/app.js` and Python module compatibility names
are internal compatibility identifiers. They do not control the Velldot visual
theme.

## Confirmed defects

### Dark theme selector was split across HTML and body

The base template stored `data-theme` on both `html` and `body` in the source
repository. Shared CSS uses `body[data-theme="dark"]`, so the initial cookie
value must be present on `<body>`. The template now renders the cookie-selected
theme directly on `<body>`, and the theme toggle updates both `html` and `body`.

### Database-backed brand accent

The intended configurable accent is `Tenant.primary_color`, with
`PlatformSetting.brand_primary_color` as the platform fallback. The migration
`apps/saas/migrations/0014_velldot_rebrand.py` changes legacy gold branding to
`#126EF5`. The settings form at `/settings/company` validates a six-digit hex
color and saves it to the tenant. This must be checked per workspace after data
restoration; it is not a reason to reset the migration or replace all colours.

### Static asset cache and deployment risk

The application uses `STATICFILES_DIRS = [BASE_DIR / "static"]` and
`STATIC_ROOT = staticfiles/` unless overridden. Django may serve source static
files in local development and an externally collected directory in production.
No `staticfiles/` directory was present during this investigation.

Static HTML previously had no cache-busting query string. A reverse proxy,
browser or collected-static directory could therefore continue serving stale
CSS. A `StaticAssetVersionMiddleware` now adds `?v=<content hash>` to every
rendered `/static/` URL. The hash is derived from static filenames, sizes and
modification times. Set `DJANGO_ASSET_VERSION` explicitly during a deployment
when an immutable build stamp is preferred.

## Fixes implemented

- Synchronized initial and toggled `body[data-theme]` with the theme cookie.
- Added a deployment asset hash and HTML rewrite middleware.
- Replaced the obsolete `/SORA/search` JavaScript route.
- Added `scripts/verify_theme_assets.py` for live asset verification.
- Added no new colour palette or redesigned component.

## Browser cache considerations

Hard refresh once after deployment:

```text
Ctrl+F5
```

If the user is deliberately testing the old appearance, clear site data or
remove the `sora_theme` cookie. A user-specific dark/light choice is preserved;
the application does not overwrite it.

## Safe Windows deployment

Stop the old application process, deploy the reviewed project, and set a stable
asset version:

```powershell
Set-Location "C:\Program Files\VELLDOT\sora-erp-python"
$env:DJANGO_ASSET_VERSION = Get-Date -Format "yyyyMMddHHmmss"

& "C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py check
& "C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py collectstatic --noinput
& "C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py makemigrations --check --dry-run
& "C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py migrate --plan
```

Restart the production application service/reverse proxy after `collectstatic`.
Do not remove `uploads/`, delete the database or reset migrations.

For a local source verification:

```powershell
Set-Location "C:\Program Files\VELLDOT\sora-erp-python"
& "C:\Program Files\VELLDOT\.venv\Scripts\python.exe" scripts\verify_theme_assets.py
```

For an authenticated dashboard check:

```powershell
$env:VELLDOT_VERIFY_PASSWORD = "<temporary-test-password>"
& "C:\Program Files\VELLDOT\.venv\Scripts\python.exe" scripts\verify_theme_assets.py `
  --email "<test-user@example.com>" `
  --password-env VELLDOT_VERIFY_PASSWORD
Remove-Item Env:VELLDOT_VERIFY_PASSWORD
```

## Static deployment verification

Verify Django resolves assets from the source static directory:

```powershell
& "C:\Program Files\VELLDOT\.venv\Scripts\python.exe" manage.py findstatic css/layout.css css/login.css css/dashboard.css js/app.js --verbosity 2
```

Verify HTTP responses:

```powershell
Invoke-WebRequest -Uri "http://127.0.0.1:8000/static/css/layout.css" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1:8000/static/css/login.css" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1:8000/static/css/dashboard.css" -UseBasicParsing
Invoke-WebRequest -Uri "http://127.0.0.1:8000/static/js/app.js" -UseBasicParsing
```

The verification script checks the login and layout palette tokens, login and
layout HTTP responses, `/static/` URLs for cache-busting parameters and, with
credentials, dashboard CSS rendering.
