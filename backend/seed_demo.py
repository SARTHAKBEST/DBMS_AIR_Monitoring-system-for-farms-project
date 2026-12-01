"""Put 24 hours of PRETEND readings in the database so you can try the dashboard without hardware.

    python seed_demo.py           -> add demo data (device 'DEMO-ESP32')
    python seed_demo.py --remove  -> delete the demo data again
"""
import math
import random
import sys
from datetime import datetime, timedelta

import database

DEMO_ID = "DEMO-ESP32"


def main():
    database.init_db()
    with database.connect() as con:
        con.execute("DELETE FROM readings WHERE device_id = ?", (DEMO_ID,))
        con.execute("DELETE FROM devices WHERE device_id = ?", (DEMO_ID,))
    if "--remove" in sys.argv:
        print("Demo data removed.")
        return
    rng = random.Random(7)
    start = datetime.now() - timedelta(hours=24)
    rows = []
    for i in range(288):                                  # one reading every 5 minutes
        t = start + timedelta(minutes=5 * i)
        hour = t.hour + t.minute / 60
        temp = 24 + 7 * math.sin((hour - 9) / 24 * 2 * math.pi) + rng.uniform(-0.5, 0.5)
        hum = 70 - 18 * math.sin((hour - 9) / 24 * 2 * math.pi) + rng.uniform(-2, 2)
        smoke = 900 if 18.5 <= hour <= 19.5 else 0       # pretend someone burned crop waste in the evening
        co = int(420 + rng.uniform(-30, 30) + smoke * 0.6)
        gas = int(450 + rng.uniform(-40, 40) + smoke)
        co_pct = database.level_pct(co, None)
        gas_pct = database.level_pct(gas, None)
        score, status = database.classify(co_pct, gas_pct)
        rows.append((DEMO_ID, database.now_text(t), round(temp, 1), round(max(0, min(100, hum)), 1), co, gas,
                     co_pct, gas_pct, score, status))
    with database.connect() as con:
        stamp = database.now_text()
        con.execute("INSERT INTO devices(device_id, location, first_seen, last_seen) VALUES (?, ?, ?, ?)",
                    (DEMO_ID, "Demo field (pretend data)", rows[0][1], rows[-1][1]))
        con.executemany(
            """INSERT INTO readings(device_id, recorded_at, temperature_c, humidity_pct, co_raw, gas_raw,
                                    co_level_pct, gas_level_pct, air_score, status) VALUES (?,?,?,?,?,?,?,?,?,?)""", rows)
    print(f"Added {len(rows)} demo readings for {DEMO_ID}. Remove later with: python seed_demo.py --remove")


if __name__ == "__main__":
    main()
