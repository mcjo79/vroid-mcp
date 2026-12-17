"""Schémas des outils, dispatch et validations d'arguments (hors VRoid)."""
import os
import sys
import unittest
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp_server"))

import preset_cache  # noqa: E402
import proton_paths  # noqa: E402
import prompts  # noqa: E402
import vroid_mcp  # noqa: E402


class ToolSchemaTests(unittest.TestCase):
    def test_every_tool_declares_an_object_schema(self):
        for tool in vroid_mcp.TOOLS:
            schema = tool["inputSchema"]
            self.assertEqual(schema.get("type"), "object", tool["name"])
            props = schema.get("properties", {})
            self.assertIsInstance(props, dict, tool["name"])
            required = schema.get("required", [])
            self.assertIsInstance(required, list, tool["name"])
            self.assertTrue(set(required) <= set(props), f"{tool['name']}: required hors properties")

    def test_argument_descriptions_are_present(self):
        for tool in vroid_mcp.TOOLS:
            for name, prop in (tool["inputSchema"].get("properties") or {}).items():
                self.assertTrue(prop.get("description"), f"{tool['name']}.{name} sans description")

    def test_batch_schema_limits(self):
        tool = next(t for t in vroid_mcp.TOOLS if t["name"] == "vroid_batch")
        ops = tool["inputSchema"]["properties"]["operations"]
        self.assertEqual(ops["minItems"], 1)
        self.assertEqual(ops["maxItems"], 200)
        self.assertEqual(ops["items"]["required"], ["tool", "args"])

    def test_vrm_export_version_enum_and_defaults(self):
        tool = next(t for t in vroid_mcp.TOOLS if t["name"] == "vroid_export_vrm")
        self.assertEqual(tool["inputSchema"]["required"], ["path"])
        self.assertEqual(tool["inputSchema"]["properties"]["version"]["enum"], ["1", "0"])


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.old_bridge = vroid_mcp.BRIDGE
        vroid_mcp.BRIDGE = "http://127.0.0.1:9"
        proton_paths.configure(prefix=None)  # pas de détection Steam sur une machine de dev

    def tearDown(self):
        vroid_mcp.BRIDGE = self.old_bridge
        proton_paths.reset()

    def test_every_advertised_tool_has_a_dispatch_branch(self):
        """Un outil annoncé sans branche run_tool serait invisible en pratique."""
        with mock.patch.object(preset_cache, "load", return_value={"presets": {}}), \
             mock.patch.object(vroid_mcp, "call_bridge", side_effect=RuntimeError("bridge off")):
            for tool in vroid_mcp.TOOLS:
                try:
                    vroid_mcp.run_tool(tool["name"], {})
                except Exception as exc:  # argument manquant, pont injoignable...
                    self.assertNotIn("outil inconnu", str(exc), tool["name"])

    def test_unknown_tool_raises(self):
        with self.assertRaises(ValueError) as ctx:
            vroid_mcp.run_tool("vroid_does_not_exist", {})
        self.assertIn("outil inconnu", str(ctx.exception))

    def test_handle_turns_unknown_tool_into_a_tool_error(self):
        with mock.patch.object(vroid_mcp, "maybe_scan", return_value=None):
            reply = vroid_mcp.handle({"method": "tools/call",
                                      "params": {"name": "vroid_does_not_exist", "arguments": {}}})
        self.assertTrue(reply["isError"])
        self.assertIn("outil inconnu", reply["content"][0]["text"])

    def test_unknown_method_raises_key_error(self):
        with self.assertRaises(KeyError):
            vroid_mcp.handle({"method": "no/such/method"})

    def test_unknown_agent_resource_raises(self):
        with self.assertRaises(KeyError):
            vroid_mcp.read_agent_resource("vroid://agent/nope")

    def test_unknown_prompt_raises(self):
        with self.assertRaises(KeyError):
            prompts.get("nope", {}, vroid_mcp.TOOLS)

    def test_maybe_scan_is_silent_when_bridge_is_down(self):
        self.assertIsNone(vroid_mcp.maybe_scan())


class ParamValueTests(unittest.TestCase):
    def test_hex_colour(self):
        rgb = vroid_mcp._parse_param_value("color", "#3366CC")
        self.assertAlmostEqual(rgb["r"], 0x33 / 255)
        self.assertAlmostEqual(rgb["g"], 0x66 / 255)
        self.assertAlmostEqual(rgb["b"], 0xCC / 255)

    def test_components_colour_accepts_commas_and_spaces(self):
        self.assertEqual(vroid_mcp._parse_param_value("color", "0.1, 0.2 0.3"),
                         {"r": 0.1, "g": 0.2, "b": 0.3})

    def test_invalid_colour_is_rejected(self):
        with self.assertRaises(ValueError):
            vroid_mcp._parse_param_value("color", "rouge")

    def test_numeric_value_is_float(self):
        self.assertEqual(vroid_mcp._parse_param_value("bone", "0.5"), 0.5)


