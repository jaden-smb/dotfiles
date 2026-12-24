#!/usr/bin/env python3
"""Generate the desktop's color tokens (Concept C, "Adaptive Hybrid").

Neutrals and status colors are fixed. Only the accent follows the wallpaper: it
is the most colorful entry of pywal's palette, adjusted until it reaches a 4.5:1
contrast ratio (WCAG AA) against the background. Every app imports its file from
$XDG_CACHE_HOME/theme/, so one run restyles Hyprland, Waybar, swaync, rofi,
Ghostty and GTK together.

    theme.py            write the files
    theme.py --reload   write them, then ask running apps to reload
"""

import argparse
import colorsys
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

# Fixed tokens. Edit these to change the neutral base for every app.
NEUTRALS = {
    "bg": "#181a20",       # window and bar background
    "surface": "#21242c",  # cards, modules, inputs
    "overlay": "#2c303a",  # hover and selected rows
    "subtle": "#5c6370",   # inactive borders, separators
    "muted": "#8e94a0",    # secondary text
    "text": "#dcdfe6",     # primary text
}
STATUS = {"ok": "#8cc08c", "warn": "#e5b567", "error": "#e06c75"}
DEFAULT_ACCENT = "#6fa3ef"
MIN_CONTRAST = 4.5

# Terminal colors stay fixed so syntax highlighting does not change with the wallpaper.
ANSI = [
    "#21242c", "#e06c75", "#8cc08c", "#e5b567", "#6fa3ef", "#c394e0", "#6cc4c4", "#dcdfe6",
    "#5c6370", "#ea8a92", "#a6d4a6", "#eec98a", "#93bbf4", "#d4b0ea", "#8ed6d6", "#f2f4f8",
]


def rgb(hex_color):
    value = hex_color.lstrip("#")
    return tuple(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4))


def to_hex(color):
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02x}" for c in color)


def luminance(hex_color):
    def linear(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (linear(c) for c in rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def chroma(hex_color):
    r, g, b = rgb(hex_color)
    return max(r, g, b) - min(r, g, b)


def pick_accent(wal_file):
    """Return the most colorful pywal color, made readable on the background."""
    try:
        colors = json.loads(wal_file.read_text())["colors"]
    except (OSError, ValueError, KeyError, TypeError):
        return DEFAULT_ACCENT
    candidates = [colors.get(f"color{i}", "") for i in (*range(1, 7), *range(9, 15))]
    candidates = [c for c in candidates if isinstance(c, str) and len(c) == 7 and c.startswith("#")]
    if not candidates or max(map(chroma, candidates)) < 0.08:
        return DEFAULT_ACCENT  # grayscale wallpaper: keep the default blue

    hue, lightness, saturation = colorsys.rgb_to_hls(*rgb(max(candidates, key=chroma)))
    saturation = min(max(saturation, 0.35), 0.75)  # neither gray nor neon
    lightness = max(lightness, 0.55)
    accent = to_hex(colorsys.hls_to_rgb(hue, lightness, saturation))
    while contrast(accent, NEUTRALS["bg"]) < MIN_CONTRAST and lightness < 0.9:
        lightness += 0.02
        accent = to_hex(colorsys.hls_to_rgb(hue, lightness, saturation))
    return accent


def tokens(accent):
    t = dict(NEUTRALS, **STATUS, accent=accent)
    # Text drawn on an accent background: whichever of bg or white reads better.
    t["on_accent"] = max((NEUTRALS["bg"], "#ffffff"), key=lambda c: contrast(c, accent))
    return t


def render(t):
    names = ("bg", "surface", "overlay", "subtle", "muted", "text", "accent", "on_accent",
             "ok", "warn", "error")
    gtk = "\n".join(f"@define-color {name} {t[name]};" for name in names)
    # libadwaita and adw-gtk3 names, so GTK apps share the same neutrals and accent.
    gtk += f"""

@define-color accent_color {t['accent']};
@define-color accent_bg_color {t['accent']};
@define-color accent_fg_color {t['on_accent']};
@define-color window_bg_color {t['bg']};
@define-color window_fg_color {t['text']};
@define-color view_bg_color {t['bg']};
@define-color view_fg_color {t['text']};
@define-color headerbar_bg_color {t['surface']};
@define-color headerbar_fg_color {t['text']};
@define-color sidebar_bg_color {t['surface']};
@define-color sidebar_fg_color {t['text']};
@define-color card_bg_color {t['surface']};
@define-color card_fg_color {t['text']};
@define-color popover_bg_color {t['surface']};
@define-color popover_fg_color {t['text']};
@define-color dialog_bg_color {t['surface']};
@define-color dialog_fg_color {t['text']};
@define-color success_color {t['ok']};
@define-color warning_color {t['warn']};
@define-color error_color {t['error']};
@define-color destructive_bg_color {t['error']};
"""
    # The input surface is lighter than the window background used to pick the accent.
    input_accent = t["accent"]
    if contrast(input_accent, t["surface"]) < MIN_CONTRAST:
        input_accent = DEFAULT_ACCENT
    rofi = (
        "* {\n"
        + "".join(f"    {name.replace('_', '-')}: {t[name]};\n" for name in names)
        + f"    input-accent: {input_accent};\n"
        + "}\n"
    )
    ghostty = "\n".join([
        f"background = {t['bg']}",
        f"foreground = {t['text']}",
        f"cursor-color = {t['accent']}",
        f"selection-background = {t['overlay']}",
        f"selection-foreground = {t['text']}",
        *(f"palette = {i}={color}" for i, color in enumerate(ANSI)),
    ]) + "\n"

    def rgba(hex_color, alpha):
        return f"rgba({hex_color.lstrip('#')}{alpha})"

    hyprland = (f"$accent = {rgba(t['accent'], 'ee')}\n"
                f"$inactive = {rgba(t['subtle'], 'aa')}\n")
    return {
        "colors.css": gtk + "\n",
        "rofi.rasi": rofi,
        "ghostty": ghostty,
        "hyprland.conf": hyprland,
        "tokens.json": json.dumps(t, indent=2) + "\n",
    }


def write_all(directory, files):
    directory.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        target = directory / name
        # Replace atomically so a reloading app never reads half a file.
        with tempfile.NamedTemporaryFile("w", dir=directory, delete=False) as handle:
            handle.write(content)
        os.replace(handle.name, target)


def reload_apps():
    commands = [
        ["hyprctl", "reload"],
        ["pkill", "-USR2", "-x", "waybar"],   # Waybar reloads its config and style
        ["swaync-client", "--reload-css"],
        ["pkill", "-USR2", "-x", "ghostty"],  # Ghostty reloads its configuration
    ]
    for command in commands:
        subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def main():
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--wal", type=Path, default=cache / "wal" / "colors.json")
    parser.add_argument("--out", type=Path, default=cache / "theme")
    parser.add_argument("--reload", action="store_true", help="reload running apps afterwards")
    args = parser.parse_args()

    t = tokens(pick_accent(args.wal))
    write_all(args.out, render(t))
    if args.reload:
        reload_apps()
    print(f"accent {t['accent']} (contrast {contrast(t['accent'], t['bg']):.1f}:1) -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
