#!/bin/sh
# GTK Layer Shell must be loaded before GTK initializes Wayland.
export GDK_BACKEND=wayland
export LD_PRELOAD="/usr/lib/libgtk4-layer-shell.so${LD_PRELOAD:+:$LD_PRELOAD}"
exec /usr/bin/python3 -I "$(dirname "$0")/panel.py"
