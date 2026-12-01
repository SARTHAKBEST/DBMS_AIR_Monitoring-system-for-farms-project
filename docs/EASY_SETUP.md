# EASY SETUP: from zero to a working dashboard

Two ways to connect the ESP32, no code editing for either:

| | **USB mode (laptop only), easiest** | **Wi-Fi mode** |
|---|---|---|
| How the data travels | through the USB cable the ESP32 is already plugged into | over Wi-Fi (ESP32 can be away from the laptop) |
| Needs Wi-Fi / phone / firewall / device key | **no** | yes |
| Set up | upload the sketch, close the Serial Monitor, start `2_START_PROJECT.bat` | phone → `FarmAir-Setup` page (part D) |

**For your presentation use USB mode (part C2).** Wi-Fi mode is optional.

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
4. Plug in the ESP32 (USB **data** cable). **Tools → Board → esp32 → ESP32 Dev Module**, **Tools → Port → COMx**.
   ⚠ The board box at the top must say **ESP32 Dev Module**, not *Arduino UNO*. Otherwise you get `WiFi.h: No such file or directory` / `WRONG BOARD SELECTED`.
5. *(Recommended)* open `firmware/hardware_test/hardware_test.ino` → **Upload** → Serial Monitor 115200 → wait for **`3/3 sensors OK`**.
6. Open **`firmware/farm_air_monitor/farm_air_monitor.ino`** → **Upload** (change nothing). If it hangs at `Connecting....`, hold **BOOT**.

## C2. USB MODE: everything on the laptop (recommended)
1. Upload the newest **`farm_air_monitor.ino`** (step C6). (Run the hardware test *before* starting the server: the server uses the USB port.)
2. **Close the Arduino IDE Serial Monitor** (or close the Arduino IDE). Only one program can use the USB port.
3. Keep the ESP32 **plugged into the laptop** and double-click **`2_START_PROJECT.bat`**.
   The black window shows `ESP32 by USB : ON` and, within ~10 s:
   ```
   USB mode: ESP32 connected on COM5 - readings come through the cable
   [2026-12-02 10:15:03] USB esp32-a1b2c3: T=28.1C H=59.5% CO=538 GAS=621 -> GOOD
   ```
4. Dashboard → **Live monitor → Live raw data**: a new row every 3 s. **📶 Connect ESP32** tab: "ESP32 connected by USB".
   The ESP32's LEDs show the air status (green / yellow / red).

**To upload new code later:** close the black server window first (it uses the USB port), upload, then start it again.
**No COM port at all?** Use a *data* USB cable and install the **CP210x** or **CH340** driver (see GUIDE Part 4).
**Area name** in USB mode = the one saved from the phone setup page, otherwise `DEFAULT_AREA` at the top of the sketch ("North wheat field").

## D. Wi-Fi mode: connect the ESP32 to Wi-Fi + dashboard (2 minutes, optional)
1. After upload, the **yellow and red LEDs blink** = setup mode.
2. On your **phone** (or the laptop): Wi-Fi settings → connect to **`FarmAir-Setup`** (password **`farmair123`**).
   It will say **"No internet"**. That is **normal**: this Wi-Fi comes from the ESP32 itself. If the phone asks, tap **"Stay connected" / "Use without internet"**, and turn **mobile data OFF** for a minute (otherwise the phone ignores this Wi-Fi). Stand within 1–2 m of the ESP32.
3. Open **http://192.168.4.1** in the browser (type it exactly, **http** not https). The setup page appears.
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
| "No internet" on FarmAir-Setup and the page doesn't open | normal: keep it connected, turn mobile data off, type http://192.168.4.1 . Or simply use **USB mode** (C2) |
| Laptop says "device key wrong" / chatbot "No OpenAI key" | you are using the SHAREABLE zip: use the PRIVATE zip, or paste your key into `backend\.env` (`OPENAI_API_KEY=sk-...`) and type the device key from the Connect tab in the setup page. USB mode needs no device key |
| `FarmAir-Setup` doesn't appear | wait 30 s after upload; press EN; it only appears when no Wi-Fi is saved (or hold BOOT 3 s) |
| ESP32 returns to setup mode after Save | wrong Wi-Fi password or a 5 GHz-only network: enter it again |
| Connect tab step 2 never turns green | laptop and ESP32 on different Wi-Fi, or firewall: run `8_ALLOW_FIREWALL.bat`, restart `2_START_PROJECT.bat` |
| Step 2 green but step 3 not | device key: open the ESP32 page → *Change Wi-Fi / settings* → Advanced → paste the key shown in the Connect tab |
| Some school/office Wi-Fi block devices from talking to each other | use your phone hotspot instead |
