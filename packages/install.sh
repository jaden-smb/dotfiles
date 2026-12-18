#!/usr/bin/env bash
# Install the recorded packages on a fresh Arch system (see update.sh).
#   install.sh [--dry-run]
# Third-party repositories must be added to /etc/pacman.conf first; packages from
# a repository that is not configured are listed and skipped.
set -euo pipefail
cd -- "$(dirname -- "$(readlink -f -- "$0")")"

dry_run=false
[[ ${1:-} == --dry-run ]] && dry_run=true
run() {
    if "$dry_run"; then printf 'DRY RUN:'; printf ' %q' "$@"; printf '\n'; else "$@"; fi
}

run sudo pacman -S --needed - <official.txt

mapfile -t enabled < <(pacman-conf --repo-list)
available=()
missing_repos=()
while IFS=/ read -r repo name; do
    if [[ " ${enabled[*]} " == *" $repo "* ]]; then
        available+=("$repo/$name")
    elif [[ " ${missing_repos[*]} " != *" $repo "* ]]; then
        missing_repos+=("$repo")
    fi
done <third-party.txt
((${#available[@]})) && run sudo pacman -S --needed "${available[@]}"
for repo in "${missing_repos[@]}"; do
    printf 'Skipped [%s]: add the repository to /etc/pacman.conf, then rerun.\n' "$repo" >&2
done

if command -v yay >/dev/null; then
    run yay -S --needed - <aur.txt
else
    printf 'Install yay to add the AUR packages in aur.txt.\n' >&2
fi
