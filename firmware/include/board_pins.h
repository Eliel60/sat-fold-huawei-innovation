// Pins of the LILYGO T-Beam V1.0 / V1.1 / V1.2 (ESP32).
//
// Source: LILYGO official repository, checked 2026-12-24
//   https://github.com/Xinyuan-LilyGO/LilyGo-LoRa-Series/blob/master/examples/PMU/utilities.h
//   https://github.com/Xinyuan-LilyGO/LilyGo-LoRa-Series/blob/master/docs/en/t_beam/t_beam_hw.md
//   https://github.com/Xinyuan-LilyGO/LilyGo-LoRa-Series/blob/master/examples/PMU/LoRaBoards.cpp
// LILYGO publishes one pin map for all V1.x revisions. NOT valid for T-Beam V0.7 (no PMU,
// different GPS pins) or T-Beam Supreme (ESP32-S3, different pins everywhere).
#pragma once

// I2C bus shared by the PMU (0x34), the optional OLED (0x3C) and our I2C sensors:
// MPU6050 0x68, MAX30102 0x57, MLX90614 0x5A — no address conflict.
#define PIN_I2C_SDA 21
#define PIN_I2C_SCL 22

// GPS (u-blox NEO-6M / NEO-M8N on V1.x), UART at 9600 baud.
#define PIN_GPS_RX 34  // ESP32 receives here (GPS TX)
#define PIN_GPS_TX 12  // ESP32 sends here (GPS RX)
#define GPS_BAUD 9600

// PMU interrupt, user button, LED (LED is active LOW).
#define PIN_PMU_IRQ 35
#define PIN_BUTTON 38
#define PIN_LED 4

// LoRa radio — RESERVED for LoRaWAN (later). Do not use for sensors.
// SCK 5, MISO 19, MOSI 27, CS 18, RST 23, DIO0 26, DIO1 33, DIO2/BUSY 32.

// DS18B20 1-Wire data pin (needs a 4.7 kOhm pull-up to 3.3 V).
// LILYGO does not publish a list of free header pins: GPIO 13 is not used by any function
// above, but CHECK that it is broken out on your board's header before wiring.
// Never use 0, 2, 12, 15 (boot straps / GPS), 16-17 (PSRAM), 34-39 (input only).
#ifndef PIN_ONEWIRE
#define PIN_ONEWIRE 13
#endif
