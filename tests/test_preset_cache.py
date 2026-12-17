"""Cache partagé : clés, recherche, annotations et cadrage (sans VRoid)."""
import contextlib
import os
import sys
import unittest
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "mcp_server"))

import preset_cache  # noqa: E402


def catalog():
    return {"updated": "2026-01-01", "source": {"session": "s1"}, "presets": {
        "pixiv/VRoid/Clothing/Tops/N00/001/a.transferablegroup": {
            "id": "p1", "kind": "preset", "category": "Clothing/Tops", "number": "001",
            "label": "Tops 001", "tags": ["pleated", "blue"], "description": "short blue skirt",
            "usable": True},
        "pixiv/VRoid/Clothing/Bottoms/N00/002/b.transferablegroup": {
            "id": "p2", "kind": "preset", "category": "Clothing/Bottoms", "number": "002",
            "label": "Bottoms 002", "removed": True},
        "pixiv/VRoid/Clothing/Tops/N00/003/c.transferablegroup": {
            "id": "p3", "kind": "preset", "category": "Clothing/Tops", "number": "003",
            "label": "Tops 003", "usable": False},
        "custom:pixiv/VRoid/Custom/N00/Tops#hat.vroidcustomitem": {
            "kind": "custom", "category": "Custom/Tops", "name": "My hat"},
    }}


class KeyTests(unittest.TestCase):
    def test_category_of_clothing(self):
        self.assertEqual(preset_cache.category_of(
            "pixiv/VRoid/Clothing/Tops/N00/012/x.transferablegroup"), ("Clothing/Tops", "012"))

    def test_category_of_hair_keeps_the_subpart(self):
        self.assertEqual(preset_cache.category_of(
            "pixiv/VRoid/Hair/N00/Front/012/x.transferablegroup"), ("Hair/Front", "012"))

    def test_slot_of_group_type(self):
        self.assertEqual(preset_cache.slot_of(
            "pixiv/VRoid/Clothing/Tops/N00/001/TransferableGroupType.N00.Level1.Tops.transferablegroup"),
            "Tops")
        self.assertIsNone(preset_cache.slot_of("pixiv/VRoid/Clothing/Tops"))


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.patch = mock.patch.object(preset_cache, "load", side_effect=catalog)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def names(self, result):
        return {e.get("id") or e.get("name") for e in result["presets"]}

    def test_all_words_must_match(self):
        self.assertEqual(self.names(preset_cache.search("blue skirt")), {"p1"})
        self.assertEqual(self.names(preset_cache.search("blue red")), set())

    def test_removed_and_unusable_entries_are_hidden(self):
        self.assertEqual(self.names(preset_cache.search("bottoms")), set())
        self.assertIn("p2", self.names(preset_cache.search("bottoms", include_removed=True)))
        tops = self.names(preset_cache.search("tops"))
        self.assertIn("p1", tops)
        self.assertNotIn("p3", tops)
        self.assertIn("p3", self.names(preset_cache.search("tops", usable_only=False)))

    def test_category_and_kind_filters(self):
        self.assertEqual(self.names(preset_cache.search(None, category="Bottoms", include_removed=True)), {"p2"})
        self.assertEqual(self.names(preset_cache.search("hat", kind="custom")), {"My hat"})
        self.assertEqual(self.names(preset_cache.search("hat", kind="preset")), set())

    def test_annotated_only_and_limit(self):
        self.assertEqual(self.names(preset_cache.search(None, annotated_only=True)), {"p1"})
        self.assertEqual(len(preset_cache.search(None, limit=1)["presets"]), 1)


class AnnotateTests(unittest.TestCase):
    def setUp(self):
        self.cat = catalog()
        self.saved = []
        patches = [
            mock.patch.object(preset_cache, "_Lock", contextlib.nullcontext),
            mock.patch.object(preset_cache, "load", side_effect=lambda: self.cat),
            mock.patch.object(preset_cache, "_save", side_effect=self.saved.append),
            mock.patch.object(preset_cache, "now", lambda: "2026-01-02T00:00:00Z"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def key(self):
        return "pixiv/VRoid/Clothing/Tops/N00/001/a.transferablegroup"

    def test_tags_are_added_then_replaced(self):
        preset_cache.annotate(self.key(), "test", tags=["Blue", "short"])
        self.assertEqual(self.cat["presets"][self.key()]["tags"], ["blue", "pleated", "short"])
        preset_cache.annotate(self.key(), "test", tags=["red"], replace=True)
        self.assertEqual(self.cat["presets"][self.key()]["tags"], ["red"])
        self.assertEqual(len(self.saved), 2)

    def test_manual_label_wins_and_history_is_recorded(self):
        entry = preset_cache.annotate(self.key(), "test", label="  Jupe plissée  ")
        self.assertEqual(entry["label"], "Jupe plissée")
        self.assertEqual(entry["labelSource"], "manual")
        self.assertEqual(entry["annotations"][-1]["author"], "test")
        self.assertIn("label", entry["annotations"][-1]["fields"])

    def test_annotating_an_absent_entry_raises(self):
        with self.assertRaises(KeyError):
            preset_cache.annotate("absent", "test", tags=["x"])


class FramingFallbackTests(unittest.TestCase):
    def test_unknown_category_falls_back_without_raising(self):
        f = preset_cache.framing_for("Clothing/Unknown")
        self.assertEqual(f["source"], "fallback")
        self.assertEqual(f["fit"], "region")
        top, bottom, half = preset_cache.region_for("Clothing/Unknown")
        self.assertEqual((top, bottom, half), (0.0, 1.0, None))

    def test_invalid_range_is_rejected(self):
        for bad in ({"top": 2}, {"bottom": -1}, {"half": 0}, {"distance": 0}, {"fit": "x"}):
            with self.assertRaises(ValueError):
                preset_cache.set_framing("Clothing/Tops", bad)


if __name__ == "__main__":
    unittest.main()
