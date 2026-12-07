"""Checks that need no hardware:  python test_app.py"""
import os
import tempfile
import unittest
import winreg
import zipfile
from pathlib import Path
from unittest import mock

import dongle
import flasher
import installer
import keys
from recorder import Chord


class Keys(unittest.TestCase):
    def test_defaults_read_as_expected(self):
        self.assertEqual(keys.format_binding(0x0C, 0), "Win + Alt")
        self.assertEqual(keys.format_binding(0, 0x28), "Enter")
        self.assertEqual(keys.format_binding(0, 0), "None")

    def test_round_trip(self):
        for mods in (0, 0x01, 0x0C, 0x10, 0x40, 0x0F):
            for code in [0, *keys.KEY_NAMES]:
                self.assertEqual(keys.parse_binding(keys.format_binding(mods, code)), (mods, code))

    def test_typing_is_forgiving(self):
        self.assertEqual(keys.parse_binding("control+SHIFT +  d"), (0x03, 0x07))
        self.assertEqual(keys.parse_binding("right ctrl"), (0x10, 0))
        self.assertEqual(keys.parse_binding("Right"), (0, 0x4F))
        self.assertEqual(keys.parse_binding("f13"), (0, 0x68))
        self.assertEqual(keys.parse_binding(""), (0, 0))

    def test_mistakes_are_refused(self):
        for text in ("Ctrl +", "Banana", "A + B", "0xFF"):
            with self.assertRaises(ValueError, msg=text):
                keys.parse_binding(text)


class Recording(unittest.TestCase):
    def play(self, *events):
        chord = Chord()
        for kind, vk in events:
            chord.press(vk) if kind == "down" else chord.release(vk)
        return chord

    def test_modifiers_only(self):
        chord = self.play(("down", 0x5B), ("down", 0xA4), ("up", 0xA4))
        self.assertFalse(chord.done)
        chord.release(0x5B)
        self.assertTrue(chord.done)
        self.assertEqual((chord.mods, chord.key), (0x0C, 0))

    def test_combination_uses_what_is_held(self):
        chord = self.play(("down", 0xA2), ("up", 0xA2))
        self.assertEqual((chord.mods, chord.key), (0x01, 0))
        chord = self.play(("down", 0xA0), ("down", 0xA2), ("up", 0xA0), ("down", 0x44), ("up", 0x44), ("up", 0xA2))
        self.assertEqual((chord.mods, chord.key), (0x01, 0x07))
        self.assertTrue(chord.done)


class Protocol(unittest.TestCase):
    def test_settings_words(self):
        line = "@cfg upper=0C,00,hold lower=00,28,tap battery=1 spin=0 flip=1 led=0 brightness=40"
        settings = dongle.Settings.from_fields(dongle.fields(line))
        self.assertEqual(settings.upper, dongle.Binding(0x0C, 0, False))
        self.assertEqual(settings.lower, dongle.Binding(0, 0x28, True))
        self.assertEqual((settings.battery, settings.spin, settings.flip, settings.led), (True, False, True, False))
        self.assertEqual(settings.brightness, 40)
        self.assertEqual("@cfg " + settings.words(), line)

    def test_logo_choice_only_where_there_is_one(self):
        line = "@cfg upper=0C,00,hold lower=00,28,hold battery=1 spin=1 flip=0 led=1 brightness=100"
        self.assertIsNone(dongle.Settings.from_fields(dongle.fields(line)).logo)
        settings = dongle.Settings.from_fields(dongle.fields(line + " logo=1"))
        self.assertEqual(settings.logo, 1)
        self.assertEqual("@cfg " + settings.words(), line + " logo=1")

    def test_firmware_without_the_light_setting(self):
        line = "@cfg upper=0C,00,hold lower=00,28,hold battery=1 spin=1 flip=0"
        settings = dongle.Settings.from_fields(dongle.fields(line))
        self.assertIsNone(settings.led)
        self.assertIsNone(settings.brightness)
        self.assertEqual("@cfg " + settings.words(), line)      # no led= word: it would refuse the save


