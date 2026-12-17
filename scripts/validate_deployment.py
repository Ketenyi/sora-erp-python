"""Validate Django and PostgreSQL settings before Windows/WSGI startup."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def fail(message: str) -> int:
    print(f"ERROR: {message}")
    return 1


def main() -> int:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

    try:
        import django
        from django.conf import settings
        from django.core.management import call_command

        django.setup()
        call_command("check", verbosity=0)
    except Exception as exc:
        return fail(f"Django validation failed: {exc}")

    database_url = os.getenv("DATABASE_URL", "")
    if not database_url:
        return fail("DATABASE_URL is not configured.")

    parsed = urlparse(database_url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        return fail("Production validation requires a PostgreSQL DATABASE_URL.")
    if not parsed.hostname or not parsed.port:
        return fail("DATABASE_URL must include a PostgreSQL host and port.")

    pg_isready = None
    for base in (
        Path(r"C:\Program Files\PostgreSQL"),
        Path(r"C:\Program Files (x86)\PostgreSQL"),
    ):
        if base.exists():
            candidates = sorted(base.glob(r"*\\bin\\pg_isready.exe"), reverse=True)
            if candidates:
                pg_isready = candidates[0]
                break

    if pg_isready is not None:
        result = subprocess.run(
            [
                str(pg_isready),
                "-h",
                parsed.hostname,
                "-p",
                str(parsed.port),
                "-d",
                (parsed.path.lstrip("/") or "postgres"),
                "-U",
                parsed.username or "postgres",
            ],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if result.returncode != 0:
            return fail(
                f"PostgreSQL is not reachable at {parsed.hostname}:{parsed.port}. "
                f"{result.stdout.strip()} {result.stderr.strip()}"
            )
    else:
        print("WARNING: pg_isready was not found; Django database check will verify connectivity.")

    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception as exc:
        return fail(f"PostgreSQL connection failed: {exc}")

    print(
        f"Deployment validation passed: Django {django.get_version()} + "
        f"{settings.DATABASES['default']['ENGINE']} at "
        f"{parsed.hostname}:{parsed.port}/{parsed.path.lstrip('/')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
