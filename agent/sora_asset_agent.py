#!/usr/bin/env python3
"""SORA endpoint discovery agent.

Collects hardware, storage, network, port, security and installed-software
telemetry on Windows, Linux and macOS, then reports it to a SORA ERP workspace
over HTTPS using a hardware-bound access token.

Only the Python standard library is required. Typical use::

    python sora_asset_agent.py --config sora-agent.json --daemon

The bootstrap token embedded in the package is exchanged once for a
hardware-bound JWT, stored in a protected state file and refreshed before it
expires. Inventory batches are compressed with Zstandard where available and
fall back to gzip on older Python runtimes.
"""

from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import getpass
import gzip
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

AGENT_VERSION = "1.1.0"
DEFAULT_HEARTBEAT = 60
DEFAULT_INVENTORY = 1800
DEFAULT_INTERVAL = DEFAULT_INVENTORY
MIN_INTERVAL = 30
DEFAULT_SOFTWARE_LIMIT = 2000
MAX_PORTS = 256
USER_AGENT = f"SORA-Inventory-Agent/{AGENT_VERSION}"
WINDOWS = sys.platform.startswith("win")
LINUX = sys.platform.startswith("linux")
MACOS = sys.platform == "darwin"

try:  # Python 3.14 standard library
    from compression import zstd  # type: ignore
except ImportError:  # pragma: no cover - Python < 3.14
    zstd = None


def log(message: str) -> None:
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] {message}", flush=True)


def warn(message: str) -> None:
    print(f"[warning] {message}", file=sys.stderr, flush=True)


class AgentHTTPError(RuntimeError):
    def __init__(self, message: str, status: int = 0, code: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


def run_command(args, timeout: int = 25) -> str:
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if WINDOWS else 0,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if completed.returncode != 0:
        return ""
    return completed.stdout.strip()


def run_powershell(script: str, timeout: int = 30) -> str:
    shell = shutil.which("pwsh") or shutil.which("powershell")
    if not shell:
        return ""
    return run_command(
        [shell, "-NoProfile", "-NonInteractive", "-Command", script], timeout=timeout
    )


def parse_json(text: str):
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


def as_list(value) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [value]
    return []


def iso_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def clean_hostname() -> str:
    try:
        return socket.gethostname()[:200]
    except OSError:
        return platform.node()[:200] or "unknown-host"


def safe_machine_id(raw: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._:-]", "", str(raw or ""))
    if len(value) >= 8:
        return value[:128]
    seed = f"{platform.node()}:{uuid.getnode()}:{platform.platform()}"
    return hashlib.sha256(seed.encode("utf-8", "replace")).hexdigest()


def hardware_fingerprint(machine_id: str, system: dict, cpu: dict) -> str:
    material = "|".join(
        [
            machine_id,
            str(system.get("serial_number") or ""),
            str(system.get("uuid") or ""),
            str(system.get("bios_serial") or ""),
            str(system.get("manufacturer") or ""),
            str(system.get("model") or ""),
            str(cpu.get("model") or ""),
            str(platform.machine()),
        ]
    )
    return hashlib.sha256(f"sora-fingerprint::{material}".encode("utf-8", "replace")).hexdigest()


def normalize_mac(value: str) -> str:
    raw = re.sub(r"[^0-9A-Fa-f]", "", str(value or ""))
    if len(raw) not in {12, 16}:
        return ""
    return ":".join(raw[index : index + 2] for index in range(0, len(raw), 2)).upper()


def _add_port(rows: list, seen: set, protocol: str, address: str, port, process: str = "", state: str = "LISTEN") -> None:
    try:
        number = int(str(port).split("/")[0])
    except (TypeError, ValueError):
        return
    if not 0 < number <= 65535:
        return
    key = (protocol.lower(), str(address or "")[:80], number, str(process or "")[:200])
    if key in seen or len(rows) >= MAX_PORTS:
        return
    seen.add(key)
    rows.append(
        {
            "protocol": protocol.lower(),
            "local_address": str(address or "")[:80],
            "port": number,
            "process": str(process or "")[:200],
            "state": str(state or "")[:20],
        }
    )


def parse_netstat_ports(output: str) -> list:
    rows = []
    seen = set()
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        proto = parts[0].lower()
        if proto not in {"tcp", "tcp6", "udp", "udp6"}:
            continue
        is_udp = proto.startswith("udp")
        if WINDOWS:
            local = parts[1]
            state = parts[-2] if len(parts) >= 4 else "LISTENING"
            process = parts[-1] if parts[-1].isdigit() else ""
        else:
            local = parts[3] if len(parts) > 3 else parts[1]
            state = parts[-2] if len(parts) >= 2 else "LISTEN"
            process = ""
            if "/" in parts[-1]:
                process = parts[-1].split("/", 1)[1]
        if ":" not in local:
            continue
        address, _, port = local.rpartition(":")
        if not is_udp and state.upper() not in {"LISTEN", "LISTENING"}:
            continue
        _add_port(
            rows,
            seen,
            "tcp" if proto.startswith("tcp") else "udp",
            address.strip("[]"),
            port,
            process,
            "UNCONN" if is_udp else "LISTEN",
        )
    return rows


def parse_ss_ports(output: str) -> list:
    rows = []
    seen = set()
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        proto = parts[0].lower()
        if proto not in {"tcp", "udp", "tcp6", "udp6"}:
            continue
        if str(parts[1]).upper() not in {"LISTEN", "UNCONN"}:
            continue
        local = parts[3]
        process = ""
        match = re.search(r'users:\(\("([^"]+)"', line)
        if match:
            process = match.group(1)
        address, _, port = local.rpartition(":")
        _add_port(
            rows,
            seen,
            "tcp" if proto.startswith("tcp") else "udp",
            address.strip("[]"),
            port,
            process,
            str(parts[1]).upper(),
        )
    return rows


def parse_lsof_ports(output: str) -> list:
    rows = []
    seen = set()
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 9 or ":" not in parts[8]:
            continue
        local = parts[8]
        address, _, port = local.rpartition(":")
        node = parts[7].lower()
        protocol = node if node in {"tcp", "udp"} else ("tcp" if "TCP" in line.upper() else "udp")
        _add_port(rows, seen, protocol, address.strip("[]"), port, parts[0], "LISTEN")
    return rows


def _first_content_line(path: str) -> str:
    for line in read_text(path).splitlines():
        value = line.strip()
        if value:
            return value
    return ""


def _clean_serial(value) -> str:
    text = str(value or "").strip().strip('"')
    if text.upper() in {
        "",
        "N/A",
        "NA",
        "NONE",
        "NULL",
        "DEFAULT STRING",
        "TO BE FILLED BY O.E.M.",
        "TO BE FILLED BY OEM",
        "SYSTEM SERIAL NUMBER",
    }:
        return ""
    return text[:120]


_BUS_TYPES = {
    0: "unknown",
    1: "scsi",
    2: "atapi",
    3: "ata",
    4: "1394",
    5: "ssa",
    6: "fibre",
    7: "usb",
    8: "raid",
    9: "iscsi",
    10: "sas",
    11: "sata",
    12: "sd",
    13: "mmc",
    14: "virtual",
    15: "filebackedvirtual",
    16: "spaces",
    17: "nvme",
    18: "scm",
    19: "ublock",
}
_MEDIA_TYPES = {0: "", 3: "hdd", 4: "ssd", 5: "scm"}


def _enum_name(value, mapping: dict) -> str:
    try:
        return mapping.get(int(value), "")
    except (TypeError, ValueError):
        return str(value or "").strip().lower()


def disk_type(bus_type=None, media_type=None) -> str:
    bus = _enum_name(bus_type, _BUS_TYPES)
    media = _enum_name(media_type, _MEDIA_TYPES)
    if "nvme" in bus:
        return "nvme"
    if media in {"ssd", "scm", "hdd"}:
        return media
    for candidate in (media, bus):
        for kind in ("nvme", "ssd", "hdd"):
            if kind in candidate:
                return kind
    return ""


def _efi_secure_boot():
    if not os.path.isdir("/sys/firmware/efi"):
        return None
    try:
        for name in os.listdir("/sys/firmware/efi/efivars"):
            if name.startswith("SecureBoot-"):
                with open(os.path.join("/sys/firmware/efi/efivars", name), "rb") as handle:
                    data = handle.read(8)
                return bool(data[4]) if len(data) >= 5 else None
    except OSError:
        return None
    return None


def _proc_process_names() -> set:
    names = set()
    try:
        entries = os.listdir("/proc")
    except OSError:
        return names
    for entry in entries:
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/comm", "r", encoding="utf-8", errors="replace") as handle:
                name = handle.read(64).strip().lower()
        except OSError:
            continue
        if name:
            names.add(name)
    return names


AV_SIGNATURES = (
    ("clamd", "ClamAV", "Cisco Talos"),
    ("freshclam", "ClamAV", "Cisco Talos"),
    ("sophos", "Sophos Anti-Virus", "Sophos"),
    ("esets", "ESET Server Security", "ESET"),
    ("bdsecd", "Bitdefender Endpoint Security", "Bitdefender"),
    ("kavfs", "Kaspersky Endpoint Security", "Kaspersky"),
    ("masvc", "McAfee Endpoint Security", "McAfee"),
    ("wdavdaemon", "Microsoft Defender Antivirus", "Microsoft"),
)

EDR_SIGNATURES = (
    ("falcon-sensor", "CrowdStrike Falcon"),
    ("crowdstrike", "CrowdStrike Falcon"),
    ("sentinel", "SentinelOne"),
    ("cbdaemon", "VMware Carbon Black"),
    ("cbagent", "VMware Carbon Black"),
    ("carbonblack", "VMware Carbon Black"),
    ("cylance", "BlackBerry CylancePROTECT"),
    ("cyanopro", "BlackBerry CylancePROTECT"),
    ("tanium", "Tanium"),
    ("wazuh", "Wazuh"),
    ("osquery", "osquery"),
    ("mdatp", "Microsoft Defender for Endpoint"),
    ("wdavdaemon", "Microsoft Defender for Endpoint"),
    ("cybereason", "Cybereason"),
    ("huntress", "Huntress"),
    ("elastic-endgame", "Elastic Endgame"),
    ("qualys", "Qualys Cloud Agent"),
    ("rapid7", "Rapid7 Insight Agent"),
)


def security_from_processes(names: set, *, antivirus_up_to_date=None) -> dict:
    antivirus = []
    seen_av = set()
    for token, display, provider in AV_SIGNATURES:
        if display in seen_av:
            continue
        if any(token in name for name in names):
            seen_av.add(display)
            antivirus.append(
                {
                    "name": display,
                    "provider": provider,
                    "enabled": True,
                    "up_to_date": antivirus_up_to_date
                    if display == "ClamAV"
                    else None,
                }
            )
    edr = []
    seen_edr = set()
    for token, display in EDR_SIGNATURES:
        if display in seen_edr:
            continue
        if any(token in name for name in names):
            seen_edr.add(display)
            edr.append({"name": display, "status": "running", "version": ""})
    return {"antivirus": antivirus, "edr": edr}


def clamav_up_to_date() -> bool | None:
    newest = 0.0
    for folder in ("/var/lib/clamav", "/var/lib/clamav-unofficial-sigs"):
        try:
            entries = os.listdir(folder)
        except OSError:
            continue
        for entry in entries:
            if not entry.endswith((".cvd", ".cld", ".hdb", ".ndb")):
                continue
            try:
                newest = max(newest, os.path.getmtime(os.path.join(folder, entry)))
            except OSError:
                continue
    if not newest:
        return None
    return (time.time() - newest) < 7 * 24 * 3600


# ---------------------------------------------------------------------------
# Windows collectors
# ---------------------------------------------------------------------------
def windows_machine_id() -> str:
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography"
        ) as key:
            value, _ = winreg.QueryValueEx(key, "MachineGuid")
            return safe_machine_id(value)
    except Exception:
        return safe_machine_id("")


