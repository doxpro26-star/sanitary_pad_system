#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <mbedtls/base64.h>

// ============================================================
// ESP32 DEV KIT V1 — Sanitary Pad Dispenser Controller
// Features:
//  1. Coin Acceptor (GPIO 19): Rs. 5 or Rs. 10 -> instant dispense (no face needed)
//  2. Face Pay-Later (Wi-Fi HTTPS Poll): Identified user -> instant dispense, pay later
//  3. Motor Driver (M11=26, M12=27): Forward 1650ms -> Stop 1000ms -> Reverse 1750ms -> Stop 1000ms
//  4. IR Sensor (GPIO 23, Active LOW): No object for 10 min -> Direct SMTP email from ESP32
// ============================================================

// ====== CONFIGURE THESE ======
const char* WIFI_SSID     = "Airtel_priy_0001";
const char* WIFI_PASSWORD = "air86654";
const char* SERVER_URL    = "https://student-face-detection.onrender.com/"; // No trailing slash
const char* API_KEY       = ""; // Optional: match ESP32_API_KEY env var on Render
const char* MACHINE_ID    = "DISPENSER-01";

// Direct SMTP Email Config (Independent on ESP32, no external library needed)
const char* SMTP_HOST     = "smtp.gmail.com";
const int   SMTP_PORT     = 465; // SSL/TLS port
const char* SMTP_USER     = "varmasiddhi92@gmail.com";
const char* SMTP_PASS     = "qhzmhkzjpdfhpocb"; // Gmail App Password
const char* ALERT_EMAIL   = "sharyutanpure@gmail.com";
// =============================

// Hardware Pins (ESP32 DEV KIT V1)
const int COIN_PIN = 27;  // Coin acceptor pulse input (INPUT_PULLUP)
const int IR_PIN   = 23;  // IR obstacle sensor (Active LOW: LOW = pad present, HIGH = empty)
const int RELAY_PIN = 22; // Relay control pin
const bool RELAY_ACTIVE_LOW = true; // true for active-LOW 5V relay modules, false for active-HIGH
const unsigned long RELAY_DURATION_MS = 1650UL; // 1650 ms relay ON per pad

// Coin Acceptor Configuration
const int coinPulses[]  = {1, 2, 5, 10};
const float coinValues[] = {1.0, 2.0, 5.0, 10.0};
const int coinTypes     = sizeof(coinPulses) / sizeof(coinPulses[0]);
const float PAD_PRICE   = 10.0; // Rs. 10 per pad (accepts Rs. 10 or 2x Rs. 5 coins)

volatile int impulsCount = 0;
volatile unsigned long lastPulseTime = 0;
float totalAmount = 0.0;

const unsigned long PULSE_TIMEOUT_US    = 300000UL;   // 300 ms
const unsigned long POLL_INTERVAL_MS    = 1500UL;     // Poll server every 1.5s
const unsigned long IR_EMPTY_LIMIT_MS   = 60000UL;   // 10 minutes (600,000 ms)
const unsigned long HEARTBEAT_MS        = 5000UL;

unsigned long lastPollTime = 0;
unsigned long lastHeartbeat = 0;
unsigned long irEmptyStartMs = 0;
bool irCurrentlyEmpty = false;
bool emptyAlertSent = false;

portMUX_TYPE coinMux = portMUX_INITIALIZER_UNLOCKED;

// Coin interrupt
void IRAM_ATTR coinInterrupt() {
  portENTER_CRITICAL_ISR(&coinMux);
  impulsCount++;
  lastPulseTime = micros();
  portEXIT_CRITICAL_ISR(&coinMux);
}

float lookupCoin(int pulses) {
  for (int i = 0; i < coinTypes; i++) {
    if (pulses == coinPulses[i]) return coinValues[i];
  }
  return -1.0;
}

void setRelay(bool on) {
  if (RELAY_ACTIVE_LOW) {
    digitalWrite(RELAY_PIN, on ? LOW : HIGH);
  } else {
    digitalWrite(RELAY_PIN, on ? HIGH : LOW);
  }
}

