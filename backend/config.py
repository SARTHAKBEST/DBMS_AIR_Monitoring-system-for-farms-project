"""Reads settings from backend/.env (creates it the first time) and checks them.

.env is a small text file with lines like  NAME=value
It holds your SECRETS (OpenAI key, device key), so it is never uploaded to GitHub.
"""
import os
import re
import secrets
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE / ".env"
EXAMPLE_FILE = HERE / ".env.example"
WARNINGS = []          # problems found in .env, printed by server.py at start-up

_PLACEHOLDER = re.compile(r"(?i)change_me|paste|your_|_value|example|<|>")


def _read_env():
    # utf-8-sig: also works when Windows Notepad saved the file with a hidden "BOM" mark
    values = {}
    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1].strip()            # OPENAI_API_KEY="sk-..." -> sk-...
        values[name.strip().upper()] = value
    return values


def _set_env_line(name, value):
    """Replace (or add) NAME=value inside backend/.env."""
    lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    for i, line in enumerate(lines):
        if line.strip().upper().startswith(name + "="):
            lines[i] = f"{name}={value}"
            break
    else:
        lines.append(f"{name}={value}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def load():
    if not ENV_FILE.exists():
        ENV_FILE.write_text(EXAMPLE_FILE.read_text(encoding="utf-8"), encoding="utf-8")
        print("Created backend/.env (first run).")
    values = _read_env()

    # Device password: create a real random one if missing or still a placeholder
    device_key = values.get("DEVICE_KEY", "")
    if not device_key or _PLACEHOLDER.search(device_key) or len(device_key) < 8:
        device_key = secrets.token_urlsafe(12)
        _set_env_line("DEVICE_KEY", device_key)
        values["DEVICE_KEY"] = device_key

    # Keys from the OLD ChatGPT project are not used here
    for old in ("ESP_API_KEY", "SENSOR_API_KEY"):
        if old in values:
            WARNINGS.append(f"{old} in .env is from the old project and is NOT used. The ESP32 uses DEVICE_KEY instead.")

    # OpenAI key must look like a real key (starts with sk-), otherwise use offline mode
    key = values.get("OPENAI_API_KEY", "")
    if key and (not key.startswith("sk-") or _PLACEHOLDER.search(key) or " " in key or len(key) < 20):
        WARNINGS.append("OPENAI_API_KEY in backend/.env does not look like an OpenAI key (it must start with sk-). "
                        "The chatbot will use OFFLINE ready-made queries until you paste the real key.")
        values["OPENAI_API_KEY"] = ""

    for name, value in values.items():
        os.environ.setdefault(name, value)


load()

PORT = int(os.environ.get("PORT", "8000") or 8000)
DEVICE_KEY = os.environ.get("DEVICE_KEY", "")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "") or "gpt-4.1-mini"
OPENAI_BASE_URL = (os.environ.get("OPENAI_BASE_URL", "") or "https://api.openai.com/v1").rstrip("/")
# yes = phones/other laptops on the same Wi-Fi may open the dashboard too.
DASHBOARD_ON_LAN = os.environ.get("DASHBOARD_ON_LAN", "no").lower() in ("yes", "true", "1")
DB_PATH = Path(os.environ.get("FARM_DB", HERE / "farm_air.db"))
