#!/usr/bin/env python3
"""Install or remove the ASUS VivoBook X415JAB user audio configuration."""
import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid

BUNDLE = Path(__file__).resolve().parent
NAME = "asus-x415jab-audio"
CARD_LONG_NAME = "ASUSTeKCOMPUTERINC.-VivoBook_ASUSLaptopX415JAB_X415JA-1.0-X415JAB"
STOCK_UCM = Path("/usr/share/alsa/ucm2")
INTEL_UCM = Path("Intel/sof-hda-dsp")
CARD_ALIAS = Path("conf.d/sof-hda-dsp") / f"{CARD_LONG_NAME}.conf"
MANIFEST = "install-manifest.json"
MANIFEST_VERSION = 1
POLICIES = ("90-hdmi-audio.conf", "91-asus-x415jab-mic.conf")
UNIT = Path("systemd/user/wireplumber.service.d/90-hdmi-audio.conf")


class SetupError(RuntimeError):
    pass


def xdg(name, default):
    value = Path(os.environ.get(name) or (Path.home() / default))
    if not value.is_absolute():
        raise SetupError(f"{name} must be an absolute path")
    return value.resolve()


def check_hardware(sysfs=Path("/sys"), procfs=Path("/proc")):
    expected = {
        "class/dmi/id/sys_vendor": "ASUSTeK COMPUTER INC.",
        "class/dmi/id/product_name": "VivoBook_ASUSLaptop X415JAB_X415JA",
        "bus/pci/devices/0000:00:1f.3/vendor": "0x8086",
        "bus/pci/devices/0000:00:1f.3/device": "0x34c8",
        "bus/pci/devices/0000:00:1f.3/subsystem_vendor": "0x1043",
        "bus/pci/devices/0000:00:1f.3/subsystem_device": "0x14e2",
    }
    try:
        for key, value in expected.items():
            actual = (sysfs / key).read_text().strip()
            if actual != value:
                raise SetupError(f"Unsupported hardware at {key}: expected {value}, found {actual}")
        cards = (procfs / "asound/cards").read_text()
        pcm = (procfs / "asound/pcm").read_text()
    except OSError as error:
        raise SetupError(f"Cannot identify the supported hardware: {error}") from error
    card = re.search(r"^\s*(\d+)\s+\[sofhdadsp\s*\]:[^\n]+\n\s+"
                     + re.escape(CARD_LONG_NAME) + r"\s*$", cards, re.MULTILINE)
    if card is None:
        raise SetupError("The expected Intel SOF ALSA card is missing")
    card_index = int(card[1])
    for device, label, direction in ((1, "HDMI1", "playback"), (2, "HDMI2", "playback"),
                                      (3, "HDMI3", "playback"), (6, "DMIC", "capture")):
        if not re.search(rf"^0*{card_index}-0*{device}:\s*{label}(?:\s|:).*\b{direction}\s+[1-9]",
                         pcm, re.MULTILINE):
            raise SetupError(f"Unexpected ALSA PCM layout. Expected {label} {direction} on device {device}")


def check_dependencies():
    missing = [name for name in ("pactl", "pw-dump", "pw-cli", "wpctl", "systemctl")
               if not shutil.which(name)]
    if missing:
        raise SetupError(f"Install the audio dependencies listed in the README. Missing: {', '.join(missing)}")


def environment_file(path):
    assignment = json.dumps(f"ALSA_CONFIG_UCM2={path}", ensure_ascii=False).replace("%", "%%")
    return f"[Service]\nEnvironment={assignment}\n"


