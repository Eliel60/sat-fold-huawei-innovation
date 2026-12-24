#include "sensors/temperature.h"

#include <Arduino.h>

#include "board_pins.h"
#include "config.h"
#include "fake/fake_data.h"

#if TEMP_SENSOR == TEMP_SENSOR_DS18B20
#include <DallasTemperature.h>
#include <OneWire.h>
#elif TEMP_SENSOR == TEMP_SENSOR_MLX90614
#include <Adafruit_MLX90614.h>
#endif

namespace temperature {
namespace {
bool present = false;
#if TEMP_SENSOR == TEMP_SENSOR_DS18B20
OneWire oneWire(PIN_ONEWIRE);
DallasTemperature ds(&oneWire);
#elif TEMP_SENSOR == TEMP_SENSOR_MLX90614
Adafruit_MLX90614 mlx;
#endif
}  // namespace

const char *sensorName() {
#if FAKE_DATA
  return "fake";
#elif TEMP_SENSOR == TEMP_SENSOR_DS18B20
  return "DS18B20";
#elif TEMP_SENSOR == TEMP_SENSOR_MLX90614
  return "MLX90614";
#else
  return "none";
#endif
}

bool begin() {
#if FAKE_DATA
  present = true;
#elif TEMP_SENSOR == TEMP_SENSOR_DS18B20
  ds.begin();
  present = ds.getDeviceCount() > 0;
  if (present) ds.setResolution(12);  // 0.0625 degC steps, 750 ms per conversion
#elif TEMP_SENSOR == TEMP_SENSOR_MLX90614
  present = mlx.begin();  // uses Wire, started by power::begin()
#else
  present = false;
#endif
  return present;
}

Reading<float> read() {
  if (!present) return Reading<float>::none();
#if FAKE_DATA
  return Reading<float>::of(fake::temperature());
#elif TEMP_SENSOR == TEMP_SENSOR_DS18B20
  ds.requestTemperatures();
  float c = ds.getTempCByIndex(0);
  if (c == DEVICE_DISCONNECTED_C) return Reading<float>::none();
  return Reading<float>::of(c);
#elif TEMP_SENSOR == TEMP_SENSOR_MLX90614
  float c = mlx.readObjectTempC();
  if (isnan(c)) return Reading<float>::none();
  return Reading<float>::of(c);
#else
  return Reading<float>::none();
#endif
}

}  // namespace temperature
