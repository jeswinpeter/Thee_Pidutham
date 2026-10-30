/*
 * FireGuard_Actuator.ino
 * ======================
 * ESP32 firmware — Phase 2 Hardware Integration
 *
 * What it does:
 *   1. Connects to your WiFi network.
 *   2. Listens on a UDP port for command packets from the Python host.
 *   3. Parses the command string: "X<pan>Y<tilt>P<pump>\n"
 *   4. Drives the pan servo, tilt servo, and pump relay accordingly.
 *   5. Implements a watchdog: if no valid packet arrives within
 *      WATCHDOG_MS milliseconds, it returns to the safe state
 *      (servos centred, pump off) automatically.
 *
 * Hardware wiring (adjust pin numbers to your board):
 *   PIN_SERVO_PAN  (GPIO 13)  → Pan  servo signal wire
 *   PIN_SERVO_TILT (GPIO 14)  → Tilt servo signal wire
 *   PIN_PUMP_RELAY (GPIO 27)  → Relay IN (active LOW — adjust if needed)
 *
 *   All servos: VCC=5V, GND=GND.
 *   Relay:      drives the water pump; connect pump power through relay's COM/NO.
 *
 * Command protocol (ASCII, newline-terminated):
 *   "X90Y90P0\n"   → centre, pump off  (safe state)
 *   "X112Y75P1\n"  → pan=112°, tilt=75°, pump on
 *
 * Libraries required (install via Arduino Library Manager):
 *   - ESP32Servo  (by Kevin Harrington)  — Search: "ESP32Servo"
 *   - WiFi        (built-in with ESP32 Arduino core)
 *   - WiFiUdp     (built-in)
 *
 * Board: ESP32 Dev Module (or any ESP32 variant)
 * Flash via Arduino IDE or PlatformIO.
 *
 * ---------------------------------------------------------------
 *  FILL IN YOUR WIFI CREDENTIALS AND DESIRED STATIC IP BELOW
 * ---------------------------------------------------------------
 */

#include <WiFi.h>
#include <WiFiUdp.h>
#include <ESP32Servo.h>

// ================================================================
//  USER CONFIGURATION — edit these values
// ================================================================

const char* WIFI_SSID     = "POCO X3 Pro";        // <-- Change me
const char* WIFI_PASSWORD = "hahahaha";     // <-- Change me

// Using DHCP — the router assigns an IP automatically.
// Read the assigned IP from the Serial Monitor after boot,
// then update config.yaml → communication → udp_ip to match.

const uint16_t UDP_PORT  = 5005;   // Must match config.yaml → udp_port

// Hardware pins
const int PIN_SERVO_PAN  = 13;
const int PIN_SERVO_TILT = 14;
const int PIN_PUMP_RELAY = 27;     // LOW = relay ON (active-low relay board)

// Safety limits (degrees) — should mirror config.yaml → targeting
const int PAN_MIN  =   0;
const int PAN_MAX  = 180;
const int TILT_MIN =  30;
const int TILT_MAX = 150;

// Watchdog: return to safe state if no packet received within this window
const unsigned long WATCHDOG_MS = 3000;   // 3 seconds

// ================================================================
//  GLOBALS
// ================================================================

WiFiUDP        udp;
Servo          panServo;
Servo          tiltServo;

unsigned long  lastPacketMs = 0;   // millis() when last valid packet arrived
bool           watchdogTriggered  = false;

// ================================================================
//  HELPERS
// ================================================================

/** Clamp an integer to [lo, hi]. */
int clamp(int v, int lo, int hi) {
  if (v < lo) return lo;
  if (v > hi) return hi;
  return v;
}

/** Drive hardware to the safe state: servos centred, pump off. */
void applySafeState() {
  panServo.write(90);
  tiltServo.write(90);
  digitalWrite(PIN_PUMP_RELAY, HIGH);   // HIGH = relay OFF (active-low)
  Serial.println("[SAFE] Watchdog / init — servos centred, pump OFF.");
}

/**
 * Parse command string "X<pan>Y<tilt>P<pump>\n" into components.
 *
 * Returns true on success, fills out pan, tilt, pump.
 */
bool parseCommand(const char* buf, int& pan, int& tilt, int& pump) {
  // Expected format: X<int>Y<int>P<0|1>
  int parsed = sscanf(buf, "X%dY%dP%d", &pan, &tilt, &pump);
  return (parsed == 3);
}

// ================================================================
//  SETUP
// ================================================================

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("\n[BOOT] FireGuard Actuator — Phase 2");

  // --- GPIO setup ---
  pinMode(PIN_PUMP_RELAY, OUTPUT);
  applySafeState();   // safe before WiFi connects

  // --- Servo attach ---
  panServo.attach(PIN_SERVO_PAN,  500, 2400);   // min/max pulse width µs
  tiltServo.attach(PIN_SERVO_TILT, 500, 2400);
  panServo.write(90);
  tiltServo.write(90);

  // --- WiFi (DHCP) ---
  Serial.printf("[WIFI] Connecting to %s ...\n", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
    if (millis() - t0 > 20000) {
      Serial.println("\n[ERROR] WiFi connection timed out. Restarting...");
      ESP.restart();
    }
  }

  Serial.printf("\n[WIFI] Connected! IP: %s\n", WiFi.localIP().toString().c_str());
  Serial.println("======================================");
  Serial.printf("  >>> UPDATE config.yaml udp_ip to: %s <<<\n", WiFi.localIP().toString().c_str());
  Serial.println("======================================");

  // --- UDP ---
  udp.begin(UDP_PORT);
  Serial.printf("[UDP]  Listening on port %u\n", UDP_PORT);

  lastPacketMs = millis();   // start watchdog clock
}

// ================================================================
//  LOOP
// ================================================================

void loop() {
  // ---- Receive UDP packet ----
  int packetSize = udp.parsePacket();

  if (packetSize > 0) {
    char buf[64];
    int len = udp.read(buf, sizeof(buf) - 1);
    if (len > 0) {
      buf[len] = '\0';   // null-terminate

      int pan, tilt, pump;
      if (parseCommand(buf, pan, tilt, pump)) {
        // Clamp to safe hardware range
        pan  = clamp(pan,  PAN_MIN,  PAN_MAX);
        tilt = clamp(tilt, TILT_MIN, TILT_MAX);
        pump = clamp(pump, 0, 1);

        panServo.write(pan);
        tiltServo.write(tilt);

        // Active-low relay: pump=1 → pull relay LOW to close circuit
        digitalWrite(PIN_PUMP_RELAY, pump ? LOW : HIGH);

        Serial.printf(
          "[CMD]  pan=%d  tilt=%d  pump=%s  (raw: %s)\n",
          pan, tilt, pump ? "ON" : "OFF", buf
        );

        lastPacketMs       = millis();
        watchdogTriggered  = false;
      } else {
        Serial.printf("[WARN] Could not parse packet: '%s'\n", buf);
      }
    }
  }

  // ---- Watchdog ----
  if (!watchdogTriggered && (millis() - lastPacketMs > WATCHDOG_MS)) {
    Serial.println("[WATCHDOG] No command received — returning to safe state.");
    applySafeState();
    watchdogTriggered = true;
  }

  // ---- WiFi reconnect guard ----
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("[WIFI] Disconnected — reconnecting...");
    WiFi.reconnect();
    delay(1000);
  }
}
