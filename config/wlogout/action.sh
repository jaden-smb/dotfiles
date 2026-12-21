#!/bin/sh

lock_session="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/lock-session.sh"

fail() {
    printf '%s\n' "$1" >&2
    notify-send -u critical "Power Options" "$1" || :
    exit 1
}

lock_state() {
    status=$(timeout 2 hyprctl -j locked) || return 1
    printf '%s\n' "$status" | jq -er '.locked | booleans | tostring'
}

lock_before_sleep() {
    state=$(lock_state) || fail "Could not verify the session lock. $1 was cancelled."
    if [ "$state" = false ]; then
        # Hypridle uses the same per-display flock when logind requests a lock.
        "$lock_session" &
        attempts=0
        while [ "$state" = false ] && [ "$attempts" -lt 50 ]; do
            sleep 0.1
            state=$(lock_state) || fail "Lost contact with the compositor. $1 was cancelled."
            attempts=$((attempts + 1))
        done
    fi
    [ "$state" = true ] || fail "The session did not lock. $1 was cancelled."
}

case "${1:-}" in
    lock) exec "$lock_session" ;;
    logout) exec hyprctl dispatch 'hl.dsp.exit()' ;;
    suspend) lock_before_sleep Sleep ;;
    hibernate) lock_before_sleep Hibernate ;;
    reboot|poweroff) ;;
    *) exit 2 ;;
esac

if ! error=$(systemctl "$1" 2>&1); then
    fail "${error:-Could not run systemctl $1.}"
fi
