#!/usr/bin/env python3
"""
Velldot Codebase Intelligence Scanner
-------------------------------------
Static, read-only inventory of a Django / Python / JS application.

It does NOT execute project code, connect to databases, or read .env/secret files.
It creates:
  - velldot_codebase_report.md  : human-readable architecture and feature evidence
  - velldot_codebase_inventory.json : machine-readable inventory
  - velldot_source_index.txt    : source file and symbol index

Run:
  py velldot_codebase_intelligence.py "C:\\Program Files\\VELLDOT\\sora-erp-python-main"
  py velldot_codebase_intelligence.py . --max-file-kb 500
"""

from __future__ import annotations

import argparse
import ast
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKIP_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__",
    "node_modules", "bower_components", "dist", "build", "coverage",
    ".next", ".nuxt", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "site-packages", "staticfiles", "media", "uploads", "logs",
}
SKIP_NAMES = {
    ".env", ".env.local", ".env.production", ".env.development",
    "id_rsa", "id_ed25519", "credentials.json", "secrets.json",
}
SOURCE_SUFFIXES = {
    ".py", ".html", ".htm", ".js", ".jsx", ".ts", ".tsx", ".vue",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".md",
    ".sql", ".ps1", ".sh",
}
SECRET_NAME_RE = re.compile(
    r"(secret|password|passwd|token|api[_-]?key|private[_-]?key|credential)",
    re.I,
)
ROUTE_RE = re.compile(
    r"""(?:path|re_path|url)\s*\(\s*['"]([^'"]+)['"]\s*,\s*([^,\)]+)""",
    re.I,
)
DJANGO_FIELD_RE = re.compile(r"^\s*(\w+)\s*=\s*models\.(\w+)\s*\(", re.M)
FEATURE_TERMS = {
    "authentication": ["login", "logout", "authenticate", "authentication", "password_reset"],
    "authorization_and_roles": ["permission", "role", "group", "access_control", "rbac"],
    "multi_tenancy": ["tenant", "tenancy", "organization", "organisation", "workspace"],
    "customers_and_crm": ["customer", "client", "lead", "opportunity", "contact", "crm"],
    "sales_and_quotations": ["quotation", "quote", "sales_order", "sales", "invoice"],
    "finance_and_accounting": ["accounting", "journal", "ledger", "payment", "receipt", "tax", "bank_reconciliation"],
    "inventory_and_procurement": ["inventory", "stock", "warehouse", "supplier", "purchase_order", "procurement"],
    "point_of_sale": ["pos", "checkout", "cashier", "receipt", "refund", "return"],
    "human_resources": ["employee", "payroll", "attendance", "leave", "recruitment", "department"],
    "project_management": ["project", "milestone", "task", "timesheet", "sprint"],
    "asset_management": ["asset", "depreciation", "maintenance", "disposal", "allocation"],
    "helpdesk_and_itsm": ["helpdesk", "ticket", "sla", "incident", "service_request", "routing_rule"],
    "document_signing": ["signature", "signing", "esign", "envelope", "signatory"],
    "email_and_notifications": ["email", "mailbox", "smtp", "notification", "send_mail"],
    "reporting_and_analytics": ["report", "analytics", "dashboard", "metric", "chart", "export"],
    "audit_and_compliance": ["audit", "activity_log", "event_log", "compliance", "retention"],
    "integrations_and_apis": ["api", "webhook", "integration", "oauth", "graph", "stripe", "zoho"],
    "automation_and_workflows": ["automation", "workflow", "routing", "rule", "scheduled", "celery", "task"],
    "security": ["mfa", "2fa", "otp", "csrf", "encryption", "security", "sso"],
    "ai_capabilities": ["openai", "llm", "embedding", "chatbot", "generative", "ai_"],
}

def rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root)).replace("\\", "/")
    except ValueError:
        return str(path)

def safe_read(path: Path, max_bytes: int) -> str | None:
    try:
        if path.stat().st_size > max_bytes:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except (OSError, PermissionError):
        return None