def make_plan(data, stock=STOCK_UCM):
    """Describe the user bundle as links and one generated systemd fragment."""
    stock_hdmi = stock / INTEL_UCM / "Hdmi.conf"
    try:
        hdmi = re.findall(r"\bNumber\s+(\d+)\s+Device\s+(\d+)", stock_hdmi.read_text())
        hifi = (stock / INTEL_UCM / "HiFi.conf").read_text()
        master = (stock / INTEL_UCM / "sof-hda-dsp.conf").read_text()
    except OSError as error:
        raise SetupError(f"Install the Arch alsa-ucm-conf package: {error}") from error
    old_map = [("1", "3"), ("2", "4"), ("3", "5")]
    current_map = [("1", "1"), ("2", "2"), ("3", "3")]
    if hdmi not in (old_map, current_map):
        raise SetupError("Packaged SOF HDMI mapping changed. Review the vendor UCM and kernel PCM layout")
    if ('Include.hdmi.File "/Intel/sof-hda-dsp/Hdmi.conf"' not in hifi
            or 'CapturePCM "hw:${CardId},6"' not in hifi
            or 'SectionUseCase."HiFi"' not in master or "MicOnly" in master):
        raise SetupError("Packaged SOF UCM structure changed. Review the ASUS override before continuing")

    patches = {
        INTEL_UCM / name: ("link", str(BUNDLE / "ucm2" / INTEL_UCM / name))
        for name in ("ASUS-X415JAB.conf", "ASUS-X415JAB-MicOnly.conf")
    }
    if hdmi == old_map:
        for name in ("Hdmi.conf", "ASUS-X415JAB-HDMI.conf"):
            patches[INTEL_UCM / name] = ("link", str(BUNDLE / "ucm2" / INTEL_UCM / name))
        patches[INTEL_UCM / "Hdmi-stock.conf"] = ("link", str(stock_hdmi))
    patches[CARD_ALIAS] = ("link", "../../Intel/sof-hda-dsp/ASUS-X415JAB.conf")

    # Only expand the ancestor directories of a patch. Every package file or
    # unaffected subtree remains a link to the installed package.
    parents = {parent for path in patches for parent in path.parents}
    plan = {}

    def mirror(relative):
        for child in sorted((stock / relative).iterdir()):
            key = relative / child.name
            if key in parents:
                mirror(key)
            elif key not in patches:
                target = os.readlink(child) if child.is_symlink() else str(child)
                plan[str(Path("ucm2") / key)] = ("link", target)

    mirror(Path("."))
    for path, entry in patches.items():
        plan[str(Path("ucm2") / path)] = entry
    for name in POLICIES:
        plan[f"wireplumber/{name}"] = ("file", (BUNDLE / "wireplumber" / name).read_text())
    for script in ("setup.py", "hdmi-audio.py", "fix-vesktop-mic.py"):
        plan[script] = ("link", str(BUNDLE / script))
    plan[str(UNIT)] = ("file", environment_file(data / "ucm2"))
    return plan


def configuration_targets(config):
    return {config / "wireplumber/wireplumber.conf.d" / name: Path("wireplumber") / name
            for name in POLICIES} | {config / UNIT: UNIT}


def exists(path):
    return path.exists() or path.is_symlink()


def check_target_parents(config, targets):
    for target in targets:
        for parent in target.relative_to(config).parents:
            path = config / parent
            if path.is_symlink() or (exists(path) and not path.is_dir()):
                raise SetupError(f"Expected a real configuration directory at {path}")


def backup_name(path, token):
    return path.with_name(f"{path.name}.before-dotfiles-{token}")


def is_legacy(target, relative):
    if not target.is_file() or target.is_symlink():
        return False
    if relative == UNIT:
        roots = {xdg("XDG_DATA_HOME", ".local/share"), Path.home() / ".local/share"}
        return any(target.read_text() == environment_file(root / "hdmi-audio-fix/ucm2") for root in roots)
    return target.read_bytes() == (BUNDLE / relative).read_bytes()


def file_modes(targets):
    modes = {}
    for target, relative in targets.items():
        if target.exists():
            info = target.stat()
            if info.st_uid != os.geteuid():
                raise SetupError(f"Cannot preserve the owner of {target} as this user")
            modes[str(relative)] = (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode))
        else:
            modes[str(relative)] = (os.geteuid(), os.getegid(), 0o644)
    return modes


def fingerprint(plan, modes):
    entries = {str(parent): ["dir", ""] for name in plan for parent in Path(name).parents if parent != Path(".")}
    entries.update({name: [kind, value] if kind == "link"
                    else [kind, hashlib.sha256(value.encode()).hexdigest(), *modes[name]]
                    for name, (kind, value) in plan.items()})
    return entries


