/*
  Farm Air Monitor - ESP32 firmware
  ---------------------------------
  Board  : ESP32 DevKit V1 (30 pins)  -> in Arduino IDE choose "ESP32 Dev Module"
  Sensors: DHT11  (temperature + humidity)  DATA -> GPIO 32 (D32)
           MQ-7   (carbon monoxide)         AO   -> 2 resistors -> GPIO 34 (D34)
           MQ-135 or MQ-2 (smoke / gases)   AO   -> 2 resistors -> GPIO 35 (D35)
  Optional: green LED GPIO 25, yellow LED GPIO 26, red LED GPIO 27, buzzer (via transistor) GPIO 13

  What it does, every 3 seconds:
    1. reads the 3 sensors (raw values)
    2. sends them as JSON over Wi-Fi to the laptop:  POST http://LAPTOP-IP:8000/api/readings
       -> the laptop stores every reading in the database with date + time
    3. the laptop answers GOOD / MODERATE / POOR / DANGER  -> we switch the LEDs / buzzer
  It ALSO shows its own local test page: open  http://ESP32-IP/  (printed in the Serial Monitor)
  on any phone/laptop on the same Wi-Fi to see the live sensor values and whether the laptop saved them.

  Libraries to install (Arduino IDE -> Tools -> Manage Libraries):
    "DHT sensor library" by Adafruit  (also click "Install all" for "Adafruit Unified Sensor")
  WiFi.h, HTTPClient.h, WebServer.h and ESPmDNS.h come with the ESP32 board package.
*/

#include <WiFi.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <ESPmDNS.h>
#include <DHT.h>

// ==================== CHANGE THESE 4 LINES ====================
const char* WIFI_NAME     = "YOUR_WIFI_NAME";        // 2.4 GHz Wi-Fi (ESP32 cannot use 5 GHz)
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* SERVER_URL    = "http://192.168.1.50:8000/api/readings";  // replace with the one printed by 2_START_PROJECT.bat
const char* DEVICE_KEY    = "PASTE_DEVICE_KEY_FROM_backend/.env";     // printed by 2_START_PROJECT.bat
// ===============================================================
// (This is NOT the OpenAI key. The OpenAI key stays only on the laptop in backend/.env)

const char* DEVICE_ID = "esp32-farm-01";      // letters, numbers, - or _
const char* LOCATION  = "North wheat field";  // the AREA name shown in the dashboard and used by the AI
// Area type: "farm", "greenhouse", "cattle_shed", "vehicle_area", "storage" or "other"
const char* AREA_TYPE = "farm";

// ---- pins (do not use D2, D12, D15, TX0, RX0: they disturb booting / USB) ----
#define DHT_PIN     32      // D32
#define DHT_TYPE    DHT11
#define MQ7_PIN     34      // ADC1 pin: still works while Wi-Fi is on (ADC2 pins do NOT)
#define GAS_PIN     35      // ADC1 pin
#define LED_GREEN   25
#define LED_YELLOW  26
#define LED_RED     27
#define BUZZER_PIN  13

const unsigned long SEND_EVERY_MS = 3000;     // 3 seconds = real-time raw data
const unsigned long WARMUP_MS     = 120000;   // MQ heaters need ~2 minutes before numbers make sense

DHT dht(DHT_PIN, DHT_TYPE);
WebServer web(80);                            // the ESP32's own little test page
unsigned long lastSend = 0;

// latest values, shown on the local test page
float lastTemp = NAN, lastHum = NAN;
int lastCo = 0, lastGas = 0;
int lastCode = 0;                 // HTTP answer of the laptop (201 = saved)
String lastStatus = "-";          // GOOD / MODERATE / POOR / DANGER from the laptop
unsigned long savedCount = 0, failedCount = 0;
bool configOk = true;

// Read an analog pin 20 times and take the average (removes jitter)
int readAverage(int pin) {
  long sum = 0;
  for (int i = 0; i < 20; i++) {
    sum += analogRead(pin);
    delay(5);
  }
  return sum / 20;
}

// "http://192.168.1.50:8000/api/readings" -> "http://192.168.1.50:8000"
String dashboardUrl() {
  String url = SERVER_URL;
  int cut = url.indexOf("/api/");
  return cut > 0 ? url.substring(0, cut) : url;
}

String laptopMessage() {
  if (!configOk) return "NOT SENDING: fill in WIFI_NAME, WIFI_PASSWORD, SERVER_URL and DEVICE_KEY in the sketch";
  if (lastCode == 201) return "Saved in the laptop database";
  if (lastCode == 401) return "Laptop refused: DEVICE_KEY is wrong (copy it again from the black window)";
  if (lastCode < 0) return "Cannot reach the laptop: is 2_START_PROJECT.bat running? Same Wi-Fi? Firewall? Correct IP?";
  if (lastCode == 0) return "Waiting for the first reading...";
  return "Laptop answered HTTP " + String(lastCode);
}

