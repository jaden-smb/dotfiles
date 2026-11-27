#!/usr/bin/python3
"""Choose per-widget colors, then hand the session lock to Hyprlock."""

from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic


LOCKER = "/usr/bin/hyprlock"
CAPTURE_BUDGET = 0.15
SAMPLE_SCALE = 0.25  # Relative to physical pixels, including on scaled outputs.
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
NORD = (216, 222, 233)
CHARCOAL = (30, 34, 40)
WIDGET = re.compile(
    r"^# adaptive: (date|clock|user-fill|user|password)\n"
    r"((?:label|shape|input-field) \{\n.*?^\})",
    re.MULTILINE | re.DOTALL,
)


def luminance(rgb):
    channels = (max(0, min(255, channel)) / 255 for channel in rgb)
    linear = [
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        for value in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def composite(foreground, background, alpha):
    return tuple(a * alpha + b * (1 - alpha) for a, b in zip(foreground, background))


def ratios(foreground, samples, alpha=1):
    foreground_luminance = luminance(foreground)
    result = []
    for sample in samples:
        bg = luminance(sample) + 0.05
        fg = foreground_luminance + 0.05
        if alpha < 1:
            fg = luminance(composite(foreground, sample, alpha)) + 0.05
        result.append(max(fg, bg) / min(fg, bg))
    return result


def palette(samples, target, original, original_alpha=1, pill=False):
    # Try the original translucency where possible, then stronger colors.
    # Pills can also tint their existing fill when the local range is too wide.
    fills = [(WHITE, 0.1)] if pill else [(BLACK, 0)]
    if pill:
        fills.extend((tone, alpha) for alpha in (0.22, 0.35, 0.48, 0.60)
                     for tone in (BLACK, WHITE))
    for fill, fill_alpha in fills:
        surface = [composite(fill, sample, fill_alpha) for sample in samples]
        light = min(ratios(WHITE, surface)) >= min(ratios(BLACK, surface))
        candidates = [(original, original_alpha), (NORD, 1), (WHITE, 1)] if light else [
            (CHARCOAL, 1), (BLACK, 1)
        ]
        for color, alpha in candidates:
            if min(ratios(color, surface, alpha)) >= target:
                return color, alpha, fill, fill_alpha, None

    # A label can cross both ends of the luminance range. Cover as many sampled
    # points as possible and put an opposite-color halo around the glyphs.
    color = max((WHITE, BLACK), key=lambda tone: sum(
        ratio >= target for ratio in ratios(tone, samples)
    ))
    halo = BLACK if color == WHITE else WHITE
    return color, 1, BLACK, 0, halo


def ppm(data):
    header = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\r?\n", data)
    if not header:
        raise ValueError("invalid grim PPM header")
    width, height = map(int, header.groups())
    pixels = memoryview(data)[header.end():]
    if min(width, height) < 1 or len(pixels) != width * height * 3:
        raise ValueError("incomplete grim PPM")
    return width, height, pixels


def capture(output, deadline):
    try:
        scale = float(output["scale"]) * SAMPLE_SCALE
        remaining = deadline - monotonic()
        if remaining <= 0 or not 0.05 <= scale <= 2:
            return None
        data = subprocess.check_output(
            ["/usr/bin/grim", "-o", output["name"], "-s", str(scale), "-t", "ppm", "-"],
            timeout=remaining, stderr=subprocess.DEVNULL,
        )
        return ppm(data)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return None


def local_samples(image, position, size, grade):
    width, height, pixels = image
    # Hyprlock centers these widgets in physical pixels with y pointing up.
    x = width / 2 + position[0] * SAMPLE_SCALE
    y = height / 2 - position[1] * SAMPLE_SCALE
    half_width, half_height = (value * SAMPLE_SCALE / 2 for value in size)
    samples = []
    for dy in range(-4, 5):
        for dx in range(-6, 7):
            col = round(x + dx * half_width / 6)
            row = round(y + dy * half_height / 4)
            channels = [0, 0, 0]
            # Approximate the native blur on the thumbnail. Hyprlock renders
            # its own full-resolution screenshot with the original settings.
            for oy in (-2, 0, 2):
                for ox in (-2, 0, 2):
                    px = min(width - 1, max(0, col + ox))
                    py = min(height - 1, max(0, row + oy))
                    index = (py * width + px) * 3
                    for channel in range(3):
                        channels[channel] += grade[pixels[index + channel]]
            samples.append(tuple(value / 9 for value in channels))
    return samples


def property_pattern(key):
    return rf"(?m)^([ \t]+{re.escape(key)}[ \t]*=[ \t]*)[^\n]*"


def property_value(block, key):
    match = re.search(property_pattern(key), block)
    if match is None:
        raise ValueError(f"missing {key} in Hyprlock config")
    return match[0][len(match[1]):].split("#", 1)[0].strip()


def set_properties(block, **values):
    for key, value in values.items():
        block, replaced = re.subn(
            property_pattern(key), lambda match: f"{match[1].rstrip()} {value}", block,
        )
        if not replaced:
            block = block[:-1] + f"    {key} = {value}\n" + block[-1]
    return block


def pair(block, key):
    x, y = property_value(block, key).split(",")
    return int(x), int(y)


def rgba(color, alpha=1):
    r, g, b = color
    return f"rgba({r}, {g}, {b}, {alpha:.2f})"


def render_config(config, outputs):
    widgets = {match[1]: match[2] for match in WIDGET.finditer(config)}
    if set(widgets) != {"date", "clock", "user-fill", "user", "password"}:
        raise ValueError("adaptive widgets are missing from Hyprlock config")
    if re.search(r"(?m)^\s*source\s*=", config):
        raise ValueError("adaptive config requires a self-contained Hyprlock config")

    contrast = float(property_value(config, "contrast"))
    brightness = float(property_value(config, "brightness"))
    grade = []
    for channel in range(256):
        # Hyprlock 0.9.7 applies a gain curve for contrast.
        gain = 0.5 * (2 * min(channel, 255 - channel) / 255) ** contrast
        grade.append(255 * (gain if channel < 128 else 1 - gain) * brightness)

    sizes = {"date": (420, 52), "clock": (490, 160),
             "user": pair(widgets["user-fill"], "size"),
             "password": pair(widgets["password"], "size")}
    accents = {
        "check_color": ((34, 204, 136), (0, 83, 50), (157, 255, 218)),
        "fail_color": ((204, 34, 34), (126, 0, 22), (255, 177, 179)),
    }
    rendered = {key: [] for key in widgets}
    for name, image in outputs.items():
        blocks = {key: set_properties(block, monitor=name) for key, block in widgets.items()}
        if image is not None:
            for key, size in sizes.items():
                block = blocks[key]
                if property_value(block, "halign") != "center" or property_value(block, "valign") != "center":
                    raise ValueError("adaptive widgets must use center alignment")
                samples = local_samples(image, pair(block, "position"), size, grade)
                target = 3.2 if key in ("date", "clock") else 4.7
                original = (200, 200, 200) if key == "password" else NORD
                alpha = {"date": 0.70, "clock": 0.70, "user": 0.80, "password": 1}[key]
                color, alpha, fill, fill_alpha, halo = palette(
                    samples, target, original, alpha, pill=key in ("user", "password"),
                )
                if key == "password":
                    # Fail text normally inherits the red border color. Keep
                    # the state border and explicitly match text to the fill.
                    status_text = "white" if luminance(color) > 0.5 else "black"
                    status_colors = {}
                    for prop, tones in accents.items():
                        tone = max(tones, key=lambda candidate: min(ratios(candidate, samples)))
                        if min(ratios(tones[0], samples)) >= 3:
                            tone = tones[0]
                        status_colors[prop] = rgba(tone)
                    blocks[key] = set_properties(
                        block, font_color=rgba(color), inner_color=rgba(fill, fill_alpha),
                        fail_text=f'<span foreground="{status_text}"><i>$FAIL</i></span>',
                        **status_colors,
                    )
                else:
                    blocks[key] = set_properties(block, color=rgba(color, alpha))
                    if key == "user":
                        blocks["user-fill"] = set_properties(blocks["user-fill"], color=rgba(fill, fill_alpha))
                    else:
                        blocks[key] = set_properties(
                            blocks[key], shadow_passes="0" if halo is None else "1",
                            shadow_color=rgba(halo if halo is not None else BLACK),
                        )
        for key, block in blocks.items():
            rendered[key].append(block)
    return WIDGET.sub(lambda match: "\n\n".join(rendered[match[1]]), config)


def prepare(config):
    deadline = monotonic() + CAPTURE_BUDGET
    raw = subprocess.check_output(
        ["/usr/bin/hyprctl", "-j", "monitors", "all"],
        timeout=CAPTURE_BUDGET, stderr=subprocess.DEVNULL,
    )
    outputs = [output for output in json.loads(raw)
               if re.fullmatch(r"[A-Za-z0-9_.-]+", output["name"])]
    if not outputs:
        return None
    with ThreadPoolExecutor(max_workers=min(8, len(outputs))) as pool:
        images = list(pool.map(
            lambda output: capture(output, deadline) if not output.get("disabled") else None,
            outputs,
        ))
    if not any(images):
        return None
    return render_config(config, dict(zip((output["name"] for output in outputs), images)))


def main():
    args = [LOCKER]
    try:
        runtime = Path(os.environ["XDG_RUNTIME_DIR"]) / "adaptive-hyprlock"
        runtime.mkdir(mode=0o700, exist_ok=True)
        display = Path(os.environ.get("WAYLAND_DISPLAY", "wayland-0")).name
        lock_fd = os.open(runtime / f"{display}.lock", os.O_WRONLY | os.O_CREAT, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        # Keep the duplicate-launch lock through exec and release it on exit.
        os.set_inheritable(lock_fd, True)
        config = Path(__file__).resolve().parents[1] / "hyprlock.conf"
        rendered = prepare(config.read_text(encoding="utf-8"))
        if rendered is not None:
            output = runtime / f"{display}.conf"
            flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW
            with os.fdopen(os.open(output, flags, 0o600), "w", encoding="utf-8") as file:
                file.write(rendered)
            args += ["--config", str(output)]
    except Exception as error:
        # Optional contrast preparation must never prevent the native lock.
        print(f"adaptive-hyprlock: using default config ({error})", file=sys.stderr)
    os.execv(LOCKER, args)


if __name__ == "__main__":
    main()
