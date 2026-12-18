#!/usr/bin/env bash
# Show every Hyprland keybinding in a searchable rofi list.
# Binds with a `description` flag show it; others show their dispatcher and argument.
set -euo pipefail

hyprctl binds -j | jq -r '
    def mods:
        [ (if .modmask % 2 >= 1 then "SHIFT" else empty end),
          (if (.modmask / 4 | floor) % 2 == 1 then "CTRL" else empty end),
          (if (.modmask / 8 | floor) % 2 == 1 then "ALT" else empty end),
          (if (.modmask / 64 | floor) % 2 == 1 then "SUPER" else empty end) ]
        | reverse | join(" + ");
    .[]
    | select(.submap == "" or .submap == null)
    | ((mods) as $m | if $m == "" then .key else "\($m) + \(.key)" end) as $combo
    | (if .has_description then .description
       else "\(.dispatcher) \(.arg)" | gsub("\\s+"; " ") | .[0:90] end) as $what
    | "\($combo)\t\($what)"
' | sort -u | column -t -s $'\t' |
    rofi -dmenu -i -p Keybinds -no-custom -theme-str 'window { width: 900px; }' >/dev/null || true
