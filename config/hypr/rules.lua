-- https://wiki.hypr.land/configuring/core/rules/
local keep_floating_tag = "dotfiles-keep-floating"

hl.window_rule({ match = { class = ".*" }, suppress_event = "maximize" })
hl.window_rule({
    name = "fix-xwayland-drags",
    match = { class = "^$", title = "^$", xwayland = true },
    no_focus = true,
})

hl.window_rule({ match = { title = "^(KDE Connect URL handler)$" }, float = true, tag = "+" .. keep_floating_tag })
hl.window_rule({ match = { title = "^(Pipewire Volume Control)$" }, float = true, tag = "+" .. keep_floating_tag })
hl.window_rule({
    name = "float-thunar-rename",
    match = { class = "thunar", title = "(Rename )(.*)" },
    float = true,
    tag = "+" .. keep_floating_tag,
})

-- Text-heavy windows stay nearly opaque for readability; blur is for the shell layers.
hl.window_rule({ match = { class = "thunar" }, opacity = "0.94" })
hl.window_rule({ match = { class = "^(hyprpolkitagent)$" }, opacity = "0.95" })
hl.window_rule({ match = { class = "(.*)(discord)(.*)" }, opacity = "0.92" })
hl.window_rule({
    name = "discord-fullscreen-opacity",
    match = { class = "(.*)(discord)(.*)", fullscreen = true },
    opacity = "1",
})

hl.layer_rule({ match = { namespace = "logout_dialog" }, blur = true, ignore_alpha = 0.1 })
hl.layer_rule({ match = { namespace = "gtk-layer-shell" }, blur = true, ignore_alpha = 0.1 })
hl.layer_rule({ match = { namespace = "awww" }, blur = true })
hl.layer_rule({ match = { namespace = "rofi" }, blur = true, blur_popups = true, ignore_alpha = 0.5 })
-- Waybar names its layers after the bars in config.jsonc.
hl.layer_rule({ match = { namespace = "^(laptop|hdmi)$" }, blur = true, ignore_alpha = 0.5 })
hl.layer_rule({ match = { namespace = "^swaync-.*" }, blur = true, ignore_alpha = 0.5 })

return { keep_floating_tag = keep_floating_tag }
