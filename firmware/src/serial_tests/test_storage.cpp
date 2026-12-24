// Serial test 7 — offline queue in flash across deep sleep. No network, no sensor needed.
//   pio run -e test_storage -t upload; pio device monitor
// Boot 1: clears the queue, stores 5 messages, deep-sleeps 10 s.
// Boot 2: checks the 5 messages are still there, "sends" them with a link that fails after
//         2 messages, checks 3 remain in order, sends the rest, checks the queue is empty.
// PASS: every line starts with "PASS", last line "ALL PASS".
#include <Arduino.h>
#include <esp_sleep.h>

#include "storage/queue.h"

RTC_DATA_ATTR int phase = 0;
static bool allPass = true;

static void check(bool ok, const char *what) {
  Serial.printf("%s  %s\n", ok ? "PASS" : "FAIL", what);
  allPass &= ok;
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.printf("\n== test_storage, phase %d ==\n", phase);
  check(queue::begin(), "LittleFS mounted");

  if (phase == 0) {
    queue::clear();
    for (int i = 1; i <= 5; i++) queue::push(String("{\"n\":") + i + "}");
    check(queue::count() == 5, "5 messages stored");
    phase = 1;
    Serial.println("deep sleep 10 s ...");
    Serial.flush();
    esp_sleep_enable_timer_wakeup(10ULL * 1000000ULL);
    esp_deep_sleep_start();
  }

  check(queue::count() == 5, "5 messages survived deep sleep");
  int attempts = 0;
  size_t sent = queue::flush([&](const String &) { return ++attempts <= 2; }, 100);
  check(sent == 2, "link fails after 2 messages: 2 sent");
  check(queue::count() == 3, "3 messages kept for later");
  String first;
  queue::flush([&](const String &line) { first = line; return false; }, 1);
  check(first == "{\"n\":3}", "oldest unsent message is next (order kept)");
  sent = queue::flush([](const String &) { return true; }, 100);
  check(sent == 3 && queue::count() == 0, "network back: remaining 3 sent, queue empty");
  Serial.println(allPass ? "ALL PASS" : "SOME TESTS FAILED");
  phase = 0;
}

void loop() {}
