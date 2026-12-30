local function sum(...)
  local s = 0
  for _, v in ipairs({...}) do s = s + v end
  return s, select("#", ...)
end
local function wrap(...) return sum(...) end
local function nth(n, ...) return (select(n, ...)) end
local s, n = wrap(1,2,3,4)
return s .. "|" .. n .. "|" .. nth(3, "a","b","c","d")
