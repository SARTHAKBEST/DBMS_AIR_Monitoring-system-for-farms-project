"""Everything that talks to the SQLite database lives here."""
import difflib
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import datetime, timedelta

import config

DEFAULT_CLEAN_RAW = 400     # guess for "fresh air" until you press Calibrate
FULL_SCALE_RAW = 3000       # highest number we expect after the 2-resistor divider
ONLINE_SECONDS = 30         # a device is "online" if it sent data in the last 30 s
TIME_FMT = "%Y-%m-%d %H:%M:%S"


def now_text(dt=None):
    return (dt or datetime.now()).strftime(TIME_FMT)


@contextmanager
def connect():
    """Normal read/write connection (used by our own trusted code)."""
    con = sqlite3.connect(config.DB_PATH, timeout=5)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        with con:              # commits on success, rolls back on error
            yield con
    finally:
        con.close()


AREA_TYPES = ("farm", "greenhouse", "cattle_shed", "vehicle_area", "storage", "other")


def init_db():
    with connect() as con:
        con.execute("PRAGMA journal_mode = WAL")
        # Upgrade an older database (made before area_type existed) without losing data
        cols = [r["name"] for r in con.execute("PRAGMA table_info(devices)")]
        if cols and "area_type" not in cols:
            con.execute("ALTER TABLE devices ADD COLUMN area_type TEXT NOT NULL DEFAULT 'farm' "
                        "CHECK (area_type IN ('farm','greenhouse','cattle_shed','vehicle_area','storage','other'))")
        if cols and "last_ip" not in cols:
            con.execute("ALTER TABLE devices ADD COLUMN last_ip TEXT")
        tables = {r[0].lower() for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        con.executescript((config.HERE / "schema.sql").read_text(encoding="utf-8"))
        if "ai_query_log" in tables:                    # upgrade: old audit table -> AI_Query_Audit_Log
            con.execute("""INSERT INTO AI_Query_Audit_Log(query_id, request_id, asked_at, question, attempt, generated_sql, outcome, detail)
                           SELECT query_id, 'old-' || query_id, asked_at, question, attempt, generated_sql, outcome, detail
                           FROM ai_query_log""")
            con.execute("DROP TABLE ai_query_log")
        if "dashboard_widgets" not in tables:           # first run: a few ready-made dashboard charts
            con.executemany("INSERT INTO dashboard_widgets(title, sql_text, chart, created_at) VALUES (?, ?, ?, ?)",
                            [(t, q, c, now_text()) for t, q, c in DEFAULT_WIDGETS])


# ---------------------------------------------------------------- scoring
def level_pct(raw, clean_raw):
    """How far above fresh air the sensor is, as 0-100 %."""
    if raw is None:
        return None
    clean = DEFAULT_CLEAN_RAW if clean_raw is None else clean_raw
    span = max(FULL_SCALE_RAW - clean, 1)
    return max(0, min(100, round((raw - clean) * 100 / span)))


def classify(co_pct, gas_pct):
    """Returns (air_score 0-500, status)."""
    levels = [p for p in (co_pct, gas_pct) if p is not None]
    if not levels:
        return None, "WARMING_UP"
    worst = max(levels)
    score = worst * 5
    if worst < 15:
        status = "GOOD"
    elif worst < 35:
        status = "MODERATE"
    elif worst < 60:
        status = "POOR"
    else:
        status = "DANGER"
    return score, status


def farm_alerts(reading):
    """Simple farm rules. Returns a list of {level, text}."""
    if not reading:
        return []
    out = []
    t, h = reading.get("temperature_c"), reading.get("humidity_pct")
    co, gas = reading.get("co_level_pct"), reading.get("gas_level_pct")
    if h is not None and h >= 85:
        out.append({"level": "POOR", "text": f"Humidity {h:.0f}% is very high: fungus and mildew can grow on leaves. Open vents or improve air flow."})
    elif h is not None and h <= 30:
        out.append({"level": "MODERATE", "text": f"Humidity {h:.0f}% is very dry: plants lose water quickly. Check irrigation or misting."})
    if t is not None and t >= 35:
        out.append({"level": "POOR", "text": f"Temperature {t:.1f}°C: heat stress for crops and animals. Give shade, water and ventilation."})
    elif t is not None and t <= 8:
        out.append({"level": "MODERATE", "text": f"Temperature {t:.1f}°C: cold stress / frost risk for young plants."})
    if co is not None and co >= 35:
        out.append({"level": "DANGER" if co >= 60 else "POOR", "text": f"Carbon monoxide sensor (MQ-7) is {co}% above fresh air. Check engines, generators or burning nearby and ventilate."})
    if gas is not None and gas >= 35:
        out.append({"level": "DANGER" if gas >= 60 else "POOR", "text": f"Gas/smoke sensor is {gas}% above fresh air. Check for smoke, ammonia (manure) or chemical fumes."})
    if reading.get("status") == "WARMING_UP":
        out.append({"level": "MODERATE", "text": "Gas sensors are warming up (first 2 minutes after power-on). Gas values will appear soon."})
    return out


# ---------------------------------------------------------------- writes
def save_reading(r):
    """r = validated dict from the ESP32. Returns the stored row as dict."""
    stamp = now_text()
    with connect() as con:
        con.execute(
            """INSERT INTO devices(device_id, location, area_type, first_seen, last_seen, last_ip)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(device_id) DO UPDATE SET location = excluded.location, area_type = excluded.area_type,
                                                    last_seen = excluded.last_seen, last_ip = excluded.last_ip""",
            (r["device_id"], r["location"], r.get("area_type", "farm"), stamp, stamp, r.get("ip")),
        )
        dev = con.execute("SELECT co_clean_raw, gas_clean_raw FROM devices WHERE device_id = ?", (r["device_id"],)).fetchone()
        co_pct = level_pct(r["co_raw"], dev["co_clean_raw"])
        gas_pct = level_pct(r["gas_raw"], dev["gas_clean_raw"])
        score, status = classify(co_pct, gas_pct)
        cur = con.execute(
            """INSERT INTO readings(device_id, recorded_at, temperature_c, humidity_pct, co_raw, gas_raw,
                                    co_level_pct, gas_level_pct, air_score, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (r["device_id"], stamp, r["temperature_c"], r["humidity_pct"], r["co_raw"], r["gas_raw"],
             co_pct, gas_pct, score, status),
        )
        row = con.execute("SELECT * FROM readings WHERE reading_id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def calibrate(device_id):
    """Use the average of the last 10 gas readings as 'fresh air'."""
    with connect() as con:
        avg = con.execute(
            """SELECT AVG(co_raw) AS co, AVG(gas_raw) AS gas, COUNT(*) AS n FROM (
                 SELECT co_raw, gas_raw FROM readings
                 WHERE device_id = ? AND co_raw IS NOT NULL AND gas_raw IS NOT NULL
                 ORDER BY reading_id DESC LIMIT 10)""",
            (device_id,),
        ).fetchone()
        if not avg["n"]:
            raise ValueError("No gas readings from this device yet. Wait until the sensors finish warming up.")
        co, gas = round(avg["co"]), round(avg["gas"])
        con.execute(
            "UPDATE devices SET co_clean_raw = ?, gas_clean_raw = ?, calibrated_at = ? WHERE device_id = ?",
            (co, gas, now_text(), device_id),
        )
        return {"device_id": device_id, "co_clean_raw": co, "gas_clean_raw": gas, "samples": avg["n"]}


def log_ai(request_id, question, attempt, sql, outcome, detail, layer=None):
    """Write one line in the AI_Query_Audit_Log table."""
    with connect() as con:
        con.execute(
            """INSERT INTO AI_Query_Audit_Log(request_id, asked_at, question, attempt, generated_sql, outcome, guard_layer, detail)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (request_id, now_text(), question[:1000], attempt, sql, outcome, layer, (detail or "")[:500]),
        )


def audit_stats():
    counts = {r["outcome"]: r["n"] for r in rows("SELECT outcome, COUNT(*) AS n FROM AI_Query_Audit_Log GROUP BY outcome")}
    blocked = rows("""SELECT date(asked_at) AS date, time(asked_at) AS time, question, guard_layer, detail
                      FROM AI_Query_Audit_Log WHERE outcome = 'blocked' ORDER BY query_id DESC LIMIT 8""")
    healed = rows("""SELECT COUNT(DISTINCT request_id) AS n FROM AI_Query_Audit_Log WHERE outcome = 'healed'""")[0]["n"]
    return {"counts": counts, "recent_blocked": blocked, "healed_requests": healed}


# ---------------------------------------------------------------- reads for the dashboard
def rows(sql, params=()):
    with connect() as con:
        return [dict(r) for r in con.execute(sql, params).fetchall()]


def dashboard(device_id=None):
    devices = rows("SELECT * FROM devices ORDER BY last_seen DESC")
    limit_online = now_text(datetime.now() - timedelta(seconds=ONLINE_SECONDS))
    for d in devices:
        d["online"] = d["last_seen"] >= limit_online
    if not device_id and devices:
        device_id = devices[0]["device_id"]
    latest = rows("SELECT * FROM readings WHERE device_id = ? ORDER BY reading_id DESC LIMIT 1", (device_id,))
    latest = latest[0] if latest else None
    history = rows(
        """SELECT * FROM (SELECT recorded_at, temperature_c, humidity_pct, co_raw, gas_raw, air_score, status, reading_id
                          FROM readings WHERE device_id = ? ORDER BY reading_id DESC LIMIT 120)
           ORDER BY reading_id""",
        (device_id,),
    )
    since = now_text(datetime.now() - timedelta(hours=24))
    stats = rows(
        """SELECT COUNT(*) AS readings,
                  ROUND(AVG(temperature_c), 1) AS avg_temp, MAX(temperature_c) AS max_temp, MIN(temperature_c) AS min_temp,
                  ROUND(AVG(humidity_pct), 1) AS avg_humidity, ROUND(AVG(air_score), 0) AS avg_air_score,
                  MAX(air_score) AS max_air_score,
                  SUM(CASE WHEN status IN ('POOR', 'DANGER') THEN 1 ELSE 0 END) AS bad_air_readings
           FROM readings WHERE device_id = ? AND recorded_at >= ?""",
        (device_id, since),
    )[0]
    areas = rows(
        """SELECT d.device_id, d.location AS area, d.area_type, d.last_seen, d.last_ip, r.air_score, r.status,
                  r.temperature_c, r.humidity_pct, r.co_level_pct, r.gas_level_pct
           FROM devices d
           LEFT JOIN readings r ON r.reading_id = (SELECT MAX(reading_id) FROM readings WHERE device_id = d.device_id)
           ORDER BY d.location""")
    for a in areas:
        a["online"] = a["last_seen"] >= limit_online
    # Real-time raw data feed: newest 15 readings from ALL devices, with separate date and time
    live_feed = rows(
        """SELECT date(r.recorded_at) AS date, time(r.recorded_at) AS time, d.location AS area, r.device_id,
                  r.temperature_c, r.humidity_pct, r.co_raw, r.gas_raw, r.air_score AS aqi_estimate, r.status
           FROM readings r JOIN devices d ON d.device_id = r.device_id
           ORDER BY r.recorded_at DESC, r.reading_id DESC LIMIT 15""")
    total = rows("SELECT COUNT(*) AS n FROM readings")[0]["n"]
    return {
        "live_feed": live_feed,
        "total_readings": total,
        "areas": areas,
        "devices": devices,
        "device_id": device_id,
        "latest": latest,
        "history": history,
        "stats_24h": stats,
        "alerts": farm_alerts(latest),
        "ai_enabled": bool(config.OPENAI_API_KEY),
        "model": config.OPENAI_MODEL,
        "server_time": now_text(),
    }


# ---------------------------------------------------------------- SAFE read-only SQL for the AI
ALLOWED_TABLES = {"readings", "devices", "area_air_quality"}
_RECURSIVE = getattr(sqlite3, "SQLITE_RECURSIVE", 33)


class Blocked(Exception):
    """SQL (or a question) tried to do something that is not allowed. .layer = which guardrail stopped it."""

    def __init__(self, message, layer="database guard"):
        super().__init__(message)
        self.layer = layer


READER_ROLE = "ai_reader"     # the AI's database role: read-only connection + query_only + table whitelist
FORBIDDEN_KEYWORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|reindex|truncate|grant|revoke)\b", re.I)


