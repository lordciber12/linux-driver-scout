import os
import re
import unittest

from driver_scout import gui
from tests import helpers

PKG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "driver_scout")


class ViewModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root, cls.cleanup = helpers.materialize_system()
        cls.model = gui.load_view_model(cls.root, helpers.DMESG, "debian")

    @classmethod
    def tearDownClass(cls):
        cls.cleanup()

    def test_cards(self):
        cards = {c["title"]: c["value"] for c in self.model["cards"]}
        self.assertEqual(list(cards), ["Devices", "Bound", "No driver", "Firmware missing",
                                       "Recommendations"])
        self.assertEqual(cards["Devices"], 5)
        self.assertEqual(cards["Bound"], 1)
        self.assertEqual(cards["No driver"], 1)
        self.assertEqual(cards["Firmware missing"], 2)
        self.assertGreaterEqual(cards["Recommendations"], 3)

    def test_rows_and_tabs(self):
        rows = self.model["rows"]
        self.assertEqual(len([r for r in rows if r["kind"] == "device"]), 5)
        self.assertEqual(self.model["tabs"], ["Evidence", "Compatibility & origin",
                                              "Recommendation (not certain)",
                                              "Action plan (manual)"])
        for row in rows:
            self.assertTrue(row["rec"].startswith("RECOMMENDATION, NOT A GUARANTEE"))
            self.assertIn("color", row)

    def test_system_row_present(self):
        system = [r for r in self.model["rows"] if r["kind"] == "system"]
        self.assertEqual(len(system), 1)
        self.assertTrue(system[0]["has_rec"])

    def test_commands_extracted_from_plan(self):
        wifi = [r for r in self.model["rows"] if r["address"] == "0000:00:14.3"][0]
        commands = [c for _s, c in wifi["commands"]]
        self.assertIn("apt install firmware-iwlwifi", commands)
        self.assertIn("apt remove firmware-iwlwifi", commands)
        sections = {s for s, _c in wifi["commands"]}
        self.assertIn("REVERT", sections)
        # evidence lines and prose are not mistaken for commands
        for cmd in commands:
            self.assertFalse(cmd.startswith("-"))
            self.assertFalse(cmd.startswith("["))

    def test_no_plan_without_recommendation(self):
        row = [r for r in self.model["rows"] if r["address"] == "0000:04:00.0"][0]
        if not row["has_rec"]:
            self.assertEqual(row["commands"], [])
            self.assertEqual(row["plan"], "")

    def test_filters(self):
        rows = self.model["rows"]
        self.assertEqual(len(gui.filter_rows(rows, "all")), len(rows))
        bound = gui.filter_rows(rows, "bound")
        self.assertEqual([r["status"] for r in bound], ["bound"])
        self.assertTrue(all(r["has_rec"] for r in gui.filter_rows(rows, "rec")))
        keys = [c["key"] for c in self.model["chips"]]
        self.assertEqual(keys[0], "all")
        self.assertEqual(keys[-1], "rec")

    def test_serial_redacted(self):
        blob = repr(self.model)
        self.assertNotIn("SYN123456", blob)

    def test_extract_commands_pure(self):
        text = "HEADER\n  note\nCOMMAND (run as root, yourself)\n    apt install x\n     wrapped\n"
        self.assertEqual(gui.extract_commands(text), [("COMMAND", "apt install x")])

    def test_status_colors_are_from_palette(self):
        palette = {gui.CYAN, gui.VIOLET, gui.GREEN, gui.AMBER, gui.RED, gui.MUTED}
        self.assertTrue(set(gui.STATUS_COLORS.values()) <= palette)
        self.assertEqual((gui.BG, gui.CYAN, gui.VIOLET, gui.GREEN, gui.AMBER, gui.RED),
                         ("#0d1117", "#22d3ee", "#8b5cf6", "#3fb950", "#d29922", "#f85149"))


class GuiSourceTests(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(PKG, "gui.py"), encoding="utf-8") as handle:
            self.source = handle.read()

    def test_no_process_spawning_or_network(self):
        for word in ("subprocess", "Popen", "os.system", "os.popen", "shell=True", "socket",
                     "urllib", "webbrowser"):
            self.assertNotIn(word, self.source)

    def test_consent_wording(self):
        self.assertIn("I understand, show me the commands", self.source)
        self.assertIn("recommendation, not a guarantee", gui.LABEL)

    def test_no_display_message_suggests_html(self):
        self.assertIn("scan --html report.html", gui.NO_DISPLAY_HELP)


if __name__ == "__main__":
    unittest.main()
