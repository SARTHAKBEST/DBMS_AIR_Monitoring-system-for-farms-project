/*
  Farm Air Monitor - ESP32 firmware (EASY SETUP version)
  ------------------------------------------------------
  Board  : ESP32 DevKit V1 (30 pins)  -> in Arduino IDE choose "ESP32 Dev Module"
  Sensors: DHT11  (temperature + humidity)  DATA -> GPIO 32 (D32)
           MQ-7   (carbon monoxide)         AO   -> 2 resistors -> GPIO 34 (D34)
           MQ-135 or MQ-2 (smoke / gases)   AO   -> 2 resistors -> GPIO 35 (D35)
  Optional: green LED GPIO 25, yellow LED GPIO 26, red LED GPIO 27, buzzer (via transistor) GPIO 13

  EASIEST - USB MODE (laptop only, no Wi-Fi, no phone):
    Upload this sketch, CLOSE the Arduino Serial Monitor, keep the ESP32 plugged into the laptop and
    start 2_START_PROJECT.bat. The laptop finds the ESP32 on the USB port and reads it through the cable.

  WI-FI MODE (no code editing needed either):
    1. Upload this sketch.
    2. The ESP32 makes its own Wi-Fi called  "FarmAir-Setup"  (password: farmair123).
       Connect your phone to it -> a setup page opens (or open http://192.168.4.1).
    3. Choose your Wi-Fi, type its password, press Save. Done - it is remembered forever.
    4. The ESP32 then finds the laptop dashboard BY ITSELF (the laptop must run 2_START_PROJECT.bat
       on the same Wi-Fi). Readings are sent every 3 seconds and stored with date + time.
  To change Wi-Fi later: hold the BOOT button for 3 seconds (while running), or open the ESP32's
  local page http://ESP32-IP/ and press "Change Wi-Fi".

  Libraries (Arduino IDE -> Tools -> Manage Libraries):
    "DHT sensor library" by Adafruit  (also click "Install all" for "Adafruit Unified Sensor")
  Everything else (WiFi, WebServer, DNSServer, Preferences, HTTPClient, ESPmDNS) comes with the ESP32 board package.
*/

// ---- Wrong board selected? This gives a clear message instead of "WiFi.h: No such file or directory" ----
#if !defined(ESP32)
#error "WRONG BOARD SELECTED! In Arduino IDE choose: Tools > Board > esp32 > ESP32 Dev Module (install 'esp32 by Espressif Systems' in Boards Manager first). This sketch does NOT work on an Arduino UNO."
#endif

#include <WiFi.h>
#include <WiFiUdp.h>
#include <HTTPClient.h>
#include <WebServer.h>
#include <DNSServer.h>
#include <Preferences.h>
#include <ESPmDNS.h>
#include <DHT.h>

// ============ OPTIONAL: you can leave ALL of these as they are ============
// The phone setup page fills Wi-Fi + area. Only change these if you prefer typing them here.
const char* WIFI_NAME     = "";        // e.g. "MyHotspot"  (empty = use the phone setup page)
const char* WIFI_PASSWORD = "";
const char* SERVER_URL    = "";        // empty = find the laptop automatically (recommended)
const char* DEVICE_KEY    = "PASTE_DEVICE_KEY_FROM_backend/.env";     // printed by 2_START_PROJECT.bat
const char* DEVICE_ID     = "";        // empty = automatic, e.g. "esp32-a1b2c3" (unique per board)
const char* DEFAULT_AREA      = "North wheat field";   // can be changed on the setup page
const char* DEFAULT_AREA_TYPE = "farm";                // farm, greenhouse, cattle_shed, vehicle_area, storage, other
const char* SETUP_WIFI_NAME     = "FarmAir-Setup";
const char* SETUP_WIFI_PASSWORD = "farmair123";        // at least 8 characters
// ===========================================================================

// ---- pins (do not use D2, D12, D15, TX0, RX0: they disturb booting / USB) ----
#define DHT_PIN     32      // D32
#define DHT_TYPE    DHT11
#define MQ7_PIN     34      // ADC1 pin: still works while Wi-Fi is on (ADC2 pins do NOT)
#define GAS_PIN     35      // ADC1 pin
#define LED_GREEN   25
#define LED_YELLOW  26
#define LED_RED     27
#define BUZZER_PIN  13
#define BOOT_BUTTON 0       // the "BOOT" button on the board

