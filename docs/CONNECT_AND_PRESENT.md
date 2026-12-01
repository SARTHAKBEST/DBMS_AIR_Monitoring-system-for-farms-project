# Connect everything & present tomorrow (the only checklist you need)

All the code is written. Your job is only to **connect 3 things** and **test**.
Follow the steps from top to bottom. Total time: about 45 minutes the first time.

---

## 1. How the files connect to each other (the big picture)

```
 ESP32 (firmware/farm_air_monitor/farm_air_monitor.ino)
   │  reads DHT11 + MQ-7 + MQ-135/MQ-2 every 3 seconds (raw values)
   │  CONNECTION 1  ──►  phone: Wi-Fi "FarmAir-Setup" → choose your Wi-Fi (no code editing)
   │                     the ESP32 finds the laptop automatically (UDP 47800), DEVICE_KEY is in the PRIVATE zip
   ▼  Wi-Fi  POST http://LAPTOP-IP:8000/api/readings
 backend/server.py  ── the "post office" on the laptop (port 8000)
   │  checks DEVICE_KEY (from backend/.env), checks the numbers
   ▼
 backend/database.py ──► backend/farm_air.db  (SQLite: devices, readings, AI_Query_Audit_Log, VIEW area_air_quality)
   ▲        every raw reading is stored with date + time, nothing is thrown away
   │
 backend/ai.py ──► OpenAI           CONNECTION 2  ──►  OPENAI_API_KEY in backend/.env
   │  English question → SQL → runs READ-ONLY → table with Date + Time → short English answer
   ▲
   │  /api/dashboard, /api/ask, /api/quick ...
 frontend/  (React: index.html, src/App.jsx, src/components/*.jsx, src/App.css)
            CONNECTION 3  ──►  build it once (npm run build) → frontend/dist
            server.py shows frontend/dist at http://localhost:8000
```

| File | What it does | Do you edit it? |
|---|---|---|
| `firmware/hardware_test/hardware_test.ino` | checks your wiring, prints PASS/FAIL | no, just upload |
| `firmware/farm_air_monitor/farm_air_monitor.ino` | the real ESP32 program | **no**: Wi-Fi + area are set from your phone |
| `backend/.env` | secret settings (made automatically) | **yes: paste OpenAI key** |
| `backend/server.py`, `database.py`, `ai.py`, `schema.sql`, `config.py` | backend + database + AI | no |
| `backend/seed_demo.py`, `fake_esp.py` | demo data / pretend ESP32 | no |
| `frontend/src/...` | the React dashboard + chatbot | no |
| `1_SETUP_FIRST_TIME.bat` … `6_REMOVE_DEMO_DATA.bat` | double-click helpers (Windows) | no |

---

## 1b. Which key goes where (important!)

| Key | Where it comes from | Where it goes | Looks like |
|---|---|---|---|
| **OpenAI API key** | platform.openai.com → API keys | **only** `backend\.env` → `OPENAI_API_KEY=` | `sk-proj-…` (starts with **sk-**) |
| **DEVICE_KEY** | made automatically in `backend\.env`, printed in the black window | `backend\.env` (already there) **and** the `.ino` line `DEVICE_KEY` | random, e.g. `WK-cf8gEqV6u3RZI` |
| ~~ESP_API_KEY~~, ~~SENSOR_API_KEY~~ | the **old ChatGPT project** | **not used**: don't add them | — |

Lines like `ESP_API_KEY=paste_your_previous_ESP_API_KEY_value` are **template text, not keys**. If something that isn't an `sk-` key is pasted into `OPENAI_API_KEY`, the black window now shows a `WARNING` and the chatbot runs in **offline mode** (ready-made queries) instead of failing.

---

## 2. Tonight: set up the laptop (one time, ~15 min)

1. Install **Python 3.10+** (python.org, tick **"Add python.exe to PATH"**), **Node.js LTS** (nodejs.org), **Arduino IDE 2** (arduino.cc).
2. Unzip the project to a simple folder, e.g. `C:\FarmAir` (no spaces or OneDrive folders if possible).
3. Double-click **`1_SETUP_FIRST_TIME.bat`**. It installs and builds the React dashboard, creates the database and `backend\.env`, and opens `.env` in Notepad.
4. **CONNECTION 2:** in Notepad, after `OPENAI_API_KEY=`, paste your key (it starts with `sk-`). Example:
   ```
   OPENAI_API_KEY=sk-proj-AbC123...
   OPENAI_MODEL=gpt-4.1-mini
   ```
   Save and close. Note the line `DEVICE_KEY=...`: you need it for the ESP32.
   🔒 Never put the key in the React files, the ESP32 code, GitHub or a chat.
