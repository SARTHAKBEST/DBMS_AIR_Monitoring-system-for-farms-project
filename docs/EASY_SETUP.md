# EASY SETUP: from zero to a working dashboard

No code editing. The ESP32 joins your Wi-Fi from a page on your phone and finds the laptop dashboard **by itself**.

```
 [3 sensors] ─ wires ─ [ESP32] ~~~~ your Wi-Fi ~~~~ [laptop: 2_START_PROJECT.bat] ─► database ─► dashboard + AI chatbot
                         │   finds the laptop automatically (no IP address to type)
                         └── first time: phone ─► Wi-Fi "FarmAir-Setup" ─► choose your Wi-Fi ─► Save
```

## A. Laptop (10 minutes, once)
1. Install **Python 3.10+** (tick **"Add python.exe to PATH"**), **Node.js LTS**, **Arduino IDE 2**.
2. Unzip the project (e.g. to `C:\FarmAir`).
3. **Extract the ZIP** (right-click → Extract All…), open the folder, then double-click **`1_SETUP_FIRST_TIME.bat`** → wait → Notepad opens → (PRIVATE zip: key is already there) close Notepad.
4. Double-click **`8_ALLOW_FIREWALL.bat`** → click **Yes**. *(Lets the ESP32 through the Windows Firewall; Windows often marks phone hotspots as "Public" and would block it.)*
5. Double-click **`2_START_PROJECT.bat`** → the dashboard opens at **http://localhost:8000**. **Keep the black window open.**
   It should show `ESP32 discovery : ON`.

## B. Hardware (20 minutes, once)
Build it with this picture (only 3 sensors + 4 resistors):

![Easiest wiring](wiring_easy.png)

| ESP32 pin | goes to |
|---|---|
| VIN | + rail (5 V) |
| GND | − rail |
| D34 | b8 (MQ-7 signal, after the 2 resistors) |
| D35 | b19 (MQ-135/MQ-2 signal, after the 2 resistors) |
| D32 | b25 (DHT11 data) |
| 3V3 | a24 (DHT11 power) |

Sensors on female-to-male wires: MQ-7 → e1/e2/e4, MQ-135/MQ-2 → e12/e13/e15, DHT11 → e24/e25/e26 (DO pins empty).
More detail and the optional LEDs/capacitors: [BEST_HARDWARE_SETUP.md](BEST_HARDWARE_SETUP.md).

## C. Program the ESP32 (10 minutes, once)
1. Arduino IDE → **File → Preferences** → *Additional boards manager URLs*:
   `https://espressif.github.io/arduino-esp32/package_esp32_index.json`
2. **Tools → Board → Boards Manager** → install **esp32 by Espressif Systems**.
3. **Tools → Manage Libraries** → install **DHT sensor library** by Adafruit → **Install all**.
4. Plug in the ESP32 (USB **data** cable). **Tools → Board → ESP32 Dev Module**, **Tools → Port → COMx**.
5. *(Recommended)* open `firmware/hardware_test/hardware_test.ino` → **Upload** → Serial Monitor 115200 → wait for **`3/3 sensors OK`**.
6. Open **`firmware/farm_air_monitor/farm_air_monitor.ino`** → **Upload** (change nothing). If it hangs at `Connecting....`, hold **BOOT**.

## D. Connect the ESP32 to Wi-Fi + dashboard (2 minutes)
1. After upload, the **yellow and red LEDs blink** = setup mode.
2. On your **phone**: Wi-Fi settings → connect to **`FarmAir-Setup`** (password **`farmair123`**).
3. A setup page opens by itself (if not, open **http://192.168.4.1** in the phone browser).
4. Choose **the same Wi-Fi as the laptop**, type its password, type the **area name** (e.g. "North wheat field") and choose the **area type** → **Save and connect**.
5. The ESP32 restarts, joins the Wi-Fi (**yellow blinking**), **finds the laptop by itself**, and starts sending (**green LED** = saved in the database).
6. On the laptop: dashboard → **📶 Connect ESP32** tab → all 3 steps turn green ✅ and your area shows "online".
7. **Live monitor → Live raw data** gets a new row every 3 seconds (date, time, temperature, humidity, raw MQ values, AQI estimate).

Your phone can go back to its normal Wi-Fi. The ESP32 remembers everything, even after unplugging.

## E. Use it
- **🤖 AI chatbot:** "Show the latest 20 readings", "Show the AQI of every area today". Tables always have date + time.
- **Database tab:** Download REAL dataset (CSV).
- **Change Wi-Fi later:** hold the ESP32's **BOOT** button for 3 seconds (or press "Change Wi-Fi / settings" on the ESP32's own page `http://ESP32-IP/`).
- **For the presentation:** use your **phone hotspot** (turn on *2.4 GHz / maximise compatibility*). Connect the laptop to it, then set the ESP32 to it once (step D). If the laptop's IP changes, the ESP32 finds it again automatically.

## If a .bat file doesn't work
1. **Extract the ZIP first.** Right-click the ZIP → **Extract All…** → open the extracted `Farm_Air_Monitor` folder. Double-clicking a .bat *inside* the ZIP never works.
2. **Use a simple folder,** e.g. `C:\FarmAir`, not `Downloads\Farm_Air_Monitor (1)` or OneDrive.
3. **"Windows protected your PC"** (blue box) → click **More info** → **Run anyway**. (To stop it for all files: before extracting, right-click the ZIP → Properties → tick **Unblock** → OK.)
4. **Window closes / says Python not found** → reinstall Python from python.org and tick **"Add python.exe to PATH"**; restart the PC.
5. **Still not working?** Double-click **`0_CHECK_MY_PC.bat`**. It checks Python, Node, files, database, ports, firewall and OpenAI, and opens `check_report.txt`. Send me that report (it contains no keys).

**Without any .bat file** (Command Prompt: press Win+R, type `cmd`, Enter; change `C:\FarmAir\Farm_Air_Monitor` to your folder):
```bat
cd /d C:\FarmAir\Farm_Air_Monitor\frontend
npm install
npm run build
cd ..\backend
py server.py
```
(Use `python server.py` if `py` is not found.) Then open http://localhost:8000. Demo data: `py import_dataset.py` in the same `backend` folder.

## LED meanings
| LEDs | Meaning |
|---|---|
| yellow + red blinking in turns | setup mode: connect your phone to `FarmAir-Setup` |
| yellow blinking | connecting to Wi-Fi |
| green | last reading saved: air GOOD |
| yellow | saved: air MODERATE or sensors warming up (first 2 min) |
| red (steady) | air POOR/DANGER, **or** the laptop can't be reached (check Serial Monitor) |

## If it doesn't connect
| Symptom | Fix |
|---|---|
| `FarmAir-Setup` doesn't appear | wait 30 s after upload; press EN; it only appears when no Wi-Fi is saved (or hold BOOT 3 s) |
| ESP32 returns to setup mode after Save | wrong Wi-Fi password or a 5 GHz-only network: enter it again |
| Connect tab step 2 never turns green | laptop and ESP32 on different Wi-Fi, or firewall: run `8_ALLOW_FIREWALL.bat`, restart `2_START_PROJECT.bat` |
| Step 2 green but step 3 not | device key: open the ESP32 page → *Change Wi-Fi / settings* → Advanced → paste the key shown in the Connect tab |
| Some school/office Wi-Fi block devices from talking to each other | use your phone hotspot instead |
