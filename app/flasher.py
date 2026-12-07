"""Writes firmware to the dongle or the handheld, using Espressif's esptool as a library.

Both boards are ESP32-S3, so before writing anything the app reads what is on the board and refuses to put one
board's firmware on the other.
"""
import contextlib
import io
import json
import re
import struct
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path

import esptool
import serial
from esptool.cmds import DETECTED_FLASH_SIZES, detect_chip

import dongle

APP_OFFSET = 0x10000
BOARDS = {
    "dongle":   {"project": "chirp_dongle",  "flash": "16MB"},
    "handheld": {"project": "chirp_feather", "flash": "4MB"},
}


class FlashError(Exception):
    """The message is meant for the user."""


def app_description(image):
    """(project name, version) from the start of an ESP-IDF application image, or None."""
    if len(image) < 0x70 or struct.unpack_from("<I", image, 0x20)[0] != 0xABCD5432:
        return None
    text = lambda raw: raw.split(b"\0", 1)[0].decode("ascii", "replace")
    return text(image[0x50:0x70]), text(image[0x30:0x50])


@dataclass
class Firmware:
    board: str
    version: str
    settings: dict          # flash_mode, flash_freq, flash_size
    files: list             # [(offset, bytes)], in address order


def load_package(path):
    """A firmware package (see make_firmware.py) -> {'dongle': Firmware, 'handheld': Firmware}."""
    try:
        with zipfile.ZipFile(path) as z:
            manifest = json.loads(z.read("manifest.json"))
            if manifest.get("format") != 1:
                raise FlashError("That firmware file is made for a different version of this app.")
            result = {}
            for board, entry in manifest["boards"].items():
                files = sorted((int(f["offset"], 16), z.read(f["name"])) for f in entry["files"])
                image = dict(files).get(APP_OFFSET, b"")
                description = app_description(image)
                if board not in BOARDS or not description or description[0] != BOARDS[board]["project"]:
                    raise FlashError(f"That file's '{board}' firmware is not Chirp {board} firmware.")
                result[board] = Firmware(board, description[1], entry["flash"], files)
            return result
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as e:
        raise FlashError("That is not a Chirp firmware file.") from e


def wrong_board(board, flash_size, description):
    """Why firmware for `board` must not go on a chip holding `description`, or None if it may."""
    project = description[0] if description else None
    if project == BOARDS[board]["project"]:
        return None
    for other, facts in BOARDS.items():
        if project == facts["project"]:
            return f"That is the {other}, not the {board}."
    if flash_size != BOARDS[board]["flash"]:
        return f"That board has {flash_size or 'an unknown amount of'} flash; the {board} has {BOARDS[board]['flash']}."
    return None             # blank, or some other program: the right kind of board


class _Output(io.TextIOBase):
    """Collects esptool's printing and turns its progress lines into one 0..1 number."""

    def __init__(self, sizes, progress):
        self.sizes, self.progress = sizes, progress
        self.written = 0
        self.text = ""
        self.line = ""

    def writable(self):
        return True

    def isatty(self):
        return False

    def write(self, s):
        self.text += s
        self.line += s
        *done, self.line = re.split(r"[\r\n]", self.line)
        for line in done:
            self._read(line)
        return len(s)

    def _read(self, line):
        total = sum(self.sizes) or 1
        current = self.sizes[self.written] if self.written < len(self.sizes) else 0
        match = re.search(r"Writing at 0x[0-9a-fA-F]+.*?(\d+(?:\.\d+)?)\s*%", line)
        if match:
            self.progress((sum(self.sizes[:self.written]) + current * float(match.group(1)) / 100) / total)
        elif line.startswith("Wrote "):
            self.written += 1
            self.progress(sum(self.sizes[:self.written]) / total)


def _probe(port, pid):
    """Connect and look: returns (esptool connection, flash size, app description). The chip stays in its
    bootloader, on this one connection, until the caller writes to it or resets it."""
    # The ROM's own USB ID means the chip is already waiting in its bootloader. The usual "reset into the
    # bootloader" signals make such a port drop off the PC in the middle of connecting, so don't send them.
    mode = "no_reset" if pid == dongle.PID_ROM_USB else "default_reset"
    esp = detect_chip(port, connect_mode=mode, connect_attempts=3)
    try:
        if esp.CHIP_NAME != "ESP32-S3":
            raise FlashError(f"The device on {port} is not a Chirp board.")
        esp.flash_spi_attach(0)             # the ROM loader leaves the flash switched off
        size = DETECTED_FLASH_SIZES.get((esp.flash_id() >> 16) & 0xFF)
        description = app_description(esp.read_flash(APP_OFFSET, 0x100))
    except BaseException:
        esp._port.close()
        raise
    return esp, size, description


