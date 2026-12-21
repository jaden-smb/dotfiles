#!/usr/bin/env bash
# Read-only health check for this workstation and its dotfiles. Changes nothing.
#   bash doctor.sh        run every check; exits 1 when something needs attention
# Suggested monthly; the README's "Maintenance" section explains each fix.
set -uo pipefail
DOTFILES="$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd)"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
problems=0

ok() { printf '  \033[32m✓\033[0m %s\n' "$*"; }
warn() { printf '  \033[33m!\033[0m %s\n' "$*"; problems=$((problems + 1)); }
info() { printf '  · %s\n' "$*"; }
section() { printf '\n\033[1m%s\033[0m\n' "$*"; }

section 'System'
running=$(uname -r)
if [[ -d /usr/lib/modules/$running ]]; then ok "kernel $running has its modules"
else warn "kernel $running was upgraded; reboot to load the new one"; fi
failed=$(systemctl --failed --no-legend --plain | awk '{print $1}' | tr '\n' ' ')
[[ -z $failed ]] && ok 'no failed system units' || warn "failed system units: $failed"
failed=$(systemctl --user --failed --no-legend --plain | awk '{print $1}' | tr '\n' ' ')
[[ -z $failed ]] && ok 'no failed user units' || warn "failed user units: $failed"
mapfile -t pacnew < <(find /etc \( -name '*.pacnew' -o -name '*.pacsave' \) 2>/dev/null)
((${#pacnew[@]})) && warn "${#pacnew[@]} .pacnew/.pacsave files; merge them with: sudo pacdiff" || ok 'no .pacnew or .pacsave files'
info "root filesystem $(df -h --output=pcent,avail / | awk 'NR==2{print $1 " used, " $2 " free"}')"
info "pacman cache $(du -sh /var/cache/pacman/pkg 2>/dev/null | cut -f1), journal $(journalctl --disk-usage 2>/dev/null | grep -oE '[0-9.]+[KMGT]')"

section 'Packages'
if command -v checkupdates >/dev/null; then
    count=$(checkupdates 2>/dev/null | wc -l)
    ((count)) && warn "$count updates available; run: yay -Syu" || ok 'system is up to date'
fi
orphans=$(pacman -Qdtq 2>/dev/null | tr '\n' ' ')
[[ -z $orphans ]] && ok 'no orphaned packages' || warn "orphans: $orphans(review, then sudo pacman -Rns \$(pacman -Qdtq))"
recorded=$(cat "$DOTFILES"/packages/official.txt "$DOTFILES"/packages/aur.txt 2>/dev/null
    sed 's|.*/||' "$DOTFILES"/packages/third-party.txt 2>/dev/null)
unrecorded=$(comm -23 <(pacman -Qqe | sort) <(sort -u <<<"$recorded") | tr '\n' ' ')
removed=$(comm -13 <(pacman -Qqe | sort) <(sort -u <<<"$recorded") | tr '\n' ' ')
if [[ -z $unrecorded && -z $removed ]]; then ok 'package lists match the system'
else
    [[ -n $unrecorded ]] && warn "installed but not recorded: $unrecorded"
    [[ -n $removed ]] && warn "recorded but not installed: $removed"
    info 'update the lists with: packages/update.sh'
fi

section 'Dotfiles'
for src in "$DOTFILES"/config/*; do
    name=${src##*/}
    if [[ "$(readlink -- "$CONFIG/$name")" != "$src" ]]; then
        [[ -e $CONFIG/$name ]] && info "~/.config/$name is not linked to the repository (a local copy is used)" \
            || warn "~/.config/$name is missing; run: bash install.sh"
    fi
done
for target in "$CONFIG"/*; do
    [[ -L $target && ! -e $target ]] && warn "broken link: $target"
done
dirty=$(git -C "$DOTFILES" status --porcelain 2>/dev/null | wc -l)
((dirty)) && info "$dirty uncommitted changes in $DOTFILES" || ok 'dotfiles repository is clean'

section 'Desktop'
if [[ -n ${HYPRLAND_INSTANCE_SIGNATURE:-} ]]; then
    errors=$(hyprctl configerrors 2>/dev/null | tr -d '[:space:]')
    [[ -z $errors ]] && ok 'Hyprland config has no errors' || warn 'Hyprland config errors: run hyprctl configerrors'
    # Enforcement is read at startup; without the dialog helper Hyprland turns it off.
    [[ $(hyprctl getoption ecosystem:enforce_permissions 2>/dev/null) == *'bool: true'* ]] \
        && ok 'screen capture permissions are enforced' \
        || warn 'screen capture permissions are not enforced; run: hyprctl reload'
    command -v hyprland-dialog >/dev/null && ok 'permission prompt helper is installed' \
        || warn 'hyprland-dialog is missing, so Hyprland cannot enforce permissions; install hyprland-guiutils'
    mode=$(cat "${XDG_RUNTIME_DIR:-/tmp}/work-mode" 2>/dev/null || echo normal)
    clipboard=$(bash "$DOTFILES/config/hypr/scripts/clipboard.sh" status 2>/dev/null || echo paused)
    if [[ $mode == lab ]]; then
        [[ $clipboard == paused ]] && ok 'clipboard history is paused (Lab mode)' \
            || warn 'Lab mode is on but clipboard history is recording; run: clipboard.sh pause'
    else
        [[ $clipboard == recording ]] && ok 'clipboard history is recording' \
            || warn 'clipboard history is not recording; run: clipboard.sh resume'
    fi
else
    info 'not in a Hyprland session; skipped config check'
fi
db=${XDG_CACHE_HOME:-$HOME/.cache}/cliphist/db
[[ ! -e $db || $(stat -c %a "$db") == 600 ]] && ok 'clipboard history is private to this user' \
    || warn "clipboard history $db is readable by others; run: chmod 600 $db"
# Remote desktop must never listen beyond loopback (see monitors.sh).
exposed=$(ss -Htlnp 2>/dev/null | awk '/wayvnc|vnc/ && $4 !~ /^(127\.|\[::1\])/ {print $4}' | tr '\n' ' ')
[[ -z $exposed ]] && ok 'no VNC listener outside loopback' || warn "VNC listening on the network: $exposed"
# Commands that keybinds and startup run directly.
# The first word that is not a VAR=value assignment is the command.
mapfile -t commands < <(grep -ohE 'exec_cmd\("[^"]+' "$DOTFILES"/config/hypr/*.lua "$DOTFILES"/config/hypr/*/*.lua |
    sed 's/^exec_cmd("//' | awk '{for (i = 1; i <= NF; i++) if ($i !~ /=/) { print $i; break }}' | sort -u)
commands+=(ghostty thunar rofi waybar swaync hypridle hyprlock awww wal cliphist gpu-screen-recorder slurp grim)
missing=()
for command in "${commands[@]}"; do
    [[ $command == sh || $command == bash ]] && continue
    command -v "$command" >/dev/null || missing+=("$command")
done
((${#missing[@]})) && warn "commands used by the desktop are missing: ${missing[*]}" || ok 'every command the desktop runs is installed'
[[ -r ${XDG_CACHE_HOME:-$HOME/.cache}/theme/tokens.json ]] && ok 'theme tokens are generated' \
    || warn 'theme tokens are missing; run: python3 ~/.config/theme/theme.py --reload'

section 'Backups'
backup_status=$("$DOTFILES/config/restic/backup.sh" status)
last_run=$(sed -n 's/^last_run=//p' <<<"$backup_status")
last_stage=$(sed -n 's/^last_stage=//p' <<<"$backup_status")
case "$last_run" in
    successful|skipped) info "last backup run: $last_run ($last_stage)" ;;
    failed|running) warn "last backup run: $last_run ($last_stage); see the restic-backup journal" ;;
    *) info 'last backup run: unknown' ;;
esac
last=$(sed -n 's/^last_success_utc=//p' <<<"$backup_status")
if [[ $last =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T ]] && last_epoch=$(date -d "$last" +%s 2>/dev/null); then
    age=$(( ($(date +%s) - last_epoch) / 86400 ))
    ((age > 7)) && warn "last successful backup was $age days ago ($last)" || ok "last successful backup: $last"
else
    warn 'no successful backup timestamp recorded; see the README "Backups" section'
fi
systemctl --user is-enabled --quiet restic-backup.timer 2>/dev/null && ok 'backup timer is enabled' || warn 'backup timer is not enabled'

printf '\n'
if ((problems)); then printf '%d item(s) need attention.\n' "$problems"; exit 1; fi
printf 'Everything looks good.\n'
