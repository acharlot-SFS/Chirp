"""Talks to the dongle over its "Chirp Log" serial port, and to a handheld on USB, in a thread of its own.

The commands are lines starting with '@' (see firmware/chirp-dongle/main/main.c); everything else on the port
is the board's readable log and is ignored here.
"""
import queue
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Optional

import serial
from serial.tools import list_ports

ESPRESSIF = 0x303A
PID_DONGLE = 0x8000         # the dongle running Chirp
PID_USB_JTAG = 0x1001       # the handheld running Chirp, or either board in its bootloader
PID_ROM_USB = 0x0009        # the dongle in its bootloader after rebooting itself

PROTOCOL = 1
PAIR = object()             # a request to the thread, beside the command lines


def ports(pid=None):
    """Serial ports of Espressif USB devices, as {port name: product id}."""
    found = {p.device: p.pid for p in list_ports.comports() if p.vid == ESPRESSIF}
    return found if pid is None else {d: i for d, i in found.items() if i == pid}


@dataclass
class Binding:
    mods: int = 0
    key: int = 0
    tap: bool = False

    def word(self):
        return f"{self.mods:02X},{self.key:02X},{'tap' if self.tap else 'hold'}"

    @classmethod
    def from_word(cls, word):
        mods, key, mode = word.split(",")
        return cls(int(mods, 16), int(key, 16), mode == "tap")


@dataclass
class Settings:
    upper: Binding
    lower: Binding
    battery: bool = True
    spin: bool = True
    flip: bool = False
    led: Optional[bool] = None      # None: this dongle's firmware has no light setting
    brightness: Optional[int] = None    # screen backlight, 0 to 100; None: no such setting either
    logo: Optional[int] = None          # 0 Chirp, 1 the dongle's own; None: this dongle holds no second logo

    def words(self):
        words = (f"upper={self.upper.word()} lower={self.lower.word()} "
                 f"battery={int(self.battery)} spin={int(self.spin)} flip={int(self.flip)}")
        # older firmware refuses the whole save over a word it does not know
        if self.led is not None:
            words += f" led={int(self.led)}"
        if self.brightness is not None:
            words += f" brightness={self.brightness}"
        if self.logo is not None:
            words += f" logo={self.logo}"
        return words

    @classmethod
    def from_fields(cls, f):
        return cls(Binding.from_word(f["upper"]), Binding.from_word(f["lower"]),
                   f["battery"] == "1", f["spin"] == "1", f["flip"] == "1",
                   f["led"] == "1" if "led" in f else None,
                   int(f["brightness"]) if "brightness" in f else None,
                   int(f["logo"]) if "logo" in f else None)


def fields(line):
    """'@status linked=1 rssi=-50' -> {'linked': '1', 'rssi': '-50'}"""
    return dict(word.split("=", 1) for word in line.split()[1:] if "=" in word)


# ---------------------------------------------------------------- the handheld, and pairing
def open_handheld(port):
    """The handheld's USB port, opened without resetting the board."""
    s = serial.Serial()
    s.port, s.baudrate, s.timeout, s.write_timeout = port, 115200, 0.1, 1
    s.dtr = s.rts = False
    s.open()
    return s


def ask(link, command, wanted, seconds=1.5):
    """Send one '@' command on an open port; the first answer holding one of `wanted`, or None."""
    link.reset_input_buffer()
    link.write(command.encode("ascii") + b"\n")
    buffer, end = b"", time.monotonic() + seconds
    while time.monotonic() < end:
        buffer += link.read(max(1, link.in_waiting))
        while b"\n" in buffer:
            raw, buffer = buffer.split(b"\n", 1)
            line = raw.decode("ascii", "replace").strip()
            for start in wanted:
                if start in line:           # a log message may share the line
                    return line[line.index(start):]
    return None


def handheld_info(port):
    """The handheld's answer to '@info' as a dict, or None (old firmware, still starting, or not a handheld)."""
    try:
        with open_handheld(port) as link:
            reply = ask(link, "@info", ("@info board=handheld",), 1.0)
    except (OSError, serial.SerialException):
        return None
    return fields(reply) if reply else None


class PairError(Exception):
    """The message is meant for the user."""


