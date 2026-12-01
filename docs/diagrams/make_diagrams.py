"""Draws the two hardware pictures used in docs/BEST_HARDWARE_SETUP.md:

    docs/connection_map.svg       which pin goes where (easy to understand)
    docs/wiring.svg               breadboard top view, hole by hole (easy to build)

Run:  python make_diagrams.py      (PNG copies are made by a browser screenshot)
"""
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent
FONT = 'font-family="Segoe UI, Arial, Helvetica, sans-serif"'
COL = dict(red="#d62728", black="#222222", orange="#f28e00", yellow="#d9b400", blue="#1f6fd1",
           green="#1a9a3a", purple="#7b3fc4", brown="#8a5a2b")


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.out = w, h, []
        self.add(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" {FONT}>')
        self.add('<rect width="100%" height="100%" fill="#ffffff"/>')

    def add(self, s):
        self.out.append(s)

    def text(self, x, y, s, size=13, color="#222", weight=400, anchor="start"):
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{s}</text>')

    def wire(self, pts, color, width=4, dash=None, ends=True):
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        self.add(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{width + 3}" stroke-linejoin="round" stroke-linecap="round"/>')
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"{dash_attr}/>')
        if ends:
            for x, y in (pts[0], pts[-1]):
                self.add(f'<circle cx="{x}" cy="{y}" r="3.5" fill="{color}"/>')

    def resistor(self, p1, p2, label="", lx=0, ly=0, lanchor="middle", bands=("#6b3e14", "#111", "#e07b00")):
        (x1, y1), (x2, y2) = p1, p2
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#777" stroke-width="2"/>')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        horiz = abs(x2 - x1) > abs(y2 - y1)
        w, h = (38, 13) if horiz else (13, 32)
        self.add(f'<rect x="{mx - w / 2}" y="{my - h / 2}" width="{w}" height="{h}" rx="5" fill="#e9c98f" stroke="#a5865a"/>')
        for k, band in zip((-1, 0, 1), bands):      # default brown-black-orange = 10k
            if horiz:
                self.add(f'<rect x="{mx + k * 8 - 1.5}" y="{my - h / 2}" width="3" height="{h}" fill="{band}"/>')
            else:
                self.add(f'<rect x="{mx - w / 2}" y="{my + k * 7 - 1.5}" width="{w}" height="3" fill="{band}"/>')
        for x, y in (p1, p2):
            self.add(f'<circle cx="{x}" cy="{y}" r="3.5" fill="#777"/>')
        if label:
            self.text(mx + lx, my + ly, label, 11, "#5a3a12", 700, lanchor)

    def ceramic(self, p1, p2, label="", lx=0, ly=0, lanchor="start"):
        (x1, y1), (x2, y2) = p1, p2
        self.add(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#777" stroke-width="2"/>')
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        self.add(f'<ellipse cx="{mx}" cy="{my}" rx="9" ry="8" fill="#e8973a" stroke="#a65d14"/>')
        self.text(mx, my + 3.5, "104", 7, "#3b1f00", 700, "middle")
        for x, y in (p1, p2):
            self.add(f'<circle cx="{x}" cy="{y}" r="3.5" fill="#777"/>')
        if label:
            self.text(mx + lx, my + ly, label, 11, "#7a4300", 700, lanchor)

    def electrolytic(self, x, y_top, y_bot, label="", lx=0, ly=0):
        self.add(f'<line x1="{x}" y1="{y_top}" x2="{x}" y2="{y_bot}" stroke="#777" stroke-width="2"/>')
        my = (y_top + y_bot) / 2
        self.add(f'<rect x="{x - 9}" y="{my - 13}" width="18" height="26" rx="4" fill="#2a4fb0" stroke="#1a2f6a"/>')
        self.add(f'<rect x="{x - 9}" y="{my + 5}" width="18" height="8" fill="#cfd8f5"/>')     # stripe = minus
        self.text(x, my + 12, "−", 9, "#1a2f6a", 700, "middle")
        self.text(x, my - 3, "+", 10, "#fff", 700, "middle")
        for yy in (y_top, y_bot):
            self.add(f'<circle cx="{x}" cy="{yy}" r="3.5" fill="#777"/>')
        if label:
            self.text(x + lx, my + ly, label, 11, "#1a2f6a", 700)

    def pill(self, x, y, label, kind):
        fill, ink = {"5v": ("#fde3e3", COL["red"]), "gnd": ("#e6e6e6", "#222"), "3v3": ("#ffeccc", "#9a5a00")}[kind]
        w = 14 + 7.2 * len(label)
        self.add(f'<rect x="{x}" y="{y - 13}" width="{w}" height="26" rx="13" fill="{fill}" stroke="{ink}" stroke-width="1.5"/>')
        self.text(x + w / 2, y + 4.5, label, 12, ink, 700, "middle")
        return w

    def badge(self, x, y, n):
        self.add(f'<circle cx="{x}" cy="{y}" r="12" fill="#103a30"/>')
        self.text(x, y + 4.5, str(n), 13, "#c3ef97", 800, "middle")

    def save(self, name):
        self.add("</svg>")
        (DOCS / name).write_text("\n".join(self.out), encoding="utf-8")
        print("wrote", DOCS / name)


# =====================================================================================
#  1. CONNECTION MAP
# =====================================================================================
def connection_map():
    s = Svg(1400, 1230)
    s.text(40, 46, "Farm Air Monitor · how every wire connects", 26, "#103a30", 800)
    s.text(40, 74, "Read each row from left (sensor) to right (ESP32). Pills with the same name = the same breadboard power line.", 14, "#555")

    # ESP32 block on the right
    ex = 1120
    s.add(f'<rect x="{ex}" y="108" width="250" height="1040" rx="14" fill="#1d1d1d"/>')
    s.text(ex + 125, 100, "ESP32 DevKit V1", 16, "#103a30", 800, "middle")
    s.add(f'<rect x="{ex + 70}" y="560" width="110" height="140" rx="6" fill="#9a9a9a"/>')
    s.text(ex + 125, 635, "ESP-WROOM-32", 11, "#111", 700, "middle")
    s.add(f'<rect x="{ex + 175}" y="1100" width="50" height="38" rx="4" fill="#bbb"/>')
    s.text(ex + 200, 1124, "USB", 11, "#111", 700, "middle")
    s.text(ex + 125, 1170, "USB cable → laptop", 12, "#555", 400, "middle")
    s.text(ex + 125, 1188, "(power + program upload)", 12, "#555", 400, "middle")

    def esp_pin(y, name, note=""):
        s.add(f'<circle cx="{ex}" cy="{y}" r="7" fill="#ffd24a" stroke="#1d1d1d" stroke-width="2"/>')
        s.text(ex + 16, y + 5, name, 15, "#ffd24a", 800)
        if note:
            s.text(ex + 16, y + 21, note, 10.5, "#bbb")

    def card(x, y, w, h, title, sub, color, pins):
        s.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{color}"/>')
        s.text(x + 14, y + 26, title, 17, "#fff", 800)
        s.text(x + 14, y + 45, sub, 12, "#dfe8ff")
        for label, py in pins:
            s.add(f'<circle cx="{x + w}" cy="{py}" r="6" fill="#ddd" stroke="#555"/>')
            s.text(x + w - 12, py + 4.5, label, 12.5, "#fff", 700, "end")

    # ---- Row 0: power
    card(40, 110, 330, 120, "Power", "", "#3d5a52", [])
    s.text(54, 160, "The USB cable powers the ESP32.", 13, "#fff")
    s.text(54, 180, "VIN gives 5 V (MQ heaters), 3V3 gives 3.3 V", 13, "#fff")
    s.text(54, 200, "(DHT11). Everything shares GND.", 13, "#fff")
    esp_pin(140, "VIN", "5 V out (USB)")
    esp_pin(200, "GND")
    s.wire([(ex, 140), (760, 140)], COL["red"])
    s.wire([(ex, 200), (760, 200)], COL["black"])
    s.pill(640, 140, "5V rail (+)", "5v")
    s.pill(640, 200, "GND rail (−)", "gnd")
    s.electrolytic(930, 140, 200, "C3 100 µF", 18, -4)
    s.text(948, 186, "optional: steadier power", 11, "#1a2f6a")
    s.text(948, 230, "long leg + to 5V, stripe − to GND", 11, "#1a2f6a")

    # ---- Rows 1 + 2: MQ sensors (same pattern)
    def mq_row(y0, title, sub, pin_name, color, rnames, cname):
        card(40, y0, 200, 170, title, sub, "#1b3f8f",
             [("VCC", y0 + 30 + 40 * 0 + 0), ("GND", y0 + 70), ("DO", y0 + 105), ("AO", y0 + 140)])
        vcc, gnd, do, ao = y0 + 30, y0 + 70, y0 + 105, y0 + 140
        s.wire([(240, vcc), (300, vcc)], COL["red"])
        s.pill(300, vcc, "5V rail (+)", "5v")
        s.wire([(240, gnd), (300, gnd)], COL["black"])
        s.pill(300, gnd, "GND rail (−)", "gnd")
        s.text(256, do + 5, "✕ DO: leave empty", 12, "#b00020", 700)
        # AO -> R1 -> middle point -> ESP pin
        s.wire([(240, ao), (300, ao)], COL["brown"], ends=False)
        s.resistor((300, ao), (400, ao), rnames[0] + " 10 kΩ", 0, -14)
        s.wire([(400, ao), (ex, ao)], color)
        s.add(f'<circle cx="500" cy="{ao}" r="7" fill="{color}" stroke="#fff" stroke-width="2"/>')
        s.text(520, ao - 10, "middle point = HALF voltage (max 2.5 V) → safe for the ESP32", 12.5, "#333", 700)
        esp_pin(ao, pin_name, "analog input")
        # middle point -> R2 -> GND
        s.resistor((500, ao), (500, ao + 85), rnames[1] + " 10 kΩ", -14, 4, "end")
        s.pill(452, ao + 100, "GND rail (−)", "gnd")
        # optional ceramic capacitor
        s.wire([(680, ao), (680, ao + 20)], color, 3, ends=False)
        s.ceramic((680, ao + 20), (680, ao + 85))
        s.pill(632, ao + 100, "GND rail (−)", "gnd")
        s.text(700, ao + 50, cname + " 100 nF ceramic (“104”)", 12, "#7a4300", 700)
        s.text(700, ao + 66, "optional: calmer, less jumpy readings", 11.5, "#7a4300")

    mq_row(280, "MQ-7", "carbon monoxide (CO)", "D34", COL["yellow"], ("R1", "R2"), "C1")
    mq_row(560, "MQ-135 / MQ-2", "smoke, ammonia, gases", "D35", COL["blue"], ("R3", "R4"), "C2")

    # ---- Row 3: DHT11
    y0 = 850
    card(40, y0, 200, 130, "DHT11", "temperature + humidity", "#127a8a",
         [("+", y0 + 40), ("OUT", y0 + 75), ("−", y0 + 110)])
    s.wire([(240, y0 + 40), (ex, y0 + 40)], COL["orange"])
    esp_pin(y0 + 40, "3V3", "3.3 V out")
    s.text(560, y0 + 32, "3.3 V power (NOT 5 V)", 12, "#9a5a00", 700)
    s.wire([(240, y0 + 75), (ex, y0 + 75)], COL["green"])
    esp_pin(y0 + 75, "D32", "digital data")
    s.text(560, y0 + 67, "data wire", 12, COL["green"], 700)
    s.wire([(240, y0 + 110), (300, y0 + 110)], COL["black"])
    s.pill(300, y0 + 110, "GND rail (−)", "gnd")
    s.add(f'<rect x="460" y="{y0 + 96}" width="560" height="28" rx="8" fill="#fff4dc"/>')
    s.text(472, y0 + 115, "⚠ Keep the DHT11 at least 10 cm away from the MQ sensors: their heaters are hot.", 12.5, "#7a4b00", 700)

    # ---- Row 4: LEDs
    y0 = 1010
    s.add(f'<rect x="40" y="{y0}" width="200" height="130" rx="12" fill="#5b3a8a"/>')
    s.text(54, y0 + 26, "Alarm LEDs", 17, "#fff", 800)
    s.text(54, y0 + 45, "optional: green / yellow / red", 12, "#e8dcff")
    s.text(54, y0 + 64, "long leg (+) points to", 12, "#e8dcff")
    s.text(54, y0 + 80, "the ESP32 pin", 12, "#e8dcff")
    for i, (name, fill, label) in enumerate((("D25", "#29b34a", "green = good"), ("D26", "#f5c400", "yellow = moderate"),
                                             ("D27", "#e53935", "red = poor / danger"))):
        y = y0 + 25 + i * 42
        esp_pin(y, name)
        s.wire([(ex, y), (840, y)], COL["purple"], 3)
        s.add(f'<polygon points="840,{y - 11} 840,{y + 11} 818,{y}" fill="{fill}" stroke="#444"/>')   # LED (arrow = current)
        s.add(f'<line x1="816" y1="{y - 11}" x2="816" y2="{y + 11}" stroke="#444" stroke-width="3"/>')
        s.text(860, y - 8, label, 11.5, "#444", 700)
        s.wire([(816, y), (700, y)], "#777", 2, ends=False)
        s.resistor((620, y), (700, y), "220 Ω" if i == 0 else "", 0, -12, bands=("#c62828", "#c62828", "#6b3e14"))
        s.wire([(620, y), (580, y)], "#777", 2, ends=False)
        s.pill(460, y, "GND rail (−)", "gnd")

    s.add('<rect x="40" y="1160" width="1060" height="56" rx="10" fill="#eef5ea"/>')
    s.text(56, 1184, "Golden rules:  ① unplug USB while wiring   ② never connect an MQ AO pin straight to the ESP32 (always the 2 resistors)", 13, "#103a30", 700)
    s.text(56, 1204, "③ MQ VCC → 5V rail, DHT11 + → 3V3   ④ all GND together   ⑤ ESP32 pins D2, D12, D15, TX0, RX0 stay empty", 13, "#103a30", 700)
    s.save("connection_map.svg")


# =====================================================================================
#  2. BREADBOARD (top view, hole by hole)
# =====================================================================================
def breadboard(easy=False):
    P, X0, TOP = 24, 110, 60
    def cx(c): return X0 + (c - 1) * P
    ROW = {r: TOP + 300 + i * P for i, r in enumerate("abcde")}
    ROW.update({r: TOP + 434 + i * P for i, r in enumerate("fghij")})
    RA_PLUS, RA_MINUS, RJ_PLUS, RJ_MINUS = TOP + 240, TOP + 262, TOP + 560, TOP + 582
    COLS = 40
    ESP_X0, ESP_BOT, ESP_TOP = 285, TOP + 140, TOP + 40
    BOT = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
    TOPROW = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2", "RX2", "D4", "D2", "D15", "GND", "3V3"]

    def pin(name, row="bot"):
        names = BOT if row == "bot" else TOPROW
        return ESP_X0 + names.index(name) * 30, (ESP_BOT if row == "bot" else ESP_TOP)

    s = Svg(1200, 1070 if easy else 1130)
    if easy:
        s.text(20, 34, "EASIEST setup · only 3 sensors + 4 resistors (no LEDs, no capacitors)", 22, "#103a30", 800)
        s.text(20, 54, "Sensors hang on female-to-male wires. Numbers = build order. Everything else is done by the software.", 13, "#555")
    else:
        s.text(20, 34, "Best breadboard setup · top view, hole by hole", 22, "#103a30", 800)
        s.text(20, 54, "Sensors hang on female-to-male wires (no pins in the air, DHT11 away from the hot MQ heaters). Numbers = build order.", 13, "#555")

    # ESP32
    s.add(f'<rect x="{ESP_X0 - 25}" y="{TOP + 20}" width="470" height="140" rx="10" fill="#1d1d1d"/>')
    s.add(f'<rect x="{ESP_X0 + 40}" y="{TOP + 62}" width="150" height="56" rx="4" fill="#9a9a9a"/>')
    s.text(ESP_X0 + 115, TOP + 95, "ESP-WROOM-32", 12, "#111", 400, "middle")
    s.add(f'<rect x="{ESP_X0 + 440}" y="{TOP + 70}" width="34" height="40" rx="4" fill="#bbb"/>')
    s.text(ESP_X0 + 457, TOP + 94, "USB", 10, "#111", 400, "middle")
    s.text(ESP_X0 + 300, TOP + 96, "ESP32 DevKit V1", 15, "#fff", 700, "middle")
    for row, names in (("bot", BOT), ("top", TOPROW)):
        for n in names:
            x, y = pin(n, row)
            used = n in ("D34", "D35", "D32", "VIN", "3V3") + (() if easy else ("D25", "D26", "D27")) or (n == "GND" and row == "bot")
            s.add(f'<circle cx="{x}" cy="{y}" r="5" fill="{"#ffd24a" if used else "#777"}"/>')
            s.text(x, y - 10 if row == "bot" else y + 18, n, 9.5, "#ffd24a" if used else "#aaa", 700 if used else 400, "middle")

    # breadboard body, rails, holes
    s.add(f'<rect x="80" y="{TOP + 220}" width="{cx(COLS) - 50}" height="382" rx="8" fill="#f3f1ea" stroke="#cfcac0"/>')
    for y, colr, sign in ((RA_PLUS, COL["red"], "+"), (RA_MINUS, "#1f6fd1", "−"), (RJ_PLUS, COL["red"], "+"), (RJ_MINUS, "#1f6fd1", "−")):
        ly = y - 11 if sign == "+" else y + 11
        s.add(f'<line x1="90" x2="{cx(COLS) + 20}" y1="{ly}" y2="{ly}" stroke="{colr}" stroke-width="2"/>')
        s.text(86, y + 4, sign, 13, colr, 700, "end")
        for c in range(1, COLS + 1):
            s.add(f'<rect x="{cx(c) - 3}" y="{y - 3}" width="6" height="6" fill="#b9b3a6"/>')
    s.text(cx(COLS) + 26, RA_PLUS + 4, "5V (VIN)", 12, COL["red"], 700)
    s.text(cx(COLS) + 26, RA_MINUS + 4, "GND", 12, "#1f6fd1", 700)
    s.text(cx(COLS) + 26, RJ_PLUS + 4, "not used", 12, "#999")
    s.add(f'<rect x="90" y="{(ROW["e"] + ROW["f"]) // 2 - 6}" width="{cx(COLS) - 70}" height="12" fill="#e4e0d6"/>')
    for r, y in ROW.items():
        s.text(96, y + 4, r, 11, "#8a8478")
        for c in range(1, COLS + 1):
            s.add(f'<rect x="{cx(c) - 3}" y="{y - 3}" width="6" height="6" fill="#b9b3a6"/>')
    for c in (1, 5, 10, 15, 20, 25, 30, 35, 40):
        s.text(cx(c), TOP + 290, str(c), 10, "#8a8478", 400, "middle")

    # sensor modules below the board, connected with female-to-male wires to row e
    MOD_Y = RJ_MINUS + 70
    def module(first_col, x, title, sub, pins, color, width=170):
        s.add(f'<rect x="{x}" y="{MOD_Y}" width="{width}" height="96" rx="10" fill="{color}"/>')
        s.text(x + 10, MOD_Y + 40, title, 14, "#fff", 800)
        s.text(x + 10, MOD_Y + 57, sub, 11, "#e8eefc")
        for i, (label, wcol) in enumerate(pins):
            px = x + 22 + i * 36
            s.add(f'<rect x="{px - 4}" y="{MOD_Y - 12}" width="8" height="14" fill="#c9a227"/>')     # header pin
            s.text(px, MOD_Y + 16, label, 10, "#fff", 700, "middle")
            if wcol:
                hole = (cx(first_col + i), ROW["e"])
                s.wire([hole, (hole[0], ROW["e"] + 40), (px, MOD_Y - 40), (px, MOD_Y - 12)], wcol, 3.5)
            else:
                s.text(px, MOD_Y - 20, "✕", 14, "#b00020", 800, "middle")
    module(1, 92, "MQ-7", "carbon monoxide", [("VCC", COL["red"]), ("GND", COL["black"]), ("DO", None), ("AO", COL["brown"])], "#1b3f8f")
    module(12, 352, "MQ-135 / MQ-2", "smoke &amp; gases", [("VCC", COL["red"]), ("GND", COL["black"]), ("DO", None), ("AO", COL["brown"])], "#1b3f8f")
    module(24, 760, "DHT11", "temp + humidity", [("+", COL["orange"]), ("OUT", COL["green"]), ("−", COL["black"])], "#127a8a", 150)
    s.text(760, MOD_Y + 118, "≥ 10 cm away from the MQ sensors", 12, "#7a4b00", 700)
    s.text(92, MOD_Y + 118, "female end on the module pin, male end in the hole", 12, "#555", 700)
    s.text(352, MOD_Y + 136, "MQ boards: sensor facing UP, get warm (normal)", 12, "#555")

    # power wires
    s.wire([pin("VIN"), (pin("VIN")[0], TOP + 200), (cx(28), TOP + 200), (cx(28), RA_PLUS)], COL["red"])
    s.wire([pin("GND"), (pin("GND")[0], TOP + 190), (cx(27) - 6, TOP + 190), (cx(27), RA_MINUS)], COL["black"])
    # MQ-7 power + divider + capacitor + signal
    s.wire([(cx(1), ROW["a"]), (cx(1) - 12, TOP + 276), (cx(1), RA_PLUS)], COL["red"], 3)
    s.wire([(cx(2), ROW["a"]), (cx(2), RA_MINUS)], COL["black"], 3)
    s.resistor((cx(4), ROW["d"]), (cx(8), ROW["d"]), "R1 10k", 0, 22)
    s.resistor((cx(8), ROW["a"]), (cx(8), RA_MINUS), "R2 10k", -14, 4, "end")
    if not easy:
        s.ceramic((cx(8), ROW["c"]), (cx(7) - 6, RA_MINUS), "C1", -30, 14)
    s.wire([(cx(8), ROW["b"]), (cx(8) + 18, ROW["b"] - 20), pin("D34")], COL["yellow"])
    # MQ-135/MQ-2
    s.wire([(cx(12), ROW["a"]), (cx(12) - 12, TOP + 276), (cx(12), RA_PLUS)], COL["red"], 3)
    s.wire([(cx(13), ROW["a"]), (cx(13), RA_MINUS)], COL["black"], 3)
    s.resistor((cx(15), ROW["d"]), (cx(19), ROW["d"]), "R3 10k", 0, 22)
    s.resistor((cx(19), ROW["a"]), (cx(19), RA_MINUS), "R4 10k", -26, 70, "end")
    if not easy:
        s.ceramic((cx(19), ROW["c"]), (cx(20) + 6, RA_MINUS), "C2", 18, 14)
    s.wire([(cx(19), ROW["b"]), (cx(19) - 18, ROW["b"] - 20), pin("D35")], COL["blue"])
    # DHT11
    s.wire([(cx(24), ROW["a"]), (cx(24), TOP + 210), (790, TOP + 210), (790, TOP + 12), (pin("3V3", "top")[0], TOP + 12),
            pin("3V3", "top")], COL["orange"])
    s.wire([(cx(25), ROW["b"]), (cx(25) - 14, ROW["b"] - 24), pin("D32")], COL["green"])
    s.wire([(cx(26), ROW["a"]), (cx(26), RA_MINUS)], COL["black"], 3)
    if easy:
        return finish_easy(s, cx, ROW, MOD_Y, TOP)
    # big capacitor across the power rails
    s.electrolytic(cx(22), RA_PLUS, RA_MINUS)
    s.add(f'<line x1="{cx(22)}" y1="{RA_MINUS + 14}" x2="{cx(22)}" y2="{ROW["f"] + 58}" stroke="#1a2f6a" stroke-width="1" stroke-dasharray="3 3"/>')
    s.text(cx(22), ROW["f"] + 76, "C3 100 µF across the rails:", 11, "#1a2f6a", 700, "middle")
    s.text(cx(22), ROW["f"] + 90, "long leg in +, stripe (−) in −", 11, "#1a2f6a", 400, "middle")
    # LEDs
    for a, fill, name, gp in ((30, "#29b34a", "green", "D25"), (33, "#f5c400", "yellow", "D26"), (36, "#e53935", "red", "D27")):
        xa, xk, y = cx(a), cx(a + 1), ROW["d"]
        s.add(f'<line x1="{xa}" y1="{y}" x2="{xk}" y2="{y}" stroke="#777" stroke-width="2"/>')
        s.add(f'<circle cx="{(xa + xk) / 2}" cy="{y}" r="9" fill="{fill}" stroke="#555"/>')
        s.text((xa + xk) / 2, y + 24, name, 9.5, "#444", 400, "middle")
        s.text(xa, y + 36, "long", 8.5, "#666", 400, "middle")
        s.resistor((cx(a + 1), ROW["b"]), (cx(a + 1), RA_MINUS), "220Ω", 22, 30, bands=("#c62828", "#c62828", "#6b3e14"))
        s.wire([(cx(a), ROW["b"]), (cx(a) - 10, ROW["b"] - 30), pin(gp)], COL["purple"], 3, "6 4")

    # build-order badges
    for n, (x, y) in enumerate([(cx(29) + 14, TOP + 196), (cx(3), ROW["e"] + 52), (cx(6), ROW["d"] + 40),
                                (cx(14), ROW["e"] + 52), (cx(25), ROW["e"] + 52), (cx(10), TOP + 214),
                                (cx(34) + 12, ROW["d"] + 46), (cx(22) + 26, TOP + 251)], start=1):
        s.badge(x, y, n)

    # legend
    lx, ly = 905, TOP + 26
    s.text(lx, ly, "Wires", 12, "#222", 700)
    for i, (c, lab) in enumerate((("red", "5V power"), ("black", "GND"), ("orange", "3.3V to DHT11"), ("brown", "MQ AO (before resistors)"),
                                  ("yellow", "MQ-7 signal → D34"), ("blue", "MQ-135 signal → D35"), ("green", "DHT11 data → D32"),
                                  ("purple", "LEDs → D25/26/27"))):
        y = ly + 16 + i * 16
        s.add(f'<line x1="{lx}" x2="{lx + 22}" y1="{y - 4}" y2="{y - 4}" stroke="{COL[c]}" stroke-width="4"/>')
        s.text(lx + 28, y, lab, 11)

    # build steps
    steps = [
        "① Power: ESP32 VIN → + rail (5 V), ESP32 GND → − rail.",
        "② MQ-7 on 3 female-to-male wires: VCC→e1, GND→e2, AO→e4 (DO empty). Then a1 → + rail, a2 → − rail.",
        "③ MQ-7 resistors: R1 10k d4↔d8, R2 10k a8↔− rail. (10k = brown-black-orange)",
        "④ MQ-135/MQ-2: VCC→e12, GND→e13, AO→e15; a12 → +, a13 → −; R3 d15↔d19, R4 a19↔− rail.",
        "⑤ DHT11 on 3 wires: + → e24, OUT → e25, − → e26; a26 → − rail. Put it ≥ 10 cm from the MQ sensors.",
        "⑥ Signals to the ESP32: b8 → D34, b19 → D35, b25 → D32, a24 → 3V3.",
        "⑦ LEDs (optional): long legs d30/d33/d36, short legs d31/d34/d37, 220Ω b31/b34/b37 → − rail; b30→D25, b33→D26, b36→D27.",
        "⑧ Capacitors (optional, recommended): C1 104 c8 ↔ − rail, C2 104 c19 ↔ − rail, C3 100 µF across + and − rails.",
        "Then: check with the picture, plug in USB, upload firmware/hardware_test → wait for “3/3 sensors OK”.",
    ]
    y = MOD_Y + 170
    s.add(f'<rect x="20" y="{y - 24}" width="1160" height="{len(steps) * 21 + 22}" rx="10" fill="#eef5ea"/>')
    for i, line in enumerate(steps):
        s.text(34, y + i * 21, line, 13, "#103a30", 700 if i == len(steps) - 1 else 400)
    s.save("wiring.svg")


def finish_easy(s, cx, ROW, MOD_Y, TOP):
    for n, (x, y) in enumerate([(cx(29) + 14, TOP + 196), (cx(3), ROW["e"] + 52), (cx(6), ROW["d"] + 40),
                                (cx(14), ROW["e"] + 52), (cx(25), ROW["e"] + 52), (cx(10), TOP + 214)], start=1):
        s.badge(x, y, n)
    lx, ly = 905, TOP + 26
    s.text(lx, ly, "Wires", 12, "#222", 700)
    for i, (c, lab) in enumerate((("red", "5V power"), ("black", "GND"), ("orange", "3.3V to DHT11"), ("brown", "MQ AO (before resistors)"),
                                  ("yellow", "MQ-7 signal → D34"), ("blue", "MQ-135 signal → D35"), ("green", "DHT11 data → D32"))):
        y = ly + 16 + i * 16
        s.add(f'<line x1="{lx}" x2="{lx + 22}" y1="{y - 4}" y2="{y - 4}" stroke="{COL[c]}" stroke-width="4"/>')
        s.text(lx + 28, y, lab, 11)
    steps = [
        "① Power: ESP32 VIN → + rail (5 V), ESP32 GND → − rail.",
        "② MQ-7 on 3 female-to-male wires: VCC→e1, GND→e2, AO→e4 (DO empty). Then a1 → + rail, a2 → − rail.",
        "③ MQ-7 resistors: R1 10k d4↔d8, R2 10k a8↔− rail. (10k = brown-black-orange)",
        "④ MQ-135/MQ-2: VCC→e12, GND→e13, AO→e15; a12 → +, a13 → −; R3 d15↔d19, R4 a19↔− rail.",
        "⑤ DHT11 on 3 wires: + → e24, OUT → e25, − → e26; a26 → − rail. Keep it ≥ 10 cm from the MQ sensors.",
        "⑥ Signals to the ESP32: b8 → D34, b19 → D35, b25 → D32, a24 → 3V3.",
        "Then: plug in USB → upload farm_air_monitor.ino → phone: Wi-Fi “FarmAir-Setup” → choose your Wi-Fi → done.",
    ]
    y = MOD_Y + 170
    s.add(f'<rect x="20" y="{y - 24}" width="1160" height="{len(steps) * 21 + 22}" rx="10" fill="#eef5ea"/>')
    for i, line in enumerate(steps):
        s.text(34, y + i * 21, line, 13, "#103a30", 700 if i == len(steps) - 1 else 400)
    s.save("wiring_easy.svg")


if __name__ == "__main__":
    connection_map()
    breadboard()
    breadboard(easy=True)
