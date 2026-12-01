# Farm Air Monitor: the complete beginner guide

> Explained so simply that a 7-year-old could follow it, with every hole and wire spelled out.
> Read it top to bottom once, then do it step by step. Tick each box ☐ as you finish it.

---

## Part 0: The story of our project (understand this first)

Imagine a tiny **robot farmer** standing in your field.

| Part | What it is in "child words" | Real name |
|---|---|---|
| 👃 Nose #1 | smells **carbon monoxide** (a poison gas from engines, generators, fire) | **MQ-7** gas sensor |
| 👃 Nose #2 | smells **smoke, ammonia (from animal dung), fumes** | **MQ-135** (or **MQ-2**) gas sensor (the silver one) |
| 🌡️ Skin | feels **how hot** and **how wet** the air is | **DHT11** (blue box, does BOTH temperature and humidity) |
| 🧠 Brain + 📮 postman | reads the noses and skin, then **sends a letter over Wi-Fi** every 3 seconds | **ESP32** board |
| 📚 Notebook | the laptop **writes every letter into a notebook** so nothing is forgotten | **SQLite database** (the DBMS part) |
| 📺 TV screen | shows the numbers as big cards and pictures (graphs) | **React dashboard** (HTML + CSS + React) |
| 🦉 Wise owl | reads the notebook and answers questions in English, gives farm advice | **OpenAI** (needs an API key) |

```
 [MQ-7]  [MQ-135/MQ-2]  [DHT11]
     \        |         /
      \       |        /        wires on the breadboard
       [   ESP32 brain   ]
              |
              |  Wi-Fi, every 3 s:  {"temperature_c":28.1,"humidity_pct":61,"co_raw":455,"gas_raw":512}
              v
   [ Laptop: python server.py ] ---- writes ----> [ farm_air.db  (SQLite database) ]
        |               ^                                  |
        |               |  reads                           |
        v               +----------------------------------+
   [ React dashboard in the browser ]   <---->   [ OpenAI ]  (only the laptop talks to OpenAI)
```

