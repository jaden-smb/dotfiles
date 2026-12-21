# Workstation Stability Report

- **Date:** 2026-12-18
- **Host:** ASUS VivoBook X415JA (board X415JAB)
- **CPU:** i5-1035G1 (Ice Lake)
- **BIOS:** X415JAB.312 (2023-05-29)
- **Scope:** journal for the last 12 boots (2026-12-17 17:25 to 2026-12-18 13:55), all 31 retained coredumps, and the boot chain.
- **Access:** read-only, no root. `sudo` needs a password, so the root-only checks are listed under "Requires manual verification".

## Summary

The system is fundamentally stable:

- **No kernel faults found.** The current boot shows no MCE, EDAC, or GPF/Oops. All retained boots back to Nov 27 show no NVMe resets or timeouts and no ext4 or block I/O errors.
- **Every recent shutdown was orderly**, and there are no failed system or user units.

Most of the "recurring errors" in the audit are **shutdown-ordering noise**. They are logged within about 20 ms of the shutdown SIGTERM.

There is one material defect: **the analog audio codec (speakers and headphone jack) is not detected in any boot.**

**No fixes were applied.** Every candidate fix either needs root, touches drivers or kernel parameters without enough evidence, or falls under the existing LUKS-migration freeze on initramfs, GRUB, EFI and firmware changes (see `~/encryption-migration`).

## Confirmed

| # | Finding | Evidence | Impact | Action |
|---|---------|----------|--------|--------|
| C1 | **The analog HDA codec is missing.** Only the HDMI codec enumerates. | `sof-audio-pci-intel-icl: hda codecs found, mask 4` in all 12 boots (bit 2 = Intel Icelake HDMI; no codec at address 0). The SOF card shows only `MicOnly` and HDMI ports. WirePlumber logs `spa.alsa: No sink and source at HiFi: Speaker / Headphones`. The only working output is the USB C-Media device. | Internal speakers and the 3.5 mm jack are unusable on Linux. | Manual check M1. No driver change, because there is no evidence of the cause yet. |
| C2 | **The SDDM "Process crashed" / `ERROR_INTERNAL` messages are shutdown artifacts.** | Each one is logged 0.5–20 ms *after* `sddm: Signal received: SIGTERM` (boots -11 … -1). Boots -11 … -6 never logged in, so the greeter was killed at power-off. Boots -4 … -1 show the user session helper killed at power-off. No crash appears mid-session. | None | None needed. |
| C3 | **The swaync, xdg-desktop-portal-gtk and hyprsunset (eye-comfort) failures are shutdown artifacts.** | All three fail at the same timestamp as the SDDM SIGTERM. hyprsunset hits `ASSERTION FAILED! [core] Disconnected from pollfd` when Hyprland exits, which aborts and writes a coredump each shutdown. | Cosmetic, but it adds coredumps and journal noise. | Optional fix R4. |
| C4 | **The NM dispatcher "unit is invalid" errors happen during shutdown.** | They appear at t=2464.9 s, one second before boot -1 ended. dbus-broker refuses activation once the shutdown transaction has started. The unit is enabled and started normally at 11:30 today. | None | None |
| C5 | **The `set-wireless-regdom` exit 1 at every boot is a packaging quirk.** | `/etc/conf.d/wireless-regdom` has every line commented out, so `[ -n "" ]` returns 1. The regulatory domain still resolves to `US` via beacon hints (`iw reg get`). | None functionally | Optional R2 |
| C6 | **The Chromium and headless-Chrome coredumps are deliberate CHECK traps in Playwright-launched instances.** | All three are `SIGTRAP` with `si_code SI_KERNEL` (`trap int3`), which is Chromium's `IMMEDIATE_CRASH()`. The 2026-12-18 00:57:12 and 00:57:21 pair carries Playwright's default flag set (`--disable-field-trial-config --disable-background-networking …`). One crash used system Chromium 159 on Wayland, the other the `ms-playwright` headless shell 1243. The 2026-12-10 crash was a zygote. There is no SIGSEGV or SIGBUS in any browser. | Test-automation crashes, not system instability. | Manual check M5 for symbolized stacks. |
| C7 | **The kernels, initramfs images and module trees are consistent.** | `linux 7.3.9.arch1-1` and `linux-lts 6.18.68-2` both have `/usr/lib/modules` trees that match their `vmlinuz` versions. Both initramfs images were rebuilt 2026-12-17 21:19 with "Initcpio image generation successful", no warnings, and the `microcode` hook present. `grub.cfg` was regenerated 21:37, after both kernels. | — | — |
| C8 | **The LTS kernel has never booted** in the retained journal. | All 12 recent boots show `Linux version 7.3.9-arch1-1`. | There is no proven fallback kernel. | Procedure P1 |
| C9 | **Microcode is loaded early and is current.** | `intel-ucode 20261110-1` is installed and the `microcode` hook is in HOOKS. Revision 0xce is loaded, and the SRBDS and GDS mitigations report "Microcode". | — | — |
| C11 | **The NVMe drive is healthy.** | SMART PASSED: critical warning 0, 0 media errors, 100 % spare, 10 % used, no over-temperature time. Details are in M2. | — | — |
| C12 | **RAM is already dual-channel.** | `dmidecode` (2026-12-18): ChannelA-DIMM0 4 GiB and ChannelB-DIMM0 4 GiB, both DDR4 at 3200 MT/s configured. The firmware reports a 32 GiB array maximum, but that is not a guaranteed supported limit. On this model one 4 GiB bank is normally soldered on and the other is a removable SO-DIMM. Firmware reports both as "SODIMM", so open the bottom panel to confirm which is which. | No channel problem. The upgrade path is to replace the removable module: 8 GiB gives 12 GiB, all dual-channel. 16 GiB gives 20 GiB, with only the first 8 GiB dual-channel (Intel Flex Memory). Check ASUS's spec page and the physical slot before buying. | Upgrade recommended for C10 |
| C10 | **There is real memory pressure.** | 7.5 GiB usable, 4.3 GiB used, and 2.1 GiB swapped out (zram 3.7 GiB plus the swapfile). | Slowdowns with browser and container workloads | M3 (upgrade check) |

