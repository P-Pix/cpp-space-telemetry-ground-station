#include <StgsLink.h>

// Cirkit TX: HC-SR04 TRIG -> D6, ECHO -> D7; power from 5V.
constexpr uint8_t triggerPin = 6;
constexpr uint8_t echoPin = 7;
uint32_t sequenceNumber = 0;

void setup() {
    pinMode(triggerPin, OUTPUT);
    digitalWrite(triggerPin, LOW);
    pinMode(echoPin, INPUT);
    link24::begin();
    link24::radio.stopListening(link24::address);
    Serial.println(F("# TX ready"));
}

void loop() {
    const uint32_t start = millis();
    digitalWrite(triggerPin, HIGH);
    delayMicroseconds(10);
    digitalWrite(triggerPin, LOW);
    // A missing echo returns zero; the PC marks it as a timeout.
    const unsigned long duration = pulseIn(echoPin, HIGH, 30000UL);
    const link24::Packet packet = {link24::magic, sequenceNumber++, start, (uint16_t)duration};
    const bool acknowledged = link24::radio.write(&packet, sizeof(packet));
    link24::report('T', packet, acknowledged ? 1 : 0);
    while (millis() - start < 200UL) delay(1);
}
