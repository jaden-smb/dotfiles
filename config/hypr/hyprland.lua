-- Hyprland 0.56.2+ Lua configuration.
-- https://wiki.hypr.land/configuring/core/
local colors = require("colors")

-- Monitors and workspace placement differ per machine: machines/<hostname>.lua,
-- or machines/default.lua when there is none. DOTFILES_MACHINE overrides the hostname.
local function machine_name()
    local name = os.getenv("DOTFILES_MACHINE")
    if name and name ~= "" then return name end
    local file = io.open("/etc/hostname", "r")
    name = file and file:read("*l") or ""
    if file then file:close() end
    return name
end
local machine = machine_name()
-- Only plain names select a file. A missing file falls back to the default layout,
-- but errors inside an existing machine file still surface in `hyprctl configerrors`.
if machine:match("^[%w_-]+$") and package.searchpath("machines." .. machine, package.path) then
    require("machines." .. machine)
else
    require("machines.default")
end

-- Wayland toolkit environment. Let graphics libraries detect the Intel GPU.
hl.env("CLUTTER_BACKEND", "wayland")
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")
hl.env("TERMINAL", "ghostty")
hl.env("QT_WAYLAND_DISABLE_WINDOWDECORATION", "1")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("SDL_VIDEODRIVER", "wayland")
hl.env("QT_QPA_PLATFORMTHEME", "gtk3")
hl.env("XCURSOR_THEME", "Adwaita")
hl.env("XCURSOR_SIZE", "24")
hl.env("HYPRCURSOR_SIZE", "24")

-- These permissions take effect after restarting Hyprland.
hl.permission({ binary = "/usr/(bin|local/bin)/grim", type = "screencopy", mode = "allow" })
hl.permission({ binary = "/usr/(lib|libexec|lib64)/xdg-desktop-portal-hyprland", type = "screencopy", mode = "allow" })
hl.permission({ binary = "/usr/(bin|local/bin)/hyprpm", type = "plugin", mode = "allow" })

hl.config({ ["ecosystem.no_update_news"] = true })

-- Appearance, layout and input settings.
hl.config({
    ["general.gaps_in"] = 4,
    ["general.gaps_out"] = 10,
    ["general.border_size"] = 2,
    ["general.col.active_border"] = colors.active_border,
    ["general.col.inactive_border"] = colors.inactive_border,
    ["general.resize_on_border"] = false,
    ["general.allow_tearing"] = false,
    ["general.layout"] = "dwindle",
})

hl.config({
    ["decoration.rounding"] = 8,
    ["decoration.rounding_power"] = 2,
    ["decoration.active_opacity"] = 1.0,
    ["decoration.inactive_opacity"] = 1.0,
    ["decoration.shadow.enabled"] = true,
    ["decoration.shadow.range"] = 4,
    ["decoration.shadow.render_power"] = 3,
    ["decoration.shadow.color"] = "rgba(1a1a1aee)",
    ["decoration.blur.enabled"] = true,
    ["decoration.blur.size"] = 6,
    ["decoration.blur.passes"] = 2,
    ["decoration.blur.ignore_opacity"] = true,
    ["decoration.blur.noise"] = 0.08,
    ["decoration.blur.contrast"] = 1.5,
    ["decoration.blur.xray"] = false,
    ["decoration.blur.new_optimizations"] = true,
    ["decoration.blur.vibrancy"] = 0.1696,
})

hl.config({
    ["dwindle.preserve_split"] = true,
})

hl.config({
    ["master.new_status"] = "master",
})

hl.config({
    ["misc.force_default_wallpaper"] = 0,
    ["misc.disable_hyprland_logo"] = true,
})

hl.config({
    ["cursor.inactive_timeout"] = 0,
    ["cursor.hide_on_touch"] = false,
    ["cursor.no_hardware_cursors"] = 2, -- Automatic, rather than forcing software cursors.
})

hl.config({
    ["input.kb_layout"] = "us,latam",
    ["input.kb_variant"] = "intl,",
    ["input.kb_model"] = "",
    ["input.kb_options"] = "lv3:switch",
    ["input.kb_rules"] = "",
    ["input.follow_mouse"] = 1,
    ["input.sensitivity"] = 0,
    ["input.touchpad.natural_scroll"] = false,
})

hl.config({
    ["xwayland.force_zero_scaling"] = true,
})

hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })

require("animations")
require("rules")
require("keybinds.keybinds")

-- Run once at compositor startup, rather than again on every config reload.
hl.on("hyprland.start", function()
    hl.exec_cmd([[sh "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/apply-dark-mode.sh"]])
    -- Regenerate the color tokens before the bar reads them (config/theme/theme.py).
    hl.exec_cmd([[python3 -I "${XDG_CONFIG_HOME:-$HOME/.config}/theme/theme.py" >/dev/null; pgrep -x waybar >/dev/null || waybar]])
    -- Share the session environment before starting the user services.
    hl.exec_cmd("dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP HYPRLAND_INSTANCE_SIGNATURE && systemctl --user start swaync.service hypridle.service")
    hl.exec_cmd([[bash "${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/wallpaper.sh" --restore]])
    hl.exec_cmd("fcitx5")
    hl.exec_cmd("QT_QPA_PLATFORMTHEME=gtk3 /usr/lib/hyprpolkitagent/hyprpolkitagent")
    hl.exec_cmd([[if [ -x "$HOME/Scripts/battery-checknow" ]; then "$HOME/Scripts/battery-checknow"; fi]])
    hl.exec_cmd([["${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/eye-comfort.sh" restore]])
    -- Record clipboard history (text and images) for SUPER+SHIFT+V.
    hl.exec_cmd("wl-paste --type text --watch cliphist store")
    hl.exec_cmd("wl-paste --type image --watch cliphist store")
end)

hl.window_rule({
    name = "vesktop-glass",
    match = {
        class = "^(vesktop)$",
    },
    opacity = "0.94 override 0.94 override",
})
