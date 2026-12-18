#!/usr/bin/env bash
# Back up $HOME to a restic repository on an external drive found by filesystem label.
#   backup.sh            run a backup (what the timer does)
#   backup.sh init       create the repository on the drive (once)
#   backup.sh <cmd> ...  run any restic command against the repository, e.g. `snapshots`
# The repository password is read from the desktop keyring (see README, "Backups").
set -euo pipefail

label="${BACKUP_LABEL:-BACKUP}"
config_dir="$(dirname -- "$(readlink -f -- "$0")")"
device="/dev/disk/by-label/$label"

notify() {
    command -v notify-send >/dev/null && notify-send -a restic "$@" || true
}

if [[ ! -e $device ]]; then
    if [[ ${1:-backup} != backup ]]; then
        echo "No drive with the label '$label' is connected. Plug it in (and label it '$label') first." >&2
        exit 1
    fi
    # Not an error for scheduled runs: the drive is only plugged in from time to time.
    echo "Backup drive '$label' is not connected; skipping."
    exit 0
fi

mountpoint=$(findmnt -rn -o TARGET --source "$device" | head -n1 || true)
if [[ -z $mountpoint ]]; then
    udisksctl mount --no-user-interaction -b "$device" >/dev/null
    mountpoint=$(findmnt -rn -o TARGET --source "$device" | head -n1)
fi

export RESTIC_REPOSITORY="$mountpoint/restic/$(uname -n)"
export RESTIC_PASSWORD_COMMAND="secret-tool lookup service restic repository home-backup"

case "${1:-backup}" in
    init)
        if [[ -z $(secret-tool lookup service restic repository home-backup) ]]; then
            echo "Store the repository password first:" >&2
            echo "  secret-tool store --label='restic home backup' service restic repository home-backup" >&2
            exit 1
        fi
        mkdir -p -- "$(dirname -- "$RESTIC_REPOSITORY")"
        exec restic init
        ;;
    backup) ;;
    *) exec restic "$@" ;;
esac

if [[ ! -f $RESTIC_REPOSITORY/config ]]; then
    notify -u critical 'Backup failed' "No restic repository on '$label'. Run: backup.sh init"
    exit 1
fi

trap 'notify -u critical "Backup failed" "See: journalctl --user -u restic-backup"' ERR

restic backup "$HOME" \
    --one-file-system \
    --exclude-caches \
    --exclude-file "$config_dir/excludes.txt" \
    --tag scheduled

restic forget --tag scheduled --prune \
    --keep-daily 7 --keep-weekly 4 --keep-monthly 12

# Once a week, verify the repository structure and re-read a sample of the data.
if [[ $(date +%u) == 7 ]]; then
    restic check --read-data-subset=5%
fi

# doctor.sh looks for this line in the journal to report the age of the last backup.
echo "Backup complete: saved to '$label'."
notify 'Backup complete' "Saved to '$label'."