def pair_boards(ask_dongle, ask_handheld):
    """Give both boards the same new key; returns the key's short name. Each ask_x(command, wanted) sends a command
    and returns the answer, or None."""
    def name_on(ask_board):
        reply = ask_board("@info", ("@info ",))
        return fields(reply).get("pair") if reply else None

    if name_on(ask_handheld) is None:
        raise PairError("The handheld did not answer. Update it first, and check that its switch is on.")
    if name_on(ask_dongle) is None:
        raise PairError("Update the dongle first.")
    key = secrets.token_hex(16)
    for board, ask_board in (("handheld", ask_handheld), ("dongle", ask_dongle)):
        reply = ask_board(f"@pair {key}", ("@ok", "@err"))
        if reply != "@ok":
            raise PairError(f"The {board} did not take the key ({reply or 'no answer'}). Press Pair again.")
    names = {name_on(ask_dongle), name_on(ask_handheld)}
    if len(names) != 1 or names & {None, "none"}:
        raise PairError("The two boards do not agree on the key. Press Pair again.")
    return names.pop()


def pair_over(dongle_link, handheld_port):
    """pair_boards for an open dongle port and the handheld's port name."""
    with open_handheld(handheld_port) as handheld:
        return pair_boards(lambda c, w: ask(dongle_link, c, w), lambda c, w: ask(handheld, c, w))


