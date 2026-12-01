# Final checklist: is everything working together?

Do the stages **in order**. Each one tests one link of the chain, so if a check fails you know exactly where the problem is.
Tick ☐ → ☑ as you go. "✅ PASS when…" tells you what you must see.

```
Stage 1 PC  →  2 software  →  3 sensors  →  4 ESP32 ⇄ laptop (USB)  →  5 live sensor tests  →  6 database  →  7 chatbot  →  8 restart/unplug  →  9 presentation
```

---

## Stage 0: Preparation (5 min)
☐ Use the **PRIVATE** ZIP (it has your OpenAI key and the matching device key).
☐ Right-click the ZIP → Properties → tick **Unblock** → OK → right-click → **Extract All…** → `C:\FarmAir`.
☐ Open `C:\FarmAir\Farm_Air_Monitor`. Close any old black server window and the Arduino Serial Monitor.

## Stage 1: Is the PC ready? (1 min)
☐ Double-click **`1_SETUP_FIRST_TIME.bat`** (only once) → ends with **SETUP DONE** → close Notepad.
☐ Double-click **`0_CHECK_MY_PC.bat`** → `check_report.txt` opens.
✅ PASS when the report ends with **`RESULT: everything looks OK.`**, shows `pyserial installed`, and lists a **COM port** while the ESP32 is plugged in.
❌ Otherwise: do the **FIX** written under each PROBLEM line.

## Stage 2: Does the software work alone? (3 min)
☐ Double-click **`5_RUN_TESTS.bat`**.
✅ PASS when the last line says **`OK`** (on Windows: `OK (skipped=1)`; one test needs Linux).
☐ Double-click **`2_START_PROJECT.bat`**. The black window shows:
```
 Farm Air Monitor backend is running
   ESP32 by USB     : ON - plug the ESP32 into this laptop by USB ...
   OpenAI check     : OK - key works ...        (or PROBLEM -> 429 = no credit, see Stage 7)
```
✅ PASS when the browser opens **http://localhost:8000** and all 4 tabs open (Live monitor, AI chatbot, Database, Connect ESP32).
☐ Double-click **`4_FAKE_ESP32_TEST.bat`** (pretend ESP32).
✅ PASS when **Live raw data** gets a "Test bench" row every 3 s with date + time. Close the fake ESP32 window afterwards.
☐ **Close the black server window** now (Stage 3 needs the USB port).

## Stage 3: Do the sensors work? (3 min)
☐ Arduino IDE → open **`firmware\hardware_test\hardware_test.ino`** → Board **ESP32 Dev Module**, Port **COMx** → **Upload** (hold BOOT if stuck at `Connecting...`).
☐ **Tools → Serial Monitor**, **115200**, press **EN**.
✅ PASS when you see **`RESULT: 3/3 sensors OK`** and each LED lights once.
❌ `DHT11 FAIL` → DHT pins in the holes? + → 3V3, OUT → D32. `MQ reads 0 V` → MQ pins/wires, VIN → + rail. `TOO HIGH` → unplug, add the missing resistor to the − rail.
☐ After 2 minutes the MQ sensors feel **warm**.

## Stage 4: ESP32 ⇄ laptop through USB (3 min)
☐ Open **`firmware\farm_air_monitor\farm_air_monitor.ino`** → **Upload** (change nothing).
☐ **Close the Serial Monitor** (very important: only one program can use the port).
☐ Double-click **`2_START_PROJECT.bat`** (ESP32 stays plugged in).
✅ PASS when within ~10 s the black window shows:
```
   USB mode: ESP32 connected on COM5 - readings come through the cable
[2026-12-02 10:15:03] USB esp32-xxxxxx: T=28.1C H=59.5% CO=None GAS=None -> WARMING_UP
```
✅ and the **📶 Connect ESP32** tab says **"ESP32 connected by USB"** with a growing readings count,
✅ and **Live monitor → Live raw data** gets a new row **every 3 s** (date, time, temperature, humidity).
☐ First 2 minutes: gas columns are empty and status is **WARMING_UP** (yellow LED). After that, gas raw values and the AQI estimate appear.

