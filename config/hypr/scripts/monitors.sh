#!/bin/sh
# Optional tablet monitor: a headless Hyprland output served by WayVNC.
#
# WayVNC listens on loopback only (127.0.0.1:5901) and never on the network.
# The tablet reaches it through an authenticated private channel, for example:
#   USB (Android):  adb reverse tcp:5901 tcp:5901   then connect to localhost:5901
#   SSH tunnel:     ssh -N -L 5901:127.0.0.1:5901 user@this-host
# WayVNC must also require its own login with encryption: the config file
# (default ~/.config/wayvnc/config) needs enable_auth=true and either
# rsa_private_key_file (RSA-AES) or certificate_file/private_key_file (TLS).
# This script never installs WayVNC, and starts it only when you toggle the tablet.

MON="tablet"
ADDRESS="127.0.0.1"
PORT="5901"
PID_FILE="${XDG_RUNTIME_DIR:?}/wayvnc-tablet.pid"
WAYVNC_CONFIG="${WAYVNC_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/wayvnc/config}"
RES="1920x1280@60"
SCALE="1"

notify_error() { hyprctl notify -1 6000 "rgb(e06c75)" "$1"; }

# Succeeds when the WayVNC config requires an authenticated, encrypted login.
auth_configured() {
    [ -r "$WAYVNC_CONFIG" ] || return 1
    grep -Eq '^[[:space:]]*enable_auth[[:space:]]*=[[:space:]]*true[[:space:]]*$' "$WAYVNC_CONFIG" || return 1
    grep -Eq '^[[:space:]]*(rsa_private_key_file|certificate_file)[[:space:]]*=' "$WAYVNC_CONFIG"
}

# Function: Show the position menu
choose_position() {
    # echo -e is not POSIX; use printf
    printf "Left\nRight\nCancel\n" | rofi -dmenu -i -p "Tablet position" -no-custom -theme-str 'window { width: 320px; } listview { lines: 3; }'
}

# Main logic
EXISTS=$(hyprctl monitors | grep "$MON")

if [ -z "$EXISTS" ]; then
    # Without wayvnc the headless output would be left behind with nothing to show it.
    if ! command -v wayvnc >/dev/null; then
        notify_error "Install wayvnc to use the tablet monitor"
        exit 1
    fi
    if ! auth_configured; then
        notify_error "Tablet monitor needs WayVNC login and encryption: set enable_auth and a key in $WAYVNC_CONFIG"
        exit 1
    fi
    hyprctl output create headless "$MON"
    sleep 1

    # Run menu
    CHOICE=$(choose_position)

    case "$CHOICE" in
        "Left")
            POSITION="auto-left"
            ;;
        "Right")
            POSITION="auto-right"
            ;;
        "Cancel" | "" )
            hyprctl output remove "$MON"
            exit 0
            ;;
        *)
            hyprctl output remove "$MON"
            exit 1
            ;;
    esac

    # Extra safety check
    if [ -z "$POSITION" ]; then
        hyprctl output remove "$MON"
        exit 1
    fi

    # Set up virtual monitor
    hyprctl eval "hl.monitor({ output = '$MON', mode = '$RES', position = '$POSITION', scale = $SCALE })"
    bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/wallpaper.sh" --restore

    # Remove "auto-" prefix using sed
    POS_TEXT=$(printf "%s" "$POSITION" | sed 's/^auto-//')

    # Start wayvnc (dash can't disown). The address on the command line
    # overrides any address in the config file.
    wayvnc --config "$WAYVNC_CONFIG" --output "$MON" "$ADDRESS" "$PORT" &
    echo "$!" > "$PID_FILE"

    # Notify
    hyprctl notify -1 5000 "rgb(1ea3ff)" "✅ Tablet monitor on the $POS_TEXT side; VNC on $ADDRESS:$PORT (tunnel only)"
else
    # Clean up
    if [ -f "$PID_FILE" ]; then
        kill "$(cat "$PID_FILE")" 2>/dev/null
        rm -f "$PID_FILE"
    else
        pkill -u "$(id -u)" -x wayvnc
    fi

    hyprctl output remove "$MON"
    sleep 1

    hyprctl notify -1 5000 "rgb(ff5e5e)" "⚠️ Tablet monitor disconnected"
fi
