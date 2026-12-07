# Chirp dongle firmware (LILYGO T-Dongle-S3)

Receives the handheld's audio and button state over ESP-NOW and shows up on the PC as a USB
microphone, a USB keyboard and a serial log port. It grew out of `../usb-composite-test`, which
proved that one device can be a microphone and a keyboard at the same time.

| Part | Behaviour |
|---|---|
| Radio | Broadcasts a HELLO packet twice a second so its handheld can find it, then receives audio and button state. Everything on the air is encrypted with the pairing key; packets that were not made with it, were altered, or are recordings are ignored. Packet format: `../common/chirp_link.h`, envelope: `../common/chirp_secure.h`. |
| Microphone | USB Audio Class 2, 16 kHz mono 16-bit. Always open: the handheld's audio while there is some, digital silence otherwise. About 60 ms of audio is queued before playing, to smooth out the radio. |
| Keyboard | Each button sends the keys saved in the settings. Out of the box: upper button (push-to-talk) held = **Win + Alt** held, lower button held = **Enter** held, like a real key. A key goes down at once. Held push-to-talk keys come up only after the queued audio has played (when something on the PC is recording), so the last word is not cut off. Every press counts, however quickly the next one follows. If the handheld goes quiet while a key is down, the key is released. |
| BOOT button | Held = push-to-talk, for testing the PC side without the handheld. |
| Serial port | A COM port named "Chirp Log". One-letter commands: `s` status, `t` test tone on or off, `m` tap the push-to-talk keys, `r` reboot into the bootloader. Line commands used by the Chirp app: `@info`, `@status`, `@get`, `@set upper=0C,00,hold lower=00,28,hold battery=1 spin=1 flip=0 led=1 brightness=100` (any subset), `@defaults`, `@pair <32 hex digits>`, `@logo <hex>` or `@logo none` (a second logo of your own, format in `main/lcd_logo.c`), `@boot`. Answers start with `@`. |
| LED | red: no PC. magenta: not paired. blue: PC, no handheld. cyan: handheld linked. green: audio arriving. white: a key is held. Can be turned off in the Chirp app. |
| Screen | A spinning 3D copy of the Chirp mark (`main/lcd_logo.c`; its pieces come from `tools/make_logo.py`) whenever the dongle has power, at the brightness set in the Chirp app. If a second logo has been loaded with `@logo`, the app offers a choice between them. The pieces are given thickness and drawn on the chip (about 30 frames a second, in its own low-priority task). To change the look, edit the defines at the top of that file (spin speed, tilt, `LCD_ROTATE_180`) or the colours in `build_model`. It also shows the handheld's battery beside the logo, as an icon with the percentage under it (green above 40%, amber from 15 to 40%, red below), or a gray empty icon with "--" when no handheld is linked. If the screen fails to start, the dongle still works. |

## Settings

The keys, the screen options (including brightness) and the status light are settings, changed with the Chirp app (`../../app`) and kept in the dongle's
flash (NVS, `main/settings.c`). Re-flashing leaves them alone. The defaults are in `settings_defaults()`.

A combination goes down one key at a time, 20 ms apart: Win first, then Ctrl, Shift, Alt, then the ordinary key,
and comes up in reverse. This matters for Win + Alt: sent together in one report, Windows sees Alt before Win,
and the bare Alt leaks through to the application and pops its menu bar.

## Build and flash

ESP-IDF v5.5.x, target `esp32s3`, from an ESP-IDF PowerShell:

```powershell
idf.py -B C:\esp\b\cdg set-target esp32s3
idf.py -B C:\esp\b\cdg build
```

The Chirp app (`../../app`) does the whole update by itself. By hand: to flash without the BOOT button, put the
dongle in its bootloader from the running firmware, then flash to the new port (the dongle shows up as an Espressif
USB JTAG/serial device, COM5 so far). Check the port's MAC address first
(`python -m esptool -p COM5 --after no_reset read_mac`), because the handheld also shows up as a COM port:

```powershell
.\tools\reboot-to-bootloader.ps1 COM6     # the "Chirp Log" port; a harmless error message from Open() is normal
idf.py -B C:\esp\b\cdg -p COM5 flash
```

This works as often as you like, with no replugging. Before restarting, the firmware hands the USB pins back to the
chip's built-in USB-Serial/JTAG hardware (`reboot_to_bootloader()` in `main/main.c`). Early development firmware, before the first release,
did not, and could only do this about once per plug-in.

If the dongle was put in its bootloader by holding BOOT while plugging it in, it may stay there after flashing.
Unplug and replug it, or run `python -m esptool -p COM5 --after watchdog_reset read_mac`.

The log: `python -u ..\feather-bringup\tools\monitor.py COM6 --dtr` (the dongle's log only talks while a
terminal is "connected", hence `--dtr`). While audio arrives it prints a line every second:
frames per second (50 is full rate), lost frames, underruns, queued milliseconds, signal strength
and the audio level.

`tools/check-audio.py` was written for the old 440 Hz test tone. To record what the PC receives from the
real link: `ffmpeg -f dshow -i "audio=Microphone (Chirp Mic)" -t 30 out.wav`.

## Credits

`main/esp_lcd_st7735.c` and `.h` are LILYGO's driver for the dongle's screen, copied from
[Xinyuan-LilyGO/T-Dongle-S3](https://github.com/Xinyuan-LilyGO/T-Dongle-S3) (MIT licence, see
`main/LICENSE-LILYGO-T-Dongle-S3.txt`). The screen's pins, colour order, offsets and orientation follow
their `examples/lcd` sketch.

## Known gaps

- Test USB IDs (Espressif's vendor ID). A finished product needs its own pair.
- The radio can still be jammed, and someone holding one of your boards can read its key out of the flash or
  give it a new one over USB.
