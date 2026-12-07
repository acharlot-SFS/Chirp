#pragma once

#include <stdbool.h>

/*
 * The Feather's battery fuel gauge, on the I2C bus (SDA = GPIO3, SCL = GPIO4, the same two pins as the
 * STEMMA QT port). Adafruit has used two different chips on its Feathers, so the code finds out which
 * one this board has: MAX17048 (address 0x36) or LC709203F (address 0x0B).
 */

// Looks for a gauge on the bus. Returns false if neither answers.
bool fuel_gauge_init(void);

// "MAX17048", "LC709203F" or "none".
const char *fuel_gauge_name(void);

// Reads the battery. percent is 0 to 100, millivolts is the cell voltage.
// Returns false if the gauge did not answer or the numbers make no sense (for example, no battery).
bool fuel_gauge_read(int *percent, int *millivolts);