## Suspected (low to moderate confidence)

| # | Finding | Evidence | Why it is only suspected |
|---|---------|----------|--------------------------|
| S1 | **RTL8821CE (rtw88) firmware or power-save quirks** | 24× `unhandled firmware c2h interrupt` in the current 13 h boot, but 0 in the previous 11 boots. 4× `CTRL-EVENT-BEACON-LOSS` in the current boot, none followed by a disconnect. Driver power save is on; the defaults are `disable_aspm=N` and `disable_lps_deep=N`. | The beacon losses do not line up in time with the c2h events. The only disconnect (reason 3, locally generated) recovered by itself. No user-visible outage is proven. The known rtw88 workarounds (`disable_aspm=Y`, `disable_lps_deep=Y`) are **not applied**, per the no-speculative-parameters rule. |
| S2 | **The awww-daemon (wallpaper) aborted twice** (13:14:19 and 13:14:40 today) | SIGABRT in the daemon's own code | Likely tied to a monitor hot-plug or reconfigure (`monitors.sh`). It needs the daemon's stderr at the next occurrence. |
| S3 | **A partly broken SDDM theme** | `angle-down.png` is missing from `SddmComponents`, the en_US Hunspell dictionary is missing, and there are QML deprecation warnings. | Cosmetic. The greeter works. |

## Harmless (no action)

- `[UFW BLOCK]` × 1500+: firewall logging of dropped inbound LAN broadcast and multicast. Verbosity can be lowered with `ufw logging low`.
- `wpa_supplicant`: `PKCS11 provider not present` and `nl80211: multicast RX registrations are not supported` are build and driver capability notices.
- WirePlumber and PipeWire: apart from C1, they run cleanly for 13 h with no restarts.
- `[Firmware Bug] TSC ADJUST … fixing all errors`: the kernel corrects it at boot.
- `asus_wmi: fan_curve_get_factory_default failed`, `asus_armoury: No matching power limits`: features this model doesn't have.
- `SGX disabled`, `TDX not supported`, `hpet_acpi_probe`, `ACPI Warning \_SB.IETM._TRT`, `spi-nor dummy regulator`, `PS/2 AUX port disabled`, `usb: port power management may be unreliable`: normal platform noise.
- `MMIO Stale Data … SMT on`: informational; the mitigation is active (`Clear CPU buffers`).
- `CPA detected W^X violation`: one-time kernel self-check warning at boot.
- `watchdog did not stop!`: logged at power-off only.
- `dbus-broker`: the `org.bluez` (during shutdown), `home1` and `resolve1` activation failures, and the duplicate or misnamed swaync and Thunar service files. homed and resolved are not in use.
- `bluetooth.service: ConfigurationDirectory … mode is different`: `/etc/bluetooth` is mode 555 but the unit wants 755. Optional R3.
- `libvirtd: End of file while reading data`: clients (virsh / virt-manager) disconnecting. `Cannot find 'dmidecode'` only limits host SMBIOS reporting.
- `overlayfs: upper fs does not support file handles`: the rootless-Docker pilot on ext4; expected.
- `grub-editenv: disk does not exist` happens only when run as a non-root user.

