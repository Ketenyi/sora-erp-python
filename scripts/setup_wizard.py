"""Closed-distribution first-run setup wizard for Velldot ERP."""

from __future__ import annotations

import base64
import os
import secrets
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path
from tkinter import BooleanVar, StringVar, filedialog, messagebox, ttk
from tkinter import Tk
from urllib.parse import quote


PROJECT_ROOT = (
    Path(sys._MEIPASS)
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[1]
)
CONFIG_DIR = Path(os.getenv("VELLDOT_CONFIG_DIR", r"C:\ProgramData\VELLDOT\config"))
DATA_DIR = Path(os.getenv("VELLDOT_DATA_DIR", r"C:\ProgramData\VELLDOT"))
UPLOADS_DIR = DATA_DIR / "uploads"
LOG_DIR = DATA_DIR / "logs"
BACKUP_DIR = DATA_DIR / "backups"
ENV_PATH = CONFIG_DIR / ".env"


def url_encode(value: str) -> str:
    return quote(value, safe="")


def fernet_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")


class SetupWizard(Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Velldot ERP - First-time setup")
        self.geometry("760x680")
        self.resizable(False, False)
        self.db_type = StringVar(value="postgresql")
        self.pg_mode = StringVar(value="create")
        self.log = StringVar(value="Ready.")
        self.busy = BooleanVar(value=False)

        self._build_ui()

    def _build_ui(self) -> None:
        container = ttk.Frame(self, padding=20)
        container.pack(fill="both", expand=True)

        ttk.Label(
            container,
            text="Velldot ERP installation",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            container,
            text="Configure database and initial organization. Secrets are written outside the application directory.",
            wraplength=700,
        ).pack(anchor="w", pady=(4, 16))

        db_frame = ttk.LabelFrame(container, text="Database", padding=12)
        db_frame.pack(fill="x")

        mode_frame = ttk.Frame(db_frame)
        mode_frame.pack(fill="x")
        ttk.Radiobutton(
            mode_frame,
            text="PostgreSQL",
            variable=self.db_type,
            value="postgresql",
        ).pack(side="left", padx=(0, 20))
        ttk.Radiobutton(
            mode_frame,
            text="SQLite (single-server/test)",
            variable=self.db_type,
            value="sqlite",
        ).pack(side="left")

        pg_frame = ttk.LabelFrame(db_frame, text="PostgreSQL", padding=10)
        pg_frame.pack(fill="x", pady=(10, 0))
        ttk.Radiobutton(
            pg_frame,
            text="Create database and application role",
            variable=self.pg_mode,
            value="create",
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Radiobutton(
            pg_frame,
            text="Use an existing database",
            variable=self.pg_mode,
            value="existing",
        ).grid(row=1, column=0, columnspan=2, sticky="w")

        labels = (
            ("Admin host", "pg_host", "127.0.0.1"),
            ("Admin port", "pg_port", "5432"),
            ("Admin role", "pg_admin_user", "postgres"),
            ("Admin password", "pg_admin_password", ""),
            ("Database name", "pg_database", "velldot"),
            ("Application role", "pg_app_user", "velldot_app"),
            ("Application password", "pg_app_password", ""),
            ("SQLite path", "sqlite_path", str(DATA_DIR / "velldot.sqlite3")),
        )
        for row, (label, name, default) in enumerate(labels, start=2):
            ttk.Label(pg_frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=4)
            var = StringVar(value=default)
            setattr(self, name, var)
            widget = ttk.Entry(
                pg_frame,
                textvariable=var,
                width=42,
                show="*" if "password" in name else "",
            )
            widget.grid(row=row, column=1, sticky="w")

        org_frame = ttk.LabelFrame(container, text="Initial organization", padding=12)
        org_frame.pack(fill="x", pady=(14, 0))
        org_fields = (
            ("Company name", "company_name", "My Organization"),
            ("Organization email", "admin_email", ""),
            ("Workspace slug", "tenant_slug", "my-organization"),
            ("Administrator password", "admin_password", ""),
            ("Public hostname", "public_host", "localhost"),
        )
        for row, (label, name, default) in enumerate(org_fields):
            ttk.Label(org_frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=4)
            var = StringVar(value=default)
            setattr(self, name, var)
            ttk.Entry(
                org_frame,
                textvariable=var,
                width=42,
                show="*" if name == "admin_password" else "",
            ).grid(row=row, column=1, sticky="w")

        activation = ttk.LabelFrame(container, text="Licence activation", padding=12)
        activation.pack(fill="x", pady=(14, 0))
        self.activation_mode = StringVar(value="trial")
        ttk.Radiobutton(
            activation,
            text="Start a 30-day trial",
            variable=self.activation_mode,
            value="trial",
        ).grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(
            activation,
            text="Activate signed licence file",
            variable=self.activation_mode,
            value="license",
        ).grid(row=1, column=0, sticky="w")

        module_frame = ttk.Frame(activation)
        module_frame.grid(row=1, column=1, rowspan=2, sticky="w", padx=(24, 0))
        ttk.Label(module_frame, text="Trial modules").pack(anchor="w")
        self.trial_module_vars = {}
        for code, label in (
            ("SORA_PROJECTS", "Projects"),
            ("SORA_FINANCE", "Finance"),
            ("SORA_PROCUREMENT", "Procurement"),
            ("SORA_HR", "HR"),
            ("SORA_INVENTORY", "Inventory"),
            ("SORA_SALES_CRM", "Sales & CRM"),
            ("SORA_HELPDESK_SLA", "Helpdesk"),
            ("SORA_ASSET_MANAGEMENT", "Assets"),
            ("SORA_POS", "POS"),
            ("SORA_SIGNATURES", "Signatures"),
        ):
            var = BooleanVar(value=code in {
                "SORA_PROJECTS",
                "SORA_INVENTORY",
                "SORA_SALES_CRM",
            })
            self.trial_module_vars[code] = var
            ttk.Checkbutton(module_frame, text=label, variable=var).pack(anchor="w")

        self.license_path = StringVar()
        licence_row = ttk.Frame(activation)
        licence_row.grid(row=2, column=0, columnspan=3, sticky="we", pady=(8, 0))
        ttk.Entry(licence_row, textvariable=self.license_path, width=52).pack(side="left")
        ttk.Button(
            licence_row,
            text="Browse...",
            command=self._choose_license,
        ).pack(side="left", padx=(8, 0))

        action = ttk.Frame(container)
        action.pack(fill="x", pady=(18, 0))
        self.test_button = ttk.Button(action, text="Test database", command=self._test_database)
        self.test_button.pack(side="left")
        self.install_button = ttk.Button(action, text="Install Velldot ERP", command=self._install)
        self.install_button.pack(side="right")

        ttk.Label(container, textvariable=self.log, foreground="#475569").pack(
            anchor="w", pady=(12, 0)
        )

    def _choose_license(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Velldot licence",
            filetypes=[("Velldot licence", "*.json"), ("Licence", "*.lic"), ("All files", "*.*")],
        )
        if path:
            self.license_path.set(path)

    def _set_log(self, message: str) -> None:
        self.log.set(message)
        self.update_idletasks()

    def _database_url(self) -> str:
        if self.db_type.get() == "sqlite":
            path = Path(self.sqlite_path.get().strip())
            path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{path.as_posix()}"
        host = self.pg_host.get().strip()
        port = int(self.pg_port.get().strip())
        database = self.pg_database.get().strip()
        user = self.pg_app_user.get().strip()
        password = self.pg_app_password.get().strip()
        return (
            f"postgresql://{url_encode(user)}:{url_encode(password)}"
            f"@{host}:{port}/{url_encode(database)}"
        )

    def _test_database(self) -> None:
        threading.Thread(target=self._test_database_worker, daemon=True).start()

    def _test_database_worker(self) -> None:
        self.test_button.configure(state="disabled")
        try:
            if self.db_type.get() == "sqlite":
                conn = sqlite3.connect(self.sqlite_path.get().strip())
                conn.execute("select 1")
                conn.close()
                self._set_log("SQLite database connection passed.")
                messagebox.showinfo("Database test", "SQLite database is available.")
            else:
                import psycopg

                conn = psycopg.connect(
                    host=self.pg_host.get().strip(),
                    port=int(self.pg_port.get().strip()),
                    dbname=self.pg_database.get().strip(),
                    user=self.pg_app_user.get().strip(),
                    password=self.pg_app_password.get().strip(),
                    connect_timeout=5,
                )
                with conn.cursor() as cursor:
                    cursor.execute("select 1")
                conn.close()
                self._set_log("PostgreSQL connection passed.")
                messagebox.showinfo("Database test", "PostgreSQL connection passed.")
        except Exception as exc:
            self._set_log(f"Database test failed: {type(exc).__name__}")
            messagebox.showerror("Database test failed", str(exc))
        finally:
            self.test_button.configure(state="normal")

    def _create_postgresql(self, app_password: str) -> None:
        import psycopg
        from psycopg import sql

        host = self.pg_host.get().strip()
        port = int(self.pg_port.get().strip())
        database = self.pg_database.get().strip()
        app_user = self.pg_app_user.get().strip()
        admin_user = self.pg_admin_user.get().strip()
        admin_password = self.pg_admin_password.get().strip()

        admin = psycopg.connect(
            host=host,
            port=port,
            dbname="postgres",
            user=admin_user,
            password=admin_password,
            connect_timeout=10,
        )
        admin.autocommit = True
        with admin.cursor() as cursor:
            cursor.execute(
                "select 1 from pg_roles where rolname = %s",
                (app_user,),
            )
            if cursor.fetchone() is None:
                cursor.execute(
                    sql.SQL("create role {} login password %s").format(
                        sql.Identifier(app_user)
                    ),
                    (app_password,),
                )
            else:
                cursor.execute(
                    sql.SQL("alter role {} login password %s").format(
                        sql.Identifier(app_user)
                    ),
                    (app_password,),
                )
            cursor.execute(
                "select 1 from pg_database where datname = %s",
                (database,),
            )
            if cursor.fetchone() is None:
                cursor.execute(
                    sql.SQL("create database {} owner {} encoding 'UTF8'").format(
                        sql.Identifier(database),
                        sql.Identifier(app_user),
                    )
                )
        admin.close()

    def _write_environment(self, database_url: str) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)

        host = self.public_host.get().strip()
        scheme = "http" if host in {"localhost", "127.0.0.1"} else "https"
        fields = {
            "DATABASE_URL": database_url,
            "DJANGO_DEBUG": "False",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(64),
            "SORA_SECRET_ENCRYPTION_KEY": fernet_key(),
            "DJANGO_ALLOWED_HOSTS": f"localhost,127.0.0.1,[::1],{host}",
            "CSRF_TRUSTED_ORIGINS": f"{scheme}://{host}",
            "SORA_PUBLIC_BASE_URL": f"{scheme}://{host}",
            "TRUST_PROXY_HEADERS": "1" if scheme == "https" else "0",
            "DJANGO_SECURE_SSL_REDIRECT": "True" if scheme == "https" else "False",
            "SORA_CUSTOM_DOMAINS": "0",
            "VELLDOT_DATA_DIR": str(DATA_DIR),
            "VELLDOT_MEDIA_ROOT": str(UPLOADS_DIR),
            "DJANGO_STATIC_ROOT": str(PROJECT_ROOT / "staticfiles"),
            "DJANGO_ASSET_VERSION": secrets.token_hex(6),
        }
        ENV_PATH.write_text(
            "".join(f"{key}={value}\n" for key, value in fields.items()),
            encoding="utf-8",
        )

    def _install(self) -> None:
        threading.Thread(target=self._install_worker, daemon=True).start()

    def _install_worker(self) -> None:
        self.install_button.configure(state="disabled")
        try:
            if not self.company_name.get().strip():
                raise ValueError("Company name is required.")
            if not self.admin_email.get().strip():
                raise ValueError("Organization email is required.")
            if len(self.admin_password.get()) < 12:
                raise ValueError("Administrator password must be at least 12 characters.")

            if self.db_type.get() == "postgresql":
                if self.pg_mode.get() == "create":
                    self._create_postgresql(self.pg_app_password.get().strip())
                database_url = self._database_url()
            else:
                database_url = self._database_url()

            self._write_environment(database_url)
            os.environ["VELLDOT_CONFIG_DIR"] = str(CONFIG_DIR)
            os.environ["DATABASE_URL"] = database_url
            os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"

            self._set_log("Loading application and applying migrations...")
            import django
            django.setup()
            from django.core.management import call_command

            call_command("migrate", interactive=False, verbosity=1)
            call_command("collectstatic", interactive=False, clear=False, verbosity=0)

            self._set_log("Creating initial organization...")
            os.environ["VELLDOT_SETUP_PASSWORD"] = self.admin_password.get()
            bootstrap_args = [
                "--company-name",
                self.company_name.get().strip(),
                "--slug",
                self.tenant_slug.get().strip(),
                "--email",
                self.admin_email.get().strip(),
                "--password-env",
                "VELLDOT_SETUP_PASSWORD",
                "--platform-admin",
                "--trial-days",
                "30",
            ]
            if self.activation_mode.get() == "trial":
                for code, selected in self.trial_module_vars.items():
                    if selected.get():
                        bootstrap_args.extend(["--module", code])
            call_command("bootstrap_admin", *bootstrap_args)
            os.environ.pop("VELLDOT_SETUP_PASSWORD", None)

            if self.activation_mode.get() == "license" and self.license_path.get():
                self._set_log("Activating signed license...")
                os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
                import django

                django.setup()
                from django.core.files.uploadedfile import SimpleUploadedFile
                from apps.saas.models import Tenant
                from apps.saas.services import activate_tenant_license_file

                tenant = Tenant.objects.get(slug=self.tenant_slug.get().strip())
                with open(self.license_path.get(), "rb") as license_file:
                    uploaded = SimpleUploadedFile(
                        Path(self.license_path.get()).name,
                        license_file.read(),
                        content_type="application/json",
                    )
                activate_tenant_license_file(document=uploaded, tenant=tenant)

            self._set_log("Setup complete.")
            messagebox.showinfo(
                "Velldot ERP installed",
                "Database configured, migrations applied and the workspace created.\n"
                "Start the Windows service to open the application.",
            )
        except Exception as exc:
            self._set_log(f"Setup failed: {type(exc).__name__}")
            messagebox.showerror("Velldot ERP setup failed", str(exc))
        finally:
            self.install_button.configure(state="normal")


if __name__ == "__main__":
    SetupWizard().mainloop()
