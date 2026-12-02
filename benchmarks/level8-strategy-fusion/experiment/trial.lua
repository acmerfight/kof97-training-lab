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
local cmds=dofile(dir.."/tactical-moves.lua")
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
local cancel=0;local oldheight=0;local lastcue="none"
local choose=dofile(dir.."/policy.lua")
local lastHit=-1000
local feedback=dofile(dir.."/strategy.lua")
local epoch,prevP,prevQ,front,stalled=0,nil,nil,false,false
local function pick()
 attackcount=attackcount+1
 local x,ox=w(0x108118),w(0x108318)
 local right=cfg.side==0 and x<=ox or cfg.side==1
 local dist=math.abs(x-ox)
 local stock=b(0x1082e3)
 local name
 local a=w(0x108172)
 local active=(b(0x1081e0)&16)~=0
 local q=b(0x108439)
 local oy=w(0x108320);if oy>=32768 then oy=oy-65536 end
 local confirm=b(0x1084b0)>0 or w(0x108372)==0x152
 local band=b(0x108472)
 local first,second,third=b(0x10ecca),b(0x10eccb),b(0x10eccc)
 local opp=w(0x108372);local airborne=oy>7 and oy<230
 local dropping=airborne and oy<oldheight
 oldheight=oy
 local canSpend=stock>0 and (active or not cfg.bank)
 local function mark(move,cue)name=move;lastcue=cue end
 local locked=(a>=0x80 and a<=0xb2) or a>=0x100
 if cfg.mode then
  local p=b(0x108239)
  if not prevP then prevP=p;prevQ=q;front=cfg.first==1 end
  if f-epoch>=cfg.window then
    local lost=prevP-p;local dealt=prevQ-q
    stalled=(dealt==0 and lost==0)
    if lost>=dealt then front=not front end
    prevP=p;prevQ=q;epoch=f
  end
  local hit=f-lastHit<=15
  local chosen,reason=feedback(cfg,front,stalled,opp>=0x1d and opp<=0x1f,opp>=0x33 and opp<=0x35,airborne,dist,attackcount,stock,a,hit)
  if os.getenv("CUES") then local out=assert(io.open(os.getenv("CUES"),"a"));out:write(table.concat({f,reason,chosen,dist,opp,a,stock},","),"\n");out:close() end
  fire(chosen,right);return
 end
 if cfg.policy then
  local hit=f-lastHit<=cfg.window
  local recovery=opp==0x33 or opp==0x34 or opp==0x35
  local guard=opp>=0x1d and opp<=0x1f
  local chosen,reason=choose(cfg,{distance=dist,turn=attackcount,meter=stock,active=active,
      locked=locked and not hit,confirm=hit,air=airborne,guard=guard,recovery=recovery})
  if os.getenv("CUES") then local o=assert(io.open(os.getenv("CUES"),"a"));o:write(table.concat({f,reason,chosen,dist,opp,a,stock},","),"\n");o:close() end
  fire(chosen,right);return
 end
 if cfg.school and (opp==0x33 or opp==0x34 or opp==0x35) and dist<cfg.close then mark(cfg.roll,"roll-recovery")
 elseif cfg.school and (opp==0x1d or opp==0x1e or opp==0x1f) and dist<cfg.close and attackcount%cfg.gate==0 then mark(cfg.guard,"guard-pressure")
 elseif cfg.school and dist>cfg.far and not airborne and attackcount%cfg.gate==0 then mark(cfg.cover,"cover-space")
 elseif cfg.precise and confirm and a>=0xb3 and a<=0xb4 and canSpend then mark("fastDM","dream-cancel")
 elseif cfg.precise and confirm and (a==0x62 or a==0x50 or a==0x58) then mark("dream1","confirmed-normal")
 elseif cfg.precise and not confirm and dist<cfg.close and oy>10 and oy<95 and dropping and a<0x50 then mark("oniA","intercept")
 elseif cfg.clean and dist>cfg.close and not airborne and not confirm then
   if locked then mark("idle","recover")
   elseif cfg.baitwave and attackcount%6==0 and dist<175 then mark("fire","space-wave")
   else mark("dash","approach-without-swing") end
 elseif cfg.clean and locked and not confirm then mark("idle","recover")
 elseif cfg.read and canSpend and confirm and (a==0xb3 or a==0xb4 or a==0x58 or a==0x61) and cancel~=a then
   cancel=a;mark("sureSuper","hit-confirm-super")
 elseif cfg.read and confirm and (a==0x62 or a==0x50 or a==0x6a) and cancel~=a then
   cancel=a;mark("dream1","hit-confirm-dream")
 elseif cfg.read and confirm and a==0x61 and cancel~=a then
   cancel=a;mark("pokeA","low-link")
 elseif cfg.bank and stock>=2 and not active then name="max"
 elseif active and stock>0 and dist<=cfg.reach and (not cfg.strict or confirm or dist<65) then name=cfg.maxmove or "superA"
 elseif cfg.super and not cfg.bank and stock>0 and dist<=cfg.reach and (confirm or (attackcount%cfg.period==0 and (not cfg.strict or dist<60))) then name=cfg.super
 elseif cfg.read and dropping and dist<math.min(100,math.max(55,second+10)) then mark("oni","anti-air")
 elseif cfg.read and (opp==0x33 or opp==0x34 or opp==0x35) and dist<72 and not airborne then mark(cfg.punish,"roll-catch")
 elseif cfg.read and band>=3 and dist>math.max(78,second) then mark(cfg.travel,"close-distance")
 elseif cfg.read and band==2 and dist>first and attackcount%cfg.feint==0 and not airborne then mark(cfg.bait,"probe-band")
 elseif cfg.read and dist<math.max(36,first+6) and (opp==0x1d or opp==0x1e or opp==0x1f) and attackcount%3==0 then mark("grabPunish","guard-throw")
 elseif cfg.counter and math.abs(oy)>14 and dist<85 then name="oni"
 elseif cfg.spacing and dist>cfg.spacing then name=cfg.travel
 elseif cfg.guardwait and ((a>=0x80 and a<=0xb2) or a>=0x100) and not confirm then name="idle"
 else step=step+1;name=cfg.seq[(step-1)%#cfg.seq+1] end
 if not confirm then cancel=0 end
 if os.getenv("CUES") then local ff=assert(io.open(os.getenv("CUES"),"a"));ff:write(table.concat({f,lastcue,name,dist,band,opp,a,oy,stock,b(0x1084b0)},","),"\n");ff:close();lastcue="none" end
 fire(name,right)
end

local function family(a)
 if a>=0x50 and a<=0x73 then
    local group=(a-0x50)//9
    local pose=(a-0x50)%9
    if pose==0 or pose==1 then return 1+group end
    if pose==8 then return 5+group end
    return 9+group
 elseif a==0x74 or a==0x75 or a==0x76 then return 13
 elseif a>=0x80 and a<=0x85 then return 14
 elseif a>=0x86 and a<=0x8c then return 15
 elseif a>=0x8d and a<=0x98 then return 16
 elseif a>=0x99 and a<=0x9c then return 17
 elseif a>=0x9d and a<=0x9f then return 18
 elseif a>=0xa0 and a<=0xa6 then return 19
 elseif a>=0xa7 and a<=0xb2 then return 20
 elseif a>=0xb3 and a<=0xb4 then return 21
 elseif a>=0xb5 and a<=0xb6 then return 22
 elseif a>=0xb7 and a<=0xb8 then return 23
 elseif a>=0xb9 and a<=0xbb then return 24
 elseif a>=0xc0 and a<=0xc9 then return 25
 elseif a>=0xca and a<=0xce then return 26 end
 return 0
end
local activefam,prev,cnt,empty,repeats,mask,lastfam,scored,evermax,mxdmg=0,0,0,0,0,0,0,false,0,0
local prevscore=0
local function style(a,q,rush)
 local k=family(a)
 if k~=activefam then
   if activefam>0 and not scored then empty=empty+1 end
   scored=false;activefam=k
   if k>0 then cnt=cnt+1;if lastfam==k then repeats=repeats+1 end;lastfam=k end
 end
 local damage=oldq<128 and (q<oldq or q>=128)
 local sc=score()
 if k>0 and (damage or rush>oldrush or (f>1 and sc>prevscore)) then scored=true;mask=mask|(1<<k) end
 if k==20 and a>=0xaa and damage then mxdmg=mxdmg+1 end
 if k==20 and a>=0xaa and a<=0xb1 then evermax=1 end
 prevscore=sc
end

local function finish(label)
 print("STYLE "..table.concat({cnt,empty,repeats,mask,evermax,mxdmg,b(0x1082e3),b(0x1081e0)&16}, " "))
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
 local rush=dec(b(0x1084b0))
 if oldq<128 and q<oldq and rush>0 then lastHit=f end
 style(a,q,rush)
 if rush>oldrush and rush<70 and (p<128 or q>=128) then
   sumhits=sumhits+rush-oldrush;maxrush=math.max(rush,maxrush)
   if oldrush<2 and rush>=2 then chains=chains+1 end
   if oldrush<5 and rush>=5 then highchains=highchains+1 end
 end
 oldrush=rush
 local in_super=(a>=0xa0 and a<=0xb2) or (a>=0xc0 and a<=0xce)
 if in_super and not superlive then supers=supers+1;superhit=false end
 if in_super and not superhit and q~=oldq and (q<oldq or q>=128) and (rush>0 or (a>=0xaa and a<=0xb1)) then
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
 if cfg.interrupt and substeps and b(0x1084b0)>0 and a~=cancel then
   if (a==0x62 or a==0x50 or a==0x58) then
     cancel=a;fire("dream1",w(0x108118)<=w(0x108318))
   elseif (a==0xb3 or a==0xb4) and b(0x1082e3)>0 and not cfg.bank then
     cancel=a;fire("fastDM",w(0x108118)<=w(0x108318))
   end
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