String fmt(float v) { return isnan(v) ? String("--") : String(v, 1); }

void handleRoot() {
  bool ok = lastCode == 201;
  String html;
  html.reserve(2600);
  html += F("<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<meta http-equiv='refresh' content='3'><title>ESP32 Farm Air</title><style>"
            "body{font-family:system-ui,sans-serif;margin:0;background:#f4f6f1;color:#191919}"
            "header{background:#103a30;color:#fff;padding:14px 16px;font-size:20px;font-weight:700}"
            "main{padding:16px;max-width:640px;margin:auto}.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}"
            ".c{background:#fff;border:1px solid #ddd;border-radius:12px;padding:12px}.c b{display:block;font-size:26px}"
            ".s{padding:10px 12px;border-radius:10px;margin:12px 0;font-weight:600}.ok{background:#dff3e2}.bad{background:#fde2e1}"
            "a{color:#1d6b4f;font-weight:700}small{color:#666}</style></head><body><header>ESP32 &middot; Farm Air Monitor</header><main>");
  html += "<p><b>" + String(LOCATION) + "</b> (" + AREA_TYPE + ") &middot; device " + DEVICE_ID + "</p>";
  html += "<div class='grid'>";
  html += "<div class='c'>Temperature (DHT11)<b>" + fmt(lastTemp) + " &deg;C</b></div>";
  html += "<div class='c'>Humidity (DHT11)<b>" + fmt(lastHum) + " %</b></div>";
  html += "<div class='c'>MQ-7 raw (D34)<b>" + String(lastCo) + "</b><small>0-4095</small></div>";
  html += "<div class='c'>MQ-135/MQ-2 raw (D35)<b>" + String(lastGas) + "</b><small>0-4095</small></div>";
  html += "</div>";
  html += "<div class='s " + String(ok ? "ok" : "bad") + "'>" + laptopMessage() + "</div>";
  html += "<p>Air status from laptop: <b>" + lastStatus + "</b> &middot; saved: " + String(savedCount) +
          " &middot; failed: " + String(failedCount) + "</p>";
  if (millis() < WARMUP_MS) html += F("<p><small>Gas sensors are warming up (first 2 minutes): gas values are not stored yet.</small></p>");
  html += "<p>Full dashboard (tables, graphs, AI chatbot): <a href='" + dashboardUrl() + "'>" + dashboardUrl() + "</a><br>"
          "<small>Works directly on the laptop as http://localhost:8000. To open it from a phone, set DASHBOARD_ON_LAN=yes in backend/.env and restart.</small></p>";
  html += "<p><small>Wi-Fi: " + String(WIFI_NAME) + " &middot; signal " + String(WiFi.RSSI()) + " dBm &middot; running " +
          String(millis() / 1000) + " s &middot; this page refreshes every 3 s &middot; raw JSON: <a href='/json'>/json</a></small></p>";
  html += F("</main></body></html>");
  web.send(200, "text/html", html);
}

void handleJson() {
  String json = String("{\"device_id\":\"") + DEVICE_ID + "\",\"temperature_c\":" + (isnan(lastTemp) ? String("null") : String(lastTemp, 1)) +
                ",\"humidity_pct\":" + (isnan(lastHum) ? String("null") : String(lastHum, 1)) +
                ",\"co_raw\":" + String(lastCo) + ",\"gas_raw\":" + String(lastGas) +
                ",\"laptop_http\":" + String(lastCode) + ",\"status\":\"" + lastStatus + "\",\"saved\":" + String(savedCount) + "}";
  web.send(200, "application/json", json);
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  Serial.printf("Connecting to Wi-Fi \"%s\"", WIFI_NAME);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
  unsigned long start = millis();
  bool blink = false;
  while (WiFi.status() != WL_CONNECTED && millis() - start < 20000) {
    delay(500);
    Serial.print(".");
    blink = !blink;
    digitalWrite(LED_YELLOW, blink);   // blink yellow while connecting
  }
  digitalWrite(LED_YELLOW, LOW);
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("\nConnected! ESP32 address: %s\n", WiFi.localIP().toString().c_str());
    Serial.println("=====================================================================");
    Serial.printf(" ESP32 local test page : http://%s/   (or http://farm-air.local/)\n", WiFi.localIP().toString().c_str());
    Serial.printf(" Full dashboard        : %s   (open on the laptop as http://localhost:8000)\n", dashboardUrl().c_str());
    Serial.println("=====================================================================");
    static bool mdnsStarted = false;
    if (!mdnsStarted) mdnsStarted = MDNS.begin("farm-air");
  } else {
    Serial.println("\nWi-Fi failed. Check name/password and that it is 2.4 GHz. Retrying soon...");
  }
}