// Relay dispense sequence (1650 ms ON, then OFF)
void dispensePadMotor() {
  Serial.println(">>> RELAY ON: Dispensing 1 sanitary pad (1650 ms)...");
  setRelay(true);
  delay(RELAY_DURATION_MS);
  setRelay(false);
  Serial.println(">>> RELAY OFF: Dispense complete.");
}

String buildUrl(const char* path) {
  String url = String(SERVER_URL) + String(path);
  if (strlen(API_KEY) > 0) {
    url += "?key=" + String(API_KEY);
  }
  return url;
}

void postJson(const char* path, const String& jsonBody) {
  if (WiFi.status() != WL_CONNECTED) return;
  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;
  if (http.begin(client, buildUrl(path))) {
    http.addHeader("Content-Type", "application/json");
    int code = http.POST(jsonBody);
    Serial.printf("POST %s -> HTTP %d\n", path, code);
    http.end();
  }
}

void pollFacePayLater() {
  if (WiFi.status() != WL_CONNECTED) return;
  WiFiClientSecure client;
  client.setInsecure();
  HTTPClient http;
  String pollUrl = buildUrl("/api/dispenser/poll");
  pollUrl += (pollUrl.indexOf('?') >= 0 ? "&ir_empty=" : "?ir_empty=");
  pollUrl += (digitalRead(IR_PIN) == HIGH ? "1" : "0");
  if (http.begin(client, pollUrl)) {
    int httpCode = http.GET();
    if (httpCode == HTTP_CODE_OK) {
      String payload = http.getString();
      if (payload.indexOf("\"trigger\":true") != -1 || payload.indexOf("\"trigger\": true") != -1) {
        if (digitalRead(IR_PIN) == HIGH) {
          Serial.println("Verified Face received, but IR is EMPTY! Blocking dispense.");
        } else {
          Serial.println("Verified Face (Pay-Later) detected! Dispensing pad...");
          dispensePadMotor();
        }
      }
    }
    http.end();
  }
}

String toBase64(const char* input) {
  size_t inLen = strlen(input);
  size_t outLen = 0;
  unsigned char output[256];
  mbedtls_base64_encode(output, sizeof(output), &outLen, (const unsigned char*)input, inLen);
  output[outLen] = '\0';
  return String((char*)output);
}

bool smtpReadResponse(WiFiClientSecure& smtp, int expectedCode) {
  unsigned long start = millis();
  String resp = "";
  while (millis() - start < 8000) {
    while (smtp.available()) {
      String line = smtp.readStringUntil('\n');
      resp += line + "\n";
      if (line.length() >= 4 && line.charAt(3) == ' ') {
        int code = line.substring(0, 3).toInt();
        return code == expectedCode;
      }
    }
    delay(20);
  }
  Serial.println("SMTP timeout/resp: " + resp);
  return false;
}

