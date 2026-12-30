local x = 10
local function f()
  local x = x + 1   -- rhs x is the OUTER x (value 10) -> 11; new local shadows
  local x = x + 1   -- rhs x is the just-declared 11 -> 12
  return x
end
return f() .. "|" .. x
