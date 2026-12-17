#include <StgsLink.h>

void setup() {
    link24::begin();
    // Cirkit RX: same SPI wiring as TX, but no ultrasonic sensor.
    link24::radio.openReadingPipe(1, link24::address);
    link24::radio.startListening();
    Serial.println(F("# RX ready"));
}

void loop() {
    while (link24::radio.available()) {
        link24::Packet packet;
        link24::radio.read(&packet, sizeof(packet));
        if (packet.magic == link24::magic && packet.echoUs <= 30000)
            link24::report('R', packet, 2); // Only the transmitter knows ACK status.
    }
}
