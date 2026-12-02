local machine = manager.machine
local mem = machine.devices[":maincpu"].spaces.program
local screen = machine.screens[":screen"]
local inputs = {}
local base = os.getenv("STUDY_DIR") .. "/"
local id = os.getenv("CASE_ID")
for line in io.lines(base .. "baseline.csv") do
    local f, m = line:match("^(%d+),(%d+),")
    inputs[tonumber(f)] = tonumber(m)
end
local out = assert(io.open(base .. id .. ".csv", "w"))
local port = machine.ioport.ports[":edge:joy:JOY1"].fields
local keys = {}
for i,name in ipairs({"Up","Down","Left","Right","A","B","C","D"}) do keys[i] = port["P1 " .. name] end
local mode = os.getenv("INPUT_MODE")
local limit = mode == "replay" and #inputs or 550
limit = math.min(limit,tonumber(os.getenv("FRAME_LIMIT")) or limit)
local f,held = 0,0
local force = tonumber(os.getenv("FORCE_DRAW"))
local force_frame = tonumber(os.getenv("FORCE_AT_FRAME"))
local trace_draw = os.getenv("TRACE_DRAW")=="1"
local cpu = machine.devices[":maincpu"]
local draws, replaced
local function tap_draw()
    draws = assert(io.open(base .. id .. ".draws","w"))
    rng_hook = mem:install_read_tap(0xc04200,0xc042ff,"ai_sample",function(addr,value,mask)
        local caller = mem:read_u32(cpu.state.SP.value)
        if cpu.state.A4.value~=0x108300 or (caller~=0x2e090 and caller~=0x2e034) then return end
        local shift = mask==0xff00 and 8 or 0
        local original = (value >> shift) & 255
        local replacement = nil
        if force and not replaced and (not force_frame or f==force_frame) and caller==0x2e090 then replacement=force; replaced=true end
        draws:write(string.format("%d,%06x,%06x,%04x,%d,%s\n",f,caller,addr,mask,original,tostring(replacement)))
        if replacement then return (value & (~mask)) | ((replacement << shift) & mask) end
    end)
end
local function dump(path, data)
    local file = assert(io.open(base .. id .. path,"wb")); file:write(data); file:close()
end
subscription = emu.add_machine_frame_notifier(function()
    f = f+1
    if f>limit then return end
    if f==5 and trace_draw then tap_draw() end
    if f==32534 and trace_draw then
        local video=assert(io.open(base..id..".video-register","w"))
        raster_hook=mem:install_read_tap(0x3c0006,0x3c0007,"video_status",function(a,v,mask)
            if f>32539 then return end
            local ret=mem:read_u32(cpu.state.SP.value)
            if ret~=0x2e090 and ret~=0x2e034 then return end
            local a5=cpu.state.A5.value
            video:write(string.format("%d,%06x,%04x,%04x,%04x,%04x\n",f,ret,cpu.state.D0.value&65535,v,mem:read_u16(a5-0x7f64),mem:read_u16(a5-0x7f66)))
            video:flush()
        end)
    end
    out:write(string.format("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
        f,held,mem:read_u8(0x108371),mem:read_u16(0x108372),mem:read_u16(0x108318),mem:read_i16(0x108320),
        mem:read_u8(0x108239),mem:read_u8(0x108439),mem:read_u8(0x10a83e),mem:read_u8(0x10a83a),
        mem:read_u16(0x108172),mem:read_u16(0x108118),mem:read_i16(0x108120),mem:read_u8(0x10b092)))
    if f==4 then dump(".ram",mem:read_range(0x100000,0x10ffff,8)) end
    if f==4 or f==124 or f==92437 or f==99853 then dump("."..f..".pixels", (screen:pixels())) end
    if f==limit then out:close();if draws then draws:close() end;machine:exit();return end
    local next_mask = inputs[f+1]
    if mode~="replay" then
        next_mask = mode=="approach" and f>=15 and f<35 and 8 or 0
    end
    if next_mask~=held then
        held=next_mask
        for i,key in ipairs(keys) do key:set_value((held >> (i-1)) & 1) end
    end
end)
