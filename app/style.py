"""The look: the icon's dark and amber, on a light or a dark page, whichever Windows is set to. Shared by the app
and its setup."""
import ctypes
import os
import tkinter as tk
import tkinter.font as tkfont
import winreg
from tkinter import ttk

from winicon import resource

INK, AMBER, AMBER_DEEP = "#1b1b20", "#ffc247", "#edaa1f"    # the icon's colours; the top band is INK in both themes
ON_INK, ON_INK_MUTED = "#f2f1ee", "#a9a9b2"
GOOD, WARN, BAD, OFF = "#3bbb60", "#ffc247", "#ef5248", "#6f707a"          # the lamps on the band

LIGHT = dict(page="#ffffff", soft="#f4f3ef", line="#dedcd5", text="#222228", muted="#6c6c74", disabled="#a5a4aa",
             field="#ffffff", button="#ffffff", hover="#f4f3ef", press="#e9e7e0", edge="#c9c7bf",
             box_edge="#b9b7af", tick_off="#8d8c92", knob_off="#c6c4bc", saved="#1b7a34", failed="#b3261e")
DARK = dict(page="#26262c", soft="#303037", line="#42424c", text="#ececf0", muted="#a8a8b2", disabled="#6e6e78",
            field="#2e2e35", button="#33333b", hover="#3d3d46", press="#484852", edge="#5b5b66",
            box_edge="#72727d", tick_off="#9a9aa3", knob_off="#55555f", saved="#74d98f", failed="#ff8d83")


def unit(widget):
    """One pixel of an unscaled screen, in this screen's pixels."""
    return widget.winfo_fpixels("1i") / 96


def system_is_dark():
    """Whether Windows is set to dark for apps. CHIRP_THEME=dark or light overrides it, for trying the other."""
    forced = os.environ.get("CHIRP_THEME")
    if forced:
        return forced == "dark"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


# ------------------------------------------------------------------ the parts the toolkit draws poorly
def _picture(master, width, height, colour_at, image=None):
    """A small picture drawn in code, its edges smoothed by sampling every pixel 4 x 4 times. colour_at(x, y) is
    given the position in pixels. Drawing into an existing picture changes it wherever it is shown."""
    image = image or tk.PhotoImage(master=master, width=width, height=height)
    rows = []
    for py in range(height):
        row = []
        for px in range(width):
            samples = [colour_at(px + (i + 0.5) / 4, py + (j + 0.5) / 4) for i in range(4) for j in range(4)]
            row.append("#" + "".join("%02x" % (sum(int(c[k:k + 2], 16) for c in samples) // 16) for k in (1, 3, 5)))
        rows.append("{" + " ".join(row) + "}")
    image.put(" ".join(rows))
    return image


def _tick_box(size, page, fill, edge, tick):
    radius, border = size * 0.22, size * 0.09
    marks = [((0.24, 0.52), (0.43, 0.70)), ((0.43, 0.70), (0.77, 0.32))]

    def away(x, y, a, b):
        ax, ay, bx, by = a[0] * size, a[1] * size, b[0] * size, b[1] * size
        k = max(0.0, min(1.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
        return ((x - ax - k * (bx - ax)) ** 2 + (y - ay - k * (by - ay)) ** 2) ** 0.5

    def colour(x, y):
        # distance outside a rounded square: negative inside it
        dx, dy = abs(x - size / 2) - (size / 2 - radius), abs(y - size / 2) - (size / 2 - radius)
        outside = (max(dx, 0) ** 2 + max(dy, 0) ** 2) ** 0.5 + min(max(dx, dy), 0) - radius
        if outside > 0:
            return page
        if tick and min(away(x, y, a, b) for a, b in marks) < size * 0.07:
            return tick
        return edge if outside > -border else fill

    return colour


def _knob(size, page, fill, edge):
    def colour(x, y):
        r = ((x - size / 2) ** 2 + (y - size / 2) ** 2) ** 0.5
        return page if r > size / 2 else edge if r > size / 2 - size * 0.09 else fill

    return colour


def _custom_parts(root, s, c, u):
    """Draws the tick box and the slider in the theme's colours, and the first time puts them to use."""
    box, knob, line, page = round(16 * u), round(17 * u), max(2, round(4 * u)), c["page"]
    drawings = {
        "off": (box, box, _tick_box(box, page, c["field"], c["box_edge"], None)),
        "on": (box, box, _tick_box(box, page, AMBER, AMBER_DEEP, INK)),
        "off_disabled": (box, box, _tick_box(box, page, c["soft"], c["line"], None)),
        "on_disabled": (box, box, _tick_box(box, page, c["line"], c["line"], c["tick_off"])),
        "knob": (knob, knob, _knob(knob, page, AMBER, AMBER_DEEP)),
        "knob_disabled": (knob, knob, _knob(knob, page, c["line"], c["knob_off"])),
        "line": (3 * line, knob, lambda x, y: c["line"] if abs(y - knob / 2) <= line / 2 else page),
    }
    pictures = getattr(root, "chirp_pictures", {})
    for name, (width, height, colour_at) in drawings.items():
        pictures[name] = _picture(root, width, height, colour_at, pictures.get(name))
    root.chirp_pictures = pictures              # Tk forgets pictures nothing holds on to
    if "Chirp.indicator" in s.element_names():
        return
    s.element_create("Chirp.indicator", "image", pictures["off"],
                     ("disabled", "selected", pictures["on_disabled"]), ("selected", pictures["on"]),
                     ("disabled", pictures["off_disabled"]), width=box + round(8 * u), sticky="w")
    s.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("Chirp.indicator", {"side": "left", "sticky": ""}),
        ("Checkbutton.label", {"side": "left", "sticky": "w"})]})])
    s.element_create("Chirp.trough", "image", pictures["line"], border=(line, 0), sticky="ew")
    s.element_create("Chirp.slider", "image", pictures["knob"], ("disabled", pictures["knob_disabled"]), sticky="")
    s.layout("Horizontal.TScale", [("Chirp.trough", {"sticky": "nswe", "children": [
        ("Chirp.slider", {"side": "left", "sticky": ""})]})])


