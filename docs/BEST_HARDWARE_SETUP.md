# Best hardware setup (build it once, it runs reliably)

> Want the simplest version? Only 3 sensors + 4 resistors: see [EASY_SETUP.md](EASY_SETUP.md) and `wiring_easy.png`.

Two pictures:
1. **Connection map**: *what* connects to *what* (to understand it).
2. **Breadboard layout**: *which hole* each leg goes into, with build-order numbers ①–⑧ (to build it).

The ESP32 code does **not** change: the pins are the same as before (D34, D35, D32, D25–D27, VIN, GND, 3V3).

---

## Picture 1: connection map

![Connection map](connection_map.png)

How to read it: each coloured row starts at a sensor (left) and ends at an ESP32 pin (right).
A pill like **5V rail (+)** or **GND rail (−)** means "plug this into that long power line of the breadboard". All pills with the same name are the **same** line.

## Picture 2: breadboard layout (top view)

![Breadboard layout](wiring.png)

---

## What makes this the "best" setup (and why)

| Improvement | Why it matters |
|---|---|
| **Sensors on female-to-male wires** (female end on the sensor pin, male end in the breadboard hole) | Your MQ boards' pins stick out of the back, so they can't stand in the breadboard. Wires fix this for good: no pins in the air, no wobbling. |
| **DHT11 ≥ 10 cm away from the MQ sensors** | MQ sensors have a small heater inside (they get warm). Next to it, the DHT11 would show a too-high temperature and too-low humidity. |
| **2 resistors (10 kΩ + 10 kΩ) on every MQ AO pin** | The MQ sensor can output up to 5 V; ESP32 pins only take 3.3 V. Two equal resistors halve it (max 2.5 V): safe. |
| **MQ signals on D34 and D35** | These are "ADC1" pins: they keep reading while Wi-Fi is on (ADC2 pins don't). |
| **DHT11 on 3V3, MQ sensors on 5V (VIN)** | DHT11 data must stay at 3.3 V; MQ heaters need 5 V to work. |
| **C1/C2 = 100 nF ceramic ("104")** from each ESP32 signal point to GND *(optional, recommended)* | Smooths electrical noise → steadier gas numbers. You have these small orange/brown disc capacitors in your kit. |
| **C3 = 100 µF electrolytic** across the + and − rails *(optional, recommended)* | The two MQ heaters pull a lot of current. This "small battery" keeps the 5 V steady and helps stop ESP32 restarts ("brownout"). Any 47–470 µF, 10 V or more, works. |
| **ESP32 off the breadboard** with female-to-male wires | The ESP32 DevKit is too wide for one breadboard; this keeps all holes free. |
| **Empty pins: D2, D12, D15, TX0, RX0** | They can stop the ESP32 from booting or uploading. |

---

## Shopping list (all from your kit)

| Part | Qty |
|---|---|
| ESP32 DevKit V1 + **data** USB cable | 1 |
| MQ-7 module, MQ-135 (or MQ-2) module, DHT11 module (3 pins) | 1 each |
| 830-hole breadboard | 1 |
| Resistors **10 kΩ** (brown-black-orange-gold) | 4 |
| Resistors **220 Ω** (red-red-brown-gold), for the LEDs | 3 |
| LEDs green, yellow, red | 1 each |
| Ceramic capacitor **104** (100 nF) | 2 (optional) |
| Electrolytic capacitor **47–470 µF** (≥ 10 V) | 1 (optional) |
| **Female-to-male** jumper wires | **20** (9 for the ESP32, 11 for the sensors) |
| Male-to-male jumper wires | 5 (short ones to the power rails) |

> **Not enough female-to-male wires? Plan B:** put the two MQ boards **flat, sensor facing up**, with their pins pushed **down** into e1–e4 and e12–e15 (the board body lies over the middle gap). Use 3 female-to-male wires only for the DHT11 so it can sit 10 cm away. Holes stay exactly the same.

---

## Build it in 8 steps (USB unplugged!)

The numbers match the green badges in Picture 2.

1. **Power:** ESP32 **VIN** → top **+** rail (5 V). ESP32 **GND** (the one next to VIN) → top **−** rail.
2. **MQ-7 on wires:** VCC → **e1**, GND → **e2**, AO → **e4**. Leave **DO empty**. Then short wires **a1 → + rail**, **a2 → − rail**.
3. **MQ-7 resistors:** R1 10 kΩ **d4 ↔ d8**; R2 10 kΩ **a8 ↔ − rail**.
4. **MQ-135 / MQ-2 on wires:** VCC → **e12**, GND → **e13**, AO → **e15** (DO empty). **a12 → + rail**, **a13 → − rail**. R3 10 kΩ **d15 ↔ d19**; R4 10 kΩ **a19 ↔ − rail**.
5. **DHT11 on wires:** + → **e24**, OUT → **e25**, − → **e26**. **a26 → − rail**. Place the DHT11 **at least 10 cm** from the MQ sensors.
6. **Signals to the ESP32:** **b8 → D34**, **b19 → D35**, **b25 → D32**, **a24 → 3V3**.
7. **LEDs (optional):** long legs in **d30 / d33 / d36**, short legs in **d31 / d34 / d37**; 220 Ω from **b31 / b34 / b37** to the **− rail**; wires **b30 → D25**, **b33 → D26**, **b36 → D27**.
8. **Capacitors (optional, recommended):** C1 "104" **c8 ↔ − rail**, C2 "104" **c19 ↔ − rail**; C3 100 µF with the **long leg (+) in the + rail** and the **striped leg (−) in the − rail**.

### Final check before plugging in USB (2 minutes)
- [ ] VIN goes to **+**, GND goes to **−** (not swapped).
- [ ] No MQ **AO** wire goes straight to the ESP32: it always goes into the breadboard (e4 / e15) and through the resistors.
- [ ] Both **DO** pins are empty.
- [ ] DHT11 **+** goes to **3V3** (not VIN).
- [ ] The 100 µF capacitor's **stripe** is on the **− rail** (reversed electrolytic capacitors can pop).
- [ ] Some long breadboards split the rails in the middle (a gap in the red/blue line). If yours does, add a short wire across the gap.
- [ ] *(Multimeter)* USB unplugged: beep test between + rail and − rail must **not** beep.

### Power it up and test
1. Plug the USB cable into the laptop (a USB port directly on the laptop, not a hub).
2. Upload **`firmware/hardware_test/hardware_test.ino`** → Serial Monitor **115200** → press **EN**.
3. Watch the 3 LEDs light one by one, then wait for **`RESULT: 3/3 sensors OK`**.
4. Touch the MQ sensors after 2 minutes: **warm** = they get 5 V ✔.
5. Upload **`firmware/farm_air_monitor/farm_air_monitor.ino`** (no editing) and connect it to Wi-Fi from your phone: [EASY_SETUP.md](EASY_SETUP.md), part D.

**Good numbers to expect** (clean indoor air, after warm-up): MQ raw values roughly **200–900**, steady (jitter < 100 with C1/C2); DHT11 about room temperature, humidity 30–90 %.

---

## Tips so it keeps running well

- **Warm-up:** gas values are skipped for the first 2 minutes after power-on. Brand-new MQ sensors become stable after a few hours of being powered (24 h the very first time is ideal). Power it on ~30 minutes before your presentation.
- **Calibrate** once in clean outdoor air (dashboard → Live monitor → Calibrate).
- **Power:** a good, short USB cable directly in the laptop. If the ESP32 keeps restarting ("Brownout detector was triggered"), add C3 or use a 5 V 2 A phone charger (the data still goes over Wi-Fi).
- **Wi-Fi:** keep the ESP32 antenna (the metal end of the module, away from the USB socket) free: not under wires or metal.
- **Wires:** push every male end fully into the breadboard; a half-inserted wire gives jumpy or zero values.
- **Safety:** MQ sensors get warm (normal). Don't block their mesh. Test smoke only with an incense stick and an adult nearby, never an open flame or gas lighter.
