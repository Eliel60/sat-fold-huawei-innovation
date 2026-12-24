// Plausible generated values for FAKE_DATA mode (board alone, no sensor).
// Illustrative only — not a veterinary reference.
#pragma once
#include "sensors/reading.h"

namespace fake {

float temperature();  // around 38.5 degC
float activity();     // around 0.15 g
int heartRate();      // around 65 bpm
Position position();  // around the farm centre below

constexpr double FARM_LAT = 46.0;
constexpr double FARM_LON = 2.0;

}  // namespace fake
