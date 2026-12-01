"""Import a dataset CSV into the database (table readings + devices).

    python import_dataset.py                                   -> imports ../datasets/farm_air_sample_7days.csv
    python import_dataset.py path\\to\\file.csv                -> imports your own CSV
    python import_dataset.py file.csv --keep-dates             -> keep the original dates
    python import_dataset.py --remove                          -> delete the SAMPLE-... data again

CSV columns (same as Database tab -> "Download ... CSV"):
    date, time, area, area_type, device_id, temperature_c, humidity_pct, co_raw, gas_raw
Extra columns are ignored; AQI estimate and status are calculated again by the same rules as live data.

By default the dates are SHIFTED so the newest row becomes "now". Then questions like
"today" or "the last 24 hours" in the chatbot find data. Use --keep-dates to keep the real dates
(for example when you re-import your own exported ESP32 data).
"""
import csv
import sys
from datetime import datetime
from pathlib import Path

import database
import server            # re-uses the same checks as data coming from the ESP32

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "datasets" / "farm_air_sample_7days.csv"
NEEDED = ["date", "time", "area", "area_type", "device_id", "temperature_c", "humidity_pct", "co_raw", "gas_raw"]


def _number(text, whole=False):
    text = (text or "").strip()
    if text == "" or text.lower() in ("null", "none", "nan", "-", "—"):
        return None
    return int(float(text)) if whole else float(text)


def load_csv(path, keep_dates=False):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in NEEDED if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing columns {missing}. Needed: {', '.join(NEEDED)}")
        raw = list(reader)
    if not raw:
        raise ValueError(f"{path} has no rows")
    stamps = [datetime.strptime(r["date"].strip() + " " + r["time"].strip()[:8], "%Y-%m-%d %H:%M:%S") for r in raw]
    shift = datetime.now().replace(microsecond=0) - max(stamps) if not keep_dates else None
    good, bad = [], 0
    for r, when in zip(raw, stamps):
        try:
            reading = server.validate_reading({
                "device_id": r["device_id"].strip(), "location": r["area"].strip(),
                "area_type": r["area_type"].strip() or "farm",
                "temperature_c": _number(r["temperature_c"]), "humidity_pct": _number(r["humidity_pct"]),
                "co_raw": _number(r["co_raw"], whole=True), "gas_raw": _number(r["gas_raw"], whole=True)})
        except ValueError:
            bad += 1
            continue
        reading["recorded_at"] = database.now_text(when + shift if shift else when)
        good.append(reading)
    return good, bad


def import_rows(readings):
    """One transaction: devices are created/updated, then all readings are inserted."""
    with database.connect() as con:
        for dev in {r["device_id"]: r for r in readings}.values():
            times = [r["recorded_at"] for r in readings if r["device_id"] == dev["device_id"]]
            con.execute(
                """INSERT INTO devices(device_id, location, area_type, first_seen, last_seen) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(device_id) DO UPDATE SET location = excluded.location, area_type = excluded.area_type,
                     first_seen = MIN(devices.first_seen, excluded.first_seen),
                     last_seen = MAX(devices.last_seen, excluded.last_seen)""",
                (dev["device_id"], dev["location"], dev["area_type"], min(times), max(times)))
        calib = {row["device_id"]: row for row in con.execute("SELECT device_id, co_clean_raw, gas_clean_raw FROM devices")}
        rows = []
        for r in readings:
            c = calib[r["device_id"]]
            co_pct = database.level_pct(r["co_raw"], c["co_clean_raw"])
            gas_pct = database.level_pct(r["gas_raw"], c["gas_clean_raw"])
            score, status = database.classify(co_pct, gas_pct)
            rows.append((r["device_id"], r["recorded_at"], r["temperature_c"], r["humidity_pct"], r["co_raw"], r["gas_raw"],
                         co_pct, gas_pct, score, status))
        con.executemany(
            """INSERT INTO readings(device_id, recorded_at, temperature_c, humidity_pct, co_raw, gas_raw,
                                    co_level_pct, gas_level_pct, air_score, status) VALUES (?,?,?,?,?,?,?,?,?,?)""", rows)
    return len(rows)


def remove_samples():
    with database.connect() as con:
        con.execute("DELETE FROM readings WHERE device_id LIKE 'SAMPLE-%'")
        con.execute("DELETE FROM devices WHERE device_id LIKE 'SAMPLE-%'")


def main(argv):
    database.init_db()
    if "--remove" in argv:
        remove_samples()
        print("Sample dataset removed (your real ESP32 data is kept).")
        return
    files = [a for a in argv if not a.startswith("--")]
    path = Path(files[0]) if files else DEFAULT_FILE
    if path == DEFAULT_FILE:
        remove_samples()                     # importing the sample twice would double it
    readings, bad = load_csv(path, keep_dates="--keep-dates" in argv)
    count = import_rows(readings)
    areas = sorted({r["location"] for r in readings})
    print(f"Imported {count} readings from {path.name} into the database ({len(areas)} areas: {', '.join(areas)}).")
    if bad:
        print(f"Skipped {bad} rows with impossible values (they fail the same checks as ESP32 data).")
    print("Remove the sample later with:  python import_dataset.py --remove")


if __name__ == "__main__":
    main(sys.argv[1:])
