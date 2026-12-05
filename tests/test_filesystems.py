"""Tests for Android partition image generation (filesystems module)."""
import shutil
import tempfile
import unittest
from pathlib import Path

import filesystems


def tool_available(*tools):
    return all(shutil.which(tool) for tool in tools)


class NormalizationTests(unittest.TestCase):
    def test_partition_is_normalized(self):
        self.assertEqual(filesystems._normalize_partition("System"), "system")
        self.assertEqual(filesystems._normalize_partition("VENDOR"), "vendor")

    def test_invalid_partition_is_rejected(self):
        with self.assertRaises(ValueError):
            filesystems._normalize_partition("boot")

    def test_filesystem_is_normalized(self):
        self.assertEqual(filesystems._normalize_filesystem("EROFS"), "erofs")
        self.assertEqual(filesystems._normalize_filesystem(" ext4 "), "ext4")

    def test_invalid_filesystem_is_rejected(self):
        with self.assertRaises(ValueError):
            filesystems._normalize_filesystem("btrfs")

    def test_size_validation(self):
        self.assertIsNone(filesystems._validate_size(None))
        self.assertEqual(filesystems._validate_size("128"), 128)
        for value in (0, -1, filesystems.MAX_SIZE_MB + 1, "abc", True):
            with self.assertRaises(ValueError):
                filesystems._validate_size(value)


class ToolsTests(unittest.TestCase):
    def test_tools_status_covers_every_filesystem(self):
        status = filesystems.tools_status()
        self.assertEqual(set(status), set(filesystems.FILESYSTEMS))
        for filesystem, tools in status.items():
            self.assertEqual(set(tools), set(filesystems.TOOLS[filesystem]))


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source = self.root / "system"
        self.source.mkdir()
        (self.source / "build.prop").write_text("ro.product.name=lunar\n")
        (self.source / "bin").mkdir()
        (self.source / "bin" / "tool").write_bytes(b"\x7fELF" + b"\0" * 60)

    def tearDown(self):
        self.temporary.cleanup()

    def test_missing_source_is_rejected(self):
        with self.assertRaises(FileNotFoundError):
            filesystems.build_filesystem(
                "system", "erofs", self.root / "missing", self.root / "out.img"
            )

    def test_existing_output_requires_overwrite(self):
        output = self.root / "system.img"
        output.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            filesystems.build_filesystem(
                "system", "erofs", self.source, output
            )

    def test_estimate_size_respects_minimum(self):
        self.assertGreaterEqual(
            filesystems.estimate_size_mb(self.source, "ext4"), filesystems.MIN_SIZE_MB["ext4"]
        )
        self.assertGreaterEqual(
            filesystems.estimate_size_mb(self.source, "f2fs"), filesystems.MIN_SIZE_MB["f2fs"]
        )

    @unittest.skipUnless(tool_available("mkfs.erofs"), "mkfs.erofs not installed")
    def test_builds_erofs_image(self):
        output = self.root / "system-erofs.img"
        result = filesystems.build_filesystem("system", "erofs", self.source, output)
        self.assertTrue(result.is_file())
        self.assertGreater(result.stat().st_size, 0)
        with output.open("rb") as image:
            image.seek(1024)
            self.assertEqual(image.read(4), bytes.fromhex("e2e1f5e0"))

    @unittest.skipUnless(tool_available("mkfs.ext4"), "mkfs.ext4 not installed")
    def test_builds_ext4_image(self):
        output = self.root / "system-ext4.img"
        result = filesystems.build_filesystem(
            "system", "ext4", self.source, output, size_mb=64
        )
        self.assertTrue(result.is_file())
        with output.open("rb") as image:
            image.seek(1080)
            self.assertEqual(image.read(2), bytes.fromhex("53ef"))

    @unittest.skipUnless(
        tool_available("mkfs.f2fs", "sload.f2fs"),
        "mkfs.f2fs/sload.f2fs not installed",
    )
    def test_builds_f2fs_image(self):
        output = self.root / "system-f2fs.img"
        result = filesystems.build_filesystem(
            "system", "f2fs", self.source, output, size_mb=64
        )
        self.assertTrue(result.is_file())
        with output.open("rb") as image:
            image.seek(1024)
            self.assertEqual(image.read(4), bytes.fromhex("1020f5f2"))


if __name__ == "__main__":
    unittest.main()
