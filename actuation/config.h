/**
 * config.h
 * --------
 * Hardware pin assignments, servo constraints, and safety timeouts
 * for the ESP32 FireGuard Actuator Node.
 */

#ifndef FIREGUARD_ACTUATOR_CONFIG_H
#define FIREGUARD_ACTUATOR_CONFIG_H

// --- Serial Configuration ---
#define SERIAL_BAUD_RATE 115200

// --- Pin Assignments (ESP32 DevKit) ---
#define PIN_SERVO_PAN   18   // Pan Servo (Horizontal, X-axis)
#define PIN_SERVO_TILT  19   // Tilt Servo (Vertical, Y-axis)
#define PIN_PUMP_RELAY  23   // 5V Relay Signal controlling water pump

// --- Relay Active State ---
// Set to HIGH if relay is active-high, or LOW if relay module is active-low
#define PUMP_ACTIVE_LEVEL   HIGH
#define PUMP_INACTIVE_LEVEL LOW

// --- Servo Hardware Angle Limits (Degrees) ---
#define PAN_MIN_ANGLE   0
#define PAN_MAX_ANGLE   180
#define PAN_CENTER      90

#define TILT_MIN_ANGLE  30   // Limited to prevent mechanical binding
#define TILT_MAX_ANGLE  150
#define TILT_CENTER     90

// --- Hardware Safety Watchdog ---
// If no valid command arrives within this window, the pump is automatically turned OFF
#define WATCHDOG_TIMEOUT_MS 2000

// --- Command Buffer Size ---
#define CMD_BUFFER_SIZE 32

#endif // FIREGUARD_ACTUATOR_CONFIG_H
