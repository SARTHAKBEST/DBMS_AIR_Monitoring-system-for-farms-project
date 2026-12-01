/*
  HARDWARE TEST for the Farm Air Monitor  (upload this FIRST, before farm_air_monitor.ino)
  ---------------------------------------------------------------------------------------
  No Wi-Fi, no laptop server needed. It checks every part and prints PASS / FAIL with the fix.

  How to use:
    1. Arduino IDE -> open this file -> Tools -> Board: "ESP32 Dev Module" -> choose the Port -> Upload
    2. Tools -> Serial Monitor -> speed 115200 -> press the EN button on the ESP32
    3. Read the report. Fix every FAIL (unplug USB while changing wires!), press EN again.
    4. When everything says PASS, upload firmware/farm_air_monitor/farm_air_monitor.ino

  Expected wiring (same as docs/GUIDE.md):
    DHT11 OUT -> D32, DHT11 + -> 3V3, DHT11 - -> GND
    MQ-7 AO  -> 10k/10k divider -> D34      MQ-135/MQ-2 AO -> 10k/10k divider -> D35
    MQ VCC -> 5V rail (from VIN), MQ GND -> GND rail
    LEDs (optional): green D25, yellow D26, red D27   Buzzer (optional, via transistor): D13
*/

// ---- Wrong board selected? This gives a clear message instead of "WiFi.h: No such file or directory" ----
#if !defined(ESP32)
#error "WRONG BOARD SELECTED! In Arduino IDE choose: Tools > Board > esp32 > ESP32 Dev Module (install 'esp32 by Espressif Systems' in Boards Manager first). This sketch does NOT work on an Arduino UNO."
#endif

#include <WiFi.h>
#include <DHT.h>

#define DHT_PIN     32
#define DHT_TYPE    DHT11
#define MQ7_PIN     34
#define GAS_PIN     35
#define LED_GREEN   25
#define LED_YELLOW  26
#define LED_RED     27
#define BUZZER_PIN  13

DHT dht(DHT_PIN, DHT_TYPE);
int round_ = 0;

void testLed(int pin, const char* name) {
  Serial.printf("  %s LED (pin D%d) should be ON for 1 second now...\n", name, pin);
  digitalWrite(pin, HIGH);
  delay(1000);
  digitalWrite(pin, LOW);
}

// Checks one MQ sensor. Returns true if it looks OK.
bool testGasSensor(int pin, const char* name) {
  long sumMv = 0;
  int lo = 4095, hi = 0;
  for (int i = 0; i < 20; i++) {
    int raw = analogRead(pin);
    lo = min(lo, raw);
    hi = max(hi, raw);
    sumMv += analogReadMilliVolts(pin);
    delay(5);
  }
  int pinMv = sumMv / 20;            // voltage the ESP32 sees (after the divider)
  int sensorMv = pinMv * 2;          // voltage the sensor's AO pin really gives (divider halves it)
  int raw = analogRead(pin);
  Serial.printf("  %-13s raw=%4d  ESP32 pin=%4d mV  sensor AO~%4d mV  jitter=%d  -> ",
                name, raw, pinMv, sensorMv, hi - lo);

  if (pinMv > 2900) {
    Serial.println("FAIL (TOO HIGH!)");
    Serial.println("      The ESP32 pin gets almost 3.3 V. The bottom resistor (R2 or R4, to the - rail) is probably");
    Serial.println("      missing, so the sensor's 5 V can reach the ESP32. UNPLUG USB NOW and fix the 2-resistor divider.");
    return false;
  }
  if (pinMv < 40) {
    Serial.println("FAIL (reads 0 V)");
    Serial.println("      Nothing arrives from the sensor. Check: 1) the module's 4 pins are pushed INTO breadboard holes");
    Serial.println("      (not pointing in the air), 2) VCC -> + rail and VIN -> + rail (5 V), 3) GND -> - rail,");
    Serial.println("      4) AO (not DO!) column -> top resistor, 5) the middle point of the 2 resistors -> this ESP32 pin.");
    return false;
  }
  if (hi - lo > 600) {
    Serial.println("WARNING (very unstable)");
    Serial.println("      Numbers jump a lot: a wire is loose. Push all wires of this sensor in firmly.");
    return false;
  }
  Serial.println("PASS");
  if (millis() < 120000) Serial.println("      (still warming up: values usually go DOWN for the first minutes, that's normal)");
  return true;
}

bool testDht() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) {
    Serial.println("  DHT11         -> FAIL (no answer)");
    Serial.println("      Check: 1) the 3 pins are pushed INTO the holes (label readable, pins DOWN), 2) + -> 3V3,");
    Serial.println("      3) - -> GND rail, 4) OUT/S/DATA column -> D32. Pin names are printed on the small black board.");
    return false;
  }
  Serial.printf("  DHT11         temperature=%.1f C  humidity=%.1f %%  -> ", t, h);
  if (t < 0 || t > 60 || h < 5 || h > 99) {
    Serial.println("WARNING (strange values, check the wires)");
    return false;
  }
  Serial.println("PASS  (breathe on it: humidity should go up)");
  return true;
}

void setup() {
  Serial.begin(115200);
  delay(800);
  Serial.println("\n\n==================== FARM AIR MONITOR - HARDWARE TEST ====================");
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_YELLOW, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  analogReadResolution(12);
  dht.begin();

  Serial.println("\n[1] LEDs and buzzer (skip if you did not connect them)");
  testLed(LED_GREEN, "GREEN");
  testLed(LED_YELLOW, "YELLOW");
  testLed(LED_RED, "RED");
  Serial.println("  Buzzer (D13) beeps for 0.3 s now...");
  digitalWrite(BUZZER_PIN, HIGH);
  delay(300);
  digitalWrite(BUZZER_PIN, LOW);
  Serial.println("  If an LED did not light: turn it around (long leg = +) or check its 220 ohm resistor goes to the - rail.");

  Serial.println("\n[2] Wi-Fi networks the ESP32 can see (it only sees 2.4 GHz):");
  WiFi.mode(WIFI_STA);
  int n = WiFi.scanNetworks();
  if (n <= 0) Serial.println("  none found");
  for (int i = 0; i < n && i < 10; i++) {
    Serial.printf("  %2d. %-32s signal %d dBm\n", i + 1, WiFi.SSID(i).c_str(), (int)WiFi.RSSI(i));
  }
  Serial.println("  Your Wi-Fi / hotspot name must be in this list, spelled exactly the same.");
  WiFi.scanDelete();

  Serial.println("\n[3] Sensors: a new report every 3 seconds. MQ sensors should feel WARM after 1-2 minutes.");
}

void loop() {
  round_++;
  Serial.printf("\n--- Sensor report #%d (%lu s after power-on) ---\n", round_, millis() / 1000);
  int ok = 0;
  ok += testDht();
  ok += testGasSensor(MQ7_PIN, "MQ-7 (D34)");
  ok += testGasSensor(GAS_PIN, "MQ-135 (D35)");
  if (ok == 3) {
    Serial.println("RESULT: 3/3 sensors OK. You can now upload firmware/farm_air_monitor/farm_air_monitor.ino");
    digitalWrite(LED_GREEN, HIGH);
    digitalWrite(LED_RED, LOW);
  } else {
    Serial.printf("RESULT: %d/3 sensors OK. Fix the FAIL lines above (unplug USB first), then press EN.\n", ok);
    digitalWrite(LED_GREEN, LOW);
    digitalWrite(LED_RED, HIGH);
  }
  delay(3000);
}
