"""Build a bounded Fastfetch panel. Zsh owns the introductory screen lifecycle."""

import base64
import fcntl
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import termios
import unicodedata

CONFIG = Path(__file__).parent
ULTRA, MINIMAL, VERTICAL, COMPACT, WIDE = range(5)
CAPS = {"minimal": MINIMAL, "narrow": MINIMAL, "medium": COMPACT,
        "compact": COMPACT, "full": WIDE, "wide": WIDE}
TEXT_PROFILE = (0, 0, 1, 1, 2)
CONFIGS = ("minimal.jsonc", "medium.jsonc", "config.jsonc")
PROMPT_ROWS = 3
IMAGE_ID = 0x52494D55
INTRO_IMAGE_ID = 1380535638
ESC = "\x1b"
APC_END = ESC + "\\"
RESET = ESC + "[m"
SGR = re.compile(r"\x1b\[[0-9;:]*m")
COLUMN = re.compile(r"\x1b\[(\d+)G")
CONTROL = re.compile(r"\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|"
                     r"[_P][^\x1b]*\x1b\\|\[[0-?]*[ -/]*[@-~]|.)")
SHORT_KEYS = {"Uptime": "Up", "Packages": "Pkgs", "Memory": "Mem"}
MINIMAL_KEYS = ("OS", "Mem", "Kernel", "Up")
COMPACT_KEYS = ("OS", "Kernel", "Up", "Pkgs", "WM", "CPU", "Mem")

wcwidth = None


def geometry(fd=1):
    try:
        rows, cols, pixels_x, pixels_y = struct.unpack(
            "HHHH", fcntl.ioctl(fd, termios.TIOCGWINSZ, bytes(8))
        )
    except OSError:
        return 0, 0, 0, 0
    return cols, rows, pixels_x, pixels_y


def profile(cols, rows):
    if cols >= 100 and rows >= 26:
        return WIDE
    if cols >= 58 and rows >= 12:
        return COMPACT
    if cols >= 32 and rows >= 16:
        return VERTICAL
    if cols >= 20 and rows >= 8:
        return MINIMAL
    return ULTRA


def supports_graphics():
    env = os.environ
    if any(env.get(name) for name in ("SSH_CONNECTION", "SSH_TTY", "TMUX", "ZELLIJ")):
        return False
    return env.get("TERM") in ("xterm-ghostty", "xterm-kitty") or env.get("HERDR_ENV") == "1"


def accent_args():
    if os.environ.get("COLORTERM") not in ("truecolor", "24bit"):
        return []
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    try:
        accent = json.loads((cache / "theme/tokens.json").read_text()).get("accent")
    except (OSError, ValueError, AttributeError):
        return []
    if isinstance(accent, str) and re.fullmatch(r"#[\da-fA-F]{6}", accent):
        return ["--color-keys", accent, "--color-title", accent,
                "--logo-color-1", accent, "--logo-color-2", accent]
    return []


def cell_width(char):
    if char.isascii() or char in "█…":
        return 1
    if char == "\ufe0f" or char == "\u20e3":
        return 1  # Emoji presentation can widen the preceding glyph.
    # Most module values are ASCII. Load libc's locale-aware widths only
    # when the terminal needs to measure other Unicode characters.
    global wcwidth
    if wcwidth is None:
        import ctypes
        wcwidth = ctypes.CDLL(None).wcwidth
        wcwidth.argtypes = (ctypes.c_wchar,)
        wcwidth.restype = ctypes.c_int
    return max(0, wcwidth(char))


def visible_cells(text):
    return sum(map(cell_width, SGR.sub("", text)))


def clip(text, limit):
    if visible_cells(text) <= limit:
        return text
    parts = []
    width = 0
    for token in re.finditer(SGR.pattern + "|.", text):
        char = token[0]
        if len(char) > 1:
            parts.append(char)
            continue
        width += cell_width(char)
        if width >= limit:
            break
        parts.append(char)
    return "".join(parts) + "…" + RESET