def windows_os() -> dict:
    name = "Windows"
    version = platform.release()
    build = platform.version()
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion",
        ) as key:
            product, _ = winreg.QueryValueEx(key, "ProductName")
            name = product
            try:
                display, _ = winreg.QueryValueEx(key, "DisplayVersion")
                if display:
                    version = display
            except OSError:
                pass
            try:
                current_build, _ = winreg.QueryValueEx(key, "CurrentBuildNumber")
                try:
                    revision, _ = winreg.QueryValueEx(key, "UBR")
                    build = f"{current_build}.{revision}"
                except OSError:
                    build = str(current_build)
            except OSError:
                pass
    except Exception:
        pass
    return {
        "family": "windows",
        "name": name,
        "version": version,
        "build": build,
        "architecture": platform.machine(),
        "boot_time": "",
    }


def windows_logged_in_user() -> str:
    output = run_command(["quser"], timeout=10)
    for line in output.splitlines()[1:]:
        parts = line.replace(">", " ").split()
        if len(parts) >= 3 and parts[2].isdigit() and parts[0].upper() != "SYSTEM":
            return parts[0][:150]
    owner = run_powershell(
        "$p = Get-CimInstance Win32_Process -Filter \"Name='explorer.exe'\" | "
        "Select-Object -First 1; if ($p) { $o = Invoke-CimMethod -InputObject $p "
        "-MethodName GetOwner; \"$($o.Domain)\\$($o.User)\" }"
    )
    if owner.strip():
        return owner.strip().lstrip("\\")[:150]
    return (os.environ.get("USERNAME", "") or getpass.getuser())[:150]


def windows_system() -> dict:
    system = {
        "manufacturer": "",
        "model": "",
        "serial_number": "",
        "uuid": "",
        "bios_version": "",
        "bios_serial": "",
        "domain": os.environ.get("USERDOMAIN", ""),
        "logged_in_user": "",
    }
    data = parse_json(
        run_powershell(
            "$cs = Get-CimInstance Win32_ComputerSystem; "
            "$bios = Get-CimInstance Win32_BIOS; "
            "$prod = Get-CimInstance Win32_ComputerSystemProduct; "
            "[pscustomobject]@{manufacturer=$cs.Manufacturer; model=$cs.Model; "
            "domain=$cs.Domain; serial=$bios.SerialNumber; uuid=$prod.UUID; "
            "bios_version=$bios.SMBIOSBIOSVersion} | "
            "ConvertTo-Json -Compress"
        )
    )
    if isinstance(data, dict):
        system["manufacturer"] = data.get("manufacturer") or ""
        system["model"] = data.get("model") or ""
        system["serial_number"] = _clean_serial(data.get("serial"))
        system["bios_serial"] = _clean_serial(data.get("serial"))
        system["uuid"] = _clean_serial(data.get("uuid"))
        system["bios_version"] = str(data.get("bios_version") or "")[:120]
        system["domain"] = data.get("domain") or system["domain"]
    system["logged_in_user"] = windows_logged_in_user()
    return system


def windows_cpu() -> dict:
    cpu = {
        "model": platform.processor() or "",
        "architecture": platform.machine(),
        "physical_cores": None,
        "logical_cores": os.cpu_count(),
        "max_clock_mhz": None,
    }
    data = as_list(
        parse_json(
            run_powershell(
                "Get-CimInstance Win32_Processor | Select-Object Name, "
                "NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed | "
                "ConvertTo-Json -Compress"
            )
        )
    )
    if data:
        first = data[0]
        cpu["model"] = first.get("Name") or cpu["model"]
        cpu["physical_cores"] = first.get("NumberOfCores")
        cpu["logical_cores"] = first.get("NumberOfLogicalProcessors") or cpu["logical_cores"]
        cpu["max_clock_mhz"] = first.get("MaxClockSpeed")
    return cpu


