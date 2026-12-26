package.path = './config/hypr/?.lua;' .. package.path
local binds, monitors, workspaces, animations, curves, rules, layers, events, config = {}, {}, {}, {}, {}, {}, {}, {}, {}
local executed = {}
local permissions = {}
local function dispatcher(name)
    return function(args) return { name = name, args = args } end
end
hl = {
    dsp = {
        exec_cmd = dispatcher('exec'), focus = dispatcher('focus'), layout = dispatcher('layout'),
        window = {}, workspace = { toggle_special = dispatcher('special') },
    },
    bind = function(key, action, flags)
        assert(not binds[key], 'Duplicate bind: '..key)
        binds[key] = {action = action, flags = flags or {}}
    end,
    monitor = function(t) assert(type(t.output)=='string'); monitors[#monitors+1] = t end,
    workspace_rule = function(t) workspaces[t.workspace] = t end,
    env = function(k,v) assert(type(k)=='string' and type(v)=='string') end,
    permission = function(t)
        assert(t.binary and t.type and t.mode)
        assert(({allow=1, deny=1, ask=1})[t.mode], 'Bad permission mode: '..t.mode)
        permissions[#permissions+1] = t
    end,
    config = function(t) for k,v in pairs(t) do config[k] = v end end,
    device = function(t) assert(t.name and t.sensitivity == -0.5) end,
    gesture = function(t) assert(t.fingers == 3 and t.action == 'workspace') end,
    curve = function(name,t) curves[name] = t end,
    animation = function(t)
        assert(t.bezier == 'default' or curves[t.bezier], 'Missing bezier: '..tostring(t.bezier))
        assert(t.enabled and t.speed > 0)
        animations[#animations+1] = t
    end,
    -- Hyprland returns a rule handle; window-mode.lua toggles its rules through it.
    window_rule = function(t)
        assert(t.match)
        rules[#rules+1] = t
        return { set_enabled = function(_, enabled) t.enabled = enabled end }
    end,
    layer_rule = function(t) assert(t.match.namespace); layers[#layers+1] = t end,
    on = function(name,callback) events[name] = callback end,
    exec_cmd = function(cmd) executed[#executed+1] = cmd end,
}
for _,name in ipairs({'close','float','pseudo','fullscreen','move','drag','resize'}) do
    hl.dsp.window[name] = dispatcher(name)
end
assert(loadfile('config/hypr/hyprland.lua'))()
local count = 0
for _,_ in pairs(binds) do count = count + 1 end
assert(count == 72, 'Unexpected bind count: '..count)
for key, b in pairs(binds) do assert(b.flags.description, 'Missing description: '..key) end
if os.getenv('DOTFILES_MACHINE') == 'no-such-host' then
    -- Unknown machines get one automatic rule for every monitor and no workspace pins.
    assert(#monitors == 1 and monitors[1].output == '' and monitors[1].scale == 'auto')
    assert(next(workspaces) == nil)
else
    assert(#monitors == 2 and monitors[1].scale == 1.33 and monitors[2].position == '1440x0')
    for i=1,10 do assert(workspaces[tostring(i)].monitor == (i<=3 and 'eDP-1' or 'HDMI-A-1')) end
    assert(workspaces['1'].default and workspaces['4'].default)
end
for i=1,10 do
    local key = tostring(i%10)
    assert(binds['SUPER + '..key].action.args.workspace == tostring(i))
    assert(binds['SUPER + SHIFT + '..key].action.args.follow == true)
end
assert(binds['SUPER + SHIFT + S'].action.args.workspace == 'special:magic')
local manual_lock = binds['SUPER + L']
local lid_lock = binds['switch:on:Lid Switch']
assert(manual_lock.flags.dont_inhibit and manual_lock.action.args:match('lock%-session%.sh'))
assert(lid_lock.flags.locked and lid_lock.flags.dont_inhibit and lid_lock.action == manual_lock.action)
assert(binds['SUPER + mouse:272'].flags.mouse)
assert(binds['XF86AudioRaiseVolume'].flags.locked and binds['XF86AudioRaiseVolume'].flags.repeating)
assert(binds['XF86AudioPlay'].flags.locked and not binds['XF86AudioPlay'].flags.repeating)
assert(config['cursor.no_hardware_cursors'] == 2)
assert(config['input.kb_variant'] == 'intl,')
assert(config['dwindle.pseudotile'] == nil)
assert(#animations == 17 and #rules == 14 and #layers == 7)
local wifi_blur = false
for _, rule in ipairs(layers) do
    if rule.match.namespace == 'dotfiles-wifi' then
        wifi_blur = rule.blur == true and rule.ignore_alpha == 0.5
    end
end
assert(wifi_blur)
local game_rules = 0
for _, rule in ipairs(rules) do
    if rule.idle_inhibit then
        assert(rule.match.focus and rule.match.fullscreen_state_internal == 2 and rule.idle_inhibit == 'focus')
        assert(rule.match.content == 'game' or rule.match.class == '[Ss]team_app_[0-9]+')
        game_rules = game_rules + 1
    end
end
assert(game_rules == 2)
assert(#executed == 0, 'Autostart executed on config load/reload')
events['hyprland.start']()
assert(#executed == 9)
assert(executed[2]:match('/theme/theme%.py" >/dev/null; pgrep %-x waybar >/dev/null || waybar$'))
assert(executed[8]:match('/hypr/scripts/eye%-comfort%.sh" restore$'))
assert(executed[9]:match('^dbus%-update%-activation%-environment %-%-systemd WAYLAND_DISPLAY && bash .*/hypr/scripts/clipboard%.sh" start$'))
for _, cmd in ipairs(executed) do assert(not cmd:match('wl%-paste'), 'Unmanaged clipboard watcher: '..cmd) end
-- Capture permissions: enforced, with rules for the desktop's own capture tools.
assert(config['ecosystem.enforce_permissions'] == true)
local function permission_for(path, kind)
    for _, rule in ipairs(permissions) do
        -- Hyprland full-matches the regex against the binary path.
        local pattern = '^' .. rule.binary:gsub('%(([^)]*)%)', function(alts)
            for alt in alts:gmatch('[^|]+') do
                if path:find(alt, 1, true) then return alt end
            end
            return alts
        end):gsub('[%.%-]', '%%%0') .. '$'
        if rule.type == kind and path:match(pattern) then return rule.mode end
    end
end
assert(permission_for('/usr/bin/grim', 'screencopy') == 'allow')
assert(permission_for('/usr/lib/xdg-desktop-portal-hyprland', 'screencopy') == 'allow')
assert(permission_for('/usr/bin/hyprpicker', 'screencopy') == 'allow')
assert(permission_for('/usr/bin/hyprlock', 'screencopy') == 'deny')
assert(permission_for('/usr/bin/wayvnc', 'screencopy') == 'ask')
assert(permission_for('/usr/bin/hyprpm', 'plugin') == 'allow')
assert(permission_for('/usr/bin/evil', 'screencopy') == nil)
local expected_active = os.getenv('TEST_ACTIVE') or 'rgba(6fa3efee)'
assert(config['general.col.active_border'] == expected_active)
assert(config['general.col.inactive_border'] == (os.getenv('TEST_INACTIVE') or 'rgba(5c6370aa)'))
print('Passed: Lua module execution, 72 bindings, monitors/workspaces, animation curves, rules, startup timing, capture permissions and palette')
