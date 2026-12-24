// GPS position and UTC time (u-blox NEO-6M / NEO-M8N, NMEA at 9600 baud).
#pragma once
#include <time.h>

#include "sensors/reading.h"

namespace gps {

struct Fix {
  Reading<Position> position;
  Reading<time_t> utc;  // GPS time, used to set the clock when there is no network
  int satellites = 0;
  unsigned long charsProcessed = 0;  // 0 = no data from the GPS at all (wiring / power)
};

void begin();
// Reads NMEA until a fresh position is available or timeoutMs expires.
Fix read(unsigned long timeoutMs);
// Feeds the parser for durationMs and returns the current state (used by the serial test).
Fix poll(unsigned long durationMs);

}  // namespace gps
