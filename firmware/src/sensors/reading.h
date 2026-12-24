// A sensor value that may be missing. A missing value is sent as JSON null, never as 0.
#pragma once

template <typename T>
struct Reading {
  bool ok = false;
  T value{};

  static Reading of(T v) {
    Reading r;
    r.ok = true;
    r.value = v;
    return r;
  }
  static Reading none() { return Reading(); }
};

struct Position {
  double lat;
  double lon;
};
