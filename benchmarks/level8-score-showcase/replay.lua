local machine = manager.machine
local memory = machine.devices[":maincpu"].spaces.program
local folder = os.getenv("KOF_REPLAY") .. "/"
local masks, rounds, stop, score = {}, {}, nil, nil
for line in io.lines(folder .. "inputs.csv") do
    local frame, mask = line:match("^(%d+),(%d+)$")
    if frame then masks[tonumber(frame)] = tonumber(mask) end
end
for line in io.lines(folder .. "checks.csv") do
    local f, op, hp, enemy, points = line:match("^(%d+),(%d+),(%d+),(%d+),(%d+)$")
    if f then
        rounds[tonumber(f)] = {tonumber(op), tonumber(hp), tonumber(enemy), tonumber(points)}
    end
    local last, total = line:match("^TOTAL,(%d+),(%d+)$")
    if last then stop = tonumber(last); score = tonumber(total) end
end
local port = machine.ioport.ports[":edge:joy:JOY1"].fields
local buttons = {}
for i, name in ipairs({"Up","Down","Left","Right","A","B","C","D"}) do
    buttons[i] = port["P1 " .. name]
end
local frame, won, finished = 0, 0, false
local function close(message)
    local result = assert(io.open(os.getenv("KOF_RESULT"), "w"))
    result:write(message, "\n"); result:close()
    finished = true
    machine:exit()
end
local function bcd(addr) return tonumber(string.format("%08x", memory:read_u32(addr))) end
subscription = emu.add_machine_frame_notifier(function()
    if finished then return end
    frame = frame + 1
    local expected = rounds[frame]
    if expected then
        local actual = {memory:read_u8(0x108371), memory:read_u8(0x108239),
                        memory:read_u8(0x108439), bcd(0x1081fc)}
        for i, value in ipairs(expected) do
            if actual[i] ~= value then
                close("FAIL round " .. (won+1) .. " frame " .. frame .. " got " .. table.concat(actual, ","))
                return
            end
        end
        if memory:read_u8(0x10fd8e) ~= 7 then close("FAIL difficulty"); return end
        won = won + 1
    end
    if frame == stop then
        local actual = bcd(0x10dae8)
        if won == 23 and actual == score then
            close("PASS Level 8, 23 wins, TOTAL SCORE " .. score)
        else
            close("FAIL final score " .. tostring(actual) .. " wins " .. won)
        end
        return
    end
    local mask = masks[frame+1]
    if mask then
        for i, button in ipairs(buttons) do button:set_value((mask >> (i-1)) & 1) end
    end
end)
