#!/usr/bin/env bash
set -eu

temperature=4300
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/hypr"
enabled_file="$state_dir/eye-comfort-enabled"
unit="eye-comfort-${HYPRLAND_INSTANCE_SIGNATURE:-}.service"

refresh_waybar() {
    pkill -RTMIN+8 -u "$UID" -x waybar || true
}

start_filter() {
    systemd-run --user --quiet --collect --unit="$unit" --property=Type=exec \
        --property=TimeoutStopSec=3s --setenv="WAYLAND_DISPLAY=$WAYLAND_DISPLAY" \
        --setenv="HYPRLAND_INSTANCE_SIGNATURE=$HYPRLAND_INSTANCE_SIGNATURE" \
        "$backend" --temperature "$temperature" || return 1

    # Wait for Hyprsunset IPC before committing the preference or refreshing Waybar.
    for _ in {1..20}; do
        if [[ $(timeout 0.2 hyprctl hyprsunset temperature 2>/dev/null) == "$temperature" ]] &&
            systemctl --user is-active --quiet "$unit"; then
            return 0
        fi
        systemctl --user is-active --quiet "$unit" || return 1
        sleep 0.05
    done
    systemctl --user stop "$unit"
    return 1
}

apply_selection() {
    if systemctl --user is-active --quiet "$unit"; then
        # Disconnecting the CTM client restores the compositor's normal colors.
        systemctl --user stop "$unit" || return 1
        rm -f "$enabled_file"
    else
        start_filter || return 1
        if ! touch "$enabled_file"; then
            systemctl --user stop "$unit"
            return 1
        fi
    fi
}

backend=$(command -v hyprsunset || true)
case "${1:-status}" in
    status)
        if [[ -z $backend ]]; then
            class=unavailable tooltip='Eye Comfort Shield unavailable (install hyprsunset)'
        elif systemctl --user is-active --quiet "$unit"; then
            class=enabled tooltip="Eye Comfort Shield on (${temperature} K)"
        elif [[ -e $enabled_file ]]; then
            class=unavailable tooltip='Eye Comfort Shield unavailable (click to retry)'
        else
            class=disabled tooltip='Eye Comfort Shield off'
        fi
        printf '{"text":"","class":"%s","tooltip":"%s"}\n' "$class" "$tooltip"
        exit
        ;;
    restore)
        [[ -e $enabled_file ]] || exit 0
        ;;
    toggle) ;;
    *) exit 2 ;;
esac

if [[ -z $backend || -z ${HYPRLAND_INSTANCE_SIGNATURE:-} || -z ${WAYLAND_DISPLAY:-} ]]; then
    printf 'Eye Comfort Shield requires hyprsunset and a running Hyprland session.\n' >&2
    exit 1
fi

mkdir -p "$state_dir"
exec 9>"$state_dir/eye-comfort.lock"
flock 9
trap refresh_waybar EXIT

if [[ $1 == restore ]]; then
    if [[ -e $enabled_file ]] && ! systemctl --user is-active --quiet "$unit"; then
        start_filter
    fi
elif ! apply_selection; then
    printf 'Eye Comfort Shield could not change the display temperature.\n' >&2
    if command -v notify-send >/dev/null; then
        notify-send 'Eye Comfort Shield' 'Could not change the display temperature.' || true
    fi
    exit 1
fi
