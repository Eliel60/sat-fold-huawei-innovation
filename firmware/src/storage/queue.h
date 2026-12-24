// Offline storage: every measurement is appended to a file in flash (LittleFS), one JSON message
// per line, and removed only after IoTDA has acknowledged it (MQTT QoS 1). Survives deep sleep,
// reset and power loss. If a power cut happens between the acknowledgement and the removal, the
// message is sent again with the same message_id and the backend stores it once.
#pragma once
#include <Arduino.h>

#include <functional>

namespace queue {

bool begin();  // mounts LittleFS (formats it on first use)
bool push(const String &line);  // drops the oldest lines if QUEUE_MAX_BYTES would be exceeded
size_t count();
size_t bytes();
// Sends lines in order with `send` until it returns false or maxLines are sent.
// Sent lines are removed. Returns the number sent.
size_t flush(const std::function<bool(const String &)> &send, size_t maxLines);
void clear();

}  // namespace queue