def text_rows(output, collected, mode, cols, budget):
    body = []
    palette = []
    layout = TEXT_PROFILE[mode]
    key_width = (8, 9, 11)[layout]
    for line in output.split("\n"):
        line = CONTROL.sub(lambda m: m[0] if SGR.fullmatch(m[0]) or
                           COLUMN.fullmatch(m[0]) else "", line)
        line = "".join(c for c in line if c == ESC or unicodedata.category(c) != "Cc")
        plain = SGR.sub("", line)
        if plain and not plain.strip("█"):
            palette.append(line)
            continue

        fields = COLUMN.split(line, maxsplit=1)
        key_part, marker, value = fields if len(fields) == 3 else ("", "", line)
        key = SGR.sub("", key_part)
        if key == "Shell" and (version := os.environ.get("FF_ZSH_VERSION")):
            # Fastfetch sees the renderer as its parent process.
            value = RESET + "zsh " + version
        if layout < collected:
            key = SHORT_KEYS.get(key, key)
            key_set = MINIMAL_KEYS if layout == 0 else COMPACT_KEYS
            if key not in key_set:
                continue
            old_key = SGR.sub("", key_part)
            key_part = key_part.replace(old_key, key, 1)

        if marker:
            # Replace Fastfetch's absolute cursor column with spaces so the
            # values stay aligned when the whole panel receives a left inset.
            column = int(marker) if layout == collected else key_width
            if mode == ULTRA:
                column = 5
                if key == "Mem":
                    value = re.sub(r" ([KMGTPE])i?B\b", r"\1", value)
                    if cols < 16:
                        value = value.split("/", 1)[0] + RESET
                elif cols < 16 and key == "OS":
                    value = RESET + SGR.sub("", value).partition(" ")[0]
            gap = max(1, column - 1 - visible_cells(key_part))
            line = key_part + " " * gap + value
        if line:
            body.append((key, line))

    if layout == 0:
        essential = set(MINIMAL_KEYS[:min(budget, 2 if mode == ULTRA else 4)])
        body = [(key, line) for key, line in body if key in essential]
    if layout == 2 and len(body) + 3 > budget:
        # Keep one row per module in short full windows with many displays/GPUs.
        seen = set()
        unique = []
        for key, line in body:
            module = re.sub(r" \d+$", "", key)
            if not module or module not in seen:
                unique.append((key, line))
                seen.add(module)
        body = unique

    palette_rows = []
    if layout == 2 and palette and len(body) + len(palette) <= budget:
        palette_rows = ([""] if len(body) + len(palette) < budget else []) + palette
    elif mode == COMPACT and cols >= 64 and budget - len(body) >= len(palette):
        palette_rows = palette
    return [line for _, line in body[:budget]] + palette_rows


