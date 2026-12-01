/*
  Farm Air Monitor - ESP32 firmware
  ---------------------------------
  Board  : ESP32 DevKit V1 (30 pins)  -> in Arduino IDE choose "ESP32 Dev Module"
  Sensors: DHT11  (temperature + humidity)  DATA -> GPIO 32 (D32)
           MQ-7   (carbon monoxide)         AO   -> 2 resistors -> GPIO 34 (D34)
           MQ-135 or MQ-2 (smoke / gases)   AO   -> 2 resistors -> GPIO 35 (D35)
  Optional: green LED GPIO 25, yellow LED GPIO 26, red LED GPIO 27, buzzer (via transistor) GPIO 13

  What it does, every 3 seconds:
    1. reads the 3 sensors
    2. sends them as JSON over Wi-Fi to the laptop:  POST http://LAPTOP-IP:8000/api/readings
    3. the laptop answers GOOD / MODERATE / POOR / DANGER  -> we switch the LEDs / buzzer

  Libraries to install (Arduino IDE -> Tools -> Manage Libraries):
    "DHT sensor library" by Adafruit  (also click "Install all" for "Adafruit Unified Sensor")
  WiFi.h and HTTPClient.h come with the ESP32 board package.
*/

#include <WiFi.h>
#include <HTTPClient.h>
#include <DHT.h>

// ==================== CHANGE THESE 4 LINES ====================
const char* WIFI_NAME     = "YOUR_WIFI_NAME";        // 2.4 GHz Wi-Fi (ESP32 cannot use 5 GHz)
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* SERVER_URL    = "http://192.168.1.50:8000/api/readings";  // printed by "python server.py"
const char* DEVICE_KEY    = "PASTE_DEVICE_KEY_FROM_backend/.env";     // printed by "python server.py"
// ===============================================================

const char* DEVICE_ID = "esp32-farm-01";   // letters, numbers, - or _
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
unsigned long lastSend = 0;

// Read an analog pin 20 times and take the average (removes jitter)
int readAverage(int pin) {
  long sum = 0;
  for (int i = 0; i < 20; i++) {
    sum += analogRead(pin);
    delay(5);
  }
  return sum / 20;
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
  connectWiFi();
}

void loop() {
  if (millis() - lastSend < SEND_EVERY_MS) return;
  lastSend = millis();
  connectWiFi();

  // 1. READ the sensors
  float temperature = dht.readTemperature();   // °C  (NaN if the DHT11 wire is loose)
  float humidity    = dht.readHumidity();      // %
  int coRaw  = readAverage(MQ7_PIN);
  int gasRaw = readAverage(GAS_PIN);
  bool warmingUp = millis() < WARMUP_MS;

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
  if (WiFi.status() != WL_CONNECTED) return;
  HTTPClient http;
  http.begin(SERVER_URL);
  http.setTimeout(5000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", DEVICE_KEY);
  int code = http.POST(json);
  String reply = http.getString();
  http.end();

  if (code == 201) {
    Serial.println("  -> saved: " + reply);
    showStatus(reply);
  } else if (code == 401) {
    Serial.println("  -> 401: DEVICE_KEY is wrong. Copy it again from the laptop.");
  } else if (code < 0) {
    Serial.printf("  -> cannot reach laptop (%s). Is server.py running? Same Wi-Fi? Firewall allowed? Correct IP?\n",
                  http.errorToString(code).c_str());
  } else {
    Serial.printf("  -> laptop said %d: %s\n", code, reply.c_str());
  }
}
