# Chirp: electronics shopping list (final)

**To build a Chirp now, use [the build guide](build-guide.md).** This page is the shopping research from before the
final case; the guide has the parts that were actually used.

Compiled 2026-11-24 for the version 4 design, with your decisions applied. Earlier drafts of this list had a XIAO dongle and the ICS-43434 mic. Those are replaced below. Updated later the same day: you bought the SPH0645 mic, so it is now the mic on this list.

A spreadsheet version of this list, with order and arrival tracking, is in [chirp-shopping-tracker.xlsx](chirp-shopping-tracker.xlsx).

## Decisions applied

1. **Dongle: LILYGO T-Dongle-S3.** Your laptop has a free USB-A port. It is a USB-A stick with an antenna on the board, so there is no cable and no external antenna. It replaces the XIAO and the USB-C cable.
2. **Mic: Adafruit SPH0645LM4H (3421), the one you bought.** It has a known I2S timing quirk on the ESP32, which I will handle in firmware. The ICS-43434 is now only the fallback if the audio turns out bad.
3. **Feather: Adafruit's 4 MB flash / 2 MB PSRAM version (5477).** The 8 MB version is out of stock.
4. **Battery: Adafruit 420 mAh short-cable pack (4236).** I checked Adafruit's whole lineup against the case (§5). It fits the case as drawn, with no CAD change, and it is polarity-matched to Adafruit boards. It gives up about 16% of the 500 mAh pack's capacity.

## How reliable these links are

- **"Seen" means I loaded the store page myself on 2026-11-24.** That covers Adafruit, Seeed and LILYGO.
- **Everything else comes from search results.** Amazon blocks automated browsing, and AliExpress shows a CAPTCHA, which I did not solve. I have no live price or stock for those links. Open each one yourself and check the price, the seller, and the exact variant.
- Third-party listings often differ from their titles. The "check" notes say what to look at.

---

## 1. The list

