// Serial test 4 — MPU6050 accelerometer.  pio run -e test_imu -t upload; pio device monitor
// PASS: board lying flat -> z close to 1.00 g, x and y close to 0; activity close to 0.00 g
// when still, clearly higher when you shake the board during the 5 s window.
#include <Arduino.h>

#include "board/power.h"
#include "config.h"
#include "sensors/imu.h"

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n== test_imu ==");
  power::begin();
  uint8_t id = imu::whoAmI();
  Serial.printf("WHO_AM_I = 0x%02X (0x68 = MPU6050; 0x00 = nothing on I2C 0x68)\n", id);
  Serial.printf("imu: %s\n", imu::begin() ? "ok" : "NOT FOUND - check SDA 21 / SCL 22 / 3.3 V");
}

void loop() {
  float x, y, z;
  if (imu::readAccel(x, y, z)) Serial.printf("accel x=%.2f y=%.2f z=%.2f g\n", x, y, z);
  Serial.println("measuring activity for 5 s ...");
  auto a = imu::activity(ACTIVITY_WINDOW_MS);
  if (a.ok)
    Serial.printf("activity = %.4f g\n", a.value);
  else
    Serial.println("activity: no reading");
}
