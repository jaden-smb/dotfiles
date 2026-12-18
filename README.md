# dotfiles

Personal configuration files for my Hyprland desktop on Arch Linux.

## Stack

| Role | Tool |
|---|---|
| Compositor | [Hyprland](https://hyprland.org) |
| Terminal | [Ghostty](https://ghostty.org/) |
| Shell | Zsh + [Starship](https://starship.rs) |
| Bar | [Waybar](https://github.com/Alexays/Waybar) |
| Launcher | [Rofi](https://github.com/davatorium/rofi) (apps, run, wallpapers, clipboard, keybinds) |
| Logout menu | [Wlogout](https://github.com/ArtsyMacaw/wlogout) |
| Notifications | [Swaync](https://github.com/ErikReider/SwayNotificationCenter) |
| File manager | Thunar |
| Editor | Neovim |
| GTK theme | via `nwg-look` |
| Wallpaper | [awww](https://codeberg.org/LGFae/awww) |
| Palette | [pywal16](https://github.com/eylles/pywal16) |
| Lock screen | [Hyprlock](https://wiki.hypr.land/Hypr-Ecosystem/hyprlock/) |
| System information | [Fastfetch](https://github.com/fastfetch-cli/fastfetch) |

## Install

Clone the repo anywhere and run the installer:

```bash
git clone https://github.com/jaden-smb/dotfiles.git
cd dotfiles
bash install.sh --dry-run
bash install.sh
```

`install.sh` will:

- Create a timestamped backup of any existing file it would overwrite (saved to `.backup/`)
- Symlink every entry from `config/` into `$XDG_CONFIG_HOME` (defaults to `~/.config/`)
- Symlink `home/.zshenv` and `home/.zshrc` into `~/`

To re-run safely at any time — already-correct symlinks are skipped.
The dry run does not write files. Review the entries before a first install:
`gtk-3.0/bookmarks`, monitor names, and MIME defaults reflect this machine.

This configuration was inspected on **Arch Linux** with **Hyprland 0.57.2**
and uses `config/hypr/hyprland.lua`. Verify that the installed Hyprland
supports this Lua configuration before starting a new session.
The installer links files; it does not install or upgrade packages. See the
[upstream releases](https://github.com/hyprwm/Hyprland/releases) and
[Lua configuration documentation](https://wiki.hypr.land/configuring/core/).

After installing, restart your Hyprland session to load the Lua config and apply
environment variables and permissions. Check `hyprctl configerrors` after login.
Later edits can be applied with `hyprctl reload`.

### Global window mode

Press **Super+T** to switch all workspaces and monitors between Dwindle tiling
and floating mode. Hyprland shows a brief notification on each switch. In
floating mode, new windows open floating and **Super+left drag** moves windows
while **Super+right drag** resizes them. Switching back returns the windows
managed by the toggle to Dwindle, while existing floating windows and
applications with their own floating rules keep their floating behavior.

The mode survives configuration reloads and starts in tiling mode in a new
Hyprland session. This uses native Lua rules and events on Hyprland 0.57.2.
`config/hypr/keybinds/keybinds.lua` registers the shortcut,
`config/hypr/window-mode.lua` manages the mode, and
`config/hypr/rules.lua` marks the existing dialog rules.

### Optional ASUS X415JAB audio

Use `bash install.sh --dry-run --asus-x415jab-audio` to preview the Intel SOF
microphone and HDMI fixes. This flag checks the hardware before creating user
configuration. The [ASUS audio guide](hardware/asus-x415jab-audio/README.md)
covers audio-only installation, verification, repair tools, and rollback.

### Dependencies

Use current packages from your distribution for these components:

| Component | Required commands / packages |
|---|---|
| Desktop | Hyprland, Hyprlock, hyprpolkitagent, xdg-desktop-portal-hyprland, xdg-desktop-portal |
| Bar and notifications | Waybar, Swaync |
| Eye Comfort Shield | `hyprsunset`, util-linux (`flock`) |
| Audio controls | PipeWire, PipeWire PulseAudio (`pactl`), WirePlumber (`wpctl`), `pavucontrol` for the Waybar mixer |
| Wallpaper and picker | `awww`, `awww-daemon`, ImageMagick 7 (`magick`), Rofi, pywal16 (`wal`), util-linux (`flock`) |
| Launchers and apps | Rofi with Wayland support, Ghostty, Thunar, Wlogout, Fcitx5, Kitty/Alacritty (optional) |
| Current file defaults | Chromium, imv, Okular, VLC, LibreOffice Writer and Calc |
| Screenshots and controls | `grim`, `slurp`, `wl-copy`, `brightnessctl`, `playerctl`, `jq` |
| Shell | `zsh`, `zsh-autosuggestions`, `zsh-syntax-highlighting`, `starship`, `mise`, `atuin`, `fzf`, `eza`, `zoxide`, Fastfetch |
| Thunar archive action | `libarchive` (`bsdtar`), `zenity`, Python 3 |

Install Eye Comfort Shield's backend with `sudo pacman -S --needed hyprsunset`.
The moon beside the Waybar power button toggles a 4300 K tint on all Hyprland
outputs. Hyprland restores the saved setting at login. After adding the config
to a running session, reload Waybar with `pkill -USR2 -x waybar`.

Install **awww** using your distribution's package if available, or follow its
[upstream build instructions](https://codeberg.org/LGFae/awww#build). Both the
client and daemon must be in `PATH`. It replaces the archived `swww` project.
For the palette generator, the upstream-supported pipx installation is:

```bash
sudo pacman -Syu imagemagick rofi python-pipx
pipx install pywal16
pipx ensurepath
```

See [pywal16 installation](https://github.com/eylles/pywal16/wiki/Installation).
If pywal16 is already installed with pipx, use `pipx upgrade pywal16` instead.
The wallpaper script includes `~/.local/bin` in its search path.

Fonts and icons remain personal choices: install MesloLGS NF for the terminals,
Lexend/JetBrains Mono Nerd Font for Waybar, and the configured GTK/Qt icon themes.
The Hyprlock font and optional profile image can be changed in `hyprlock.conf`.
For multilingual fallback, install the official Arch packages `noto-fonts`,
`noto-fonts-cjk`, and `noto-fonts-emoji`. Waybar's icon glyphs use
`ttf-jetbrains-mono-nerd`. Install these on a fresh Arch setup with:

```bash
sudo pacman -S --needed noto-fonts noto-fonts-cjk noto-fonts-emoji ttf-jetbrains-mono-nerd
```

Install these packages separately from the dotfiles. Check coverage with
`python tests/check_font_coverage.py` and inspect the sample in
`tests/typography.txt` in a browser, terminal, and desktop applications.

### Updated integrations

- The live Lua configuration leaves graphics driver selection to the installed
  drivers and requests automatic hardware cursor behavior.
- Portal services use D-Bus activation after the Wayland environment is imported.
  `config/hypr/scripts/xdph.sh` is a manual systemd portal recovery command.
- Waybar currently has no Cava or MPRIS module in its active module lists.
  It has separate bars for eDP-1 and HDMI-A-1, shows SwayNC notification status, detects the active network interface,
  and uses PipeWire-compatible audio. Waybar scrolling and Hyprland volume-up
  follow the default sink and cap volume at 100%. SwayNC uses a 480 px control center and
  notification window with its current dark theme.
- Hyprlock captures and blurs the desktop directly; Super+L no longer requires an
  untracked lock-screen script. Wlogout uses the same locker.
- Zsh loads the shared `aliasrc`, uses `eza`, creates its history directory, and
  skips optional tools that are absent. Fastfetch replaces the Neofetch config;
  its greeting picks a layout for the window width (see "Terminal greeting").
- The installer discovers the configs present in the repository and seeds a
  fallback Rofi palette without overwriting an existing generated palette.
  GTK, Qt, Hyprpanel, and the existing desktop themes remain available; Hyprpanel
  is an alternative to the Waybar/Swaync combination started by this config.
- Chromium uses a native Wayland flag. Zed uses the VS Code keymap, Gruvbox
  light/dark themes, and disabled telemetry. Thunar has a custom archive action
  backed by `config/Thunar/scripts/thunar-compress`.

## Wallpapers

### Set your first wallpaper

Run the installer first so the tracked pywal templates are linked. Put JPG, JPEG,
PNG, or WebP files in `~/Pictures/Wallpapers`, including subdirectories if desired:

```bash
mkdir -p "$HOME/Pictures/Wallpapers"
cp "/path/to/your-image.jpg" "$HOME/Pictures/Wallpapers/default.jpg"
bash "$HOME/.config/hypr/scripts/wallpaper.sh" "$HOME/Pictures/Wallpapers/default.jpg"
```

Run that last command **inside a running Hyprland session**. It starts `awww-daemon`
if needed, applies the image to all outputs, generates the palette with
`wal --cols16 -n -e -q`, reloads Hyprland, and refreshes running Kitty windows. The command
saves the selected absolute path only after the image has been applied.

### Choose or randomize a wallpaper

Press **Super+A** to open the Rofi thumbnail picker. Select an image, or select
**Random wallpaper**. Escape closes the picker without changing the selection.
You can also use the commands directly:

```bash
# Apply a specific image; spaces in paths are supported.
bash "$HOME/.config/hypr/scripts/wallpaper.sh" "$HOME/Pictures/Wallpapers/my wallpaper.png"

# Choose a random image from the wallpaper directory.
bash "$HOME/.config/hypr/scripts/wallpaper.sh" --random

# Open the thumbnail picker.
bash "$HOME/.config/hypr/scripts/wallpaper-picker.sh"
```

To use a different image directory for a command:

```bash
WALLPAPER_DIR="$HOME/Other Wallpapers" bash "$HOME/.config/hypr/scripts/wallpaper-picker.sh"
```

For a permanent directory change, set `hl.env("WALLPAPER_DIR", "/absolute/path")`
in `hyprland.lua` and restart the session.

### Persistence and colors

Hyprland calls `wallpaper.sh --restore` at login. It restores the path saved in
`~/.local/state/hypr/wallpaper` (`$XDG_STATE_HOME/hypr/wallpaper` when set). If no
selection exists, it tries `~/Pictures/Wallpapers/default.jpg`. Keep the selected
image in place; moving or deleting it prevents restoration.

The desktop wallpaper is handled by **awww**. Pywal16 extracts a palette into
`~/.cache/wal`, and `config/theme/theme.py` turns it into the desktop theme
(see [Theme](#theme)).

The scripts honor `XDG_CACHE_HOME` and `XDG_STATE_HOME`. If you clear the cache,
run `wallpaper.sh IMAGE` again with your selected image, or `theme.py` alone to
restore the default accent. Wallpaper state is kept
outside the cache, and restoration does not regenerate colors on every login.

Hyprlock uses a blurred screenshot of the current desktop. Changing a desktop
wallpaper does not modify SDDM. The old `sddm_rEFInd_bg.sh` helper is retained
only as historical configuration; its Sugar Candy and rEFInd paths do not
represent the current login screen.

### Check the setup

```bash
awww query
hyprctl configerrors
cat "${XDG_STATE_HOME:-$HOME/.local/state}/hypr/wallpaper"
```

If daemon startup fails, inspect `${XDG_CACHE_HOME:-$HOME/.cache}/awww.log`.
Stop an old `swww-daemon` or another wallpaper service if it is still started by
an older user service or autostart entry. `hyprctl reload` updates settings;
use `wallpaper.sh` to change the wallpaper.

After connecting another physical monitor, reapply the saved image with:

```bash
bash "$HOME/.config/hypr/scripts/wallpaper.sh" --restore
```

The virtual tablet monitor script does this automatically.

## Structure

```
dotfiles/
├── install.sh
├── doctor.sh        # read-only health check (monthly)
├── packages/        # recorded package lists and their installer
├── config/          # mirrors ~/.config
│   ├── hypr/        # Hyprland Lua config + Hyprlock + scripts
│   │   └── machines/ # per-machine monitors and workspaces (<hostname>.lua, default.lua)
│   ├── ghostty/     # default terminal: cool blue palette, 95% opacity
│   ├── kitty/       # optional terminal
│   ├── waybar/      # status bar
│   ├── rofi/        # app launcher
│   ├── theme/       # theme generator: one accent, fixed neutrals
│   ├── wlogout/     # logout screen
│   ├── swaync/      # notification center
│   ├── wal/         # tracked palette templates
│   ├── fastfetch/   # system information: full, medium, narrow and minimal layouts
│   ├── Thunar/      # archive action and helper
│   ├── zed/         # editor preferences
│   ├── zsh/         # Zsh config (ZDOTDIR); fastfetch.zsh holds the ff commands
│   ├── mise/        # per-project runtime versions
│   ├── restic/      # daily home backup to an external drive
│   ├── alacritty/   # secondary terminal
│   ├── gtk-3.0/
│   ├── gtk-4.0/
│   └── …
├── hardware/        # opt-in user configuration with hardware checks
│   └── asus-x415jab-audio/
├── system/          # separately managed system-level configuration
└── home/            # files that live directly in ~/
    ├── .zshenv      # sets ZDOTDIR=~/.config/zsh
    └── .zshrc
```

## Theme

Concept C, "Adaptive Hybrid": fixed dark neutrals with one accent taken from the
wallpaper. `config/theme/theme.py` picks the most colorful pywal color and adjusts
it until it reaches 4.5:1 contrast (WCAG AA) on the background, so any wallpaper
stays readable. Grayscale wallpapers fall back to `#6fa3ef`.

It writes `~/.cache/theme/` and every app imports from there:

| File | Used by |
|---|---|
| `colors.css` | Waybar, swaync, GTK 3 (`adw-gtk3-dark`) and GTK 4 via `gtk.css` |
| `rofi.rasi` | Rofi |
| `ghostty` | Ghostty (`config-file`; terminal colors stay fixed, the cursor follows the accent) |
| `hyprland.conf` | Hyprland borders (`colors.lua`) |
| `tokens.json` | Reference |

Hyprland runs it at login before Waybar; `wallpaper.sh` runs it with `--reload`
after each wallpaper change. Edit `NEUTRALS`, `STATUS` or `ANSI` in `theme.py` to
change the base, then run `python3 ~/.config/theme/theme.py --reload`.
Waybar, swaync and GTK import the file relatively (`../../.cache/theme/`), which
assumes the default `~/.config` and `~/.cache` locations.

Fonts and icons: Inter (UI), JetBrains Mono Nerd Font (terminal and icons),
Papirus-Dark icons, Adwaita cursor. Blur is used for the bar, launcher and
notifications; text-heavy windows stay at least 92% opaque.

## Maintenance

### Packages

`packages/` records every explicitly installed package, grouped by source:
`official.txt` (core and extra), `third-party.txt` (`repo/name` for repositories
added to `pacman.conf`, such as devkitPro) and `aur.txt`.

```bash
packages/update.sh              # after installing or removing software; commit the diff
packages/install.sh --dry-run   # on a fresh system, then without --dry-run
```

### Machine-specific settings

Monitors and workspace placement live in `config/hypr/machines/<hostname>.lua`
(this laptop is `jaden.lua`). A machine without its own file uses `default.lua`,
which places every monitor automatically. Set `DOTFILES_MACHINE=name` in the
environment to choose a file other than the hostname. Waybar's `output` names in
`config/waybar/config.jsonc`, `gtk-3.0/bookmarks` and `mimeapps.list` also
reflect this machine; review them on a new one.

### Monthly check

`bash doctor.sh` changes nothing. It reports pending updates, orphans,
`.pacnew` files, failed units, a kernel that needs a reboot, package lists that
no longer match the system, unlinked or broken configuration, Hyprland config
errors, missing commands the desktop runs, and the age of the last backup. It
exits 1 when something needs attention. Typical fixes:

| Report | Fix |
|---|---|
| Updates available | `yay -Syu`, then reboot after kernel updates |
| `.pacnew` files | `sudo pacdiff` |
| Orphans | review `pacman -Qdt`, then `sudo pacman -Rns $(pacman -Qdtq)` |
| Package lists differ | `packages/update.sh` and commit |
| Last backup is old | plug in the `BACKUP` drive; the timer runs within the day |

The pacman cache and mirror list maintain themselves (`paccache.timer`,
`reflector.timer`).

## Hyprland keybindings

`main_mod` = **Super** (Windows key), defined in `config/hypr/keywords/keywords.lua`.

### Applications

| Keybind | Action |
|---|---|
| Super + Q | Open terminal (Ghostty) |
| Super + E | Open file manager (Thunar) |
| Super + D | App launcher (Rofi drun) |
| Super + R | Command runner (Rofi run) |
| Super + W | Browser picker (Rofi) |
| Super + A | Wallpaper picker (Rofi) |
| Super + N | Notification center |
| Super + Shift + V | Clipboard history |
| Super + Shift + C | Color picker (copies hex) |
| Super + F1 | Searchable list of all keybindings |
| Super + F12 | Work mode menu (normal, focus, media, game, lab) |
| Super + M | Logout screen (Wlogout) |
| Super + L | Lock screen |

### Window management

| Keybind | Action |
|---|---|
| Super + C | Close active window |
| Super + V | Toggle floating |
| Super + F | Toggle fullscreen |
| Super + P | Toggle pseudo-tiling (dwindle) |
| Super + J | Toggle split direction (dwindle) |
| Super + T | Toggle global tiling / floating mode |
| Super + Shift + Arrow keys | Move window |
| Super + Ctrl + Arrow keys | Resize window (hold to repeat) |

### Focus

| Keybind | Action |
|---|---|
| Super + Arrow keys | Move focus (left / right / up / down) |

### Workspaces

| Keybind | Action |
|---|---|
| Super + 1–0 | Switch to workspace 1–10 |
| Super + Shift + 1–0 | Move active window to workspace 1–10 |
| Super + S | Toggle scratchpad workspace |
| Super + Shift + S | Move window to scratchpad |
| Super + Scroll up/down | Cycle through workspaces |

### Mouse

| Keybind | Action |
|---|---|
| Super + Left click + drag | Move window |
| Super + Right click + drag | Resize window |

### Screenshots

| Keybind | Action |
|---|---|
| Print | Full-screen screenshot → `~/Pictures/Screenshots/` + clipboard |
| Super + B | Region screenshot → `~/Pictures/Screenshots/` + clipboard |
| Super + Shift + R | Start / stop recording a region → `~/Videos/Recordings/` |

### Media & hardware keys

| Key | Action |
|---|---|
| XF86AudioRaiseVolume | Volume +5%, capped at 100% |
| XF86AudioLowerVolume | Volume -5% |
| XF86AudioMute | Toggle mute |
| XF86AudioMicMute | Toggle mic mute |
| XF86MonBrightnessUp | Brightness +5% |
| XF86MonBrightnessDown | Brightness -5% |
| XF86AudioNext | Next track |
| XF86AudioPrev | Previous track |
| XF86AudioPlay/Pause | Play / Pause |

### Monitors

| Keybind | Action |
|---|---|
| Super + Shift + B | Connect / disconnect the virtual tablet monitor |

## Notes

- `config/gh/hosts.yml` is excluded (contains local account info). Re-authenticate with `gh auth login` after a fresh install.
- Zsh uses `ZDOTDIR=~/.config/zsh` — the real config lives in `config/zsh/`, not `~/`.
- Make zsh the login shell with `chsh -s /usr/bin/zsh`; terminals open the login shell.
  Projects pin runtimes with `mise use node@22` (or an existing `.nvmrc`); without a pin,
  the pacman-installed runtimes are used.
- The live default browser is Chromium. The current MIME defaults open images
  with imv, PDFs with Okular, and videos with VLC. The browser picker still
  offers Brave and other installed browsers; the YouTube Music shortcut,
  Bluetooth manager, and network TUI need their respective optional apps.
  `walker` is named in `keywords.lua` but is not installed or called by the
  active Super+D binding.
- Ghostty reads `config.ghostty` from its linked config directory. Its cool blue
  palette keeps the TokyoNight text color, with a 95% opaque background and
  opaque text cell backgrounds.
- The Lua config specifies eDP-1 and HDMI-A-1 and US/Latin American keyboard
  layouts. Adapt these to the new machine before logging in. Its optional
  `~/Scripts/battery-checknow` hook runs only if present.
- The desktop starts Waybar, Swaync, Hypridle, Fcitx5, the polkit agent, and
  the wallpaper restore from the Hyprland startup callback. PipeWire,
  WirePlumber, network and portal services rely on the installed system/user
  service setup. The service bus was unavailable to this audit, so enabled
  state was not verified.
- The current GTK 3 and GTK 4 settings request dark Adwaita and Adwaita icons;
  the startup script also persists the GNOME color-scheme preference.
  Three old GTK 4 links to the absent `adw-gtk3-dark` theme were removed.
  The optional Qt5/Qt6 configs still refer to `Papirus-Dark-Maia`, which was
  not installed in this audit and is not selected by the current
  `QT_QPA_PLATFORMTHEME=gtk3` setting.
- Neovim is maintained separately at `~/.config/nvim` in the `nvim-config`
  repository. `install.sh` does not link or replace it.

### Terminal greeting

New shells print the medium layout with Rimuru (or the text layout in narrow
windows); `ff` prints the largest layout that fits the terminal.

| Layout | Needs | Measured | Shows |
| --- | --- | --- | --- |
| Full | 100 columns | ~88 | Rimuru 40x14 cells, host, displays, theme, terminal, font, CPU, GPU, memory, 2-row palette |
| Medium | 54 columns | ~49 | Rimuru 17x6 cells, OS, kernel, uptime, packages, WM, short CPU, memory, compact palette |
| Narrow | 34 columns | ~29 | OS, kernel, uptime, short CPU, memory; no image or palette |
| Minimal | 33 columns | ~29 | OS, kernel, uptime, memory |

Below 33 columns nothing is printed. Each threshold is calculated, not tuned:
logo area (padding + image or ASCII logo) + label column + value budget + a
2-column margin. Every value is cut to its budget with fastfetch's `{value:-N}`
truncation, so long CPU or monitor names, extra displays, many packages or a
long uptime cannot widen a layout; the tests check every format string against
its budget and render every layout. The short CPU name (`Intel i5-1035G1 (8T)`)
comes from `config/fastfetch/cpu-short.awk`. Keys use the wallpaper accent from
the theme tokens (ANSI blue without them); the palette is the terminal's own ANSI colors.

**Resizing.** Two different things happen in a tiled Ghostty window:

1. *Rendering at the right width.* `ff` and the greeting ask the terminal for its
   size (`stty size`) instead of trusting `$COLUMNS`, which zsh only updates at
   the prompt: a shell started while Hyprland is still tiling its new window,
   or busy when a split happens, would otherwise pick a layout for the old width.
2. *Resizing after rendering.* Fastfetch output is static text plus an image.
   When Hyprland later narrows the window below a layout's width, Ghostty
   rewraps the printed lines, so the text slides under the image and the
   palette breaks. Neither Ghostty nor Fastfetch can redraw old output, and
   redrawing on SIGWINCH would mean clearing the screen or scrollback, so this
   setup does not try. Instead the greeting stops at the medium layout
   (Rimuru, 49 columns), which survives one split of a full-width window, and
   uses the narrow text layout where medium does not fit; `ff-full` is printed
   only when you ask. `FF_GREETING=narrow` makes every greeting text-only. To redraw after a resize, run
   `ff` again; it only appends (press Ctrl+L first for a clean screen; the
   scrollback is kept).

**Image.** The logo is `~/Pictures/logos/rimuru.png` (not tracked; change it with
`FF_LOGO`), sent through the Kitty graphics protocol with the PNG data inline,
so it shows both in Ghostty directly and inside herdr panes (herdr draws Kitty
images itself; its `[terminal] kitty_graphics` setting, on by default, must stay
on). Fastfetch's own `kitty-direct` sends only a file path, which herdr does not
draw, and its `kitty` type waits two seconds for a terminal reply, so `ff`
builds the escape sequence once with `base64`, keeps it in
`~/.cache/fastfetch-logo/` (rebuilt when the PNG changes; the PNG is only read)
and passes it to fastfetch as a `raw` logo. The terminal stretches the image to
the cell box it is given, so the boxes in `config/zsh/fastfetch.zsh` match the
image's 1.36:1 shape in Ghostty's 10x21 px cells (within 1%). Fastfetch's
`--logo-position top` leaves a four-line gap under an image, so narrow
terminals get no image rather than a stacked one. Over SSH, inside tmux or
Zellij, when piped, or when the file is missing, full and medium use the Arch
ASCII logo.

Commands:

- `ff` prints the layout that fits now; `ff-full`, `ff-medium`, `ff-narrow` and
  `ff-minimal` force one (a layout too wide for the window is clipped, not
  wrapped). `ff-compact` is the old name of `ff-medium`. Extra arguments go to
  fastfetch.
- `FF_GREETING=full|medium|narrow|minimal|off` (for example in `~/.zshenv`)
  sets the largest greeting layout on one machine; the default is `medium`.
  `FF_LOGO=''` keeps the ASCII logo.

### Power and lid settings

The current system uses `system/zram/zram-generator.conf` to create a zstd zram
swap device sized to half of RAM. `/etc/systemd/logind.conf.d/10-ac-awake.conf`
keeps the lid close action from suspending the laptop while on external power.
These root-owned files are captured in the repo but are not installed by
`install.sh`. Review them before copying to `/etc/systemd/` on a new machine.
The hibernation setup below is a separate, machine-dependent procedure.

### SDDM Silent

The current SDDM selects Silent through `/etc/sddm.conf.d/theme.conf`.
Silent's `metadata.desktop` selects `configs/default.conf`, which names
`art.jpg` for both lock and login backgrounds. The current image lives under
`/usr/share/sddm/themes/silent/backgrounds/`; the avatar lives at
`/usr/share/sddm/faces/jaden.face.icon`. Neither image is committed.
`system/sddm/theme.conf` and `system/sddm/silent.conf` capture the verified
text settings. The theme config is package-owned and may be overwritten by
updates.

After installing `sddm`, the AUR package `sddm-silent-theme`, and
`qt6-virtualkeyboard`, review the optional privileged step:

```bash
SDDM_WALLPAPER=/path/to/image.jpg SDDM_AVATAR=/path/to/avatar.png bash install.sh --dry-run --sddm
SDDM_WALLPAPER=/path/to/image.jpg SDDM_AVATAR=/path/to/avatar.png bash install.sh --sddm
```

It asks for confirmation, backs up differing destinations beside the original,
and installs only supplied images. Omit either variable to leave that asset
alone. On a fresh install, supply `SDDM_WALLPAPER` or change both
`background` entries in `system/sddm/silent.conf` to a theme image that
exists there. Check that `metadata.desktop` still selects `configs/default.conf`
after a theme update. The old `sddm_rEFInd_bg.sh` helper targets Sugar Candy
and rEFInd paths and does not apply to this setup. No SDDM restart is performed.

### Hibernation

This machine uses an 8 GiB `/swap-hibernate` file on ext4, alongside zram.
GRUB has a resume device and offset, and `/etc/fstab` mounts the swap file.
`system/hibernation/setup-hibernation.sh` captures the guarded setup procedure;
it calculates the resume values for the machine where it runs. The installer
does not run it. Review the script and use it only on an ext4 root with GRUB
and the systemd initramfs hook.

### Backups

`config/restic/` backs up `$HOME` to a restic repository on an external drive
with the filesystem label `BACKUP`. Caches, SDKs, package downloads and build
output are skipped (`excludes.txt`). A user timer runs it daily, and at the next
boot if the laptop was off. Without the drive it logs a skip and exits.
Snapshots are kept 7 daily, 4 weekly and 12 monthly; on Sundays it also re-reads
5% of the data to verify the repository.

The repository password lives in the desktop keyring, not on disk. Keep a
copy in a password manager too: without it the backup cannot be restored.

```bash
# Once: label the drive BACKUP (or override BACKUP_LABEL with
# `systemctl --user edit restic-backup`), then store the password and create the repository.
secret-tool store --label='restic home backup' service restic repository home-backup
~/.config/restic/backup.sh init

# Enable the timer (the installer links the folder but does not enable units).
systemctl --user link ~/.config/restic/restic-backup.service
systemctl --user enable --now ~/.config/restic/restic-backup.timer

# Run now, then inspect.
systemctl --user start restic-backup && journalctl --user -u restic-backup -e
~/.config/restic/backup.sh snapshots
~/.config/restic/backup.sh restore latest --target /tmp/restore --include ~/Documents
```

Docker volumes (for example database data) are outside `$HOME` and are not
included; dump them into `~/Documents` with `pg_dump` if they matter.

### Security lab VMs

`system/libvirt/lab-network.xml` defines `lab`, an isolated libvirt network
(`10.66.66.0/24`, DHCP from `.100`). It has no forwarding or NAT, so lab VMs reach
each other and nothing else; DNS is off so queries cannot leak to the host's
resolvers. Run practice targets and attack tools inside VMs on this network,
not on the host.

```bash
virsh -c qemu:///system net-define system/libvirt/lab-network.xml
virsh -c qemu:///system net-autostart lab && virsh -c qemu:///system net-start lab
```

In virt-manager, attach each VM's network card to **Virtual network 'lab'**. To
update a VM, switch its card to `default` (NAT, internet) and back. With 8 GB of
RAM, run one or two VMs at about 2 GB each. Requires the `libvirt` group.

### Work modes

`config/hypr/scripts/work-mode.sh` switches presets at runtime. Nothing is written
to the config files, and **normal** (or a reboot) returns to them. Choose a mode
with **Super+F12** or by clicking the bar indicator, which appears only outside
normal mode. You can also run `work-mode.sh focus` directly.

| Mode | Power profile | Notifications | Idle lock and screen off | Other |
|---|---|---|---|---|
| normal | balanced, power-saver on battery | on | on | configured effects |
| focus | as normal | do not disturb | on | |
| media | as normal | do not disturb | off | |
| game | performance | do not disturb | off | animations, blur and shadows off |
| lab | performance | on | on | starts the `lab` network and virt-manager |

`system/udev/99-power-profile.rules` switches to power-saver when the charger is
unplugged and back to balanced when it is plugged in, except in game and lab mode:

```bash
sudo install -m644 system/udev/99-power-profile.rules /etc/udev/rules.d/
sudo udevadm control --reload
```

### Fresh install checklist

1. Install the desktop, portal, audio, font, launcher, lock, bar, notification,
   screenshot, wallpaper, shell, and optional app packages listed above. On
   this machine, `blueman`, `networkmanager`, and `power-profiles-daemon`
   supply active Waybar actions; Chromium supplies the MIME browser.
2. Clone the repository, review monitor names and personal paths, run
   `bash install.sh --dry-run`, then `bash install.sh`.
3. Supply your own desktop image under `~/Pictures/Wallpapers` and run
   `wallpaper.sh IMAGE` from a Hyprland session. Set an avatar and SDDM image
   separately using the optional step above.
4. Verify `hyprctl configerrors`, `gsettings get org.gnome.desktop.interface
   color-scheme`, `xdg-mime query default text/html`, `awww query`,
   `systemctl --user status pipewire wireplumber swaync hypridle`, and the
   installed portals after login. Check SDDM at the next login without
   restarting it during an active session.

## Validation

Run the isolated regression checks with Python 3.11 or newer:

```bash
python3 -m unittest discover -s tests -v
```

They use temporary home directories and fake desktop commands to check installer
backups, repeat installation, wallpaper persistence/failures, picker cancellation,
config syntax, and the Fastfetch layout choice by terminal width. With a Lua 5.4 library installed, the suite also loads the Lua
modules against a simulated Hyprland API. These checks do not replace checking
`hyprctl configerrors`, locking the session, and testing the bar on the actual desktop.
