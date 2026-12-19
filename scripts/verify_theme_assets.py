"""Verify themed HTML and static assets on a running Velldot instance."""

from __future__ import annotations

import argparse
import html
import os
import re
from http.cookiejar import CookieJar
from urllib.parse import urlencode, urljoin
from urllib.request import HTTPCookieProcessor, Request, build_opener


def fetch(opener, url):
    with opener.open(url, timeout=15) as response:
        if isinstance(url, Request):
            return response.status, response.read().decode("utf-8", "replace")
        return response.status, response.read().decode("utf-8", "replace")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=os.getenv("VELLDOT_VERIFY_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--email")
    parser.add_argument("--password-env")
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    failures: list[str] = []

    login_status, login_html = fetch(opener, base_url + "/login")
    if login_status != 200:
        failures.append(f"/login returned HTTP {login_status}")
    if "/static/css/login.css" not in login_html:
        failures.append("login template did not reference login.css")

    static_links = re.findall(r'(?:href|src)="([^"]*/static/[^"?]+(?:\?[^"]*)?)"', login_html)
    unversioned = [url for url in static_links if "?" not in url]
    if unversioned:
        failures.append("login rendered unversioned static URL(s): " + ", ".join(unversioned))

    css_status, login_css = fetch(opener, urljoin(base_url + "/", "/static/css/login.css"))
    if css_status != 200:
        failures.append(f"login.css returned HTTP {css_status}")
    for token in ("--auth-blue: #126EF5", "--auth-blue-deep: #0759D1"):
        if token not in login_css:
            failures.append(f"login.css missing expected token: {token}")

    layout_status, layout_css = fetch(opener, urljoin(base_url + "/", "/static/css/layout.css"))
    if layout_status != 200:
        failures.append(f"layout.css returned HTTP {layout_status}")
    for token in ("--brand: #126EF5", "#0759D1", 'body[data-theme="dark"]'):
        if token not in layout_css:
            failures.append(f"layout.css missing expected token: {token}")

    dashboard_status = None
    if args.email and args.password_env:
        password = os.getenv(args.password_env)
        if not password:
            failures.append(f"password environment variable {args.password_env} is not set")
        else:
            csrf_match = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', login_html)
            if not csrf_match:
                failures.append("login response did not contain a CSRF token")
            else:
                request = Request(
                    base_url + "/login",
                    data=urlencode({
                        "email": args.email,
                        "password": password,
                        "next": "",
                    }).encode(),
                    headers={
                        "Content-Type": "application/x-www-form-urlencoded",
                        "X-CSRFToken": html.unescape(csrf_match.group(1)),
                        "Referer": base_url + "/login",
                    },
                    method="POST",
                )
                try:
                    dashboard_status, dashboard_html = fetch(opener, request)
                except Exception as exc:
                    failures.append(f"authenticated dashboard check failed: {exc}")
                    dashboard_html = ""
                if "/static/css/layout.css" not in dashboard_html:
                    failures.append("authenticated landing page did not reference layout.css")
                if not any(
                    css in dashboard_html
                    for css in (
                        "/static/css/dashboard.css",
                        "/static/css/module.css",
                    )
                ):
                    failures.append(
                        "authenticated landing page did not reference dashboard.css or module.css"
                    )
    elif args.email or args.password_env:
        failures.append("--email and --password-env must be supplied together")

    if failures:
        print("THEME ASSET VERIFICATION FAILED")
        for failure in failures:
            print(" - " + failure)
        return 1

    print("THEME ASSET VERIFICATION PASSED")
    print(f" - login: HTTP {login_status}")
    print(f" - login.css: HTTP {css_status}")
    print(f" - layout.css: HTTP {layout_status}")
    print(f" - rendered static links: {len(static_links)}")
    if dashboard_status is not None:
        print(f" - dashboard: HTTP {dashboard_status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
