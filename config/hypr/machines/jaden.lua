-- ASUS VivoBook X415JA: 14" 1080p panel plus an HDMI monitor to its right.
-- Workspaces 1–3 stay on the laptop, 4–10 on the external monitor.
hl.monitor({ output = "eDP-1", mode = "1920x1080@60.06", position = "0x0", scale = 1.33 })
hl.monitor({ output = "HDMI-A-1", mode = "1920x1080@60.00", position = "1440x0", scale = "auto" })
for workspace = 1, 10 do
    hl.workspace_rule({
        workspace = tostring(workspace),
        monitor = workspace <= 3 and "eDP-1" or "HDMI-A-1",
        default = workspace == 1 or workspace == 4,
    })
end
