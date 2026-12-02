-- Based on the pinned KOF97 bridge. Route mode adds P1 identity and an exact
-- frame stop at the next playable round. Only player one receives actions.
local machine = manager.machine
local memory = machine.devices[":maincpu"].spaces["program"]
local visual_only = os.getenv("KOF97_VISUAL_ONLY") == "1"
local screen = machine.screens[":screen"]
local names = {"Up", "Down", "Left", "Right", "A", "B", "C", "D"}
local fields = {}
local port = machine.ioport.ports[":edge:joy:JOY1"].fields
for i, name in ipairs(names) do
    fields[i] = port["P1 " .. name]
end

local function press(mask)
    for i, field in ipairs(fields) do field:set_value((mask >> (i-1)) & 1) end
end

-- Only exact-time visual profiles request native framebuffer history.
local lags, history, ring_size = {}, {}, 1
for token in (os.getenv("KOF97_FRAME_LAGS") or ""):gmatch("%d+") do
    local lag = tonumber(token)
    table.insert(lags, lag)
    ring_size = math.max(ring_size, lag + 1)
end

local input_changes = {}
local frames_left = 4
local stop_mode = "ko"
local frame_number = 0
local trace = {}
local previous_opponent_id, opponent_animation
local opponent_animation_frames = 0
frame_subscription = emu.add_machine_frame_notifier(function()
    frame_number = frame_number + 1
    local p1, p2 = memory:read_u8(0x108239), memory:read_u8(0x108439)
    local phase, timer = memory:read_u8(0x10a83e), memory:read_u8(0x10a83a)
    -- 00 can remain on the clock during live attacks. Wait for TIME OVER settlement.
    local in_match = memory:read_u8(0x10b092)
    local time_over = in_match > 0 and timer == 0 and (phase & 0x1f) == 3
    local opponent_id = memory:read_u8(0x108371) -- referee: bout record
    local current = 0
    if not visual_only then
        local animation = memory:read_u16(0x108172)
        if trace[#trace] ~= animation then trace[#trace + 1] = animation end
        current = memory:read_u16(0x108372)
        if current ~= opponent_animation or opponent_id ~= previous_opponent_id then
            previous_opponent_id = opponent_id
            opponent_animation, opponent_animation_frames = current, 0
        end
        opponent_animation_frames = opponent_animation_frames + 1
    end
    -- HP is signed; zero is still playable. A lethal hit takes HP negative.
    local both_alive = p1 < 128 and p2 < 128
    local stop
    if stop_mode == "arrival" then
        stop = in_match > 0 and (phase == 0 or phase == 0x20) and both_alive and timer > 0
    else
        stop = not both_alive or time_over
    end
    local pixels, width, height
    local emit = frames_left <= 1 or stop
    if emit or (#lags > 0 and stop_mode ~= "arrival") then
        pixels, width, height = screen:pixels()
        if #lags > 0 then history[frame_number % ring_size] = pixels end
    end
    if not emit then
        local next_mask = input_changes[frame_number]
        if next_mask then press(next_mask) end
        frames_left = frames_left - 1
        return
    end
    local gauge = memory:read_u8(0x1081e8)
    local max_active = (memory:read_u8(0x1081e0) & 0x10) ~= 0
    -- Preserve the pinned wire format. Visual sessions never fetch these fields.
    local facing, x, opponent_x, y, opponent_y, remaining = 0, 0, 0, 0, 0, 0
    local actions = "0"
    if not visual_only then
        facing = memory:read_u8(0x108131) & 1
        x, opponent_x = memory:read_u16(0x108118), memory:read_u16(0x108318)
        y, opponent_y = memory:read_i16(0x108120), memory:read_i16(0x108320)
        local counter, drain = memory:read_u16(0x1081ea), memory:read_u16(0x1081ec)
        if max_active and drain > 0 then remaining = (counter + drain - 1) // drain end
        actions = table.concat(trace, ",")
    end
    io.stdout:write(string.format("KOF97 %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %s\n",
        width, height, p1, p2, facing, x, opponent_x,
        memory:read_u8(0x1082e3), frame_number, opponent_id,
        phase, timer, time_over and 1 or 0, gauge, max_active and 1 or 0, remaining,
        y, opponent_y, current, opponent_animation_frames, actions), pixels)
    io.stdout:write(string.format("PLAYER %d %d %d %d %d %d %d %d\n", memory:read_u8(0x108171),
        memory:read_u8(0x10fdb6), memory:read_u8(0x10fdb7), memory:read_u8(0x10fd8e) + 1, in_match,
        memory:read_u8(0x10a7ea), memory:read_u8(0x10a799), memory:read_u8(0x10a7f1)))
    for _, lag in ipairs(lags) do
        io.stdout:write(history[(frame_number-lag) % ring_size] or pixels)
    end
    io.stdout:flush()
    trace = {}
    local line = io.stdin:read("*l")
    if not line then
        machine:exit()
    else
        local mask, count, _, mode, schedule = line:match("^(%d+) (%d+) (%d+) (%a+)(.*)$")
        input_changes = {}
        for offset, keys in schedule:gmatch(" (%d+):(%d+)") do
            input_changes[frame_number + tonumber(offset)] = tonumber(keys)
        end
        stop_mode = mode
        press(tonumber(mask))
        frames_left = tonumber(count)
    end
end)
