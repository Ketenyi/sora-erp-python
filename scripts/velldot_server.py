"""Frozen Windows runtime entry point for the Velldot ERP service."""

from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = (
    Path(sys._MEIPASS)
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1]
)
sys.path.insert(0, str(PROJECT_ROOT))

CONFIG_DIR = Path(
    os.getenv("VELLDOT_CONFIG_DIR", r"C:\ProgramData\VELLDOT\config")
)
ENV_PATH = CONFIG_DIR / ".env"

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("VELLDOT_CONFIG_DIR", str(CONFIG_DIR))

if ENV_PATH.exists():
    from dotenv import load_dotenv

    load_dotenv(ENV_PATH, override=True)

import django

django.setup()

from waitress import serve
from config.wsgi import application


def main() -> int:
    host = os.getenv("VELLDOT_BIND_HOST", "127.0.0.1")
    port = int(os.getenv("VELLDOT_BIND_PORT", "8000"))
    threads = int(os.getenv("VELLDOT_THREADS", "8"))
    channel_timeout = int(os.getenv("VELLDOT_CHANNEL_TIMEOUT", "120"))
    serve(
        application,
        host=host,
        port=port,
        threads=threads,
        channel_timeout=channel_timeout,
        ident="Velldot ERP",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
