"""Exercise wallpaper commands with isolated session and simulated systemd."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "config/hypr/scripts/wallpaper"


class WallpaperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.asset = self.root / "Pictures/Wallpapers/prana-system-error.mp4"
        self.asset.parent.mkdir(parents=True)
        self.asset.touch()
        self.env = dict(os.environ, HOME=str(self.root),
                        XDG_STATE_HOME=str(self.root / "state"),
                        XDG_RUNTIME_DIR=str(self.root / "run"),
                        HYPRLAND_INSTANCE_SIGNATURE="test",
                        WAYLAND_DISPLAY="wayland-test",
                        WALLPAPER_DIR=str(self.asset.parent),
                        PATH=str(self.bin) + ":" + os.environ["PATH"],
                        TEST_ROOT=str(self.root))
        mock = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
root = Path(os.environ["TEST_ROOT"])
name = Path(sys.argv[0]).name
args = sys.argv[1:]
with (root / "log").open("a") as f:
    f.write(json.dumps([name, *args]) + "\\n")
if name == "ffprobe":
    streams = [{"codec_type": "video", "width": 1920, "height": 1080,
                "codec_name": "h264"}]
    if os.getenv("TEST_AUDIO"): streams.append({"codec_type": "audio"})
    print(json.dumps({"streams": streams, "format": {"format_name": "mov,mp4",
                                                     "duration": "10"}}))
elif name == "awww":
    pass
elif name == "hyprctl":
    if args[0] == "monitors":
        print(json.dumps([{"dpmsStatus": not os.getenv("TEST_DPMS_OFF"), "activeWorkspace": {"name": "1", "id": 1},
                           "specialWorkspace": {"name": "", "id": 0}}]))
    else:
        print(json.dumps([{"mapped": True, "hidden": False, "fullscreen": 2 if os.getenv("TEST_FULLSCREEN") else 0,
                           "workspace": {"id": 1}}]))
elif name == "systemd-run":
    if os.getenv("TEST_FAILURE"): sys.exit(1)
    (root / "active").touch()
elif name == "systemctl":
    if "is-active" in args: sys.exit(0 if (root / "active").exists() else 1)
    if "stop" in args: (root / "active").unlink(missing_ok=True)
"""
        for name in ("mpvpaper", "ffprobe", "systemctl", "systemd-run", "hyprctl", "awww"):
            path = self.bin / name
            path.write_text(mock)
            path.chmod(0o755)

    def run_cli(self, *args, success=True):
        result = subprocess.run([str(CLI), *args], env=self.env,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def log(self):
        return [json.loads(line) for line in (self.root / "log").read_text().splitlines()]

    def test_duplicate_start_and_independent_inhibitors(self):
        self.run_cli("animated")
        self.run_cli("start")
        self.assertEqual(sum(c[0] == "systemd-run" for c in self.log()), 1)
        self.run_cli("pause")
        self.run_cli("inhibit", "lock")
        self.run_cli("resume")
        self.assertIn("freeze", self.log()[-1])
        self.run_cli("release", "lock")
        self.assertIn("thaw", self.log()[-1])

    def test_fullscreen_visibility(self):
        self.run_cli("start")
        self.env["TEST_FULLSCREEN"] = "1"
        self.run_cli("sync")
        self.assertIn("freeze", self.log()[-1])
        del self.env["TEST_FULLSCREEN"]
        self.run_cli("sync")
        self.assertIn("thaw", self.log()[-1])

    def test_audio_and_failed_start(self):
        self.env["TEST_AUDIO"] = "1"
        self.run_cli("start", success=False)
        self.assertFalse(any(c[0] == "systemd-run" for c in self.log()))
        del self.env["TEST_AUDIO"]
        self.env["TEST_FAILURE"] = "1"
        self.run_cli("start", success=False)
        self.assertFalse((self.root / "state/hypr/wallpaper-mode").exists())

    def test_configured_path_and_help(self):
        alternative = self.asset.with_name("another video.mp4")
        alternative.touch()
        config = self.root / ".config/hypr/wallpaper-video"
        config.parent.mkdir(parents=True)
        config.write_text("~/Pictures/Wallpapers/another video.mp4\n")
        self.env["XDG_CONFIG_HOME"] = str(self.root / ".config")
        self.asset.unlink()
        self.assertIn("Usage:", self.run_cli("help").stdout)
        self.run_cli("start")
        self.assertTrue(any(c[0] == "ffprobe" and c[-1] == str(alternative) for c in self.log()))

    def test_display_and_sleep_inhibitors(self):
        self.run_cli("start")
        self.env["TEST_DPMS_OFF"] = "1"
        self.run_cli("inhibit", "lock")
        self.run_cli("inhibit", "sleep")
        self.run_cli("release", "lock")
        self.assertIn("freeze", self.log()[-1])
        self.run_cli("release", "sleep")
        self.assertIn("freeze", self.log()[-1])
        del self.env["TEST_DPMS_OFF"]
        self.run_cli("sync")
        self.assertIn("thaw", self.log()[-1])

    def test_static_preference_and_inactive_pause(self):
        self.asset.with_name("default.jpg").touch()
        self.run_cli("start")
        self.run_cli("static")
        self.run_cli("restore")
        self.assertFalse((self.root / "active").exists())
        self.assertEqual((self.root / "state/hypr/wallpaper-mode").read_text().strip(), "static")
        self.run_cli("pause", success=False)
        self.run_cli("animated")
        self.assertTrue((self.root / "active").exists())

    def test_missing_asset(self):
        self.asset.unlink()
        self.run_cli("start", success=False)
        self.assertFalse(any(c[0] == "systemd-run" for c in self.log()))


if __name__ == "__main__":
    unittest.main()