def _without_strings(sql):
    """Hide text inside '...' so a word like 'drop' inside a quoted value does not count."""
    return re.sub(r"'(?:[^']|'')*'", "''", sql)


def guard_sql(sql):
    """Write-guardrail on the SQL text, BEFORE it reaches the database. Raises Blocked or returns clean SQL."""
    s = (sql or "").strip().rstrip(";").strip()
    if not s:
        raise Blocked("The AI returned no SQL.", "statement check")
    bare = _without_strings(s)
    if "--" in bare or "/*" in bare:
        raise Blocked("SQL comments are not allowed (they can hide injected commands).", "statement check")
    if ";" in bare:
        raise Blocked("Only ONE SQL statement is allowed (no ';' chaining).", "statement check")
    if not re.match(r"(?is)^select\b", s):
        first = (s.split(None, 1) or ["?"])[0].upper()
        raise Blocked(f"Only queries that start with SELECT may run - this one starts with {first}.", "SELECT-only check")
    bad = FORBIDDEN_KEYWORDS.search(bare)
    if bad:
        raise Blocked(f"Forbidden keyword {bad.group(1).upper()} found - the AI may only read data.", "keyword check")
    return s


def _make_authorizer(real_tables):
    def authorizer(action, arg1, arg2, dbname, source):
        # SQLite asks this function before EVERY step of a query. We only say yes to reading.
        if action in (sqlite3.SQLITE_SELECT, _RECURSIVE):
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            name = (arg1 or "").lower()
            if name in ALLOWED_TABLES:
                return sqlite3.SQLITE_OK
            # Names made inside the query itself (WITH x AS ...) are fine; other real tables are not.
            is_temporary_name = name not in real_tables and not name.startswith("sqlite_")
            return sqlite3.SQLITE_OK if is_temporary_name else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_DENY if (arg2 or "").lower() == "load_extension" else sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    return authorizer


