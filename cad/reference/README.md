# Reference 3D models

Adafruit's own 3D models of the two boards in the case. They are used as accurate stand-ins in
the CAD model (`add_reference_models()` and `check_reference_models()` in the v7 script) and are
not printed.

| File | Board | Source |
|---|---|---|
| `adafruit_5323_feather_esp32_s3.step` | Adafruit ESP32-S3 Feather (product 5323) | [adafruit/Adafruit_CAD_Parts](https://github.com/adafruit/Adafruit_CAD_Parts), folder `5323 Feather ESP32-S3` |
| `adafruit_6049_i2s_mems_mic_breakout.step` | Adafruit I2S MEMS microphone breakout, **ICS-43434 version** (product 6049) | same repository, folder `6049 I2S MEMS Microphone` |

Both were downloaded on 2026-12-05. The repository is MIT licensed; its licence is in
`LICENSE-Adafruit_CAD_Parts.txt`.

## About the microphone model

Adafruit publishes no 3D model for the SPH0645 version of the board (product 3421), which is the
one this project uses. The ICS-43434 board (6049) has the same PCB layout: the same 16.51 x 12.7 mm
outline, the same two 2.5 mm mounting holes, the same 6-pin row, the same MEMS package footprint
and the same 1.025 mm sound hole in the same place (compared against the Eagle board files of
both products). What differs is the chip marking and a few resistor and capacitor values and
positions. The sound hole, the mounting holes and the pin row, which are what the case depends on,
are the same.

The board is 1.5 mm thick with the microphone can another 1.03 mm on the side away from the
sound hole, about 2.6 mm in all, thicker than the 1.8 mm in the product listing.
