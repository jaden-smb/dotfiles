-- Border colors from the generated theme tokens (config/theme/theme.py).
-- The file is read as data and never executed. Defaults match the theme's
-- fallback accent, so Hyprland starts correctly before the first generation.
local colors = {
    active_border = "rgba(6fa3efee)",
    inactive_border = "rgba(5c6370aa)",
}
local cache = os.getenv("XDG_CACHE_HOME") or (os.getenv("HOME") .. "/.cache")
local file = io.open(cache .. "/theme/hyprland.conf", "r")
if file then
    for line in file:lines() do
        local name, value = line:match("^%s*%$(%w+)%s*=%s*(.-)%s*$")
        if value and (value:match("^rgba%(%x%x%x%x%x%x%x%x%)$") or value:match("^rgb%(%x%x%x%x%x%x%)$")) then
            if name == "accent" then colors.active_border = value end
            if name == "inactive" then colors.inactive_border = value end
        end
    end
    file:close()
end
return colors