def windows_memory() -> dict:
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MEMORYSTATUSEX()
    status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    try:
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return {
            "total_mb": int(status.ullTotalPhys / (1024 * 1024)),
            "available_mb": int(status.ullAvailPhys / (1024 * 1024)),
        }
    except Exception:
        return {"total_mb": None, "available_mb": None}


def windows_disks() -> list:
    disks = []
    data = as_list(
        parse_json(
            run_powershell(
                "Get-CimInstance Win32_LogicalDisk -Filter \"DriveType=3\" | "
                "ForEach-Object { $d = $_; $disk = $null; "
                "try { $disk = Get-Partition -DriveLetter $d.DeviceID.Substring(0,1) "
                "-ErrorAction Stop | Get-Disk -ErrorAction Stop } catch { }; "
                "[pscustomobject]@{DeviceID=$d.DeviceID; VolumeName=$d.VolumeName; "
                "FileSystem=$d.FileSystem; Size=$d.Size; FreeSpace=$d.FreeSpace; "
                "Serial=$disk.SerialNumber; Model=$disk.FriendlyName; "
                "MediaType=$disk.MediaType; BusType=$disk.BusType} } | "
                "ConvertTo-Json -Compress"
            )
        )
    )
    if not data:
        data = as_list(
            parse_json(
                run_powershell(
                    "Get-CimInstance Win32_LogicalDisk -Filter \"DriveType=3\" | "
                    "Select-Object DeviceID, VolumeName, FileSystem, Size, FreeSpace | "
                    "ConvertTo-Json -Compress"
                )
            )
        )
    for row in data:
        try:
            total = int(row.get("Size") or 0)
            free = int(row.get("FreeSpace") or 0)
        except (TypeError, ValueError):
            continue
        if not total:
            continue
        disks.append(
            {
                "device": row.get("DeviceID") or "",
                "mountpoint": row.get("VolumeName") or row.get("DeviceID") or "",
                "filesystem": row.get("FileSystem") or "",
                "serial": _clean_serial(row.get("Serial")),
                "model": str(row.get("Model") or "").strip()[:120],
                "disk_type": disk_type(row.get("BusType"), row.get("MediaType")),
                "total_gb": round(total / (1024**3), 2),
                "free_gb": round(free / (1024**3), 2),
            }
        )
    if disks:
        return disks
    try:
        usage = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        return [
            {
                "device": os.environ.get("SystemDrive", "C:") + "\\",
                "mountpoint": os.environ.get("SystemDrive", "C:") + "\\",
                "filesystem": "",
                "serial": "",
                "model": "",
                "disk_type": "",
                "total_gb": round(usage.total / (1024**3), 2),
                "free_gb": round(usage.free / (1024**3), 2),
            }
        ]
    except OSError:
        return []


def windows_network() -> list:
    data = as_list(
        parse_json(
            run_powershell(
                "Get-CimInstance Win32_NetworkAdapterConfiguration -Filter "
                "\"IPEnabled=True\" | Select-Object Description, MACAddress, IPAddress | "
                "ConvertTo-Json -Compress"
            )
        )
    )
    rows = []
    for item in data:
        addresses = [str(value) for value in item.get("IPAddress") or []]
        rows.append(
            {
                "name": item.get("Description") or "",
                "mac": normalize_mac(item.get("MACAddress") or ""),
                "ipv4": [value for value in addresses if "." in value],
                "ipv6": [value for value in addresses if ":" in value],
            }
        )
    return rows


def windows_ports() -> list:
    rows = []
    seen = set()
    data = as_list(
        parse_json(
            run_powershell(
                "$rows = @(); "
                "Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | "
                "ForEach-Object { $name = ''; "
                "try { $name = (Get-Process -Id $_.OwningProcess -ErrorAction Stop).ProcessName } catch { }; "
                "$rows += [pscustomobject]@{protocol='tcp'; local=\"$($_.LocalAddress)\"; "
                "port=$_.LocalPort; process=$name; state='LISTEN'} }; "
                "Get-NetUDPEndpoint -ErrorAction SilentlyContinue | "
                "ForEach-Object { $name = ''; "
                "try { $name = (Get-Process -Id $_.OwningProcess -ErrorAction Stop).ProcessName } catch { }; "
                "$rows += [pscustomobject]@{protocol='udp'; local=\"$($_.LocalAddress)\"; "
                "port=$_.LocalPort; process=$name; state='UNCONN'} }; "
                "$rows | ConvertTo-Json -Compress"
            )
        )
    )
    for row in data:
        _add_port(
            rows,
            seen,
            str(row.get("protocol") or "tcp").lower(),
            str(row.get("local") or ""),
            row.get("port"),
            str(row.get("process") or ""),
            str(row.get("state") or "LISTEN"),
        )
    if rows:
        return rows
    output = run_command(["netstat", "-ano", "-p", "tcp"])
    rows = parse_netstat_ports(output)
    udp = parse_netstat_ports(run_command(["netstat", "-ano", "-p", "udp"]))
    seen = {(row["protocol"], row["local_address"], row["port"], row["process"]) for row in rows}
    for row in udp:
        key = (row["protocol"], row["local_address"], row["port"], row["process"])
        if key not in seen and len(rows) < MAX_PORTS:
            rows.append(row)
    return rows


def windows_secure_boot():
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SYSTEM\CurrentControlSet\Control\SecureBoot\State",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "UEFISecureBootEnabled")
            return bool(value)
    except OSError:
        return None


def windows_security() -> dict:
    data = parse_json(
        run_powershell(
            "$av = @(); "
            "try { $av = @(Get-CimInstance -Namespace root/SecurityCenter2 "
            "-ClassName AntiVirusProduct -ErrorAction Stop | "
            "Select-Object displayName, productState) } catch { }; "
            "$fw = @(); "
            "try { $fw = @(Get-NetFirewallProfile -ErrorAction Stop | "
            "Select-Object Name, Enabled) } catch { }; "
            "$bl = @(); "
            "try { $bl = @(Get-CimInstance -Namespace "
            "root/cimv2/security/microsoftvolumeencryption -ClassName "
            "Win32_EncryptableVolume -ErrorAction Stop | "
            "Select-Object DriveLetter, ProtectionStatus) } catch { }; "
            "$sb = ''; "
            "try { $sb = [string](Confirm-SecureBootUEFI -ErrorAction Stop) } catch { }; "
            "[pscustomobject]@{av=@($av); firewall=@($fw); bitlocker=@($bl); "
            "secure_boot=\"$sb\"} | ConvertTo-Json -Compress -Depth 5",
            timeout=45,
        )
    )
    data = data if isinstance(data, dict) else {}
    antivirus = []
    edr = []
    for row in as_list(data.get("av")):
        name = str(row.get("displayName") or "").strip()
        if not name:
            continue
        try:
            state = int(row.get("productState"))
        except (TypeError, ValueError):
            state = 0
        antivirus.append(
            {
                "name": name[:200],
                "provider": "Microsoft" if "defender" in name.lower() else "",
                "enabled": bool((state >> 12) & 0x1),
                "up_to_date": bool((state >> 4) & 0x1),
            }
        )
        lowered = name.lower()
        if "defender for endpoint" in lowered:
            edr.append({"name": name[:200], "status": "running", "version": ""})
    profiles = as_list(data.get("firewall"))
    states = []
    for row in profiles:
        value = row.get("Enabled")
        if isinstance(value, bool):
            states.append(value)
        elif str(value).lower() in {"true", "1"}:
            states.append(True)
        elif str(value).lower() in {"false", "0"}:
            states.append(False)
    if states:
        firewall = {"name": "Windows Defender Firewall", "enabled": all(states)}
    else:
        output = run_command(
            ["netsh", "advfirewall", "show", "allprofiles", "state"], timeout=20
        )
        found = re.findall(r"State\s+(ON|OFF)", output, re.IGNORECASE)
        firewall = {
            "name": "Windows Defender Firewall",
            "enabled": bool(found) and all(value.upper() == "ON" for value in found),
        }
    bitlocker = as_list(data.get("bitlocker"))
    encrypted = any(str(row.get("ProtectionStatus")).strip() in {"1", "2"} for row in bitlocker)
    secure_boot_raw = str(data.get("secure_boot") or "").strip().lower()
    if secure_boot_raw in {"true", "false"}:
        secure_boot = secure_boot_raw == "true"
    else:
        secure_boot = windows_secure_boot()
    return {
        "antivirus": antivirus,
        "edr": edr,
        "firewall": firewall,
        "disk_encryption": {
            "enabled": encrypted if bitlocker else None,
            "solution": "BitLocker" if bitlocker else "",
        },
        "secure_boot": secure_boot,
    }


