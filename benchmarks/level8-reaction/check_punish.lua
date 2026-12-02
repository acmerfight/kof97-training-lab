-- Replay the original buttons or replace one decision with neutral through the impact frame.
local m = manager.machine
local mem = m.devices[":maincpu"].spaces.program
local buttons = {}
for i, name in ipairs({"Up","Down","Left","Right","A","B","C","D"}) do
    buttons[i] = m.ioport.ports[":edge:joy:JOY1"].fields["P1 "..name]
end
local masks = {}
for line in io.lines(os.getenv("REACTION_ROUTE").."/inputs.csv") do
    local f, mask = line:match("^(%d+),(%d+)$")
    if f then masks[tonumber(f)] = tonumber(mask) end
end
local mute = tonumber(os.getenv("MUTE_AT"))
local impact = tonumber(os.getenv("IMPACT"))
local frame, held, cmd = 0, 0, 0
sub = emu.add_machine_frame_notifier(function()
    frame = frame + 1
    if frame == impact then
        local out = assert(io.open(os.getenv("RECEIPT"),"w"))
        out:write(mem:read_u8(0x108239),",",mem:read_u8(0x108439),"\n")
        out:close()
        m:exit()
        return
    end
    -- inputs.csv names the frame that receives the mask. The notifier runs at the end of the preceding frame.
    cmd = masks[frame + 1] or cmd
    local mask = frame >= mute and 0 or cmd
    if held ~= mask then
        for i, btn in ipairs(buttons) do btn:set_value((mask>>(i-1))&1) end
        held = mask
    end
end)
