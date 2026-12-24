// Body temperature: DS18B20 (1-Wire probe) or MLX90614 (infrared, I2C), see TEMP_SENSOR.
#pragma once
#include "sensors/reading.h"

namespace temperature {

bool begin();  // false if the selected sensor does not answer
const char *sensorName();
Reading<float> read();  // degrees C; none() if absent or failed

}  // namespace temperature
