# Licensing

Copyright (c) 2026 acharlot-SFS

| What | Licence |
|---|---|
| Source code: `app/`, `firmware/`, `tools/` and the CAD scripts (`cad/*/*.py`) | MIT (the `LICENSE` file) |
| CAD models, print files, renders, wiring diagrams and documentation (the rest of `cad/` and `docs/`) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |

These parts belong to others and keep their own licences:

- `cad/reference/`: Adafruit's board models, MIT (the licence is in that folder).
- `firmware/chirp-dongle/main/esp_lcd_st7735.c` and `.h`: the screen driver, from Espressif (Apache-2.0), adapted in
  LILYGO's T-Dongle-S3 code (MIT).
- The software inside the downloads: see `THIRD-PARTY-NOTICES.txt` in the repository.

The built Windows app includes Espressif's esptool (GPL), so as built it is distributed under the GNU General
Public License, version 3.

The Chirp name and mark are not licensed for use on other products.
