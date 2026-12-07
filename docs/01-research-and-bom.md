# Chirp: research and parts breakdown (v0.1)

Goal: a palm-sized, battery-powered, 3D-printable handheld dictation mic with one or two buttons. It talks to a Windows PC and works with Wispr Flow or any similar dictation app, so you can dictate away from the desk without a headset.

Prices are US dollars from retailer pages seen in Nov 2026. Shipping and tax are excluded. Anything marked **(est.)** is my estimate and not a looked-up price or spec.

---

## 1. What the dictation app needs

Findings from Wispr Flow's own help pages (read via a fetch; the pages were edited within the last few days, so re-check them in your installed version).

| Need | What Flow does | What it means for Chirp |
|---|---|---|
| **Trigger** | Hold-to-talk ("push to talk") defaults to **Ctrl+Win**. A separate hands-free toggle defaults to **Ctrl+Win+Space**: press once to start, again to stop. | Two buttons map directly onto this: button 1 sends Ctrl+Win while held, button 2 sends Ctrl+Win+Space. |
| **Key rules (Windows)** | A shortcut must include Ctrl/Alt/Shift/Win, or a mouse button. Standalone letters, numbers and punctuation are rejected. Max 3 keys per shortcut. F13–F24 and media keys are not mentioned in the docs. | Don't plan on a bare F13 key. Use modifier combos. |
| **Mouse buttons** | Only middle-click and Mouse 4/5 are accepted, and only from a "recognized mouse with more than three buttons". | A BLE/USB mouse trick is possible but more fragile than a keyboard combo. |
| **Microphone** | You can pick the mic in Flow (Settings → General → Microphone) or use Auto-detect, which follows the Windows default input. | A new USB mic from the dongle will just show up in the list. |
| **Bluetooth mics** | Flow says it recommends built-in or wired/USB mics. Bluetooth devices are "less reliable", and the first words can be dropped because Bluetooth takes time to start. The page is mostly about AirPods. | This weighs against a pure-Bluetooth design (see §2). |

