#!/usr/bin/env bash
# Work modes: runtime-only presets for power, notifications and effects.
# Nothing is written to the config files; "normal" (or a reload) returns to them.
#   work-mode.sh MODE    switch to normal, focus, media, game or lab
#   work-mode.sh menu    choose with rofi (SUPER+F12, or click the bar indicator)
#   work-mode.sh status  JSON for the Waybar indicator
set -euo pipefail

state="${XDG_RUNTIME_DIR:-/tmp}/work-mode"
modes=(normal focus media game lab)
declare -A icon=([normal]="" [focus]="" [media]="" [game]="" [lab]="")
declare -A summary=(
    [normal]="Back to the configured defaults"
    [focus]="Do not disturb"
    [media]="Do not disturb"
    [game]="Performance, do not disturb, effects off"
    [lab]="Performance, lab network, virt-manager, clipboard history paused"
)

current() {
    local mode=normal
    [[ -r $state ]] && read -r mode <"$state"
    [[ -v "icon[$mode]" ]] || mode=normal
    printf '%s\n' "$mode"
}

refresh_bar() { pkill -RTMIN+9 -x waybar || true; }

power() {
    command -v powerprofilesctl >/dev/null || return 0
    if [[ $1 == auto ]]; then
        # systemd-ac-power exits 0 on AC.
        if systemd-ac-power; then set -- balanced; else set -- power-saver; fi
    fi
    powerprofilesctl set "$1"
}

# Lab mode keeps clipboard history from recording; any other mode records it.
clipboard() {
    bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/clipboard.sh" "$1" >/dev/null && return 0
    notify-send -a 'Work mode' -u critical 'Clipboard history' "Could not $1 recording; run: clipboard.sh $1" || true
}

dnd() { swaync-client "$([[ $1 == on ]] && echo -dn || echo -df)" >/dev/null || true; }

effects_off() {
    hyprctl eval 'hl.config({ ["animations.enabled"] = false, ["decoration.blur.enabled"] = false, ["decoration.shadow.enabled"] = false })' >/dev/null
}

apply() {
    local from=$1 to=$2
    # Undo the previous mode: reloading restores every compositor setting from the config.
    [[ $from == game ]] && hyprctl reload >/dev/null
    # Record the mode first, so a login while paused also starts paused.
    printf '%s\n' "$to" >"$state"
    if [[ $to == lab ]]; then clipboard pause; elif [[ $from == lab ]]; then clipboard resume; fi
    case $to in
        normal) power auto; dnd off ;;
        focus)  power auto; dnd on ;;
        media)  power auto; dnd on ;;
        game)   power performance; dnd on; effects_off ;;
        lab)
            power performance; dnd off
            if command -v virsh >/dev/null && ! virsh -q -c qemu:///system net-info lab 2>/dev/null | grep -q '^Active:.*yes'; then
                virsh -q -c qemu:///system net-start lab >/dev/null || true
            fi
            command -v virt-manager >/dev/null && { pgrep -x virt-manager >/dev/null || setsid -f virt-manager >/dev/null 2>&1; }
            ;;
    esac
    refresh_bar
    [[ $to == normal ]] || notify-send -a 'Work mode' -t 2500 "${to^} mode" "${summary[$to]}" || true
}

case "${1:-status}" in
    status)
        mode=$(current)
        # An empty text hides the indicator in normal mode.
        printf '{"text":"%s","class":"%s","tooltip":"%s mode: %s"}\n' \
            "${icon[$mode]}" "$mode" "${mode^}" "${summary[$mode]}"
        ;;
    menu)
        mode=$(current)
        choice=$(for m in "${modes[@]}"; do
            printf '%-7s %s%s\n' "$m" "${summary[$m]}" "$([[ $m == "$mode" ]] && echo '  (current)')"
        done | rofi -dmenu -i -p 'Work mode' -no-custom -format s \
            -theme-str 'window { width: 560px; } listview { lines: 5; }') || exit 0
        exec "$0" "${choice%% *}"
        ;;
    normal | focus | media | game | lab)
        from=$(current)
        [[ $from == "$1" ]] && exit 0
        apply "$from" "$1"
        ;;
    *)
        printf 'Usage: work-mode.sh [normal|focus|media|game|lab|menu|status]\n' >&2
        exit 2
        ;;
esac
