"""Farm Air Monitor - backend web server (Python standard library only, no pip install needed).

Run:   python server.py        (Windows: py server.py)

It does 3 jobs:
  1. Receives readings from the ESP32      POST /api/readings   (needs the DEVICE_KEY)
  2. Gives data to the React dashboard     GET  /api/dashboard, /api/readings, ...
  3. Talks to OpenAI for the AI assistant  POST /api/ask, /api/advice
"""
import hmac
import json
import math
import mimetypes
import re
import socket
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from urllib.parse import parse_qs, urlsplit

import ai
import config
import database

DIST = config.HERE.parent / "frontend" / "dist"   # React build output (npm run build)
LANGUAGES = {"English", "Hindi", "Marathi"}
DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


# ---------------------------------------------------------------- checking ESP32 data
def _number(payload, name, low, high, whole=False):
    value = payload.get(name)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a number or null")
    if whole and value != int(value):
        raise ValueError(f"{name} must be a whole number")
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}")
    return int(value) if whole else round(float(value), 1)


def validate_reading(p):
    device_id = p.get("device_id")
    if not isinstance(device_id, str) or not DEVICE_ID_RE.match(device_id):
        raise ValueError("device_id: use 1-40 letters, numbers, - or _")
    location = p.get("location") or "Farm"
    if not isinstance(location, str) or not location.strip() or len(location) > 60 or not location.isprintable():
        raise ValueError("location: 1-60 normal characters")
    area_type = p.get("area_type") or "farm"
    if area_type not in database.AREA_TYPES:
        raise ValueError("area_type must be one of: " + ", ".join(database.AREA_TYPES))
    return {
        "device_id": device_id,
        "location": location.strip(),
        "area_type": area_type,
        "temperature_c": _number(p, "temperature_c", -40, 80),
        "humidity_pct": _number(p, "humidity_pct", 0, 100),
        "co_raw": _number(p, "co_raw", 0, 4095, whole=True),
        "gas_raw": _number(p, "gas_raw", 0, 4095, whole=True),
    }


