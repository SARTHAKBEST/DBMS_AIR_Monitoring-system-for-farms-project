"""Pretend to be the ESP32: sends a reading every 5 seconds, exactly like the real board.
Use it to test the backend + dashboard before (or without) the hardware.

    python fake_esp.py
"""
import json
import random
import time
import urllib.request

import config

URL = f"http://127.0.0.1:{config.PORT}/api/readings"


def main():
    print("Sending fake readings to", URL, "(Ctrl+C to stop)")
    co, gas = 420, 450
    while True:
        co = max(0, min(4095, co + random.randint(-25, 25)))
        gas = max(0, min(4095, gas + random.randint(-30, 30)))
        reading = {"device_id": "esp32-fake", "location": "Test bench", "area_type": "other", "temperature_c": round(random.uniform(26, 29), 1),
                   "humidity_pct": round(random.uniform(55, 65), 1), "co_raw": co, "gas_raw": gas}
        req = urllib.request.Request(URL, data=json.dumps(reading).encode(),
                                     headers={"Content-Type": "application/json", "X-Device-Key": config.DEVICE_KEY})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                print(resp.status, resp.read().decode())
        except Exception as exc:  # keep trying, just like the real ESP32
            print("Failed:", exc)
        time.sleep(5)


if __name__ == "__main__":
    main()
