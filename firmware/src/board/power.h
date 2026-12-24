// Power management chip (PMU): AXP192 (T-Beam V1.0/V1.1) or AXP2101 (V1.1 late, V1.2),
// detected at start-up. Powers the GPS and the LoRa radio, measures the battery.
#pragma once
#include "sensors/reading.h"

namespace power {

// Starts I2C and the PMU, switches the GPS rail on, the LoRa rail off (unused until LoRaWAN).
bool begin();
const char *chipName();  // "AXP192", "AXP2101" or "none"
void setGps(bool on);
Reading<int> batteryPercent();
Reading<int> batteryMillivolts();
bool usbPowered();
// Called before deep sleep: keeps the GPS rail as configured by GPS_KEEP_POWERED.
void prepareSleep();

}  // namespace power
