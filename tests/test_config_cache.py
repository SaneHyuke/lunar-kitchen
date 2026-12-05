import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cache import Cache
from config import Config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary.name) / "config.json"

    def tearDown(self):
        self.temporary.cleanup()

    def test_settings_are_saved_and_reloaded(self):
        settings = Config(self.path)
        settings.update({
            "theme": "light",
            "cache_enabled": False,
            "cache_ttl_hours": 48,
            "favorite_projects": ["demo"],
            "project_notes": {"demo": "test note"},
            "recent_projects": ["demo"],
        })

        loaded = Config(self.path)

        self.assertEqual(loaded.get("theme"), "light")
        self.assertFalse(loaded.get("cache_enabled"))
        self.assertEqual(loaded.get("cache_ttl_hours"), 48)
        self.assertEqual(loaded.get("favorite_projects"), ["demo"])
        self.assertEqual(loaded.get("project_notes"), {"demo": "test note"})

    def test_invalid_setting_does_not_change_saved_values(self):
        settings = Config(self.path)
        with self.assertRaises(ValueError):
            settings.set("cache_ttl_hours", 0)
        self.assertEqual(settings.get("cache_ttl_hours"), 24)
        self.assertFalse(self.path.exists())

    def test_corrupt_config_falls_back_to_defaults(self):
        self.path.write_text("{", encoding="utf-8")

        settings = Config(self.path)

        self.assertEqual(settings.get("theme"), "dark")


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.settings = Config(Path(self.temporary.name) / "config.json")
        self.cache = Cache(Path(self.temporary.name) / "cache", self.settings)

    def tearDown(self):
        self.temporary.cleanup()

    def test_persists_values_and_honors_retention(self):
        self.settings.set("cache_ttl_hours", 1)
        with patch("cache.time.time", return_value=1000):
            self.cache.set("image:example", "Android sparse image")
        with patch("cache.time.time", return_value=1001):
            self.assertEqual(self.cache.get("image:example"), "Android sparse image")
        with patch("cache.time.time", return_value=4600):
            self.assertIsNone(self.cache.get("image:example"))

    def test_disabled_cache_does_not_read_or_write(self):
        self.settings.set("cache_enabled", False)
        self.cache.set("ignored", "value")
        self.assertIsNone(self.cache.get("ignored"))
        self.assertFalse(self.cache.directory.exists())

    def test_invalid_cache_entry_is_ignored(self):
        self.cache.directory.mkdir()
        self.cache._cache_path("broken").write_text(json.dumps([]), encoding="utf-8")

        self.assertIsNone(self.cache.get("broken"))


if __name__ == "__main__":
    unittest.main()
