local machine = manager.machine
local memory = machine.devices[":maincpu"].spaces.program
local folder = os.getenv("KOF_REPLAY") .. "/"
local masks, rounds, stop, score = {}, {}, nil, nil
local opponents = {}
local bout_directory = os.getenv("KOF_BOUT_DIRECTORY")
local saved_bout = 1
for line in io.lines(folder .. "inputs.csv") do
    local frame, mask = line:match("^(%d+),(%d+)$")
    if frame then masks[tonumber(frame)] = tonumber(mask) end
end
for line in io.lines(folder .. "checks.csv") do
    local f, op, hp, enemy, points = line:match("^(%d+),(%d+),(%d+),(%d+),(%d+)$")
    if f then
        opponents[#opponents + 1] = tonumber(op)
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
local checkpoint = tonumber(os.getenv("KOF_CHECKPOINT_FRAME"))
local frame, won, finished = 0, 0, false
local audit
local function close(message)
    if audit then audit.close() end
    local result = assert(io.open(os.getenv("KOF_RESULT"), "w"))
    result:write(message, "\n"); result:close()
    finished = true
    machine:exit()
end
local function bcd(addr) return tonumber(string.format("%08x", memory:read_u32(addr))) end
subscription = emu.add_machine_frame_notifier(function()
    if finished then return end
    frame = frame + 1
    if frame == 1 and os.getenv("KOF_SCORE_AUDIT") then
        audit = dofile((os.getenv("KOF_REPLAY_TOOLS") or os.getenv("KOF_REPLAY")) .. "/audit.lua")(os.getenv("KOF_SCORE_AUDIT"), function() return frame end)
    end
    if audit then audit.frame() end
    if checkpoint and frame == checkpoint then
        if won ~= 18 or memory:read_u8(0x108371) ~= 29 or bcd(0x1081fc) ~= 380700 then
            close("FAIL stage 19 opening")
            return
        end
        machine:save(assert(os.getenv("KOF_CHECKPOINT_FILE")))
    elseif checkpoint and frame == checkpoint + 8 then
        close("PASS stage 19 opening")
        return
    end
    if bout_directory and won + 1 > saved_bout and opponents[won+1] then
        local phase = memory:read_u8(0x10a83e)
        if (phase == 0 or phase == 0x20) and memory:read_u8(0x10b092) > 0
            and memory:read_u8(0x108371) == opponents[won+1]
            and memory:read_u8(0x10a83a) == 0x60 and memory:read_u8(0x108439) == 103 then
            saved_bout = won + 1
            machine:save(string.format("%s/bout-%02d.sta", bout_directory, saved_bout))
        end
    end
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
