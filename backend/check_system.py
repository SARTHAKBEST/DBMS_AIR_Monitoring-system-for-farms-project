"""Checks this PC for everything the project needs and writes check_report.txt (send it if something fails).

    python check_system.py            (0_CHECK_MY_PC.bat runs this)
Nothing secret is written to the report: keys are only checked, never printed.
"""
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "check_report.txt"
lines, problems = [], []


def say(text=""):
    lines.append(text)
    print(text, flush=True)


def ok(name, detail=""):
    say(f"  OK       {name}" + (f"  ({detail})" if detail else ""))


def bad(name, fix):
    say(f"  PROBLEM  {name}")
    say(f"           FIX: {fix}")
    problems.append(f"{name} -> {fix}")


def info(name, detail):
    say(f"  INFO     {name}: {detail}")


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=20, shell=isinstance(cmd, str)).stdout.strip()
    except Exception as exc:  # noqa: BLE001 - report anything
        return f"(could not run: {exc})"


def main():
    say("FARM AIR MONITOR - PC CHECK")
    say("=" * 60)
    say(f"Windows/OS : {platform.platform()}")
    say(f"Folder     : {ROOT}")
    say("")

    say("[1] Python")
    if sys.version_info >= (3, 10):
        ok("Python version", sys.version.split()[0])
    else:
        bad(f"Python {sys.version.split()[0]} is too old", "install Python 3.10+ from python.org (tick 'Add python.exe to PATH')")

    say("[2] Project files")
    for rel in ("backend/server.py", "backend/schema.sql", "frontend/package.json", "firmware/farm_air_monitor/farm_air_monitor.ino"):
        if (ROOT / rel).exists():
            ok(rel)
        else:
            bad(f"{rel} missing", "extract the WHOLE zip (right-click the zip -> Extract All) and run the .bat from the extracted folder")
    if len(str(ROOT)) > 150:
        bad("folder path is very long", "move the project to a short folder like C:\\FarmAir")
    if any(c in str(ROOT) for c in "()&!%^"):
        info("folder name", "contains special characters ( ) & ! % ^ - if a .bat fails, rename the folder to C:\\FarmAir")
    if "OneDrive" in str(ROOT):
        info("folder", "is inside OneDrive - works, but C:\\FarmAir is safer")

    say("[3] Node.js / dashboard build")
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    if npm:
        ok("npm found", run([npm, "--version"]) if os.name != "nt" else run(f'"{npm}" --version'))
    else:
        info("npm", "not found - only needed for 1_SETUP_FIRST_TIME.bat (install Node.js LTS from nodejs.org)")
    if (ROOT / "frontend/dist/index.html").exists():
        ok("dashboard is built (frontend/dist)")
    else:
        bad("dashboard is not built yet", "double-click 1_SETUP_FIRST_TIME.bat (needs Node.js + internet)")

    say("[3b] USB mode (ESP32 on the USB cable)")
    try:
        import serial  # noqa: F401
        from serial.tools import list_ports
        ok("pyserial installed")
        ports = [f"{p.device} - {p.description}" for p in list_ports.comports()]
        if ports:
            for p in ports:
                info("USB/COM port", p)
        else:
            info("USB/COM ports", "none found - plug in the ESP32 (data USB cable); install the CP210x or CH340 driver if needed")
    except ImportError:
        bad("pyserial not installed (needed for USB mode)", "run 1_SETUP_FIRST_TIME.bat or:  py -m pip install pyserial")

    say("[4] Settings (backend/.env)")
    sys.path.insert(0, str(ROOT / "backend"))
    try:
        import config
        ok("backend/.env readable")
        if len(config.DEVICE_KEY) >= 8:
            ok("DEVICE_KEY set", f"{len(config.DEVICE_KEY)} characters")
        else:
            bad("DEVICE_KEY missing", "run 1_SETUP_FIRST_TIME.bat")
        if config.OPENAI_API_KEY:
            ok("OpenAI key looks valid", "starts with sk-")
        else:
            info("OpenAI key", "not set or not an sk- key -> chatbot uses offline ready-made queries")
        for w in config.WARNINGS:
            info("settings warning", w)
    except Exception as exc:  # noqa: BLE001
        bad(f"could not read settings: {exc}", "run 1_SETUP_FIRST_TIME.bat")
        config = None

    say("[5] Database")
    try:
        import database
        database.init_db()
        total = database.rows("SELECT COUNT(*) AS n FROM readings")[0]["n"]
        real = database.rows("SELECT COUNT(*) AS n FROM readings WHERE device_id NOT LIKE 'DEMO-%' AND device_id NOT LIKE 'SAMPLE-%'")[0]["n"]
        ok("database works", f"{total} readings stored, {real} from real ESP32s")
    except Exception as exc:  # noqa: BLE001
        bad(f"database error: {exc}", "close other copies of the project, then run 1_SETUP_FIRST_TIME.bat")

    say("[6] Server and network")
    port = getattr(config, "PORT", 8000) if config else 8000
    running = False
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=2) as r:
            running = json.load(r).get("ok", False)
    except Exception:  # noqa: BLE001
        pass
    if running:
        ok(f"dashboard server is running on port {port}")
    else:
        try:
            s = socket.socket()
            s.bind(("0.0.0.0", port))
            s.close()
            info("dashboard server", f"not running now (port {port} is free) - start it with 2_START_PROJECT.bat")
        except OSError:
            bad(f"port {port} is used by another program", "close that program or set PORT=8080 in backend/.env")
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            u.bind(("0.0.0.0", 47800))
            u.close()
            ok("UDP 47800 free (ESP32 auto-discovery)")
        except OSError:
            bad("UDP port 47800 is busy", "another copy of the project may be running - close it")
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ip = s.getsockname()[0]
        ok("laptop Wi-Fi address", ip)
    except OSError:
        bad("no network address", "connect the laptop to Wi-Fi / phone hotspot")

    if os.name == "nt":
        say("[7] Windows Firewall + network type")
        rules = run('netsh advfirewall firewall show rule name="Farm Air Monitor dashboard (TCP 8000)"')
        if "Farm Air Monitor" in rules:
            ok("firewall rule TCP 8000")
        else:
            bad("firewall rule for the ESP32 is missing", "double-click 8_ALLOW_FIREWALL.bat and click Yes")
        rules = run('netsh advfirewall firewall show rule name="Farm Air Monitor ESP32 discovery (UDP 47800)"')
        if "Farm Air Monitor" in rules:
            ok("firewall rule UDP 47800")
        else:
            bad("firewall rule for ESP32 discovery is missing", "double-click 8_ALLOW_FIREWALL.bat and click Yes")
        profile = run('powershell -NoProfile -Command "(Get-NetConnectionProfile | Select-Object -ExpandProperty NetworkCategory) -join \',\'"')
        info("Wi-Fi network type", profile or "unknown")

    if config and config.OPENAI_API_KEY:
        say("[8] OpenAI")
        try:
            import ai
            result = ai.check()
            (ok if result.startswith("OK") else info)("OpenAI", result[:220])
        except Exception as exc:  # noqa: BLE001
            info("OpenAI", f"check failed: {exc}")

    err = ROOT / "backend" / "error_log.txt"
    if err.exists():
        say("[9] Last server errors (backend/error_log.txt)")
        for line in err.read_text(encoding="utf-8", errors="replace").splitlines()[-25:]:
            say("    " + line)

    say("")
    say("=" * 60)
    if problems:
        say(f"RESULT: {len(problems)} problem(s) found:")
        for p in problems:
            say("  - " + p)
    else:
        say("RESULT: everything looks OK.")
    say(f"Report saved to: {REPORT}")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
