-- statements packed on single lines, no separators, continuation styles
local a=1 local b=2 local c=a+b; local d=c*2;
local t={} t[1]=a t[2]=b t[3]=c t[4]=d
local sum = t[1]
  + t[2]
  + t[3]
  + t[4]
local flag = a < b
  and b < c
  or false
return sum .. "|" .. tostring(flag)
