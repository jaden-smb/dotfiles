#!/bin/sh
# Hold the same lock for the entire Hyprlock lifetime, including wallpaper hooks.
if [ "${1:-}" != --locked ]; then
    exec flock --nonblock --no-fork "${XDG_RUNTIME_DIR:?}/hyprlock-${WAYLAND_DISPLAY:?}.lock" "$0" --locked
fi
wallpaper="${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/wallpaper"
"$wallpaper" inhibit lock &
inhibit_pid=$!
trap 'wait "$inhibit_pid" 2>/dev/null || true; "$wallpaper" release lock || true' EXIT
/usr/bin/hyprlock
