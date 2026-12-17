/*
 * Breadboard Live Probe Firmware for Contact-Plate-Py Analyzer
 * Compatible with BOTH Arduino Uno R3 (5V, 10-bit ADC) and ESP32 DevKit V1 (3.3V, 12-bit ADC).
 *
 * Streams live JSON telemetry over USB Serial (115200 baud) at ~15 Hz:
 * - Analog pin voltages (A0..A5 on Uno / GPIO 32..39 on ESP32)
 * - Digital pin logic levels (HIGH / LOW)
 * - Periodic I2C bus device scanner (detects LCD backpacks 0x27/0x3F, sensors, OLEDs)
 */

#include <Wire.h>

#if defined(ESP32)
  const char* BOARD_ID = "esp32_devkit_v1";
  const float VREF = 3.30f;
  const float ADC_MAX = 4095.0f;
  const int ANALOG_PINS[] = {34, 35, 32, 33, 36, 39};
  const char* ANALOG_NAMES[] = {"G34", "G35", "G32", "G33", "G36", "G39"};
  const int DIGITAL_PINS[] = {4, 5, 16, 17, 18, 19, 23, 25};
  const char* DIGITAL_NAMES[] = {"G4", "G5", "G16", "G17", "G18", "G19", "G23", "G25"};
#else
  const char* BOARD_ID = "arduino_uno_r3";
  const float VREF = 5.00f;
  const float ADC_MAX = 1023.0f;
  const int ANALOG_PINS[] = {A0, A1, A2, A3, A4, A5};
  const char* ANALOG_NAMES[] = {"A0", "A1", "A2", "A3", "A4", "A5"};
  const int DIGITAL_PINS[] = {2, 3, 4, 5, 6, 7, 8, 9};
  const char* DIGITAL_NAMES[] = {"D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9"};
#endif

const int NUM_ANALOG = sizeof(ANALOG_PINS) / sizeof(ANALOG_PINS[0]);
const int NUM_DIGITAL = sizeof(DIGITAL_PINS) / sizeof(DIGITAL_PINS[0]);

unsigned long lastI2cScanMs = 0;
String cachedI2cJson = "[]";

void scanI2cBus() {
  String out = "[";
  bool first = true;
  for (byte addr = 8; addr < 120; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      if (!first) out += ",";
      out += "\"0x";
      if (addr < 16) out += "0";
      out += String(addr, HEX);
      out += "\"";
      first = false;
    }
  }
  out += "]";
  cachedI2cJson = out;
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < NUM_DIGITAL; i++) {
    pinMode(DIGITAL_PINS[i], INPUT);
  }
  Wire.begin();
  Wire.setWireTimeout(3000, true);
  scanI2cBus();
}

void loop() {
  unsigned long now = millis();
  if (now - lastI2cScanMs > 4000) {
    scanI2cBus();
    lastI2cScanMs = now;
  }

  Serial.print("{\"board\":\"");
  Serial.print(BOARD_ID);
  Serial.print("\",\"uptime_ms\":");
  Serial.print(now);
  Serial.print(",\"analog_volts\":{");
  for (int i = 0; i < NUM_ANALOG; i++) {
    if (i > 0) Serial.print(",");
    int raw = analogRead(ANALOG_PINS[i]);
    float volts = (raw / ADC_MAX) * VREF;
    Serial.print("\"");
    Serial.print(ANALOG_NAMES[i]);
    Serial.print("\":");
    Serial.print(volts, 2);
  }
  Serial.print("},\"digital\":{");
  for (int i = 0; i < NUM_DIGITAL; i++) {
    if (i > 0) Serial.print(",");
    Serial.print("\"");
    Serial.print(DIGITAL_NAMES[i]);
    Serial.print("\":");
    Serial.print(digitalRead(DIGITAL_PINS[i]) == HIGH ? 1 : 0);
  }
  Serial.print("},\"i2c\":");
  Serial.print(cachedI2cJson);
  Serial.println("}");

  delay(75);
}
