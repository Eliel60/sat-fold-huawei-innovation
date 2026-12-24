// Serial test 5 — MAX30102 heart rate (experimental).
//   pio run -e test_heart_rate -t upload; pio device monitor
// PASS: IR < 50000 with nothing on the sensor; IR > 50000 with a fingertip resting on it, and a
// BPM close to your pulse after 15 s. Press lightly and keep still.
#include <Arduino.h>

#include "board/power.h"
#include "config.h"
#include "sensors/heart_rate.h"

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n== test_heart_rate ==");
  power::begin();
  Serial.printf("max30102: %s\n", heart_rate::begin() ? "ok" : "NOT FOUND - check I2C wiring");
}

void loop() {
  Serial.printf("IR = %u (%s)\n", heart_rate::rawInfrared(),
                heart_rate::rawInfrared() > 50000 ? "contact" : "no contact");
  Serial.println("measuring for 15 s ...");
  auto bpm = heart_rate::read(HEART_RATE_WINDOW_MS);
  if (bpm.ok)
    Serial.printf("heart rate = %d bpm\n", bpm.value);
  else
    Serial.println("heart rate: no reliable reading (null)");
}
