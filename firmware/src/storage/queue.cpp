#include "storage/queue.h"

#include <LittleFS.h>

#include "config.h"

namespace queue {
namespace {
const char *PATH = "/queue.jsonl";
const char *TMP = "/queue.tmp";

// Keeps the file from byte `offset` onwards (offset is at a line start).
bool dropBefore(size_t offset) {
  File in = LittleFS.open(PATH, "r");
  if (!in) return false;
  if (offset >= in.size()) {
    in.close();
    return LittleFS.remove(PATH);
  }
  File out = LittleFS.open(TMP, "w");
  if (!out) {
    in.close();
    return false;
  }
  in.seek(offset);
  uint8_t buf[256];
  bool ok = true;
  int n;
  while ((n = in.read(buf, sizeof(buf))) > 0) {
    if (out.write(buf, (size_t)n) != (size_t)n) {
      ok = false;
      break;
    }
  }
  if (n < 0) ok = false;
  in.close();
  out.close();
  if (!ok) {
    LittleFS.remove(TMP);
    return false;
  }
  LittleFS.remove(PATH);
  return LittleFS.rename(TMP, PATH);
}

// Byte offset of the start of the line after the first `skipBytes` bytes.
size_t lineBoundaryAfter(size_t skipBytes) {
  File in = LittleFS.open(PATH, "r");
  if (!in) return 0;
  in.seek(skipBytes);
  while (in.available() && in.read() != '\n') {
  }
  size_t pos = in.position();
  in.close();
  return pos;
}
}  // namespace

bool begin() {
  if (!LittleFS.begin(true)) return false;
  if (LittleFS.exists(TMP)) {
    if (!LittleFS.exists(PATH)) {
      // Interrupted right after removing PATH: TMP holds the compacted queue.
      if (!LittleFS.rename(TMP, PATH)) return false;
    } else {
      // Interrupted while writing TMP: PATH is still intact.
      LittleFS.remove(TMP);
    }
  }
  return true;
}

size_t bytes() {
  File f = LittleFS.open(PATH, "r");
  size_t n = f ? f.size() : 0;
  if (f) f.close();
  return n;
}

size_t count() {
  File f = LittleFS.open(PATH, "r");
  if (!f) return 0;
  size_t n = 0;
  uint8_t buf[256];
  int r;
  while ((r = f.read(buf, sizeof(buf))) > 0)
    for (int i = 0; i < r; i++) n += buf[i] == '\n';
  f.close();
  return n;
}

bool push(const String &line) {
  size_t need = line.length() + 1;
  size_t have = bytes();
  if (have + need > QUEUE_MAX_BYTES) {
    // Drop the oldest ~10 % (at least the room needed), cutting at a line boundary.
    size_t drop = max(need, (size_t)(QUEUE_MAX_BYTES / 10));
    dropBefore(lineBoundaryAfter(drop));
  }
  File f = LittleFS.open(PATH, "a");
  if (!f) return false;
  bool ok = f.print(line) == line.length() && f.print('\n') == 1;
  f.close();
  return ok;
}

size_t flush(const std::function<bool(const String &)> &send, size_t maxLines) {
  File in = LittleFS.open(PATH, "r");
  if (!in) return 0;
  size_t sent = 0, offset = 0;
  while (sent < maxLines && in.available()) {
    String line = in.readStringUntil('\n');
    size_t next = in.position();
    if (line.length() && !send(line)) break;
    offset = next;
    sent += line.length() ? 1 : 0;
  }
  in.close();
  if (offset) dropBefore(offset);
  return sent;
}

void clear() { LittleFS.remove(PATH); }

}  // namespace queue
