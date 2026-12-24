// Activity from an MPU6050 accelerometer (I2C 0x68).
// activity = mean dynamic acceleration in g over ACTIVITY_WINDOW_MS: gravity is removed by
// subtracting the per-axis mean of the window, then the vector magnitude is averaged.
#pragma once
#include <stdint.h>

#include "sensors/reading.h"

namespace imu {

bool begin();  // false if no MPU6050 answers
uint8_t whoAmI();  // 0x68 for a genuine MPU6050 (some clones answer 0x70, 0x72, 0x98)
bool readAccel(float &x, float &y, float &z);  // in g
Reading<float> activity(unsigned long windowMs);
void sleep();

}  // namespace imu
