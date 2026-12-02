local machine=manager.machine
local game=machine.ioport.ports[":edge:joy:JOY1"].fields
local keys={}
for i,n in ipairs({"Up","Down","Left","Right","A","B","C","D"})do keys[i]=game["P1 "..n]end
local mask,save={},{}
for line in io.lines(os.getenv("INPUTS")) do local a,b=line:match("^(%d+),(%d+)");if a then mask[tonumber(a)]=tonumber(b) end end
local last=0
for line in io.lines(os.getenv("TARGETS"))do local a,path=line:match("^(%d+),(.+)$");save[tonumber(a)]=path;last=math.max(last,tonumber(a))end
local frame=0;local held=0
sub=emu.add_machine_frame_notifier(function()
 frame=frame+1
 if save[frame] then machine:save(save[frame])end
 if frame>last+6 then machine:exit();return end
 local x=mask[frame+1]
 if x~=nil and x~=held then for i,k in ipairs(keys)do k:set_value((x>>(i-1))&1)end;held=x end
end)
