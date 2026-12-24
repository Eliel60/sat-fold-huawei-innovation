#include "net/iotda_mqtt.h"

#include <MQTT.h>
#include <WiFiClientSecure.h>
#include <mbedtls/md.h>

#include "config.h"
#include "iotda_ca.h"
#include "net/clock.h"
#include "net/credentials.h"

namespace iotda {
namespace {
WiFiClientSecure tls;
MQTTClient mqtt(1024);  // buffer > largest message (~350 bytes)
char error[96] = "";

void setError(const char *msg) { strlcpy(error, msg, sizeof(error)); }
}  // namespace

String clientId(const char *deviceId, const char *hourTimestamp) {
  return String(deviceId) + "_0_0_" + hourTimestamp;
}

String password(const char *secret, const char *hourTimestamp) {
  uint8_t mac[32];
  mbedtls_md_context_t ctx;
  mbedtls_md_init(&ctx);
  mbedtls_md_setup(&ctx, mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), 1);
  mbedtls_md_hmac_starts(&ctx, (const unsigned char *)hourTimestamp, strlen(hourTimestamp));
  mbedtls_md_hmac_update(&ctx, (const unsigned char *)secret, strlen(secret));
  mbedtls_md_hmac_finish(&ctx, mac);
  mbedtls_md_free(&ctx);
  char hex[65];
  for (int i = 0; i < 32; i++) sprintf(hex + 2 * i, "%02x", mac[i]);
  return String(hex);
}

String messagesUpTopic(const char *deviceId) {
  return String("$oc/devices/") + deviceId + "/sys/messages/up";
}

bool connect() {
  if (mqtt.connected()) return true;
  // With signature type 0 IoTDA does not check the timestamp against its clock, so a
  // not-yet-synchronised clock still authenticates; a valid clock is used when available.
  char hour[16];
  clock_utc::formatIotdaHour(clock_utc::valid() ? clock_utc::now() : CLOCK_VALID_AFTER, hour,
                             sizeof(hour));
  tls.setCACert(IOTDA_CA_PEM);  // verifies the server certificate chain and host name
  mqtt.begin(IOTDA_HOST, MQTT_PORT, tls);
  mqtt.setOptions(MQTT_KEEPALIVE_S, true, MQTT_TIMEOUT_MS);
  String id = clientId(IOTDA_DEVICE_ID, hour);
  String pwd = password(IOTDA_DEVICE_SECRET, hour);
  if (!mqtt.connect(id.c_str(), IOTDA_DEVICE_ID, pwd.c_str())) {
    char buf[96];
    snprintf(buf, sizeof(buf), "connect failed: lwmqtt=%d return_code=%d (5 = not authorized)",
             (int)mqtt.lastError(), (int)mqtt.returnCode());
    setError(buf);
    return false;
  }
  setError("");
  return true;
}

bool publish(const String &payload) {
  static String topic = messagesUpTopic(IOTDA_DEVICE_ID);
  if (!mqtt.connected() && !connect()) return false;
  bool ok = mqtt.publish(topic, payload, false, 1);
  if (!ok) {
    char buf[96];
    snprintf(buf, sizeof(buf), "publish failed: lwmqtt=%d", (int)mqtt.lastError());
    setError(buf);
  }
  mqtt.loop();
  return ok;
}

const char *lastError() { return error; }

void disconnect() {
  mqtt.disconnect();
  tls.stop();
}

}  // namespace iotda
