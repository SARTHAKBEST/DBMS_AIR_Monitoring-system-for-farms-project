"""Creates farm_air_sample_7days.csv: a SIMULATED dataset (not real measurements) with the same
columns as the dashboard's CSV export, so it can be imported with backend/import_dataset.py.

7 days x 4 areas, one reading every 10 minutes (4,032 rows), with realistic patterns:
  - day/night temperature and humidity cycle, one rainy day (day 4: cooler, very humid)
  - cattle shed: ammonia from dung -> gas sensor always higher
  - tractor parking & road: carbon monoxide peaks when engines run (8-9 am, 6-7 pm)
  - wheat field: crop-residue burning on day 6 evening -> smoke peak
Run:  python make_sample_dataset.py
"""
import csv
import math
import random
from datetime import datetime, timedelta
from pathlib import Path

AREAS = [  # device_id, area, area_type, temp offset, humidity offset, CO base, gas base
    ("SAMPLE-FIELD", "Wheat field (sample)", "farm", 0.0, 0, 420, 450),
    ("SAMPLE-GREENHOUSE", "Tomato greenhouse (sample)", "greenhouse", 5.0, 16, 430, 480),
    ("SAMPLE-SHED", "Cattle shed (sample)", "cattle_shed", 1.5, 8, 455, 950),
    ("SAMPLE-ROAD", "Tractor parking & road (sample)", "vehicle_area", 1.0, -5, 480, 560),
]


def main():
    rng = random.Random(2026)
    start = datetime(2026, 11, 24, 0, 0, 0)
    out = Path(__file__).with_name("farm_air_sample_7days.csv")
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "time", "area", "area_type", "device_id", "temperature_c", "humidity_pct", "co_raw", "gas_raw"])
        for step in range(7 * 24 * 6):
            t = start + timedelta(minutes=10 * step)
            day, hour = step // 144, t.hour + t.minute / 60
            sun = math.sin((hour - 9) / 24 * 2 * math.pi)
            rainy = day == 3
            for device_id, area, area_type, t_add, h_add, co0, gas0 in AREAS:
                temp = 23 + 7 * sun + t_add * max(sun, 0) * 2 - (4 if rainy else 0) + rng.uniform(-0.6, 0.6)
                hum = 68 - 17 * sun + h_add + (20 if rainy else 0) + rng.uniform(-2.5, 2.5)
                co, gas = co0 + rng.uniform(-30, 30), gas0 + rng.uniform(-40, 40)
                if area_type == "cattle_shed":
                    gas += 120 * max(0, math.sin((hour - 6) / 24 * 2 * math.pi))     # more ammonia when warm
                if area_type == "vehicle_area" and (8 <= hour < 9 or 18 <= hour < 19) and day != 2:          # day 3 = holiday, no tractors
                    co += rng.uniform(750, 1000)
                    gas += rng.uniform(350, 550)
                if area_type == "farm" and day == 5 and 18 <= hour < 20.5:
                    gas += rng.uniform(1300, 1800)
                    co += rng.uniform(400, 700)
                w.writerow([t.strftime("%Y-%m-%d"), t.strftime("%H:%M:%S"), area, area_type, device_id,
                            round(temp, 1), round(max(5, min(99, hum)), 1), int(min(co, 4095)), int(min(gas, 4095))])
    print("wrote", out)


if __name__ == "__main__":
    main()
