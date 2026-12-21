#!/usr/bin/env bash
# Clipboard history (cliphist) and its watchers.
#   clipboard.sh         choose and copy
#   clipboard.sh delete  choose and remove an entry
#   clipboard.sh wipe    clear the history
#   clipboard.sh start   start recording at login, unless Lab mode paused it
#   clipboard.sh pause   stop recording (Lab mode); the history is kept
#   clipboard.sh resume  start recording again
#   clipboard.sh status  print "recording" or "paused"
#
# Policy: text and images are recorded, at most $max_items entries, in a
# history only this user can read. Copies that password managers mark
# sensitive (x-kde-passwordManagerHint) are never stored: wl-paste reports
# them as CLIPBOARD_STATE=sensitive and cliphist skips them.
#
# Each watcher runs as a transient systemd user unit. Stopping a unit is
# reliable, starting one twice is impossible, and a crashed watcher restarts.
set -euo pipefail

max_items=200
types=(text image)
mode_state="${XDG_RUNTIME_DIR:-/tmp}/work-mode"
db="${XDG_CACHE_HOME:-$HOME/.cache}/cliphist/db"

unit() { printf 'clipboard-history-%s.service\n' "$1"; }

# Watchers started by older versions of this config, outside systemd.
legacy_pattern='^wl-paste --type (text|image) --watch cliphist store$'

recording() {
    local type
    for type in "${types[@]}"; do
        systemctl --user is-active --quiet "$(unit "$type")" || return 1
    done
}

stopped() {
    local type
    for type in "${types[@]}"; do
        ! systemctl --user is-active --quiet "$(unit "$type")" || return 1
    done
    ! pgrep -u "$(id -u)" -f "$legacy_pattern" >/dev/null
}

stop_watchers() {
    local type
    for type in "${types[@]}"; do
        systemctl --user stop "$(unit "$type")" 2>/dev/null || true
        systemctl --user reset-failed "$(unit "$type")" 2>/dev/null || true
    done
    pkill -u "$(id -u)" -f "$legacy_pattern" 2>/dev/null || true
}

start_watchers() {
    local type
    : "${WAYLAND_DISPLAY:?clipboard.sh: WAYLAND_DISPLAY is not set}"
    # Replace any watcher left from an earlier session, which would watch the old display.
    stop_watchers
    mkdir -p -- "${db%/*}"
    chmod 700 -- "${db%/*}"
    [[ ! -e $db ]] || chmod 600 -- "$db"
    for type in "${types[@]}"; do
        systemd-run --user --quiet --collect --unit="$(unit "$type")" \
            --description="Clipboard history ($type)" \
            -p Restart=on-failure -p RestartSec=2 -p UMask=0077 \
            -E WAYLAND_DISPLAY="$WAYLAND_DISPLAY" \
            wl-paste --type "$type" --watch cliphist -max-items "$max_items" store
    done
    recording
}

pick() {
    cliphist list | rofi -dmenu -i -p "$1" -display-columns 2
}

case "${1:-copy}" in
    copy)
        entry=$(pick Clipboard) || exit 0
        cliphist decode <<<"$entry" | wl-copy
        ;;
    delete)
        entry=$(pick Delete) || exit 0
        cliphist delete <<<"$entry"
        ;;
    wipe) cliphist wipe ;;
    start)
        mode=normal
        [[ -r $mode_state ]] && read -r mode <"$mode_state"
        if [[ $mode == lab ]]; then
            stop_watchers
            stopped
        else
            start_watchers
        fi
        ;;
    pause)
        stop_watchers
        stopped || { printf 'clipboard.sh: a clipboard watcher is still running\n' >&2; exit 1; }
        ;;
    resume) start_watchers ;;
    status) if recording; then echo recording; else echo paused; fi ;;
    *) printf 'Usage: clipboard.sh [copy|delete|wipe|start|pause|resume|status]\n' >&2; exit 1 ;;
esac
