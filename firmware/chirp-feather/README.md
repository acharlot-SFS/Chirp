# Chirp handheld firmware (Adafruit ESP32-S3 Feather)

Reads the SPH0645 microphone and the two buttons, compresses the audio and sends it to the
dongle over ESP-NOW. The dongle (`../chirp-dongle`) turns it into a USB microphone and keys.
The packet format and how the two ends find each other are in `../common/chirp_link.h`. The handheld only talks to
the dongle it is paired with, and everything it sends is encrypted (`../common/chirp_secure.h`). The Chirp app
pairs them over USB (`@info` and `@pair <32 hex digits>` on this port).

| Control | Behaviour |
|---|---|
| Upper button (D6, mic end) | Hold = push-to-talk. Audio is sent while it is held. The dongle turns it into Win + Alt held. |
| Lower button (D5, USB-C end) | Acts as the Enter key (no audio). |
| Red LED (D13) | slow blink: no dongle answering. Short flash every 2 s: linked, idle. Solid: linked and sending. Fast flicker: a button is held but there is no link. |
| Slide switch | No code. It pulls EN to GND, which stops the board. |
| Battery | Read from the board's fuel gauge every 5 s (a MAX17048 on this board; the code also knows the LC709203F) and sent to the dongle in its status packets, which show it on the dongle's screen. The gauge's I2C pull-up resistors are powered from a switched 3.3 V rail that stays off until GPIO7 is driven high, so the firmware switches that rail on only for the moment of each reading. |

Audio: 16 kHz mono, 18-bit samples from the mic, DC offset removed, +6 dB (`MIC_GAIN_SHIFT`),
IMA ADPCM at 4 bits per sample, one packet per 20 ms (168 bytes). The handheld also sends a tiny
status packet twice a second while idle so the dongle knows it is there. A button change goes out
at once, and while a button is held its state is repeated every 100 ms, so a lost packet cannot
leave a key stuck. The dongle decides which keys the buttons become.

## Build and flash

ESP-IDF v5.5.x, target `esp32s3`, from an ESP-IDF PowerShell. The Feather's USB-C port is the chip's
built-in USB Serial/JTAG, so no BOOT button is needed, even through the case's USB slot:

```powershell
idf.py -B C:\esp\b\fcf set-target esp32s3
idf.py -B C:\esp\b\fcf build
idf.py -B C:\esp\b\fcf -p COMx flash
```

The log (status line every second while sending, every 5 s idle) is on the same COM port:
`python -u ..\feather-bringup\tools\monitor.py COMx`. Run it with the ESP-IDF Python
(`C:\esp\tools\python_env\idf5.5_py3.12_env\Scripts\python.exe`). The first lines after a reset
include a codec self-test (it should report well above 20 dB).

The factory firmware is backed up at `C:\esp\backup\feather-esp32s3-factory-4MB.bin` (see
`../feather-bringup/README.md` for the restore command).

## Known gaps

- The radio stays on while the board is awake (`WIFI_PS_NONE`), which costs battery life.
- The radio can still be jammed, and someone holding the board can read its key out of the flash or give it a new
  one over USB.
- The mechanical click of a button is picked up by the mic. Only the audio after a release is silenced.
