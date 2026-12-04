import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        self.log = self.root / "launch-args"
        self.python = self.bin_dir / "python3"
        self.python.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "-c" ]; then\n'
            '    [ "${LUNAR_TK_AVAILABLE:-1}" = "1" ]\n'
            "    exit $?\n"
            "fi\n"
            'printf "%s\\n" "$@" > "$LUNAR_LAUNCH_LOG"\n',
            encoding="utf-8",
        )
        self.python.chmod(0o755)
        self.env = os.environ.copy()
        self.env["PATH"] = f"{self.bin_dir}:{self.env['PATH']}"
        self.env["LUNAR_LAUNCH_LOG"] = str(self.log)

    def tearDown(self):
        self.temporary.cleanup()

    def test_direct_and_compatibility_launchers_work_outside_install_directory(self):
        for launcher in ("lunar-kitchen", "gui.sh"):
            with self.subTest(launcher=launcher):
                result = subprocess.run(
                    [str(ROOT / launcher)],
                    cwd=self.root,
                    env=self.env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    self.log.read_text(encoding="utf-8").splitlines(),
                    [str(ROOT / "gui.py")],
                )

    def test_launcher_reports_missing_tkinter(self):
        env = self.env.copy()
        env["LUNAR_TK_AVAILABLE"] = "0"

        result = subprocess.run(
            [str(ROOT / "lunar-kitchen")],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Tkinter is unavailable", result.stderr)
        self.assertFalse(self.log.exists())

    def test_terminal_menu_entry_point_is_removed(self):
        self.assertFalse((ROOT / "start.sh").exists())
