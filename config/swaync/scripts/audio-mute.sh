#!/bin/sh

case "${1:-}" in
    output) target=@DEFAULT_AUDIO_SINK@ ;;
    input) target=@DEFAULT_AUDIO_SOURCE@ ;;
    *) exit 2 ;;
esac

case "${2:-}" in
    get)
        volume=$(LC_ALL=C wpctl get-volume "$target") || exit "$?"
        case "$volume" in
            *'[MUTED]'*) printf '%s\n' true ;;
            *) printf '%s\n' false ;;
        esac
        ;;
    set)
        # Set the state shown in the UI, even if another client changed it.
        case "${SWAYNC_TOGGLE_STATE:-}" in
            true) exec wpctl set-mute "$target" 1 ;;
            false) exec wpctl set-mute "$target" 0 ;;
            *) exit 2 ;;
        esac
        ;;
    *) exit 2 ;;
esac