class BatchValidationTests(unittest.TestCase):
    def test_missing_or_empty_operations(self):
        for args in ({}, {"operations": []}, {"operations": "x"}):
            with self.assertRaises(ValueError):
                vroid_mcp.run_tool("vroid_batch", args)

    def test_more_than_200_operations_is_rejected(self):
        ops = [{"tool": "vroid_framing_get", "args": {}} for _ in range(201)]
        with self.assertRaises(ValueError):
            vroid_mcp.run_tool("vroid_batch", {"operations": ops})

    def test_help_and_exit_are_refused_inside_a_batch(self):
        for tool in ("vroid_help", "vroid_exit"):
            result = vroid_mcp.run_tool("vroid_batch", {"operations": [{"tool": tool, "args": {}}]})
            summary = result["__batch__"]
            self.assertFalse(summary["ok"])
            self.assertIn("not allowed", summary["results"][0]["error"])


class BridgePayloadTests(unittest.TestCase):
    """Les arguments MCP doivent arriver au pont sous la forme attendue par le plugin."""

    def setUp(self):
        self.calls = []
        proton_paths.configure(prefix=None)  # traduction désactivée : on teste la charge utile brute
        self.patch = mock.patch.object(vroid_mcp, "call_bridge", side_effect=self.fake)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        # Ces tests utilisent des chemins factices (/tmp/...), hors des racines autorisées par défaut.
        roots = mock.patch.object(vroid_mcp.path_policy, "allowed_roots", return_value=["*"])
        roots.start()
        self.addCleanup(roots.stop)
        self.addCleanup(proton_paths.reset)

    def fake(self, path, body=None, query=None, timeout=30):
        self.calls.append({"path": path, "body": body, "query": query, "timeout": timeout})
        return {"ok": True}

    def last(self):
        return self.calls[-1]

    def test_save_without_path_sends_no_file(self):
        vroid_mcp.run_tool("vroid_save", {})
        self.assertEqual(self.last()["path"], "/save")
        self.assertEqual(self.last()["body"], {})
        vroid_mcp.run_tool("vroid_save", {"path": "/tmp/a.vroid"})
        self.assertEqual(self.last()["body"], {"path": "/tmp/a.vroid"})

    def test_import_layer_serialises_booleans(self):
        vroid_mcp.run_tool("vroid_import_layer", {"transferable": "t", "image": "i", "path": "/tmp/p.png",
                                                  "as_new_layer": False})
        self.assertEqual(self.last()["body"]["as_new_layer"], "false")
        vroid_mcp.run_tool("vroid_import_layer", {"transferable": "t", "image": "i", "path": "/tmp/p.png",
                                                  "as_new_layer": True})
        self.assertEqual(self.last()["body"]["as_new_layer"], "true")

    def test_export_vrm_forwards_only_provided_options(self):
        vroid_mcp.run_tool("vroid_export_vrm", {"path": "/tmp/a.vrm", "delete_transparent": False,
                                                "material_mode": 1})
        body = self.last()["body"]
        self.assertEqual(body["path"], "/tmp/a.vrm")
        self.assertEqual(body["delete_transparent"], "false")
        self.assertEqual(body["material_mode"], 1)
        self.assertNotIn("version", body)

    def test_export_options_closes_the_screen_by_default(self):
        vroid_mcp.run_tool("vroid_export_vrm_options", {})
        self.assertEqual([c["path"] for c in self.calls], ["/vrm_export_options", "/vrm_export_leave"])
        self.calls.clear()
        vroid_mcp.run_tool("vroid_export_vrm_options", {"leave": False})
        self.assertEqual([c["path"] for c in self.calls], ["/vrm_export_options"])

    def test_list_presets_forwards_filters(self):
        vroid_mcp.run_tool("vroid_list_presets", {"filter": "Hair", "limit": 20, "include_locked": True})
        self.assertEqual(self.last()["query"], {"filter": "Hair", "limit": 20, "include_locked": "true"})

    def test_status_adds_the_proton_block(self):
        result = vroid_mcp.run_tool("vroid_status", {})
        self.assertIn("proton", result)
        self.assertIn("enabled", result["proton"])

    def test_camera_arguments_are_forwarded(self):
        vroid_mcp.run_tool("vroid_camera", {"action": "angles", "x": 10, "y": -5})
        self.assertEqual(self.last()["path"], "/camera")
        self.assertEqual(self.last()["body"], {"action": "angles", "x": 10, "y": -5})


class PreviewMetadataTests(unittest.TestCase):
    def test_orientation_labels(self):
        self.assertEqual(vroid_mcp._orientation_label(None), "unknown")
        self.assertEqual(vroid_mcp._orientation_label(0), "front")
        self.assertEqual(vroid_mcp._orientation_label(180), "back")
        self.assertEqual(vroid_mcp._orientation_label(-90), "profile")
        self.assertEqual(vroid_mcp._orientation_label(45), "three-quarter")

    def test_preview_kind_and_orientation(self):
        entries = [
            {"thumbnail": "thumbs/x.jpg", "thumbnailMeta": {"camera": {"yaw": 90}, "orientation": "profile"}},
            {"icon": "icons/y.png"},
            {"thumbnailMeta": {"camera": {"yaw": 0}}},
        ]
        result = vroid_mcp._with_paths({"presets": entries})["presets"]
        self.assertEqual(result[0]["preview"]["kind"], "situation")
        self.assertEqual(result[0]["preview"]["orientation"], "profile")
        self.assertEqual(result[1]["preview"]["kind"], "native-icon")
        self.assertEqual(result[2]["preview"]["orientation"], "front")


if __name__ == "__main__":
    unittest.main()