def is_skipped(path: Path, root: Path) -> bool:
    try:
        parts = path.relative_to(root).parts
    except ValueError:
        return True
    if any(part.lower() in SKIP_DIRS for part in parts[:-1]):
        return True
    name = path.name.lower()
    if name in SKIP_NAMES or name.startswith(".env"):
        return True
    if SECRET_NAME_RE.search(path.name) and path.suffix.lower() not in {".py", ".md"}:
        return True
    return False

def python_analysis(path: Path, source: str, root: Path) -> dict[str, Any]:
    result = {
        "classes": [], "functions": [], "imports": [], "models": [],
        "model_fields": {}, "url_patterns": [], "management_commands": [],
        "tests": [], "parse_error": None,
    }
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        result["parse_error"] = f"{exc.msg} at line {exc.lineno}"
        return result

    module = rel(path, root)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.Import):
                result["imports"].extend(n.name for n in node.names)
            elif node.module:
                result["imports"].append(node.module)
        elif isinstance(node, ast.ClassDef):
            result["classes"].append({"name": node.name, "line": node.lineno})
            bases = []
            for base in node.bases:
                try:
                    bases.append(ast.unparse(base))
                except Exception:
                    pass
            if any("Model" in b for b in bases) or "models.py" in path.name.lower():
                result["models"].append(node.name)
                fields = {}
                for child in node.body:
                    if isinstance(child, ast.Assign):
                        for target in child.targets:
                            if isinstance(target, ast.Name) and isinstance(child.value, ast.Call):
                                try:
                                    call_name = ast.unparse(child.value.func)
                                except Exception:
                                    call_name = ""
                                if "models." in call_name:
                                    fields[target.id] = call_name.split(".")[-1]
                    elif isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                        fields[child.target.id] = "annotated"
                if fields:
                    result["model_fields"][node.name] = fields
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            result["functions"].append({"name": node.name, "line": node.lineno})
            if "management/commands" in module.replace("\\", "/"):
                result["management_commands"].append(node.name)
            if "test" in path.name.lower() or "tests" in module.lower():
                result["tests"].append(node.name)

    for match in ROUTE_RE.finditer(source):
        result["url_patterns"].append({
            "route": match.group(1),
            "target": match.group(2).strip(),
        })
    return result

