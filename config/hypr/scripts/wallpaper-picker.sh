#!/usr/bin/env bash
# Pick a wallpaper from a rofi thumbnail grid; wallpaper.sh applies it and restyles the desktop.
set -euo pipefail

wallpaper_dir="${WALLPAPER_DIR:-$HOME/Pictures/Wallpapers}"
cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/wallpaper-selector"
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

for tool in rofi magick sha256sum; do
    command -v "$tool" >/dev/null || { printf 'Wallpaper picker: missing %s\n' "$tool" >&2; exit 1; }
done
[[ -d "$wallpaper_dir" ]] || { printf 'Add images to %s first.\n' "$wallpaper_dir" >&2; exit 1; }
mapfile -d '' -t images < <(find "$wallpaper_dir" -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' \) -print0 | sort -z)
((${#images[@]})) || { printf 'No wallpapers in %s\n' "$wallpaper_dir" >&2; exit 1; }
mkdir -p "$cache_dir"
labels=('Random wallpaper')
thumbnails=('')
choices=('')
for image in "${images[@]}"; do
    # The menu is line-based; don't misinterpret unusual names as extra entries.
    [[ "$image" != *$'\n'* ]] || continue
    hash="$(printf '%s' "$image" | sha256sum)"
    thumbnail="$cache_dir/${hash%% *}.png"
    if [[ ! -f "$thumbnail" || "$image" -nt "$thumbnail" ]]; then
        magick "${image}[0]" -thumbnail '250x141^' -gravity center -extent 250x141 "$thumbnail" || continue
    fi
    labels+=("${image#"$wallpaper_dir"/}")
    thumbnails+=("$thumbnail")
    choices+=("$image")
done
# A row index maps directly to the original file, even with duplicate basenames.
grid='window { width: 860px; } listview { columns: 3; lines: 3; }
element { orientation: vertical; padding: 8px; }
element-icon { size: 230px; } element-text { horizontal-align: 0.5; }'
menu() {
    # rofi's dmenu icon protocol: label, NUL, "icon", unit separator, path.
    # Bash strings cannot hold NUL, so printf emits it here.
    local i
    for i in "${!labels[@]}"; do
        if [[ -n ${thumbnails[i]} ]]; then
            printf '%s\0icon\x1f%s\n' "${labels[i]}" "${thumbnails[i]}"
        else
            printf '%s\n' "${labels[i]}"
        fi
    done
}
if ! selected=$(menu | rofi -dmenu -i -p Wallpaper -show-icons \
    -no-custom -format i -theme-str "$grid"); then
    exit 0
fi
[[ "$selected" =~ ^[0-9]+$ ]] || exit 0
index=$((10#$selected))
((index < ${#choices[@]})) || exit 1
if ((index == 0)); then
    exec bash "$script_dir/wallpaper.sh" --random
fi
exec bash "$script_dir/wallpaper.sh" "${choices[index]}"
