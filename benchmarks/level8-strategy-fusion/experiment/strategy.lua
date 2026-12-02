-- Decide again after observing a window of real hit points in the current fight.
-- The same executor also plays either fixed style for the paired controls.
return function(c,front,stall,guard,roll,air,dist,turn,stock,a,confirm)
 if confirm and stock>0 and (a==0x62 or a==0x58 or a==0xb3 or a==0xb4) then return c.super,"confirmed-spend" end
 if c.mode=="adaptive" then
  if air and dist<c.anti then return "oni","anti-air" end
  if roll and dist<c.near then return c.punish,"roll-punish" end
  if guard and dist<c.grab and turn%2==0 then return c.throw,"guard-throw" end
 end
 if c.mode=="classic" then return "rekka","rekka" end
 local approach=c.mode=="rush" or (c.mode=="adaptive" and (front or stall))
 if approach then
  if dist>c.near then return c.enter,"close" end
  return c.closeSeq[(turn-1)%#c.closeSeq+1],"rush"
 end
 if dist>c.far and turn%2==0 then return c.wave,"zone" end
 if dist>c.near then return "flower","traverse" end
 return c.spaceSeq[(turn-1)%#c.spaceSeq+1],"space"
end
