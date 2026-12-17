import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer"))
try:
    import register_clients as clients
finally:
    sys.path.pop(0)


class ClientRegistrationTests(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory()
        self.addCleanup(box.cleanup)
        self.home = Path(box.name)
        self.entry = {
            "command": r"C:\Users\Test Name\python.exe",
            "args": ["-X", "utf8", "-E", "-s", r"C:\Users\Test Name\vroid_mcp.py"],
            "env": {"VROID_PROTON_PREFIX": "/tmp/simulated prefix"},
        }

    def test_codex_preserves_comments_other_server_honors_remove(self):
        p = self.home / "config.toml"
        old = b'# keep this comment\r\nprofile = "work"\r\n[mcp_servers.other]\r\ncommand = "test"\r\n'
        p.write_bytes(old)
        self.assertTrue(clients.configure(p, self.entry))
        one = p.read_bytes()
        self.assertTrue(one.startswith(old))
        data = clients._parse_toml(one.decode())
        self.assertEqual(data["mcp_servers"][clients.NAME], self.entry)
        self.assertEqual(data["mcp_servers"]["other"]["command"], "test")
        self.assertFalse(clients.configure(p, self.entry))
        self.assertEqual(len(list(self.home.glob("*.bak-vroidmcp-*"))), 1)
        self.assertTrue(clients.configure(p, self.entry, remove=True))
        self.assertEqual(p.read_bytes(), old)
        self.assertEqual(len(list(self.home.glob("*.bak-vroidmcp-*"))), 2)

    def test_json_preserves_unrelated_values_and_bom(self):
        p = self.home / "mcp_config.json"
        old = {"mcpServers": {"vroidstudio": {"command": "other"}}, "extra": [1, True]}
        p.write_bytes(b"\xef\xbb\xbf" + json.dumps(old).encode())
        self.assertTrue(clients.configure(p, self.entry))
        self.assertTrue(p.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertFalse(clients.configure(p, self.entry))
        self.assertTrue(clients.configure(p, self.entry, remove=True))
        self.assertEqual(json.loads(p.read_text(encoding="utf-8-sig")), old)

    def test_conflicting_entry_not_overwritten_or_removed(self):
        for editor in (clients.edit_json, clients.edit_toml):
            with self.subTest(editor=editor.__name__):
                current = editor("", {"command": "custom", "args": []}, False)
                with self.assertRaises(ValueError):
                    editor(current, self.entry, False)
                self.assertEqual(editor(current, self.entry, True), current)

    def test_user_codex_entry_without_markers_is_not_removed(self):
        current = clients.edit_toml("", self.entry, False)
        current = "\n".join(
            line for line in current.splitlines() if line not in (clients.BEGIN, clients.END))
        self.assertEqual(clients.edit_toml(current, self.entry, True), current)

    def test_identical_user_antigravity_entry_is_not_adopted_or_removed(self):
        p = self.home / "mcp_config.json"
        old = json.dumps({"mcpServers": {
            clients.NAME: self.entry, "other": {"command": "keep"},
        }}, separators=(",", ":")).encode()
        p.write_bytes(old)
        self.assertFalse(clients.configure(p, self.entry))
        self.assertFalse(clients.configure(p, self.entry, remove=True))
        self.assertEqual(p.read_bytes(), old)
        self.assertEqual(list(self.home.iterdir()), [p])

    def test_json_uninstall_preserves_modified_entry_and_retires_ownership(self):
        p = self.home / "mcp_config.json"
        self.assertTrue(clients.configure(p, self.entry))
        config = json.loads(p.read_bytes())
        config["mcpServers"][clients.NAME] = {**self.entry, "command": "custom"}
        modified = json.dumps(config).encode()
        p.write_bytes(modified)
        self.assertFalse(clients.configure(p, self.entry, remove=True))
        self.assertEqual(p.read_bytes(), modified)
        config["mcpServers"][clients.NAME] = self.entry
        restored = json.dumps(config).encode()
        p.write_bytes(restored)
        self.assertFalse(clients.configure(p, self.entry, remove=True))
        self.assertEqual(p.read_bytes(), restored)

    def test_json_copy_does_not_inherit_ownership(self):
        p = self.home / "mcp_config.json"
        self.assertTrue(clients.configure(p, self.entry))
        other = self.home / "other-profile"
        other.mkdir()
        for f in self.home.iterdir():
            if f.is_file():
                (other / f.name).write_bytes(f.read_bytes())
        copy = other / p.name
        self.assertFalse(clients.configure(copy, self.entry, remove=True))
        self.assertEqual(copy.read_bytes(), p.read_bytes())
        self.assertTrue(clients.configure(p, self.entry, remove=True))

    def test_invalid_config_is_not_changed_or_backed_up(self):
        for file, text in (("config.toml", "[broken"), ("mcp_config.json", "{broken")):
            p = self.home / file
            p.write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                clients.configure(p, self.entry)
            self.assertEqual(p.read_text(encoding="utf-8"), text)
        self.assertFalse(list(self.home.glob("*.bak-vroidmcp-*")))

    def test_paths_honor_override_and_existing_legacy_files(self):
        def no_command(_):
            return None
        self.assertEqual(list(clients.client_paths("antigravity", self.home, {}, no_command)), [])
        custom = self.home / "custom codex"
        self.assertEqual(list(clients.client_paths("codex", self.home,
                         {"CODEX_HOME": str(custom)}, no_command)), [custom / "config.toml"])
        legacy = self.home / ".gemini" / "antigravity-ide" / "mcp_config.json"
        legacy.parent.mkdir(parents=True)
        legacy.write_text("{}", encoding="utf-8")
        expected = [self.home / ".gemini" / "config" / "mcp_config.json", legacy]
        self.assertEqual(list(clients.client_paths("antigravity", self.home, {}, no_command)), expected)

    def test_first_registration_and_missing_uninstall(self):
        p = self.home / "new" / "mcp_config.json"
        self.assertFalse(clients.configure(p, self.entry, remove=True))
        self.assertFalse(p.parent.exists())
        self.assertTrue(clients.configure(p, self.entry))
        self.assertEqual(json.loads(p.read_bytes())["mcpServers"][clients.NAME], self.entry)


if __name__ == "__main__":
    unittest.main()
