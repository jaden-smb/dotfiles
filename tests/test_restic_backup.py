"""Exercise the backup wrapper without accessing the external disk or keyring."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "config/restic/backup.sh"


class ResticBackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="restic-backup-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / "home"
        self.mount = self.root / "backup disk"
        self.bin = self.root / "bin"
        for directory in (self.home, self.mount, self.bin):
            directory.mkdir()
        self.repo = self.mount / "restic" / os.uname().nodename
        self.log = self.root / "restic.log"
        self.env = {
            "PATH": f"{self.bin}:{os.defpath}",
            "HOME": str(self.home),
            "TEST_MOUNT": str(self.mount),
            "TEST_LOG": str(self.log),
            "TEST_DATE": "2026-12-18T01:02:03Z",
            "REAL_RESTIC": shutil.which("restic") or "",
        }
        self.stub("readlink", """
case ${!#} in
    /dev/disk/by-label/BACKUP)
        [[ ${DRIVE_MISSING:-0} == 0 ]] && echo /dev/test-backup
        ;;
    *) exec /usr/bin/readlink "$@" ;;
esac
""")
        self.stub("findmnt", """
[[ ${UNMOUNTED:-0} == 0 ]] || exit 1
if [[ $1 == --raw ]]; then
    printf '%s\\n' "${TEST_MOUNT// /\\\\x20}"
else
    [[ ${!#} == "$TEST_MOUNT" ]]
fi
""")
        self.stub("udisksctl", 'exit 1\n')
        self.stub("notify-send", 'exit 0\n')
        self.stub("date", """
case "$*" in
    +%u) echo "${TEST_DAY:-5}" ;;
    *) echo "$TEST_DATE" ;;
esac
""")
        self.stub("secret-tool", 'echo fixture-password\n')
        self.stub("restic", """
echo "$1" >>"$TEST_LOG"
case "$1" in
    forget)
        [[ "$*" == "forget --tag scheduled --prune --keep-daily 7 --keep-weekly 4 --keep-monthly 12" ]] || exit 99
        exit "${RETENTION_RC:-0}"
        ;;
    backup) [[ ${BACKUP_RC:-0} == 0 ]] || exit "$BACKUP_RC" ;;
    check) [[ ${CHECK_RC:-0} == 0 ]] || exit "$CHECK_RC" ;;
esac
if [[ ${USE_REAL_RESTIC:-0} == 1 ]]; then
    exec "$REAL_RESTIC" "$@"
