"""Clipboard history, Lab mode and tablet VNC privacy, with fake system commands."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'config/hypr/scripts'
CLIPBOARD = SCRIPTS / 'clipboard.sh'
WORK_MODE = SCRIPTS / 'work-mode.sh'
MONITORS = SCRIPTS / 'monitors.sh'

# One fake for every command: logs its arguments, and models systemd user units
# as files in $TEST_UNITS so start/stop/is-active behave consistently.
MOCK = r'''#!/usr/bin/env python3
import json, os, pathlib, sys
name, args = pathlib.Path(sys.argv[0]).name, sys.argv[1:]
units = pathlib.Path(os.environ['TEST_UNITS'])
with open(os.environ['TEST_LOG'], 'a') as f:
    f.write(json.dumps([name, *args]) + '\n')
if name == 'systemd-run':
    unit = next(a.split('=', 1)[1] for a in args if a.startswith('--unit='))
    if os.getenv('TEST_RUN_FAILS'): sys.exit(1)
    if (units / unit).exists(): sys.exit(1)  # systemd refuses a duplicate unit
    (units / unit).write_text(' '.join(args))
elif name == 'systemctl':
    verb, unit = [a for a in args if not a.startswith('-')][:2]
    if verb == 'is-active': sys.exit(0 if (units / unit).exists() else 3)
    if verb == 'stop' and not os.getenv('TEST_STOP_FAILS'): (units / unit).unlink(missing_ok=True)
elif name == 'pgrep':
    sys.exit(0 if os.getenv('TEST_LEGACY') else 1)
elif name == 'hyprctl' and args[:1] == ['monitors']:
    print(os.getenv('TEST_MONITORS', 'Monitor eDP-1'))
elif name == 'rofi':
    print(os.getenv('TEST_CHOICE', 'Left'))
'''


class PrivacyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.home, self.bin, self.runtime, self.units = (
            self.base / n for n in ('home', 'bin', 'run', 'units'))
        for d in (self.home, self.bin, self.runtime, self.units):
            d.mkdir()
        self.runtime.chmod(0o700)
        for name in ['systemd-run', 'systemctl', 'pgrep', 'pkill', 'notify-send', 'hyprctl',
                     'swaync-client', 'powerprofilesctl', 'rofi', 'wayvnc', 'sleep']:
            (self.bin / name).write_text(MOCK)
            (self.bin / name).chmod(0o755)
        self.config = self.home / '.config'
        (self.config / 'hypr').mkdir(parents=True)
        # The real scripts, except the wallpaper restore that monitors.sh calls.
        scripts = self.config / 'hypr/scripts'
        scripts.mkdir()
        for script in SCRIPTS.iterdir():
            (scripts / script.name).symlink_to(script)
        (scripts / 'wallpaper.sh').unlink()
        (scripts / 'wallpaper.sh').write_text('exit 0\n')
        self.env = dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.config),
                        XDG_CACHE_HOME=str(self.home / '.cache'), XDG_RUNTIME_DIR=str(self.runtime),
                        WAYLAND_DISPLAY='wayland-test', PATH=f'{self.bin}:{os.environ["PATH"]}',
                        TEST_LOG=str(self.base / 'log.jsonl'), TEST_UNITS=str(self.units))

    def run_script(self, script, *args, shell='bash', success=True):
        result = subprocess.run([shell, str(script), *args], env=self.env,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout.strip()

    def log(self):
        path = self.base / 'log.jsonl'
        return [json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []

    def running(self):
        return sorted(p.name for p in self.units.iterdir())

    # Clipboard history

    def test_start_records_text_and_images_with_policy(self):
        self.run_script(CLIPBOARD, 'start')
        self.assertEqual(self.running(), ['clipboard-history-image.service', 'clipboard-history-text.service'])
        text = (self.units / 'clipboard-history-text.service').read_text()
        for expected in ['WAYLAND_DISPLAY=wayland-test', 'Restart=on-failure', 'UMask=0077',
                         'wl-paste --type text --watch cliphist -max-items 200 store']:
            self.assertIn(expected, text)
        self.assertEqual(self.run_script(CLIPBOARD, 'status'), 'recording')
        cache = self.home / '.cache/cliphist'
        self.assertEqual(cache.stat().st_mode & 0o777, 0o700)

    def test_start_is_idempotent_and_replaces_stale_watchers(self):
        self.run_script(CLIPBOARD, 'start')
        self.run_script(CLIPBOARD, 'start')  # a fresh login with units left behind
        self.assertEqual(len(self.running()), 2)
        stops = [c for c in self.log() if c[:3] == ['systemctl', '--user', 'stop']]
        self.assertEqual(len(stops), 4)

    def test_existing_history_is_made_private(self):
        db = self.home / '.cache/cliphist/db'
        db.parent.mkdir(parents=True)
        db.touch(mode=0o644)
        self.run_script(CLIPBOARD, 'start')
        self.assertEqual(db.stat().st_mode & 0o777, 0o600)

    def test_pause_and_resume(self):
        self.run_script(CLIPBOARD, 'start')
        self.run_script(CLIPBOARD, 'pause')
        self.assertEqual(self.running(), [])
        self.assertEqual(self.run_script(CLIPBOARD, 'status'), 'paused')
        self.assertIn(['pkill', '-u', str(os.getuid()), '-f',
                       '^wl-paste --type (text|image) --watch cliphist store$'], self.log())
        self.run_script(CLIPBOARD, 'resume')
        self.assertEqual(self.run_script(CLIPBOARD, 'status'), 'recording')

    def test_pause_fails_loudly_when_a_watcher_survives(self):
        self.run_script(CLIPBOARD, 'start')
        self.env['TEST_STOP_FAILS'] = '1'
        self.run_script(CLIPBOARD, 'pause', success=False)
        self.env.pop('TEST_STOP_FAILS')
        self.env['TEST_LEGACY'] = '1'  # an old unmanaged watcher that pkill could not end
        self.run_script(CLIPBOARD, 'pause', success=False)

    def test_resume_fails_when_a_watcher_cannot_start(self):
        self.env['TEST_RUN_FAILS'] = '1'
        self.run_script(CLIPBOARD, 'resume', success=False)

    def test_login_in_lab_mode_stays_paused(self):
        (self.runtime / 'work-mode').write_text('lab\n')
        self.run_script(CLIPBOARD, 'start')
        self.assertEqual(self.running(), [])
        self.assertFalse(any(c[0] == 'systemd-run' for c in self.log()))

    # Lab mode

    def test_lab_mode_pauses_and_every_exit_resumes(self):
        self.run_script(CLIPBOARD, 'start')
        for leave_to in ['normal', 'focus', 'game']:
            self.run_script(WORK_MODE, 'lab')
            self.assertEqual(self.running(), [], leave_to)
            self.assertEqual((self.runtime / 'work-mode').read_text(), 'lab\n')
            self.run_script(WORK_MODE, leave_to)
            self.assertEqual(len(self.running()), 2, leave_to)

    def test_other_mode_changes_leave_recording_alone(self):
        self.run_script(CLIPBOARD, 'start')
        before = len(self.log())
        self.run_script(WORK_MODE, 'focus')
        self.run_script(WORK_MODE, 'normal')
        self.assertFalse(any(c[0] == 'systemd-run' or 'cliphist' in ' '.join(c) for c in self.log()[before:]))
        self.assertEqual(len(self.running()), 2)

    def test_lab_mode_warns_when_pause_fails(self):
        self.run_script(CLIPBOARD, 'start')
        self.env['TEST_STOP_FAILS'] = '1'
        self.run_script(WORK_MODE, 'lab')
        warnings = [c for c in self.log() if c[0] == 'notify-send' and '-u' in c]
        self.assertTrue(warnings and 'critical' in warnings[0])

    # Tablet monitor

    def wayvnc_config(self, text):
        path = self.config / 'wayvnc/config'
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)

    def test_tablet_refuses_without_authenticated_encryption(self):
        for text in [None, 'enable_auth=false\nrsa_private_key_file=k\n', 'enable_auth=true\n']:
            if text is not None:
                self.wayvnc_config(text)
            self.run_script(MONITORS, shell='sh', success=False)
            self.assertFalse(any(c[0] == 'wayvnc' for c in self.log()))
            self.assertFalse(any(c[:3] == ['hyprctl', 'output', 'create'] for c in self.log()))

    def test_tablet_listens_on_loopback_only(self):
        self.wayvnc_config('address=0.0.0.0\nenable_auth=true\nusername=u\npassword=p\nrsa_private_key_file=/k\n')
        self.run_script(MONITORS, shell='sh')
        vnc = [c for c in self.log() if c[0] == 'wayvnc']
        self.assertEqual(vnc, [['wayvnc', '--config', str(self.config / 'wayvnc/config'),
                                '--output', 'tablet', '127.0.0.1', '5901']])
        self.assertTrue((self.runtime / 'wayvnc-tablet.pid').exists())
        self.env['TEST_MONITORS'] = 'Monitor tablet'
        self.run_script(MONITORS, shell='sh')
        self.assertFalse((self.runtime / 'wayvnc-tablet.pid').exists())

    def test_no_wildcard_listener_in_config(self):
        for path in SCRIPTS.iterdir():
            self.assertNotIn('0.0.0.0', path.read_text(), path.name)


if __name__ == '__main__':
    unittest.main()
