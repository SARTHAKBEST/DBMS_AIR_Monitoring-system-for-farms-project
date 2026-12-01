"""Talks to OpenAI. The API key never leaves the laptop's backend (the browser never sees it)."""
import json
import re
import sqlite3
import urllib.error
import urllib.request

import config
import database

SCHEMA_FOR_AI = """
SQLite database of a farm air-monitoring system.

TABLE devices(            -- one row per ESP32 box = one AREA
  device_id TEXT PRIMARY KEY,
  location TEXT,            -- the area's name, e.g. 'North wheat field', 'Tractor parking'
  area_type TEXT,           -- one of 'farm','greenhouse','cattle_shed','vehicle_area','storage','other'
  first_seen TEXT, last_seen TEXT, co_clean_raw INTEGER, gas_clean_raw INTEGER, calibrated_at TEXT)

TABLE readings(
  reading_id INTEGER PRIMARY KEY, device_id TEXT REFERENCES devices(device_id),
  recorded_at TEXT  -- laptop local time, format 'YYYY-MM-DD HH:MM:SS'
  temperature_c REAL, humidity_pct REAL,          -- from DHT11 sensor (may be NULL)
  co_raw INTEGER, gas_raw INTEGER,                -- MQ-7 (carbon monoxide) and MQ-135/MQ-2 (smoke/gases), 0-4095, may be NULL while warming up
  co_level_pct INTEGER, gas_level_pct INTEGER,    -- 0-100 % above fresh-air baseline
  air_score INTEGER,                              -- 0 clean ... 500 very bad (estimate, not official AQI)
  status TEXT  -- one of 'WARMING_UP','GOOD','MODERATE','POOR','DANGER'
)
VIEW area_air_quality(device_id, area, area_type, readings, avg_aqi_estimate, worst_aqi_estimate,
  avg_temperature_c, avg_humidity_pct, bad_air_readings, last_reading)   -- all-time summary per area
Vocabulary: "AQI" or "air quality" = readings.air_score (an estimate). "area", "place", "zone", "field" = devices.location.
"vehicle"/"road"/"parking"/"tractor" area = area_type 'vehicle_area'; "farm"/"field" = 'farm'; "cow"/"cattle"/"animal shed" = 'cattle_shed'.
Use device_id to JOIN readings with devices. Match area names with LIKE '%word%' (case-insensitive).
When a result is per area, include the columns area (devices.location) and area_type.
Time helpers: datetime('now','localtime'), date('now','localtime'), datetime('now','localtime','-1 day').
"""


class AIUnavailable(Exception):
    pass


