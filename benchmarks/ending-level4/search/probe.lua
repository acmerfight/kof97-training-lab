local m=manager.machine
local ram=m.devices[":maincpu"].spaces.program
local function rb(a) return ram:read_u8(a) end
local joy=m.ioport.ports[":edge:joy:JOY1"].fields
local keys={}
for i,n in ipairs({"Up","Down","Left","Right","A","B","C","D"}) do keys[i]=joy["P1 "..n] end
local function press(a) for i,k in ipairs(keys) do k:set_value(a>>(i-1)&1) end end
local C=dofile(os.getenv("CMDS"))
local script={}
for s in io.lines(os.getenv("INPUTS")) do script[#script+1]=assert(tonumber(s)) end
local f,won,op,n,move,idx,time,current=0,nil,0,0,nil,0,0,0
local out=os.getenv("OUT")
local wait=0
local function log(s) print(s);io.stdout:flush() end
local function shot(id)
 local pixels,w,h=m.screens[":screen"]:pixels()
 local o=assert(io.open(out..id..".raw","wb"));o:write(pixels);o:close()
end
ref=emu.add_machine_frame_notifier(function()
 f=f+1
 if f<4 then return end
 local p,q,ph,id,clock=rb(0x108239),rb(0x108439),rb(0x10a83e),rb(0x108371),rb(0x10a83a)
 local stage=rb(0x10a7eb)
 if f==4 then op=id;log(string.format("OPEN %d %d %d %d %d",op,p,q,ph,stage)) end
 if won then
  if saved then
    if f>=saved+6 then m:exit() end
  elseif op~=30 and rb(0x10b092)>0 and (ph==0 or ph==32) and p<128 and q<128 and clock>0 then
    log(string.format("ARR %d %d %d %d %d %d", f,id,p,q,stage,rb(0x108171)))
    if os.getenv("KEEP") then m:save(out..".sta");saved=f else m:exit() end
  else
   if os.getenv("KEEP") and (f-won)%120==0 then
    local t=f-won
    if op==30 or t>=4200 then
      log(string.format("POST %d %d %d %d %d %d %d %d %d",t,id,ph,stage,rb(0x10b092),rb(0x10fdb6),rb(0x10fdb7),rb(0x10a7f0),rb(0x10a7f1)))
      if t%240==0 then shot("-post-"..t) end
    end
   end
   if f-won>=12000 then log("ENDING");m:exit() end
  end
  return
 end
 local to=rb(0x10b092)>0 and clock==0 and (ph&31)==3
 if p>=128 or (to and p<=q) then log(string.format("LOSS %d %d %d %d",f,p,q,n));m:exit();return end
 if q>=128 or to then
  log(string.format("WIN %d %d %d %d",f,p,q,n))
  if not os.getenv("KEEP") then m:exit();return end
  press(0);won=f;shot("-win");return
 end
 if time<=0 then
  if not move or idx==#move then
   if n==#script then log(string.format("CUT %d %d %d %d",f,p,q,n));m:exit();return end
   n=n+1;move=C[script[n]];idx=0
  end
  idx=idx+1;time=move[idx][2];press(move[idx][1])
 end
 time=time-1
end)
