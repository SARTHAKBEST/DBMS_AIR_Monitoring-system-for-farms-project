# DBMS Air Monitoring System for Farms

An ESP32 reads **temperature + humidity (DHT11)**, **carbon monoxide (MQ-7)** and **smoke/gases (MQ-135 or MQ-2)** and sends them over Wi-Fi every 3 seconds to a laptop.
The laptop stores them in a **SQLite database** and shows them on a **React dashboard**. An **OpenAI assistant** answers questions about the data in plain English (by writing safe, read-only SQL) and gives farm advice.

**🟢 Windows: open [START_HERE.txt](START_HERE.txt) first.**
**🧪 Is everything working? [docs/FINAL_CHECKLIST.md](docs/FINAL_CHECKLIST.md)**: 9 stages, each with what you must see.
**✅ EASIEST: [docs/EASY_SETUP.md](docs/EASY_SETUP.md)**: no code editing. **USB mode**: the laptop reads the ESP32 through its USB cable (no Wi-Fi). Or **Wi-Fi mode**: the ESP32 joins Wi-Fi from your phone ("FarmAir-Setup") and finds the dashboard by itself.
**🔌 Hardware: [docs/BEST_HARDWARE_SETUP.md](docs/BEST_HARDWARE_SETUP.md)**: best wiring with pictures (connection map + breadboard layout), parts list, 8 build steps.
**⭐ For the presentation: [docs/CONNECT_AND_PRESENT.md](docs/CONNECT_AND_PRESENT.md)**: how the files connect, double-click setup, test the chatbot, 5-minute demo script.
**👉 Beginner guide: [docs/GUIDE.md](docs/GUIDE.md)**: the complete step-by-step beginner guide (wiring hole-by-hole, software, OpenAI key, viva notes).
**🧪 Then: [docs/TESTING.md](docs/TESTING.md)**: 5 tests in order (hardware test sketch → software → real ESP32 → OpenAI English→SQL → full demo).

![Connection map](docs/connection_map.png)

![Breadboard wiring](docs/wiring.png)

## Double-click helpers (Windows)
`0_CHECK_MY_PC.bat` (checks everything, writes `check_report.txt`) · `1_SETUP_FIRST_TIME.bat` (install + build + create `.env`) → `2_START_PROJECT.bat` (start + open browser) → `3_LOAD_DEMO_DATA.bat` · `4_FAKE_ESP32_TEST.bat` · `5_RUN_TESTS.bat` · `6_REMOVE_DEMO_DATA.bat` · `7_IMPORT_SAMPLE_DATASET.bat` · `8_ALLOW_FIREWALL.bat` (lets the ESP32 through the Windows Firewall) (7-day dataset in `datasets/`, or drag your own CSV onto it). Mac/Linux: `./setup.sh`, `./start.sh`.

## Features
* **🛡 Prompt-injection & write guardrail:** 6 layers (question checks, SELECT-only, keyword check, READ-ONLY role `ai_reader`, authorizer, limits); every attempt logged in `AI_Query_Audit_Log` with the layer that blocked it.
* **🩹 Self-healing SQL loop:** database errors are fed back to the LLM (or a local column-name fixer offline) and the corrected query re-runs (max 3 attempts); failed and healed queries are shown on screen.
* **📊 Structured data → dashboard:** every SQL answer becomes a chart automatically; pin it to *My dashboard* (table `dashboard_widgets`), which refreshes live. Details: [docs/AI_SAFETY_AND_DASHBOARD.md](docs/AI_SAFETY_AND_DASHBOARD.md)
* Raw readings every 3 s from the ESP32, every one stored in SQLite with date + time; live raw-data table on the dashboard.
* **AI chatbot**: normal English → SQL (OpenAI) → read-only query → table with **Date and Time columns first**, CSV download, SQL shown, follow-up questions; offline fallback to ready-made queries.
* ESP32 local test page (`http://ESP32-IP/`, link printed in the Serial Monitor and shown in the dashboard) with live sensor values and "saved in database" status.
* Real dataset export: Database tab → Download CSV (`/api/export.csv`).
* Areas (farm, greenhouse, cattle shed, vehicle area…) with AQI-style estimates, farm alerts, AI farm advice (English/Hindi/Marathi).

## Folders
```
firmware/hardware_test/hardware_test.ino         upload FIRST: checks sensors/LEDs, prints PASS/FAIL + fix
firmware/farm_air_monitor/farm_air_monitor.ino   ESP32 code (Arduino IDE): reads sensors, sends to laptop
backend/                                         Python server + SQLite (no pip installs needed)
  server.py        web server: ESP32 endpoint, dashboard API, serves the built React app
  database.py      tables, scoring, farm alerts, read-only "safe SQL" runner for the AI
  ai.py            OpenAI: English -> SQL -> answer, and farm advice
  schema.sql       CREATE TABLE statements (devices, readings, AI_Query_Audit_Log) + VIEW area_air_quality
  seed_demo.py     24 h of pretend data for 4 areas (farm, greenhouse, cattle shed, vehicle area)
  fake_esp.py      pretend ESP32 for testing
  import_dataset.py  stores a dataset CSV (datasets/farm_air_sample_7days.csv or your own) in the database
datasets/                                        farm_air_sample_7days.csv (simulated, 4 areas, 4032 rows) + generator
  tests/           python -m unittest discover -s tests -v
frontend/                                        React (Vite) dashboard: index.html, src/*.jsx, src/App.css
docs/                                            CONNECT_AND_PRESENT.md + GUIDE.md + TESTING.md + wiring.svg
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
Open http://localhost:5173. Put your OpenAI key in `backend/.env` (`OPENAI_API_KEY=sk-...`) and restart `server.py` to turn on the AI. Upload the ESP32 sketch unchanged, then set its Wi-Fi from your phone (Wi-Fi "FarmAir-Setup"); it finds the laptop automatically (UDP 47800).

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