// Turn LEDs / buzzer on according to the laptop's answer
void showStatus(const String& reply) {
  bool good = reply.indexOf("\"status\":\"GOOD\"") >= 0;
  bool moderate = reply.indexOf("\"status\":\"MODERATE\"") >= 0 || reply.indexOf("\"status\":\"WARMING_UP\"") >= 0;
  bool poor = reply.indexOf("\"status\":\"POOR\"") >= 0;
  bool danger = reply.indexOf("\"status\":\"DANGER\"") >= 0;
  lastStatus = good ? "GOOD" : moderate ? (reply.indexOf("WARMING_UP") >= 0 ? "WARMING_UP" : "MODERATE")
             : poor ? "POOR" : danger ? "DANGER" : "-";
  digitalWrite(LED_GREEN, good);
  digitalWrite(LED_YELLOW, moderate);
  digitalWrite(LED_RED, poor || danger);
  digitalWrite(BUZZER_PIN, danger);
}

// Turns a float into text, or "null" if the sensor failed (NaN)
String numberOrNull(float value) {
  if (isnan(value)) return "null";
  return String(value, 1);
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== Farm Air Monitor starting ===");
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_YELLOW, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  analogReadResolution(12);          // numbers from 0 to 4095
  dht.begin();

  // Catch the most common mistake: the 4 lines were not filled in
  if (String(WIFI_NAME) == "YOUR_WIFI_NAME" || String(DEVICE_KEY).startsWith("PASTE")) {
    configOk = false;
    Serial.println("!!! Please fill in WIFI_NAME, WIFI_PASSWORD, SERVER_URL and DEVICE_KEY at the top of the sketch.");
    Serial.println("!!! SERVER_URL and DEVICE_KEY are printed in the black 2_START_PROJECT.bat window on the laptop.");
    digitalWrite(LED_RED, HIGH);
  }

  connectWiFi();
  web.on("/", handleRoot);
  web.on("/json", handleJson);
  web.begin();
}

void loop() {
  web.handleClient();                           // answer the local test page
  if (millis() - lastSend < SEND_EVERY_MS) return;
  lastSend = millis();
  connectWiFi();

  // 1. READ the sensors (raw values)
  float temperature = dht.readTemperature();   // °C  (NaN if the DHT11 wire is loose)
  float humidity    = dht.readHumidity();      // %
  int coRaw  = readAverage(MQ7_PIN);
  int gasRaw = readAverage(GAS_PIN);
  bool warmingUp = millis() < WARMUP_MS;
  lastTemp = temperature; lastHum = humidity; lastCo = coRaw; lastGas = gasRaw;

  if (isnan(temperature) || isnan(humidity)) {
    Serial.println("DHT11 read failed: check its DATA wire (D32) and power.");
  }

  // 2. PACK them as JSON text
  String json = String("{\"device_id\":\"") + DEVICE_ID + "\"," +
                "\"location\":\"" + LOCATION + "\"," +
                "\"area_type\":\"" + AREA_TYPE + "\"," +
                "\"temperature_c\":" + numberOrNull(temperature) + "," +
                "\"humidity_pct\":" + numberOrNull(humidity) + "," +
                "\"co_raw\":" + (warmingUp ? String("null") : String(coRaw)) + "," +
                "\"gas_raw\":" + (warmingUp ? String("null") : String(gasRaw)) + "}";
  Serial.printf("T=%s C  H=%s %%  MQ7=%d  GAS=%d%s\n", numberOrNull(temperature).c_str(),
                numberOrNull(humidity).c_str(), coRaw, gasRaw, warmingUp ? "  (warming up)" : "");

  // 3. SEND them to the laptop
  if (!configOk || WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  http.begin(SERVER_URL);
  http.setTimeout(5000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_KEY);
  int code = http.POST(json);
  String reply = http.getString();
  http.end();
  lastCode = code;

  if (code == 201) {
    savedCount++;
    Serial.println("  -> saved: " + reply);
    showStatus(reply);
  } else {
    failedCount++;
    digitalWrite(LED_GREEN, LOW);
    if (code == 401) {
      Serial.println("  -> 401: DEVICE_KEY is wrong. Copy it again from the laptop.");
    } else if (code < 0) {
      Serial.printf("  -> cannot reach laptop (%s). Is the server running? Same Wi-Fi? Firewall allowed? Correct IP?\n",
                    http.errorToString(code).c_str());
    } else {
      Serial.printf("  -> laptop said %d: %s\n", code, reply.c_str());
    }
  }
}