def installed_layout(data):
    result = {}
    for base, directories, files in os.walk(data, followlinks=False):
        for name in directories + files:
            path = Path(base) / name
            relative = str(path.relative_to(data))
            if path.is_symlink():
                result[relative] = ["link", os.readlink(path)]
            elif path.is_dir():
                result[relative] = ["dir", ""]
            elif relative != MANIFEST and path.is_file():
                info = path.stat()
                result[relative] = ["file", hashlib.sha256(path.read_bytes()).hexdigest(),
                                    info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)]
            elif relative != MANIFEST:
                raise SetupError(f"Unexpected file type in the audio bundle at {path}")
    return result


def load_install(config, data, targets):
    if data.parent.is_symlink() or (exists(data.parent) and not data.parent.is_dir()):
        raise SetupError(f"Expected a real data directory at {data.parent}")
    if not exists(data):
        return None
    path = data / MANIFEST
    if data.is_symlink() or not data.is_dir() or path.is_symlink() or not path.is_file():
        raise SetupError(f"Unmanaged path at {data}. Move it aside before installing")
    content = json.loads(path.read_text())
    relatives = {str(relative) for relative in targets.values()}
    if (not isinstance(content, dict) or content.get("version") != MANIFEST_VERSION
            or content.get("config") != str(config) or not isinstance(content.get("token"), str)
            or not re.fullmatch(r"[0-9a-f]{12}", content["token"])
            or not isinstance(content.get("backups"), list)
            or not all(isinstance(item, str) and item in relatives for item in content["backups"])
            or not isinstance(content.get("layout"), dict)):
        raise SetupError(f"Invalid installation record for this XDG configuration at {path}")
    return content


def check_installed_links(data, targets, record):
    for target, relative in targets.items():
        if not target.is_symlink() or os.readlink(target) != str(data / relative):
            raise SetupError(f"Local configuration changed at {target}. Review it before proceeding")
        if str(relative) in record["backups"] and not exists(backup_name(target, record["token"])):
            raise SetupError(f"Backup for {target} is missing")


def write_bundle(where, plan, modes, record):
    where.mkdir()
    for name, (kind, value) in plan.items():
        path = where / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if kind == "link":
            path.symlink_to(value)
        else:
            path.write_text(value)
            _, group, mode = modes[name]
            if path.stat().st_gid != group:
                os.chown(path, -1, group)
            path.chmod(mode)
    manifest = where / MANIFEST
    manifest.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    manifest.chmod(0o600)


