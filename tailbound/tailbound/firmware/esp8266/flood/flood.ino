// flood.ino - ESP8266 as the interference source (Arduino IDE, ESP8266 core).
// Creates the soft-AP "benchnet" that the ESP32 joins, then broadcasts 1 KB UDP packets
// as fast as it can. Change FLOOD_DELAY_MS to sweep the interference level (e.g. 0, 1, 5, 20).

#include <ESP8266WiFi.h>
#include <WiFiUdp.h>

#define FLOOD_DELAY_MS 1

WiFiUDP udp;
uint8_t payload[1024];
uint32_t sent = 0;

void setup() {
  Serial.begin(115200);
  for (size_t i = 0; i < sizeof(payload); i++) payload[i] = (uint8_t)i;
  WiFi.mode(WIFI_AP);
  WiFi.softAP("benchnet", "benchpass123");
  Serial.printf("\nsoft-AP up at %s\n", WiFi.softAPIP().toString().c_str());
}

void loop() {
  if (WiFi.softAPgetStationNum() > 0) {
    udp.beginPacket(IPAddress(192, 168, 4, 255), 4210);   // broadcast on the AP subnet
    udp.write(payload, sizeof(payload));
    udp.endPacket();
    if (++sent % 5000 == 0) Serial.printf("sent %lu packets\n", (unsigned long)sent);
  }
  delay(FLOOD_DELAY_MS);
}
