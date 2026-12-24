// Serial test 1 — power chip and battery.  pio run -e test_power -t upload; pio device monitor
// PASS: "pmu: AXP192" or "pmu: AXP2101", a battery voltage when a cell is inserted.
#include <Arduino.h>
#include <Wire.h>

#include "board/power.h"
#include "board_pins.h"

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n== test_power ==");
  bool ok = power::begin();
  Serial.printf("pmu: %s\n", ok ? power::chipName() : "NOT FOUND -> not a T-Beam V1.x?");
  Serial.println("I2C scan (0x34 = PMU, 0x3C = OLED, 0x57 = MAX30102, 0x5A = MLX90614, 0x68 = MPU6050):");
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) Serial.printf("  found 0x%02X\n", a);
  }
}

void loop() {
  auto mv = power::batteryMillivolts();
  auto pct = power::batteryPercent();
  Serial.printf("battery: %s %d mV, %d %%, usb power: %s\n", mv.ok ? "connected" : "NOT connected",
                mv.value, pct.value, power::usbPowered() ? "yes" : "no");
  delay(2000);
}