| # | Part | Qty | Best source | Also on Amazon / AliExpress | Check |
|---|---|---|---|---|---|
| 1 | **Adafruit ESP32-S3 Feather**, 4 MB flash / 2 MB PSRAM | 1 | [Adafruit 5477](https://www.adafruit.com/product/5477): $17.50, **in stock (seen)** | Amazon: [listing](https://www.amazon.com/clp/B0DXTZHCJJ), which you report is gone. AliExpress: **none found** (only clones and different boards). | Buy the plain version. The page also lists a "with w.FL" version with an external antenna connector, so skip that one. |
| 2 | **Adafruit I2S MEMS mic breakout, SPH0645LM4H** (the one you bought) | 1 | [Adafruit 3421](https://www.adafruit.com/product/3421): $6.95 list price. I saw it **out of stock** at Adafruit; you found it elsewhere. | Amazon clone for reference only: [HiLetgo](https://www.amazon.com/HiLetgo-Microphone-Breakout-SPH0645LM4H-Raspberry/dp/B082KRJW62). | 3.3 V only. Adafruit's PCB file gives a 16.51 × 12.7 mm outline (the product page says 16.7 × 12.7 × 1.8), and the pocket is sized for that. **The case now allows for the sound hole sitting about 1.5 mm off the board's centre** (from Adafruit's PCB file). Check that with calipers on arrival, and see §3, item 3 for which way round the board goes. |
| 2a | *Fallback mic: Adafruit ICS-43434* | 0 (not buying) | [Adafruit 6049](https://www.adafruit.com/product/6049): $8.95, in stock when I checked, but **marked discontinued**. | Other sellers: [Micro Center](https://www.microcenter.com/quickview/691530/adafruit-industries-i2s-mems-microphone-breakout-ics-43434), [Core Electronics](https://core-electronics.com.au/adafruit-i2s-mems-microphone-breakout-ics43434.html) | Only if the SPH0645 gives bad audio on the Feather. It is the same family of board and needs no timing workaround. |
| 2b | *Fallback mic: INMP441 module* | 1 | Not Adafruit | Amazon: [AITRIP 5-pack](https://www.amazon.com/AITRIP-Omnidirectional-Microphone-Precision-Interface/dp/B092HWW4RS). AliExpress: [listing](https://www.aliexpress.us/item/3256806910550251.html) | About 14 mm wide against the 13.2 mm pocket, so the case needs a small change. Only if neither the SPH0645 nor the ICS-43434 works out. |
| 3 | **3.7 V LiPo battery, 420 mAh, short cable** | 1 | **[Adafruit 4236](https://www.adafruit.com/product/4236)**: 420 mAh, 35 × 24 × 5.2 mm, 25 mm lead, $6.95, **in stock (seen)**. Alternative: [Adafruit 1578](https://www.adafruit.com/product/1578), 500 mAh, 29 × 36 × 4.75 mm, 10 cm lead, $7.95, in stock (seen). It needs the bay shifted 1 mm. | Generic 503035, not recommended: Amazon [AKZYTUE, PH 2.0](https://www.amazon.com/Battery-Rechargeable-Lithium-Polymer-Connector/dp/B07S84SBV3); AliExpress [listing](https://www.aliexpress.us/item/2251832628547931.html) | Adafruit packs are wired to match Adafruit boards. The 4236 fits as drawn. Its lead is only 25 mm, so check it reaches the Feather's battery socket before you fix anything down (§5). For a generic pack, check red and black against the Feather's markings before connecting. |
| 4 | **6 mm tactile switch**, 6 × 6 × 5 mm | 1, or 2 for v5.1 (buy a pack) | [Adafruit 367](https://www.adafruit.com/product/367), 20-pack | Amazon: [SQXBK 10-pack](https://www.amazon.com/SQXBK-Tactile-Button-Switch-6x6x5mm/dp/B09Y1X9PC3). AliExpress: [100 pcs](https://www.aliexpress.us/item/3256809816127465.html) | **Measure the height.** The case assumes 5.0 mm total, with the plunger. Avoid "silent" versions. |
| 5 | **SS12D00 slide switch**, 3 pin | 1 (buy a pack) | | Amazon: [Chanzon, 20 pcs](https://www.amazon.com/CHANZON-RA12-SLIDE-SWITCH/dp/B09XQQSWC6). AliExpress: [10 pcs](https://www.aliexpress.us/item/2251832827122488.html) | A longer handle (G4 or G5) is easier to reach through the wall (from my knowledge of the part, not the listings). |
| 6 | **30 AWG silicone wire, heat-shrink** | about 1 m | | Amazon: [BOJACK kit, includes both](https://www.amazon.com/clp/B09Y8GWYYD). AliExpress: [wire box](https://www.aliexpress.us/item/3256806168578513.html) | About 10 solder joints. |
| 7 | **LILYGO T-Dongle-S3** | 1 | [LILYGO store](https://lilygo.cc/products/t-dongle-s3): $11.99, **seen**. The US warehouse showed unavailable; the China warehouse ships worldwide. | Amazon: [with LCD](https://www.amazon.com/LILYGO-T-Dongle-S3-ESP32-S3-Development-Display/dp/B0BK9162QY), [without screen](https://www.amazon.com/LILYGO-T-Dongle-S3-ESP32-S3-Development-Board/dp/B0GQMCJSLJ) (some third-party listings are marked unavailable). AliExpress: [listing](https://www.aliexpress.us/item/3256804677879405.html) | Choose the plain **"T-Dongle S3"** version, not "Dual". **Do not buy "Without LCD External Antenna (K194-01)".** The LCD version adds a small status screen. The plain version is simpler. |
| 8 | **M2 × 10 mm self-tapping screws**, pan head | 4 | | Amazon: [uxcell 100 pcs](https://www.amazon.com/clp/B01KXTUCM8). AliExpress: [M2 pan head](https://www.aliexpress.us/item/3256806025782534.html) | Some listings say "flat" head. Check the photo. |
| 9 | **Soft adhesive foam**, 1 mm (v7 is cut for 1.0 mm; v5 to v6.2 assumed 2 mm) | a small sheet | | Amazon: [EVA sheet](https://www.amazon.com/MECCANIXITY-Sheets-Adhesive-6-56ft-Thickness/dp/B09JK7BN7R). AliExpress: [EPDM sponge strip](https://www.aliexpress.us/item/3256806049112537.html) | The button pads need **very soft** foam. Craft EVA is probably about ten times too firm (my estimate, untested). Buy a cheap variety of sponge foams and pick by feel. |

**Removed from earlier drafts:** the Seeed XIAO ESP32-S3, its antenna, and the USB-C cable.

## 2. Rough cost

Excluding filament, tools and shipping:

| | Low | High |
|---|---|---|
| Feather 17.50, SPH0645 6.95 (list price, replace with what you paid), battery 6.95, tactile pack 2.50–5, slide switch ~1, wire ~3, foam 2–3, screws 0–6, T-Dongle-S3 11.99 | **≈ $52** | **≈ $61** |

The tactile switch, slide switch, wire, foam and screw figures are my estimates. The rest are the prices I saw on the store pages. Shipping adds to this, and the T-Dongle-S3 comes from China unless Amazon has it.

## 3. Things to check on arrival

1. **Battery lead.** The 4236's lead is only 25 mm. Before you fix anything down, plug it into the Feather and check it reaches with the pack in its bay and the Feather in place. If it is too short, see §5. If you buy a generic pack instead, check its polarity first, because a reversed plug can destroy the Feather.
2. **Tactile switch height.** Measure with calipers. The button stack can be adjusted (`SW_H`).
3. **Mic board size and port position.** The pocket assumes 16.7 × 12.7 × 1.8 mm. **Fixed in the v4 model, still to confirm on the real board.** Adafruit's PCB file puts the sound hole (1.0 mm drill) about 1.47 mm off the board's centre, toward the mounting-hole edge and away from the pin row. The funnel throat (2.4 mm) used to be centred on the board, which left only about 16% of the hole's area open to it. The mic pocket is now shifted 1.47 mm so the hole sits on the funnel axis, with 0.69 mm to spare. **Orientation:** looking at the front of the case with the USB-C end at the bottom, the pin row is on the left edge, SEL toward the mic end and 3V toward the Feather. Measure the hole position with calipers when the board arrives; if it is not 1.5 mm off-centre, tell me and I will move the pocket back.
   - Also record a few seconds of audio from the SPH0645 early. It needs a firmware timing workaround on the ESP32, and the ICS-43434 is the fallback.
4. **T-Dongle-S3 basics.** If an upload fails, hold the BOOT button while plugging it in to enter download mode (from LILYGO's wiki, via search). The Arduino setup needs the ESP32 board package 2.0.3 or later (from a listing).
5. **USB mic and keyboard together on the dongle.** The chip supports both and Espressif has examples for each, but I found none that combines them. Test this first, along with an ESP-NOW range test between the two boards.
6. **Foam softness**, by feel.

## 4. Not on this list

Soldering iron, solder, flux, wire cutters and strippers. I don't know what you already have. Filament is in the main parts list.

---

## 5. Battery comparison: Adafruit's lineup against our bay

Specs and stock are from Adafruit's own pages, loaded 2026-11-24. The case's battery bay (version 4) is built for about 30.5 × 35 × 5 mm, with the battery sitting under the Feather. "Fits" below comes from placing each pack's real dimensions into the CAD model and checking for overlaps.

| Adafruit pack | mAh | Size W × L × T (mm) | Lead | Price, stock | Fits our bay? |
|---|---|---|---|---|---|
| [1578](https://www.adafruit.com/product/1578) | 500 | 29 × 36 × 4.75 | 102 mm | $7.95, in stock | Yes, with the bay shifted 1 mm. No overlaps, 0.30 mm clearance to the posts and stops, 1.25 mm under the Feather. **Alternative** if the 4236's lead is too short. |
| **[4236](https://www.adafruit.com/product/4236)** (short cable) | **420** | 24 × 35 × 5.2 | 25 mm | $6.95, 100 in stock | **Yes, unchanged** (0.80 mm under the Feather). **Chosen.** Check that the 25 mm lead reaches the Feather's socket. |
| [2750](https://www.adafruit.com/product/2750) | 350 | 19.6 × 36 × 5.2 | 100 mm | $6.95, in stock | Yes, with the 1 mm shift. Less capacity than the 1578 for no gain. |
| [4237](https://www.adafruit.com/product/4237) (short cable) | 350 | 25 × 32.5 × 5.0 | 25 mm | $5.95, in stock | Yes, unchanged. |
| [3898](https://www.adafruit.com/product/3898) ("ideal for Feathers") | 400 | 17 × 36 × 7.8 | 25 mm | $6.95, in stock | **No.** 7.8 mm thick, so it collides with the Feather by about 1.8 mm. |
| [258](https://www.adafruit.com/product/258) | 1200 | 34 × 62 × 5 | | $9.95, in stock | **No.** 62 mm long. |
| [1317](https://www.adafruit.com/product/1317) | 150 | 19.75 × 26 × 3.8 | 127.5 mm | $5.95, in stock | Fits, but far too little capacity. |
| [1570](https://www.adafruit.com/product/1570) | 100 | 11.5 × 31 × 3.8 | 105 mm | $5.95, in stock | Fits, but far too little capacity. |
| 2011, 328, 354, 353, 5035 | 2000 to 10050 | Larger | | | **No.** Far too big for the case. I did not measure each one. |

**Chosen: the 4236.** You picked it over the 500 mAh 1578. It fits the case as drawn, so there is no CAD change, and it keeps 0.80 mm between the pack and the Feather. It gives up about 16% of the capacity. The 1578 would have needed the battery moved 1 mm toward the USB-C end (`BATT_Y0` 14 → 13, `BATT_L` 36, `BATT_W` 29 in the script). That change is not applied.

**The open risk is the 25 mm lead.** I don't know where the Feather's battery socket sits, so I can't say the lead reaches it. Check before you commit to the layout. The pack is also 24 mm wide in a bay that is 32 mm inside, so hold it in place with double-sided foam tape.

**If the lead is too short:** switch to a pack with a 10 cm lead, which is the 1578 (needs the 1 mm bay shift) or the 2750 (also needs the shift). Adafruit's only plain extension cable that I found is 500 mm (ID 1131, not opened), which would be too bulky to stow in this case.

### Battery life (estimates)

None of these are measured. The first prototype will give the real currents. Hours = capacity ÷ current, before the 10–15% lost to the battery's cut-out.

**Talking** (mic and radio on): about 5 h on the 500 mAh pack and 4.2 h on the 420 mAh pack, **assuming 100 mA**. That 100 mA is a guess. The 500 mAh pack lasts 19% longer in every case.

**Idle** (the same 19% gap applies):

| Idle state | Current | 500 mAh | 420 mAh | Source |
|---|---|---|---|---|
| Light sleep (fast wake) | **about 0.4 mA** | about 52 days | about 44 days | My sum of datasheet figures, below |
| Deep sleep | about 0.1 mA | about 6 months | about 5.5 months | [Adafruit's guide](https://learn.adafruit.com/adafruit-esp32-s3-feather/overview): about 100 µA from the LiPo with NeoPixel and I2C power off. In practice, battery self-discharge limits this. |
| Deep sleep, I2C pull-ups left powered | about 0.4 mA | about 48 days | about 41 days | A [WUSTL tutorial](https://neurotechhub.wustl.edu/achieving-super-low-deep-sleep-current-with-adafruit-feather-esp32-s3-with-i2c-enabled) found about 330 µA of extra drain from this |
| Slide switch off | not found | | | The regulator is off, but the charger and fuel gauge stay on the battery. I found no current figure. |

**Why light sleep is the one that matters:** waking from deep sleep restarts the chip, which takes a fraction of a second (my knowledge, not measured). That would clip the first words you say, so the realistic idle mode for a hold-to-talk button is light sleep. Espressif's [datasheet](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf) (Table 5-10) gives 240 µA for the chip in light sleep, plus 40 µA for the 2 MB PSRAM on the 5477. Adafruit's 100 µA deep-sleep figure suggests the regulator and fuel gauge add roughly 90 µA. That makes about 370 µA, so about 0.4 mA.

**A mixed day** (about 0.37 mA idle, 100 mA talking):

| Talking per day | 500 mAh lasts | 420 mAh lasts |
|---|---|---|
| 30 min | about 8.5 days | about 7.2 days |
| 1 hour | about 4.6 days | about 3.9 days |
| 2 hours | about 2.4 days | about 2.0 days |

Talking dominates once you use it for more than about 30 minutes a day, so the talking current matters far more than the idle current.

---

## 6. Considered and not recommended: DORHEA ESP32-S3-DevKit N16R8 (Amazon)

Asked about as a way to avoid Adafruit's shipping. I could not open the DORHEA listing or its manual (Amazon blocks automated access and the manual page returned 403), so this assumes it follows Espressif's ESP32-S3-DevKitC-1, which the "DevKit N16R8, dual Type-C" description matches. Facts below come from [Espressif's v1.1 user guide](https://documentation.espressif.com/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html).

| | Feather ESP32-S3 (current plan) | DevKitC-1 style board |
|---|---|---|
| Battery | JST-PH socket, charger and fuel gauge on the board | **None.** The guide lists no battery connector or charger. Power comes from the USB ports, the 5V pins, or the 3V3 pins. |
| Running from a LiPo | Direct | The 5 V to 3.3 V regulator needs more than the 3.0–4.2 V a LiPo gives, so you would add a charger module and either a boost converter or a separate 3.3 V regulator. |
| Idle current | About 0.4 mA (my estimate, §5) | Forum posts about similar dev boards report **about 3–12 mA** in deep sleep, from the USB-to-UART chip, the two LEDs and the regulator. Those posts are mostly about the original ESP32 board, not this one. At 3–12 mA, the 420 mAh pack lasts about 1.5 to 6 days idle. |
| Size | 52.3 × 22.7 mm | Longer and wider (exact size not confirmed; Espressif links a dimension PDF I did not open) |
| Mounting holes | Standard Feather holes, which the case clamps on | The guide does not say whether it has any |
| Pin headers | None needed | On both sides (J1, J3). The guide does not say if they come soldered. Soldered headers would hit the battery under the board. |
| USB-C | One port | Two ports: UART and native USB |
| Antenna | On the module | The N16R8 uses the WROOM-1 with a PCB antenna. **Check the listing says that.** The "1U" variants use an external connector. |

**Verdict:** it can be made to work, but it means a new board layout, a battery charger and regulator added, and a much worse idle current. That is a redesign, not a port change.

**Adafruit shipping.** Adafruit only shows rates at checkout. Its [shipping page](https://www.adafruit.com/shipping) says the shipping options may be limited if the order contains batteries, so the battery may be what is raising your cost. DigiKey and Mouser carry some of the same Adafruit parts. I did not check their US stock or shipping.

**Unverified lead:** the Unexpected Maker FeatherS3 is Feather-format with a LiPo charger and JST-PH socket, and an [Amazon listing](https://www.amazon.com/Unexpected-Maker-FEATHERS3-FeatherS3-ESP32-S3/dp/B09X23ZFW8) turned up in search. I could not confirm its size, module height, antenna or which variant that listing is. Check before relying on it.

**Status:** back on the Adafruit ESP32-S3 Feather. Adafruit's shipping came down once the battery was taken out of that order, so the battery is bought separately (§7).

---

## 7. Where to buy the battery without Adafruit's shipping

Checked 2026-11-24. Amazon and DigiKey block automated access, so the DigiKey and Mouser stock figures are search snapshots and may be out of date. I could not see DigiKey's or Mouser's shipping prices.

| Source | Battery | Notes |
|---|---|---|
| **DigiKey** | Adafruit [4236](https://www.digikey.com/en/products/detail/adafruit-industries-llc/4236/10244671) (420 mAh, $6.95), [4237](https://www.digikey.com/en/products/detail/adafruit-industries-llc/4237/10244663) (350 mAh) | Same Adafruit pack, so the polarity and size are the known ones. Snapshots showed roughly 190–320 of the 4236 in stock. |
| **Mouser** | Adafruit 4236 ([datasheet](https://www.mouser.com/datasheet/2/737/Adafruit_4236_Web-3357900.pdf)), Adafruit [1578](https://www.mouser.com/ProductDetail/485-1578) (500 mAh, $7.95) | A snapshot showed only about 18 of the 4236 but 544 of the 1578. |
| **SparkFun** | [400 mAh, PRT-13851](https://www.sparkfun.com/lithium-ion-battery-400mah.html), $7.98, in stock (seen) | 26.5 × 36.9 × 5 mm, JST-PH 2 mm. Width and thickness fit. At 36.9 mm it is longer than the bay, so it would need the bay shifted about 1.7 mm. Its polarity against the Feather is unverified. |
| **Amazon (generic 503035)** | [AKZYTUE](https://www.amazon.com/Battery-Rechargeable-Lithium-Polymer-Connector/dp/B07S84SBV3) and similar | Fastest and cheapest to ship. Polarity is not guaranteed. The listing says 37 mm long, which is 2 mm over the bay. |

### Polarity check for any non-Adafruit battery

A reversed battery can destroy the Feather. Colours on the wires are not reliable, so measure:

1. With the battery unplugged from the board, set a multimeter to DC volts and put the red probe on one plug wire and the black probe on the other. A reading of about +3.7 to +4.2 V means the red probe is on the **positive** wire. A negative reading means the probes are the other way round.
2. With the Feather unpowered, use the continuity setting to find which of its two battery-socket pins connects to the BAT pin on the header. That is the socket's positive pin.
3. Plug the battery in only if its positive wire lands on that pin. If it is reversed, swap the two wires' pins in the plug with a pin extractor or fine tweezers.

**Decision:** you will buy the 4236 from Adafruit as part of the Adafruit order, so the polarity check above is not needed for it. When I checked on 2026-11-24 Adafruit showed 100 of the 4236 in stock.
