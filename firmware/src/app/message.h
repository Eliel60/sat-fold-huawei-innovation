// Builds one DATA_CONTRACT §1 message (JSON). Values outside the contract's valid range are
// sent as null, so that one bad sensor does not get the whole message rejected by the backend.
#pragma once
#include <Arduino.h>
#include <time.h>

#include "sensors/reading.h"

struct Measurement {
  time_t ts = 0;
  Reading<Position> position;
  Reading<float> tempC;
  Reading<float> activity;
  Reading<int> heartRate;
  Reading<int> batteryPct;
};

namespace message {

String uuid4();
String toJson(const Measurement &m, const char *deviceId, const String &messageId,
              bool simulated);

}  // namespace message
