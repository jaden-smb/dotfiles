# Prana — System Error animated wallpaper

Implementation date: December 24, 2026. The animation is integrated with the existing Hyprland Lua configuration and is enabled in the current desktop session. Final validation status is **PARTIAL** because a real login/logout, lock/unlock, suspend/resume and physical hotplug have not been exercised.

## Initial system audit

| Component | Observed environment |
| --- | --- |
| OS and kernel | Arch Linux rolling; 7.3.10-arch1-1 x86_64 |
| Compositor / protocol | Hyprland 0.57.2-5; Wayland 1.26.0-1; Aquamarine 0.16.0 |
| GPU | Intel Iris Plus Graphics G1 (Ice Lake, 8086:8a56); i915 kernel driver; Mesa 26.3.3-1 |
| Video acceleration | Intel iHD 26.3.5; VA-API 1.24; H.264 Main, High and Constrained Baseline `VAEntrypointVLD`; also HEVC and VP9 decode profiles |
| Internal screen | eDP-1, 1920×1080, 60.056 Hz, 1.3333334 scale (1440×810 logical), SDR sRGB |
| External screen | HDMI-A-1 HP Z23n, 1920×1080, 60.000 Hz, 1.0 scale, SDR sRGB |
| Available RAM | 7,672 MiB total, 12,027 MiB swap at audit |
| Static wallpaper | awww 0.12.1-1; one awww-daemon running; saved image `~/Pictures/Wallpapers/1403610.png` |
| Video utilities | mpv 0.42.0-4, FFmpeg/ffprobe, libva-utils 2.24.0-1 and Intel media driver present; mpvpaper initially absent |
| Idle and lock | Hypridle 0.1.8-2; Hyprlock 0.9.8-1; opaque charcoal lock surface; manual, lid and logind lock requests share the lock launcher |
| Power | AC plugged in / battery charging; lock on either power source at 600 s; battery-only display-off after 900 s, condition retry 30 s; external-power lid suspend override `ignore`; before-sleep lock and logind inhibitor already configured |
| User services | `graphical-session.target` active; Hypridle, SwayNC, PipeWire, WirePlumber, portals, clipboard history, D-Bus and keyring active. No animated wallpaper unit at audit. |
| Session config | `~/.config/hypr` symlink to `config/hypr`; Lua autostart callback, machine-specific monitors, rules, keybindings, wallpaper picker and static state; `~/.local/bin/wallpaper` already linked to unfinished controller |
| Desktop components | Waybar and SwayNC running; Ghostty, Rofi, Hyprlock and SDDM existing configuration preserved; Super+A selects an image, Super+F fullscreen, Super+L lock |

The checkout already had uncommitted changes, including an unfinished wallpaper integration and unrelated SwayNC, Rofi, theme and installer work. The implementation extended the existing wallpaper controller and hooks without reverting those changes. The MP4 is outside the repository. No Git commits, branches, pushes, or remote modifications were performed.

## Wallpaper asset

| Property | Value |
| --- | --- |
| Location | `~/Pictures/Wallpapers/prana-system-error.mp4` |
| File size | 17,019,188 bytes |
| Format / codec | MP4 / H.264 |
| Dimensions | 1920×1080 |
| Frame rate | 30 fps |
| Duration | 22.866667 seconds |
| Video / total bitrate | 5,950,956 / 5,954,234 bits/s |
| Pixel format | yuv420p, limited range, BT.709 |
| Audio | No audio stream; playback also explicitly disables audio |
| SHA-256 | `c2829045d260d55db614b0cbc8921c763b1c16eac12a8a3b4e2de021eea6f04a` |

The existing file was readable and FFmpeg decoded its entire video stream successfully. Its SHA-256 matched before and after live tests. No file copy, download, transcode, rename or modification was made. The controller validates the local MP4 before starting, requiring one video stream without other streams, a positive duration and a readable regular file.

## Backend evaluation and installation

