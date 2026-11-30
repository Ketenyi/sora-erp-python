"""End-to-end smoke test for the v2 endpoint agent contract.

Covers the hardware-bound JWT flow, compressed ingestion, token rotation,
policy enforcement, deployment packages, public onboarding and telemetry UI.

The whole run happens inside one transaction that is rolled back at the end.
"""

import base64
import gzip
import hashlib
import importlib.util
import io
import json
import os
import re
import zipfile
from pathlib import Path

import django

from scripts.smoke_guard import require_smoke_context

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
tenant, email, password = require_smoke_context()

from django.core.cache import cache
from django.db import transaction
from django.test import Client as TestClient
from django.utils import timezone

from apps.assets import agent_services
from apps.assets.agent_services import hash_machine_id
from apps.assets.models import (
    Asset,
    AssetAgent,
    AssetAgentEnrollmentToken,
    AssetAgentEvent,
    AssetInventorySnapshot,
    AssetSoftware,
)
from apps.core.tenancy import tenant_context

BASE_DIR = Path(__file__).resolve().parent.parent


def load_agent_module():
    spec = importlib.util.spec_from_file_location(
        "sora_asset_agent_v2", BASE_DIR / "agent" / "sora_asset_agent.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


agent = load_agent_module()


class Rollback(Exception):
    pass


client = TestClient(headers={"host": "localhost"})
guest = TestClient(headers={"host": "localhost"})
cache.clear()
assert client.login(email=email, password=password)
admin_id = int(client.session["_auth_user_id"])
failures = []
ip_seq = [0]


def check(label, condition, detail=""):
    if condition:
        print(f"PASS {label}")
    else:
        failures.append(label)
        print(f"FAIL {label} {detail}")


def html(response):
    return response.content.decode("utf-8", errors="replace")


def next_ip():
    ip_seq[0] += 1
    return f"10.70.{ip_seq[0] // 200}.{ip_seq[0] % 200 + 1}"


def post_json(path, payload, *, raw=None, headers=None, content_type="application/json"):
    if raw is None:
        raw = json.dumps(payload)
    return client.post(
        path,
        data=raw,
        content_type=content_type,
        REMOTE_ADDR=next_ip(),
        **(headers or {}),
    )


def error_code(response):
    try:
        return response.json().get("error", "")
    except (ValueError, AttributeError):
        return ""


def bearer(agent_id, key):
    return f"Bearer {agent_id}:{key}"


def issue(label, *, days=7, uses=1):
    with tenant_context(tenant):
        return agent_services.issue_enrollment_token(
            label=label, expires_days=days, max_uses=uses, created_by=admin_id
        )


def decode_jwt(raw):
    parts = raw.split(".")

    def segment(value):
        return json.loads(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)))

    return segment(parts[0]), segment(parts[1])


def jwt_headers(jwt, machine_id, fingerprint=""):
    headers = {
        "HTTP_AUTHORIZATION": f"Bearer {jwt}",
        "HTTP_X_SORA_MACHINE_ID": machine_id,
        "HTTP_X_SORA_AGENT_VERSION": agent.AGENT_VERSION,
    }
    if fingerprint:
        headers["HTTP_X_SORA_FINGERPRINT"] = fingerprint
    return headers


MACHINE_ID = "smk-v2-machine-0001"
FINGERPRINT = hashlib.sha256(b"smoke-v2-hardware").hexdigest()


def register_payload(token):
    return {
        "bootstrap_token": token,
        "machine_id": MACHINE_ID,
        "hostname": "SMK-V2-LAPTOP",
        "os_family": "windows",
        "os_version": "10.0.26100",
        "os_build": "26100.2314",
        "architecture": "x86_64",
        "cpu_architecture": "x86_64",
        "fingerprint": FINGERPRINT,
        "agent_version": agent.AGENT_VERSION,
        "provisioning_method": "gpo",
        "device_name": "SMK-V2-LAPTOP",
    }


