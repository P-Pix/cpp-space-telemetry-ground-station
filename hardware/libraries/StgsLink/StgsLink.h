#pragma once
#include <Arduino.h>
#include <SPI.h>
#include <RF24.h>
#include <util/crc16.h>

namespace link24 {
// Both Uno R3 boards: MOSI D11, MISO D12, SCK D13.
// Radio VCC is 3.3V; local 10uF capacitor across VCC/GND. IRQ unused.
static RF24 radio(9, 10); // CE, CSN
static const uint8_t address[6] = "STG01";

// Both endpoints are ATmega328P. All multibyte fields are little-endian.
struct Packet {
    uint16_t magic;
    uint32_t sequence;
    uint32_t uptime;
    uint16_t echoUs;
};
static_assert(sizeof(Packet) == 12, "Unexpected AVR layout");
constexpr uint16_t magic = 0x5301;

inline void begin() {
    Serial.begin(115200);
    while (!radio.begin()) {
        Serial.println(F("# ERROR radio.begin"));
        delay(1500);
    }
    radio.setChannel(76);
    radio.setDataRate(RF24_1MBPS);
    radio.setPALevel(RF24_PA_MIN);
    radio.setAutoAck(true);
    radio.setRetries(5, 5);
    radio.setCRCLength(RF24_CRC_16);
    radio.setPayloadSize(sizeof(Packet));
}

inline void report(char role, const Packet& p, uint8_t ack) {
    char line[48];
    snprintf(line, sizeof(line), "%c,%lu,%lu,%u,%u", role,
             (unsigned long)p.sequence, (unsigned long)p.uptime,
             (unsigned)p.echoUs, (unsigned)ack);
    uint16_t crc = 0xffff;
    for (const char* c = line; *c; ++c)
        crc = _crc_xmodem_update(crc, (uint8_t)*c);
    Serial.print(line);
    Serial.print(',');
    Serial.println(crc);
}
}
