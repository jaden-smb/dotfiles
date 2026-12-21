"""Regression tests run with fake desktop commands and isolated home directories."""
import re
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WALLPAPER = ROOT / 'config/hypr/scripts/wallpaper.sh'
PICKER = ROOT / 'config/hypr/scripts/wallpaper-picker.sh'


class DotfilesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.home = self.base / 'home'
        self.home.mkdir()
        self.bin = self.base / 'bin'
        self.bin.mkdir()
        self.env = dict(os.environ, HOME=str(self.home),
                        XDG_CONFIG_HOME=str(self.home / '.config'),
                        XDG_CACHE_HOME=str(self.home / '.cache'),
                        XDG_STATE_HOME=str(self.home / '.local/state'),
                        PATH=str(self.bin) + ':' + os.environ['PATH'],
                        TEST_LOG=str(self.base / 'commands.jsonl'),
                        TEST_DAEMON=str(self.base / 'daemon'))
        mock = '''#!/usr/bin/env python3
import json, os, pathlib, sys
name = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ['TEST_LOG'], 'a') as f:
    f.write(json.dumps([name, *args]) + '\\n')
if name == 'awww' and args == ['query']:
    sys.exit(0 if pathlib.Path(os.environ['TEST_DAEMON']).exists() else 1)
if name == 'awww-daemon': pathlib.Path(os.environ['TEST_DAEMON']).touch()
if name == 'awww' and args and args[0] == 'img': sys.exit(int(os.getenv('TEST_IMG_FAILURE', '0')))
if name == 'wal': sys.exit(int(os.getenv('TEST_WAL_FAILURE', '0')))
if name == 'magick': pathlib.Path(args[-1]).touch()
if name == 'rofi':
    pathlib.Path(os.environ['TEST_MENU']).write_text(sys.stdin.read())
    if os.getenv('TEST_CANCEL'): sys.exit(1)
    print(os.getenv('TEST_CHOICE', '1'))
'''
        for name in ['awww', 'awww-daemon', 'wal', 'hyprctl', 'pgrep', 'pkill', 'magick', 'rofi', 'swaync-client']:
            p = self.bin / name
            p.write_text(mock)
            p.chmod(0o755)

    def run_script(self, script, *args, success=True):
        result = subprocess.run(['bash', str(script), *args], env=self.env,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def commands(self):
        log = self.base / 'commands.jsonl'
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def image(self, name='image with spaces.jpg'):
        p = self.home / 'Pictures/Wallpapers' / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
        return p

    def state(self):
        return self.home / '.local/state/hypr/wallpaper'

    def test_set_persist_and_restore(self):
        image = self.image('image $(touch should-not-exist).jpg')
        self.run_script(WALLPAPER, str(image))
        self.assertEqual(self.state().read_text(), str(image) + '\n')
        cmds = self.commands()
        self.assertIn(['wal', '--cols16', '-n', '-e', '-q', '-i', str(image)], cmds)
        self.assertEqual(sum(c[0] == 'awww-daemon' for c in cmds), 1)
        # A new wallpaper regenerates the theme tokens and reloads the apps.
        tokens = json.loads((self.home / '.cache/theme/tokens.json').read_text())
        self.assertRegex(tokens['accent'], r'^#[0-9a-f]{6}$')
        self.assertIn(['hyprctl', 'reload'], cmds)
        self.assertIn(['swaync-client', '--reload-css'], cmds)
        before = len(cmds)
        self.run_script(WALLPAPER, '--restore')
        restored = self.commands()[before:]
        self.assertTrue(any(c[:2] == ['awww', 'img'] for c in restored))
        self.assertFalse(any(c[0] in ['wal', 'awww-daemon', 'hyprctl'] for c in restored))

    def test_failures_do_not_replace_saved_selection(self):
        old = self.image('old.jpg')
        self.run_script(WALLPAPER, str(old))
        new = self.image('new.png')
        for failure in ['TEST_WAL_FAILURE', 'TEST_IMG_FAILURE']:
            self.env[failure] = '1'
            self.run_script(WALLPAPER, str(new), success=False)
            self.assertEqual(self.state().read_text().strip(), str(old))
            self.env.pop(failure)

    def test_empty_restore_and_missing_image(self):
        self.run_script(WALLPAPER, '--restore')
        self.assertFalse(self.state().exists())
        self.run_script(WALLPAPER, str(self.home / 'missing.png'), success=False)
        self.assertFalse(self.state().exists())
        self.assertFalse(any(c[0] == 'wal' for c in self.commands()))

    def test_random_and_picker_duplicate_basenames(self):
        first = self.image('first/same.jpg')
        second = self.image('second/same.jpg')
        self.env['TEST_MENU'] = str(self.base / 'menu')
        self.env['TEST_CHOICE'] = '2'
        self.run_script(PICKER)
        self.assertEqual(self.state().read_text().strip(), str(second))
        menu = Path(self.env['TEST_MENU']).read_text().splitlines()
        self.assertEqual(len(menu), 3)
        self.assertNotEqual(menu[1].split('\x00icon\x1f')[1], menu[2].split('\x00icon\x1f')[1])
        self.run_script(WALLPAPER, '--random')
        self.assertIn(self.state().read_text().strip(), [str(first), str(second)])
        self.env['TEST_CANCEL'] = '1'
        before = self.state().read_text()
        self.run_script(PICKER)
        self.assertEqual(self.state().read_text(), before)

    def test_installer_backup_xdg_and_idempotency(self):
        repo = self.base / 'repo'
        repo.mkdir()
        shutil.copy2(ROOT / 'install.sh', repo / 'install.sh')
        (repo / 'config').symlink_to(ROOT / 'config')
        (repo / 'home').symlink_to(ROOT / 'home')
        target = Path(self.env['XDG_CONFIG_HOME'])
        target.mkdir()
        (target / 'hypr').mkdir()
        (target / 'hypr/old.conf').write_text('old settings')
        self.run_script(repo / 'install.sh')
        self.assertTrue((target / 'hypr').is_symlink())
        self.assertTrue((target / 'wal/templates/colors-hyprland.conf').exists())
        self.assertTrue((target / 'fastfetch').is_symlink())
        self.assertFalse((target / 'nvim').exists())
        saved = list((repo / '.backup').glob('*/**/old.conf'))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].read_text(), 'old settings')
        palette = Path(self.env['XDG_CACHE_HOME']) / 'theme/tokens.json'
        self.assertIn('"accent"', palette.read_text())
        palette.write_text('existing palette')
        backups = list((repo / '.backup').iterdir())
        self.run_script(repo / 'install.sh')
        self.assertEqual(palette.read_text(), 'existing palette')
        self.assertEqual(list((repo / '.backup').iterdir()), backups)

    def test_installer_dry_run_preserves_existing_files(self):
        repo = self.base / 'repo'
        repo.mkdir()
        shutil.copy2(ROOT / 'install.sh', repo / 'install.sh')
        (repo / 'config').symlink_to(ROOT / 'config')
        (repo / 'home').symlink_to(ROOT / 'home')
        target = Path(self.env['XDG_CONFIG_HOME'])
        target.mkdir()
        existing = target / 'hypr'
        existing.mkdir()
        (existing / 'custom.conf').write_text('keep me')
        result = self.run_script(repo / 'install.sh', '--dry-run')
        self.assertIn('DRY RUN:', result.stdout)
        self.assertEqual((existing / 'custom.conf').read_text(), 'keep me')
        self.assertFalse((repo / '.backup').exists())
        self.assertFalse((Path(self.env['XDG_CACHE_HOME']) / 'theme').exists())

    def test_config_formats_and_shell_syntax(self):
        import tomllib
        for p in list((ROOT / 'config').rglob('*.json')) + list((ROOT / 'config').rglob('*.jsonc')):
            json.loads(p.read_text())
        for p in (ROOT / 'config').rglob('*.toml'):
            tomllib.loads(p.read_text())
        scripts = [ROOT / 'install.sh', ROOT / 'doctor.sh', *(ROOT / 'config').rglob('*.sh'), *(ROOT / 'packages').glob('*.sh')]
        for p in scripts:
            subprocess.run(['bash', '-n', str(p)], check=True)
        if shutil.which('zsh'):
            for p in [ROOT / 'config/zsh/.zshrc', *(ROOT / 'config/zsh').glob('*.zsh')]:
                subprocess.run(['zsh', '-n', str(p)], check=True)

    # ── Responsive Fastfetch ──────────────────────────────────────────────────

    def fastfetch_env(self, **overrides):
        return {**self.env, 'XDG_CONFIG_HOME': str(ROOT / 'config'),
                'TERM': 'xterm-ghostty', 'COLORTERM': 'truecolor',
                'DCONF_PROFILE': '/dev/null', 'TMUX': '', 'ZELLIJ': '', 'HERDR_ENV': '',
                'SSH_CONNECTION': '', 'SSH_TTY': '', 'FF_GREETING': '', 'FF_LOGO': '',
                **overrides}

    def fake_fastfetch(self):
        script = self.bin / 'fastfetch'
        script.write_text(r'''#!/usr/bin/env python3
import json, os, sys, time
with open(os.environ['TEST_LOG'], 'a') as log:
    print(json.dumps(sys.argv[1:]), file=log)
if os.environ.get('FF_TEST_DELAY'):
    time.sleep(.2)
print('OS\033[11GArch Linux')
print('Kernel\033[11G7.0')
print('Memory\033[11G4 GiB / 8 GiB')
print('Uptime\033[11G一個小時')
''')
        script.chmod(0o755)

    def pty_zsh(self, script, cols, rows, cell=(10, 21), resize=None, **env):
        import errno
        import fcntl
        import pty
        import struct
        import termios
        import time
        if not shutil.which('zsh'):
            self.skipTest('zsh is not installed')

        def set_size(fd, w, h):
            fcntl.ioctl(fd, termios.TIOCSWINSZ,
                        struct.pack('HHHH', h, w, w * cell[0], h * cell[1]))

        Path(self.env['TEST_LOG']).unlink(missing_ok=True)
        pid, fd = pty.fork()
        if pid == 0:
            set_size(0, cols, rows)
            os.execvpe('zsh', ['zsh', '-f', '-c',
                              f'source "{ROOT / "config/zsh/fastfetch.zsh"}"; {script}'],
                       self.fastfetch_env(**env))
        output = bytearray()
        try:
            if resize:
                deadline = time.monotonic() + 5
                log = Path(self.env['TEST_LOG'])
                while not log.exists() and time.monotonic() < deadline:
                    time.sleep(.005)
                self.assertTrue(log.exists(), 'Fastfetch did not start')
                for w, h in resize:
                    set_size(fd, w, h)
            while True:
                try:
                    chunk = os.read(fd, 65536)
                except OSError as exc:
                    if exc.errno != errno.EIO:
                        raise
                    break
                if not chunk:
                    break
                output.extend(chunk)
        finally:
            os.close(fd)
            _, status = os.waitpid(pid, 0)
        self.assertEqual(status, 0, output.decode('utf-8', 'replace'))
        return output.decode('utf-8', 'replace')

    def test_fastfetch_greeting_layout_and_options(self):
        self.fake_fastfetch()
        tokens = Path(self.env['XDG_CACHE_HOME']) / 'theme/tokens.json'
        tokens.parent.mkdir(parents=True)
        tokens.write_text('{"accent": "#6486b4"}')
        cases = (
            (160, 45, '', 'config'), (120, 35, '', 'config'), (100, 30, '', 'config'),
            (99, 30, '', 'medium'), (100, 26, '', 'config'), (100, 25, '', 'medium'),
            (80, 24, '', 'medium'), (32, 16, '', 'medium'), (31, 16, '', 'minimal'),
            (32, 15, '', 'minimal'), (20, 5, '', 'minimal'),
            (60, 20, '', 'medium'), (58, 12, '', 'medium'), (57, 12, '', 'minimal'),
            (58, 11, '', 'minimal'), (40, 15, '', 'minimal'), (30, 10, '', 'minimal'),
            (145, 8, '', 'minimal'), (24, 42, '', 'minimal'), (8, 42, '', None),
            (100, 3, '', None), (160, 45, 'medium', 'medium'), (160, 45, 'narrow', 'minimal'),
            (160, 45, 'off', None),
        )
        for cols, rows, cap, config in cases:
            with self.subTest(cols=cols, rows=rows, cap=cap):
                self.pty_zsh('_ff_greeting', cols, rows, FF_GREETING=cap)
                calls = self.commands()
                self.assertEqual(len(calls), int(config is not None))
                if config:
                    self.assertEqual(Path(calls[0][1]).name, config + '.jsonc')
                    self.assertIn('#6486b4', calls[0])

        self.pty_zsh('ff-medium --pipe', 120, 35)
        self.assertEqual(self.commands()[0][-1], '--pipe')
        self.assertEqual(Path(self.commands()[0][1]).name, 'medium.jsonc')

    def test_fastfetch_uses_fresh_geometry_and_does_not_rerun_on_resize(self):
        self.fake_fastfetch()
        output = self.pty_zsh(
            '_ff_greeting', 160, 45, resize=[(120, 35), (80, 24), (30, 10), (24, 8)],
            FF_TEST_DELAY='1',
        )
        self.assertEqual(len(self.commands()), 1)
        self.assertIn('Mem', output)
        self.assertNotIn('Memory', output)
        self.assertNotIn('\x1b_Ga=T,', output)
        self.assert_screen_fits(output, 24, 8)

    def assert_screen_fits(self, output, cols, rows):
        import unicodedata
        clean = re.sub(r'\x1b_G[^\x1b]*\x1b\\|\x1b\[[0-9;:]*m', '', output)
        text, _, cursor = clean.partition('\x1b[')
        lines = text.replace('\r', '').splitlines()
        self.assertLessEqual(len(lines), rows - 3)
        for line in lines:
            width = sum(2 if unicodedata.east_asian_width(c) in 'WF' else 1
                        for c in line if not unicodedata.combining(c))
            self.assertLess(width, cols, line)
        if cursor:
            movement = re.fullmatch(r'(\d+)A\x1b\[\d+C\r\x1b\[(\d+)B', cursor)
            self.assertIsNotNone(movement, cursor)
            up, down = movement.groups()
            self.assertEqual(int(up), len(lines), output[:900])
            self.assertEqual(up, down)

    def test_fastfetch_real_layout_matrix(self):
        import base64
        if not shutil.which('fastfetch'):
            self.skipTest('Fastfetch is not installed')
        image = Path(os.environ.get('HOME', '')) / 'Pictures/logos/rimuru.png'
        payload = image.read_bytes() if image.is_file() else b''
        cases = ((160, 45, 40, True), (120, 35, 40, True), (100, 30, 40, True),
                 (80, 24, 25, True), (60, 20, 19, False), (40, 15, 0, False),
                 (30, 10, 0, False), (145, 8, 0, False), (24, 42, 0, False),
                 (40, 37, 18, False), (32, 16, 14, False), (200, 60, 40, True),
                 (13, 5, 0, False))
        for cols, rows, logo_cols, palette in cases:
            for cell in ((10, 21), (14, 28), (0, 0)):
                with self.subTest(cols=cols, rows=rows, cell=cell):
                    output = self.pty_zsh('ff; print -r -- "<done>"', cols, rows, cell,
                                          FF_LOGO=str(image))
                    self.assertIn('<done>', output)
                    render = output.partition('<done>')[0]
                    self.assert_screen_fits(render, cols, rows)
                    self.assertEqual('█' in render, palette)
                    labels = re.sub(r'\x1b_G[^\x1b]*\x1b\\|\x1b\[[0-9;:]*m|\r', '', render)
                    starts = re.findall(r'(?m)^( *(?:OS|Kernel|Mem(?:ory)?) +)\S', labels)
                    self.assertEqual(len(starts), 2 if cols < 20 or rows < 8 else 3)
                    self.assertEqual(len({len(start) for start in starts}), 1)
                    if cols < 16:
                        self.assertRegex(labels, r'(?m)^OS  \S+')
                        self.assertNotIn('/', labels)
                    frames = re.findall(r'\x1b_G([^;\x1b]*);([^\x1b]+)\x1b\\', render)
                    self.assertEqual(bool(frames), bool(logo_cols and payload and cell[0]))
                    if frames:
                        keys = dict(item.split('=') for item in frames[0][0].split(','))
                        self.assertEqual(keys['C'], '1')
                        self.assertEqual(keys['q'], '2')
                        self.assertNotIn('r', keys)
                        if cols < 58:
                            center = (cols - int(keys['c'])) // 2
                            self.assertIn(f'\x1b[{center}C\x1b_Ga=T,', render)
                        if cell == (10, 21):
                            self.assertLessEqual(int(keys['c']), logo_cols)
                        self.assertTrue(all(len(data) <= 4096 for _, data in frames))
                        self.assertEqual(base64.b64decode(''.join(s for _, s in frames)), payload)

    def test_fastfetch_image_fallbacks(self):
        if not shutil.which('fastfetch'):
            self.skipTest('Fastfetch is not installed')
        image = Path(os.environ.get('HOME', '')) / 'Pictures/logos/rimuru.png'
        for env in ({'TERM': 'xterm-256color'}, {'TMUX': '/tmp/fake'}, {'ZELLIJ': '0'},
                    {'SSH_TTY': '/dev/pts/3'}, {'FF_LOGO': str(self.base / 'missing.png')}):
            with self.subTest(env=env):
                output = self.pty_zsh('_ff_greeting', 80, 24,
                                      **{'FF_LOGO': str(image), **env})
                self.assertIn('OS', output)
                self.assertNotIn('\x1b_Ga=T,', output)
        result = subprocess.run(['zsh', '-f', '-c',
                                 f'source "{ROOT / "config/zsh/fastfetch.zsh"}"; _ff_greeting; ff'],
                                env=self.fastfetch_env(FF_LOGO=str(image)), capture_output=True,
                                text=True, timeout=15, check=True)
        self.assertEqual(len(re.findall(r'(?m)^OS +\S', result.stdout)), 1)
        self.assertNotIn('\x1b', result.stdout)

    def test_fastfetch_intro_resizes_until_the_first_keystroke(self):
        import fcntl
        import pty
        import select
        import signal
        import struct
        import termios
        import time

        if not shutil.which('zsh') or not shutil.which('clear'):
            self.skipTest('Zsh and clear are required')
        self.fake_fastfetch()
        (self.home / '.zshrc').write_text(f'''
            bindkey -e
            source "{ROOT / "config/zsh/fastfetch.zsh"}"
            function clear {{ _ff_clear "$@" }}
            function _ghostty_precmd {{ : }}
            function _ghostty_preexec {{ : }}
            PS1="test> "
            _ff_start
        ''')

        def set_size(fd, cols, rows):
            fcntl.ioctl(fd, termios.TIOCSWINSZ,
                        struct.pack('HHHH', rows, cols, 10 * cols, 21 * rows))

        def read_screen(until=None, timeout=2):
            data = bytearray()
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if not select.select([fd], [], [], max(0, end - time.monotonic()))[0]:
                    break
                buffer = os.read(fd, 65536)
                if not buffer:
                    break
                data.extend(buffer)
                if until and until in data:
                    break
            return bytes(data)

        archive = b'\x1b[22J'
        clear_viewport = b'\x1b[H\x1b[J'
        delete_image = b'\x1b_Ga=d,'
        ready = b'\x1b]133;P;k=i\x07\x1b]133;B\x07'

        def assert_panel_untouched(data):
            for marker in (archive, clear_viewport, delete_image, ready,
                           b'\x1b[2J', b'\x1b[3J', b'\x1b[?1049l'):
                self.assertNotIn(marker, data)

        pid, fd = pty.fork()
        if pid == 0:
            set_size(0, 120, 35)
            os.execvpe('zsh', ['zsh', '-i'], self.fastfetch_env(
                ZDOTDIR=str(self.home), GHOSTTY_SURFACE_ID='test-surface', _FF_GREETING_SURFACE='',
                TMPDIR=str(self.base),
            ))
        try:
            startup = read_screen(ready)
            self.assertIn(archive, startup)
            self.assertIn(ready, startup)
            self.assertNotIn(b'\x1b[?1049h', startup)
            self.assertFalse(list(self.base.glob('zsh-fastfetch.*')))
            # Separate resizes are important: a watcher registered in WINCH
            # can miss every subsequent event once ZLE is already in poll().
            for cols, rows in ((80, 24), (40, 30), (145, 8), (20, 5), (120, 35)):
                set_size(fd, cols, rows)
                frame = read_screen(ready)
                self.assertEqual(frame.count(ready), 1, (cols, rows, frame))
                self.assertIn(clear_viewport, frame)
                self.assertNotIn(archive, frame)
                self.assertNotIn(b'\x1b[?1049h', frame)

            calls = len(self.commands())
            os.kill(pid, signal.SIGWINCH)
            self.assertNotIn(ready, read_screen(timeout=.3))
            self.assertEqual(len(self.commands()), calls)
            for cols, rows in ((93, 48), (40, 37), (100, 26), (30, 10)):
                set_size(fd, cols, rows)
            self.assertEqual(read_screen(ready).count(ready), 1)
            self.assertEqual(len(self.commands()), calls + 1)

            calls = len(self.commands())
            # A resize already queued when typing begins must be cancelled.
            set_size(fd, 38, 20)
            os.write(fd, b'p')
            first_key = read_screen(timeout=.3)
            self.assertIn(b'p', first_key)
            assert_panel_untouched(first_key)
            os.write(fd, b'rint -r -- kept')
            assert_panel_untouched(read_screen(b'kept'))
            set_size(fd, 40, 20)
            assert_panel_untouched(read_screen(timeout=.25))
            self.assertEqual(len(self.commands()), calls)
            os.write(fd, b'-input\n')
            self.assertIn(b'\r\nkept-input\r\n', read_screen(b'\r\nkept-input\r\n'))

            os.write(fd, b'print start; sleep .4; print end\n')
            self.assertIn(b'\r\nstart\r\n', read_screen(b'\r\nstart\r\n'))
            set_size(fd, 80, 24)
            foreground = read_screen(b'end\r\n')
            self.assertIn(b'end\r\n', foreground)
            self.assertNotIn(ready, foreground)

            for _ in range(2):
                os.write(fd, b'clear\n')
                intro = read_screen(ready)
                self.assertIn(archive, intro)
                self.assertIn(ready, intro)
                self.assertNotIn(b'\x1b[3J', intro)
            set_size(fd, 40, 37)
            self.assertIn(ready, read_screen(ready))
            os.write(fd, b'\x03')
            assert_panel_untouched(read_screen(timeout=.3))
            os.write(fd, b'fc -l -5\n')
            history = read_screen(b'print -r -- kept-input')
            assert_panel_untouched(history)
            self.assertIn(b'print -r -- kept-input', history)
            os.write(fd, b'sleep 5 &\n')
            busy = b'\x1b7\r\x1b]133;C\x07\x1b8'
            self.assertIn(busy, read_screen(busy))
        finally:
            os.close(fd)
            os.waitpid(pid, 0)

    def test_fastfetch_cpu_short_name(self):
        script = ROOT / 'config/fastfetch/cpu-short.awk'
        for model, threads, expected in [
                ('Intel(R) Core(TM) i5-1035G1 CPU @ 1.00GHz', 8, 'Intel i5-1035G1 (8T)'),
                ('11th Gen Intel(R) Core(TM) i7-1165G7 @ 2.80GHz', 8, 'Intel i7-1165G7 (8T)'),
                ('AMD Ryzen 7 5800H with Radeon Graphics', 16, 'AMD Ryzen 7 5800H (16T)'),
                ('AMD Ryzen 9 7950X 16-Core Processor', 32, 'AMD Ryzen 9 7950X (32T)'),
                ('Intel(R) Xeon(R) CPU E5-2680 v4 @ 2.40GHz', 2, 'Intel Xeon E5-2680 v4 (2T)'),
                ('', 1, 'Unknown CPU (1T)')]:
            cpuinfo = ''.join(f'processor\t: {i}\n' + (f'model name\t: {model}\n' if model else '')
                              for i in range(threads))
            result = subprocess.run(['awk', '-f', str(script)], input=cpuinfo,
                                    capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, expected + '\n')

    def test_referenced_scripts_exist(self):
        # Keybinds, startup commands and bar modules must point at real, executable scripts.
        patterns = [
            (re.compile(r'\$\{XDG_CONFIG_HOME:-\$HOME/\.config\}/([\w/.-]+\.(?:sh|py))'), ''),
            (re.compile(r'\$HOME/\.config/([\w/.-]+\.(?:sh|py))'), ''),
            (re.compile(r'scripts \.\. "([\w.-]+\.(?:sh|py))'), 'hypr/scripts/'),
        ]
        sources = [p for ext in ('*.lua', '*.conf', '*.jsonc')
                   for p in (ROOT / 'config').rglob(ext)]
        found = set()
        for source in sources:
            text = source.read_text()
            for pattern, prefix in patterns:
                for name in pattern.findall(text):
                    target = ROOT / 'config' / (prefix + name)
                    found.add(target)
                    self.assertTrue(target.is_file(), f'{source.relative_to(ROOT)} -> missing {prefix + name}')
                    self.assertTrue(os.access(target, os.X_OK), f'{prefix + name} is not executable')
        self.assertGreater(len(found), 10)

    def test_palette_templates(self):
        class Color:
            strip = 'aabbcc'

            def __format__(self, spec):
                return '#aabbcc'

        values = {name: Color() for name in ['background', 'foreground', 'color1', 'color2', 'color8']}
        for p in (ROOT / 'config/wal/templates').iterdir():
            rendered = p.read_text().format(**values)
            self.assertIn('aabbcc', rendered)

    def test_lua_modules_and_palette_fallback(self):
        import ctypes
        import ctypes.util
        from unittest.mock import patch

        # Prefer Lua 5.5, which Hyprland 0.57 links against; fall back to 5.4.
        library = ctypes.util.find_library('lua5.5') or ctypes.util.find_library('lua5.4')
        if not library:
            self.skipTest('Lua 5.5 or 5.4 shared library is not installed')
        lib = ctypes.CDLL(library)
        lib.luaL_newstate.restype = ctypes.c_void_p
        if hasattr(lib, 'luaL_openlibs'):
            lib.luaL_openlibs.argtypes = [ctypes.c_void_p]
            open_libs = lib.luaL_openlibs
        else:
            # Lua 5.5 turned luaL_openlibs into a macro over luaL_openselectedlibs(L, ~0, 0).
            lib.luaL_openselectedlibs.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
            open_libs = lambda state: lib.luaL_openselectedlibs(state, ~0, 0)
        lib.luaL_loadfilex.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
        lib.lua_pcallk.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_ssize_t, ctypes.c_void_p]
        lib.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        lib.lua_tolstring.restype = ctypes.c_char_p
        lib.lua_close.argtypes = [ctypes.c_void_p]
        palette = Path(self.env['XDG_CACHE_HOME']) / 'theme/hyprland.conf'
        fixtures = [('', 'rgba(6fa3efee)', 'rgba(5c6370aa)', 'jaden'),
                    ('$accent = rgb(aabbcc)\n$inactive = rgba(112233ee)\n', 'rgb(aabbcc)', 'rgba(112233ee)', 'jaden'),
                    ('$accent = os.execute("false")\n$inactive = invalid\n', 'rgba(6fa3efee)', 'rgba(5c6370aa)', 'jaden'),
                    # Unknown hostnames, and names that are not plain words, use machines/default.lua.
                    ('', 'rgba(6fa3efee)', 'rgba(5c6370aa)', 'no-such-host')]
        for content, active, inactive, machine in fixtures:
            if content:
                palette.parent.mkdir(parents=True, exist_ok=True)
                palette.write_text(content)
            with patch.dict(os.environ, dict(self.env, TEST_ACTIVE=active, TEST_INACTIVE=inactive, DOTFILES_MACHINE=machine)):
                state = lib.luaL_newstate()
                try:
                    open_libs(state)
                    # loadfile in the harness resolves the repository's relative modules.
                    old_cwd = Path.cwd()
                    try:
                        os.chdir(ROOT)
                        status = lib.luaL_loadfilex(state, b'tests/check_hypr.lua', None)
                        if not status:
                            status = lib.lua_pcallk(state, 0, -1, 0, 0, None)
                        error = lib.lua_tolstring(state, -1, None) if status else b''
                        self.assertEqual(status, 0, error.decode())
                    finally:
                        os.chdir(old_cwd)
                finally:
                    lib.lua_close(state)


if __name__ == '__main__':
    unittest.main()