# ---------------------------------------------------------------- the web server
class Handler(BaseHTTPRequestHandler):
    server_version = "FarmAir/1.0"

    def log_message(self, fmt, *args):          # keep the terminal quiet except for ESP32 posts
        pass

    def send_json(self, status, data, compact=False):
        body = json.dumps(data, default=str, separators=(",", ":") if compact else None).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Send Content-Type: application/json")
        size = int(self.headers.get("Content-Length") or 0)
        if not 0 < size <= 20000:
            raise ValueError("Body is empty or too big")
        data = json.loads(self.rfile.read(size))
        if not isinstance(data, dict):
            raise ValueError("Send a JSON object")
        return data

    def dashboard_allowed(self):
        """Dashboard + AI are only for this laptop (unless DASHBOARD_ON_LAN=yes)."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
        client = ip_address(self.client_address[0])
        if config.DASHBOARD_ON_LAN:
            try:
                ip_address(host)
                host_ok = True
            except ValueError:
                host_ok = host == "localhost"
            return host_ok and client.is_private      # private = home/farm Wi-Fi addresses (and this laptop)
        return client.is_loopback and host in ("localhost", "127.0.0.1", "::1")

    def handle_any(self):
        try:
            self.route()
        except (ValueError, json.JSONDecodeError) as exc:
            self.send_json(400, {"error": str(exc)})
        except ai.AIUnavailable as exc:
            self.send_json(503, {"error": str(exc)})
        except sqlite3.Error as exc:
            self.send_json(500, {"error": "Database problem: " + str(exc)})

    do_GET = do_POST = handle_any

    def route(self):
        url = urlsplit(self.path)
        path, query = url.path, {k: v[0] for k, v in parse_qs(url.query).items()}

        # ---- 1. ESP32 sends a reading (works from any device on the Wi-Fi, but needs the key)
        if path == "/api/readings" and self.command == "POST":
            key = self.headers.get("X-Device-Key", "")
            if not config.DEVICE_KEY or not hmac.compare_digest(key.encode(), config.DEVICE_KEY.encode()):
                return self.send_json(401, {"error": "Wrong DEVICE_KEY"}, compact=True)
            reading = validate_reading(self.read_json())
            saved = database.save_reading(reading)
            alerts = database.farm_alerts(saved)
            print(f"[{saved['recorded_at']}] {saved['device_id']}: T={saved['temperature_c']}°C H={saved['humidity_pct']}% "
                  f"CO={saved['co_raw']} GAS={saved['gas_raw']} -> {saved['status']}", flush=True)
            # Short answer so the ESP32 can switch its LEDs / buzzer
            return self.send_json(201, {"ok": True, "status": saved["status"], "air_score": saved["air_score"],
                                        "alerts": len(alerts)}, compact=True)

        # ---- everything else is the dashboard
        if not self.dashboard_allowed():
            return self.send_json(403, {"error": "Dashboard is only available on this laptop (http://localhost:%d)." % config.PORT})

        if self.command == "GET":
            if path == "/api/health":
                return self.send_json(200, {"ok": True, "ai_enabled": bool(config.OPENAI_API_KEY)})
            if path == "/api/dashboard":
                return self.send_json(200, database.dashboard(query.get("device_id")))
            if path == "/api/readings":
                limit = max(1, min(int(query.get("limit", 50)), 500))
                return self.send_json(200, database.rows(
                    """SELECT date(recorded_at) AS date, time(recorded_at) AS time, reading_id, device_id,
                              temperature_c, humidity_pct, co_raw, gas_raw, co_level_pct, gas_level_pct,
                              air_score AS aqi_estimate, status
                       FROM readings ORDER BY recorded_at DESC, reading_id DESC LIMIT ?""", (limit,)))
            if path == "/api/quick":
                return self.send_json(200, [{"id": k, "label": v[0]} for k, v in database.QUICK_QUESTIONS.items()])
            if path == "/api/ai-log":
                return self.send_json(200, database.rows(
                    """SELECT date(asked_at) AS date, time(asked_at) AS time, query_id, question, attempt,
                              generated_sql, outcome, detail FROM ai_query_log ORDER BY query_id DESC LIMIT 50"""))
            if not path.startswith("/api/"):
                return self.serve_frontend(path)

        if self.command == "POST":
            body = self.read_json()
            if path == "/api/quick":
                if body.get("id") not in database.QUICK_QUESTIONS:
                    raise ValueError("Unknown quick question")
                label, sql = database.QUICK_QUESTIONS[body["id"]]
                return self.send_json(200, {"question": label, "sql": sql,
                                            "result": database.with_date_time(database.run_safe_select(sql))})
            if path == "/api/ask":
                question = body.get("question")
                if not isinstance(question, str) or not 3 <= len(question.strip()) <= 500:
                    raise ValueError("Type a question (3-500 characters)")
                history = body.get("history") or []
                if not isinstance(history, list) or len(history) > 6:
                    raise ValueError("history must be a list of at most 6 earlier questions")
                clean = []
                for h in history:
                    if not isinstance(h, dict) or not isinstance(h.get("question"), str):
                        raise ValueError("Bad history item")
                    clean.append({"question": h["question"][:500], "sql": str(h.get("sql") or "")[:3000]})
                return self.send_json(200, ai.ask(question.strip(), clean))
            if path == "/api/advice":
                language = body.get("language", "English")
                if language not in LANGUAGES:
                    raise ValueError("Language must be one of " + ", ".join(sorted(LANGUAGES)))
                return self.send_json(200, ai.advice(language))
            if path == "/api/calibrate":
                device_id = body.get("device_id")
                if not isinstance(device_id, str) or not DEVICE_ID_RE.match(device_id):
                    raise ValueError("Choose a device")
                return self.send_json(200, database.calibrate(device_id))

        self.send_json(404, {"error": "Unknown address " + path})

    def serve_frontend(self, path):
        if not (DIST / "index.html").exists():
            msg = ("<h1>Backend is running</h1><p>The React dashboard is not built yet. In the <b>frontend</b> folder run "
                   "<code>npm install</code> then <code>npm run dev</code> and open http://localhost:5173 "
                   "(or run <code>npm run build</code> and refresh this page).</p>").encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            return self.wfile.write(msg)
        target = (DIST / path.lstrip("/")).resolve()
        if target.is_file() and target.is_relative_to(DIST.resolve()):
            return self.send_file(target)
        return self.send_file(DIST / "index.html")


def laptop_ip():
    """Find this laptop's Wi-Fi address (no data is actually sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "YOUR-LAPTOP-IP"


def main():
    database.init_db()
    server = ThreadingHTTPServer(("0.0.0.0", config.PORT), Handler)
    ip = laptop_ip()
    print("=" * 66)
    print(" Farm Air Monitor backend is running")
    print(f"   Dashboard        : http://localhost:{config.PORT}   (after 'npm run build')")
    print(f"                      or http://localhost:5173 while 'npm run dev' runs")
    print(f"   Put in ESP32     : SERVER_URL = \"http://{ip}:{config.PORT}/api/readings\"")
    print(f"                      DEVICE_KEY = \"{config.DEVICE_KEY}\"")
    print(f"   OpenAI assistant : {'ON (' + config.OPENAI_MODEL + ')' if config.OPENAI_API_KEY else 'OFF - add OPENAI_API_KEY to backend/.env'}")
    print("   Stop with Ctrl+C")
    print("=" * 66, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
