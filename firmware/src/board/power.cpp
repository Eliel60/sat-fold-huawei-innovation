// Rail assignment from LILYGO LoRaBoards.cpp (see include/board_pins.h for the URLs):
//   AXP192 : DCDC3 = ESP32 (protected), DCDC1 = OLED / 3V3 (protected), LDO2 = LoRa, LDO3 = GPS
//   AXP2101: DCDC1 = ESP32 (protected), ALDO2 = LoRa, ALDO3 = GPS, VBACKUP = GPS backup cell
#include "board/power.h"

#include <Wire.h>
#include <XPowersLib.h>

#include "board_pins.h"
#include "config.h"

namespace power {
namespace {
XPowersLibInterface *pmu = nullptr;
uint8_t gpsChannel = 0;
uint8_t loraChannel = 0;
}  // namespace

bool begin() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 100000);  // 100 kHz: required by MLX90614 (SMBus)
  if (pmu) return true;

  pmu = new XPowersAXP2101(Wire);
  if (pmu->init()) {
    gpsChannel = XPOWERS_ALDO3;
    loraChannel = XPOWERS_ALDO2;
    pmu->setProtectedChannel(XPOWERS_DCDC1);
    // Backup cell keeps the GPS almanac: faster fix after a power cut.
    auto *axp = static_cast<XPowersAXP2101 *>(pmu);
    axp->setButtonBatteryChargeVoltage(3300);
    axp->enableButtonBatteryCharge();
  } else {
    delete pmu;
    pmu = new XPowersAXP192(Wire);
    if (!pmu->init()) {
      delete pmu;
      pmu = nullptr;
      return false;
    }
    gpsChannel = XPOWERS_LDO3;
    loraChannel = XPOWERS_LDO2;
    pmu->setProtectedChannel(XPOWERS_DCDC3);
    pmu->setProtectedChannel(XPOWERS_DCDC1);  // 3V3 for OLED and header
    pmu->setPowerChannelVoltage(XPOWERS_DCDC1, 3300);
    pmu->enablePowerOutput(XPOWERS_DCDC1);
  }
  pmu->setPowerChannelVoltage(gpsChannel, 3300);
  pmu->disablePowerOutput(loraChannel);  // LoRaWAN comes later
  pmu->enableBattVoltageMeasure();
  pmu->enableVbusVoltageMeasure();
  setGps(true);
  return true;
}

const char *chipName() {
  if (!pmu) return "none";
  return pmu->getChipModel() == XPOWERS_AXP2101 ? "AXP2101" : "AXP192";
}

void setGps(bool on) {
  if (!pmu) return;
  if (on)
    pmu->enablePowerOutput(gpsChannel);
  else
    pmu->disablePowerOutput(gpsChannel);
}

Reading<int> batteryPercent() {
#if FAKE_DATA
  return Reading<int>::of(80 + (int)(esp_random() % 20));
#else
  if (!pmu || !pmu->isBatteryConnect()) return Reading<int>::none();
  int pct = pmu->getBatteryPercent();
  return (pct >= 0 && pct <= 100) ? Reading<int>::of(pct) : Reading<int>::none();
#endif
}

Reading<int> batteryMillivolts() {
  if (!pmu || !pmu->isBatteryConnect()) return Reading<int>::none();
  return Reading<int>::of(pmu->getBattVoltage());
}

bool usbPowered() { return pmu && pmu->isVbusIn(); }

void prepareSleep() { setGps(GPS_KEEP_POWERED); }

}  // namespace power