Sources: [shortcuts](https://docs.wisprflow.ai/articles/2612050838-supported-unsupported-keyboard-hotkey-shortcuts), [hands-free](https://docs.wisprflow.ai/articles/6391241694-use-flow-hands-free), [external mics](https://docs.wisprflow.ai/articles/8884408990-connect-and-set-up-external-audio-devices).

---

## 2. Wireless architecture: the real decision

Bluetooth has no standard "wireless microphone" profile that Windows handles well, and the small chips can't do the classic one:

- ESP32-S3 is **BLE only**: no Classic Bluetooth, no LE Audio ([Espressif](https://docs.espressif.com/projects/esp-adf/en/latest/solution-center/bluetooth-audio.html)).
- The nRF52840 is also BLE only, from my own knowledge (not confirmed in these searches).
- Classic headset audio (HFP) needs the **original ESP32**, via its [HFP client API](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/bluetooth/esp_hf_client.html). The search results didn't cover Windows 11 mSBC or I2S routing, so that path is unproven.
- LE Audio on Windows 11 needs 22H2 or newer plus a Bluetooth radio and driver that expose it ([Microsoft](https://support.microsoft.com/en-us/Windows/Hardware/Bluetooth/check-if-a-windows-11-device-supports-bluetooth-low-energy-audio)). Whether a mic works through it was not confirmed.

That leaves three realistic designs:

| | A. 2.4 GHz link + USB dongle | B. BLE direct to PC + companion app | C. Native Bluetooth headset |
|---|---|---|---|
| How it works | Handheld streams audio over ESP-NOW to a thumb-sized dongle. The dongle shows up in Windows as a **USB mic + USB keyboard**. | Handheld sends audio over a custom BLE service and acts as a BLE keyboard. A PC app decodes it and feeds a virtual audio cable. | Handheld pairs as a Bluetooth headset (HFP) and a keyboard. |
| Bluetooth? | No (Wi-Fi-band proprietary link) | Yes (BLE) | Yes (Classic) |
| PC software | None | Background app plus a virtual audio driver | None |
| Extra hardware | Dongle (~$8–14 **(est.)**) | None | None |
| Matches Flow's advice | Yes: looks like a USB mic, no Bluetooth start-up delay | Partly: appears as a virtual mic | Weakest: Bluetooth start-up and narrowband voice audio |
| Risk | Low: every piece has working public examples | Medium: you own the PC app | High: original-ESP32 HFP on Windows is unproven; little room to debug |

**Recommendation: build A first.** It is the most reliable fit for Flow, needs no PC software, and the handheld hardware is the same if you later want B, because the ESP32-S3 also does BLE. It does trade away "Bluetooth", so it needs your OK (see §6).

Evidence the pieces work:
- The ESP32-S3 enumerates as a USB audio device and the **mic direction works well**; the speaker direction is crackly, which we don't need ([atomic14](https://atomic14.substack.com/p/esp32-s3-as-a-usb-audio-device?open=false)).
- ESP-NOW audio between two ESP32-S3 boards is a published project ([Adafruit walkie-talkies](https://learn.adafruit.com/esp-now-walkie-talkies/code-the-walkie-talkies)).
- One forum report of occasional audio skips at 32 kHz over ESP-NOW ([PlatformIO forum](https://community.platformio.org/t/eps-now-audio-streaming/36925)), so plan on a small jitter buffer and compression.
- **Unverified:** I did not find a ready example of one ESP32-S3 acting as a USB mic and USB keyboard at the same time. Standard TinyUSB supports composite devices, but this is the first thing to prove on the bench.

Prior art for an nRF52840 wearable: [Omi](https://docs.omi.me/docs/developer/firmware/Compile_firmware) streams Opus audio over BLE from a XIAO nRF52840 Sense, but to a phone app. No Windows path came out of that search.

---

## 3. Proposed parts for prototype 1

> **Superseded in part by §6.** You ruled out the Sense board (camera not needed) and allowed a larger board and a 4-inch maximum length. This section is kept as the first-pass baseline.

### Handheld

| Part | Why | Price |
|---|---|---|
| **Seeed XIAO ESP32-S3 Sense** | 21 × 17.5 mm board. USB-C, LiPo charger, BLE and ESP-NOW. The expansion board carries a PDM mic, so a first test needs no extra mic part. | $14–21 (Seeed lists $18.90–20.99; its datasheet shows $13.90 ex-VAT; launch price was $13.99) |
| 3.7 V LiPo, ~500 mAh | Adafruit's 500 mAh pack (product 1578, 3.7 V, JST-PH) is $7.95 but now retired. A generic 503035 pack should be cheaper but I didn't find a price. | $4–8 |
| 2 × tactile buttons | Hold-to-talk and hands-free toggle | $0.50–2 **(est.)** |
| Slide power switch | Cuts battery drain | $0.30–1 **(est.)** |
| Foam windscreen, wire, heat-shrink | Pop/wind protection, wiring | $2–3 **(est.)** |
| Filament (PLA or PETG) | Case and button caps | $1–2 **(est.)** |
| **Handheld total** | | **≈ $22–37** |

### Dongle

| Part | Why | Price |
|---|---|---|
| XIAO ESP32-S3 (non-Sense) | Native USB. I did not confirm its current price; if you can only find the Sense, that's $14–21. | $8–14 **(est.)** |

### Prototype total: about **$30–50**

For comparison, the [Philips SpeechMike Premium Air](https://www.cdw.com/product/philips-speechmike-premium-air-smp4000-digital-voice-recorder/8529273) is listed at about $364–497 at CDW. I did not check whether it works with Flow.

### Upgrade path: external mic

The Sense's mic sits inside the stack and may not point at your mouth. If tests show that, move to the plain XIAO ESP32-S3 plus an external mic on short wires, about **$5–9 more**:
- [Adafruit SPH0645LM4H breakout](https://www.adafruit.com/products/3421), $6.95. One seller reports I2S timing quirks on ESP32; I couldn't confirm that.
- Adafruit's [ICS-43434 breakout](https://www.adafruit.com/product/6049) is $8.95 but discontinued there.
- For reference, the Sense's own mic (MSM261D3526H1CPM) is listed at 64 dB(A) SNR and 120 dB SPL overload, which is ample for speech at a few centimetres. Those figures come from a datasheet summary of a sibling part and should be double-checked ([datasheet](https://cdn.shopify.com/s/files/1/0174/1800/files/mic-MSM261D3526H1CPM-ENG.pdf)).

---

## 4. Estimates and risks to check early

- **Audio rate.** 16 kHz, 16-bit mono is 256 kbit/s **(arithmetic)**. That fits ESP-NOW but leaves little margin, so plan ADPCM or Opus-style compression plus a short jitter buffer.
- **Battery life.** Espressif measures a bare ESP32-S3 module at about 8 µA in deep sleep ([Espressif](https://docs.espressif.com/projects/esp-idf/en/v5.3.6/esp32s3/api-guides/current-consumption-measurement-modules.html)). Forum users report about 10–15 µA on the XIAO board, and one thread reports far higher ([forum](https://forum.arduino.cc/t/high-power-consumption-during-deep-sleep-on-seeed-studio-xiao-esp32s3/1325985)). I found **no measured streaming current**. If it's ~100 mA while talking **(assumption)**, a 500 mAh pack gives roughly 5 hours of talk time. Measure it.
- **Handling and click noise.** Buttons near a close-talking mic get recorded. Keep the mic away from the buttons, mount it in a soft (TPU) gasket, and let the dongle mute audio briefly around button events.
- **Pops.** Mic port off-axis from the mouth, plus foam.
- **First words.** The dongle should present an always-open USB mic so there's no start-up delay.
- **Printing.** Snug tolerances vary by printer; buttons and snap clips are the sensitive parts ([example case with INMP441 mount](https://www.printables.com/model/1145922-esp32-enclosure-with-inmp441-mounting-for-wled-set)). Plan a test fit.

---

## 5. Rough envelope for the CAD phase

Targets, not final:

- Hard limit: **4 in (101.6 mm) long**. Aim for about **95 × 38 × 20 mm**, held like a small dictaphone.
- Mic at the top end, buttons on the front under the thumb, USB-C at the bottom.
- Battery: the code 503035 means about 5 × 30 × 35 mm (naming convention; confirm against the pack you buy).
- The Sense stack is reported at about 20 × 18 × 15 mm ([Make](https://makezine.com/products/boards/seeed-xiao-esp32s3-sense)); measure it before modelling.

---

## 6. Board and mic options (after your feedback)

**Decided:** USB dongle is fine (architecture A). No camera board. Larger board is OK. Maximum length 4 in (101.6 mm).

### 6.1 A better chip is not where the quality comes from

| Mic | SNR | Overload | Notes |
|---|---|---|---|
| MSM261D3526H1CPM (on the Sense board) | 64 dB(A) | 120 dB SPL | Datasheet summary of a sibling part; double-check ([datasheet](https://cdn.shopify.com/s/files/1/0174/1800/files/mic-MSM261D3526H1CPM-ENG.pdf)) |
| ICS-43434 (I2S) | 65 dBA | 120 dB SPL | [Datasheet listing](https://invensense.tdk.com/products/ics-43434/); the product page also shows EOL status, and Adafruit lists its breakout as discontinued |
| TDK T5838 (PDM) | 68 dB | 133 dB SPL | Only found as a $32–47 eval board, with lead times up to 54 weeks ([TDK](https://invensense.tdk.com/products/T5838)) |
| Infineon IM69D130 | 69 dB(A) | n/a | Only found as $41–130 eval boards with long lead times ([Farnell](https://ie.farnell.com/infineon/s2gomemsmicim69dtobo1/eval-board-mems-microphone/dp/3014284)) |

The cheap parts are within a dB or so of each other. At 3–5 cm from your mouth the gain comes from **placement and acoustics**: mic at the end of the body pointing at your mouth, sealed to a port with a gasket, foam on top, and soft-mounted away from buttons and your grip. A bigger body lets us do all of that. The top-end chips cost 5–15× more for a few dB you won't hear through a cloud speech model **(my judgement)**.

Two real mic upgrades beyond placement:
- **Dual-mic array** with noise suppression (option C below). It helps most in noisy rooms.
- **Directional (cardioid) electret capsule** plus an ADC/codec. It cuts background noise but adds an analog stage and more design work. Not researched in detail yet.

### 6.2 Handheld board options (all ESP32-S3, so the same firmware)

| | A. XIAO ESP32-S3 (plain) + external mic | **B. Adafruit ESP32-S3 Feather + external mic** | C. Waveshare ESP32-S3-AUDIO-Board |
|---|---|---|---|
| Board price | $8.49–8.99 ([Seeed](https://www.seeedstudio.com/Seeed-Studio-XIAO-ESP32S3-Pre-Soldered-p-6334.html?__vid=A_261105)) | $17.50 ([Adafruit 5323](https://www.adafruit.com/product/5323); that snapshot showed out of stock, and the w.FL-antenna variant [5885](https://www.adafruit.com/product/5885) was in stock) | $15.99–17.99 ([Waveshare](https://www.waveshare.com/product/esp32-s3-audio-board.htm)) |
| Size | 21 × 17.5 mm | About 51 × 23 mm (standard Feather footprint, from memory; confirm) | 58 × 43.7 mm |
| Mic | External I2S breakout | External I2S breakout | **Dual-mic array** (ES7210 ADC plus ES8311 codec); sources disagree on whether the mics are digital, so check the schematic |
| LiPo charging | On board; battery goes to solder pads (from memory; confirm) | On board with **JST-PH plug**; reported fuel gauge, so battery % is possible (confirm per SKU) | On board, MX1.25 connector |
| Notes | Smallest and cheapest. Fiddly to solder. | Easier to wire and swap parts. Large pads. | Has an unneeded speaker amp and camera/LCD connectors. Most firmware work (noise suppression), biggest body. |
| Handheld total (est.) | **$20–34** | **$29–43** | **$24–34** |
| With dongle ($8.50–9) | ≈ $29–43 | ≈ $37–52 | ≈ $33–43 |

Handheld totals include mic ($3–9), LiPo ($4–8), buttons and switch ($1–3), foam and wire ($2–3) and filament ($1–2). The mic and misc figures are my estimates.

### 6.3 Mic breakout choice (for A and B)

- **SPH0645LM4H**, $6.95 at [Adafruit](https://www.adafruit.com/products/3421). The ESP32 samples on the clock edge where this mic changes its data, so the captured word comes out shifted by one bit. The common fix is a register tweak ([Hackaday log](https://hackaday.io/project/162059-street-sense/log/160705-new-i2s-microphone)); the S3 uses different register bits than the original ESP32 ([esp32.com](https://esp32.com/viewtopic.php?p=119229)).
- **ICS-43434**, $8.95 at [Adafruit](https://www.adafruit.com/product/6049) but discontinued; a 3.5 × 2.65 × 0.98 mm part, so tiny mounting.
- **INMP441 modules** are cheap and commonly reported working with a standard I2S setup ([esp32.com thread](https://esp32.com/viewtopic.php?p=121219)), but one seller calls the part "not recommended for new designs". I did not verify its specs here.

I'd start with whichever of ICS-43434 or INMP441 is in stock and has a port that points out of the board edge. SPH0645 is the fallback.

### 6.4 Recommendation

**Option B**, the Feather ESP32-S3 with an external I2S mic on short leads at the top of the body.
- It plugs straight into a JST LiPo and has the easiest wiring while we are still iterating.
- At 95–100 mm long there is room for a larger battery (roughly 1000–1200 mAh; check pack dimensions when buying) and a mic well away from the buttons.
- Option A is the pick if you'd rather save about $9 and a few millimetres. Option C only makes sense if you expect noisy rooms.

## 7. Final parts list: Option B (Feather ESP32-S3)

Prices are US dollars from retailer pages seen Nov 2026, excluding shipping and tax. **(est.)** means my estimate, not a looked-up price.

### 7.1 Handheld

| # | Part | Size (mm) | Price | Notes |
|---|---|---|---|---|
| 1 | [Adafruit ESP32-S3 Feather, 8 MB flash, no PSRAM (5323)](https://www.adafruit.com/product/5323) | 52.3 × 22.7 × 7.2 (from the [5477 listing](https://www.adafruit.com/product/5477); the 5323 should match) | $17.50 | The page snapshot showed it out of stock. The [5477](https://www.adafruit.com/product/5477) (4 MB flash, 2 MB PSRAM) works equally well. Skip the pin headers and solder wires to the pads to save height. |
| 2 | [Adafruit SPH0645LM4H I2S mic breakout (3421)](https://www.adafruit.com/products/3421) | 16.7 × 12.7 × 1.8 | $6.95 | 3.3 V device. Needs a small I2S timing workaround in firmware on the ESP32 (I'll handle it). Backup: ICS-43434 breakout, $8.95 ([6049](https://www.adafruit.com/product/6049)), discontinued. |
| 3 | 3.7 V LiPo, 500 mAh, JST-PH, with protection circuit | about 35 × 30 × 5 (the "503035" size code; confirm on the pack you buy) | ~$8 | Adafruit's [1578](https://adafruit.com/products/1578) was $7.95 but is retired, so buy an equivalent. **Check the JST polarity before plugging in: reversed generic packs can destroy the board.** |
| 4 | 6 mm tactile switch, **1 needed from iteration 3** (buy a pack; the rest are spares) | 6 × 6 × 5 | $2.50–5 | Adafruit [367](https://www.adafruit.com/product/367) or the [slim 1489](https://www.adafruit.com/product/1489). Stock flickered between snapshots. Iterations 1 and 2 used two. |
| 5 | Slide switch (power) | about 9 × 4 × 4 (est.) | ~$1 (est.) | Cuts battery drain completely. The Feather's own sleep current is higher than the bare chip's. |
| 6 | Thin silicone wire, heat-shrink | n/a | ~$3 (est.) | About 10 solder joints. |
| 7 | Soft foam for the mic windscreen and the four button pads (2 mm adhesive-backed sheet) | n/a | ~$2–3 (est.) | One small sheet covers both. Iteration 4 needs four 3 × 3 mm squares of very soft foam. |
| 8 | Filament, about 40 g | n/a | ~$1 (est.) | PETG or PLA |
| 9 | M2 × 10 mm screws, 4 pcs (thread-forming or self-tapping, pan head) | n/a | $0–6 (est.) | **Needed.** The v0.1 design closes with four of these, and two of them also clamp the Feather. |
| | **Handheld subtotal** | | **≈ $42–50** | |

### 7.2 USB dongle

| # | Part | Price | Notes |
|---|---|---|---|
| 10 | [Seeed XIAO ESP32-S3, pre-soldered](https://www.seeedstudio.com/Seeed-Studio-XIAO-ESP32S3-Pre-Soldered-p-6334.html?__vid=A_261105) | $8.49–8.99 | **Superseded by the LILYGO T-Dongle-S3 (§14).** Native USB. Appears to Windows as a mic plus keyboard. |
| 11 | Short USB-C cable (or USB-C to USB-A adapter) | $0–5 (est.) | **No longer needed with the T-Dongle-S3 (§14).** The XIAO has a USB-C socket, not a plug, so it would have hung off the laptop on a cable. |
| | **Dongle subtotal** | **≈ $8.50–14** | |

A plug-in alternative is the LilyGO [T-Dongle-S3](https://www.cnx-software.com/2022/10/24/t-dongle-s3-usb-dongle-esp32-s3-color-display/), a USB-A stick with an ESP32-S3, listed at roughly $12–15. I couldn't confirm that its USB is native to the S3 (which USB audio needs), so treat it as a later option.

### 7.3 Total

| | Price |
|---|---|
| Everything bought new | **≈ $50–64** |
| If you already own wire, foam, screws, and a cable | **≈ $45** |

This is higher than the earlier $37–52 range because I priced the actual parts and packs, not the cheapest guesses. Parts come from at least two stores (Adafruit, Seeed), so shipping is extra.

### 7.4 Case size

**Superseded by the modelled numbers in §9.** The first estimate was about 21 mm thick. The real stack, back to front, is: wall 2, foam 1, battery 5, insulation 1, Feather PCB 1.6, module 2.4, clearance 1, switch carrier 1.2, tactile switch 5, cap flange 1, wall 2 = **23.2 mm**. It is 2 mm thicker than first estimated because the buttons need their own carrier plate above the Feather's module.

| Version | Length | Width | Thickness | Notes |
|---|---|---|---|---|
| **Baseline (500 mAh), as modelled** | **80 mm (3.15 in)** | **36 mm (1.42 in)** | **23.2 mm (0.91 in)**, 24.7 mm over the button caps | About 35–45 g assembled (est.) |
| Large-battery bay | ≈ 88 mm (3.5 in) | ≈ 42 mm (1.65 in) | ≈ 23 mm (0.9 in) | Bay sized for a 60 × 36 × 7 mm pack, such as the 2000 mAh [Adafruit 2011](https://www.adafruit.com/product/2011). I found no price for it. |

Both are under the 4 in (101.6 mm) limit. Layout: mic and its port at the top end of the front face, the two buttons below it under the thumb, USB-C charging slot at the bottom end, slide power switch on the right side near the mic end. A recording-indicator window for the Feather's LED is not modelled yet, because it needs the real board to place it.

Mic placement is the main acoustic job: front face, near the top, sealed with a gasket and foam, soft-mounted away from the buttons.

## 8. Open items

1. ~~Two buttons?~~ **Answered:** iteration 2 uses one big button (§10). Hold is push-to-talk; a quick double-tap is hands-free.
2. **Windows only, and Wispr Flow only?** Or other dictation apps too?
3. **Your printer:** nozzle size and materials (PLA/PETG), which sets wall thickness and tolerances.
4. **Laptop ports:** USB-A or USB-C only? This picks the dongle cable.
5. **Soldering:** the build needs about 10 solder joints.

---

## 9. Iteration 1: two buttons (FreeCAD)

Saved as the first iteration and left unchanged. Iteration 2 (§10) is a separate set of files.

### 9.1 Files

| File | What it is |
|---|---|
| [cad/v1/chirp_handheld_v1.py](../cad/v1/chirp_handheld_v1.py) | Parametric script. Every dimension is a named value at the top. Edit and re-run it in FreeCAD to rebuild. |
| [cad/v1/Chirp_handheld_v1.FCStd](../cad/v1/Chirp_handheld_v1.FCStd) | The model: 5 printable parts plus 5 "ghost" stand-ins for the bought components. |
| [cad/v1/stl/](../cad/v1/stl/) | Print-ready STLs, already in print orientation. |
| [cad/v1/renders/](../cad/v1/renders/) | Assembled, exploded, side cross-section. |

**Bug fixed after the first save:** a view reset I ran had moved both caps to the USB end of the model, away from their switches. The script now builds each cap at its final position, and a built-in check confirms the caps sit over their switches, including after an explode-and-restore. The STL files were regenerated from the fixed script.

### 9.2 What is modelled

Five printed parts: **back shell, front shell, switch carrier, hold-to-talk cap (12 mm, red), hands-free cap (9 mm, blue).**

- **Case:** two-part clamshell split at 12 mm, with a tongue-and-rebate joint (0.2 mm clearance). Outer size 80 × 36 × 23.2 mm, 6 mm corner radius, 2.5 mm fillet on the front and back edges, 2 mm walls.
- **Screws:** four M2 × 10 mm screws go in from the back. Two clamp the Feather through its lower mounting holes; two at the mic end close the case. The Feather's upper holes get locating pins.
- **Buttons:** the tactile switches sit on a flat carrier plate that rests on ledges in the front shell, 1 mm above the Feather's module. Each cap has a flange that the switch plunger holds against the inside of the wall, so it can't fall out. Hold-to-talk is at 40 mm from the USB end, hands-free at 26 mm.
- **Mic:** the breakout sits against the front wall at the top end, held sideways by ribs and stuck down with an adhesive foam ring. A 2.4 mm port goes through the wall, with an 8 mm × 1 mm recess outside for the foam windscreen.
- **Openings:** USB-C slot at the bottom end (13.8 × 7.6 mm). Lever slot for the slide power switch on the right wall.
- **Also modelled:** battery end stops and a cradle for the slide switch.

### 9.3 Checks run

- All parts are single, valid, closed solids.
- **No overlaps** between the component stand-ins and any printed part, between the stand-ins themselves, or between the printed parts. A deliberate test overlap was detected, so the check does work.
- Assembled envelope: **36.0 × 80.0 × 24.7 mm** (1.42 × 3.15 × 0.97 in), including the 1.5 mm the caps stand proud. Well inside the 4 in limit.
- Solid volume of all printed parts is 22.2 cm³, about 28 g at 100% fill. Real prints should use roughly 15–20 g **(est.)**.

### 9.4 Print notes

- Front shell: **face down.** Back shell: **back face down.** Carrier: flat. Caps: flange down.
- 0.4 mm nozzle, 0.2 mm layers, at least 4 perimeters (walls are 2 mm). I expect no supports; the carrier ledges are the only overhang, at 2 mm.
- Parts fit on a 100 mm bed.
- Tolerances to tune after the first print: `LIP_GAP` (joint), `BTN_HOLE_CLR` (cap holes), and the pocket sizes.

### 9.5 Assumptions to check against the real parts

I have not seen the actual board. These came from the Adafruit listings, the Feather's standard layout, or my own knowledge:

1. **Feather mounting holes** at 0.1 in (2.54 mm) in from the PCB corners, 1.5 mm USB-C overhang, 2.4 mm module height. Measure with calipers.
2. **Battery-connector position** on the Feather is unknown. The lower screw posts sit near the USB-C end and could clash with it.
3. **EN pin** on the Feather for the power switch (switch wired from EN to GND). Confirm on the Adafruit pinout page.
4. **Mic port position** on the SPH0645 breakout was assumed to be at the board centre. **That assumption was wrong:** Adafruit's PCB file puts it about 1.5 mm off-centre, and the v4 pocket was shifted to match (see §14).
5. **Slide switch, tactile switch, battery sizes** are typical values. Confirm against the parts you buy.
6. **Screw fit:** M2 thread-forming screws into 1.7 mm holes in PLA or PETG. Test one before relying on it.

### 9.6 Not designed yet

- A case or holder for the **dongle** (currently a bare XIAO on a cable).
- The **recording-indicator window** for the Feather's LED.
- A **grille** over the mic recess, and any grip texture.
- Firmware: I2S capture, ESP-NOW streaming, USB mic + keyboard on the dongle.

---

## 10. Iteration 2: one big button (FreeCAD)

### 10.1 Files

| File | What it is |
|---|---|
| [cad/v2/chirp_handheld_v2.py](../cad/v2/chirp_handheld_v2.py) | Parametric script for iteration 2. Button size and position are `BIG_W`, `BIG_L`, `BIG_R`, `BIG_YC`, `SW_Y`. |
| [cad/v2/Chirp_handheld_v2.FCStd](../cad/v2/Chirp_handheld_v2.FCStd) | The model: 4 printable parts plus 5 stand-ins. |
| [cad/v2/stl/](../cad/v2/stl/) | Print-ready STLs. |
| [cad/v2/renders/](../cad/v2/renders/) | Assembled, exploded, side cross-section. |

### 10.2 What changed from iteration 1

- **One big button** replaces the two small caps: a rounded rectangle, **20 × 36 mm** with 8 mm corners, centred 33 mm from the USB-C end under the thumb. That is about 665 mm² of pressable area, against about 180 mm² for the two caps together.
- **Both switches stay, under the one button.** The flat underside of the button rests on both switch plungers, which moved apart to 22 mm and 44 mm so the whole length is live. Pressing the middle presses both; pressing either end presses the nearer one. **Wire the two switches in parallel to one input** and any press registers. You can also fit just one switch.
- **One button covers both functions.** Wispr Flow starts hands-free when you double-tap push-to-talk within half a second ([Wispr docs](https://docs.wisprflow.ai/articles/6391241694-use-flow-hands-free)). Hold sends Ctrl+Win. A quick double-tap sends it twice, and Flow does the rest. No second key combination is needed.
- The button stands 1.2 mm proud (was 1.5 mm), with a 1 mm rounded top edge.
- The switch carrier is longer (16–50.5 mm) to hold the two switches further apart.
- The front wall has one rounded-rectangle opening, 0.4 mm larger than the button on each side.

Unchanged from iteration 1: the case (80 × 36 × 23.2 mm), screws, mic, USB-C slot, power switch, and parts list. Thickness at the button is 24.4 mm.

### 10.3 Checks run

- All four printed parts are single, valid solids.
- No overlaps between the component stand-ins and any printed part, and none between the printed parts themselves (iteration 1 only checked the first of these).
- The button underside sits exactly on the switch plungers (0.00 mm gap), covers both switches, and is centred midway between them.
- Assembled envelope: **36.0 × 80.0 × 24.4 mm** (1.42 × 3.15 × 0.96 in).
- Button print: flange down, 23 × 39 mm footprint, 4.2 mm tall, about 2.9 cm³ of solid.

### 10.4 Not yet checked

- **Feel.** The switches travel about 0.25 mm, so the big button will feel firm and move very little. If it binds, increase `BIG_HOLE_CLR` (0.4 mm per side now).
- **Thumb dish or texture** on the button is not modelled.
- **Under the carrier:** the carrier now spans more of the Feather. Anything on the real board taller than 3.4 mm above the PCB under it would clash. The module is 2.4 mm; I have not seen the rest of the board.
- Everything in §9.5 and §9.6 still applies.

---

## 11. Iteration 3: one switch and a funnel mic port

### 11.1 Files

| File | What it is |
|---|---|
| [cad/v3/chirp_handheld_v3.py](../cad/v3/chirp_handheld_v3.py) | Parametric script. Funnel size is `FUNNEL_D`, `MIC_PORT_D`, `FUNNEL_THROAT_LEN`; switch position is `SW_Y`. |
| [cad/v3/Chirp_handheld_v3.FCStd](../cad/v3/Chirp_handheld_v3.FCStd) | The model: 4 printable parts plus 5 stand-ins. |
| [cad/v3/stl/](../cad/v3/stl/) | Print-ready STLs. |
| [cad/v3/renders/](../cad/v3/renders/) | Assembled, exploded, cross-section, funnel close-up and funnel profile. |

### 11.2 What changed from iteration 2

**One tactile switch, centred under the big button** (33 mm from the USB-C end, under the middle of the 20 × 36 mm button). In iteration 2 a press near either end only fired the nearer switch, and the middle took about twice the force of the ends. Now the button works like one big plunger, with the edges of the front-wall opening as its pivot, so a press anywhere trips the switch.

Estimated force to trip the switch, from a simple rigid-button model (`press_model()` in the script). It assumes a 0.98 N, 0.25 mm switch, which is the Omron B3F-1000 class ([datasheet](https://engineering.purdue.edu/ece477/Archive/2008/Spring/S08-Grp12/datasheets/B3F-1000.pdf)); I could not confirm that is what Adafruit's 6 mm switch is.

| Press position (mm from USB-C end) | 15 (end) | 21 | 27 | 33 (centre) | 39 | 45 | 51 (end) |
|---|---|---|---|---|---|---|---|
| Force to trip | 0.50 N | 0.59 N | 0.74 N | 0.98 N | 0.74 N | 0.59 N | 0.50 N |

Iteration 2 ranged from about 0.9 N to 2.0 N. The button tilts less than 0.8° at the trip point, well within the opening's clearance, so it should not bind.

- The switch carrier is shorter (22 mm along the length, was 34.5 mm), so less plastic and less of the Feather is covered.
- **Parts list:** one tactile switch instead of two.
- **Firmware:** keep a 30–50 ms release delay. It stops contact bounce from looking like a double-tap, which would start hands-free by mistake.

**Funnel mic opening.** One smooth horn replaces the 2.4 mm port inside an 8 mm recess:

- Mouth **10 mm** across at the front face, throat **2.4 mm** over the mic's sound hole, **1.6 mm** deep with a 0.4 mm straight section at the throat.
- The profile is vertical at the throat and flattens toward the face, meeting it at about **9°**, so there is no hard rim.
- The wall beside the throat stays solid (about 1.2 mm thick at 2 mm from the axis).
- Foam is not modelled. A small disc of open-cell foam (about 6–7 mm) can sit in the upper funnel, held with adhesive.

### 11.3 Checks run

- All four printed parts are single, valid solids.
- No overlaps between the component stand-ins and any printed part, and none between the printed parts.
- Funnel profile probes: throat open, mouth open under the face, face solid outside the mouth, wall beside the throat solid. All pass.
- The button underside sits exactly on the switch plunger (0.00 mm gap) and is centred over it.
- Assembled envelope: **36.0 × 80.0 × 24.4 mm** (1.42 × 3.15 × 0.96 in). Unchanged from iteration 2.

### 11.4 Not yet checked

- **Rattle.** One light spring now holds the big button against the wall. If it rattles when shaken, glue a thin foam strip to the flange's top face at the two ends.
- **Pops and wind noise.** I have not tested how the funnel affects plosives. The foam helps; this needs a real print and a recording.
- **Feel.** The switch travels about 0.25 mm, so the button will feel firm with very little movement.
- Everything in §9.5 and §9.6 still applies.

---

## 12. Iteration 4: soft end supports

> **Correction (found after this iteration was committed):** the switch carrier in this iteration cannot be installed. It is wider than the gap between its ledges, and neither end of the front shell is open. Iteration 5 (§15) fixes this. The rest of this section is unchanged.

### 12.1 Files

| File | What it is |
|---|---|
| [cad/v4/chirp_handheld_v4.py](../cad/v4/chirp_handheld_v4.py) | Parametric script. Pad layout is `PAD_X`, `PAD_DY`, `PAD_SIZE`, `PAD_T`; stop distance is `STOP_GAP`. |
| [cad/v4/Chirp_handheld_v4.FCStd](../cad/v4/Chirp_handheld_v4.FCStd) | The model: 4 printable parts plus 6 stand-ins. |
| [cad/v4/stl/](../cad/v4/stl/) | Print-ready STLs. |
| [cad/v4/renders/](../cad/v4/renders/) | Assembled, exploded, cross-section, carrier close-up. |

### 12.2 What changed from iteration 3

- **Four foam pads** sit on printed pedestals on the switch carrier: two at each end of the button, 6 mm either side of the centre line and 11 mm either side of the switch. Each is a 3 mm square of 2 mm foam in a 4.2 mm pocket, so you can fit up to 4 mm squares.
- **A hard stop** is built into each pedestal: a rim 0.6 mm below the button flange. The button stops 0.35 mm after the switch trips, so a hard squeeze can't crush the switch.
- The switch carrier is longer (17.5 to 48.5 mm) to carry the pedestals.
- Everything else is unchanged: one switch under the middle of the button, the funnel, the case, and the 36 × 80 × 24.4 mm envelope.

### 12.3 A correction to what I said about this option

When I proposed this option I said the pads would add stability while keeping the light, even press. Modelling it shows that was too optimistic:

- **They don't reduce tilt.** At the trip point the button still tilts about 0.8°. That is set by the switch travel and by the wall opening acting as the pivot, and foam pads don't change it.
- **They make the press firmer, not more even.** The ends are still about half the force of the middle.
- **What they do:** seat the button on three zones so it can't rattle, cushion the end of a press, and (with the hard stop) protect the switch.

Estimated trip force by foam stiffness (`press_model_pads()`; switch 0.98 N / 0.25 mm assumed, foam squeezed 0.1 mm at rest):

| Foam stiffness per pad | Ends (15 / 51 mm) | Middle (33 mm) |
|---|---|---|
| No pads (iteration 3) | 0.50 N | 0.98 N |
| 0.10 N/mm (very soft) | 0.58 N | 1.12 N |
| **0.25 N/mm (assumed default)** | **0.72 N** | **1.33 N** |
| 0.50 N/mm | 0.94 N | 1.68 N |
| 1.00 N/mm (firm) | 1.38 N | 2.38 N |

I can't tell you your foam's stiffness. Start with 3 × 3 mm squares of very soft foam. If the press feels too firm, cut the squares smaller or use softer foam.

**Printed TPU pads won't work.** I suggested them earlier, but a solid TPU block is far stiffer than foam. They would need a spring-shaped design.

### 12.4 Checks run

- All four printed parts are single, valid solids.
- No overlaps between the stand-ins and any printed part, and none between the printed parts.
- The button underside sits exactly on the switch plunger (0.00 mm gap). The hard-stop margin is 0.35 mm after the trip.
- The force model gives the iteration 3 numbers exactly when the pad stiffness is set to zero.
- Assembled envelope: 36.0 × 80.0 × 24.4 mm.

### 12.5 Not yet checked

- **Real foam stiffness**, which sets the feel. Test with your own foam.
- **Under the longer carrier:** it now reaches 17.5 mm from the USB-C end. Anything on the Feather taller than 3.4 mm above the board in that range would clash. I assume the tall connectors are within about 16 mm of the USB-C end but have not seen the board.
- Everything in §9.5 and §9.6 still applies.

---

## 13. Iteration 4: STL files and the dummy block

All in [cad/v4/stl/](../cad/v4/stl/). Each was exported fresh from the script and then reloaded to confirm it is a closed, manifold solid.

| File | What it is | Print orientation | Size (mm) |
|---|---|---|---|
| `chirp_v4_shell_back.stl` | Back shell | Back face down | 36 × 80 × 12.0 |
| `chirp_v4_shell_front.stl` | Front shell | Front face down | 36 × 80 × 12.7 |
| `chirp_v4_switch_carrier.stl` | Switch carrier with the four foam pedestals | Flat, pedestals up | 31.6 × 31.0 × 5.6 |
| `chirp_v4_cap_main.stl` | The big button | Flange down | 23 × 39 × 4.2 |
| `chirp_v4_dummy_block.stl` | Dummy block (below) | Back face down | 36 × 80 × 24.4 |

### 13.1 The dummy block

A single solid piece with the same outer shape as the finished case: 36 × 80 mm, 23.2 mm thick, 24.4 mm over the raised button, with the same corner radius, edge fillets and button. Its volume is 64.9 cm³.

It keeps the visible features as shallow blind recesses so it looks and handles like the real thing from outside:

- the big button, raised 1.2 mm with its rounded edge
- the mic funnel
- the USB-C pocket in the bottom end (8 mm deep)
- the power-switch slot on the right side (4 mm deep)
- the four screw wells on the back

It leaves out all interior parts and the seam between the halves, and the 0.4 mm gap around the button (too fine to print reliably). A plain block with no recesses comes from `make_dummy_block(features=False)` in the script.

**Weight:** solid, it would be about 80 g in PLA. Print it at 10–15% infill to land near 25–35 g **(est.)**, closer to the estimated 35–45 g of the finished unit.

The script builds it with `make_dummy_block()` and `export_dummy()`, so it follows any dimension changes. The model file also holds it as a hidden object called `dummy_block`.

---

## 14. Changes from the shopping research

Details and links are in [02-shopping-list.md](02-shopping-list.md). Where this section and §7 disagree, this section wins.

- **Dongle: LILYGO T-Dongle-S3 replaces the XIAO plus cable.** Your laptop has a free USB-A port, so the dongle is a USB-A stick. It has an on-board antenna (no external antenna to fit), no cable, and its own enclosure, so **there is no dongle holder to design**. §9.6's "case or holder for the dongle" is no longer needed.
- **Not yet proven on this board:** USB mic and keyboard at the same time. The chip supports both, and Espressif has examples for each (a [USB audio component](https://components.espressif.com/components/espressif/usb_device_uac/versions/1.1.0/examples/usb_uac) and a TinyUSB composite/HID example), but I found no example that combines them. The first firmware milestone should test the combination, and an ESP-NOW range test between the two boards.
- **Mic: Adafruit SPH0645LM4H (3421), the board you bought.** This reverses an earlier version of this section that swapped it for the ICS-43434. The SPH0645 needs a firmware timing workaround on the ESP32, which I will write. The ICS-43434 (discontinued at Adafruit) is only the fallback if the audio turns out bad. Adafruit's PCB file gives a 16.51 × 12.7 mm outline, and the product page says 16.7 × 12.7 × 1.8, so the pocket fits. **Revision to v4 (2026-11-25):** the same PCB file puts the sound hole (1.0 mm drill) 1.472 mm off the board's centre, toward the mounting-hole edge and away from the pin row. The funnel (2.4 mm throat) was centred on the board, so only about 16% of the hole's area was open to it. I shifted the mic pocket by 1.472 mm (`MIC_XC` in `cad/v4/chirp_handheld_v4.py`) so the hole sits on the funnel axis with 0.69 mm to spare. The funnel itself did not move, so the dummy block is unchanged; only `shell_front` changed, and its STL was re-exported. The mic stand-in in the model is now the real board layout (outline, mounting holes, pin row, sound hole, MEMS package) instead of a box, and the end stop moved to the +X half so the wires from the pin row pass clear. Orientation: front of the case facing you, USB-C end at the bottom, pin row on the left edge. This comes from Adafruit's PCB file, not a board in hand, so confirm the hole position with calipers on arrival. Section view: `cad/v4/renders/v4_08_mic_section.png`.
- **Feather: the 4 MB flash / 2 MB PSRAM version (Adafruit 5477)** replaces the 8 MB version, which is out of stock. Same size, same behaviour.
- **Battery: Adafruit 420 mAh short-cable pack (4236), 35 × 24 × 5.2 mm, $6.95, in stock.** Chosen over the 500 mAh 1578. I checked Adafruit's whole lineup against the case geometry (shopping list §5). The 4236 fits the case as drawn, so **no CAD change is needed**, and it is polarity-matched to Adafruit boards. Its 25 mm lead needs a reach check against the real Feather. Estimated runtime is in the shopping list (§5, battery life).
- **Electronics cost:** about **$52–61** with the SPH0645 (no spare mic), excluding filament, tools and shipping. The dongle is $11.99 at LILYGO and the Feather is $17.50, both before shipping.

---

## 15. Iteration 5: a carrier that can be installed

### 15.1 Why

You asked how the switch carrier gets into its track, and it turned out it can't. I tested it in the v4 model:

- The carrier is 31.6 mm wide. The ledges it rested on were only 29 mm apart, so it jammed about 2 mm before its seat when pushed up from the open side.
- Neither end of the front shell is open. From the USB-C end it hits two screw bosses and the end wall. From the mic end it hits the mic pocket, two screw posts and the end wall.
- The button opening is only 20.8 mm wide.

The ledges were below the carrier, but the carrier had to arrive from below, so they blocked it. The exploded render of v4 hid this because the carrier simply floated into place.

### 15.2 Files

| File | What it is |
|---|---|
| [cad/v5/chirp_handheld_v5.py](../cad/v5/chirp_handheld_v5.py) | Parametric script. New settings: `SPLIT_Z`, `CARR_END_GAP`, `CARR_TOP_GAP`, `STOP_X0`, `LEDGE_IN`, `LEDGE_OUT`. |
| [cad/v5/Chirp_handheld_v5.FCStd](../cad/v5/Chirp_handheld_v5.FCStd) | The model: 4 printable parts, 6 stand-ins and the hidden dummy block. |
| [cad/v5/stl/](../cad/v5/stl/) | Print-ready STLs, including the dummy block. |
| [cad/v5/renders/](../cad/v5/renders/) | Exploded view (plain and labelled) and two section drawings. |

### 15.3 What changed from iteration 4

- **The case is split at 14 mm** (was 12), which is the height of the carrier's underside. The back shell is now 14 mm tall and the front shell is a lid.
- **The ledges moved to the back shell**, which is open at the top. The carrier now drops in from above and rests on them. Each ledge bears on 1.5 mm of the carrier edge (x 14.3 to 15.8) and has a 45° underside so it prints without supports.
- **Stoppers in the lid, one at each corner of the carrier**, so it can't move in any direction once the lid is on:
  - Down: the ledges.
  - Up: a block 0.2 mm above the carrier's top face at each corner, reaching 3.7 mm over the plate.
  - Lengthways: an end face 0.3 mm beyond each end of the carrier, 1 mm thick.
  - Sideways: the lid walls, 0.2 mm clear of each side.
  The stoppers sit at |x| of 12.4 mm or more, clear of the switch posts, the foam pedestals and the button flange.
- **The top case screws sit 2 mm higher** in their wells (`SEAT_TOP` 8.0, was 6.0), so they keep the same 4 mm of thread in the lid posts.
- The parts, the 36 × 80 × 24.4 mm envelope and the dummy block's outer shape are unchanged. The front shell prints 12.6 mm tall because its two lower screw bosses still reach down to the Feather.
- Everything from the v4 revision (mic pocket shifted so the SPH0645 sound hole sits on the funnel axis) is carried over.

### 15.4 New assembly order

This is my plan from the geometry. I have not built it.

1. Lid: tape the mic board into its pocket (pin row on the left edge, see §14), and put the big button in from the inside.
2. Back shell: slide switch into its cradle, then the battery, then the Feather.
3. Lay the switch carrier, with its switch and foam pads, on the ledges.
4. Solder the wires: the switch leads down through the carrier slots, the six mic wires, the slide switch and the battery plug. Leave enough slack in the mic wires to open the case.
5. Close the lid over the back shell and fit the four M2 screws from the back.

### 15.5 Checks run

- All four printed parts are single, valid solids. No overlaps between the stand-ins and any printed part, and none between the printed parts.
- **New carrier checks** (`check_carrier()`, which moves copies of the real parts and tests for overlap):
  - The carrier drops straight down onto the ledges with only the back shell present.
  - The lid lowers over the seated carrier and back shell without touching either.
  - Play in each direction: up 0.20 mm, down 0.00 mm, lengthways 0.30 mm each end, sideways 0.20 mm each side.
- The funnel, mic port alignment, button, hard stop and press-force checks give the same numbers as v4.
- All five STLs reload as closed, manifold solids.
- The section drawings (`v5_04_section_cross.png`, `v5_05_section_length.png`) are sliced from the real parts. FreeCAD's live link dropped while I was making them, so I drew them headlessly. The saved model and STLs were written before that and reload correctly.

### 15.6 Not yet checked

- **Printed tolerances.** The 0.2 and 0.3 mm play figures assume your printer holds size. If the carrier is tight, raise `CARR_END_GAP` or `CARR_TOP_GAP` and rebuild.
- **Screw thread.** I assume M2 × 10 mm screws give about 4 mm of thread in the lid posts. Not tested with real screws.
- **Ledge print quality.** The 45° underside should print without supports, but I have not test-printed it.
- **Wire routing and slack** are not modelled.
- **Under the carrier:** anything on the real Feather taller than 3.4 mm above the board in the carrier's range would still clash (§12.5).
- Everything in §9.5 and §9.6 still applies.

---

## 16. Iteration 5.1: two buttons

You asked for two buttons instead of one, with the design kept as close to iteration 5 as possible.

### 16.1 Files

| File | What it is |
|---|---|
| [cad/v5.1/chirp_handheld_v5_1.py](../cad/v5.1/chirp_handheld_v5_1.py) | Parametric script. New settings: `BTN_GAP`, `BTN_R_IN`, `PED_X`, `PED_Y`. |
| [cad/v5.1/Chirp_handheld_v5_1.FCStd](../cad/v5.1/Chirp_handheld_v5_1.FCStd) | The model: 5 printable parts, 6 stand-ins and the hidden dummy block. |
| [cad/v5.1/stl/](../cad/v5.1/stl/) | Print-ready STLs, including the dummy block. |
| [cad/v5.1/renders/](../cad/v5.1/renders/) | Front view beside v5, and exploded view (plain and labelled). |

### 16.2 What changed from iteration 5

- **Two buttons, each 20 x 16 mm**, 4 mm apart, filling the same 20 x 36 mm outline as the one big button. Centres are 23 mm and 43 mm from the USB-C end. Each stands 1.2 mm proud.
- **Lid:** two openings with a 3.2 mm wide bridge between them.
- **Switch carrier:** two switch seats. The four foam pads now sit to the left and right of each switch (x = +/-8.2), two per button. The outline, ledges, stoppers and wire slots are as before, and the slots now fall between the two switches.
- **Buttons:** one part printed twice. Turn the second one 180 degrees.
- **Unchanged:** the back shell (a boolean comparison with the v5 model shows no difference), mic and funnel, screws, USB-C slot, power switch and the 36 x 80 x 24.4 mm envelope.

### 16.3 What to print

| STL | Quantity | If you already printed v5 |
|---|---|---|
| `chirp_v5_1_shell_front.stl` | 1 | Print |
| `chirp_v5_1_switch_carrier.stl` | 1 | Print |
| `chirp_v5_1_cap_print_2.stl` | **2** | Print |
| `chirp_v5_1_shell_back.stl` | 1 | Reuse your v5 back shell |
| `chirp_v5_1_dummy_block.stl` | optional | Worth printing first, to try the two-button layout in your hand |

### 16.4 Parts and wiring

- **One more tactile switch** (2 in total). A 10 or 20 pack already covers it. Foam pads (4) and screws are unchanged.
- **Upper button (mic end): leg to D6**, where the single switch went. **Lower button: leg to D5**, the next pin on the same header (GPIO5, read from Adafruit's board file). The other leg of each switch goes to the GND bus. Which button is which is only a firmware choice.
- **Turn each switch so its legs point toward the ends of the case**, not the sides. The foam pedestals sit close on both sides.
- Wire each switch across two **diagonally opposite** legs. With a multimeter they should read open until the switch is pressed.
- Diagram: [chirp-wiring-diagram-v5.1.svg](chirp-wiring-diagram-v5.1.svg) ([PNG](chirp-wiring-diagram-v5.1.png)). The unsuffixed diagram is the single-button v5.
- Possible functions: push-to-talk (Ctrl+Win) on one and hands-free (Ctrl+Win+Space) on the other, or anything you like with a local speech-to-text app. No firmware is written yet.

### 16.5 Estimated press force

Same simple model and assumptions as §12 (0.98 N, 0.25 mm switch; 0.25 N/mm per foam pad):

| | Ends | Middle | Tilt at trip |
|---|---|---|---|
| v5, one button | 0.72 N | 1.33 N | about 0.8 degrees |
| v5.1, each button | 0.59 N | 1.16 N | about 1.7 degrees |

### 16.6 Checks run

- All five printed parts are single, valid solids. No overlaps between the stand-ins and any printed part, or between printed parts.
- The two caps are identical when one is turned 180 degrees.
- Each real cap was moved as a press would move it: straight down 0.58 mm and tilted 2.1 degrees each way, with no collision with the lid, carrier or other cap. The hard stop engages after 0.6 mm.
- The carrier drop-in, lid closing and play checks give the same results as v5, as do the funnel and mic port checks.
- All STLs reload as closed, manifold solids.

### 16.7 Not yet checked

- **Nothing has been printed.** The 1 mm gap between the two cap flanges and the 0.4 mm clearance around each button depend on your printer.
- **Pressing both at once.** A thumb laid across the middle can touch both buttons, since they stand above the bridge. Try the dummy block. A larger `BTN_GAP` widens the divide and shortens each button.
- **Rocking.** Each button's pads are level with its switch, so they don't resist tilt toward either end. The wall and the switch hold it at rest.
- Everything in §15.6 still applies.

---

## 17. Iterations 6 and 6.1: buttons moved toward the mic

You asked for the button (v6) and the two buttons (v6.1) to sit as far up the case as they can without running into the mic board.

### 17.1 How far they moved

- **6.45 mm**, in both versions. The button outline now spans 21.45 to 57.45 mm from the USB-C end (v5 and v5.1: 15 to 51).
- **What stops them:** the small rib on the lid that stops the mic board sliding down. The button's flange ends **0.5 mm** short of it. The mic board itself is 1.84 mm beyond the flange.
- The face of the top button is now **6.6 mm from the mouth of the mic funnel** (was 13.1 mm).
- **Possible extra, not modelled:** leaving out that rib and relying on tape for the mic board would allow about 1.3 mm more.

### 17.2 Files

| | v6 (one button) | v6.1 (two buttons) |
|---|---|---|
| Script | [chirp_handheld_v6.py](../cad/v6/chirp_handheld_v6.py) | [chirp_handheld_v6_1.py](../cad/v6.1/chirp_handheld_v6_1.py) |
| Model | [Chirp_handheld_v6.FCStd](../cad/v6/Chirp_handheld_v6.FCStd) | [Chirp_handheld_v6_1.FCStd](../cad/v6.1/Chirp_handheld_v6_1.FCStd) |
| STLs | [cad/v6/stl/](../cad/v6/stl/) | [cad/v6.1/stl/](../cad/v6.1/stl/) |
| Renders | [cad/v6/renders/](../cad/v6/renders/) | [cad/v6.1/renders/](../cad/v6.1/renders/) |

[v6_01_front_compare.png](../cad/v6/renders/v6_01_front_compare.png) shows v5, v6, v5.1 and v6.1 side by side. The `*_04_section_mic.png` renders show the gap at the mic.

The position is calculated from the mic's position in the script (`BTN_MIC_CLR` sets the gap), so it follows if the mic pocket changes.

### 17.3 What to print

| Part | v6 | v6.1 |
|---|---|---|
| Back shell | **New** (carrier ledges moved up) | **New**, identical to the v6 one |
| Front shell (lid) | **New** | **New** |
| Switch carrier | Same shape as v5 | Same shape as v5.1 |
| Button(s) | Same shape as v5 | Same shape as v5.1, two |

The carrier and buttons are pure moves of the earlier parts (a boolean comparison shows no difference), so printed ones can be reused. A new dummy block is included for each.

### 17.4 Wiring and parts

Unchanged. v6 uses [the single-button diagram](chirp-wiring-diagram.svg) and v6.1 uses [the two-button one](chirp-wiring-diagram-v5.1.svg).

### 17.5 Side effect: the Feather's battery socket

In v5 and v5.1 the carrier started 17.5 mm from the USB-C end, over the end of the battery socket (11 to 19 mm, from Adafruit's PCB file), which is a possible clash. In v6 and v6.1 the carrier and its ledges start at 23.95 mm, so they no longer overlap it. Whether the battery plug fits between the board edge and the left wall is still unchecked.

### 17.6 Checks run

- All printed parts are single, valid solids. No overlaps between the stand-ins and any printed part, or between printed parts.
- No cap touches the mic board, and moving the top button 0.55 mm further would hit the rib.
- Press motion: no collision with the lid, carrier, or (v6.1) the other cap. The v6 tilt test goes just past the switch trip point, because the long button reaches its hard stop soon after, as in v5.
- The carrier still drops onto the ledges, the lid closes, and the play figures match v5. The funnel and mic port checks also match.
- All STLs reload as closed, manifold solids.

### 17.7 Trade-offs and unchecked

- **Thumb near the mic.** A thumb reaching past the top button could cover the funnel, and click noise may be louder in recordings. Try the dummy block first.
- **Mic wires.** The carrier now ends about 55 mm up, leaving about 6 mm before the mic board for the wires to drop past it. Wire routing is not modelled.
- **Nothing has been printed.** Everything in §15.6 and §16.7 still applies.

---

## 18. The T-Dongle-S3 arrived: first checks (2026-12-04)

### 18.1 Checked on your dongle (read only, nothing flashed)

- **It is alive and its USB is native to the ESP32-S3.** Windows lists it as an Espressif USB-Serial/JTAG device (VID 303A, PID 1001: a serial port, COM5, plus a JTAG interface). That device is the S3's built-in USB controller, so the USB-A plug is wired to the chip's own USB pins. This settles the question left open in §14 and §6.
- **It is running LILYGO's factory firmware.** The serial port prints "Hello T-Dongle-S3" and reports the LCD and LVGL initialised, so it is the version with the screen and the screen works. "Card Mount Failed" only means no microSD card is fitted, which we don't need. Opening the port rebooted the board once (harmless).
- **No audio device appeared in Windows**, as expected: the factory firmware is not a microphone.

### 18.2 From LILYGO's repository

- ESP32-S3 with 16 MB flash and **no PSRAM**. Streaming 16 kHz mono audio needs only a small buffer, so I don't expect that to matter (my judgement).
- Has a USB-OTG (TinyUSB) mode, with LILYGO examples `usb_hid_keyboard`, `usb_hid_mouse` and `usb_mass_storage`. So **the keyboard half is shown working by the vendor on this board**.
- BOOT button is on GPIO 0. After the board runs TinyUSB firmware, re-flashing needs BOOT held while plugging it in.
- Source: [T-Dongle-S3 documentation](https://github.com/Xinyuan-LilyGO/T-Dongle-S3/blob/main/docs/en/t-dongle-s3/REAMDE.MD) and its examples folder.

### 18.3 Still unproven

- **USB microphone and keyboard at the same time.** Espressif's [audio class library](https://docs.espressif.com/projects/esp-iot-solution/en/latest/usb/usb_device/usb_device_uac.html) supports a microphone-only device with a custom sample rate and has an option to leave TinyUSB setup to the application. Its macOS option can make Windows stop recognising the device, so leave that off. Composite devices are supported by `esp_tinyusb`, but I found no example combining audio with HID. Only a test build will settle it. **Settled in §19: it works.**
- **ESP-NOW range and latency** need the Feather as well as the dongle.
- **If the combination fails:** a local speech-to-text app doesn't need a USB microphone at all, since the dongle's serial port can carry the audio and button events.

---

## 19. Dongle bench test: microphone and keyboard together (2026-12-04)

### 19.1 Result

**It works.** With test firmware on your T-Dongle-S3, Windows shows one USB device that is a microphone, a keyboard and a serial port at the same time. Windows used its built-in drivers; I installed nothing on the PC.

| Check | Result |
|---|---|
| Enumeration | One composite device (VID 303A, PID 8000): "Chirp Mic" (USB Audio Class 2), a HID keyboard, and a serial port (COM6). All reported OK. |
| Microphone | "Microphone (Chirp Mic)" appears as a normal input. A 3 s and a 30 s recording both came back as a clean 440 Hz tone: 100% of the energy in the tone, **0 dropouts in 5,952 five-millisecond windows**, level -14.2 dBFS. Windows resampled the 16 kHz stream to 44.1 kHz stereo. |
| Keyboard | Right-Shift + F13 taps and Right-Shift alone were both seen by Windows, and always released. **7 of 7 taps were seen while the mic was recording**, with no effect on the audio. Right-Shift alone is a modifier-only report, the same kind a Ctrl+Win hold needs. |
| Re-flashing | Works without the BOOT button: the firmware reboots into the bootloader when its serial port is opened and closed at 1200 baud, and returns to the firmware after the flash. |

### 19.2 What was run

- Firmware in [firmware/usb-composite-test](../firmware/usb-composite-test/README.md): ESP-IDF v5.5.6, Espressif's `usb_device_uac` component in its "as part" mode (we supply the TinyUSB configuration and descriptors, so audio, keyboard and serial share one device). It generates the 440 Hz tone itself, so no radio or mic board is involved.
- Interface layout: audio control and streaming, HID, then the serial port. That uses 4 of the S3's IN endpoints and 1 OUT.
- Checks are scripts in `firmware/usb-composite-test/tools/`: `check-enumeration.ps1`, `check-audio.py` (needs ffmpeg and numpy) and `check-keyboard.ps1`.

### 19.3 Not covered

- **Real audio.** The tone comes from the dongle. The actual path (Feather mic, ESP-NOW, jitter buffer, USB) is not built yet.
- **ESP-NOW range and latency**, and the Wi-Fi radio running alongside USB audio. Both need the Feather.
- **Ctrl+Win and Ctrl+Win+Space were not sent**, because they would start Wispr Flow. Wispr Flow itself has not been tried with the dongle.
- **Length of test.** Streaming was tested for 30 s at a time, not for hours, so clock drift between dongle and PC is unchecked.
- **The BOOT-button key hold and the status LED colours** were not observed (I can't press or see the board). The keys were tapped from the serial port instead.

Update 2026-12-06: the real audio path, Wispr Flow with the dongle, and the Wi-Fi radio running beside USB audio are now covered in §23. The keys were later changed to Win + Alt and Enter.

### 19.4 State of your dongle, and how to go back

- **It now runs the test firmware.** While it is plugged in, Windows has a "Chirp Mic" input that plays a constant tone, so don't pick it for dictation.
- **The factory firmware is backed up** in full (16 MB, SHA-256 `60FE85C977A23034DDDB7C789073BFCE32480444C254B7E21CE643056FFCB8FC`) at `C:\esp\backup\t-dongle-s3-factory-16MB.bin`. To restore it, put the dongle in download mode (`tools\reboot-to-bootloader.ps1 COMx`, in `firmware\usb-composite-test`), then from an ESP-IDF PowerShell run `python -m esptool --chip esp32s3 -p COMy write_flash 0x0 C:\esp\backup\t-dongle-s3-factory-16MB.bin`, where COMy is the bootloader's port.
- **Tools:** ESP-IDF is in `C:\esp` (outside the repo): about 6 GB on disk, of which 1.15 GB is installer archives that can be deleted. The first estimate of "over 1 GB" was too low.

---

## 20. Iteration 6.2: far-end pegs corrected (2026-12-05)

### 20.1 Why

The two pegs at the mic end of the Feather did not go into the board's holes. Adafruit's PCB file shows two causes:

| | Board holes (Adafruit's file) | v6.1 pegs |
|---|---|---|
| Diameter | 2.2 mm, plain | 2.3 mm: bigger than the hole |
| Position | 9.525 mm left and 9.588 mm right of the board's centre line | 8.89 mm either side (the spacing of the USB-end screw holes) |

Making the pegs half as thick would not have been enough on its own: a peg 0.64 mm off-centre in a 2.2 mm hole must be under 0.94 mm wide to fit, and pegs that thin are fragile. The holes differ by only 0.06 mm side to side, so the board going in mirrored would not matter.

### 20.2 Files

| File | What it is |
|---|---|
| [cad/v6.2/chirp_handheld_v6_2.py](../cad/v6.2/chirp_handheld_v6_2.py) | Parametric script. New settings: `HOLE_FAR_X`, `HOLE_FAR_D`, `PEG_D`, `PEG_TIP_D`, `PEG_TIP_H`. |
| [cad/v6.2/Chirp_handheld_v6_2.FCStd](../cad/v6.2/Chirp_handheld_v6_2.FCStd) | The model. |
| [cad/v6.2/stl/](../cad/v6.2/stl/) | STLs. Only the back shell differs from v6.1. |
| [cad/v6.2/renders/v6_2_01_peg_fit.png](../cad/v6.2/renders/v6_2_01_peg_fit.png) | The v6.1 and v6.2 pegs against the real holes, sliced from the models. |

### 20.3 What changed from v6.1

- **The pegs are 1.6 mm** (was 2.3 mm), at x = -9.525 and +9.588 mm, with a tapered tip (1.6 mm to 1.0 mm over 0.4 mm). That leaves 0.3 mm of slack all round for printer error. Two pegs must line up at once, so some slack matters.
- **The stand-in Feather in the model now has the real far-end holes**, so the fit check tests the true fit.
- **Nothing else changed.** The lid, switch carrier and buttons are identical to v6.1 (boolean comparison: no difference), so **only the back shell needs reprinting**.

### 20.4 Checks run

- The back shell is a single valid solid and all five STLs reload as closed, manifold solids. No overlaps between the stand-ins and any printed part, or between printed parts.
- The v6.1 pegs against the real holes put 5.3 mm3 of peg inside the board (the bug). The v6.2 pegs put none: each sits 0.30 mm clear all round.
- The stand-in board drops straight down onto the pegs and the posts without touching anything.
- The carrier, lid-closing, funnel and mic checks give the same results as v6.1.

### 20.5 Considered and left out for now

- **Holding the board at the USB-C end.** Two mock-ups: snap clips on the board's long edges, and two small fixed hooks beside the connector that the board slides under. Neither is built; the USB end still just rests on its posts until the screws go in.
- **More button travel.** The caps rest on the switch plunger (0.25 mm to the click, hard stop at 0.6 mm), so they move very little. The idea was to sink each switch 0.6 mm into a pocket in the carrier, giving about 0.85 mm to the click, with the hard stop lowered to 0.95 mm and softer foam. Deferred until the switches are in hand, because the stop depends on how far the real plunger can travel.

### 20.6 Not checked

- **A real print.** The 0.3 mm of slack assumes your printer holds size.
- **The hole data is from Adafruit's file, not measured on your board.** A quick caliper check of the two far holes (2.2 mm wide, about 19.1 mm apart) would confirm it.

---

## 21. Iteration 7: notch, shorter buttons, no switch posts, a printable mic cone (2026-12-05)

Built from v6.2. Four changes, all agreed in chat with mock-ups before building (the cone was specified in words and built straight from that).

### 21.1 Why

- **The carrier would not sit flat.** The small white connector halfway along the Feather is the STEMMA QT port. It is 4.3 mm tall, so its top (z 14.9) is 0.9 mm above the underside of the carrier (z 14.0). I placed Adafruit's own 3D model of the board (product 5323, from their public CAD parts repository) in the v6.2 case: this port is the only part of the board that touches any printed part (5.7 mm3 into the carrier). The v6.2 pegs also fit the real board's holes with no overlap.
- **The mic horn could not print face down without supports.** Its wall meets the face at 81 degrees from the vertical, which is nearly a flat ceiling over the hole when the lid sits face down on the bed.

### 21.2 What the real board looks like (Adafruit's model)

| Part | Real size and place | The old stand-in |
|---|---|---|
| STEMMA QT port | 6.0 wide, 2.9 long, 4.3 tall, 25.0 to 27.9 mm from the USB-C end of the case | missing |
| LiPo plug socket | 7.6 x 7.9, 4.8 tall, next to the left wall | missing |
| Board's own two buttons | 3.2 x 4.5, 2.5 tall | missing |
| Module shield / antenna end | 2.55 mm / 0.8 mm above the board | 2.4 mm block |
| USB-C | 3.22 tall, sticks out 1.08 mm past the board edge | 3.3 tall, 1.5 mm |

The stand-in in the model is now built from these numbers. The stack heights were not changed (the PCB is 1.57 mm in the real model and 1.6 mm in the script).

### 21.3 Files

| File | What it is |
|---|---|
| [cad/v7/chirp_handheld_v7.py](../cad/v7/chirp_handheld_v7.py) | Parametric script. New settings: `BTN_L`, `NOTCH_X`, `NOTCH_CLR`, `FUNNEL_D`, `FUNNEL_THROAT_LEN`, `FUNNEL_MAX_DEG`, and the real part sizes (`PORT_*`, `SOCK_*`, `USBC_*`, `SHIELD_*`, `SLAB_*`, `TACT_*`). New checks: `check_notch`, a rewritten `check_funnel`. |
| [cad/v7/Chirp_handheld_v7.FCStd](../cad/v7/Chirp_handheld_v7.FCStd) | The model. |
| [cad/v7/stl/](../cad/v7/stl/) | STLs: back shell (same as v6.2), front shell, switch carrier, cap (print two), dummy block. |
| [cad/v7/renders/v7_01_carrier_with_real_board.png](../cad/v7/renders/v7_01_carrier_with_real_board.png) | The carrier with its notch over the real board: port in the notch, switches without posts. |
| [cad/v7/renders/v7_02_funnel_profile.png](../cad/v7/renders/v7_02_funnel_profile.png) | The v6.2 horn and the v7 cone as the lid sits on the bed. |
| [chirp-wiring-diagram-v7.svg](chirp-wiring-diagram-v7.svg) ([PNG](chirp-wiring-diagram-v7.png)) | Wiring diagram for v7. The connections are the same as [v5.1](chirp-wiring-diagram-v5.1.svg); only the labels and two notes changed (the dongle is now bench-tested, glued switches, mic pin names). |

### 21.4 What changed from v6.2

| | v6.2 | v7 |
|---|---|---|
| Button length | 16 mm (pair 36 mm) | **14.5 mm** (pair 33 mm), width 20 mm and the 4 mm gap unchanged. Both buttons are still identical (print the cap twice). |
| Lower / upper switch, Y | 29.45 / 49.45 | **31.70 / 50.20** (lower +2.25 mm, upper +0.75 mm) |
| Carrier | solid plate, 4 small posts round each switch | **6.9 wide x 4.35 deep notch** at the USB-C end, **no small posts** (the switches are glued). Same length and place, so the back shell is untouched. |
| Foam pedestals | 4 | unchanged (4, same size, same place relative to each switch) |
| Mic opening | 10 mm horn (quarter ellipse) | **straight cone: 2.4 mm throat (0.2 mm bore), 5.4 mm mouth**, 1.8 mm deep |

Why 14.5 mm: the lower switch body must start past the notch end (28.3 mm) so all of it sits on plate. With 15 mm buttons 0.35 mm of the body would still hang over the notch; about 14.8 mm is the absolute limit; 14.5 mm leaves 0.4 mm of plate beyond the notch edge. Shortening both buttons equally moves the lower switch by 1.5 mm for every millimetre taken off, because the upper end of the upper button cannot move (the mic-end stop).

The notch is 0.4 mm clear of the port at its end and 0.49 / 0.41 mm at the sides. The port's top (14.9) is about 0.3 mm below the plate's top face, so a switch leg lying flat over the notch edge stays clear of it.

The cone: no wall is steeper than 40 degrees from the vertical (39.8 in the model), which prints without supports. 45 degrees is the usual limit, which would allow a 6.0 mm mouth. The exported STL shows a worst facet of 41.2 degrees: that is faceting, not the real wall.

### 21.5 Checks run

- All five parts are single valid solids and all five STLs reload as closed, manifold solids. The saved file reopens with the same volumes. No overlaps between the (new, real-shape) stand-ins and any printed part, or between printed parts.
- Back shell: identical to v6.2 (boolean comparison: 0.00 mm3 either way). Lid, carrier and caps changed.
- Notch: port and carrier do not touch (0.40 mm apart); 100.0% of each switch body's footprint is on plate; no post material left above the plate; the four foam pedestals are present.
- The carrier install, lid-closing and play checks, the press-motion checks (each cap, straight and tilted, hard stop after 0.6 mm), the cap-identical-when-turned check, the mic clearance and the peg checks all pass as before.
- Cone: hole only widens toward the face, 39.8 degrees at its steepest.

### 21.6 Not checked

- **A real print**, of the cone in particular. Worth trying the lid face down with no supports before printing the rest.
- **Placement without posts.** Nothing locates each switch on the plate; its plunger should sit under the middle of its button, and a millimetre of error should be fine. An engraved 0.2 mm outline is possible if wanted.
- **Switch legs at the notch.** Wiring notes say the legs point toward the ends of the case, so the lower switch's two lower legs end up over the notch edge. Keep them flat or trim them rather than bending them down toward the port. Not tried with a real switch.
- **The upper switch is now 0.75 mm nearer the antenna end** of the module (its body overlaps the antenna end by 3.1 mm, was 2.35 mm). No range test has been done either way.
- **Sound with the smaller cone.** The mic's sound hole and the 2.4 mm throat are unchanged; the mouth is about half as wide, so pickup from the side may drop slightly. Not measured.
- **The battery plug.** It opens toward the left wall with 4.6 mm between the board edge and the wall. Whether a plug and its wire fit there is still unchecked.

### 21.7 Detailed models of the Feather and the mic board, and the mic hole (added later the same day)

The v7 file now contains Adafruit's own 3D models of both boards (`ref_feather_*` and `ref_mic_*` objects), in place of the box stand-ins, which stay in the file hidden. The two STEP files are in [cad/reference/](../cad/reference/) with their source and licence (MIT). The script loads them when they are there, and `check_reference_models()` tests them against every printed part.

- **The mic model is the ICS-43434 version of the breakout (product 6049).** Adafruit publishes no 3D model for the SPH0645 version (product 3421) that this project uses. Comparing the Eagle board files of the two: same 16.51 x 12.7 mm outline, same two 2.5 mm mounting holes, same six-pin row, same MEMS package footprint and the same 1.025 mm sound hole in the same place. The chip marking and a few resistor and capacitor values differ. The sound hole, mounting holes and pin row are what the case depends on, and they match.
- **The sound hole lines up.** In the placed model its centre is at x = 0.000, y = 69.05, exactly on the funnel axis. Its edge is 0.69 mm inside the 2.4 mm throat all round. The lid's pocket lets the board shift 0.25 mm sideways, so a board sitting hard against one rib still leaves 0.44 mm. A 0.9 mm rod through the hole and out through the cone meets neither the lid nor the board. Picture: [cad/v7/renders/v7_03_mic_hole_alignment.png](../cad/v7/renders/v7_03_mic_hole_alignment.png).
- **No detailed part touches any printed part**: the Feather and the mic board both overlap 0.000 mm3 with the back shell, lid, carrier and caps.
- **The mic board is thicker than the stand-in assumed**: 1.5 mm of PCB plus a 1.03 mm microphone can on the far side, about 2.6 mm in all (the stand-in has 1.8 mm). It fits: the lid's ribs hold the PCB edges and nothing sits under the can. The lid and its pocket were not changed.
- **Not done:** the passive parts on your real mic board are placed as on the 6049 board, not as on the SPH0645 board. They are 0.4 to 0.9 mm tall and sit under the board's pin row side, away from the hole.

### 21.8 Foam is 1.0 mm, not 2.0 mm (added later the same day)

The foam bought is 1.0 mm thick; the model had assumed 2.0 mm. The foam pocket floors in the carrier moved up so the foam top still meets the cap flange with 0.1 mm of preload (the floor and rim moved again, by 0.25 mm, with the cap shave in 21.9):

| | 2.0 mm foam (as first built) | 1.0 mm foam (now) |
|---|---|---|
| Pocket floor | z 18.3 | **z 19.3** |
| Pocket rim (hard stop) | z 19.6 | z 19.6 (unchanged) |
| Pocket depth | 1.3 mm | **0.3 mm** (it only locates the pad now) |
| Foam squeezed at the hard stop | 35% | **70%** |

Only the switch carrier changes (carrier volume 1990 mm3, was 1919 mm3). The button travel is unchanged: click after 0.25 mm, hard stop after 0.6 mm. The assumed stiffness per foam pad went from 0.25 to 0.5 N/mm, because the same foam at half the thickness is about twice as stiff; with it the press force at the centre of a button is about 1.3 N (was 1.2 N), and 0.7 to 0.9 N when pressed toward an end. Both are assumptions, not measurements.

- **At the hard stop the foam is squeezed to 0.3 mm, which will feel firm.** That is the end of the travel, so it should only be felt on a hard press. If it is too firm, the stop can come earlier (a hard stop at 0.45 mm squeezes the foam 55%), but that leaves only 0.2 mm of travel after the click.
- **The extra-travel idea below (a pocket under each cap) cannot work with 1.0 mm foam**: the foam would have to compress by more than its own thickness.

### 21.9 The underside of each cap is 0.25 mm higher (added later the same day)

The whole underside of both caps was shaved by 0.25 mm: the flange is now 0.75 mm thick (was 1.0). The cap's top, its size and the lid are unchanged. The point is a safety gap: the cap no longer rests on the plunger, it hangs **0.25 mm above it**, so a switch or a print that is a little off cannot hold the plunger down at rest.

What moved to keep everything else working:

| | Before | Now |
|---|---|---|
| Cap flange underside | z 20.20 | **z 20.45** |
| Gap between the plunger tip and the cap | 0 | **0.25 mm** |
| Foam pocket floor (1.0 mm foam, 0.1 mm preload) | z 19.30 | **z 19.55** (so the foam still touches the cap) |
| Hard stop (cap travel to the pedestal rim) | 0.60 mm | **0.65 mm** (rim z 19.80) |
| Pocket depth | 0.30 mm | 0.25 mm |
| Pedestal length along the button | 8.0 mm | **5.0 mm** (4.2 mm pocket plus a 0.4 mm wall each end) |
| Cap travel to the click | 0.25 mm | **0.50 mm** (0.25 free, then 0.25 of plunger) |

- **The foam sets the limit.** 1.0 mm foam can only travel about 0.65 mm before it is squeezed to a quarter of its thickness (75% at the stop), so the shave leaves **0.40 mm of plunger travel at the hard stop, 0.15 mm past the click**. A central press clicks comfortably.
- **Why the pedestals got shorter.** A press at the very end of a button tips the cap about the opposite end, and the near end of the pedestal (farther from that pivot than the plunger) hits the rim first. With the 8 mm pedestals the plunger would only drop 0.45 mm there, 0.05 mm short of the click. With 5 mm pedestals it drops 0.51 mm, which just reaches it. That is **no margin**: a press at the very end of a button may or may not click, depending on the switch.
- **If more margin is wanted, use two layers of the 1.0 mm foam** (2.0 mm). The foam could then travel 0.9 mm, the stop could move to about 0.9 mm and the pocket floor down 1.0 mm. I have not built that version.
- Press force at the centre of a button is now about 1.6 N (0.8 to 1.0 N pressed toward an end), because the foam is compressed 0.25 mm more before the click. Foam stiffness is assumed, not measured.
- Only the caps and the switch carrier change; reprint both. The lid is unchanged by this.

### 21.10 Considered and left out

- **Button travel.** A mock-up (a 0.5 mm pocket under each cap, over the switch plunger, so the cap no longer rests on it; the click then comes after 0.75 mm of travel instead of 0.25, with the hard stop at 1.05 mm instead of 0.6) was drawn in chat and is waiting for approval. Not built.
- **Thicker lid bosses at the USB-C end.** Those two are 4.0 mm across; the two at the mic end are 5.6 mm and hold a screw better. Adafruit's model shows why they differ: the charge LED and its pads (0.4 to 0.7 mm tall) sit 2.4 to 2.6 mm from each hole, and a resistor 2.8 mm from the left one, so the biggest plain round boss is 4.4 mm. A full 5.6 mm boss is possible with small reliefs cut into its foot; a trial build confirmed 0.37 mm3 of a plain 5.6 mm boss would otherwise sit inside those parts. Not adopted: the 4.0 mm bosses are known to fit, so they stay as they are.

### 21.11 The carrier's pedestals and pocket floors are 0.5 mm lower (added later the same day)

Asked for after the first prints: the four foam pedestals on the carrier sit 0.5 mm lower, with the pocket depth kept at 0.25 mm, so each pocket floor moved down with its pedestal top. One new setting in the script, `PED_DROP = 0.5` (`PAD_PRELOAD` and `STOP_GAP` follow from it). **Only the switch carrier changes**: its STL is 66.0 mm3 lighter (4 pedestals x 6.6 x 5.0 x 0.5), and the lid, caps and back shell match the previous v7 build. Reprint the carrier only.

| | Before | Now |
|---|---|---|
| Pedestal top (hard-stop rim) | z 19.80 | **z 19.30** |
| Pocket floor | z 19.55 | **z 19.05** |
| Pocket depth | 0.25 mm | 0.25 mm |
| 1.0 mm foam top against the cap underside at rest | 0.10 mm of preload | **0.40 mm air gap** |
| Cap travel to the pedestal rim | 0.65 mm | **1.15 mm** |
| Foam squeeze at the rim | 75% | 75% |

What this does, from the model:

- **The foam no longer touches the cap at rest.** It starts pushing back only after 0.40 mm of cap travel, and the click is at 0.50 mm. With no preload the cap is held up only by the switch plunger, so expect a little play or rattle in the caps. The press force (assumed foam stiffness) drops: the centre of a button from about 1.6 N to about 1.1 N, and 0.55 to 1.08 N across the button.
- **An end-of-button press now reaches the click with room to spare**: the plunger drops 0.90 mm at the end, against 0.50 mm needed (it was 0.51, with no margin).
- **The pedestals are no longer the hard stop.** In the model the flange meets the switch body after 0.95 mm of cap travel (plunger fully down; it protrudes 0.7 mm), before it reaches the rim at 1.15 mm. The real plunger's bottom-out is not known, but it is very likely well short of that, so a hard press now goes through the switch instead of stopping on the pedestals, which is what the old 0.65 mm stop avoided. The script prints a NOTE about this on every build.
- Not checked: a real print, the real switch's travel and strength, and the foam stiffness.

---

## 22. Feather bring-up test (2026-12-05)

The electronics arrived and the printed parts are done, so before wiring anything I wrote a throwaway test program for the Feather: [firmware/feather-bringup](../firmware/feather-bringup/) (ESP-IDF 5.5, README inside). It is not the real firmware. It blinks the red LED (D13) once a second, prints each press and release of the two buttons (D6 upper, D5 lower, internal pull-ups, LED flickers fast while one is held), powers the mic from D12, reads it over I2S (D9 BCLK, D10 LRCLK, D11 DOUT) and prints a level bar twice a second, or says what looks wrong. The wiring it tests is [chirp-wiring-diagram-v7.svg](chirp-wiring-diagram-v7.svg).

### 22.1 What was done

- **The Feather is the 5477** (ESP32-S3 QFN56, 4 MB flash, 2 MB PSRAM), so the original diagram label was right. It arrived running a TinyUSB firmware (USB ID 239A:811B); esptool reset it into the ROM bootloader by itself.
- **The factory flash is backed up** (4 MB, SHA-256 `47E19AF3CED92FE39721877262FA7DDF979CE4724D56FB7E7CCF093A617BC840`) at `C:\esp\backup\feather-esp32s3-factory-4MB.bin`. To restore it: `python -m esptool --chip esp32s3 -p COMx write_flash 0x0 C:\esp\backup\feather-esp32s3-factory-4MB.bin`, from an ESP-IDF PowerShell.
- **The test is flashed and runs.** It uses the chip's built-in USB Serial/JTAG (not TinyUSB), and a second flash worked through the USB port alone, with no BOOT button, so the board can be re-flashed through the case's USB slot.
- **A bug found and fixed on the real board:** with FreeRTOS at the default 100 Hz tick, the button loop's 5 ms delay rounded to zero and starved the idle task (watchdog trips every 5 s). `CONFIG_FREERTOS_HZ=1000` fixes it; 34 s of output after the fix has no watchdog errors.
- **With nothing wired**, the mic reports `NO DATA (all zeros)` and flips between 16 and 48 kHz every 3 s, as designed.

### 22.2 Results after wiring (2026-12-06)

With the wiring finished (GND bus, both tactile switches, slide switch, battery plug), checked on the bench:

| Check | Result |
|---|---|
| Red LED | Blinks once a second (you confirmed it by eye). |
| Battery only | Runs with USB unplugged, LED still blinking (you confirmed it). Serial output is simply dropped when no PC is attached; it does not slow the firmware down. |
| Buttons | Both register one press and one release each (D6 upper, D5 lower). Since each switch's other leg goes to the GND bus, the bus is good. |
| Microphone | Works with the standard I2S format: about -68 dBFS in a quiet room, -50 to -35 dBFS (500 ms windows) when speaking at the cone, and one tap close to full scale. The worry that the SPH0645 needs a different bit alignment did not come true. |
| Slide switch | Sliding it cut the board off (USB dropped, the log printed `port lost`); sliding it back restarted it and the start-up banner came back. The middle pin is the common, as wired. |
| Button clicks | Each press and each release shows up in the microphone as a short blip, about -56 dBFS with peaks of 6,000 to 8,000 (18-bit units), roughly as loud as quiet speech. See §23.4. |

Still not checked: how everything fits in the closed case (wire routing, the battery plug in the 4.6 mm channel, the lower switch's legs at the notch).

---

## 23. Radio link: handheld to dongle to PC (2026-12-06)

The last missing piece is written and works on the bench: the Feather's microphone and buttons now reach the PC through the dongle. It is three folders of code:

- [firmware/chirp-feather](../firmware/chirp-feather/README.md): the handheld.
- [firmware/chirp-dongle](../firmware/chirp-dongle/README.md): the dongle. It started as the USB test in §19 and keeps its descriptors.
- [firmware/common](../firmware/common/): the packet format (`chirp_link.h`) and the audio codec (`chirp_adpcm.h`), included by both so the two ends cannot drift apart.

Build and flash steps are in the READMEs.

### 23.1 Result

| Check | Result |
|---|---|
| Finding each other | The dongle broadcasts a hello twice a second; the handheld learns the dongle's address from it and reports `LINK UP`. No address is typed in anywhere. Every idle status packet over a long idle stretch was acknowledged (the handheld's 78 failed sends happened while the dongle was unplugged or being re-flashed). |
| Audio | 50 frames per second with **0 lost and 0 underruns** in every one-second report of the test. Signal strength was -48 to -74 dBm with the boards a short distance apart, and 40 to 60 ms of audio was queued in the dongle. |
| Audio on the PC | A 40 s recording of "Microphone (Chirp Mic)" shows two bursts of your voice (about -30 to -38 dBFS in 500 ms windows) with digital silence between them. It was recorded through Windows, which resampled the 16 kHz stream to 44.1 kHz stereo. The file was sent to you to listen to. |
| Keys | The log shows exactly one DOWN and one UP per press. You report that Wispr Flow starts on the upper button and transcribes. I did not watch it myself. |

### 23.2 How it works

- **Radio:** ESP-NOW on Wi-Fi channel 1 (one constant in `chirp_link.h`; change it if the room is crowded). The handheld sends to the dongle's address (unicast), so the radio acknowledges and retries every packet.
- **Audio:** 16 kHz mono. The mic gives 18-bit samples; the handheld removes the DC offset, adds 6 dB, and compresses with IMA ADPCM at 4 bits per sample. One packet carries 20 ms of audio (8-byte header plus 160 bytes). Each packet carries the codec's starting state, so a lost packet never damages the next one.
- **Dongle:** keeps about 60 ms of audio queued before it starts playing, fills a lost packet with silence so the timing stays right, and skips ahead if more than 300 ms builds up (the two clocks drift a little). The PC always sees an open microphone: your voice while you hold the button, digital silence otherwise.
- **Idle:** the handheld sends a tiny status packet twice a second. A button change goes out at once, and while a button is held its state is repeated every 100 ms, so a lost packet cannot leave a key stuck.
- **Safety:** if the handheld goes silent for half a second while a key is down, the dongle lets the key go.

### 23.3 The keys

| Button | What the PC sees |
|---|---|
| Upper (D6, mic end) | **Win + Alt held** while the button is held, and audio streams. The key-up comes after the audio already queued has played out, so the last word is not cut off. |
| Lower (D5, USB-C end) | **Enter held** while the button is held, like a real key. No audio. |

The choices are the `KEYS_*` lines at the top of `firmware/chirp-dongle/main/main.c`. Changing them means a rebuild and a re-flash of the dongle only. The handheld never needs touching.

There is no separate hands-free button any more. Wispr Flow starts hands-free when its push-to-talk key is double-tapped (§10.2), and the dongle keeps a quick double-tap as two separate presses.

**A lesson from the first try:** with Win and Alt sent together in one USB report, Windows handled Alt before Win, a bare Alt leaked through to the application, and every release popped its menu bar. A real keyboard sends the two keys as separate events. The dongle now does the same: Win goes down first, Alt 20 ms later; on release Alt comes up first, then Win. That fixed it.

### 23.4 Not checked

- **Range.** The boards were a short distance apart on a desk. No walls, no other rooms.
- **Battery life.** The radio is on all the time while the board is awake (Wi-Fi power save is off, so the handheld can hear the dongle). No current was measured, so expect hours, not days, until it is.
- **Pairing and security.** The handheld follows the first Chirp dongle it hears, and nothing is encrypted. Anyone nearby who sends Chirp packets could feed audio to the dongle or press its keys. ESP-NOW has an encrypted mode that is not used yet.
- **How the audio sounds.** The levels and the absence of dropouts are measured; the quality of 4-bit ADPCM for speech recognition is not. The codec's own self-test on the chip reads 30.3 dB signal-to-noise (a healthy codec is above 20 dB), seen later in the handheld's start-up banner.
- **Latency** from voice to PC was not measured.
- **Long sessions.** Streaming ran for seconds at a time, not for minutes or hours.
- **Button clicks.** The click of a button reaches the mic (§22.2). Only the audio after a release is silenced. Muting a short window around each button event is a small change if it turns out to matter.
- **Other PCs and apps.** Everything here is on one Windows 11 PC with Wispr Flow. The dongle uses Espressif's test USB IDs.
- **Flashing quirk.** The dongle's re-flash trick (§19.1) worked only once after each plug-in. Later attempts did nothing, even with no log monitor attached, and its serial port stopped answering until the dongle was unplugged and plugged back in. The cause is not known. Plan on a replug before each re-flash, or hold BOOT while plugging it in.

### 23.5 The dongle's screen (2026-12-06)

The dongle's 160 x 80 screen shows a spinning 3D logo whenever it has power ([firmware/chirp-dongle/main/lcd_logo.c](../firmware/chirp-dongle/main/lcd_logo.c)); which logo it ships with is in §26. The logo is made of flat shapes given some thickness, and is drawn on the chip itself: depth buffer, flat shading, drawn at twice the size and averaged down so the edges are smooth, about 30 frames a second in a low-priority task of its own, so it does not get in the way of the radio, the microphone or the keys. It turns once every 4 s, tilted slightly forward so the top edges show.

The screen driver is LILYGO's own for this board (MIT licence, included in the project), with their pins, colour order and offsets. The picture is turned 180 degrees from LILYGO's default (`LCD_ROTATE_180`) so it stands upright the way you plug the dongle in. You confirmed on the real screen that the colours, orientation and edges look right. Not measured: how much processor time or power the screen adds.

### 23.6 The handheld's battery on the dongle's screen (2026-12-06)

The Feather has a battery fuel gauge on its I2C bus. On your board it is a **MAX17048** (the code also knows the other chip Adafruit has used, the LC709203F, and finds out which one is fitted). The handheld reads it every 5 s and sends the percentage (0 to 100) and the cell voltage in millivolts in its status packets, reusing two fields that status packets did not need. The dongle shows it on its screen as a small battery icon with the percentage under it, on the right of the spinning logo: green above 40%, amber from 15 to 40%, red below, and a gray empty icon with "--" when no handheld is linked. You confirmed on the real screen that it looks right.

- **First reading on the real board:** 53% at 3.86 V, steady over 40 s.
- **A quirk of this board:** the gauge's I2C pull-up resistors (and the STEMMA QT port) are powered from a switched 3.3 V rail that stays off until GPIO7 is driven high. With the rail off, every I2C transfer times out. The firmware switches the rail on only for the 20 ms or so of each reading, so it does not draw power the rest of the time.
- **One bus timeout** showed up in the log during testing. One missed reading is ignored; three in a row show "unknown".
- **Not shown or not checked:** whether the board is charging (the charge light is wired to the charger chip, not to the processor, so it cannot be read), how the percentage behaves over a full discharge, and any low-battery warning on the handheld itself.

---

## 24. Version 1.0.0 (2026-12-06): light, brightness and lost button taps

*Versions were renumbered on 2026-12-07 when releases began. This one was first built as 1.2.0 and is released as 1.0.0 (a pre-release); what §25 and §26 describe was built as 1.3.0 and is released as 1.1.0. Earlier development builds had numbers that no longer mean anything.*

- **New settings** in the Chirp app: the status light can be turned off, and the screen's backlight can be set from off to full.
- **The bug:** with a button set to "Tap once", and also when holding, presses of the upper button went missing, most visibly with it bound to Space.
- **Cause:** the dongle let a push-to-talk release through only after the queued audio had played out. Audio plays out only while a program on the PC is recording, so with nothing listening the queue stayed full, and every idle packet from the handheld (twice a second) pushed the release back by about as long again. A second flaw merged presses that arrived while one was waiting.
- **Fix:** no waiting when nothing is recording or for a "tap" button, each reported press is counted and turned into its own key press, and audio left over from an earlier press is dropped.
- **Checked** with a temporary handheld build that tapped by itself (upper button bound to F13), 6 taps at each of 4 speeds, down to 60 ms presses 80 ms apart. Before: 7 of 24 got through in tap mode. After: 24 of 24 in tap mode, in hold mode, and in hold mode with the microphone open. You then confirmed taps by hand, and the brightness.
- **Unchanged:** the handheld's code. It only sends sound while the upper button is physically held, in either mode.

---

## 25. Version 1.1.0 (2026-12-06): pairing and encryption

**Why:** up to and including 1.0.0 the radio link was open. Anyone in range with an ESP32 could listen to what you dictated, press the dongle's bound keys with a single packet, feed it their own audio (typed into whatever window had focus, then Enter), or pose as a dongle and pull your handheld over to it. Contrary to §23.4, the handheld followed whichever dongle it had heard last, not the first.

**What it does now** (`firmware/common/chirp_secure.h`):

- The Chirp app's **Pair** button writes the same random 128-bit key to both boards over USB. It never goes over the air.
- Every packet is encrypted and authenticated with AES-128-CCM. Each board picks a random session number at start-up and the packet keys are derived from the pairing key and those numbers.
- Recordings are refused: a handheld packet must answer one of the dongle's last 10 hellos and carry a counter higher than the last one. A restarted dongle has a new session, so older recordings do not even decrypt.
- An unpaired board sends and accepts nothing (the dongle's light is magenta). There is no unencrypted fallback.
- ESP-NOW's own encryption is not used: it does not cover the broadcast hello.

**Checked** on the real boards with a temporary handheld build that attacked its own link (buttons bound to F13 and F14):

| Attempt | Keys pressed | Refused |
|---|---|---|
| Unencrypted "Enter" (the old protocol), 5 packets | 0 | 5 |
| "Enter" made with the wrong key, 5 | 0 | 5 |
| A genuine idle packet altered to say "Enter", 5 | 0 | 5 |
| A genuine "Enter" press | 1 | 0 |
| That press replayed at once, 20 | 0 | 20 |
| Replayed 8 s later, 20 | 0 | 20 |
| Replayed after restarting the dongle, 20 | 0 | 20 |
| A forged dongle hello offered to the handheld | refused by the handheld | |

Normal use through the encryption: 24 of 24 taps, 10 s of speech arrived as 502 frames with none lost, nothing genuine was refused over 30 idle seconds, the pairing survived a firmware update of both boards, and with a deliberately mismatched key nothing connected.

**Not covered:** jamming; someone who has a board in their hands (the key sits unprotected in flash, and USB can set a new one); other programs on your own PC; review by a security specialist.

---

## 26. Version 1.1.0, continued (2026-12-06): installer, new look, the dongle's logo

- **Installer.** The release offers `Chirp-Setup-<version>.exe`, which installs for the current user (Start menu, Settings > Apps), updates and uninstalls, modelled on Nova Voice's setup (`app/installer.py`). Checked by installing, reinstalling and removing it in a sandbox, then installing it for real.
- **Look.** Three tabs, status lamps on a dark band, the icon's amber, light or dark following Windows (`app/style.py`).
- **Icon.** A sister of Nova Voice's mark: a ring holding a beak open mid-chirp, whose halves are also the two buttons (`app/chirp.svg`). Tk's own icon loading scaled a small image up, so the app now hands Windows the exact sizes.
- **Dongle screen.** The Chirp mark in 3D (`tools/make_logo.py`). A second logo can be loaded into a dongle's flash with `@logo`; the app then offers a choice. Firmware updates keep it.
- **Not checked:** the app on a second PC, or its install of firmware onto boards straight out of the box.