**Why is the OpenAI key on the laptop and not in React or the ESP32?**
Because anything inside the browser or the ESP32 can be seen by others. The key is like your house key: you keep it in your pocket (the laptop's `backend/.env` file), you don't tape it to the front door.

---

## Part 1: What you need (from your photos)

### ✅ Use these
| Item | How many | In your photo |
|---|---|---|
| ESP32 DevKit V1 (30 pins, "ESP-WROOM-32") | 1 | black board with micro-USB |
| MQ-7 gas sensor module ("Flying-Fish", black cap, label **MQ-7**) | 1 | left blue sensor |
| MQ-135 **or** MQ-2 gas sensor module (silver mesh) | 1 | right blue sensor (read the label on its side; the code works for both) |
| DHT11 module (blue box on small black board, 3 pins) | 1 | blue box |
| Breadboard (big one, 830 holes) | 1 | white board |
| Resistors **10 kΩ** (brown-black-orange-gold) | 4 | your taped resistor strips |
| Jumper wires male-to-male | ~12 | the colourful bunch |
| Jumper wires male-to-female (one end has a hole) | 7 | the ones already on your ESP32 pins |
| Micro-USB **data** cable | 1 | white cable |
| *(optional)* LEDs green, yellow, red + 3 resistors **220 Ω** (red-red-brown-gold) | 3 + 3 | loose LEDs |

### ❌ Not needed for this project (put them back in the box)
Relay (blue cube), ultrasonic sensor (blue board with 2 chips), DC motor, the black ICs, capacitors, push buttons, potentiometer, transistors *(except for the optional buzzer in Part 3B)*.

### How to read resistor colours
Hold the resistor so the **gold** band is on the right and read from the left:
* **10 kΩ** = brown, black, **orange**, gold (5-band version: brown, black, black, red, brown)
* **220 Ω** = red, red, **brown**, gold (5-band version: red, red, black, black, brown)
* **No 10 kΩ?** Any **two equal** resistors between 4.7 kΩ and 47 kΩ work for each pair (R1 = R2, R3 = R4).

---

## Part 2: Meet the breadboard (2-minute lesson)

![wiring](wiring.svg)

* The breadboard has **numbered columns** (1, 2, 3 … 63) and **lettered rows** (a b c d e | f g h i j).
* 🔗 **Magic rule 1:** in one column, the 5 holes **a-b-c-d-e** are secretly joined by a metal strip.
  So anything in **a5** touches anything in **e5**. The holes **f-g-h-i-j** are a *different* team.
* 🧱 The **middle gap** (between e and f) is a wall. Nothing crosses it.
* ⚡ **Magic rule 2:** the long lines at the top and bottom edges (red **+** and blue **−**) are joined **along the whole length**. These are the **power lines (rails)**.
  * Some big breadboards cut the rails in the middle (there is a gap in the red/blue printed line). We only use columns 1–40 near the left side, so it's fine, but if your rail line has a gap before column 40, add a short wire across the gap.
* In this guide, **"top + rail"** = the red line next to **row a**, **"top − rail"** = the blue line next to row a.
  (If your board prints them the other way round, just follow the **colours**, not the position.)

### Why is the ESP32 NOT on the breadboard?
The ESP32 DevKit is so wide that it would cover all the holes of a breadboard. So we keep it **next to** the breadboard and use **male-to-female** wires (the female end goes onto the ESP32 pin). That's exactly how you already did it in your photo 👍.

### Read the pin names on your ESP32
Your board (photo 4) has two rows of 15 pins:
```
Row 1:  EN  VP  VN  D34 D35 D32 D33 D25 D26 D27 D14 D12 D13 GND VIN   (USB end →)
Row 2:  D23 D22 TX0 RX0 D21 D19 D18 D5  TX2 RX2 D4  D2  D15 GND 3V3   (USB end →)
```
We use **VIN, GND, D34, D35, D32** (+ D25, D26, D27 for optional LEDs) from row 1, and **3V3** from row 2.

### ⚠️ Changes from your current wiring (important!)
Looking at your photos, please **remove all wires and start fresh**, because:
1. **MQ sensors need 5 V** (their little heater gets hot to "smell"). 5 V comes from the **VIN** pin when the USB cable is plugged in. On 3V3 they give wrong numbers.
2. The MQ sensor's **AO** pin can output up to 5 V, but **ESP32 pins only survive 3.3 V**. So we put **two resistors** in between that cut the voltage in half (5 V → 2.5 V). Without them you can slowly damage the ESP32.
3. Pins **D2, D12, D15, TX0, RX0** can stop the ESP32 from booting or uploading. We don't use them.
4. Gas sensors must go on **D34 / D35** (they are "ADC1" pins). Analog pins called ADC2 (D4, D12–D15, D25–D27, D2, D0) **stop working when Wi-Fi is on**.

---

## Part 3: Build it, hole by hole

> ⭐ **Recommended:** follow **[BEST_HARDWARE_SETUP.md](BEST_HARDWARE_SETUP.md)**: same holes, but sensors on female-to-male wires, DHT11 away from the hot MQ sensors, plus optional noise/power capacitors. It has two clear pictures.

🛑 **Rule: the USB cable is UNPLUGGED the whole time you are wiring.**

### Step 1: Put the MQ-7 in (pins DOWN, into the holes!)
☐ Look at the 4 pins of the MQ-7 module. Read the tiny white words next to them: usually **VCC, GND, DO, AO**.
☐ Your MQ boards have their pins sticking straight out of the **back** of the board. So lay the module **flat**: **sensor facing UP**, **pins pointing DOWN** into holes **e1, e2, e3, e4** (VCC in e1 … AO in e4). Push until the pins are fully inside. The rest of the board hangs over the middle gap.
☐ ❌ **Wrong:** module upside-down or standing so that the **pins point into the air**. Pins in the air touch nothing, so the ESP32 reads 0. A resistor leg pushed into the module's round **mounting hole** also connects to nothing.
☐ 🔁 **Easier alternative:** connect the module with **4 female-to-male wires** (female end on the module pin, male end in e1–e4). Then the module can stand wherever you like.
> If your pin order is different, that's OK: just remember which column has which name and use the names below.

### Step 2: Give MQ-7 power
☐ **Red** male-male wire: hole **a1** (VCC column) → **top + rail**.
☐ **Black** male-male wire: hole **a2** (GND column) → **top − rail**.
☐ Column 3 (**DO**) stays **empty**. We don't use DO.

### Step 3: MQ-7 voltage cutter (2 resistors)
☐ **R1 (10 kΩ):** one leg in **d4** (AO column), other leg in **d8**.
☐ **R2 (10 kΩ):** one leg in **a8**, other leg in the **top − rail**.
☐ Now column 8 is the "half voltage" point. 🎉
> Child version: the sensor shouts up to 5 V. Two equal resistors are like two equal slices of cake, and the ESP32 only eats one slice (2.5 V).

### Step 4: Put the MQ-135 / MQ-2 in
☐ Pins **DOWN** into **e12, e13, e14, e15** (VCC, GND, DO, AO). Lying flat, sensor facing up (or use 4 female-to-male wires).
☐ **Red** wire: **a12 → top + rail**.
☐ **Black** wire: **a13 → top − rail**.
☐ **R3 (10 kΩ):** **d15 ↔ d19**.
☐ **R4 (10 kΩ):** **a19 ↔ top − rail**.

### Step 5: Put the DHT11 in
☐ Read its 3 pin labels: usually **+ (VCC), OUT (DATA or S), − (GND)**.
☐ Pins **DOWN** into **e24, e25, e26** (+, OUT, − in that order; if your module's order is different, follow the names). The DHT11's pins come out of the bottom edge, so it **stands up**: you must be able to read **"DHT11" the right way up**. If the label is upside-down, the pins are in the air: flip it.
☐ **Black** wire: **a26 (−) → top − rail**.
> The DHT11 *module* already has its pull-up resistor on its little black board, so no extra resistor is needed. (A bare 4-pin DHT11 would need a 10 kΩ from DATA to 3.3 V.)

### Step 6: Connect the ESP32 (male-to-female wires)
| From ESP32 pin | Wire colour (suggestion) | To breadboard hole | Why |
|---|---|---|---|
| **VIN** | red | **top + rail** (any hole) | 5 V for the MQ heaters |
| **GND** (the one next to VIN) | black | **top − rail** (any hole) | everyone shares the same ground |
| **D34** | yellow | **b8** | MQ-7 signal (half voltage) |
| **D35** | blue | **b19** | MQ-135/MQ-2 signal (half voltage) |
| **D32** | green | **b25** | DHT11 data |
| **3V3** (row 2, USB end) | orange | **a24** | 3.3 V power for the DHT11 |

### Step 7 (optional): Traffic-light LEDs
LEDs have a **long leg (+)** and a **short leg (−)**.
| LED | Long leg (+) | Short leg (−) | 220 Ω resistor | Wire from ESP32 |
|---|---|---|---|---|
| Green | **d30** | **d31** | **b31 ↔ top − rail** | **D25 → b30** |
| Yellow | **d33** | **d34** | **b34 ↔ top − rail** | **D26 → b33** |
| Red | **d36** | **d37** | **b37 ↔ top − rail** | **D27 → b36** |

Green = good air, yellow = moderate / warming up / connecting to Wi-Fi, red = poor or danger.

### Step 7B (optional, a bit harder): Danger buzzer
Your round black buzzer needs more current than an ESP32 pin should give, so use one of your small **NPN transistors** as a switch:
* Read the number printed on the transistor. With the **flat side facing you**, legs left to right:
  **BC547 = C B E**, **2N2222 / S8050 / BC337 = E B C** (check a datasheet if your number differs).
* Put it in the lower half, e.g. three holes in **h41, h42, h43**.
* **Base** column ← **1 kΩ** resistor ← wire from **ESP32 D13**.
* **Emitter** column → **bottom − rail**, and connect **bottom − rail ↔ top − rail** with one black wire.
* **Collector** column → buzzer **short leg (−)**. Buzzer **long leg (+)** → **top + rail** (5 V).
The firmware beeps only when the status is **DANGER**.

### Step 8: Check before power (the "two-finger check")
☐ **Every sensor pin is INSIDE a hole** (no shiny pins pointing at the ceiling).
☐ VIN goes to **+**, GND goes to **−**. They are **not** swapped.
☐ No AO pin goes **directly** to the ESP32: there is always the resistor pair.
☐ DO pins (column 3 and 14) are empty.
☐ The DHT11 + goes to **3V3**, not VIN.
☐ No bare resistor legs touch each other.
☐ *(If you have a multimeter)* with USB unplugged, beep test between + rail and − rail: it must **NOT** beep.

Compare with the picture: [`docs/wiring.svg`](wiring.svg).

### Step 9: Run the automatic hardware test
Upload **`firmware/hardware_test/hardware_test.ino`** first (see Part 7 for how to upload). It needs no Wi-Fi and no laptop server, and prints **PASS / FAIL + the fix** for every sensor and LED.
Full instructions: **[docs/TESTING.md](TESTING.md)**, Test 1.

---

## Part 4: Install the software on the laptop (one time)

> Windows commands shown. On Mac/Linux use `python3` instead of `py`.

☐ **Python 3.10 or newer** from python.org. In the installer, **tick "Add python.exe to PATH"**.
☐ **Node.js LTS** from nodejs.org (needed for the React dashboard).
☐ **Arduino IDE 2** from arduino.cc/en/software.
☐ **USB driver** for the ESP32 (only if Windows doesn't show a COM port later):
  look at the small chip near the USB socket. Square chip → install **CP210x** driver (Silicon Labs). Long chip → install **CH340** driver.
☐ Get this project: on the GitHub page click **Code → Download ZIP**, unzip it (or `git clone` it).

---

## Part 5: Start the backend (the notebook keeper)

Open **PowerShell** (or Terminal) in the project folder.

```bash
cd backend
```
```bash
py server.py
```

You will see something like:
```
==================================================================
 Farm Air Monitor backend is running
   Dashboard        : http://localhost:8000   (after 'npm run build')
                      or http://localhost:5173 while 'npm run dev' runs
   Laptop address   : http://192.168.1.50:8000/api/readings   (the ESP32 finds it automatically)
   DEVICE_KEY       : x8Hk2....
   OpenAI assistant : OFF - add OPENAI_API_KEY to backend/.env
   ESP32 discovery  : ON (UDP 47800): the ESP32 finds this laptop by itself
==================================================================
```
☐ Nothing to write down: the ESP32 finds the laptop by itself. (The dashboard's **📶 Connect ESP32** tab shows the address and key if you ever need them.)
☐ Double-click **`8_ALLOW_FIREWALL.bat`** once and click **Yes** (lets the ESP32 through the Windows Firewall).
☐ If Windows asks **"Allow Python to communicate on networks?"** tick **Private networks** and click **Allow**. (Otherwise the ESP32's letters bounce off the laptop's door.)
☐ The first run created **`backend/.env`** (your secret settings file) and **`backend/farm_air.db`** (the database).

**Leave this window open.** Closing it = the notebook keeper goes home.

### Try without hardware (optional, recommended first)
Open a **second** PowerShell window:
```bash
cd backend
```
```bash
py seed_demo.py
```
That adds 24 hours of pretend readings (device `DEMO-ESP32`). Or run `py fake_esp.py`, which acts like a live ESP32 sending every 3 seconds. Remove demo data later with `py seed_demo.py --remove`.

---

## Part 6: Start the React dashboard (the TV screen)

In a **new** PowerShell window, in the project folder:
```bash
cd frontend
```
```bash
npm install
```
(only the first time, takes ~1 minute)

**Option A (while you are changing the code):**
```bash
npm run dev
```
Open **http://localhost:5173**. Changes in the code show up instantly.

**Option B (for the final demo, only one window needed):**
```bash
npm run build
```
Then open **http://localhost:8000**. The Python server shows the built dashboard itself.

### What is in the frontend folder (HTML + CSS + React)
| File | Job |
|---|---|
| `frontend/index.html` | the **HTML** page, with one empty box `<div id="root">` |
| `frontend/src/main.jsx` | tells React "draw the App inside that box" |
| `frontend/src/App.jsx` | the main **React** component: tabs, device picker, refreshes every 3 s |
| `frontend/src/App.css` | all the **CSS** (colours, cards, light + dark mode, phone layout) |
| `frontend/src/api.js` | the only file that talks to the backend (`fetch('/api/...')`) |
| `src/components/LivePage.jsx` | big air score, 4 sensor cards, farm alerts, 4 graphs, calibrate button |
| `src/components/LineChart.jsx` | a graph drawn with SVG, hover to see exact values |
| `src/components/AskPage.jsx` | ready-made questions, "ask in English" box, AI farm advice |
| `src/components/DataPage.jsx` | shows the database tables (great for the DBMS viva) |
| `src/components/StatusBadge.jsx`, `DataTable.jsx` | small reusable pieces |

---

## Part 7: Program the ESP32 (teach the brain)

### 7.1 Teach Arduino IDE about the ESP32 (one time)
☐ Arduino IDE → **File → Preferences** → "Additional boards manager URLs" → paste:
```
https://espressif.github.io/arduino-esp32/package_esp32_index.json
```
☐ **Tools → Board → Boards Manager** → search **esp32** → install **"esp32 by Espressif Systems"**.
☐ **Tools → Manage Libraries** → search **DHT sensor library** → install the one **by Adafruit** → click **Install all** (it also installs "Adafruit Unified Sensor").

### 7.2 Open the code (nothing to edit!)
☐ **File → Open** → `firmware/farm_air_monitor/farm_air_monitor.ino`. **Don't change anything.** Wi-Fi, area name and area type are set later from your phone; the laptop is found automatically; in the PRIVATE zip the device key is already filled in.
> ⚠️ The ESP32 only understands **2.4 GHz** Wi-Fi. If you use a phone hotspot, turn on "2.4 GHz band" / "maximise compatibility".
> ⚠️ The **laptop and the ESP32 must be on the same Wi-Fi**.

Each board gets its own device ID automatically (e.g. `esp32-a1b2c3`).

### 7.3 Upload
☐ Plug the USB cable into the ESP32 and the laptop (it must be a **data** cable: some cables only charge).
☐ **Tools → Board → esp32 → ESP32 Dev Module**
☐ **Tools → Port →** the new COM port (e.g. COM5).
☐ Click **Upload (→)**. If it gets stuck at `Connecting....____....`, **press and hold the BOOT button** on the ESP32 until the percentage starts.
☐ The yellow and red LEDs blink = **setup mode**. On your phone connect to the Wi-Fi **FarmAir-Setup** (password `farmair123`); a page opens (or open http://192.168.4.1). Choose the laptop's Wi-Fi, type the password, area name and type → **Save and connect**. Full picture-guide: [EASY_SETUP.md](EASY_SETUP.md), part D.
☐ **Tools → Serial Monitor**, set speed to **115200**. Press the **EN** button once. You should see:
```
=== Farm Air Monitor starting ===
Connecting to Wi-Fi "MyFarmWiFi"....
Connected! ESP32 address: 192.168.1.73
Looking for the laptop dashboard (try 1)...
Found the laptop: http://192.168.1.50:8000/api/readings
T=28.1 C  H=61.0 %  MQ7=455  GAS=512  (warming up)
  -> saved in the dashboard database: {"ok":true,"status":"WARMING_UP","air_score":null,"alerts":1}
```
And in the `server.py` window:
```
[2026-12-01 17:20:05] esp32-farm-01: T=28.1°C H=61.0% CO=None GAS=None -> WARMING_UP
```
🎉 **The robot farmer is talking to the notebook!** Open the dashboard, pick `esp32-farm-01` in the top-right menu; the dot turns green ("online").

> First 2 minutes: gas values are empty on purpose (heaters warming up). Brand-new MQ sensors become stable after being powered for a few hours (ideally 24 h the first time) and get warm to the touch. That's normal.

---

## Part 8: Add the OpenAI key (wake up the wise owl)

☐ Go to **platform.openai.com** → sign in (this is separate from a ChatGPT Plus subscription).
☐ **Settings → Billing** → add a small credit (e.g. $5). The API does not work with zero credit (error 429).
☐ **API keys → Create new secret key** → copy it (starts with `sk-`). You only see it once.
☐ Stop the server (**Ctrl + C** in the server window). Open **`backend/.env`** in Notepad and fill in:
```
OPENAI_API_KEY=sk-...your key...
OPENAI_MODEL=gpt-4.1-mini
```
(If OpenAI says the model is not available for your account, put another model your account lists, e.g. `gpt-4o-mini`.)
☐ Save, then start again: `py server.py`. The line now says `OpenAI assistant : ON`.
☐ In the dashboard → **🤖 AI chatbot** tab → type *"What was the average humidity in the last hour?"* → **Send**.
You see: the **answer in English**, the **table**, and the **SQL** the AI wrote.
☐ Press **Get advice** (English / Hindi / Marathi) for farm tips based on the latest readings.

🔒 **Key safety rules:** never paste the key into React files, the ESP32 code, WhatsApp or GitHub. `backend/.env` is listed in `.gitignore`, so git will not upload it. If a key leaks, delete it on the API keys page and make a new one.

### How the AI is kept safe (say this in your viva)
The AI writes SQL, but it can **only read**. The backend uses **5 locks**:
1. Only `SELECT` / `WITH` queries are accepted.
2. Only **one** statement at a time (`SELECT 1; DELETE …` is refused).
3. The database is opened in **read-only mode** for AI queries.
4. An SQLite **authorizer** allows reading only the `readings` and `devices` tables (no `AI_Query_Audit_Log`, no `sqlite_master`, no `PRAGMA`, no `ATTACH`).
5. A **2-second time limit** and a **200-row limit**.
If the AI's SQL has an error, the backend sends the error back **once** so the AI can fix it. Every try (ok / error / blocked) is saved in the **`AI_Query_Audit_Log`** table → see the **Database** tab.

---

## Part 9: Calibrate and test

### Calibrate (teach the noses what "fresh air" smells like)
☐ Take the box to **clean outdoor air**, keep it powered **15+ minutes**.
☐ Dashboard → **Live monitor** → **Calibrate "esp32-farm-01" now**.
Now "0 %" means fresh air for *your* sensors. Without calibration, a default of 400 is used.

### Test like a scientist
| Do this | You should see |
|---|---|
| Breathe gently on the DHT11 for 5 s | Humidity goes up, then slowly back down |
| Hold it in your warm hands | Temperature rises 1–3 °C |
| With an adult: hold a **blown-out incense stick / match** (smoke, no flame) 10 cm from the silver MQ sensor | "Smoke & gases" % jumps, air score rises, status → Poor/Danger, red LED on |
| Unplug the ESP32 | After 30 s the dot becomes red "offline" |

---

## Part 10: How the database works (DBMS part, for your viva)

File: `backend/schema.sql`

```
devices (device_id PK, location, area_type, first_seen, last_seen, co_clean_raw, gas_clean_raw, calibrated_at)
    1
    |
    | has many
    N
readings (reading_id PK, device_id FK → devices, recorded_at, temperature_c, humidity_pct,
          co_raw, gas_raw, co_level_pct, gas_level_pct, air_score, status)

AI_Query_Audit_Log (query_id PK, asked_at, question, attempt, generated_sql, outcome, detail)

area_air_quality  (VIEW = saved SELECT: one row per area with avg/worst AQI estimate, avg temp, humidity)
```
* **Primary keys** make every row unique; **foreign key** `readings.device_id → devices.device_id` means a reading can't belong to a device that doesn't exist.
* **CHECK constraints** stop impossible data (humidity 140 %, status "BANANA").
* **Indexes** on `(device_id, recorded_at)` make "last 24 hours of device X" fast.
* **UPSERT**: each new reading does `INSERT … ON CONFLICT(device_id) DO UPDATE` on `devices` (creates the device the first time, updates `last_seen` after that).
* The ESP32 sends **raw** numbers; the server **derives** `co_level_pct`, `gas_level_pct`, `air_score`, `status` using the calibration stored in `devices`.

Try these in the **Ask** box or any SQLite viewer (e.g. "DB Browser for SQLite"):
```sql
-- average per hour today
SELECT substr(recorded_at,1,13) AS hour, ROUND(AVG(temperature_c),1) AS temp, ROUND(AVG(humidity_pct),1) AS hum
FROM readings WHERE recorded_at >= date('now','localtime') GROUP BY hour ORDER BY hour;

-- how many bad-air readings each device had (JOIN + GROUP BY)
SELECT d.location, COUNT(*) AS bad_readings
FROM readings r JOIN devices d ON d.device_id = r.device_id
WHERE r.status IN ('POOR','DANGER') GROUP BY d.location;
```

### What do the numbers mean?
* `co_raw`, `gas_raw`: 0–4095 from the ESP32's analog reader (after the half-voltage resistors).
* `co_level_pct`, `gas_level_pct`: how far **above fresh air** (0 % = like calibration air, 100 % = maximum).
* `air_score` = worst of the two × 5 → **0 … 500**. Status: < 75 Good, < 175 Moderate, < 300 Poor, else Danger.
* **Be honest in your report:** MQ sensors show *relative* gas levels, not exact ppm, and this is **not an official AQI** (that needs PM2.5/PM10 sensors and certified methods). The MQ-7 is normally run with a special heater cycle; on these modules it's always on, so treat it as a rough CO indicator. The DHT11 is ±2 °C / ±5 %. **Do not use this as a life-safety CO alarm.**

---

## Part 11: Troubleshooting

| Problem | Fix |
|---|---|
| `WiFi.h: No such file or directory` or `WRONG BOARD SELECTED` | the board is set to Arduino UNO: **Tools → Board → esp32 → ESP32 Dev Module** (install *esp32 by Espressif Systems* in Boards Manager first) |
| No COM port in Arduino IDE | Different USB cable (data cable), install CP210x or CH340 driver, try another USB port |
| Upload stuck at `Connecting...` | Hold **BOOT** while uploading. Make sure nothing is wired to D2/D12/D15 |
| `Wi-Fi failed` | Wrong name/password, 5 GHz network, or too far from the router. Names are case-sensitive |
| `cannot reach laptop (connection refused / timeout)` | Is `server.py` running? Same Wi-Fi? Correct IP in SERVER_URL (`ipconfig` → "IPv4 Address")? Windows Firewall: allow Python on Private networks, and set the Wi-Fi to "Private network" in Windows settings |
| `401: DEVICE_KEY is wrong` | Copy `DEVICE_KEY` from `backend/.env` again (no spaces, keep the quotes in Arduino) |
| `DHT11 read failed` | DATA wire on D32? + on 3V3, − on GND? Pins in the right columns? |
| MQ values always 0 | AO wire / resistor not in the same column, or MQ module has no 5 V (VIN wire) |
| MQ values always ~4095 | Missing R2/R4 (the resistor to − rail) — fix immediately |
| ESP32 keeps restarting, "Brownout detector was triggered" | Two MQ heaters use a lot of power. Use a better/shorter USB cable or another USB port, or a 5 V 2 A phone charger (the data still goes by Wi-Fi) |
| Dashboard says "Cannot reach the backend" | Start `py server.py`. With `npm run dev`, the backend must run at the same time |
| Dashboard 403 "only available on this laptop" | Open it as `http://localhost:...`. To view on a phone, set `DASHBOARD_ON_LAN=yes` in `.env`, restart, then open `http://LAPTOP-IP:8000` (after `npm run build`) |
| AI: error 401 / 404 / 429 | 401 wrong key · 404 model name not available → change `OPENAI_MODEL` · 429 add billing credit |
| Times look wrong | Times are the **laptop's** clock when the reading arrived. Fix the laptop clock/time zone |

---

## Part 12: What changed compared to the ChatGPT ZIPs (GPT0.41 / AetherAQ)

* Those ZIPs expect the ESP32 to send an **official AQI (0–500) and PM2.5**, which your MQ-7 / MQ-135 / DHT11 **cannot measure**, and their ESP32 sketch had **no sensor-reading code** (only a `publishAQI()` placeholder). Their dashboard was plain JavaScript, not React.
* This project reads **your exact sensors**, sends raw values, calibrates against fresh air, keeps the same good ideas (SQLite/DBMS tables, read-only AI SQL with audit log, one automatic SQL repair, offline ready-made questions) and adds a **React** dashboard, farm alerts, AI advice in English/Hindi/Marathi, and LED/buzzer feedback on the device.

---

## Daily use cheat-sheet
1. Plug in the ESP32 (laptop USB or phone charger).
2. `cd backend` → `py server.py`
3. Open http://localhost:8000 (after one `npm run build`) or run `npm run dev` in `frontend` and open http://localhost:5173.
4. Watch, ask questions, get advice. Stop with **Ctrl + C**.
