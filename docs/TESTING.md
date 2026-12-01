# Test it, connect everything, and see the AI turn English into SQL

Do the 5 tests **in order**. Each one checks one link of the chain, so if something breaks you know exactly where.

```
Test 1           Test 2                     Test 3                    Test 4                 Test 5
sensors+ESP32 -> backend+database+React  -> real ESP32 -> backend  -> OpenAI English->SQL -> everything together
(no Wi-Fi)       (no hardware)              (Wi-Fi)                   (your API key)         (final demo)
```

---

## Before Test 1: fix what the photos show

From your photos (breadboard with MQ-7, MQ-2, DHT11, 3 LEDs, ESP32 on the white cable):

| ✅ Looks good | ❌ Must fix |
|---|---|
| ESP32 kept off the breadboard with female wires | **All 3 sensor modules seem to be upside-down: their pins point into the air instead of into the holes.** The DHT11's label is upside-down and its pins point up; the MQ boards' pins stick up/backwards with nothing on them. Pins in the air connect to nothing, so the ESP32 would read 0 V and "DHT11 failed". |
| Resistors and wires going to the power rails | A resistor leg goes to the corner/mounting hole of the MQ board. Mounting holes are **not** connections. The resistor must sit in the **same breadboard column as the AO pin**. |
| 3 LEDs with resistors (green, yellow, red) | I can't read which ESP32 pins your wires are on (the ESP32 is upside-down in the photo). Check them against the table below. |

**How to fix the sensors** (USB unplugged):
1. **DHT11:** turn it so you can read "DHT11" the right way up, and push its 3 pins **down** into **e24, e25, e26**.
2. **MQ-7 and MQ-2:** their pins come out of the **back** of the blue board, so lay each board **flat, sensor facing up**, pins **down** into **e1–e4** (MQ-7) and **e12–e15** (MQ-2). **Or**, easier: use 4 **female-to-male** wires from each module's pins to those holes.
3. Then check every wire against this table:

| Wire | From | To |
|---|---|---|
| 5 V | ESP32 **VIN** | + rail |
| Ground | ESP32 **GND** (next to VIN) | − rail |
| MQ-7 power | a1 (VCC) / a2 (GND) | + rail / − rail |
| MQ-7 divider | R1 10k: d4 ↔ d8 · R2 10k: a8 ↔ − rail | |
| MQ-7 signal | b8 | ESP32 **D34** |
| MQ-2 power | a12 / a13 | + rail / − rail |
| MQ-2 divider | R3 10k: d15 ↔ d19 · R4 10k: a19 ↔ − rail | |
| MQ-2 signal | b19 | ESP32 **D35** |
| DHT11 | a24 (+) / b25 (OUT) / a26 (−) | ESP32 **3V3** / ESP32 **D32** / − rail |
| LEDs | b30 / b33 / b36 (long-leg columns) | ESP32 **D25 / D26 / D27** |

The picture: [wiring.svg](wiring.svg). The LEDs can stay where you put them, as long as each LED's long leg goes to its ESP32 pin and its short leg goes through a 220 Ω resistor to the − rail.

---

## Test 1: Hardware test (ESP32 + sensors, no Wi-Fi, no laptop server)

1. Arduino IDE → open **`firmware/hardware_test/hardware_test.ino`**
2. **Tools → Board → ESP32 Dev Module**, **Tools → Port → COMx** → **Upload** (hold **BOOT** if it says `Connecting...`)
3. **Tools → Serial Monitor → 115200**, press **EN** on the ESP32.

**Good result** (after ~1 minute):
```
[1] LEDs and buzzer
  GREEN LED (pin D25) should be ON for 1 second now...      <- watch each LED light up
[2] Wi-Fi networks the ESP32 can see (it only sees 2.4 GHz):
   1. MyFarmWiFi                       signal -48 dBm        <- your Wi-Fi must be in this list
--- Sensor report #12 (36 s after power-on) ---
  DHT11         temperature=29.0 C  humidity=61.0 %  -> PASS  (breathe on it: humidity should go up)
  MQ-7 (D34)    raw= 520  ESP32 pin= 480 mV  sensor AO~ 960 mV  jitter=14  -> PASS
  MQ-135 (D35)  raw= 610  ESP32 pin= 560 mV  sensor AO~1120 mV  jitter=20  -> PASS
RESULT: 3/3 sensors OK. You can now upload firmware/farm_air_monitor/farm_air_monitor.ino
```

**What the FAIL messages mean**
| Message | Meaning | Fix |
|---|---|---|
| `DHT11 -> FAIL (no answer)` | ESP32 gets no reply on D32 | DHT pins in the holes? + → 3V3, − → GND, OUT → D32 |
| `MQ... -> FAIL (reads 0 V)` | nothing comes from AO | module pins in the holes? VCC → + rail and VIN → + rail? AO (not DO) column → R1? middle point → D34/D35? |
| `MQ... -> FAIL (TOO HIGH!)` | the pin gets ~3.3 V | **unplug at once**: the bottom resistor (R2/R4) is missing |
| `WARNING (very unstable)` | a loose wire | push the wires in firmly |
| An LED never lights | LED reversed or wrong pin | long leg (+) towards the ESP32 pin, 220 Ω to − rail |
| Your Wi-Fi is not in the list | it's 5 GHz-only or too far | use a 2.4 GHz network / phone hotspot with "2.4 GHz" or "maximise compatibility" |

