-- Frame-end sampler. Python supplies only controller inputs, through MAME's ports.
local m = manager.machine
local cpu = m.devices[":maincpu"].spaces.program
local audio = m.devices[":audiocpu"].spaces.program
local ports, registers, buttons = {}, {}, {}
for name in pairs(m.ioport.ports) do table.insert(ports, name) end
table.sort(ports)
for tag, device in pairs(m.devices) do
    for name in pairs(device.state or {}) do table.insert(registers, {tag, name}) end
end
table.sort(registers, function(a,b) return a[1].."."..a[2] < b[1].."."..b[2] end)
for p=1,2 do
    buttons[p] = {}
    local fields = m.ioport.ports[":edge:joy:JOY"..p].fields
    for i, key in ipairs({"Up","Down","Left","Right","A","B","C","D"}) do
        buttons[p][i] = fields["P"..p.." "..key]
    end
    local start = p == 1 and "1 Player Start" or "2 Players Start"
    buttons[p][9] = m.ioport.ports[":edge:joy:START"].fields[start]
end

local tick = 0
local finished = false
local function capture()
    tick = tick + 1
    if tick < 4 then return end -- same initial observation as the pinned Python bridge
    local state = m:buffer_save()
    if tick == 4 then
        local keys = {}
        for _, name in ipairs(ports) do table.insert(keys, "port"..name) end
        for _, reg in ipairs(registers) do table.insert(keys, reg[1].."."..reg[2]) end
        io.write("KOFMEM1 ", #state, " ", table.concat(keys, " "), "\n")
    end
    local values = {}
    for _, name in ipairs(ports) do table.insert(values, m.ioport.ports[name]:read()) end
    for _, reg in ipairs(registers) do table.insert(values, m.devices[reg[1]].state[reg[2]].value) end
    io.write(tick-4, " ", table.concat(values, " "), "\n",
        cpu:read_range(0x100000, 0x10ffff, 8), cpu:read_range(0xd00000, 0xd0ffff, 8),
        cpu:read_range(0x400000, 0x401fff, 8), audio:read_range(0xf800, 0xffff, 8), state)
    io.flush()
    local line = io.read("*l")
    if not line then finished = true; m:exit(); return end
    local a,b = line:match("^(%d+) (%d+)$")
    for p, mask in ipairs({tonumber(a),tonumber(b)}) do
        for i, field in ipairs(buttons[p]) do field:set_value((mask >> (i-1)) & 1) end
    end
end

-- Propagate errors to the reader even when MAME catches Lua callback exceptions.
capture_subscription = emu.add_machine_frame_notifier(function()
    if finished then return end
    local ok, msg = pcall(capture)
    if not ok then
        finished = true
        io.stderr:write("Capture failed: ", tostring(msg), "\n")
        m:exit()
    end
end)
