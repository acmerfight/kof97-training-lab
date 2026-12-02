local dir=os.getenv("TEST_ROUTE")
local ctrl=dofile(dir.."/controller.lua")
local moves={}
for _,side in ipairs({"R","L"}) do
  moves[side.."rekka"]={{side=="R" and 64 or 68,4}}
  moves[side.."kot"]={{side=="R" and 128 or 132,4}}
end
local config={bank=false,reach=100,near=90,anti=80,grab=25,far=150,period=2,seq={"rekka"},other="kot",limit=100,punish="kot",air="kot"}
local function run(changed_at,toggle)
 local out={};local records={}
 local fn=ctrl(config,moves,function(f,src) assert(f-src==14);table.insert(records,f) end)
 for f=1,140 do
  local s={x=10,ox=40,oy=0,opp=0,hp2=103,selfa=0,stock=0,active=false,rush=0}
  if f>=changed_at then if toggle=="roll" then s.opp=0x34 else s.x=70 end end
  out[f]=fn(f,s)
 end
 for i=2,#records do assert(records[i]-records[i-1]>=14) end
 return out
end
local control=run(900,"roll");local minimum=999
for _,kind in ipairs({"roll","facing"}) do
 for changed=1,90 do
  local x=run(changed,kind);local first
  for f=1,#control do if control[f]~=x[f] then first=f;break end end
  assert(first and first-changed>=14,kind.." "..changed)
  minimum=math.min(minimum,first-changed)
 end
end
local receipt=assert(io.open(os.getenv("DELAY_RESULT"),"w"))
receipt:write("PASS 180 cue/facing perturbations, earliest changed mask after ",minimum," frames\n")
receipt:close()
manager.machine:exit()
