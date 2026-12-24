// Serial test 2 — GPS.  pio run -e test_gps -t upload; pio device monitor
// Put the board outdoors or by a window, antenna up. A cold start can take several minutes.
// PASS: "chars" increases (GPS talks), then "FIX lat=.. lon=.." and a UTC time.
// "chars=0" means no data from the GPS: power rail or board revision problem.
#include <Arduino.h>

#include "board/power.h"
#include "net/clock.h"
#include "sensors/gps.h"

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n== test_gps ==");
  Serial.printf("pmu: %s (GPS rail on)\n", power::begin() ? power::chipName() : "NOT FOUND");
  gps::begin();
}

void loop() {
  gps::Fix f = gps::poll(2000);
  char utc[24] = "-";
  if (f.utc.ok) clock_utc::formatIso(f.utc.value, utc, sizeof(utc));
  if (f.position.ok)
    Serial.printf("FIX lat=%.6f lon=%.6f sats=%d utc=%s chars=%lu\n", f.position.value.lat,
                  f.position.value.lon, f.satellites, utc, f.charsProcessed);
  else
    Serial.printf("no fix yet  sats=%d utc=%s chars=%lu\n", f.satellites, utc, f.charsProcessed);
}
