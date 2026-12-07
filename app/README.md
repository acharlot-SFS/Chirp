# Chirp app (Windows)

One window to change the handheld mic's settings and update the firmware on both boards.

The window has three tabs: **Buttons and screen** (the first two rows below), **Pairing** and **Firmware**.

| Part | What it does |
|---|---|
| Buttons | Which keys each button sends, and whether they stay down while the button is held or tap once. Type a combination (`Ctrl + Shift + D`), pick one from the list, or press **Record** and press the keys. Sound is only sent while the upper button is physically held, whichever mode it is in. |
| Dongle screen and light | Show or hide the handheld's battery, spin the logo or hold it still, turn the picture upside down, set the screen's brightness (down to off), turn the status light off. |
| Radio pairing | Gives the dongle and the handheld the same new random key, over USB. Needed once; both must be plugged in. |
| Firmware | Writes the firmware that came with the app (or a newer package file) to the dongle or the handheld. |

**The settings are saved on the dongle**, not on the PC. They work on any computer the dongle is plugged into,
whether or not it has the app, and re-flashing the firmware keeps them.

Updating the **handheld** needs its USB-C plugged into the PC with the slide switch on. Updating the **dongle**
only needs it plugged in. Before writing, the app reads the board and refuses to put one board's firmware on
the other.

## Installing it

Run `Chirp-Setup-<version>.exe` and press **Install**. Chirp is installed for your account only, to
`%LOCALAPPDATA%\Programs\Chirp`, with an entry in the Start menu. Nothing else has to
be installed. The file is not code-signed, so Windows may warn the first time ("More info" then "Run anyway").

**To update,** run the newer setup: it offers **Update**, closes Chirp and replaces it.
**To uninstall,** open Windows **Settings > Apps**, find **Chirp** and press **Uninstall**.

The app and its setup are light or dark to match Windows, and follow if you change it.

The first update from an early development build (before any release) may ask you to unplug the dongle and plug it back in. Updates
after that need no replugging. If a dongle ever stops answering, hold its button while plugging it in and press
**Update**.

**Pair them once.** The two boards only talk when they share a key. Plug both in, open the **Pairing** tab and press
**Pair**. Updating the firmware keeps the pairing. Pair again to swap in another handheld or dongle.

The installed `Chirp.exe --update dongle report.txt` (or `handheld`) does the same as the Update button with no window, and
`Chirp.exe --pair report.txt` the same as Pair; each writes the outcome to the file.

## Building the setup

Build both firmwares first (see their READMEs), then:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

It makes a virtual environment in `.venv`, installs `requirements.txt` and PyInstaller into it, packs the
firmware (`make_firmware.py`), builds the app into `dist\Chirp\` and then the one file a release offers,
`dist\Chirp-Setup-<version>.exe`, with its SHA-256 beside it. The version is `../firmware/VERSION`.
`dist\Chirp\Chirp.exe --check report.txt` confirms the built app has everything without touching any device.

To try the installer without touching a real installation, set `CHIRP_SETUP_SANDBOX` to an empty folder first.

## A new firmware version without a new setup

Raise the number in `../firmware/VERSION`, build both firmwares, run `python make_firmware.py`, and give the
resulting `firmware/chirp-firmware.zip` to the app with **Load a firmware file…**.

## Files

| File | Contents |
|---|---|
| `chirp_app.py` | The window. |
| `installer.py` | Install, update and uninstall; the setup file is this with the app packed inside. |
| `style.py`, `winicon.py` | The colours and controls, and the window and taskbar icon, shared by the app and its setup. |
| `dongle.py` | Talks to the dongle over its serial port (`@info`, `@get`, `@set`, `@status`, `@defaults`, `@pair`, `@boot`) and to the handheld over USB (`@info`, `@pair`). |
| `flasher.py` | Firmware packages and writing them with esptool. |
| `keys.py`, `recorder.py` | Key names and codes, and the "Record" listener (a keyboard hook that exists only while recording). |
| `test_app.py` | Checks that need no hardware: `python test_app.py`. |
| `chirp.ico`, `chirp.svg`, `chirp-mark-*.png` | The app's icon, the drawing it was made from, and the copies shown in the window's header. |
