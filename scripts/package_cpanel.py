"""Build a clean cPanel source archive without local data or credentials."""

from __future__ import annotations

import argparse
import os
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BRANDING_ASSETS = (
    Path("static/uploads/logo_1774098902.png"),
    Path("static/uploads/logo_1774101042.png"),
    Path("static/uploads/logo_1774891575.png"),
    Path("static/uploads/logo_1775239899.png"),
    Path("static/uploads/logo_1775281986.png"),
)
EXCLUDED_DIRECTORIES = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".venv",
    "__pycache__",
    "env",
    "htmlcov",
    "media",
    "node_modules",
    "staticfiles",
    "venv",
}
EXCLUDED_SUFFIXES = {
    ".bak",
    ".backup",
    ".bz2",
    ".crt",
    ".db",
    ".dump",
    ".gz",
    ".key",
    ".log",
    ".p12",
    ".pfx",
    ".pgdump",
    ".pem",
    ".pyo",
    ".pyc",
    ".rar",
    ".sql",
    ".sqlite",
    ".sqlite3",
    ".tmp",
    ".tar",
    ".zip",
    ".7z",
    ".xz",
}
BRANDING_ASSET_SET = set(BRANDING_ASSETS)


def excluded(relative_path: Path, *, is_directory: bool = False) -> bool:
    parts = relative_path.parts
    if any(part.lower() in EXCLUDED_DIRECTORIES for part in parts):
        return True
    if parts and parts[0].lower() == "uploads":
        return True
    if parts[:2] == ("static", "uploads"):
        if is_directory and len(parts) == 2:
            return False
        return relative_path not in BRANDING_ASSET_SET

    name = relative_path.name.lower()
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    if name.endswith(".tar.gz"):
        return True
    if name.endswith(("-wal", "-shm", "-journal")):
        return True
    return Path(name).suffix in EXCLUDED_SUFFIXES


def source_files() -> list[Path]:
    included: list[Path] = []
    for current, directories, filenames in os.walk(PROJECT_ROOT):
        current_path = Path(current)
        relative_directory = current_path.relative_to(PROJECT_ROOT)
        directories[:] = [
            name
            for name in directories
            if not excluded(relative_directory / name, is_directory=True)
        ]
        for filename in filenames:
            path = current_path / filename
            relative_path = path.relative_to(PROJECT_ROOT)
            if path.is_symlink() or excluded(relative_path):
                continue
            included.append(path)
    return sorted(included, key=lambda path: path.relative_to(PROJECT_ROOT).as_posix())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "output",
        nargs="?",
        type=Path,
        help="ZIP destination outside the project root",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate and report the release contents without creating an archive",
    )
    args = parser.parse_args()

    if not args.dry_run and args.output is None:
        parser.error("output is required unless --dry-run is used")
    output = args.output.resolve() if args.output else None
    if output is not None and output.is_relative_to(PROJECT_ROOT):
        parser.error("output must be outside the project root")

    missing_assets = [
        asset.as_posix()
        for asset in BRANDING_ASSETS
        if not (PROJECT_ROOT / asset).is_file()
    ]
    if missing_assets:
        parser.error("required public branding assets are missing: " + ", ".join(missing_assets))

    files = source_files()
    if args.dry_run:
        print(f"Release contents valid: {len(files)} files.")
        print("Included public branding assets:")
        for asset in BRANDING_ASSETS:
            print(f"  {asset.as_posix()}")
        return

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(PROJECT_ROOT).as_posix())
    print(f"Created {output} ({len(files)} files).")


if __name__ == "__main__":
    main()
