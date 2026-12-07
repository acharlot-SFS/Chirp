"""Key names and the USB HID codes behind them. A binding is (modifier bits, key code), as the dongle stores it."""

# bit -> name, in the order they are written ("Ctrl + Win + Alt + Shift")
MODIFIERS = [
    (0x01, "Ctrl"), (0x10, "Right Ctrl"),
    (0x08, "Win"), (0x80, "Right Win"),
    (0x04, "Alt"), (0x40, "Right Alt"),
    (0x02, "Shift"), (0x20, "Right Shift"),
]

KEY_NAMES = {}
for _i, _c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
    KEY_NAMES[0x04 + _i] = _c
for _i, _c in enumerate("1234567890"):
    KEY_NAMES[0x1E + _i] = _c
KEY_NAMES.update({
    0x28: "Enter", 0x29: "Esc", 0x2A: "Backspace", 0x2B: "Tab", 0x2C: "Space",
    0x2D: "-", 0x2E: "=", 0x2F: "[", 0x30: "]", 0x31: "\\", 0x33: ";", 0x34: "'", 0x35: "`",
    0x36: ",", 0x37: ".", 0x38: "/", 0x39: "Caps Lock",
    0x46: "Print Screen", 0x47: "Scroll Lock", 0x48: "Pause", 0x49: "Insert", 0x4A: "Home",
    0x4B: "Page Up", 0x4C: "Delete", 0x4D: "End", 0x4E: "Page Down",
    0x4F: "Right", 0x50: "Left", 0x51: "Down", 0x52: "Up",
    0x53: "Num Lock", 0x54: "Num Slash", 0x55: "Num Star", 0x56: "Num Minus", 0x57: "Num Plus",
    0x58: "Num Enter", 0x62: "Num 0", 0x63: "Num Period", 0x65: "Menu",
})
for _i in range(9):
    KEY_NAMES[0x59 + _i] = f"Num {_i + 1}"
for _i in range(12):
    KEY_NAMES[0x3A + _i] = f"F{_i + 1}"
    KEY_NAMES[0x68 + _i] = f"F{_i + 13}"

PRESETS = ["Win + Alt", "Ctrl + Win", "Right Ctrl", "Right Alt", "Ctrl + Shift + Space",
           "Enter", "Space", "F13", "F14", "None"]

_MOD_BY_NAME = {name.lower(): bit for bit, name in MODIFIERS}
_MOD_BY_NAME.update({
    "control": 0x01, "left ctrl": 0x01, "lctrl": 0x01, "rctrl": 0x10, "right control": 0x10,
    "windows": 0x08, "left win": 0x08, "lwin": 0x08, "rwin": 0x80, "cmd": 0x08, "meta": 0x08,
    "left alt": 0x04, "lalt": 0x04, "option": 0x04, "ralt": 0x40, "altgr": 0x40,
    "left shift": 0x02, "lshift": 0x02, "rshift": 0x20,
})
_KEY_BY_NAME = {name.lower(): code for code, name in KEY_NAMES.items()}
_KEY_BY_NAME.update({
    "return": 0x28, "escape": 0x29, "spacebar": 0x2C, "del": 0x4C, "ins": 0x49,
    "pgup": 0x4B, "pageup": 0x4B, "pgdn": 0x4E, "pagedown": 0x4E, "prtsc": 0x46, "printscreen": 0x46,
    "right arrow": 0x4F, "left arrow": 0x50, "down arrow": 0x51, "up arrow": 0x52, "capslock": 0x39,
})


def format_binding(mods, key):
    parts = [name for bit, name in MODIFIERS if mods & bit]
    if key:
        parts.append(KEY_NAMES.get(key, f"0x{key:02X}"))
    return " + ".join(parts) if parts else "None"


def parse_binding(text):
    """'Ctrl + Shift + D' -> (0x03, 0x07). Raises ValueError with a message meant for the user."""
    text = text.strip()
    if not text or text.lower() == "none":
        return 0, 0
    mods, key = 0, 0
    for part in text.split("+"):
        name = " ".join(part.split()).lower()
        if not name:
            raise ValueError("There is a + with no key next to it.")
        if name in _MOD_BY_NAME:
            mods |= _MOD_BY_NAME[name]
            continue
        if name in _KEY_BY_NAME:
            code = _KEY_BY_NAME[name]
        elif name.startswith("0x"):
            try:
                code = int(name, 16)
            except ValueError:
                code = 0
            if not 0x04 <= code <= 0xA4:
                raise ValueError(f"'{part.strip()}' is not a key code.")
        else:
            raise ValueError(f"'{part.strip()}' is not a key name.")
        if key:
            raise ValueError("Only one key besides Ctrl, Shift, Alt and Win.")
        key = code
    return mods, key


# ---------------------------------------------------------------- Windows virtual-key codes (for "Record")
VK_MODIFIERS = {
    0xA2: 0x01, 0xA3: 0x10, 0xA0: 0x02, 0xA1: 0x20, 0xA4: 0x04, 0xA5: 0x40, 0x5B: 0x08, 0x5C: 0x80,
    0x11: 0x01, 0x10: 0x02, 0x12: 0x04,
}

_VK_KEYS = {
    0x0D: 0x28, 0x1B: 0x29, 0x08: 0x2A, 0x09: 0x2B, 0x20: 0x2C,
    0xBD: 0x2D, 0xBB: 0x2E, 0xDB: 0x2F, 0xDD: 0x30, 0xDC: 0x31, 0xBA: 0x33, 0xDE: 0x34, 0xC0: 0x35,
    0xBC: 0x36, 0xBE: 0x37, 0xBF: 0x38, 0x14: 0x39,
    0x2C: 0x46, 0x91: 0x47, 0x13: 0x48, 0x2D: 0x49, 0x24: 0x4A, 0x21: 0x4B, 0x2E: 0x4C, 0x23: 0x4D,
    0x22: 0x4E, 0x27: 0x4F, 0x25: 0x50, 0x28: 0x51, 0x26: 0x52,
    0x90: 0x53, 0x6F: 0x54, 0x6A: 0x55, 0x6D: 0x56, 0x6B: 0x57, 0x60: 0x62, 0x6E: 0x63, 0x5D: 0x65,
}
for _i in range(26):
    _VK_KEYS[0x41 + _i] = 0x04 + _i
for _i in range(9):
    _VK_KEYS[0x31 + _i] = 0x1E + _i
    _VK_KEYS[0x61 + _i] = 0x59 + _i
_VK_KEYS[0x30] = 0x27
for _i in range(12):
    _VK_KEYS[0x70 + _i] = 0x3A + _i
    _VK_KEYS[0x7C + _i] = 0x68 + _i


def vk_to_key(vk, extended=False):
    """Windows virtual key -> HID key code, or 0 if the dongle has no such key."""
    if vk == 0x0D and extended:
        return 0x58                 # the number pad's Enter
    return _VK_KEYS.get(vk, 0)
