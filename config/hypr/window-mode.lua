local keep_floating_tag = require("rules").keep_floating_tag
local restore_tag = "dotfiles-retile"
local runtime = os.getenv("XDG_RUNTIME_DIR")
local instance = os.getenv("HYPRLAND_INSTANCE_SIGNATURE")
local mode_path = runtime and instance and (runtime .. "/hypr/" .. instance .. "/window-mode")

-- Window tags live in the compositor. Only the mode needs saving across Lua reloads.
local floating = false
local saved_mode = mode_path and io.open(mode_path, "r")
if saved_mode then
    floating = saved_mode:read("*l") == "floating"
    saved_mode:close()
end

-- The client's own floating hint and the existing rules are evaluated first.
local native_float = hl.window_rule({
    name = "window-mode-native-float",
    match = { float = true },
    tag = "+" .. keep_floating_tag,
})
local float_on_open = hl.window_rule({
    name = "window-mode-float-on-open",
    match = { float = false, tag = "negative:" .. keep_floating_tag },
    float = true,
    group = "barred",
})

local function set_rules_enabled(enabled)
    native_float:set_enabled(enabled)
    float_on_open:set_enabled(enabled)
end
set_rules_enabled(floating)

local function has_tag(window, tag)
    for _, current in ipairs(window.tags) do
        if current == tag then
            return true
        end
    end
    return false
end

local function fit_initial_float(window)
    local monitor = window.monitor
    if not monitor or window.hidden or window.fullscreen ~= 0 then
        return
    end

    local mode, reserved = monitor.mode, monitor.reserved
    local width = mode.width - reserved.left - reserved.right
    local height = mode.height - reserved.top - reserved.bottom
    local size = window.size
    local x = math.min(size.x, math.max(1, math.floor(width * 0.85)))
    local y = math.min(size.y, math.max(1, math.floor(height * 0.85)))
    if x < size.x or y < size.y then
        hl.dispatch(hl.dsp.window.resize({ window = window, x = x, y = y }))
        hl.dispatch(hl.dsp.window.center({ window = window }))
        return
    end

    local at = window.at
    local left, top = monitor.x + reserved.left, monitor.y + reserved.top
    if at.x < left or at.y < top or at.x + size.x > left + width or at.y + size.y > top + height then
        hl.dispatch(hl.dsp.window.center({ window = window }))
    end
end

local function retile(window)
    hl.dispatch(hl.dsp.window.float({ window = window, action = "unset" }))
    if not window.floating then
        hl.dispatch(hl.dsp.window.tag({ window = window, tag = "-" .. restore_tag }))
    end
end

-- On 0.57.2 this hook runs after static rules and before layout insertion.
-- Capture the reason for floating before dynamic tags are refreshed.
hl.on("window.open_early", function(window)
    if floating and window.floating and not has_tag(window, keep_floating_tag .. "*") then
        hl.dispatch(hl.dsp.window.tag({ window = window, tag = "+" .. restore_tag }))
    end
end)

hl.on("window.open", function(window)
    if not has_tag(window, restore_tag) then
        return
    end
    if floating then
        fit_initial_float(window)
    else
        -- A client may have unmapped while floating and returned after the toggle.
        retile(window)
    end
end)

return function()
    assert(mode_path, "Window mode requires a running Hyprland instance")
    local next_mode = not floating
    local temporary_path = mode_path .. ".tmp"
    local file = assert(io.open(temporary_path, "w"))
    local written, write_error = file:write(next_mode and "floating\n" or "tiling\n")
    local closed, close_error = file:close()
    assert(written and closed, write_error or close_error)
    assert(os.rename(temporary_path, mode_path))

    floating = next_mode
    set_rules_enabled(floating)
    if floating then
        local tiled = hl.get_windows({ floating = false })
        -- Snapshot and mark every originally tiled window before floating groups.
        for _, window in ipairs(tiled) do
            hl.dispatch(hl.dsp.window.tag({ window = window, tag = "+" .. restore_tag }))
        end
        for _, window in ipairs(tiled) do
            if not window.floating then
                hl.dispatch(hl.dsp.window.float({ window = window, action = "set" }))
            end
            if window.floating then
                fit_initial_float(window)
            end
        end
        local active = hl.get_active_window()
        if active and active.floating then
            hl.dispatch(hl.dsp.window.alter_zorder({ window = active, mode = "top" }))
        end
    else
        for _, window in ipairs(hl.get_windows({ tag = restore_tag })) do
            retile(window)
        end
    end

    hl.notification.create({ text = floating and "Floating mode" or "Tiling mode", timeout = 2000, icon = "info" })
end
