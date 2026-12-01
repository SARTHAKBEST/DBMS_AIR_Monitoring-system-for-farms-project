# DBMS Air Monitoring System for Farms

An ESP32 reads **temperature + humidity (DHT11)**, **carbon monoxide (MQ-7)** and **smoke/gases (MQ-135 or MQ-2)** and sends them over Wi-Fi every 5 seconds to a laptop.
The laptop stores them in a **SQLite database** and shows them on a **React dashboard**. An **OpenAI assistant** answers questions about the data in plain English (by writing safe, read-only SQL) and gives farm advice.

**👉 Start here: [docs/GUIDE.md](docs/GUIDE.md)**: the complete step-by-step beginner guide (wiring hole-by-hole, software, OpenAI key, viva notes).
**🧪 Then: [docs/TESTING.md](docs/TESTING.md)**: 5 tests in order (hardware test sketch → software → real ESP32 → OpenAI English→SQL → full demo).

![Breadboard wiring](docs/wiring.svg)

## Folders
```
firmware/hardware_test/hardware_test.ino         upload FIRST: checks sensors/LEDs, prints PASS/FAIL + fix
firmware/farm_air_monitor/farm_air_monitor.ino   ESP32 code (Arduino IDE): reads sensors, sends to laptop
backend/                                         Python server + SQLite (no pip installs needed)
  server.py        web server: ESP32 endpoint, dashboard API, serves the built React app
  database.py      tables, scoring, farm alerts, read-only "safe SQL" runner for the AI
  ai.py            OpenAI: English -> SQL -> answer, and farm advice
  schema.sql       CREATE TABLE statements (devices, readings, ai_query_log) + VIEW area_air_quality
  seed_demo.py     24 h of pretend data for 4 areas (farm, greenhouse, cattle shed, vehicle area)
  fake_esp.py      pretend ESP32 for testing
  tests/           python -m unittest discover -s tests -v
frontend/                                        React (Vite) dashboard: index.html, src/*.jsx, src/App.css
docs/                                            GUIDE.md + TESTING.md + wiring.svg
```

## Wiring summary
| ESP32 pin | Goes to |
|---|---|
| VIN | breadboard **+ rail** (5 V for MQ heaters) |
| GND | breadboard **− rail** |
| D34 | MQ-7 **AO** through a 10k/10k divider (middle point) |
| D35 | MQ-135/MQ-2 **AO** through a 10k/10k divider (middle point) |
| D32 | DHT11 **OUT/DATA** |
| 3V3 | DHT11 **+** |
| D25 / D26 / D27 | optional green / yellow / red LED (220 Ω to −) |
| D13 | optional buzzer through an NPN transistor |

Sensor pins must go **down into the holes** (MQ boards lie flat, sensor up; or use female-to-male wires). MQ modules' **VCC → + rail (5 V)**, **GND → − rail**, **DO unused**. Never connect a 5 V MQ **AO** directly to the ESP32.

## Quick start (Windows)
```bash
cd backend
```
```bash
py server.py
```
```bash
cd frontend
```
```bash
npm install
```
```bash
npm run dev
```
Open http://localhost:5173. Put your OpenAI key in `backend/.env` (`OPENAI_API_KEY=sk-...`) and restart `server.py` to turn on the AI. Flash the ESP32 with the 4 values printed by `server.py` (Wi-Fi name, password, SERVER_URL, DEVICE_KEY).

## API
| Method | Path | Who | What |
|---|---|---|---|
| POST | `/api/readings` | ESP32 (header `X-Device-Key`) | `{"device_id","location","area_type","temperature_c","humidity_pct","co_raw","gas_raw"}` → `{"status":"GOOD",...}` |
| GET | `/api/dashboard?device_id=` | dashboard | latest reading, last 120 readings, 24 h stats, alerts |
| GET | `/api/readings?limit=50` | dashboard | newest rows |
| GET/POST | `/api/quick` | dashboard | ready-made SQL questions (no AI) |
| POST | `/api/ask` | dashboard | `{"question": "..."}` → SQL, rows, English answer |
| POST | `/api/advice` | dashboard | `{"language": "English"/"Hindi"/"Marathi"}` |
| POST | `/api/calibrate` | dashboard | `{"device_id": "..."}` → saves fresh-air baseline |
| GET | `/api/ai-log` | dashboard | audit log of AI SQL attempts |

Dashboard endpoints only answer requests from the laptop itself, unless `DASHBOARD_ON_LAN=yes`.

> Gas values are relative to fresh air (low-cost MQ sensors), **not** an official AQI and not a life-safety alarm.
