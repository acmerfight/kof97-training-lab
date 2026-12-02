local machine = manager.machine
local mem = machine.devices[":maincpu"].spaces.program
local function byte(address) return mem:read_u8(address) end
local function word(address) return mem:read_u16(address) end
local root = os.getenv("REACTION_ROUTE")
local plans = dofile(root.."/plans.lua")
local motions = dofile(root.."/motions.lua")
local controller = dofile(root.."/controller.lua")
local fields = machine.ioport.ports[":edge:joy:JOY1"].fields
local buttons = {}
for i, name in ipairs({"Up","Down","Left","Right","A","B","C","D"}) do
    buttons[i] = fields["P1 "..name]
end
local graph = assert(io.open(os.getenv("REACTION_TRACE"),"w"))
graph:write("frame,bout,source,cue,motion,group,streak,opponent_action,x,opponent_x,opponent_y,rush,stock\n")
local receipt = assert(io.open(os.getenv("REACTION_RESULT"),"w"))
local frame, bout, opening, old_op, held = 0, 1, 0, nil, 0
local decide, ended, last_ko, closed
local function write_mask(value)
    if held ~= value then
        for i, button in ipairs(buttons) do button:set_value((value>>(i-1))&1) end
        held = value
    end
end
local function finish(message)
    closed = true
    graph:close()
    receipt:write(message,"\n")
    receipt:close()
    machine:exit()
end
local function reset_controller()
    decide = controller(plans[bout], motions, function(f,source,reason,name,group,streak,s)
        graph:write(table.concat({opening+f,bout,opening+source,reason,name,group,streak,
            s.opp,s.x,s.ox,s.oy,s.rush,s.stock},","),"\n")
    end)
end
reset_controller()
subscription = emu.add_machine_frame_notifier(function()
    if closed then return end
    frame=frame+1
    local p,q = byte(0x108239),byte(0x108439)
    local op,phase,clock = byte(0x108371),byte(0x10a83e),byte(0x10a83a)
    if ended then
        if bout==#plans then
            if frame>=last_ko+13500 then
                local total=tonumber(string.format("%08x",mem:read_u32(0x10dae8)))
                finish("KO "..bout.." TOTAL "..total)
            end
        elseif byte(0x10b092)>0 and (phase==0 or phase==32) and clock>0
            and p<128 and q<128 and op~=old_op then
            bout,opening,ended=bout+1,frame,false
            reset_controller()
        end
        return
    end
    if byte(0x10fd8e)~=7 or p>=128 or (clock==0 and (phase&31)==3) then
        finish("FAIL bout "..bout.." frame "..frame)
        return
    end
    if q>=128 then
        ended,old_op,last_ko=true,op,frame
        write_mask(0)
        return
    end
    local raw=byte(0x1084b0)
    local sample={x=word(0x108118),ox=word(0x108318),oy=word(0x108320),opp=word(0x108372),
        hp2=q,hp1=p,selfa=word(0x108172),stock=byte(0x1082e3),active=(byte(0x1081e0)&16)~=0,rush=(raw>>4)*10+(raw&15)}
    write_mask(decide(frame-opening,sample))
end)
