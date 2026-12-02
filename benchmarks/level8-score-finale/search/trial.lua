local m=manager.machine
local mem=m.devices[":maincpu"].spaces.program
local screen=m.screens[":screen"]
local function b(a)return mem:read_u8(a)end
local function w(a)return mem:read_u16(a)end
local function score()return tonumber(string.format("%08x",mem:read_u32(0x1081fc))) or 0 end
local function dec(x)return (x>>4)*10+(x&15) end
local port=m.ioport.ports[":edge:joy:JOY1"].fields
local keys={}
for i,n in ipairs({"Up","Down","Left","Right","A","B","C","D"})do keys[i]=port["P1 "..n]end
local held=0
local function press(x)if x~=held then for i,k in ipairs(keys)do k:set_value((x>>(i-1))&1)end;held=x end end
local dir=os.getenv("OUT")
local cfg=dofile(os.getenv("CAND"))
local keep=os.getenv("SAVE_PREFIX")
local log=keep and assert(io.open(keep..".inputs","w"))
local cmds=dofile(dir.."/moves.lua")
local f,stop,finished,saved,op,begin,basehp=0,nil,false,nil,nil,nil,nil
local winhp,winq,wintimer,winmode
local maxrush,chains,highchains,sumhits=0,0,0,0
local supers,landed,sdm=0,0,0
local olda,oldq,oldrush=0,103,0
local superlive,superhit=false,false
local cur,ci,remaining,step,substeps=0,0,0,0,nil
local wait,attackcount=cfg.delay,0
local families={}
local oldscore=0
local function fire(name,right)
 substeps=cmds[(right and "R" or "L")..name];assert(substeps,name);ci=0;remaining=0
end
local function pick()
 attackcount=attackcount+1
 local x,ox=w(0x108118),w(0x108318)
 local right=cfg.side==0 and x<=ox or cfg.side==1
 local dist=math.abs(x-ox)
 local stock=b(0x1082e3)
 local name
 if cfg.reserve and stock>=2 and (b(0x1081e0)&16)==0 then
   name="max"
 elseif cfg.reserve and (b(0x1081e0)&16)~=0 and stock>0 and dist<=cfg.reach then
   name=cfg.super
 elseif cfg.reserve then
   step=step+1;name=cfg.seq[(step-1)%#cfg.seq+1]
 elseif cfg.react and stock>0 and dist<=105 and (b(0x1084b0)>0 or w(0x108372)==0x152) then
   name=cfg.react
 elseif cfg.burst and stock>=2 and (b(0x1081e0)&16)==0 and attackcount%cfg.burst==0 then
   name="max"
 elseif cfg.super and (stock>0 or (b(0x1081e0)&16)~=0) and dist<=cfg.reach and attackcount%cfg.period==0 then
   name=cfg.super
 elseif cfg.approach and dist>cfg.approach then name=cfg.travel
 else step=step+1;name=cfg.seq[(step-1)%#cfg.seq+1] end
 fire(name,right)
end
local function finish(label)
 print(string.format("RESULT %s %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d",label,op,winhp,winq,wintimer,winmode,stop,begin,oldscore,maxrush,chains,highchains,sumhits,supers,landed,sdm,basehp,f))
 if log then log:close();log=nil end
 finished=true;m:exit()
end
sub=emu.add_machine_frame_notifier(function()
 f=f+1
 if finished then return end
 if saved then if f>=saved+6 then finish(winmode==0 and "CUT" or "WIN")end;return end
 local p,q=b(0x108239),b(0x108439)
 local stage,clock=b(0x10a83e),b(0x10a83a)
 local live=b(0x10b092)>0
 if not op then op=b(0x108371);basehp=p;begin=score();oldq=q end
 if stop then
   if live and (stage==0 or stage==32) and clock>0 and p<128 and q<128 and b(0x108371)~=op then
     if keep then m:save(keep..".sta");saved=f;print("NEXT "..f.." "..b(0x108371).." "..score());return end
   end
   if f-stop>=14000 then finish("ENDWAIT");return end
   return
 end
 local a=w(0x108172)
 local rush=b(0x1084b0)
 if rush>oldrush and rush<70 and (p<128 or q>=128) then
   sumhits=sumhits+rush-oldrush;maxrush=math.max(rush,maxrush)
   if oldrush<2 and rush>=2 then chains=chains+1 end
   if oldrush<5 and rush>=5 then highchains=highchains+1 end
 end
 oldrush=rush
 local in_super=(a>=0xa0 and a<=0xb2) or (a>=0xc0 and a<=0xce)
 if in_super and not superlive then supers=supers+1;superhit=false end
 if in_super and not superhit and q~=oldq and (q<oldq or q>=128) and (rush>0 or (os.getenv("KOF_CAPTURE_COUNTS")=="1" and a>=0xaa and a<=0xb1)) then
   landed=landed+1;superhit=true;if a>=0xa7 and a<=0xb2 or a>=0xca then sdm=sdm+1 end
 end
 superlive=in_super;oldq=q
 local to=live and clock==0 and (stage&31)==3
 if p>=128 or q>=128 or to or f>=5200 then
   stop=f;oldscore=score();winhp=p;winq=q;wintimer=dec(clock);winmode=to and 2 or 1
   press(0);if log then log:write(f,",0\n")end
   if p>=128 or (to and p<=q) or (not to and q<128) then finish("LOSS")
   elseif not keep or op==30 then finish("WIN") end
   return
 end
 local horizon=tonumber(os.getenv("HORIZON"))
 if horizon and f==horizon then
   stop=f;oldscore=score();winhp=p;winq=q;wintimer=dec(clock);winmode=0
   press(0);if log then log:write(f,",0\n");m:save(keep..".sta");saved=f;return end
   finish("CUT");return
 end
 if wait>0 then wait=wait-1;return end
 if remaining==0 then
   if not substeps or ci>=#substeps then pick() end
   ci=ci+1;local itm=substeps[ci];cur=itm[1];remaining=itm[2]
   if log and held~=cur then log:write(f,",",cur,"\n")end
   press(cur)
 end
 remaining=remaining-1
end)
