"""Bout en bout : le vrai serveur MCP, lancé en stdio, sans VRoid Studio.

Couvre la boucle ``main()``/``handle()`` que les tests unitaires n'exercent pas :
initialize, ping, tools/list, prompts, ressources, méthode inconnue, outil inconnu,
notification sans réponse. Aucun réseau, aucun VRoid.
"""
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(ROOT, "mcp_server", "vroid_mcp.py")


class StdioProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = tempfile.TemporaryDirectory()
        env = dict(os.environ)
        env.update({
            "VROID_PRESET_CACHE": cls.cache.name,
            "VROID_BRIDGE_URL": "http://127.0.0.1:9",  # rien n'écoute : échec immédiat
            "VROID_PROTON_PREFIX": "off",
            "PYTHONIOENCODING": "utf-8",
        })
        cls.proc = subprocess.Popen(
            [sys.executable, "-X", "utf8", SERVER],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", bufsize=1, env=env)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.proc.stdin.close()
        except Exception:
            pass
        try:
            cls.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            cls.proc.kill()
            cls.proc.wait(timeout=5)
        cls.cache.cleanup()

    def rpc(self, payload, timeout=30):
        self.proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()
        box = queue.Queue()
        threading.Thread(target=lambda: box.put(self.proc.stdout.readline()), daemon=True).start()
        try:
            line = box.get(timeout=timeout)
        except queue.Empty:
            self.fail("le serveur n'a pas répondu dans le délai imparti")
        self.assertTrue(line.strip(), "réponse vide du serveur")
        return json.loads(line)

    def call(self, name, arguments=None):
        return self.rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                         "params": {"name": name, "arguments": arguments or {}}})

    def test_initialize_and_ping(self):
        init = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                         "params": {"protocolVersion": "2025-06-18"}})
        result = init["result"]
        self.assertEqual(result["protocolVersion"], "2025-06-18")
        self.assertEqual(result["serverInfo"]["name"], "vroid-studio")
        self.assertIn("tools", result["capabilities"])
        self.assertIn("resources", result["capabilities"])
        self.assertIn("vroid_status", result["instructions"])
        self.assertEqual(self.rpc({"jsonrpc": "2.0", "id": 2, "method": "ping"}), {"jsonrpc": "2.0", "id": 2, "result": {}})

    def test_tool_catalog(self):
        tools = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual(len(tools), 63)
        self.assertEqual(len({t["name"] for t in tools}), 63)
        for tool in tools:
            self.assertTrue(tool["name"].startswith("vroid_"))
            self.assertEqual(tool["inputSchema"]["type"], "object")

    def test_prompts_and_resources(self):
        prompts = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "prompts/list"})["result"]["prompts"]
        self.assertEqual([p["name"] for p in prompts], ["help", "start", "character", "export_vrm"])
        resources = self.rpc({"jsonrpc": "2.0", "id": 2, "method": "resources/list"})["result"]["resources"]
        self.assertIn("vroid://agent/reference", {r["uri"] for r in resources})
        read = self.rpc({"jsonrpc": "2.0", "id": 3, "method": "resources/read",
                         "params": {"uri": "vroid://agent/face"}})["result"]
        self.assertIn("## Face parameters", read["contents"][0]["text"])

    def test_help_works_without_vroid(self):
        reply = self.call("vroid_help", {"topic": "overview", "lang": "fr"})
        self.assertFalse(reply["result"]["isError"])
        text = reply["result"]["content"][0]["text"]
        self.assertIn("vroid_", text)
        self.assertGreater(len(text), 200)

    def test_unreachable_bridge_is_reported_as_tool_error(self):
        reply = self.call("vroid_status")
        self.assertTrue(reply["result"]["isError"])
        self.assertIn("unreachable", reply["result"]["content"][0]["text"])

    def test_unknown_tool_is_an_error_not_a_crash(self):
        reply = self.call("vroid_does_not_exist")
        self.assertTrue(reply["result"]["isError"])
        self.assertIn("outil inconnu", reply["result"]["content"][0]["text"])
        self.assertEqual(self.rpc({"jsonrpc": "2.0", "id": 9, "method": "ping"})["result"], {})

    def test_unknown_method_keeps_the_server_alive(self):
        reply = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "no/such/method"})
        self.assertEqual(reply["error"]["code"], -32601)
        self.assertIn("no/such/method", reply["error"]["message"])
        self.assertEqual(self.rpc({"jsonrpc": "2.0", "id": 2, "method": "ping"})["result"], {})

    def test_notifications_get_no_reply(self):
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        self.proc.stdin.flush()
        ping = self.rpc({"jsonrpc": "2.0", "id": 77, "method": "ping"})
        self.assertEqual(ping["id"], 77)


if __name__ == "__main__":
    unittest.main()