const unsigned long SEND_EVERY_MS = 3000;     // 3 seconds = real-time raw data
const unsigned long WARMUP_MS     = 120000;   // MQ heaters need ~2 minutes before numbers make sense
const uint16_t DISCOVERY_PORT     = 47800;    // must match backend/server.py

DHT dht(DHT_PIN, DHT_TYPE);
WebServer web(80);          // normal mode: local test page
WebServer portal(80);       // setup mode: Wi-Fi setup page
DNSServer dns;
Preferences prefs;
WiFiUDP udp;

// settings (saved in the ESP32's memory, survive power-off)
String cfgSsid, cfgPass, cfgKey, cfgServer, cfgArea, cfgAreaType, deviceId;
String lastSetupError = "";

// live values for the local page
float lastTemp = NAN, lastHum = NAN;
int lastCo = 0, lastGas = 0, lastCode = 0, failsInRow = 0;
String lastStatus = "-";
unsigned long lastSend = 0, savedCount = 0, failedCount = 0, bootPressedAt = 0;
bool usbMode = false;          // true = the laptop reads us over the USB cable (no Wi-Fi needed)
String serialLine;

// ---------------------------------------------------------------- small helpers
String htmlEscape(const String& s) {
  String o;
  for (unsigned int i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c == '&') o += "&amp;"; else if (c == '<') o += "&lt;"; else if (c == '>') o += "&gt;";
    else if (c == '"') o += "&quot;"; else if (c == '\'') o += "&#39;"; else o += c;
  }
  return o;
}

String jsonEscape(const String& s) {
  String o;
  for (unsigned int i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c == '"' || c == '\\') { o += '\\'; o += c; }
    else if ((unsigned char)c >= 32) o += c;
  }
  return o;
}

String numberOrNull(float v) { return isnan(v) ? String("null") : String(v, 1); }
String fmt(float v) { return isnan(v) ? String("--") : String(v, 1); }

void leds(bool g, bool y, bool r) {
  digitalWrite(LED_GREEN, g);
  digitalWrite(LED_YELLOW, y);
  digitalWrite(LED_RED, r);
}

int readAverage(int pin) {            // 20 samples -> less jitter
  long sum = 0;
  for (int i = 0; i < 20; i++) { sum += analogRead(pin); delay(5); }
  return sum / 20;
}

bool validAreaType(const String& t) {
  return t == "farm" || t == "greenhouse" || t == "cattle_shed" || t == "vehicle_area" || t == "storage" || t == "other";
}

// ---------------------------------------------------------------- settings
void loadSettings() {
  prefs.begin("farmair", true);
  cfgSsid = prefs.getString("ssid", "");
  cfgPass = prefs.getString("pass", "");
  cfgKey = prefs.getString("key", "");
  cfgServer = prefs.getString("server", "");
  cfgArea = prefs.getString("area", "");
  cfgAreaType = prefs.getString("atype", "");
  prefs.end();
  if (cfgSsid.length() == 0 && strlen(WIFI_NAME) > 0) { cfgSsid = WIFI_NAME; cfgPass = WIFI_PASSWORD; }
  if (cfgKey.length() == 0) cfgKey = DEVICE_KEY;
  if (cfgServer.length() == 0) cfgServer = SERVER_URL;
  if (cfgArea.length() == 0) cfgArea = DEFAULT_AREA;
  if (!validAreaType(cfgAreaType)) cfgAreaType = DEFAULT_AREA_TYPE;
  if (strlen(DEVICE_ID) > 0) {
    deviceId = DEVICE_ID;
  } else {
    uint64_t mac = ESP.getEfuseMac();
    char id[20];
    snprintf(id, sizeof(id), "esp32-%02x%02x%02x", (uint8_t)(mac >> 24), (uint8_t)(mac >> 32), (uint8_t)(mac >> 40));
    deviceId = id;
  }
}

void saveSetting(const char* name, const String& value) {
  prefs.begin("farmair", false);
  prefs.putString(name, value);
  prefs.end();
}

bool keyMissing() { return cfgKey.length() < 8 || cfgKey.startsWith("PASTE"); }

// ---------------------------------------------------------------- USB MODE (laptop reads the cable)
void showStatus(const String& reply);