def windows_software(limit: int) -> list:
    import winreg

    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_64KEY),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", winreg.KEY_WOW64_32KEY),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", 0),
    ]
    rows = []
    seen = set()
    for hive, path, flag in roots:
        try:
            root = winreg.OpenKey(hive, path, 0, winreg.KEY_READ | flag)
        except OSError:
            continue
        with root:
            index = 0
            while len(rows) < limit:
                try:
                    name = winreg.EnumKey(root, index)
                except OSError:
                    break
                index += 1
                try:
                    with winreg.OpenKey(root, name) as entry:
                        display_name, _ = winreg.QueryValueEx(entry, "DisplayName")
                        if not display_name:
                            continue
                        try:
                            system_component, _ = winreg.QueryValueEx(entry, "SystemComponent")
                            if int(system_component) == 1:
                                continue
                        except (OSError, TypeError, ValueError):
                            pass
                        try:
                            version, _ = winreg.QueryValueEx(entry, "DisplayVersion")
                        except OSError:
                            version = ""
                        try:
                            publisher, _ = winreg.QueryValueEx(entry, "Publisher")
                        except OSError:
                            publisher = ""
                        try:
                            installed, _ = winreg.QueryValueEx(entry, "InstallDate")
                            installed_on = (
                                f"{installed[:4]}-{installed[4:6]}-{installed[6:8]}"
                                if installed and len(str(installed)) == 8
                                else ""
                            )
                        except OSError:
                            installed_on = ""
                except OSError:
                    continue
                key = (str(display_name).casefold(), str(version or "").casefold())
                if key in seen:
                    continue
                seen.add(key)
                rows.append(
                    {
                        "name": str(display_name)[:255],
                        "version": str(version or "")[:120],
                        "publisher": str(publisher or "")[:200],
                        "installed_on": installed_on,
                        "source": "registry",
                    }
                )
    return rows


# ---------------------------------------------------------------------------
# Linux collectors
# ---------------------------------------------------------------------------
def read_text(path: str, limit: int = 200_000) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read(limit)
    except OSError:
        return ""


def linux_machine_id() -> str:
    for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        value = read_text(path).strip()
        if value:
            return safe_machine_id(value)
    return safe_machine_id("")


def linux_os() -> dict:
    data = {}
    for line in read_text("/etc/os-release").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            data[key] = value.strip().strip('"')
    name = data.get("PRETTY_NAME") or data.get("NAME") or platform.system()
    version = data.get("VERSION_ID") or platform.release()
    boot_time = ""
    uptime_raw = read_text("/proc/uptime").split()
    if uptime_raw:
        try:
            boot = dt.datetime.now(dt.timezone.utc) - dt.timedelta(seconds=float(uptime_raw[0]))
            boot_time = boot.isoformat()
        except (ValueError, IndexError):
            pass
    return {
        "family": "linux",
        "name": name[:200],
        "version": version[:120],
        "build": platform.release()[:120],
        "architecture": platform.machine(),
        "boot_time": boot_time,
    }


def linux_logged_in_user() -> str:
    users = []
    for line in run_command(["who"], timeout=10).splitlines():
        parts = line.split()
        if parts:
            users.append(parts[0][:150])
    for user in users:
        if user != "root":
            return user
    if users:
        return users[0]
    return (
        os.environ.get("SUDO_USER")
        or os.environ.get("LOGNAME")
        or os.environ.get("USER", "")
    )[:150]


def linux_system() -> dict:
    def dmi(name: str) -> str:
        return read_text(f"/sys/class/dmi/id/{name}").strip()

    return {
        "manufacturer": dmi("sys_vendor"),
        "model": dmi("product_name"),
        "serial_number": _clean_serial(dmi("product_serial")),
        "uuid": _clean_serial(dmi("product_uuid")),
        "bios_version": dmi("bios_version")[:120],
        "bios_serial": _clean_serial(dmi("board_serial") or dmi("chassis_serial")),
        "domain": socket.getfqdn().split(".", 1)[1] if "." in socket.getfqdn() else "",
        "logged_in_user": linux_logged_in_user(),
    }


def linux_cpu() -> dict:
    model = ""
    physical_ids = set()
    cores = set()
    logical = 0
    for line in read_text("/proc/cpuinfo").splitlines():
        if ":" not in line:
            continue
        key, value = [part.strip() for part in line.split(":", 1)]
        if key == "model name" and not model:
            model = value
        elif key == "physical id":
            physical_ids.add(value)
        elif key == "core id":
            cores.add(value)
        elif key == "processor":
            logical += 1
    physical = len(physical_ids) * len(cores) if physical_ids and cores else None
    return {
        "model": model[:200],
        "architecture": platform.machine(),
        "physical_cores": physical,
        "logical_cores": logical or os.cpu_count(),
        "max_clock_mhz": None,
    }


def linux_memory() -> dict:
    values = {}
    for line in read_text("/proc/meminfo").splitlines():
        if ":" in line:
            key, raw = line.split(":", 1)
            values[key] = raw.strip()
    def kb(key: str) -> int | None:
        try:
            return int(values.get(key, "0").split()[0])
        except (IndexError, ValueError):
            return None

    total = kb("MemTotal")
    available = kb("MemAvailable")
    return {
        "total_mb": int(total / 1024) if total else None,
        "available_mb": int(available / 1024) if available else None,
    }


def linux_disks() -> list:
    data = parse_json(
        run_command(
            [
                "lsblk",
                "-J",
                "-b",
                "-o",
                "NAME,MOUNTPOINT,FSTYPE,SIZE,TYPE,ROTA,TRAN,MODEL,SERIAL",
            ]
        )
    )
    rows = []

    def device_type(item: dict, parent: dict | None) -> str:
        source = item if item.get("type") == "disk" else (parent or item)
        transport = str(source.get("tran") or "").lower()
        if transport == "nvme":
            return "nvme"
        rota = source.get("rota")
        if rota in (False, 0, "0", "false"):
            return "ssd"
        if rota in (True, 1, "1", "true"):
            return "hdd"
        return transport

    def walk(devices, parent=None):
        for item in devices or []:
            current = item if item.get("type") == "disk" else parent
            mount = item.get("mountpoint")
            if mount:
                try:
                    total = int(item.get("size") or 0)
                    usage = shutil.disk_usage(mount)
                    source = current or item
                    rows.append(
                        {
                            "device": item.get("name") or "",
                            "mountpoint": mount,
                            "filesystem": item.get("fstype") or "",
                            "serial": _clean_serial(source.get("serial")),
                            "model": str(source.get("model") or "").strip()[:120],
                            "disk_type": device_type(item, parent),
                            "total_gb": round((total or usage.total) / (1024**3), 2),
                            "free_gb": round(usage.free / (1024**3), 2),
                        }
                    )
                except (OSError, TypeError, ValueError):
                    pass
            walk(item.get("children") or [], current)

    if isinstance(data, dict):
        walk(data.get("blockdevices"))
    if rows:
        return rows
    output = run_command(["df", "-kP"])
    for line in output.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 6 or not parts[5].startswith("/"):
            continue
        try:
            total = int(parts[1]) * 1024
            free = int(parts[3]) * 1024
        except ValueError:
            continue
        rows.append(
            {
                "device": parts[0],
                "mountpoint": parts[5],
                "filesystem": parts[0],
                "serial": "",
                "model": "",
                "disk_type": "",
                "total_gb": round(total / (1024**3), 2),
                "free_gb": round(free / (1024**3), 2),
            }
        )
    return rows


