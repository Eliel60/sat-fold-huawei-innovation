#include "fake/fake_data.h"

#include <Arduino.h>

namespace fake {
namespace {
// Uniform value in [-1, 1].
float noise() { return (esp_random() % 20001) / 10000.0f - 1.0f; }
}  // namespace

float temperature() { return 38.5f + 0.2f * noise(); }
float activity() { return 0.15f + 0.05f * noise(); }
int heartRate() { return 65 + (int)(5 * noise()); }
Position position() { return {FARM_LAT + 0.001 * noise(), FARM_LON + 0.001 * noise()}; }

}  // namespace fake
