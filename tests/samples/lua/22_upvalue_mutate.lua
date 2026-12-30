local function make()
  local n = 0
  local function inc() n = n + 1; return n end
  local function get() return n end
  return inc, get
end
local inc, get = make()
inc(); inc(); inc()
return get() .. "|" .. inc()
