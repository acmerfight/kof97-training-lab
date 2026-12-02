-- Use the MVS cabinet menu. A cycles LEVEL 8 to LEVEL 1, B returns to LEVEL 8.
local m = manager.machine
local ports = m.ioport.ports
local joy = ports[":edge:joy:JOY1"].fields
local schedule = {
    {ports[":TEST"].fields["Service Mode"], {500}},
    {joy["P1 Down"], {630, 650, 755, 850, 870, 890, 910, 1130, 1150, 1170, 1190}},
    {joy["P1 A"], {695, 795, 935, 955, 975, 995, 1015, 1220}},
    {joy["P1 B"], {1035}},
    {joy["P1 C"], {1060, 1090}},
}
local frame = 0
settings_subscription = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    for _, event in ipairs(schedule) do
        local pressed = 0
        for _, start in ipairs(event[2]) do
            if frame >= start and frame < start + 4 then pressed = 1 end
        end
        event[1]:set_value(pressed)
    end
    if frame == 1008 or frame == 1028 or frame == 1048 then
        local pixels = m.screens[":screen"]:pixels()
        local out = assert(io.open("setting-" .. frame .. ".raw", "wb"))
        out:write(pixels)
        out:close()
    end
    if frame == 1450 then m:exit() end
end)