## Resolved

- None this session. No previously open items were found to be fixed already.

## Requires manual verification (root or physical access)

**M1. Analog audio codec (C1).**
1. Fully cold-boot the machine: shut down, unplug the charger, hold the power button for 30 s, then boot.
2. Check whether the mask changes: `journalctl -b -k | grep 'codecs found'` (mask 5 = analog and HDMI).
3. Also run this check once on LTS, as part of P1.
4. If both still show mask 4: does the speaker work in Windows on this machine? If not, suspect hardware or BIOS. If yes, collect `alsa-info` and file a bug with SOF (thesofproject/linux).

Do not force a different driver (`snd_intel_dspcfg.dsp_driver=…`) until this step is done.

**M2. NVMe SMART: verified 2026-12-18 14:18, PASSED (moved to Confirmed as C11).**

| Attribute | Value | Assessment |
|---|---|---|
| Overall health | PASSED | OK |
| Critical Warning | 0x00 | OK |
| Media and Data Integrity Errors | 0 | OK |
| Available Spare / threshold | 100 % / 10 % | OK |
| Percentage Used | 10 % | OK; about 90 % of rated endurance remains |
| Temperature; warning/critical time | 31 °C; 0 / 0 min | OK |
| Power-on hours / power cycles | 2,079 h / 3,189 | — |
| Unsafe shutdowns | 73 (2.3 % of cycles) | Low; none in the recent journal |
| Error Information Log Entries | 19, but the log shows "No Errors Logged" | Benign: the counter counts rejected admin commands (e.g. unsupported log-page probes), not media faults. Watch it only if Media Errors become non-zero. |
| Lifetime writes / reads | 43.5 TB / 93.3 TB | Covers Windows and earlier history too, so it can't be attributed. The current boot wrote about 13 GB in 13 h. Swap is going to zram (priority 100); the hibernate swapfile is unused (0 used). |

No self-test has ever been logged. An optional short test is `sudo smartctl -t short /dev/nvme0`; read the result after about 2 min with `sudo smartctl -l selftest /dev/nvme0`.

How it was checked (read-only; the drive is a WDC PC SN530 256 GB, firmware 21106000):
```
sudo smartctl -x /dev/nvme0
```
Pass criteria:
- `SMART overall-health: PASSED`
- `Critical Warning: 0x00`
- `Media and Data Integrity Errors: 0`
- `Percentage Used` < 80 %
- `Available Spare` ≥ `Available Spare Threshold`
- Error log entries that are not growing between two runs a day apart

Run it read-only. Do **not** run a self-test (`-t`) during the LUKS-migration freeze unless you choose to; a short test is safe, but it is your call.

**M3. RAM configuration: verified 2026-12-18; dual-channel 2 × 4 GiB DDR4-3200 (see C12).** Remaining physical check: open the bottom panel to confirm which bank is soldered and which is the removable slot. The original procedure is kept below for reference.
```
sudo pacman -S --needed dmidecode   # also stops the libvirtd warning
sudo dmidecode -t memory | grep -E 'Size|Locator|Type:|Speed|Form Factor|Maximum Capacity|Number Of Devices'
```
- **Two populated devices** (e.g. "ChannelA-DIMM0" soldered and "ChannelB-DIMM0" SO-DIMM): dual-channel; the upgrade path is to replace the SO-DIMM.
- **One populated device and one "No Module Installed" SO-DIMM slot:** single-channel. Adding a matched-speed DDR4 SO-DIMM gives dual-channel, which also helps the Iris Plus iGPU.

Before buying, confirm the maximum supported size against ASUS's spec page for X415JA, with the bottom panel opened.

**M4. Firmware.**
- BIOS X415JAB.312 (2023-05-29). Check ASUS support for a newer release, read-only. **Do not flash.** `fwupd` is not installed; ASUS laptop BIOS updates on this line are normally done through EZ Flash, not LVFS.
- `linux-firmware 20261124-1` and `sof-firmware 2026.09.2-1` are current packages. The rtw88 firmware reports 24.11.0.

