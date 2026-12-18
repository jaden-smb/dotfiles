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

    # ── Responsive Fastfetch (config/zsh/fastfetch.zsh, config/fastfetch/*.jsonc) ──
    LAYOUTS = ['full', 'medium', 'narrow', 'minimal']
    MIN_COLS = {'full': 100, 'medium': 54, 'narrow': 34, 'minimal': 33}

    def zsh(self, script, **env):
        """Run zsh -f with the Fastfetch module sourced; stdout is captured, so not a tty."""
        if not shutil.which('zsh'):
            self.skipTest('zsh is not installed')
        source = f'source {ROOT / "config/zsh/fastfetch.zsh"}\n'
        env = {**self.env, 'HERDR_ENV': '', **env}  # results must not depend on running inside herdr
        return subprocess.run(['zsh', '-f', '-c', source + script], env=env,
                              capture_output=True, text=True, timeout=15)

    def fake_fastfetch(self):
        p = self.bin / 'fastfetch'
        p.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$TEST_LOG.ff"\n')
        p.chmod(0o755)
        return Path(self.env['TEST_LOG'] + '.ff')

    def pty_zsh(self, script, cols, shrink_to=None, **env):
        """Run zsh -f with the Fastfetch module in a COLS-wide pseudo-terminal; return its
        output. With shrink_to, the terminal narrows while the shell is busy in builtins,
        so $COLUMNS is stale when the script reaches ff (as during Hyprland tiling)."""
        import fcntl
        import pty
        import struct
        import termios
        import time
        if not shutil.which('zsh'):
            self.skipTest('zsh is not installed')
        if shrink_to:
            script = 'repeat 400000 :; ' + script
        env = {**self.env, 'COLUMNS': str(cols), 'HERDR_ENV': '', **env}
        pid, fd = pty.fork()
        if pid == 0:
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack('HHHH', 50, cols, 0, 0))
            os.execvpe('zsh', ['zsh', '-f', '-c',
                               f'source {ROOT / "config/zsh/fastfetch.zsh"}; {script}'], env)
        if shrink_to:
            time.sleep(0.1)
            fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', 50, shrink_to, 0, 0))
        output = b''
        while True:
            try:
                chunk = os.read(fd, 65536)
            except OSError:
                break
            if not chunk:
                break
            output += chunk
        os.waitpid(pid, 0)
        return output.decode('utf-8', 'replace')

    def layout_calls(self, log):
        calls = log.read_text().splitlines() if log.exists() else []
        return [c.split()[1].rsplit('/', 1)[1].removesuffix('.jsonc') for c in calls]

    def test_fastfetch_layout_selection(self):
        # The thresholds are computed from logo, label and value widths plus a 2-column margin.
        result = self.zsh('for l in $_ff_layouts; print -r -- "$l $_ff_min_cols[$l]"')
        self.assertEqual(result.stdout.split('\n')[:-1], [f'{k} {v}' for k, v in self.MIN_COLS.items()])
        cases = {(200, 'full'): 'full', (100, 'full'): 'full', (99, 'full'): 'medium',
                 (90, 'full'): 'medium', (54, 'full'): 'medium', (53, 'full'): 'narrow',
                 (40, 'full'): 'narrow', (34, 'full'): 'narrow', (33, 'full'): 'minimal',
                 (32, 'full'): '', (20, 'full'): '', (200, 'medium'): 'medium',
                 (200, 'compact'): 'medium', (200, 'narrow'): 'narrow', (60, 'narrow'): 'narrow',
                 (200, 'minimal'): 'minimal', (200, 'off'): '', (200, 'bogus'): '',
                 ('', 'full'): '', ('abc', 'full'): ''}
        script = ''.join(f"_ff_pick '{cols}' {cap}; print -r -- \"{cols}/{cap}=$REPLY\"\n"
                         for cols, cap in cases)
        result = self.zsh(script)
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = [f'{cols}/{cap}={layout}' for (cols, cap), layout in cases.items()]
        self.assertEqual(result.stdout.splitlines(), expected)

    def test_fastfetch_commands_and_accent(self):
        log = self.fake_fastfetch()
        layouts = Path(self.env['XDG_CONFIG_HOME']) / 'fastfetch'
        tokens = Path(self.env['XDG_CACHE_HOME']) / 'theme/tokens.json'
        tokens.parent.mkdir(parents=True)
        tokens.write_text('{\n  "bg": "#181a20",\n  "accent": "#6486b4"\n}\n')
        script = ('COLUMNS=200; ff; COLUMNS=80; ff; COLUMNS=40; ff; COLUMNS=33; ff\n'
                  'COLUMNS=20; ff || print narrow\n'
                  'ff-full --pipe; ff-medium; ff-compact; ff-narrow; ff-minimal\n'
                  'COLUMNS=200; _ff_greeting\n')
        result = self.zsh(script, COLORTERM='truecolor')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, 'narrow\n')
        self.assertIn('too narrow (20 cols)', result.stderr)
        accent = ' '.join(f'{flag} #6486b4' for flag in
                          ['--color-keys', '--color-title', '--logo-color-1', '--logo-color-2'])
        # ff by width, then the explicit commands (ff-compact is ff-medium). The greeting adds
        # nothing: it never runs when stdout is not a terminal (scripts, pipes, zsh -ic).
        self.assertEqual(log.read_text().splitlines(),
                         [f'--config {layouts}/{name}.jsonc {accent}{extra}' for name, extra in
                          [('config', ''), ('medium', ''), ('narrow', ''), ('minimal', ''),
                           ('config', ' --pipe'), ('medium', ''), ('medium', ''), ('narrow', ''),
                           ('minimal', '')]])
        # Without truecolor, or without theme tokens, the layouts keep their ANSI blue.
        log.unlink()
        self.zsh('ff-minimal', COLORTERM='')
        tokens.unlink()
        self.zsh('ff-minimal', COLORTERM='truecolor')
        self.assertEqual(log.read_text().splitlines(), [f'--config {layouts}/minimal.jsonc'] * 2)

    def test_fastfetch_greeting_on_a_terminal(self):
        log = self.fake_fastfetch()
        # The greeting stops at medium (with the image) unless FF_GREETING says otherwise.
        for cols, cap, layout in [(200, '', 'medium'), (54, '', 'medium'), (53, '', 'narrow'),
                                  (40, '', 'narrow'), (33, '', 'minimal'), (30, '', None),
                                  (200, 'full', 'config'), (80, 'full', 'medium'),
                                  (200, 'narrow', 'narrow'), (200, 'compact', 'medium'),
                                  (200, 'off', None)]:
            log.unlink(missing_ok=True)
            self.pty_zsh('_ff_greeting', cols, FF_GREETING=cap, TERM='xterm-256color')
            self.assertEqual(self.layout_calls(log), [layout] if layout else [], (cols, cap))

    def test_fastfetch_uses_the_real_width_when_columns_is_stale(self):
        # Hyprland can narrow a window while the shell is busy; zsh then still reports the
        # old $COLUMNS. ff and the greeting ask the terminal, so they never pick a layout
        # for the old width (the 46-column window that got the medium layout in testing).
        log = self.fake_fastfetch()
        for script, cols, shrink_to, expected in [('ff', 200, 46, ['narrow']),
                                                  ('ff', 120, 20, []),
                                                  ('_ff_greeting', 200, 60, ['medium'])]:
            log.unlink(missing_ok=True)
            output = self.pty_zsh('print -r -- "stale=$COLUMNS"; ' + script, cols, shrink_to,
                                  TERM='xterm-256color', FF_GREETING='full')
            self.assertIn(f'stale={cols}', output)  # the reproduction really is stale
            self.assertEqual(self.layout_calls(log), expected, (script, cols, shrink_to))

    def test_fastfetch_image_logo_and_fallbacks(self):
        log = self.fake_fastfetch()
        image = self.home / 'Pictures/logos/rimuru.png'
        image.parent.mkdir(parents=True)
        image.write_bytes(b'\x89PNG\r\n\x1a\n')
        cache = Path(self.env['XDG_CACHE_HOME']) / 'fastfetch-logo'
        ghostty = dict(TERM='xterm-ghostty', FF_GREETING='full', TMUX='', ZELLIJ='',
                       SSH_CONNECTION='', SSH_TTY='', HERDR_ENV='')

        def logo(cols, rows, top, left, right):
            name = str(image).lstrip('/').replace('/', '_')
            return (f'--logo-type raw --logo {cache}/{name}-{cols}x{rows}.kitty '
                    f'--logo-width {cols} --logo-height {rows} '
                    f'--logo-padding-top {top} --logo-padding-left {left} --logo-padding-right {right}')
        full, medium = logo(40, 14, 3, 1, 3), logo(17, 6, 1, 1, 2)
        # FF_LOGO defaults to ~/Pictures/logos/rimuru.png; narrow and minimal never draw it.
        cases = [(200, {}, full), (80, {}, medium), (40, {}, None), (33, {}, None),
                 (200, {'FF_LOGO': str(image)}, full),
                 # herdr draws Kitty images from its panes, whatever TERM it sets.
                 (200, {'TERM': 'xterm-256color', 'HERDR_ENV': '1'}, full),
                 # Fallbacks keep the layout's ASCII logo: another terminal, tmux or Zellij,
                 # SSH (also inside herdr), a missing file, or FF_LOGO set empty.
                 (200, {'TERM': 'xterm-256color'}, None), (200, {'TMUX': '/tmp/tmux,1,0'}, None),
                 (200, {'ZELLIJ': '0'}, None),
                 (200, {'SSH_CONNECTION': '10.0.0.1 22 10.0.0.2 22'}, None),
                 (200, {'HERDR_ENV': '1', 'SSH_TTY': '/dev/pts/3'}, None),
                 (200, {'FF_LOGO': str(self.home / 'missing.png')}, None), (200, {'FF_LOGO': ''}, None)]
        for cols, extra, expected in cases:
            log.unlink(missing_ok=True)
            self.pty_zsh('_ff_greeting', cols, **dict(ghostty, **extra))
            call = log.read_text().strip()
            if expected:
                self.assertTrue(call.endswith(expected), (cols, extra, call))
            else:
                self.assertNotIn('--logo', call, (cols, extra))
        # The cached escape draws the PNG inline in its box and asks for no reply.
        escape = (cache / f"{str(image).lstrip('/').replace('/', '_')}-40x14.kitty").read_bytes()
        self.assertEqual(escape, b'\x1b_Ga=T,f=100,q=2,c=40,r=14,m=0;iVBORw0KGgo=\x1b\\')
        # Output that is not a terminal (ff-full --pipe > file) never gets image escapes.
        log.unlink()
        self.zsh('ff-full', **ghostty)
        self.assertNotIn('--logo', log.read_text())

    def test_fastfetch_logo_cache(self):
        # Large images are sent in 4096-byte base64 chunks; the cache is rebuilt only when
        # the image is newer, and the user's interactive aliases (mv -iv, rm -iv from
        # aliasrc) neither print nor prompt while it is written.
        import base64
        image = self.base / 'logo.png'
        payload = os.urandom(7000)
        image.write_bytes(payload)
        script = ('alias mv="mv -iv" rm="rm -iv" mkdir="mkdir -v" cp="cp -iv"\n'
                  f'source {ROOT / "config/zsh/fastfetch.zsh"}\n'
                  f'_ff_logo_file {image} 17 6 && print -r -- $REPLY')
        if not shutil.which('zsh'):
            self.skipTest('zsh is not installed')
        result = subprocess.run(['zsh', '-f', '-c', script], env=self.env, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        cached = Path(result.stdout.strip())
        self.assertEqual(cached.parent, Path(self.env['XDG_CACHE_HOME']) / 'fastfetch-logo')
        chunks = re.findall(rb'\x1b_G([^;]*);([^\x1b]*)\x1b\\', cached.read_bytes())
        self.assertEqual(b''.join(c for _, c in chunks), base64.b64encode(payload))
        self.assertTrue(all(len(c) <= 4096 for _, c in chunks))
        self.assertEqual([k for k, _ in chunks],
                         [b'a=T,f=100,q=2,c=17,r=6,m=1'] + [b'm=1'] * (len(chunks) - 2) + [b'm=0'])
        self.assertEqual(image.read_bytes(), payload)  # the image is only read
        # Fresh cache: reused, not rewritten. A newer image: rebuilt.
        os.utime(cached, (1, 1))
        os.utime(image, (0, 0))
        subprocess.run(['zsh', '-f', '-c', script], env=self.env, capture_output=True, timeout=15)
        self.assertEqual(cached.stat().st_mtime, 1)
        os.utime(image, None)
        subprocess.run(['zsh', '-f', '-c', script], env=self.env, capture_output=True, timeout=15)
        self.assertGreater(cached.stat().st_mtime, 1)

    def fastfetch_geometry(self):
        module = (ROOT / 'config/zsh/fastfetch.zsh').read_text()
        tables = {}
        for name in ['logo_cols', 'label_cols', 'value_cols']:
            body = re.search(rf'_ff_{name}=\(([^)]*)\)', module).group(1).split()
            tables[name] = {k: int(v) for k, v in zip(body[::2], body[1::2])}
        boxes = dict(re.findall(r"(\w+) '(\d+ \d+ \d+ \d+ \d+)'",
                                re.search(r'_ff_logo_box=\(([^)]*)\)', module).group(1)))
        return tables, {k: list(map(int, v.split())) for k, v in boxes.items()}

    def test_fastfetch_image_boxes_keep_the_aspect_ratio(self):
        # kitty-direct stretches the image to the box, so the box must have the image's shape
        # in 10x21 px Ghostty cells, and must always give both sizes (with one, fastfetch
        # clears the screen and scrollback to measure the image).
        import struct
        tables, boxes = self.fastfetch_geometry()
        self.assertEqual(sorted(boxes), ['full', 'medium'])
        image = Path.home() / 'Pictures/logos/rimuru.png'
        if image.is_file():
            header = image.read_bytes()[:24]
            self.assertEqual(header[:8], b'\x89PNG\r\n\x1a\n')
            width, height = struct.unpack('>II', header[16:24])
            ratio = width / height
        else:
            ratio = 2063 / 1518  # the documented image
        for layout, (cols, rows, top, left, right) in boxes.items():
            self.assertGreater(cols, 0)
            self.assertGreater(rows, 0)
            self.assertLess(abs(cols * 10 / (rows * 21) / ratio - 1), 0.01, layout)
            # The logo area the thresholds count is exactly the image with its padding.
            self.assertEqual(tables['logo_cols'][layout], left + cols + right, layout)

    def test_fastfetch_value_budgets(self):
        # Every value is cut to its layout's budget, so no machine's values (a long CPU or
        # monitor name, many packages, a long uptime) can widen a layout past its threshold.
        # {x:-N} prints at most N characters and an ellipsis; numbers have known widths.
        # Memory assumes under 100 GiB per value; larger machines use the 2-column margin.
        numbers = {'all': 5, 'pacman': 5, 'flatpak-all': 4, 'days': 4, 'hours': 2,
                   'minutes': 2, 'used': 8, 'total': 8, 'percentage': 4, 'cores-logical': 3,
                   'width': 4, 'height': 4, 'refresh-rate': 6, 'type': 8, 'size': 4}
        tables, boxes = self.fastfetch_geometry()

        def format_width(text):
            text = re.sub(r'\{\?[\w-]*\}', '', text)  # conditional markers print nothing
            width = 0
            for placeholder, literal in re.findall(r'\{([^}]*)\}|(.)', text):
                if literal:
                    width += 1
                    continue
                cut = re.fullmatch(r'([\w-]+):(-?)(\d+)', placeholder)
                if cut:
                    width += int(cut.group(3)) + (1 if cut.group(2) else 0)
                else:
                    self.assertIn(placeholder, numbers, f'unbounded placeholder {{{placeholder}}}')
                    width += numbers[placeholder]
            return width

        names = {'full': 'config', 'medium': 'medium', 'narrow': 'narrow', 'minimal': 'minimal'}
        for layout, name in names.items():
            config = json.loads((ROOT / f'config/fastfetch/{name}.jsonc').read_text())
            budget = tables['value_cols'][layout]
            # A key width of N leaves N - 1 columns for the label and its gap.
            self.assertEqual(config['display']['key']['width'] - 1, tables['label_cols'][layout], layout)
            longest_label = max(len(m.get('key', m['type'])) for m in config['modules']
                                if isinstance(m, dict) and m['type'] not in ('colors', 'title'))
            self.assertLessEqual(longest_label + 1, tables['label_cols'][layout], layout)
            logo = config['logo']
            if layout in ('narrow', 'minimal'):
                self.assertEqual(logo, {'type': 'none'})
                self.assertEqual(tables['logo_cols'][layout], 0)
            else:  # the ASCII fallback logo must fit the area counted for the image
                ascii_width = {'arch': 37, 'arch_small': 14}[logo['source']]
                padding = logo['padding']
                self.assertLessEqual(padding['left'] + ascii_width + padding['right'],
                                     tables['logo_cols'][layout], layout)
            for module in config['modules']:
                if module in ('separator', 'break'):
                    continue
                self.assertIsInstance(module, dict, f'{layout}: {module} has no bounded format')
                if module['type'] == 'colors':
                    self.assertNotIn(layout, ('narrow', 'minimal'), 'no palette in narrow layouts')
                    block = module['block']
                    count = block['range'][1] - block['range'][0] + 1
                    self.assertLessEqual(block['width'] * min(count, 8), budget, layout)
                    continue
                self.assertIn('format', module, f'{layout}: {module["type"]} has no bounded format')
                self.assertLessEqual(format_width(module['format']), budget,
                                     f'{layout}: {module["type"]} can exceed {budget} columns')

    def test_fastfetch_layouts_fit_their_thresholds(self):
        # Each layout, rendered for real on this machine with the ASCII logo and with the
        # image logo, must fit the narrowest terminal that selects it.
        if not shutil.which('fastfetch'):
            self.skipTest('fastfetch is not installed')
        image = Path.home() / 'Pictures/logos/rimuru.png'
        modes = {'ascii': dict(TERM='xterm-256color', FF_LOGO='', HERDR_ENV='')}
        if image.is_file():
            modes['image'] = dict(TERM='xterm-ghostty', FF_LOGO=str(image), TMUX='', ZELLIJ='',
                                  SSH_CONNECTION='', SSH_TTY='', HERDR_ENV='')

        def width(text):
            """Widest column reached, following the cursor moves fastfetch uses."""
            x = widest = 0
            pattern = r'\x1b_G([^;\x1b]*)[^\x1b]*\x1b\\|\x1b\[(\d*)([A-Za-z])|\x1b[^\[_]|(\r)|(\n)|(.)'
            for image_keys, number, final, cr, lf, char in re.findall(pattern, text, re.S):
                if image_keys:
                    keys = dict(item.split('=') for item in image_keys.split(','))
                    widest = max(widest, x + int(keys.get('c', 0)))  # later chunks carry only m=
                elif final == 'C':
                    x += int(number or 1)
                elif final == 'G':
                    x = int(number or 1) - 1
                elif cr or lf:
                    x = 0
                elif char:
                    x += 1
                    widest = max(widest, x)
            return widest

        for mode, env in modes.items():
            for name, cols in self.MIN_COLS.items():
                output = self.pty_zsh(f'ff-{name}', cols, XDG_CONFIG_HOME=str(ROOT / 'config'), **env)
                self.assertNotIn('Error', output)
                self.assertGreaterEqual(output.count('\n'), 4, (mode, name))
                self.assertEqual('\x1b_G' in output, mode == 'image' and name in ('full', 'medium'),
                                 (mode, name))
                self.assertLessEqual(width(output), cols, f'{mode} {name} is wider than {cols} columns')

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
