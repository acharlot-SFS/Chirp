#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/*
 * The settings the Chirp app can change without re-flashing: which keys each button sends, what the
 * screen shows and whether the status light is used. They are kept in the dongle's own flash (NVS), so they travel with the dongle to any PC,
 * and re-flashing the firmware leaves them alone.
 */

#define SETTINGS_UPPER   0      // push-to-talk
#define SETTINGS_LOWER   1

typedef struct {
    uint8_t mods;               // HID modifier bits: 0x01 Ctrl, 0x02 Shift, 0x04 Alt, 0x08 Win (0x10.. = right side)
    uint8_t key;                // HID key code (0x28 Enter, 0x2C Space, 0x68 F13 ...), 0 = no key
    uint8_t tap;                // 0 = keys stay down while the button is held, 1 = one tap when it is pressed
} binding_t;

typedef struct {
    binding_t button[2];        // SETTINGS_UPPER, SETTINGS_LOWER
    uint8_t screen_battery;     // show the handheld's battery
    uint8_t screen_spin;        // spin the logo
    uint8_t screen_flip;        // turn the picture upside down
    uint8_t led;                // use the status light (0 = it stays dark)
    uint8_t brightness;         // screen backlight, 0 (off) to 100 percent
    uint8_t logo;               // 0 = the Chirp mark, 1 = the logo loaded into this dongle
    // New settings go here, at the end: a save made by older firmware is shorter, and what it lacks stays default.
} settings_t;

// Current settings. Only the app task changes them.
extern settings_t g_settings;

// Loads the saved settings, or the defaults. NVS must already be initialised.
void settings_load(void);

// Saves g_settings. Returns false if the flash write failed.
bool settings_save(void);

void settings_defaults(settings_t *s);

// Applies "name=value" words (as in "upper=0C,00,hold spin=0") to *s. Returns NULL, or what was wrong
// (then *s is unchanged).
const char *settings_apply_words(settings_t *s, char *words);

// Writes the settings as the same words settings_apply_words reads. The logo choice is only mentioned when there is
// a second logo to choose, which is how the app knows to offer it.
void settings_format(const settings_t *s, bool has_logo, char *out, size_t len);

// The second logo, stored beside the settings. load returns its length, 0 if there is none; save with len 0 removes it.
size_t settings_logo_load(uint8_t *data, size_t max);
bool settings_logo_save(const uint8_t *data, size_t len);