void handleSerialLine(String line) {
  line.trim();
  if (line == "FARMAIR_USB") {                 // sent by the laptop (backend/usb_bridge.py)
    if (!usbMode) Serial.println("USB mode: the laptop reads the sensors through this cable (Wi-Fi not needed).");
    usbMode = true;
    Serial.println("FARMAIR_USB_OK");
  } else if (line.startsWith("FARMAIR_STATUS ")) {
    showStatus("\"status\":\"" + line.substring(15) + "\"");
  }
}

void checkSerial() {
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (serialLine.length()) { handleSerialLine(serialLine); serialLine = ""; }
    } else if (serialLine.length() < 120) {
      serialLine += c;
    }
  }
}

void waitForUsb(unsigned long ms) {          // give a running laptop bridge a moment to say hello
  unsigned long start = millis();
  while (!usbMode && millis() - start < ms) { checkSerial(); delay(10); }
}

// ---------------------------------------------------------------- SETUP MODE (phone page)
String networkOptions;     // <option> list from the Wi-Fi scan

void handlePortalPage() {
  String h;
  h.reserve(4500);
  h += F("<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         "<title>FarmAir setup</title><style>body{font-family:system-ui,sans-serif;margin:0;background:#f4f6f1;color:#191919}"
         "header{background:#103a30;color:#fff;padding:14px 16px;font-size:20px;font-weight:700}main{padding:16px;max-width:520px;margin:auto}"
         "label{display:block;margin:14px 0 4px;font-weight:600}input,select{width:100%;box-sizing:border-box;font-size:17px;padding:10px;border:1px solid #bbb;border-radius:8px}"
         "button{margin-top:18px;width:100%;font-size:18px;padding:12px;border:0;border-radius:10px;background:#1d6b4f;color:#fff;font-weight:700}"
         ".err{background:#fde2e1;padding:10px;border-radius:8px}small{color:#666}details{margin-top:16px}</style></head><body>"
         "<header>&#127806; Farm Air Monitor &middot; Wi-Fi setup</header><main>");
  if (lastSetupError.length()) h += "<p class='err'>" + htmlEscape(lastSetupError) + "</p>";
  h += F("<p>Connect this sensor box to the SAME Wi-Fi as the laptop that runs the dashboard (2.4 GHz only).</p>"
         "<form method='POST' action='/save'><label>Wi-Fi name</label><select name='ssid'>");
  h += networkOptions;
  h += F("</select><small>Not in the list? Type it here instead:</small><input name='ssid2' placeholder='Wi-Fi name (optional)'>"
         "<label>Wi-Fi password</label><input name='pass' type='password' placeholder='password'>"
         "<label>Area name</label><input name='area' maxlength='60' value='");
  h += htmlEscape(cfgArea);
  h += F("'><label>Area type</label><select name='atype'>");
  const char* types[] = {"farm", "greenhouse", "cattle_shed", "vehicle_area", "storage", "other"};
  for (int i = 0; i < 6; i++) {
    h += "<option" + String(cfgAreaType == types[i] ? " selected" : "") + ">" + types[i] + "</option>";
  }
  h += F("</select><details");
  if (keyMissing()) h += F(" open");
  h += F("><summary>Advanced (device key, laptop address)</summary><label>Device key (from the laptop's Connect ESP32 tab)</label><input name='key' value='");
  h += keyMissing() ? String("") : htmlEscape(cfgKey);
  h += F("'><label>Laptop address</label><input name='server' placeholder='leave empty = find automatically' value='");
  h += htmlEscape(cfgServer);
  h += F("'></details><button>Save and connect</button></form><p><small>Device ID: ");
  h += deviceId;
  h += F("</small></p></main></body></html>");
  portal.send(200, "text/html", h);
}

void handlePortalSave() {
  String ssid = portal.arg("ssid2");
  ssid.trim();
  if (ssid.length() == 0) ssid = portal.arg("ssid");
  String area = portal.arg("area");
  area.trim();
  if (ssid.length() == 0) {
    lastSetupError = "Please choose or type a Wi-Fi name.";
    handlePortalPage();
    return;
  }
  saveSetting("ssid", ssid);
  saveSetting("pass", portal.arg("pass"));
  if (area.length()) saveSetting("area", area.substring(0, 60));
  if (validAreaType(portal.arg("atype"))) saveSetting("atype", portal.arg("atype"));
  String key = portal.arg("key");
  key.trim();
  if (key.length() >= 8) saveSetting("key", key);
  String server = portal.arg("server");
  server.trim();
  if (server.length() && !server.startsWith("http")) server = "http://" + server;
  if (server.length() && server.indexOf("/api/") < 0) server += (server.indexOf(':', 7) > 0 ? "" : ":8000") + String("/api/readings");
  saveSetting("server", server);
  portal.send(200, "text/html",
              "<!doctype html><meta name='viewport' content='width=device-width,initial-scale=1'>"
              "<body style='font-family:sans-serif;padding:20px'><h2>Saved &#10004;</h2><p>The box now connects to <b>" +
              htmlEscape(ssid) + "</b>. Reconnect your phone to your normal Wi-Fi.</p>"
              "<p>Green LED = sending to the dashboard. Yellow blinking = connecting.</p></body>");
  delay(1500);
  ESP.restart();
}

void runSetupPortal(const String& reason) {
  lastSetupError = reason;
  Serial.println("\n=== SETUP MODE ===");
  if (reason.length()) Serial.println(reason);
  // 1. scan Wi-Fi networks for the drop-down list
  WiFi.disconnect(true);
  WiFi.mode(WIFI_STA);
  delay(200);
  int n = WiFi.scanNetworks();
  networkOptions = "";
  for (int i = 0; i < n && i < 20; i++) {
    String name = WiFi.SSID(i);
    if (name.length() == 0 || networkOptions.indexOf(">" + htmlEscape(name) + "<") >= 0) continue;
    networkOptions += "<option" + String(name == cfgSsid ? " selected" : "") + ">" + htmlEscape(name) + "</option>";
  }
  WiFi.scanDelete();
  if (networkOptions.length() == 0) networkOptions = "<option value=''>(no Wi-Fi found - type the name below)</option>";
  // 2. start our own Wi-Fi + setup page
  WiFi.mode(WIFI_AP);
  WiFi.softAP(SETUP_WIFI_NAME, SETUP_WIFI_PASSWORD);
  delay(300);
  IPAddress ip = WiFi.softAPIP();
  dns.start(53, "*", ip);                       // every web address -> our page (phone shows "Sign in to network")
  portal.on("/", handlePortalPage);
  portal.on("/save", HTTP_POST, handlePortalSave);
  portal.onNotFound([]() {
    portal.sendHeader("Location", "http://192.168.4.1/", true);
    portal.send(302, "text/plain", "");
  });
  portal.begin();
  Serial.printf("1) On your phone connect to Wi-Fi \"%s\" (password %s)\n", SETUP_WIFI_NAME, SETUP_WIFI_PASSWORD);
  Serial.printf("2) The setup page opens by itself, or open http://%s\n", ip.toString().c_str());
  unsigned long start = millis();
  bool blink = false;
  while (true) {                                 // stays here until Save (restart) or USB mode
    dns.processNextRequest();
    portal.handleClient();
    checkSerial();
    if (usbMode) {                               // laptop found us on USB: no Wi-Fi needed
      dns.stop();
      portal.stop();
      WiFi.softAPdisconnect(true);
      WiFi.mode(WIFI_OFF);
      leds(false, false, false);
      return;
    }
    if ((millis() / 400) % 2 != blink) { blink = !blink; leds(false, blink, !blink); }   // yellow/red = setup mode
    if (cfgSsid.length() && millis() - start > 300000) {   // 5 min without Save: try the old Wi-Fi again
      Serial.println("Setup timed out, retrying the saved Wi-Fi...");
      ESP.restart();
    }
    delay(2);
  }
}

// ---------------------------------------------------------------- Wi-Fi + finding the laptop
bool connectWiFi(unsigned long timeoutMs) {
  if (WiFi.status() == WL_CONNECTED) return true;
  Serial.printf("Connecting to Wi-Fi \"%s\"", cfgSsid.c_str());
  WiFi.mode(WIFI_STA);
  WiFi.begin(cfgSsid.c_str(), cfgPass.c_str());
  unsigned long start = millis();
  bool blink = false;
  while (WiFi.status() != WL_CONNECTED && millis() - start < timeoutMs) {
    for (int i = 0; i < 8; i++) { checkSerial(); delay(50); }
    if (usbMode) { leds(false, false, false); return false; }
    Serial.print(".");
    blink = !blink;
    leds(false, blink, false);                    // yellow blinking = connecting
  }
  leds(false, false, false);
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("\nWi-Fi failed.");
    return false;
  }
  Serial.printf("\nConnected! ESP32 address: %s\n", WiFi.localIP().toString().c_str());
  return true;
}