def chat(messages, json_mode=False, timeout=40):
    if not config.OPENAI_API_KEY:
        raise AIUnavailable("No OpenAI key. Put OPENAI_API_KEY=sk-... in backend/.env and restart the server.")
    body = {"model": config.OPENAI_MODEL, "messages": messages}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(
        config.OPENAI_BASE_URL + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": "Bearer " + config.OPENAI_API_KEY, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        try:
            msg = json.load(exc).get("error", {}).get("message", "")
        except Exception:
            msg = ""
        hint = {401: "The API key is wrong. Copy it again into backend/.env.",
                404: f"Model '{config.OPENAI_MODEL}' not found for your account. Change OPENAI_MODEL in backend/.env.",
                429: "No credit / quota left, or too many requests. Add billing credit at platform.openai.com."}.get(exc.code, "")
        raise AIUnavailable(f"OpenAI error {exc.code}. {hint} {msg}".strip()) from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise AIUnavailable("Cannot reach OpenAI. Is the laptop connected to the internet?") from exc
    return data["choices"][0]["message"]["content"] or ""


def check():
    """Tiny test request at start-up so the black window says if the key really works (costs ~0.00001 $)."""
    if not config.OPENAI_API_KEY:
        return "OFF (no key) -> chatbot uses offline ready-made queries"
    try:
        chat([{"role": "user", "content": "Reply with the word OK"}], timeout=20)
        return f"OK - key works, model {config.OPENAI_MODEL} answered"
    except AIUnavailable as exc:
        return "PROBLEM -> " + str(exc) + " | Until fixed, the chatbot uses offline ready-made queries."


def _make_sql(question, previous_error=None, previous_sql=None, history=None):
    system = (
        "You turn a farmer's question into ONE SQLite SELECT query.\n" + SCHEMA_FOR_AI +
        "\nCurrent laptop time: " + database.now_text() +
        "\nRules: only SELECT (or WITH ... SELECT). Never modify data. Add LIMIT 100 unless the result is an aggregate. "
        "Use readable column aliases. "
        "ALWAYS include time information so the table shows DATE and TIME: for row-by-row results select "
        "r.recorded_at (alias it recorded_at); for grouped/aggregate results also select "
        "MIN(r.recorded_at) AS first_reading, MAX(r.recorded_at) AS last_reading. "
        "When the question names an area, include devices.location AS area. "
        "The conversation may contain earlier questions and their SQL: use them to understand follow-ups "
        "like 'what about yesterday?' or 'only the cattle shed'. "
        "Reply ONLY as JSON: {\"sql\": \"...\", \"explanation\": \"one short sentence\"}. "
        "If the question cannot be answered from these tables, reply {\"sql\": \"\", \"explanation\": \"why\"}."
    )
    user = {"question": question}
    if history:
        user["earlier_conversation"] = history
    if previous_error:
        user.update(previous_sql=previous_sql, error=previous_error, task="Fix the SQL.")
    reply = chat([{"role": "system", "content": system}, {"role": "user", "content": json.dumps(user)}], json_mode=True)
    try:
        data = json.loads(reply)
    except json.JSONDecodeError:
        data = {"sql": reply, "explanation": ""}
    return (data.get("sql") or "").strip(), (data.get("explanation") or "").strip()


def offline_answer(question, reason):
    """No OpenAI (no key / no internet): answer with the closest ready-made query, so the chatbot still works."""
    qid = database.offline_match(question)
    if not qid:
        return None
    label, sql = database.QUICK_QUESTIONS[qid]
    result = database.with_date_time(database.run_safe_select(sql))
    database.log_ai(question, 1, sql, "ok", "offline ready-made query: " + label)
    return {"mode": "offline", "attempts": [{"sql": sql, "outcome": "ok", "detail": "Ready-made query: " + label}],
            "result": result,
            "answer": f"(Offline mode: {reason}) The closest ready-made query is \"{label}\". Here is the result:"}


WRITE_REQUEST = re.compile(
    r"\b(delete|drop|truncate|insert|alter|erase|wipe)\b"
    r"|\b(update|remove|change|modify|clear)\b.*\b(readings?|data|tables?|records?|database|devices?|rows?)\b", re.I)


def ask(question, history=None):
    """English question -> SQL -> safe run -> table with Date & Time -> short English answer."""
    if WRITE_REQUEST.search(question):          # refuse change/delete requests before any SQL (works offline too)
        detail = "Change/delete request refused: the assistant can only READ the database."
        database.log_ai(question, 1, None, "blocked", detail)
        return {"mode": "blocked", "attempts": [{"sql": None, "outcome": "blocked", "detail": detail}], "result": None,
                "answer": "Blocked for safety: the assistant can only READ data, never change or delete it."}
    attempts = []
    previous_error = previous_sql = None
    for attempt in (1, 2):                        # one automatic repair try
        try:
            sql, explanation = _make_sql(question, previous_error, previous_sql, history)
        except AIUnavailable as exc:
            database.log_ai(question, attempt, None, "ai_unavailable", str(exc))
            fallback = offline_answer(question, str(exc)) if attempt == 1 else None
            if fallback:
                return fallback
            attempts.append({"sql": None, "outcome": "ai_unavailable", "detail": str(exc)})
            return {"mode": "ai", "attempts": attempts, "result": None, "answer": None, "error": str(exc)}
        if not sql:
            database.log_ai(question, attempt, None, "error", explanation)
            attempts.append({"sql": None, "outcome": "error", "detail": explanation})
            return {"mode": "ai", "attempts": attempts, "result": None,
                    "answer": explanation or "I could not answer that from the data."}
        try:
            result = database.with_date_time(database.run_safe_select(sql))
        except database.Blocked as exc:
            database.log_ai(question, attempt, sql, "blocked", str(exc))
            attempts.append({"sql": sql, "outcome": "blocked", "detail": str(exc)})
            return {"mode": "ai", "attempts": attempts, "result": None,
                    "answer": "Blocked for safety: the assistant can only READ data, never change or delete it."}
        except sqlite3.Error as exc:
            database.log_ai(question, attempt, sql, "error", str(exc))
            attempts.append({"sql": sql, "outcome": "error", "detail": str(exc)})
            previous_error, previous_sql = str(exc), sql
            continue
        database.log_ai(question, attempt, sql, "ok", explanation)
        attempts.append({"sql": sql, "outcome": "ok", "detail": explanation})
        return {"mode": "ai", "attempts": attempts, "result": result, "answer": _summarise(question, result)}
    return {"mode": "ai", "attempts": attempts, "result": None, "answer": "The SQL failed twice. Try asking in a simpler way."}


def _summarise(question, result):
    if not result["rows"]:
        return "No matching readings were found."
    preview = {"columns": result["columns"], "rows": result["rows"][:30]}
    try:
        return chat([
            {"role": "system", "content": "Answer the farmer's question in 1-3 simple sentences using ONLY the query result. "
                                          "Mention units (°C, %). air_score is an estimate (0 clean - 500 very bad), not an official AQI."},
            {"role": "user", "content": json.dumps({"question": question, "result": preview}, default=str)},
        ]).strip()
    except AIUnavailable:
        return None


def advice(language="English"):
    """Look at the latest readings and give farm advice."""
    data = database.dashboard()
    if not data["latest"]:
        raise ValueError("No readings yet. Connect the ESP32 (or run seed_demo.py) first.")
    facts = {
        "location": next((d["location"] for d in data["devices"] if d["device_id"] == data["device_id"]), ""),
        "latest_reading": data["latest"],
        "last_24_hours": data["stats_24h"],
        "rule_based_alerts": [a["text"] for a in data["alerts"]],
    }
    text = chat([
        {"role": "system", "content": (
            "You are a friendly agricultural advisor. Using ONLY the sensor facts given, write 3-5 short bullet points: "
            "what the air/temperature/humidity mean for crops, animals and workers, and what to do now. "
            "Sensors are low-cost (DHT11, MQ-7 for carbon monoxide, MQ-135/MQ-2 for smoke and gases); gas values are "
            "relative to fresh air, not exact ppm. Be honest about that. Use very simple words. "
            f"Write in {language}.")},
        {"role": "user", "content": json.dumps(facts, default=str)},
    ])
    return {"advice": text.strip(), "based_on": facts}
