"""Installs Chirp for this user, updates it, and takes it away again. No administrator is needed.

The release file, Chirp-Setup-<version>.exe, is this module with the whole app packed inside it. The installed app
runs the same module for "--uninstall", which is what Settings > Apps calls.

    Chirp-Setup-<version>.exe [--quiet]         install or update
    Chirp.exe --uninstall [--quiet]             remove

Setting CHIRP_SETUP_SANDBOX to a folder puts everything there instead, under other names, to try the installer
without touching a real installation.
"""
import ctypes
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import winreg
import zipfile
from ctypes import wintypes
from pathlib import Path
from tkinter import ttk

import style
from winicon import resource, set_icon, sharp_text

PUBLISHER = "acharlot-SFS"
UNINSTALL_ROOT = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"


class SetupProblem(Exception):
    """The message is meant for the user."""


class Place:
    """Where an installation goes."""

    def __init__(self):
        sandbox = os.environ.get("CHIRP_SETUP_SANDBOX")
        if sandbox:
            root = Path(sandbox).resolve()
            self.folder = root / "app"
            self.shortcut = root / "Chirp.lnk"
            self.key = UNINSTALL_ROOT + r"\ChirpSandbox"
            self.display = "Chirp (sandbox)"
        else:
            self.folder = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Chirp"
            self.shortcut = Path(os.environ["APPDATA"]) / r"Microsoft\Windows\Start Menu\Programs\Chirp.lnk"
            self.key = UNINSTALL_ROOT + r"\Chirp"
            self.display = "Chirp"
        self.program = self.folder / "Chirp.exe"


def this_version():
    for path in (resource("version.txt"), Path(__file__).parent.parent / "firmware" / "VERSION"):
        if path.exists():
            return path.read_text(encoding="ascii").strip()
    return "0.0.0"


def installed_version(place):
    """The version already installed, or None."""
    if not place.program.exists():
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, place.key) as key:
            return winreg.QueryValueEx(key, "DisplayVersion")[0]
    except OSError:
        return "an unknown version"


# ------------------------------------------------------------------ a running copy
def running(program):
    """Process ids of other processes running exactly this file."""
    kernel32, psapi = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                    ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    ids, used = (wintypes.DWORD * 8192)(), wintypes.DWORD()
    psapi.EnumProcesses(ids, ctypes.sizeof(ids), ctypes.byref(used))
    wanted, found = os.path.normcase(str(program)), []
    for pid in ids[:used.value // ctypes.sizeof(wintypes.DWORD)]:
        process = kernel32.OpenProcess(0x1000, False, pid)         # may ask about it
        if not process:
            continue
        name, length = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
        if (kernel32.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(length))
                and os.path.normcase(name.value) == wanted and pid != os.getpid()):
            found.append(pid)
        kernel32.CloseHandle(process)
    return found


def close_running(program, seconds=12):
    """Ask a running copy to close, the way its X button does. It is never killed: it may be updating a board."""
    pids = set(running(program))
    if not pids:
        return
    user32 = ctypes.WinDLL("user32")
    each = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def ask(window, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(wintypes.HWND(window)):
            user32.PostMessageW(wintypes.HWND(window), 0x0010, 0, 0)        # WM_CLOSE
        return True

    user32.EnumWindows(each(ask), 0)
    end = time.monotonic() + seconds
    while running(program):
        if time.monotonic() > end:
            raise SetupProblem("Chirp is still open. Close it, then try again.")
        time.sleep(0.3)


# ------------------------------------------------------------------ install and uninstall
def _retry(action):
    """A file can stay held for a moment after its program ends."""
    for attempt in range(20):
        try:
            return action()
        except OSError:
            if attempt == 19:
                raise
            time.sleep(0.25)


def _make_shortcut(place):
    def quoted(text):
        return "'" + str(text).replace("'", "''") + "'"

    script = (f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut({quoted(place.shortcut)}); "
              f"$s.TargetPath = {quoted(place.program)}; $s.WorkingDirectory = {quoted(place.folder)}; "
              "$s.Description = 'Settings for the Chirp handheld microphone'; $s.Save()")
    place.shortcut.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW, timeout=60)
    if result.returncode or not place.shortcut.exists():
        raise SetupProblem("Chirp was copied, but its Start menu entry could not be made.")


