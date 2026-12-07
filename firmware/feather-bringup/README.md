# Feather bring-up test

A throwaway test program for the Adafruit ESP32-S3 Feather in the Chirp handheld. It checks the
wiring one part at a time before the case is closed. It is **not** the real firmware: there is no
radio, no audio streaming and no keyboard in it.

## What it checks

| Part | How you see it |
|---|---|
| The board runs code | The red LED (D13) blinks once a second. |
| Battery power | Unplug USB. If the LED keeps blinking, the board is running from the battery. |
| Upper button (D6, mic end) | `UPPER button ... PRESSED` and `released` lines. While a button is held the LED flickers fast, which also works on battery with no PC. |
| Lower button (D5, USB-C end) | The same, with `LOWER`. |
| Microphone | A level bar twice a second: `mic: 16 kHz  L  [########........]  rms ...`. Tap or talk at the cone and the bar should jump. |
| Slide power switch | No code. Slide it to OFF and the board should stop (LED and serial output stop). |

If something is wrong the program says what it saw:

- `WARNING: ... reads LOW right at start-up`: that button pin is shorted to GND, or the switch is wired across two legs on the same side.
- `NO DATA (all zeros)`: the mic is not powered, or BCLK, LRCLK or DOUT is not connected.
- `STUCK at ...`: DOUT is shorted, or the mic has no power.
- `right channel`: the mic's SEL pin is tied to 3V (it should be left open).
- If the mic gives no data for 3 s at 16 kHz it tries 48 kHz, in case the mic does not like the slower clock.

## Pins

| Feather label | GPIO | Job |
|---|---|---|
| D13 | 13 | red LED |
| D12 | 12 | mic power (3V) |
| D11 | 11 | mic DOUT (data in) |
| D10 | 10 | mic LRCLK (word select) |
| D9 | 9 | mic BCLK (bit clock) |
| D6 | 6 | upper button, to GND when pressed |
| D5 | 5 | lower button, to GND when pressed |

## Build and flash

ESP-IDF v5.5.x, target `esp32s3`. From an ESP-IDF PowerShell:

```powershell
idf.py -B C:\esp\b\fbu set-target esp32s3
idf.py -B C:\esp\b\fbu build
idf.py -B C:\esp\b\fbu -p COMx flash monitor
```

A short build directory (`-B`) avoids Windows path-length problems. Exit the monitor with Ctrl+].

The program uses the chip's built-in USB Serial/JTAG port (not TinyUSB), so `esptool` can reset
the board into its bootloader by itself and re-flashing works through the case's USB slot. If a
flash ever fails, hold BOOT, tap RESET, release BOOT, and try again.

The board's factory firmware is overwritten. Back it up first if you want to keep it
(`python -m esptool --chip esp32s3 -p COMx read_flash 0 0x800000 feather-factory.bin`).
