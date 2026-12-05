"""Static checks for the distribution/packaging pipeline."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import gui
import i18n

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

APP_MODULES = (
    "gui.py",
    "kitchen.py",
    "config.py",
    "cache.py",
    "theme.py",
    "i18n.py",
    "filesystems.py",
)


class BundleManifestTests(unittest.TestCase):
    def test_shared_manifest_lists_every_module(self):
        script = (ROOT / "scripts" / "lib_bundle.sh").read_text(encoding="utf-8")
        for module in APP_MODULES:
            with self.subTest(module=module):
                self.assertIn(module, script)

    def test_linux_bundle_uses_shared_manifest(self):
        script = (ROOT / "scripts" / "build_linux_x64.sh").read_text(encoding="utf-8")
        self.assertIn("lib_bundle.sh", script)
        self.assertIn("verify_app_payload", script)

    def test_deb_and_android_builds_use_shared_manifest(self):
        for name in ("build_deb.sh", "build_android_termux.sh"):
            with self.subTest(script=name):
                script = (ROOT / "scripts" / name).read_text(encoding="utf-8")
                self.assertIn("lib_bundle.sh", script)
                self.assertIn("verify_app_payload", script)


class LauncherTests(unittest.TestCase):
    def test_launchers_resolve_symlinks(self):
        for name in ("lunar-kitchen", "gui.sh"):
            with self.subTest(launcher=name):
                text = (ROOT / name).read_text(encoding="utf-8")
                self.assertIn("readlink -f", text)

    def test_frozen_root_uses_executable_directory(self):
        with mock.patch.object(gui.sys, "frozen", True, create=True), \
                mock.patch.object(gui.sys, "executable", "/tmp/LunarKitchen/LunarKitchen.exe"):
            self.assertEqual(gui._bundle_root(), "/tmp/LunarKitchen")

    def test_development_root_uses_source_directory(self):
        self.assertEqual(Path(gui.ROOT), ROOT)

    def test_data_home_override(self):
        with tempfile.TemporaryDirectory() as temporary:
            with mock.patch.dict(os.environ, {"LUNAR_KITCHEN_HOME": temporary}):
                self.assertEqual(Path(gui._default_data_root()), Path(temporary))

    def test_data_root_falls_back_when_app_dir_is_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            env = {k: v for k, v in os.environ.items() if k != "LUNAR_KITCHEN_HOME"}
            env["XDG_DATA_HOME"] = temporary
            with mock.patch.object(gui, "ROOT", "/proc/lunar-kitchen-readonly"), \
                    mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(
                    Path(gui._default_data_root()),
                    Path(temporary) / "lunar-kitchen",
                )

    def test_launcher_resolves_symlink_into_bundle(self):
        # Simula /usr/bin/lunar-kitchen -> /opt/lunar-kitchen/lunar-kitchen.
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            bundle = base / "opt" / "lunar-kitchen"
            (bundle / "tools").mkdir(parents=True)
            (bundle / "tools" / "checker").write_text("", encoding="utf-8")
            (bundle / "gui.py").write_text("", encoding="utf-8")
            shutil.copy2(ROOT / "lunar-kitchen", bundle / "lunar-kitchen")
            (bundle / "lunar-kitchen").chmod(0o755)

            link = base / "lunar-kitchen"
            link.symlink_to(bundle / "lunar-kitchen")

            bindir = base / "bin"
            bindir.mkdir()
            log = base / "launch-args"
            fake = bindir / "python3"
            fake.write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "-c" ]; then exit 0; fi\n'
                'printf "%s\\n" "$@" > "$LUNAR_LAUNCH_LOG"\n',
                encoding="utf-8",
            )
            fake.chmod(0o755)

            env = os.environ.copy()
            env["PATH"] = f"{bindir}:{env['PATH']}"
            env["LUNAR_LAUNCH_LOG"] = str(log)

            result = subprocess.run(
                [str(link)],
                cwd=base,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                log.read_text(encoding="utf-8").splitlines(),
                [str(bundle / "gui.py")],
            )


class PackagingMetadataTests(unittest.TestCase):
    def test_desktop_entry(self):
        text = (ROOT / "packaging" / "lunar-kitchen.desktop").read_text(encoding="utf-8")
        self.assertIn("Exec=lunar-kitchen", text)
        self.assertIn("Icon=lunar-kitchen", text)
        self.assertIn("Categories=Development;Utility;", text)

    def test_deb_control_template(self):
        text = (ROOT / "packaging" / "deb" / "control.in").read_text(encoding="utf-8")
        self.assertIn("Package: lunar-kitchen", text)
        self.assertIn("Architecture: all", text)
        self.assertIn("Depends: python3", text)
        self.assertIn("python3-tk", text)
        self.assertIn("@VERSION@", text)

    def test_termux_installer_installs_tkinter(self):
        text = (ROOT / "packaging" / "termux" / "install-termux.sh").read_text(encoding="utf-8")
        self.assertIn("python-tkinter", text)
        self.assertIn("com.termux", text.splitlines()[0])

    def test_windows_build_script(self):
        text = (ROOT / "scripts" / "build_windows.ps1").read_text(encoding="utf-8")
        self.assertIn("pyinstaller", text.lower())
        self.assertIn("LunarKitchen", text)
        self.assertIn("Compress-Archive", text)


class WorkflowTests(unittest.TestCase):
    def test_ci_workflow_covers_linux_and_windows(self):
        text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("ubuntu-latest", text)
        self.assertIn("windows-latest", text)
        self.assertIn("python -m unittest discover", text)

    def test_release_workflow_publishes_every_target(self):
        text = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
        self.assertIn("softprops/action-gh-release", text)
        self.assertIn("build_linux_x64.sh", text)
        self.assertIn("build_linux_binary.sh", text)
        self.assertIn("build_deb.sh", text)
        self.assertIn("build_windows.ps1", text)
        self.assertIn("build_android_termux.sh", text)
        self.assertIn("SHA256SUMS", text)


class PlatformMessageTests(unittest.TestCase):
    def test_windows_message_is_translated(self):
        for lang in ("pt", "en", "es"):
            with self.subTest(lang=lang):
                self.assertTrue(i18n.T["linux_only_title"][lang])
                self.assertTrue(i18n.T["linux_only_message"][lang])


if __name__ == "__main__":
    unittest.main()