bool sendSmtpAlertDirect() {
  if (WiFi.status() != WL_CONNECTED) return false;

  WiFiClientSecure smtp;
  smtp.setInsecure();
  Serial.printf("Connecting to SMTP %s:%d...\n", SMTP_HOST, SMTP_PORT);

  if (!smtp.connect(SMTP_HOST, SMTP_PORT)) {
    Serial.println("SMTP connection failed!");
    return false;
  }

  if (!smtpReadResponse(smtp, 220)) { smtp.stop(); return false; }

  smtp.println("EHLO esp32-dispenser");
  if (!smtpReadResponse(smtp, 250)) { smtp.stop(); return false; }

  smtp.println("AUTH LOGIN");
  if (!smtpReadResponse(smtp, 334)) { smtp.stop(); return false; }

  smtp.println(toBase64(SMTP_USER));
  if (!smtpReadResponse(smtp, 334)) { smtp.stop(); return false; }

  smtp.println(toBase64(SMTP_PASS));
  if (!smtpReadResponse(smtp, 235)) {
    Serial.println("SMTP auth failed! Check SMTP_USER / SMTP_PASS.");
    smtp.stop();
    return false;
  }

  smtp.println(String("MAIL FROM:<") + SMTP_USER + ">");
  if (!smtpReadResponse(smtp, 250)) { smtp.stop(); return false; }

  smtp.println(String("RCPT TO:<") + ALERT_EMAIL + ">");
  if (!smtpReadResponse(smtp, 250)) { smtp.stop(); return false; }

  smtp.println("DATA");
  if (!smtpReadResponse(smtp, 354)) { smtp.stop(); return false; }

  smtp.println(String("From: Sanitary Pad Dispenser <") + SMTP_USER + ">");
  smtp.println(String("To: <") + ALERT_EMAIL + ">");
  smtp.println(String("Subject: [ALERT] Sanitary Pads Empty - ") + MACHINE_ID + " Needs Refill");
  smtp.println("MIME-Version: 1.0");
  smtp.println("Content-Type: text/html; charset=UTF-8");
  smtp.println();
  smtp.println("<!DOCTYPE html><html><body style=\"margin:0;padding:24px;background:#ffe6f3;font-family:Arial,sans-serif;color:#2b0a1e;\">");
  smtp.println("<div style=\"max-width:460px;margin:0 auto;background:#ffffff;border-radius:24px;overflow:hidden;border:2px solid #ffb8df;box-shadow:0 12px 30px rgba(255,20,147,0.16);\">");
  smtp.println("<div style=\"background:linear-gradient(135deg,#ff1493,#c70a6e);padding:22px 24px;color:#ffffff;\">");
  smtp.println("<div style=\"font-size:12px;font-weight:700;letter-spacing:0.6px;text-transform:uppercase;opacity:0.9;\">Sanitary Pad Dispenser System</div>");
  smtp.println("<h2 style=\"margin:6px 0 2px;font-size:20px;\">Stock Empty Alert</h2>");
  smtp.println("<div style=\"font-size:13px;opacity:0.9;\">Care. Dignity. Always.</div>");
  smtp.println("</div>");
  smtp.println("<div style=\"padding:22px 24px;\">");
  smtp.println("<div style=\"display:inline-block;background:#fee2e2;color:#dc2626;font-size:12px;font-weight:700;padding:6px 12px;border-radius:999px;margin-bottom:14px;\">PADS OVER • REFILL REQUIRED</div>");
  smtp.println("<p style=\"margin:0 0 14px;font-size:14px;line-height:1.5;color:#2b0a1e;\">The IR stock sensor (GPIO 23) has not detected any sanitary pads for the past <strong>10 minutes</strong>.</p>");
  smtp.println("<div style=\"background:#fff0f7;border-radius:14px;padding:14px 16px;font-size:13px;line-height:1.7;color:#7a4e67;\">");
  smtp.print("<div><strong style=\"color:#2b0a1e;\">Machine ID:</strong> ");
  smtp.print(MACHINE_ID);
  smtp.println("</div>");
  smtp.println("<div><strong style=\"color:#2b0a1e;\">Sensor:</strong> IR Obstacle (GPIO 23, Active LOW)</div>");
  smtp.println("<div><strong style=\"color:#2b0a1e;\">Status:</strong> Empty for 10+ minutes</div>");
  smtp.println("</div>");
  smtp.println("<p style=\"margin:16px 0 0;font-size:13px;color:#7a4e67;\">Please refill the dispenser unit to restore normal service.</p>");
  smtp.println("</div>");
  smtp.println("<div style=\"background:#fff9fc;padding:12px 24px;text-align:center;font-size:11px;color:#a37a91;border-top:1px solid #ffe0f0;\">Automated Alert • Sanitary Pad Dispenser IoT</div>");
  smtp.println("</div></body></html>");
  smtp.println(".");

  bool ok = smtpReadResponse(smtp, 250);
  smtp.println("QUIT");
  smtp.stop();

  Serial.println(ok ? "Direct SMTP email sent successfully!" : "Direct SMTP send failed.");
  return ok;
}