def image_for(mode, size, max_rows, managed):
    cols, rows, pixels_x, pixels_y = size
    if mode < VERTICAL or max_rows <= 0 or pixels_x < cols or pixels_y < rows:
        return None
    filename = os.environ.get("FF_LOGO")
    if not filename:
        return None
    try:
        path = Path(filename).resolve()
        with path.open("rb") as png:
            header = png.read(24)
            if header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
                return None
            width, height = struct.unpack(">II", header[16:])
            if not (0 < width <= 10000 and 0 < height <= 10000):
                return None
            data = os.fsencode(path) if managed else header + png.read(4 * 1024 * 1024 + 1)
    except (OSError, RuntimeError, struct.error):
        return None
    if len(data) > 4 * 1024 * 1024:
        return None

    # Pixel dimensions can include the partial cell at the viewport edge.
    # Use an upper bound on its width and a lower bound on its height.
    cell_x = pixels_x // cols
    cell_y = pixels_y // (rows + 1) + 1
    preferred, minimum, text, gap = {
        WIDE: (40, 18, 54, 3),
        COMPACT: (26, 14, 33, 2),
        VERTICAL: (18, 10, 0, 0),
    }[mode]
    image_cols = min(preferred, cols - 2 - gap - text,
                     max_rows * cell_y * width // (cell_x * height))
    if image_cols < minimum:
        return None
    divisor = width * cell_y
    image_rows = (image_cols * cell_x * height + divisor - 1) // divisor
    return data, image_cols, image_rows, gap


def graphics(data, cols, image_id, managed):
    encoded = base64.b64encode(data).decode("ascii")
    chunks = []
    for offset in range(0, len(encoded), 4096):
        more = int(offset + 4096 < len(encoded))
        keys = f"m={more}"
        if offset == 0:
            # Width only: Ghostty infers the height from the PNG aspect ratio.
            # C=1 leaves the cursor where we placed it. q=2 suppresses replies.
            medium = "f" if managed else "d"
            keys = f"a=T,t={medium},f=100,q=2,C=1,i={image_id},c={cols}," + keys
        chunks.append(f"{ESC}_G{keys};{encoded[offset:offset + 4096]}{APC_END}")
    return "".join(chunks)


def main(cap, args):
    if cap not in CAPS:
        return 0
    managed = os.environ.get("FF_INTRO") == "1"
    fd = 3 if managed else 1
    tty = os.isatty(fd)
    size = geometry(fd) if tty else (1000, 1000, 0, 0)
    stamp = " ".join(map(str, size))
    if managed and stamp == os.environ.get("FF_INTRO_GEOMETRY"):
        return 0
    cols, rows, _, _ = size
    initial = min(profile(cols, rows), CAPS[cap])
    collected = TEXT_PROFILE[initial]
    command = ["fastfetch", "--config", str(CONFIG / CONFIGS[collected]), *accent_args()]
    if args:
        # Explicit Fastfetch options retain their native behavior.
        os.execvp(command[0], command + args)

    graphics_capable = tty and supports_graphics()
    image_id = INTRO_IMAGE_ID if managed else IMAGE_ID
    delete = f"{ESC}_Ga=d,d=I,i={image_id},q=2{APC_END}" if graphics_capable else ""
    text = ""
    if cols >= 10 and rows > PROMPT_ROWS:
        result = subprocess.run(command + ["--logo", "none", "--hide-cursor", "false",
                                          "--disable-linewrap", "false", "--pipe", "false"],
                                stdout=subprocess.PIPE, encoding="utf-8", errors="replace")
        if result.returncode:
            return result.returncode
        text = result.stdout
    latest = geometry(fd) if tty else size
    if managed and latest != size:
        return 75  # A newer geometry needs a fresh frame.
    cols, rows, _, _ = latest
    budget = rows - PROMPT_ROWS
    mode = min(profile(cols, rows), initial)
    lines = text_rows(text, collected, mode, cols, budget) if cols >= 10 and budget > 0 else []
    image_budget = budget - len(lines) - 1 if mode == VERTICAL else len(lines)
    image = image_for(mode, latest, image_budget, managed) if graphics_capable and lines else None
    if mode == VERTICAL and not image:
        lines = text_rows(text, collected, MINIMAL, cols, budget)
    inset = 1 + image[1] + image[3] if image and mode != VERTICAL else 0
    width = cols - inset - 1
    if mode == ULTRA and cols < 16:
        # At extreme tiling sizes GTK can retain a wider minimum grid than
        # Hyprland actually exposes. Keep each line inside nine visible cells.
        width = min(width, 9)
    lines = [" " * inset + clip(line, width) if line else "" for line in lines]
    image_col = 1
    if image and mode == VERTICAL:
        image_col = (cols - image[1]) // 2
        lines = [""] * (image[2] + 1) + lines
    output = ""
    if lines:
        output = "\r" + "\r\n".join(lines) + "\r\n" if tty else "\n".join(lines) + "\n"
    if image:
        data, image_cols, _, _ = image
        placement = graphics(data, image_cols, image_id, managed)
        if managed:
            output += f"{ESC}[1;{image_col + 1}H{placement}"
        else:
            # Text scrolls into view first, so relative placement also works
            # when ff is appended at the bottom of the primary screen.
            output += f"{ESC}[{len(lines)}A{ESC}[{image_col}C{placement}\r{ESC}[{len(lines)}B"
    if managed:
        if geometry(fd) != size:
            return 75
        # The shell can commit this frame only while it owns the idle viewport.
        # ED0 erases in place. Ghostty can archive the old panel on ED2.
        # ZLE can move up a row when rebuilding its invalidated prompt.
        prompt_row = len(lines) + 2
        sys.stdout.write(f"{stamp}\n{delete}{ESC}[H{ESC}[J{output}{ESC}[{prompt_row};1H"
                         f"{ESC}]133;P;k=i\a{ESC}]133;B\a")
        return 0
    if not tty:
        output = SGR.sub("", output)
    sys.stdout.write(delete + output)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