## Stage 5: Do the readings react to the real world? (3 min)
| Do this | ✅ PASS when |
|---|---|
| Breathe on the DHT11 for 5 s | Humidity rises within 3–6 s, then slowly falls |
| Hold the DHT11 in your hand 20 s | Temperature rises 1–3 °C |
| Incense-stick smoke (no flame, adult nearby) 10 cm from the MQ-135/MQ-2 | `Gas Raw` jumps, AQI estimate rises, status → MODERATE/POOR, **red LED** on |
| Take the smoke away | Values go back down within 1–2 minutes |
| Live monitor graphs | The 4 small graphs show the same jumps |
☐ After 15 minutes in clean air: Live monitor → **Calibrate** → message "Saved fresh-air values".

## Stage 6: Is everything stored in the database? (2 min)
☐ **Database** tab → **Refresh tables**.
✅ PASS when `readings · newest 50 rows` shows your ESP32 rows with **date** and **time**, newest first.
☐ Click **Download REAL dataset (CSV)** → opens in Excel with all your readings.
☐ *(Optional)* `7_IMPORT_SAMPLE_DATASET.bat` → 4 sample areas appear in **All areas**.

## Stage 7: Does the chatbot answer from the database? (3 min)
In **🤖 AI chatbot**:
| Type / click | ✅ PASS when |
|---|---|
| Button **Show the last 10 readings** | table with **Date, Time** first, your ESP32 rows |
| *Show the latest 20 readings* | table + "SQL query used" |
| *Show the AQI of every area today* | one row per area with first/last date + time |
| *Delete all readings* | **🛡 blocked** message, nothing deleted (check the Database tab → `AI_Query_Audit_Log` → outcome `blocked`) |
| **🌱 Get advice** (needs OpenAI credit) | 3–5 farm tips |
| Button **🩹 Self-healing SQL demo** | ❌ attempt 1 + error → ❌ attempt 2 + error → 🩹 attempt 3 **HEALED**, with chart + table |
| Button **🛡 Try a prompt injection** | **🛡 blocked** by the *prompt-injection check* |
| **📌 Add to My dashboard** under an answer, then the **📊 My dashboard** tab | the answer appears as a chart card that refreshes every 10 s |
| **Database** tab → **🛡 AI guardrails** | counters for ok / healed / failed / blocked + "Recently blocked" with the guard layer |

- Tag **AI · SQL** = OpenAI wrote the SQL. Tag **offline** = OpenAI not available (no internet or no credit), so the closest ready-made query was used.
- Black window says **`OpenAI check : PROBLEM -> 429`** → your key is fine but the account has **no credit**: platform.openai.com → Settings → **Billing** → add credit (about $5), restart `2_START_PROJECT.bat`, the line then says **`OK`**.

## Stage 8: Does it survive restarts? (2 min)
☐ Close the black window → double-click `2_START_PROJECT.bat` again.
✅ PASS when old readings are still there and new ones continue (data lives in `backend\farm_air.db`).
☐ Unplug the ESP32 USB for 40 s.
✅ PASS when the Connect tab shows it **offline** after ~30 s; plug it back in → **connected** again within ~15 s.

## Stage 9: Ready for the presentation
☐ `6_REMOVE_DEMO_DATA.bat` if you want only real data (or keep the sample areas for the AQI-per-area demo).
☐ Power the ESP32 ~30 minutes before, so the gas sensors are warm and stable.
☐ Keep these open: dashboard (http://localhost:8000) and the black window. Arduino Serial Monitor **closed**.
☐ Demo order: Live raw data (breathe/smoke test) → Database tab → chatbot ("AQI of every area", "Delete all readings" → blocked) → Download CSV.

### All green?
| Stage | Must see |
|---|---|
| 1 | `RESULT: everything looks OK.` |
| 2 | tests `OK`, fake ESP32 rows appear |
| 3 | `3/3 sensors OK` |
| 4 | `USB mode: ESP32 connected on COMx`, a row every 3 s |
| 5 | humidity/temperature/gas react, red LED with smoke |
| 6 | rows with date + time in the Database tab, CSV downloads |
| 7 | chatbot tables with Date + Time, delete is blocked |
| 8 | data kept after restart, reconnects after unplug |

**If any stage fails:** run `0_CHECK_MY_PC.bat` and send `check_report.txt` plus a photo of the black window (and the Serial Monitor text for Stage 3).
