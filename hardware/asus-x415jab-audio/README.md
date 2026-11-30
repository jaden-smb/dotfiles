# ASUS VivoBook X415JAB audio

This opt-in user configuration keeps the internal Intel SOF digital microphone on PCM 6 available when HDMI audio is disconnected. WirePlumber chooses `MicOnly` when HDMI is unavailable and prefers `HiFi` when an HDMI audio route is available. Both profiles expose the same capture source name. The onboard C-Media USB codec continues to provide analog playback.

## Hardware and dependencies

The installer checks the ASUS DMI product `VivoBook_ASUSLaptop X415JAB_X415JA`, Intel PCI controller `8086:34c8` at `0000:00:1f.3` with ASUS subsystem `1043:14e2`, and the `sofhdadsp` ALSA card. The current kernel must expose HDMI playback on PCMs 1, 2, and 3 and digital capture on PCM 6. Other computers can use the normal dotfiles install.

The bundle targets the Arch `alsa-ucm-conf` layout and WirePlumber 0.5. It was checked with ALSA 1.2.16.1, PipeWire 1.6.12, and WirePlumber 0.5.19. Install any missing packages through Arch in a separate administrative step.

```bash
sudo pacman -Syu --needed python alsa-ucm-conf sof-firmware pipewire pipewire-audio pipewire-pulse wireplumber pavucontrol
```

`pavucontrol` supplies the shared Waybar mixer action. `alsa-utils` supplies optional ALSA inspection with `alsaucm`, `aplay`, and `arecord`. Vesktop is needed only to use the app-specific microphone repair.

## Install and verify

Run the audio installer from the repository root as your desktop user. Use the main installer flag when setting up both the desktop and audio.

```bash
audio=hardware/asus-x415jab-audio
python3 -B "$audio/setup.py" install --dry-run
python3 -B "$audio/setup.py" install
python3 -B "$audio/setup.py" verify

# Alternatively, install the regular dotfiles and opt into the audio bundle.
bash install.sh --dry-run --asus-x415jab-audio
bash install.sh --asus-x415jab-audio
```

After calls and recordings have finished, load the new drop-in from a desktop terminal.

```bash
systemctl --user daemon-reload
systemctl --user restart wireplumber.service
python3 -B "$audio/setup.py" verify --live
```

The installer creates user links and a generated overlay. It uses package files via symlinks and limits the custom HDMI map to the matching card. If the packaged map already uses PCMs 1/2/3, the overlay uses it directly. If it still uses 3/4/5, the overlay supplies the corrected map. Both HDMI playback and digital capture are exposed by `HiFi`. This bundle makes all audio changes in user directories.

| Location | Content |
| --- | --- |
| `$XDG_CONFIG_HOME/wireplumber/wireplumber.conf.d/` | Output priorities, preferred profiles, and the shared mic name |
| `$XDG_CONFIG_HOME/systemd/user/wireplumber.service.d/90-hdmi-audio.conf` | Sets `ALSA_CONFIG_UCM2` for WirePlumber |
| `$XDG_DATA_HOME/dotfiles/asus-x415jab-audio/` | Generated UCM overlay, local installation record, and links to the three tools |
| `$XDG_STATE_HOME/dotfiles/asus-x415jab-audio/` | Installation lock |

Default XDG roots are `~/.config`, `~/.local/share`, and `~/.local/state`. Keep the checkout available for its configuration and tool links. An install after moving the checkout can regenerate those links.

The installer recognizes the previously deployed user-level HDMI and mic drop-ins. It renames originals beside their paths with a `.before-dotfiles-…` suffix, preserving owner, group, permissions, and contents. The generated drop-ins use the same ownership and permissions. Repeated installs retain that first backup. Unrecognized drop-ins or changes to a managed installation are reported before replacement. Use the repository helpers for this installation, since the old HDMI helper’s restore operation manages the same active drop-in names. The installer keeps saved audio preferences and diagnostic snapshots local.

## Diagnose and repair

```bash
python3 -B "$audio/hdmi-audio.py" status
python3 -B "$audio/hdmi-audio.py" verify
python3 -B "$audio/fix-vesktop-mic.py" --status --verbose
python3 -B "$audio/fix-vesktop-mic.py" --dry-run
```

The HDMI helper also supports `apply` and `restore`, which use the same installer and original backups as `setup.py`. Its explicit `automatic-output` command clears the saved output selection once a usable HDMI sink is present, so WirePlumber can choose the output again. Available manual profile and device preferences otherwise retain priority.

Start a Vesktop microphone test before running `fix-vesktop-mic.py` to repair capture. The tool moves active, misrouted Vesktop microphone streams. It can try an available Intel capture profile in the running session if needed, with rollback on failure. Its `--set-default`, `--unmute`, and `--gain` options explicitly change the corresponding settings. `--diagnose` is an alias for `--status`.

## Revalidate after audio stack updates

1. Check versions with `pacman -Q linux sof-firmware alsa-lib alsa-ucm-conf pipewire pipewire-pulse wireplumber` and confirm current PCM mappings with `cat /proc/asound/cards /proc/asound/pcm`.
2. Run `setup.py verify`. If it reports a changed package layout, review the stated difference, then run `install --dry-run` and `install` to regenerate the user overlay. A new mapping or incompatible upstream UCM structure needs review before installation.
3. Load the updated config with the two `systemctl --user` commands above. Run `verify --live` with HDMI disconnected, then with the display connected and powered. Expect `MicOnly` and `HiFi` respectively, a shared PCM 6 source, and a C-Media analog sink under both conditions.
4. Record and listen to a short mic sample in each state. Test the analog speakers and HDMI independently. Plug and unplug HDMI during a test recording, then repeat the checks after suspend, hibernate, and a normal reboot. Live verification inspects routes and cannot establish audible playback or uninterrupted capture.

For live failures, compare `wpctl status`, `pactl list cards`, `pactl list short sources`, and `pactl list short sinks`. Inspect `/proc/asound/card*/eld*` for an HDMI endpoint and `journalctl --user -b -u wireplumber.service` for UCM errors.

## Uninstall or restore

```bash
python3 -B "$audio/setup.py" rollback --dry-run
python3 -B "$audio/setup.py" rollback

# After calls and recordings have finished
systemctl --user daemon-reload
systemctl --user restart wireplumber.service
```

Rollback removes the managed links, restores any matching pre-install drop-ins with their original metadata, and archives the generated bundle beside its previous path. Any legacy audio setup present before migration becomes active again after the restart. A changed active link is reported so local changes can be reviewed before the rollback proceeds.
