"""'Record': listens for the next key combination pressed on the PC's keyboard.

Windows only. While recording, a low-level keyboard hook takes the key presses so that, for example, the Win
key does not open the Start menu. The hook exists only while recording; nothing is stored or sent anywhere.
"""
import ctypes
import threading
from ctypes import wintypes

from keys import VK_MODIFIERS, vk_to_key


class Chord:
    """Builds a binding from key-down and key-up events. Finished when everything is let go again."""

    def __init__(self):
        self.down = {}          # virtual key -> modifier bit (0 for an ordinary key)
        self.mods = 0
        self.key = 0
        self.done = False

    def press(self, vk, extended=False):
        bit = VK_MODIFIERS.get(vk, 0)
        self.down[vk] = bit
        if self.key:
            return              # the combination is already decided
        if bit:
            self.mods |= bit
        else:
            code = vk_to_key(vk, extended)
            if code:
                self.key = code
                self.mods = 0
                for held in self.down.values():     # only the modifiers held right now go with it
                    self.mods |= held

    def release(self, vk):
        self.down.pop(vk, None)
        if not self.down and (self.mods or self.key):
            self.done = True


WH_KEYBOARD_LL = 13
WM_QUIT = 0x0012
KEY_DOWN = (0x0100, 0x0104)
KEY_UP = (0x0101, 0x0105)


class _KeyInfo(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class Recorder:
    def __init__(self):
        self.result = None      # (mods, key) once a combination has been pressed
        self._thread_id = 0
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(2)

    def stop(self):
        if self._thread.is_alive():
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
            self._thread.join(1)

    def _run(self):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        hook_proc = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, hook_proc, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]

        chord = Chord()

        def on_key(code, wparam, lparam):
            if code == 0:
                info = _KeyInfo.from_address(lparam)
                if wparam in KEY_DOWN:
                    chord.press(info.vkCode, bool(info.flags & 1))
                    return 1
                # let go of a key we never took (it was down before recording began): Windows must see that
                if wparam in KEY_UP and info.vkCode in chord.down:
                    chord.release(info.vkCode)
                    if chord.done and self.result is None:
                        self.result = (chord.mods, chord.key)
                        user32.PostQuitMessage(0)
                    return 1
            return user32.CallNextHookEx(None, code, wparam, lparam)

        callback = hook_proc(on_key)
        message = wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)       # create this thread's message queue
        self._thread_id = kernel32.GetCurrentThreadId()
        hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, callback, kernel32.GetModuleHandleW(None), 0)
        self._ready.set()
        if not hook:
            return
        try:
            while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
                pass
        finally:
            user32.UnhookWindowsHookEx(hook)
