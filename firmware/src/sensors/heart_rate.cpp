#include "sensors/heart_rate.h"

#include <Arduino.h>
#include <MAX30105.h>
#include <Wire.h>
#include <heartRate.h>

#include "config.h"
#include "fake/fake_data.h"

namespace heart_rate {
namespace {
MAX30105 sensor;
bool present = false;
constexpr uint32_t CONTACT_IR = 50000;
constexpr int MIN_BEATS = 4;
}  // namespace

bool begin() {
#if FAKE_DATA
  present = true;
#elif ENABLE_HEART_RATE
  present = sensor.begin(Wire, I2C_SPEED_STANDARD);
  if (present) {
    sensor.setup();  // library defaults: 0x1F LED amplitude, 400 Hz, 411 us pulse
    sensor.setPulseAmplitudeRed(0x0A);
    sensor.setPulseAmplitudeGreen(0);
  }
#else
  present = false;
#endif
  return present;
}

uint32_t rawInfrared() { return present && !FAKE_DATA ? sensor.getIR() : 0; }

Reading<int> read(unsigned long windowMs) {
  if (!present) return Reading<int>::none();
#if FAKE_DATA
  return Reading<int>::of(fake::heartRate());
#else
  sensor.wakeUp();
  unsigned long start = millis(), lastBeat = 0;
  float sum = 0;
  int beats = 0;
  while (millis() - start < windowMs) {
    uint32_t ir = sensor.getIR();
    if (ir < CONTACT_IR) {
      delay(20);
      continue;
    }
    if (checkForBeat(ir)) {
      unsigned long now = millis();
      if (lastBeat && now > lastBeat) {
        float bpm = 60000.0f / (now - lastBeat);
        if (bpm >= 20 && bpm <= 250) {
          sum += bpm;
          beats++;
        }
      }
      lastBeat = now;
    }
  }
  if (beats < MIN_BEATS) return Reading<int>::none();
  return Reading<int>::of((int)lroundf(sum / beats));
#endif
}

void sleep() {
#if !FAKE_DATA
  if (present) sensor.shutDown();
#endif
}

}  // namespace heart_rate
