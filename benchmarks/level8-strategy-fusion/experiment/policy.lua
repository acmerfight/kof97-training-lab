-- Return a joystick pattern and the reason this decision was taken.
local function choose(c, s)
 local phase=c.policy
 if s.locked then return "idle","recover" end
 if s.meter>0 and s.confirm and s.distance<=c.reach then return "fastDM","confirmed-super" end
 if s.active and s.meter>0 and s.distance<c.close and s.recovery then return "sureSuper","max-punish" end
 if c.bank and not s.active and s.meter>=2 and (s.recovery or s.distance>c.far) then return "max","activate" end
 if phase=="mix" and s.air and s.distance<c.anti then return "oni","anti-air" end
 if phase=="mix" and s.recovery and s.distance<c.close then return c.punish,"punish" end
 if phase=="mix" and s.guard and s.distance<c.grab then return c.throw,"throw" end
 if phase=="mix" and s.guard and s.distance<c.close then return "shortRekka","short-pressure" end
 if phase=="mix" and s.distance>c.far then
  if s.turn%3==0 then return c.wave,"zone" end
  return c.travel,"approach"
 end
 if phase=="counter" then
  if s.air and s.distance<c.anti then return "oni","anti-air" end
  if s.recovery and s.distance<c.close then return c.punish,"punish" end
  if s.distance>c.far then return c.travel,"approach" end
  return s.turn%3==0 and c.punish or "waitGuard","wait-punish"
 end
 if phase=="zone" then
  if s.air and s.distance<c.anti then return "oni","anti-air" end
  if s.distance>=c.close then return c.wave,"zone" end
  return s.turn%2==0 and "back" or "flowerA","make-space"
 end
 if s.distance>c.close then return c.travel,"approach" end
 if phase=="throw" then return s.turn%2==0 and c.throw or c.light,"strike-throw" end
 if s.confirm then return c.follow,"hit-follow" end
 if phase=="mix" and s.turn%4==0 then return c.light,"probe" end
 return c.press,"pressure"
end
return choose
