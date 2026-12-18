#!/usr/bin/env bash
# Record the explicitly installed packages, grouped by where they come from.
#   official.txt     core and extra (installable on any Arch system)
#   third-party.txt  repo/name for repositories added to pacman.conf (devkitPro, ChatGPT)
#   aur.txt          AUR packages, installed with yay
# Run after installing or removing software, then commit the diff.
set -euo pipefail
cd -- "$(dirname -- "$(readlink -f -- "$0")")"

official_repos=(core extra multilib)
mapfile -t enabled < <(pacman-conf --repo-list)
repos=()
for repo in "${official_repos[@]}"; do
    [[ " ${enabled[*]} " == *" $repo "* ]] && repos+=("$repo")
done

declare -A repo_of
while read -r repo name _; do
    repo_of[$name]=$repo
done < <(pacman -Sl "${enabled[@]}")

: >official.txt.tmp
: >third-party.txt.tmp
while read -r name; do
    repo=${repo_of[$name]:-}
    if [[ " ${repos[*]} " == *" $repo "* ]]; then
        printf '%s\n' "$name" >>official.txt.tmp
    else
        printf '%s/%s\n' "$repo" "$name" >>third-party.txt.tmp
    fi
done < <(pacman -Qqen)
pacman -Qqem >aur.txt.tmp

for list in official third-party aur; do
    sort -o "$list.txt.tmp" "$list.txt.tmp"
    mv -- "$list.txt.tmp" "$list.txt"
done
printf 'official %d, third-party %d, aur %d\n' \
    "$(wc -l <official.txt)" "$(wc -l <third-party.txt)" "$(wc -l <aur.txt)"