def _write(esp, port, pid, firmware, output):
    # Over the chip's built-in USB hardware the usual reset can start the bootloader again, for instance when the
    # board was put into update mode with its button. A watchdog reset starts it from scratch, as plugging it in does.
    watchdog = pid == dongle.PID_USB_JTAG
    with tempfile.TemporaryDirectory() as folder:
        args = ["--chip", "esp32s3", "--port", port, "--baud", "460800",
                "--after", "watchdog_reset" if watchdog else "hard_reset", "write_flash",
                "--flash_mode", firmware.settings["flash_mode"],
                "--flash_freq", firmware.settings["flash_freq"],
                "--flash_size", firmware.settings["flash_size"]]
        for offset, data in firmware.files:
            path = Path(folder) / f"{offset:06x}.bin"
            path.write_bytes(data)
            args += [hex(offset), str(path)]
        try:
            esptool.main(args, esp=esp)
        except serial.SerialException:
            # the watchdog can restart the chip while esptool is still talking to it
            if not watchdog or output.text.count("Hash of data verified.") < len(firmware.files):
                raise


def _wait_for(find, seconds):
    end = time.monotonic() + seconds
    while True:
        found = find()
        if found or time.monotonic() >= end:
            return found
        time.sleep(0.3)


def _dongle_candidates(say):
    """Ports that may be the dongle in its bootloader, rebooting it into the bootloader first if it is running."""
    ready = list(dongle.ports(dongle.PID_ROM_USB))
    if ready:
        return ready
    running = list(dongle.ports(dongle.PID_DONGLE))
    if running:
        say("Restarting the dongle into update mode…")
        before = set(dongle.ports(dongle.PID_USB_JTAG))
        dongle.reboot_into_bootloader(running[0])
        found = _wait_for(lambda: list(dongle.ports(dongle.PID_ROM_USB))
                          or sorted(set(dongle.ports(dongle.PID_USB_JTAG)) - before), 10)
        if not found:
            raise FlashError("The dongle did not go into update mode. Unplug it, plug it back in and press Update "
                             "again. If that fails too, hold its button while plugging it in.")
        return found
    # not running Chirp: perhaps plugged in with its button held
    return list(dongle.ports(dongle.PID_USB_JTAG))


def flash(board, firmware, say, progress):
    """Put `firmware` on the board. say(text) and progress(0..1) report back. Raises FlashError."""
    output = _Output([len(data) for _, data in firmware.files], progress)
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            if board == "dongle":
                candidates = _dongle_candidates(say)
                nothing = "No dongle found. Plug it into a USB port."
            else:
                candidates = list(dongle.ports(dongle.PID_USB_JTAG))
                nothing = "No handheld found. Plug it in by USB with its switch on."
            if not candidates:
                raise FlashError(nothing)

            target, refusal = None, nothing
            for port in candidates:
                say(f"Checking the board on {port}…")
                time.sleep(0.5)                     # a port that just appeared may not open at once
                pid = dongle.ports().get(port)
                esp, size, description = _probe(port, pid)
                refusal = wrong_board(board, size, description)
                if refusal is None:
                    target = port
                    break
                esp.hard_reset()                    # not ours: let it run again
                esp._port.close()
            if target is None:
                raise FlashError(refusal)

            say(f"Writing version {firmware.version} to the {board}. Don't unplug it.")
            try:
                _write(esp, target, pid, firmware, output)
            finally:
                esp._port.close()

        say("Waiting for it to start…")
        pid = dongle.PID_DONGLE if board == "dongle" else dongle.PID_USB_JTAG
        if not _wait_for(lambda: dongle.ports(pid), 12):
            raise FlashError(f"Written, but the {board} has not come back. Unplug it and plug it in again.")
    except FlashError:
        raise
    except (Exception, SystemExit) as e:            # esptool raises its own errors, sometimes SystemExit
        raise FlashError(f"Updating failed: {e}") from e
