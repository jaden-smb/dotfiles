"""Exercise the native SwayNC toggle commands without changing system audio."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "config/swaync/scripts/audio-mute.sh"


class SwayNCAudioTests(unittest.TestCase):
    def setUp(self):
        fake_bin = tempfile.TemporaryDirectory()
        self.addCleanup(fake_bin.cleanup)
        wpctl = Path(fake_bin.name) / "wpctl"
        wpctl.write_text(
            '#!/bin/sh\n'
            'case "$1" in\n'
            '    get-volume) printf "%s\\n" "$TEST_WPCTL_VOLUME"; exit "$TEST_WPCTL_STATUS" ;;\n'
            '    set-mute) printf "%s\\n" "$@" ;;\n'
            'esac\n'
        )
        wpctl.chmod(0o755)
        self.env = dict(os.environ, PATH=fake_bin.name + ":" + os.environ["PATH"],
                        TEST_WPCTL_STATUS="0", TEST_WPCTL_VOLUME="Volume: 0.45")
        self.env.pop("SWAYNC_TOGGLE_STATE", None)

    def run_control(self, device, command, **env):
        return subprocess.run(
            [SCRIPT, device, command], env=self.env | env,
            capture_output=True, text=True, timeout=5,
        )

    def test_reports_mute_and_unmute(self):
        self.assertEqual(self.run_control("output", "get").stdout, "false\n")
        self.assertEqual(self.run_control("input", "get", TEST_WPCTL_VOLUME="Volume: 0.45 [MUTED]").stdout, "true\n")
        failure = self.run_control("output", "get", TEST_WPCTL_STATUS="1")
        self.assertEqual((failure.returncode, failure.stdout), (1, ""))

    def test_applies_an_explicit_state_to_the_correct_target(self):
        for device, target, enabled, value in (
            ("output", "@DEFAULT_AUDIO_SINK@", "true", "1"),
            ("input", "@DEFAULT_AUDIO_SOURCE@", "false", "0"),
        ):
            with self.subTest(device=device):
                result = self.run_control(device, "set", SWAYNC_TOGGLE_STATE=enabled)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(result.stdout.splitlines(), ["set-mute", target, value])
        self.assertEqual(self.run_control("output", "set").returncode, 2)
        self.assertEqual(self.run_control("other", "get").returncode, 2)
