"""Files that travel with the app, and the window and taskbar icon. Shared by the app and its setup."""
import ctypes
import sys
import tkinter as tk
from pathlib import Path


def resource(name):
    """A file that travels with the program: inside the built one, or beside the source."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / name


def set_icon(root):
    """Hand Windows the icon at exactly the sizes it shows. Left to itself Tk scales a small image up, which looks
    soft on the taskbar and in the title bar."""
    path = str(resource("chirp.ico"))
    try:
        root.iconbitmap(default=path)           # "default" covers the dialogs
    except tk.TclError:
        return                                  # not worth failing to start over
    try:
        user32 = ctypes.WinDLL("user32")        # our own copy, so the argument types below affect nobody else
        user32.GetAncestor.restype = user32.LoadImageW.restype = ctypes.c_void_p
        user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        user32.GetDpiForWindow.argtypes = [ctypes.c_void_p]
        user32.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_uint]
        user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
        root.update_idletasks()
        window = user32.GetAncestor(root.winfo_id(), 2)         # the frame around Tk's own window
        dpi = user32.GetDpiForWindow(window) or 96
        for which, unscaled in ((0, 16), (1, 24)):              # title bar; taskbar and Alt+Tab
            size = unscaled * dpi // 96
            icon = user32.LoadImageW(None, path, 1, size, size, 0x10)       # an icon, from a file
            if icon:
                user32.SendMessageW(window, 0x80, which, icon)  # WM_SETICON
    except (AttributeError, OSError):
        pass                                                    # the soft one is still there


def sharp_text():
    """Tell Windows not to stretch the window on scaled screens."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
