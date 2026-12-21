#!/bin/sh

set -- -b 3 -c 12 -r 12

# Wlogout's layer-shell margins are in logical coordinates.
margins=$(timeout 2 hyprctl -j monitors | jq -er '
    first(.[] | select(.focused and .scale > 0))
    | (if .transform % 2 == 1 then [.height, .width] else [.width, .height] end)
      as $size
    | [([$size[0] / .scale - 464, 0] | max / 2 | floor),
       ([$size[1] / .scale - 224, 0] | max / 2 | floor)]
    | join(" ")
') && {
    x=${margins% *}
    y=${margins#* }
    exec wlogout "$@" -L "$x" -R "$x" -T "$y" -B "$y"
}
exec wlogout "$@" -m 24
