"""Apports de brainrom/vroid-studio-mcp : libellés livrés, garde-fous, sonde, cadrage.

Tests hors-ligne (aucun VRoid requis) : ils démarrent le serveur MCP en mémoire et simulent le pont.
"""
import contextlib
import os
import sys
import unittest
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp_server"))

import labeler  # noqa: E402
import preset_cache  # noqa: E402
import vroid_mcp  # noqa: E402


class ShippedLabelTests(unittest.TestCase):
    def test_labels_file_is_shipped(self):
        labels = preset_cache.shipped_labels()
        self.assertGreaterEqual(len(labels), 1300)
        self.assertIn("White High Collar Top", labels.values())

    def test_scan_applies_the_shipped_label(self):
        key, nice = next(iter(preset_cache.shipped_labels().items()))
        cat = {"presets": {}, "source": {}}
        with mock.patch.object(preset_cache, "_Lock", contextlib.nullcontext), \
                mock.patch.object(preset_cache, "load", side_effect=lambda: cat), \
                mock.patch.object(preset_cache, "_save"):
            preset_cache.scan([{"resource": key, "id": "pid-1", "usable": True, "price": 0}], [])
        entry = cat["presets"][key]
        self.assertEqual(entry["label"], nice)
        self.assertEqual(entry["labelSource"], "shipped")

    def test_manual_label_still_wins_over_shipped(self):
        key, nice = next(iter(preset_cache.shipped_labels().items()))
        cat = {"presets": {key: {"kind": "preset", "label": "Mon nom", "labelSource": "manual"}},
               "source": {}}
        with mock.patch.object(preset_cache, "_Lock", contextlib.nullcontext), \
                mock.patch.object(preset_cache, "load", side_effect=lambda: cat), \
                mock.patch.object(preset_cache, "_save"):
            preset_cache.scan([{"resource": key, "id": "pid-1", "usable": True, "price": 0}], [])
        self.assertEqual(cat["presets"][key]["label"], "Mon nom")
        self.assertEqual(cat["presets"][key]["labelSource"], "manual")

    def test_labeler_keeps_the_shipped_label_while_adding_visual_data(self):
        entry = {"kind": "preset", "category": "Clothing/Tops", "label": "White High Collar Top",
                 "labelSource": "shipped", "generated": {}}
        labeler.apply(entry, force=True)
        self.assertEqual(entry["label"], "White High Collar Top")
        self.assertEqual(entry["labelSource"], "shipped")


class NumericGuardTests(unittest.TestCase):
    def test_non_finite_numbers_are_rejected(self):
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError):
                vroid_mcp._reject_non_finite({"value": bad})
            with self.assertRaises(ValueError):
                vroid_mcp._parse_param_value("bone", str(bad))
        with self.assertRaises(ValueError):
            vroid_mcp._reject_non_finite({"operations": [{"args": {"value": float("nan")}}]})
        with self.assertRaises(ValueError):
            vroid_mcp._parse_param_value("color", "0.1, nan, 0.3")

    def test_normal_numbers_pass(self):
        vroid_mcp._reject_non_finite({"value": 0.5, "text": "nan", "items": [1, 2.5]})
        self.assertEqual(vroid_mcp._parse_param_value("bone", "0.25"), 0.25)


class ProbeTests(unittest.TestCase):
    def test_probe_reports_busy(self):
        debug = {"pending": 2, "secondsSinceLastPump": 5.0, "unityContext": True}
        with mock.patch.object(vroid_mcp, "call_bridge", return_value=debug):
            res = vroid_mcp._probe()
        self.assertTrue(res["alive"])
        self.assertTrue(res["busy"])
        self.assertEqual(res["pending"], 2)

    def test_probe_reports_idle(self):
        debug = {"pending": 0, "secondsSinceLastPump": 0.02, "unityContext": True}
        with mock.patch.object(vroid_mcp, "call_bridge", return_value=debug):
            res = vroid_mcp._probe()
        self.assertTrue(res["alive"])
        self.assertFalse(res["busy"])

    def test_probe_reports_unreachable(self):
        with mock.patch.object(vroid_mcp, "call_bridge", side_effect=OSError("refused")):
            res = vroid_mcp._probe()
        self.assertFalse(res["alive"])
        self.assertIn("error", res)


class FrameTests(unittest.TestCase):
    def test_frame_calls_measure_reset_and_custom(self):
        calls = []

        def fake(path, body=None, query=None, timeout=30):
            calls.append((path, body))
            if path == "/measure":
                return {"boundsMaxY": 1.6, "centerX": 0.0, "centerZ": 0.0}
            return {"ok": True}

        with mock.patch.object(vroid_mcp, "call_bridge", side_effect=fake), \
                mock.patch.object(vroid_mcp.time, "sleep", lambda *_: None):
            res = vroid_mcp.frame_semantic("face", "threequarter_left")
        paths = [c[0] for c in calls]
        self.assertEqual(paths, ["/measure", "/camera", "/camera"])
        self.assertEqual(calls[1][1]["action"], "reset")
        self.assertEqual(calls[2][1]["action"], "custom")
        self.assertEqual(res["region"], "face")
        self.assertEqual(res["yaw"], -45.0)
        self.assertGreater(res["distance"], 0)

    def test_frame_rejects_unknown_region_or_angle(self):
        with self.assertRaises(ValueError):
            vroid_mcp.frame_semantic("nose", "front")
        with self.assertRaises(ValueError):
            vroid_mcp.frame_semantic("face", "up")

    def test_new_tools_are_registered(self):
        names = {t["name"] for t in vroid_mcp.TOOLS}
        self.assertIn("vroid_probe", names)
        self.assertIn("vroid_frame", names)


if __name__ == "__main__":
    unittest.main()