def _register(place, version):
    """What lists Chirp under Settings > Apps, with its Uninstall button."""
    size = sum(f.stat().st_size for f in place.folder.rglob("*") if f.is_file())
    values = {
        "DisplayName": place.display, "DisplayVersion": version, "Publisher": PUBLISHER,
        "DisplayIcon": str(place.program), "InstallLocation": str(place.folder),
        "UninstallString": f'"{place.program}" --uninstall',
        "QuietUninstallString": f'"{place.program}" --uninstall --quiet',
        "NoModify": 1, "NoRepair": 1, "EstimatedSize": size // 1024,
    }
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, place.key) as key:
        for name, value in values.items():
            kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
            winreg.SetValueEx(key, name, 0, kind, value)


def install(place, version, payload, step=lambda text: None):
    """Put the app in `payload` (a zip) on the computer, over an older copy if there is one."""
    step("Getting ready")
    arriving = place.folder.with_name(place.folder.name + ".new")
    previous = place.folder.with_name(place.folder.name + ".old")
    shutil.rmtree(arriving, ignore_errors=True)
    # unpacked beside the old copy first, so a failure leaves that one as it was
    with zipfile.ZipFile(payload) as z:
        z.extractall(arriving)
    if not (arriving / "Chirp.exe").exists():
        raise SetupProblem("This setup file is damaged. Download it again.")
    if running(place.program):
        step("Closing Chirp")
        close_running(place.program)
    step("Putting Chirp in place")
    shutil.rmtree(previous, ignore_errors=True)
    if place.folder.exists():
        _retry(lambda: place.folder.rename(previous))
    _retry(lambda: arriving.rename(place.folder))
    shutil.rmtree(previous, ignore_errors=True)
    step("Adding Chirp to Start and to Apps")
    _make_shortcut(place)
    _register(place, version)


def uninstall(place, step=lambda text: None):
    """Remove the app, its Start menu entry and its listing. Nothing of the user's is kept on the PC: the button
    and screen settings live on the dongle."""
    step("Closing Chirp")
    close_running(place.program)
    step("Removing Chirp")
    place.shortcut.unlink(missing_ok=True)
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, place.key)
    except FileNotFoundError:
        pass
    if not place.program.exists():
        return
    if os.path.normcase(sys.executable) == os.path.normcase(str(place.program)):
        # a running program cannot delete itself, so Windows' command prompt does it after a pause
        subprocess.Popen(f'cmd /d /c ping 127.0.0.1 -n 4 >nul & rmdir /s /q "{place.folder}"',
                         creationflags=subprocess.CREATE_NO_WINDOW, cwd=os.environ["SystemRoot"])
    else:
        _retry(lambda: shutil.rmtree(place.folder))