def run_safe_select(sql, max_rows=200, seconds=2.0):
    """Run SQL written by the AI behind 4 database guardrails (the question was already checked in ai.py):
    1) text guard: must start with SELECT, one statement, no comments, no DROP/DELETE/UPDATE/ALTER/... keywords
    2) READ-ONLY role 'ai_reader': database opened read-only + PRAGMA query_only
    3) authorizer: may only READ readings / devices / area_air_quality (not the audit log, not system tables)
    4) 2-second time limit + 200-row limit."""
    sql = guard_sql(sql)
    uri = config.DB_PATH.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as con:
        con.execute("PRAGMA query_only = ON")
        deadline = time.monotonic() + seconds
        con.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
        real_tables = {r[0].lower() for r in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        con.set_authorizer(_make_authorizer(real_tables))
        try:
            cur = con.execute(sql)
        except sqlite3.ProgrammingError as exc:   # e.g. two statements in one string
            raise Blocked(str(exc), "statement check") from exc
        except sqlite3.DatabaseError as exc:
            code = getattr(exc, "sqlite_errorcode", None)
            if code in (getattr(sqlite3, "SQLITE_AUTH", 23), getattr(sqlite3, "SQLITE_READONLY", 8)) or "prohibited" in str(exc) \
                    or "not authorized" in str(exc) or "readonly" in str(exc):
                raise Blocked("The read-only role refused it: " + str(exc), "read-only role (authorizer)") from exc
            raise
        columns = [c[0] for c in cur.description or []]
        data = cur.fetchmany(max_rows + 1)
    return {"columns": columns, "rows": [list(r) for r in data[:max_rows]], "truncated": len(data) > max_rows}


# ---------------------------------------------------------------- local SQL healer (used when OpenAI is not available)
def known_names():
    cols = set()
    for table in ALLOWED_TABLES:
        cols.update(r["name"] for r in rows(f"PRAGMA table_info({table})"))
    return sorted(cols), sorted(ALLOWED_TABLES)


def local_heal(sql, error):
    """Fixes the most common AI mistake - a wrong column/table name - by picking the closest real name.
    Returns (fixed_sql, explanation) or (None, None)."""
    columns, tables = known_names()
    m = re.search(r"no such column: ([\w.]+)", error or "")
    if m:
        wrong = m.group(1).split(".")[-1]
        aliases = re.findall(r"(?i)\bAS\s+(\w+)", sql)
        match = difflib.get_close_matches(wrong.lower(), columns + aliases, n=1, cutoff=0.6)
        if match:
            return re.sub(rf"\b{re.escape(wrong)}\b", match[0], sql), f"column {wrong} -> {match[0]}"
    m = re.search(r"no such table: (\w+)", error or "")
    if m:
        match = difflib.get_close_matches(m.group(1).lower(), tables, n=1, cutoff=0.6)
        if match:
            return re.sub(rf"\b{re.escape(m.group(1))}\b", match[0], sql), f"table {m.group(1)} -> {match[0]}"
    return None, None


# ---------------------------------------------------------------- structured data -> dashboard widgets
def list_widgets():
    out = []
    for w in rows("SELECT widget_id, title, sql_text, chart, created_at FROM dashboard_widgets ORDER BY widget_id"):
        try:
            w["result"] = with_date_time(run_safe_select(w["sql_text"]))
        except (Blocked, sqlite3.Error) as exc:
            w["error"] = str(exc)
        out.append(w)
    return out


def add_widget(title, sql_text, chart="auto"):
    if chart not in ("auto", "line", "bar", "kpi", "table"):
        raise ValueError("Unknown chart type")
    title = (title or "").strip()[:120] or "My chart"
    run_safe_select(sql_text)                      # same guardrails: only safe SELECTs can be pinned
    with connect() as con:
        cur = con.execute("INSERT INTO dashboard_widgets(title, sql_text, chart, created_at) VALUES (?, ?, ?, ?)",
                          (title, guard_sql(sql_text), chart, now_text()))
        return cur.lastrowid


def delete_widget(widget_id):
    with connect() as con:
        con.execute("DELETE FROM dashboard_widgets WHERE widget_id = ?", (int(widget_id),))


# ---------------------------------------------------------------- Date + Time columns in every answer table
_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PLAIN_TIME_NAMES = {"recorded_at", "datetime", "date_time", "timestamp", "reading_time", "time_stamp"}


def with_date_time(result):
    """Every SQL answer table gets DATE and TIME columns (shown first):
    - a column with values like '2026-12-01 18:40:05' is split into  date | time
      (recorded_at -> 'date','time';  last_reading -> 'last_reading_date','last_reading_time')
    - if the table has no date/time at all (e.g. only COUNT), 'as_of_date','as_of_time' = when the query ran."""
    cols, data = list(result["columns"]), [list(r) for r in result["rows"]]

    def every(i, pattern):
        values = [r[i] for r in data if r[i] is not None]
        return bool(values) and all(isinstance(v, str) and pattern.match(v) for v in values)

    dt_cols = [i for i in range(len(cols)) if every(i, _DATETIME)]
    has_date = any(every(i, _DATE) or cols[i].lower() == "date" for i in range(len(cols)))
    used = {c.lower() for i, c in enumerate(cols) if i not in dt_cols}
    front_names = []
    for i in dt_cols:
        base = "" if cols[i].lower() in _PLAIN_TIME_NAMES else cols[i] + "_"
        if base == "" and ("date" in used or "time" in used):
            base = cols[i] + "_"
        front_names += [base + "date", base + "time"]
        used.update({base + "date", base + "time"})

    def split(v):
        if v is None:
            return [None, None]
        day, clock = v.replace("T", " ").split(" ", 1)
        return [day, clock if len(clock) == 8 else clock + ":00"]

    new_rows = []
    for r in data:
        front = []
        for i in dt_cols:
            front += split(r[i])
        new_rows.append(front + [v for i, v in enumerate(r) if i not in dt_cols])
    new_cols = front_names + [c for i, c in enumerate(cols) if i not in dt_cols]
    if not dt_cols and not has_date:
        day, clock = now_text().split(" ")
        new_cols = ["as_of_date", "as_of_time"] + new_cols
        new_rows = [[day, clock] + r for r in new_rows]
    return {**result, "columns": new_cols, "rows": new_rows}


# ---------------------------------------------------------------- offline chatbot (works without OpenAI)
OFFLINE_KEYWORDS = [
    ("areas", ("area", "zone", "vehicle", "road", "tractor", "cattle", "shed", "greenhouse", "every place", "aqi of")),
    ("bad_air", ("poor", "danger", "bad air", "polluted", "pollution", "worst", "smoke")),
    ("hottest", ("hottest", "highest temperature", "max temperature", "maximum temperature", "hot")),
    ("hourly", ("hour", "hourly")),
    ("today_avg", ("average", "avg", "mean", "today")),
    ("per_device", ("how many", "count", "device", "total")),
    ("latest", ("latest", "last", "recent", "live", "current", "now", "raw", "reading", "data", "show")),
]


def offline_match(question):
    """Pick the closest ready-made query from keywords (used when OpenAI is off or unreachable)."""
    q = question.lower()
    for qid, words in OFFLINE_KEYWORDS:
        if any(w in q for w in words):
            return qid
    return None


DEFAULT_WIDGETS = [
    ("Temperature & humidity, last 6 hours (10-minute averages)",
     "SELECT substr(recorded_at,1,15) || '0:00' AS recorded_at, ROUND(AVG(temperature_c),1) AS avg_temp_c, "
     "ROUND(AVG(humidity_pct),1) AS avg_humidity_pct FROM readings "
     "WHERE recorded_at >= datetime('now','localtime','-6 hours') GROUP BY substr(recorded_at,1,15) ORDER BY 1", "line"),
    ("AQI estimate by area (last 24 h)",
     "SELECT d.location AS area, ROUND(AVG(r.air_score),0) AS avg_aqi_estimate, MAX(r.air_score) AS worst_aqi_estimate, "
     "MAX(r.recorded_at) AS last_reading FROM devices d JOIN readings r ON r.device_id = d.device_id "
     "WHERE r.recorded_at >= datetime('now','localtime','-1 day') GROUP BY d.device_id, d.location ORDER BY avg_aqi_estimate DESC", "bar"),
    ("Readings per air status (last 24 h)",
     "SELECT status, COUNT(*) AS readings, MAX(recorded_at) AS last_reading FROM readings "
     "WHERE recorded_at >= datetime('now','localtime','-1 day') GROUP BY status ORDER BY readings DESC", "bar"),
    ("Latest reading",
     "SELECT r.recorded_at, d.location AS area, r.temperature_c, r.humidity_pct, r.air_score AS aqi_estimate "
     "FROM readings r JOIN devices d ON d.device_id = r.device_id ORDER BY r.recorded_at DESC, r.reading_id DESC LIMIT 1", "kpi"),
]

QUICK_QUESTIONS = {
    "latest": ("Show the last 10 readings",
               "SELECT recorded_at, device_id, temperature_c, humidity_pct, co_raw, gas_raw, air_score, status "
               "FROM readings ORDER BY reading_id DESC LIMIT 10"),
    "today_avg": ("Average temperature and humidity today",
                  "SELECT device_id, MIN(recorded_at) AS first_reading, MAX(recorded_at) AS last_reading, "
                  "ROUND(AVG(temperature_c),1) AS avg_temp_c, ROUND(AVG(humidity_pct),1) AS avg_humidity_pct, "
                  "COUNT(*) AS readings FROM readings WHERE recorded_at >= date('now','localtime') GROUP BY device_id"),
    "hottest": ("Hottest moment in the last 24 hours",
                "SELECT recorded_at, device_id, temperature_c FROM readings "
                "WHERE recorded_at >= datetime('now','localtime','-1 day') AND temperature_c IS NOT NULL "
                "ORDER BY temperature_c DESC LIMIT 1"),
    "bad_air": ("When was the air POOR or DANGER? (last 24 h)",
                "SELECT recorded_at, device_id, air_score, status, co_raw, gas_raw FROM readings "
                "WHERE status IN ('POOR','DANGER') AND recorded_at >= datetime('now','localtime','-1 day') "
                "ORDER BY recorded_at DESC LIMIT 50"),
    "hourly": ("Hourly average air score (last 12 hours)",
               "SELECT substr(recorded_at,1,13) || ':00' AS hour, ROUND(AVG(air_score),0) AS avg_air_score, "
               "ROUND(AVG(temperature_c),1) AS avg_temp_c, ROUND(AVG(humidity_pct),1) AS avg_humidity_pct "
               "FROM readings WHERE recorded_at >= datetime('now','localtime','-12 hours') GROUP BY hour ORDER BY hour"),
    "areas": ("AQI estimate for every area (farm, vehicle area, cattle shed...) - last 24 h",
              "SELECT d.location AS area, d.area_type, MIN(r.recorded_at) AS first_reading, MAX(r.recorded_at) AS last_reading, "
              "COUNT(r.reading_id) AS readings, "
              "ROUND(AVG(r.air_score),0) AS avg_aqi_estimate, MAX(r.air_score) AS worst_aqi_estimate, "
              "ROUND(AVG(r.temperature_c),1) AS avg_temp_c, ROUND(AVG(r.humidity_pct),1) AS avg_humidity_pct "
              "FROM devices d JOIN readings r ON r.device_id = d.device_id "
              "WHERE r.recorded_at >= datetime('now','localtime','-1 day') "
              "GROUP BY d.device_id, d.location, d.area_type ORDER BY avg_aqi_estimate DESC"),
    "area_types": ("Compare area types (all time, using the area_air_quality VIEW)",
                   "SELECT area_type, MAX(last_reading) AS last_reading, COUNT(*) AS areas, SUM(readings) AS readings, "
                   "ROUND(AVG(avg_aqi_estimate),0) AS avg_aqi_estimate, MAX(worst_aqi_estimate) AS worst_aqi_estimate "
                   "FROM area_air_quality GROUP BY area_type ORDER BY avg_aqi_estimate DESC"),
    "per_device": ("How many readings does each device have?",
                   "SELECT d.device_id, d.location, COUNT(r.reading_id) AS readings, MAX(r.recorded_at) AS last_reading "
                   "FROM devices d LEFT JOIN readings r ON r.device_id = d.device_id GROUP BY d.device_id, d.location"),
}