// Shout "FARMAIR_DISCOVER" on the Wi-Fi; the laptop's server answers with its port.
bool discoverServer() {
  IPAddress ip = WiFi.localIP(), mask = WiFi.subnetMask();
  IPAddress subnetBroadcast(ip[0] | (~mask[0] & 0xFF), ip[1] | (~mask[1] & 0xFF),
                            ip[2] | (~mask[2] & 0xFF), ip[3] | (~mask[3] & 0xFF));
  udp.begin(DISCOVERY_PORT + 1);
  for (int attempt = 1; attempt <= 3; attempt++) {
    Serial.printf("Looking for the laptop dashboard (try %d)...\n", attempt);
    IPAddress targets[2] = {subnetBroadcast, IPAddress(255, 255, 255, 255)};
    for (int t = 0; t < 2; t++) {
      udp.beginPacket(targets[t], DISCOVERY_PORT);
      udp.print("FARMAIR_DISCOVER");
      udp.endPacket();
    }
    unsigned long start = millis();
    while (millis() - start < 1500) {
      int len = udp.parsePacket();
      if (len > 0) {
        char buf[128];
        int n = udp.read(buf, sizeof(buf) - 1);
        buf[n > 0 ? n : 0] = 0;
        String reply = buf;
        if (reply.indexOf("farmair") >= 0) {
          int p = reply.indexOf("\"port\":");
          int port = p >= 0 ? reply.substring(p + 7).toInt() : 8000;
          if (port <= 0) port = 8000;
          cfgServer = "http://" + udp.remoteIP().toString() + ":" + String(port) + "/api/readings";
          saveSetting("server", cfgServer);
          Serial.println("Found the laptop: " + cfgServer);
          udp.stop();
          return true;
        }
      }
      delay(20);
    }
  }
  udp.stop();
  Serial.println("Laptop NOT found. Is 2_START_PROJECT.bat running? Same Wi-Fi? Did you run 8_ALLOW_FIREWALL.bat?");
  return false;
}