INVENTORY = {
    "collected_at": timezone.now().isoformat(),
    "hostname": "SMK-V2-LAPTOP",
    "os": {
        "family": "windows",
        "name": "Windows 11 Enterprise",
        "version": "10.0.26100",
        "build": "26100.2314",
        "architecture": "x86_64",
        "boot_time": "2026-10-20T08:00:00Z",
    },
    "system": {
        "manufacturer": "Lenovo",
        "model": "ThinkPad X1 Carbon Gen 12",
        "serial_number": "SN-V2-0001",
        "uuid": "smk-v2-uuid",
        "bios_version": "N3WET21W (1.11)",
        "bios_serial": "PF4ABC12",
        "domain": "SORA",
        "logged_in_user": "v2.user",
    },
    "cpu": {
        "model": "Intel Core Ultra 7 155U",
        "architecture": "x86_64",
        "physical_cores": 12,
        "logical_cores": 14,
        "max_clock_mhz": 4800,
    },
    "memory": {"total_mb": 32768, "available_mb": 12000},
    "disks": [
        {
            "device": "C:",
            "mountpoint": "C:\\",
            "filesystem": "NTFS",
            "serial": "NVME-SN-001",
            "model": "Samsung SSD 990 PRO 1TB",
            "disk_type": "nvme",
            "total_gb": 953.87,
            "free_gb": 400,
        },
        {
            "device": "D:",
            "mountpoint": "D:\\",
            "filesystem": "NTFS",
            "serial": "HDD-SN-002",
            "model": "WDC WD20EZBX",
            "disk_type": "hdd",
            "total_gb": 1863,
            "free_gb": 900,
        },
    ],
    "network": [
        {
            "name": "Ethernet",
            "mac": "AA:BB:CC:DD:EE:01",
            "ipv4": ["192.168.10.24"],
            "ipv6": ["fe80::1"],
        },
        {"name": "Wi-Fi", "mac": "aabbccddee02", "ipv4": ["10.10.0.5"], "ipv6": []},
    ],
    "ports": [
        {
            "protocol": "tcp",
            "local_address": "0.0.0.0",
            "port": 445,
            "process": "System",
            "state": "LISTEN",
        },
        {
            "protocol": "udp",
            "local_address": "0.0.0.0",
            "port": 5353,
            "process": "svchost.exe",
            "state": "",
        },
        {
            "protocol": "tcp",
            "local_address": "127.0.0.1",
            "port": 445,
            "process": "System",
            "state": "LISTEN",
        },
        {"port": 0},
        "junk",
    ],
    "security": {
        "antivirus": [
            {
                "name": "Windows Defender",
                "provider": "Microsoft",
                "enabled": True,
                "up_to_date": True,
            }
        ],
        "edr": [{"name": "CrowdStrike Falcon", "status": "running", "version": "7.12"}],
        "firewall": {"name": "Windows Firewall", "enabled": True},
        "disk_encryption": {"enabled": True, "solution": "BitLocker"},
        "secure_boot": True,
    },
    "software": [
        {
            "name": "Microsoft 365 Apps",
            "version": "16.0.17928",
            "publisher": "Microsoft",
            "source": "registry",
        },
        {
            "name": "Google Chrome",
            "version": "130.0.6723",
            "publisher": "Google",
            "source": "registry",
        },
        {
            "name": "7-Zip",
            "version": "24.08",
            "publisher": "Igor Pavlov",
            "source": "registry",
        },
        {
            "name": "Notepad++",
            "version": "8.7",
            "publisher": "Don Ho",
            "source": "registry",
        },
        {
            "name": "Microsoft 365 Apps",
            "version": "16.0.17928",
            "publisher": "Microsoft",
            "source": "registry",
        },
        {"name": " ", "version": "1.0"},
    ],
    "agent": {"version": agent.AGENT_VERSION, "platform": "win32"},
}


