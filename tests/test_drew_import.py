"""Apports de drew-codes-things/vroidstudio-mcp : confinement des chemins, set_params groupé, clear_slot."""
import contextlib
import os
import sys
import tempfile
import unittest
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp_server"))

import path_policy  # noqa: E402
import vroid_mcp  # noqa: E402


class PathPolicyTests(unittest.TestCase):
    def test_default_roots_include_out_and_work(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("VROID_ALLOWED_ROOTS", None)
            os.environ.pop("VROID_ALLOWED_ROOTS_CONFIG", None)
            roots = path_policy.allowed_roots()
        self.assertTrue(any(r.endswith(os.path.join(ROOT, "out")) for r in roots))
        self.assertTrue(any(r.endswith(os.path.join(ROOT, "work")) for r in roots))

    def test_inside_root_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "sub", "model.vroid")
            with mock.patch.object(path_policy, "allowed_roots", return_value=[tmp]):
                self.assertEqual(path_policy.resolve(p), p)

    def test_outside_root_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "model.vroid")
            with mock.patch.object(path_policy, "allowed_roots", return_value=[os.path.join(tmp, "allowed")]):
                with self.assertRaises(ValueError):
                    path_policy.resolve(p)

    def test_relative_network_and_control_paths_are_refused(self):
        with mock.patch.object(path_policy, "allowed_roots", return_value=["*"]):
            for bad in ("relative.vroid", "\\\\server\\share\\x.vroid", "C:/a\x01b.vroid", ""):
                with self.assertRaises(ValueError):
                    path_policy.resolve(bad)

    def test_star_lifts_the_restriction(self):
        with mock.patch.dict(os.environ, {"VROID_ALLOWED_ROOTS": "*"}):
            self.assertEqual(path_policy.allowed_roots(), ["*"])
            # absolute path for the current OS (CI runs this on Linux too)
            p = os.path.join(tempfile.gettempdir(), "x.txt")
            self.assertEqual(path_policy.resolve(p), p)

    def test_open_outside_root_never_reaches_the_bridge(self):
        with mock.patch.object(vroid_mcp, "call_bridge") as bridge, \
                mock.patch.object(path_policy, "allowed_roots", return_value=["Z:\\nonexistent-allowed-root"]):
            with self.assertRaises(ValueError):
                vroid_mcp.run_tool("vroid_open", {"path": "D:\\not\\allowed.vroid"})
            bridge.assert_not_called()


def fake_params():
    return [
        {"key": "Level2FaceContour_FaceRound", "kind": "blendshape", "value": 0.1},
        {"key": "Level2FaceContour_MandibleSize", "kind": "bone", "value": 0.5},
        {"key": "Common.Color.Base", "kind": "color", "value": {"r": 1, "g": 1, "b": 1, "a": 1}},
    ]


class SetParamsTests(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def fake(path, body=None, query=None, timeout=30):
            self.calls.append((path, body, query))
            if path == "/params":
                return fake_params()
            if path == "/set_many":
                return {"ok": True, "count": len(body["changes"]), "nativeRebuildsSuppressed": True}
            if path == "/context_state":
                return {"commandExecutable": True, "modifyingEditingModel": False,
                        "modifyingCheckingModel": False, "needsUpdate": False}
            if path == "/groups":
                return [
                    {"id": "gface", "type": "TransferableGroupType.N00.Level1.FaceShape",
                     "resource": "pixiv/VRoid/Face/FaceShape/N00/025/x.transferablegroup"},
                    {"id": "g1", "type": "TransferableGroupType.N00.Level1.Tops",
                     "resource": "pixiv/VRoid/Clothing/Tops/N00/117/x.transferablegroup"}]
            if path == "/remove_group":
                return {"ok": True, "removed": ["g1"]}
            return {"ok": True}

        patcher = mock.patch.object(vroid_mcp, "call_bridge", side_effect=fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_valid_changes_are_sent_in_one_set_many(self):
        res = vroid_mcp.run_tool("vroid_set_params", {"section": "Face", "category": "Face Shape", "changes": [
            {"parameter": "Level2FaceContour_FaceRound", "value": 0.7},
            {"parameter": "MandibleSize", "value": 0.2}]})
        self.assertTrue(res["ok"])
        self.assertEqual(res["count"], 2)
        self.assertTrue(res["nativeRebuildsSuppressed"])
        sent = [c for c in self.calls if c[0] == "/set_many"]
        self.assertEqual(len(sent), 1)
        self.assertEqual(len(sent[0][1]["changes"]), 2)
        self.assertEqual({c["kind"] for c in sent[0][1]["changes"]}, {"blendshape", "bone"})

    def test_unchanged_values_are_skipped(self):
        res = vroid_mcp.run_tool("vroid_set_params", {"section": "Face", "category": "Face Shape", "changes": [
            {"parameter": "Level2FaceContour_FaceRound", "value": 0.1}]})
        self.assertEqual(res["count"], 0)
        self.assertEqual(len(res["unchanged"]), 1)
        self.assertFalse(any(c[0] == "/set_many" for c in self.calls))

    def test_duplicate_unknown_and_non_finite_are_rejected_before_setters(self):
        with self.assertRaises(ValueError):
            vroid_mcp.run_tool("vroid_set_params", {"section": "Face", "category": "Face Shape", "changes": [
                {"parameter": "Level2FaceContour_FaceRound", "value": 0.2},
                {"parameter": "Level2FaceContour_FaceRound", "value": 0.3}]})
        with self.assertRaises(ValueError):
            vroid_mcp.run_tool("vroid_set_params", {"section": "Face", "category": "Face Shape", "changes": [
                {"parameter": "does not exist", "value": 0.2}]})
        with self.assertRaises(ValueError):
            vroid_mcp.run_tool("vroid_set_params", {"section": "Face", "category": "Face Shape", "changes": [
                {"parameter": "Level2FaceContour_FaceRound", "value": float("nan")}]})
        self.assertFalse(any(c[0] == "/set_many" for c in self.calls))

    def test_too_many_changes_are_rejected(self):
        with self.assertRaises(ValueError):
            vroid_mcp.run_tool("vroid_set_params", {"section": "Face", "category": "Face Shape",
                                                     "changes": [{"parameter": "x", "value": 1}] * 65})


class ClearSlotTests(unittest.TestCase):
    def test_clear_slot_removes_the_category_group(self):
        calls = []

        def fake(path, body=None, query=None, timeout=30):
            calls.append((path, body))
            if path == "/groups":
                return [
                    {"id": "gface", "type": "TransferableGroupType.N00.Level1.FaceShape",
                     "resource": "pixiv/VRoid/Face/FaceShape/N00/025/x.transferablegroup"},
                    {"id": "g1", "type": "TransferableGroupType.N00.Level1.Tops",
                     "resource": "pixiv/VRoid/Clothing/Tops/N00/117/x.transferablegroup"}]
            if path == "/remove_group":
                return {"ok": True, "removed": ["g1"]}
            return {"ok": True}

        with mock.patch.object(vroid_mcp, "call_bridge", side_effect=fake):
            res = vroid_mcp.run_tool("vroid_clear_slot", {"section": "Outfit", "category": "Tops"})
        self.assertTrue(res["cleared"])
        self.assertTrue(res["empty"])
        self.assertEqual(res["removed"], ["g1"])
        self.assertTrue(any(p == "/remove_group" and b == {"group": "Tops"} for p, b in calls))


if __name__ == "__main__":
    unittest.main()