def linux_network() -> list:
    data = parse_json(run_command(["ip", "-j", "addr", "show"]))
    rows = []
    if isinstance(data, list):
        for item in data:
            addresses = item.get("addr_info") or []
            ipv4 = [entry.get("local") for entry in addresses if entry.get("family") == "inet"]
            ipv6 = [entry.get("local") for entry in addresses if entry.get("family") == "inet6"]
            rows.append(
                {
                    "name": item.get("ifname") or "",
                    "mac": item.get("address") or "",
                    "ipv4": [value for value in ipv4 if value],
                    "ipv6": [value for value in ipv6 if value],
                }
            )
    if rows:
        return rows
    try:
        host = socket.gethostname()
        addresses = socket.getaddrinfo(host, None)
        ipv4 = sorted({item[4][0] for item in addresses if ":" not in item[4][0]})
        ipv6 = sorted({item[4][0] for item in addresses if ":" in item[4][0]})
        return [{"name": host, "mac": "", "ipv4": ipv4, "ipv6": ipv6}]
    except OSError:
        return []


def linux_ports() -> list:
    if shutil.which("ss"):
        rows = parse_ss_ports(run_command(["ss", "-H", "-tulpn"], timeout=20))
        if rows:
            return rows
    if shutil.which("netstat"):
        rows = parse_netstat_ports(run_command(["netstat", "-tulpn"], timeout=20))
        if rows:
            return rows
    if shutil.which("lsof"):
        rows = parse_lsof_ports(
            run_command(
                ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-iUDP"], timeout=25
            )
        )
        if rows:
            return rows
    return []


def linux_firewall() -> dict:
    if shutil.which("systemctl"):
        for unit, name in (
            ("firewalld", "firewalld"),
            ("ufw", "ufw"),
            ("nftables", "nftables"),
        ):
            if run_command(["systemctl", "is-active", unit], timeout=10) == "active":
                return {"name": name, "enabled": True}
    if shutil.which("ufw"):
        status = run_command(["ufw", "status"], timeout=15)
        if "status: active" in status.lower():
            return {"name": "ufw", "enabled": True}
    if shutil.which("nft"):
        rules = run_command(["nft", "list", "ruleset"], timeout=15)
        if rules.strip():
            return {"name": "nftables", "enabled": True}
    if shutil.which("iptables"):
        rules = run_command(["iptables", "-S", "INPUT"], timeout=15)
        if any(line.startswith("-A ") for line in rules.splitlines()):
            return {"name": "iptables", "enabled": True}
    return {"name": "", "enabled": False}


def linux_disk_encryption() -> dict:
    data = parse_json(
        run_command(["lsblk", "-J", "-o", "NAME,TYPE,FSTYPE"], timeout=20)
    )
    found = False

    def walk(devices):
        nonlocal found
        for item in devices or []:
            if str(item.get("fstype") or "").lower() == "crypto_luks":
                found = True
            walk(item.get("children"))

    if isinstance(data, dict):
        walk(data.get("blockdevices"))
    return {"enabled": found, "solution": "LUKS" if found else ""}


def linux_security() -> dict:
    names = _proc_process_names()
    security = security_from_processes(
        names, antivirus_up_to_date=clamav_up_to_date()
    )
    security["firewall"] = linux_firewall()
    security["disk_encryption"] = linux_disk_encryption()
    security["secure_boot"] = _efi_secure_boot()
    return security


def linux_software(limit: int) -> list:
    rows = []
    seen = set()
    if shutil.which("dpkg-query"):
        output = run_command(
            [
                "dpkg-query",
                "-W",
                "-f",
                "${Package}\t${Version}\t${Maintainer}\n",
            ],
            timeout=60,
        )
        for line in output.splitlines():
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            name, version = parts[0], parts[1]
            key = (name.casefold(), version.casefold())
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "name": name[:255],
                    "version": version[:120],
                    "publisher": (parts[2] if len(parts) > 2 else "")[:200],
                    "installed_on": "",
                    "source": "dpkg",
                }
            )
            if len(rows) >= limit:
                return rows
    if shutil.which("rpm"):
        output = run_command(
            [
                "rpm",
                "-qa",
                "--qf",
                "%{NAME}\t%{VERSION}-%{RELEASE}\t%{VENDOR}\n",
            ],
            timeout=60,
        )
        for line in output.splitlines():
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            key = (parts[0].casefold(), parts[1].casefold())
            if key in seen:
                continue
            seen.add(key)
            rows.append(
                {
                    "name": parts[0][:255],
                    "version": parts[1][:120],
                    "publisher": (parts[2] if len(parts) > 2 else "")[:200],
                    "installed_on": "",
                    "source": "rpm",
                }
            )
            if len(rows) >= limit:
                return rows
    if not rows and shutil.which("pacman"):
        output = run_command(["pacman", "-Q"], timeout=60)
        for line in output.splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            rows.append(
                {
                    "name": parts[0][:255],
                    "version": parts[1][:120],
                    "publisher": "",
                    "installed_on": "",
                    "source": "pacman",
                }
            )
            if len(rows) >= limit:
                break
    return rows