try:
    with transaction.atomic():
        with tenant_context(tenant):
            asset = Asset.objects.create(
                asset_code="SMK-V2-001",
                name="V2 Smoke Laptop",
                serial_number="",
                manufacturer="",
                model_name="",
                status="available",
            )

        token_a, raw_a = issue("V2 register token")
        token_b, raw_b = issue("V2 rotation token", uses=2)
        token_c, raw_c = issue("V2 package token", uses=3)

        # ------------------------------------------------------------------
        # Register with a compressed body and inspect the JWT
        # ------------------------------------------------------------------
        body, encoding = agent.encode_payload(register_payload(raw_a))
        check("agent compresses registration bodies", encoding in {"zstd", "gzip"}, encoding)
        response = post_json(
            "/api/assets/agent/register",
            None,
            raw=body,
            headers={"HTTP_CONTENT_ENCODING": encoding},
        )
        data = response.json() if response.status_code == 201 else {}
        agent_id = data.get("agent_id")
        agent_key = data.get("agent_key", "")
        access_token = data.get("access_token", "")
        check("register succeeds with compressed body", response.status_code == 201, response.status_code)
        check("register returns agent id", bool(agent_id))
        check("register returns legacy key", agent_key.startswith("sora_agt_"))
        check("register returns access token", access_token.count(".") == 2)
        policy = data.get("policy") or {}
        check(
            "register returns policy",
            {"heartbeat_seconds", "inventory_minutes", "software_limit"} <= set(policy),
            policy,
        )
        check("register records workspace", (data.get("workspace") or {}).get("slug") == tenant.slug)

        header, claims = decode_jwt(access_token)
        check("jwt header algorithm", header.get("alg") == "HS256" and header.get("typ") == "JWT")
        check("jwt issuer", claims.get("iss") == "sora-erp")
        check("jwt audience", claims.get("aud") == "sora-asset-agent")
        check("jwt subject", claims.get("sub") == str(agent_id))
        check("jwt tenant claim", claims.get("tid") == tenant.id)
        check("jwt machine claim", claims.get("mid") == hash_machine_id(MACHINE_ID))
        check("jwt fingerprint claim", claims.get("fp") == FINGERPRINT.lower())
        check("jwt version claim", claims.get("ver") == 1)
        check("jwt has jti", bool(claims.get("jti")))

        with tenant_context(tenant):
            enrolled = AssetAgent.objects.get(pk=agent_id)
            token_a.refresh_from_db()
            token_b.refresh_from_db()
            token_c.refresh_from_db()
            enrolled_event = AssetAgentEvent.objects.filter(agent=enrolled, kind="enrolled").first()
            check("register stores fingerprint", enrolled.fingerprint == FINGERPRINT.lower())
            check("register stores os build", enrolled.os_build == "26100.2314")
            check("register stores provisioning", enrolled.provisioning_method == "gpo")
            check("register token consumed", token_a.use_count == 1 and token_a.is_exhausted)
            check("register audited", enrolled_event is not None and enrolled_event.ip_address)
            check("register stored hashed key", enrolled.secret_hash != agent_key)

        response = client.post(
            f"/assets/agents/{agent_id}/link", {"asset": asset.id}, follow=True
        )
        check("link agent through UI", response.status_code == 200)

        # ------------------------------------------------------------------
        # Hardware binding and credential variants
        # ------------------------------------------------------------------
        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers={"HTTP_AUTHORIZATION": f"Bearer {access_token}", "HTTP_X_SORA_AGENT_VERSION": agent.AGENT_VERSION},
        )
        check(
            "jwt requires machine header",
            response.status_code == 401 and error_code(response) == "missing_machine_id",
            response.status_code,
        )
        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers=jwt_headers(access_token, "another-machine-9999", FINGERPRINT),
        )
        check(
            "jwt rejects other hardware id",
            response.status_code == 401 and error_code(response) == "hardware_mismatch",
            response.status_code,
        )
        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers=jwt_headers(access_token, MACHINE_ID, "f" * 64),
        )
        check(
            "jwt rejects other fingerprint",
            response.status_code == 401 and error_code(response) == "hardware_mismatch",
            response.status_code,
        )
        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers={
                "HTTP_AUTHORIZATION": f"Bearer {access_token}",
                "HTTP_X_SORA_MACHINE_ID": MACHINE_ID,
            },
        )
        check("jwt accepts request without fingerprint", response.status_code == 200, response.status_code)
        check(
            "heartbeat returns live policy",
            (response.json().get("policy") or {}).get("heartbeat_seconds") == policy["heartbeat_seconds"],
        )

        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers=jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
        )
        check("jwt heartbeat accepted", response.status_code == 200, response.status_code)
        check(
            "heartbeat updates last seen",
            bool(response.json().get("last_seen_at")),
        )

        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers={"HTTP_AUTHORIZATION": bearer(agent_id, agent_key)},
        )
        check("legacy agent key still accepted", response.status_code == 200, response.status_code)

        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers={"HTTP_AUTHORIZATION": bearer(agent_id, "sora_agt_wrong-key")},
        )
        check(
            "legacy agent key is verified",
            response.status_code == 401 and error_code(response) == "invalid_credentials",
            response.status_code,
        )

        # ------------------------------------------------------------------
        # Compression handling on the ingest endpoints
        # ------------------------------------------------------------------
        gzip_body = json.dumps({**INVENTORY, "collected_at": timezone.now().isoformat()}).encode("utf-8")
        response = post_json(
            "/api/assets/agent/inventory",
            None,
            raw=gzip.compress(gzip_body),
            headers={
                **jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
                "HTTP_CONTENT_ENCODING": "gzip",
            },
        )
        data = response.json() if response.status_code == 200 else {}
        check("gzip inventory accepted", response.status_code == 200, response.status_code)
        check("inventory response counts titles", data.get("software_count") == 4, data.get("software_count"))
        check("inventory response returns policy", bool((data.get("policy") or {}).get("heartbeat_seconds")))

        response = post_json(
            "/api/assets/agent/heartbeat",
            None,
            raw=b"this is not a zstd frame",
            headers={
                **jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
                "HTTP_CONTENT_ENCODING": "zstd",
            },
        )
        check(
            "malformed zstd rejected",
            response.status_code == 400 and error_code(response) == "invalid_compression",
            response.status_code,
        )
        response = post_json(
            "/api/assets/agent/heartbeat",
            None,
            raw=b'{"agent_version": "1.1.0"}',
            headers={
                **jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
                "HTTP_CONTENT_ENCODING": "br",
            },
        )
        check(
            "unknown encoding rejected",
            response.status_code == 415 and error_code(response) == "unsupported_encoding",
            response.status_code,
        )
        oversize = json.dumps({"agent_version": "1.1.0", "pad": "x" * 20000}).encode("utf-8")
        response = post_json(
            "/api/assets/agent/heartbeat",
            None,
            raw=gzip.compress(oversize),
            headers={
                **jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
                "HTTP_CONTENT_ENCODING": "gzip",
            },
        )
        check(
            "compressed oversize heartbeat rejected",
            response.status_code == 413 and error_code(response) == "payload_too_large",
            response.status_code,
        )
        response = post_json(
            "/api/assets/agent/heartbeat",
            None,
            raw=json.dumps({"agent_version": "1.1.0", "pad": "y" * 12000}),
            headers=jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
        )
        check(
            "identity oversize heartbeat rejected",
            response.status_code == 413 and error_code(response) == "payload_too_large",
            response.status_code,
        )

        # ------------------------------------------------------------------
        # Telemetry persistence and asset synchronisation
        # ------------------------------------------------------------------
        response = post_json(
            "/api/assets/agent/inventory",
            INVENTORY,
            headers=jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
        )
        data = response.json() if response.status_code == 200 else {}
        check("uncompressed inventory accepted", response.status_code == 200, response.status_code)

        with tenant_context(tenant):
            enrolled.refresh_from_db()
            asset.refresh_from_db()
            snapshot = AssetInventorySnapshot.objects.filter(agent=enrolled).order_by("-id").first()
            software_count = AssetSoftware.objects.filter(agent=enrolled).count()
            inventory_event = AssetAgentEvent.objects.filter(agent=enrolled, kind="inventory").first()
            sync_event = AssetAgentEvent.objects.filter(
                agent=enrolled, kind="linked", detail__icontains="inventory"
            ).first()
        check("inventory updates os build", enrolled.os_build == "26100.2314", enrolled.os_build)
        check("inventory updates cpu architecture", enrolled.cpu_architecture == "x86_64")
        check("inventory updates bios version", (enrolled.hardware.get("system") or {}).get("bios_version") == "N3WET21W (1.11)")
        check("inventory updates bios serial", (enrolled.hardware.get("system") or {}).get("bios_serial") == "PF4ABC12")
        check("inventory updates manufacturer", enrolled.manufacturer == "Lenovo")
        check("inventory updates serial", enrolled.serial_number == "SN-V2-0001")
        check("inventory updates signed-in user", enrolled.logged_in_user == "v2.user")
        check(
            "inventory normalises macs",
            enrolled.mac_addresses == ["AA:BB:CC:DD:EE:01", "AA:BB:CC:DD:EE:02"],
            enrolled.mac_addresses,
        )
        check(
            "inventory stores disk serials",
            enrolled.disk_serials == ["NVME-SN-001", "HDD-SN-002"],
            enrolled.disk_serials,
        )
        check(
            "inventory stores disk type and model",
            [disk.get("disk_type") for disk in enrolled.hardware.get("disks", [])] == ["nvme", "hdd"]
            and enrolled.hardware["disks"][0].get("model") == "Samsung SSD 990 PRO 1TB",
        )
        check("inventory stores three listening ports", len(enrolled.listening_ports) == 3, enrolled.listening_ports)
        check(
            "inventory port fields normalised",
            all(set(row) == {"protocol", "local_address", "port", "process", "state"} for row in enrolled.listening_ports),
        )
        check("inventory stores security posture", (enrolled.security.get("firewall") or {}).get("enabled") is True)
        check("inventory stores secure boot", enrolled.security.get("secure_boot") is True)
        check("inventory stores EDR", (enrolled.security.get("edr") or [{}])[0].get("name") == "CrowdStrike Falcon")
        check("inventory stores disk encryption", (enrolled.security.get("disk_encryption") or {}).get("solution") == "BitLocker")
        check("inventory update audited", inventory_event is not None and "3 listening port(s)" in inventory_event.detail, inventory_event.detail if inventory_event else "")
        check("inventory keeps four software titles", software_count == 4, software_count)
        check("inventory snapshot stored", snapshot is not None)
        check("inventory snapshot checksum", snapshot is not None and len(snapshot.checksum) == 64)
        check("inventory snapshot payload keeps build", (snapshot.payload.get("os") or {}).get("build") == "26100.2314")
        check("inventory snapshot software count", snapshot.software_count == 4)
        check(
            "inventory syncs linked asset",
            asset.serial_number == "SN-V2-0001"
            and asset.manufacturer == "Lenovo"
            and asset.model_name == "ThinkPad X1 Carbon Gen 12",
        )
        check("asset sync audited", sync_event is not None)

        # ------------------------------------------------------------------
        # Token refresh and rotation
        # ------------------------------------------------------------------
        response = post_json(
            "/api/assets/agent/refresh",
            {"agent_version": agent.AGENT_VERSION, "machine_id": MACHINE_ID},
            headers=jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
        )
        refreshed = response.json() if response.status_code == 200 else {}
        check("jwt refresh succeeds", response.status_code == 200, response.status_code)
        check("refresh returns new token", refreshed.get("access_token") and refreshed.get("access_token") != access_token)
        check("refresh returns expiry", bool(refreshed.get("expires_at")))

        response = post_json(
            "/api/assets/agent/refresh",
            {"agent_version": agent.AGENT_VERSION},
            headers={"HTTP_AUTHORIZATION": bearer(agent_id, agent_key)},
        )
        check("legacy key can refresh", response.status_code == 200, response.status_code)

        body_b, encoding_b = agent.encode_payload(register_payload(raw_b))
        response = post_json(
            "/api/assets/agent/register",
            None,
            raw=body_b,
            headers={"HTTP_CONTENT_ENCODING": encoding_b},
        )
        rotated = response.json() if response.status_code == 201 else {}
        rotated_key = rotated.get("agent_key", "")
        rotated_jwt = rotated.get("access_token", "")
        check("re-enrolment succeeds", response.status_code == 201, response.status_code)
        check("re-enrolment keeps agent", rotated.get("agent_id") == agent_id)
        check("re-enrolment rotates key", rotated_key and rotated_key != agent_key)
        check("re-enrolment rotates jwt", rotated_jwt and rotated_jwt != access_token)
        _, rotated_claims = decode_jwt(rotated_jwt)
        check("re-enrolment bumps token version", rotated_claims.get("ver") == 2, rotated_claims.get("ver"))

        with tenant_context(tenant):
            enrolled.refresh_from_db()
            token_b.refresh_from_db()
            check("agent token version stored", enrolled.token_version == 2)
            check("rotation token consumed", token_b.use_count == 1)

        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers=jwt_headers(access_token, MACHINE_ID, FINGERPRINT),
        )
        check(
            "revoked jwt rejected",
            response.status_code == 401 and error_code(response) == "token_revoked",
            response.status_code,
        )
        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers={"HTTP_AUTHORIZATION": bearer(agent_id, agent_key)},
        )
        check(
            "rotated-out legacy key rejected",
            response.status_code == 401 and error_code(response) == "invalid_credentials",
            response.status_code,
        )
        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers=jwt_headers(rotated_jwt, MACHINE_ID, FINGERPRINT),
        )
        check("rotated jwt accepted", response.status_code == 200, response.status_code)

        response = client.post(
            f"/assets/agents/{agent_id}/toggle", {"active": "0"}, follow=True
        )
        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers=jwt_headers(rotated_jwt, MACHINE_ID, FINGERPRINT),
        )
        check(
            "deactivated agent blocked",
            response.status_code == 403 and error_code(response) == "agent_disabled",
            response.status_code,
        )
        client.post(f"/assets/agents/{agent_id}/toggle", {"active": "1"}, follow=True)

        # ------------------------------------------------------------------
        # Deployment packages and public onboarding
        # ------------------------------------------------------------------
        response = client.get(f"/api/assets/agent/package?token={raw_c}&platform=windows")
        check("windows package downloads", response.status_code == 200, response.status_code)
        check("windows package content type", response.get("Content-Type") == "application/zip")
        check("windows package is not cacheable", "no-store" in response.get("Cache-Control", ""))
        archive = zipfile.ZipFile(io.BytesIO(response.content))
        names = set(archive.namelist())
        check(
            "windows package files",
            {"sora_asset_agent.py", "sora-agent.json", "README.txt", "install.ps1", "build_msi.ps1", "sora-agent.wxs"} <= names,
            names,
        )
        config = json.loads(archive.read("sora-agent.json").decode("utf-8"))
        check("windows package embeds token", config.get("enrollment_token") == raw_c)
        check("windows package embeds server", config.get("server_url") == "http://localhost")
        check("windows package embeds agent version", config.get("agent_version") == agent.AGENT_VERSION)
        check("windows package embeds policy", config.get("heartbeat_seconds") == policy["heartbeat_seconds"])
        check("windows package defaults to gpo", config.get("provisioning_method") == "gpo")
        readme = archive.read("README.txt").decode("utf-8")
        check("windows readme documents gpo", "Active Directory GPO" in readme)
        check("windows readme documents msi", "msiexec /i" in readme)
        install_ps1 = archive.read("install.ps1").decode("utf-8")
        check("windows installer registers schedule", "Register-ScheduledTask" in install_ps1)
        check("windows installer locks acls", "icacls" in install_ps1)
        wxs = archive.read("sora-agent.wxs").decode("utf-8")
        check("msi template pinned to agent version", "$(var.Version)" not in wxs and agent.AGENT_VERSION in wxs)

        response = client.get(f"/api/assets/agent/package?token={raw_c}&platform=linux")
        check("linux package downloads", response.status_code == 200, response.status_code)
        archive = zipfile.ZipFile(io.BytesIO(response.content))
        names = set(archive.namelist())
        check("linux package files", {"sora_asset_agent.py", "sora-agent.json", "install.sh", "README.txt"} <= names, names)
        install_sh = archive.read("install.sh").decode("utf-8")
        check("linux installer writes systemd unit", "sora-asset-agent.service" in install_sh)
        check("linux installer hardens service", "ProtectSystem=full" in install_sh)
        check("linux installer applies policy interval", "sora-agent.json" in install_sh)
        config = json.loads(archive.read("sora-agent.json").decode("utf-8"))
        check("linux package provisioning", config.get("provisioning_method") == "linux")

        response = client.get(f"/api/assets/agent/package?token={raw_c}&platform=beos")
        check(
            "package rejects unknown platform",
            response.status_code == 400 and error_code(response) == "invalid_platform",
            response.status_code,
        )
        response = client.get("/api/assets/agent/package?token=sora_enr_nope&platform=windows")
        check(
            "package rejects unknown token",
            response.status_code == 401 and error_code(response) == "invalid_token",
            response.status_code,
        )

        response = client.get(f"/api/assets/agent/bootstrap?token={raw_c}")
        script = html(response)
        check("bootstrap script served", response.status_code == 200, response.status_code)
        check("bootstrap script is shell", response.get("Content-Type", "").startswith("text/x-shellscript"))
        check("bootstrap script embeds token", f"TOKEN='{raw_c}'" in script)
        check("bootstrap script downloads package", "api/assets/agent/package?platform=linux" in script)
        check("bootstrap script runs installer", 'sh "$TMP/pkg/install.sh"' in script)
        check("bootstrap script is not cacheable", "no-store" in response.get("Cache-Control", ""))

        with tenant_context(tenant):
            token_c.refresh_from_db()
        check("downloads do not consume token", token_c.use_count == 0)

        response = guest.get(f"/onboard-device?token={raw_c}")
        body = html(response)
        workspace_name = tenant.brand_name or tenant.company_name
        check("onboarding page renders for guests", response.status_code == 200, response.status_code)
        check("onboarding page names workspace", workspace_name in body, workspace_name)
        check("onboarding page shows policy", "60s" in body and "30 min" in body)
        check("onboarding page offers bootstrap", "/api/assets/agent/bootstrap" in body)
        check("onboarding page offers windows package", "platform=windows" in body)
        check("onboarding page offers linux package", "platform=linux" in body)
        check("onboarding page warns on token handling", "one-time" in body.lower() or "single" in body.lower())
        check("onboarding page is not cacheable", "no-store" in response.get("Cache-Control", ""))

        response = guest.get("/onboard-device?token=sora_enr_not-real")
        check("onboarding rejects invalid token", response.status_code == 200 and "not valid" in html(response).lower())
        response = guest.post("/onboard-device", {"token": raw_c})
        check("onboarding accepts posted token", response.status_code == 200 and "/api/assets/agent/bootstrap" in html(response))
        response = guest.get("/onboard-device")
        check("onboarding renders token form", response.status_code == 200 and "token" in html(response).lower())

        # ------------------------------------------------------------------
        # Workspace agent policy
        # ------------------------------------------------------------------
        response = client.get("/settings/agents")
        body = html(response)
        check("agent settings page loads", response.status_code == 200, response.status_code)
        check("agent settings shows policy", "Heartbeat interval" in body and "Access token lifetime" in body)

        response = client.post(
            "/settings/agents",
            {
                "agent_heartbeat_seconds": "5",
                "agent_inventory_minutes": "20",
                "agent_token_ttl_hours": "12",
                "agent_snapshot_retention": "30",
                "agent_software_limit": "500",
            },
        )
        body = html(response)
        check("invalid policy re-renders", response.status_code == 200)
        check("invalid policy explains error", "Please correct the agent policy" in body)
        with tenant_context(tenant):
            check("invalid policy is not saved", agent_services.agent_policy()["heartbeat_seconds"] == 60)

        response = client.post(
            "/settings/agents",
            {
                "agent_heartbeat_seconds": "45",
                "agent_inventory_minutes": "20",
                "agent_token_ttl_hours": "12",
                "agent_snapshot_retention": "30",
                "agent_software_limit": "5",
            },
        )
        check("valid policy redirects", response.status_code == 302 and response["Location"] == "/settings/agents")
        with tenant_context(tenant):
            saved = agent_services.agent_policy()
        check(
            "policy saved to workspace",
            saved
            == {
                "heartbeat_seconds": 45,
                "inventory_minutes": 20,
                "token_ttl_hours": 12,
                "snapshot_retention": 30,
                "software_limit": 5,
            },
            saved,
        )

        response = post_json(
            "/api/assets/agent/heartbeat",
            {"agent_version": agent.AGENT_VERSION},
            headers=jwt_headers(rotated_jwt, MACHINE_ID, FINGERPRINT),
        )
        check(
            "agents receive updated policy",
            (response.json().get("policy") or {}).get("heartbeat_seconds") == 45,
            response.json().get("policy"),
        )

        limited = dict(INVENTORY)
        limited["software"] = [
            {"name": f"Policy App {index}", "version": "1.0"} for index in range(6)
        ]
        response = post_json(
            "/api/assets/agent/inventory",
            limited,
            headers=jwt_headers(rotated_jwt, MACHINE_ID, FINGERPRINT),
        )
        data = response.json() if response.status_code == 200 else {}
        check("policy limits software intake", data.get("software_count") == 5, data.get("software_count"))
        with tenant_context(tenant):
            check(
                "software rows replaced under policy",
                AssetSoftware.objects.filter(agent=enrolled).count() == 5,
            )

        # ------------------------------------------------------------------
        # Agent detail page telemetry
        # ------------------------------------------------------------------
        response = client.get(f"/assets/agents/{agent_id}")
        body = html(response)
        check("agent detail page loads", response.status_code == 200, response.status_code)
        check("detail shows hostname", "SMK-V2-LAPTOP" in body)
        check("detail shows os build", "build 26100.2314" in body)
        check("detail shows cpu architecture", "x86_64" in body)
        check("detail shows serial", "SN-V2-0001" in body)
        check("detail shows mac address", "AA:BB:CC:DD:EE:01" in body)
        check("detail shows signed-in user", "v2.user" in body)
        check("detail shows security posture", "Security posture" in body and "Windows Defender" in body)
        check("detail shows secure boot", "Secure boot" in body)
        check("detail shows encryption", "BitLocker" in body)
        check("detail shows edr", "CrowdStrike Falcon" in body)
        check("detail shows ports", "Listening ports" in body and "svchost.exe" in body)
        check("detail shows disk serial", "NVME-SN-001" in body)
        check("detail shows snapshot", "Inventory snapshots kept" in body)
        check("detail shows token version", "v2" in body)

        response = client.get(f"/assets/agents/{agent_id}/software/export")
        check("software export downloads", response.status_code == 200, response.status_code)
        check(
            "software export is csv",
            response.get("Content-Type", "").startswith("text/csv"),
            response.get("Content-Type"),
        )

        response = client.get("/assets/agents")
        body = html(response)
        check("agents list loads", response.status_code == 200)
        check("agents list shows endpoint", "SMK-V2-LAPTOP" in body)

        raise Rollback
except Rollback:
    pass

print(f"{len(failures)} failure(s)")
for failure in failures:
    print(f"  - {failure}")
raise SystemExit(1 if failures else 0)
