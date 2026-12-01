"""Farm Air Monitor - backend web server (Python standard library only, no pip install needed).

Run:   python server.py        (Windows: py server.py)

It does 3 jobs:
  1. Receives readings from the ESP32      POST /api/readings   (needs the DEVICE_KEY)
  2. Gives data to the React dashboard     GET  /api/dashboard, /api/readings, ...
  3. Talks to OpenAI for the AI assistant  POST /api/ask, /api/advice
"""
import csv
import hmac
import io
import json
import math
import os
import re
import socket
import sqlite3
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from urllib.parse import parse_qs, urlsplit

import ai
import config
import database
import usb_bridge

DIST = config.HERE.parent / "frontend" / "dist"   # React build output (npm run build)
DISCOVERY_PORT = 47800              # the ESP32 shouts "FARMAIR_DISCOVER" here to find this laptop automatically
DISCOVERED = {}                     # ESP32 address -> time it last searched for the laptop
LANGUAGES = {"English", "Hindi", "Marathi"}
DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
# Fixed file types. (Python's mimetypes asks the Windows registry, which on many PCs says .js = text/plain,
# and then the browser refuses to run the React dashboard -> blank page.)
CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
                 ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png",
                 ".jpg": "image/jpeg", ".ico": "image/x-icon", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8"}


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
        self.send_header("Content-Type", CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream"))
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
            try:
                self.route()
            except (ValueError, json.JSONDecodeError) as exc:
                self.send_json(400, {"error": str(exc)})
            except ai.AIUnavailable as exc:
                self.send_json(503, {"error": str(exc)})
            except sqlite3.Error as exc:
                self.send_json(500, {"error": "Database problem: " + str(exc)})
        except CLIENT_GONE:
            pass                  # the browser closed the connection (tab switch / reload): nothing to do
        except Exception as exc:  # noqa: BLE001 - never crash the server; log it and answer the browser
            log_error(f"{self.command} {self.path}", exc)
            try:
                self.send_json(500, {"error": f"Unexpected server error ({type(exc).__name__}): {exc}. "
                                              "Details saved in backend/error_log.txt"})
            except CLIENT_GONE:
                pass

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
            reading["ip"] = self.client_address[0]          # remember the ESP32's address (for its test page link)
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
            if path == "/api/connect-status":     # for the "Connect ESP32" tab
                ip = laptop_ip()
                return self.send_json(200, {
                    "laptop_ip": ip, "port": config.PORT, "device_key": config.DEVICE_KEY,
                    "server_url": f"http://{ip}:{config.PORT}/api/readings",
                    "discovery": [{"ip": k, "at": v} for k, v in sorted(DISCOVERED.items(), key=lambda kv: kv[1], reverse=True)],
                    "devices": database.rows(
                        """SELECT device_id, location, area_type, last_seen, last_ip FROM devices
                           WHERE device_id NOT LIKE 'DEMO-%' AND device_id NOT LIKE 'SAMPLE-%' ORDER BY last_seen DESC"""),
                    "usb": usb_bridge.STATE,
                    "server_time": database.now_text()})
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
            if path == "/api/export.csv":          # the whole real dataset, opens in Excel
                data = database.rows(
                    """SELECT date(r.recorded_at) AS date, time(r.recorded_at) AS time, d.location AS area, d.area_type,
                              r.device_id, r.temperature_c, r.humidity_pct, r.co_raw, r.gas_raw, r.co_level_pct,
                              r.gas_level_pct, r.air_score AS aqi_estimate, r.status, r.reading_id
                       FROM readings r JOIN devices d ON d.device_id = r.device_id
                       WHERE ? = '' OR (r.device_id NOT LIKE 'DEMO-%' AND r.device_id NOT LIKE 'SAMPLE-%')
                       ORDER BY r.recorded_at, r.reading_id""", ("" if query.get("demo", "1") == "1" else "real",))
                buf = io.StringIO()
                writer = csv.writer(buf)
                writer.writerow(data[0].keys() if data else ["date", "time"])
                writer.writerows([list(r.values()) for r in data])
                body = buf.getvalue().encode("utf-8-sig")       # -sig so Excel shows °C etc. correctly
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", "attachment; filename=farm_air_readings.csv")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                return self.wfile.write(body)
            if path == "/api/ai-log":
                return self.send_json(200, database.rows(
                    """SELECT date(asked_at) AS date, time(asked_at) AS time, query_id, request_id, question, attempt,
                              outcome, guard_layer, generated_sql, detail
                       FROM AI_Query_Audit_Log ORDER BY query_id DESC LIMIT 50"""))
            if path == "/api/audit-stats":
                return self.send_json(200, database.audit_stats())
            if path == "/api/widgets":
                return self.send_json(200, database.list_widgets())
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
            if path == "/api/heal-demo":
                return self.send_json(200, ai.heal_demo())
            if path == "/api/widgets":
                if not isinstance(body.get("sql"), str):
                    raise ValueError("Send the SQL of the result you want to pin")
                try:
                    widget_id = database.add_widget(body.get("title"), body["sql"], body.get("chart", "auto"))
                except database.Blocked as exc:
                    raise ValueError("This SQL is not allowed on the dashboard: " + str(exc)) from exc
                return self.send_json(201, {"widget_id": widget_id})
            if path == "/api/widgets/delete":
                database.delete_widget(body.get("widget_id"))
                return self.send_json(200, {"ok": True})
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


# Errors that only mean "the browser/ESP32 hung up" (on Windows: WinError 10053 / 10054). Harmless.
CLIENT_GONE = (ConnectionError, TimeoutError)
ERROR_LOG = config.HERE / "error_log.txt"


def log_error(where, exc):
    """One short line in the black window + the full details in backend/error_log.txt."""
    import traceback
    stamp = database.now_text()
    print(f"[{stamp}] ERROR in {where}: {type(exc).__name__}: {exc}  (details: backend/error_log.txt)", flush=True)
    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(f"===== {stamp}  {where}\n")
            f.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    except OSError:
        pass


class QuietServer(ThreadingHTTPServer):
    """Like ThreadingHTTPServer, but a browser that hangs up early does not print a scary traceback."""
    daemon_threads = True

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        if isinstance(exc, CLIENT_GONE):
            return
        log_error(f"request from {client_address[0]}", exc)


def discovery_responder(sock):
    """Answers the ESP32's broadcast "FARMAIR_DISCOVER" with this server's port (never the key).
    The ESP32 then uses the address the answer came from, so nobody has to type the laptop IP."""
    while True:
        try:
            data, addr = sock.recvfrom(256)
        except OSError:
            continue
        if data.strip().startswith(b"FARMAIR_DISCOVER"):
            try:
                sock.sendto(json.dumps({"farmair": 1, "port": config.PORT}).encode(), addr)
            except OSError:
                continue
            first = addr[0] not in DISCOVERED
            DISCOVERED[addr[0]] = database.now_text()
            if first:
                print(f"[{DISCOVERED[addr[0]]}] ESP32 at {addr[0]} found this laptop (automatic discovery) -> waiting for readings",
                      flush=True)


def start_discovery():
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", DISCOVERY_PORT))
    except OSError as exc:
        return f"OFF (UDP port {DISCOVERY_PORT} busy: {exc}). Type the laptop address in the ESP32 setup page instead."
    threading.Thread(target=discovery_responder, args=(sock,), daemon=True).start()
    return f"ON (UDP {DISCOVERY_PORT}): the ESP32 finds this laptop by itself"


def laptop_ip():
    """Find this laptop's Wi-Fi address (no data is actually sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "YOUR-LAPTOP-IP"


def main():
    try:                                     # never crash because the Windows console can't print a symbol
        sys.stdout.reconfigure(errors="replace")
    except AttributeError:
        pass
    database.init_db()
    try:
        server = QuietServer(("0.0.0.0", config.PORT), Handler)
    except OSError:
        print(f"Port {config.PORT} is already in use: the project is probably already running in another window. "
              "Close that window (or change PORT in backend/.env) and start again.")
        sys.exit(1)
    ip = laptop_ip()
    discovery = start_discovery()
    usb_on = os.environ.get("USB_MODE", "auto").lower() not in ("off", "no", "0")
    if usb_on and usb_bridge.serial is not None:
        threading.Thread(target=usb_bridge.run, args=(validate_reading, lambda m: print(m, flush=True)), daemon=True).start()
        usb_text = "ON - plug the ESP32 into this laptop by USB (close the Arduino Serial Monitor)"
    elif usb_on:
        usb_text = "OFF - pyserial missing: run 1_SETUP_FIRST_TIME.bat (or: py -m pip install pyserial)"
        usb_bridge._set("unavailable", usb_text)
    else:
        usb_text = "OFF (USB_MODE=off in .env)"
        usb_bridge._set("off", usb_text)
    print("=" * 66)
    print(" Farm Air Monitor backend is running")
    print(f"   Dashboard        : http://localhost:{config.PORT}   (after 'npm run build')")
    print(f"                      or http://localhost:5173 while 'npm run dev' runs")
    print(f"   Laptop address   : http://{ip}:{config.PORT}/api/readings   (the ESP32 finds it automatically)")
    print(f"   DEVICE_KEY       : {config.DEVICE_KEY}   (already in the PRIVATE zip sketch; else type it in the ESP32 setup page)")
    print(f"   OpenAI assistant : {'ON (' + config.OPENAI_MODEL + ')' if config.OPENAI_API_KEY else 'OFF - add OPENAI_API_KEY to backend/.env'}")
    if config.DASHBOARD_ON_LAN:
        print(f"   Phone dashboard  : http://{ip}:{config.PORT}   (same Wi-Fi)")
    print(f"   ESP32 by USB     : {usb_text}")
    print(f"   ESP32 discovery  : {discovery}  (Wi-Fi mode)")
    for warning in config.WARNINGS:
        print("   WARNING          : " + warning)
    print("   Stop with Ctrl+C")
    print("=" * 66, flush=True)
    if config.OPENAI_API_KEY:
        print("   Checking the OpenAI key ...", flush=True)
        threading.Thread(target=lambda: print("   OpenAI check     : " + ai.check(), flush=True), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBye!")
        sys.exit(0)


if __name__ == "__main__":
    main()
