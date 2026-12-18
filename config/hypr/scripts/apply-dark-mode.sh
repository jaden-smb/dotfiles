#!/bin/sh
# Native persistent desktop preferences, using the real graphical session bus.
# Concept C: adw-gtk3 for GTK 3 apps, Papirus icons, Inter, Adwaita cursor.
# Colors for both GTK versions come from gtk.css (config/theme/theme.py).
set -eu
settings='color-scheme prefer-dark
gtk-theme adw-gtk3-dark
icon-theme Papirus-Dark
font-name Inter 11
cursor-theme Adwaita'

printf '%s\n' "$settings" | while IFS=' ' read -r key value; do
    gsettings set org.gnome.desktop.interface "$key" "$value"
done

# Some dconf failures only produce warnings, so verify the committed values.
printf '%s\n' "$settings" | while IFS=' ' read -r key expected; do
    actual=$(gsettings get org.gnome.desktop.interface "$key")
    if [ "$actual" != "'$expected'" ]; then
        printf 'Could not persist %s; run this script in the graphical session.\n' "$key" >&2
        exit 1
    fi
done
