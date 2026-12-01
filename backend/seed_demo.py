"""Put 24 hours of PRETEND readings for 4 different areas in the database, so you can try the
dashboard and the AI assistant without hardware.

    python seed_demo.py           -> add demo data (device ids start with DEMO-)
    python seed_demo.py --remove  -> delete all demo data again (your real ESP32 data is kept)

Areas:
    DEMO-FIELD      North wheat field          farm          clean air, normal day/night cycle
    DEMO-GREENHOUSE Tomato greenhouse          greenhouse    hot and very humid at midday
    DEMO-SHED       Cattle shed                cattle_shed   ammonia from dung -> gas sensor higher all day
    DEMO-ROAD       Tractor parking / road     vehicle_area  carbon monoxide peaks at 8-9 am and 6-7 pm (engines)
"""
import math
import random
import sys
from datetime import datetime, timedelta

import database

AREAS = [
    # device_id,        location,                   area_type,     temp+, hum+, base CO, base gas
    ("DEMO-FIELD",      "North wheat field",        "farm",         0.0,   0,   420,  450),
    ("DEMO-GREENHOUSE", "Tomato greenhouse",        "greenhouse",   5.0,  18,   430,  480),
    ("DEMO-SHED",       "Cattle shed",              "cattle_shed",  1.5,   8,   450,  950),
    ("DEMO-ROAD",       "Tractor parking & road",   "vehicle_area", 1.0,  -5,   480,  560),
]


def remove():
    with database.connect() as con:
        con.execute("DELETE FROM readings WHERE device_id LIKE 'DEMO-%'")
        con.execute("DELETE FROM devices WHERE device_id LIKE 'DEMO-%'")


def main():
    database.init_db()
    remove()
    if "--remove" in sys.argv:
        print("Demo data removed.")
        return
    rng = random.Random(7)
    start = datetime.now() - timedelta(hours=24)
    total = 0
    for device_id, location, area_type, temp_add, hum_add, co_base, gas_base in AREAS:
        rows = []
        for i in range(288):                                 # one reading every 5 minutes
            t = start + timedelta(minutes=5 * i)
            hour = t.hour + t.minute / 60
            day = math.sin((hour - 9) / 24 * 2 * math.pi)    # warm afternoon, cool night
            temp = 24 + 7 * day + temp_add * max(day, 0) * 2 + rng.uniform(-0.5, 0.5)
            hum = 70 - 18 * day + hum_add + rng.uniform(-2, 2)
            co, gas = co_base + rng.uniform(-30, 30), gas_base + rng.uniform(-40, 40)
            if area_type == "vehicle_area" and (8 <= hour <= 9 or 18 <= hour <= 19):
                co += 900                                    # engines running
                gas += 500
            if area_type == "farm" and 18.5 <= hour <= 19.5:
                gas += 700                                   # someone burned crop waste
            co, gas = int(min(co, 4095)), int(min(gas, 4095))
            co_pct, gas_pct = database.level_pct(co, None), database.level_pct(gas, None)
            score, status = database.classify(co_pct, gas_pct)
            rows.append((device_id, database.now_text(t), round(temp, 1), round(max(0, min(100, hum)), 1),
                         co, gas, co_pct, gas_pct, score, status))
        with database.connect() as con:
            con.execute("INSERT INTO devices(device_id, location, area_type, first_seen, last_seen) VALUES (?, ?, ?, ?, ?)",
                        (device_id, location + " (demo)", area_type, rows[0][1], rows[-1][1]))
            con.executemany(
                """INSERT INTO readings(device_id, recorded_at, temperature_c, humidity_pct, co_raw, gas_raw,
                                        co_level_pct, gas_level_pct, air_score, status) VALUES (?,?,?,?,?,?,?,?,?,?)""", rows)
        total += len(rows)
    print(f"Added {total} demo readings for {len(AREAS)} areas. Remove later with: python seed_demo.py --remove")


if __name__ == "__main__":
    main()
