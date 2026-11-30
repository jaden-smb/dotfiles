"""Isolated tests for the optional ASUS audio installer and route checks."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

BUNDLE = Path(__file__).resolve().parents[1] / "hardware/asus-x415jab-audio"


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, BUNDLE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup = load_module("asus_audio_setup", "setup.py")
with patch.dict("sys.modules", setup=setup):
    hdmi = load_module("asus_hdmi_audio", "hdmi-audio.py")


class AsusAudioTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = self.root / "config path"
        self.data = self.root / "data 100%" / "dotfiles" / setup.NAME
        self.stock = self.root / "package/ucm2"
        self.intel = self.stock / setup.INTEL_UCM
        self.intel.mkdir(parents=True)
        (self.intel / "HiFi.conf").write_text(
            'Include.hdmi.File "/Intel/sof-hda-dsp/Hdmi.conf"\nCapturePCM "hw:${CardId},6"\n'
        )
        (self.intel / "sof-hda-dsp.conf").write_text('SectionUseCase."HiFi" {}\n')
        alias = self.stock / "conf.d/sof-hda-dsp"
        alias.mkdir(parents=True)
        (alias / "sof-hda-dsp.conf").symlink_to("../../Intel/sof-hda-dsp/sof-hda-dsp.conf")
        (self.stock / "USB-Audio").mkdir()
        (self.stock / "ucm.conf").write_text("Syntax 4\n")
        self.set_mapping((3, 4, 5))
        self.targets = setup.configuration_targets(self.config)
        make_plan = setup.make_plan
        self.enterContext(patch.object(setup, "make_plan", side_effect=lambda data: make_plan(data, self.stock)))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def set_mapping(self, mapping):
        (self.intel / "Hdmi.conf").write_text(
            "".join(f"Number {port}\nDevice {pcm}\n" for port, pcm in enumerate(mapping, 1))
        )

    def legacy(self):
        for target, relative in self.targets.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            value = (setup.environment_file(Path.home() / ".local/share/hdmi-audio-fix/ucm2")
                     if relative == setup.UNIT else (BUNDLE / relative).read_text())
            target.write_text(value)
            target.chmod(0o640)
        return {target: (target.read_bytes(), target.stat()) for target in self.targets}

    def test_dry_run_never_writes(self):
        setup.install(self.config, self.data, True)
        self.assertFalse(self.config.exists())
        self.assertFalse(self.data.parent.exists())
        setup.rollback(self.config, self.data, True)

    def test_migration_repeat_install_and_restore_preserve_originals(self):
        originals = self.legacy()
        setup.install(self.config, self.data, False)
        record = (self.data / setup.MANIFEST).read_bytes()
        setup.verify(self.config, self.data, False)
        for target in self.targets:
            self.assertTrue(target.is_symlink())
            self.assertEqual(len(list(target.parent.glob(target.name + ".before-dotfiles-*"))), 1)
            info = originals[target][1]
            actual = target.stat()
            self.assertEqual((actual.st_uid, actual.st_gid, actual.st_mode),
                             (info.st_uid, info.st_gid, info.st_mode))
        setup.install(self.config, self.data, False)
        self.assertEqual((self.data / setup.MANIFEST).read_bytes(), record)
        setup.rollback(self.config, self.data, True)
        self.assertTrue(self.data.exists())
        setup.rollback(self.config, self.data, False)
        setup.rollback(self.config, self.data, False)
        self.assertFalse(self.data.exists())
        for target, (contents, info) in originals.items():
            self.assertFalse(target.is_symlink())
            self.assertEqual(target.read_bytes(), contents)
            actual = target.stat()
            self.assertEqual((actual.st_ino, actual.st_uid, actual.st_gid, actual.st_mode),
                             (info.st_ino, info.st_uid, info.st_gid, info.st_mode))

    def test_conflicts_leave_existing_files_intact(self):
        target = next(iter(self.targets))
        target.parent.mkdir(parents=True)
        target.write_text("local configuration")
        with self.assertRaisesRegex(setup.SetupError, "Unrecognized configuration"):
            setup.install(self.config, self.data, False)
        self.assertEqual(target.read_text(), "local configuration")
        self.assertFalse(self.data.exists())

    def test_install_failure_rolls_back_partial_links(self):
        originals = self.legacy()
        last = list(self.targets)[-1]
        link = Path.symlink_to

        def failing_link(path, *args, **kwargs):
            if path == last:
                raise OSError("simulated failure")
            return link(path, *args, **kwargs)

        with patch.object(Path, "symlink_to", failing_link), self.assertRaises(OSError):
            setup.install(self.config, self.data, False)
        self.assertFalse(self.data.exists())
        for target, (contents, info) in originals.items():
            self.assertEqual(target.read_bytes(), contents)
            self.assertEqual(target.stat().st_ino, info.st_ino)

    def test_vendor_fix_refreshes_the_overlay(self):
        setup.install(self.config, self.data, False)
        local_hdmi = self.data / "ucm2" / setup.INTEL_UCM / "Hdmi.conf"
        self.assertEqual(local_hdmi.resolve(), BUNDLE / "ucm2" / setup.INTEL_UCM / "Hdmi.conf")
        self.assertEqual((local_hdmi.parent / "Hdmi-stock.conf").resolve(), self.intel / "Hdmi.conf")
        self.set_mapping((1, 2, 3))
        with self.assertRaisesRegex(setup.SetupError, "layout or checkout changed"):
            setup.verify(self.config, self.data, False)
        setup.install(self.config, self.data, False)
        setup.verify(self.config, self.data, False)
        self.assertEqual(local_hdmi.resolve(), self.intel / "Hdmi.conf")
        self.assertFalse((local_hdmi.parent / "ASUS-X415JAB-HDMI.conf").exists())
        self.set_mapping((5, 6, 7))
        with self.assertRaisesRegex(setup.SetupError, "HDMI mapping changed"):
            setup.install(self.config, self.data, False)

    def test_rollback_and_refresh_protect_local_changes(self):
        setup.install(self.config, self.data, False)
        target = next(iter(self.targets))
        target.unlink()
        target.write_text("new local configuration")
        with self.assertRaisesRegex(setup.SetupError, "Local configuration changed"):
            setup.rollback(self.config, self.data, False)
        self.assertEqual(target.read_text(), "new local configuration")
        self.assertTrue(self.data.exists())

    def test_hardware_validation_uses_identity_and_pcm_layout(self):
        sysfs = self.root / "sys"
        procfs = self.root / "proc"
        values = {
            "class/dmi/id/sys_vendor": "ASUSTeK COMPUTER INC.",
            "class/dmi/id/product_name": "VivoBook_ASUSLaptop X415JAB_X415JA",
            "bus/pci/devices/0000:00:1f.3/vendor": "0x8086",
            "bus/pci/devices/0000:00:1f.3/device": "0x34c8",
            "bus/pci/devices/0000:00:1f.3/subsystem_vendor": "0x1043",
            "bus/pci/devices/0000:00:1f.3/subsystem_device": "0x14e2",
        }
        for relative, value in values.items():
            path = sysfs / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value + "\n")
        (procfs / "asound").mkdir(parents=True)
        (procfs / "asound/cards").write_text(" 4 [sofhdadsp      ]: sof-hda-dsp - sof-hda-dsp\n"
                                            f"                     {setup.CARD_LONG_NAME}\n")
        pcm = procfs / "asound/pcm"
        outputs = "".join(f"04-0{i}: HDMI{i} (*) : HDMI {i} : playback 1\n" for i in range(1, 4))
        pcm.write_text(outputs + "04-06: DMIC (*) :  : capture 1\n")
        setup.check_hardware(sysfs, procfs)
        pcm.write_text(outputs + "04-07: DMIC16kHz (*) : : capture 1\n")
        with self.assertRaisesRegex(setup.SetupError, "device 6"):
            setup.check_hardware(sysfs, procfs)
        (sysfs / "class/dmi/id/product_name").write_text("Another computer\n")
        with self.assertRaisesRegex(setup.SetupError, "Unsupported hardware"):
            setup.check_hardware(sysfs, procfs)

    def test_unsupported_hardware_stops_cli_before_writing(self):
        with (patch.dict(os.environ, XDG_CONFIG_HOME=str(self.config), XDG_DATA_HOME=str(self.root / "data"),
                         XDG_STATE_HOME=str(self.root / "state")),
              patch.object(setup.os, "geteuid", return_value=1000),
              patch.object(setup, "check_hardware", side_effect=setup.SetupError("Unsupported hardware")),
              contextlib.redirect_stderr(io.StringIO())):
            self.assertEqual(setup.main(["install"]), 1)
        self.assertFalse((self.root / "state").exists())
        self.assertFalse(self.config.exists())

    def test_hdmi_status_checks_profiles_and_pcm(self):
        mic = [{"name": "alsa_input.test.HiFi__Mic1__source"}]
        analog = {"name": hdmi.SPEAKERS}
        sink = {"name": hdmi.HDMI_PREFIX + "1__sink",
                "active_port": "[Out] HDMI1",
                "ports": {"[Out] HDMI1": {"availability": "available"}},
                "properties": {"api.alsa.path": "hw:sofhdadsp,1", "priority.session": "1400"}}
        port = {"name": "[Out] HDMI1", "availability": "available"}
        self.assertEqual(hdmi.verify(("HiFi", [port], mic, [analog, sink], sink["name"])), [sink["name"]])
        self.assertEqual(hdmi.verify(("MicOnly", [], mic, [analog], hdmi.SPEAKERS)), [])
        sink["properties"]["api.alsa.path"] = "hw:sofhdadsp,3"
        with self.assertRaisesRegex(setup.SetupError, "expected HDMI PCM"):
            hdmi.verify(("HiFi", [port], mic, [analog, sink], sink["name"]))


if __name__ == "__main__":
    unittest.main()
