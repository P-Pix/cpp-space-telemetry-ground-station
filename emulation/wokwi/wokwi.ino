#include "Bench.h"

void setup() {
    ground::setup();
    sat::setup();
    Serial.flush();
}

void loop() {
    sat::loop();
    ground::loop();
    Serial.flush(); // Finish both reports before timing the next pulse.
}