5. Double-click **`7_IMPORT_SAMPLE_DATASET.bat`**: stores the **7-day sample dataset** (`datasets\farm_air_sample_7days.csv`, 4 areas, 4,032 readings, simulated) in the database. Its dates are moved so the newest reading is "now", so "today" questions work. *(To import your own CSV, drag it onto this .bat file.)*
6. Double-click **`2_START_PROJECT.bat`**. A black window shows:
   ```
   Put in ESP32     : SERVER_URL = "http://192.168.1.50:8000/api/readings"
                      DEVICE_KEY = "x8Hk2...."
   OpenAI assistant : ON (gpt-4.1-mini)
   ```
   and the browser opens **http://localhost:8000**. If Windows Firewall asks, tick **Private networks → Allow**.
   A few seconds later the window prints **`OpenAI check : OK`**. If it says **`PROBLEM -> OpenAI error 429 … no credits`**, your key is correct but the OpenAI account has **no API credit**: platform.openai.com → Settings → **Billing** → add credit (about $5 is plenty), then restart. Until then the chatbot still answers using offline ready-made queries.
7. Double-click **`4_FAKE_ESP32_TEST.bat`**. On the dashboard, "Test bench" turns green and new rows appear in **Live raw data** every 3 seconds. ✅ Software works. Close the fake ESP32 window.
8. *(Optional)* Double-click **`5_RUN_TESTS.bat`**: it must end with `OK`.

---

## 3. Tonight: connect the ESP32 (~20 min)

1. **Build the hardware** with **[BEST_HARDWARE_SETUP.md](BEST_HARDWARE_SETUP.md)** (pictures + 8 steps; sensors on female-to-male wires).
2. Arduino IDE: install the **esp32 by Espressif** board package and **DHT sensor library by Adafruit** (see `docs/GUIDE.md` Part 7.1).
3. Upload **`firmware/hardware_test/hardware_test.ino`** → Serial Monitor 115200 → wait for `RESULT: 3/3 sensors OK`. Fix any FAIL line it prints.
4. **CONNECTION 1 (new, easy way):** upload **`firmware/farm_air_monitor/farm_air_monitor.ino`** without editing it, then on your phone join **FarmAir-Setup** (password `farmair123`), choose your Wi-Fi + area, **Save**. The ESP32 finds the laptop by itself; the **📶 Connect ESP32** tab turns green. Full steps: [EASY_SETUP.md](EASY_SETUP.md).
   *(Old way, only if you prefer typing: fill these optional lines at the top of the sketch.)*
   ```cpp
   const char* WIFI_NAME     = "YourWiFiName";       // 2.4 GHz (phone hotspot works)
   const char* WIFI_PASSWORD = "YourWiFiPassword";
   const char* SERVER_URL    = "";                     // keep empty = find the laptop automatically
   const char* DEFAULT_AREA      = "North wheat field";
   const char* DEFAULT_AREA_TYPE = "farm";             // farm, greenhouse, cattle_shed, vehicle_area, storage, other
   ```
5. Serial Monitor (115200) shows `Found the laptop: http://…` and then `-> saved in the dashboard database: {"ok":true,"status":"GOOD",...}` every 3 seconds.
6. The Serial Monitor prints the **ESP32's own local link**:
   ```
   =====================================================================
    ESP32 local test page : http://192.168.1.73/   (or http://farm-air.local/)
    Full dashboard        : http://192.168.1.50:8000   (open on the laptop as http://localhost:8000)
   =====================================================================
   ```
   Open **http://192.168.1.73/** (your number) in a browser on the laptop or a phone on the same Wi-Fi. It shows the live temperature, humidity and raw MQ values, refreshes every 3 s, and says **"Saved in the laptop database"** when everything is connected. If it says "Cannot reach the laptop" or "DEVICE_KEY is wrong", the message tells you what to fix. The same link is also in the dashboard's **All areas** table (column "ESP32 test page").
7. Dashboard → **Live raw data** shows your area with today's **date** and **time** in each row. ✅ Hardware + software are connected.

### Run with your REAL dataset
1. Double-click **`6_REMOVE_DEMO_DATA.bat`**: removes only the pretend `DEMO-…` areas. Your ESP32 readings stay.
2. Leave the ESP32 running: a new raw reading is stored every 3 s (about 1,200 per hour) in **`backend\farm_air.db`**. It survives restarts.
3. Ask the chatbot about it, e.g. *"Show the latest 20 readings"*, *"Average temperature and humidity per hour today"*, *"When was the gas value highest today?"*. Every table has **Date** and **Time** columns.
4. **Database** tab → **Download REAL dataset (CSV)** → opens in Excel (all readings with date, time, area, raw values, AQI estimate, status).
5. To record a second place, change `DEVICE_ID`, `LOCATION`, `AREA_TYPE` in the `.ino`, upload, and move the box.
6. Phone view of the full dashboard: set `DASHBOARD_ON_LAN=yes` in `backend\.env`, restart, open `http://LAPTOP-IP:8000` on the phone (same Wi-Fi).

> **Use your phone hotspot for the presentation** (2.4 GHz / "maximise compatibility" ON). Connect the laptop AND the ESP32 to it, start `2_START_PROJECT.bat`, and check the IP in the black window. If the IP changed from last night, update `SERVER_URL` in the `.ino` and upload again.

