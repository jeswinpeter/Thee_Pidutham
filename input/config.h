/**
 * config.h
 * --------
 * WiFi credentials and camera configuration for the ESP32-CAM Input Node.
 */

#ifndef FIREGUARD_INPUT_CONFIG_H
#define FIREGUARD_INPUT_CONFIG_H

// --- WiFi Credentials ---
// Change to match your local 2.4 GHz WiFi network:
#define WIFI_SSID     "YOUR_WIFI_SSID"
#define WIFI_PASSWORD "YOUR_WIFI_PASSWORD"

// --- Stream Server Port ---
#define STREAM_SERVER_PORT 81

// --- Camera Model ---
// AI Thinker ESP32-CAM is the standard module
#define CAMERA_MODEL_AI_THINKER

#endif // FIREGUARD_INPUT_CONFIG_H