# ---------------------------------------------------------------------------
# macOS collectors
# ---------------------------------------------------------------------------
def macos_machine_id() -> str:
    output = run_command(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"])
    match = re.search(r'"IOPlatformUUID"\s*=\s*"([^"]+)"', output)
    return safe_machine_id(match.group(1) if match else "")


def macos_os() -> dict:
    version = platform.mac_ver()[0] or platform.release()
    build = run_command(["sw_vers", "-buildVersion"], timeout=10)
    return {
        "family": "macos",
        "name": f"macOS {version}",
        "version": version,
        "build": build,
        "architecture": platform.machine(),
        "boot_time": "",
    }


def macos_logged_in_user() -> str:
    user = run_command(["stat", "-f", "%Su", "/dev/console"], timeout=10).strip()
    if user and user not in {"root", "loginwindow", "_mbsetupuser"}:
        return user[:150]
    for line in run_command(["who"], timeout=10).splitlines():
        parts = line.split()
        if parts and parts[0] not in {"root", "_mbsetupuser"}:
            return parts[0][:150]
    return getpass.getuser()[:150]


def macos_system() -> dict:
    model = run_command(["sysctl", "-n", "hw.model"])
    output = run_command(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"])
    serial = re.search(r'"IOPlatformSerialNumber"\s*=\s*"([^"]+)"', output)
    return {
        "manufacturer": "Apple Inc.",
        "model": model,
        "serial_number": _clean_serial(serial.group(1) if serial else ""),
        "uuid": "",
        "bios_version": "",
        "bios_serial": "",
        "domain": "",
        "logged_in_user": macos_logged_in_user(),
    }


def macos_cpu() -> dict:
    model = run_command(["sysctl", "-n", "machdep.cpu.brand_string"])
    return {
        "model": model,
        "architecture": platform.machine(),
        "physical_cores": None,
        "logical_cores": os.cpu_count(),
        "max_clock_mhz": None,
    }


def macos_memory() -> dict:
    raw = run_command(["sysctl", "-n", "hw.memsize"])
    try:
        total = int(raw) / (1024 * 1024)
    except (TypeError, ValueError):
        total = None
    return {"total_mb": int(total) if total else None, "available_mb": None}


def macos_disks() -> list:
    import plistlib

    info = {}
    try:
        completed = subprocess.run(
            ["diskutil", "info", "-plist", "/"],
            capture_output=True,
            timeout=20,
            errors="replace",
        )
        if completed.returncode == 0:
            info = plistlib.loads(completed.stdout) or {}
    except (OSError, subprocess.SubprocessError, ValueError, plistlib.InvalidFileException):
        info = {}
    try:
        usage = shutil.disk_usage("/")
    except OSError:
        return []
    bus = str(info.get("BusProtocol") or "")
    solid = info.get("SolidState")
    if "nvme" in bus.lower():
        kind = "nvme"
    elif solid is True:
        kind = "ssd"
    elif solid is False:
        kind = "hdd"
    else:
        kind = ""
    return [
        {
            "device": str(info.get("DeviceIdentifier") or "disk1"),
            "mountpoint": "/",
            "filesystem": str(info.get("FilesystemType") or "APFS"),
            "serial": _clean_serial(
                info.get("SerialNumber") or info.get("IOKitSerial") or ""
            ),
            "model": str(info.get("MediaName") or "")[:120],
            "disk_type": kind,
            "total_gb": round(usage.total / (1024**3), 2),
            "free_gb": round(usage.free / (1024**3), 2),
        }
    ]


def macos_network() -> list:
    rows = []
    current = None
    for line in run_command(["ifconfig", "-a"], timeout=20).splitlines():
        if line and not line[0].isspace():
            current = {
                "name": line.split(":", 1)[0],
                "mac": "",
                "ipv4": [],
                "ipv6": [],
            }
            rows.append(current)
            continue
        if current is None:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        if parts[0] == "ether":
            current["mac"] = normalize_mac(parts[1])
        elif parts[0] == "inet" and not parts[1].startswith("127."):
            current["ipv4"].append(parts[1])
        elif parts[0] == "inet6":
            address = parts[1].split("%", 1)[0]
            if address and address != "::1":
                current["ipv6"].append(address)
    rows = [
        row
        for row in rows
        if row["mac"] or row["ipv4"] or row["ipv6"]
    ]
    if rows:
        return rows
    try:
        host = socket.gethostname()
        addresses = socket.getaddrinfo(host, None)
        ipv4 = sorted({item[4][0] for item in addresses if ":" not in item[4][0]})
        ipv6 = sorted({item[4][0] for item in addresses if ":" in item[4][0]})
        return [{"name": "primary", "mac": "", "ipv4": ipv4, "ipv6": ipv6}]
    except OSError:
        return []


def macos_ports() -> list:
    if shutil.which("lsof"):
        return parse_lsof_ports(
            run_command(
                ["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-iUDP"], timeout=30
            )
        )
    return []


def macos_security() -> dict:
    names = set()
    for line in run_command(["ps", "-axo", "comm="], timeout=20).splitlines():
        value = os.path.basename(line.strip()).lower()
        if value:
            names.add(value)
    security = security_from_processes(
        names,
        antivirus_up_to_date=clamav_up_to_date() if shutil.which("clamscan") else None,
    )
    state = run_command(
        ["/usr/libexec/ApplicationFirewall/socketfilterfw", "--getglobalstate"],
        timeout=15,
    )
    security["firewall"] = {
        "name": "macOS Application Firewall",
        "enabled": "enabled" in state.lower() if state else None,
    }
    filevault = run_command(["fdesetup", "status"], timeout=20).lower()
    if "filevault is on" in filevault:
        encryption = {"enabled": True, "solution": "FileVault"}
    elif "filevault is off" in filevault:
        encryption = {"enabled": False, "solution": ""}
    else:
        encryption = {"enabled": None, "solution": ""}
    security["disk_encryption"] = encryption
    security["secure_boot"] = None
    return security


def macos_software(limit: int) -> list:
    import plistlib

    rows = []
    for folder in ("/Applications", "/Applications/Utilities"):
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for name in names:
            if not name.endswith(".app") or len(rows) >= limit:
                continue
            info_path = os.path.join(folder, name, "Contents", "Info.plist")
            version = ""
            identifier = ""
            try:
                with open(info_path, "rb") as handle:
                    info = plistlib.load(handle)
                version = str(
                    info.get("CFBundleShortVersionString")
                    or info.get("CFBundleVersion")
                    or ""
                )
                identifier = str(info.get("CFBundleIdentifier") or "")
            except (OSError, ValueError, plistlib.InvalidFileException):
                pass
            rows.append(
                {
                    "name": name[:-4][:255],
                    "version": version[:120],
                    "publisher": identifier[:200],
                    "installed_on": "",
                    "source": "applications",
                }
            )
    return rows


# ---------------------------------------------------------------------------
# Inventory assembly
# ---------------------------------------------------------------------------
def collect_inventory(software_limit: int = DEFAULT_SOFTWARE_LIMIT) -> dict:
    software_limit = max(0, min(int(software_limit), 5000))
    if WINDOWS:
        machine_id = windows_machine_id()
        os_info = windows_os()
        system = windows_system()
        cpu = windows_cpu()
        memory = windows_memory()
        disks = windows_disks()
        network = windows_network()
        ports = windows_ports()
        security = windows_security()
        software = windows_software(software_limit) if software_limit else []
    elif LINUX:
        machine_id = linux_machine_id()
        os_info = linux_os()
        system = linux_system()
        cpu = linux_cpu()
        memory = linux_memory()
        disks = linux_disks()
        network = linux_network()
        ports = linux_ports()
        security = linux_security()
        software = linux_software(software_limit) if software_limit else []
    elif MACOS:
        machine_id = macos_machine_id()
        os_info = macos_os()
        system = macos_system()
        cpu = macos_cpu()
        memory = macos_memory()
        disks = macos_disks()
        network = macos_network()
        ports = macos_ports()
        security = macos_security()
        software = macos_software(software_limit) if software_limit else []
    else:
        machine_id = safe_machine_id("")
        os_info = {
            "family": "other",
            "name": platform.platform(),
            "version": platform.release(),
            "build": platform.version(),
            "architecture": platform.machine(),
            "boot_time": "",
        }
        system = {
            "manufacturer": "",
            "model": "",
            "serial_number": "",
            "uuid": "",
            "bios_version": "",
            "bios_serial": "",
            "domain": "",
            "logged_in_user": getpass.getuser(),
        }
        cpu = {
            "model": platform.processor(),
            "architecture": platform.machine(),
            "physical_cores": None,
            "logical_cores": os.cpu_count(),
            "max_clock_mhz": None,
        }
        memory = {"total_mb": None, "available_mb": None}
        disks = []
        network = []
        ports = []
        security = {}
        software = []

    return {
        "collected_at": iso_now(),
        "machine_id": machine_id,
        "hostname": clean_hostname(),
        "fingerprint": hardware_fingerprint(machine_id, system, cpu),
        "os": os_info,
        "system": system,
        "cpu": cpu,
        "memory": memory,
        "disks": disks,
        "network": network,
        "ports": ports,
        "security": security,
        "software": software,
        "agent": {"version": AGENT_VERSION, "platform": sys.platform},
    }


# ---------------------------------------------------------------------------
# HTTP and state
# ---------------------------------------------------------------------------
def encode_payload(payload: dict) -> tuple[bytes, str]:
    raw = json.dumps(payload, separators=(",", ":"), default=str).encode("utf-8")
    if zstd is not None:
        try:
            return zstd.compress(raw), "zstd"
        except Exception:
            pass
    return gzip.compress(raw, compresslevel=6), "gzip"


def http_json(
    url: str,
    payload: dict,
    *,
    headers: dict | None = None,
    insecure: bool = False,
    timeout: int = 30,
    compress: bool = True,
) -> dict:
    if compress:
        data, encoding = encode_payload(payload)
    else:
        data, encoding = json.dumps(payload).encode("utf-8"), ""
    request_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    if encoding:
        request_headers["Content-Encoding"] = encoding
    request_headers.update(headers or {})
    request = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers=request_headers,
    )
    context = ssl._create_unverified_context() if insecure else None
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            body = response.read().decode("utf-8", "replace")
            status = response.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        details = parse_json(body) or {}
        raise AgentHTTPError(
            details.get("message") or f"Server returned HTTP {exc.code}.",
            status=exc.code,
            code=details.get("error") or "",
        ) from exc
    except urllib.error.URLError as exc:
        raise AgentHTTPError(f"Cannot reach {url}: {exc.reason}") from exc
    except OSError as exc:
        raise AgentHTTPError(f"Network error: {exc}") from exc
    parsed = parse_json(body)
    if status >= 400 or not isinstance(parsed, dict):
        raise AgentHTTPError(
            f"Unexpected server response (HTTP {status}).", status=status
        )
    if not parsed.get("ok"):
        raise AgentHTTPError(
            parsed.get("message") or "The server rejected the report.",
            status=status,
            code=parsed.get("error") or "",
        )
    return parsed


def default_state_path() -> str:
    home = os.path.expanduser("~")
    if WINDOWS:
        program_data = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        return os.path.join(program_data, "SORA", "agent.json")
    if MACOS:
        return "/Library/Application Support/SORA/agent.json"
    return "/etc/sora-agent/agent.json"


def default_config_path() -> str:
    if WINDOWS:
        program_data = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        return os.path.join(program_data, "SORA", "Agent", "sora-agent.json")
    if MACOS:
        return "/Library/Application Support/SORA/sora-agent.json"
    return "/etc/sora-agent.json"


def load_json_file(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_state(path: str) -> dict:
    return load_json_file(path)


def save_state(path: str, state: dict) -> None:
    directory = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(directory, exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(state, handle, indent=2)
    if not WINDOWS:
        os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def persist_state(path: str, state: dict) -> str:
    try:
        save_state(path, state)
        return path
    except PermissionError:
        fallback = os.path.join(os.path.expanduser("~"), ".sora-agent", "agent.json")
        warn(f"Cannot write {path}; using {fallback} instead.")
        save_state(fallback, state)
        return fallback


def warn_if_insecure(path: str) -> None:
    if WINDOWS or not path:
        return
    try:
        if os.stat(path).st_mode & 0o077:
            warn(
                f"Restrict {path} to the service account (chmod 600); "
                "it holds agent credentials."
            )
    except OSError:
        pass


def clear_config_secret(path: str) -> None:
    if not path or not os.path.isfile(path):
        return
    config = load_json_file(path)
    if not config.get("enrollment_token"):
        return
    config.pop("enrollment_token", None)
    temporary = path + ".tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump(config, handle, indent=2)
        if not WINDOWS:
            os.chmod(temporary, 0o600)
        os.replace(temporary, path)
        log("Bootstrap token removed from the local configuration.")
    except OSError:
        warn(
            "Could not clear the bootstrap token from the configuration; "
            "revoke it in the ERP once the rollout is complete."
        )


def normalize_server(url: str) -> str:
    value = (url or "").strip().rstrip("/")
    if not re.match(r"^https?://", value):
        warn("Server URL should start with http:// or https://; assuming https://.")
        value = "https://" + value
    if value.startswith("http://") and "localhost" not in value and "127.0.0.1" not in value:
        warn("Plain HTTP is not encrypted. Use HTTPS in production.")
    return value


def parse_timestamp(value):
    try:
        text = str(value or "").strip().replace("Z", "+00:00")
        if not text:
            return None
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed


def token_is_fresh(state: dict, skew: int = 600) -> bool:
    expires = parse_timestamp(state.get("token_expires_at"))
    return bool(
        state.get("access_token")
        and expires
        and expires > dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=skew)
    )


def auth_headers(state: dict, *, use_jwt: bool = True) -> dict:
    headers = {
        "X-SORA-Machine-Id": str(state.get("machine_id") or ""),
        "X-SORA-Agent-Version": AGENT_VERSION,
    }
    if use_jwt and state.get("access_token"):
        headers["Authorization"] = f"Bearer {state['access_token']}"
    elif state.get("agent_key"):
        headers["Authorization"] = f"Bearer {state.get('agent_id')}:{state['agent_key']}"
    else:
        raise AgentHTTPError(
            "Agent credentials are missing; re-enrol this endpoint.",
            status=401,
            code="missing_credentials",
        )
    if state.get("fingerprint"):
        headers["X-SORA-Fingerprint"] = str(state["fingerprint"])
    return headers


def apply_policy(state: dict, policy) -> None:
    if not isinstance(policy, dict):
        return
    merged = dict(state.get("policy") or {})
    for key in (
        "heartbeat_seconds",
        "inventory_minutes",
        "software_limit",
        "snapshot_retention",
    ):
        if policy.get(key) is not None:
            merged[key] = policy[key]
    state["policy"] = merged


def default_provisioning() -> str:
    if WINDOWS:
        return "gpo"
    if MACOS:
        return "macos"
    return "linux"


def register(
    server: str, bootstrap_token: str, config: dict, *, insecure: bool, timeout: int
) -> tuple[dict, dict]:
    payload = collect_inventory(0)
    provisioning = str(config.get("provisioning_method") or default_provisioning()).lower()
    body = {
        "bootstrap_token": bootstrap_token,
        "machine_id": payload["machine_id"],
        "hostname": payload["hostname"],
        "os_family": payload["os"]["family"],
        "os_version": payload["os"].get("version", ""),
        "os_build": payload["os"].get("build", ""),
        "architecture": payload["os"].get("architecture", ""),
        "cpu_architecture": payload["cpu"].get("architecture", ""),
        "fingerprint": payload["fingerprint"],
        "agent_version": AGENT_VERSION,
        "provisioning_method": provisioning,
        "device_name": payload["hostname"],
    }
    response = http_json(
        f"{server}/api/assets/agent/register",
        body,
        insecure=insecure,
        timeout=timeout,
    )
    if (
        not response.get("agent_id")
        or not response.get("agent_key")
        or not response.get("access_token")
    ):
        raise AgentHTTPError("The server did not return complete agent credentials.")
    return response, payload


def refresh_access_token(
    server: str, state: dict, *, insecure: bool, timeout: int
) -> None:
    use_jwt = token_is_fresh(state, skew=0)
    response = http_json(
        f"{server}/api/assets/agent/refresh",
        {"agent_version": AGENT_VERSION, "machine_id": state.get("machine_id") or ""},
        headers=auth_headers(state, use_jwt=use_jwt),
        insecure=insecure,
        timeout=timeout,
    )
    token = response.get("access_token")
    if not token:
        raise AgentHTTPError("The server did not return a refreshed access token.")
    state["access_token"] = token
    state["token_expires_at"] = response.get("expires_at") or ""
    if response.get("agent_id"):
        state["agent_id"] = response["agent_id"]
    apply_policy(state, response.get("policy"))


def ensure_access_token(
    server: str, state: dict, *, insecure: bool, timeout: int
) -> None:
    if token_is_fresh(state, skew=600):
        return
    try:
        refresh_access_token(
            server, state, insecure=insecure, timeout=timeout
        )
    except AgentHTTPError as exc:
        if exc.status not in {401, 403} and token_is_fresh(state, skew=30):
            warn(f"Token refresh failed; continuing with the current token. {exc}")
            return
        raise


def send_inventory(
    server: str,
    state: dict,
    *,
    insecure: bool,
    timeout: int,
    software_limit: int,
    payload: dict | None = None,
) -> dict:
    ensure_access_token(server, state, insecure=insecure, timeout=timeout)
    payload = payload or collect_inventory(software_limit)
    payload["machine_id"] = state.get("machine_id") or payload["machine_id"]
    response = http_json(
        f"{server}/api/assets/agent/inventory",
        payload,
        headers=auth_headers(state),
        insecure=insecure,
        timeout=timeout,
    )
    apply_policy(state, response.get("policy"))
    log(
        f"Reported inventory: {response.get('software_count', len(payload['software']))} "
        f"application(s), {len(payload['disks'])} volume(s), "
        f"{len(payload.get('ports') or [])} listening port(s)."
    )
    return response


def send_heartbeat(
    server: str, state: dict, *, insecure: bool, timeout: int
) -> dict:
    ensure_access_token(server, state, insecure=insecure, timeout=timeout)
    response = http_json(
        f"{server}/api/assets/agent/heartbeat",
        {"agent_version": AGENT_VERSION, "machine_id": state.get("machine_id") or ""},
        headers=auth_headers(state),
        insecure=insecure,
        timeout=timeout,
    )
    apply_policy(state, response.get("policy"))
    return response


def heartbeat_seconds(state: dict, config: dict) -> int:
    policy = state.get("policy") or {}
    raw = policy.get("heartbeat_seconds") or config.get("heartbeat_seconds")
    try:
        value = int(raw or DEFAULT_HEARTBEAT)
    except (TypeError, ValueError):
        value = DEFAULT_HEARTBEAT
    return max(15, value)


def inventory_seconds(state: dict, config: dict, override: int | None = None) -> int:
    if override:
        return max(MIN_INTERVAL, int(override))
    policy = state.get("policy") or {}
    raw = policy.get("inventory_minutes") or config.get("inventory_minutes")
    try:
        minutes = int(raw or DEFAULT_INVENTORY // 60)
    except (TypeError, ValueError):
        minutes = DEFAULT_INVENTORY // 60
    return max(60, minutes * 60)


def resolved_software_limit(
    state: dict, config: dict, override: int | None = None
) -> int:
    if override is not None:
        return max(0, min(int(override), 5000))
    policy = state.get("policy") or {}
    raw = policy.get("software_limit")
    if raw is None:
        raw = config.get("software_limit", DEFAULT_SOFTWARE_LIMIT)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = DEFAULT_SOFTWARE_LIMIT
    return max(0, min(value, 5000))


def run(args) -> int:
    config_path = os.path.expanduser(args.config or default_config_path())
    config = load_json_file(config_path) if os.path.isfile(config_path) else {}
    if os.path.isfile(config_path):
        warn_if_insecure(config_path)
    if args.heartbeat:
        config["heartbeat_seconds"] = args.heartbeat
    if args.inventory_minutes:
        config["inventory_minutes"] = args.inventory_minutes
    software_override = args.software_limit

    if args.print_payload:
        print(
            json.dumps(
                collect_inventory(resolved_software_limit({}, config, software_override)),
                indent=2,
                default=str,
            )
        )
        return 0

    state_path = str(
        args.state or config.get("state_path") or default_state_path()
    )
    if not os.path.isabs(state_path):
        state_path = os.path.join(
            os.path.dirname(os.path.abspath(config_path)), state_path
        )
    state_path = os.path.expanduser(state_path)
    state = load_state(state_path)

    server = normalize_server(
        args.server
        or state.get("server")
        or config.get("server_url")
        or config.get("server")
        or ""
    )
    token = (args.enroll_token or "").strip() or str(
        config.get("enrollment_token") or ""
    ).strip()

    if not server:
        warn("A server URL is required: pass --server or set server_url in the config.")
        return 2

    insecure = bool(args.insecure)
    timeout = int(args.timeout)

    if token:
        try:
            response, payload = register(
                server, token, config, insecure=insecure, timeout=timeout
            )
        except AgentHTTPError as exc:
            warn(str(exc))
            return 3 if exc.status in {401, 403} else 1
        state.update(
            {
                "server": server,
                "machine_id": payload["machine_id"],
                "fingerprint": payload["fingerprint"],
                "enrolled_at": iso_now(),
                "workspace": response.get("workspace") or {},
                "policy": {},
                "agent_id": response["agent_id"],
                "agent_key": response["agent_key"],
                "access_token": response["access_token"],
                "token_expires_at": response.get("expires_at") or "",
            }
        )
        apply_policy(state, response.get("policy"))
        state_path = persist_state(state_path, state)
        clear_config_secret(config_path)
        log(
            f"Registered {payload['hostname']} with "
            f"{response.get('workspace', {}).get('name') or 'the workspace'}."
        )
        log(f"Credentials stored in {state_path}.")
    elif not state.get("agent_key"):
        warn(
            "No agent credentials found. Deploy a package or pass --enroll-token "
            "on the first run."
        )
        return 2
    else:
        state["server"] = server
        if not state.get("machine_id"):
            payload = collect_inventory(0)
            state["machine_id"] = payload["machine_id"]
            state.setdefault("fingerprint", payload["fingerprint"])
        state_path = persist_state(state_path, state)
        log(f"Using agent credentials from {state_path}.")

    if args.once:
        try:
            send_inventory(
                server,
                state,
                insecure=insecure,
                timeout=timeout,
                software_limit=resolved_software_limit(
                    state, config, software_override
                ),
            )
        except AgentHTTPError as exc:
            warn(str(exc))
            return 3 if exc.status in {401, 403} else 1
        return 0

    log(
        f"Heartbeat every {heartbeat_seconds(state, config)}s, inventory every "
        f"{inventory_seconds(state, config, args.interval)}s. Press Ctrl+C to stop."
    )
    last_heartbeat = 0.0
    last_inventory = 0.0
    failures = 0
    while True:
        try:
            now = time.monotonic()
            hb_interval = heartbeat_seconds(state, config)
            inv_interval = inventory_seconds(state, config, args.interval)
            if now - last_inventory >= inv_interval:
                try:
                    send_inventory(
                        server,
                        state,
                        insecure=insecure,
                        timeout=timeout,
                        software_limit=resolved_software_limit(
                            state, config, software_override
                        ),
                    )
                    last_inventory = time.monotonic()
                    last_heartbeat = last_inventory
                    failures = 0
                except AgentHTTPError as exc:
                    warn(str(exc))
                    if exc.status in {401, 403}:
                        warn(
                            "Agent credentials were rejected. Re-enrol this endpoint "
                            "with a new token."
                        )
                        return 3
                    failures += 1
                    last_inventory = (
                        time.monotonic() - inv_interval + min(300, 30 * failures)
                    )
            elif now - last_heartbeat >= hb_interval:
                try:
                    send_heartbeat(
                        server, state, insecure=insecure, timeout=timeout
                    )
                    last_heartbeat = time.monotonic()
                except AgentHTTPError as exc:
                    warn(str(exc))
                    if exc.status in {401, 403}:
                        warn(
                            "Agent credentials were rejected. Re-enrol this endpoint "
                            "with a new token."
                        )
                        return 3
                    last_heartbeat = time.monotonic() - hb_interval + 30
            remaining = min(
                hb_interval - (time.monotonic() - last_heartbeat),
                inv_interval - (time.monotonic() - last_inventory),
            )
            time.sleep(max(1, min(30, remaining)))
        except KeyboardInterrupt:
            return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="SORA ERP endpoint inventory agent (Windows, Linux, macOS)."
    )
    parser.add_argument(
        "--config",
        help="Path to the deployment configuration (sora-agent.json)",
    )
    parser.add_argument("--server", help="ERP base URL, e.g. https://erp.example.com")
    parser.add_argument(
        "--enroll-token",
        help="One-time enrolment token from Assets › Endpoint Agents › Enrolment Tokens",
    )
    parser.add_argument("--state", help="Path to the credential state file")
    parser.add_argument(
        "--daemon",
        action="store_true",
        help="Run continuously (the default unless --once or --print-payload is used)",
    )
    parser.add_argument(
        "--heartbeat",
        type=int,
        default=None,
        help="Override the heartbeat interval in seconds",
    )
    parser.add_argument(
        "--inventory-minutes",
        type=int,
        default=None,
        help="Override the inventory interval in minutes",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Override the inventory interval in seconds",
    )
    parser.add_argument("--once", action="store_true", help="Send one report and exit")
    parser.add_argument("--insecure", action="store_true", help="Skip TLS certificate verification (testing only)")
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds")
    parser.add_argument(
        "--software-limit",
        type=int,
        default=None,
        help="Maximum number of installed applications to report (default: workspace policy)",
    )
    parser.add_argument(
        "--print-payload",
        action="store_true",
        help="Print the collected inventory JSON without contacting the server",
    )
    parser.add_argument("--version", action="version", version=f"SORA inventory agent {AGENT_VERSION}")
    return parser


def main(argv=None) -> int:
    try:
        if WINDOWS:
            try:
                ctypes.windll.kernel32.SetConsoleTitleW("SORA Inventory Agent")
            except Exception:
                pass
        args = build_parser().parse_args(argv)
        return run(args)
    except KeyboardInterrupt:
        return 0
    except AgentHTTPError as exc:
        warn(str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