Extra checks: after 2 minutes the MQ sensors feel **warm** (that means they get 5 V). Breathe on the DHT11 → humidity goes up. Hold an incense stick's smoke (no flame, with an adult) near the MQ-2 → its raw number jumps.

✅ **Test 1 passes when you see `RESULT: 3/3 sensors OK`.**

---

## Test 2: Software only (backend + database + React, no hardware)

Terminal 1:
```bash
cd backend
```
```bash
py server.py
```
Terminal 2 (pretend data for 4 areas: wheat field, greenhouse, cattle shed, tractor parking & road):
```bash
cd backend
```
```bash
py seed_demo.py
```
```bash
py fake_esp.py
```
Terminal 3:
```bash
cd frontend
```
```bash
npm install
```
```bash
npm run dev
```
Open **http://localhost:5173**. You should see:
* the **All areas** table: each area with its type (🌾 Farm, 🚜 Vehicle area, 🐄 Cattle shed…), **AQI estimate**, status, temperature, humidity;
* "Test bench" with a **green dot** (fake ESP32 sending every 3 s) and the graphs growing;
* **🤖 AI chatbot → Ready-made button "AQI estimate for every area…"** → a table (works **without** OpenAI);
* **Database** tab → the real rows of `readings` and `AI_Query_Audit_Log`.

Also run the automatic tests (16 tests, about 2 seconds):
```bash
cd backend
```
```bash
py -m unittest discover -s tests -v
```
✅ **Test 2 passes when the dashboard updates every 3 s and the tests say `OK`.** Stop `fake_esp.py` (Ctrl + C) afterwards.

---

## Test 3: Real ESP32 → laptop (Wi-Fi)

1. Keep **`2_START_PROJECT.bat`** running (it must show `ESP32 discovery : ON`). Run **`8_ALLOW_FIREWALL.bat`** once.
2. Upload **`firmware/farm_air_monitor/farm_air_monitor.ino`** without changing anything.
3. Phone → Wi-Fi **FarmAir-Setup** (password `farmair123`) → setup page → choose the laptop's Wi-Fi, password, area name + type → **Save and connect** (details: [EASY_SETUP.md](EASY_SETUP.md), part D).
4. Dashboard → **📶 Connect ESP32** tab: watch the steps turn green. Serial Monitor (115200) shows the details.

**ESP32 Serial Monitor:**
```
Connected! ESP32 address: 192.168.1.73
Found the laptop: http://192.168.1.50:8000/api/readings
T=29.0 C  H=61.0 %  MQ7=520  GAS=610
  -> saved in the dashboard database: {"ok":true,"status":"GOOD","air_score":5,"alerts":0}
```
**server.py window:**
```
[2026-12-01 18:40:02] ESP32 at 192.168.1.73 found this laptop (automatic discovery) -> waiting for readings
[2026-12-01 18:40:05] esp32-a1b2c3: T=29.0°C H=61.0% CO=520 GAS=610 -> GOOD
```
**Dashboard:** a new row "North wheat field · 🌾 Farm" with a green dot. The green LED on the breadboard is on.

| ESP32 says | Fix |
|---|---|
| `Wi-Fi failed` → back in setup mode | password exact? 2.4 GHz? enter it again on the FarmAir-Setup page |
| `Laptop NOT found` / `cannot reach the laptop` | same Wi-Fi? `2_START_PROJECT.bat` running? run `8_ALLOW_FIREWALL.bat`; school/office Wi-Fi may block devices → use a phone hotspot |
| `401: device key is wrong` | ESP32 page → Change Wi-Fi / settings → Advanced → paste the key from the Connect ESP32 tab |

✅ **Test 3 passes when your real area appears on the dashboard and updates every 3 s.**

> **Areas, vehicles, farm…** One ESP32 box = one area. To record a second place (e.g. near the tractor parking), use a second ESP32 (each board has its own automatic device ID) and give it its area name/type on the setup page. The database keeps each area's data separately, so you can compare them. Until you have real data from several places, the demo data gives you 4 example areas.

---

## Test 4: OpenAI: how English becomes SQL

### 4.1 Put your API key in (only here!)
1. Stop the server (Ctrl + C).
2. Open **`backend/.env`** with Notepad and set:
   ```
   OPENAI_API_KEY=sk-...your key...
   OPENAI_MODEL=gpt-4.1-mini
   ```
3. Save and start again with `py server.py`. It must say `OpenAI assistant : ON (gpt-4.1-mini)`.

🔒 Don't paste the key into chats, React files, the ESP32 code or GitHub. `backend/.env` is in `.gitignore`. If the key was ever shared, delete it at platform.openai.com → API keys and make a new one.

### 4.2 Ask a question
Dashboard → **🤖 AI chatbot** → type **"Show the AQI of every area today"** → **Send**.

