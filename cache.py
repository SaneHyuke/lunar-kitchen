"""Small persistent cache for image analysis results."""
import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

from config import config


def _default_cache_dir():
    cache_home = Path(
        os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    )
    return cache_home / "lunar-kitchen"


class Cache:
    def __init__(self, cache_dir=None, settings=None):
        self.directory = Path(cache_dir) if cache_dir is not None else _default_cache_dir()
        self.settings = settings or config

    def _cache_path(self, key):
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.directory / f"{digest}.json"

    def get(self, key):
        if not self.settings.get("cache_enabled"):
            return None
        path = self._cache_path(key)
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(entry, dict) or entry.get("key") != key:
            return None
        timestamp = entry.get("timestamp")
        if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)):
            path.unlink(missing_ok=True)
            return None
        ttl = self.settings.get("cache_ttl_hours") * 3600
        if time.time() - timestamp >= ttl:
            path.unlink(missing_ok=True)
            return None
        return entry.get("value")

    def set(self, key, value):
        if not self.settings.get("cache_enabled"):
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        entry = {"key": key, "timestamp": time.time(), "value": value}
        descriptor, temporary = tempfile.mkstemp(prefix=".cache-", dir=self.directory)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as cache_file:
                json.dump(entry, cache_file)
                cache_file.write("\n")
            os.replace(temporary, self._cache_path(key))
        except (OSError, TypeError, ValueError):
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            raise

    def clear(self):
        if not self.directory.exists():
            return
        for path in self.directory.glob("*.json"):
            path.unlink()


cache = Cache()
