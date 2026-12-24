// Serial test 3 — temperature.  pio run -e test_temperature -t upload; pio device monitor
// DS18B20: data on PIN_ONEWIRE (GPIO 13 by default) with a 4.7 kOhm pull-up to 3.3 V.
// MLX90614: build with -DTEMP_SENSOR=2, on I2C (SDA 21, SCL 22).
// PASS: room temperature (~20-25 degC), rising when you hold the probe in your hand.
// Note: the collar application sends values outside 30-45 degC as null (DATA_CONTRACT range).
#include <Arduino.h>

#include "board/power.h"
#include "board_pins.h"
#include "sensors/temperature.h"

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n== test_temperature ==");
  power::begin();
  bool ok = temperature::begin();
  Serial.printf("sensor %s: %s (1-Wire pin %d)\n", temperature::sensorName(),
                ok ? "found" : "NOT FOUND - check wiring, pull-up, pin", PIN_ONEWIRE);
}

void loop() {
  auto t = temperature::read();
  if (t.ok)
    Serial.printf("temperature: %.2f degC\n", t.value);
  else
    Serial.println("temperature: no reading");
  delay(2000);
}
