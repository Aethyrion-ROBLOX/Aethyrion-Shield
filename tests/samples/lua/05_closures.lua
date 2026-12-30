local function makeCounter(start, step)
  local n = start
  return function()
    n = n + step
    return n
  end
end
local c1 = makeCounter(0, 2)
local c2 = makeCounter(100, -5)
local acc = {}
for i = 1, 4 do acc[#acc+1] = c1() end
for i = 1, 3 do acc[#acc+1] = c2() end
return table.concat(acc, ",")
