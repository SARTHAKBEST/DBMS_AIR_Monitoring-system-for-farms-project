"""Reads settings from backend/.env (creates it the first time).

.env is a small text file with lines like  NAME=value
It holds your SECRETS (OpenAI key, device key), so it is never uploaded to GitHub.
"""
import os
import secrets
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE / ".env"
EXAMPLE_FILE = HERE / ".env.example"


def _create_env_file():
    text = EXAMPLE_FILE.read_text(encoding="utf-8")
    # Give this laptop its own random device password.
    text = text.replace("DEVICE_KEY=CHANGE_ME", "DEVICE_KEY=" + secrets.token_urlsafe(12))
    ENV_FILE.write_text(text, encoding="utf-8")


def load():
    if not ENV_FILE.exists():
        _create_env_file()
        print("Created backend/.env (first run).")
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip())


load()

PORT = int(os.environ.get("PORT", "8000"))
DEVICE_KEY = os.environ.get("DEVICE_KEY", "")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
# yes = phones/other laptops on the same Wi-Fi may open the dashboard too.
DASHBOARD_ON_LAN = os.environ.get("DASHBOARD_ON_LAN", "no").lower() in ("yes", "true", "1")
DB_PATH = Path(os.environ.get("FARM_DB", HERE / "farm_air.db"))
