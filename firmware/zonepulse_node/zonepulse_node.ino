/*
 * ZonePulse — Edge Sensor Node Firmware (ESP32 + DHT22)
 * Benha University Smart Tourism & Cultural Heritage Hackathon 2027
 *
 * 2-Phase Duty Cycle (~15 seconds):
 *   Phase 1 (10s): Passive BLE scan with RSSI room-boundary filtering.
 *                  Device addresses are hashed in volatile RAM with a per-cycle
 *                  random salt solely for deduplication, then wiped immediately.
 *   Phase 2 (2s):  Connect to Wi-Fi, read DHT22 temperature & humidity, and
 *                  POST anonymous aggregate JSON to /api/telemetry.
 *
 * Required Arduino Libraries:
 *   - ESP32 Board Package (includes BLEDevice, WiFi, HTTPClient)
 *   - DHT sensor library by Adafruit
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <BLEDevice.h>
#include <BLEScan.h>
#include <BLEAdvertisedDevice.h>
#include <DHT.h>
#include <unordered_set>

// ---- Site & Hardware Configuration ----
const char* WIFI_SSID     = "YOUR_WIFI_SSID";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* SERVER_URL    = "http://192.168.1.10:8000/api/telemetry";
const char* NODE_ID       = "node_01";   // Maps to gallery ID in server.py

const int   DHT_PIN       = 4;           // GPIO4 connected to DHT22 DATA pin
const int   DHT_TYPE      = DHT22;
const int   SCAN_SECONDS  = 10;          // Phase 1 passive BLE scan window
const int   RSSI_MIN_DBM  = -68;         // Reject weak signals from outside the gallery
const float CALIBRATION_K = 1.0f;        // Site-specific density calibration multiplier

DHT dht(DHT_PIN, DHT_TYPE);
BLEScan* pBLEScan = nullptr;

// Ephemeral in-RAM set of salted hashes (never persisted, cleared every cycle)
std::unordered_set<uint32_t> cycleHashes;
uint32_t cycleSalt = 0;

static uint32_t fnv1aHash(const String& input, uint32_t salt) {
  uint32_t hash = 2166136261u ^ salt;
  for (size_t i = 0; i < input.length(); i++) {
    hash ^= static_cast<uint8_t>(input[i]);
    hash *= 16777619u;
  }
  return hash;
}

class ZonePulseScanCallbacks : public BLEAdvertisedDeviceCallbacks {
  void onResult(BLEAdvertisedDevice advertisedDevice) override {
    if (advertisedDevice.getRSSI() < RSSI_MIN_DBM) {
      return; // Ignore devices likely outside room walls
    }
    String addr = advertisedDevice.getAddress().toString().c_str();
    cycleHashes.insert(fnv1aHash(addr, cycleSalt));
  }
};

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long startMs = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - startMs) < 8000) {
    delay(200);
  }
}

void sendTelemetry(int crowdEstimate, float tempC, float humidity) {
  connectWiFi();
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[ZonePulse] Wi-Fi unavailable, skipping upload.");
    return;
  }

  HTTPClient http;
  http.begin(SERVER_URL);
  http.addHeader("Content-Type", "application/json");
  http.setTimeout(4000);

  String payload = "{";
  payload += "\"node_id\":\"" + String(NODE_ID) + "\",";
  payload += "\"crowd_count\":" + String(crowdEstimate) + ",";
  payload += "\"temperature\":" + String(tempC, 1) + ",";
  payload += "\"humidity\":" + String(humidity, 1);
  payload += "}";

  int httpCode = http.POST(payload);
  Serial.printf("[ZonePulse] POST %s -> HTTP %d\n", payload.c_str(), httpCode);
  http.end();

  // Turn off Wi-Fi radio before next BLE scan cycle
  WiFi.disconnect(true);
  WiFi.mode(WIFI_OFF);
}

void setup() {
  Serial.begin(115200);
  dht.begin();

  BLEDevice::init("");
  pBLEScan = BLEDevice::getScan();
  pBLEScan->setAdvertisedDeviceCallbacks(new ZonePulseScanCallbacks());
  pBLEScan->setActiveScan(false); // Strictly passive scanning
  pBLEScan->setInterval(100);
  pBLEScan->setWindow(99);

  Serial.println("[ZonePulse] Edge node initialized.");
}

void loop() {
  // Phase 1: Passive BLE scan with fresh random salt
  cycleHashes.clear();
  cycleSalt = esp_random();

  pBLEScan->start(SCAN_SECONDS, false);
  int rawDevices = static_cast<int>(cycleHashes.size());
  int crowdEstimate = static_cast<int>(round(rawDevices * CALIBRATION_K));

  // Immediately wipe all temporary hashes & BLE scan buffers from RAM
  cycleHashes.clear();
  pBLEScan->clearResults();

  // Read DHT22 temperature & relative humidity
  float humidity = dht.readHumidity();
  float tempC    = dht.readTemperature();

  if (isnan(humidity) || isnan(tempC)) {
    Serial.println("[ZonePulse] DHT22 read failed, retrying next cycle.");
    delay(3000);
    return;
  }

  // Phase 2: Short Wi-Fi burst to POST aggregate JSON only
  sendTelemetry(crowdEstimate, tempC, humidity);

  delay(3000); // Rest between ~15s cycles
}