# ------------------------------------------------------------------ the window
class SetupWindow:
    def __init__(self, root, title, text, go, work, done_title, done_text, then=None, then_label="Close"):
        self.root, self.work, self.done = root, work, (done_title, done_text, then, then_label)
        self.events = queue.Queue()
        root.title("Chirp setup")
        root.resizable(False, False)
        style.apply(root)
        u = style.unit(root)
        style.Header(root, "Chirp setup").grid(row=0, column=0, sticky="ew")
        page = ttk.Frame(root, padding=(int(20 * u), int(18 * u), int(20 * u), int(18 * u)))
        page.grid(row=1, column=0, sticky="nsew")
        self.title = ttk.Label(page, text=title, style="Heading.TLabel")
        self.title.grid(row=0, column=0, columnspan=2, sticky="w")
        self.text = ttk.Label(page, text=text, wraplength=int(400 * u), justify="left")
        self.text.grid(row=1, column=0, columnspan=2, sticky="w", pady=(int(8 * u), 0))
        self.status = ttk.Label(page, text="", style="Muted.TLabel", wraplength=int(400 * u))
        self.status.grid(row=2, column=0, columnspan=2, sticky="w", pady=(int(12 * u), int(8 * u)))
        page.columnconfigure(0, minsize=int(300 * u), weight=1)
        self.cancel = ttk.Button(page, text="Cancel", command=root.destroy)
        self.cancel.grid(row=3, column=0, sticky="e", padx=(0, int(8 * u)))
        self.primary = ttk.Button(page, text=go, command=self._start, style="Accent.TButton")
        self.primary.grid(row=3, column=1, sticky="e")
        self.busy = False
        root.protocol("WM_DELETE_WINDOW", lambda: None if self.busy else root.destroy())
        set_icon(root)

    def _start(self):
        self.busy = True
        self.primary.state(["disabled"])
        self.cancel.state(["disabled"])

        def job():
            try:
                self.work(lambda text: self.events.put(("step", text)))
                self.events.put(("done", None))
            except SetupProblem as e:
                self.events.put(("failed", str(e)))
            except Exception as e:                              # say anything at all rather than just vanish
                self.events.put(("failed", f"Something went wrong: {e}"))

        threading.Thread(target=job, daemon=True).start()
        self.root.after(100, self._poll)

    def _poll(self):
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == "step":
                self.status.configure(text=value + "…", style="Muted.TLabel")
                continue
            self.busy = False
            self.primary.state(["!disabled"])
            if kind == "failed":
                self.status.configure(text=value, style="Failed.TLabel")
                self.primary.configure(text="Try again")
                self.cancel.state(["!disabled"])
                return
            title, text, then, label = self.done
            self.title.configure(text=title)
            self.text.configure(text=text)
            self.status.configure(text="")

            def finish():
                if then:
                    then()
                self.root.destroy()

            self.primary.configure(text=label, command=finish)
            self.cancel.configure(text="Close")
            if then:
                self.cancel.state(["!disabled"])
            else:
                self.cancel.grid_remove()
            return
        self.root.after(100, self._poll)


def install_window(root, place, payload):
    version, had = this_version(), installed_version(place)
    if had is None:
        title, text, go = f"Install Chirp {version}", \
            "Settings and firmware updates for your Chirp handheld microphone.\n\nInstalled for you only, with an " \
            "entry in the Start menu.", "Install"
    elif had == version:
        title, text, go = f"Chirp {version} is installed", "You can install it again over itself.", "Reinstall"
    else:
        title, text, go = f"Update Chirp to {version}", \
            f"You have {had}. Chirp is closed if it is open, and replaced.", "Update"

    def open_it():
        subprocess.Popen([str(place.program)], cwd=str(place.folder))

    return SetupWindow(root, title, text, go, lambda step: install(place, version, payload, step),
                       "Chirp is installed", "You will find it in the Start menu.", open_it, "Open Chirp now")


def uninstall_window(root, place):
    return SetupWindow(root, "Uninstall Chirp",
                       "Chirp is closed and removed from this computer.\n\nYour button and screen settings are kept "
                       "on the dongle, so they stay.", "Uninstall", lambda step: uninstall(place, step),
                       "Chirp has been removed", "")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    place, removing = Place(), "--uninstall" in argv
    payload = resource("payload.zip")
    if not removing and not payload.exists():
        sys.exit("This copy is not a setup: build one with build.ps1.")
    if "--quiet" in argv:
        try:
            uninstall(place) if removing else install(place, this_version(), payload)
        except Exception:
            sys.exit(1)
        return
    sharp_text()
    root = tk.Tk()
    uninstall_window(root, place) if removing else install_window(root, place, payload)
    root.mainloop()


if __name__ == "__main__":
    main()
