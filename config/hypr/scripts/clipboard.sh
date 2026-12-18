#!/usr/bin/env bash
# Pick an entry from the clipboard history and copy it again.
#   clipboard.sh         choose and copy
#   clipboard.sh delete  choose and remove an entry
#   clipboard.sh wipe    clear the history
# The history is recorded by `wl-paste --watch cliphist store`, started with Hyprland.
set -euo pipefail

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
    *) printf 'Usage: clipboard.sh [copy|delete|wipe]\n' >&2; exit 1 ;;
esac
