-- https://wiki.hypr.land/configuring/core/binds/
-- Every bind carries a description; SUPER+F1 lists them (scripts/keybinds-help.sh).
local programs = require("keywords.keywords")
local toggle_window_mode = require("window-mode")
local main_mod = programs.main_mod

local scripts = [[${XDG_CONFIG_HOME:-$HOME/.config}/hypr/scripts/]]

local function bind(keys, action, description, flags)
    flags = flags or {}
    flags.description = description
    hl.bind(keys, action, flags)
end

local function super(keys)
    return main_mod .. " + " .. keys
end

-- Applications
bind(super("Q"), hl.dsp.exec_cmd(programs.terminal), "Terminal")
bind(super("E"), hl.dsp.exec_cmd(programs.file_manager), "File manager")
bind(super("D"), hl.dsp.exec_cmd(programs.menu), "App launcher")
bind(super("R"), hl.dsp.exec_cmd("rofi -show run"), "Run a command")
bind(super("W"), hl.dsp.exec_cmd("sh " .. scripts .. "rofi-browser.sh"), "Choose a browser")
bind(super("A"), hl.dsp.exec_cmd("bash " .. scripts .. "wallpaper-picker.sh"), "Choose a wallpaper")
bind(super("N"), hl.dsp.exec_cmd("swaync-client -t -sw"), "Notification center")
bind(super("F1"), hl.dsp.exec_cmd("bash " .. scripts .. "keybinds-help.sh"), "Show keybindings")
bind(super("SHIFT + V"), hl.dsp.exec_cmd("bash " .. scripts .. "clipboard.sh"), "Clipboard history")
bind(super("SHIFT + C"), hl.dsp.exec_cmd("hyprpicker -a"), "Pick a color (copies hex)")
bind(super("F12"), hl.dsp.exec_cmd("bash " .. scripts .. "work-mode.sh menu"), "Choose a work mode")

-- Session
bind(super("L"), hl.dsp.exec_cmd(scripts .. "adaptive-hyprlock.py"), "Lock screen")
bind(super("M"), function()
    local command = "wlogout -b 3 -c 12 -r 12"
    local monitor = hl.get_active_monitor()
    if not monitor then
        hl.exec_cmd(command .. " -m 24")
        return
    end

    -- Center a 464 × 224 grid in the monitor's logical coordinates.
    local mode = monitor.mode
    local horizontal_margin = math.max(0, math.floor((mode.width - 464) / 2))
    local vertical_margin = math.max(0, math.floor((mode.height - 224) / 2))
    hl.exec_cmd(string.format("%s -L %d -R %d -T %d -B %d",
        command, horizontal_margin, horizontal_margin, vertical_margin, vertical_margin))
end, "Power menu")
bind(super("SHIFT + B"), hl.dsp.exec_cmd("sh " .. scripts .. "monitors.sh"), "Monitor layout")

-- Capture
bind("Print", hl.dsp.exec_cmd("bash " .. scripts .. "screenshot.sh full"), "Screenshot of all screens")
bind(super("B"), hl.dsp.exec_cmd("bash " .. scripts .. "screenshot.sh region"), "Screenshot of a region")
bind(super("SHIFT + R"), hl.dsp.exec_cmd("bash " .. scripts .. "record.sh"), "Start or stop recording a region")

-- Windows
bind(super("C"), hl.dsp.window.close(), "Close window")
bind(super("V"), hl.dsp.window.float({ action = "toggle" }), "Toggle floating")
bind(super("T"), toggle_window_mode, "Toggle global window mode")
bind(super("P"), hl.dsp.window.pseudo(), "Toggle pseudo-tiling")
bind(super("J"), hl.dsp.layout("togglesplit"), "Toggle split direction")
bind(super("F"), hl.dsp.window.fullscreen(), "Fullscreen")

local directions = { left = { -40, 0 }, right = { 40, 0 }, up = { 0, -40 }, down = { 0, 40 } }
for _, direction in ipairs({ "left", "right", "up", "down" }) do
    local step = directions[direction]
    bind(super(direction), hl.dsp.focus({ direction = direction }), "Focus " .. direction)
    bind(super("SHIFT + " .. direction), hl.dsp.window.move({ direction = direction }), "Move window " .. direction)
    bind(super("CTRL + " .. direction),
        hl.dsp.window.resize({ x = step[1], y = step[2], relative = true }),
        "Resize window " .. direction, { repeating = true })
end

-- Workspaces
for workspace = 1, 10 do
    local key = tostring(workspace % 10)
    local name = tostring(workspace)
    bind(super(key), hl.dsp.focus({ workspace = name }), "Go to workspace " .. name)
    bind(super("SHIFT + " .. key), hl.dsp.window.move({ workspace = name, follow = true }),
        "Move window to workspace " .. name)
end
bind(super("S"), hl.dsp.workspace.toggle_special("magic"), "Toggle scratchpad")
bind(super("SHIFT + S"), hl.dsp.window.move({ workspace = "special:magic", follow = true }), "Move window to scratchpad")
bind(super("mouse_down"), hl.dsp.focus({ workspace = "e+1" }), "Next workspace")
bind(super("mouse_up"), hl.dsp.focus({ workspace = "e-1" }), "Previous workspace")
bind(super("mouse:272"), hl.dsp.window.drag(), "Drag window", { mouse = true })
bind(super("mouse:273"), hl.dsp.window.resize(), "Resize window with the mouse", { mouse = true })

-- Media and hardware keys work on the lock screen too.
local held = { repeating = true, locked = true }
local function copy(flags)
    local result = {}
    for key, value in pairs(flags) do result[key] = value end
    return result
end
bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ 0 && wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+"), "Volume up", copy(held))
bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ 0 && wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"), "Volume down", copy(held))
bind("XF86AudioMute", hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"), "Mute", copy(held))
bind("XF86AudioMicMute", hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"), "Mute microphone", copy(held))
bind("XF86MonBrightnessUp", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%+"), "Brightness up", copy(held))
bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl -e4 -n2 set 5%-"), "Brightness down", copy(held))
bind("XF86AudioNext", hl.dsp.exec_cmd("playerctl next"), "Next track", { locked = true })
bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), "Play or pause", { locked = true })
bind("XF86AudioPlay", hl.dsp.exec_cmd("playerctl play-pause"), "Play or pause", { locked = true })
bind("XF86AudioPrev", hl.dsp.exec_cmd("playerctl previous"), "Previous track", { locked = true })