def _title_bar(root, dark):
    """Windows' own title bar has to be told separately."""
    try:
        user32, dwmapi = ctypes.WinDLL("user32"), ctypes.WinDLL("dwmapi")
        user32.GetAncestor.restype = ctypes.c_void_p
        user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p] + [ctypes.c_int] * 4 + [ctypes.c_uint]
        dwmapi.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        root.update_idletasks()
        window = user32.GetAncestor(root.winfo_id(), 2)
        on = ctypes.c_int(int(dark))
        dwmapi.DwmSetWindowAttribute(window, 20, ctypes.byref(on), ctypes.sizeof(on))      # dark title bar
        user32.SetWindowPos(window, None, 0, 0, 0, 0, 0x0037)      # redraw the frame, change nothing else
    except (AttributeError, OSError):
        pass


def _recolour_lists(widget, c):
    """The drop-down lists of boxes that already exist keep their old colours unless told."""
    for child in widget.winfo_children():
        if isinstance(child, ttk.Combobox):
            popdown = child.tk.call("ttk::combobox::PopdownWindow", child)
            child.tk.call(f"{popdown}.f.l", "configure", "-background", c["field"], "-foreground", c["text"])
        _recolour_lists(child, c)


def _paint(root, dark):
    c = DARK if dark else LIGHT
    root.chirp_dark = dark
    root.configure(background=c["page"])
    u = unit(root)
    s = ttk.Style(root)
    s.theme_use("clam")
    _custom_parts(root, s, c, u)
    s.configure(".", background=c["page"], foreground=c["text"], bordercolor=c["line"], lightcolor=c["page"],
                darkcolor=c["page"], troughcolor=c["soft"], focuscolor=c["page"], selectbackground=AMBER,
                selectforeground=INK, fieldbackground=c["field"], insertcolor=c["text"])
    s.map(".", foreground=[("disabled", c["disabled"])])

    pad = (int(12 * u), int(2 * u))
    s.configure("TButton", padding=pad, anchor="center", width=-9)
    s.configure("Accent.TButton", font=("Segoe UI Semibold", 10), padding=pad, foreground=INK)
    for option in ("background", "lightcolor", "darkcolor"):
        s.configure("TButton", **{option: c["button"]})
        s.map("TButton", **{option: [("disabled", c["page"]), ("pressed", c["press"]), ("active", c["hover"])]})
    for option in ("background", "bordercolor", "lightcolor", "darkcolor"):
        s.configure("Accent.TButton", **{option: AMBER})
        s.map("Accent.TButton", **{option: [("disabled", c["soft"]), ("pressed", AMBER_DEEP), ("active", AMBER_DEEP)]})
    s.map("TButton", bordercolor=[("focus", AMBER), ("active", c["edge"])])
    s.map("Accent.TButton", foreground=[("disabled", c["disabled"])])

    s.map("TCheckbutton", background=[("active", c["page"])])

    s.configure("TCombobox", background=c["button"], foreground=c["text"], arrowcolor=c["text"],
                arrowsize=int(13 * u), padding=(int(6 * u), int(3 * u)))
    s.map("TCombobox", bordercolor=[("focus", AMBER)], arrowcolor=[("disabled", c["disabled"])],
          background=[("disabled", c["soft"]), ("active", c["hover"])],
          fieldbackground=[("disabled", c["soft"]), ("readonly", c["field"])],
          selectbackground=[("readonly", c["field"])], selectforeground=[("readonly", c["text"])])
    for option, colour in (("background", c["field"]), ("foreground", c["text"]), ("selectBackground", AMBER),
                           ("selectForeground", INK)):
        root.option_add(f"*TCombobox*Listbox.{option}", colour)
    _recolour_lists(root, c)

    s.configure("Horizontal.TProgressbar", background=AMBER, troughcolor=c["soft"], bordercolor=c["line"],
                lightcolor=AMBER, darkcolor=AMBER)

    s.configure("Heading.TLabel", font=("Segoe UI Semibold", 11))
    s.configure("Tab.TLabel", font=("Segoe UI", 10), foreground=c["muted"])
    s.configure("TabOn.TLabel", font=("Segoe UI Semibold", 10), foreground=c["text"])
    s.configure("Muted.TLabel", foreground=c["muted"])
    s.configure("Saved.TLabel", foreground=c["saved"])
    s.configure("Failed.TLabel", foreground=c["failed"])
    s.configure("Rule.TFrame", background=c["line"])
    s.configure("TabLine.TFrame", background=c["page"])
    s.configure("Amber.TFrame", background=AMBER)
    _title_bar(root, dark)


