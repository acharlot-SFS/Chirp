# USB composite test (microphone + keyboard + serial log)

Bench test for the LILYGO T-Dongle-S3. It answers one question: **can the dongle show up in
Windows as a USB microphone and a USB keyboard at the same time?** That is how it has to
appear for Wispr Flow (or any dictation app). There is no radio code in this test.

## What it does

| Part | Behaviour |
|---|---|
| Microphone | USB Audio Class 2, 16 kHz, mono, 16-bit. Streams a steady 440 Hz tone so the PC can record it and check it arrives cleanly. |
| Keyboard | Holding the **BOOT** button holds Right-Shift + F13 (both harmless). Serial commands `k` (Right-Shift + F13 tap) and `m` (Right-Shift alone, the same kind of report as a Ctrl+Win hold) do the same without touching the board. |
| Serial log | A COM port named "Chirp Log". `s` prints status, `r` reboots into the bootloader. Opening it at 1200 baud and closing it also reboots into the bootloader, so re-flashing does not need the BOOT button. |
| LED | red = not connected, blue = connected, green = microphone open, white = key held. |

The audio part uses Espressif's `usb_device_uac` component in its "as part" mode, which lets
this project supply its own TinyUSB configuration and descriptors (`main/tusb_config.h`,
`main/usb_descriptors.c`) so audio, HID and serial share one device.

The USB vendor ID is Espressif's, used for bench testing only. A finished product needs its
own vendor/product ID pair.

## Build and flash

ESP-IDF v5.5.x, target `esp32s3`. From an ESP-IDF PowerShell:

```powershell
idf.py -B C:\esp\b\uct set-target esp32s3
idf.py -B C:\esp\b\uct build
idf.py -B C:\esp\b\uct -p COMx flash
```

A short build directory (`-B`) avoids Windows path-length problems.

To re-flash without touching the board, run `tools/reboot-to-bootloader.ps1 COMx` (the firmware's
"Chirp Log" port). The dongle reappears as an Espressif download-mode device on a new COM port
(COM7 in the first test); flash to that port, and it returns to the firmware by itself. If a
flash ever fails, hold BOOT while plugging the dongle in.

## Checking it from Windows

`tools/check-enumeration.ps1`, `tools/check-audio.py` and `tools/check-keyboard.ps1` run the
checks reported in `docs/01-research-and-bom.md` section 19.
