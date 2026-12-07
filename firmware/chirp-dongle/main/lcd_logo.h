#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define LCD_LOGO_MAX_PIECES   12     // of a logo loaded into the dongle

/*
 * Spinning 3D logo (the Chirp mark, or one loaded into the dongle) on the T-Dongle-S3's 160 x 80 screen. Starts its own low-priority task, so it
 * never delays the radio, the USB audio or the keys. Call once at start-up.
 */
void lcd_logo_start(void);

/*
 * The handheld's battery, drawn as a small icon and number beside the logo. percent is 0 to 100,
 * or -1 when there is no handheld or no reading (the icon is then empty and gray, with "--").
 */
void lcd_logo_set_battery(int percent);

/*
 * Screen settings (the Chirp app changes them): whether the battery is drawn, whether the logo spins (still
 * it faces front), whether the picture is turned upside down, how bright the backlight is (0 = off, to 100), and
 * whether to show the loaded logo instead of the Chirp mark. May be called before lcd_logo_start.
 */
void lcd_logo_set_options(bool show_battery, bool spin, bool flip, int brightness, bool custom_logo);

/*
 * A second logo, in the form described in lcd_logo.c. NULL or length 0 removes it. False if the data is not that.
 */
bool lcd_logo_set_custom(const uint8_t *data, size_t len);
bool lcd_logo_has_custom(void);