def apply(root):
    """Style every widget the way Windows is set, and keep following if that changes. Call once, right after
    creating the window."""
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
        tkfont.nametofont(name).configure(family="Segoe UI", size=10)
    _paint(root, system_is_dark())

    def follow():
        if system_is_dark() != root.chirp_dark:
            _paint(root, not root.chirp_dark)
        root.chirp_follow = root.after(1500, follow)

    def stop(event):
        if event.widget is root:
            root.after_cancel(root.chirp_follow)

    root.chirp_follow = root.after(1500, follow)
    root.bind("<Destroy>", stop, add="+")


# ------------------------------------------------------------------ pieces of the layout
def heading(parent, text):
    """A section's name, with a short amber mark before it."""
    u = unit(parent)
    row = ttk.Frame(parent)
    ttk.Frame(row, width=int(4 * u), height=int(15 * u), style="Amber.TFrame").pack(side="left", padx=(0, int(8 * u)))
    ttk.Label(row, text=text, style="Heading.TLabel").pack(side="left")
    return row


class Header(tk.Frame):
    """The dark band at the top: the mark and the name, with room on the right."""

    def __init__(self, parent, title):
        super().__init__(parent, background=INK)
        u = unit(parent)
        size = min((32, 40, 48, 64), key=lambda s: abs(s - 32 * u))
        self.mark = tk.PhotoImage(master=self, file=str(resource(f"chirp-mark-{size}.png")))
        tk.Label(self, image=self.mark, background=INK, borderwidth=0).pack(
            side="left", padx=(int(14 * u), int(8 * u)), pady=int(10 * u))
        tk.Label(self, text=title, background=INK, foreground=ON_INK, font=("Segoe UI Semibold", 15)).pack(side="left")


class Tabs(ttk.Frame):
    """Tab names in a row, with an amber line under the open one. pages[i] is the frame for the i-th name."""

    def __init__(self, parent, titles, on_change=lambda: None):
        super().__init__(parent)
        u = unit(parent)
        self.on_change = on_change
        self.names, self.lines, self.pages = [], [], []
        self.columnconfigure(0, weight=1)
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="w")
        ttk.Frame(self, height=1, style="Rule.TFrame").grid(row=1, column=0, sticky="ew")
        for index, title in enumerate(titles):
            cell = ttk.Frame(bar)
            cell.pack(side="left", padx=(0, int(22 * u)))
            name = ttk.Label(cell, text=title, style="Tab.TLabel", cursor="hand2", takefocus=True)
            name.pack()
            line = ttk.Frame(cell, height=int(3 * u), style="TabLine.TFrame")
            line.pack(fill="x", pady=(int(5 * u), 0))
            for event in ("<Button-1>", "<Return>", "<space>"):
                name.bind(event, lambda e, i=index: self.select(i))
            page = ttk.Frame(self, padding=(0, int(14 * u), 0, 0))
            page.grid(row=2, column=0, sticky="nsew")
            page.columnconfigure(0, weight=1)
            self.names.append(name)
            self.lines.append(line)
            self.pages.append(page)
        self.select(0)

    def select(self, index):
        for i, (name, line, page) in enumerate(zip(self.names, self.lines, self.pages)):
            chosen = i == index
            name.configure(style="TabOn.TLabel" if chosen else "Tab.TLabel")
            line.configure(style="Amber.TFrame" if chosen else "TabLine.TFrame")
            if chosen:
                page.tkraise()
        self.current = index
        self.on_change()
