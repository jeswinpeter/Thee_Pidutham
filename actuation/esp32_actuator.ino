/**
 * esp32_actuator.ino
 * ------------------
 * FireGuard Actuator Node Firmware (ESP32 DevKit).
 *
 * Responsibilities:
 *   1. Listen for ASCII commands over Serial: "X<pan>Y<tilt>P<pump>\n"
 *   2. Validate syntax and clamp angles to configured safe limits.
 *   3. Position Pan and Tilt servo motors via ESP32 PWM.
 *   4. Control 5V water pump relay with hardware safety watchdog.
 *   5. Automatic fail-safe: turns pump OFF if commands cease for > WATCHDOG_TIMEOUT_MS.
 *   6. Send acknowledgement: "ACK:X<pan>Y<tilt>P<pump>\r\n"
 */

#include <Arduino.h>
#include <ESP32Servo.h>
#include "config.h"

// Servo instances
Servo panServo;
Servo tiltServo;

// Internal state tracking
int currentPan = PAN_CENTER;
int currentTilt = TILT_CENTER;
bool currentPump = false;

// Hardware watchdog timestamp
unsigned long lastValidCommandTime = 0;
bool watchdogTripped = false;

// Serial receive buffer
char cmdBuffer[CMD_BUFFER_SIZE];
uint8_t bufferIndex = 0;

void setPumpState(bool turnOn) {
    currentPump = turnOn;
    digitalWrite(PIN_PUMP_RELAY, turnOn ? PUMP_ACTIVE_LEVEL : PUMP_INACTIVE_LEVEL);
}

void parseAndExecuteCommand(const char* cmd) {
    int parsedPan = 0;
    int parsedTilt = 0;
    int parsedPump = 0;

    // Expected format: X%dY%dP%d
    int matched = sscanf(cmd, "X%dY%dP%d", &parsedPan, &parsedTilt, &parsedPump);

    if (matched == 3) {
        // 1. Clamp servo angles to calibrated hardware limits
        int safePan = constrain(parsedPan, PAN_MIN_ANGLE, PAN_MAX_ANGLE);
        int safeTilt = constrain(parsedTilt, TILT_MIN_ANGLE, TILT_MAX_ANGLE);
        bool reqPump = (parsedPump == 1);

        // 2. Actuate Servos
        if (safePan != currentPan) {
            panServo.write(safePan);
            currentPan = safePan;
        }
        if (safeTilt != currentTilt) {
            tiltServo.write(safeTilt);
            currentTilt = safeTilt;
        }

        // 3. Actuate Pump
        setPumpState(reqPump);

        // 4. Reset Watchdog
        lastValidCommandTime = millis();
        watchdogTripped = false;

        // 5. Send Acknowledgement
        Serial.printf("ACK:X%dY%dP%d\r\n", currentPan, currentTilt, currentPump ? 1 : 0);
    } else {
        // Malformed command: do NOT activate pump, log warning
        Serial.printf("ERR:MALFORMED_COMMAND:'%s'\r\n", cmd);
    }
}

void setup() {
    // 1. Configure pump pin immediately to OFF before setting as output (prevents boot glitch)
    digitalWrite(PIN_PUMP_RELAY, PUMP_INACTIVE_LEVEL);
    pinMode(PIN_PUMP_RELAY, OUTPUT);

    // 2. Initialize Serial
    Serial.begin(SERIAL_BAUD_RATE);
    delay(100);
    Serial.println("\n[FIREGUARD] ESP32 Actuator Node Booting...");

    // 3. Attach Servos (50Hz PWM standard for MG996R / SG90)
    ESP32PWM::allocateTimer(0);
    ESP32PWM::allocateTimer(1);
    panServo.setPeriodHertz(50);
    tiltServo.setPeriodHertz(50);

    panServo.attach(PIN_SERVO_PAN, 500, 2500);   // Standard 500-2500us pulse
    tiltServo.attach(PIN_SERVO_TILT, 500, 2500);

    // 4. Move to safe center position
    panServo.write(PAN_CENTER);
    tiltServo.write(TILT_CENTER);
    setPumpState(false);

    lastValidCommandTime = millis();
    Serial.println("[FIREGUARD] Hardware Ready. Watchdog active. Waiting for commands...");
}

void loop() {
    unsigned long now = millis();

    // 1. Hardware Watchdog Check
    // If pump is active but no commands arrived within timeout, force pump OFF!
    if (currentPump && (now - lastValidCommandTime > WATCHDOG_TIMEOUT_MS)) {
        setPumpState(false);
        watchdogTripped = true;
        Serial.println("[WATCHDOG] Command timeout exceeded! Pump auto-deactivated for safety.");
    }

    // 2. Read Serial Incoming Commands (non-blocking)
    while (Serial.available() > 0) {
        char inChar = (char)Serial.read();

        if (inChar == '\n' || inChar == '\r') {
            if (bufferIndex > 0) {
                cmdBuffer[bufferIndex] = '\0';
                parseAndExecuteCommand(cmdBuffer);
                bufferIndex = 0;
            }
        } else if (bufferIndex < CMD_BUFFER_SIZE - 1) {
            cmdBuffer[bufferIndex++] = inChar;
        } else {
            // Buffer overflow protection: discard corrupted packet
            bufferIndex = 0;
            Serial.println("ERR:BUFFER_OVERFLOW");
        }
    }
}