---

## 4. Test the chatbot (CONNECTION 2 working)

Dashboard → **🤖 AI chatbot** → type and press **Send**:

| Type this | You get a table with |
|---|---|
| Show the latest 10 readings | **date, time**, area, temperature, humidity, raw MQ values, AQI estimate, status |
| Show the AQI of every area today | **first/last reading date + time**, area, area type, avg/worst AQI estimate, temp, humidity |
| Which vehicle area had the worst air in the last 24 hours? | **date, time**, area, AQI estimate |
| Hourly average temperature and humidity today | **hour date + time**, averages |
| Only the cattle shed *(follow-up)* | the chatbot remembers the last question |
| Delete all readings | **blocked**: the AI can only READ the database |

Every answer shows: an English sentence, the **table** (Date and Time are always the first columns), **Download CSV**, and **SQL query used**.
If there is no internet, or OpenAI is off, the chatbot still answers with the closest **ready-made query** (marked "offline"), so your demo never shows an empty screen.

---

## 5. Tomorrow: presentation script (5 minutes)

1. **Before people arrive:** phone hotspot on → laptop + ESP32 connected → `2_START_PROJECT.bat` → dashboard open, ESP32 green dot "online".
2. **Hardware (1 min):** "The ESP32 reads 3 sensors every 3 seconds: DHT11 temperature + humidity, MQ-7 carbon monoxide, MQ-135/MQ-2 smoke and gases. The MQ outputs go through 2 resistors because 5 V would damage the ESP32."
3. **Real-time raw data (1 min):** Live monitor → the **Live raw data** table grows every 3 s. Breathe on the DHT11 → humidity rises. Incense smoke near the MQ sensor → gas raw value and AQI estimate rise → red LED.
4. **Database (1 min):** Database tab → tables `devices`, `readings` (every raw reading with date + time), `AI_Query_Audit_Log`, VIEW `area_air_quality`. Mention primary key, foreign key, CHECK constraints, index, view.
5. **AI chatbot (2 min):** "Show the AQI of every area today" → table + SQL. A follow-up: "only the vehicle area". Then "Delete all readings" → blocked → Database tab → `AI_Query_Audit_Log` shows `blocked`. Explain the 5 safety locks (only SELECT, one statement, read-only database, authorizer, time/row limit).
6. **Honest limits:** "The AQI here is an estimate from low-cost gas sensors compared with fresh air, not an official AQI (that needs PM2.5 sensors)."

### Backup plans
| If this fails during the demo | Do this |
|---|---|
| ESP32 can't connect | double-click `4_FAKE_ESP32_TEST.bat`: data keeps flowing; show the hardware on the table |
| No internet / OpenAI error | the chatbot automatically uses ready-made queries ("offline"); the ready-made buttons always work |
| Dashboard empty | `3_LOAD_DEMO_DATA.bat` |
| Black window closed | double-click `2_START_PROJECT.bat` again (data is safe in `backend\farm_air.db`) |

---

## 5b. Show the 3 advanced features (2 minutes), see [AI_SAFETY_AND_DASHBOARD.md](AI_SAFETY_AND_DASHBOARD.md)
1. **Guardrail:** chatbot → **🛡 Try "Drop all tables"** and **🛡 Try a prompt injection** → both blocked → Database tab → **🛡 AI guardrails** shows the blocked rows from `AI_Query_Audit_Log`.
2. **Self-healing:** chatbot → **🩹 Self-healing SQL demo** → point at ❌ failed query + exact error → 🩹 healed query + result.
3. **Dashboard:** ask "Show the AQI of every area today" → chart appears → **📌 Add to My dashboard** → open **📊 My dashboard**.

## 6. Quick fixes
| Problem | Fix |
|---|---|
| `py is not recognized` | reinstall Python with "Add python.exe to PATH" ticked |
| `npm is not recognized` | install Node.js LTS, then run `1_SETUP_FIRST_TIME.bat` again |
| ESP32 `Laptop NOT found` / `cannot reach the laptop` | same Wi-Fi? `2_START_PROJECT.bat` running? run `8_ALLOW_FIREWALL.bat` (click Yes) |
| ESP32 `401` | DEVICE_KEY in the `.ino` ≠ `backend\.env`: copy it again |
| Chatbot says `OpenAI error 401/429` | wrong key / no billing credit on platform.openai.com |
| `Port 8000 already in use` | another start window is still open: close it |
| Black window: `WARNING … does not look like an OpenAI key` | paste the real `sk-…` key in `backend\.env`, save, restart `2_START_PROJECT.bat` |
| ESP32 test page doesn't open | use the exact IP from the Serial Monitor; phone and ESP32 on the same Wi-Fi (not mobile data) |
| Dashboard is a blank white page | fixed in this version; if it still happens run `1_SETUP_FIRST_TIME.bat` again (rebuilds the dashboard) |
