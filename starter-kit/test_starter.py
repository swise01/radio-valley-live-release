import unittest
from copy import deepcopy
from server import ROOT, build_snapshot, load

class DashboardTest(unittest.TestCase):
    def setUp(self):
        self.config = load(ROOT / "cards.json")
        self.readings = load(ROOT / "readings.json")

    def test_zero_and_projection(self):
        self.readings["unselected"] = {"value": "not for display"}
        result = build_snapshot(self.config, self.readings)
        power = next(page for page in result["pages"] if page["id"] == "power")
        self.assertEqual(power["cards"][0]["value"], 0)
        self.assertNotIn("not for display", str(result))

    def test_missing_page_and_empty_landing(self):
        self.readings.pop("plug_power")
        self.readings.pop("uptime")
        pages = build_snapshot(self.config, self.readings)["pages"]
        self.assertNotIn("power", [page["id"] for page in pages])
        self.assertEqual((pages[0]["id"], pages[0]["cards"]), ("now", []))

    def test_val_fail_closed(self):
        self.assertIn("comfort", build_snapshot(self.config, self.readings)["val"])
        for overrides in ({"condition": "warning"}, {"condition": "unknown"}, {"sample": False}):
            with self.subTest(overrides=overrides):
                self.assertEqual(build_snapshot({**self.config, **overrides}, self.readings)["val"], {})
        cfg = deepcopy(self.config)
        cfg["val"]["scenes"]["comfort"] = False
        self.assertNotIn("comfort", build_snapshot(cfg, self.readings)["val"])
        cfg["val"]["enabled"] = False
        self.assertEqual(build_snapshot(cfg, self.readings)["val"], {})

if __name__ == "__main__":
    unittest.main()