void checkIRStockSensor() {
  // Active LOW: LOW = object (pad) detected, HIGH = no object detected
  bool noObject = (digitalRead(IR_PIN) == HIGH);

  if (noObject) {
    if (!irCurrentlyEmpty) {
      irCurrentlyEmpty = true;
      irEmptyStartMs = millis();
      Serial.println("IR: No pad detected. Starting 10-minute empty timer...");
    } else if (!emptyAlertSent && (millis() - irEmptyStartMs >= IR_EMPTY_LIMIT_MS)) {
      Serial.println("IR: No pad for 10 minutes! Sending direct SMTP alert from ESP32...");
      bool sent = sendSmtpAlertDirect();
      // Also update web UI stock badge (optional, non-blocking for email)
      String body = String("{\"empty\":true,\"machine_id\":\"") + MACHINE_ID + "\"}";
      postJson("/api/dispenser/stock-alert", body);
      if (sent) {
        emptyAlertSent = true;
      } else {
        // Retry after 60s if SMTP temporarily failed
        irEmptyStartMs = millis() - IR_EMPTY_LIMIT_MS + 60000UL;
      }
    }
  } else {
    if (irCurrentlyEmpty) {
      Serial.println("IR: Pad detected again (refilled). Resetting alert.");
      irCurrentlyEmpty = false;
      if (emptyAlertSent) {
        String body = String("{\"empty\":false,\"machine_id\":\"") + MACHINE_ID + "\"}";
        postJson("/api/dispenser/stock-alert", body);
        emptyAlertSent = false;
      }
    }
  }
}

void processCoinAcceptor() {
  int pulses = 0;
  unsigned long lastPulse = 0;

  portENTER_CRITICAL(&coinMux);
  pulses = impulsCount;
  lastPulse = lastPulseTime;
  portEXIT_CRITICAL(&coinMux);

  if (pulses > 0 && (unsigned long)(micros() - lastPulse) >= PULSE_TIMEOUT_US) {
    portENTER_CRITICAL(&coinMux);
    pulses = impulsCount;
    impulsCount = 0;
    portEXIT_CRITICAL(&coinMux);

    float coinValue = lookupCoin(pulses);
    Serial.printf("Coin Pulses: %d -> Value: Rs. %.2f\n", pulses, coinValue);

    if (coinValue > 0) {
      totalAmount += coinValue;
      Serial.printf("Total Balance: Rs. %.2f\n", totalAmount);

      // Dispense 1 pad for every Rs. 10 accumulated (e.g. 1x Rs. 10 or 2x Rs. 5)
      if (totalAmount < PAD_PRICE) {
        Serial.printf("Need Rs. %.2f more for 1 pad.\n", PAD_PRICE - totalAmount);
      }
      while (totalAmount >= PAD_PRICE) {
        totalAmount -= PAD_PRICE;
        Serial.println("Rs. 10 coin payment complete (no face needed). Dispensing 1 pad...");
        dispensePadMotor();
        String body = String("{\"amount\":") + String(PAD_PRICE, 0) +
                      ",\"machine_id\":\"" + MACHINE_ID + "\"}";
        postJson("/api/dispenser/coin-event", body);
      }
    } else {
      Serial.println("Invalid coin pulse count!");
    }
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  pinMode(RELAY_PIN, OUTPUT);
  setRelay(false);

  pinMode(IR_PIN, INPUT_PULLUP);
  pinMode(COIN_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(COIN_PIN), coinInterrupt, FALLING);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected! IP: " + WiFi.localIP().toString());
  lastHeartbeat = millis();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    WiFi.reconnect();
    delay(1000);
  }

  processCoinAcceptor();
  checkIRStockSensor();

  if (millis() - lastPollTime >= POLL_INTERVAL_MS) {
    lastPollTime = millis();
    pollFacePayLater();
  }

  if (millis() - lastHeartbeat >= HEARTBEAT_MS) {
    lastHeartbeat = millis();
    Serial.printf("RUNNING | Balance: Rs. %.2f | IR: %s\n",
                  totalAmount,
                  digitalRead(IR_PIN) == LOW ? "PAD_PRESENT" : "EMPTY");
  }
}
