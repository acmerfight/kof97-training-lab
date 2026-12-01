-- Cold boot, insert one credit, choose ADVANCED and order Iori, Kyo, Shingo.
local machine = manager.machine
local ports = machine.ioport.ports
local ram = machine.devices[":maincpu"].spaces.program
local delay = assert(tonumber(os.getenv("KOF97_BOOT_DELAY")))
local output = assert(os.getenv("KOF97_OPENING_OUTPUT"))
local frame, saved = 0, nil
local function tap(t, ...)
    for _, start in ipairs({...}) do
        if t >= start and t < start + 4 then return 1 end
    end
    return 0
end
opening_subscription = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    local t = frame - delay
    ports[":AUDIO_COIN"].fields["Coin 1"]:set_value(tap(t, 500))
    ports[":edge:joy:START"].fields["1 Player Start"]:set_value(tap(t, 530))
    local joy = ports[":edge:joy:JOY1"].fields
    joy["P1 A"]:set_value(tap(t, 650, 1000, 1400, 1520, 1640 + delay * 3, 2050 + delay * 3, 2110 + delay * 3, 2170 + delay * 3))
    joy["P1 Right"]:set_value(tap(t, 1160, 1180, 1200, 1480))
    joy["P1 Up"]:set_value(tap(t, 1240))
    joy["P1 Left"]:set_value(tap(t, 1570))
    local phase = ram:read_u8(0x10a83e)
    if not saved and t > 2400 and ram:read_u8(0x10b092) > 0 and (phase == 0 or phase == 0x20)
        and ram:read_u8(0x108171) == 0x1b and ram:read_u8(0x10a83a) == 0x60
        and ram:read_u8(0x108239) == 103 and ram:read_u8(0x108439) == 103 then
        machine:save(output)
        saved = frame
    elseif saved and frame >= saved + 15 then
        machine:exit()
    end
end)