| Candidate | Assessment |
| --- | --- |
| **mpvpaper 1.9** | Native Wayland layer-shell, one libmpv renderer across all outputs, VA-API GPU decode, frame callbacks, JSON IPC, fullscreen support and dynamic outputs. July 2026 release includes memory and output improvements. Can use existing systemd/Hyprland events. Selected and tested. |
| **awww / swww** | The existing awww supports images and animated GIFs; swww is an image-oriented predecessor. MP4 decoding is outside their supported image interface. Converting the 30 fps clip to GIF would compromise colors and introduce a large duplicate asset. awww remains the static fallback. |
| **live-paper-rs** | A Wayland-native libmpv alternative with per-output control, but another dependency and a less established integration for this configuration. The selected mpvpaper package has a reviewed recipe and the same underlying decoding library. Not benchmarked or installed. |

Sources: [mpvpaper release notes](https://github.com/GhostNaN/mpvpaper/releases), [mpvpaper manual](https://github.com/GhostNaN/mpvpaper/blob/master/mpvpaper.man), [Arch AUR package](https://aur.archlinux.org/packages/mpvpaper), [awww project](https://codeberg.org/LGFae/awww), [live-paper-rs](https://github.com/sinder38/live-paper-rs), [Hyprland Lua events](https://wiki.hypr.land/configuring/core/advanced-configuration/events/).

`pacman -Si mpvpaper` showed no official package. The AUR RPC returned version 1.9-1, and its PKGBUILD was inspected. The source archive passed the recipe's BLAKE2 checksum. The normal `yay -S --needed --noconfirm mpvpaper` attempt could not install Meson because sudo required a password. The official Arch Meson and python-tqdm package signatures were verified against the Arch keyring, extracted in a temporary build directory, and used to compile the verified source. Only `mpvpaper` and `mpvpaper-holder` were installed to `~/.local/bin`; no privileged package installation or remote install script was used. The existing mpv, GPU driver, Wayland, FFmpeg, Python, util-linux and systemd provide runtime dependencies. The AUR manifest now lists mpvpaper for future managed installations. If desired, use `yay -S mpvpaper` interactively and remove the two user-local binaries after a successful package-manager installation to avoid shadowing the managed binaries.

## Files and installation changes

| Path | Purpose |
| --- | --- |
| `config/hypr/scripts/wallpaper` | Completed existing untracked controller, corrected asset, validated options, optimized renderer, serialized lifecycle and graceful shutdown. |
| `config/hypr/hyprland.lua` | Extended existing wallpaper event integration for special workspaces, monitor movement/removal, minimize and config reload. |
| `config/hypr/scripts/wallpaper.sh` | Preserved working static fallback and repaired default-image selection. |
| `config/hypr/hypridle.conf`, `config/hypr/scripts/lock-session.sh`, `config/hypr/scripts/monitors.sh` | Existing uncommitted animation hooks retained and integrated. |
| `install.sh`, `packages/official.txt` | Existing uncommitted controller symlink and FFmpeg package entry retained. |
| `packages/aur.txt` | Added mpvpaper package. |
| `tests/test_wallpaper.py` | Extended existing untracked isolated controller tests. |
| `README.md`, `WALLPAPER-REPORT.md` | Updated wallpaper documentation and added this audit/report. |
| `~/.local/bin/mpvpaper`, `~/.local/bin/mpvpaper-holder` | Built and installed reviewed user-local binaries. |

## Architecture

- `config/hypr/scripts/wallpaper` validates the asset, manages one transient user service `hypr-animated-wallpaper.service` with a bounded readiness check, and serializes commands with `flock`. It obtains decoder status directly from mpv's private Unix IPC socket in `$XDG_RUNTIME_DIR`.
- `hyprland.lua` starts the controller once using `hyprland.start`. Reload, fullscreen, visible workspace, monitor layout and hotplug events invoke visibility reconciliation. `hyprland.shutdown` stops the unit. The unit is also `PartOf=graphical-session.target` so the user session target can stop it. No enabled systemd service or duplicate autostart was installed.
- `hypridle.conf` calls independent sleep and DPMS inhibit/release hooks while preserving the existing timeouts, lock policy and battery condition. `lock-session.sh` maintains the existing per-display lock and releases the wallpaper lock inhibitor when Hyprlock exits.
- The shared renderer is frozen by systemd when manual pause, visible fullscreen, lock, sleep, DPMS, or all displays off is recorded. Resume clears only its own reason. This preserves the last frame and avoids decoder/render work. Because there is one renderer, a fullscreen app on either visible monitor pauses both displays. The existing desktop rules for games and idle inhibition are retained.
- `wallpaper.sh` retains the existing static selection, palette and picker behavior. It can restore the last image explicitly. Normal animated startup stops awww; static mode or backend failure restores awww. A transient fallback unit owns the daemon after unexpected renderer exit. Mode `animated` remains preferred after recovery to static due to failure.
- Configuration is separate from video data. Preference is in `$XDG_STATE_HOME/hypr/wallpaper-mode`, with default `~/.local/state`; runtime inhibitor files are in the compositor instance directory under `$XDG_RUNTIME_DIR/hypr`. No media asset is tracked.

### Rendering

The `fast` libmpv profile uses lightweight scaling and disables costly optional processing for this 8-bit SDR video. The native 30 fps source pace is retained, with `panscan=1` to fill and preserve aspect ratio, `interpolation=no`, `cache=no` for local media, `config=no`, no audio, no external audio/subtitle discovery, no user scripts and `stop-screensaver=no`. No source-frame conversion is performed. The higher-cost standard render profile is available through `WALLPAPER_PROFILE=default`. Both real displays registered mpvpaper at background level 0, with sizes 1440×810 and 1920×1080 respectively, behind existing bars. A screenshot from a temporary 1080p virtual monitor set to scale 1.3333334 showed the anime/code composition filling the full frame without visible borders or stretching.

### Actual decoder verification

`vainfo --display drm --device /dev/dri/renderD128` confirmed hardware H.264 support. Running `wallpaper status` reported `hwdec-current: "vaapi"`, `estimated-vf-fps: 30.0`, and `frame-drop-count: 0` in steady playback. The journal independently showed `Using hardware decoding (vaapi).` and `VO: [libmpv] 1920x1080 vaapi[nv12]`. DRM video-engine counters advanced during playback. This independently confirms actual hardware decoding, not merely option availability.

## Performance observations

Six-second samples were taken with the live desktop on AC. Process CPU is expressed as a percentage of one CPU core, memory as process RSS in MiB, and GPU metrics as utilization derived from the process's i915 DRM-engine time counters, deduplicated by DRM client. These are short samples with real desktop activity and are not controlled long-duration power benchmarks.

| Mode / process | CPU (%) | RSS (MiB) | GPU render (%) | GPU video (%) |
| --- | ---: | ---: | ---: | ---: |
| Static awww-daemon | 0.00 | 2.6 | unavailable | unavailable |
| Static Hyprland | 4.80 | 207.6 | 5.12 | 0.00 |
| Animated, initial standard profile mpvpaper | 12.89 | 174.2 | 47.28 | 5.19 |
| Animated, selected fast profile mpvpaper | 11.94 | 175.3 | 11.42 | 7.71 |
| Animated fast profile Hyprland | 14.59 | 175.8 | 28.11 | 0.00 |
| Paused initial profile mpvpaper | 0.00 | 174.2 | 0.00 | 0.00 |
| Fullscreen, final fast profile mpvpaper | 0.00 | 179.9 | 0.00 | 0.00 |
| Fullscreen, final fast profile Hyprland | 0.33 | 175.9 | 1.44 | 0.00 |

The initial animated service reported around 330–387 MiB cgroup memory, compared with around 167–176 MiB for the fast profile on startup and the sampled run. RSS is a separate metric from cgroup memory. Paused playback retains buffers, but CPU and both observed GPU engines were idle. With animated wallpaper visible, compositor work also increases. No frame-rate increase beyond 30 fps was introduced.

Thermal readings fluctuated (roughly 62–89 °C across active sensor snapshots), and battery `power_now` read approximately 10.37–12.51 W while **charging**. These readings are not a valid measure of wallpaper-only package power or battery discharge; no causal temperature or sustained power claim is made. To minimize use on battery, choose `wallpaper static` or `wallpaper pause`; no forced battery policy is enabled. Fullscreen and idle inhibition reduce decoder work automatically.

## Management and configuration

| Command | Behavior |
| --- | --- |
| `wallpaper start` / `wallpaper animated` | Start once, persist animated preference. |
| `wallpaper stop` / `wallpaper static` | Stop and restore last static image, persist static preference. |
| `wallpaper restart` | Validate selected video and recreate the renderer. |
| `wallpaper pause` | Freeze current frame until manual reason is cleared. |
| `wallpaper resume` | Clear manual pause, respect other reasons. |
| `wallpaper toggle` | Toggle manual pause; start animation if inactive. |
| `wallpaper status` | Preference, asset, active unit, freezer, memory, CPU, inhibitors, playback path, decoder, fps, drops and position when running. |
| `wallpaper help` | Usage. |
| `wallpaper validate` | Probe, decode-check and hash the video without modifying it. This uses resources temporarily. |
| `wallpaper restore` | Internal session startup/recovery; honor saved mode. |

Optional configuration:

```bash
# The existing file is the default; select a different local MP4 with a path file.
printf '%s\n' '~/Videos/other.mp4' > "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/wallpaper-video"
wallpaper restart

# One-command overrides. Use hl.env in hyprland.lua for a session-wide override.
WALLPAPER_VIDEO="$HOME/Videos/other.mp4" wallpaper restart
WALLPAPER_PROFILE=default wallpaper restart
WALLPAPER_HWDEC=vaapi wallpaper restart
```

The path file accepts an absolute path or `~/` prefix and is read as data, with `WALLPAPER_VIDEO` taking precedence. The default `WALLPAPER_HWDEC=auto-safe` selects a safe available decoder (VA-API here). The fast profile is default. Optional shortcuts verified to be absent from the existing keybindings are Super+Shift+A (toggle), Super+Ctrl+A (static), and Super+Alt+A (restart); these are proposals and existing bindings remain in place. Use `wallpaper animated` or `wallpaper toggle` after switching to static.

## Troubleshooting

```bash
wallpaper status
wallpaper validate
journalctl --user -u hypr-animated-wallpaper.service --no-pager -n 40
hyprctl layers -j
hyprctl configerrors
vainfo --display drm --device /dev/dri/renderD128
```

If a decoder reports `no` or unavailable while playing, inspect the VA-API driver and service journal. Inactive status is expected in static mode. A frozen service cannot answer mpv IPC; use the freezer and inhibitor fields while paused. `wallpaper resume` clears only manual pause. If an external process directly invokes `hyprctl` DPMS, call `wallpaper sync` after the action or use the existing Hypridle DPMS path; direct DPMS on this version does not emit a reliable Lua layout event. If the animation fails, `wallpaper static` applies the saved image (or `default.jpg`, then `default-desk.jpg`). Check the existing static daemon log at `${XDG_CACHE_HOME:-$HOME/.cache}/awww.log`.

## Validation results

See the final report status. Test counts reflect actual runs and the real desktop was restored to animation after each validation.

| Scenario | Result | Evidence |
| --- | --- | --- |
| File existence, permissions, metadata, full FFmpeg decode, integrity | Passed | Probe and matching SHA-256. |
| Initial startup, audio disabled, background layer geometry | Passed | Live systemd, one H.264 video stream, no audio stream, both monitor layer surfaces. |
| Loop across 22.87 seconds | Passed | Same service active after 25 seconds, position wrapped from 0.33 s to 2.77 s, 0 frame drops. |
| Duplicate start, manual pause/resume, overlapping lock and manual reasons | Passed | Same PID on duplicate start; freezer `frozen` until final release. |
| Fullscreen app | Passed | Temporary Ghostty window created and entered fullscreen; service froze and thawed following actual Hyprland events. Final fullscreen sample measured zero wallpaper CPU and render/video GPU utilization. |
| Static mode, invalid/missing video and recovery | Passed | Existing awww image on both outputs; missing asset exited 1; animation could start thereafter. |
| Monitor connection/disconnection and scaling | Passed (virtual) | Temporary output created, scaled to 1920×1080 at 1.3333334 with 1440×810 logical background, full-frame screenshot inspected, then removed; one renderer. Physical monitor unplug/replug untested. |
| DPMS and overlapping lock release | Passed via hooks | Brief real display-off/on; hooks froze service with `display-off` and `dpms` inhibitors, releasing lock did not resume it. Direct DPMS event alone did not freeze. |
| Repeated start/stop/restart including paused restart | Passed after fix | Three running restarts, then explicit thaw-before-stop and paused restart, manual resume, static/animated switch all succeeded. |
| Config reload, Hypridle reload | Passed | `hyprctl reload` returned ok, no config errors; Hypridle active after restart. |
| Unexpected renderer exit recovery | Passed | Intentional backend termination restored both static layers; animated start recovered. |
| Workspace transitions, floating/tiled visual quality and transparency/blur | Partial | Event registration and background placement verified; dedicated visual/manual checks not completed. |
| Fresh login/logout, physical scale change, real lock/unlock, actual suspend/hibernate/resume, fullscreen game | Untested | Hooks exist; live session was preserved, and no login credentials or suspend were used for testing. |
| Sustained power/thermal impact, visual seamlessness, subjective responsiveness | Untested | Short counter samples and frame statistics only. |

Automated tests: 7 wallpaper-controller tests passed, including mock overlap, static preference, missing asset, failed startup, invalid audio-bearing asset, path configuration and help. Lua harness passed using an isolated cache. Broader `tests/test_dotfiles.py` ran 16 tests, 15 passed and an unrelated Fastfetch terminal-input test failed. Its failure is recorded without modifying Fastfetch.

## Security and boundaries

The backend operates as the existing non-root user with user-local binaries and a session-scoped systemd service (`NoNewPrivileges=yes`). The asset must be readable, local and validated. Paths are quoted, the IPC socket is under the user runtime directory and no scripts are loaded from mpv configuration. Controller state is created with restrictive permissions. During earlier restart testing mpvpaper 1.9 emitted an upstream libmpv dispatch assertion when simultaneous termination signals entered two cleanup threads. The controller now uses `KillMode=mixed`, an IPC `quit` request from the worker and explicit thaw before stop. Repeated restarts and static/animated transitions then completed without further assertion messages in the observed journal. Existing firewall, network, privilege and login appearance settings remained in place. awww is preserved as static fallback.

## Rollback

1. Run `wallpaper static` to immediately stop the animation and persist the static preference. The video remains at its existing path. This is the recommended way to disable the feature completely at runtime.
2. For permanent source removal, change the `hyprland.start` wallpaper command back to `bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/wallpaper.sh" --restore` and remove the added wallpaper-specific event callbacks at the end of `config/hypr/hyprland.lua`.
3. Restore the earlier Hypridle commands in `config/hypr/hypridle.conf`: before sleep `loginctl lock-session`; after sleep `hyprctl dispatch 'hl.dsp.dpms({ action = "enable" })'`; battery listener timeout `hyprctl dispatch 'hl.dsp.dpms({ action = "disable" })'`, resume `hyprctl dispatch 'hl.dsp.dpms({ action = "enable" })'`. Preserve the existing timeouts and settings.
4. In `config/hypr/scripts/lock-session.sh`, restore the original `exec flock --nonblock --no-fork "${XDG_RUNTIME_DIR:?}/hyprlock-${WAYLAND_DISPLAY:?}.lock" /usr/bin/hyprlock` launcher. In `config/hypr/scripts/monitors.sh`, restore the static `wallpaper.sh --restore` call. Remove the animation selection check and `--restore-static` special case from `wallpaper.sh` only if permanently removing the feature. Keep the existing static image-selection and palette code.
5. Remove the controller link line in `install.sh` and the `mpvpaper` entry in `packages/aur.txt` if it should no longer be installed. Remove the controller script and its user-local symlink, and remove only the user-local binaries created here (`~/.local/bin/mpvpaper`, `~/.local/bin/mpvpaper-holder`) after the service has stopped. AWWW, mpv, FFmpeg and other prior packages can remain installed. If mpvpaper was later installed through the package manager, use its standard package removal command separately.
6. Remove the optional `wallpaper-video` file and `wallpaper-mode` preference if no longer needed. Leave the static wallpaper selection file and the original MP4 untouched. Reload `hyprctl reload` and restart `systemctl --user restart hypridle.service` in the desktop session. Use `awww query` to verify the restored saved image.

These instructions remove only wallpaper-specific integration. Avoid broad Git resets or restores because the working tree contained unrelated modifications before implementation.
