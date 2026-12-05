import tempfile
import unittest
import hashlib
import zlib
import zipfile
from pathlib import Path
from unittest.mock import patch

from cache import Cache
from config import Config
import kitchen
from kitchen import (
    compress_image,
    create_project,
    delete_project,
    export_project,
    import_project,
    image_info,
    image_type,
    import_files,
    list_project_files,
    project_names,
    remove_project_file,
    select_project,
    unpack_super_image,
    verify_image,
)


class ProjectHelpersTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.projects = self.root / "Projects"
        self.projects.mkdir()
        self.project_file = self.root / "tools" / "project"
        self.original_cache = kitchen.analysis_cache
        kitchen.analysis_cache = Cache(
            self.root / "cache",
            Config(self.root / "config.json"),
        )

    def tearDown(self):
        kitchen.analysis_cache = self.original_cache
        self.temporary.cleanup()

    def test_create_and_select_project(self):
        project = create_project(self.projects, "SM-A528B")
        self.assertEqual(project_names(self.projects), ["SM-A528B"])
        self.assertTrue(all((project / area).is_dir() for area in ("Input", "Build", "Output")))

        select_project(self.projects, self.project_file, "SM-A528B")
        self.assertEqual(self.project_file.read_text(encoding="utf-8"), "SM-A528B\n")

    def test_rejects_unsafe_or_duplicate_project_names(self):
        with self.assertRaises(ValueError):
            create_project(self.projects, "../outside")
        create_project(self.projects, "safe-project")
        with self.assertRaises(FileExistsError):
            create_project(self.projects, "safe-project")

    def test_deleting_selected_project_clears_selection(self):
        create_project(self.projects, "demo")
        select_project(self.projects, self.project_file, "demo")

        delete_project(self.projects, self.project_file, "demo")

        self.assertFalse((self.projects / "demo").exists())
        self.assertEqual(self.project_file.read_text(encoding="utf-8"), "")

    def test_image_type_detection_and_import_collision(self):
        project = create_project(self.projects, "demo")
        source = self.root / "super.img"
        source.write_bytes(b"\x3a\xff\x26\xed" + bytes(64))
        self.assertEqual(image_type(source), "Android sparse image")

        first = import_files(project, [source], "Input")[0]
        second = import_files(project, [source], "Input")[0]

        self.assertEqual(first.name, "super.img")
        self.assertEqual(second.name, "super (2).img")
        self.assertEqual(len(list_project_files(project)), 2)

    def test_detects_boot_and_ext4_headers(self):
        boot = self.root / "boot.img"
        boot.write_bytes(b"ANDROID!" + bytes(128))
        ext4 = self.root / "system.img"
        ext4_header = bytearray(4096)
        ext4_header[0x438:0x43A] = b"\x53\xef"
        ext4.write_bytes(ext4_header)

        self.assertEqual(image_type(boot), "Android boot image")
        self.assertEqual(image_type(ext4), "EXT4 filesystem image")

    def test_image_type_reuses_the_persistent_cache(self):
        image = self.root / "image.img"
        image.write_bytes(b"image")

        with patch("kitchen._detect_image_type", return_value="Cached type") as detect:
            self.assertEqual(image_type(image), "Cached type")
            self.assertEqual(image_type(image), "Cached type")

        detect.assert_called_once_with(image)

    def test_image_info_and_hashes_read_the_complete_file(self):
        image = self.root / "system.img"
        image.write_bytes(b"image data")

        info = image_info(image)
        hashes = verify_image(image, chunk_size=3)

        self.assertEqual(info["size"], 10)
        self.assertEqual(info["type"], "Unknown image type")
        self.assertEqual(hashes["MD5"], hashlib.md5(b"image data").hexdigest())
        self.assertEqual(hashes["SHA1"], hashlib.sha1(b"image data").hexdigest())
        self.assertEqual(hashes["SHA256"], hashlib.sha256(b"image data").hexdigest())

    def test_gzip_round_trip_preserves_input_and_output(self):
        source = self.root / "system.img"
        compressed = self.root / "system.img.gz"
        restored = self.root / "restored.img"
        source.write_bytes(b"android image contents" * 100)

        compress_image(source, compressed, "gzip")
        compress_image(compressed, restored, "gunzip")

        self.assertEqual(restored.read_bytes(), source.read_bytes())
        self.assertTrue(source.exists())

    def test_invalid_gzip_does_not_replace_destination(self):
        source = self.root / "broken.gz"
        destination = self.root / "result.img"
        source.write_bytes(b"not gzip")
        destination.write_bytes(b"keep this")

        with self.assertRaises((OSError, EOFError, zlib.error)):
            compress_image(source, destination, "gunzip")

        self.assertEqual(destination.read_bytes(), b"keep this")
        self.assertEqual(list(self.root.glob(".result.img.*")), [])

    def test_project_export_and_import_round_trip(self):
        project = create_project(self.projects, "source")
        (project / "Input" / "nested").mkdir()
        (project / "Input" / "nested" / "system.img").write_bytes(b"system image")
        archive = self.root / "source.zip"
        imported_root = self.root / "Imported"
        imported_root.mkdir()

        export_project(self.projects, "source", archive)
        imported = import_project(imported_root, archive, "restored")

        self.assertEqual(
            (imported / "Input" / "nested" / "system.img").read_bytes(),
            b"system image",
        )
        self.assertTrue(all((imported / area).is_dir() for area in kitchen.PROJECT_AREAS))

    def test_project_import_rejects_traversal_without_writing_outside_root(self):
        archive = self.root / "unsafe.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("source/Input/../../outside.txt", "unsafe")

        with self.assertRaises(ValueError):
            import_project(self.projects, archive, "restored")

        self.assertFalse((self.root / "outside.txt").exists())
        self.assertFalse((self.projects / "restored").exists())

    @patch("kitchen.subprocess.Popen")
    def test_unpack_super_uses_python_orchestrated_tools(self, popen):
        project = create_project(self.projects, "demo")
        source = self.root / "super.img"
        source.write_bytes(b"\x3a\xff\x26\xed" + bytes(64))
        lpunpack = self.root / "lpunpack"
        lpunpack.touch()
        simg2img = self.root / "simg2img"
        simg2img.touch()

        def fake_process(command, **_kwargs):
            if command[0] == str(simg2img):
                Path(command[2]).write_bytes(b"raw-super")
            else:
                Path(command[2], "system.img").write_bytes(b"partition")
            return type("Process", (), {"stdout": ["tool output\n"], "wait": lambda _self: 0})()

        popen.side_effect = fake_process
        result = unpack_super_image(
            source, project, lpunpack, simg2img_path=simg2img
        )

        self.assertEqual([path.name for path in result], ["system.img"])
        self.assertEqual((project / "Output" / "system.img").read_bytes(), b"partition")
        self.assertEqual((project / "Input" / "super.img.raw").read_bytes(), b"raw-super")
        self.assertEqual(popen.call_count, 2)

    def test_remove_project_file_rejects_paths_outside_project(self):
        project = create_project(self.projects, "demo")
        with self.assertRaises(ValueError):
            remove_project_file(project, "../outside.txt")


if __name__ == "__main__":
    unittest.main()
