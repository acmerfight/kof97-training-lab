local machine = manager.machine
local memory = machine.devices[":maincpu"].spaces.program
local checkpoint = 72990
local prepare = os.getenv("BOSS_PREPARE")
local finish = tonumber(os.getenv("BOSS_END"))
local frame = prepare and 0 or checkpoint
local masks, buttons = {}, {}
for line in io.lines(os.getenv("BOSS_DIR") .. "/inputs.csv") do
    local f, mask = line:match("^(%d+),(%d+)$")
    if f then masks[tonumber(f)] = tonumber(mask) end
end
local fields = machine.ioport.ports[":edge:joy:JOY1"].fields
for i, label in ipairs({"Up", "Down", "Left", "Right", "A", "B", "C", "D"}) do
    buttons[i] = fields["P1 " .. label]
end
local passed = false
subscription = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    local mask = masks[frame + 1]
    if mask then
        for i, button in ipairs(buttons) do button:set_value((mask >> (i - 1)) & 1) end
    end
    if prepare then
        if frame == checkpoint then machine:save(prepare) end
        if frame == checkpoint + 8 then machine:exit() end
        return
    end
    if frame == finish then
        local score = tonumber(string.format("%08x", memory:read_u32(0x1081fc)))
        passed = memory:read_u8(0x108371) == 30 and memory:read_u8(0x10fd8e) == 7
            and memory:read_u8(0x108239) == tonumber(os.getenv("BOSS_HP"))
            and memory:read_u8(0x108439) == tonumber(os.getenv("BOSS_ENEMY"))
            and score == tonumber(os.getenv("BOSS_SCORE")) and memory:read_u16(0x108172) == 0xb1
    end
    if frame == finish + 240 then
        local log = assert(io.open(os.getenv("BOSS_RESULT"), "w"))
        log:write(passed and "PASS Orochi KO" or "FAIL Orochi checkpoint")
        log:close()
        machine:exit()
    end
end)
