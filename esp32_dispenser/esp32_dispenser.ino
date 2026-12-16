#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>

// ====== CONFIGURE THESE ======
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// Your Render deployed URL (no trailing slash)
const char* SERVER_URL = "https://your-app-name.onrender.com";

// Optional: set ESP32_API_KEY in Render env vars and match it here (leave "" if unused)
const char* API_KEY = "";

// Relay GPIO pin (change if wired to another pin)
const int RELAY_PIN = 26;
// Set true for active-LOW relay modules (most 5V relay boards), false for active-HIGH
const bool RELAY_ACTIVE_LOW = true;
// =============================

const unsigned long POLL_INTERVAL_MS = 1500;
const unsigned long RELAY_DURATION_MS = 10000;

void setRelay(bool on) {
  if (RELAY_ACTIVE_LOW) {
    digitalWrite(RELAY_PIN, on ? LOW : HIGH);
  } else {
    digitalWrite(RELAY_PIN, on ? HIGH : LOW);
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(RELAY_PIN, OUTPUT);
  setRelay(false);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected! IP: " + WiFi.localIP().toString());
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.reconnect();
    delay(2000);
    return;
  }

  WiFiClientSecure client;
  client.setInsecure(); // Allow Render HTTPS without manual root cert

  HTTPClient http;
  String url = String(SERVER_URL) + "/api/dispenser/poll";
  if (strlen(API_KEY) > 0) {
    url += "?key=" + String(API_KEY);
  }

  if (http.begin(client, url)) {
    int httpCode = http.GET();
    if (httpCode == HTTP_CODE_OK) {
      String payload = http.getString();
      if (payload.indexOf("\"trigger\":true") != -1 || payload.indexOf("\"trigger\": true") != -1) {
        Serial.println("Verified user detected! Triggering relay for 10 seconds...");
        setRelay(true);
        delay(RELAY_DURATION_MS);
        setRelay(false);
        Serial.println("Relay OFF.");
      }
    } else {
      Serial.printf("Poll HTTP error: %d\n", httpCode);
    }
    http.end();
  }

  delay(POLL_INTERVAL_MS);
}
