// Copy to secrets.h (git-ignored) and fill in ON YOUR PC. Never commit secrets.h.
//   Copy-Item include\secrets.example.h include\secrets.h
#pragma once

// Collar id = IoTDA node ID = DATA_CONTRACT device_id.
#define COLLAR_ID "COL-0007"

#define WIFI_SSID "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// IoTDA console > Overview > Access Details: MQTTS domain (port 8883), domain only.
#define IOTDA_HOST "xxxxxxxxxx.st1.iotda-device.<region>.myhuaweicloud.com"
// IoTDA console > Devices > the device registered with node ID = COLLAR_ID.
#define IOTDA_DEVICE_ID "your-product-id_COL-0007"
#define IOTDA_DEVICE_SECRET "your-device-secret"
