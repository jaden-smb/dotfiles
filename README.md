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
| Wallpaper | [mpvpaper](https://github.com/GhostNaN/mpvpaper), [awww](https://codeberg.org/LGFae/awww) (static) |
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
| Wallpaper and picker | `mpvpaper` (AUR), `mpv`, `ffmpeg`, `awww`, `awww-daemon`, ImageMagick 7 (`magick`), Rofi, pywal16 (`wal`), util-linux (`flock`) |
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
- Super+L and Wlogout use the same Hyprlock launcher and solid charcoal lock screen.
- Zsh loads the shared `aliasrc`, uses `eza`, creates its history directory, and
  skips optional tools that are absent. Fastfetch replaces the Neofetch config;
  its greeting picks a layout for the terminal geometry (see "Terminal greeting").
- The installer discovers the configs present in the repository and seeds a
  fallback Rofi palette without overwriting an existing generated palette.
  GTK, Qt, Hyprpanel, and the existing desktop themes remain available; Hyprpanel
  is an alternative to the Waybar/Swaync combination started by this config.
- Chromium uses a native Wayland flag. Zed uses the VS Code keymap, Gruvbox
  light/dark themes, and disabled telemetry. Thunar has a custom archive action
  backed by `config/Thunar/scripts/thunar-compress`.

## Wallpapers

### Animated wallpaper

The session starts the local Prana — System Error video when available. Install
`mpvpaper` 1.9 or newer (reviewed AUR package), `mpv`, `ffmpeg`, `python`,
`util-linux`, and the GPU's hardware video decoding driver. On Intel, use
`intel-media-driver`. The existing `awww` image picker and saved static wallpaper
remain available. See [Animated wallpaper implementation and audit](WALLPAPER-REPORT.md)
for architecture, measurements, troubleshooting and rollback.

```bash
wallpaper animated   # start animation and remember this preference
wallpaper pause      # retain the current frame
wallpaper resume     # clear manual pause
wallpaper toggle     # toggle manual pause or start animation
wallpaper restart    # reload video and rendering settings
wallpaper status     # service, inhibitors and actual decoder
wallpaper static     # stop animation and restore the last static image
wallpaper help
```

The default video is `~/Pictures/Wallpapers/prana-system-error.mp4`. To change it
permanently, create `~/.config/hypr/wallpaper-video` with one absolute path (or a
path beginning with `~/`), then run `wallpaper restart`. A temporary override is
`WALLPAPER_VIDEO="$HOME/Videos/other.mp4" wallpaper restart`. The controller
expects a locally readable MP4 containing a single video stream; playback is
silent. `WALLPAPER_PROFILE=default wallpaper restart` selects mpv's higher-cost
standard render profile; the default is `fast`. `WALLPAPER_HWDEC=auto-safe` is the
portable decoding default. To persist a rendering override, set the corresponding
`hl.env` value in `hyprland.lua` and start a new session.

A transient systemd user service owns playback. Hyprland fullscreen and workspace
events, the existing lock launcher and Hypridle pause it when appropriate. The
existing static picker switches back to images and regenerates the palette; video
playback retains the existing palette and does not inhibit idle locking.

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

Hyprland calls `wallpaper restore` at login. The preference is saved in
`~/.local/state/hypr/wallpaper-mode` (`$XDG_STATE_HOME/hypr/wallpaper-mode` when set).
Static mode or unavailable video restores the image saved in
`~/.local/state/hypr/wallpaper`. If no usable selection exists, it tries
`~/Pictures/Wallpapers/default.jpg` and then `default-desk.jpg`.

Static desktop wallpapers are handled by **awww**. Pywal16 extracts a palette into
`~/.cache/wal`, and `config/theme/theme.py` turns it into the desktop theme
(see [Theme](#theme)).

The scripts honor `XDG_CACHE_HOME` and `XDG_STATE_HOME`. If you clear the cache,
run `wallpaper.sh IMAGE` again with your selected image, or `theme.py` alone to
restore the default accent. Wallpaper state is kept
outside the cache, and restoration does not regenerate colors on every login.

Hyprlock uses the same opaque charcoal background on every display. Desktop
wallpaper changes are independent of Hyprlock and SDDM. The old
`sddm_rEFInd_bg.sh` helper documents the historical Sugar Candy and rEFInd setup.

### Check the setup

```bash
wallpaper status
hyprctl configerrors
cat "${XDG_STATE_HOME:-$HOME/.local/state}/hypr/wallpaper"
```

If animation fails, inspect `journalctl --user -u hypr-animated-wallpaper.service`.
If static daemon startup fails, inspect `${XDG_CACHE_HOME:-$HOME/.cache}/awww.log`.
Stop an old `swww-daemon` or another wallpaper service if it is still started by
an older user service or autostart entry. `hyprctl reload` updates settings;
use `wallpaper.sh` to change the wallpaper.

Monitor changes are handled through Hyprland events. To reapply the saved mode manually:

```bash
wallpaper restore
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
│   ├── fastfetch/   # responsive greeting and Fastfetch module profiles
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
| Last backup is old | Connect the `BACKUP` drive and check the status and journal in [Backups](#backups). |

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

A fresh, direct Ghostty Zsh shell with native shell integration shows the
greeting in the primary viewport. Any startup output is moved to scrollback
first. While the first prompt is idle, consecutive resize events are
debounced. Once the terminal settles, the greeting and its Rimuru placement
are replaced together. The first keystroke stops live updates and is replayed
through the original Zsh keymap. The panel stays above the prompt and scrolls
with subsequent command output.

| Layout | Minimum terminal size | Contents |
| --- | --- | --- |
| Wide | 100 × 26 | Rimuru on the left, all configured modules, ANSI color blocks when they fit |
| Compact | 58 × 12 | Smaller side-by-side Rimuru, shorter values and keys, color blocks from 64 columns when both rows fit |
| Vertical | 32 × 16 | Centered Rimuru above the compact information. Uses the minimal layout if the image cannot fit. |
| Minimal | 20 × 8 | OS, memory, kernel and uptime |
| Ultra-minimal | 10 × 4 | Space permitting, OS and memory with shorter values. Smaller windows reserve the display for Zsh. |

The wide breakpoint covers the 20 output rows measured with two displays,
three reserved prompt rows, and room for extra device lines. Side-by-side
layouts budget 54 and 33 columns for text respectively, including labels.
Vertical fits the image to the rows left above the seven compact modules.
Every layout leaves a safety column before the right margin.

The renderer measures the current PTY, including the viewport pixels Ghostty
reports, and bounds image placement using both cell dimensions. Dynamic
frames use Kitty graphics' local file transfer for the original
`~/Pictures/logos/rimuru.png`. The terminal derives the image height from its
source aspect ratio. The renderer replaces its own graphic and the idle
viewport, then returns the cursor to a marked prompt below the panel. Theme
tokens supply the existing accent. Missing image files, unsupported graphics,
and PTYs without pixel dimensions fall back to text.

Run `clear` to clear the visible screen, preserve scrollback, and start a
fresh greeting. A standalone interactive `clear` re-arms live resizing in
a supported shell. In a function, compound command, nested shell, or terminal
without the live hooks, the greeting is rendered statically. `ff` always
appends a static panel. Once the greeting becomes static, resizing uses
Ghostty's ordinary reflow. Shrinking can wrap old text or move part of the
panel into scrollback. The next `clear` or `ff` measures again. While a live
greeting is resizing, its previous frame may briefly be truncated before
the replacement appears.

Ghostty's context-sensitive close confirmation remains enabled. The greeting
and ordinary idle prompts close immediately. For jobs still tracked by Zsh,
the prompt marks the current line busy so Ghostty asks for confirmation.

- `ff-full`, `ff-compact` (`ff-medium`) and `ff-minimal` (`ff-narrow`) cap the
  layout. Explicit Fastfetch flags are passed directly to Fastfetch.
- `FF_GREETING=full|compact|minimal|off` caps the greeting. The default is
  `full`. The old `medium` and `narrow` names also work.
- `FF_LOGO` can point to another PNG. Set `FF_LOGO=''` for text-only output.

### Power and lid settings

The current system uses `system/zram/zram-generator.conf` to create a zstd zram
swap device sized to half of RAM. Hyprland requests an immediate lock when
`Lid Switch` closes. The existing logind policy keeps the laptop awake on AC
and when logind detects a docked setup. The external display remains available
for authentication and continued use with the lid closed. Undocked on battery,
logind suspends on lid close. Hypridle requests a lock before suspend and waits
for compositor confirmation within logind's sleep delay.

`system/logind/10-ac-awake.conf` records the active root-owned override. To
suspend on AC when undocked, set `HandleLidSwitchExternalPower=suspend` in that
override with administrator approval and keep `HandleLidSwitchDocked=ignore` for
continued docked use. Install and apply system policy separately from
`install.sh`.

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

The user timer backs up `$HOME` daily with a delay of up to 30 minutes and
catches up on a missed run when the user manager starts. The wrapper finds the
filesystem labeled `BACKUP`, uses its existing mount or mounts it with UDisks,
and opens `restic/$(uname -n)` on that drive. A service override for
`BACKUP_LABEL` also needs to be exported in shells that run the wrapper directly.

Restic reads the password from the desktop keyring. Keep a recovery copy in
your password manager and make sure you can access it from another machine.
Use `init` only to set up a new repository.

```bash
# First-time setup on a new drive
secret-tool store --label='restic home backup' service restic repository home-backup
~/.config/restic/backup.sh init

# Install the user units
systemctl --user link ~/.config/restic/restic-backup.service
systemctl --user enable --now ~/.config/restic/restic-backup.timer

# Inspect the timer and the most recent attempt, even with the drive unplugged
systemctl --user list-timers restic-backup.timer
systemctl --user show restic-backup.service -p Result -p ExecMainStatus
~/.config/restic/backup.sh status
journalctl --user -u restic-backup.service -n 60
```

The wrapper keeps the latest run state, stage, exit code and last successful
snapshot timestamp in `${XDG_STATE_HOME:-$HOME/.local/state}/restic-backup/status`.
`doctor.sh` uses the same record. A timestamp of `unknown` means this wrapper
has yet to record a complete snapshot. To establish earlier snapshot history,
list the snapshots on the drive and compare their times against the journal.
Snapshot metadata alone cannot establish whether a previous backup exited
with unreadable source files.

| Reported outcome | Meaning |
| --- | --- |
| `successful`, exit 0 | Restic completed the snapshot and scheduled maintenance. |
| `skipped`, exit 75 | The drive is disconnected. systemd accepts this as a normal exit and records `ExecMainStatus=75`. |
| `failed`, other nonzero exit | See the reported stage and journal. Restic backup exit 3 means it created an incomplete snapshot. |
| `running` | The backup is in progress. If the service has stopped, check the journal for an abrupt termination. |

The timestamp advances when `restic backup` exits successfully. A later
retention or integrity-check failure leaves the new timestamp recorded and
the run marked failed. A skip or incomplete backup preserves the previous
timestamp. To run the full scheduled job on demand, use
`systemctl --user start restic-backup.service`. The existing retention policy
keeps 7 daily, 4 weekly and 12 monthly scheduled snapshots and prunes expired
data. Sunday runs also read a 5% sample during an integrity check.

#### Snapshot and integrity verification

With the drive connected and the keyring unlocked, run these when the backup
service is idle. The checks can take a repository lock. Use the hostname of the
machine that created the repository when locating it during disaster recovery.

```bash
backup="$HOME/.config/restic/backup.sh"
"$backup" snapshots --tag scheduled
"$backup" check
"$backup" check --read-data
```

Review snapshot dates, source host and paths. `check` validates repository
structure. `--read-data` reads and validates every pack, which can take
considerably longer. If time is limited, use `check --read-data-subset=5%` for
a sample. If a check fails, retain the journal and check the drive connection,
filesystem and hardware before attempting any repository repair.

#### Restore drill

Choose a snapshot ID from the listing. Pick an existing non-sensitive file
with a known reference copy matching that snapshot, plus a known symlink if
available. The paths shown below are examples. Use the original absolute home
path in the snapshot selector, especially when restoring on another machine.
The include paths are relative to that selected subtree.

```bash
backup="$HOME/.config/restic/backup.sh"
snapshot=SNAPSHOT_ID
original_home=/home/jaden
file=Documents/example.txt
link=Documents/example-link
target=$(mktemp -d -t restic-restore.XXXXXXXX)

"$backup" ls "$snapshot" "$original_home/Documents"
"$backup" restore "$snapshot:$original_home" --target "$target" --verify \
    --include "/$file" --include "/$link"

# Compare against known copies from the same point in time
sha256sum -- "$original_home/$file" "$target/$file"
stat -c '%a %n' -- "$original_home/$file" "$target/$file"
test -L "$target/$link" &&
    test "$(readlink -- "$original_home/$link")" = "$(readlink -- "$target/$link")"
```

For a file-only drill, omit the symlink include and verification. A restored
symlink should preserve the stored target string. A relative link may resolve
inside the restore directory if its target was also restored. An absolute
link still refers to the original absolute path. A link whose target is absent
can remain dangling. After inspection, selectively copy the recovered files to
their intended locations.

On a replacement machine, locate the mounted drive's existing
`restic/<original-hostname>` directory and use Restic directly with
`--repo /path/to/repository`. Unset any inherited `RESTIC_PASSWORD_COMMAND`,
`RESTIC_PASSWORD_FILE` or `RESTIC_PASSWORD` so Restic prompts for the recovery
password interactively. Use the same snapshot, check and restore arguments.

#### Coverage and troubleshooting

- Restic includes regular home files and hidden configuration on the same
  filesystem. It stores symlinks as links. For these dotfiles, the checkout
  under `~/dotfiles` provides the content behind the config symlinks.
- `config/restic/excludes.txt` omits caches, downloads and generated output.
  Android SDK files and JetBrains Toolbox-installed binaries are excluded.
  Android projects, JetBrains user settings and a `~/yay` checkout remain
  eligible. Review `CACHEDIR.TAG` directories and broad names such as
  `node_modules` and `.venv` if you keep irreplaceable content there.
- Other filesystems mounted under home and system data outside home require
  separate coverage. Export any important Docker volumes, VM disks or databases
  outside the backup scope to a covered location or back them up separately.
- For a skipped run, connect the drive and inspect its filesystem label with
  `lsblk -f`. For a mount or repository error, check the mount and repository
  directory on the drive. If the hostname changed, locate the original
  repository before proceeding.
- For a password or keyring error, unlock the desktop keyring and retry a
  snapshot listing. For backup exit 3, inspect the journal for unreadable paths
  and correct access before running another backup.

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

| Mode | Power profile | Notifications | Other |
|---|---|---|---|
| normal | balanced, power-saver on battery | on | configured effects |
| focus | as normal | do not disturb | |
| media | as normal | do not disturb | |
| game | performance | do not disturb | animations, blur and shadows off |
| lab | performance | on | starts the `lab` network and virt-manager; pauses clipboard history |

Hypridle stays active in every mode. Without an idle inhibitor, the session
locks after 10 minutes on either power source and the displays turn off after
15 minutes on battery. Visible playback can inhibit idle through Wayland
(for example, mpv with its default `--stop-screensaver=yes`). Focused fullscreen
windows inhibit idle when they advertise game content or use a Steam game class
such as `steam_app_12345`. These inhibitors apply across work modes. Manual
locking, lid locking, and prepare-for-sleep handling still apply during playback
and gaming.

`system/udev/99-power-profile.rules` switches to power-saver when the charger is
unplugged and back to balanced when it is plugged in, except in game and lab mode:

```bash
sudo install -m644 system/udev/99-power-profile.rules /etc/udev/rules.d/
sudo udevadm control --reload
```

### Desktop privacy

**Screen capture permissions.** `hyprland.lua` sets
`ecosystem.enforce_permissions`. These are allowed without asking: grim
(screenshots), xdg-desktop-portal-hyprland (browser and app sharing, which
shows its own window/monitor picker), and hyprpicker. Hyprlock may never
capture the screen. WayVNC and any other capture client get an allow/deny
prompt from `hyprland-dialog`. If that helper is missing, Hyprland silently
stops enforcing, so `doctor.sh` checks for it. Rules apply to new clients on
config reload, and log out and back in to recheck running ones. Region
recording (`record.sh`, gpu-screen-recorder) captures through the
`gsr-kms-server` helper, which has `cap_sys_admin` and bypasses Hyprland's
rules. For prompted capture instead, record with `-w portal`.

**Clipboard history.** Text and images, at most 200 entries, stored in
`~/.cache/cliphist/db` (mode 600). Copies that a password manager marks
sensitive are not stored. The two watchers run as transient systemd user units
(`clipboard-history-text`, `clipboard-history-image`):

```bash
clipboard.sh status          # recording | paused
clipboard.sh pause | resume  # what Lab mode does on entry and exit
clipboard.sh wipe            # clear the history
```

Lab mode pauses recording, and switching to any other mode resumes it. A login
while Lab mode is still recorded stays paused. If a pause or resume fails, a
critical notification says so.

**Tablet monitor (Super+Shift+B).** WayVNC is optional, never installed or
started automatically, and listens only on `127.0.0.1:5901`. The script will
not start it unless `~/.config/wayvnc/config` has `enable_auth=true` plus
`rsa_private_key_file` (or TLS `certificate_file`/`private_key_file`) and login
credentials. The tablet connects through an authenticated private channel:
`adb reverse tcp:5901 tcp:5901` over USB, or
`ssh -N -L 5901:127.0.0.1:5901 user@host`. Do not open port 5901 in a
firewall.

**Lock screen.** Hyprlock draws an opaque background
(`disable_screencopy = true`), and it is also denied capture permission, so
the desktop never shows behind the lock.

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