@contextmanager
def install_lock(state):
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (state / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise SetupError("Another ASUS audio installation operation is running") from error
        yield


def install(config, data, dry_run):
    targets = configuration_targets(config)
    check_target_parents(config, targets)
    plan = make_plan(data)
    record = load_install(config, data, targets)
    if record:
        check_installed_links(data, targets, record)
        if installed_layout(data) != record["layout"]:
            raise SetupError(f"Local changes in {data}. Review them before refreshing the bundle")
    else:
        for target, relative in targets.items():
            if exists(target) and not is_legacy(target, relative):
                raise SetupError(f"Unrecognized configuration at {target}. Move it aside before installing")
    modes = file_modes(targets)
    layout = fingerprint(plan, modes)
    if record:
        if record["layout"] == layout:
            print(f"Already installed at {data}")
            return
        print(f"Refresh the audio bundle at {data}")
    else:
        record = {
            "version": MANIFEST_VERSION,
            "config": str(config),
            "token": uuid.uuid4().hex[:12],
            "backups": [str(relative) for target, relative in targets.items() if exists(target)],
        }
        print(f"Create the ALSA overlay at {data}")
        for target, relative in targets.items():
            if str(relative) in record["backups"]:
                print(f"Back up {target} to {backup_name(target, record['token'])}")
            print(f"Link {target} to {data / relative}")
    if dry_run:
        return

    updating = exists(data)
    record["layout"] = layout
    data.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{NAME}-", dir=data.parent) as staging, ExitStack() as undo:
        new = Path(staging) / "new"
        write_bundle(new, plan, modes, record)
        if updating:
            old = data.rename(Path(staging) / "old")
            undo.callback(old.rename, data)
        new.rename(data)
        undo.callback(data.rename, new)
        if not updating:
            for target, relative in targets.items():
                target.parent.mkdir(parents=True, exist_ok=True)
                if str(relative) in record["backups"]:
                    backup = backup_name(target, record["token"])
                    if exists(backup) or not is_legacy(target, relative):
                        raise SetupError(f"Configuration or backup changed while installing {target}")
                    target.rename(backup)
                    undo.callback(backup.rename, target)
                target.symlink_to(data / relative)
                undo.callback(target.unlink)
        undo.pop_all()
    print("Load the configuration from the desktop when calls are finished:")
    print("  systemctl --user daemon-reload")
    print("  systemctl --user restart wireplumber.service")


def verify(config, data, live):
    targets = configuration_targets(config)
    check_target_parents(config, targets)
    record = load_install(config, data, targets)
    if record is None:
        raise SetupError("The ASUS audio bundle is not installed")
    check_installed_links(data, targets, record)
    current = installed_layout(data)
    if current != record["layout"]:
        raise SetupError(f"The installed bundle at {data} has local changes")
    if current != fingerprint(make_plan(data), file_modes(targets)):
        raise SetupError("The ALSA package layout or checkout changed. Run install to refresh the bundle")
    for path, entry in current.items():
        if entry[0] == "link" and not (data / path).exists():
            raise SetupError(f"Broken installed link at {data / path}")
    if tool := shutil.which("spa-json-dump"):
        for policy in POLICIES:
            subprocess.run([tool, str(data / "wireplumber" / policy)],
                           stdout=subprocess.DEVNULL, check=True, timeout=10)
    print("Verified hardware, PCM layout, installed links, and user configuration.", flush=True)
    if live:
        subprocess.run([sys.executable, "-B", str(BUNDLE / "hdmi-audio.py"), "verify"],
                       check=True, timeout=35)


def rollback(config, data, dry_run):
    targets = configuration_targets(config)
    check_target_parents(config, targets)
    record = load_install(config, data, targets)
    if record is None:
        print("The ASUS audio bundle is already uninstalled")
        return
    check_installed_links(data, targets, record)
    archive = data.with_name(f".{NAME}-removed-{uuid.uuid4().hex[:12]}")
    for target, relative in targets.items():
        print(f"Remove the managed link at {target}")
        if str(relative) in record["backups"]:
            print(f"Restore {backup_name(target, record['token'])} to {target}")
    print(f"Archive the generated bundle at {archive}")
    if dry_run:
        return

    with ExitStack() as undo:
        for target, relative in targets.items():
            target.unlink()
            undo.callback(target.symlink_to, data / relative)
            if str(relative) in record["backups"]:
                backup = backup_name(target, record["token"])
                backup.rename(target)
                undo.callback(target.rename, backup)
        data.rename(archive)
        undo.callback(archive.rename, data)
        undo.pop_all()
    print("Reload the user systemd configuration and restart WirePlumber when calls are finished.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for operation in ("install", "rollback"):
        commands.add_parser(operation).add_argument("--dry-run", action="store_true")
    commands.add_parser("verify").add_argument("--live", action="store_true")
    args = parser.parse_args(argv)

    try:
        if os.geteuid() == 0:
            raise SetupError("Run this user configuration tool without sudo")
        config = xdg("XDG_CONFIG_HOME", ".config")
        data = xdg("XDG_DATA_HOME", ".local/share") / "dotfiles" / NAME
        state = xdg("XDG_STATE_HOME", ".local/state") / "dotfiles" / NAME
        if args.operation != "rollback":
            check_hardware()
            check_dependencies()
        if args.operation == "verify":
            verify(config, data, args.live)
        else:
            action = install if args.operation == "install" else rollback
            if args.dry_run:
                action(config, data, True)
            else:
                with install_lock(state):
                    action(config, data, False)
    except (SetupError, OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"ASUS audio setup: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("ASUS audio setup interrupted.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
