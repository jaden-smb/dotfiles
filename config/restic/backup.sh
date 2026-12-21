#!/usr/bin/env bash
# Back up $HOME to a restic repository on an external drive found by filesystem label.
# With no argument, run the scheduled backup. "status" works without the drive.
# Other arguments are passed to restic (including "init", for a new drive only).
set -euo pipefail

label="${BACKUP_LABEL:-BACKUP}"
config_dir="$(dirname -- "$(readlink -f -- "$0")")"
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/restic-backup"
state_file="$state_dir/status"
operation="${1:-backup}"
skip_status=75

notify() {
    command -v notify-send >/dev/null && notify-send -a restic "$@" || true
}

show_status() {
    if [[ -e $state_file ]]; then
        cat -- "$state_file"
    else
        printf 'last_run=unknown\nlast_success_utc=unknown\n'
    fi
}

save_status() {
    local temp now
    now=$(date -u +'%Y-%m-%dT%H:%M:%SZ') || return
    temp=$(mktemp -- "$state_dir/.status.XXXXXX") || return
    if printf 'last_run=%s\nlast_run_utc=%s\nlast_stage=%s\nlast_exit_code=%s\nlast_success_utc=%s\n' \
        "$1" "$now" "$stage" "$2" "$last_success" >"$temp" &&
        mv -fT -- "$temp" "$state_file"; then
        return 0
    fi
    rm -f -- "$temp"
    return 1
}

finish_backup() {
    local code=$? result exit_code
    trap - EXIT
    exit_code=$code
    if [[ $stage == drive-missing ]]; then
        result=skipped
    elif ((code == 0)); then
        result=successful
    else
        result=failed
        # Only a missing drive may use the service's skip exit code.
        if ((code == skip_status)); then
            exit_code=1
        fi
    fi

    if ! save_status "$result" "$code"; then
        echo "Backup failed: could not write status to $state_file." >&2
        notify -u critical 'Backup status unavailable' "See: journalctl --user -u restic-backup"
        exit 1
    fi

    case "$result" in
        skipped)
            echo "Backup skipped: drive '$label' is not connected (exit $code)." >&2
            ;;
        successful)
            echo "Backup complete: saved to '$label'."
            notify 'Backup complete' "Saved to '$label'."
            ;;
        failed)
            echo "Backup failed: stage '$stage' exited with status $code." >&2
            notify -u critical 'Backup failed' "See: journalctl --user -u restic-backup"
            ;;
    esac
    exit "$exit_code"
}

if [[ $operation == status ]]; then
    show_status
    exit
fi

if [[ $operation == backup ]]; then
    # Serialize timer and manual backups. The lock is released on exit.
    if ! (umask 077; mkdir -p -- "$state_dir") ||
        ! { exec {lock_fd}>"$state_dir/lock"; } || ! flock "$lock_fd"; then
        echo "Backup failed: cannot lock the status directory '$state_dir'." >&2
        exit 1
    fi
    last_success=$(show_status | sed -n 's/^last_success_utc=//p')
    last_success=${last_success:-unknown}
    stage=locate-drive
    trap finish_backup EXIT
    trap 'exit 143' TERM
    trap 'exit 130' INT
    save_status running -
fi

if ! device=$(readlink -e -- "/dev/disk/by-label/$label"); then
    if [[ $operation == backup ]]; then
        stage=drive-missing
        exit "$skip_status"
    fi
    echo "No drive with filesystem label '$label' is connected." >&2
    exit 1
fi

stage=mount-drive
# Raw findmnt output encodes unsafe characters as hex escapes, including spaces.
mount_target() {
    findmnt --raw --noheadings --first-only --output TARGET --source "$device"
}

if mountpoint=$(mount_target); then
    :
else
    udisksctl mount --no-user-interaction -b "$device" >/dev/null
    mountpoint=$(mount_target)
fi
printf -v mountpoint '%b' "$mountpoint"
if [[ $mountpoint != /* ]]; then
    echo "Cannot determine the mountpoint for '$label'." >&2
    exit 1
fi

require_mount() {
    if ! findmnt --noheadings --source "$device" --mountpoint "$mountpoint" >/dev/null; then
        echo "Drive '$label' is no longer mounted at '$mountpoint'." >&2
        return 1
    fi
}

require_mount
export RESTIC_REPOSITORY="${mountpoint%/}/restic/$(uname -n)"
export RESTIC_PASSWORD_COMMAND="secret-tool lookup service restic repository home-backup"

case "$operation" in
    init)
        if ! secret-tool lookup service restic repository home-backup >/dev/null; then
            echo "Store the repository password first:" >&2
            echo "  secret-tool store --label='restic home backup' service restic repository home-backup" >&2
            exit 1
        fi
        require_mount
        mkdir -p -- "$(dirname -- "$RESTIC_REPOSITORY")"
        exec restic init
        ;;
    backup) ;;
    *) exec restic "$@" ;;
esac

stage=repository
if [[ ! -f $RESTIC_REPOSITORY/config ]]; then
    echo "No restic repository at '$RESTIC_REPOSITORY'. Check the drive and hostname." >&2
    exit 1
fi

stage=backup
restic backup "$HOME" \
    --one-file-system \
    --exclude-caches \
    --exclude-file "$config_dir/excludes.txt" \
    --exclude "$state_dir" \
    --tag scheduled

stage=record-success
last_success=$(date -u +'%Y-%m-%dT%H:%M:%SZ')
save_status running -

stage=retention
require_mount
restic forget --tag scheduled --prune \
    --keep-daily 7 --keep-weekly 4 --keep-monthly 12

# Once a week, verify the repository structure and re-read a sample of the data.
stage=check-schedule
weekday=$(date +%u)
if [[ $weekday == 7 ]]; then
    stage=check
    require_mount
    restic check --read-data-subset=5%
fi

stage=complete
