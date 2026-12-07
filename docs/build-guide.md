# Build your own Chirp

Chirp is a small hold-to-talk microphone for dictation. The **handheld** has a microphone and two buttons and talks
by radio to a **dongle** in the computer. The computer sees an ordinary USB microphone and keyboard, so it works
with any dictation app that can use them. No drivers.

![Exploded view of the handheld](../cad/v7/renders/v7_04_exploded_labeled.png)

This guide is for the final design: **case version 7** and firmware **1.1.0 or later**. The finished handheld is
36 × 80 × 24.4 mm.

| You need | Where |
|---|---|
| Parts to buy | [below](#1-parts) |
| Files to print | [`cad/v7/stl/`](../cad/v7/stl/) |
| CAD model | [`cad/v7/Chirp_handheld_v7.FCStd`](../cad/v7/Chirp_handheld_v7.FCStd) (FreeCAD) |
| Wiring diagram | [SVG](chirp-wiring-diagram-v7.svg), [PNG](chirp-wiring-diagram-v7.png) |
| Chirp app and firmware | `Chirp-Setup-<version>.exe` in the latest release of this repository |

**Read [Limits](#8-limits) before you build.**

## 1. Parts

Prices are for the parts alone, as bought in November 2026, in US dollars, before shipping and tax.

| Qty | Part | Notes | Price | Bought from |
|---|---|---|---|---|
| 1 | [Adafruit ESP32-S3 Feather, 4 MB flash / 2 MB PSRAM (5477)](https://www.adafruit.com/product/5477) | **This exact board.** The 8 MB Feather looks the same, but the Chirp app expects 4 MB. Not the version with an external antenna connector. | 17.50 | Adafruit |
| 1 | [Adafruit SPH0645LM4H I2S microphone breakout (3421)](https://www.adafruit.com/product/3421) | | 6.95 | DigiKey |
| 1 | [Adafruit LiPo battery, 3.7 V 420 mAh (4236)](https://www.adafruit.com/product/4236) | Wired to match Adafruit boards. If you use another battery, **check its polarity**: a reversed one can destroy the Feather. | 6.95 | DigiKey |
| 1 | [LILYGO T-Dongle-S3](https://lilygo.cc/products/t-dongle-s3), with the screen | Not the "Dual" or external-antenna versions. Needs a USB-A port. | 11.99 (list) | LILYGO or Amazon |
| 2 | Tactile switch, 6 × 6 × 5 mm, 4 legs | 5 mm is the total height including the plunger. | 1.85 (50 pack) | AliExpress |
| 1 | Slide switch SS12D00, 3 pins, 3 mm handle | The 3 mm handle only just clears the wall. | 1.86 (20 pack) | AliExpress |
| 4 | Self-tapping screw, M2 × 10 mm, pan head | | 2.44 (100 pack) | AliExpress |
| a little | Soft self-adhesive foam that **measures 1.0 mm thick** | For four button pads and a ring around the microphone. Measure it: the case is cut for 1.0 mm, whatever the label says. | 3.36 (roll) | AliExpress |
| about 1 m | 30 AWG silicone wire, and heat-shrink | | | |

Parts come to about **$53**, plus filament, wire, shipping and tax.

**Tools:** 3D printer, soldering iron with solder and flux, wire cutters and strippers, small cross-head
screwdriver, multimeter, a little glue, a little tape, and a USB-C cable that carries data.

## 2. Print the case

| File in [`cad/v7/stl/`](../cad/v7/stl/) | How many | Size (mm) | On the bed |
|---|---|---|---|
| `chirp_v7_shell_back.stl` | 1 | 36 × 80 × 14 | back face down |
| `chirp_v7_shell_front.stl` | 1 | 36 × 80 × 12.6 | front face down |
| `chirp_v7_switch_carrier.stl` | 1 | 31.6 × 31 × 5.3 | flat |
| `chirp_v7_cap_print_2.stl` | **2** | 23 × 17.5 × 4 | wide flange down |
| `chirp_v7_dummy_block.stl` | optional | 36 × 80 × 24.4 | a solid stand-in to try in your hand first |

The files are already turned the right way up. 0.4 mm nozzle, 0.2 mm layers, at least 4 perimeters, PLA or PETG.
The design is meant to print without supports.

## 3. Wire it

![Wiring diagram](chirp-wiring-diagram-v7.png)

Solder straight to the pads (no pin headers, there is no height for them) and go by the pin names printed on the
boards.

| From | To |
|---|---|
| Mic 3V | Feather D12 |
| Mic GND | ground wires |
| Mic BCLK | Feather D9 |
| Mic LRCL (LRCLK) | Feather D10 |
| Mic DOUT | Feather D11 |
| Mic SEL | not connected |
| Upper switch (mic end) | one leg to D6, the diagonally opposite leg to the ground wires |
| Lower switch (USB-C end) | one leg to D5, the diagonally opposite leg to the ground wires |
| Slide switch, middle pin | ground wires |
| Slide switch, one outer pin | Feather EN (sliding toward that side turns the handheld **off**) |
| Battery plug | the Feather's battery socket |

The Feather has only one GND pin: twist all the ground wires together and run one wire to it.

Check each tactile switch with a multimeter first: the two legs you use should read open until it is pressed.
Leave enough slack in the wires to open the case again.

## 4. Install the firmware

Do this before the boards go into the case. Download `Chirp-Setup-<version>.exe` from the latest release, run it
(Windows) and press **Install**; Chirp is then in the Start menu. The file is not code-signed, so Windows may warn:
**More info**, then **Run anyway**.

- **Dongle:** plug it in, open the **Firmware** tab and press **Update** next to Dongle. If the app says it found no dongle, hold the dongle's
  button while plugging it in and try again.
- **Handheld:** a new Feather runs Adafruit's own program, which the app does not see. Plug it in by USB, hold
  **BOOT**, press and release **RESET**, let go of **BOOT**, then press **Update** next to Handheld. If it does not
  start afterwards, press **RESET**.

The app checks which board it is talking to and will not put one board's firmware on the other.

**Then pair them.** With both boards plugged in, open the **Pairing** tab and press **Pair**. The app gives them the same random key over USB;
after that they only listen to each other, and everything they say by radio is encrypted. Once is enough.

**If the app cannot do it:** `chirp-firmware.zip` from the same release holds the raw files. With Python and
`pip install esptool==4.14.0`, from inside the unzipped `dongle` or `handheld` folder:

```powershell
python -m esptool --chip esp32s3 -p COM5 write_flash 0x0 bootloader.bin 0x8000 partition-table.bin 0x10000 chirp_dongle.bin
```

Use your own port number, and `chirp_feather.bin` for the handheld. To build from source instead, see
`firmware/chirp-dongle/README.md` and `firmware/chirp-feather/README.md` in the repository.

## 5. Test on the bench

With the dongle in the computer and the wired handheld powered:

| Handheld's red LED | Meaning |
|---|---|
| slow blink | no dongle answering, or not paired |
| short flash every 2 s | linked, idle |
| solid | sending audio |
| fast flicker | a button is held but there is no link |

In Windows, pick **Microphone (Chirp Mic)** as an input, hold the upper button and speak. Fix any wiring problem
now, while everything is still easy to reach.

## 6. Assemble

This order follows the design's plan. Dry-fit as you go: **closing the case is a tight fit.**

1. **Lid.** Stick a ring of foam around the microphone board's sound hole (the face without the metal can). Put the
   board in its pocket, sound hole toward the front opening, and tape it. Looking at the front of the case with the
   USB-C end at the bottom, the pin row is on the left edge, SEL toward the mic end and 3V toward the Feather.
2. **Buttons.** Put both caps into the lid from the inside. They are the same part; turn one 180°.
3. **Back shell.** Fit the slide switch in its cradle on the side wall. Put the battery in its bay and hold it with
   foam tape. Plug the battery into the Feather before seating the board (there is little room by the wall). Set the
   Feather on top: its two holes at the antenna end go on the pegs, USB-C in the end slot.
4. **Switch carrier.** Glue the two tactile switches flat on the carrier, each between its pair of raised blocks so
   it sits under the middle of its button, with the legs pointing toward the ends of the case. Keep the lower
   switch's legs flat over the notch. Put a 3 × 3 mm square of foam in the shallow pocket on top of each of the
   four blocks.
5. Lay the carrier on its ledges in the back shell, **notch toward the USB-C end** (it clears the small white
   connector on the Feather). Run the switch wires down through the two slots.
6. Close the lid and fit the four M2 screws from the back. If it will not close, find the wire that is in the way
   rather than forcing it.

## 7. Use it

- In your dictation app, choose **Microphone (Chirp Mic)** and set its push-to-talk shortcut to **Win + Alt**.
- Hold the **upper** button to talk. The **lower** button is **Enter**.
- The handheld only sends sound **while the upper button is physically held**. That stays true if you set the
  button to "Tap once", which only changes the key presses the computer gets.
- To change the keys, what the dongle's screen shows and how bright it is, or turn its status light off, plug the dongle in and open the
  Chirp app. The settings are saved on the dongle, so they follow it to other computers.
- Charge the handheld through its USB-C port. The dongle's screen shows the battery level.

| Dongle's light | Meaning |
|---|---|
| red | no computer |
| magenta | not paired |
| blue | computer, no handheld |
| cyan | handheld linked |
| green | audio arriving |
| white | a key is held |

## 8. Limits

- The radio link is encrypted and paired, but it can still be jammed, and someone who has one of your boards in
  their hands can read its key. It has not been reviewed by a security specialist. Two Chirp sets in one room
  share the radio channel.
- Range and battery life have not been measured. The handheld's radio is on whenever it is switched on, so expect
  hours rather than days, and switch it off when you are done.
- There is no charging indicator on the dongle.
- The button click can be heard in the recording.
- The dongle uses Espressif's test USB IDs, which is fine for your own use but not for a product you sell.
- The Chirp app is for Windows. The author has used it with one PC.
- Installing firmware with the app on boards straight out of the box has not been tried; the author's boards were
  first flashed with Espressif's tools.

## 9. Changing the design

The case is drawn by [`cad/v7/chirp_handheld_v7.py`](../cad/v7/chirp_handheld_v7.py); every size is a named setting
near the top. Run the file in FreeCAD and call `build()`: it writes the model and print files beside itself. The two board
models in [`cad/reference/`](../cad/reference/) are Adafruit's (MIT licence), used only to check the fit.

The history of how the design got here is in `docs/01-research-and-bom.md` in the repository.