String dashboardUrl() {
  int cut = cfgServer.indexOf("/api/");
  return cut > 0 ? cfgServer.substring(0, cut) : cfgServer;
}

// ---------------------------------------------------------------- local test page (normal mode)
String laptopMessage() {
  if (keyMissing()) return "Device key missing: open Change Wi-Fi / settings and paste the key from the dashboard's Connect ESP32 tab";
  if (cfgServer.length() == 0) return "Laptop not found yet: start 2_START_PROJECT.bat on the laptop (same Wi-Fi)";
  if (lastCode == 201) return "Saved in the laptop database";
  if (lastCode == 401) return "Laptop refused: the device key is wrong (copy it again from the Connect ESP32 tab)";
  if (lastCode < 0) return "Cannot reach the laptop: is 2_START_PROJECT.bat running? Same Wi-Fi? Firewall (8_ALLOW_FIREWALL.bat)?";
  if (lastCode == 0) return "Waiting for the first reading...";
  return "Laptop answered HTTP " + String(lastCode);
}

void handleRoot() {
  bool ok = lastCode == 201;
  String h;
  h.reserve(3000);
  h += F("<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         "<meta http-equiv='refresh' content='3'><title>ESP32 Farm Air</title><style>"
         "body{font-family:system-ui,sans-serif;margin:0;background:#f4f6f1;color:#191919}"
         "header{background:#103a30;color:#fff;padding:14px 16px;font-size:20px;font-weight:700}"
         "main{padding:16px;max-width:640px;margin:auto}.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}"
         ".c{background:#fff;border:1px solid #ddd;border-radius:12px;padding:12px}.c b{display:block;font-size:26px}"
         ".s{padding:10px 12px;border-radius:10px;margin:12px 0;font-weight:600}.ok{background:#dff3e2}.bad{background:#fde2e1}"
         "a{color:#1d6b4f;font-weight:700}small{color:#666}</style></head><body><header>ESP32 &middot; Farm Air Monitor</header><main>");
  h += "<p><b>" + htmlEscape(cfgArea) + "</b> (" + cfgAreaType + ") &middot; device " + deviceId + "</p><div class='grid'>";
  h += "<div class='c'>Temperature (DHT11)<b>" + fmt(lastTemp) + " &deg;C</b></div>";
  h += "<div class='c'>Humidity (DHT11)<b>" + fmt(lastHum) + " %</b></div>";
  h += "<div class='c'>MQ-7 raw (D34)<b>" + String(lastCo) + "</b><small>0-4095</small></div>";
  h += "<div class='c'>MQ-135/MQ-2 raw (D35)<b>" + String(lastGas) + "</b><small>0-4095</small></div></div>";
  h += "<div class='s " + String(ok ? "ok" : "bad") + "'>" + laptopMessage() + "</div>";
  h += "<p>Air status: <b>" + lastStatus + "</b> &middot; saved: " + String(savedCount) + " &middot; failed: " + String(failedCount) + "</p>";
  if (millis() < WARMUP_MS) h += F("<p><small>Gas sensors are warming up (first 2 minutes): gas values are not stored yet.</small></p>");
  if (cfgServer.length()) {
    h += "<p>Full dashboard: <a href='" + dashboardUrl() + "'>" + dashboardUrl() + "</a><br><small>On the laptop itself use http://localhost:8000. "
         "From a phone: set DASHBOARD_ON_LAN=yes in backend/.env and restart.</small></p>";
  }
  h += "<p><small>Wi-Fi: " + htmlEscape(cfgSsid) + " &middot; signal " + String(WiFi.RSSI()) + " dBm &middot; running " +
       String(millis() / 1000) + " s &middot; <a href='/json'>raw JSON</a> &middot; <a href='/setup'>Change Wi-Fi / settings</a></small></p>";
  h += F("</main></body></html>");
  web.send(200, "text/html", h);
}

