local cpu=manager.machine.devices[":maincpu"]
local mem=cpu.spaces.program
local out=assert(io.open(os.getenv("TAP_OUT"),"w"))
local f=0
local seen={}
local function hook(tag)
 return function(a,v,mask)
   local pc=cpu.state["PC"].value
   local key=string.format("%s %06x %06x",tag,a,pc)
   if not seen[key] then
       seen[key]=true
       local sp=cpu.state["SP"].value
       out:write(string.format("%s %d %x %x %x %x %x %x %x\n",key,f,v,mask,sp,mem:read_u32(sp),cpu.state["A0"].value,cpu.state["A1"].value,cpu.state["A4"].value))
   end
 end
end
taps={}
local function setup()
for _,p in ipairs({{0x108118,0x108119,"rx1"},{0x108318,0x108319,"rx2"},{0x108172,0x108173,"ra1"},{0x108372,0x108373,"ra2"},{0x10fdd2,0x10fdd9,"clock"}}) do taps[#taps+1]=mem:install_read_tap(p[1],p[2],p[3],hook(p[3])) end
taps[#taps+1]=mem:install_write_tap(0x108300,0x1083ff,"p2",hook("p2"))
end
subscription=emu.add_machine_frame_notifier(function()
 f=f+1
 if f==5 then setup(); for k,v in pairs(cpu.state) do out:write(k," ") end;out:write("\n");out:flush() end
 if f%20==0 then out:flush() end
 if f==300 then out:close(); manager.machine:exit() end
end)
