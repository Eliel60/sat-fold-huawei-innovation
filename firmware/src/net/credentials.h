// Uses include/secrets.h when present; otherwise the placeholders of secrets.example.h, so the
// project still compiles (but cannot connect).
#pragma once
#if __has_include("secrets.h")
#include "secrets.h"
#define CREDENTIALS_ARE_PLACEHOLDERS 0
#else
#warning "include/secrets.h not found: using placeholders from secrets.example.h"
#include "secrets.example.h"
#define CREDENTIALS_ARE_PLACEHOLDERS 1
#endif
