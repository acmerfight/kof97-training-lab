-- Reproduce one exchange from the full-run opening. Only P1 controls differ.
local machine = manager.machine
local memory = machine.devices[":maincpu"].spaces.program
local controls = {}
local port = machine.ioport.ports[":edge:joy:JOY1"].fields
for i, name in ipairs({"Up","Down","Left","Right","A","B","C","D"}) do
    controls[i] = port["P1 " .. name]
end
local changes = {}
for line in io.lines(os.getenv("KOF_INPUTS")) do
    local f, value = line:match("^(%d+),(%d+)$")
    if f then changes[tonumber(f)] = tonumber(value) end
end
local start = tonumber(os.getenv("KOF_START"))
local neutral = tonumber(os.getenv("KOF_NEUTRAL"))
local out = assert(io.open(os.getenv("KOF_TRACE"), "w"))
out:write("frame,x,ox,y,oy,p1hp,p2hp,p1anim,p2anim,band\n")
local frame, intended, applied = 0, 0, 0
subscription = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    if frame >= start then
        local row = {frame}
        for _, address in ipairs({0x108118,0x108318,0x108120,0x108320}) do
            table.insert(row,memory:read_u16(address))
        end
        table.insert(row,memory:read_u8(0x108239))
        table.insert(row,memory:read_u8(0x108439))
        table.insert(row,memory:read_u16(0x108172))
        table.insert(row,memory:read_u16(0x108372))
        table.insert(row,memory:read_u8(0x108472))
        out:write(table.concat(row,","),"\n")
        if frame == start + 50 then out:close(); machine:exit(); return end
    end
    intended = changes[frame+1] or intended
    local mask = intended
    if frame >= start and frame < start + neutral then mask = 0 end
    if mask ~= applied then
        for i, button in ipairs(controls) do button:set_value((mask >> (i-1)) & 1) end
        applied = mask
    end
end)
