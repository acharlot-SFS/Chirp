# Chirp

A small hold-to-talk microphone for dictation. A 3D-printed **handheld** (microphone, two buttons, battery) talks by
radio to a **USB dongle**, which the computer sees as an ordinary microphone and keyboard. The two are paired and the
radio link is encrypted.

![Exploded view of the handheld](cad/v7/renders/v7_04_exploded_labeled.png)

- **[Website](https://chirp-mic.pages.dev):** Chirp at a glance, with the build guide and how to download it.
- **[Build your own](docs/build-guide.md):** parts, printing, wiring, assembly.
- **[Chirp app](app/README.md):** pair the boards, change the button keys and the dongle's screen, brightness and light, and update the firmware.
- **Latest release:** the app's setup file, the firmware and a zip of the build files, together on the Releases page.

| Folder | What is in it |
|---|---|
| `app/` | The Windows app |
| `firmware/` | The programs for the handheld and the dongle |
| `cad/` | The case, one folder per version. **v7 is the final one.** |
| `docs/` | Build guide, wiring diagrams and the design history |

## Licence

Code is [MIT](LICENSE); the case design, pictures and documentation are CC BY 4.0. [LICENSING.md](LICENSING.md) says
what is covered by which, and [THIRD-PARTY-NOTICES.txt](THIRD-PARTY-NOTICES.txt) lists the software inside the
downloads. The Windows app includes Espressif's esptool, so as built it is under GPL-3.0.
