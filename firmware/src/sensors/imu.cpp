#include "sensors/imu.h"

#include <Arduino.h>
#include <Wire.h>
#include <math.h>

#include "config.h"
#include "fake/fake_data.h"

namespace imu {
namespace {
constexpr uint8_t ADDR = 0x68;
constexpr uint8_t REG_ACCEL_CONFIG = 0x1C;
constexpr uint8_t REG_ACCEL_XOUT_H = 0x3B;
constexpr uint8_t REG_PWR_MGMT_1 = 0x6B;
constexpr uint8_t REG_WHO_AM_I = 0x75;
constexpr float LSB_PER_G = 16384.0f;  // +/- 2 g range
constexpr int SAMPLE_HZ = 50;
bool present = false;

[[maybe_unused]] bool writeReg(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(ADDR);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}
}  // namespace

uint8_t whoAmI() {
  Wire.beginTransmission(ADDR);
  Wire.write(REG_WHO_AM_I);
  if (Wire.endTransmission(false) != 0) return 0;
  if (Wire.requestFrom(ADDR, (uint8_t)1) != 1) return 0;
  return Wire.read();
}

bool begin() {
#if FAKE_DATA
  present = true;
#elif ENABLE_IMU
  uint8_t id = whoAmI();
  present = id != 0 && id != 0xFF && writeReg(REG_PWR_MGMT_1, 0x01)  // wake, PLL clock
            && writeReg(REG_ACCEL_CONFIG, 0x00);                     // +/- 2 g
  if (present) delay(50);
#else
  present = false;
#endif
  return present;
}

bool readAccel(float &x, float &y, float &z) {
  Wire.beginTransmission(ADDR);
  Wire.write(REG_ACCEL_XOUT_H);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(ADDR, (uint8_t)6) != 6) return false;
  int16_t raw[3];
  for (auto &v : raw) v = (int16_t)((Wire.read() << 8) | Wire.read());
  x = raw[0] / LSB_PER_G;
  y = raw[1] / LSB_PER_G;
  z = raw[2] / LSB_PER_G;
  return true;
}

Reading<float> activity(unsigned long windowMs) {
  if (!present) return Reading<float>::none();
#if FAKE_DATA
  return Reading<float>::of(fake::activity());
#else
  const int n = windowMs * SAMPLE_HZ / 1000;
  float *s = (float *)malloc(sizeof(float) * 3 * n);
  if (!s) return Reading<float>::none();
  int got = 0;
  double sum[3] = {0, 0, 0};
  for (int i = 0; i < n; i++) {
    unsigned long t = millis();
    float x, y, z;
    if (readAccel(x, y, z)) {
      s[3 * got] = x;
      s[3 * got + 1] = y;
      s[3 * got + 2] = z;
      sum[0] += x;
      sum[1] += y;
      sum[2] += z;
      got++;
    }
    while (millis() - t < 1000 / SAMPLE_HZ) delay(1);
  }
  Reading<float> result;
  if (got >= n / 2) {
    double mean[3] = {sum[0] / got, sum[1] / got, sum[2] / got}, total = 0;
    for (int i = 0; i < got; i++) {
      double dx = s[3 * i] - mean[0], dy = s[3 * i + 1] - mean[1], dz = s[3 * i + 2] - mean[2];
      total += sqrt(dx * dx + dy * dy + dz * dz);
    }
    result = Reading<float>::of((float)(total / got));
  }
  free(s);
  return result;
#endif
}

void sleep() {
#if !FAKE_DATA
  if (present) writeReg(REG_PWR_MGMT_1, 0x40);
#endif
}

}  // namespace imu