void handleJson() {
  String json = "{\"device_id\":\"" + deviceId + "\",\"temperature_c\":" + numberOrNull(lastTemp) +
                ",\"humidity_pct\":" + numberOrNull(lastHum) + ",\"co_raw\":" + String(lastCo) +
                ",\"gas_raw\":" + String(lastGas) + ",\"laptop_http\":" + String(lastCode) +
                ",\"status\":\"" + lastStatus + "\",\"saved\":" + String(savedCount) + "}";
  web.send(200, "application/json", json);
}

void handleSetupRequest() {     // "Change Wi-Fi / settings" link
  web.send(200, "text/html", F("<!doctype html><meta name='viewport' content='width=device-width,initial-scale=1'>"
                               "<body style='font-family:sans-serif;padding:20px'><h2>Opening setup mode...</h2>"
                               "<p>Connect your phone to the Wi-Fi <b>FarmAir-Setup</b> (password farmair123).</p></body>"));
  delay(800);
  prefs.begin("farmair", false);
  prefs.putBool("forceSetup", true);
  prefs.end();
  ESP.restart();
}

// ---------------------------------------------------------------- sending readings
void showStatus(const String& reply) {
  bool good = reply.indexOf("\"status\":\"GOOD\"") >= 0;
  bool warm = reply.indexOf("\"status\":\"WARMING_UP\"") >= 0;
  bool moderate = reply.indexOf("\"status\":\"MODERATE\"") >= 0;
  bool poor = reply.indexOf("\"status\":\"POOR\"") >= 0;
  bool danger = reply.indexOf("\"status\":\"DANGER\"") >= 0;
  lastStatus = good ? "GOOD" : warm ? "WARMING_UP" : moderate ? "MODERATE" : poor ? "POOR" : danger ? "DANGER" : "-";
  leds(good, moderate || warm, poor || danger);
  digitalWrite(BUZZER_PIN, danger);
}

// Reads the 3 sensors (raw values) and returns them as one JSON line
String readSensorsJson() {
  float temperature = dht.readTemperature();
  float humidity = dht.readHumidity();
  int coRaw = readAverage(MQ7_PIN);
  int gasRaw = readAverage(GAS_PIN);
  bool warmingUp = millis() < WARMUP_MS;
  lastTemp = temperature; lastHum = humidity; lastCo = coRaw; lastGas = gasRaw;
  if (isnan(temperature) || isnan(humidity)) Serial.println("DHT11 read failed: check its DATA wire (D32) and power (3V3).");
  Serial.printf("T=%s C  H=%s %%  MQ7=%d  GAS=%d%s\n", numberOrNull(temperature).c_str(), numberOrNull(humidity).c_str(),
                coRaw, gasRaw, warmingUp ? "  (warming up)" : "");
  return "{\"device_id\":\"" + deviceId + "\",\"location\":\"" + jsonEscape(cfgArea) + "\",\"area_type\":\"" + cfgAreaType +
         "\",\"temperature_c\":" + numberOrNull(temperature) + ",\"humidity_pct\":" + numberOrNull(humidity) +
         ",\"co_raw\":" + (warmingUp ? String("null") : String(coRaw)) +
         ",\"gas_raw\":" + (warmingUp ? String("null") : String(gasRaw)) + "}";
}