fi
""")

    def stub(self, name, body):
        file = self.bin / name
        file.write_text("#!/usr/bin/env bash\n" + body)
        file.chmod(0o755)

    def run_backup(self, *args, status=0, **env):
        result = subprocess.run(
            [SCRIPT, *args], env=self.env | env, cwd=self.root,
            capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result

    def state(self):
        return dict(line.split("=", 1) for line in self.run_backup("status").stdout.splitlines())

    def mock_repository(self):
        self.repo.mkdir(parents=True)
        (self.repo / "config").touch()

    def test_missing_drive_is_skipped_and_never_invokes_restic(self):
        self.assertEqual(self.state()["last_success_utc"], "unknown")
        run = self.run_backup(status=75, DRIVE_MISSING="1")
        self.assertIn("Backup skipped", run.stderr)
        self.assertEqual(self.state()["last_run"], "skipped")
        self.assertEqual(self.state()["last_success_utc"], "unknown")
        self.run_backup("snapshots", status=1, DRIVE_MISSING="1")
        self.assertFalse(self.log.exists())

    def test_mount_and_repository_failures(self):
        self.run_backup(status=1, UNMOUNTED="1")
        self.assertEqual(self.state()["last_stage"], "mount-drive")
        self.run_backup(status=1)
        self.assertEqual(self.state()["last_stage"], "repository")
        self.assertFalse(self.log.exists())

    def test_skips_and_incomplete_snapshots_preserve_success(self):
        self.mock_repository()
        self.run_backup()
        previous = self.state()["last_success_utc"]
        self.assertEqual(previous, self.env["TEST_DATE"])
        self.assertEqual(self.state()["last_run"], "successful")
        self.run_backup(status=75, DRIVE_MISSING="1", TEST_DATE="2026-12-19T01:02:03Z")
        self.assertEqual(self.state()["last_success_utc"], previous)
        self.run_backup(status=3, BACKUP_RC="3", TEST_DATE="2026-12-20T01:02:03Z")
        self.assertEqual(self.state()["last_run"], "failed")
        self.assertEqual(self.state()["last_stage"], "backup")
        self.assertEqual(self.state()["last_success_utc"], previous)
        self.assertEqual(self.log.read_text().splitlines(), ["backup", "forget", "backup"])

    def test_maintenance_failure_preserves_new_snapshot_time(self):
        self.mock_repository()
        self.run_backup(status=1, RETENTION_RC="75")
        self.assertEqual(self.state()["last_run"], "failed")
        self.assertEqual(self.state()["last_stage"], "retention")
        self.assertEqual(self.state()["last_exit_code"], "75")
        self.assertEqual(self.state()["last_success_utc"], self.env["TEST_DATE"])
        new_date = "2026-12-20T01:02:03Z"
        self.run_backup(status=2, CHECK_RC="2", TEST_DAY="7", TEST_DATE=new_date)
        self.assertEqual(self.state()["last_stage"], "check")
        self.assertEqual(self.state()["last_success_utc"], new_date)

    @unittest.skipUnless(shutil.which("restic"), "restic is unavailable")
    def test_real_snapshot_integrity_and_restore(self):
        self.env["USE_REAL_RESTIC"] = "1"
        documents = self.home / "Documents"
        documents.mkdir()
        sample = documents / "sample.txt"
        sample.write_text("Non-sensitive restic test fixture.\n")
        sample.chmod(0o640)
        (documents / "relative-link").symlink_to(sample.name)
        (documents / "dangling-link").symlink_to("missing.txt")
        included = ("Android/project.txt", ".local/share/JetBrains/settings.txt",
                    "yay/notes.txt", ".config/app/settings", "dotfiles/README.md")
        excluded = ("Android/Sdk/tool", ".local/share/JetBrains/Toolbox/apps/bin",
                    ".cache/app/file", ".config/app/Cache/file", "project/node_modules/lib")
        for relative in included + excluded:
            path = self.home / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n")
        self.run_backup("init")
        self.run_backup()
        snapshots = json.loads(self.run_backup("snapshots", "--json").stdout)
        self.assertEqual(len(snapshots), 1)
        self.assertEqual(snapshots[0]["tags"], ["scheduled"])
        self.run_backup("check", "--read-data")
        target = self.root / "restore"
        selector = f"{snapshots[0]['id']}:{self.home}"
        self.run_backup("restore", selector, "--target", str(target), "--verify")
        restored_home = target
        restored = restored_home / sample.relative_to(self.home)
        self.assertEqual(hashlib.sha256(sample.read_bytes()).digest(),
                         hashlib.sha256(restored.read_bytes()).digest())
        self.assertEqual(stat.S_IMODE(sample.stat().st_mode), stat.S_IMODE(restored.stat().st_mode))
        for name in ("relative-link", "dangling-link"):
            link = restored.parent / name
            self.assertTrue(link.is_symlink())
            self.assertEqual(os.readlink(link), os.readlink(documents / name))
        self.assertEqual((restored.parent / "relative-link").read_bytes(), sample.read_bytes())
        self.assertFalse((restored.parent / "dangling-link").exists())
        for relative in included:
            self.assertTrue((restored_home / relative).is_file(), relative)
        for relative in excluded:
            self.assertFalse((restored_home / relative).exists(), relative)
        self.assertFalse((restored_home / ".local/state/restic-backup").exists())
        selected = self.root / "selected"
        self.run_backup("restore", selector, "--target", str(selected), "--verify",
                        "--include", "/Documents/sample.txt", "--include", "/Documents/relative-link")
        self.assertEqual((selected / "Documents/sample.txt").read_bytes(), sample.read_bytes())
        self.assertEqual(os.readlink(selected / "Documents/relative-link"), sample.name)
        self.assertFalse(os.path.lexists(selected / "Documents/dangling-link"))


if __name__ == "__main__":
    unittest.main()