**M5. Chromium crash symbols (C6).** To symbolize without deleting anything:
```
DEBUGINFOD_URLS=https://debuginfod.archlinux.org coredumpctl debug 16721 -A '-batch -ex bt'
```
The Playwright headless shell is not an Arch package, so it can't be symbolized this way. If the crash reproduces, run the Playwright job with `DEBUG=pw:browser` and keep its stderr.

**M6. GRUB entries.** `grub.cfg` is mode 600:
```
sudo grep -E "^\s*(menuentry|submenu)" /boot/grub/grub.cfg
```
Expect an "Arch Linux" entry for `vmlinuz-linux`, plus an "Advanced options" submenu that contains a `vmlinuz-linux-lts` entry with the same `root=`, `resume=` and `resume_offset=` arguments.

## P1. Controlled LTS boot verification procedure

This procedure changes no files. You choose the kernel once at the GRUB menu; `GRUB_DEFAULT=0` stays as it is, and the default stays `linux` (`GRUB_TOP_LEVEL=/boot/vmlinuz-linux`).

**Preconditions:**
1. M6 confirms that the LTS menu entry exists.
2. Save open work. **Do not hibernate** while on LTS, and do not resume an image across kernels. Mixing kernels with the swapfile resume image risks filesystem corruption.
3. Note your baseline: `journalctl -b -k | grep -E 'codecs found|c2h'`.

**Steps:**
1. Reboot manually. At the GRUB menu (5 s timeout), choose *Advanced options for Arch Linux → Arch Linux, with Linux linux-lts*.
2. Log in through SDDM to Hyprland as normal.
3. Validate each item:
   - `uname -r` shows `6.18.68-2-lts`
   - `systemctl --failed` and `systemctl --user --failed` show 0 units
   - `journalctl -b -p 3` has no new error classes compared with the list above
   - Wi-Fi associates, and `nmcli dev` shows `wlo1` connected
   - Display, brightness keys and the USB audio device work, and `wpctl status` shows sinks
   - `journalctl -b -k | grep 'codecs found'` (compare with mask 4; this also answers M1)
   - Docker and libvirt start if you use them
4. Record the results below, then reboot. The default entry boots `linux` again with no action needed.

**Rollback:** Nothing was modified, so rollback is just a reboot. If the LTS boot hangs, power-cycle and the default (`linux`) entry boots.

| Check | Result on LTS |
|---|---|
| uname -r | |
| failed units | |
| Wi-Fi | |
| Graphics / Hyprland | |
| Codec mask | |
| New error classes | |

## Optional fixes (not applied; each needs root or your decision)

| ID | Change | Command | Rollback |
|----|--------|---------|----------|
| R1 | Lower firewall log volume | `sudo ufw logging low` | `sudo ufw logging medium` (or the previous level from `sudo ufw status verbose`) |
| R2 | Set the regulatory domain explicitly (silences C5) | Uncomment `WIRELESS_REGDOM="US"` in `/etc/conf.d/wireless-regdom` | Re-comment the line |
| R3 | Match the Bluetooth config dir mode | `sudo chmod 755 /etc/bluetooth` | `sudo chmod 555 /etc/bluetooth` |
| R4 | Stop hyprsunset before Hyprland exits (removes per-shutdown coredumps) | Run `systemctl --user stop 'eye-comfort-*'` from the session's exit path (wlogout / exit keybind) before `hyprctl dispatch exit` | Remove that line |
| R5 | rtw88 power-save workaround, **only if** Wi-Fi drops become user-visible | Create `/etc/modprobe.d/rtw88.conf` with `options rtw88_pci disable_aspm=Y` and `options rtw88_core disable_lps_deep=Y`. It takes effect after reboot and needs no initramfs rebuild, because rtw88 is not in MODULES. | Delete the file and reboot |

## Constraints honoured

- No drivers replaced, no kernel parameters changed, no module options added.
- No BIOS or firmware flashing; no changes to GRUB, initramfs, EFI or partitions (LUKS-migration freeze).
- No reboot performed; both kernels preserved.
- No logs or coredumps deleted. All 31 coredumps remain in `/var/lib/systemd/coredump/`, and the journal is intact back to 2026-11-27.
- Coredump command lines were sanitized (user-data and profile paths, handles and URLs redacted) before being recorded here.