def main() -> int:
    parser = argparse.ArgumentParser(description="Create a static feature and architecture inventory.")
    parser.add_argument("root", nargs="?", default=".", help="Project root folder")
    parser.add_argument("--max-file-kb", type=int, default=750, help="Skip source files larger than this size")
    parser.add_argument("--output", default=None, help="Output folder (defaults to project root)")
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    out = Path(args.output).expanduser().resolve() if args.output else root
    if not root.is_dir():
        raise SystemExit(f"Project folder does not exist: {root}")
    out.mkdir(parents=True, exist_ok=True)
    max_bytes = max(1, args.max_file_kb) * 1024

    files = []
    python_files = []
    all_text_parts = []
    extension_counts = Counter()
    app_dirs = set()
    evidence = defaultdict(list)
    source_index = []
    skipped_large = []

    for path in root.rglob("*"):
        if not path.is_file() or is_skipped(path, root):
            continue
        suffix = path.suffix.lower()
        if suffix not in SOURCE_SUFFIXES:
            continue
        source = safe_read(path, max_bytes)
        if source is None:
            skipped_large.append(rel(path, root))
            continue

        relative = rel(path, root)
        extension_counts[suffix or "[no extension]"] += 1
        files.append(relative)
        all_text_parts.append((relative, source))
        if suffix == ".py":
            python_files.append((path, relative, source))

        # Identify probable Django apps from directories containing apps.py or models.py.
        if path.name in {"apps.py", "models.py"}:
            app_dirs.add(str(path.parent.relative_to(root)).replace("\\", "/"))

        # Collect feature keyword evidence with file and line numbers.
        lines = source.splitlines()
        for feature, terms in FEATURE_TERMS.items():
            hits = []
            for line_no, line in enumerate(lines, 1):
                low = line.lower()
                matched = [term for term in terms if term in low]
                if matched:
                    clean = line.strip()
                    if clean and not clean.startswith(("#", "//", "*")):
                        hits.append({"line": line_no, "terms": matched[:4], "excerpt": clean[:220]})
                if len(hits) >= 8:
                    break
            if hits:
                evidence[feature].append({"file": relative, "hits": hits})

        # Lightweight frontend route and navigation hints.
        if suffix in {".js", ".jsx", ".ts", ".tsx", ".vue", ".html"}:
            for line_no, line in enumerate(lines, 1):
                if re.search(r"(Route|router|path\s*:|href=|to=)", line, re.I):
                    if re.search(r"Route|router|path\s*:|href=|to=", line, re.I):
                        source_index.append(f"{relative}:{line_no}: {line.strip()[:220]}")

    py_details = {}
    all_models = []
    all_routes = []
    all_classes = []
    all_functions = []
    all_imports = set()
    all_commands = []
    all_tests = []
    parse_errors = []

    for path, relative, source in python_files:
        detail = python_analysis(path, source, root)
        py_details[relative] = detail
        all_imports.update(detail["imports"])
        all_models.extend({"file": relative, "model": model, "fields": detail["model_fields"].get(model, {})}
                          for model in detail["models"])
        all_routes.extend({"file": relative, **route} for route in detail["url_patterns"])
        all_classes.extend({"file": relative, **item} for item in detail["classes"])
        all_functions.extend({"file": relative, **item} for item in detail["functions"])
        all_commands.extend({"file": relative, "function": item} for item in detail["management_commands"])
        all_tests.extend({"file": relative, "test": item} for item in detail["tests"])
        if detail["parse_error"]:
            parse_errors.append({"file": relative, "error": detail["parse_error"]})

    # Identify likely Django apps and config entry points.
    likely_configs = [f for f in files if Path(f).name in {
        "settings.py", "urls.py", "asgi.py", "wsgi.py", "manage.py", "pyproject.toml",
        "requirements.txt", "Pipfile", "package.json", "vite.config.js", "vite.config.ts"
    }]
    app_dirs = sorted(app_dirs)

    # Feature evidence is deliberately labelled as clues, not proof of working functionality.
    feature_summary = []
    for feature, items in sorted(evidence.items()):
        feature_summary.append({
            "feature_area": feature,
            "evidence_file_count": len(items),
            "evidence": items,
            "verification_status": "STATIC EVIDENCE ONLY - verify runtime workflow",
        })

    inventory = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project_root": str(root),
        "scanner_scope": "Static source inspection only; no application execution or database inspection.",
        "counts": {
            "source_files": len(files),
            "python_files": len(python_files),
            "classes": len(all_classes),
            "functions": len(all_functions),
            "model_classes": len(all_models),
            "detected_url_patterns": len(all_routes),
            "management_command_functions": len(all_commands),
            "test_functions": len(all_tests),
            "parse_errors": len(parse_errors),
            "skipped_large_files": len(skipped_large),
        },
        "extensions": dict(extension_counts),
        "probable_django_app_directories": app_dirs,
        "likely_configuration_files": likely_configs,
        "python_models_and_fields": all_models,
        "python_url_patterns": all_routes,
        "python_classes": all_classes,
        "python_functions": all_functions,
        "python_imports": sorted(all_imports),
        "management_command_functions": all_commands,
        "test_functions": all_tests,
        "feature_evidence": feature_summary,
        "parse_errors": parse_errors,
        "skipped_large_files": skipped_large,
        "source_files": files,
    }

    json_path = out / "velldot_codebase_inventory.json"
    md_path = out / "velldot_codebase_report.md"
    index_path = out / "velldot_source_index.txt"

    json_path.write_text(json.dumps(inventory, indent=2, ensure_ascii=False), encoding="utf-8")

    md = []
    md.append("# Velldot Codebase Intelligence Report")
    md.append("")
    md.append(f"- Generated: {inventory['generated_at_utc']}")
    md.append(f"- Project: `{root}`")
    md.append("- Method: static source inspection; no code execution, database access or secret-file reading.")
    md.append("")
    md.append("## 1. Repository overview")
    md.append("")
    for key, value in inventory["counts"].items():
        md.append(f"- **{key.replace('_', ' ').title()}:** {value}")
    md.append("")
    md.append("## 2. Probable Django applications")
    md.append("")
    md.extend([f"- `{x}`" for x in app_dirs] or ["- No conventional Django app directories detected."])
    md.append("")
    md.append("## 3. Product and feature-area evidence")
    md.append("")
    md.append("> These are source-code clues, not proof that a feature is complete or operational.")
    md.append("")
    for item in feature_summary:
        md.append(f"### {item['feature_area'].replace('_', ' ').title()}")
        md.append(f"- Evidence found in {item['evidence_file_count']} file(s).")
        for file_item in item["evidence"][:12]:
            md.append(f"  - `{file_item['file']}`")
            for hit in file_item["hits"][:5]:
                md.append(f"    - L{hit['line']}: `{hit['excerpt']}`")
        md.append("")
    md.append("## 4. Django models and fields")
    md.append("")
    for item in all_models:
        md.append(f"### `{item['model']}` — `{item['file']}`")
        if item["fields"]:
            md.extend([f"- `{name}`: `{kind}`" for name, kind in item["fields"].items()])
        else:
            md.append("- Fields not extracted by static scanner.")
        md.append("")
    md.append("## 5. URL patterns")
    md.append("")
    for item in all_routes:
        md.append(f"- `{item['route']}` → `{item['target']}` (`{item['file']}`)")
    if not all_routes:
        md.append("- No conventional Django path()/re_path() patterns extracted.")
    md.append("")
    md.append("## 6. Management commands")
    md.append("")
    for item in all_commands:
        md.append(f"- `{item['function']}` in `{item['file']}`")
    md.append("")
    md.append("## 7. Tests discovered")
    md.append("")
    for item in all_tests:
        md.append(f"- `{item['test']}` in `{item['file']}`")
    md.append("")
    md.append("## 8. Configuration and dependency files")
    md.append("")
    md.extend([f"- `{x}`" for x in likely_configs] or ["- None detected."])
    md.append("")
    md.append("## 9. Parse errors and files skipped")
    md.append("")
    for item in parse_errors:
        md.append(f"- Parse error `{item['file']}`: {item['error']}")
    for item in skipped_large:
        md.append(f"- Skipped because it exceeded size limit: `{item}`")
    if not parse_errors and not skipped_large:
        md.append("- None.")
    md.append("")
    md.append("## 10. Important limitations")
    md.append("")
    md.append("- A model or URL does not prove a complete user-facing feature.")
    md.append("- The scanner cannot confirm runtime behaviour, permissions, data integrity, UI completeness or successful integrations.")
    md.append("- Dynamic routes, generated code and framework-specific patterns may not be detected.")
    md.append("- Database contents and migrations are not executed or inspected against a live database.")
    md.append("- Secret files such as `.env` are intentionally excluded.")
    md.append("")
    md.append("## 11. Recommended next audit")
    md.append("")
    md.append("For each feature area, manually trace: navigation/menu → frontend page → API/view → service/business logic → model/database → permissions → tests. Then run the relevant workflows in a test environment.")
    md_path.write_text("\n".join(md), encoding="utf-8")

    index_lines = [
        "VELLDOT SOURCE INDEX",
        f"Project: {root}",
        f"Generated: {inventory['generated_at_utc']}",
        "",
        "=== SOURCE FILES ===",
        *files,
        "",
        "=== PYTHON CLASSES ===",
        *[f"{x['file']}:{x['line']} {x['name']}" for x in all_classes],
        "",
        "=== PYTHON FUNCTIONS ===",
        *[f"{x['file']}:{x['line']} {x['name']}" for x in all_functions],
        "",
        "=== DJANGO URL PATTERNS ===",
        *[f"{x['file']} {x['route']} -> {x['target']}" for x in all_routes],
        "",
        "=== FRONTEND ROUTE / NAVIGATION HINTS ===",
        *source_index,
    ]
    index_path.write_text("\n".join(index_lines), encoding="utf-8")

    print("\nSCAN COMPLETE")
    print(f"Project: {root}")
    print(f"Source files scanned: {len(files)}")
    print(f"Python files: {len(python_files)}")
    print(f"Model classes: {len(all_models)}")
    print(f"Detected URL patterns: {len(all_routes)}")
    print("\nGenerated files:")
    print(f"  {md_path}")
    print(f"  {json_path}")
    print(f"  {index_path}")
    print("\nNext: share the Markdown report and JSON inventory for a deeper feature-by-feature assessment.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