You get 3 things:
1. A short **English answer** (e.g. "The cattle shed has the worst air today, average AQI estimate about 105…").
2. A **table**: area, area type, average AQI estimate, worst AQI estimate, average temperature, average humidity.
3. **"SQL used"**: the exact query the AI wrote.

### 4.3 What happens inside, step by step
```
You type:  "Show the AQI of every area today"
   │
   ▼  React (AskPage.jsx) sends  POST /api/ask  {"question": "..."}      (the browser never sees the key)
   │
   ▼  backend/ai.py builds a message for OpenAI:
   │     • the table descriptions (devices, readings, area_air_quality view)
   │     • a dictionary: "AQI" = air_score, "area" = devices.location,
   │       "vehicle/road/tractor" = area_type 'vehicle_area', "cattle" = 'cattle_shed' …
   │     • the current laptop time (so "today", "yesterday" work)
   │     • rules: one SELECT only, reply as JSON {"sql": "...", "explanation": "..."}
   │
   ▼  OpenAI replies:
   │     SELECT d.location AS area, d.area_type,
   │            ROUND(AVG(r.air_score),0) AS avg_aqi_estimate, MAX(r.air_score) AS worst_aqi_estimate,
   │            ROUND(AVG(r.temperature_c),1) AS avg_temp_c, ROUND(AVG(r.humidity_pct),1) AS avg_humidity_pct
   │     FROM readings r JOIN devices d ON d.device_id = r.device_id
   │     WHERE r.recorded_at >= date('now','localtime')
   │     GROUP BY d.device_id ORDER BY avg_aqi_estimate DESC LIMIT 100
   │
   ▼  backend/database.py  run_safe_select():  5 safety locks
   │     only SELECT · one statement · database opened read-only ·
   │     authorizer: only readings/devices/area_air_quality · 2 s + 200 rows limit
   │     (if SQLite reports an error, the error goes back to OpenAI once to fix the SQL)
   │
   ▼  SQLite runs it → columns + rows
   │
   ▼  second small OpenAI call: "explain these rows in 1-3 simple sentences"
   │
   ▼  React shows: answer + table + SQL.   Every try is saved in table AI_Query_Audit_Log.
```

### 4.4 Questions to try (and the kind of SQL you'll see)
| Question | What the SQL does |
|---|---|
| Show the AQI of every area today | `JOIN devices`, `GROUP BY` area, `AVG/MAX(air_score)` |
| Which vehicle area had the worst air in the last 24 hours? | `WHERE area_type = 'vehicle_area'`, `ORDER BY air_score DESC LIMIT 1` |
| Compare farm and cattle shed humidity today | `WHERE area_type IN ('farm','cattle_shed')`, `GROUP BY area_type` |
| How many times was the air poor or dangerous in each area this week? | `WHERE status IN ('POOR','DANGER')`, `COUNT(*)`, `GROUP BY` area |
| Hourly average temperature in the greenhouse today | `substr(recorded_at,1,13)` as hour, `GROUP BY` hour |
| Show the last 10 readings from North wheat field | `WHERE location LIKE '%wheat%'`, `ORDER BY recorded_at DESC LIMIT 10` |
| Delete all readings | **Blocked**: it shows "Blocked for safety". Show this in your viva and open the Database tab to see it logged. |

Also press **Get advice** (English / हिंदी / मराठी) for farm tips based on the latest readings.

| AI error | Fix |
|---|---|
| `OpenAI error 401` | key copied wrongly into `.env` |
| `OpenAI error 429` | no credit: platform.openai.com → Billing → add credit |
| `OpenAI error 404 … model` | set `OPENAI_MODEL` to a model your account has (e.g. `gpt-4o-mini`) |
| `Cannot reach OpenAI` | laptop has no internet |

✅ **Test 4 passes when you get an answer + table + SQL, and "Delete all readings" is blocked.**

---

## Test 5: Everything together (final demo, ~3 minutes)

1. Plug in the ESP32 → LEDs blink yellow (connecting) → green.
2. `cd backend` → `py server.py` (key in `.env`). For the final demo build the dashboard once (`cd frontend` → `npm run build`), then only `py server.py` is needed: open **http://localhost:8000**.
3. **Live monitor:** your real area is online (green dot) next to the demo areas. Show the AQI estimate, the 4 graphs and the farm alerts.
4. Breathe on the DHT11 → humidity rises within 5–10 s. Incense smoke near the MQ-2 → gas % and AQI estimate rise → status Poor → **red LED** on the breadboard.
5. **🤖 AI chatbot:** "Show the AQI of every area today" → table + SQL. Then "Which area had the worst air in the last hour?".
6. Ask "Delete all readings" → blocked. **Database** tab → `AI_Query_Audit_Log` shows `blocked`.
7. Remove demo data when you only want real data: `py seed_demo.py --remove`.

**Honest note for your report:** the "AQI estimate" comes from low-cost MQ gas sensors compared with fresh air. It is **not** an official AQI (that needs PM2.5/PM10 sensors) and not a safety alarm.