class FakeBoard:
    def __init__(self, old=False, refuses=False):
        self.old, self.refuses, self.key = old, refuses, None

    def ask(self, command, wanted):
        if self.old:
            return None
        if command == "@info":
            return f"@info board=x protocol=1 pair={self.key[-8:] if self.key else 'none'}"
        if self.refuses:
            return "@err could not save to flash"
        self.key = command.split()[1]
        return "@ok"


class Pairing(unittest.TestCase):
    def test_both_get_the_same_new_key(self):
        stick, hand = FakeBoard(), FakeBoard()
        dongle.pair_boards(stick.ask, hand.ask)
        first = stick.key
        self.assertEqual(stick.key, hand.key)
        self.assertRegex(first, "^[0-9a-f]{32}$")
        dongle.pair_boards(stick.ask, hand.ask)
        self.assertNotEqual(stick.key, first)

    def test_old_firmware_changes_nothing(self):
        for stick, hand in ((FakeBoard(), FakeBoard(old=True)), (FakeBoard(old=True), FakeBoard())):
            with self.assertRaises(dongle.PairError):
                dongle.pair_boards(stick.ask, hand.ask)
            self.assertIsNone(stick.key)
            self.assertIsNone(hand.key)

    def test_a_board_that_cannot_save_is_reported(self):
        with self.assertRaises(dongle.PairError):
            dongle.pair_boards(FakeBoard(refuses=True).ask, FakeBoard().ask)


class WrongBoard(unittest.TestCase):
    def test_never_crosses_over(self):
        dongle_app, handheld_app = ("chirp_dongle", "1"), ("chirp_feather", "1")
        self.assertIsNone(flasher.wrong_board("dongle", "16MB", dongle_app))
        self.assertIsNone(flasher.wrong_board("handheld", "4MB", handheld_app))
        self.assertIsNotNone(flasher.wrong_board("dongle", "16MB", handheld_app))
        self.assertIsNotNone(flasher.wrong_board("handheld", "4MB", dongle_app))
        self.assertIsNone(flasher.wrong_board("handheld", "4MB", None))     # blank board of the right size
        self.assertIsNotNone(flasher.wrong_board("handheld", "16MB", None))


class Installing(unittest.TestCase):
    """In a sandbox: a temporary folder and its own entry under Apps. The real installation is not touched."""

    def payload(self, folder, name, files):
        path = Path(folder) / name
        with zipfile.ZipFile(path, "w") as z:
            for inside, text in files.items():
                z.writestr(inside, text)
        return path

    def test_install_update_uninstall(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"CHIRP_SETUP_SANDBOX": folder}):
            place = installer.Place()
            self.assertTrue(place.folder.is_relative_to(Path(folder).resolve()))
            self.assertIsNone(installer.installed_version(place))
            first = self.payload(folder, "1.zip", {"Chirp.exe": "one", "_internal/only-in-one.txt": "x"})
            installer.install(place, "1.0.0", first)
            try:
                self.assertEqual(place.program.read_text(), "one")
                self.assertTrue(place.shortcut.exists())
                self.assertEqual(installer.installed_version(place), "1.0.0")

                installer.install(place, "1.1.0", self.payload(folder, "2.zip", {"Chirp.exe": "two"}))
                self.assertEqual(place.program.read_text(), "two")
                self.assertFalse((place.folder / "_internal" / "only-in-one.txt").exists())
                self.assertEqual(installer.installed_version(place), "1.1.0")

                with self.assertRaises(installer.SetupProblem):
                    installer.install(place, "1.2.0", self.payload(folder, "3.zip", {"readme.txt": "no app"}))
                self.assertEqual(place.program.read_text(), "two")      # a bad file leaves the old one alone
            finally:
                installer.uninstall(place)
            self.assertFalse(place.folder.exists())
            self.assertFalse(place.shortcut.exists())
            with self.assertRaises(OSError):
                winreg.OpenKey(winreg.HKEY_CURRENT_USER, place.key)


if __name__ == "__main__":
    unittest.main()
