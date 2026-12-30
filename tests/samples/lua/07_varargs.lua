local function sum(...)
  local t = {...}
  local s = 0
  for i = 1, select("#", ...) do s = s + t[i] end
  return s, #t
end
local function first3(...) local a,b,c = ...; return (a or 0)+(b or 0)+(c or 0) end
local s, n = sum(1,2,3,4,5)
return string.format("%d|%d|%d", s, n, first3(10,20,30,40))
