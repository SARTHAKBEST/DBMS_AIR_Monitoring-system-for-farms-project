"""Pretend to be the ESP32, exactly like the real board:
  1. finds the laptop by shouting FARMAIR_DISCOVER on the network (UDP 47800), like the real firmware
  2. sends a reading every 3 seconds with the DEVICE_KEY
Use it to test the backend + dashboard before (or without) the hardware.

    python fake_esp.py
"""
import json
import random
import socket
import time
import urllib.request

import config

DISCOVERY_PORT = 47800


def discover():
    """Same discovery as the real ESP32. Returns the server URL or None."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    sock.settimeout(1.5)
    try:
        for target in ("255.255.255.255", "127.0.0.1"):
            try:
                sock.sendto(b"FARMAIR_DISCOVER", (target, DISCOVERY_PORT))
            except OSError:
                pass
        while True:
            reply, addr = sock.recvfrom(256)
            data = json.loads(reply)
            if data.get("farmair"):
                return f"http://{addr[0]}:{data.get('port', 8000)}/api/readings"
    except (OSError, ValueError):
        return None
    finally:
        sock.close()


def main():
    url = discover()
    if url:
        print("Found the laptop dashboard automatically:", url)
    else:
        url = f"http://127.0.0.1:{config.PORT}/api/readings"
        print("Automatic discovery got no answer, using", url)
    print("Sending a fake reading every 3 seconds (Ctrl+C to stop)")
    co, gas = 420, 450
    while True:
        co = max(0, min(4095, co + random.randint(-25, 25)))
        gas = max(0, min(4095, gas + random.randint(-30, 30)))
        reading = {"device_id": "esp32-fake", "location": "Test bench", "area_type": "other",
                   "temperature_c": round(random.uniform(26, 29), 1), "humidity_pct": round(random.uniform(55, 65), 1),
                   "co_raw": co, "gas_raw": gas}
        req = urllib.request.Request(url, data=json.dumps(reading).encode(),
                                     headers={"Content-Type": "application/json", "X-Device-Key": config.DEVICE_KEY})
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                print(resp.status, resp.read().decode())
        except Exception as exc:  # keep trying, just like the real ESP32
            print("Failed:", exc)
        time.sleep(3)


if __name__ == "__main__":
    main()
