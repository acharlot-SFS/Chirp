"""Chirp: change the handheld mic's button keys and the dongle's screen and light, pair and update both boards."""
import queue
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import serial

import dongle
import flasher
import keys
import style
from recorder import Recorder
from winicon import resource, set_icon, sharp_text

MODES = ["Hold while pressed", "Tap once"]
BUTTONS = [("upper", "Upper (talk)"), ("lower", "Lower")]
RECORD_SECONDS = 10
LOGOS = ["Chirp", "My own logo"]
GREEN, AMBER, RED, GRAY = style.GOOD, style.WARN, style.BAD, style.OFF


def bundled_package():
    """The firmware that came with the app (inside the .exe, or beside the source after make_firmware.py)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent / "firmware"))
    return base / "chirp-firmware.zip"


class Indicators(tk.Canvas):
    """The status line on the dark band: a lamp beside each thing and a picture of the battery. Drawn flat, so that
    nothing in it looks like something to press."""

    def __init__(self, parent):
        super().__init__(parent, highlightthickness=0, borderwidth=0, background=style.INK)
        self.font = tkfont.nametofont("TkDefaultFont")
        self.unit = style.unit(self)
        self.shown = None

    def show(self, *lamps, battery=None):
        """lamps: (colour, text) pairs. battery: percent, or None to leave it out."""
        if (lamps, battery) == self.shown:
            return
        self.shown = (lamps, battery)
        self.delete("all")
        u = self.unit
        height = self.font.metrics("linespace") + 4 * u
        middle, x = height / 2, 0.0

        def write(text, colour=style.ON_INK, font=self.font):
            return self.bbox(self.create_text(x, middle, text=text, anchor="w", fill=colour, font=font))[2]

        for colour, text in lamps:
            x = write("●", colour, ("Segoe UI Symbol", 11)) + 5 * u
            x = write(text) + 18 * u
        if battery is not None:
            colour = GREEN if battery >= 40 else AMBER if battery >= 15 else RED
            edge = style.ON_INK_MUTED
            self.create_rectangle(x, middle - 6 * u, x + 24 * u, middle + 6 * u, outline=edge)
            self.create_rectangle(x + 24 * u, middle - 3 * u, x + 27 * u, middle + 3 * u, fill=edge, outline=edge)
            self.create_rectangle(x + 2 * u, middle - 4 * u, x + (2 + 21 * battery / 100) * u, middle + 4 * u,
                                  fill=colour, outline=colour)
            x += 33 * u
            x = write(f"{battery}%")
        self.configure(width=x + 4 * u, height=height)


class App:
    def __init__(self, root):
        self.root = root
        root.title("Chirp")
        root.resizable(False, False)
        style.apply(root)

        self.link = dongle.DongleLink()
        self.flash_events = queue.Queue()
        self.flashing = None                # the board being updated, if any
        self.dongle_state = None            # None, 'checking', 'old' or the @info fields
        self.handheld_port = None
        self.handheld = None                # (port, its @info), once it answers
        self.pairing = False
        self.firmware = {}
        self.dirty = False
        self.filling = False
        self.recorder = None

        self.keys_text = {name: tk.StringVar(value="") for name, _ in BUTTONS}
        self.mode_text = {name: tk.StringVar(value=MODES[0]) for name, _ in BUTTONS}
        self.show_battery = tk.BooleanVar(value=True)
        self.spin = tk.BooleanVar(value=True)
        self.flip = tk.BooleanVar(value=False)
        self.led = tk.BooleanVar(value=True)
        self.has_led = False                # does the dongle's firmware have the light setting?
        self.brightness = tk.IntVar(value=100)
        self.brightness_text = tk.StringVar(value="100%")
        self.has_brightness = False
        self.logo_text = tk.StringVar(value=LOGOS[0])
        self.has_logo = False               # does the dongle hold a second logo to choose?
        for var in [*self.keys_text.values(), *self.mode_text.values(), self.show_battery, self.spin, self.flip,
                    self.led, self.brightness, self.logo_text]:
            var.trace_add("write", self._edited)
        self.brightness.trace_add("write", lambda *_: self.brightness_text.set(
            f"{self.brightness.get()}%" if self.brightness.get() else "Off"))

        self._build()
        try:
            self.firmware = flasher.load_package(bundled_package())
        except flasher.FlashError:
            self.progress_text.set("This copy has no firmware inside. Load a firmware file to update a board.")
        self._refresh()
        set_icon(root)

        root.protocol("WM_DELETE_WINDOW", self._close)
        root.bind("<FocusOut>", lambda e: root.after(100, self._stop_if_unfocused))
        self.link.start()
        root.after(100, self._poll)

    # ------------------------------------------------------------ layout
    def _build(self):
        self.u = style.unit(self.root)
        header = style.Header(self.root, "Chirp")
        header.grid(row=0, column=0, sticky="ew")
        self.indicators = Indicators(header)
        self.indicators.pack(side="right", padx=(int(20 * self.u), int(14 * self.u)))
        self.indicators.show((GRAY, "Looking for the dongle…"))

        page = ttk.Frame(self.root, padding=(int(18 * self.u), int(14 * self.u), int(18 * self.u), int(18 * self.u)))
        page.grid(row=1, column=0, sticky="nsew")
        page.columnconfigure(0, weight=1)
        # leaving the tab with the Record buttons must not leave the keyboard captured
        self.tabs = style.Tabs(page, ["Buttons and screen", "Pairing", "Firmware"], on_change=self._stop_recording)
        self.tabs.grid(row=0, column=0, sticky="nsew")
        settings, pairing, updates = self.tabs.pages

        style.heading(settings, "Buttons").grid(row=0, column=0, sticky="w")
        box = ttk.Frame(settings, padding=(0, int(8 * self.u), 0, 0))
        box.grid(row=1, column=0, sticky="ew")
        self.key_boxes, self.mode_boxes, self.record_buttons = {}, {}, {}
        for row, (name, label) in enumerate(BUTTONS):
            ttk.Label(box, text=label).grid(row=row, column=0, sticky="w", pady=3, padx=(0, 10))
            self.key_boxes[name] = ttk.Combobox(box, textvariable=self.keys_text[name], values=keys.PRESETS, width=24)
            self.key_boxes[name].grid(row=row, column=1, pady=3)
            self.record_buttons[name] = ttk.Button(box, text="Record", command=lambda n=name: self._record(n))
            self.record_buttons[name].grid(row=row, column=2, padx=8, pady=3)
            self.mode_boxes[name] = ttk.Combobox(box, textvariable=self.mode_text[name], values=MODES,
                                                 state="readonly", width=19)
            self.mode_boxes[name].grid(row=row, column=3, pady=3)
        self.hint_text = tk.StringVar()
        ttk.Label(box, textvariable=self.hint_text, style="Muted.TLabel", wraplength=int(480 * self.u)).grid(
            row=len(BUTTONS), column=0, columnspan=4, sticky="w", pady=(6, 0))

        style.heading(settings, "Dongle screen and light").grid(row=2, column=0, sticky="w", pady=(int(18 * self.u), 0))
        screen = ttk.Frame(settings, padding=(0, int(8 * self.u), 0, 0))
        screen.grid(row=3, column=0, sticky="ew")
        self.checks = [
            ttk.Checkbutton(screen, text="Show handheld battery", variable=self.show_battery),
            ttk.Checkbutton(screen, text="Spin the logo", variable=self.spin),
            ttk.Checkbutton(screen, text="Flip upside down", variable=self.flip),
        ]
        for column, check in enumerate(self.checks):
            check.grid(row=0, column=column, padx=(0, 18), sticky="w")
        self.led_check = ttk.Checkbutton(screen, text="Status light", variable=self.led)
        self.led_check.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        dimmer = ttk.Frame(screen)
        dimmer.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.brightness_label = ttk.Label(dimmer, text="Screen brightness")
        self.brightness_label.grid(row=0, column=0, padx=(0, 10))
        self.brightness_scale = ttk.Scale(dimmer, from_=0, to=100, length=220, command=self._slid)
        self.brightness_scale.grid(row=0, column=1)
        ttk.Label(dimmer, textvariable=self.brightness_text, width=5).grid(row=0, column=2, padx=(10, 0))
        self.logo_row = ttk.Frame(screen)
        self.logo_row.grid(row=3, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Label(self.logo_row, text="Screen logo").grid(row=0, column=0, padx=(0, 10))
        self.logo_box = ttk.Combobox(self.logo_row, textvariable=self.logo_text, values=LOGOS, state="readonly",
                                     width=16)
        self.logo_box.grid(row=0, column=1)
        self.logo_row.grid_remove()

        actions = ttk.Frame(settings)
        actions.grid(row=4, column=0, sticky="ew", pady=(int(18 * self.u), 0))
        actions.columnconfigure(0, weight=1)
        self.save_text = tk.StringVar()
        self.save_label = ttk.Label(actions, textvariable=self.save_text, wraplength=int(260 * self.u))
        self.save_label.grid(row=0, column=0, sticky="w")
        self.defaults_button = ttk.Button(actions, text="Restore defaults", command=self._defaults)
        self.defaults_button.grid(row=0, column=1, padx=8)
        self.save_button = ttk.Button(actions, text="Save to dongle", command=self._save, style="Accent.TButton")
        self.save_button.grid(row=0, column=2)

        style.heading(pairing, "Radio pairing").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(pairing, wraplength=int(480 * self.u), style="Muted.TLabel",
                  text="The dongle and the handheld only talk to each other once they share a key. Plug both into this "
                       "PC and press Pair. Once is enough: updating the firmware keeps it.").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(int(8 * self.u), 0))
        self.pair_text = tk.StringVar()
        ttk.Label(pairing, textvariable=self.pair_text, wraplength=int(360 * self.u)).grid(
            row=2, column=0, sticky="w", pady=(int(18 * self.u), 0))
        self.pair_button = ttk.Button(pairing, text="Pair", command=self._pair, style="Accent.TButton")
        self.pair_button.grid(row=2, column=1, padx=(10, 0), pady=(int(18 * self.u), 0), sticky="e")
        self.pair_result = tk.StringVar()
        self.pair_result_label = ttk.Label(pairing, textvariable=self.pair_result, wraplength=int(480 * self.u))
        self.pair_result_label.grid(row=3, column=0, columnspan=2, sticky="w", pady=(12, 0))

        style.heading(updates, "Firmware").grid(row=0, column=0, sticky="w")
        firmware = ttk.Frame(updates, padding=(0, int(8 * self.u), 0, 0))
        firmware.grid(row=1, column=0, sticky="ew")
        firmware.columnconfigure(1, weight=1)
        self.board_text, self.update_buttons = {}, {}
        for row, (board, label) in enumerate([("dongle", "Dongle"), ("handheld", "Handheld")]):
            ttk.Label(firmware, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=3)
            self.board_text[board] = tk.StringVar()
            ttk.Label(firmware, textvariable=self.board_text[board], wraplength=int(340 * self.u)).grid(
                row=row, column=1, sticky="w", pady=3)
            self.update_buttons[board] = ttk.Button(firmware, text="Update", command=lambda b=board: self._update(b),
                                                    style="Accent.TButton")
            self.update_buttons[board].grid(row=row, column=2, pady=3)
        self.load_button = ttk.Button(firmware, text="Load a firmware file…", command=self._load)
        self.load_button.grid(row=2, column=0, columnspan=3, sticky="w", pady=(8, 0))
        self.progress = ttk.Progressbar(firmware, maximum=1.0)
        self.progress.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(8, 4))
        self.progress_text = tk.StringVar()
        ttk.Label(firmware, textvariable=self.progress_text, wraplength=int(480 * self.u)).grid(
            row=4, column=0, columnspan=3, sticky="w")

    # ------------------------------------------------------------ state -> widgets
    def _connected(self):
        return isinstance(self.dongle_state, dict) and not self.flashing

    def _refresh(self):
        on = "normal" if self._connected() else "disabled"
        for widget in [*self.key_boxes.values(), *self.record_buttons.values(), *self.checks,
                       self.save_button, self.defaults_button]:
            widget.configure(state=on)
        for widget in self.mode_boxes.values():
            widget.configure(state="readonly" if self._connected() else "disabled")
        missing = self._connected() and not self.has_led
        self.led_check.configure(state="normal" if self._connected() and self.has_led else "disabled",
                                 text="Status light (update the dongle to change it)" if missing else "Status light")
        self.brightness_scale.state(["!disabled" if self._connected() and self.has_brightness else "disabled"])
        if self._connected() and self.has_logo:
            self.logo_row.grid()
        else:
            self.logo_row.grid_remove()

        if self.dongle_state == "old":
            self.hint_text.set("This dongle has older firmware that cannot change settings. Update it on the Firmware tab.")
        elif not self._connected():
            self.hint_text.set("Plug in the dongle to change its settings.")
        else:
            self.hint_text.set("Type a combination such as Ctrl + Shift + D, pick one from the list, or press Record.")

        for board in ("dongle", "handheld"):
            have = self.firmware.get(board)
            offer = f"this app has {have.version}" if have else "no firmware loaded for it"
            if board == self.flashing:
                now = "Updating"
            elif board == "dongle":
                if isinstance(self.dongle_state, dict):
                    now = f"Version {self.dongle_state.get('version', '?')} installed"
                elif self.dongle_state == "old":
                    now = "Older firmware installed"
                else:
                    now = "Not connected"
            elif self.handheld:
                now = f"Version {self.handheld[1].get('version', '?')} installed"
            else:
                now = f"Plugged in on {self.handheld_port}" if self.handheld_port else \
                    "Plug in by USB with the switch on"
            self.board_text[board].set(f"{now}; {offer}.")
            self.update_buttons[board].configure(state="normal" if have and not self.flashing else "disabled")
        self.load_button.configure(state="disabled" if self.flashing else "normal")
        self._refresh_pairing()

    def _refresh_pairing(self):
        ours = self.dongle_state.get("pair") if self._connected() else None
        theirs = self.handheld[1].get("pair") if self.handheld else None
        if self.pairing:
            text = "Pairing…"
        elif not self._connected():
            text = "Plug in the dongle."
        elif ours is None:
            text = "Update the dongle on the Firmware tab, then pair it."
        elif theirs is None:
            text = "Not paired. " if ours == "none" else "Paired. "
            if self.handheld_port:
                text += "The handheld on USB is not answering; if this stays, update it."
            else:
                text += "Plug the handheld in by USB to " + ("pair them." if ours == "none" else "check or re-pair.")
        elif ours == "none":
            text = "Not paired: they cannot talk yet. Press Pair."
        elif ours == theirs:
            text = "Paired with the handheld that is plugged in."
        else:
            text = "The handheld plugged in is not paired with this dongle. Press Pair to use it."
        self.pair_text.set(text)
        ready = self._connected() and ours is not None and theirs is not None and not self.pairing
        self.pair_button.configure(state="normal" if ready else "disabled")

    def _say_pair(self, text, bad=False):
        self.pair_result.set(text)
        self.pair_result_label.configure(style="Failed.TLabel" if bad else "Saved.TLabel")

    def _pair(self):
        self._stop_recording()
        self._say_pair("")
        self.pairing = True
        self._refresh()
        self.link.pair()

    def _slid(self, value):
        step = int(round(float(value) / 5)) * 5         # the slider moves in fives
        if not self.filling and step != self.brightness.get():
            self.brightness.set(step)

    def _say_save(self, text, bad=False):
        self.save_text.set(text)
        self.save_label.configure(style="Failed.TLabel" if bad else "Saved.TLabel")

    def _edited(self, *_):
        if not self.filling:
            self.dirty = True
            self._say_save("")

    def _fill(self, settings):
        self.filling = True
        for name, _ in BUTTONS:
            binding = getattr(settings, name)
            self.keys_text[name].set(keys.format_binding(binding.mods, binding.key))
            self.mode_text[name].set(MODES[1] if binding.tap else MODES[0])
        self.show_battery.set(settings.battery)
        self.spin.set(settings.spin)
        self.flip.set(settings.flip)
        self.led.set(settings.led is not False)
        level = 100 if settings.brightness is None else settings.brightness
        self.brightness.set(level)
        self.brightness_scale.state(["!disabled"])    # a disabled slider ignores being set
        self.brightness_scale.set(level)
        self.logo_text.set(LOGOS[1 if settings.logo else 0])
        self.filling = False
        self.dirty = False

    # ------------------------------------------------------------ settings
    def _save(self):
        bindings = {}
        for name, label in BUTTONS:
            try:
                mods, key = keys.parse_binding(self.keys_text[name].get())
            except ValueError as e:
                self._say_save(f"{label}: {e}", bad=True)
                return
            bindings[name] = dongle.Binding(mods, key, self.mode_text[name].get() == MODES[1])
        self._stop_recording()
        self.dirty = False
        self._say_save("Saving…")
        self.link.save(dongle.Settings(bindings["upper"], bindings["lower"], self.show_battery.get(),
                                       self.spin.get(), self.flip.get(),
                                       self.led.get() if self.has_led else None,
                                       self.brightness.get() if self.has_brightness else None,
                                       LOGOS.index(self.logo_text.get()) if self.has_logo else None))

    def _defaults(self):
        self._stop_recording()
        self.dirty = False
        self.link.restore_defaults()

    # ------------------------------------------------------------ record
    def _record(self, name):
        was = self.recorder and self.recorder[1] == name
        self._stop_recording()
        if was:
            return
        self.record_buttons[name].configure(text="Cancel")
        self._say_save("Press the keys, then let them go.")
        self.recorder = (Recorder(), name, time.monotonic() + RECORD_SECONDS)

    def _stop_recording(self):
        if self.recorder:
            recorder, name, _ = self.recorder
            self.recorder = None
            recorder.stop()
            self.record_buttons[name].configure(text="Record")
            self._say_save("")

    def _stop_if_unfocused(self):
        # never keep taking keys while the person is typing somewhere else
        if self.recorder and self.root.focus_displayof() is None:
            self._stop_recording()

    # ------------------------------------------------------------ firmware
    def _load(self):
        path = filedialog.askopenfilename(title="Load a firmware file", filetypes=[("Chirp firmware", "*.zip")])
        if not path:
            return
        try:
            self.firmware = flasher.load_package(path)
            self.progress_text.set(f"Loaded {Path(path).name}.")
        except flasher.FlashError as e:
            messagebox.showerror("Chirp", str(e))
        self._refresh()

    def _update(self, board):
        firmware = self.firmware[board]
        kept = " Your settings are kept." if board == "dongle" else ""
        if not messagebox.askokcancel(
                f"Update the {board}",
                f"Write version {firmware.version} to the {board}?{kept}\n\nIt takes under a minute. "
                "Don't unplug it until it says it is done."):
            return
        self._stop_recording()
        self.flashing = board
        self.indicators.show((AMBER, f"Updating the {board}…"))
        self.progress["value"] = 0
        self._refresh()

        def work():
            self.link.pause()
            try:
                flasher.flash(board, firmware, say=lambda t: self.flash_events.put(("say", t)),
                              progress=lambda p: self.flash_events.put(("progress", p)))
                self.flash_events.put(("done", f"The {board} now has version {firmware.version}."))
            except flasher.FlashError as e:
                self.flash_events.put(("failed", str(e)))
            finally:
                self.link.resume()

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------ events
    def _poll(self):
        changed = False
        while not self.link.events.empty():
            kind, value = self.link.events.get()
            if kind == "dongle":
                self.dongle_state = value
                changed = True
                if self.flashing:
                    pass                            # we closed the port ourselves
                elif value is None:
                    self.indicators.show((RED, "Dongle not found"))
                    self._say_pair("")
                elif value in ("checking", "old"):
                    self.indicators.show((GREEN, "Dongle connected"))
            elif kind == "handheld":
                self.handheld = value
                changed = True
            elif kind == "paired":
                self.pairing = False
                changed = True
                if isinstance(self.dongle_state, dict):     # its own answer follows in a moment
                    self.dongle_state = {**self.dongle_state, "pair": value}
                self._say_pair("Paired successfully. The two boards now share a new key.")
            elif kind == "pair_failed":
                self.pairing = False
                changed = True
                self._say_pair(value, bad=True)
            elif kind == "ports":
                handheld = [p for p, pid in value.items() if pid == dongle.PID_USB_JTAG]
                self.handheld_port = handheld[0] if handheld else None
                changed = True
            elif kind == "status" and self._connected():
                if self.dongle_state.get("pair") == "none":
                    heard = (AMBER, "Not paired: see the Pairing tab")
                elif value.get("linked"):
                    heard = (GREEN, "Handheld linked")
                else:
                    heard = (GRAY, "Handheld not heard")
                battery = value.get("battery", -1)
                self.indicators.show((GREEN, "Dongle connected"), heard, battery=battery if battery >= 0 else None)
            elif kind == "settings":
                self.has_led = value.led is not None
                self.has_brightness = value.brightness is not None
                self.has_logo = value.logo is not None
                changed = True
                if not self.dirty:
                    self._fill(value)
            elif kind == "saved":
                self._say_save("Saved to the dongle.")
            elif kind == "refused":
                self.dirty = True
                self._say_save(f"The dongle did not accept that: {value}", bad=True)

        while not self.flash_events.empty():
            kind, value = self.flash_events.get()
            if kind == "say":
                self.progress_text.set(value)
            elif kind == "progress":
                self.progress["value"] = value
            else:
                self.flashing = None
                self.indicators.show((GRAY, "Looking for the dongle…"))
                changed = True
                self.progress["value"] = 1.0 if kind == "done" else 0
                self.progress_text.set(value)
                if kind == "failed":
                    messagebox.showerror("Chirp", value)

        if self.recorder:
            recorder, name, until = self.recorder
            if recorder.result:
                mods, key = recorder.result
                self._stop_recording()
                self.keys_text[name].set(keys.format_binding(mods, key))
            elif time.monotonic() > until:
                self._stop_recording()
        if changed:
            self._refresh()
        self.root.after(100, self._poll)

    def _close(self):
        if self.flashing:
            messagebox.showwarning("Chirp", "A board is being updated. Wait until it is done.")
            return
        self._stop_recording()
        self.link.stop()
        self.root.destroy()


def self_check(report):
    """`--check FILE`: proves a built .exe has everything it needs, without touching any device."""
    from esptool.targets import ESP32S3ROM
    from esptool.loader import StubFlasher
    lines = []
    try:
        StubFlasher(ESP32S3ROM)
        lines.append("esptool stub: ok")
        for board, firmware in flasher.load_package(bundled_package()).items():
            lines.append(f"firmware {board}: {firmware.version}")
        lines.append("ports: " + str(dongle.ports()))
        root = tk.Tk()
        root.withdraw()
        root.iconbitmap(default=str(resource("chirp.ico")))
        tk.PhotoImage(master=root, file=str(resource("chirp-mark-40.png")))
        lines.append("window toolkit, icon and header picture: ok")
        root.destroy()
    except Exception as e:                          # report anything at all
        lines.append(f"FAILED: {type(e).__name__}: {e}")
    Path(report).write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_without_window(board, report):
    """`--update dongle|handheld FILE`: the same as the Update button, with no window. FILE gets the outcome."""
    lines = []
    try:
        firmware = flasher.load_package(bundled_package())[board]
        flasher.flash(board, firmware, say=lines.append, progress=lambda p: None)
        lines.append(f"done: the {board} has version {firmware.version}")
    except KeyError:
        lines.append(f"FAILED: no firmware for '{board}'")
    except flasher.FlashError as e:
        lines.append(f"FAILED: {e}")
    Path(report).write_text("\n".join(lines) + "\n", encoding="utf-8")


def pair_without_window(report):
    """`--pair FILE`: the same as the Pair button, with no window. FILE gets the outcome."""
    try:
        dongle_port = next(iter(dongle.ports(dongle.PID_DONGLE)), None)
        if not dongle_port:
            raise dongle.PairError("No dongle found.")
        handheld = next((p for p in dongle.ports(dongle.PID_USB_JTAG) if dongle.handheld_info(p)), None)
        if not handheld:
            raise dongle.PairError("No handheld answered. Plug it in by USB with its switch on.")
        with serial.Serial(dongle_port, 115200, timeout=0.1, write_timeout=1) as link:
            line = f"done: paired (key {dongle.pair_over(link, handheld)})"
    except (dongle.PairError, OSError, serial.SerialException) as e:
        line = f"FAILED: {e}"
    Path(report).write_text(line + "\n", encoding="utf-8")


def main():
    if "--uninstall" in sys.argv:
        import installer
        installer.main(sys.argv[1:])
        return
    if len(sys.argv) == 3 and sys.argv[1] == "--pair":
        pair_without_window(sys.argv[2])
        return
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        self_check(sys.argv[2])
        return
    if len(sys.argv) == 4 and sys.argv[1] == "--update":
        update_without_window(sys.argv[2], sys.argv[3])
        return
    sharp_text()
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
