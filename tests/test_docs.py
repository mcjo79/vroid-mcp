"""Cohérence de la documentation et des versions avec le registre MCP.

Ces tests empêchent la dérive constatée en 0.14/0.15 : site et références figés
sur un ancien nombre d'outils, versions différentes entre plugin, serveur et site.
"""
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp_server"))

import vroid_mcp  # noqa: E402

TOOLS = {t["name"] for t in vroid_mcp.TOOLS}
SITE_PAGES = (
    "website/index.html",
    "website/fr/index.html",
    "website/ja/index.html",
    "website/zh/index.html",
)


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


class ReferenceDocTests(unittest.TestCase):
    def test_reference_lists_every_tool(self):
        text = read("docs/REFERENCE.md")
        documented = set(re.findall(r"^\| `(vroid_[a-z_]+)`", text, re.M))
        self.assertEqual(documented, TOOLS)

    def test_agent_reference_mentions_every_tool(self):
        text = read("docs/AGENT_REFERENCE_EN.md")
        missing = sorted(name for name in TOOLS if name not in text)
        self.assertEqual(missing, [])
        self.assertIn("63 MCP tools", text)


class SiteTests(unittest.TestCase):
    def test_generator_reports_no_drift(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        proc = subprocess.run(
            [sys.executable, os.path.join(ROOT, "tools", "gen_site_tools.py"), "--check"],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
        self.assertEqual(proc.returncode, 0, (proc.stdout or "") + (proc.stderr or ""))
        self.assertIn("à jour", proc.stdout)

    def test_each_page_lists_every_tool_once(self):
        for page in SITE_PAGES:
            listed = re.findall(r'<tr data-tool="(vroid_[a-z_]+)', read(page))
            self.assertEqual(len(listed), 63, page)
            self.assertEqual(len(set(listed)), 63, page)
            self.assertEqual(set(listed), TOOLS, page)

    def test_each_page_documents_linux_support(self):
        for page in SITE_PAGES:
            text = read(page)
            self.assertIn("Linux", text, page)

    def test_tool_count_is_consistent(self):
        for page in SITE_PAGES:
            text = read(page)
            self.assertNotRegex(text, r"\b53\b", page)
            self.assertRegex(text, r"63")


class VersionTests(unittest.TestCase):
    def _extract(self, rel, pattern):
        match = re.search(pattern, read(rel))
        self.assertIsNotNone(match, f"version introuvable dans {rel}")
        return match.group(1)

    def test_single_version_everywhere(self):
        versions = {
            "csproj": self._extract("VRoidMcpBridge/VRoidMcpBridge.csproj",
                                    r"<Version>([0-9]+\.[0-9]+\.[0-9]+)</Version>"),
            "plugin": self._extract("VRoidMcpBridge/Plugin.cs",
                                    r'\[BepInPlugin\([^\]]*"([0-9]+\.[0-9]+\.[0-9]+)"\)\]'),
            "api": self._extract("VRoidMcpBridge/VRoidApi.cs",
                                 r'plugin = "VRoidMcpBridge ([0-9]+\.[0-9]+\.[0-9]+)"'),
            "server": self._extract("mcp_server/vroid_mcp.py",
                                    r'"serverInfo": \{"name": "vroid-studio", "version": "([0-9.]+)"\}'),
            "agent_reference": self._extract("docs/AGENT_REFERENCE_EN.md",
                                             r"Version ([0-9]+\.[0-9]+\.[0-9]+)"),
        }
        for page in SITE_PAGES:
            versions[page] = self._extract(page, r'"softwareVersion":\s*"([0-9.]+)"')
        self.assertEqual(len(set(versions.values())), 1, versions)

    def test_readmes_advertise_the_current_tool_count(self):
        for rel in ("README.md", "README-fr.md", "README-ja.md", "README-zh.md"):
            text = read(rel)
            self.assertIn("0.17", text, rel)
            self.assertIn("63", text, rel)


if __name__ == "__main__":
    unittest.main()