void sendReading() {
  String json = readSensorsJson();
  if (keyMissing()) { Serial.println("  -> not sent: device key missing (open http://" + WiFi.localIP().toString() + "/setup)"); return; }
  if (cfgServer.length() == 0 && !discoverServer()) { lastCode = -1; leds(false, false, true); return; }
  HTTPClient http;
  http.begin(cfgServer);
  http.setTimeout(5000);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-Key", cfgKey);
  int code = http.POST(json);
  String reply = http.getString();
  http.end();
  lastCode = code;
  if (code == 201) {
    savedCount++;
    failsInRow = 0;
    Serial.println("  -> saved in the dashboard database: " + reply);
    showStatus(reply);
    return;
  }
  failedCount++;
  failsInRow++;
  leds(false, false, true);
  if (code == 401) Serial.println("  -> 401: device key is wrong. Copy it from the dashboard's Connect ESP32 tab into the setup page.");
  else if (code < 0) Serial.printf("  -> cannot reach the laptop (%s)\n", http.errorToString(code).c_str());
  else Serial.printf("  -> laptop said %d: %s\n", code, reply.c_str());
  if (code < 0 && failsInRow >= 3) {          // laptop IP may have changed -> search again
    failsInRow = 0;
    discoverServer();
  }
}

// ---------------------------------------------------------------- setup + loop
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== Farm Air Monitor starting ===");
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_YELLOW, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(BOOT_BUTTON, INPUT_PULLUP);
  analogReadResolution(12);
  dht.begin();
  loadSettings();
  Serial.printf("Device ID: %s  Area: %s (%s)\n", deviceId.c_str(), cfgArea.c_str(), cfgAreaType.c_str());

  prefs.begin("farmair", false);
  bool forceSetup = prefs.getBool("forceSetup", false);
  if (forceSetup) prefs.putBool("forceSetup", false);
  prefs.end();

  waitForUsb(2500);                              // laptop bridge running? -> USB mode, skip Wi-Fi
  if (!usbMode && (forceSetup || cfgSsid.length() == 0)) runSetupPortal("");
  if (!usbMode && !connectWiFi(25000) && !usbMode) {
    runSetupPortal("Could not connect to \"" + cfgSsid + "\". Check the password and that it is a 2.4 GHz Wi-Fi.");
  }
  if (usbMode) {
    Serial.println("=====================================================================");
    Serial.println(" USB MODE: readings go to the laptop through the USB cable every 3 s");
    Serial.println("=====================================================================");
    return;
  }

  web.on("/", handleRoot);
  web.on("/json", handleJson);
  web.on("/setup", handleSetupRequest);
  web.begin();
  MDNS.begin("farm-air");
  if (cfgServer.length() == 0) discoverServer();

  Serial.println("=====================================================================");
  Serial.printf(" ESP32 local test page : http://%s/   (or http://farm-air.local/)\n", WiFi.localIP().toString().c_str());
  Serial.printf(" Sending to dashboard  : %s\n", cfgServer.length() ? cfgServer.c_str() : "(laptop not found yet)");
  Serial.println(" Change Wi-Fi          : hold BOOT for 3 seconds");
  Serial.println("=====================================================================");
}

void loop() {
  checkSerial();
  if (!usbMode) web.handleClient();

  // hold BOOT 3 s -> setup mode (change Wi-Fi)
  if (digitalRead(BOOT_BUTTON) == LOW) {
    if (bootPressedAt == 0) bootPressedAt = millis();
    if (millis() - bootPressedAt > 3000) {
      Serial.println("BOOT held: opening setup mode");
      prefs.begin("farmair", false);
      prefs.putBool("forceSetup", true);
      prefs.end();
      ESP.restart();
    }
  } else {
    bootPressedAt = 0;
  }

  if (millis() - lastSend < SEND_EVERY_MS) return;
  lastSend = millis();
  if (usbMode) {                                 // laptop reads this line from the USB cable
    String json = readSensorsJson();
    Serial.println("FARMAIR_JSON " + json);
    return;
  }
  if (!connectWiFi(15000)) { if (!usbMode) leds(false, false, true); return; }
  sendReading();
}