class DongleLink(threading.Thread):
    """events (to the window): ('ports', {...}) ('dongle', None | 'checking' | 'old' | {'version':..})
    ('status', {...}) ('settings', Settings) ('saved', None) ('refused', reason)
    ('handheld', None | (port, {'version':..})) ('paired', name) ('pair_failed', reason)"""

    def __init__(self):
        super().__init__(daemon=True)
        self.events = queue.Queue()
        self._requests = queue.Queue()
        self._pause = threading.Event()
        self._paused = threading.Event()
        self._stop = threading.Event()
        self._port = None
        self._buffer = b""
        self.protocol = 0
        self._handheld_port = None
        self._handheld = None               # its @info answer
        self._handheld_tries = 0
        self._handheld_next = 0.0

    # ------------------------------------------------------------ called from other threads
    def save(self, settings):
        self._requests.put(f"@set {settings.words()}\n")

    def restore_defaults(self):
        self._requests.put("@defaults\n")

    def pair(self):
        self._requests.put(PAIR)

    def pause(self):
        """Let go of the serial port (for flashing). Returns once it is closed."""
        self._paused.clear()
        self._pause.set()
        self._paused.wait(3)

    def resume(self):
        self._pause.clear()

    def stop(self):
        self._stop.set()

    # ------------------------------------------------------------ the thread
    def _emit(self, kind, value=None):
        self.events.put((kind, value))

    def _send(self, text):
        self._port.write(text.encode("ascii"))

    def _forget_handheld(self):
        if self._handheld:
            self._emit("handheld", None)
        self._handheld, self._handheld_tries, self._handheld_next = None, 0, time.monotonic() + 1.0

    def _look_for_handheld(self, found, now):
        port = next((d for d, pid in found.items() if pid == PID_USB_JTAG), None)
        if port != self._handheld_port:
            self._handheld_port = port
            self._forget_handheld()
        # a few tries: it takes a moment to start, and older firmware never answers
        if port and not self._handheld and self._handheld_tries < 5 and now >= self._handheld_next:
            self._handheld_tries += 1
            self._handheld_next = now + 2.0
            self._handheld = handheld_info(port)
            if self._handheld:
                self._emit("handheld", (port, self._handheld))

    def _pair(self):
        try:
            if not (self._port and self.protocol):
                raise PairError("Plug in the dongle.")
            if not self._handheld_port:
                raise PairError("Plug the handheld in by USB with its switch on.")
            outcome = ("paired", pair_over(self._port, self._handheld_port))
        except PairError as e:
            outcome = ("pair_failed", str(e))
        except (OSError, serial.SerialException) as e:
            outcome = ("pair_failed", f"Lost the connection while pairing: {e}")
        # ask both again, so the window shows how things stand
        info = handheld_info(self._handheld_port) if self._handheld_port else None
        if info:
            self._handheld = info
            self._emit("handheld", (self._handheld_port, info))
        else:
            self._forget_handheld()
        if self._port:
            self._buffer = b""
            try:
                self._send("@info\n")
            except (OSError, serial.SerialException):
                pass                        # the main loop notices; the outcome still has to be reported
        self._emit(*outcome)

    def _close(self):
        if self._port:
            try:
                self._port.close()
            except (OSError, serial.SerialException):
                pass
        self._port = None
        self._buffer = b""
        self.protocol = 0

    def run(self):
        last_ports = {}
        next_scan = next_status = next_ask = 0.0
        asked = 0
        while not self._stop.is_set():
            if self._pause.is_set():
                if self._port:
                    self._close()
                    self._emit("dongle", None)
                self._forget_handheld()             # its version may be about to change
                self._paused.set()
                time.sleep(0.1)
                continue
            now = time.monotonic()
            try:
                if now >= next_scan:
                    next_scan = now + 1.0
                    found = ports()
                    if found != last_ports:
                        last_ports = found
                        self._emit("ports", found)
                    here = [d for d, pid in found.items() if pid == PID_DONGLE]
                    if self._port and self._port.port not in here:
                        self._close()
                        self._emit("dongle", None)
                    if not self._port and here:
                        # 115200: opening at 1200 baud and closing would reboot the dongle into its bootloader
                        self._port = serial.Serial(here[0], 115200, timeout=0.1, write_timeout=1)
                        asked, next_ask = 0, now + 0.3
                        self._emit("dongle", "checking")
                self._look_for_handheld(last_ports, now)
                if not self._port:
                    while not self._requests.empty():
                        if self._requests.get() is PAIR:
                            self._emit("pair_failed", "Plug in the dongle.")
                    time.sleep(0.1)
                    continue

                if not self.protocol and now >= next_ask:
                    if asked < 3:
                        # '@info' holds none of the old firmware's one-letter commands, so it is safe to try
                        self._send("@info\n")
                    elif asked == 3:
                        self._emit("dongle", "old")
                    asked += 1
                    next_ask = now + 1.0
                if self.protocol and now >= next_status:
                    next_status = now + 1.0
                    self._send("@status\n")
                while not self._requests.empty():
                    request = self._requests.get()
                    if request is PAIR:
                        self._pair()
                    elif self.protocol:
                        self._send(request)

                self._buffer += self._port.read(max(1, self._port.in_waiting))
                while b"\n" in self._buffer:
                    line, self._buffer = self._buffer.split(b"\n", 1)
                    self._handle(line.decode("ascii", "replace").strip())
            except (OSError, serial.SerialException):
                # unplugged, or another program has the port
                was_open = self._port is not None
                self._close()
                if was_open:
                    self._emit("dongle", None)
                time.sleep(0.5)
        self._close()

    def _handle(self, line):
        if not line.startswith("@"):
            return
        try:
            if line.startswith("@info "):
                info = fields(line)
                first = not self.protocol
                self.protocol = int(info.get("protocol", "0"))
                if self.protocol:
                    self._emit("dongle", info)
                    if first:
                        self._send("@get\n")
            elif line.startswith("@cfg "):
                self._emit("settings", Settings.from_fields(fields(line)))
            elif line.startswith("@status "):
                self._emit("status", {k: int(v) for k, v in fields(line).items()})
            elif line == "@ok":
                self._emit("saved")
            elif line.startswith("@err "):
                self._emit("refused", line[5:])
        except (KeyError, ValueError):
            pass                # a garbled line; the next one will do


def reboot_into_bootloader(port):
    """Ask the dongle on `port` to restart into its bootloader. The link must be paused."""
    with serial.Serial(port, 115200, timeout=0.2, write_timeout=1) as s:
        time.sleep(0.2)
        s.reset_input_buffer()
        s.write(b"@info\n")
        reply = b""
        end = time.monotonic() + 1.0
        while time.monotonic() < end and b"@info " not in reply:
            reply += s.read(256)
        # '@boot' contains a 't', which older firmware reads as its test-tone command, so they get 'r'
        s.write(b"@boot\n" if b"@info " in reply else b"r")
        s.flush()
        time.sleep(0.3)
