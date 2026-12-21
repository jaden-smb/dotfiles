#!/bin/sh
# Manual, lid and logind requests can arrive together. Hold one lock per
# Wayland display for the lifetime of Hyprlock.
exec flock --nonblock --no-fork "${XDG_RUNTIME_DIR:?}/hyprlock-${WAYLAND_DISPLAY:?}.lock" /usr/bin/hyprlock
