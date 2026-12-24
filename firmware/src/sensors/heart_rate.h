// Heart rate from a MAX30102 (I2C 0x57). EXPERIMENTAL: optical sensors need skin contact;
// through hair or fur they often give no reading. No reliable value -> null.
#pragma once
#include <stdint.h>

#include "sensors/reading.h"

namespace heart_rate {

bool begin();
uint32_t rawInfrared();  // < ~50000 usually means "no contact"
Reading<int> read(unsigned long windowMs);  // beats per minute
void sleep();

}  // namespace heart_rate
